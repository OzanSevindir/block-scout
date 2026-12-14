"""Analyze: a saved run in, signals out. Plain Python, standard library only: no network, no Claude.

analyze(run) reads the competitors and profiles stages of a run (each read shop's reviews and review_tags
are already in there) and returns the signals stage. It never changes the run it is given. The engine
(block_scout.scout) and `python block_scout.py --rescore <run.json>` both call it, so a saved run can be
re-scored with no API calls.

What "fair evidence" means here:
  - Area edge: the center is the median of every listed shop's coordinates. Shops more than AREA_RADIUS_MI
    miles out go to also_nearby and are left out of every market number.
  - Balanced reviews: market numbers use each read shop's reviews from the last 12 months (24 when the shop
    has fewer than 15 text reviews in 12), and every read shop counts equally: a market share is the average
    of the per-shop shares, not the pooled count. Pooled counts are kept under "raw".
  - How sure: every market-level claim has n, shops_agreeing and a level (Strong, Fair, Thin), plus a 90%
    Wilson range when it is a share of a sample.
  - Fluke odds: how often a shop's older ratings, drawn at random, average as low as its last 30 days.
  - Groups use a shrunk rating, so a handful of reviews cannot put a shop at the top or the bottom.
  - Stars at stake (stakes.py): how many stars a complaint on each theme goes with, set against the gap
    (how many read shops draw repeat complaints) to sort themes into Fix first, Must match and Low stakes.
    These groups replace the old opportunity score. The late-night gap stays a supply gap of its own: it
    comes from posted hours, not from reviews.
  - Busy hours, shop features and new arrivals (extras.py), from the "places" and "licenses" stages when a run
    has them. Fluke odds compare like with like: recent Google ratings against the shop's whole Google rating
    history, recent Yelp ratings against its older Yelp ratings.
Tunable numbers live in settings.py.
"""
from __future__ import annotations

import math
import os
import random
import re
import statistics
import zlib
from datetime import date, datetime, timedelta

import area
import extras
import plays
import settings
import stakes
from settings import (FLUKE_DRAWS, FLUKE_SEED, MIN_OLDER_RATINGS, MIN_WINDOW_TEXT, RECENT_DAYS, SHRINK_REVIEWS,  # noqa: F401
                      WINDOW_FALLBACK_MONTHS, WINDOW_MONTHS)

DEFAULT_RADIUS_MI = settings.AREA_RADIUS_MI
MIN_VISIT_WORDS = settings.MIN_VISIT_WORDS
Z90 = 1.6448536269514722      # two-sided 90%
HOURS_CAVEAT = "Hours are as listed on Google Maps."
RATINGS_CAVEAT = "Ratings and review counts are as listed on Google Maps."
LEVELS = ("Strong", "Fair", "Thin")
STATUS_ORDER = {"Unusual dip": 0, "Possible dip": 1, "Quiet": 2, "Steady": 3}
DIP_STATUSES = ("Unusual dip", "Possible dip")
QUADRANTS = ("Leaders", "Hidden gems", "Vulnerable incumbents", "Strugglers")
DIET_WORDS = ("oat", "dairy-free", "dairy free", "vegan", "lactose", "almond", "soy")
_DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


# ---------- small pure helpers ----------

def _date(iso: str | None) -> date | None:
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).date() if iso else None
    except (ValueError, AttributeError):
        return None


def _is_boba(concept: str) -> bool:
    c = (concept or "").lower()
    return any(w in c for w in ("boba", "bubble tea", "milk tea"))


def _latin(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(1 for c in letters if ord(c) < 0x250) / len(letters) >= 0.8


def half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def area_radius() -> float:
    """AREA_RADIUS_MI from the environment (miles), default 1.0."""
    try:
        return float(os.getenv("AREA_RADIUS_MI") or DEFAULT_RADIUS_MI)
    except ValueError:
        return DEFAULT_RADIUS_MI


def miles_between(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Straight-line (great-circle) distance in miles."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def wilson(share: float, n: float, z: float = Z90) -> tuple[float, float] | None:
    """Wilson score range for a share seen in n observations (90% by default). None when n is 0."""
    if not n or n <= 0:
        return None
    p = min(max(share, 0.0), 1.0)
    denom = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return round(max(mid - half, 0.0), 4), round(min(mid + half, 1.0), 4)


def how_sure(n: float, shops_agreeing: int) -> str:
    """Strong: n >= 100 and 4+ shops agree. Fair: n >= 30 or 3 shops agree. Thin: less."""
    if n >= 100 and shops_agreeing >= 4:
        return "Strong"
    if n >= 30 or shops_agreeing >= 3:
        return "Fair"
    return "Thin"


def shrunk_rating(rating: float, count: float, area_average: float, weight: float = SHRINK_REVIEWS) -> float:
    """The rating pulled toward the area average, as if the shop had `weight` extra average reviews."""
    return round((rating * count + area_average * weight) / (count + weight), 2)


def equal_weight(shares: list[float]) -> float | None:
    """A market share where every shop counts once: the plain average of the per-shop shares."""
    return sum(shares) / len(shares) if shares else None


def effective_n(sizes: list[float]) -> float:
    """The sample size an equal-weight average of shops is worth: k^2 / sum(1/n_i). Equal to the pooled
    count when every shop has the same number of reviews, smaller when they are lopsided."""
    sizes = [s for s in sizes if s > 0]
    return len(sizes) ** 2 / sum(1 / s for s in sizes) if sizes else 0.0


# ---------- area edge ----------

def area_edge(universe: list[dict], radius: float | None = None, area_name: str | None = None) -> dict:
    """Who is inside the area. The area is the neighborhood's polygon (area.py) plus a small buffer for
    boundary streets, with distances from the polygon's centroid. A place with no polygon falls back to a
    radius around the median of the listed shops. A shop with no coordinates stays inside with a distance of
    None: we cannot show it is outside."""
    hood = area.shape(area_name) if area_name and radius is None else None
    if hood:
        center, shops = (hood["centroid"]["lat"], hood["centroid"]["lng"]), []
        for p in universe:
            here = (p["lat"], p["lng"]) if p.get("lat") is not None and p.get("lng") is not None else None
            spot = area.locate(hood, *(here or (None, None)))
            shops.append({"name": p.get("name"), "distance_miles": round(miles_between(center, here), 2) if here else None,
                          "in_area": spot["in_area"], "where": spot["where"], "edge_miles": spot["edge_miles"]})
        return {"kind": "polygon", "name": hood["name"], "center": hood["centroid"], "radius_miles": None,
                "buffer_miles": hood["buffer_miles"], "features": hood["features"], "not_used": hood["not_used"],
                "source": hood["source"], "shops": shops}
    r = area_radius() if radius is None else radius
    pts = [(p["lat"], p["lng"]) for p in universe if p.get("lat") is not None and p.get("lng") is not None]
    center = (statistics.median(a for a, _ in pts), statistics.median(b for _, b in pts)) if pts else None
    shops = []
    for p in universe:
        here = (p["lat"], p["lng"]) if p.get("lat") is not None and p.get("lng") is not None else None
        miles = miles_between(center, here) if center and here else None
        shops.append({"name": p.get("name"), "distance_miles": None if miles is None else round(miles, 2),
                      "in_area": miles is None or miles <= r, "where": None, "edge_miles": None})
    return {"kind": "radius", "name": area_name, "center": {"lat": center[0], "lng": center[1]} if center else None,
            "radius_miles": r, "buffer_miles": None, "features": [], "not_used": [], "source": None, "shops": shops}


def mark_area(universe: list[dict], radius: float | None = None, area_name: str | None = None) -> dict:
    """Write distance_miles and in_area onto each shop (used by collect, before the read set is picked)."""
    edge = area_edge(universe, radius, area_name)
    for p, row in zip(universe, edge["shops"]):
        p["distance_miles"], p["in_area"] = row["distance_miles"], row["in_area"]
        if row["where"]:
            p["area_where"], p["area_edge_miles"] = row["where"], row["edge_miles"]
    return edge


# ---------- like-for-like prices ----------

SMALL = re.compile(r"\((?:s|sm|small)\)|\bsmall\b|\b(?:8|10|12)\s?oz\b|\bkids?\b", re.I)
LARGE = re.compile(r"\((?:l|lg|large)\)|\blarge\b|\b(?:20|22|24|30|32)\s?oz\b|\bjumbo\b", re.I)
REGULAR = re.compile(r"\((?:m|r|reg|med|medium|regular)\)|\bmedium\b|\bregular\b|\b16\s?oz\b", re.I)
CLASSIC_WORDS = {"milk", "tea", "classic", "black", "original", "house", "traditional", "regular", "iced", "hot", "cold",
                 "boba", "bubble", "pearl", "pearls", "tapioca", "with", "w", "the", "and"}


def drink_size(item: str | None) -> str | None:
    """small, regular or large when the menu line says so; None when it gives no size."""
    text = item or ""
    return "small" if SMALL.search(text) else "large" if LARGE.search(text) else "regular" if REGULAR.search(text) else None


def is_classic_milk_tea(item: str | None) -> bool:
    """A plain milk tea, not a flavored one: no word beyond the classic ones once sizes and menu codes are set aside."""
    text = REGULAR.sub(" ", LARGE.sub(" ", SMALL.sub(" ", (item or "").lower())))
    words = [w for w in re.findall(r"[a-z]+", re.sub(r"\b[a-z]{0,2}\d+\w*\b", " ", text))]
    return "tea" in words and not set(words) - CLASSIC_WORDS


def like_for_like(item: str | None, classic: bool) -> str | None:
    """Why a posted price is not compared with the others (None: it is compared). Prices are compared for the
    same drink at a regular size; a line that gives no size is taken as the regular one."""
    size = drink_size(item)
    if size in ("small", "large"):
        return f"{size} size"
    if classic and item and not is_classic_milk_tea(item):
        return "a different drink"
    return None


# ---------- balanced reviews ----------

def review_window(profile: dict, today: date) -> dict:
    """Which of a shop's reviews count toward market numbers: the last 12 months, or 24 when the shop has
    fewer than MIN_WINDOW_TEXT text reviews in 12. Records the window and the source mix."""
    tags = (profile.get("analysis") or {}).get("review_tags") or []
    dated = [(d, t) for t in tags if (d := _date(t.get("iso_date")))]

    def since(months: int) -> date:
        return today - timedelta(days=round(365 * months / 12))

    in_12 = sum(1 for d, _ in dated if d > since(WINDOW_MONTHS))
    months = WINDOW_MONTHS if in_12 >= MIN_WINDOW_TEXT else WINDOW_FALLBACK_MONTHS
    start = since(months)
    inside = [t for d, t in dated if d > start]
    ratings = [r for r in profile.get("reviews") or []
               if r.get("rating") is not None and (d := _date(r.get("iso_date"))) and d > start]
    sources = sorted({t.get("source") or "google" for t in tags} | {r.get("source") or "google" for r in ratings})
    return {
        "window_months": months, "window_start": start.isoformat(),
        "text_reviews": len(inside), "text_reviews_12_months": in_12, "ratings": len(ratings),
        "by_source": {s: {"text_reviews": sum(1 for t in inside if (t.get("source") or "google") == s),
                          "ratings": sum(1 for r in ratings if (r.get("source") or "google") == s)} for s in sources},
        "text_reviews_fetched": len(tags),
        "under_minimum": len(inside) < MIN_WINDOW_TEXT,
    }


def _shop_evidence(profile: dict, themes: list[str], today: date) -> dict:
    """One read shop's counts: inside its window, and raw (everything fetched)."""
    an = profile.get("analysis") or {}
    tags = an.get("review_tags") or []
    win = review_window(profile, today)
    start = date.fromisoformat(win["window_start"])
    inside = [t for t in tags if (d := _date(t.get("iso_date"))) and d > start]

    def theme_counts(rows: list[dict]) -> dict:
        out = {th: {"pos": 0, "neg": 0} for th in themes}
        for t in rows:
            for key in ("pos", "neg"):
                for th in sorted(set(t.get(key) or [])):
                    if th in out:
                        out[th][key] += 1
        return out

    quotes: dict[tuple[str, str], list] = {}
    for t in inside:
        for k, q in (t.get("quotes") or {}).items():
            sent, _, th = k.partition(":")
            if sent in ("pos", "neg") and q:
                quotes.setdefault((sent, th), []).append((t.get("iso_date") or "", q, t.get("source")))

    def newest(sent: str, th: str) -> dict | None:
        found = quotes.get((sent, th)) or []
        best = max([q for q in found if _latin(q[1])] or found, default=None)   # English-script first, then newest
        return {"quote": best[1], "iso_date": best[0], "source": best[2]} if best else None

    has_segments = bool(tags) and all("segments" in t for t in tags)
    seg_raw = {s["segment"]: s["count"] for s in an.get("segments") or []}
    if has_segments:
        seg = {}
        for t in inside:
            for s in sorted(set(t.get("segments") or [])):
                seg[s] = seg.get(s, 0) + 1
        seg_n, seg_basis = len(inside), "window"
    else:   # an older run that kept customer groups per shop only: every fetched review, said so in the basis
        seg, seg_n, seg_basis = dict(seg_raw), len(tags), "all fetched reviews"

    rated = [r for r in profile.get("reviews") or []
             if r.get("rating") is not None and (d := _date(r.get("iso_date"))) and d > start]
    # Rates per 100 reviews count only reviews that describe the visit (MIN_VISIT_WORDS or more). Google reviews
    # are often a few words long, so the share of Google in a run would otherwise move every rate.
    words = {r.get("review_id"): len((r.get("snippet") or "").split()) for r in profile.get("reviews") or []}
    known = bool(words) and all(t.get("review_id") in words or "words" in t for t in inside)
    long = lambda t: (t.get("words") if "words" in t else words.get(t.get("review_id"), 0)) >= MIN_VISIT_WORDS  # noqa: E731
    visit = [t for t in inside if long(t)] if known else list(inside)       # a run with no review text: every review counts

    def seg_counts(rows: list[dict]) -> dict:
        out: dict[str, int] = {}
        for t in rows:
            for g in sorted(set(t.get("segments") or [])):
                out[g] = out.get(g, 0) + 1
        return out

    by_source = {}
    for src in sorted({t.get("source") or "google" for t in inside}):
        rows = [t for t in inside if (t.get("source") or "google") == src]
        longer = [t for t in rows if t in visit]
        by_source[src] = {"reviews": len(rows), "visit_reviews": len(longer),
                          "themes": theme_counts(rows), "themes_visit": theme_counts(longer),
                          "segments": seg_counts(rows), "segments_visit": seg_counts(longer)}
    return {
        "name": profile["place"]["name"], "window": win, "text_reviews": len(inside),
        "visit_reviews": len(visit), "visit_words_known": known, "themes_visit": theme_counts(visit),
        "segments_visit": seg_counts(visit) if has_segments else dict(seg), "by_source": by_source,
        "themes": theme_counts(inside), "themes_raw": theme_counts(tags), "newest": newest,
        "segments": seg, "segments_n": seg_n, "segments_basis": seg_basis, "segments_raw": seg_raw,
        "segments_raw_n": len(tags),
        "ratings": len(rated), "low_ratings": sum(1 for r in rated if r["rating"] <= 2),
        "reply_rate": round(sum(1 for r in rated if r.get("has_owner_response")) / len(rated), 2) if rated else None,
        "labeling": sum(1 for t in inside for k, q in (t.get("quotes") or {}).items()
                        if k.startswith("neg:") and "label" in q.lower()),
    }


# ---------- fluke odds ----------

def fluke_odds(recent: list[float], older: list[float], seed: int = FLUKE_SEED, draws: int = FLUKE_DRAWS) -> dict | None:
    """How often would n ratings drawn at random from the shop's older ratings average at or below the
    recent average? p is that share of `draws` draws (fixed seed, so the answer repeats). None when there
    are no recent ratings; p is None when there are too few older ratings to draw from."""
    if not recent:
        return None
    n, total = len(recent), sum(recent)
    out = {"n": n, "recent_average": round(total / n, 2), "older_n": len(older),
           "older_average": round(sum(older) / len(older), 2) if older else None,
           "p": None, "one_in": None, "draws": draws, "seed": seed}
    if len(older) < MIN_OLDER_RATINGS:
        return out
    rng = random.Random(seed)
    hits = sum(1 for _ in range(draws) if sum(rng.choices(older, k=n)) <= total + 1e-9)
    out["p"] = hits / draws
    out["one_in"] = half_up(1 / out["p"]) if hits else None
    return out


def dip_status(fluke: dict | None) -> str:
    """Unusual dip (p < 0.05), Possible dip (p < 0.2), Steady otherwise; Quiet when nothing is recent."""
    if fluke is None:
        return "Quiet"
    p = fluke.get("p")
    if p is None:
        return "Steady"
    return "Unusual dip" if p < settings.UNUSUAL_DIP_P else "Possible dip" if p < settings.POSSIBLE_DIP_P else "Steady"


def odds_words(p: float, one_in: int | None) -> str:
    """How often a dip this deep happens by chance: "less than 1 time in 100" below p = 0.01, else 1 in N."""
    if p < settings.RARE_DIP_P or one_in is None:
        return f"less than 1 time in {half_up(1 / settings.RARE_DIP_P)}"
    return f"about 1 time in {one_in}"


def fluke_phrase(fluke: dict) -> str:
    n = fluke["n"]
    reviews = f"{n} review{'' if n == 1 else 's'}"
    if fluke.get("p") is None:
        return f"too few older reviews to compare ({reviews})"
    if fluke["recent_average"] >= fluke["older_average"]:
        return f"no dip: last-30-day average {fluke['recent_average']:.1f} vs a usual {fluke['older_average']:.1f} ({reviews})"
    return f"a dip this deep happens {odds_words(fluke['p'], fluke['one_in'])} by chance ({reviews})"


def fluke_like_with_like(recent: dict[str, list[float]], baselines: dict[str, dict], seed: int = FLUKE_SEED,
                         draws: int = FLUKE_DRAWS) -> dict | None:
    """Fluke odds where every recent rating is drawn from its own source's history: a recent Google rating
    from the shop's Google ratings, a recent Yelp rating from its Yelp ratings. Google and Yelp rate
    differently, so a month of mostly Google reviews is not judged against a history of mostly Yelp ones.
    recent: {source: [stars]}. baselines: {source: {"values": [...], "weights": [...] or None, "from": str}}.
    p is None when a source with recent ratings has fewer than MIN_OLDER_RATINGS to draw from."""
    recent = {s: v for s, v in recent.items() if v}
    n = sum(len(v) for v in recent.values())
    if not n:
        return None
    total, used, plan, ready = sum(sum(v) for v in recent.values()), {}, [], True
    for source in sorted(recent):
        b = baselines.get(source) or {}
        values, weights = b.get("values") or [], b.get("weights")
        size = sum(weights) if weights else len(values)
        if size < MIN_OLDER_RATINGS:
            ready = False
            continue
        mean = (sum(v * w for v, w in zip(values, weights)) / size) if weights else sum(values) / size
        used[source] = {"from": b.get("from"), "n": size, "average": round(mean, 2), "recent": len(recent[source])}
        cum = None
        if weights:
            cum, run = [], 0
            for w in weights:
                run += w
                cum.append(run)
        plan.append((values, cum, len(recent[source])))
    out = {"n": n, "recent_average": round(total / n, 2),
           "older_n": sum(u["n"] for u in used.values()) if used else 0,
           "older_average": round(sum(u["average"] * u["recent"] for u in used.values()) / n, 2) if ready else None,
           "p": None, "one_in": None, "draws": draws, "seed": seed, "baseline": used}
    if not ready:
        return out
    rng = random.Random(seed)
    hits = sum(1 for _ in range(draws)
               if sum(sum(rng.choices(values, cum_weights=cum, k=k)) for values, cum, k in plan) <= total + 1e-9)
    out["p"] = hits / draws
    out["one_in"] = half_up(1 / out["p"]) if hits else None
    return out


def shop_fluke(profile: dict, today: date, place: dict | None = None) -> dict | None:
    """Fluke odds for one read shop: its ratings from the last 30 days against its own history, source by
    source. Google's history is the listing's rating summary (every Google rating the shop has) when the
    places stage holds one, else the older Google reviews we fetched; Yelp's is the older Yelp reviews fetched."""
    since = today - timedelta(days=RECENT_DAYS)
    recent: dict[str, list[float]] = {}
    older: dict[str, list[float]] = {}
    for r in profile.get("reviews") or []:
        d = _date(r.get("iso_date"))
        if d is None or r.get("rating") is None:
            continue
        (recent if d > since else older).setdefault(r.get("source") or "google", []).append(float(r["rating"]))
    baselines = {s: {"values": v, "weights": None, "from": "older fetched reviews"} for s, v in older.items()}
    summary = [x for x in (place or {}).get("rating_summary") or [] if x.get("amount")]
    if summary:
        baselines["google"] = {"values": [float(x["stars"]) for x in summary], "weights": [x["amount"] for x in summary],
                               "from": "Google rating summary (every Google rating)"}
    name = (profile.get("place") or {}).get("name") or ""
    return fluke_like_with_like(recent, baselines, seed=FLUKE_SEED + zlib.crc32(name.encode("utf-8")))


# ---------- hours ----------

def hours_per_day(shops: list[dict]) -> dict:
    """Per weekday: how many shops post hours, and how many (and which) close after 10 PM and after 11 PM."""
    per_day = {}
    for d in _DAYS:
        closes = [(p["name"], _close_hour((p.get("hours_week") or {}).get(d))) for p in shops if p.get("hours_week")]
        per_day[d] = {"shops_reporting": len(closes),
                      "past_10pm": sum(1 for _, h in closes if h is not None and h > 22),
                      "past_11pm": sum(1 for _, h in closes if h is not None and h > 23),
                      "past_10pm_names": [n for n, h in closes if h is not None and h > 22]}
    return per_day


def _close_hour(s: str | None) -> float | None:
    """Closing time in hours from the opening day's midnight (1 AM -> 25). None if closed or unparseable."""
    if not s:
        return None
    s = s.replace("\u202f", " ").replace("\u2009", " ").strip().lower()
    if "closed" in s:
        return None
    if "24 hours" in s:
        return 48.0
    parts = re.split(r"\s*[–—-]\s*", s.split(",")[-1])
    if len(parts) < 2:
        return None
    m = re.match(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", parts[-1].strip())
    if not m:
        return None
    h = int(m.group(1)) % 12 + int(m.group(2) or 0) / 60
    if (m.group(3) or "pm") == "pm":
        h += 12
    elif h < 6:
        h += 24  # closes after midnight
    return h


def _quadrant(rating, count, med_r, med_c) -> str | None:
    if rating is None or count is None:
        return None
    hi_r, hi_c = rating >= med_r, count >= med_c
    return {(True, True): "Leaders", (True, False): "Hidden gems",
            (False, True): "Vulnerable incumbents", (False, False): "Strugglers"}[(hi_r, hi_c)]


# ---------- the numbers ----------

def _claim(cid: str, kind: str, label: str, n: float, unit: str, agreeing: int, total: int, share: float | None = None,
           range_n: float | None = None, raw: dict | None = None, census: bool = False, caveat: str | None = None) -> dict:
    """One market-level claim: how much evidence (n), how many shops agree, the level, and the 90% range
    when the claim is a share of a sample (range_n: the sample size the share is worth).
    census: the claim counts every shop in the area. Nothing is sampled, so it is Strong and has no range;
    what it can still get wrong is the listing itself, which the caveat says."""
    rng = wilson(share, range_n) if share is not None and range_n and not census else None
    return {"id": cid, "kind": kind, "label": label, "n": n, "n_unit": unit, "shops_agreeing": agreeing,
            "shops_total": total, "level": "Strong" if census else how_sure(n, agreeing),
            "census": census, "caveat": caveat,
            "share": None if share is None else round(share, 4),
            "range_90": None if rng is None else {"low": rng[0], "high": rng[1], "n_effective": round(range_n, 1)},
            "raw": raw}


def compute(universe: list[dict], profs: list[dict], themes: list[str], coming_soon: list[dict],
            today: date | None = None, concept: str = "", radius: float | None = None,
            places: dict | None = None, licenses: dict | None = None, area_name: str | None = None) -> dict:
    """All numbers in plain Python: area edge, groups, hours gap, price ladder, balanced complaint and
    praise shares, customer groups, reply rates, opportunity scores, pain matrix, rival watch with fluke
    odds, and the claims list (n, shops agreeing, level, 90% range). Reads its inputs, changes nothing."""
    today = today or date.today()
    listing = {s.get("name"): s for s in (places or {}).get("shops") or []}
    edge = area_edge(universe, radius, area_name)
    where = {row["name"]: row for row in edge["shops"]}
    inside = [p for p in universe if where[p["name"]]["in_area"]]
    outside = [p for p in universe if not where[p["name"]]["in_area"]]
    in_area = lambda name: where.get(name, {"in_area": True})["in_area"]  # noqa: E731
    area_profs = [p for p in profs if p.get("place") and in_area(p["place"]["name"])]
    ok = [p for p in area_profs if p.get("analysis")]

    # groups: shrunk rating x review count, both against the area's middle shop
    rated = [p for p in inside if p.get("rating") is not None and p.get("review_count") is not None]
    area_avg = sum(p["rating"] for p in rated) / len(rated) if rated else None
    shrunk = {p["name"]: shrunk_rating(p["rating"], p["review_count"], area_avg) for p in rated}
    med_r = statistics.median(p["rating"] for p in rated) if rated else None
    med_s = statistics.median(shrunk.values()) if rated else None
    med_c = statistics.median(p["review_count"] for p in rated) if rated else None
    group = {p["name"]: _quadrant(shrunk[p["name"]], p["review_count"], med_s, med_c) for p in rated}
    quadrants = {q: [p["name"] for p in inside if group.get(p["name"]) == q] for q in QUADRANTS}
    shops_marked = [{**p, "in_area": where[p["name"]]["in_area"]} for p in universe]
    shops = [{"name": p["name"], "distance_miles": where[p["name"]]["distance_miles"],
              "in_area": where[p["name"]]["in_area"], "area_where": where[p["name"]]["where"],
              "rating": p.get("rating"), "review_count": p.get("review_count"),
              "shrunk_rating": shrunk.get(p["name"]), "quadrant": group.get(p["name"])} for p in universe]

    # hours gap
    per_day = hours_per_day(inside)
    hours_gap = {"per_day": per_day,
                 "days_with_at_most_2_open_past_10pm": sum(1 for v in per_day.values() if v["past_10pm"] <= 2)}

    # price ladder
    entries = sorted(({"name": p["place"]["name"], "price": p["menu"]["benchmark_price"],
                       "item": p["menu"].get("benchmark_item"), "price_source": p["menu"].get("price_source"),
                       "likely_marked_up": p["menu"].get("likely_marked_up"), "url": p["menu"].get("benchmark_url")}
                      for p in area_profs if (p.get("menu") or {}).get("benchmark_price")), key=lambda e: e["price"])
    no_price = [{"name": p["place"]["name"], "note": (p.get("menu") or {}).get("price_note")}
                for p in area_profs if not (p.get("menu") or {}).get("benchmark_price")]
    for e in entries:           # like for like: the same drink at a regular size
        e["size"] = drink_size(e["item"])
        e["not_compared"] = like_for_like(e["item"], _is_boba(concept))
        e["compared"] = e["not_compared"] is None
    all_prices = [e["price"] for e in entries]
    prices = [e["price"] for e in entries if e["compared"]]
    empty = []
    if len(prices) >= 2:
        lo, hi = int(min(prices)), int(max(prices))
        for k in range(lo, hi + 1):
            if not any(k <= x < k + 1 for x in prices) and min(prices) < k + 1 and k < max(prices):
                empty.append(f"${k}-{k + 1}")
    bench = "regular classic milk tea" if _is_boba(concept) else (entries[0]["item"] if entries else None)
    price_ladder = {"benchmark_item": bench, "entries": entries,
                    "median": round(statistics.median(prices), 2) if prices else None,
                    "rule": "the same drink at a regular size; a menu line that gives no size counts as regular",
                    "prices_compared": len(prices), "prices_found": len(all_prices),
                    "median_all_prices": round(statistics.median(all_prices), 2) if all_prices else None,
                    "empty_bands": empty, "no_price": no_price}

    # balanced reviews: each read shop's window, then per-shop shares averaged with equal weight
    ev = [_shop_evidence(p, themes, today) for p in ok]
    counted = [e for e in ev if e["text_reviews"] > 0]
    visited = [e for e in ev if e["visit_reviews"] > 0]          # rates per 100 reviews count reviews of 20 words or more
    n_visit = sum(e["visit_reviews"] for e in ev)
    n_reviews, n_raw = sum(e["text_reviews"] for e in ev), sum(e["window"]["text_reviews_fetched"] for e in ev)
    n_eff_reviews = effective_n([e["text_reviews"] for e in counted])
    review_basis = {
        "rule": f"last {WINDOW_MONTHS} months; {WINDOW_FALLBACK_MONTHS} when a shop has fewer than "
                f"{MIN_WINDOW_TEXT} text reviews in {WINDOW_MONTHS}",
        "weighting": "each read shop counts equally (average of per-shop shares)",
        "shops": [{"name": e["name"], **e["window"], "customer_groups_from": e["segments_basis"],
                   "reply_rate": e["reply_rate"], "visit_reviews": e["visit_reviews"]} for e in ev],
        "rate_rule": f"rates per 100 reviews count reviews of {MIN_VISIT_WORDS} words or more, the ones that describe a visit",
        "min_visit_words": MIN_VISIT_WORDS, "visit_reviews": n_visit,
        "shops_read": len(ev), "text_reviews": n_reviews, "text_reviews_raw": n_raw,
        "text_reviews_effective": round(n_eff_reviews, 1),
    }

    pain_matrix, complaint_share, theme_totals, claims = [], [], {}, []
    for th in themes:
        cells, complaining, praising, any_c, with_data = [], 0, 0, 0, 0
        pos_t = neg_t = raw_pos = raw_neg = raw_complaining = raw_with_data = 0
        neg_shares, pos_shares, sizes = [], [], []
        for e in ev:
            c, rc = e["themes"][th], e["themes_raw"][th]
            n, rn = c["pos"] + c["neg"], rc["pos"] + rc["neg"]
            pos_t, neg_t, raw_pos, raw_neg = pos_t + c["pos"], neg_t + c["neg"], raw_pos + rc["pos"], raw_neg + rc["neg"]
            raw_with_data += rn > 0
            raw_complaining += rn > 0 and rc["neg"] >= 2 and rc["neg"] / rn >= 0.3
            base = {"competitor": e["name"], "text_reviews": e["text_reviews"], "raw": {"pos": rc["pos"], "neg": rc["neg"]}}
            if n == 0:
                cells.append({**base, "value": "no data", "count": 0, "pos": 0, "neg": 0, "quote": None})
                continue
            with_data += 1
            any_c += c["neg"] > 0
            share = c["neg"] / n
            neg_shares.append(share)
            pos_shares.append(c["pos"] / n)
            sizes.append(n)
            complaining += c["neg"] >= 2 and share >= 0.3
            value = "complained" if share >= 0.5 else "praised" if share <= 0.2 else "mixed"
            praising += value == "praised" and c["pos"] >= 2
            first, second = ("neg", "pos") if value != "praised" else ("pos", "neg")
            cells.append({**base, "value": value, "count": n, "pos": c["pos"], "neg": c["neg"],
                          "quote": e["newest"](first, th) or e["newest"](second, th)})
        pain_matrix.append({"theme": th, "cells": cells})
        rate = lambda key: equal_weight([e["themes_visit"][th][key] / e["visit_reviews"] for e in visited])  # noqa: E731
        rate_all = lambda key: equal_weight([e["themes"][th][key] / e["text_reviews"] for e in counted])  # noqa: E731
        complaint_rate, praise_rate = rate("neg") or 0.0, rate("pos") or 0.0
        mention_rate = equal_weight([(e["themes_visit"][th]["pos"] + e["themes_visit"][th]["neg"]) / e["visit_reviews"]
                                     for e in visited]) or 0.0
        negative_share, positive_share = equal_weight(neg_shares), equal_weight(pos_shares)
        mentions, raw = pos_t + neg_t, {"mentions": raw_pos + raw_neg, "pos": raw_pos, "neg": raw_neg,
                                        "text_reviews": n_raw}
        n_eff = effective_n(sizes)
        complaint = _claim(f"theme:{th}", "complaint", th, mentions, "comments", complaining, with_data,
                           negative_share, n_eff, {"complaints": raw_neg, "comments": raw_pos + raw_neg})
        praise = _claim(f"love:{th}", "praise", th, mentions, "comments", praising, with_data,
                        positive_share, n_eff, {"praise": raw_pos, "comments": raw_pos + raw_neg})
        claims += [complaint, praise]
        theme_totals[th] = {
            "mentions": mentions, "pos": pos_t, "neg": neg_t,
            "mention_rate": round(mention_rate, 4), "complaint_rate": round(complaint_rate, 4),
            "praise_rate": round(praise_rate, 4),
            "rates_per_100_of": "reviews of 20 words or more",
            "complaint_rate_all_reviews": round(rate_all("neg") or 0.0, 4),
            "praise_rate_all_reviews": round(rate_all("pos") or 0.0, 4),
            "negative_share": None if negative_share is None else round(negative_share, 4),
            "positive_share": None if positive_share is None else round(positive_share, 4),
            "shops_with_data": with_data, "shops_complaining": complaining, "shops_praising": praising,
            "raw": raw,
        }
        complaint_share.append({
            "theme": th, "shops_complaining": complaining, "shops_with_data": with_data,
            "shops_with_any_complaint": any_c, "complaints": neg_t,
            "share": round(complaining / with_data, 2) if with_data else 0.0,
            "complaint_rate": round(complaint_rate, 4),
            "n": mentions, "level": complaint["level"],
            "raw": {"complaints": raw_neg, "shops_complaining": raw_complaining, "shops_with_data": raw_with_data,
                    "complaint_rate_pooled": round(raw_neg / n_raw, 4) if n_raw else 0.0},
        })
    complaint_share.sort(key=lambda x: (-x["complaint_rate"], -x["complaints"]))

    # customer groups
    seg_names: list[str] = []
    for e in ev:
        for s in list(e["segments"]) + list(e["segments_raw"]):
            if s not in seg_names:
                seg_names.append(s)
    seg_counted = [e for e in ev if e["segments_n"] > 0]
    by_window = all(e["segments_basis"] == "window" for e in ev)          # per-review groups: the visit-review rule applies
    seg_of = (lambda e: e["segments_visit"]) if by_window else (lambda e: e["segments"])       # noqa: E731
    size_of = (lambda e: e["visit_reviews"]) if by_window else (lambda e: e["segments_n"])     # noqa: E731
    seg_rated = [e for e in ev if size_of(e) > 0]
    seg_n = sum(size_of(e) for e in ev)
    seg_eff = effective_n([size_of(e) for e in seg_rated])
    segments = []
    for s in seg_names:
        total = sum(seg_of(e).get(s, 0) for e in ev)
        share = equal_weight([seg_of(e).get(s, 0) / size_of(e) for e in seg_rated]) or 0.0
        share_all = equal_weight([e["segments"].get(s, 0) / e["segments_n"] for e in seg_counted]) or 0.0
        raw_total = sum(e["segments_raw"].get(s, 0) for e in ev)
        claim = _claim(f"who:{s}", "customer group", s, seg_n, "reviews",
                       sum(1 for e in ev if seg_of(e).get(s, 0) >= 2), len(ev), share, seg_eff,
                       {"mentions": raw_total, "text_reviews": n_raw})
        claims.append(claim)
        segments.append({"segment": s, "mentions": total, "share": round(share, 4), "n": seg_n,
                         "share_all_reviews": round(share_all, 4),
                         "shops_agreeing": claim["shops_agreeing"], "level": claim["level"],
                         "raw": claim["raw"]})
    segments.sort(key=lambda x: (-x["share"], -x["mentions"]))
    segment_totals = {x["segment"]: x["mentions"] for x in segments if x["mentions"]}
    seg_rate = {x["segment"]: x["share"] for x in segments}

    def pooled(pick_count, pick_size, src: str | None) -> float | None:
        """A rate pooled over the read shops for one source (or all), as a share. None when nothing was read."""
        rows = [e["by_source"][src] for e in ev if src in e["by_source"]] if src else None
        count = sum(pick_count(r) for r in rows) if src else None
        size = sum(pick_size(r) for r in rows) if src else None
        return round(count / size, 4) if size else None

    sources = sorted({src for e in ev for src in e["by_source"]})
    rates_by_source = {"rule": review_basis["rate_rule"], "min_words": MIN_VISIT_WORDS,
                       "review_counts": {src: {"all": sum(e["by_source"][src]["reviews"] for e in ev if src in e["by_source"]),
                                         "of_20_words_or_more": sum(e["by_source"][src]["visit_reviews"] for e in ev if src in e["by_source"])}
                                   for src in sources},
                       "rates": []}
    for x in segments:
        g = x["segment"]
        rates_by_source["rates"].append({
            "id": f"who:{g}", "what": f"reviews that name {g}",
            "before": {**{src: pooled(lambda r: r["segments"].get(g, 0), lambda r: r["reviews"], src) for src in sources},
                       "overall": x["share_all_reviews"]},
            "after": {**{src: pooled(lambda r: r["segments_visit"].get(g, 0), lambda r: r["visit_reviews"], src) for src in sources},
                      "overall": x["share"]}})
    for th in themes:
        for key, word in (("neg", "complain about"), ("pos", "praise")):
            tt = theme_totals[th]
            rates_by_source["rates"].append({
                "id": f"{'theme' if key == 'neg' else 'love'}:{th}", "what": f"reviews that {word} {th}",
                "before": {**{src: pooled(lambda r: r["themes"][th][key], lambda r: r["reviews"], src) for src in sources},
                           "overall": tt["complaint_rate_all_reviews" if key == "neg" else "praise_rate_all_reviews"]},
                "after": {**{src: pooled(lambda r: r["themes_visit"][th][key], lambda r: r["visit_reviews"], src) for src in sources},
                          "overall": tt["complaint_rate" if key == "neg" else "praise_rate"]}})

    labeling = sum(e["labeling"] for e in ev)
    reply_rates = [e["reply_rate"] for e in ev if e["reply_rate"] is not None]
    med_reply = round(statistics.median(reply_rates), 2) if reply_rates else None
    raw_replies = [r for p in ok if (r := (p.get("stats") or {}).get("owner_response_rate")) is not None]

    # rival watch: fluke odds replace the old rough-patch and early-warning rules
    rival_watch, vulnerable = [], []
    for p in ok:
        pl, s = p["place"], p.get("stats") or {}
        name = pl["name"]
        new7 = sum(1 for r in p.get("reviews") or []
                   if (d := _date(r.get("iso_date"))) and (today - d).days < 7)
        low = sorted((t for t in p["analysis"].get("review_tags") or []
                      if (t.get("rating") or 5) <= 2 and any(k.startswith("neg:") for k in t.get("quotes") or {})),
                     key=lambda t: t.get("iso_date") or "", reverse=True)
        newest_low = None
        if low:
            t = low[0]
            newest_low = {"quote": next(q for k, q in t["quotes"].items() if k.startswith("neg:")),
                          "iso_date": t["iso_date"], "rating": t["rating"], "source": t["source"]}
        fl = shop_fluke(p, today, (listing.get(name) or {}).get("place"))
        status = dip_status(fl)
        reason = fluke_phrase(fl) if fl else "no reviews in the last 30 days (0 reviews)"
        since = today - timedelta(days=RECENT_DAYS)
        recent_text = sum(1 for r in p.get("reviews") or []
                          if r.get("snippet") and (d := _date(r.get("iso_date"))) and d > since)
        rival_watch.append({
            "name": name, "rating": pl.get("rating"), "review_count": pl.get("review_count"),
            "yelp_rating": pl.get("yelp_rating"),
            "last_30d_rating": fl["recent_average"] if fl else None, "last_30d_count": fl["n"] if fl else 0,
            "last_30d_text_count": recent_text,
            "older_rating": fl["older_average"] if fl else None, "older_count": fl["older_n"] if fl else None,
            "fluke_p": fl["p"] if fl else None, "fluke_one_in": fl["one_in"] if fl else None,
            "fluke_draws": FLUKE_DRAWS, "baseline": fl["baseline"] if fl else None,
            "new_last_7d": new7, "status": status, "status_reason": reason,
            "reply_rate": s.get("owner_response_rate"), "newest_low_review": newest_low,
            "quadrant": group.get(name), "data_id": pl.get("data_id"),
        })
        why = []
        if group.get(name) == "Vulnerable incumbents":
            why.append(f"more reviews than the area's middle shop ({pl.get('review_count')}) with a below-middle "
                       f"adjusted rating ({shrunk.get(name)})")
        if status in DIP_STATUSES:
            why.append(f"{status.lower()}: {reason}")
        if why:
            vulnerable.append({"name": name, "why": "; ".join(why)})

    # stars at stake: what a complaint costs (all tagged reviews) against the gap (the window): the groups
    at_stake = stakes.stars_at_stake(ok, themes, {c["theme"]: (c["shops_complaining"], len(ev)) for c in complaint_share})
    for row in at_stake["themes"]:
        row["level"] = None if row["stars_lost"] is None else how_sure(row["complaints"], row["shops_agreeing"])
        row["praise_level"] = (None if row["praise_lift"] is None
                               else how_sure(row["praise_mentions"], row["praise_shops_agreeing"]))
        if row["stars_lost"] is not None:
            claim = _claim(f"stake:{row['theme']}", "stars at stake", row["theme"], row["complaints"], "reviews",
                           row["shops_agreeing"], row["shops_compared"])
            claim.update(stars_lost=row["stars_lost"], stars_lost_range_90=row["stars_lost_range_90"], group=row["group"])
            claims.append(claim)

    # the late-night gap: a supply gap from posted hours, not from reviews
    weeknights = [per_day[d] for d in ("monday", "tuesday", "wednesday", "thursday") if per_day[d]["shops_reporting"]]
    typical_night = sorted(weeknights, key=lambda v: v["past_10pm"])[len(weeknights) // 2] if weeknights else None
    late_mentions = theme_totals.get("hours", {}).get("mentions", 0) + segment_totals.get("studiers/remote workers", 0)
    late_rate = theme_totals.get("hours", {}).get("mention_rate", 0.0) + seg_rate.get("studiers/remote workers", 0.0)
    supply_gaps = []
    if typical_night:
        k, n = typical_night["past_10pm"], typical_night["shops_reporting"]
        weekend = max(per_day[d]["past_10pm"] for d in ("friday", "saturday"))
        supply_gaps.append({
            "id": "hours:late_night", "kind": "hours", "label": "open past 10 PM",
            "shops_open": k, "shops": n, "closed_share": round(1 - k / n, 2), "weekend_open": weekend,
            "source": "posted hours", "caveat": HOURS_CAVEAT,
            "mentions_per_100_reviews": round(late_rate * 100, 1), "mentions": late_mentions,
            "evidence": f"{k} of {n} shops are open past 10 PM on a typical weeknight, {weekend} on Fridays or Saturdays; "
                        f"{late_mentions} reviews in the window mention hours or studying"})
        claims.append(_claim("hours:late_night", "hours", "open past 10 PM on weeknights", n, "shops", n - k, n,
                             k / n, None, {"open_late": k, "shops": n}, census=True, caveat=HOURS_CAVEAT))
    if reply_rates:
        rated_n = sum(e["ratings"] for e in ev)
        under_half = sum(1 for x in reply_rates if x < 0.5)
        claims.append(_claim("reply:owner_replies", "owner replies", "owners reply to under half their reviews",
                             rated_n, "reviews", under_half, len(reply_rates), med_reply, None,
                             {"median_reply_rate": round(statistics.median(raw_replies), 2) if raw_replies else None}))
    with_menu = [p for p in area_profs if (p.get("menu") or {}).get("source_urls")]
    if with_menu:
        lacking = sum(1 for p in with_menu if not any(w in " ".join(p["menu"].get("notable_options") or []).lower()
                                                     for w in DIET_WORDS))
        claims.append(_claim("menu:diet", "menu", "menus with no dairy-free option", len(with_menu), "menus",
                             lacking, len(with_menu), lacking / len(with_menu), len(with_menu),
                             {"menus": len(with_menu), "menus_without": lacking}, caveat=extras.MENU_CAVEAT))
    if prices:
        claims.append(_claim("price", "price", "typical posted price", len(prices), "menus", len(prices),
                             len(area_profs), None, None, {"median": price_ladder["median"]}))
    if rated:
        leaders = len(quadrants["Leaders"])
        claims.append(_claim("crowd", "crowd", "popular and well rated shops", len(rated), "shops", leaders,
                             len(rated), leaders / len(rated), None,
                             {"shops_listed": len(universe), "shops_in_area": len(inside)},
                             census=True, caveat=RATINGS_CAVEAT))
    tested = sum(1 for r in rival_watch if r["fluke_p"] is not None)

    return {
        "universe_size": len(inside), "universe_listed": len(universe),
        "area": {"kind": edge["kind"], "name": edge["name"], "center": edge["center"], "radius_miles": edge["radius_miles"],
                 "buffer_miles": edge["buffer_miles"], "features": edge["features"], "features_not_used": edge["not_used"],
                 "source": edge["source"], "shops_listed": len(universe), "shops_in_area": len(inside),
                 "on_boundary_streets": [p["name"] for p in inside if where[p["name"]]["where"] == "boundary street"],
                 "also_nearby": [{"name": p["name"], "distance_miles": where[p["name"]]["distance_miles"],
                                  "edge_miles": where[p["name"]]["edge_miles"],
                                  "rating": p.get("rating"), "review_count": p.get("review_count")} for p in outside]},
        "shops": shops,
        "median_rating": med_r, "median_review_count": med_c,
        "area_average_rating": None if area_avg is None else round(area_avg, 2),
        "median_shrunk_rating": med_s, "shrink_weight_reviews": SHRINK_REVIEWS,
        "quadrants": quadrants, "hours_gap": hours_gap, "price_ladder": price_ladder, "rates_by_source": rates_by_source,
        "review_basis": review_basis,
        "pain_matrix": pain_matrix, "complaint_share": complaint_share, "theme_totals": theme_totals,
        "segments": segments, "segment_totals": segment_totals,
        "labeling_complaints": labeling, "median_owner_reply_rate": med_reply,
        "median_owner_reply_rate_raw": round(statistics.median(raw_replies), 2) if raw_replies else None,
        "claims": claims,
        "stars_at_stake": at_stake, "supply_gaps": supply_gaps,
        # from the places and licenses stages; None when the run was collected without them
        "busy_hours": extras.busy_hours(places, shops_marked) if places else None,
        "features": extras.features(places, shops_marked, {n for v in per_day.values() for n in v["past_10pm_names"]}) if places else None,
        "new_arrivals": extras.new_arrivals(licenses, universe, today) if licenses else None,
        "rival_watch": rival_watch, "vulnerable": vulnerable, "coming_soon": coming_soon,
        # several shops are tested at once, so a Possible dip somewhere is expected by chance alone
        "dip_test": {"shops_tested": tested, "possible_dips_expected_by_chance": round(tested * settings.POSSIBLE_DIP_P, 1),
                     "alert_on": "Unusual dip"},
    }


# ---------- what to act on, in order ----------

def priorities(signals: dict) -> list[dict]:
    """The gaps worth acting on, most pressing first: Fix first themes (most stars at stake first), then open
    supply gaps (the late-night gap), then Must match themes. Low stakes themes are left out.
    For signals scored before stars at stake existed, the old opportunity list is returned as it was."""
    at_stake = signals.get("stars_at_stake")
    if at_stake is None:
        return [{k: o.get(k) for k in ("id", "label", "demand", "failing_share", "score", "evidence")}
                for o in signals.get("opportunities") or []]

    def theme(row: dict) -> dict:
        gap, rng = row["gap"], row["stars_lost_range_90"]
        return {"id": f"theme:{row['theme']}", "label": row["theme"], "group": row["group"],
                "stars_at_stake": row["stars_lost"], "range_90": rng, "complaints": row["complaints"], "level": row["level"],
                "evidence": f"a complaint goes with about {row['stars_lost']} fewer stars (90% range {rng['low']} to "
                            f"{rng['high']}, {row['complaints']} complaints); repeat complaints at "
                            f"{gap['shops_with_repeat_complaints']} of {gap['shops_read']} read shops"}

    rows = at_stake.get("themes") or []
    supply = [{"id": g["id"], "label": g["label"], "group": "Supply gap", "stars_at_stake": None, "range_90": None,
               "complaints": None, "level": "Strong", "evidence": g["evidence"]}
              for g in signals.get("supply_gaps") or [] if g.get("closed_share", 0) >= 0.5]
    return ([theme(r) for r in rows if r["group"] == "Fix first"] + supply
            + [theme(r) for r in rows if r["group"] == "Must match"])


# ---------- the stage ----------

def themes_of(run: dict) -> list[str]:
    """The themes a run was tagged with: saved on the run, else the saved pain matrix's order, else the tags."""
    if run.get("themes"):
        return list(run["themes"])
    st = run.get("stages") or {}
    saved = ((st.get("signals") or {}).get("data") or {}).get("pain_matrix") or []
    if saved:
        return [row["theme"] for row in saved]
    seen: list[str] = []
    for p in (st.get("profiles") or {}).get("data") or []:
        for t in (p.get("analysis") or {}).get("review_tags") or []:
            for th in (t.get("pos") or []) + (t.get("neg") or []):
                if th not in seen:
                    seen.append(th)
    return seen


def analyze(run: dict, today: date | None = None, radius: float | None = None) -> dict:
    """The signals stage for a saved run. Pure: reads the competitors and profiles stages, calls nothing
    outside this process, and leaves `run` untouched. `today` defaults to the run's as_of date."""
    st = run.get("stages") or {}
    comp = (st.get("competitors") or {}).get("data") or {}
    profs = (st.get("profiles") or {}).get("data") or []
    when = today or _date(run.get("as_of")) or date.today()
    num = compute(comp.get("universe") or [], profs, themes_of(run), comp.get("coming_soon") or [], when,
                  run.get("concept") or "", radius,
                  places=(st.get("places") or {}).get("data"), licenses=(st.get("licenses") or {}).get("data"),
                  area_name=run.get("area"))
    return plays.signals(num, when)


def annotate(run: dict, signals: dict) -> None:
    """Copy each shop's distance, in_area, shrunk rating and group from the signals onto the run's places,
    where the report and the Claude stages read them. The one step that writes to a run; analyze() does not."""
    rows = {s["name"]: s for s in signals.get("shops") or []}
    st = run.get("stages") or {}
    places = list((st.get("competitors") or {}).get("data", {}).get("universe") or [])
    places += [p["place"] for p in (st.get("profiles") or {}).get("data") or [] if p.get("place")]
    for pl in places:
        row = rows.get(pl.get("name"))
        if row:
            pl.update(distance_miles=row["distance_miles"], in_area=row["in_area"],
                      shrunk_rating=row["shrunk_rating"], quadrant=row["quadrant"])
            if row.get("area_where"):
                pl["area_where"] = row["area_where"]
