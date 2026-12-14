"""Download the City of Seattle's neighborhood layer and keep a trimmed copy in data/. Free open data, no key.

  "Seattle Neighborhoods - Top 50 American Community Survey Data"
  item 67cfe2dd8f0b475891b8feba89037303 on data-seattlecitygis.opendata.arcgis.com
  https://data-seattlecitygis.opendata.arcgis.com/datasets/67cfe2dd8f0b475891b8feba89037303
  The copy committed in data/ was downloaded on 2026-12-13 (ACS vintage 5Y24).

The full layer (95 features, 144 fields, about 5.5 MB) goes to cache/open_data/, which git ignores. The repo
keeps a trimmed copy, data/seattle_neighborhoods_top50_acs.geojson:

  features   Community Reporting Areas and urban or regional centers: what area.py can use as a neighborhood.
             Council districts, manufacturing centers and "Outside Centers" are left out.
  fields     KEEP_FIELDS only: names and types, area, ACS vintage, and the few ACS measures the engine reads.
  geometry   each ring simplified to about 10 m (Douglas-Peucker, plain Python), coordinates to 6 decimals.

The source URL, ACS vintage, download date and what was trimmed are written into the trimmed file itself
("source") and into data/seattle_neighborhoods_top50_acs.source.json. area.py reads the trimmed file, so runs
and tests never call out for it. The download goes through the offline guard like every other call out.

Usage:
  BLOCKSCOUT_OFFLINE=0 python tools/fetch_neighborhoods.py     download the full layer again, then trim it
  python tools/fetch_neighborhoods.py --trim-only              trim the full copy already in cache/open_data/
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT]

import offline  # noqa: E402

ITEM = "67cfe2dd8f0b475891b8feba89037303"
ITEM_PAGE = f"https://data-seattlecitygis.opendata.arcgis.com/datasets/{ITEM}"
ITEM_INFO = f"https://www.arcgis.com/sharing/rest/content/items/{ITEM}"
OUT = os.path.join(ROOT, "data", "seattle_neighborhoods_top50_acs.geojson")
FULL = os.path.join(ROOT, "cache", "open_data", "seattle_neighborhoods_top50_acs.full.geojson")
HEADERS = {"User-Agent": "local-market-research/1.0"}

KEEP_FIELDS = ["NEIGH_NO", "NEIGH_NAME", "NEIGH_TYPE", "NEIGH_SUB_TYPE", "AREA_SQMI", "ACS_VINTAGE",
               "TOTAL_POPULATION", "TOTAL_HOUSEHOLDS", "Working_Age_Adults_18_64", "Median_Age",
               "PER_CAPITA_INCOME", "HH_INCOME_100K_MORE_PERC"]
KEEP_SUB_TYPES = {"CRA": None, "CNTR": {"Urban Center", "Regional Center"}}     # None: every sub type
TOLERANCE_M = 10.0
DECIMALS = 6
M_PER_DEGREE = 111_320.0


def get(url: str, **params) -> dict:
    import requests
    offline.guard("Seattle open data")
    r = requests.get(url, params=params, headers=HEADERS, timeout=120)
    r.raise_for_status()
    return r.json()


# ---------- trimming: plain Python ----------

def _meters(ring: list) -> list[tuple[float, float]]:
    lat0 = ring[0][1]
    k = math.cos(math.radians(lat0))
    return [((p[0] - ring[0][0]) * M_PER_DEGREE * k, (p[1] - lat0) * M_PER_DEGREE) for p in ring]


def _keep_line(pts: list[tuple[float, float]], first: int, last: int, tolerance: float, keep: set[int]) -> None:
    """Douglas-Peucker between two kept points, without recursion."""
    stack = [(first, last)]
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = pts[a], pts[b]
        dx, dy = bx - ax, by - ay
        span = dx * dx + dy * dy
        worst, at = 0.0, None
        for i in range(a + 1, b):
            px, py = pts[i]
            if span:
                t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / span))
                d = math.hypot(px - ax - t * dx, py - ay - t * dy)
            else:
                d = math.hypot(px - ax, py - ay)
            if d > worst:
                worst, at = d, i
        if at is not None and worst > tolerance:
            keep.add(at)
            stack += [(a, at), (at, b)]


def simplify_ring(ring: list, tolerance_m: float = TOLERANCE_M) -> list:
    """A closed ring with the points that move its edge by less than tolerance_m taken out. The ring stays
    closed; one that would fall under four points is returned as it was."""
    if len(ring) < 5:
        return ring
    pts = _meters(ring)
    far = max(range(len(pts) - 1), key=lambda i: math.hypot(pts[i][0], pts[i][1]))      # split the ring at its two far ends
    if far == 0:
        return ring
    keep = {0, far, len(pts) - 1}
    _keep_line(pts, 0, far, tolerance_m, keep)
    _keep_line(pts, far, len(pts) - 1, tolerance_m, keep)
    out = [ring[i] for i in sorted(keep)]
    return out if len(out) >= 4 else ring


def trim_feature(feature: dict) -> dict | None:
    """One feature with KEEP_FIELDS and a simplified geometry, or None when the engine has no use for it."""
    props, geo = feature.get("properties") or {}, feature.get("geometry") or {}
    kind = props.get("NEIGH_TYPE")
    if kind not in KEEP_SUB_TYPES or (KEEP_SUB_TYPES[kind] is not None and (props.get("NEIGH_SUB_TYPE") or "").strip() not in KEEP_SUB_TYPES[kind]):
        return None
    polys = [geo.get("coordinates")] if geo.get("type") == "Polygon" else geo.get("coordinates") if geo.get("type") == "MultiPolygon" else None
    if not polys:
        return None
    slim = [[[[round(p[0], DECIMALS), round(p[1], DECIMALS)] for p in simplify_ring(ring)] for ring in poly] for poly in polys]
    return {"type": "Feature", "properties": {k: props.get(k) for k in KEEP_FIELDS},
            "geometry": {"type": "MultiPolygon", "coordinates": slim}}


def points(features: list[dict]) -> int:
    return sum(len(ring) for f in features for poly in
               ([f["geometry"]["coordinates"]] if f["geometry"]["type"] == "Polygon" else f["geometry"]["coordinates"]) for ring in poly)


def trim(full: dict, source: dict) -> dict:
    kept = [t for t in (trim_feature(f) for f in full.get("features") or []) if t]
    note = {**source, "features": len(kept), "file": os.path.basename(OUT),
            "trimmed": {"from_features": len(full.get("features") or []), "from_points": points(full.get("features") or []),
                        "to_points": points(kept), "fields_kept": KEEP_FIELDS,
                        "features_kept": "Community Reporting Areas, urban centers and regional centers",
                        "geometry": f"each ring simplified to about {TOLERANCE_M:g} m (Douglas-Peucker), coordinates to {DECIMALS} decimals",
                        "full_layer": "python tools/fetch_neighborhoods.py downloads it again"}}
    return {"type": "FeatureCollection", "source": note, "features": kept}


def write(trimmed: dict) -> None:
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(trimmed, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    with open(OUT.replace(".geojson", ".source.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(trimmed["source"], f, indent=1)
        f.write("\n")


# ---------- download ----------

def download() -> tuple[dict, dict]:
    item = get(ITEM_INFO, f="json")
    layer = f"{item['url'].rstrip('/')}/0"
    info = get(layer, f="json")
    features, offset, page = [], 0, int(info.get("maxRecordCount") or 1000)
    while True:
        chunk = get(f"{layer}/query", where="1=1", outFields="*", outSR=4326, f="geojson", resultOffset=offset,
                    resultRecordCount=page, orderByFields=info.get("objectIdField") or "OBJECTID")
        features += chunk.get("features") or []
        if not chunk.get("exceededTransferLimit") and not (chunk.get("properties") or {}).get("exceededTransferLimit"):
            break
        offset += page
    # the layer names its ACS vintage on every feature, e.g. "5Y24": the 5-year estimates ending in 2024
    vintages = sorted({(f.get("properties") or {}).get("ACS_VINTAGE") for f in features} - {None})
    source = {
        "title": item.get("title"), "item": ITEM, "source_url": ITEM_PAGE, "service_url": layer,
        "publisher": item.get("accessInformation"), "item_modified": date.fromtimestamp(item["modified"] / 1000).isoformat(),
        "acs_vintage": vintages[0] if len(vintages) == 1 else vintages or None,
        "acs_vintage_means": "5Y24 is the American Community Survey 5-year estimates ending in 2024",
        "downloaded": date.today().isoformat(), "crs": "EPSG:4326 (WGS84)",
        "note": "The City makes no representation or warranty as to its accuracy.",
    }
    full = {"type": "FeatureCollection", "source": source, "features": features}
    os.makedirs(os.path.dirname(FULL), exist_ok=True)
    with open(FULL, "w", encoding="utf-8", newline="\n") as f:
        json.dump(full, f, ensure_ascii=False)
    return full, source


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--trim-only", action="store_true", help="trim the full copy already in cache/open_data/ (no download)")
    ap.add_argument("--fields", action="store_true", help="print the full layer's field list and stop")
    args = ap.parse_args()
    if args.trim_only or args.fields:
        with open(FULL, encoding="utf-8") as f:
            full = json.load(f)
        source = full.get("source")
        if not source:           # a full copy saved before the note travelled with it: the note is beside the trimmed file
            with open(OUT.replace(".geojson", ".source.json"), encoding="utf-8") as f:
                source = {k: v for k, v in json.load(f).items() if k not in ("features", "file", "trimmed")}
    else:
        full, source = download()
    if args.fields:
        names = list((full["features"][0].get("properties") or {}))
        print(f"{len(names)} fields: " + ", ".join(names))
        return 0
    trimmed = trim(full, source)
    write(trimmed)
    print(json.dumps(trimmed["source"], indent=1))
    print(f"{os.path.getsize(OUT) / 1024:,.0f} KB (full layer: {os.path.getsize(FULL) / 1024:,.0f} KB in cache/open_data/)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
