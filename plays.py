"""Local calendar, the play catalog, and signals(): the numbers strategy and moves reason over.

Plain data plus plain Python. evaluate() checks each play's "fires when" condition against the signals;
True = met, False = not met, None = needs judgment (no data to decide).
"""
from __future__ import annotations

from datetime import date, timedelta

UW_CAL = "https://www.washington.edu/students/reg/2627cal.html"

LOCAL_CALENDAR = [
    {"id": "uw_finals_autumn", "name": "UW autumn quarter finals", "kind": "finals", "demand_effect": "Students study late: more demand for late hours, caffeine and fast pickup",
     "start": "2026-12-12", "end": "2026-12-18", "source_url": UW_CAL},
    {"id": "uw_winter_break", "name": "UW winter break", "kind": "break", "demand_effect": "Many students leave: expect fewer walk-ins; locals and delivery matter more",
     "start": "2026-12-19", "end": "2027-01-03", "source_url": UW_CAL},
    {"id": "uw_winter_start", "name": "UW winter quarter starts", "kind": "quarter_start", "demand_effect": "Students return: a window to win new regulars",
     "start": "2027-01-04", "end": "2027-01-04", "source_url": UW_CAL},
    {"id": "sea_min_wage_2027", "name": "Seattle minimum wage rises to $22.14", "kind": "wage", "demand_effect": "Labor cost rises: review prices, staffing and add-on margins",
     "start": "2027-01-01", "end": "2027-01-01",
     "source_url": "https://www.kiro7.com/news/minimum-wage-seattle-set-increase-2214-2027/KGIX55L7XFFJHNUMTEQNNO3RSA/"},
    {"id": "sea_rain_season", "name": "Seattle rain season (Oct to Apr)", "kind": "rain", "demand_effect": "Rainy days cut foot traffic: warm drinks, cozy seating and delivery",
     "recurring_months": [10, 11, 12, 1, 2, 3, 4], "source_url": None},
]

CATALOG = [
    {"id": 1, "lane": "Place", "play": "Own the late night",
     "fires_when": "at most 2 shops open past 10 PM on most days AND late-hours/study mentions >= 5",
     "kpi": "late-night share of sales"},
    {"id": 2, "lane": "Promotion", "play": "Exam-week hours and study perks",
     "fires_when": "a university finals week starts within 14 days AND students are a top segment",
     "kpi": "sales during finals week"},
    {"id": 3, "lane": "Place", "play": "Break-period pivot",
     "fires_when": "an academic break starts within 14 days", "kpi": "sales vs prior week, delivery orders"},
    {"id": 4, "lane": "Product", "play": "Fix the market's #1 complaint",
     "fires_when": "a theme is in the Win here group: a complaint goes with half a star or more, and 2+ of the read shops draw repeat complaints",
     "kpi": "share of our reviews praising that theme"},
    {"id": 5, "lane": "Promotion", "play": "Win the vulnerable incumbent's customers",
     "fires_when": "above-median review count and below-median rating, or slipping in the last 30 days",
     "kpi": "new customers from that block"},
    {"id": 6, "lane": "Product", "play": "Diet-trust niche",
     "fires_when": "vegan / dairy-free / low-sugar mentions >= 5 OR labeling complaints",
     "kpi": "repeat rate of that segment"},
    {"id": 7, "lane": "Price", "play": "Price wedge",
     "fires_when": "an empty price band on the ladder OR price/value complaints at 2+ shops",
     "kpi": "conversion at the new price point"},
    {"id": 8, "lane": "Product", "play": "Trend capture",
     "fires_when": "a trending item carried by at most 1 rival", "kpi": "share of sales from the signature item"},
    {"id": 9, "lane": "Promotion", "play": "Reputation edge",
     "fires_when": "median owner reply rate below 50%", "kpi": "rating after 30 days, 100% reply rate"},
    {"id": 10, "lane": "Place", "play": "Speed lane",
     "fires_when": "wait-time complaints at 2+ shops OR the leader owns the \"experience\" lane",
     "kpi": "average wait, pre-order share"},
    {"id": 11, "lane": "Promotion", "play": "Rainy-day hook",
     "fires_when": "Seattle rain season or rain in the forecast", "kpi": "rainy-day traffic"},
    {"id": 12, "lane": "Price", "play": "Cost-shock response",
     "fires_when": "a wage or tax increase takes effect within 30 days", "kpi": "gross margin"},
    {"id": 13, "lane": "Promotion", "play": "Community moments",
     "fires_when": "a local event or student-org season within 30 days", "kpi": "event-day sales"},
    {"id": 14, "lane": "Promotion", "play": "Pre-empt a new entrant",
     "fires_when": "a coming-soon rival in the area", "kpi": "loyalty sign-ups before it opens"},
]
PLAY_BY_ID = {p["id"]: p for p in CATALOG}


CALENDAR_DAYS = 30            # how far ahead the calendar of dated events looks


def calendar_within(today: date, days: int = CALENDAR_DAYS) -> list[dict]:
    """Calendar items that are ongoing or start within `days` days, with days_until (0 = today/ongoing)."""
    out = []
    horizon = today + timedelta(days=days)
    for item in LOCAL_CALENDAR:
        if item.get("recurring_months"):
            if today.month in item["recurring_months"]:
                out.append({**item, "days_until": 0, "status": "ongoing"})
            continue
        start, end = date.fromisoformat(item["start"]), date.fromisoformat(item["end"])
        if start <= today <= end:
            out.append({**item, "days_until": 0, "status": "ongoing"})
        elif today < start <= horizon:
            out.append({**item, "days_until": (start - today).days, "status": "upcoming"})
    return out


def signals(computed: dict, today: date | None = None) -> dict:
    """The numbers from block_scout.compute(), today's date and calendar items within 30 days."""
    today = today or date.today()
    return {**computed, "today": today.isoformat(), "calendar_next_30d": calendar_within(today, CALENDAR_DAYS)}


def _starts_within(sig: dict, kind: str, days: int) -> dict | None:
    for c in sig.get("calendar_next_30d") or []:
        if c["kind"] == kind and c["days_until"] <= days:
            return c
    return None


def evaluate(sig: dict, menu_gaps: list[dict] | None = None) -> list[dict]:
    """Check every catalog play against the signals. Returns [{id, play, lane, kpi, fires, evidence}]."""
    seg = sig.get("segment_totals") or {}
    themes = sig.get("theme_totals") or {}
    hours = sig.get("hours_gap") or {}
    out = []

    def add(pid: int, fires, evidence: str) -> None:
        out.append({**PLAY_BY_ID[pid], "fires": fires, "evidence": evidence})

    late_mentions = (themes.get("hours", {}).get("mentions", 0) + seg.get("studiers/remote workers", 0))
    few_late = hours.get("days_with_at_most_2_open_past_10pm", 0)
    add(1, few_late >= 4 and late_mentions >= 5,
        f"{few_late} of 7 days have at most 2 shops open past 10 PM; {late_mentions} late-hours/study mentions")

    finals = _starts_within(sig, "finals", 14)
    top_segs = [s for s, _ in sorted(seg.items(), key=lambda kv: -kv[1])[:3]]
    add(2, bool(finals) and "students" in top_segs,
        (f"{finals['name']} in {finals['days_until']} days" if finals else "no finals within 14 days")
        + f"; top segments: {', '.join(top_segs) or 'n/a'}")

    brk = _starts_within(sig, "break", 14)
    add(3, bool(brk), f"{brk['name']} starts in {brk['days_until']} days" if brk else "no break within 14 days")

    # stars at stake replaced the opportunity score: the play fires on the Win here group
    at_stake = sig.get("stars_at_stake")
    if at_stake is None:
        add(4, None, "needs stars at stake from the signals")
    else:
        fix = [t for t in at_stake.get("themes") or [] if t.get("group") == "Win here"]
        must = [t["theme"] for t in at_stake.get("themes") or [] if t.get("group") == "Must match"]
        add(4, bool(fix),
            "; ".join(f"Win here: {t['theme']} (a complaint goes with about {t['stars_lost']} fewer stars; repeat "
                      f"complaints at {t['gap']['shops_with_repeat_complaints']} of {t['gap']['shops_read']} read shops)"
                      for t in fix) or ("no theme is in the Win here group" + (f"; must match: {', '.join(must)}" if must else "")))

    vul = sig.get("vulnerable") or []
    add(5, bool(vul), "; ".join(f"{v['name']}: {v['why']}" for v in vul) or "no vulnerable incumbent")

    diet = seg.get("dairy-free/vegan", 0) + seg.get("health-conscious", 0)
    labeling = sig.get("labeling_complaints", 0)
    add(6, diet >= 5 or labeling > 0, f"{diet} diet/health mentions; {labeling} labeling complaints")

    ladder = sig.get("price_ladder") or {}
    pv = next((t for t in sig.get("complaint_share") or [] if t["theme"] == "price/value"), None)
    pv_shops = pv["shops_with_any_complaint"] if pv else 0
    add(7, bool(ladder.get("empty_bands")) or pv_shops >= 2,
        f"empty interior price bands: {', '.join(ladder.get('empty_bands') or []) or 'none'}; "
        f"price/value complaints at {pv_shops} shops")

    if menu_gaps is None:
        add(8, None, "needs menu_gaps from analysis")
    else:
        rare = [m for m in menu_gaps if (m.get("offered_by_count") or 0) <= 1]
        add(8, bool(rare), "; ".join(f"{m['item_or_option']} offered by {m.get('offered_by_count')}" for m in rare[:3])
            or "every trending item is carried by 2+ rivals")

    rr = sig.get("median_owner_reply_rate")
    add(9, rr is not None and rr < 0.5, f"median owner reply rate {rr:.0%}" if rr is not None else "no reply data")

    wt = next((t for t in sig.get("complaint_share") or [] if t["theme"] == "wait time"), None)
    wt_shops = wt["shops_with_any_complaint"] if wt else 0
    add(10, True if wt_shops >= 2 else None,
        f"wait-time complaints at {wt_shops} shops" + ("" if wt_shops >= 2 else "; experience-lane leader needs judgment"))

    rain = _starts_within(sig, "rain", 30)
    add(11, bool(rain), "Seattle rain season is on" if rain else "outside rain season")

    wage = _starts_within(sig, "wage", 30)
    add(12, bool(wage), f"{wage['name']} in {wage['days_until']} days" if wage else "no wage/tax change within 30 days")

    add(13, None, "no local events in the calendar; needs judgment")

    soon = sig.get("coming_soon") or []
    add(14, bool(soon), "; ".join(c["name"] for c in soon) or "no coming-soon rival found")
    return out
