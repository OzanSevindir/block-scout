"""Money check: how many drinks cover the costs. Plain arithmetic, standard library only: no network.

money_check(inputs) is pure and has a twin in web/lib/money.ts that must give the same results to the cent
(tests/test_money.py runs both on tests/fixtures/money_cases.json). Keep the two files in step: same order
of operations, same rounding.

It is a bar to clear, not a forecast: it says what a drink earns and how many drinks pay for a month or for
one more late hour. It never says how many drinks a shop will sell.

Inputs, each {id, label, value, unit, source_url, editable, note}:
  - from the run: drink_price (the price tip), open hours and days (the typical shop's posted hours);
  - from the law: hourly_wage (Seattle's minimum wage, the calendar entry in plays.py);
  - researched: ingredient_and_cup_cost, card_fee_pct, payroll_overhead_pct. A default is used only when two
    independent sources agree (agreed_default); both are cited and the range they give is shown. The default
    is the middle of where they overlap, except ingredient_and_cup_cost, which takes the top of the range;
  - assumptions: staff_per_shift, late_extra_hours_per_day, labeled as such;
  - "your number": rent_per_month and other_fixed_per_month have no default. Without rent the daily
    break-even is not a number: its state is "add_rent".
"""
from __future__ import annotations

import math
from datetime import date
from urllib.parse import urlparse

import plays

WEEKS_PER_YEAR, MONTHS_PER_YEAR = 52, 12          # a month is one twelfth of a 52-week year
PRICE_STEPS = (-0.5, 0.0, 0.5)                    # the price what-if
BAR_LINE = "This is the bar to clear, not a forecast."
WAGE = {"calendar_id": "sea_min_wage_2027", "value": 22.14}     # tests check it against the calendar entry's name

INPUTS = [   # id, label, unit
    ("drink_price", "Price of a drink", "dollars"),
    ("ingredient_and_cup_cost", "Ingredients and cup for a drink", "dollars"),
    ("card_fee_pct", "Card fees", "percent"),
    ("hourly_wage", "Hourly wage", "dollars_per_hour"),
    ("payroll_overhead_pct", "Payroll taxes on top of wages", "percent"),
    ("staff_per_shift", "Staff on a shift", "people"),
    ("open_hours_per_day", "Hours open a day", "hours"),
    ("days_open_per_week", "Days open a week", "days"),
    ("rent_per_month", "Rent", "dollars_per_month"),
    ("other_fixed_per_month", "Other fixed costs", "dollars_per_month"),
    ("late_extra_hours_per_day", "Extra late hours a night", "hours"),
]
INPUT_IDS = [i for i, _, _ in INPUTS]
REQUIRED = ["drink_price", "ingredient_and_cup_cost", "card_fee_pct", "hourly_wage", "payroll_overhead_pct",
            "staff_per_shift", "open_hours_per_day", "days_open_per_week"]
MUST_BE_POSITIVE = {"drink_price", "open_hours_per_day", "days_open_per_week"}
LIMITS = {"card_fee_pct": 100, "open_hours_per_day": 24, "days_open_per_week": 7, "late_extra_hours_per_day": 24}
YOUR_NUMBERS = {
    "rent_per_month": "Use the monthly rent from your lease or from a listing you like, with shared building costs.",
    "other_fixed_per_month": "Add up a month of insurance, utilities, software, loan payments and licenses.",
}

# Researched with Tavily on 2026-12-13 (tools/money_sources.py). low and high are what each page states; a page
# that gives one figure has low == high. "says" is the page's own wording, kept for the record only.
RESEARCHED = {
    "ingredient_and_cup_cost": {
        "step": 0.05, "fetched_at": "2026-12-13",
        # The plan is fresh-brewed tea and small-batch boba, which cost more than the powder-based drink behind the
        # lower figures: the default is the top of what the two sources give, not the middle of where they overlap.
        "use": "high",
        "note": "The top of the range two sources give. Fresh-brewed tea and small-batch boba cost more than powder.",
        "sources": [
            {"title": "What is the product cost for boba tea? (BusinessDojo)",
             "url": "https://dojobusiness.com/blogs/news/boba-tea-food-cost", "low": 0.54, "high": 1.00,
             "says": "Direct Ingredients (tea, pearls, milk, sugar, flavorings) $0.50 - $0.90; Packaging (cup, lid, straw) $0.04 - $0.10"},
            {"title": "How Much Does it Cost to Make a Cup of Bubble Tea? (Bubbleteaology)",
             "url": "https://www.bubbleteaology.com/how-much-does-it-cost-to-make-a-cup-of-bubble-tea", "low": 0.65, "high": 0.65,
             "says": "Total Price for a 16oz Cup (500ml) of Taro Bubble Milk Tea = $0.65 (cup, seal and straw included)"},
        ]},
    "card_fee_pct": {
        "step": 0.1, "fetched_at": "2026-12-13",
        "note": "Two sources agree, with every fee counted. A flat fee on each sale weighs more on small sales.",
        "sources": [
            {"title": "Credit Card Processing Fees for Small Business: What You Actually Pay (Payment USA)",
             "url": "https://paymentusa.com/blog/credit-card-processing-fees-small-business", "low": 2.5, "high": 3.5,
             "says": "most small businesses pay somewhere between 2.5% and 3.5% of every card sale once all fees are counted"},
            {"title": "Free Credit Card Processing for Small Business (Nickel)",
             "url": "https://www.nickel.com/post/free-credit-card-processing-for-small-business", "low": 2.5, "high": 3.5,
             "says": "Total Credit Card Fees: 2.5%–3.5% per Transaction"},
        ]},
    "payroll_overhead_pct": {
        "step": 0.5, "fetched_at": "2026-12-13",
        "note": "Two sources agree. Payroll taxes only: workers' comp insurance and benefits come on top.",
        "sources": [
            {"title": "Understanding Payroll Taxes for Small Businesses in 2026 (Employee Cost Calculator)",
             "url": "https://www.employeecostcalculator.com/blog/payroll-taxes-small-business-2026", "low": 8, "high": 14,
             "says": "employer-paid payroll taxes add 8-14% to every employee's salary; budget conservatively at 10% of payroll"},
            {"title": "What Percentage of Expenses Should Payroll Be? (Hourly)",
             "url": "https://hourly.io/post/what-percentage-of-expenses-should-payroll-be", "low": 10, "high": 10,
             "says": "You should typically budget around 10% of small business payroll costs for payroll taxes."},
        ]},
}


# ---------- rounding: the same two rules in money.ts ----------

def cents(x: float) -> float:
    """Money to the cent, halves up."""
    return math.floor(x * 100 + 0.5) / 100


def whole_up(x: float) -> int:
    """Drinks are whole: needing 9.2 means selling 10. Rounded to 4 places first so 9.00000001 stays 9."""
    return math.ceil(math.floor(x * 10000 + 0.5) / 10000)


# ---------- defaults ----------

def site(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def agreed_default(sources: list[dict], step: float) -> dict | None:
    """A default only when two independent sources agree: two different sites whose figures overlap.
    value = the middle of where they overlap, to the nearest step; low and high = everything the two state."""
    for i, a in enumerate(sources):
        for b in sources[i + 1:]:
            if site(a["url"]) == site(b["url"]):
                continue
            low, high = max(a["low"], b["low"]), min(a["high"], b["high"])
            if low > high:
                continue
            value = cents(math.floor((low + high) / 2 / step + 0.5) * step)
            return {"value": value, "low": min(a["low"], b["low"]), "high": max(a["high"], b["high"]),
                    "sources": [{"title": s["title"], "url": s["url"]} for s in (a, b)]}
    return None


def wage_event() -> dict | None:
    return next((e for e in plays.LOCAL_CALENDAR if e["id"] == WAGE["calendar_id"]), None)


def default_inputs(drink_price: float | None = None, typical_week: dict | None = None) -> list[dict]:
    """The eleven inputs with their defaults. drink_price comes from the run's price tip and typical_week from
    extras.typical_week (posted hours); pass None for either and that input has no default."""
    week, wage = typical_week or {}, wage_event()
    starts = date.fromisoformat(wage["start"]) if wage else None
    found = {k: agreed_default(v["sources"], v["step"]) for k, v in RESEARCHED.items()}
    shops = week.get("shops")
    posted = f"The typical shop here, from the posted hours of {shops} shops." if shops else None
    known: dict[str, tuple] = {    # id: (value, origin, note)
        "drink_price": (drink_price, "run", "From the price tip in this report." if drink_price is not None else None),
        "hourly_wage": (WAGE["value"] if wage else None, "law",
                        f"Seattle's minimum wage from {starts:%b} {starts.day}, {starts.year}." if starts else None),
        "staff_per_shift": (2, "assumption", "Our assumption. Change it to your plan."),
        "open_hours_per_day": (week.get("hours_per_day"), "run", posted),
        "days_open_per_week": (week.get("days_per_week"), "run", posted),
        "late_extra_hours_per_day": (2, "assumption", "Our assumption: how much longer you stay open each night."),
    }
    out = []
    for key, label, unit in INPUTS:
        row = {"id": key, "label": label, "value": None, "unit": unit, "source_url": None, "editable": True, "note": None,
               "origin": "yours", "hint": None, "range": None, "sources": [], "fetched_at": None}
        if key in YOUR_NUMBERS:
            row.update(note="Your number.", hint=YOUR_NUMBERS[key])
        elif key in RESEARCHED:
            hit = found[key]
            if hit:
                value = hit["high"] if RESEARCHED[key].get("use") == "high" else hit["value"]
                row.update(value=value, origin="sources", note=RESEARCHED[key]["note"], sources=hit["sources"],
                           source_url=hit["sources"][0]["url"], range={"low": hit["low"], "high": hit["high"]},
                           fetched_at=RESEARCHED[key]["fetched_at"])
            else:
                row.update(note="Your number. Our sources did not agree on a default.")
        else:
            value, origin, note = known[key]
            if value is None:
                row.update(note="Your number.")
            else:
                row.update(value=value, origin=origin, note=note)
                if key == "hourly_wage":
                    row.update(source_url=wage["source_url"], sources=[{"title": wage["name"], "url": wage["source_url"]}])
        out.append(row)
    return out


# ---------- the check ----------

def values(inputs) -> dict[str, float | None]:
    """{id: number or None} from a list of input rows or a plain {id: value}. A value that is not a finite
    number, is negative, is over its limit, or is zero where zero makes no sense, counts as missing."""
    raw = inputs if isinstance(inputs, dict) else {row.get("id"): row.get("value") for row in inputs or []}
    out: dict[str, float | None] = {}
    for key in INPUT_IDS:
        v = raw.get(key)
        ok = isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0
        if ok and (v > LIMITS.get(key, math.inf) or (v == 0 and key in MUST_BE_POSITIVE)):
            ok = False
        out[key] = float(v) if ok else None
    return out


def money_check(inputs) -> dict:
    """What one drink earns, what a month costs, and how many drinks cover it. Pure.

    status: "ok"; "add_rent" (no rent, so no monthly or daily break-even); "no_margin" (a drink earns
    nothing after its own costs); "missing_inputs" (a required input is missing: every output is None).
    staff_only_drinks_per_day is the drinks a day that pay for the staff alone, before rent: it is a number
    even without rent, and it is never the break-even.
    Money is rounded to the cent and drinks up to the next whole drink, after computing on exact values."""
    v = values(inputs)
    out = {"status": "ok", "missing": [k for k in REQUIRED if v[k] is None], "assumed_zero": [],
           "margin_per_drink": None, "labor_per_month": None, "fixed_per_month": None, "costs_per_month": None,
           "break_even_drinks_per_day": None, "staff_only_drinks_per_day": None, "late_hour_cost": None, "late_hour_break_even_drinks": None,
           "late_night_break_even_drinks": None, "late_labor_per_month": None, "what_if": []}
    if out["missing"]:
        out["status"] = "missing_inputs"
        return out
    days_per_month = v["days_open_per_week"] * WEEKS_PER_YEAR / MONTHS_PER_YEAR
    hour_cost = v["staff_per_shift"] * v["hourly_wage"] * (1 + v["payroll_overhead_pct"] / 100)
    labor = hour_cost * v["open_hours_per_day"] * days_per_month
    rent, other, late = v["rent_per_month"], v["other_fixed_per_month"], v["late_extra_hours_per_day"]
    fixed = None if rent is None else rent + (other or 0)
    if rent is not None and other is None:
        out["assumed_zero"].append("other_fixed_per_month")

    def at(price: float) -> dict:
        margin = price - v["ingredient_and_cup_cost"] - price * v["card_fee_pct"] / 100
        earns = price > 0 and cents(margin) > 0
        return {"drink_price": cents(price), "margin_per_drink": cents(margin),
                "break_even_drinks_per_day": whole_up((labor + fixed) / margin / days_per_month) if earns and fixed is not None else None,
                "staff_only_drinks_per_day": whole_up(hour_cost * v["open_hours_per_day"] / margin) if earns else None,
                "late_hour_break_even_drinks": whole_up(hour_cost / margin) if earns else None,
                "late_night_break_even_drinks": whole_up(hour_cost * late / margin) if earns and late is not None else None}

    now = at(v["drink_price"])
    out.update(margin_per_drink=now["margin_per_drink"], labor_per_month=cents(labor),
               fixed_per_month=None if fixed is None else cents(fixed),
               costs_per_month=None if fixed is None else cents(labor + fixed),
               break_even_drinks_per_day=now["break_even_drinks_per_day"],
               staff_only_drinks_per_day=now["staff_only_drinks_per_day"], late_hour_cost=cents(hour_cost),
               late_hour_break_even_drinks=now["late_hour_break_even_drinks"],
               late_night_break_even_drinks=now["late_night_break_even_drinks"],
               late_labor_per_month=None if late is None else cents(hour_cost * late * days_per_month))
    for step in PRICE_STEPS:
        row = at(v["drink_price"] + step)
        out["what_if"].append({"price_change": step, "drink_price": row["drink_price"], "margin_per_drink": row["margin_per_drink"],
                               "break_even_drinks_per_day": row["break_even_drinks_per_day"],
                               "staff_only_drinks_per_day": row["staff_only_drinks_per_day"],
                               "late_hour_break_even_drinks": row["late_hour_break_even_drinks"]})
    if now["late_hour_break_even_drinks"] is None:
        out["status"] = "no_margin"
    elif fixed is None:
        out["status"] = "add_rent"
    return out


if __name__ == "__main__":
    import json
    rows = default_inputs(6.25, {"shops": 19, "hours_per_day": 10.0, "days_per_week": 7})
    print(json.dumps({"inputs": rows, "outputs": money_check(rows)}, indent=1))
