"""
03_report_numbers.py  -  Every number quoted in the report, recomputed from the data.

Run after 02_preprocess.py. It prints each figure with a short label so the report can be
checked (or updated after the 2026 season is re-downloaded in December) line by line.
It recomputes the statistics independently from data_processed_daily.csv instead of
re-reading corr.json, so it also cross-checks the pipeline.

Usage: python scripts/03_report_numbers.py  > report_numbers.txt
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
YEARS = [2022, 2023, 2024, 2025, 2026]
x = pd.read_csv(ROOT / "data_processed_daily.csv", parse_dates=["date"])
s = x[x["in_season"]].copy()


def r_ci(a, b, ra=None, rb=None):
    m = np.isfinite(a) & np.isfinite(b)
    n = int(m.sum())
    r = float(np.corrcoef(a[m], b[m])[0, 1])
    out = dict(r=r, n=n)
    if ra is not None:
        k = ra * rb
        neff = n * (1 - k) / (1 + k)
        z, se = math.atanh(r), 1 / math.sqrt(neff - 3)
        out.update(neff=neff, lo=math.tanh(z - 1.96 * se), hi=math.tanh(z + 1.96 * se))
    return out


def lag1(col):
    vals = []
    for y in YEARS:
        v = s[s["year"] == y][col].to_numpy(float)
        a, b = v[:-1], v[1:]
        m = np.isfinite(a) & np.isfinite(b)
        vals.append(np.corrcoef(a[m], b[m])[0, 1])
    return float(np.mean(vals))


print("== Raw data volume")
firms = sum(len(pd.read_csv(f)) for f in (ROOT / "data_raw/firms").glob("VIIRS_NOAA20_*.csv"))
snpp = sum(len(pd.read_csv(f)) for f in (ROOT / "data_raw/firms").glob("VIIRS_SNPP_*.csv"))
aq = pd.read_csv(ROOT / "data_raw/openaq/pm25_daily.csv")
locs = json.load(open(ROOT / "data_raw/openaq/locations.json"))
met = json.load(open(ROOT / "data_raw/openmeteo/era5_2025.json"))
hours = sum(len(json.load(open(f))[0]["hourly"]["time"]) for f in (ROOT / "data_raw/openmeteo").glob("era5_*.json"))
print(f"FIRMS VIIRS NOAA-20 rows downloaded: {firms:,}   (S-NPP, not used: {snpp:,})")
print(f"OpenAQ locations in box: {len(locs)}; station-day rows: {len(aq):,}; "
      f"reference-monitor locations with rows: {aq[aq.is_monitor].location_id.nunique()}")
print(f"ERA5 points: {len(met)}; hours per point (all seasons): {hours:,}; "
      f"point-hours: {len(met) * hours:,}")
print(f"Processed daily table: {len(x)} rows x {x.shape[1]} columns "
      f"({len(s)} season days)")

print("\n== Fires per season (study region India = IN, Punjab of Pakistan = PK)")
for y in YEARS:
    q = s[s["year"] == y]
    print(f"{y}: IN {q.n_fires.sum():,.0f} det, {q.frp.sum()/1000:,.1f} GW-day, "
          f"Delhi-bound {q.upw.sum()/1000:,.1f} ({q.upw.sum()/q.frp.sum():.0%}) | "
          f"PK {q.n_fires_pk.sum():,.0f} det, {q.frp_pk.sum()/1000:,.1f} GW-day, "
          f"Delhi-bound {q.upw_pk.sum()/1000:,.1f} ({q.upw_pk.sum()/q.frp_pk.sum():.0%}) | "
          f"PK > IN Delhi-bound: {q.upw_pk.sum() > q.upw.sum()} | fire days {q.n_fires.notna().sum()}")
a, b = s[s.year == 2022].n_fires.sum(), s[s.year == 2025].n_fires.sum()
print(f"India detections 2022 -> 2025: {a:,.0f} -> {b:,.0f} = -{1 - b / a:.1%}")
a, b = s[s.year == 2022].frp.sum(), s[s.year == 2025].frp.sum()
print(f"India FRP 2022 -> 2025: -{1 - b / a:.1%}")

print("\n== Delhi PM2.5 (US Embassy monitor, gaps filled from scaled CPCB network mean)")
for y in YEARS:
    q = s[s["year"] == y]
    w = q.loc[q.pm.idxmax()]
    print(f"{y}: days {q.pm.notna().sum()} (measured {int((q.pm_src == 'E').sum())}, "
          f"estimated {int((q.pm_src == 'N').sum())}), mean {q.pm.mean():.0f}, "
          f"worst {w.pm:.0f} on {w.date:%d %b} ({w.pm_ratio:.2f}x usual), "
          f"days Severe(>250) {(q.pm > 250).sum()}, Very poor or worse(>120) {(q.pm > 120).sum()}")
print("Validation, measured Embassy days vs Delhi network mean:")
for y in YEARS:
    q = x[(x.year == y) & (x.pm_src == "E") & x.pm_net.notna()]
    if len(q) > 8:
        print(f"   {y}: n={len(q)}, r={np.corrcoef(q.pm, q.pm_net)[0, 1]:.3f}, "
              f"ratio={q.pm.mean() / q.pm_net.mean():.2f}")

print("\n== Lagged correlations, pooled, log(1+fire) on day t vs log(PM2.5/usual) on t+lag")
for c in ("n_fires", "upw", "upw_pk", "upw_all"):
    x[c + "_l"] = np.log1p(x[c])
s = x[x["in_season"]].copy()
for c in ("n_fires", "upw", "upw_pk", "upw_all"):
    ra, rb = lag1(c + "_l"), lag1("pm_anom")
    cells = []
    for lag in range(6):
        t = x.groupby("year")["pm_anom"].shift(-lag)[s.index]
        res = r_ci(s[c + "_l"].to_numpy(float), t.to_numpy(float), ra, rb)
        cells.append(f"L{lag} {res['r']:+.3f} [{res['lo']:+.2f},{res['hi']:+.2f}] n={res['n']}")
    print(f"{c:8s} " + " | ".join(cells))
print("Variance explained at the India x wind peak (lag 1): r^2 =", end=" ")
t = x.groupby("year")["pm_anom"].shift(-1)[s.index]
rr = r_ci(s["upw_l"].to_numpy(float), t.to_numpy(float))["r"]
print(f"{rr ** 2:.3f}")

print("\n== Same pairs on raw PM2.5 level (log), lag 0 and 1 (seasonal co-trend)")
for c in ("n_fires", "upw"):
    for lag in (0, 1):
        t = np.log(x.groupby("year")["pm"].shift(-lag)[s.index])
        print(f"{c} lag {lag}: r = {r_ci(s[c + '_l'].to_numpy(float), t.to_numpy(float))['r']:+.3f}")

print("\n== Per season: lag with the highest r, India x wind vs counts (anomaly)")
for y in YEARS:
    q = s[s.year == y]
    best = None
    for lag in range(6):
        t = x.groupby("year")["pm_anom"].shift(-lag)[q.index]
        r1 = r_ci(q["upw_l"].to_numpy(float), t.to_numpy(float))["r"]
        r0 = r_ci(q["n_fires_l"].to_numpy(float), t.to_numpy(float))["r"]
        if best is None or r1 > best[1]:
            best = (lag, r1, r0)
    print(f"{y}: India x wind peaks at lag {best[0]} r={best[1]:+.2f} (counts same lag {best[2]:+.2f})")

print("\n== Press comparison: same-day India count vs raw PM2.5, 15 Sep - 23 Oct")
for y in YEARS:
    q = x[(x.year == y) & (x.date >= f"{y}-09-15") & (x.date <= f"{y}-10-23")]
    res = r_ci(q.n_fires.to_numpy(float), q.pm.to_numpy(float))
    print(f"{y}: r={res['r']:+.2f} n={res['n']}")

print("\n== Example day: 17 Nov 2024 -> 18 Nov 2024")
for d in ("2024-11-17", "2024-11-18"):
    q = x[x.date == d].iloc[0]
    print(f"{d}: IN {q.n_fires:.0f} det ({q.upw/q.frp:.0%} Delhi-bound), PK {q.n_fires_pk:.0f} det "
          f"({q.upw_pk/q.frp_pk:.0%}), PM2.5 {q.pm:.0f} ({q.pm_ratio:.2f}x usual)")

print("\n== Site files")
tot = 0
for f in sorted((ROOT / "site/data").glob("*.json")):
    tot += f.stat().st_size
    print(f"   {f.name}: {f.stat().st_size/1024:.0f} KB")
print(f"   total data {tot/1024/1024:.1f} MB")
meta = json.load(open(ROOT / "site/data/meta.json"))
print("Generated:", meta["generated"], "| fire data last date:", meta["fire_last_date"])
