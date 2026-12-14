"""The facts table: every number the report can state, by name. Plain Python, standard library only.

build(run) reads a run's saved stages (signals first; the strategy's price and the money check when they are
there) and returns a list of facts:

    {"id", "value", "unit", "n", "how_sure", "source", "as_of", "text", "label", "about", "role", "range", "mentions"}

  id        the name copy uses for the number: a {slot} in the plain block is a fact id.
  value     the number itself (or an ISO date, or a clock time).
  text      what fills the slot: "$6.25", "18 of every 100", "Dec 19 to Jan 3".
  n         how much is behind it (reviews, comments, shops or prices), when that means something.
  how_sure  Strong, Fair or Thin, by the same rule as the claims in the signals. A count of every shop, a
            published date and a posted price are Strong: nothing is sampled.
  source    where it comes from, in a few words.
  as_of     the date the data was collected.
  about     the topic the fact belongs to ("hours:late_night", "theme:taste", "price", "money" ...). A reason
            makes one claim: its number and its proof have the same topic.
  role      evidence or context. Context is a total or a denominator ("of {hours_shops} shops", reviews read):
            it frames a number and proves nothing by itself, so doubt about a hunch does not spread through it.
  range     for an effect (stars that go with a complaint, or with praise): its likely range, {"low", "high"}.
            An effect is clear of zero when the low end is above zero. None for every other fact.

Two more things are read off a fact, not stored on it. side(fact): supply (what shops here offer, lack or
charge: listings, posted hours, menus, licenses) or demand (what customers say or do: review mentions, wishes,
busy hours). A local gap is a supply fact about hours or menus (is_gap); it carries a plan only with a demand
fact beside it (demand_for). caveat(fact): what the fact can still get wrong; a menu-absence fact says
"menus checked online; ask in store", because menu pages often leave out milk swaps.

Copy never types a number: it names a fact, and Python fills it in. The verdict and the reasons may rest
only on Strong or Fair facts (weak_ids lists the Thin ones). Works on a raw run and on a public sample alike.
"""
from __future__ import annotations

import math
import re
from datetime import date, timedelta

import extras
import money as ledger
import settings

LATE_HOUR = "10 PM"
LEVELS = ("Strong", "Fair", "Thin")
SHORT = {"taste": "taste", "sweetness control": "sweetness", "toppings/texture": "toppings", "price/value": "price",
         "wait time": "waiting", "hours": "opening hours", "seating/space": "seating",
         "cups/straws/packaging": "cups and packaging", "music/vibe": "atmosphere", "staff/service": "service",
         "cleanliness": "cleanliness", "ordering/app": "ordering"}
SRC_MAPS = "Google Maps listings"
SRC_HOURS = "posted hours on Google Maps"
SRC_REVIEWS = "Google and Yelp reviews, each shop's review window, shops weighted equally"
SRC_ALL_REVIEWS = "every Google and Yelp review we read"
SRC_MENUS = "menu pages"
SRC_WISHES = "wishes grouped from the reviews we read"
MENU_CAVEAT_SENTENCE = extras.MENU_CAVEAT                    # "Menus checked online; ask in store."
MENU_CAVEAT = MENU_CAVEAT_SENTENCE[0].lower() + MENU_CAVEAT_SENTENCE[1:].rstrip(".")     # as it reads inside a source line
ASKS_FOR_A_LOCATION = re.compile(r"\b(locations?|branch(?:es)?|franchises?|another (?:shop|store|one)|closer to)\b", re.I)
SRC_MONEY = "money check, default inputs"
SRC_CALENDAR = "public calendar"
ROLES = ("evidence", "context")
LICENSE_CAVEAT = "by ZIP code, coffee and juice bars included; a chain's new location may not get a new license"
# A license count is a stand-in for new rivals, not a count of them (see LICENSE_CAVEAT): thin evidence.
# A license matched to a shop our map search listed is a rival that did open.
LICENSE_LEVEL, MATCHED_LICENSE_LEVEL = "Thin", "Fair"


# ---------- small formatters (the same rules the report uses) ----------

def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")


def half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def per_100(share: float | None) -> int:
    return half_up((share or 0.0) * 100)


def dollars(x: float) -> str:
    return f"${x:.2f}"


def one_place(x: float) -> str:
    """A number to one decimal place; a tiny negative reads as 0.0, never -0.0."""
    return f"{x + 0.0:.1f}".replace("-0.0", "0.0")


def as_date(iso) -> date | None:
    try:
        return date.fromisoformat(str(iso or "")[:10])
    except ValueError:
        return None


def md(d: date) -> str:
    return f"{d:%b} {d.day}"


def date_span(start: date, end: date | None) -> str:
    if not end or end == start:
        return md(start)
    return f"{md(start)} to {end.day}" if (start.year, start.month) == (end.year, end.month) else f"{md(start)} to {md(end)}"


# ---------- reading a run ----------

def stage(run: dict, name: str):
    return ((run.get("stages") or {}).get(name) or {}).get("data")


def weeknights_late(sig: dict) -> tuple[int, int, list[str]]:
    """Shops open past 10 PM on a typical weeknight: (shops, shops with posted hours, their names)."""
    per = (sig.get("hours_gap") or {}).get("per_day") or {}
    days = [per[d] for d in ("monday", "tuesday", "wednesday", "thursday") if d in per]
    if not days:
        return 0, 0, []
    typical = sorted(days, key=lambda d: d.get("past_10pm") or 0)[len(days) // 2]
    return typical.get("past_10pm") or 0, typical.get("shops_reporting") or 0, typical.get("past_10pm_names") or []


def weekend_late(sig: dict) -> int:
    per = (sig.get("hours_gap") or {}).get("per_day") or {}
    return max(((per.get(d) or {}).get("past_10pm") or 0 for d in ("friday", "saturday")), default=0)


def who(sig: dict, reviews_read: int) -> list[dict]:
    """Customer groups, biggest first."""
    if sig.get("segments"):
        return sorted(sig["segments"], key=lambda x: (-x["share"], -x["mentions"]))
    totals = sig.get("segment_totals") or {}
    n = reviews_read or 1
    return [{"segment": g, "mentions": m, "share": round(m / n, 4), "n": reviews_read}
            for g, m in sorted(totals.items(), key=lambda kv: -kv[1])]


def compared_prices(ladder: dict) -> list[dict]:
    """Posted prices that are compared like for like: the same drink at a regular size."""
    return [e for e in ladder.get("entries") or [] if e.get("price") is not None and e.get("url") and e.get("compared", True)]


def to_step(price: float | None, step: float = settings.PRICE_STEP) -> float | None:
    """A price rounded to the nearest step (25 cents), halves up: 6.56 becomes 6.50, 6.63 becomes 6.75."""
    if price is None:
        return None
    return round(math.floor(price / step + 0.5) * step, 2)


def our_price(run: dict, planned: float | None = None) -> tuple[float | None, float | None, int]:
    """(recommended price, typical price, prices behind it). The first two are None until both are known.
    planned is the price the price rule fixes (the typical level, rounded to the nearest 25 cents, unless a
    hunch about price holds): it is what the strategy is shown, before and after the strategy is written."""
    rec = (stage(run, "strategy") or {}).get("recommended_price") or {}
    ladder = (stage(run, "signals") or {}).get("price_ladder") or {}
    entries = compared_prices(ladder)
    price = planned if planned is not None else rec.get("price")
    if price is None or ladder.get("median") is None or not entries:
        return None, ladder.get("median") if entries else None, len(entries)
    return price, ladder["median"], len(entries)


def money_rows(run: dict, planned: float | None = None) -> list[dict]:
    """The money check's inputs for this run: the recommended price, the typical shop's posted hours, the defaults."""
    universe = [p for p in (stage(run, "competitors") or {}).get("universe") or [] if p.get("in_area", True)]
    return ledger.default_inputs(our_price(run, planned)[0], extras.typical_week(universe))


# ---------- the table ----------

def build(run: dict, extra: list[dict] | None = None, planned_price: float | None = None) -> list[dict]:
    """Every fact this run can state, in a stable order. extra (facts from the hunch checks) is appended;
    an id that is already there is not repeated. planned_price: see our_price."""
    comp, sig = stage(run, "competitors") or {}, stage(run, "signals") or {}
    as_of = run.get("as_of") or run.get("snapshot_date")
    today = as_date(as_of) or date.today()
    listed = comp.get("universe") or []
    universe = [p for p in listed if p.get("in_area", True)]
    inside = {p["name"] for p in universe}
    profs = [p for p in stage(run, "profiles") or [] if p["place"]["name"] in inside]
    claims = {c["id"]: c for c in sig.get("claims") or []}
    reviews_read = sum((p.get("analysis") or {}).get("reviews_analyzed") or 0 for p in profs)
    basis = sig.get("review_basis") or {}
    out: list[dict] = []
    seen: set[str] = set()

    def level(claim_id: str | None, default: str | None = None) -> str | None:
        return (claims.get(claim_id) or {}).get("level") or default

    topic = ["crowd"]          # the topic of the facts being added: set before each block below

    def put(fid: str, value, unit: str, label: str, text=None, n=None, how_sure=None, source=None, about=None,
            role: str = "evidence", rng: dict | None = None, mentions: int | None = None) -> None:
        if value is None or fid in seen:
            return
        seen.add(fid)
        out.append({"id": fid, "value": value, "unit": unit, "n": n, "how_sure": how_sure, "source": source,
                    "as_of": as_of, "text": str(value) if text is None else str(text), "label": label,
                    "about": about or topic[0], "role": role, "range": effect_range(rng),
                    "mentions": mentions})         # the count of reviews behind a fact that counts reviews: what the demand bar is measured on

    def frame(fid: str, value, unit: str, label: str, **kw) -> None:
        """A total or a denominator: context, not evidence."""
        put(fid, value, unit, label, role="context", **kw)

    def share(fid: str, value, label: str, n=None, how_sure=None, source=SRC_REVIEWS, about=None, mentions: int | None = None) -> None:
        if value is not None:
            put(fid, value, "share", label, f"{per_100(value)} of every 100", n, how_sure, source, about, mentions=mentions)

    # the area and what we read: counts of everything, nothing sampled
    crowd = level("crowd", "Strong")
    frame("shops_in_area", len(universe), "shops", "shops of this kind inside the area", n=len(universe), how_sure=crowd, source=SRC_MAPS)
    frame("shops_listed", len(listed), "shops", "shops the map search listed, nearby ones included", n=len(listed), how_sure="Strong", source=SRC_MAPS)
    frame("shops_nearby", len(listed) - len(universe), "shops", "listed shops outside the area's edge", n=len(listed), how_sure="Strong", source=SRC_MAPS)
    topic[0] = "reading"
    frame("shops_read", len(profs), "shops", "shops whose reviews we read", n=len(profs), how_sure="Strong", source=SRC_ALL_REVIEWS)
    frame("reviews_read", reviews_read, "reviews", "reviews we read in all", n=reviews_read, how_sure="Strong", source=SRC_ALL_REVIEWS)
    frame("reviews_counted", basis.get("text_reviews") or reviews_read, "reviews",
          "reviews inside the shops' review windows, which market numbers count", n=basis.get("text_reviews") or reviews_read,
          how_sure="Strong", source=SRC_REVIEWS)
    frame("visit_reviews", basis.get("visit_reviews"), "reviews",
          "reviews of 20 words or more inside the windows: what a rate per 100 reviews counts", n=basis.get("visit_reviews"),
          how_sure="Strong", source=SRC_REVIEWS)

    # hours
    topic[0] = "hours:late_night"
    late, reporting, _ = weeknights_late(sig)
    hours = level("hours:late_night", "Strong")
    frame("late_hour", LATE_HOUR, "time", "the hour after which a shop counts as open late", how_sure="Strong", source=SRC_HOURS)
    put("late_weeknight", late, "shops", f"shops open past {LATE_HOUR} on a typical weeknight", n=reporting, how_sure=hours, source=SRC_HOURS)
    put("late_weekend", weekend_late(sig), "shops", f"shops open past {LATE_HOUR} on a Friday or Saturday", n=reporting, how_sure=hours, source=SRC_HOURS)
    frame("hours_shops", reporting, "shops", "shops with posted hours", n=reporting, how_sure=hours, source=SRC_HOURS)

    # ratings
    topic[0] = "crowd"
    leaders = [p for p in universe if p.get("quadrant") == "Leaders"]
    put("popular_shops", len(leaders), "shops", "shops that are both popular and well rated", n=len(universe), how_sure=crowd, source=SRC_MAPS)
    put("typical_stars", sig.get("median_rating"), "stars", "the typical shop's star rating here", n=len(universe), how_sure=crowd, source=SRC_MAPS)
    typical = sig.get("median_review_count")
    put("typical_reviews", None if typical is None else half_up(typical), "reviews", "the typical shop's number of Google reviews",
        n=len(universe), how_sure=crowd, source=SRC_MAPS)
    reply = claims.get("reply:owner_replies") or {}
    share("reply_share", sig.get("median_owner_reply_rate"), "reviews the typical shop's owner replies to", reply.get("n"), reply.get("level"),
          about="reply:owner_replies")

    # price and the money check
    topic[0] = "price"
    ours, typical_price, prices = our_price(run, planned_price)
    price_level = level("price", "Fair" if prices >= 3 else "Thin")
    put("our_price", ours, "dollars", "the price we suggest for the benchmark drink, rounded to the nearest 25 cents",
        dollars(ours) if ours is not None else None, prices, price_level, SRC_MENUS)
    put("typical_price", typical_price, "dollars", "the typical price of the benchmark drink here, same drink at a regular size",
        dollars(typical_price) if typical_price is not None else None, prices, price_level, SRC_MENUS)
    topic[0] = "money"
    cash = ledger.money_check(money_rows(run, planned_price))
    put("drink_margin", cash["margin_per_drink"], "dollars", "what one drink leaves after ingredients, cup and card fees",
        dollars(cash["margin_per_drink"]) if cash["margin_per_drink"] is not None else None, how_sure="Fair", source=SRC_MONEY)
    put("late_hour_drinks", cash["late_hour_break_even_drinks"], "drinks", "drinks that pay the staff for one more late hour",
        how_sure="Fair", source=SRC_MONEY)
    put("staff_only_drinks", cash["staff_only_drinks_per_day"], "drinks", "drinks a day that pay for the staff alone, before rent",
        how_sure="Fair", source=SRC_MONEY)

    # menus
    topic[0] = "menu"
    diet = (claims.get("menu:diet") or {}).get("raw")
    if diet:
        frame("menus_checked", diet["menus"], "menus", "menus we checked", n=diet["menus"], how_sure=level("menu:diet"), source=SRC_MENUS)
        put("menus_with_dairy_free", diet["menus"] - diet["menus_without"], "menus", "menus that offer a dairy-free milk",
            n=diet["menus"], how_sure=level("menu:diet"), source=f"{SRC_MENUS} ({MENU_CAVEAT})")

    # topics: what reviews complain about and praise, and what a complaint goes with
    stake = {t["theme"]: t for t in (sig.get("stars_at_stake") or {}).get("themes") or []}
    for theme, tt in (sig.get("theme_totals") or {}).items():
        t, short = slug(SHORT.get(theme, theme)), SHORT.get(theme, theme)
        bad, good, n = level(f"theme:{theme}"), level(f"love:{theme}"), tt.get("mentions")
        topic[0], love = f"theme:{theme}", f"love:{theme}"
        frame(f"{t}_shops", tt.get("shops_with_data"), "shops", f"read shops with enough comments on {short} to judge", n=n, how_sure=bad, source=SRC_REVIEWS)
        put(f"{t}_complaint_shops", tt.get("shops_complaining"), "shops", f"read shops where {short} is a frequent complaint", n=n, how_sure=bad, source=SRC_REVIEWS)
        put(f"{t}_praise_shops", tt.get("shops_praising"), "shops", f"read shops where {short} is praised often", n=n, how_sure=good, source=SRC_REVIEWS,
            about=love)
        share(f"{t}_complaint_share_of_reviews", tt.get("complaint_rate"), f"reviews that complain about {short}", n, bad)
        share(f"{t}_praise_share_of_reviews", tt.get("praise_rate"), f"reviews that praise {short}", n, good, about=love)
        share(f"{t}_complaint_share_of_comments", tt.get("negative_share"), f"comments on {short} that are complaints", n, bad)
        share(f"{t}_praise_share_of_comments", tt.get("positive_share"), f"comments on {short} that are praise", n, good, about=love)
        cost = stake.get(theme) or {}
        if cost.get("stars_lost") is not None:
            sure, rng = cost.get("level") or level(f"stake:{theme}"), cost.get("stars_lost_range_90") or {}
            put(f"{t}_stars_lost", cost["stars_lost"], "stars", f"fewer stars that go with a complaint about {short}",
                one_place(cost["stars_lost"]), cost.get("complaints"), sure, SRC_ALL_REVIEWS, rng=rng)
            if rng:
                put(f"{t}_stars_lost_low", rng["low"], "stars", f"low end of the likely range for {short}", one_place(rng["low"]),
                    cost.get("complaints"), sure, SRC_ALL_REVIEWS, rng=rng)
                put(f"{t}_stars_lost_high", rng["high"], "stars", f"high end of the likely range for {short}", one_place(rng["high"]),
                    cost.get("complaints"), sure, SRC_ALL_REVIEWS, rng=rng)
            frame(f"{t}_complaints", cost.get("complaints"), "reviews", f"reviews we read that complain about {short}", n=cost.get("complaints"),
                  how_sure=sure, source=SRC_ALL_REVIEWS)
        if cost.get("praise_lift") is not None:
            put(f"{t}_praise_lift", cost["praise_lift"], "stars", f"more stars that go with praise for {short}", one_place(cost["praise_lift"]),
                cost.get("praise_mentions"), cost.get("praise_level"), SRC_ALL_REVIEWS, about=love, rng=cost.get("praise_lift_range_90"))

    # who comes
    topic[0] = "who"
    for x in who(sig, reviews_read):
        claim = claims.get(f"who:{x['segment']}") or {}
        share(f"who_{slug(x['segment'])}_share", x["share"], f"reviews that name {x['segment']}", x.get("n") or claim.get("n"),
              x.get("level") or claim.get("level"), mentions=x.get("mentions"))

    # what reviews ask for: a wish for a shop somewhere else says nothing about what to offer here
    topic[0] = "wishes"
    for w in (stage(run, "analysis") or {}).get("wishes") or []:
        text, count = (w.get("wish") or "").strip(), w.get("count")
        if text and count and not ASKS_FOR_A_LOCATION.search(text):
            put(f"wish_{slug(text)[:40]}", count, "reviews", f"reviews that ask for: {text[0].lower() + text[1:]}", n=reviews_read,
                how_sure="Fair" if count >= 30 else "Thin", source=SRC_WISHES, mentions=count)

    # late demand, busy hours, new arrivals
    topic[0] = "hours:late_night"
    gap = next((g for g in sig.get("supply_gaps") or [] if g.get("id") == "hours:late_night"), {})
    mentions_level = "Fair" if (gap.get("mentions") or 0) >= 30 else "Thin"
    put("late_mentions", gap.get("mentions"), "reviews", "reviews that mention opening hours or studying", n=basis.get("text_reviews"),
        how_sure=mentions_level, source=SRC_REVIEWS, mentions=gap.get("mentions"))
    if gap.get("mentions_per_100_reviews") is not None:
        share("late_mentions_share", gap["mentions_per_100_reviews"] / 100, "reviews that mention opening hours or studying",
              basis.get("text_reviews"), mentions_level, mentions=gap.get("mentions"))
    busy = sig.get("busy_hours") or {}
    check = busy.get("late_check") or {}
    busy_src = f"{busy.get('source') or 'Google popular times'}: {extras.BUSY_LABEL}"
    busy_level = "Fair" if (busy.get("shops_with_data") or 0) >= 3 else "Thin"
    frame("busy_shops", busy.get("shops_with_data"), "shops", "shops with busy-hours data", n=busy.get("shops_in_area"), how_sure="Strong", source=busy_src)
    late_shops = len(check.get("shops") or [])
    if check.get("average") is not None and late_shops:
        put("late_busy_share", check["average"], "percent of own peak", "how busy late shops are from 9 PM to close, against their own peak",
            f"{check['average']}%", late_shops, "Fair" if late_shops >= 3 else "Thin", busy_src)
        frame("late_busy_shops", late_shops, "shops", "late shops with busy-hours data", n=late_shops, how_sure=busy_level, source=busy_src)
    arrivals = sig.get("new_arrivals") or {}
    topic[0] = "arrivals"
    if arrivals:
        for x in license_facts(arrivals.get("arrivals") or [], "new_licenses", "in the last 18 months", arrivals.get("source")):
            put(x["id"], x["value"], x["unit"], x["label"], n=x["n"], how_sure=x["how_sure"], source=x["source"])

    # the calendar and the report's week
    for ev in sig.get("calendar_next_30d") or []:
        start, end = as_date(ev.get("start")), as_date(ev.get("end"))
        if not ev.get("id") or not start:
            continue
        name, src = ev.get("name") or ev["id"], ev.get("source_url") or SRC_CALENDAR
        topic[0] = f"calendar:{ev['id']}"
        put(f"{ev['id']}_start", start.isoformat(), "date", f"{name}: first day", md(start), how_sure="Strong", source=src)
        put(f"{ev['id']}_dates", f"{start.isoformat()}/{(end or start).isoformat()}", "dates", f"{name}: dates", date_span(start, end),
            how_sure="Strong", source=src)
        put(f"{ev['id']}_days", ((end or start) - start).days + 1, "days", f"{name}: how many days it lasts", how_sure="Strong", source=src)
        amount = re.search(r"\$\d[\d,]*(?:\.\d+)?", ev.get("name") or "")
        if amount:
            put(f"{ev['id']}_amount", float(amount.group()[1:].replace(",", "")), "dollars", f"{name}: the amount", amount.group(),
                how_sure="Strong", source=src)
    topic[0] = "week"
    for i in range(7):
        day = today + timedelta(days=i)
        frame(f"day_{i + 1}", day.isoformat(), "date", f"day {i + 1} of the report's week", text=md(day), how_sure="Strong", source="the snapshot date")

    for x in extra or []:
        if x.get("id") and x["id"] not in seen:
            seen.add(x["id"])
            out.append(x)
    return out


def effect_range(rng: dict | None) -> dict | None:
    """An effect's likely range as {"low", "high"}, or None."""
    if not rng or rng.get("low") is None or rng.get("high") is None:
        return None
    return {"low": rng["low"], "high": rng["high"]}


def clear_of_zero(fact: dict) -> bool | None:
    """For an effect: True when its whole likely range is above zero. None for a fact that is not an effect."""
    rng = fact.get("range")
    return None if not rng else rng["low"] > 0


def under_must_match(fact: dict) -> bool | None:
    """For an effect: True when the upper end of its range is under STAKE_MIN_STARS, the Must match line. Only
    then can "this has no real effect" hold: a range that reaches half a star has not ruled an effect out."""
    rng = fact.get("range")
    return None if not rng else rng["high"] < settings.STAKE_MIN_STARS


def is_evidence(fact: dict) -> bool:
    """Context (a total or a denominator) frames a number; everything else is evidence."""
    return fact.get("role", "evidence") != "context"


def license_facts(rows: list[dict], tag: str, span: str, source: str | None) -> list[dict]:
    """Facts about a list of new drink-shop licenses: all of them, the tea ones, and those matched to a listed shop.
    The counts are a stand-in for new rivals, so they are thin evidence; a matched license is a shop that opened."""
    src = f"{source or 'Seattle business licenses'} ({LICENSE_CAVEAT})"
    count = extras.license_counts(rows)

    def one(fid, value, label, sure):
        return {"id": fid, "value": value, "unit": "licenses", "label": label, "n": len(rows), "how_sure": sure, "source": src}
    return [one(tag, count["total"], f"new drink-shop licenses nearby {span}, coffee and juice bars included", LICENSE_LEVEL),
            one(f"{tag}_tea", count["tea"], f"of those, licenses for tea or boba (by trade name, or matched to a listed shop) {span}", LICENSE_LEVEL),
            one(f"{tag}_on_map", count["on_map"], f"of those, shops our map search listed {span}", MATCHED_LICENSE_LEVEL)]


GENERAL_TOPICS = ("reply:owner_replies", "money", "reading", "week", "check")


def is_local(fact: dict) -> bool:
    """Does this fact describe this area in particular: what its shops offer, lack or charge, who comes, how busy
    it gets, what is on its calendar? An effect (how many stars go with a complaint) is how reviews work, and a
    habit such as replying to reviews would apply anywhere: neither is local. Context is never local evidence."""
    if not is_evidence(fact) or fact.get("range"):
        return False
    return (fact.get("about") or "") not in GENERAL_TOPICS


SUPPLY_SOURCES = (SRC_MAPS, SRC_HOURS, SRC_MENUS)
GAP_TOPICS = ("hours:late_night", "menu")          # where a supply gap can be: what shops here do not offer
DEMAND_ANYWHERE = ("who", "words", "wishes")       # demand kept under its own topic: who comes, what reviews say, what they ask for
# such a fact backs a gap only when it is about the same thing: its label holds one of the gap's words
GAP_DEMAND_WORDS = {"hours:late_night": ("late", "night", "midnight", "evening", "hours", "study", "studie"),
                    "menu": ("dairy", "vegan", "oat", "almond", "soy", "lactose", "plant")}


def side(fact: dict) -> str | None:
    """Which side of the market a fact is about. supply: what shops here offer, lack or charge (map listings,
    posted hours, menu pages, licenses). demand: what customers say or do (review mentions, wishes, busy hours).
    None for context, an effect, a habit, money and dates: they are neither."""
    about = fact.get("about") or ""
    if not is_evidence(fact) or fact.get("range") or about in GENERAL_TOPICS or about.startswith("calendar"):
        return None
    source = (fact.get("source") or "").lower()
    if "review" in source or "popular times" in source:
        return "demand"
    if source.startswith(tuple(s.lower() for s in SUPPLY_SOURCES)) or "license" in source:
        return "supply"
    return None


def is_gap(fact: dict) -> bool:
    """A local gap: a supply fact about what shops here do not offer (late hours, a menu option)."""
    return side(fact) == "supply" and (fact.get("about") or "") in GAP_TOPICS


def demand_for(gap: dict, fact: dict) -> bool:
    """Is this fact a sign that customers want what the gap leaves open? A demand fact on the gap's own topic
    (late mentions and busy hours for late hours), or one about who comes, what reviews say or what they ask for
    whose label is about the same thing (dairy-free customers for a dairy-free gap, not regulars)."""
    if side(fact) != "demand":
        return False
    about, label = fact.get("about") or "", (fact.get("label") or "").lower()
    return about == gap.get("about") or (about in DEMAND_ANYWHERE and any(w in label for w in GAP_DEMAND_WORDS.get(gap.get("about"), ())))


def mentions(fact: dict) -> int | None:
    """How many reviews stand behind a fact that counts reviews: the count it carries, the value of a fact in
    reviews, or a share of reviews times the reviews counted. None for a fact that is not a count of reviews
    (busy hours, a count of shops)."""
    if fact.get("mentions") is not None:
        return fact["mentions"]
    if fact.get("unit") == "reviews":
        return fact.get("value")
    if fact.get("unit") == "share" and (fact.get("label") or "").startswith("reviews that") and fact.get("n"):
        return half_up(fact["value"] * fact["n"])
    return None


def meets_bar(fact: dict) -> bool:
    """The bar for a fact the verdict commits on: Strong or Fair, and, when it counts reviews, at least
    DEMAND_MIN_MENTIONS of them. Three reviews in a hundred is a sign, not a market."""
    count = mentions(fact)
    return fact.get("how_sure") in ("Strong", "Fair") and (count is None or count >= settings.DEMAND_MIN_MENTIONS)


def caveat(fact: dict) -> str | None:
    """What a fact can still get wrong, when it has a standing caveat. A menu-absence fact: menu pages often
    leave out milk swaps, so "not on the menus we checked" is not "not offered"."""
    return MENU_CAVEAT if MENU_CAVEAT in (fact.get("source") or "") else None


def by_id(table: list[dict]) -> dict[str, dict]:
    return {x["id"]: x for x in table}


# A count read alone says little: 3 shops, of how many? The total each count belongs to, by fact id.
TOTAL_OF = {"late_weeknight": "hours_shops", "late_weekend": "hours_shops", "popular_shops": "shops_in_area",
            "menus_with_dairy_free": "menus_checked", "late_mentions": "reviews_counted"}


def total_of(fact: dict, known: dict[str, dict]) -> int | None:
    """The total a count is out of, or None when the fact is not a count of part of something."""
    fid = fact.get("id") or ""
    if not isinstance(fact.get("value"), int) or isinstance(fact.get("value"), bool):
        return None
    if fid.startswith("said_") and not fid.endswith("_of"):          # a word search carries its own total: reviews searched, shops read
        n = fact.get("n")
        return n if isinstance(n, int) and n >= fact["value"] else None
    total = TOTAL_OF.get(fid)
    if total is None and fid.startswith("wish_"):
        total = "reviews_read"
    if total is None:
        for ending, to in (("_complaint_shops", "_shops"), ("_praise_shops", "_shops")):
            if fid.endswith(ending):
                total = fid[:-len(ending)] + to
    if total is None and fid.endswith("_complaints") and f"{fid[:-len('_complaints')]}_stars_lost" in known:
        total = "reviews_read"                                       # complaints about a topic, of every review we read
    if total is None and fid.endswith("_shops") and f"{fid[:-len('_shops')]}_complaint_shops" in known:
        total = "shops_read"                                         # read shops with enough comments on a topic, of the read shops
    whole = (known.get(total or "") or {}).get("value")
    return whole if isinstance(whole, int) and not isinstance(whole, bool) and whole >= fact["value"] else None


def shown(fact: dict, known: dict[str, dict]) -> str:
    """A fact as it reads alone, outside a sentence: a count with its total ("3 of 20"), anything else as its text.
    The slot text stays bare, because a sentence names the total itself ("only {late_weeknight} of {hours_shops} shops")."""
    total = total_of(fact, known)
    return fact["text"] if total is None else f"{fact['text']} of {total:,}"


def slots(table: list[dict]) -> dict[str, str]:
    """{fact id: the text that fills its slot}."""
    return {x["id"]: x["text"] for x in table}


def weak_ids(table: list[dict]) -> set[str]:
    """Facts too thin to carry the verdict or a reason."""
    return {x["id"] for x in table if x.get("how_sure") == "Thin"}


def brief(table: list[dict]) -> list[dict]:
    """The table as Claude is shown it: what each fact is, its value as it will be printed, its topic, how sure we
    are, whether it is evidence or context, and, for an effect, its likely range."""
    out = []
    for x in table:
        row = {"id": x["id"], "is": x["label"], "reads": x["text"], "n": x["n"], "how_sure": x["how_sure"],
               "about": x.get("about"), "role": x.get("role", "evidence"), "local": is_local(x)}
        if x.get("range"):
            row["range"] = {**x["range"], "clear_of_zero": clear_of_zero(x), "upper_end_under_must_match": under_must_match(x)}
        if side(x):
            row["side"] = side(x)
        if caveat(x):
            row["caveat"] = caveat(x)
        out.append(row)
    return out


MONEY_FACTS = ("drink_margin", "late_hour_drinks", "staff_only_drinks")      # what a keep-or-stop rule can be measured against
