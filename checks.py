"""The check menu: questions Python can answer from a saved run. Plain Python, standard library only.

A hunch is tested by picking 1 to 3 checks from this menu. Each check reads the snapshot (the run's saved
stages), never the network, and returns facts in the same shape as the facts table, each with an id:

    busy_share(days, from_hour, to_hour)   how busy the area's shops are in those hours, against their own peak
    late_check()                           who is open late, and how busy late shops are from 9 PM to close
    mentions(theme or terms, sentiment)    how often reviews raise a theme, or use certain words
    stars_at_stake(theme)                  how many stars go with a complaint about a theme, with its range
    price_position(price)                  where a price sits among the posted prices here
    new_arrivals(months)                   new drink-shop licenses nearby in the last N months
    calendar(days_ahead)                   dated events coming up

run_check(run, spec) never raises on a bad spec: it returns {"check", "args", "facts": [], "error": why}.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

import analyze
import extras
import facts as facts_table

DAY_GROUPS = {"weekdays": extras.DAYS[:5], "weeknights": extras.DAYS[:4], "weekend": ["friday", "saturday", "sunday"],
              "all": list(extras.DAYS)}
SENTIMENTS = ("neg", "pos", "any")
MENU = [
    {"check": "busy_share", "args": "days (weekday names, or one of weekdays, weeknights, weekend, all), from_hour, to_hour (0 to 26; 24 is midnight)",
     "returns": "average busyness in those hours and across the whole week, relative to each shop's own peak (not visitor counts), and the shops behind it"},
    {"check": "late_check", "args": "none",
     "returns": "shops open past 10 PM on weeknights and weekends, and how busy late shops are from 9 PM to close"},
    {"check": "mentions", "args": "theme (one of the review themes) OR terms (1 to 6 words or short phrases to look for in review text), and sentiment (neg, pos or any)",
     "returns": "how many reviews in the review window raise it, at how many shops; for terms, sentiment is read from the stars (neg: 2 or fewer, pos: 4 or more)"},
    {"check": "stars_at_stake", "args": "theme", "returns": "how many fewer stars go with a complaint about the theme, its likely range, the complaints behind it, and whether its group hinges on a threshold"},
    {"check": "price_position", "args": "price (dollars)", "returns": "how many posted prices here are lower, and the gap to the typical price"},
    {"check": "new_arrivals", "args": "months (1 to 18)", "returns": "new drink-shop licenses in the area's ZIP codes in that many months (coffee and juice bars included, so thin evidence about rivals), how many are for tea, and how many our map search listed"},
    {"check": "calendar", "args": "days_ahead (1 to 30)", "returns": "dated events in that many days, with their dates"},
]
CHECKS = [m["check"] for m in MENU]


TOPICS = (("busy_", "hours:late_night"), ("said_", "words"), ("price", "price"), ("new_licenses", "arrivals"), ("events_", "calendar"))


def _fact(fid: str, value, unit: str, label: str, text=None, n=None, how_sure=None, source=None, as_of=None,
          role: str = "evidence") -> dict:
    about = next((topic for start, topic in TOPICS if fid.startswith(start)), "check")
    return {"id": fid, "value": value, "unit": unit, "n": n, "how_sure": how_sure, "source": source, "as_of": as_of,
            "text": str(value) if text is None else str(text), "label": label, "about": about, "role": role, "range": None, "mentions": None}


def _pick(table: list[dict], ids: list[str]) -> list[dict]:
    known = facts_table.by_id(table)
    return [known[i] for i in ids if i in known]


def _days(value) -> list[str] | None:
    if isinstance(value, str):
        value = [value]
    out = []
    for d in value or []:
        d = str(d).strip().lower()
        out += DAY_GROUPS.get(d) or ([d] if d in extras.DAYS else [None])
    if not out or None in out:
        return None
    return [d for d in extras.DAYS if d in out]


def _days_slug(days: list[str]) -> str:
    for name, group in DAY_GROUPS.items():
        if days == [d for d in extras.DAYS if d in group]:
            return name
    return "_".join(d[:3] for d in days)


def busy_share(run: dict, days=None, from_hour=None, to_hour=None) -> list[dict]:
    busy = (facts_table.stage(run, "signals") or {}).get("busy_hours") or {}
    market, picked = busy.get("market") or {}, _days(days)
    if picked is None:
        raise ValueError("days must be weekday names, or one of weekdays, weeknights, weekend, all")
    if not (isinstance(from_hour, int) and isinstance(to_hour, int) and 0 <= from_hour < to_hour <= 26):
        raise ValueError("from_hour and to_hour must be whole hours with 0 <= from_hour < to_hour <= 26")
    if not market:
        raise ValueError("this run has no busy-hours data")
    rows = [x for d in picked for x in market.get(d) or [] if from_hour <= x["hour"] < to_hour]
    week = [x for d in extras.DAYS for x in market.get(d) or []]
    if not rows:
        raise ValueError("no shop with busy-hours data is open in those hours")
    src = f"{busy.get('source') or 'Google popular times'}: {extras.BUSY_LABEL}"
    as_of, tag = busy.get("fetched_at"), f"busy_{_days_slug(picked)}_{from_hour}_{to_hour}"
    span = f"{extras.hour_label(from_hour)} to {extras.hour_label(to_hour)}, {_days_slug(picked).replace('_', ', ')}"
    avg, least, most = round(sum(x["busyness"] for x in rows) / len(rows)), min(x["shops"] for x in rows), max(x["shops"] for x in rows)
    all_week = round(sum(x["busyness"] for x in week) / len(week))
    sure = "Fair" if least >= 3 else "Thin"
    return [
        _fact(tag, avg, "percent of own peak", f"average busyness {span}, against each shop's own peak", f"{avg}%", most, sure, src, as_of),
        _fact(f"{tag}_shops", least, "shops", f"fewest shops open with data in any of those hours ({span})", n=most, how_sure=sure, source=src, as_of=as_of,
              role="context"),
        _fact("busy_week_average", all_week, "percent of own peak", "average busyness across every open hour of the week, against each shop's own peak",
              f"{all_week}%", busy.get("shops_with_data"), "Fair" if (busy.get("shops_with_data") or 0) >= 3 else "Thin", src, as_of),
    ]


def late_check(run: dict) -> list[dict]:
    out = _pick(facts_table.build(run), ["late_weeknight", "late_weekend", "hours_shops", "late_busy_share", "late_busy_shops",
                                         "late_mentions", "late_mentions_share"])
    if not out:
        raise ValueError("this run has no posted hours")
    return out


def _window_reviews(run: dict) -> list[tuple[str, dict]]:
    """(shop, review) for every text review inside its shop's review window. Needs a run that still holds review text."""
    sig = facts_table.stage(run, "signals") or {}
    start = {w["name"]: w.get("window_start") for w in (sig.get("review_basis") or {}).get("shops") or []}
    inside = {p["name"] for p in (facts_table.stage(run, "competitors") or {}).get("universe") or [] if p.get("in_area", True)}
    out = []
    for p in facts_table.stage(run, "profiles") or []:
        name = p["place"]["name"]
        if name not in inside:
            continue
        for r in p.get("reviews") or []:
            if r.get("snippet") and (r.get("iso_date") or "")[:10] > (start.get(name) or ""):
                out.append((name, r))
    return out


def mentions(run: dict, theme=None, terms=None, sentiment="any") -> list[dict]:
    if sentiment not in SENTIMENTS:
        raise ValueError("sentiment must be neg, pos or any")
    table, sig = facts_table.build(run), facts_table.stage(run, "signals") or {}
    if theme:
        if theme not in (sig.get("theme_totals") or {}):
            raise ValueError(f"unknown theme {theme!r}")
        t = facts_table.slug(facts_table.SHORT.get(theme, theme))
        ids = [f"{t}_shops"]
        if sentiment in ("neg", "any"):
            ids += [f"{t}_complaint_share_of_reviews", f"{t}_complaint_shops", f"{t}_complaint_share_of_comments"]
        if sentiment in ("pos", "any"):
            ids += [f"{t}_praise_share_of_reviews", f"{t}_praise_shops", f"{t}_praise_share_of_comments"]
        return _pick(table, ids)
    words = [re.sub(r"\s+", " ", str(w)).strip().lower() for w in terms or [] if str(w).strip()]
    if not 1 <= len(words) <= 6:
        raise ValueError("give a theme, or 1 to 6 terms")
    reviews = _window_reviews(run)
    if not reviews:
        raise ValueError("this run holds no review text to search")
    rx = re.compile(r"(?<![a-z])(?:" + "|".join(re.escape(w) for w in words) + r")", re.I)
    keep = {"neg": lambda s: s is not None and s <= 2, "pos": lambda s: s is not None and s >= 4, "any": lambda s: True}[sentiment]
    hits = [(shop, r) for shop, r in reviews if keep(r.get("rating")) and rx.search(r["snippet"])]
    shops, total = len({s for s, _ in hits}), len(reviews)
    read = len({s for s, _ in reviews})
    sure = analyze.how_sure(len(hits), shops)
    tag = f"said_{facts_table.slug('_'.join(words))[:40]}_{sentiment}"
    what = " or ".join(f'"{w}"' for w in words) + {"neg": " in a low-star review", "pos": " in a high-star review", "any": ""}[sentiment]
    src = "review text inside each shop's review window (a word search, not Claude's tagging; pooled, not weighted)"
    as_of = run.get("as_of") or run.get("snapshot_date")
    return [
        _fact(tag, len(hits), "reviews", f"reviews that say {what}", n=total, how_sure=sure, source=src, as_of=as_of),
        _fact(f"{tag}_of", total, "reviews", "reviews searched", n=total, how_sure="Strong", source=src, as_of=as_of, role="context"),
        _fact(f"{tag}_shops", shops, "shops", f"read shops with a review that says {what}", n=read, how_sure=sure, source=src, as_of=as_of),
    ]


def stars_at_stake(run: dict, theme=None) -> list[dict]:
    sig = facts_table.stage(run, "signals") or {}
    row = next((t for t in (sig.get("stars_at_stake") or {}).get("themes") or [] if t["theme"] == theme), None)
    if row is None:
        raise ValueError(f"no stars-at-stake estimate for {theme!r} (unknown theme, or fewer than the minimum complaints)")
    t = facts_table.slug(facts_table.SHORT.get(theme, theme))
    return _pick(facts_table.build(run), [f"{t}_stars_lost", f"{t}_stars_lost_low", f"{t}_stars_lost_high", f"{t}_complaints",
                                          f"{t}_complaint_shops", f"{t}_shops", f"{t}_praise_lift"])


def stake_note(run: dict, theme: str) -> str | None:
    """Whether a theme's group is firm, in words: copy leans on the stars, not on a label that hinges on a threshold."""
    sig = facts_table.stage(run, "signals") or {}
    row = next((t for t in (sig.get("stars_at_stake") or {}).get("themes") or [] if t["theme"] == theme), None)
    if row is None:
        return None
    moves = sorted(set(((row.get("sensitivity") or {}).get("changes") or {}).values()))
    return (f"group: {row.get('group')}; " + (f"hinges on a threshold (a small change makes it {' or '.join(moves)})" if moves
                                              else "firm (no nearby threshold changes it)"))


def price_position(run: dict, price=None) -> list[dict]:
    if not isinstance(price, (int, float)) or isinstance(price, bool) or price <= 0:
        raise ValueError("price must be a positive number of dollars")
    ladder = (facts_table.stage(run, "signals") or {}).get("price_ladder") or {}
    entries = [e for e in ladder.get("entries") or [] if e.get("price") is not None and e.get("compared", True)]
    if not entries or ladder.get("median") is None:
        raise ValueError("this run found no posted prices for the same drink at a regular size")
    below = sum(1 for e in entries if e["price"] < price)
    own = sum(1 for e in entries if not e.get("likely_marked_up"))
    gap = round(price - ladder["median"], 2)
    sure = "Fair" if len(entries) >= 3 else "Thin"
    tag, as_of = f"price_{round(price * 100)}", run.get("as_of") or run.get("snapshot_date")
    side = "under" if gap < 0 else "over"
    return [
        _fact(f"{tag}_below", below, "prices", f"like-for-like posted prices here that are lower than {facts_table.dollars(price)}", n=len(entries), how_sure=sure, source=facts_table.SRC_MENUS, as_of=as_of),
        _fact("prices_found", len(entries), "prices", "shops with a like-for-like posted price: the same drink at a regular size", n=len(entries), how_sure="Strong", source=facts_table.SRC_MENUS, as_of=as_of,
              role="context"),
        _fact("prices_own_menu", own, "prices", "of those, prices from a shop's own menu rather than a delivery app", n=len(entries), how_sure="Strong", source=facts_table.SRC_MENUS, as_of=as_of,
              role="context"),
        _fact(f"{tag}_gap", abs(gap), "dollars", f"how far {facts_table.dollars(price)} is {side} the typical price here", facts_table.dollars(abs(gap)), len(entries), sure, facts_table.SRC_MENUS, as_of),
        *_pick(facts_table.build(run), ["typical_price"]),
    ]


def new_arrivals(run: dict, months=None) -> list[dict]:
    if not isinstance(months, int) or isinstance(months, bool) or not 1 <= months <= 18:
        raise ValueError("months must be a whole number from 1 to 18")
    arrivals = (facts_table.stage(run, "signals") or {}).get("new_arrivals") or {}
    if not arrivals:
        raise ValueError("this run did not collect business licenses")
    today = facts_table.as_date(run.get("as_of") or run.get("snapshot_date")) or date.today()
    since = (today - timedelta(days=round(365 * months / 12))).isoformat()
    rows = [r for r in arrivals.get("arrivals") or [] if (r.get("license_start_date") or "") >= since]
    return [_fact(x["id"], x["value"], x["unit"], x["label"], n=x["n"], how_sure=x["how_sure"], source=x["source"],
                  as_of=arrivals.get("fetched_at"))
            for x in facts_table.license_facts(rows, f"new_licenses_{months}m", f"in the last {months} months", arrivals.get("source"))]


def calendar(run: dict, days_ahead=None) -> list[dict]:
    if not isinstance(days_ahead, int) or isinstance(days_ahead, bool) or not 1 <= days_ahead <= 30:
        raise ValueError("days_ahead must be a whole number from 1 to 30")
    events = [e for e in (facts_table.stage(run, "signals") or {}).get("calendar_next_30d") or []
              if e.get("id") and e.get("start") and (e.get("days_until") or 0) <= days_ahead and not e.get("recurring_months")]
    ids = [f"{e['id']}_{k}" for e in events for k in ("start", "dates", "days", "amount")]
    as_of = run.get("as_of") or run.get("snapshot_date")
    return [_fact(f"events_next_{days_ahead}d", len(events), "events", f"dated events in the next {days_ahead} days", n=len(events),
                  how_sure="Strong", source=facts_table.SRC_CALENDAR, as_of=as_of), *_pick(facts_table.build(run), ids)]


_RUNNERS = {"busy_share": (busy_share, ("days", "from_hour", "to_hour")), "late_check": (late_check, ()),
            "mentions": (mentions, ("theme", "terms", "sentiment")), "stars_at_stake": (stars_at_stake, ("theme",)),
            "price_position": (price_position, ("price",)), "new_arrivals": (new_arrivals, ("months",)),
            "calendar": (calendar, ("days_ahead",))}


def run_check(run: dict, spec: dict) -> dict:
    """Run one check from the menu. spec: {"check": name, ...args}; args a check does not take are ignored."""
    name = (spec or {}).get("check")
    if name not in _RUNNERS:
        return {"check": name, "args": {}, "facts": [], "note": None, "error": f"unknown check {name!r}; the menu has {', '.join(CHECKS)}"}
    fn, keys = _RUNNERS[name]
    args = {k: spec[k] for k in keys if spec.get(k) not in (None, [], "")}
    if name == "mentions" and args.get("theme"):
        args.pop("terms", None)
    try:
        found = fn(run, **args)
    except (ValueError, TypeError) as e:
        return {"check": name, "args": args, "facts": [], "note": None, "error": str(e)}
    note = stake_note(run, args["theme"]) if name == "stars_at_stake" else None
    return {"check": name, "args": args, "facts": found, "note": note, "error": None}
