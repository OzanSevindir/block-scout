"""Busy hours, shop features and new arrivals. Plain Python, standard library only: no network.

analyze.py calls these on two saved stages that enrich.py collects:
  - "places": per shop, what Google lists (popular times, hours, rating summary, a few attribute groups);
  - "licenses": new business licenses from Seattle's open data.

Busy hours are relative to each shop's own weekly peak (0-100). They are not visitor counts, and a shop
with a quiet peak looks as "busy" at its best hour as a packed one. The market strip is the plain average of
the shops' curves, every shop weighted equally, with the number of shops behind each hour.
A feature Google does not list for a shop is unknown, not absent: counts are None when no shop has listings.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
BUSY_LABEL = "relative to each shop's own peak, not visitor counts"
LATE_FROM, LATE_AFTER = 21, 22            # the late check runs from 9 PM to close, for shops open past 10 PM
# menu pages often leave out milk swaps: an absence on a page is not an absence in the shop
MENU_CAVEAT = "Menus checked online; ask in store."
CHAIN_NOTE = "A chain's new location may not get a new license, so some openings will be missing here."
EXTENSION_GROUPS = ("service_options", "amenities", "crowd", "highlights", "offerings")
FEATURES = [   # id, label, (attribute group, words to find) per way Google may list it
    ("wifi", "Wi-Fi", [("amenities", "wi-fi"), ("amenities", "wifi")]),
    ("dine_in", "dine-in", [("service_options", "dine-in"), ("service_options", "dine in")]),
    ("laptop", "good for working on a laptop", [(None, "laptop")]),
    ("college_students", "college students in the crowd", [("crowd", "college student"), ("crowd", "university student")]),
    ("late_night", "late-night food or drinks", [(None, "late-night"), (None, "late night")]),
    ("delivery", "delivery", [("service_options", "delivery")]),
]
DRINK_NAICS, MAYBE_NAICS = "722515", "722513"       # snack and nonalcoholic beverage bars; limited-service restaurants
DRINK_NAME = re.compile(r"\b(teas?|tea\s?house|teahouse|boba|drinks?)\b", re.I)
# sorting a drink-shop license by its trade name: tea drinks apart from coffee or juice
TEA_NAME = re.compile(r"\b(teas?|tea\s?house|teahouse|boba|bubble|matcha|chai|tapioca)\b", re.I)
COFFEE_OR_JUICE_NAME = re.compile(r"\b(coffees?|caf[eé]s?|espresso|roast(?:ers?|ery|ing)?|moka|mocha|java|beans?|juices?|juicery|"
                                  r"smoothies?)\b", re.I)
DRINK_KINDS = ("tea", "coffee or juice", "unclear")
_STOP = {"the", "and", "a", "of", "cafe", "shop", "store", "house", "bar", "co", "company", "llc", "inc", "seattle",
         "uw", "u", "district", "tea", "teas", "boba", "bubble", "milk", "university"}


# ---------- times ----------

def clean_time(label: str | None) -> str:
    """Google writes "9 PM" with a narrow no-break space; plain spaces everywhere here."""
    return re.sub(r"\s+", " ", (label or "").replace(" ", " ").replace(" ", " ")).strip()


def parse_hour(label: str | None) -> int | None:
    """"6 AM" -> 6, "12 PM" -> 12, "12 AM" -> 0, "9:30 PM" -> 21. None if it is not a clock time."""
    m = re.fullmatch(r"(\d{1,2})(?::\d{2})?\s*([ap])\.?m\.?", clean_time(label).lower())
    if not m:
        return None
    return int(m.group(1)) % 12 + (12 if m.group(2) == "p" else 0)


def hour_label(hour: int) -> str:
    h = hour % 24
    return f"{h % 12 or 12} {'AM' if h < 12 else 'PM'}"


def _open_range(hours: dict | None, day: str) -> tuple[int, int] | None:
    """(opening hour, closing hour) for a weekday; closing past midnight runs over 24 (1 AM -> 25)."""
    spec = (hours or {}).get(day)
    if isinstance(spec, dict):
        opens, closes = parse_hour(spec.get("opens")), parse_hour(spec.get("closes"))
    elif isinstance(spec, str) and "24 hours" in spec.lower():
        return 0, 24
    elif isinstance(spec, str) and "closed" not in spec.lower():
        parts = re.split(r"\s*[–—-]\s*", clean_time(spec).split(",")[-1])
        if len(parts) != 2:
            return None
        opens, closes = parse_hour(parts[0]), parse_hour(parts[1])
        if opens is None and closes is not None:      # "5–10 PM": the opening time shares the closing time's AM or PM
            opens = parse_hour(f"{parts[0].strip()} {'PM' if closes >= 12 else 'AM'}")
    else:
        return None
    if opens is None or closes is None:
        return None
    return opens, closes + 24 if closes <= opens else closes


def hours_by_day(place: dict | None) -> dict:
    """A place's opening hours as {weekday: value}, whichever of Google's two shapes it came in."""
    hours = (place or {}).get("hours")
    if isinstance(hours, list):          # Google Maps: [{"sunday": "10 AM–10 PM"}, ...]
        return {k.lower(): v for item in hours if isinstance(item, dict) for k, v in item.items()}
    return {k.lower(): v for k, v in (hours or {}).items()} if isinstance(hours, dict) else {}


def _clock(label: str, half: str | None = None) -> int | None:
    """Minutes after midnight: "9:30 PM" -> 1290. half ("a" or "p") is used when the label has no AM or PM."""
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?(?:\s*([ap])\.?m\.?)?", clean_time(label).lower())
    half = (m.group(3) if m else None) or half
    if not m or half is None:
        return None
    return (int(m.group(1)) % 12 + (12 if half == "p" else 0)) * 60 + int(m.group(2) or 0)


def open_spans(spec) -> list[tuple[int, int]] | None:
    """One day's posted hours as (opens, closes) in minutes; closing past midnight runs over 24 hours.
    [] when the shop is closed that day, None when the hours are missing or unreadable."""
    if not isinstance(spec, str) or not spec.strip():
        return None
    if "closed" in spec.lower():
        return []
    if "24 hours" in spec.lower():
        return [(0, 24 * 60)]
    spans = []
    for part in clean_time(spec).split(","):
        ends = re.split(r"\s*[\u2013\u2014-]\s*", part.strip())
        closes = _clock(ends[1]) if len(ends) == 2 else None
        opens = _clock(ends[0], "p" if closes is not None and closes >= 12 * 60 else "a") if closes is not None else None
        if opens is None or closes is None:
            return None
        spans.append((opens, closes + 24 * 60 if closes <= opens else closes))
    return spans


def _median(values: list[float]) -> float:
    xs = sorted(values)
    mid = len(xs) // 2
    return xs[mid] if len(xs) % 2 else (xs[mid - 1] + xs[mid]) / 2


def typical_week(universe: list[dict]) -> dict | None:
    """The typical shop's week from posted hours: hours open on a day it opens, days open, weeknight closing time.
    Each is the middle value across shops whose seven days are all readable. None when no shop qualifies."""
    hours, days, closes = [], [], []
    for p in universe:
        week = {d: open_spans(hours_by_day({"hours": p.get("hours_week")}).get(d)) for d in DAYS}
        if any(v is None for v in week.values()):
            continue
        open_days = [sum(b - a for a, b in spans) / 60 for spans in week.values() if spans]
        if not open_days:
            continue
        hours.append(sum(open_days) / len(open_days))
        days.append(len(open_days))
        nights = [week[d][-1][1] for d in DAYS[:4] if week[d]]          # Monday to Thursday
        if nights:
            closes.append(_median(nights))
    if not hours:
        return None
    close = _median(closes) if closes else None
    return {"shops": len(hours), "hours_per_day": round(_median(hours) * 2) / 2, "days_per_week": round(_median(days)),
            "weeknight_close": None if close is None else hour_label(int(close // 60)) if close % 60 == 0
            else f"{int(close // 60) % 12 or 12}:{int(close % 60):02d} {'AM' if int(close // 60) % 24 < 12 else 'PM'}",
            "source": "posted hours"}


# ---------- busy hours ----------

def shop_curve(place: dict | None) -> dict | None:
    """One shop's week: {weekday: {hour: busyness 0-100 of its own weekly peak}}, for the hours it is open.
    Hours past midnight belong to the evening they follow (1 AM on Friday's row is hour 25). None when Google
    gave no popular times, or the whole week is flat zero."""
    graph = ((place or {}).get("popular_times") or {}).get("graph_results") or {}
    hours = hours_by_day(place)
    raw: dict[str, dict[int, float]] = {}
    for day in DAYS:
        row, prev, wrapped = {}, None, False
        for item in graph.get(day) or []:
            h, score = parse_hour(item.get("time")), item.get("busyness_score")
            if h is None or not isinstance(score, (int, float)):
                continue
            if prev is not None and h < prev:       # the list has run past midnight
                wrapped = True
            prev = h
            row[h + 24 if wrapped else h] = float(score)
        raw[day] = row
    week: dict[str, dict[int, float]] = {}
    for i, day in enumerate(DAYS):
        span, row = _open_range(hours, day), dict(raw[day])
        if span:                                    # posted hours decide when the shop is open
            after = raw[DAYS[(i + 1) % 7]]          # hours after midnight may sit at the start of the next day's list
            for h in range(24, span[1]):
                if h not in row and h - 24 in after:
                    row[h] = after[h - 24]
            row = {h: s for h, s in row.items() if span[0] <= h < span[1]}
        else:                                       # no posted hours: a bar means open
            row = {h: s for h, s in row.items() if s > 0}
        if row:
            week[day] = row
    peak = max((s for row in week.values() for s in row.values()), default=0)
    if not peak:
        return None
    return {day: {h: round(100 * s / peak) for h, s in row.items()} for day, row in week.items()}


def _peak(curve: dict) -> dict:
    day, hour = max(((d, h) for d, row in curve.items() for h in row), key=lambda dh: (curve[dh[0]][dh[1]], -DAYS.index(dh[0]), -dh[1]))
    return {"day": day, "hour": hour % 24, "label": hour_label(hour)}


def busy_hours(places: dict | None, universe: list[dict]) -> dict:
    """Per shop, the weekly curve; the market strip (equal-weight average with shops per hour); the late check."""
    inside = [p for p in universe if p.get("in_area", True)]
    by_name = {s.get("name"): s for s in (places or {}).get("shops") or []}
    shops, without = [], []
    for p in inside:
        entry = by_name.get(p["name"]) or {}
        curve = shop_curve(entry.get("panel")) or shop_curve(entry.get("place"))
        if curve is None:
            without.append(p["name"])
            continue
        shops.append({"name": p["name"], "peak": _peak(curve),
                      "curve": {day: [{"hour": h, "label": hour_label(h), "busyness": v} for h, v in sorted(row.items())]
                                for day, row in curve.items()},
                      "_curve": curve})
    market = {}
    for day in DAYS:
        hours = sorted({h for s in shops for h in s["_curve"].get(day, {})})
        market[day] = [{"hour": h, "label": hour_label(h),
                        "busyness": round(sum(s["_curve"][day][h] for s in shops if h in s["_curve"].get(day, {}))
                                          / sum(1 for s in shops if h in s["_curve"].get(day, {}))),
                        "shops": sum(1 for s in shops if h in s["_curve"].get(day, {}))} for h in hours]
    late = []
    for s in shops:
        nights = {day: {h: v for h, v in row.items() if h >= LATE_FROM} for day, row in s["_curve"].items()
                  if any(h >= LATE_AFTER for h in row)}       # open past 10 PM that night
        if not nights:
            continue
        values = [v for row in nights.values() for v in row.values()]
        hours = sorted({h for row in nights.values() for h in row})
        late.append({"name": s["name"], "nights": len(nights), "closes": hour_label(max(hours) + 1),
                     "average": round(sum(values) / len(values)), "peak": max(values),
                     "by_hour": [{"hour": h, "label": hour_label(h),
                                  "busyness": round(sum(row[h] for row in nights.values() if h in row)
                                                    / sum(1 for row in nights.values() if h in row)),
                                  "nights": sum(1 for row in nights.values() if h in row)} for h in hours]})
    late.sort(key=lambda x: -x["average"])
    for s in shops:
        del s["_curve"]
    return {"label": BUSY_LABEL, "fetched_at": (places or {}).get("fetched_at"), "source": (places or {}).get("busy_hours_source"),
            "shops_in_area": len(inside), "shops_with_data": len(shops), "shops_without_data": without,
            "shops": shops, "market": market,
            "late_check": {"rule": "shops open past 10 PM: busyness from 9 PM to close, against each shop's own weekly peak",
                           "shops": late,
                           "average": round(sum(x["average"] for x in late) / len(late)) if late else None}}


# ---------- features ----------

def _listed(place: dict | None) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for block in (place or {}).get("extensions") or []:
        for group, values in (block or {}).items():
            if group in EXTENSION_GROUPS and isinstance(values, list):
                out.setdefault(group, []).extend(str(v) for v in values)
    return out


def features(places: dict | None, universe: list[dict], open_late: set[str] | list[str]) -> dict:
    """How many shops list each feature. A shop whose listing came back with none of the attribute groups is
    not counted either way: Google did not say. Study-friendly = Wi-Fi + dine-in + open past 10 PM."""
    inside = [p for p in universe if p.get("in_area", True)]
    by_name = {s.get("name"): s for s in (places or {}).get("shops") or []}
    listed = {p["name"]: _listed((by_name.get(p["name"]) or {}).get("place")) for p in inside}
    known = [n for n, groups in listed.items() if groups]
    late = [p["name"] for p in inside if p["name"] in set(open_late)]

    def has(name: str, ways: list) -> bool:
        for group, word in ways:
            pool = listed[name].get(group, []) if group else [v for vs in listed[name].values() for v in vs]
            if any(word in v.lower() for v in pool):
                return True
        return False

    rows, flags = [], {}
    for fid, label, ways in FEATURES:
        names = [n for n in known if has(n, ways)]
        flags[fid] = set(names)
        rows.append({"id": fid, "label": label, "shops": len(names) if known else None, "names": names if known else None})
    study = sorted(flags["wifi"] & flags["dine_in"] & set(late)) if known else None
    return {"fetched_at": (places or {}).get("fetched_at"), "source": (places or {}).get("features_source"),
            "shops_in_area": len(inside), "shops_with_listings": len(known),
            "note": None if known else "Google returned no service, amenity or crowd attributes for these shops, so these counts are unknown.",
            "features": rows,
            "open_past_10pm": {"shops": len(late), "names": late, "source": "posted hours"},
            "study_friendly": {"rule": "Wi-Fi + dine-in + open past 10 PM", "shops": None if study is None else len(study),
                               "names": study}}


# ---------- new arrivals ----------

def is_drink_business(row: dict) -> bool:
    """A snack and nonalcoholic beverage bar (722515), or a limited-service restaurant (722513) whose trade name
    says tea, boba or drink."""
    code, name = str(row.get("naics_code") or ""), row.get("trade_name") or ""
    return code == DRINK_NAICS or (code == MAYBE_NAICS and bool(DRINK_NAME.search(name)))


def drink_kind(trade_name: str | None) -> str:
    """Which kind of drink shop a trade name says it is: "tea", "coffee or juice", or "unclear" when the name
    says neither. A name is all we have, so this sorts licenses; it does not prove what a shop sells."""
    name = trade_name or ""
    if TEA_NAME.search(name):
        return "tea"
    return "coffee or juice" if COFFEE_OR_JUICE_NAME.search(name) else "unclear"


def zip_of(address: str | None) -> str | None:
    """The five-digit ZIP code an address ends with."""
    m = re.search(r"\b(\d{5})(?:-\d{4})?\s*(?:,\s*(?:USA|United States))?\s*$", address or "")
    return m.group(1) if m else None


def license_counts(rows: list[dict]) -> dict:
    """New drink-shop licenses counted by kind. A license matched to a shop on our map counts as tea-or-boba
    whatever its trade name says: the map search listed that shop for the concept."""
    kind = lambda r: "tea" if r.get("on_maps") else (r.get("kind") or drink_kind(r.get("trade_name")))  # noqa: E731
    return {"total": len(rows), "tea": sum(1 for r in rows if kind(r) == "tea"),
            "coffee_or_juice": sum(1 for r in rows if kind(r) == "coffee or juice"),
            "unclear": sum(1 for r in rows if kind(r) == "unclear"), "on_map": sum(1 for r in rows if r.get("on_maps"))}


def _tokens(name: str | None) -> set[str]:
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower().replace("'", "")
    toks = re.findall(r"[a-z0-9]+", s)
    return {t for t in toks if t not in _STOP} or set(toks)


def _street_number(address: str | None) -> str | None:
    m = re.match(r"\s*(\d+)\b", address or "")
    return m.group(1) if m else None


def match_shop(trade_name: str, street_address: str | None, universe: list[dict]) -> str | None:
    """The listed shop a license belongs to: same street number and a shared name word. With no street number
    on one side, the names must share every distinctive word."""
    number, words = _street_number(street_address), _tokens(trade_name)
    for p in universe:
        theirs, their_words = _street_number(p.get("address")), _tokens(p.get("name"))
        same = (number == theirs and bool(words & their_words)) if number and theirs else words == their_words
        if same:
            return p.get("name")
    return None


def _iso(yyyymmdd: str | None) -> str | None:
    m = re.fullmatch(r"(\d{4})-?(\d{2})-?(\d{2}).*", str(yyyymmdd or ""))
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else None


# License names on screen: a trade name the City holds in capitals is shown in title case, without a company
# suffix. These short words stay in capitals (a university, compass points on street names, a few initialisms).
COMPANY_SUFFIXES = ("LLC", "L.L.C.", "L.L.C", "INC", "INC.", "CORP", "CORP.", "CORPORATION", "LTD", "LTD.", "PLLC", "LLP")
KEEP_CAPITALS = ("UW", "USA", "US", "NE", "NW", "SE", "SW", "N", "S", "E", "W", "BBQ", "NYC", "II", "III", "IV")


def _shown_word(word: str) -> str:
    """One word of a name held in capitals: a known short word stays as it is, the rest get one capital."""
    bare = word.strip(".,")
    if bare in KEEP_CAPITALS or bare in COMPANY_SUFFIXES or not any(c.isalpha() for c in word):
        return word
    lowered, done = [], False
    for c in word.lower():                       # "MINA'S" -> "Mina's", "(THE" -> "(The", "47TH" -> "47th"
        lowered.append(c.upper() if c.isalpha() and not done else c)
        done = done or c.isalnum()
    return "".join(lowered)


def shown_name(name: str | None, drop_suffix: bool = True) -> str | None:
    """A license's trade name or street address as the report shows it: without a company suffix (LLC, Inc), and in
    title case when the City holds it in capitals. Short words in KEEP_CAPITALS (UW, NE) stay in capitals,
    and a name that is not all capitals keeps its own casing. Display only: matching uses the name as written."""
    words = (name or "").split()
    while drop_suffix and len(words) > 1 and words[-1].upper().strip(",") in COMPANY_SUFFIXES:
        words.pop()
        words[-1] = words[-1].rstrip(",")
    if not words:
        return None
    if any(c.islower() for w in words for c in w):
        return " ".join(words)
    return " ".join("-".join(_shown_word(part) for part in w.split("-")) for w in words)


def new_arrivals(licenses: dict | None, universe: list[dict], today: date) -> dict:
    """New business licenses for drink shops in the area's ZIP codes, newest first, each matched to the map."""
    rows = []
    for row in (licenses or {}).get("rows") or []:
        name, start = (row.get("trade_name") or "").strip(), _iso(row.get("license_start_date"))
        if not name or not start or not is_drink_business(row):
            continue
        shop = match_shop(name, row.get("street_address"), universe)
        rows.append({"trade_name": name, "license_start_date": start, "street_address": row.get("street_address"),
                     "zip": (row.get("zip") or "")[:5] or None, "kind": drink_kind(name), "on_maps": shop is not None, "matched_shop": shop,
                     "status": "on Google Maps" if shop else "not on Maps yet",
                     "starts_after_snapshot": start > today.isoformat()})
    rows.sort(key=lambda r: (r["license_start_date"], r["trade_name"]), reverse=True)
    return {"fetched_at": (licenses or {}).get("fetched_at"), "source": (licenses or {}).get("source"),
            "dataset": (licenses or {}).get("dataset"), "since": (licenses or {}).get("since"),
            "zips": (licenses or {}).get("zips") or [], "note": CHAIN_NOTE,
            "arrivals": rows, "on_maps": sum(r["on_maps"] for r in rows), "not_on_maps": sum(not r["on_maps"] for r in rows),
            "by_kind": {k: sum(1 for r in rows if r["kind"] == k) for k in DRINK_KINDS},
            "kind_rule": "sorted by trade name: tea, coffee or juice, or unclear when the name says neither"}
