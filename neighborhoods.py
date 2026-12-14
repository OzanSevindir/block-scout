"""Where to open: neighborhoods side by side. Plain Python, standard library only: no network, no Claude.

scan.py collects one map search per neighborhood; this module does everything that is arithmetic:

  scan_list()      the neighborhoods to compare, from data/scan_neighborhoods.json (editable)
  resolve(entry)   which feature of the City layer an entry means, and how it was matched
  people(props)    residents, the age band and income, from the layer's ACS fields
  inside_only()    the shops of one search that fall inside the neighborhood's polygon
  dedupe()         each shop in one neighborhood only, by place_id
  measures(raw)    one row per neighborhood, with every measure

The layer ("Seattle Neighborhoods - Top 50 American Community Survey Data", see area.py) has no 18-to-34 age
band and no median household income. The closest fields it does have are used and named as what they are:
adults aged 18 to 64 with the median age beside it, and per-capita income with the share of households at
$100,000 or more beside it. Nothing is estimated from them.

License counts are ZIP-level: every drink-shop license started in the last 18 months in the ZIP codes a
neighborhood's shops sit in. A ZIP reaches past a neighborhood and two neighborhoods can share one, so the
count is labeled ZIP-level wherever it appears. E3's privacy rules hold: trade name, start date, street
address and ZIP only.
"""
from __future__ import annotations

import json
import os
import re
import statistics
from datetime import date

import analyze
import area
import extras
import facts
import settings

SCAN_LIST = os.path.join(area.ROOT, "data", "scan_neighborhoods.json")
PEOPLE_FIELDS = {
    "residents": ("TOTAL_POPULATION", "total population"),
    "adults_18_64": ("Working_Age_Adults_18_64", "adults aged 18 to 64: the layer's closest band to 18-34"),
    "median_age": ("Median_Age", "median age, shown beside the age band because the band is wide"),
    "per_capita_income": ("PER_CAPITA_INCOME", "income per person: the layer has no median household income"),
    "households_100k_share": ("HH_INCOME_100K_MORE_PERC", "share of households with income of $100,000 or more"),
}
LICENSE_LEVEL = "ZIP codes the neighborhood's shops sit in, not the neighborhood itself"
TYPE_LABEL = {"CRA": "Community Reporting Area"}        # the layer misspells this one; centers keep the layer's own sub type
SHOP_KEYS = ("name", "rating", "review_count", "hours", "place_id", "lat", "lng")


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
    """Which feature of the layer a scan-list entry means: the same name (a reporting area before a center);
    else a reporting area whose name has the entry as one of its parts ("Pioneer Square/International District"
    for "Chinatown-International District"). layer_name and layer_type in the entry settle it by hand.
    None when nothing matches."""
    layer = area.features() if layer is None else layer
    by_hand = bool(entry.get("layer_name"))
    wanted = area._norm(entry.get("layer_name") or entry.get("name"))
    kinds = [entry["layer_type"]] if entry.get("layer_type") else list(area.NEIGHBORHOOD_TYPES)

    def found(feature: dict, how: str) -> dict:
        p = _props(feature)
        same_name = [_props(f) for f in layer if f is not feature and area._norm(_props(f).get("NEIGH_NAME")) == area._norm(p.get("NEIGH_NAME"))]
        return {"name": entry.get("name"), "layer_name": p.get("NEIGH_NAME"), "layer_type": p.get("NEIGH_TYPE"),
                "layer_sub_type": kind_label(p), "neigh_no": p.get("NEIGH_NO"), "matched_by": how,
                "also_in_layer": [f"{o.get('NEIGH_NAME')} ({kind_label(o)})" for o in same_name]}

    if not wanted:
        return None
    for kind in kinds:
        for f in layer:
            if _props(f).get("NEIGH_TYPE") == kind and area._norm(_props(f).get("NEIGH_NAME")) == wanted:
                return found(f, "set in the scan list" if by_hand else "same name")
    if by_hand:
        return None
    for kind in kinds:
        for f in layer:
            parts = [area._norm(x) for x in re.split(r"/", _props(f).get("NEIGH_NAME") or "")]
            if _props(f).get("NEIGH_TYPE") == kind and len(parts) > 1 and any(p and f" {p} " in f" {wanted} " for p in parts):
                return found(f, "part of the layer's name")
    return None


def feature_of(match: dict, layer: list[dict] | None = None) -> dict | None:
    layer = area.features() if layer is None else layer
    return next((f for f in layer if _props(f).get("NEIGH_NAME") == match["layer_name"]
                 and _props(f).get("NEIGH_TYPE") == match["layer_type"]), None)


def people(props: dict) -> dict:
    """Residents, the age band and income for one feature of the layer. A field the layer leaves empty is None."""
    pop, adults, rich = props.get("TOTAL_POPULATION"), props.get("Working_Age_Adults_18_64"), props.get("HH_INCOME_100K_MORE_PERC")
    return {"residents": pop, "adults_18_64": adults,
            "adults_18_64_share": round(adults / pop, 3) if pop and adults is not None else None,
            "median_age": props.get("Median_Age"), "per_capita_income": props.get("PER_CAPITA_INCOME"),
            "households_100k_share": None if rich is None else round(rich / 100, 3),
            "area_sq_mi": None if props.get("AREA_SQMI") is None else round(props["AREA_SQMI"], 2),
            "acs_vintage": props.get("ACS_VINTAGE")}


# ---------- shops ----------

def place(result: dict) -> dict:
    """One map result as a shop. Unknown stays None: a rating is never filled in from anywhere else."""
    gps = result.get("gps_coordinates") or {}
    return {"name": result.get("title"), "rating": result.get("rating"), "review_count": result.get("reviews"),
            "hours": result.get("operating_hours"), "place_id": result.get("place_id"),
            "lat": gps.get("latitude"), "lng": gps.get("longitude"), "address": result.get("address"),
            "zip": extras.zip_of(result.get("address")), "type": result.get("type"), "position": result.get("position")}


def inside_only(shops: list[dict], polys) -> list[dict]:
    """The shops whose coordinates fall inside the polygon. No buffer here: a scan compares neighborhoods, and a
    shop on a boundary street must not count for both sides."""
    return [s for s in shops if s.get("lat") is not None and s.get("lng") is not None and area.inside(polys, s["lat"], s["lng"])]


def needs_second_page(first_page: list[dict], polys) -> bool:
    """The next 20 results are worth a search only when the first 20 are mostly this neighborhood's own:
    SCAN_SECOND_PAGE_MIN_INSIDE or more of them inside the polygon."""
    first = first_page[:settings.SCAN_PAGE_SIZE]
    return len(inside_only(first, polys)) >= settings.SCAN_SECOND_PAGE_MIN_INSIDE


def shop_key(shop: dict) -> str:
    """A shop's identity: its place_id; without one, its name and coordinates."""
    return shop.get("place_id") or f"{(shop.get('name') or '').strip().lower()}@{shop.get('lat')},{shop.get('lng')}"


def dedupe(found: list[tuple[str, list[dict]]]) -> tuple[dict[str, list[dict]], list[dict]]:
    """Each shop belongs to one neighborhood: the first on the list that holds it. Returns
    ({neighborhood: shops}, [{"name", "place_id", "kept_in", "also_in"}] for shops two neighborhoods held)."""
    owner: dict[str, str] = {}
    out: dict[str, list[dict]] = {}
    twice: dict[str, dict] = {}
    for hood, shops in found:
        out[hood] = []
        for s in shops:
            key = shop_key(s)
            if key not in owner:
                owner[key] = hood
                out[hood].append(s)
            elif owner[key] != hood:
                twice.setdefault(key, {"name": s.get("name"), "place_id": s.get("place_id"), "kept_in": owner[key], "also_in": []})["also_in"].append(hood)
    return out, list(twice.values())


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


def measures(raw: dict, today: date | None = None) -> dict:
    """One row per neighborhood from a collected scan (scan.collect). Pure: the same scan gives the same rows."""
    today = today or facts.as_date(raw.get("as_of")) or date.today()
    hoods = raw.get("neighborhoods") or []
    everyone = [s for h in hoods for s in h.get("shops") or []]
    failed = [h for h in hoods if h.get("shops") is None]
    typical_reviews = _median([s["review_count"] for s in everyone if s.get("review_count") is not None])
    rows = []
    for h in hoods:
        if h.get("shops") is None:        # the search failed: every shop measure is unknown, none is zero
            folk = h.get("people") or {}
            rows.append({"name": h.get("name"), "layer_name": (h.get("layer") or {}).get("layer_name"),
                         "layer_type": (h.get("layer") or {}).get("layer_type"), "error": (h.get("search") or {}).get("error") or "search failed",
                         "shop_count": None, "enough_shops": None, "rated_shops": None, "median_rating": None,
                         "strong_leaders": None, "well_known_below_typical": None, "open_past_10pm_weeknights": None,
                         "residents": folk.get("residents"), "adults_18_64": folk.get("adults_18_64"),
                         "adults_18_64_share": folk.get("adults_18_64_share"), "median_age": folk.get("median_age"),
                         "per_capita_income": folk.get("per_capita_income"), "households_100k_share": folk.get("households_100k_share"),
                         "area_sq_mi": folk.get("area_sq_mi"), "shops_per_10k_residents": None, "new_licenses": None,
                         "search": h.get("search"), "shops": None})
            continue
        shops = h.get("shops") or []
        rated = [s for s in shops if s.get("rating") is not None]
        known = [s for s in rated if s.get("review_count") is not None and typical_reviews is not None and s["review_count"] > typical_reviews]
        leaders = [s["name"] for s in known if s["rating"] >= settings.LEADER_MIN_RATING]
        below = [s["name"] for s in known if s["rating"] < settings.BELOW_TYPICAL_RATING]
        per_day = analyze.hours_per_day([{"name": s["name"], "hours_week": s.get("hours")} for s in shops])
        late, with_hours, late_names = facts.weeknights_late({"hours_gap": {"per_day": per_day}})
        folk = h.get("people") or {}
        residents = folk.get("residents")
        centroid = (h.get("layer") or {}).get("centroid") or {}
        for s in shops:
            if centroid and s.get("lat") is not None and s.get("lng") is not None:
                s["distance_miles"] = round(analyze.miles_between((centroid["lat"], centroid["lng"]), (s["lat"], s["lng"])), 2)
        rows.append({
            "name": h.get("name"), "layer_name": (h.get("layer") or {}).get("layer_name"), "layer_type": (h.get("layer") or {}).get("layer_type"),
            "error": None, "shop_count": len(shops), "enough_shops": len(shops) >= settings.SCAN_MIN_SHOPS,
            "rated_shops": len(rated), "median_rating": _median([s["rating"] for s in rated]),
            "strong_leaders": {"count": len(leaders), "names": leaders},
            "well_known_below_typical": {"count": len(below), "names": below},
            "open_past_10pm_weeknights": {"shops": late, "shops_with_hours": with_hours, "names": late_names},
            "residents": residents, "adults_18_64": folk.get("adults_18_64"), "adults_18_64_share": folk.get("adults_18_64_share"),
            "median_age": folk.get("median_age"), "per_capita_income": folk.get("per_capita_income"),
            "households_100k_share": folk.get("households_100k_share"), "area_sq_mi": folk.get("area_sq_mi"),
            "shops_per_10k_residents": round(len(shops) / residents * 10_000, 1) if residents else None,
            "new_licenses": license_block(raw.get("licenses"), shops, today),
            "search": h.get("search"),
            "shops": [{**{k: s.get(k) for k in SHOP_KEYS}, "zip": s.get("zip"), "distance_miles": s.get("distance_miles")} for s in shops],
        })
    return {
        "concept": raw.get("concept"), "as_of": raw.get("as_of"), "shops_scanned": len(everyone),
        "median_review_count_all_shops": typical_reviews,
        "rules": {"strong_leader": f"rating {settings.LEADER_MIN_RATING} or higher and more reviews than the median of all scanned shops",
                  "well_known_below_typical": f"more reviews than that median and a rating below {settings.BELOW_TYPICAL_RATING}",
                  "open_late": "open past 10 PM on a typical weeknight (Monday to Thursday), from posted hours",
                  "inside": "coordinates inside the neighborhood's polygon; no buffer",
                  "age_band": PEOPLE_FIELDS["adults_18_64"][1], "income": PEOPLE_FIELDS["per_capita_income"][1],
                  "licenses": f"ZIP-level: {LICENSE_LEVEL}"},
        "rows": rows,
        "fewer_than_min_shops": [r["name"] for r in rows if r["enough_shops"] is False],
        "search_failed": [h.get("name") for h in failed],
        "in_two_neighborhoods": raw.get("in_two_neighborhoods") or [],
        "not_matched": raw.get("not_matched") or [],
    }
