"""
00_boundaries.py  -  Build the map boundaries used by the pipeline and the website.

Input  (data_raw/boundaries/source/):
    INDIA_DISTRICTS.geojson   all Indian districts (current boundaries, lon/lat WGS84)
    INDIA_STATES.geojson      all Indian states        (both: github.com/datta07/INDIAN-SHAPEFILES)
    ne_10m_admin1_pakistan.geojson  Pakistan's provinces, cut from Natural Earth 10m
                              admin-1 (github.com/nvkelso/natural-earth-vector, public domain)

Output:
    data_raw/boundaries/region_districts.geojson
        Full-resolution polygons of every district in the study region, with a
        'region' flag. 02_preprocess.py uses these for point-in-polygon tests
        (which district / state did each fire fall in?).
    data_raw/boundaries/pakistan_punjab.geojson
        Punjab province of Pakistan, for classifying cross-border fires.
    site/data/geo.json
        Simplified, clipped GeoJSON for drawing the base map in the browser
        (state/province outlines + study-region district outlines). Small enough to load fast.

Study region = Punjab + Haryana + Chandigarh + Delhi + the NCR districts of
Uttar Pradesh and Rajasthan (National Capital Region Planning Board list).

Run:  python scripts/00_boundaries.py
Cost: O(D) over the ~820 district polygons; runs in a few seconds.
"""
import json
from pathlib import Path

from shapely.geometry import MultiPolygon, Polygon, box, mapping, shape
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data_raw" / "boundaries" / "source"
OUT_RAW = ROOT / "data_raw" / "boundaries" / "region_districts.geojson"
OUT_PK = ROOT / "data_raw" / "boundaries" / "pakistan_punjab.geojson"
OUT_SITE = ROOT / "site" / "data" / "geo.json"

# Map / download extent: west, south, east, north (degrees). The study region spans
# 73.88-78.48 E, 26.71-32.51 N; the box reaches west to 71 E to take in the rice belt of
# Pakistan's Punjab (Lahore, Gujranwala, Sheikhupura, Kasur, Okara), upwind of Delhi.
BBOX = (71.0, 26.5, 78.7, 33.0)

# NCR districts outside Delhi/Haryana (all of Haryana is in the study region anyway).
NCR_UP = {"BAGHPAT", "BULANDSHAHR", "GAUTAM BUDDHA NAGAR", "GHAZIABAD", "HAPUR",
          "MEERUT", "MUZAFFARNAGAR", "SHAMLI"}
NCR_RJ = {"ALWAR", "BHARATPUR", "DEEG", "KHAIRTHAL-TIJARA", "KOTPUTLI-BEHROR"}
CORE_STATES = {"PUNJAB", "HARYANA", "DELHI", "CHANDIGARH"}


def in_region(state: str, district: str) -> bool:
    """True if a district belongs to the study region."""
    return (state in CORE_STATES
            or (state == "UTTAR PRADESH" and district in NCR_UP)
            or (state == "RAJASTHAN" and district in NCR_RJ))


def clockwise(g):
    """D3 (spherical geometry) needs exterior rings clockwise, holes anticlockwise;
    with the opposite winding it fills the whole globe *except* the polygon."""
    if isinstance(g, Polygon):
        return orient(g, sign=-1.0)
    if isinstance(g, MultiPolygon):
        return MultiPolygon([orient(p, sign=-1.0) for p in g.geoms])
    if hasattr(g, "geoms"):                      # GeometryCollection from a clip
        polys = [p for p in g.geoms if isinstance(p, (Polygon, MultiPolygon))]
        return clockwise(MultiPolygon([q for p in polys for q in getattr(p, "geoms", [p])]))
    return g


def round_coords(geom_json, nd=3):
    """Round every coordinate to nd decimals (3 dp ~ 100 m) to shrink the file."""
    def rec(c):
        if isinstance(c[0], (int, float)):
            return [round(c[0], nd), round(c[1], nd)]
        return [rec(x) for x in c]
    geom_json["coordinates"] = rec(geom_json["coordinates"])
    return geom_json


def main():
    frame = box(*BBOX)

    # ---- 1. Districts: keep study-region districts at full resolution -------------
    districts = json.loads((SRC / "INDIA_DISTRICTS.geojson").read_text())
    full, simple = [], []
    for f in districts["features"]:
        p = f["properties"]
        state = (p.get("state") or "").upper()
        dist = (p.get("district") or "").upper()
        if not state or not dist or not in_region(state, dist):
            continue
        g = shape(f["geometry"])
        props = {"state": state.title(), "district": dist.title()}
        full.append({"type": "Feature", "properties": props, "geometry": mapping(g)})
        # Simplify (tolerance in degrees, ~1 km) for drawing only.
        gs = clockwise(g.simplify(0.01, preserve_topology=True))
        simple.append({"type": "Feature", "properties": {**props, "kind": "district"},
                       "geometry": round_coords(mapping(gs))})

    OUT_RAW.write_text(json.dumps({"type": "FeatureCollection", "features": full}))

    # ---- 2. States: clip every state that touches the frame, for context ----------
    states = json.loads((SRC / "INDIA_STATES.geojson").read_text())
    for f in states["features"]:
        g = shape(f["geometry"])
        if not g.intersects(frame):
            continue
        g = clockwise(g.intersection(frame).simplify(0.01, preserve_topology=True))
        if g.is_empty:
            continue
        name = f["properties"]["STNAME"].upper()
        simple.append({"type": "Feature",
                       "properties": {"state": name.title(), "kind": "state",
                                      "region": name in CORE_STATES},
                       "geometry": round_coords(mapping(g))})

    # ---- 3. Pakistan's provinces (context on the map; Punjab classifies fires) -------
    pak = json.loads((SRC / "ne_10m_admin1_pakistan.geojson").read_text())
    punjab = [f for f in pak["features"] if f["properties"]["name"] == "Punjab"]
    OUT_PK.write_text(json.dumps({"type": "FeatureCollection", "features": punjab}))
    for f in pak["features"]:
        g = shape(f["geometry"])
        if not g.intersects(frame):
            continue
        g = clockwise(g.intersection(frame).simplify(0.01, preserve_topology=True))
        if g.is_empty:
            continue
        simple.append({"type": "Feature",
                       "properties": {"state": f["properties"]["name"], "kind": "state",
                                      "country": "Pakistan", "region": False,
                                      "pkpunjab": f["properties"]["name"] == "Punjab"},
                       "geometry": round_coords(mapping(g))})

    OUT_SITE.parent.mkdir(parents=True, exist_ok=True)
    OUT_SITE.write_text(json.dumps({"type": "FeatureCollection", "bbox": BBOX,
                                    "features": simple}, separators=(",", ":")))
    print(f"region districts: {len(full)}  ->  {OUT_RAW.relative_to(ROOT)}")
    print(f"site geo features: {len(simple)}  ->  {OUT_SITE.relative_to(ROOT)} "
          f"({OUT_SITE.stat().st_size/1024:.0f} KB)")


if __name__ == "__main__":
    main()
