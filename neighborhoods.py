"""Where to open: neighborhoods side by side. Plain Python, standard library only: no network, no Claude.

scan.py collects map searches per neighborhood; this module does everything that is arithmetic:

  scan_list()        the neighborhoods to compare, from data/scan_neighborhoods.json (editable)
  resolve(entry)     which feature of the City layer an entry means, and how it was matched
  zoom_for(polys)    the map zoom whose view roughly fits the polygon's bounding box
  of_kind(shop)      whether a map result is this kind of shop at all: Google's main type says so, or its name
                     does (a search for bubble tea also lists noodle restaurants and a game store)
  in_area_only()     the shops inside the polygon or on its boundary streets: the report's own area rule
  another_page()     whether the next page of results is worth a search
  dedupe()           each shop in one neighborhood only, by place_id
  measures(raw)      one row per neighborhood, with every measure and whether its data is enough to rank

Polygons: a Community Reporting Area wherever the layer has one (by name, or as a part of a joined name such
as "Northgate/Maple Leaf"); a regional or urban center only where there is no reporting area, and labeled so.
A row is named as the layer names it.

The layer ("Seattle Neighborhoods - Top 50 American Community Survey Data", see area.py) has no college
enrollment and no 18-to-24 field, and its only adult band (18 to 64) is 72 to 93 percent everywhere. The
youth measure is therefore the median age (lower is younger). It has no median household income either:
per-capita income and the share of households at $100,000 or more are shown as context and never scored.

License counts are ZIP-level: every drink-shop license started in the last 18 months in the ZIP codes a
neighborhood's shops sit in. A ZIP reaches past a neighborhood and two neighborhoods can share one, so the
count is labeled ZIP-level wherever it appears. E3's privacy rules hold: trade name, start date, street
address and ZIP only.
"""
from __future__ import annotations

import json
import math
import os
import re
import statistics
from datetime import date

import analyze
import area
import extras
import facts
import rank
import settings

SCAN_LIST = os.path.join(area.ROOT, "data", "scan_neighborhoods.json")
PEOPLE_FIELDS = {
    "residents": ("TOTAL_POPULATION", "total population"),
    "median_age": ("Median_Age", "median age: the youth measure, because the layer has no college-enrollment or 18-to-24 field"),
    "adults_18_64": ("Working_Age_Adults_18_64", "adults aged 18 to 64: context only, it is 72 to 93 percent everywhere"),
    "per_capita_income": ("PER_CAPITA_INCOME", "income per person: context only; the layer has no median household income"),
    "households_100k_share": ("HH_INCOME_100K_MORE_PERC", "share of households with income of $100,000 or more: context only"),
}
LICENSE_LEVEL = "ZIP codes the neighborhood's shops sit in, not the neighborhood itself"
TYPE_LABEL = {"CRA": "Community Reporting Area"}        # the layer misspells this one; centers keep the layer's own sub type
SHOP_KEYS = ("name", "rating", "review_count", "hours", "place_id", "lat", "lng")
# What makes a place this kind of shop, by a word of the concept: the words that make Google's main type one of
# this kind (a tea, bubble tea, juice or dessert shop), and the words its name can hold (tea covers milk tea).
# A concept with no entry uses its own words for both.
KINDS = {"tea": {"main_type": ("tea", "teahouse", "juice", "dessert"), "name": ("tea", "boba", "matcha")}}
OTHER_MAIN_TYPE = ("restaurant",)        # a main type that says restaurant is a restaurant, whatever else it says
NAME_ENDINGS = ("s", "house", "shop", "room", "bar")     # "TeaHouse" holds tea; "Team" does not
SHARES = {          # the shares in the scores: (the row's count, the row's denominator), as measures() names them
    "share_not_open_late": "of shops with posted hours, those not open past 10 PM on a typical weeknight",
    "share_well_known_below_typical": "of well-known shops, those rated below typical",
}


# ---------- the list and the layer ----------

def scan_list(path: str | None = None) -> list[dict]:
    """The neighborhoods to compare, as [{"name", optional "layer_name", optional "layer_type"}]."""
    with open(path or SCAN_LIST, encoding="utf-8") as f:
        doc = json.load(f)
    return [{"name": e} if isinstance(e, str) else dict(e) for e in doc.get("neighborhoods") or []]


def _props(feature: dict) -> dict:
    return feature.get("properties") or {}


def kind_label(props: dict) -> str | None:
    return TYPE_LABEL.get(props.get("NEIGH_TYPE")) or (props.get("NEIGH_SUB_TYPE") or "").strip() or props.get("NEIGH_TYPE")


def resolve(entry: dict, layer: list[dict] | None = None) -> dict | None:
    """Which feature of the layer a scan-list entry means. A reporting area wherever one exists: the same name,
    else one whose joined name has the entry as a part ("Northgate/Maple Leaf" for "Northgate", "Pioneer
    Square/International District" for "Chinatown-International District"). A center of the same name only
    when there is no reporting area, and labeled so. layer_name and layer_type in the entry settle it by hand.
    None when nothing matches."""
    layer = area.features() if layer is None else layer
    by_hand = bool(entry.get("layer_name"))
    wanted = area._norm(entry.get("layer_name") or entry.get("name"))
    first, *rest = area.NEIGHBORHOOD_TYPES

    def found(feature: dict, how: str) -> dict:
        p = _props(feature)
        others = [_props(f) for f in layer if f is not feature and area._norm(_props(f).get("NEIGH_NAME")) == wanted]
        is_area = p.get("NEIGH_TYPE") == first
        return {"name": p.get("NEIGH_NAME"), "asked": entry.get("name"), "layer_name": p.get("NEIGH_NAME"),
                "layer_type": p.get("NEIGH_TYPE"), "layer_sub_type": kind_label(p), "neigh_no": p.get("NEIGH_NO"), "matched_by": how,
                "label": None if is_area else f"{kind_label(p)}: the layer has no reporting area of this name",
                "also_in_layer": [f"{o.get('NEIGH_NAME')} ({kind_label(o)})" for o in others]}

    def same(kind: str):
        return next((f for f in layer if _props(f).get("NEIGH_TYPE") == kind and area._norm(_props(f).get("NEIGH_NAME")) == wanted), None)

    if not wanted:
        return None
    if by_hand:
        kinds = [entry["layer_type"]] if entry.get("layer_type") else list(area.NEIGHBORHOOD_TYPES)
        hit = next((f for f in (same(k) for k in kinds) if f), None)
        return found(hit, "set in the scan list") if hit else None
    if entry.get("layer_type"):
        hit = same(entry["layer_type"])
        return found(hit, "same name") if hit else None
    hit = same(first)
    if hit:
        return found(hit, "same name")
    for f in layer:                                    # a reporting area whose joined name has this one as a part
        parts = [area._norm(x) for x in re.split(r"/", _props(f).get("NEIGH_NAME") or "")]
        if _props(f).get("NEIGH_TYPE") == first and len(parts) > 1 and any(p and f" {p} " in f" {wanted} " for p in parts):
            return found(f, "part of the layer's name")
    hit = next((f for f in (same(k) for k in rest) if f), None)
    return found(hit, "same name, no reporting area") if hit else None


def feature_of(match: dict, layer: list[dict] | None = None) -> dict | None:
    layer = area.features() if layer is None else layer
    return next((f for f in layer if _props(f).get("NEIGH_NAME") == match["layer_name"]
                 and _props(f).get("NEIGH_TYPE") == match["layer_type"]), None)


def people(props: dict) -> dict:
    """Residents, age and income for one feature of the layer. A field the layer leaves empty is None."""
    pop, adults, rich = props.get("TOTAL_POPULATION"), props.get("Working_Age_Adults_18_64"), props.get("HH_INCOME_100K_MORE_PERC")
    return {"residents": pop, "median_age": props.get("Median_Age"), "adults_18_64": adults,
            "adults_18_64_share": round(adults / pop, 3) if pop and adults is not None else None,
            "per_capita_income": props.get("PER_CAPITA_INCOME"),
            "households_100k_share": None if rich is None else round(rich / 100, 3),
            "area_sq_mi": None if props.get("AREA_SQMI") is None else round(props["AREA_SQMI"], 2),
            "acs_vintage": props.get("ACS_VINTAGE")}


def box_miles(polys) -> tuple[float, float]:
    """(width, height) of the polygons' bounding box, in miles."""
    pts = [p for poly in polys for p in poly[0]]
    lats, lngs = [p[0] for p in pts], [p[1] for p in pts]
    middle = math.radians((max(lats) + min(lats)) / 2)
    return ((max(lngs) - min(lngs)) * area.MILES_PER_DEGREE * math.cos(middle), (max(lats) - min(lats)) * area.MILES_PER_DEGREE)


def zoom_for(polys) -> int:
    """The map zoom whose view roughly fits the polygon's bounding box: 16z for a small neighborhood (its longer
    side at most SCAN_SMALL_MAX_SIDE_MI; a 16z view is about a mile wide), 15z for a large one."""
    return settings.SCAN_ZOOM_SMALL if max(box_miles(polys)) <= settings.SCAN_SMALL_MAX_SIDE_MI else settings.SCAN_ZOOM_LARGE


# ---------- shops ----------

def place(result: dict) -> dict:
    """One map result as a shop. Unknown stays None: a rating is never filled in by guessing."""
    gps = result.get("gps_coordinates") or {}
    return {"name": result.get("title"), "rating": result.get("rating"), "review_count": result.get("reviews"),
            "hours": result.get("operating_hours"), "place_id": result.get("place_id"), "data_id": result.get("data_id"),
            "lat": gps.get("latitude"), "lng": gps.get("longitude"), "address": result.get("address"),
            "zip": extras.zip_of(result.get("address")), "type": result.get("type"), "types": result.get("types"),
            "position": result.get("position")}


def _words(text: str | None) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", (text or "").lower().replace("'", "")))


def kind_rule(concept: str) -> dict[str, set[str]]:
    """{"main_type": words, "name": words} for a concept: see KINDS."""
    words = {w for w in _words(concept) if len(w) >= 3}
    for key, rule in KINDS.items():
        if key in words:
            return {"main_type": set(rule["main_type"]), "name": set(rule["name"])}
    return {"main_type": set(words), "name": set(words)}


def main_type(shop: dict) -> str | None:
    """Google's main type for a place: the one a place lookup gave (main_type), else the one the map search listed."""
    return shop.get("main_type") or shop.get("type")


def type_is_kind(type_text: str | None, concept: str) -> bool:
    """Is this Google type one of this kind of shop? "Bubble tea store", "Tea house", "Juice shop" and "Dessert
    shop" are, for bubble tea; "Cafe" is not, and neither is anything that says restaurant ("Dessert restaurant")."""
    said = _words(type_text)
    return bool(said & kind_rule(concept)["main_type"]) and not said & set(OTHER_MAIN_TYPE)


def name_is_kind(name: str | None, concept: str) -> bool:
    """Does the name hold one of the concept's words: as a word ("MACU TEA", "Boba Up"), at the end of one
    ("heytea", "ComeBuyTEA") or at the start of a compound ("TeaHouse")? "Team" and "Steakhouse" do not count."""
    words = kind_rule(concept)["name"]
    for token in _words(name):
        for w in words:
            if token == w or (token.endswith(w) and len(token) > len(w)) or (token.startswith(w) and token[len(w):] in NAME_ENDINGS):
                return True
    return False


def why_kind(shop: dict, concept: str) -> str | None:
    """Why a place counts as this kind of shop: "main type", "name", or None when it does not."""
    if type_is_kind(main_type(shop), concept):
        return "main type"
    return "name" if name_is_kind(shop.get("name"), concept) else None


def of_kind(shop: dict, concept: str) -> bool:
    """Is this map result the kind of shop the concept means? Only when Google's main type is one of this kind
    (a tea, bubble tea, juice or dessert shop), or its name holds one of the concept's words (tea, boba, matcha).
    A secondary type does not count: a restaurant whose main type is a restaurant is out even when another of
    its types mentions tea, and so is a cafe that is not named for tea."""
    return why_kind(shop, concept) is not None


def type_unverified(shop: dict, concept: str) -> bool:
    """True when a place is kept on its listed type alone, and that type may not be its main type. The map search
    lists the type that matches the search first: every scanned place with "Bubble tea store" among its types
    has it first, a grocery and a hot pot restaurant included. So when the listed type holds the concept's own
    words, the place has other types that are not this kind, its name does not settle it and no place lookup
    has given its main type, the main type is not known from the search."""
    if shop.get("main_type") or name_is_kind(shop.get("name"), concept) or not type_is_kind(shop.get("type"), concept):
        return False
    asked = {w for w in _words(concept) if len(w) >= 3}
    if not asked <= _words(shop.get("type")):
        return False
    return any(not type_is_kind(t, concept) for t in (shop.get("types") or [])[1:])


def in_area_only(shops: list[dict], shape: dict) -> list[dict]:
    """The shops in the area by the report's own rule: inside the polygon, or on a boundary street (within the
    buffer). Each comes back with where it sits and its distance to the edge. A shop with no coordinates is
    left out: a scan cannot say which neighborhood it is in."""
    out = []
    for s in shops:
        if s.get("lat") is None or s.get("lng") is None:
            continue
        at = area.locate(shape, s["lat"], s["lng"])
        if at["in_area"]:
            out.append({**s, "where": at["where"], "edge_miles": at["edge_miles"]})
    return out


def another_page(page: list[dict], shape: dict, concept: str) -> bool:
    """The next page is worth a search while the last one was full and still mostly local: SCAN_NEXT_PAGE_MIN_INSIDE
    or more of its shops are this kind and in the area. Fewer means the search has run past the neighborhood."""
    if len(page) < settings.SCAN_PAGE_SIZE:
        return False
    return len([s for s in in_area_only(page, shape) if of_kind(s, concept)]) >= settings.SCAN_NEXT_PAGE_MIN_INSIDE


def shop_key(shop: dict) -> str:
    """A shop's identity: its place_id; without one, its name and coordinates."""
    return shop.get("place_id") or f"{(shop.get('name') or '').strip().lower()}@{shop.get('lat')},{shop.get('lng')}"


def dedupe(found: list[tuple[str, list[dict]]]) -> tuple[dict[str, list[dict]], list[dict]]:
    """Each shop belongs to one neighborhood. A shop inside one polygon and on the boundary street of another
    belongs to the one it is inside; otherwise to the first on the list that holds it. Returns
    ({neighborhood: shops}, [{"name", "place_id", "kept_in", "also_in"}] for shops two neighborhoods held)."""
    order = {hood: i for i, (hood, _) in enumerate(found)}
    claims: dict[str, list[tuple[tuple, str, dict]]] = {}
    for hood, shops in found:
        seen = set()
        for s in shops:
            key = shop_key(s)
            if key in seen:
                continue
            seen.add(key)
            claims.setdefault(key, []).append(((0 if s.get("where", "inside") == "inside" else 1, order[hood]), hood, s))
    owner = {key: min((rank, hood) for rank, hood, _ in c)[1] for key, c in claims.items()}
    out: dict[str, list[dict]] = {hood: [] for hood, _ in found}
    twice = []
    for hood, shops in found:
        seen = set()
        for s in shops:
            key = shop_key(s)
            if key in seen or owner[key] != hood:
                continue
            seen.add(key)
            out[hood].append(s)
    for key, c in claims.items():
        if len(c) > 1:
            kept = owner[key]
            twice.append({"name": c[0][2].get("name"), "place_id": c[0][2].get("place_id"), "kept_in": kept,
                          "also_in": [hood for _, hood, _ in c if hood != kept]})
    return out, twice


# ---------- measures ----------

def _median(values: list[float]) -> float | None:
    return statistics.median(values) if values else None


def license_block(licenses: dict | None, shops: list[dict], today: date) -> dict | None:
    """New drink-shop licenses in the ZIP codes these shops sit in, counted by kind. None when there is nothing
    to count from: no license data, or no shop with a ZIP."""
    zips = sorted({s["zip"] for s in shops if s.get("zip")})
    if not licenses or not zips or licenses.get("rows") is None:
        return None
    rows = [r for r in licenses["rows"] if (r.get("zip") or "")[:5] in zips]
    listed = [{"name": s.get("name"), "address": s.get("address")} for s in shops]
    found = extras.new_arrivals({**licenses, "rows": rows}, listed, today)["arrivals"]
    return {"level": "ZIP", "level_note": LICENSE_LEVEL, "zips": zips, "since": licenses.get("since"),
            **extras.license_counts(found), "kind_rule": "by trade name; a license matched to a listed shop counts as tea",
            "note": extras.CHAIN_NOTE,
            "licenses": [{k: r.get(k) for k in ("trade_name", "license_start_date", "street_address", "zip", "kind", "on_maps")} for r in found]}


def coverage(search: dict | None) -> tuple[bool, str]:
    """(is the neighborhood's count complete, why). Complete when the last page fetched had fewer than
    SCAN_NEXT_PAGE_MIN_INSIDE shops of this kind in the area, or the results ran out."""
    search = search or {}
    pages = search.get("pages") or []
    if search.get("error") or not pages:
        return False, f"the map search failed: {search.get('error') or 'no page came back'}"
    if search.get("page_error"):
        return False, f"a later page failed: {search['page_error']}"
    last = pages[-1]
    if last["results"] < settings.SCAN_PAGE_SIZE:
        return True, "the results ran out"
    if last["of_kind_in_area"] < settings.SCAN_NEXT_PAGE_MIN_INSIDE:
        return True, f"the last page had fewer than {settings.SCAN_NEXT_PAGE_MIN_INSIDE} shops of this kind in the area"
    return False, f"page {len(pages)} still had {last['of_kind_in_area']} shops of this kind in the area: there may be more"


def shrink_shares(rows: list[dict]) -> dict:
    """Pull every share in the scores toward the share across all scanned shops (rank.shrink, with the weight of
    SCAN_SHARE_PRIOR_SHOPS shops), so three of four shops does not swing a ranking. Each row keeps its raw share
    under the measure's id and gets the shrunk one under id + "_shrunk"; a row with no shops to take the share
    over sits at the overall share. Returns the overall shares: {measure: {"count", "of", "share", "weight_shops"}}."""
    weight = settings.SCAN_SHARE_PRIOR_SHOPS

    def counts(r: dict) -> dict[str, tuple[int, int]]:
        late = r.get("open_past_10pm_weeknights") or {}
        with_hours = late.get("shops_with_hours") or 0
        return {"share_not_open_late": (with_hours - (late.get("shops") or 0), with_hours),
                "share_well_known_below_typical": ((r.get("well_known_below_typical") or {}).get("count") or 0, r.get("well_known_shops") or 0)}

    scanned = [r for r in rows if r.get("shops") is not None]
    overall = {}
    for m in SHARES:
        k, n = sum(counts(r)[m][0] for r in scanned), sum(counts(r)[m][1] for r in scanned)
        overall[m] = {"count": k, "of": n, "share": round(k / n, 4) if n else None, "weight_shops": weight, "what": SHARES[m]}
    for r in rows:
        for m in SHARES:
            k, n = counts(r)[m] if r.get("shops") is not None else (0, 0)
            shrunk = rank.shrink(k, n, overall[m]["share"], weight) if r.get("shops") is not None else None
            r[m + rank.SHRUNK] = None if shrunk is None else round(shrunk, 4)
    return overall


def measures(raw: dict, today: date | None = None) -> dict:
    """One row per neighborhood from a collected scan (scan.collect). Pure: the same scan gives the same rows.
    A row has enough data to rank when its count is complete and at least SCAN_MIN_RATED of its shops have a rating.
    A row with fewer than SCAN_THIN_SHOPS shops is Thin (how_sure): what it shows rests on a handful of shops."""
    today = today or facts.as_date(raw.get("as_of")) or date.today()
    hoods = raw.get("neighborhoods") or []
    everyone = [s for h in hoods for s in h.get("shops") or []]
    typical_reviews = _median([s["review_count"] for s in everyone if s.get("review_count") is not None])
    rows = []
    for h in hoods:
        folk, layer = h.get("people") or {}, h.get("layer") or {}
        complete, why = coverage(h.get("search"))
        base = {"name": h.get("name"), "asked": layer.get("asked"), "layer_name": layer.get("layer_name"),
                "layer_type": layer.get("layer_type"), "layer_label": layer.get("label"),
                "residents": folk.get("residents"), "median_age": folk.get("median_age"),
                "adults_18_64_share": folk.get("adults_18_64_share"), "per_capita_income": folk.get("per_capita_income"),
                "households_100k_share": folk.get("households_100k_share"), "area_sq_mi": folk.get("area_sq_mi"),
                "search": h.get("search"), "complete": complete, "coverage": why}
        if h.get("shops") is None:        # the search failed: every shop measure is unknown, none is zero
            rows.append({**base, "error": (h.get("search") or {}).get("error") or "search failed",
                         "shop_count": None, "enough_shops": None, "rated_shops": None, "median_rating": None,
                         "strong_leaders": None, "well_known_shops": None, "well_known_below_typical": None,
                         "open_past_10pm_weeknights": None, "share_not_open_late": None, "share_well_known_below_typical": None,
                         "shops_per_10k_residents": None, "new_licenses": None, "other_kinds": None, "how_sure": None,
                         "enough_data": False, "not_enough_data": [why], "shops": None})
            continue
        shops = h.get("shops") or []
        rated = [s for s in shops if s.get("rating") is not None]
        known = [s for s in rated if s.get("review_count") is not None and typical_reviews is not None and s["review_count"] > typical_reviews]
        leaders = [s["name"] for s in known if s["rating"] >= settings.LEADER_MIN_RATING]
        below = [s["name"] for s in known if s["rating"] < settings.BELOW_TYPICAL_RATING]
        per_day = analyze.hours_per_day([{"name": s["name"], "hours_week": s.get("hours")} for s in shops])
        late, with_hours, late_names = facts.weeknights_late({"hours_gap": {"per_day": per_day}})
        residents = folk.get("residents")
        centroid = layer.get("centroid") or {}
        for s in shops:
            if centroid and s.get("lat") is not None and s.get("lng") is not None:
                s["distance_miles"] = round(analyze.miles_between((centroid["lat"], centroid["lng"]), (s["lat"], s["lng"])), 2)
        short = ([] if complete else [f"its count is not complete ({why})"]) + (
            [] if len(rated) >= settings.SCAN_MIN_RATED else [f"only {len(rated)} of its shops have a rating (it needs {settings.SCAN_MIN_RATED})"])
        rows.append({
            **base, "error": None, "shop_count": len(shops), "enough_shops": len(shops) >= settings.SCAN_MIN_SHOPS,
            "rated_shops": len(rated), "median_rating": _median([s["rating"] for s in rated]),
            "strong_leaders": {"count": len(leaders), "names": leaders},
            "well_known_shops": len(known),
            "well_known_below_typical": {"count": len(below), "names": below},
            "open_past_10pm_weeknights": {"shops": late, "shops_with_hours": with_hours, "names": late_names},
            "share_not_open_late": round(1 - late / with_hours, 4) if with_hours else None,
            "share_well_known_below_typical": round(len(below) / len(known), 4) if known else None,
            "shops_per_10k_residents": round(len(shops) / residents * 10_000, 1) if residents else None,
            "new_licenses": license_block(raw.get("licenses"), shops, today),
            "other_kinds": [{k: v for k, v in o.items() if k != "place_id"} for o in h.get("other_kinds") or []],
            "how_sure": "Thin" if len(shops) < settings.SCAN_THIN_SHOPS else "Fair",
            "enough_data": not short, "not_enough_data": short,
            "shops": [{**{k: s.get(k) for k in SHOP_KEYS}, "type": s.get("type"), "main_type": s.get("main_type"),
                       "kind_by": why_kind(s, raw.get("concept") or ""), "zip": s.get("zip"), "where": s.get("where"),
                       "rating_source": s.get("rating_source"), "distance_miles": s.get("distance_miles")} for s in shops],
        })
    overall = shrink_shares(rows)
    return {
        "concept": raw.get("concept"), "as_of": raw.get("as_of"), "shops_scanned": len(everyone),
        "median_review_count_all_shops": typical_reviews, "overall_shares": overall,
        "rules": {"area": f"inside the neighborhood's polygon or within {settings.AREA_BUFFER_MI:g} mile of its edge: the report's own area rule",
                  "kind": "a place counts when Google's main type is this kind of shop (for bubble tea: a tea, bubble tea, juice or "
                          "dessert shop) or its name holds one of the concept's words; a secondary type does not count, and a main "
                          "type that says restaurant never does",
                  "shares": f"a share in the scores is pulled toward the share across all scanned shops, with the weight of "
                            f"{settings.SCAN_SHARE_PRIOR_SHOPS} shops: (count + {settings.SCAN_SHARE_PRIOR_SHOPS} x overall share) / "
                            f"(shops + {settings.SCAN_SHARE_PRIOR_SHOPS}); the table shows the raw share",
                  "how_sure": f"a neighborhood with fewer than {settings.SCAN_THIN_SHOPS} shops is Thin, the others Fair",
                  "complete": f"a count is complete when the last page had fewer than {settings.SCAN_NEXT_PAGE_MIN_INSIDE} shops of this kind in the area, or the results ran out",
                  "enough_data": f"a complete count and at least {settings.SCAN_MIN_RATED} rated shops; otherwise the neighborhood is shown and not ranked",
                  "strong_leader": f"rating {settings.LEADER_MIN_RATING} or higher and more reviews than the median of all scanned shops",
                  "well_known_below_typical": f"more reviews than that median and a rating below {settings.BELOW_TYPICAL_RATING}",
                  "open_late": "open past 10 PM on a typical weeknight (Monday to Thursday), from posted hours",
                  "youth": PEOPLE_FIELDS["median_age"][1], "income": PEOPLE_FIELDS["per_capita_income"][1],
                  "licenses": f"ZIP-level: {LICENSE_LEVEL}"},
        "rows": rows,
        "not_enough_data": [r["name"] for r in rows if not r["enough_data"]],
        "fewer_than_min_shops": [r["name"] for r in rows if r["enough_shops"] is False],
        "search_failed": [r["name"] for r in rows if r.get("error")],
        "in_two_neighborhoods": raw.get("in_two_neighborhoods") or [],
        "not_matched": raw.get("not_matched") or [],
        "ratings_filled": raw.get("ratings_filled") or [], "ratings_not_filled": raw.get("ratings_not_filled") or [],
        "types_checked": raw.get("types_checked") or [], "types_not_checked": raw.get("types_not_checked") or [],
        "ratings_by_name": raw.get("ratings_by_name") or [],
    }
