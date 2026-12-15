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

The map search lists the type that matches the search first, so a grocery or a hot pot restaurant that also
sells bubble tea comes back as a "Bubble tea store". With --verify-types, a place kept on such a listed type
alone (neighborhoods.type_unverified) is looked up by its place id too: the lookup gives Google's types with
the main type first, and a place whose main type is not this kind of shop is left out.

A shop the place lookup cannot rate can be searched once by its name and address (--rate-by-name "<shop>"):
the rating is taken only from a result with the same place id, never from a look-alike.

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
import keys as keyring
import enrich
import neighborhoods
import offline
import serp
import settings

log = logging.getLogger(__name__)
SRC = "Google Maps (SerpApi), searched from the middle of each neighborhood"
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
            "other_kinds": [{"name": s["name"], "type": s.get("type"), "place_id": s.get("place_id")} for s in others]}


NOT_THIS_TIME = "not looked up in this scan"


def look_up(hoods: list[dict], concept: str | None = None, refresh: bool = False, only: list[str] | None = None,
            types: bool = False) -> dict:
    """One place lookup by place id (7-day cache) for every shop that needs one:
    - a shop Google listed without a rating: the rating and the number of ratings come from Google's own
      figures or its rating summary, never a guess;
    - with types, a shop kept on a listed type that may not be its main type (neighborhoods.type_unverified):
      the lookup gives Google's types, main type first, saved on the shop as main_type.
    A lookup that fails, or comes back without what was asked of it, is asked once more, fresh; never a third
    time. What the 7-day cache already holds is the answer, a missing rating included: it is not asked again
    within the week (unless refresh), except for a copy saved before types were kept. only: the neighborhoods (as the scan names them or as the list asks for them) that may be looked up
    live; the others take what the cache already holds and nothing else. Neighborhoods with the fewest rated
    shops go first, so a short budget is spent where it decides most.
    Returns {"ratings_filled", "ratings_not_filled", "types_checked", "types_not_checked"}."""
    wanted = None if only is None else {area._norm(n) for n in only}

    def live(h: dict) -> bool:
        return wanted is None or bool({area._norm(h["name"]), area._norm((h.get("layer") or {}).get("asked"))} & wanted)

    todo = []
    for i, h in enumerate(hoods):
        rated = sum(1 for s in h.get("shops") or [] if s.get("rating") is not None)
        for s in h.get("shops") or []:
            need_rating = s.get("rating") is None
            need_type = bool(concept) and neighborhoods.type_unverified(s, concept)
            if s.get("place_id") and (need_rating or (need_type and types)):
                todo.append((rated, i, h["name"], s, need_rating, need_type and types, live(h)))
    todo.sort(key=lambda t: t[:2])

    def one(item) -> dict:
        _, _, hood, shop, need_rating, need_type, may_call = item
        params, keep = enrich.place_params(shop), enrich._stamped(enrich.trim_place)
        found, why = None, NOT_THIS_TIME
        held = None if refresh and may_call else cache.read(serp.NAMESPACE, cache.key_of(params), ttl=WEEK)
        settled = held is not None and (not need_type or bool(held.get("types")))
        if settled or not may_call:
            found = held
        for attempt in () if settled or not may_call else (1, 2):
            fresh = attempt == 2
            try:
                got = serp.search({**params, "no_cache": "true"} if fresh else params, refresh=refresh or fresh or held is not None,
                                  ttl=WEEK, keep=keep)
            except offline.OfflineError:
                raise
            except RuntimeError as e:
                why = serp.scrub(str(e))
                if isinstance(e, serp.SerpApiUnavailable):
                    break
                continue
            if fresh:
                cache.write(serp.NAMESPACE, cache.key_of(params), got)
            found = got
            if (not need_rating or enrich.listed_rating(got)[0] is not None) and (not need_type or got.get("types")):
                break
        out = {"name": shop["name"], "neighborhood": hood}
        if need_rating:
            rating, count = enrich.listed_rating(found) if found else (None, None)
            if rating is None:
                out["rating"] = {"filled": False, "why": "the place lookup has no rating either" if found else why}
            else:
                shop.update(rating=rating, review_count=count, rating_source=enrich.SRC_RATING)
                out["rating"] = {"filled": True, "rating": rating, "review_count": count}
        if need_type:
            kinds = (found or {}).get("types") or []
            if kinds:
                shop.update(main_type=kinds[0], main_types=kinds, main_type_source=enrich.SRC_PLACE_TYPE)
                out["type"] = {"checked": True, "listed_as": shop.get("type"), "main_type": kinds[0],
                               "this_kind": neighborhoods.of_kind(shop, concept)}
            else:
                out["type"] = {"checked": False, "listed_as": shop.get("type"),
                               "why": "the place lookup lists no type" if found else why}
        return out

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        done = list(pool.map(one, todo))
    flat = lambda d, key: {"name": d["name"], "neighborhood": d["neighborhood"], **d[key]}  # noqa: E731
    not_asked = [{"name": s["name"], "neighborhood": h["name"], "checked": False, "listed_as": s.get("type"),
                  "why": "main types are checked only with --verify-types"}
                 for h in hoods for s in h.get("shops") or [] if concept and not types and neighborhoods.type_unverified(s, concept)]
    return {"ratings_filled": [flat(d, "rating") for d in done if (d.get("rating") or {}).get("filled")],
            "ratings_not_filled": [flat(d, "rating") for d in done if "rating" in d and not d["rating"]["filled"]],
            "types_checked": [flat(d, "type") for d in done if (d.get("type") or {}).get("checked")],
            "types_not_checked": [flat(d, "type") for d in done if "type" in d and not d["type"]["checked"]] + not_asked}


SRC_NAME_SEARCH = "Google Maps search by name (SerpApi)"
PLACE_KEYS = ("title", "place_id", "data_id", "rating", "reviews", "type", "address", "gps_coordinates")


def trim_named(raw: dict) -> dict:
    """What may be stored of a search for one shop by name: the listing fields of the results, and of the single
    place Google answers with when the name is exact. Never photos, review text or a phone number."""
    place = raw.get("place_results") if isinstance(raw.get("place_results"), dict) else None
    return {**trim_search(raw), "place_results": None if not place else {k: place.get(k) for k in PLACE_KEYS}}


def name_params(shop: dict) -> dict:
    return {"engine": "google_maps", "type": "search", "q": " ".join(x for x in (shop.get("name"), shop.get("address")) if x),
            "hl": "en", "ll": f"@{shop['lat']:.6f},{shop['lng']:.6f},17z"}


def rate_by_name(hoods: list[dict], names: list[str] | None, refresh: bool = False) -> list[dict]:
    """One map search by name and address (7-day cache) for each named shop that is still unrated after the place
    lookup. The rating counts only when a result carries the shop's own place id (or data id): a shop with a
    similar name is never taken for it. Returns [{"name", "neighborhood", "filled", ...}], one per search."""
    wanted = {area._norm(n) for n in names or []}
    out = []
    for h in hoods:
        for s in h.get("shops") or []:
            if area._norm(s.get("name")) not in wanted or s.get("rating") is not None or s.get("lat") is None:
                continue
            row = {"name": s["name"], "neighborhood": h["name"], "filled": False}
            try:
                got = serp.search(name_params(s), refresh=refresh, ttl=WEEK, keep=trim_named)
            except offline.OfflineError:
                raise
            except RuntimeError as e:
                out.append({**row, "why": serp.scrub(str(e))})
                continue
            found = [r for r in [got.get("place_results")] + list(got.get("local_results") or []) if isinstance(r, dict)]
            same = [r for r in found if (s.get("place_id") and r.get("place_id") == s["place_id"])
                    or (s.get("data_id") and r.get("data_id") == s["data_id"])]
            rated = next((r for r in same if isinstance(r.get("rating"), (int, float))), None)
            if rated is None:
                out.append({**row, "why": "the search by name lists it without a rating too" if same
                            else "the search by name did not return this place"})
                continue
            count = rated.get("reviews") if isinstance(rated.get("reviews"), int) else None
            s.update(rating=float(rated["rating"]), review_count=count, rating_source=SRC_NAME_SEARCH)
            out.append({**row, "filled": True, "rating": float(rated["rating"]), "review_count": count})
    return out


def fill_ratings(hoods: list[dict], refresh: bool = False) -> tuple[list[dict], list[dict]]:
    """Look up every shop Google listed without a rating by its place id. Returns (filled, not filled)."""
    done = look_up(hoods, None, refresh)
    return done["ratings_filled"], done["ratings_not_filled"]


def drop_other_kinds(hoods: list[dict], concept: str) -> list[dict]:
    """After the place lookups: a shop whose main type turned out not to be this kind leaves its neighborhood's
    list for other_kinds. Returns [{"name", "neighborhood", "listed_as", "main_type"}] for the shops that left."""
    left = []
    for h in hoods:
        if h.get("shops") is None:
            continue
        stay = [s for s in h["shops"] if neighborhoods.of_kind(s, concept)]
        for s in h["shops"]:
            if s not in stay:
                left.append({"name": s["name"], "neighborhood": h["name"], "listed_as": s.get("type"), "main_type": s.get("main_type")})
                h["other_kinds"] = (h.get("other_kinds") or []) + [{"name": s["name"], "type": s.get("main_type"), "listed_as": s.get("type"),
                                                                    "place_id": s.get("place_id")}]
        h["shops"] = stay
    return left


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
            max_searches: int | None = None, known: dict[str, list[dict]] | None = None,
            lookups_in: list[str] | None = None, verify_types: bool = False, by_name: list[str] | None = None,
            keys: keyring.Keys | None = None, progress=None, min_left: int | None = None) -> dict:
    """Scan every neighborhood on the list (a few at a time), fill in missing ratings (and, with verify_types,
    check main types), and fetch the licenses for their ZIP codes. At most max_searches live searches
    (MAX_SEARCHES when not given). known: see known_shops. lookups_in: see look_up's only. by_name: shops to
    search once by name when the place lookup left them unrated (rate_by_name).
    keys: the run's API keys, held for the length of the scan (None keeps whatever is active). progress: called
    with "pages", "ratings" and "licenses" as each part starts. min_left: the floor of searches left this month
    below which no search goes live (serp.MIN_PLAN_LEFT when None; a live API scan checked first passes 0)."""
    with keyring.activate(keys):
        return _collect(concept, entries, refresh, today, max_searches, known, lookups_in, verify_types, by_name,
                        progress or (lambda step: None), min_left)


def _collect(concept, entries, refresh, today, max_searches, known, lookups_in, verify_types, by_name, progress, min_left) -> dict:
    today = today or date.today()
    entries = neighborhoods.scan_list() if entries is None else entries
    budget = MAX_SEARCHES if max_searches is None else max_searches
    serp.start_run(min_left=min_left)
    cap, serp.MAX_CALLS_PER_RUN = serp.MAX_CALLS_PER_RUN, min(serp.MAX_CALLS_PER_RUN, budget)
    try:
        progress("pages")
        with ThreadPoolExecutor(max_workers=max(min(len(entries), MAX_WORKERS), 1)) as pool:
            scanned = list(pool.map(lambda e: scan_one(concept, e, refresh, (known or {}).get(area._norm(e.get("name")))), entries))
        hoods = [h for h in scanned if h]
        kept, twice = neighborhoods.dedupe([(h["name"], h["shops"]) for h in hoods if h["shops"] is not None])
        for h in hoods:
            h["shops"] = kept.get(h["name"])
        progress("ratings")
        looked = look_up(hoods, concept, refresh, lookups_in, verify_types)
        left = drop_other_kinds(hoods, concept)
        named = rate_by_name(hoods, by_name, refresh)
    finally:
        serp.MAX_CALLS_PER_RUN = cap
    everyone = [{"name": s["name"], "address": s.get("address"), "in_area": True} for h in hoods for s in h["shops"] or []]
    progress("licenses")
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
            "in_two_neighborhoods": twice, "ratings_filled": looked["ratings_filled"],
            "ratings_not_filled": [d for d in looked["ratings_not_filled"] if d["name"] not in {x["name"] for x in left}
                                   and (d["name"], d["neighborhood"]) not in {(x["name"], x["neighborhood"]) for x in named if x["filled"]}],
            "ratings_by_name": named,
            "types_checked": looked["types_checked"], "types_not_checked": looked["types_not_checked"],
            "left_after_type_check": left, "licenses": licenses,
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
    for d in out.get("ratings_by_name") or []:
        print(f"  searched by name: {d['neighborhood'][:37]} / {d['name']}: "
              + (f"{d['rating']} from {d['review_count']:,} ratings" if d["filled"] and d.get("review_count") is not None
                 else f"{d['rating']}" if d["filled"] else f"still unrated ({d['why']})"))
    checked, unchecked = out.get("types_checked") or [], out.get("types_not_checked") or []
    if checked or unchecked:
        print(f"\nMAIN TYPES CHECKED BY PLACE LOOKUP: {len(checked)} of {len(checked) + len(unchecked)} "
              "(places kept on a listed type that may not be their main type)")
        for d in checked:
            print(f"  {d['neighborhood'][:37]:38} {d['name']}: listed as {d['listed_as']}, main type {d['main_type']}"
                  f" -> {'stays' if d['this_kind'] else 'OUT'}")
        for d in unchecked:
            print(f"  {d['neighborhood'][:37]:38} {d['name']}: listed as {d['listed_as']}, main type not checked ({d['why']})")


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
    print("        raw / shrunk shares: " + "; ".join(
        f"{r['name'][:14]} late {_n(r['share_not_open_late'], '{:.2f}')}/{_n(r['share_not_open_late_shrunk'], '{:.2f}')} "
        f"below {_n(r['share_well_known_below_typical'], '{:.2f}')}/{_n(r['share_well_known_below_typical_shrunk'], '{:.2f}')}"
        for r in rows if not r.get("error")))
    thin = [r["name"] for r in rows if r.get("how_sure") == "Thin"]
    if thin:
        print(f"Thin (fewer than {settings.SCAN_THIN_SHOPS} shops): " + ", ".join(thin))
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
    ap.add_argument("--lookups-in", action="append", metavar="NEIGHBORHOOD",
                    help="look places up live only in this neighborhood (repeatable); the others use what the cache holds")
    ap.add_argument("--verify-types", action="store_true",
                    help="look up places kept on a listed type that may not be their main type (one search each)")
    ap.add_argument("--rate-by-name", action="append", metavar="SHOP",
                    help="search this shop once by name when the place lookup left it unrated (repeatable; one search each)")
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
    raw = collect(args.concept, entries, args.refresh, max_searches=args.max_searches, known=known_shops(args.with_run),
                  lookups_in=args.lookups_in, verify_types=args.verify_types, by_name=args.rate_by_name)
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
    keyring.load_local_env()               # local development only: .env's settings and keys
    with keyring.activate(keyring.Keys.from_env()):
        sys.exit(main())
