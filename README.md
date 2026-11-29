# Whose smoke is it? Crop fires upwind of Delhi and its autumn PM2.5, 2022–2026

CS7DS4 / CSU44065 Data Visualization, Assignment 3 · Sankalp Jain (25370816)

A one-page, linked, interactive visualisation (D3.js v7). It asks how much of Delhi's autumn
smog lines up with crop-residue fires once **wind direction** and **delay** are taken into
account. It covers India's Punjab, Haryana and the Delhi NCR, plus Pakistan's Punjab, which
lies upwind.

- **A. Map**: the selected day's satellite fire detections (size = fire radiative power;
  colour = whether that day's wind was carrying the smoke towards Delhi), daily wind arrows,
  and Delhi. A day slider, ▶ animation and the ← → keys move through the season.
- **B. Season calendar**: rows = seasons 2022–2026, columns = days 15 Sep–30 Nov.
  - Stacked bars show fire power: India → Delhi (dark orange), Pakistan → Delhi (light orange), the rest (grey).
  - Cells show Delhi's daily PM2.5 in CPCB categories. ◆ marks Diwali; • marks a day estimated from the CPCB network.
- **C. Lag analysis**: a scatterplot of fire power on day *t* against Delhi's PM2.5 on day
  *t + n* (log scales), and a correlogram of *r* for n = 0–5 days for three fire series. Brushing
  the scatter outlines the same days in B.

Live page: `https://jsankalp715.github.io/whose-smoke/` (after deploying, see below).

## What the data show (run of 26 Nov 2026; `report_numbers.txt` has every figure)

- Fire detections in India's study region fell 89 % from 2022 to 2025 (53,227 to 5,702).
  Delhi's season-mean PM2.5 did not fall: 111 µg/m³ in 2022, 126 in 2025.
- Once the seasonal rise is removed, the day-to-day link is weak. Pooled r = 0.29 for India's
  wind-weighted fire power one day later, against at most 0.20 for fire counts (same day). The
  best delay is 0–1 days in every season.
- In 2025 and 2026, Pakistan's Punjab sent more fire power towards Delhi than India's study region.

## Folder layout

```
data_raw/                  raw downloads (the dataset)
  firms/  openaq/  openmeteo/
  boundaries/              region_districts.geojson, pakistan_punjab.geojson
                           (source/ is not in git: see "Boundaries")
scripts/
  00_boundaries.py         map outlines; India's study-region districts; Pakistan's provinces
  01_download.py           downloads FIRMS, OpenAQ and Open-Meteo (two free keys)
  02_preprocess.py         every processing step -> site/data/*.json, data_summary.md,
                           data_processed_daily.csv
  03_report_numbers.py     recomputes every number quoted in the report -> report_numbers.txt
  04_check_colourblind.py  simulates colour-vision deficiency on a screenshot
  99_make_synthetic_raw.py synthetic test data (NOT real) with a planted 2-day lag
  requirements.txt
site/                      the finished visualisation (static; this is what GitHub Pages serves)
  index.html  style.css  main.js  lib/d3.v7.min.js  lib/fonts/  data/*.json
data_summary.md            row counts, gaps, filters and lag correlations from the last run
data_processed_daily.csv   one row per season-day: every derived attribute
report_numbers.txt         the figures used in the report, recomputed independently
```

## Data notes (read before quoting numbers)

- **Delhi PM2.5 = US Embassy monitor.** OpenAQ holds no CPCB/DPCC data between
  1 Nov 2022 and Feb 2025. The US Embassy reference monitor (Chanakyapuri, via AirNow) is the
  only Delhi monitor with all five seasons.
  - Where both exist, it tracks the CPCB network mean closely (r = 0.96, 0.99 and 0.98 in 2022, 2025 and 2026), but at 0.80–1.12 times its level.
  - Its gaps are filled from the network mean scaled by that season's ratio: 10 days in 2025, 22 in 2026 (the 25 Sep–12 Oct 2026 outage). They are marked • on the page.
- **One fire sensor for all years**: VIIRS on NOAA-20. Adding S-NPP or NOAA-21 would make later years look busier simply because there are more satellites.
- **Detections are not "fire events".** Official counts in the press use a different protocol, so the two kinds of number are not comparable.
- **Pakistan's Punjab** is covered east of 71 °E (most of its rice belt), so its share is a lower bound.
- **2026 is incomplete.** Fires and PM2.5 run to 24 Nov and ERA5 wind to about 20 Nov.

## Refreshing 2026 after 5 December (do this before submitting)

```
python scripts/01_download.py --years 2026 --force --firms-key KEY --openaq-key KEY
python scripts/02_preprocess.py
python scripts/03_report_numbers.py > report_numbers.txt
```

The page's subtitle and annotations recompute themselves. Then check the report against
the new `report_numbers.txt`: lines marked 2026, and any pooled figure.

## Getting the data from scratch

1. **NASA FIRMS MAP_KEY**: <https://firms.modaps.eosdis.nasa.gov/api/map_key/>. The key arrives by email.
2. **OpenAQ API key**: register at <https://explore.openaq.org/register> and copy the key from your account page.
3. With Python 3.10+, from this folder:
   ```
   pip install -r scripts/requirements.txt
   python scripts/01_download.py --firms-key YOUR_FIRMS_KEY --openaq-key YOUR_OPENAQ_KEY
   ```
   It takes 10–20 minutes. If a connection drops it retries; if it stops, run it again and it resumes.

**Boundaries.** The processed boundary files are already in `data_raw/boundaries/`, so this step is
only needed to rebuild them. `INDIA_STATES.geojson` and `ne_10m_admin1_pakistan.geojson` are in
`data_raw/boundaries/source/`; the Pakistan file is Natural Earth's
`ne_10m_admin_1_states_provinces.geojson` filtered to `adm0_a3 == "PAK"`. The 77 MB
`INDIA_DISTRICTS.geojson` is too big for git: download it from
<https://github.com/datta07/INDIAN-SHAPEFILES> (`INDIA/` folder) into the same place. Then run
`python scripts/00_boundaries.py`.

## Running locally and deploying

Browsers block `fetch` from `file://`, so serve the folder:
```
cd site
python -m http.server 8000        # then open http://localhost:8000
```

**GitHub Pages** (the workflow in `.github/workflows/pages.yml` publishes `site/`):
1. Create a public repository `whose-smoke` under `jsankalp715`.
2. Push this folder to its `main` branch.
3. Go to *Settings → Pages → Build and deployment → Source* and choose **GitHub Actions**. The workflow then runs on every push, and you can watch it under the *Actions* tab.
4. The page appears at `https://jsankalp715.github.io/whose-smoke/` within a minute or two.

## Processing steps (full detail in the script docstrings)

1. **Fires.**
   - Merge science-quality and near-real-time files, and convert UTC to Indian Standard Time.
   - Drop low-confidence and non-vegetation detections.
   - Drop static industrial sources: the same 400 m cell burning on 15 or more days in a season (17 cells, 352 detections).
2. **Origin** by point-in-polygon: India's study region (Punjab, Haryana, Chandigarh, Delhi and the NCR districts of UP and Rajasthan), Pakistan's Punjab, or context only.
3. **Upwind weight** w = max(0, cos θ), where θ is the angle between the direction that day's vector-mean 10 m wind blows to (nearest ERA5 grid point) and the bearing from the fire to Delhi. The daily index is Σ FRP × w.
4. **PM2.5.**
   - Reference monitors only, with at least 75 % hourly coverage and 0 < value ≤ 1000.
   - Duplicate OpenAQ feeds of the same site are merged.
   - The primary series is gap-filled as described in the data notes.
5. **Anomaly** = PM2.5 ÷ its centred 15-day median. Lags run from 0 to 5 days.
   - Pearson r is computed on log(1 + fire series) and log(anomaly), exactly what the scatterplot shows.
   - The 95 % intervals use an effective sample size that allows for lag-1 autocorrelation (Bretherton et al. 1999).
   - The page recomputes all of this live for the seasons selected.

## Checks

- **Method check on synthetic data.** Run `python scripts/99_make_synthetic_raw.py`, then `python scripts/02_preprocess.py --raw data_raw_synthetic --synthetic`, ideally in a copy of the repo because it overwrites `site/data`.
  - The planted 2-day lag is recovered: wind-weighted r = 0.36 at lag 2, against about 0.1 for counts.
  - The page shows a red SYNTHETIC banner. Re-run `02_preprocess.py` afterwards to restore the real data.
- **Colour-blind check:** `python scripts/04_check_colourblind.py screenshot.png out`.
- **Report numbers:** `python scripts/03_report_numbers.py` recomputes the statistics independently of the pipeline.

## Licences and credits

D3.js (ISC). Source Sans 3 (SIL OFL; `site/lib/fonts/OFL.txt`).

Data:
- NASA FIRMS (LANCE/EOSDIS; free use with acknowledgement).
- OpenAQ (licences per provider: CPCB/DPCC/UPPCB; US Department of State AirNow).
- ERA5 via Open-Meteo (CC BY 4.0).
- Boundaries: datta07/INDIAN-SHAPEFILES (no licence stated; cited) and Natural Earth (public domain).
