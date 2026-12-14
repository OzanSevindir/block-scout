"""Where to open, the data: map searches per neighborhood. This is the half that calls out.

  python scan.py "bubble tea"                      scan the neighborhoods in data/scan_neighborhoods.json
  python scan.py "bubble tea" --list my_list.json  scan another list
  python scan.py --show runs/scan/<file>.json      print a saved scan again, with no calls

For each neighborhood: a SerpApi google_maps search for the concept, centred on the polygon's centroid at the
zoom whose view roughly fits the polygon (16z small, 15z large). A shop counts when it is this kind of shop
(neighborhoods.of_kind) and in the area by the report's own rule: inside the polygon or within 0.1 mile of
its edge. The next page is fetched while 5 or more of the last 20 results count, up to 3 pages; the count is
complete when the last page had fewer than 5, or the results ran out. A shop Google lists without a rating is
looked up by its place id, as the report does; a shop the lookup cannot rate stays unrated.

Searches are cached 7 days, and only the fields a shop needs are stored: no photos, no review text. Then one
free Seattle open data query for drink-shop licenses in the ZIP codes the shops sit in (E3's privacy rules).

No reviews are fetched and Claude is never called. Every call out goes through the offline guard. The SerpApi
account is checked first (the scan stops under MIN_SEARCHES_LEFT searches left this month), and one scan makes
at most MAX_SEARCHES live searches: past that, what is missing is marked missing.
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
SRC = "Google Maps (SerpApi), searched at each neighborhood's centroid"
WEEK = 7 * cache.DAY
MIN_SEARCHES_LEFT = 60                 # stop before the first search when the account has fewer left this month
MAX_SEARCHES = 50                      # live searches one scan may make, pages and rating lookups together
MAX_WORKERS = 3                        # a few searches at a time: eight at once drew errors from the map search
TRANSIENT = "Failed to retrieve maps results"     # SerpApi's own failure; it serves the same error from its cache for an hour
RUNS_DIR = os.path.join(cache.ROOT, "runs", "scan")
RESULT_KEYS = ("position", "title", "place_id", "data_id", "rating", "reviews", "type", "types", "address", "gps_coordinates",
               "operating_hours")


class NotEnoughSearches(RuntimeError):
    pass


def trim_search(raw: dict) -> dict:
    """What may be stored of a map search: the shop fields in RESULT_KEYS. Photos and review snippets never are."""
    return {"fetched_at": date.today().isoformat(), "fields": list(RESULT_KEYS),
            "local_results": [{k: r.get(k) for k in RESULT_KEYS} for r in raw.get("local_results") or [] if isinstance(r, dict)]}


def search_params(concept: str, centroid: dict, zoom: int, start: int = 0) -> dict:
    params = {"engine": "google_maps", "type": "search", "q": concept, "hl": "en",
              "ll": f"@{centroid['lat']:.6f},{centroid['lng']:.6f},{zoom}z"}
    if start:
        params["start"] = start
    return params


def _page(concept: str, centroid: dict, zoom: int, start: int, refresh: bool) -> tuple[list[dict] | None, str | None]:
    """One page of shops, as (shops, error). A page Google has nothing for is an empty page, not a failure.
    When SerpApi itself fails, the page is asked for once more, fresh (no_cache), and never a third time;
    a page that fails twice comes back as (None, why), so the count is marked not complete, never short."""
    params = search_params(concept, centroid, zoom, start)
    for attempt in (1, 2):
        ask = params if attempt == 1 else {**params, "no_cache": "true"}
        try:
            data = serp.search(ask, refresh=refresh, ttl=WEEK, keep=trim_search)
            if attempt == 1 and not refresh and data.get("fields") != list(RESULT_KEYS):
                data = serp.search(ask, refresh=True, ttl=WEEK, keep=trim_search)     # a copy saved with fewer fields: ask again
        except serp.SerpApiUnavailable as e:
            return None, serp.scrub(str(e))
        except RuntimeError as e:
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


def scan_one(concept: str, entry: dict, refresh: bool = False, known: list[dict] | None = None) -> dict | None:
    """One neighborhood: its polygon, its people, and the shops of this kind the map search found in its area.
    known: shops a full report's own search listed for this neighborhood; one the scan's pages did not return is
    added (when it is this kind and in the area), so the report and the scan count the same shops.
    None when the layer has no such neighborhood."""
    match = neighborhoods.resolve(entry)
    shape = area.shape(match["layer_name"], kind=match["layer_type"]) if match else None
    if not match or not shape:
        return None
    feature = neighborhoods.feature_of(match)
    centroid, zoom = shape["centroid"], neighborhoods.zoom_for(shape["polygons"])
    layer = {**match, "centroid": {"lat": round(centroid["lat"], 6), "lng": round(centroid["lng"], 6)},
             "buffer_miles": shape["buffer_miles"], "box_miles": [round(x, 2) for x in neighborhoods.box_miles(shape["polygons"])]}
    base = {"name": match["name"], "layer": layer, "people": neighborhoods.people(feature.get("properties") or {})}
    search = {"ll": search_params(concept, centroid, zoom)["ll"], "zoom": zoom, "pages": [], "error": None, "page_error": None}
    results: list[dict] = []
    for n in range(settings.SCAN_MAX_PAGES):
        page, error = _page(concept, centroid, zoom, n * settings.SCAN_PAGE_SIZE, refresh)
        if page is None:
            if n == 0:          # the first page failed: the neighborhood's shops are unknown, never zero
                return {**base, "search": {**search, "error": error}, "shops": None, "other_kinds": None}
            search["page_error"] = error
            break
        here = neighborhoods.in_area_only(page, shape)
        search["pages"].append({"start": n * settings.SCAN_PAGE_SIZE, "results": len(page), "in_area": len(here),
                                "of_kind_in_area": len([s for s in here if neighborhoods.of_kind(s, concept)])})
        results += page
        if not neighborhoods.another_page(page, shape, concept):
            break
    seen, shops, others = set(), [], []
    for s in neighborhoods.in_area_only(results, shape):          # the same shop on two pages counts once
        if neighborhoods.shop_key(s) in seen:
            continue
        seen.add(neighborhoods.shop_key(s))
        (shops if neighborhoods.of_kind(s, concept) else others).append(s)
    extra = [{**{k: p.get(k) for k in ("name", "rating", "review_count", "place_id", "data_id", "lat", "lng", "address", "type")},
              "hours": p.get("hours_week"), "zip": neighborhoods.extras.zip_of(p.get("address")), "types": None, "position": None,
              "rating_source": p.get("rating_source"), "listed_by": "the full report's own search"} for p in known or []]
    added = [s for s in neighborhoods.in_area_only(extra, shape)
             if neighborhoods.of_kind(s, concept) and neighborhoods.shop_key(s) not in seen]
    search["from_full_report"] = [s["name"] for s in added]
    return {**base, "search": search, "shops": shops + added,
            "other_kinds": [{"name": s["name"], "type": s.get("type")} for s in others]}


def fill_ratings(hoods: list[dict], refresh: bool = False) -> tuple[list[dict], list[dict]]:
    """Look up every shop Google listed without a rating by its place id (one search each, 7-day cache): the
    rating and the number of ratings come from Google's own figures or its rating summary, never a guess.
    Neighborhoods with the fewest rated shops go first, so a short budget is spent where it decides most.
    Returns (filled, not filled) as [{"name", "neighborhood", ...}]."""
    todo = sorted(((sum(1 for s in h["shops"] if s.get("rating") is not None), i, h["name"], s)
                   for i, h in enumerate(hoods) for s in h.get("shops") or [] if s.get("rating") is None and s.get("place_id")),
                  key=lambda t: t[:2])

    def one(item) -> dict:
        _, _, hood, shop = item
        params, keep = enrich.place_params(shop), enrich._stamped(enrich.trim_place)
        rating = count = None
        why = "the place lookup has no rating either"
        for attempt in (1, 2):          # as the report does: a lookup that fails or comes back without a rating is asked once more, fresh
            try:
                found = serp.search(params if attempt == 1 else {**params, "no_cache": "true"}, refresh=refresh or attempt == 2,
                                    ttl=WEEK, keep=keep)
            except offline.OfflineError:
                raise
            except RuntimeError as e:
                why = serp.scrub(str(e))
                if isinstance(e, serp.SerpApiUnavailable):
                    break
                continue
            if attempt == 2:
                cache.write(serp.NAMESPACE, cache.key_of(params), found)
            rating, count = enrich.listed_rating(found)
            if rating is not None:
                break
            why = "the place lookup has no rating either"
        if rating is None:
            return {"name": shop["name"], "neighborhood": hood, "filled": False, "why": why}
        shop.update(rating=rating, review_count=count, rating_source=enrich.SRC_RATING)
        return {"name": shop["name"], "neighborhood": hood, "filled": True, "rating": rating, "review_count": count}

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        done = list(pool.map(one, todo))
    return [d for d in done if d["filled"]], [d for d in done if not d["filled"]]


def check_account() -> int | None:
    """Searches left this month, read from the SerpApi account before anything else. Raises NotEnoughSearches
    when there are fewer than MIN_SEARCHES_LEFT. None when the account could not be read."""
    left = serp.serpapi_usage().get("plan_searches_left")
    if left is not None and left < MIN_SEARCHES_LEFT:
        raise NotEnoughSearches(f"only {left} SerpApi searches left this month (the scan needs {MIN_SEARCHES_LEFT})")
    return left


def known_shops(run_paths: list[str] | None) -> dict[str, list[dict]]:
    """{normalized area name: the shops a saved full report lists in its area}, read from run files. No calls."""
    out: dict[str, list[dict]] = {}
    for path in run_paths or []:
        with open(path, encoding="utf-8") as f:
            run = json.load(f)
        universe = (((run.get("stages") or {}).get("competitors") or {}).get("data") or {}).get("universe") or []
        out[area._norm(run.get("area"))] = [p for p in universe if p.get("in_area", True)]
    return out


def collect(concept: str, entries: list[dict] | None = None, refresh: bool = False, today: date | None = None,
            max_searches: int | None = None, known: dict[str, list[dict]] | None = None) -> dict:
    """Scan every neighborhood on the list (a few at a time), fill in missing ratings, and fetch the licenses for
    their ZIP codes. At most max_searches live searches (MAX_SEARCHES when not given). known: see known_shops."""
    today = today or date.today()
    entries = neighborhoods.scan_list() if entries is None else entries
    budget = MAX_SEARCHES if max_searches is None else max_searches
    serp.start_run()
    cap, serp.MAX_CALLS_PER_RUN = serp.MAX_CALLS_PER_RUN, min(serp.MAX_CALLS_PER_RUN, budget)
    try:
        with ThreadPoolExecutor(max_workers=max(min(len(entries), MAX_WORKERS), 1)) as pool:
            scanned = list(pool.map(lambda e: scan_one(concept, e, refresh, (known or {}).get(area._norm(e.get("name")))), entries))
        hoods = [h for h in scanned if h]
        kept, twice = neighborhoods.dedupe([(h["name"], h["shops"]) for h in hoods if h["shops"] is not None])
        for h in hoods:
            h["shops"] = kept.get(h["name"])
        filled, not_filled = fill_ratings(hoods, refresh)
    finally:
        serp.MAX_CALLS_PER_RUN = cap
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
            "in_two_neighborhoods": twice, "ratings_filled": filled, "ratings_not_filled": not_filled, "licenses": licenses,
            "serpapi": {"live": counts["live"], "cached": counts["cached"], "cap": budget}}


def save(raw: dict) -> str:
    os.makedirs(RUNS_DIR, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", raw["concept"].lower()).strip("-")
    path = os.path.join(RUNS_DIR, f"{slug}-scan-{datetime.now():%Y%m%d-%H%M%S}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({**raw, "measures": neighborhoods.measures(raw)}, f, ensure_ascii=False, indent=1)
    return path


def latest(concept: str) -> str | None:
    """The newest saved scan for a concept."""
    slug = re.sub(r"[^a-z0-9]+", "-", concept.lower()).strip("-")
    files = sorted(f for f in (os.listdir(RUNS_DIR) if os.path.isdir(RUNS_DIR) else []) if f.startswith(f"{slug}-scan-"))
    return os.path.join(RUNS_DIR, files[-1]) if files else None


# ---------- printing ----------

def _n(x, form: str = "{:,}") -> str:
    return "-" if x is None else form.format(x)


def print_matches(entries: list[dict]) -> None:
    print("MATCHED POLYGONS")
    for e in entries:
        m = neighborhoods.resolve(e)
        if not m:
            print(f"  {e['name']:34} no match in the layer")
            continue
        also = f"; the layer also has {', '.join(m['also_in_layer'])}" if m["also_in_layer"] else ""
        print(f"  {e['name']:34} -> {m['layer_name']} ({m['layer_sub_type'] or m['layer_type']}), {m['matched_by']}{also}")


def print_coverage(out: dict) -> None:
    print("\nCOVERAGE (per page: results / in the area / this kind and in the area)")
    for r in out["rows"]:
        s = r["search"] or {}
        pages = "  ".join(f"p{i + 1}: {p['results']}/{p['in_area']}/{p['of_kind_in_area']}" for i, p in enumerate(s.get("pages") or []))
        print(f"  {r['name'][:37]:38} {s.get('zoom')}z  {len(s.get('pages') or [])} page(s)  {pages:44} "
              f"{'complete' if r['complete'] else 'NOT complete'}: {r['coverage']}"
              + (f"; plus {', '.join(s['from_full_report'])} from the full report's own search" if s.get("from_full_report") else ""))
    filled, missed = out["ratings_filled"], out["ratings_not_filled"]
    print(f"\nRATINGS FILLED BY PLACE LOOKUP: {len(filled)} of {len(filled) + len(missed)}")
    for d in filled:
        print(f"  {d['neighborhood'][:37]:38} {d['name']}: {d['rating']} from {d['review_count']:,} ratings")
    for d in missed:
        print(f"  {d['neighborhood'][:37]:38} {d['name']}: still unrated ({d['why']})")


def print_rows(out: dict) -> None:
    rows = out["rows"]
    print(f"\n{out['concept'].upper()}: {out['shops_scanned']} shops in {len(rows)} neighborhoods, as of {out['as_of']}. "
          f"Median review count of all scanned shops: {_n(out['median_review_count_all_shops'], '{:,.0f}')}.")
    print(f"{'neighborhood':38}{'shops':>6}{'rated':>6}{'median':>7}{'lead':>5}{'below':>9}{'late':>9}"
          f"{'residents':>10}{'med age':>8}{'per 10k':>8}  enough data?")
    for r in rows:
        if r.get("error"):
            print(f"{r['name'][:37]:38}  the map search failed, so its shops are unknown ({r['error']})")
            continue
        late = r["open_past_10pm_weeknights"]
        print(f"{r['name'][:37]:38}{r['shop_count']:>6}{r['rated_shops']:>6}{_n(r['median_rating'], '{:.2f}'):>7}"
              f"{r['strong_leaders']['count']:>5}{str(r['well_known_below_typical']['count']) + ' of ' + str(r['well_known_shops']):>9}"
              f"{str(late['shops']) + ' of ' + str(late['shops_with_hours']):>9}{_n(r['residents']):>10}"
              f"{_n(r['median_age'], '{:.1f}'):>8}{_n(r['shops_per_10k_residents'], '{:.1f}'):>8}  "
              + ("yes" if r["enough_data"] else "NO: " + "; ".join(r["not_enough_data"])))
    print("\nColumns: lead = strong leaders; below = well-known shops rated below typical, of well-known shops; late = open past "
          "10 PM on a typical weeknight, of shops with posted hours; per 10k = shops per 10,000 residents.")
    for r in rows:
        if r.get("other_kinds"):
            print(f"  not this kind of shop, left out in {r['name']}: " + ", ".join(f"{o['name']} ({o['type']})" for o in r["other_kinds"]))
    if out["in_two_neighborhoods"]:
        print("In two areas, kept in one: " + "; ".join(f"{x['name']} ({x['kept_in']}, not {', '.join(x['also_in'])})" for x in out["in_two_neighborhoods"]))
    if out["not_matched"]:
        print("Not in the layer: " + ", ".join(out["not_matched"]))


def main() -> int:
    ap = argparse.ArgumentParser(description="Where to open: scan neighborhoods for a concept.")
    ap.add_argument("concept", nargs="?")
    ap.add_argument("--list", dest="list_path", help="a scan list other than data/scan_neighborhoods.json")
    ap.add_argument("--refresh", action="store_true", help="search again even when a cached copy is under 7 days old")
    ap.add_argument("--show", metavar="SCAN.json", help="print a saved scan, with no calls")
    ap.add_argument("--matches", action="store_true", help="print how the scan list matches the layer, and stop")
    ap.add_argument("--max-searches", type=int, default=None, help=f"live searches this scan may make (default {MAX_SEARCHES})")
    ap.add_argument("--with-run", action="append", metavar="RUN.json",
                    help="a saved full report for one of the neighborhoods: shops its own search listed are added to the scan's list")
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    if args.show:
        with open(args.show, encoding="utf-8") as f:
            raw = json.load(f)
        out = neighborhoods.measures(raw)
        print_coverage(out)
        print_rows(out)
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
    raw = collect(args.concept, entries, args.refresh, max_searches=args.max_searches, known=known_shops(args.with_run))
    path = save(raw)
    out = neighborhoods.measures(raw)
    print_coverage(out)
    print_rows(out)
    after = serp.serpapi_usage().get("plan_searches_left")
    print(f"\nSerpApi calls used: {raw['serpapi']['live']} live (cap {raw['serpapi']['cap']}), {raw['serpapi']['cached']} from the 7-day cache "
          f"({_n(after)} searches left this month).")
    print(f"Saved: {os.path.relpath(path, cache.ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
