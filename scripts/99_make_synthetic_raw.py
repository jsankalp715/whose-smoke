"""
99_make_synthetic_raw.py  -  SYNTHETIC test fixture. NOT REAL DATA.

Writes data_raw_synthetic/ in exactly the formats 01_download.py produces, so the
pipeline and the website can be built and tested before the real downloads arrive.

It also validates the method: PM2.5 here is generated with a *planted* response to
upwind fires 2 days later, plus a seasonal rise, stagnation (low boundary layer),
Diwali spikes and noise. If 02_preprocess.py works, its lag correlogram should peak at
lag 2 for the upwind index, and the plain fire count should look weaker.

It also plants two static industrial hot spots and some fires across the border in
Pakistan, to check that the static-source and study-region filters remove them.

Run:  python scripts/99_make_synthetic_raw.py
      python scripts/02_preprocess.py --raw data_raw_synthetic --synthetic
"""
import importlib.util
import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data_raw_synthetic"
rng = np.random.default_rng(42)

# reuse the download script's constants (grid, windows) so formats match exactly
spec = importlib.util.spec_from_file_location("dl", ROOT / "scripts" / "01_download.py")
dl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dl)

LAST_DAY = date(2026, 11, 24)                     # 2026 season incomplete, like reality
DELHI = (28.6139, 77.2090)
YEAR_SCALE = {2022: 1.0, 2023: 0.65, 2024: 0.4, 2025: 0.3, 2026: 0.25}
PEAK_DAY = {2022: 47, 2023: 44, 2024: 49, 2025: 42, 2026: 46}   # days after 15 Sep
DIWALI = {2022: "2022-10-24", 2023: "2023-11-12", 2024: "2024-10-31",
          2025: "2025-10-20", 2026: "2026-11-08"}
BURN_WEIGHT = {   # relative burning intensity by district (made up, roughly realistic)
    "Sangrur": 10, "Firozpur": 8, "Bathinda": 6, "Moga": 6, "Tarn Taran": 6, "Patiala": 6,
    "Barnala": 5, "Mansa": 5, "Sri Muktsar Sahib": 5, "Ludhiana": 5, "Faridkot": 4,
    "Fazilka": 4, "Amritsar": 4, "Kapurthala": 3, "Jalandhar": 3, "Fatehgarh Sahib": 3,
    "Maler Kotla": 3, "Gurdaspur": 2, "Fatehabad": 4, "Kaithal": 4, "Jind": 3, "Sirsa": 3,
    "Kurukshetra": 3, "Karnal": 2, "Hisar": 2, "Ambala": 1}
STATIC = [(29.4700, 76.8800), (30.1300, 75.0100)]                # fake refinery flares
LAHORE = (31.45, 74.25)


def random_points_in(poly, n):
    """Rejection-sample n points inside a polygon."""
    minx, miny, maxx, maxy = poly.bounds
    out = []
    while len(out) < n:
        xs = rng.uniform(minx, maxx, n * 3)
        ys = rng.uniform(miny, maxy, n * 3)
        ok = shapely.contains_xy(poly, xs, ys)
        out += list(zip(xs[ok], ys[ok]))
    return np.array(out[:n])


def bearing(lat1, lon1, lat2, lon2):
    p1, p2, dl_ = np.radians(lat1), np.radians(lat2), np.radians(lon2 - lon1)
    x = np.sin(dl_) * np.cos(p2)
    y = np.cos(p1) * np.sin(p2) - np.sin(p1) * np.cos(p2) * np.cos(dl_)
    return (np.degrees(np.arctan2(x, y)) + 360) % 360


def main():
    districts = json.loads((ROOT / "data_raw/boundaries/region_districts.geojson").read_text())
    polys = {f["properties"]["district"]: shape(f["geometry"]) for f in districts["features"]}
    names = list(BURN_WEIGHT)
    probs = np.array([BURN_WEIGHT[n] for n in names], float)
    probs /= probs.sum()
    # pre-sample a pool of farm locations per district (fires recur near the same farms)
    pool = {n: random_points_in(polys[n], 4000) for n in names}

    for sub in ("firms", "openaq", "openmeteo"):
        (OUT / sub).mkdir(parents=True, exist_ok=True)
    pm_rows = []
    # 35 Delhi + 4 Ghaziabad synthetic stations
    delhi_poly = shapely.union_all([g for n, g in polys.items() if n in
                                    ("Central", "East", "New Delhi", "North", "North East",
                                     "North West", "Shahadara", "South", "South East",
                                     "South West", "West")])
    st_xy = np.vstack([random_points_in(delhi_poly, 35), random_points_in(polys["Ghaziabad"], 4)])
    stations = [{"id": 900000 + k, "name": f"SYNTH station {k:02d}", "lon": x, "lat": y,
                 "bias": rng.uniform(0.8, 1.3)} for k, (x, y) in enumerate(st_xy)]

    for year in dl.YEARS:
        d0, d1 = date(year, 9, 1), min(date(year, 12, 15), LAST_DAY)
        days = pd.date_range(d0, d1).date
        nd = len(days)
        s0 = date(year, 9, 15)
        t = np.array([(d - s0).days for d in days])            # day index rel. to 15 Sep

        # ---------------- weather: one daily wind regime + local noise -------------
        dirs = np.empty(nd)
        dirs[0] = 300
        for k in range(1, nd):                                 # AR(1) wandering direction
            target = 305 if rng.random() > 0.25 else 110       # mostly NW, sometimes E/SE
            dirs[k] = (0.7 * dirs[k - 1] + 0.3 * target + rng.normal(0, 35)) % 360
        speed = np.clip(rng.gamma(4, 0.6, nd), 0.5, 6)
        blh_max = 2200 - 1200 * np.clip(t / 75, 0, 1) + rng.normal(0, 200, nd)
        meteo = []
        hours = pd.date_range(d0, d1 + timedelta(days=1), freq="h", inclusive="left")
        hod = hours.hour.to_numpy()
        di = np.repeat(np.arange(nd), 24)
        for (lat, lon), pname in zip(
                [(la, lo) for la in dl.GRID_LATS for lo in dl.GRID_LONS] + list(dl.NAMED_POINTS.values()),
                [f"grid {la},{lo}" for la in dl.GRID_LATS for lo in dl.GRID_LONS] + list(dl.NAMED_POINTS)):
            dd = (dirs[di] + rng.normal(0, 20, len(di))) % 360
            ss = np.clip(speed[di] * (0.6 + 0.6 * np.sin((hod - 6) / 24 * 2 * np.pi) ** 2)
                         + rng.normal(0, 0.3, len(di)), 0.1, None)
            blh = np.clip(100 + (blh_max[di] - 100) * np.clip(np.sin((hod - 7) / 11 * np.pi), 0, None),
                          60, None)
            meteo.append({"latitude": lat, "longitude": lon, "point_name": pname,
                          "hourly": {"time": [h.strftime("%Y-%m-%dT%H:%M") for h in hours],
                                     "wind_speed_10m": np.round(ss, 2).tolist(),
                                     "wind_direction_10m": np.round(dd).tolist(),
                                     "wind_speed_100m": np.round(ss * 1.6, 2).tolist(),
                                     "wind_direction_100m": np.round((dd + 10) % 360).tolist(),
                                     "boundary_layer_height": np.round(blh).tolist()}})
        (OUT / "openmeteo" / f"era5_{year}.json").write_text(json.dumps(meteo))

        # ---------------- fires ------------------------------------------------------
        recs, upw = [], np.zeros(nd)
        blows_to = (dirs + 180) % 360
        for k, d in enumerate(days):
            if not (date(year, 9, 15) <= d <= date(year, 11, 30)) or d > LAST_DAY:
                continue
            lam = 1900 * YEAR_SCALE[year] * math.exp(-0.5 * ((t[k] - PEAK_DAY[year]) / 11) ** 2)
            n = rng.poisson(lam * rng.lognormal(0, 0.35))
            dist = rng.choice(len(names), n, p=probs)
            for j in range(n):
                lon, lat = pool[names[dist[j]]][rng.integers(4000)] + rng.normal(0, 0.003, 2)
                frp = float(np.round(rng.lognormal(1.8, 0.8), 1))
                w = max(0.0, math.cos(math.radians(blows_to[k] - bearing(lat, lon, *DELHI))))
                upw[k] += frp * w
                recs.append((lat, lon, d, "0815" if rng.random() < 0.8 else "2010", frp,
                             rng.choice(["n", "h", "l"], p=[0.7, 0.2, 0.1])))
            for (la, lo) in STATIC:                            # static flare, every day
                recs.append((la, lo, d, "0815", 25.0, "h"))
            for _ in range(rng.poisson(lam * 0.15)):             # across the border
                recs.append((LAHORE[0] + rng.normal(0, 0.3), LAHORE[1] + rng.normal(0, 0.3), d,
                             "0815", float(np.round(rng.lognormal(1.8, 0.8), 1)), "n"))
        fr = pd.DataFrame(recs, columns=["latitude", "longitude", "date", "acq_time", "frp", "confidence"])
        fr["latitude"], fr["longitude"] = fr["latitude"].round(5), fr["longitude"].round(5)
        fr["bright_ti4"], fr["scan"], fr["track"] = 330.0, 0.4, 0.37
        fr["acq_date"] = fr["date"].astype(str)
        fr["satellite"], fr["instrument"], fr["version"] = "N20", "VIIRS", "2.0SP"
        fr["bright_ti5"], fr["daynight"] = 295.0, np.where(fr["acq_time"] == "0815", "D", "N")
        fr["type"] = 0
        cols = ["latitude", "longitude", "bright_ti4", "scan", "track", "acq_date", "acq_time",
                "satellite", "instrument", "confidence", "version", "bright_ti5", "frp",
                "daynight", "type"]
        for c0 in pd.date_range(date(year, 9, 15), date(year, 11, 30), freq="5D").date:
            part = fr[(fr["date"] >= c0) & (fr["date"] < c0 + timedelta(days=5))]
            part[cols].to_csv(OUT / "firms" / f"VIIRS_NOAA20_SP_{c0}.csv", index=False)

        # ---------------- PM2.5: season + stagnation + lag-2 fires + Diwali ---------
        season = 55 + 170 / (1 + np.exp(-(t - 42) / 7))
        blh_mean = blh_max * 0.45
        stagn = (700 / np.clip(blh_mean, 200, None)) ** 0.35
        fire = np.zeros(nd)
        fire[2:] = 0.018 * upw[:-2]                              # planted 2-day lag
        dw = date.fromisoformat(DIWALI[year])
        diwali = np.array([110 if d == dw + timedelta(days=1) else 45 if d == dw else 0 for d in days])
        city = (season * stagn + fire + diwali) * rng.lognormal(0, 0.12, nd)
        for s in stations:
            for k, d in enumerate(days):
                if rng.random() < 0.06:                          # station outage
                    continue
                cov = float(rng.choice([100, 96, 92, 88, 70, 50], p=[.5, .2, .12, .1, .05, .03]))
                v = city[k] * s["bias"] * rng.lognormal(0, 0.1)
                pm_rows.append([s["id"], s["name"], "SYNTHETIC", True, round(s["lat"], 5),
                                round(s["lon"], 5), s["id"] + 1, d.isoformat(), round(v, 1),
                                round(v * 0.97, 1), round(v * 0.5, 1), round(v * 1.7, 1),
                                round(24 * cov / 100), 24, cov])

    pd.DataFrame(pm_rows, columns=[
        "location_id", "location_name", "provider", "is_monitor", "lat", "lon", "sensor_id",
        "date", "pm25_mean", "pm25_median", "pm25_min", "pm25_max", "hours_observed",
        "hours_expected", "pct_coverage"]).to_csv(OUT / "openaq" / "pm25_daily.csv", index=False)
    (OUT / "openaq" / "locations.json").write_text(json.dumps(
        [{"id": s["id"], "name": s["name"], "isMonitor": True} for s in stations]))
    (OUT / "README.txt").write_text("SYNTHETIC TEST DATA generated by scripts/99_make_synthetic_raw.py."
                                    " NOT REAL. Planted fire->PM2.5 lag = 2 days.\n")
    print("synthetic raw data written to", OUT)


if __name__ == "__main__":
    main()
