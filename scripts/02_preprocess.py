"""
02_preprocess.py  -  Turn the raw downloads into the compact files the website reads.

Every processing step is here, in order, so the whole pipeline can be re-run:

    python scripts/00_boundaries.py      # once: map outlines + district/province polygons
    python scripts/01_download.py ...    # raw data (needs two free keys)
    python scripts/02_preprocess.py      # this file -> site/data/*.json + data_summary.md

Steps
  A. Fires (NASA FIRMS, VIIRS NOAA-20 for every year, so counts are comparable)
     A1 load science-quality (SP) + near-real-time (NRT) files, drop duplicates (SP kept)
     A2 UTC acquisition time -> Indian Standard Time date (PM2.5 days are IST days)
     A3 drop low-confidence detections; keep vegetation fires (type 0) where typed
     A4 drop static sources (industrial flares, kilns): the same ~400 m cell seen burning
        on >= STATIC_DAYS different days in one season (crop fires never repeat like that)
     A5 point-in-polygon -> origin: "IN" = study region (Punjab, Haryana, Chandigarh,
        Delhi + NCR districts of UP and Rajasthan), "PK" = Punjab province of Pakistan,
        else none (shown on the map as context, never counted)
     A6 upwind weight w = max(0, cos(angle between where the wind blows TO and the
        bearing from the fire to Delhi)), using the daily vector-mean 10 m wind at the
        nearest ERA5 grid point. w = 1: wind points straight at Delhi; w = 0: across/away.
  B. Daily fire aggregates per origin: count, total FRP, upwind index (sum of FRP x w),
     plus the top districts of the day (India)
  C. Daily wind (vector mean of hourly u, v) and boundary-layer height per grid point
  D. PM2.5 (OpenAQ). OpenAQ has no CPCB/DPCC data between 1 Nov 2022 and Feb 2025, so the
     primary Delhi series is the US Embassy reference monitor (Chanakyapuri, AirNow), the
     only monitor with data in all five seasons. It is checked against the CPCB/DPCC
     network mean wherever both exist (summary: r >= 0.96 every season).
     Station-days need >= 75% hourly coverage and 0 < value <= 1000 ug/m3.
     Network means: duplicate feeds of the same site are merged first; Delhi needs
     >= MIN_STATIONS sites that day, Ghaziabad >= 2.
     Gaps in the primary series (e.g. the 25 Sep-12 Oct 2026 outage) are filled with the
     network mean x (primary/network ratio over that season's overlapping days); filled days
     are flagged and drawn differently on the page.
     anomaly = PM2.5 relative to its centred 15-day rolling median ("% above usual"), which
     removes the slow seasonal rise so day-to-day swings can be compared with fires
  E. Lagged correlations (lag 0..5 days) between fire series on day t and PM2.5 on t+n,
     pooled and per season, with Fisher-z 95% intervals (naive and autocorrelation-adjusted).
     Fire power and PM2.5 are both strongly right-skewed, so r is computed on
     log(1 + fire power in MW) and on log(PM2.5 / usual level) - exactly the log axes the
     scatterplot shows. (Spearman rank correlations give the same pattern; see summary.)
  F. Write site/data/{meta,daily,wind,fires_YYYY,corr}.json and data_summary.md

Usage:
    python scripts/02_preprocess.py                       # real data in data_raw/
    python scripts/02_preprocess.py --raw data_raw_synthetic --synthetic   # test fixture
"""
import argparse
import glob
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "data"

YEARS = [2022, 2023, 2024, 2025, 2026]
SEASON = ((9, 15), (11, 30))         # fires studied (77 days)
LAG_MAX = 5                          # PM2.5 needed up to Nov 30 + 5 days
DELHI = (28.6139, 77.2090)           # lat, lon of the Delhi marker / upwind target
PRODUCT = "VIIRS_NOAA20"             # one sensor for all years (README: consistency)
STATIC_DAYS = 15                     # A4 threshold
CELL_DEG = 0.004                     # A4 cell size (~400 m, about one VIIRS pixel)
PRIMARY_PM_LOCATION = 8118           # D: OpenAQ id of the US Embassy New Delhi monitor
MIN_STATIONS = 10                    # D: Delhi network mean needs this many sites
MIN_COVERAGE = 75                    # D: % of hours observed for a station-day
BASELINE_DAYS = 15                   # D: rolling-median window for the anomaly
IST = timezone(timedelta(hours=5, minutes=30))

# Diwali (Lakshmi Puja) dates: fireworks are a known confounder for Delhi PM2.5.
DIWALI = {2022: "2022-10-24", 2023: "2023-11-12", 2024: "2024-10-31",
          2025: "2025-10-20", 2026: "2026-11-08"}
# CPCB National AQI breakpoints for 24-h PM2.5 (ug/m3) -> category names
CPCB_BANDS = [[0, 30, "Good"], [30, 60, "Satisfactory"], [60, 90, "Moderate"],
              [90, 120, "Poor"], [120, 250, "Very poor"], [250, None, "Severe"]]


def season_range(year):
    (m0, d0), (m1, d1) = SEASON
    return date(year, m0, d0), date(year, m1, d1)


def bearing(lat1, lon1, lat2, lon2):
    """Initial great-circle bearing (deg clockwise from north) from point 1 to 2."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dl = np.radians(lon2 - lon1)
    x = np.sin(dl) * np.cos(p2)
    y = np.cos(p1) * np.sin(p2) - np.sin(p1) * np.cos(p2) * np.cos(dl)
    return (np.degrees(np.arctan2(x, y)) + 360) % 360


def uv_from(speed, direction_from):
    """Meteorological (speed, direction wind comes FROM) -> u (east), v (north)."""
    r = np.radians(direction_from)
    return -speed * np.sin(r), -speed * np.cos(r)


def lag1(v):
    """Lag-1 autocorrelation of a series that may contain NaN (pairs with NaN skipped)."""
    a, b = v[:-1], v[1:]
    m = np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[m], b[m])[0, 1]) if m.sum() > 8 else 0.0


def pearson_ci(x, y, rho_x=None, rho_y=None):
    """Pearson r, n, Fisher-z 95% interval. If the lag-1 autocorrelations of the two
    series are given, also an interval using the effective sample size
    n_eff = n (1 - rx ry) / (1 + rx ry)  (Bretherton et al. 1999), because neighbouring
    days are not independent and the naive interval is too narrow."""
    m = np.isfinite(x) & np.isfinite(y)
    n = int(m.sum())
    if n < 8:
        return None
    r = float(np.corrcoef(x[m], y[m])[0, 1])
    z = np.arctanh(np.clip(r, -0.999, 0.999))
    out = {"r": round(r, 3), "n": n}
    se = 1 / math.sqrt(n - 3)
    out["lo"], out["hi"] = round(float(np.tanh(z - 1.96 * se)), 3), round(float(np.tanh(z + 1.96 * se)), 3)
    if rho_x is not None:
        k = max(min(rho_x * rho_y, 0.95), -0.95)
        neff = max(4.0, n * (1 - k) / (1 + k))
        se = 1 / math.sqrt(max(neff - 3, 1))
        out["neff"] = round(neff, 1)
        out["lo_adj"] = round(float(np.tanh(z - 1.96 * se)), 3)
        out["hi_adj"] = round(float(np.tanh(z + 1.96 * se)), 3)
    return out


# ----------------------------------------------------------------------------------
# C. Weather first (fires need it for the upwind weight)
# ----------------------------------------------------------------------------------
def load_weather(raw):
    """-> (points DataFrame, daily DataFrame keyed by point id and IST date)."""
    rows, pts = [], []
    for f in sorted(glob.glob(str(raw / "openmeteo" / "era5_*.json"))):
        for pid, loc in enumerate(json.load(open(f))):
            if len(pts) <= pid:
                pts.append({"pid": pid, "name": loc.get("point_name", f"p{pid}"),
                            "lat": loc["latitude"], "lon": loc["longitude"]})
            h = pd.DataFrame(loc["hourly"])
            h["pid"] = pid
            rows.append(h)
    h = pd.concat(rows, ignore_index=True)
    h["date"] = pd.to_datetime(h["time"]).dt.date        # API already returns IST times
    for lvl in ("10m", "100m"):
        h[f"u{lvl}"], h[f"v{lvl}"] = uv_from(h[f"wind_speed_{lvl}"], h[f"wind_direction_{lvl}"])
    if "boundary_layer_height" not in h:
        h["boundary_layer_height"] = np.nan
    # Daily vector mean: average the components, not the angles (350 and 10 deg -> 0 deg).
    # A day needs >= 18 of 24 hours, otherwise it is missing.
    d = h.groupby(["pid", "date"]).agg(
        n=("u10m", "count"), u10=("u10m", "mean"), v10=("v10m", "mean"),
        u100=("u100m", "mean"), v100=("v100m", "mean"),
        blh=("boundary_layer_height", "mean")).reset_index()
    d.loc[d["n"] < 18, ["u10", "v10", "u100", "v100", "blh"]] = np.nan
    return pd.DataFrame(pts), d


# ----------------------------------------------------------------------------------
# A. Fires
# ----------------------------------------------------------------------------------
def load_fires(raw, product, pts, wx, districts, pakistan, log):
    files = sorted(glob.glob(str(raw / "firms" / f"{product}_*.csv")))
    if not files:
        raise SystemExit(f"no FIRMS files for {product} in {raw/'firms'}")
    parts = []
    for f in files:
        df = pd.read_csv(f, dtype={"acq_time": str, "confidence": str})
        df["src_rank"] = 0 if "_SP_" in Path(f).name else 1   # prefer science quality
        parts.append(df)
    fr = pd.concat(parts, ignore_index=True)
    fr.columns = [c.lower() for c in fr.columns]
    for c in ("latitude", "longitude", "frp"):          # empty files can make these 'object'
        fr[c] = pd.to_numeric(fr[c], errors="coerce")
    fr = fr.dropna(subset=["latitude", "longitude", "frp"])
    log["A0 detections downloaded (whole box)"] = len(fr)

    # A1 duplicates (overlapping SP/NRT requests)
    fr["acq_time"] = fr["acq_time"].str.zfill(4)
    fr = (fr.sort_values("src_rank")
            .drop_duplicates(subset=["latitude", "longitude", "acq_date", "acq_time"]))
    log["A1 after removing duplicates"] = len(fr)

    # A2 UTC -> IST date
    t = pd.to_datetime(fr["acq_date"] + " " + fr["acq_time"], format="%Y-%m-%d %H%M", utc=True)
    fr["ist"] = t.dt.tz_convert("Asia/Kolkata")
    fr["date"] = fr["ist"].dt.date
    fr["year"] = fr["ist"].dt.year
    # last date with any detection per year: later days are "no data", not "no fires"
    log["fire_last_date"] = {int(y): str(d) for y, d in fr.groupby("year")["date"].max().items()}

    # A3 confidence / type
    conf = fr["confidence"].astype(str).str.lower().str[0]   # 'l','n','h' for VIIRS
    fr = fr[conf != "l"]
    if "type" in fr:
        fr = fr[fr["type"].isna() | (fr["type"] == 0)]
    log["A3 after dropping low-confidence / non-vegetation"] = len(fr)

    # keep the studied window only
    keep = np.zeros(len(fr), bool)
    for y in YEARS:
        a, b = season_range(y)
        keep |= ((fr["date"] >= a) & (fr["date"] <= b)).to_numpy()
    fr = fr[keep].copy()
    log["A3b inside 15 Sep-30 Nov"] = len(fr)

    # A4 static sources: same cell burning on many distinct days in one season
    fr["cell"] = (np.round(fr["latitude"] / CELL_DEG).astype(int).astype(str) + "_" +
                  np.round(fr["longitude"] / CELL_DEG).astype(int).astype(str))
    ndays = fr.groupby(["year", "cell"])["date"].nunique()
    static = set(ndays[ndays >= STATIC_DAYS].index)
    is_static = np.array([(y, c) in static for y, c in zip(fr["year"], fr["cell"])])
    log["A4 static cells removed (cell-seasons)"] = len(static)
    log["A4 static detections removed"] = int(is_static.sum())
    fr = fr[~is_static].copy()

    # A5 point-in-polygon: India study-region district first, then Pakistan's Punjab
    polys = [shape(f["geometry"]) for f in districts["features"]]
    tree = shapely.STRtree(polys)
    p = shapely.points(fr["longitude"].to_numpy(), fr["latitude"].to_numpy())
    pi, gi = tree.query(p, predicate="within")
    district = np.full(len(fr), None, dtype=object)
    state = np.full(len(fr), None, dtype=object)
    for a, g in zip(pi, gi):                               # a point on a shared border
        district[a] = districts["features"][g]["properties"]["district"]   # keeps the last
        state[a] = districts["features"][g]["properties"]["state"]
    fr["district"], fr["state"] = district, state
    origin = np.where(fr["district"].notna(), "IN", None).astype(object)
    in_pk = shapely.contains(pakistan, p) & (origin == None)  # noqa: E711 (array compare)
    origin[in_pk] = "PK"
    fr["origin"] = origin
    log["A5 study region (India) detections"] = int((origin == "IN").sum())
    log["A5 Pakistan Punjab detections"] = int((origin == "PK").sum())
    log["A5 other detections (context only)"] = int(pd.isna(origin).sum())

    # A6 upwind weight from the nearest weather grid point on the same IST date
    plat, plon = pts["lat"].to_numpy(), pts["lon"].to_numpy()
    coslat = math.cos(math.radians(29.5))
    dist2 = ((fr["latitude"].to_numpy()[:, None] - plat[None]) ** 2 +
             ((fr["longitude"].to_numpy()[:, None] - plon[None]) * coslat) ** 2)
    fr["pid"] = dist2.argmin(axis=1)                       # O(fires x grid points)
    fr = fr.merge(wx[["pid", "date", "u10", "v10", "u100", "v100"]],
                  on=["pid", "date"], how="left")
    to_delhi = bearing(fr["latitude"], fr["longitude"], DELHI[0], DELHI[1])
    for lvl in ("10", "100"):
        blows_to = (np.degrees(np.arctan2(fr[f"u{lvl}"], fr[f"v{lvl}"])) + 360) % 360
        fr[f"w{lvl}"] = np.clip(np.cos(np.radians(blows_to - to_delhi)), 0, None)
    fr["dist_km"] = 111.2 * np.sqrt((fr["latitude"] - DELHI[0]) ** 2 +
                                    ((fr["longitude"] - DELHI[1]) * coslat) ** 2)
    log["A6 detections without wind (weight unknown, counted as 0)"] = int(fr["w10"].isna().sum())
    return fr


# ----------------------------------------------------------------------------------
# D. PM2.5
# ----------------------------------------------------------------------------------
def load_pm(raw, districts, log, synthetic=False):
    pm = pd.read_csv(raw / "openaq" / "pm25_daily.csv")
    log["D0 station-days downloaded"] = len(pm)
    pm = pm[pm["is_monitor"].astype(str).str.lower() == "true"]
    log["D1 reference-monitor station-days"] = len(pm)
    pm = pm[(pm["pct_coverage"] >= MIN_COVERAGE) &
            (pm["pm25_mean"] > 0) & (pm["pm25_mean"] <= 1000)].copy()
    log["D2 after coverage/range checks"] = len(pm)
    pm["date"] = pd.to_datetime(pm["date"]).dt.date

    # which city is each station in?  (Delhi NCT / Ghaziabad district / other)
    polys = [shape(f["geometry"]) for f in districts["features"]]
    tree = shapely.STRtree(polys)
    st = pm.drop_duplicates("location_id")[["location_id", "location_name", "provider", "lat", "lon"]]
    pi, gi = tree.query(shapely.points(st["lon"], st["lat"]), predicate="within")
    city = np.array(["Other NCR"] * len(st), dtype=object)
    for a, g in zip(pi, gi):
        p = districts["features"][g]["properties"]
        city[a] = ("Delhi" if p["state"] == "Delhi" else
                   "Ghaziabad" if p["district"] == "Ghaziabad" else "Other NCR")
    # OpenAQ carries some sites twice (a 'caaqm' feed and a 'CPCB' feed). One site key =
    # station name before the first comma + the agency after ' - ' (e.g. "r k puram|dpcc").
    name = st["location_name"].fillna("")
    st = st.assign(city=city, site=name.str.split(",").str[0].str.strip().str.lower() + "|" +
                   name.str.split(" - ").str[-1].str.strip().str.lower())
    pm = pm.merge(st[["location_id", "city", "site"]], on="location_id")

    # primary series: the US Embassy monitor (or, for the synthetic fixture, the mean)
    if synthetic:
        prim = pm[pm["city"] == "Delhi"].groupby("date")["pm25_mean"].mean()
    else:
        prim = pm[pm["location_id"] == PRIMARY_PM_LOCATION].groupby("date")["pm25_mean"].mean()
    net = pm[pm["location_id"] != PRIMARY_PM_LOCATION]
    site_day = net.groupby(["city", "site", "date"])["pm25_mean"].mean().reset_index()
    city_day = site_day.groupby(["city", "date"])["pm25_mean"].agg(["mean", "count"]).reset_index()
    log["D3 network sites per city"] = site_day.groupby("city")["site"].nunique().to_dict()
    stations = (st.assign(primary=st["location_id"] == PRIMARY_PM_LOCATION)
                  .sort_values(["city", "location_name"]).to_dict("records"))
    return prim, city_day, stations


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data_raw")
    ap.add_argument("--synthetic", action="store_true",
                    help="mark output as synthetic test data (the site shows a banner)")
    ap.add_argument("--product", default=PRODUCT)
    a = ap.parse_args()
    raw = ROOT / a.raw
    log = {}

    districts = json.loads((ROOT / "data_raw/boundaries/region_districts.geojson").read_text())
    pk = json.loads((ROOT / "data_raw/boundaries/pakistan_punjab.geojson").read_text())
    pakistan = shapely.union_all([shape(f["geometry"]) for f in pk["features"]])
    pts, wx = load_weather(raw)
    fires = load_fires(raw, a.product, pts, wx, districts, pakistan, log)
    prim, city_day, stations = load_pm(raw, districts, log, a.synthetic)

    delhi_pid = int(pts.index[pts["name"].str.startswith("Delhi")][0])
    punjab_pid = int(pts.index[pts["name"].str.startswith("Sangrur")][0])
    grid_pids = [int(i) for i in pts.index if str(pts.loc[i, "name"]).startswith("grid")]

    # ---------------- B + D: one daily table per season ---------------------------
    frames, fire_out, wind_out = [], {}, {}
    for y in YEARS:
        start, end = season_range(y)
        days = pd.date_range(start, end + timedelta(days=LAG_MAX)).date
        in_season = np.array([d <= end for d in days])
        # the last download day is partial (only the morning pass), so it is dropped too
        last = date.fromisoformat(log["fire_last_date"].get(y, "1900-01-01"))
        cut = end if last >= end else last - timedelta(days=1)
        has_fire_data = np.array([d <= cut for d in days])

        df = pd.DataFrame(index=pd.Index(days, name="date"))
        fy = fires[fires["year"] == y].assign(w10=lambda q: q["w10"].fillna(0),
                                              w100=lambda q: q["w100"].fillna(0))
        for org, sfx in (("IN", ""), ("PK", "_pk")):
            q = fy[fy["origin"] == org]
            g = q.assign(fw=q["frp"] * q["w10"], fw100=q["frp"] * q["w100"]).groupby("date").agg(
                n=("frp", "size"), frp=("frp", "sum"), upw=("fw", "sum"), upw100=("fw100", "sum"))
            for c in ("n", "frp", "upw", "upw100"):                  # no fire = 0; no data = NaN
                col = ("n_fires" if c == "n" else c) + sfx
                df[col] = np.where(has_fire_data, g[c].reindex(days).fillna(0).to_numpy(), np.nan)
        df["upw_all"] = df["upw"] + df["upw_pk"]
        df["n_all"] = df["n_fires"] + df["n_fires_pk"]

        # PM2.5: Delhi network mean, Ghaziabad mean (padded window 1 Sep - 15 Dec)
        wide = pd.date_range(date(y, 9, 1), date(y, 12, 15)).date
        nets = {}
        for city, col, need in (("Delhi", "pm_net", MIN_STATIONS), ("Ghaziabad", "pm_gzb", 2)):
            c = city_day[city_day["city"] == city].set_index("date")
            v = c["mean"].reindex(wide)
            n = c["count"].reindex(wide)
            if not a.synthetic:
                v[n.fillna(0).to_numpy() < need] = np.nan
            nets[col] = v
            df[col] = v.reindex(days).to_numpy()
            df[col + "_n"] = n.reindex(days).to_numpy()
        # primary series with gaps filled from the scaled network mean
        pw, nw = prim.reindex(wide), nets["pm_net"]
        both = pw.notna() & nw.notna()
        factor = float(pw[both].mean() / nw[both].mean()) if both.sum() >= 10 else None
        fill = pw.isna() & nw.notna() & (factor is not None)
        filled = pw.copy()
        if factor is not None:
            filled[fill] = nw[fill] * factor
        log.setdefault("D4 gap-fill factor (primary / network) and days filled in season", {})[y] = (
            None if factor is None else round(factor, 3),
            int(sum(1 for d_ in days if fill.get(d_, False) and d_ <= end)))
        df["pm"] = filled.reindex(days).to_numpy()
        df["pm_src"] = np.where(fill.reindex(days).fillna(False).to_numpy(), "N",
                                np.where(df["pm"].notna(), "E", ""))

        # usual level = centred rolling median of the (filled) primary series;
        # anomaly = how far a day is above/below it, as a ratio (1.5 = 50% above usual)
        base = filled.rolling(BASELINE_DAYS, center=True, min_periods=BASELINE_DAYS // 2 + 1).median()
        df["pm_base"] = base.reindex(days).to_numpy()
        df["pm_ratio"] = df["pm"] / df["pm_base"]
        df["pm_anom"] = np.log(df["pm_ratio"])          # analysed on the log scale
        df["pm_log"] = np.log(df["pm"])

        # wind and boundary layer at Delhi and Sangrur
        for pid, tag in ((delhi_pid, "d"), (punjab_pid, "p")):
            w = wx[wx["pid"] == pid].set_index("date").reindex(days)
            df[f"u_{tag}"], df[f"v_{tag}"] = w["u10"].to_numpy(), w["v10"].to_numpy()
            df[f"blh_{tag}"] = w["blh"].to_numpy()

        # top 3 districts by FRP each day (India) for the day read-out
        reg = fy[fy["origin"] == "IN"]
        top = (reg.groupby(["date", "district"])["frp"].agg(["size", "sum"])
                  .reset_index().sort_values(["date", "sum"], ascending=[True, False]))
        top3 = {d: [[r_["district"], int(r_["size"]), round(float(r_["sum"]))]
                    for _, r_ in grp.head(3).iterrows()] for d, grp in top.groupby("date")}

        df = df.reset_index()
        df["year"], df["i"], df["in_season"] = y, range(len(df)), in_season
        df["top"] = [top3.get(d, []) for d in df["date"]]
        frames.append(df)

        # per-fire records for the map, column-oriented ints to keep the file small
        di = (pd.to_datetime(fy["date"]) - pd.Timestamp(start)).dt.days
        code = fy["origin"].map({"IN": 1, "PK": 2}).fillna(0)
        fire_out[y] = {
            "day": di.astype(int).tolist(),
            "x": np.round((fy["longitude"] - 70) * 1000).astype(int).tolist(),
            "y": np.round((fy["latitude"] - 26) * 1000).astype(int).tolist(),
            "frp": np.round(fy["frp"]).astype(int).tolist(),
            "w": np.round(fy["w10"] * 100).astype(int).tolist(),
            "o": code.astype(int).tolist(),
        }

        # wind field: per day, per grid point, [u, v] at 10 m
        wy = wx[wx["pid"].isin(grid_pids)]
        wind_out[y] = []
        for d in pd.date_range(start, end).date:
            row = wy[wy["date"] == d].set_index("pid").reindex(grid_pids)
            wind_out[y].append([[rnd(u, 2), rnd(v, 2)] for u, v in zip(row["u10"], row["v10"])])

    allday = pd.concat(frames, ignore_index=True)

    # ---------------- E. lagged correlations -------------------------------------
    series = ["n_fires", "frp", "upw", "upw100", "upw_pk", "upw_all", "n_all"]
    targets = ["pm_log", "pm_anom"]
    for c in series:                                   # log(1 + x): x is MW or a count
        allday[c + "_l"] = np.log1p(allday[c])
    corr = {"series": series, "targets": targets, "lags": list(range(LAG_MAX + 1)),
            "pooled": {}, "by_year": {}}
    # lag-1 autocorrelation of each series inside the season (for the adjusted intervals)
    sea = allday[allday["in_season"]]
    rho = {c: np.mean([lag1(sea[sea["year"] == y][c].to_numpy(float)) for y in YEARS])
           for c in [s + "_l" for s in series] + targets}
    for lag in range(LAG_MAX + 1):
        sh = allday.copy()
        for t in targets:
            sh[t + "_lag"] = sh.groupby("year")[t].shift(-lag)     # PM on day t + lag
        sh = sh[sh["in_season"]]
        for s in series:
            for t in targets:
                key = f"{s}|{t}|{lag}"
                xs = sh[s + "_l"].to_numpy(float)
                corr["pooled"][key] = pearson_ci(xs, sh[t + "_lag"].to_numpy(float),
                                                 rho[s + "_l"], rho[t])
                ok = np.isfinite(xs) & np.isfinite(sh[t + "_lag"].to_numpy(float))
                corr["pooled"][key + "|spearman"] = round(float(
                    pd.Series(xs[ok]).rank().corr(pd.Series(sh[t + "_lag"].to_numpy(float)[ok]).rank())), 3)
                for y in YEARS:
                    q = sh[sh["year"] == y]
                    corr["by_year"][f"{y}|{key}"] = pearson_ci(q[s + "_l"].to_numpy(float),
                                                               q[t + "_lag"].to_numpy(float),
                                                               rho[s + "_l"], rho[t])
    corr["lag1_autocorr"] = {k: round(float(v), 3) for k, v in rho.items()}

    # ---------------- F. write ----------------------------------------------------
    OUT.mkdir(parents=True, exist_ok=True)
    daily_out = {}
    for y in YEARS:
        q = allday[allday["year"] == y]
        daily_out[str(y)] = [{
            "d": r_["date"].isoformat(), "i": int(r_["i"]), "s": bool(r_["in_season"]),
            "nf": rnd(r_["n_fires"], 0), "frp": rnd(r_["frp"], 0), "upw": rnd(r_["upw"], 0),
            "nfp": rnd(r_["n_fires_pk"], 0), "frpp": rnd(r_["frp_pk"], 0), "upwp": rnd(r_["upw_pk"], 0),
            "pm": rnd(r_["pm"]), "src": r_["pm_src"] or None, "base": rnd(r_["pm_base"]),
            "ratio": rnd(r_["pm_ratio"], 3),
            "net": rnd(r_["pm_net"]), "netn": rnd(r_["pm_net_n"], 0),
            "gzb": rnd(r_["pm_gzb"]), "gzbn": rnd(r_["pm_gzb_n"], 0),
            "ud": rnd(r_["u_d"], 2), "vd": rnd(r_["v_d"], 2), "up": rnd(r_["u_p"], 2),
            "vp": rnd(r_["v_p"], 2), "blh": rnd(r_["blh_d"], 0), "top": r_["top"]}
            for _, r_ in q.iterrows()]
    meta = {
        "synthetic": bool(a.synthetic),
        "generated": datetime.now(IST).strftime("%Y-%m-%d %H:%M IST"),
        "years": YEARS, "season": [f"{m:02d}-{d:02d}" for m, d in SEASON],
        "n_season_days": (season_range(2022)[1] - season_range(2022)[0]).days + 1,
        "product": a.product, "delhi": DELHI, "diwali": DIWALI, "cpcb_bands": CPCB_BANDS,
        "grid": [[float(pts.loc[i, "lon"]), float(pts.loc[i, "lat"])] for i in grid_pids],
        "fire_origin_xy": [70, 26], "fire_last_date": log["fire_last_date"],
        "params": {"static_days": STATIC_DAYS, "min_stations": MIN_STATIONS,
                   "min_coverage": MIN_COVERAGE, "baseline_days": BASELINE_DAYS,
                   "primary_pm_location": PRIMARY_PM_LOCATION},
        "lag1_autocorr": corr["lag1_autocorr"],
    }

    def dump(name, obj):
        (OUT / name).write_text(json.dumps(obj, separators=(",", ":"), allow_nan=False))
    dump("meta.json", meta)
    dump("daily.json", daily_out)
    dump("wind.json", {str(k): v for k, v in wind_out.items()})
    dump("corr.json", corr)
    for y, v in fire_out.items():
        dump(f"fires_{y}.json", v)
    allday.drop(columns=["top"]).to_csv(ROOT / "data_processed_daily.csv", index=False)
    write_summary(allday, log, corr, stations, a)


def rnd(v, k=1):
    """Round for JSON; NaN/None -> null."""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if not np.isfinite(f) else (int(round(f)) if k == 0 else round(f, k))


def write_summary(allday, log, corr, stations, a):
    """Human-readable data summary (row counts, ranges, gaps, lag correlations)."""
    L = [f"# Data summary{' (SYNTHETIC TEST DATA - NOT REAL)' if a.synthetic else ''}", ""]
    L.append(f"Generated {datetime.now(IST):%Y-%m-%d %H:%M} IST from `{a.raw}`; fire product "
             f"{a.product}. Season = 15 Sep-30 Nov (77 days).\n")
    L.append("## Processing counts")
    for k, v in log.items():
        L.append(f"- {k}: {v}")
    sea = allday[allday["in_season"]]
    L.append("\n## Per season")
    L.append("| Season | Fire days | India fires | India FRP (GW·day) | share heading to Delhi | "
             "Pakistan Punjab fires | Pakistan FRP (GW·day) | share heading to Delhi | "
             "PM2.5 days (primary) | mean PM2.5 | worst day | Delhi network days | wind days |")
    L.append("|" + "---|" * 13)
    for y in YEARS:
        q = sea[sea["year"] == y]
        fd = int(q["n_fires"].notna().sum())
        pm = q["pm"]
        worst = "-"
        if pm.notna().any():
            worst = f"{pm.max():.0f} ({q.loc[pm.idxmax(), 'date']})"
        sh = q["upw"].sum() / q["frp"].sum() if q["frp"].sum() else float("nan")
        shp = q["upw_pk"].sum() / q["frp_pk"].sum() if q["frp_pk"].sum() else float("nan")
        L.append(f"| {y} | {fd} | {int(q['n_fires'].sum()):,} | {q['frp'].sum()/1000:,.1f} | {sh:.0%} | "
                 f"{int(q['n_fires_pk'].sum()):,} | {q['frp_pk'].sum()/1000:,.1f} | {shp:.0%} | "
                 f"{int(pm.notna().sum())} | {pm.mean():.0f} | {worst} | "
                 f"{int(q['pm_net'].notna().sum())} | {int(q['u_d'].notna().sum())} |")

    L.append("\n## Primary PM2.5 series (US Embassy, measured days only) vs Delhi network mean")
    L.append("| Season | days | r | primary / network mean |\n|---|---|---|---|")
    for y in YEARS:
        q = allday[(allday["year"] == y) & (allday["pm_src"] == "E") & allday["pm_net"].notna()]
        if len(q) > 8:
            L.append(f"| {y} | {len(q)} | {np.corrcoef(q['pm'], q['pm_net'])[0,1]:.3f} | "
                     f"{q['pm'].mean()/q['pm_net'].mean():.2f} |")
        else:
            L.append(f"| {y} | {len(q)} | - | - |")

    labels = (("n_fires", "India fire count"), ("frp", "India total FRP"),
              ("upw", "India FRP x wind (10 m)"), ("upw100", "India FRP x wind (100 m)"),
              ("upw_pk", "Pakistan Punjab FRP x wind"), ("upw_all", "India + Pakistan FRP x wind"),
              ("n_all", "India + Pakistan fire count"))
    for t, lab in (("pm_anom", "log(PM2.5 / usual level), i.e. detrended"), ("pm_log", "log PM2.5 level")):
        L.append(f"\n## Lagged correlation, all seasons pooled, target: {lab}")
        L.append("Pearson r on log(1 + fire series) on day t vs the target on day t + lag "
                 "[naive 95% CI] (n).\n")
        L.append("| Series | " + " | ".join(f"lag {k}" for k in corr["lags"]) + " |")
        L.append("|---|" + "---|" * len(corr["lags"]))
        for s, sl in labels:
            cells = []
            for k in corr["lags"]:
                c = corr["pooled"][f"{s}|{t}|{k}"]
                cells.append("-" if not c else f"{c['r']:+.2f} [{c['lo']:+.2f},{c['hi']:+.2f}] ({c['n']})")
            L.append(f"| {sl} | " + " | ".join(cells) + " |")
        L.append("\nSpearman rank correlation for the same pairs (robustness check):\n")
        L.append("| Series | " + " | ".join(f"lag {k}" for k in corr["lags"]) + " |")
        L.append("|---|" + "---|" * len(corr["lags"]))
        for s, sl in labels:
            L.append(f"| {sl} | " + " | ".join(
                f"{corr['pooled'][f'{s}|{t}|{k}|spearman']:+.2f}" for k in corr["lags"]) + " |")
        L.append("\nAutocorrelation-adjusted 95% CI (effective n) for the Pearson table:\n")
        L.append("| Series | " + " | ".join(f"lag {k}" for k in corr["lags"]) + " |")
        L.append("|---|" + "---|" * len(corr["lags"]))
        for s, sl in labels:
            cells = []
            for k in corr["lags"]:
                c = corr["pooled"][f"{s}|{t}|{k}"]
                cells.append("-" if not c else f"[{c['lo_adj']:+.2f},{c['hi_adj']:+.2f}] (n_eff {c['neff']:.0f})")
            L.append(f"| {sl} | " + " | ".join(cells) + " |")

    for t, lab in (("pm_anom", "anomaly (log ratio)"), ("pm_log", "level (log)")):
        L.append(f"\n## By season, target PM2.5 {lab}: r at each lag")
        L.append("| Season | Series | " + " | ".join(f"lag {k}" for k in corr["lags"]) + " |")
        L.append("|---|---|" + "---|" * len(corr["lags"]))
        for y in YEARS:
            for s, sl in (("n_fires", "India count"), ("upw", "India x wind"), ("upw_all", "India+Pak x wind")):
                cells = []
                for k in corr["lags"]:
                    c = corr["by_year"].get(f"{y}|{s}|{t}|{k}")
                    cells.append("-" if not c else f"{c['r']:+.2f}")
                L.append(f"| {y} | {sl} | " + " | ".join(cells) + " |")

    # replication of the press comparison: same-day fire count vs PM2.5, 15 Sep - 23 Oct
    L.append("\n## Same-day India fire count vs PM2.5 level, 15 Sep-23 Oct (the press window, "
             "plain Pearson on raw values like the press figures)")
    L.append("| Season | r | n |\n|---|---|---|")
    for y in YEARS:
        q = allday[(allday["year"] == y) & (allday["date"] >= date(y, 9, 15)) &
                   (allday["date"] <= date(y, 10, 23))]
        c = pearson_ci(q["n_fires"].to_numpy(float), q["pm"].to_numpy(float))
        L.append(f"| {y} | {c['r']:+.2f} | {c['n']} |" if c else f"| {y} | - | - |")
    L.append(f"\nLag-1 autocorrelations used for n_eff: {corr['lag1_autocorr']}")

    L.append("\n## PM2.5 stations used")
    for s in stations:
        L.append(f"- {s['city']}: {s['location_name']} (OpenAQ {s['location_id']}, {s['provider']})"
                 + (" PRIMARY SERIES" if s.get("primary") else ""))
    (ROOT / "data_summary.md").write_text("\n".join(L))
    print("\n".join(L[:120]))


if __name__ == "__main__":
    main()
