"""Download the City of Seattle's neighborhood layer into data/, once. Free open data, no key.

  "Seattle Neighborhoods - Top 50 American Community Survey Data"
  item 67cfe2dd8f0b475891b8feba89037303 on data-seattlecitygis.opendata.arcgis.com

Writes data/seattle_neighborhoods_top50_acs.geojson (every feature and field, WGS84) and a small
data/seattle_neighborhoods_top50_acs.source.json with the source URL, the ACS vintage and the download date.
area.py reads the polygons from the saved file, so runs and tests never call out for them. Goes through the
offline guard like every other call out.

Usage: BLOCKSCOUT_OFFLINE=0 python tools/fetch_neighborhoods.py
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT]

import offline  # noqa: E402

ITEM = "67cfe2dd8f0b475891b8feba89037303"
ITEM_PAGE = f"https://data-seattlecitygis.opendata.arcgis.com/datasets/{ITEM}"
ITEM_INFO = f"https://www.arcgis.com/sharing/rest/content/items/{ITEM}"
OUT = os.path.join(ROOT, "data", "seattle_neighborhoods_top50_acs.geojson")
HEADERS = {"User-Agent": "local-market-research/1.0"}


def get(url: str, **params) -> dict:
    offline.guard("Seattle open data")
    r = requests.get(url, params=params, headers=HEADERS, timeout=120)
    r.raise_for_status()
    return r.json()


def main() -> int:
    item = get(ITEM_INFO, f="json")
    service = item["url"].rstrip("/")
    layer = f"{service}/0"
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
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"type": "FeatureCollection", "features": features}, f, ensure_ascii=False)
    source = {
        "title": item.get("title"), "item": ITEM, "source_url": ITEM_PAGE, "service_url": layer,
        "publisher": item.get("accessInformation"), "item_modified": date.fromtimestamp(item["modified"] / 1000).isoformat(),
        "acs_vintage": vintages[0] if len(vintages) == 1 else vintages or None,
        "acs_vintage_means": "5Y24 is the American Community Survey 5-year estimates ending in 2024",
        "downloaded": date.today().isoformat(),
        "features": len(features), "crs": "EPSG:4326 (WGS84)", "file": os.path.basename(OUT),
        "note": "The City makes no representation or warranty as to its accuracy.",
    }
    with open(OUT.replace(".geojson", ".source.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(source, f, indent=1)
        f.write("\n")
    print(json.dumps(source, indent=1))
    print(f"{os.path.getsize(OUT) / 1024:,.0f} KB, fields: {len(info.get('fields') or [])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
