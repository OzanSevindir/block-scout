"""Enrich: live lookups for busy hours, shop features and new arrivals. The network half; extras.py is the pure half.

Two stages are collected for the shops inside the area's edge (never for also_nearby):
  - "places" [SerpApi]: per shop, Google's popular times and what its listing says.
      * Google Search knowledge panel (engine google): popular_times.graph_results. As of Dec 2026 the Google
        Maps engine returns no popular times for these shops, by place_id or by data id, so the panel is the
        source for busy hours. A panel is only used when its place_id is the shop's.
      * Google Maps place details (engine google_maps, the shop's place_id): rating_summary, hours, price and
        the attribute groups we keep. Fetched for the shops whose reviews we read, where the rating summary
        feeds the fluke odds.
    Kept: popular_times.graph_results (hour and busyness_score), hours, price, rating_summary, and of the
    extensions only service_options, amenities, crowd, highlights and offerings. Never kept: user_reviews,
    photos, phone numbers. The trimmed copy is what gets cached, for 7 days.
  - "licenses" [Seattle open data, no key]: new business licenses for drink shops in the area's ZIP codes.
    Only trade_name, naics_code, license_start_date, street_address and zip are requested. business_phone,
    ubi, city_account_number and business_legal_name are never requested, stored or shown, and a row with
    no trade name is dropped. Cached 7 days.

Every call out goes through offline.guard(): with BLOCKSCOUT_OFFLINE=1 nothing here leaves the machine.
"""
from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import requests

import cache
import extras
import offline
import serp

log = logging.getLogger("enrich")


def _http_get(url: str, params: dict, headers: dict, timeout: float):
    """The one place a request leaves for Seattle's open data. Tests and the API's fake mode replace it."""
    return requests.get(url, params=params, headers=headers, timeout=timeout)


SRC_PLACES = "Google Search knowledge panel + Google Maps place details (SerpApi)"
SRC_BUSY = "Google Search knowledge panel, popular times (SerpApi)"
SRC_FEATURES = "Google Maps place details (SerpApi)"
SRC_LICENSES = "Seattle open data: Active Business License Tax Certificate"
WEEK = 7 * cache.DAY
SRC_RATING = "Google Maps place details (SerpApi)"
SRC_PLACE_TYPE = "Google Maps place details (SerpApi): the place's types, main type first"
MAX_RATING_LOOKUPS = 12           # shops the map search listed without a rating, looked up by place id
MAX_PLACE_LOOKUPS = 22            # live place lookups per run, on top of serp.MAX_CALLS_PER_RUN for the run as a whole
PANEL_LOCATION = "Seattle, Washington, United States"
LICENSE_DATASET = "wnbq-64tb"
LICENSE_URL = f"https://data.seattle.gov/resource/{LICENSE_DATASET}.json"
LICENSE_PAGE = f"https://data.seattle.gov/d/{LICENSE_DATASET}"
LICENSE_FIELDS = ("trade_name", "naics_code", "license_start_date", "street_address", "zip")
NEVER_KEEP = ("business_phone", "ubi", "city_account_number", "business_legal_name")
LICENSE_MONTHS = 18
LICENSE_NAMESPACE = "seattle_open_data"
USER_AGENT = "local-market-research/1.0"


# ---------- what we keep of a place ----------

def _clean(x):
    """Narrow no-break spaces out of every string (Google writes "9 PM")."""
    if isinstance(x, str):
        return extras.clean_time(x)
    if isinstance(x, list):
        return [_clean(v) for v in x]
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    return x


def _graph(popular: dict | None) -> dict | None:
    """popular_times.graph_results as {weekday: [{"time", "busyness_score"}]}; nothing else of popular_times."""
    graph = (popular or {}).get("graph_results") or {}
    out = {}
    for day, rows in graph.items():
        kept = [{"time": extras.clean_time(r.get("time")), "busyness_score": r.get("busyness_score")}
                for r in rows or [] if isinstance(r, dict) and isinstance(r.get("busyness_score"), (int, float))]
        if kept:
            out[str(day).lower()] = kept
    return {"graph_results": out} if out else None


def trim_place(raw: dict) -> dict:
    """A Google Maps place result, cut down to the allowlist. Reviews, photos and contact details never pass."""
    pr = (raw or {}).get("place_results") or {}
    ext = [{g: [str(v) for v in vals]} for block in pr.get("extensions") or [] if isinstance(block, dict)
           for g, vals in block.items() if g in extras.EXTENSION_GROUPS and isinstance(vals, list)]
    summary = [{"stars": r.get("stars"), "amount": r.get("amount")} for r in pr.get("rating_summary") or []
               if isinstance(r, dict) and isinstance(r.get("stars"), int) and isinstance(r.get("amount"), int)]
    kinds = pr.get("type")           # Google's types for the place, its main type first: public categories, nothing personal
    kinds = [kinds] if isinstance(kinds, str) else [str(t) for t in kinds or [] if isinstance(t, str)]
    return {"title": pr.get("title"), "place_id": pr.get("place_id"), "price": pr.get("price"), "types": kinds,
            "rating": pr.get("rating") if isinstance(pr.get("rating"), (int, float)) else None,
            "reviews": pr.get("reviews") if isinstance(pr.get("reviews"), int) else None,
            "rating_summary": summary, "hours": _clean(pr.get("hours")), "extensions": ext,
            "popular_times": _graph(pr.get("popular_times"))}


def trim_panel(raw: dict) -> dict:
    """A Google Search knowledge panel, cut down to popular times, hours and the ids that prove which shop it is."""
    kg = (raw or {}).get("knowledge_graph") or {}
    return {"title": kg.get("title"), "place_id": kg.get("place_id"), "hours": _clean(kg.get("hours")),
            "popular_times": _graph(kg.get("popular_times"))}


def _stamped(trim):
    def keep(raw: dict) -> dict:
        return {**trim(raw), "fetched_at": date.today().isoformat()}
    return keep


def panel_params(place: dict) -> dict:
    return {"engine": "google", "q": f"{place['name']} {place.get('address') or ''}".strip(), "hl": "en", "gl": "us",
            "location": PANEL_LOCATION}


def place_params(place: dict) -> dict:
    return {"engine": "google_maps", "place_id": place["place_id"], "hl": "en"}


def listed_rating(place: dict | None) -> tuple[float | None, int | None]:
    """(rating, number of ratings) from a place lookup: Google's own figures, else worked out from its rating
    summary (how many 5-star, 4-star ... ratings there are). (None, None) when the lookup has neither."""
    place = place or {}
    if place.get("rating") is not None and place.get("reviews"):
        return float(place["rating"]), int(place["reviews"])
    rows = [r for r in place.get("rating_summary") or [] if r.get("amount")]
    total = sum(r["amount"] for r in rows)
    if not total:
        return None, None
    return round(sum(r["stars"] * r["amount"] for r in rows) / total, 1), total


def fill_ratings(universe: list[dict], refresh: bool = False, limit: int | None = None) -> list[str]:
    """Google's map search sometimes lists a shop without its rating. For each such shop (MAX_RATING_LOOKUPS at
    most, or limit when the run's search plan sets one) look the place up by its id and take the rating and the
    number of ratings from there: the same source, never a guess. A shop the lookup cannot rate stays unrated.
    A saved lookup with no rating is asked once more; a fresh one is not. Returns the names that were filled."""
    cap = MAX_RATING_LOOKUPS if limit is None else max(0, min(limit, MAX_RATING_LOOKUPS))
    missing = [p for p in universe if p.get("rating") is None and p.get("place_id")][:cap]

    def one(p: dict) -> bool:
        try:
            place = serp.search(place_params(p), refresh=refresh, ttl=WEEK, keep=_stamped(trim_place))
            rating, count = listed_rating(place)
            if rating is None and serp.last_was_cached() and not refresh and not offline.is_offline():   # a saved lookup with no rating: once more
                rating, count = listed_rating(serp.search(place_params(p), refresh=True, ttl=WEEK, keep=_stamped(trim_place)))
        except offline.OfflineError:
            raise
        except (serp.SerpApiUnavailable, RuntimeError) as e:
            log.warning("rating lookup for %s skipped: %s", p.get("name"), serp.scrub(str(e)))
            return False
        if rating is None:
            return False
        p.update(rating=rating, review_count=count, rating_source=SRC_RATING)
        return True

    with ThreadPoolExecutor(max_workers=6) as pool:
        done = list(pool.map(one, missing))
    return [p["name"] for p, ok in zip(missing, done) if ok]


def place_details(universe: list[dict], refresh: bool = False, retry_missing_summary: bool = True,
                  read_only: bool = False) -> dict:
    """The "places" stage: a knowledge panel per shop in the area (most-reviewed first, MAX_PLACE_LOOKUPS at
    most), and Google Maps place details for the shops whose reviews we read. read_only: busy hours for the
    shops we read only, when a live run's search plan has to save searches (budget.report_plan)."""
    inside = sorted((p for p in universe if p.get("in_area", True) and p.get("place_id") and (p.get("deep") or not read_only)),
                    key=lambda p: -(p.get("review_count") or 0))
    looked, over = inside[:MAX_PLACE_LOOKUPS], inside[MAX_PLACE_LOOKUPS:]

    def one(p: dict) -> dict:
        row = {"name": p["name"], "panel": None, "panel_matched": None, "place": None, "notes": []}
        try:
            panel = serp.search(panel_params(p), refresh=refresh, ttl=WEEK, keep=_stamped(trim_panel))
            row["panel_matched"] = bool(panel.get("place_id")) and panel.get("place_id") == p["place_id"]
            if row["panel_matched"]:
                row["panel"] = panel
            else:
                row["notes"].append("no knowledge panel for this shop" if not panel.get("place_id")
                                    else "the knowledge panel found was a different place; not used")
        except offline.OfflineError:
            raise
        except (serp.SerpApiUnavailable, RuntimeError) as e:
            row["notes"].append(serp.scrub(f"knowledge panel unavailable ({e})"))
        if p.get("deep"):
            try:
                row["place"] = serp.search(place_params(p), refresh=refresh, ttl=WEEK, keep=_stamped(trim_place))
                if (not row["place"].get("rating_summary") and serp.last_was_cached() and not refresh and retry_missing_summary
                        and not offline.is_offline()):
                    # a saved lookup that came back without the rating summary is asked for once more
                    row["notes"].append("place details had no rating summary; looked up once more")
                    row["place"] = serp.search(place_params(p), refresh=True, ttl=WEEK, keep=_stamped(trim_place))
            except offline.OfflineError:
                raise
            except (serp.SerpApiUnavailable, RuntimeError) as e:
                row["notes"].append(serp.scrub(f"place details unavailable ({e})"))
        return row

    with ThreadPoolExecutor(max_workers=6) as pool:
        shops = list(pool.map(one, looked))
    dates = [x["fetched_at"] for s in shops for x in (s["panel"], s["place"]) if x and x.get("fetched_at")]
    return {"fetched_at": max(dates) if dates else None, "busy_hours_source": SRC_BUSY, "features_source": SRC_FEATURES,
            "shops": shops,
            "lookups": {"panels": len(looked), "panels_matched": sum(1 for s in shops if s["panel_matched"]),
                        "place_details": sum(1 for s in shops if s["place"]),
                        "not_looked_up_over_cap": [p["name"] for p in over],
                        "busy_hours_for": "the shops we read" if read_only else "every shop in the area"}}


# ---------- new business licenses ----------

def area_zips(universe: list[dict]) -> list[str]:
    """The ZIP codes the area's shops sit in, from their addresses."""
    found = set()
    for p in universe:
        if not p.get("in_area", True):
            continue
        code = extras.zip_of(p.get("address"))
        if code:
            found.add(code)
    return sorted(found)


def months_back(day: date, months: int) -> date:
    y, m = divmod(day.year * 12 + day.month - 1 - months, 12)
    return date(y, m + 1, min(day.day, 28))


def trim_license(row: dict) -> dict | None:
    """One license row, by allowlist. No trade name, no row; phone, UBI, account number and legal name never pass."""
    name = (row.get("trade_name") or "").strip() if isinstance(row, dict) else ""
    if not name:
        return None
    out = {k: (str(row[k]).strip() if row.get(k) is not None else None) for k in LICENSE_FIELDS}
    out["trade_name"] = name
    return out


def license_query(zips: list[str], since: date) -> dict:
    zips = [z for z in zips if re.fullmatch(r"\d{5}", z)]
    where = (f"naics_code in('{extras.DRINK_NAICS}','{extras.MAYBE_NAICS}') AND license_start_date >= '{since:%Y%m%d}' AND ("
             + " OR ".join(f"starts_with(zip,'{z}')" for z in zips) + ")")
    return {"$select": ",".join(LICENSE_FIELDS), "$where": where, "$order": "license_start_date DESC", "$limit": "2000"}


def business_licenses(universe: list[dict], today: date, refresh: bool = False) -> dict:
    """The "licenses" stage: drink-shop licenses started in the last LICENSE_MONTHS months, in the area's ZIP codes."""
    zips, since = area_zips(universe), months_back(today, LICENSE_MONTHS)
    base = {"source": SRC_LICENSES, "dataset": LICENSE_DATASET, "url": LICENSE_PAGE, "since": since.isoformat(), "zips": zips,
            "rule": f"NAICS {extras.DRINK_NAICS}, or {extras.MAYBE_NAICS} with tea, boba or drink in the trade name"}
    if not zips:
        return {**base, "fetched_at": None, "rows": [], "note": "no ZIP code found in the area's addresses"}
    params = license_query(zips, since)
    key = cache.key_of({"url": LICENSE_URL, **params})
    hit = None if refresh else cache.read(LICENSE_NAMESPACE, key, ttl=WEEK)
    if hit is None:
        offline.guard("Seattle open data")
        try:
            r = _http_get(LICENSE_URL, params, {"User-Agent": USER_AGENT, "Accept": "application/json"}, 40)
            r.raise_for_status()
            raw = r.json()
        except (requests.RequestException, ValueError) as e:
            raise RuntimeError(f"Seattle open data request failed: {type(e).__name__}") from None
        rows = [t for t in (trim_license(x) for x in raw if isinstance(x, dict)) if t and extras.is_drink_business(t)]
        hit = {"fetched_at": date.today().isoformat(), "rows_returned": len(raw), "rows": rows}
        cache.write(LICENSE_NAMESPACE, key, hit)
    return {**base, **hit}
