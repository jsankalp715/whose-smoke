"""
01_download.py  -  Download all raw data for "Whose smoke is it?".

Three sources, all free:
  1. NASA FIRMS active fires (VIIRS NOAA-20 + VIIRS S-NPP, optional MODIS)
       needs a free MAP_KEY: https://firms.modaps.eosdis.nasa.gov/api/map_key/
  2. OpenAQ v3 daily PM2.5 for every reference monitor in Delhi + Ghaziabad (+ rest of
     the box: Noida, Gurugram, Faridabad come for free and are kept as context)
       needs a free API key: https://explore.openaq.org/register  (then Account -> API Key)
  3. Open-Meteo historical (ERA5) hourly wind at 10 m and 100 m + boundary-layer height
     on a 6 x 6 grid (1 degree) over the region, plus Delhi and Sangrur (central Punjab)
       no key needed

Usage (from the repo root):
    pip install -r scripts/requirements.txt
    python scripts/01_download.py --firms-key YOUR_MAP_KEY --openaq-key YOUR_OPENAQ_KEY
  or set environment variables FIRMS_MAP_KEY and OPENAQ_API_KEY and run without flags.
  Re-run any time: files that already exist are skipped, so an interrupted run resumes.
  Use --only firms / openaq / meteo to fetch one source, --years 2026 to refresh one year,
  --force to re-download files that already exist (do this for 2026 after 5 Dec).

Output (everything under data_raw/):
    firms/<SOURCE>_<YYYY-MM-DD>.csv      one file per 5-day request (FIRMS limit is 5 days)
    firms/availability.csv               which dates each FIRMS product covers
    openaq/locations.json                station metadata (raw API response)
    openaq/pm25_daily.csv                one row per station-day
    openmeteo/era5_<YYYY>.json           raw API response, one per season

Runtime: about 10 minutes, dominated by OpenAQ's 60-requests-per-minute limit.
"""
import argparse
import csv
import io
import json
import os
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data_raw"
YEARS = [2022, 2023, 2024, 2025, 2026]

# Fire season studied (inclusive). Air-quality and weather are fetched for a wider
# window (1 Sep - 15 Dec) so that rolling baselines and +5-day lags have data at the edges.
SEASON = ((9, 15), (11, 30))
WIDE = ((9, 1), (12, 15))

# Fire download box: west, south, east, north. Wider than the map (00_boundaries.py) on
# purpose: it also covers the rice belt of Pakistan's Punjab (Lahore, Gujranwala, Sheikhupura,
# Kasur, Okara, Faisalabad), which is upwind of Delhi in north-westerly flow. Those fires are
# kept separately so their share can be shown and tested, not silently mixed in.
BBOX = (71.0, 26.5, 78.7, 33.0)
# Box around Delhi NCT + Ghaziabad (+ Noida/Gurugram/Faridabad edges) for OpenAQ
AQ_BBOX = (76.80, 28.38, 77.70, 28.95)

# Wind grid (ERA5 is 0.25 deg; Open-Meteo snaps each point to the nearest cell)
GRID_LATS = [27.5, 28.5, 29.5, 30.5, 31.5, 32.5]
GRID_LONS = [72.5, 73.5, 74.5, 75.5, 76.5, 77.5]
NAMED_POINTS = {"Delhi": (28.61, 77.21), "Sangrur (central Punjab)": (30.25, 75.84)}

FIRMS_BASE = "https://firms.modaps.eosdis.nasa.gov/api"
OPENAQ_BASE = "https://api.openaq.org/v3"
METEO_URL = "https://archive-api.open-meteo.com/v1/archive"

TODAY = date.today()
session = requests.Session()


def season_dates(year, window=SEASON):
    """First and last date of the window in a given year, never later than today."""
    (m0, d0), (m1, d1) = window
    start, end = date(year, m0, d0), date(year, m1, d1)
    return start, min(end, TODAY)


def get(url, headers=None, params=None, tries=5):
    """GET with retries and polite back-off on rate limits / server errors."""
    for attempt in range(tries):
        try:
            r = session.get(url, headers=headers, params=params, timeout=120)
        except requests.exceptions.RequestException as e:   # dropped connection: wait, retry
            print(f"    connection problem ({type(e).__name__}), retrying in {10 * (attempt + 1)}s")
            time.sleep(10 * (attempt + 1))
            continue
        if r.status_code == 429:                       # rate-limited: wait and retry
            wait = int(r.headers.get("x-ratelimit-reset", 30)) + 2
            print(f"    rate limited, sleeping {wait}s")
            time.sleep(wait)
            continue
        if r.status_code >= 500:                       # transient server error
            time.sleep(5 * (attempt + 1))
            continue
        return r
    raise SystemExit(f"  ! gave up on {url} after {tries} tries - just run the script again")


# ----------------------------------------------------------------------------------
# 1. NASA FIRMS
# ----------------------------------------------------------------------------------
def firms_availability(key):
    """Return {product: (min_date, max_date)} from FIRMS' data-availability service."""
    r = get(f"{FIRMS_BASE}/data_availability/csv/{key}/ALL")
    text = r.text.strip()
    (RAW / "firms").mkdir(parents=True, exist_ok=True)
    (RAW / "firms" / "availability.csv").write_text(text)
    out = {}
    try:
        rows = list(csv.DictReader(io.StringIO(text)))
        for row in rows:
            k = {c.lower(): v for c, v in row.items()}
            pid = k.get("data_id") or k.get("source") or list(k.values())[0]
            mn = next(v for c, v in k.items() if "min" in c)
            mx = next(v for c, v in k.items() if "max" in c)
            out[pid] = (date.fromisoformat(mn[:10]), date.fromisoformat(mx[:10]))
    except Exception:
        print("  ! could not parse availability response; will try SP then NRT. Response was:")
        print("   ", text[:300])
    return out


def download_firms(key, years, products, force):
    print("== FIRMS ==")
    if not key:
        sys.exit("  FIRMS MAP_KEY missing: pass --firms-key or set FIRMS_MAP_KEY")
    avail = firms_availability(key)
    print("  availability:", {k: (str(a), str(b)) for k, (a, b) in avail.items()
                              if any(p in k for p in products)})
    area = ",".join(str(v) for v in BBOX)
    for prod in products:                                  # e.g. "VIIRS_NOAA20"
        sp_end = avail.get(f"{prod}_SP", (None, date(1900, 1, 1)))[1]
        for y in years:
            start, end = season_dates(y)
            d = start
            while d <= end:
                chunk_end = min(d + timedelta(days=4), end)
                ndays = (chunk_end - d).days + 1
                # Science-quality (SP) where it exists, near-real-time (NRT) after that.
                # A chunk straddling the switch gets both; duplicates are removed later.
                sources = ([f"{prod}_SP"] if chunk_end <= sp_end else
                           [f"{prod}_NRT"] if d > sp_end else [f"{prod}_SP", f"{prod}_NRT"])
                if not avail:                              # availability unknown
                    sources = [f"{prod}_SP", f"{prod}_NRT"]
                for src in sources:
                    out = RAW / "firms" / f"{src}_{d.isoformat()}.csv"
                    if out.exists() and not force:
                        continue
                    url = f"{FIRMS_BASE}/area/csv/{key}/{src}/{area}/{ndays}/{d.isoformat()}"
                    r = get(url)
                    body = r.text
                    if not body.startswith("latitude"):     # FIRMS returns errors as text
                        print(f"  ! {src} {d}: {body[:120]!r}")
                        continue
                    out.write_text(body)
                    n = body.count("\n") - 1
                    print(f"  {src} {d} +{ndays}d: {n} detections")
                    time.sleep(0.5)
                d = chunk_end + timedelta(days=1)


# ----------------------------------------------------------------------------------
# 2. OpenAQ (PM2.5)
# ----------------------------------------------------------------------------------
def download_openaq(key, years, force):
    print("== OpenAQ ==")
    if not key:
        sys.exit("  OpenAQ key missing: pass --openaq-key or set OPENAQ_API_KEY")
    hdr = {"X-API-Key": key}
    folder = RAW / "openaq"
    folder.mkdir(parents=True, exist_ok=True)

    # 2a. every location in the box (any parameter); we filter to PM2.5 sensors locally
    r = get(f"{OPENAQ_BASE}/locations", headers=hdr,
            params={"bbox": ",".join(map(str, AQ_BBOX)), "limit": 1000})
    if r.status_code != 200:
        sys.exit(f"  OpenAQ locations failed: HTTP {r.status_code} {r.text[:200]}")
    locs = r.json()["results"]
    (folder / "locations.json").write_text(json.dumps(locs, indent=1))

    sensors = []
    for loc in locs:
        last = ((loc.get("datetimeLast") or {}).get("utc") or "")[:10]
        if last and last < f"{min(years)}-09-01":          # station closed before study
            continue
        for s in loc.get("sensors", []):
            if s["parameter"]["name"] == "pm25":
                sensors.append((loc, s))
    print(f"  {len(locs)} locations in box, {len(sensors)} PM2.5 sensors active since "
          f"{min(years)} (reference monitors: "
          f"{sum(1 for l, _ in sensors if l.get('isMonitor'))})")

    # 2b. daily aggregates per sensor per season (<=106 days -> one page each)
    out = folder / "pm25_daily.csv"
    done = set()
    if out.exists() and not force:
        with out.open() as f:
            done = {(row["sensor_id"], row["date"][:4]) for row in csv.DictReader(f)}
    new_file = not out.exists() or force
    with out.open("w" if new_file else "a", newline="") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["location_id", "location_name", "provider", "is_monitor", "lat", "lon",
                        "sensor_id", "date", "pm25_mean", "pm25_median", "pm25_min",
                        "pm25_max", "hours_observed", "hours_expected", "pct_coverage"])
        for i, (loc, s) in enumerate(sensors, 1):
            for y in years:
                if (str(s["id"]), str(y)) in done:
                    continue
                d0, d1 = season_dates(y, WIDE)
                r = get(f"{OPENAQ_BASE}/sensors/{s['id']}/days", headers=hdr,
                        params={"date_from": d0.isoformat(), "date_to": d1.isoformat(),
                                "limit": 1000})
                time.sleep(1.1)                            # 60 requests / minute limit
                if r.status_code != 200:
                    print(f"  ! sensor {s['id']} {y}: HTTP {r.status_code}")
                    continue
                res = r.json().get("results", [])
                for m in res:
                    per = (m.get("period") or {}).get("datetimeFrom") or {}
                    summ = m.get("summary") or {}
                    cov = m.get("coverage") or {}
                    w.writerow([loc["id"], loc.get("name"), (loc.get("provider") or {}).get("name"),
                                loc.get("isMonitor"), loc["coordinates"]["latitude"],
                                loc["coordinates"]["longitude"], s["id"],
                                (per.get("local") or per.get("utc") or "")[:10], m.get("value"),
                                summ.get("median"), summ.get("min"), summ.get("max"),
                                cov.get("observedCount"), cov.get("expectedCount"),
                                cov.get("percentCoverage")])
                print(f"  [{i}/{len(sensors)}] {loc.get('name')} {y}: {len(res)} days")
            f.flush()


# ----------------------------------------------------------------------------------
# 3. Open-Meteo (ERA5)
# ----------------------------------------------------------------------------------
def download_meteo(years, force):
    print("== Open-Meteo ERA5 ==")
    folder = RAW / "openmeteo"
    folder.mkdir(parents=True, exist_ok=True)
    pts = [(la, lo) for la in GRID_LATS for lo in GRID_LONS] + list(NAMED_POINTS.values())
    names = [f"grid {la},{lo}" for la in GRID_LATS for lo in GRID_LONS] + list(NAMED_POINTS)
    hourly = ["wind_speed_10m", "wind_direction_10m", "wind_speed_100m",
              "wind_direction_100m", "boundary_layer_height"]
    for y in years:
        out = folder / f"era5_{y}.json"
        if out.exists() and not force:
            continue
        d0, d1 = season_dates(y, WIDE)
        d1 = min(d1, TODAY - timedelta(days=2))
        params = {"latitude": ",".join(str(p[0]) for p in pts),
                  "longitude": ",".join(str(p[1]) for p in pts),
                  "start_date": d0.isoformat(), "end_date": d1.isoformat(),
                  "hourly": ",".join(hourly), "models": "era5",
                  "wind_speed_unit": "ms", "timezone": "Asia/Kolkata"}
        r = get(METEO_URL, params=params)
        if r.status_code == 400 and "boundary_layer_height" in r.text:
            print("  ! boundary_layer_height not offered; retrying without it")
            params["hourly"] = ",".join(hourly[:-1])
            r = get(METEO_URL, params=params)
        if r.status_code != 200:
            print(f"  ! {y}: HTTP {r.status_code} {r.text[:200]}")
            continue
        data = r.json()
        data = data if isinstance(data, list) else [data]
        for d, n in zip(data, names):                     # label each location
            d["point_name"] = n
        out.write_text(json.dumps(data))
        print(f"  {y}: {len(data)} points, {d0} -> {d1}")
        time.sleep(2)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--firms-key", default=os.environ.get("FIRMS_MAP_KEY"))
    ap.add_argument("--openaq-key", default=os.environ.get("OPENAQ_API_KEY"))
    ap.add_argument("--years", nargs="*", type=int, default=YEARS)
    ap.add_argument("--only", choices=["firms", "openaq", "meteo"])
    ap.add_argument("--modis", action="store_true", help="also fetch MODIS (Terra+Aqua)")
    ap.add_argument("--force", action="store_true", help="re-download existing files")
    a = ap.parse_args()

    products = ["VIIRS_NOAA20", "VIIRS_SNPP"] + (["MODIS"] if a.modis else [])
    if a.only in (None, "meteo"):
        download_meteo(a.years, a.force)
    if a.only in (None, "firms"):
        download_firms(a.firms_key, a.years, products, a.force)
    if a.only in (None, "openaq"):
        download_openaq(a.openaq_key, a.years, a.force)
    print("\nDone. Zip the data_raw/firms, data_raw/openaq and data_raw/openmeteo folders "
          "and upload the zip.")


if __name__ == "__main__":
    main()
