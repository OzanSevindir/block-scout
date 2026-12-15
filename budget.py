"""The search plan: how many SerpApi searches a live run needs, stage by stage, counted before any paid call.
Pure: standard library only, no network.

The plan counts each stage at its most (a map page of 20 shops, all of them in the area, and every rating
lookup). plan_for_account() picks the plan a live report runs: the full plan when the visitor's SerpApi account
has room for all of it this month and this hour, else the plan fitted to REPORT_BUDGET searches (SerpApi's free
plan allows 50 an hour). To fit, report_plan() drops, in this order:
  1. busy-hours lookups for the shops we do not read;
  2. the third page of Google reviews for each shop we read;
  3. rating lookups for shops the map lists without a rating, cut to what is left.
The run then holds to the plan: its settings go to the engine, and its total is the run's cap on live searches.

check_account() compares the plan with the visitor's SerpApi account (the free account endpoint: searches
left this month, searches this hour, and the hourly limit) and says, with the numbers, why a run cannot start.
"""
from __future__ import annotations

import math

REPORT_BUDGET = 45            # SerpApi's free plan allows 50 searches an hour; a live report keeps 5 in hand
MAP_PAGE = 20                 # shops on one page of map results: the most a report's area list can hold
READ_SHOPS = 6                # shops whose reviews we read (reviews.DEEP_SET_SIZE)
GOOGLE_REVIEW_PAGES = 3       # settings.GOOGLE_REVIEW_PAGES
FEWEST_REVIEW_PAGES = 2       # the plan never drops below two pages of Google reviews per shop
RATING_LOOKUPS = 12           # enrich.MAX_RATING_LOOKUPS
SCAN_SEARCHES_PER_HOOD = 2    # a live scan: one map page per neighborhood, and as many again for more pages and ratings
SCAN_MAX_HOODS = 22           # 2 x 22 = 44, inside the hourly budget

DROPS = (   # step, what it drops, and the same in a few words for the report's notes
    ("busy_hours", "busy-hours lookups for the shops we do not read", "busy hours for shops we did not read"),
    ("third_page", "the third page of Google reviews for each shop we read", "a third page of reviews"),
    ("rating_lookups", "rating lookups for shops the map lists without a rating, cut to fit", "some rating lookups"),
)
NO_CAP = 10 ** 6              # a budget no plan reaches: the full plan


def _rows(busy_for_area: bool, pages: int, ratings: int, read: int, area_shops: int) -> list[dict]:
    """One row per kind of search, in the order a run makes them."""
    return [
        {"stage": "competitors", "what": "the map search for the shops in the area", "searches": 1},
        {"stage": "competitors", "what": "the map search asked once more when a quarter of its shops come back unrated", "searches": 1},
        {"stage": "competitors", "what": "the Yelp search, to match each shop to its Yelp page", "searches": 1},
        {"stage": "competitors", "what": f"rating lookups for shops the map lists without a rating (up to {ratings})", "searches": ratings},
        {"stage": "profiles", "what": f"Google reviews, {pages} pages for each of the {read} shops we read", "searches": pages * read},
        {"stage": "profiles", "what": f"Yelp reviews, one page for each of the {read} shops we read", "searches": read},
        {"stage": "places", "what": ("busy hours for every shop in the area (up to %d)" % area_shops) if busy_for_area
                                    else f"busy hours for the {read} shops we read", "searches": area_shops if busy_for_area else read},
        {"stage": "places", "what": f"place details (rating summary) for the {read} shops we read", "searches": read},
        {"stage": "licenses", "what": "new business licenses (Seattle open data, not SerpApi)", "searches": 0},
    ]


def report_plan(budget: int = REPORT_BUDGET, read: int = READ_SHOPS, area_shops: int = MAP_PAGE,
                pages: int = GOOGLE_REVIEW_PAGES, ratings: int = RATING_LOOKUPS) -> dict:
    """The searches a live report needs, stage by stage, fitted to budget by DROPS in order.
    Returns {budget, total, rows, dropped, settings: {busy_hours_read_only, google_review_pages, rating_lookups},
    full_total (before any drop), fits}."""
    busy_for_area, ratings_left = True, ratings
    total = lambda: sum(r["searches"] for r in _rows(busy_for_area, pages, ratings_left, read, area_shops))  # noqa: E731
    full = total()
    dropped: list[dict] = []
    for step, why, short in DROPS:
        before = total()
        if before <= budget:
            break
        if step == "busy_hours" and busy_for_area and area_shops > read:
            busy_for_area = False
        elif step == "third_page" and pages > FEWEST_REVIEW_PAGES:
            pages = FEWEST_REVIEW_PAGES
        elif step == "rating_lookups" and ratings_left > 0:
            ratings_left = max(0, ratings_left - (before - budget))
        else:
            continue
        dropped.append({"step": step, "what": why, "short": short, "saves": before - total()})
    rows = _rows(busy_for_area, pages, ratings_left, read, area_shops)
    n = sum(r["searches"] for r in rows)
    return {"budget": budget, "total": n, "full_total": full, "fits": n <= budget, "rows": rows, "dropped": dropped,
            "settings": {"busy_hours_read_only": not busy_for_area, "google_review_pages": pages,
                         "rating_lookups": ratings_left}}


def full_plan() -> dict:
    """The report plan with nothing dropped: every stage at its most."""
    return report_plan(budget=report_plan(budget=NO_CAP)["total"])


def plan_for_account(account: dict | None, budget: int = REPORT_BUDGET) -> dict:
    """The plan a live report runs. The full plan when the account says it has room for all of it, both this
    month and this hour (the hourly limit minus this hour's searches); else the plan fitted to budget. An account
    that does not say how much room it has gets the fitted plan. The plan says which it is ("chosen": full or
    capped) and, in "note", says so in a sentence or two for the report's method notes."""
    full = full_plan()
    month, hour, _ = _left(account or {})
    roomy = month is not None and hour is not None and min(month, hour) >= full["total"]
    plan = full if roomy else report_plan(budget=budget)
    return {**plan, "chosen": "full" if roomy else "capped", "note": plan_note(plan, full["total"], roomy)}


def plan_note(plan: dict, full_total: int, roomy: bool) -> str:
    """Which search plan a report used, in plain sentences under 20 words each."""
    if roomy or plan["total"] >= full_total:
        return (f"This report used the full search plan, up to {plan['total']} SerpApi searches. "
                "Your account had room for all of them.")
    said = [d["short"] for d in plan["dropped"]]
    skipped = said[0] if len(said) == 1 else " and ".join(said) if len(said) == 2 else f"{', '.join(said[:-1])}, and {said[-1]}"
    return (f"This report used the smaller search plan, up to {plan['total']} of {full_total} SerpApi searches, "
            "to fit your account." + (f" To fit, it skipped {skipped}." if skipped else ""))


def where_plan(neighborhoods: int, budget: int = REPORT_BUDGET) -> dict:
    """The searches a live neighborhood scan needs: one map page per neighborhood, and as many again for further
    pages and rating lookups while they last. Types are not checked by place id in a live scan."""
    n = max(0, int(neighborhoods))
    rows = [{"stage": "scan", "what": f"the first map page for each of the {n} neighborhoods", "searches": n},
            {"stage": "scan", "what": "further map pages and rating lookups, while the budget lasts", "searches": n * (SCAN_SEARCHES_PER_HOOD - 1)},
            {"stage": "licenses", "what": "new business licenses (Seattle open data, not SerpApi)", "searches": 0}]
    total = sum(r["searches"] for r in rows)
    return {"budget": budget, "total": total, "least": n, "fits": total <= budget and n <= SCAN_MAX_HOODS, "rows": rows,
            "dropped": [], "settings": {"max_searches": total, "verify_types": False}}


# Tavily bills a basic search 1 credit, an advanced search 2, and an advanced extract 2 for up to 5 pages.
TAVILY_ROWS = (
    ("the best-of search for the area (advanced)", 2, 1),
    ("the news search for openings (basic)", 1, 1),
    ("the trends search (advanced)", 2, 1),
    ("a menu search for each shop we read (basic)", 1, READ_SHOPS),
    ("reading up to five menu pages for each shop we read (advanced extract)", 2, READ_SHOPS),
)
THINKING_FACTOR = 2           # Claude's thinking bills as output and is not in the receipt: a run costs up to about twice it


def tavily_plan() -> dict:
    """The Tavily credits a live report spends at most, row by row."""
    rows = [{"what": what, "credits": each * times} for what, each, times in TAVILY_ROWS]
    return {"rows": rows, "total": sum(r["credits"] for r in rows)}


def cost_note(receipt_usd: float | None = None, report: dict | None = None, where: dict | None = None) -> dict:
    """What a live run uses, for the keys dialog. Searches and credits come from the plans (a report's full plan,
    and the fitted one an account short of room gets); Claude's cost from
    the sample's cost receipt (receipt_usd, estimated at API prices before thinking): from the receipt rounded up
    to the dollar, to THINKING_FACTOR times it, rounded up."""
    report = report or full_plan()
    where = where or where_plan(8)
    out = {"report_searches_max": report["total"], "report_searches_capped": report_plan()["total"],
           "report_tavily_credits_max": tavily_plan()["total"],
           "where_searches_least": where["least"], "where_searches_most": where["total"], "where_claude_calls": 1}
    if receipt_usd:
        out.update(claude_usd_low=math.ceil(receipt_usd), claude_usd_high=math.ceil(receipt_usd * THINKING_FACTOR),
                   claude_receipt_usd=round(receipt_usd, 2))
    return out


def _left(account: dict) -> tuple[int | None, int | None, int | None]:
    """(searches left this month, searches left this hour, the hourly limit) from the account fields."""
    month = account.get("total_searches_left")
    if month is None:
        month = account.get("plan_searches_left")
    limit, used = account.get("account_rate_limit_per_hour"), account.get("this_hour_searches")
    hour = None if limit is None or used is None else max(0, int(limit) - int(used))
    return (None if month is None else int(month)), hour, (None if limit is None else int(limit))


def check_account(account: dict, plan: dict, what: str = "report") -> dict | None:
    """None when the account can cover the plan this month and this hour; else {code, message, needs, left}.
    A field the account does not give is not held against the run (the run's cap still holds it to the plan)."""
    needs = plan["total"]
    month, hour, _ = _left(account)
    if month is not None and month < needs:
        return {"code": "out_of_credits", "needs": needs, "left": month, "per": "month",
                "message": f"This {what} needs about {needs} searches; your SerpApi account has {month} left this month."}
    if hour is not None and hour < needs:
        return {"code": "rate_limited", "needs": needs, "left": hour, "per": "hour",
                "message": f"This {what} needs about {needs} searches; your SerpApi account has {hour} left this hour."}
    return None


def describe(plan: dict) -> str:
    """The plan as lines of text, stage by stage, with what was dropped to fit."""
    lines = [f"Search plan{' (' + plan['chosen'] + ')' if plan.get('chosen') else ''}: "
             f"{plan['total']} SerpApi searches at most (budget {plan['budget']})"]
    for r in plan["rows"]:
        lines.append(f"  {r['stage']:<12} {r['searches']:>3}  {r['what']}")
    for d in plan["dropped"]:
        lines.append(f"  dropped: {d['what']} (saves {d['saves']})")
    if plan.get("full_total") and plan["full_total"] != plan["total"]:
        lines.append(f"  before the drops it would have been {plan['full_total']}")
    if plan.get("note"):
        lines.append(f"  note: {plan['note']}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(describe(plan_for_account({"total_searches_left": 5000, "this_hour_searches": 0, "account_rate_limit_per_hour": 1000})))
    print()
    print(describe(plan_for_account({"total_searches_left": 250, "this_hour_searches": 0, "account_rate_limit_per_hour": 50})))
    print(f"\nTavily credits at most: {tavily_plan()['total']}")
    for r in tavily_plan()["rows"]:
        print(f"  {r['credits']:>3}  {r['what']}")
    print()
    print(describe(where_plan(8)))
