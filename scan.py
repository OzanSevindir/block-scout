"""Where to open, the data: one map search per neighborhood. This is the half that calls out.

  python scan.py "bubble tea"                      scan the neighborhoods in data/scan_neighborhoods.json
  python scan.py "bubble tea" --list my_list.json  scan another list
  python scan.py --show runs/scan/<file>.json      print a saved scan again, with no calls

For each neighborhood: one SerpApi google_maps search for the concept, centred on the polygon's centroid at
zoom 15 (ll=@lat,lng,15z). Shops are kept when their coordinates fall inside the polygon. The next 20 results
(start=20) are fetched only when 15 or more of the first 20 are inside. Searches are cached 7 days, and only
the fields a shop needs are stored: no photos, no review text. Then one free Seattle open data query for
drink-shop licenses in the ZIP codes the shops sit in (enrich.business_licenses: E3's privacy rules).

No reviews are fetched and Claude is never called. Every call out goes through the offline guard, and the
SerpApi account is checked first: the scan stops when fewer than MIN_SEARCHES_LEFT searches are left this month.
neighborhoods.measures() turns what was collected into one row per neighborhood; it is pure.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime

import area
import cache
import enrich
import neighborhoods
import offline
import serp
import settings

log = logging.getLogger(__name__)
SRC = "Google Maps (SerpApi), one search per neighborhood at its centroid"
WEEK = 7 * cache.DAY
MIN_SEARCHES_LEFT = 40                 # stop before the first search when the account has fewer left this month
MAX_PAGES = 2
MAX_WORKERS = 3                        # a few searches at a time: eight at once drew errors from the map search
TRANSIENT = "Failed to retrieve maps results"     # SerpApi's own failure; it serves the same error from its cache for an hour
RUNS_DIR = os.path.join(cache.ROOT, "runs", "scan")
RESULT_KEYS = ("position", "title", "place_id", "data_id", "rating", "reviews", "type", "address", "gps_coordinates",
               "operating_hours")


class NotEnoughSearches(RuntimeError):
    pass


def trim_search(raw: dict) -> dict:
    """What may be stored of a map search: the shop fields in RESULT_KEYS. Photos and review snippets never are."""
    return {"fetched_at": date.today().isoformat(),
            "local_results": [{k: r.get(k) for k in RESULT_KEYS} for r in raw.get("local_results") or [] if isinstance(r, dict)]}


def search_params(concept: str, centroid: dict, start: int = 0) -> dict:
    params = {"engine": "google_maps", "type": "search", "q": concept, "hl": "en",
              "ll": f"@{centroid['lat']:.6f},{centroid['lng']:.6f},{settings.SCAN_ZOOM}z"}
    if start:
        params["start"] = start
    return params


def _page(concept: str, centroid: dict, start: int, refresh: bool) -> tuple[list[dict] | None, str | None]:
    """One page of shops, as (shops, error). A page Google has nothing for is an empty page, not a failure.
    When SerpApi itself fails, the page is asked for once more, fresh (no_cache), and never a third time;
    a page that fails twice comes back as (None, why), so the neighborhood is marked unknown, not empty."""
    params = search_params(concept, centroid, start)
    for attempt in (1, 2):
        ask = params if attempt == 1 else {**params, "no_cache": "true"}
        try:
            data = serp.search(ask, refresh=refresh, ttl=WEEK, keep=trim_search)
        except RuntimeError as e:
            if isinstance(e, serp.SerpApiUnavailable):
                raise
            if "hasn't returned any results" in str(e):
                return [], None
            if TRANSIENT not in str(e) or attempt == 2:
                return None, serp.scrub(str(e))
            log.warning("map search failed (%s); asking once more", serp.scrub(str(e)))
            continue
        if attempt == 2:        # keep the fresh answer under the usual key too, so the next scan finds it in the cache
            cache.write(serp.NAMESPACE, cache.key_of(params), data)
        return [neighborhoods.place(r) for r in data.get("local_results") or []], None
    return None, "no answer"


def scan_one(concept: str, entry: dict, refresh: bool = False) -> dict | None:
    """One neighborhood: its polygon, its people, and the shops the map search found inside it. None when the
    layer has no such neighborhood."""
    match = neighborhoods.resolve(entry)
    shape = area.shape(match["layer_name"], kind=match["layer_type"]) if match else None
    if not match or not shape:
        return None
    feature = neighborhoods.feature_of(match)
    polys, centroid = shape["polygons"], shape["centroid"]
    layer = {**match, "centroid": {"lat": round(centroid["lat"], 6), "lng": round(centroid["lng"], 6)}}
    folk = neighborhoods.people(feature.get("properties") or {})
    first, error = _page(concept, centroid, 0, refresh)
    if first is None:           # the search failed: the neighborhood's shops are unknown, never zero
        return {"name": entry["name"], "layer": layer, "people": folk,
                "search": {"ll": search_params(concept, centroid)["ll"], "pages": 0, "error": error}, "shops": None}
    pages, results, second_error = 1, list(first), None
    if neighborhoods.needs_second_page(first, polys):
        more, second_error = _page(concept, centroid, settings.SCAN_PAGE_SIZE, refresh)
        results += more or []
        pages = 2 if more is not None else 1
    inside = neighborhoods.inside_only(results, polys)
    seen, shops = set(), []
    for s in inside:                                   # the same shop on both pages counts once
        if neighborhoods.shop_key(s) not in seen:
            seen.add(neighborhoods.shop_key(s))
            shops.append(s)
    first_inside = len(neighborhoods.inside_only(first[:settings.SCAN_PAGE_SIZE], polys))
    return {"name": entry["name"], "layer": layer, "people": folk,
            "search": {"ll": search_params(concept, centroid)["ll"], "pages": pages, "results": len(results),
                       "inside_first_page": first_inside, "outside": len(results) - len(inside),
                       "second_page_error": second_error,
                       "may_have_more": bool(second_error) or (pages == MAX_PAGES and len(inside) - first_inside >= settings.SCAN_SECOND_PAGE_MIN_INSIDE)},
            "shops": shops}


def check_account() -> int | None:
    """Searches left this month, read from the SerpApi account before anything else. Raises NotEnoughSearches
    when there are fewer than MIN_SEARCHES_LEFT. None when the account could not be read."""
    left = serp.serpapi_usage().get("plan_searches_left")
    if left is not None and left < MIN_SEARCHES_LEFT:
        raise NotEnoughSearches(f"only {left} SerpApi searches left this month (the scan needs {MIN_SEARCHES_LEFT})")
    return left


def collect(concept: str, entries: list[dict] | None = None, refresh: bool = False, today: date | None = None) -> dict:
    """Scan every neighborhood on the list (in parallel) and fetch the licenses for their ZIP codes."""
    today = today or date.today()
    entries = neighborhoods.scan_list() if entries is None else entries
    serp.start_run()
    with ThreadPoolExecutor(max_workers=max(min(len(entries), MAX_WORKERS), 1)) as pool:
        scanned = list(pool.map(lambda e: scan_one(concept, e, refresh), entries))
    hoods = [h for h in scanned if h]
    kept, twice = neighborhoods.dedupe([(h["name"], h["shops"]) for h in hoods if h["shops"] is not None])
    for h in hoods:
        h["shops"] = kept.get(h["name"])
    everyone = [{"name": s["name"], "address": s.get("address"), "in_area": True} for h in hoods for s in h["shops"] or []]
    try:
        licenses = enrich.business_licenses(everyone, today, refresh)
    except offline.OfflineError:
        raise
    except RuntimeError as e:
        log.warning("licenses unavailable: %s", e)
        licenses = None
    counts = serp.run_counts()
    return {"concept": concept, "as_of": today.isoformat(), "collected_at": datetime.now().isoformat(timespec="seconds"),
            "source": SRC, "neighborhoods": hoods,
            "not_matched": [e["name"] for e, h in zip(entries, scanned) if h is None],
            "in_two_neighborhoods": twice, "licenses": licenses,
            "serpapi": {"live": counts["live"], "cached": counts["cached"]}}


def save(raw: dict) -> str:
    os.makedirs(RUNS_DIR, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", raw["concept"].lower()).strip("-")
    path = os.path.join(RUNS_DIR, f"{slug}-scan-{datetime.now():%Y%m%d-%H%M%S}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({**raw, "measures": neighborhoods.measures(raw)}, f, ensure_ascii=False, indent=1)
    return path


# ---------- printing ----------

def _n(x, form: str = "{:,}") -> str:
    return "-" if x is None else form.format(x)


def print_matches(entries: list[dict]) -> None:
    print("SCAN LIST, matched to the layer")
    for e in entries:
        m = neighborhoods.resolve(e)
        if not m:
            print(f"  {e['name']:34} no match in the layer")
            continue
        also = f"; the layer also has {', '.join(m['also_in_layer'])}" if m["also_in_layer"] else ""
        print(f"  {e['name']:34} -> {m['layer_name']} ({m['layer_sub_type'] or m['layer_type']}), {m['matched_by']}{also}")


def print_rows(out: dict) -> None:
    rows = out["rows"]
    print(f"\n{out['concept'].upper()}: {out['shops_scanned']} shops in {len(rows)} neighborhoods, as of {out['as_of']}. "
          f"Median review count of all scanned shops: {_n(out['median_review_count_all_shops'], '{:,.0f}')}.")
    head = (f"{'neighborhood':33}{'shops':>6}{'rated':>6}{'median':>7}{'lead':>5}{'below':>6}{'late':>8}"
            f"{'residents':>10}{'18-64':>7}{'med age':>8}{'income/p':>9}{'hh100k':>7}{'per 10k':>8}  licenses (ZIP-level)")
    print(head)
    for r in rows:
        if r.get("error"):
            print(f"{r['name'][:32]:33}  the map search failed, so its shops are unknown ({r['error']}); "
                  f"residents {_n(r['residents'])}, 18-64 {_n(r['adults_18_64_share'], '{:.0%}')}, median age {_n(r['median_age'], '{:.1f}')}, "
                  f"income per person {_n(r['per_capita_income'], '${:,.0f}')}")
            continue
        late, lic = r["open_past_10pm_weeknights"], r["new_licenses"]
        lic_text = "-" if lic is None else (f"{lic['total']} new: {lic['tea']} tea, {lic['coffee_or_juice']} coffee or juice, "
                                            f"{lic['unclear']} unclear ({', '.join(lic['zips'])})")
        print(f"{r['name'][:32]:33}{r['shop_count']:>6}{r['rated_shops']:>6}{_n(r['median_rating'], '{:.2f}'):>7}"
              f"{r['strong_leaders']['count']:>5}{r['well_known_below_typical']['count']:>6}"
              f"{str(late['shops']) + ' of ' + str(late['shops_with_hours']):>8}{_n(r['residents']):>10}"
              f"{_n(r['adults_18_64_share'], '{:.0%}'):>7}{_n(r['median_age'], '{:.1f}'):>8}{_n(r['per_capita_income'], '${:,.0f}'):>9}"
              f"{_n(r['households_100k_share'], '{:.0%}'):>7}{_n(r['shops_per_10k_residents'], '{:.1f}'):>8}  {lic_text}")
    print("\nColumns: lead = strong leaders; below = well-known shops rated below typical; late = open past 10 PM on a typical "
          "weeknight, of shops with posted hours; 18-64 = share of residents aged 18 to 64; income/p = per-capita income; "
          "hh100k = households at $100,000 or more; per 10k = shops per 10,000 residents.")
    for key, text in out["rules"].items():
        print(f"  {key}: {text}")
    for r in rows:
        s = r["search"] or {}
        if r.get("error"):
            continue
        print(f"  search {r['name']}: {s.get('pages')} page(s), {s.get('results')} results, {r['shop_count']} inside, "
              f"{s.get('outside')} outside the polygon; {r['rated_shops']} of {r['shop_count']} inside have a rating"
              + (" (may have more: " + (s.get("second_page_error") or "both pages were mostly inside") + ")" if s.get("may_have_more") else ""))
    few = out["fewer_than_min_shops"]
    print(f"\nFewer than {settings.SCAN_MIN_SHOPS} shops: {', '.join(few) if few else 'none'}")
    if out["in_two_neighborhoods"]:
        print("In two polygons, kept in the first: " + "; ".join(f"{x['name']} ({x['kept_in']}, not {', '.join(x['also_in'])})" for x in out["in_two_neighborhoods"]))
    if out["not_matched"]:
        print("Not in the layer: " + ", ".join(out["not_matched"]))


def main() -> int:
    ap = argparse.ArgumentParser(description="Where to open: scan neighborhoods for a concept.")
    ap.add_argument("concept", nargs="?")
    ap.add_argument("--list", dest="list_path", help="a scan list other than data/scan_neighborhoods.json")
    ap.add_argument("--refresh", action="store_true", help="search again even when a cached copy is under 7 days old")
    ap.add_argument("--show", metavar="SCAN.json", help="print a saved scan, with no calls")
    ap.add_argument("--matches", action="store_true", help="print how the scan list matches the layer, and stop")
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    if args.show:
        with open(args.show, encoding="utf-8") as f:
            raw = json.load(f)
        print_rows(neighborhoods.measures(raw))
        return 0
    entries = neighborhoods.scan_list(args.list_path)
    print_matches(entries)
    if args.matches:
        return 0
    if not args.concept:
        ap.error("a concept is needed, for example: python scan.py \"bubble tea\"")
    try:
        left = check_account()
    except NotEnoughSearches as e:
        print(f"STOPPED: {e}")
        return 2
    print(f"\nSerpApi account: {_n(left)} searches left this month before the scan.")
    raw = collect(args.concept, entries, args.refresh)
    path = save(raw)
    print_rows(neighborhoods.measures(raw))
    after = serp.serpapi_usage().get("plan_searches_left")
    print(f"\nSerpApi calls used: {raw['serpapi']['live']} live, {raw['serpapi']['cached']} from the 7-day cache "
          f"({_n(after)} searches left this month).")
    print(f"Saved: {os.path.relpath(path, cache.ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
