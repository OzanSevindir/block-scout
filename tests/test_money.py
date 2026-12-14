"""Money check: hand-checked arithmetic, the "add your rent" state, defaults that need two sources, and
Python and TypeScript agreeing to the cent on five input sets. No network.

Run: python -m unittest discover -s tests -v
The TypeScript half needs Node 22.6 or later (it loads web/lib/money.ts as is); without Node it is skipped.
"""
from __future__ import annotations

import ast
import copy
import json
import os
import shutil
import socket
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]

import extras  # noqa: E402
import money  # noqa: E402
import plays  # noqa: E402

CASES = os.path.join(HERE, "fixtures", "money_cases.json")
CHECK_SCRIPT = os.path.join(ROOT, "web", "scripts", "check-money.mjs")

# Round numbers, worked by hand in test_hand_checked_arithmetic.
ROUND = {"drink_price": 5.0, "ingredient_and_cup_cost": 0.9, "card_fee_pct": 2, "hourly_wage": 20,
         "payroll_overhead_pct": 10, "staff_per_shift": 2, "open_hours_per_day": 10, "days_open_per_week": 6,
         "rent_per_month": 4000, "other_fixed_per_month": 1160, "late_extra_hours_per_day": 2}


def cases() -> list[dict]:
    with open(CASES, encoding="utf-8") as f:
        return json.load(f)["cases"]


class ArithmeticTest(unittest.TestCase):
    def test_hand_checked_arithmetic(self):
        out = money.money_check(ROUND)
        self.assertEqual(out["status"], "ok")
        # a drink: 5.00 - 0.90 ingredients and cup - 2% of 5.00 (0.10) card fee = 4.00
        self.assertEqual(out["margin_per_drink"], 4.00)
        # one staffed hour: 2 people x 20.00 x 1.10 = 44.00
        self.assertEqual(out["late_hour_cost"], 44.00)
        # a month: 6 days x 52 weeks / 12 months = 26 open days; 44.00 x 10 hours x 26 = 11,440
        self.assertEqual(out["labor_per_month"], 11440.00)
        self.assertEqual(out["fixed_per_month"], 5160.00)             # 4,000 + 1,160
        self.assertEqual(out["costs_per_month"], 16600.00)            # 11,440 + 5,160
        # 16,600 / 4.00 = 4,150 drinks a month / 26 days = 159.6, so 160 whole drinks a day
        self.assertEqual(out["break_even_drinks_per_day"], 160)
        self.assertEqual(out["staff_only_drinks_per_day"], 110)       # 44.00 x 10 hours / 4.00
        self.assertEqual(out["late_hour_break_even_drinks"], 11)      # 44.00 / 4.00
        self.assertEqual(out["late_night_break_even_drinks"], 22)     # 2 extra hours
        self.assertEqual(out["late_labor_per_month"], 2288.00)        # 44.00 x 2 hours x 26 days
        self.assertEqual((out["missing"], out["assumed_zero"]), ([], []))

    def test_late_hour_bar_is_staff_times_wage_times_overhead_over_margin(self):
        for staff, wage, overhead in ((1, 22.14, 10), (2, 22.14, 10), (3, 25, 12.5)):
            out = money.money_check({**ROUND, "staff_per_shift": staff, "hourly_wage": wage, "payroll_overhead_pct": overhead})
            self.assertEqual(out["late_hour_break_even_drinks"], money.whole_up(staff * wage * (1 + overhead / 100) / 4.0))
        base = money.money_check(ROUND)["late_hour_break_even_drinks"]
        for key in ("rent_per_month", "other_fixed_per_month", "open_hours_per_day", "days_open_per_week", "late_extra_hours_per_day"):
            changed = money.money_check({**ROUND, key: ROUND[key] / 2})
            self.assertEqual(changed["late_hour_break_even_drinks"], base, key)      # one more hour costs its staff, nothing else

    def test_price_what_if_at_fifty_cents_less_current_and_fifty_cents_more(self):
        rows = money.money_check(ROUND)["what_if"]
        self.assertEqual([r["price_change"] for r in rows], [-0.5, 0.0, 0.5])
        self.assertEqual([r["drink_price"] for r in rows], [4.5, 5.0, 5.5])
        # 4.50 - 0.90 - 0.09 = 3.51;  5.50 - 0.90 - 0.11 = 4.49: the card fee moves with the price
        self.assertEqual([r["margin_per_drink"] for r in rows], [3.51, 4.0, 4.49])
        # 16,600 / 3.51 / 26 = 181.9;  16,600 / 4.49 / 26 = 142.2
        self.assertEqual([r["break_even_drinks_per_day"] for r in rows], [182, 160, 143])
        self.assertEqual([r["staff_only_drinks_per_day"] for r in rows], [126, 110, 98])       # 440 / 3.51, 440 / 4.49
        self.assertEqual([r["late_hour_break_even_drinks"] for r in rows], [13, 11, 10])       # 44 / 3.51, 44 / 4.49
        now = money.money_check(ROUND)
        self.assertEqual({k: rows[1][k] for k in ("margin_per_drink", "break_even_drinks_per_day", "late_hour_break_even_drinks")},
                         {k: now[k] for k in ("margin_per_drink", "break_even_drinks_per_day", "late_hour_break_even_drinks")})

    def test_missing_rent_gives_an_add_your_rent_state_instead_of_a_number(self):
        out = money.money_check({**ROUND, "rent_per_month": None})
        self.assertEqual(out["status"], "add_rent")
        for key in ("fixed_per_month", "costs_per_month", "break_even_drinks_per_day"):
            self.assertIsNone(out[key], key)                           # never a guess, never "other fixed costs only"
        self.assertTrue(all(r["break_even_drinks_per_day"] is None for r in out["what_if"]))
        # everything that does not need rent is still a number
        self.assertEqual((out["margin_per_drink"], out["labor_per_month"], out["late_hour_break_even_drinks"]), (4.0, 11440.0, 11))
        self.assertEqual(out["staff_only_drinks_per_day"], 110)
        self.assertEqual(money.money_check({k: v for k, v in ROUND.items() if k != "rent_per_month"})["status"], "add_rent")

    def test_other_fixed_costs_left_empty_count_as_zero_and_are_named(self):
        out = money.money_check({**ROUND, "other_fixed_per_month": None})
        self.assertEqual((out["status"], out["assumed_zero"]), ("ok", ["other_fixed_per_month"]))
        self.assertEqual(out["fixed_per_month"], 4000.0)
        self.assertEqual(out["break_even_drinks_per_day"], 149)        # 15,440 / 4.00 / 26 = 148.5

    def test_a_drink_that_earns_nothing_has_no_break_even(self):
        out = money.money_check({**ROUND, "drink_price": 0.9})
        self.assertEqual(out["status"], "no_margin")
        self.assertLess(out["margin_per_drink"], 0)
        for key in ("break_even_drinks_per_day", "staff_only_drinks_per_day", "late_hour_break_even_drinks", "late_night_break_even_drinks"):
            self.assertIsNone(out[key], key)
        self.assertEqual(out["what_if"][2]["late_hour_break_even_drinks"], 94)     # at 1.40: 1.40 - 0.90 - 0.028 = 0.472; 44 / 0.472 = 93.2

    def test_missing_or_impossible_inputs_give_no_outputs(self):
        out = money.money_check({**ROUND, "hourly_wage": None, "days_open_per_week": 9, "staff_per_shift": -1, "card_fee_pct": "3"})
        self.assertEqual(out["status"], "missing_inputs")
        self.assertEqual(out["missing"], ["card_fee_pct", "hourly_wage", "staff_per_shift", "days_open_per_week"])
        self.assertEqual(out["what_if"], [])
        for key, value in out.items():
            if key not in ("status", "missing", "assumed_zero", "what_if"):
                self.assertIsNone(value, key)
        for bad in (float("nan"), float("inf"), True, 0):
            self.assertEqual(money.money_check({**ROUND, "drink_price": bad})["missing"], ["drink_price"], bad)
        self.assertEqual(money.money_check({})["status"], "missing_inputs")

    def test_rounding_money_to_the_cent_and_drinks_up(self):
        self.assertEqual([money.cents(x) for x in (5.4125, 0.125, 2.675, 14774.764, -0.055)], [5.41, 0.13, 2.68, 14774.76, -0.05])
        self.assertEqual([money.whole_up(x) for x in (9.0, 9.00000001, 9.0001, 9.2, 159.6)], [9, 9, 10, 10, 160])

    def test_takes_input_rows_or_plain_values_and_changes_neither(self):
        rows = [{"id": k, "label": k, "value": v, "unit": "", "source_url": None, "editable": True, "note": ""} for k, v in ROUND.items()]
        before = copy.deepcopy(rows)
        self.assertEqual(money.money_check(rows), money.money_check(ROUND))
        self.assertEqual(rows, before)


class DefaultsTest(unittest.TestCase):
    def test_a_default_needs_two_independent_sources_that_agree(self):
        a = {"title": "A", "url": "https://www.one.example/a", "low": 0.5, "high": 1.0}
        b = {"title": "B", "url": "https://two.example/b", "low": 0.65, "high": 0.65}
        hit = money.agreed_default([a, b], 0.05)
        self.assertEqual((hit["value"], hit["low"], hit["high"]), (0.65, 0.5, 1.0))        # the value sits where they overlap
        self.assertEqual(hit["sources"], [{"title": "A", "url": a["url"]}, {"title": "B", "url": b["url"]}])
        self.assertIsNone(money.agreed_default([a], 0.05))                                 # one source is not enough
        same_site = {**b, "url": "https://one.example/other-page"}
        self.assertIsNone(money.agreed_default([a, same_site], 0.05))                      # two pages of one site are one source
        apart = {**b, "low": 1.2, "high": 1.5}
        self.assertIsNone(money.agreed_default([a, apart], 0.05))                          # they do not agree: no default
        self.assertEqual(money.agreed_default([a, apart, b], 0.05)["value"], 0.65)         # a third source can settle it
        wide = {"title": "C", "url": "https://three.example", "low": 2.0, "high": 2.7}
        self.assertEqual(money.agreed_default([wide, {**wide, "url": "https://four.example", "low": 1.8, "high": 2.6}], 0.1)["value"], 2.3)

    def test_the_three_researched_defaults_cite_two_sites_and_a_range(self):
        rows = {r["id"]: r for r in money.default_inputs(6.25, {"shops": 19, "hours_per_day": 10.0, "days_per_week": 7})}
        # ingredient and cup: the top of the sourced range (fresh-brewed tea and small-batch boba cost more than powder)
        want = {"ingredient_and_cup_cost": (1.0, 0.54, 1.0), "card_fee_pct": (3.0, 2.5, 3.5), "payroll_overhead_pct": (10.0, 8, 14)}
        for key, (value, low, high) in want.items():
            r = rows[key]
            self.assertEqual((r["value"], r["range"]), (value, {"low": low, "high": high}), key)
            self.assertEqual(r["origin"], "sources")
            self.assertEqual(len(r["sources"]), 2)
            self.assertEqual(len({money.site(s["url"]) for s in r["sources"]}), 2, key)
            self.assertEqual(r["source_url"], r["sources"][0]["url"])
            self.assertTrue(low <= r["value"] <= high)
            for s in money.RESEARCHED[key]["sources"]:
                self.assertTrue(s["url"].startswith("https://") and s["says"])
            agreed = money.agreed_default(money.RESEARCHED[key]["sources"], money.RESEARCHED[key]["step"])
            if money.RESEARCHED[key].get("use") == "high":                 # the top of what the two sources give
                self.assertEqual((key, r["value"]), ("ingredient_and_cup_cost", agreed["high"]))
                self.assertEqual(agreed["value"], 0.65)                    # the middle of the overlap, which powder-based drinks cost
                self.assertIn("Fresh-brewed tea and small-batch boba cost more than powder", r["note"])
            else:                                                          # the middle of where they overlap, inside both
                self.assertEqual(r["value"], agreed["value"])
                for s in money.RESEARCHED[key]["sources"]:
                    self.assertTrue(s["low"] <= r["value"] <= s["high"], (key, s["url"]))

    def test_no_default_when_the_sources_stop_agreeing(self):
        spec = copy.deepcopy(money.RESEARCHED)
        spec["card_fee_pct"]["sources"][1].update(low=4.0, high=5.0)
        with mock.patch.object(money, "RESEARCHED", spec):
            row = next(r for r in money.default_inputs(6.25, None) if r["id"] == "card_fee_pct")
        self.assertEqual((row["value"], row["origin"], row["sources"], row["range"]), (None, "yours", [], None))
        self.assertIn("did not agree", row["note"])

    def test_rent_and_other_fixed_costs_are_your_number_with_a_hint(self):
        rows = {r["id"]: r for r in money.default_inputs(6.25, None)}
        for key in ("rent_per_month", "other_fixed_per_month"):
            r = rows[key]
            self.assertEqual((r["value"], r["origin"], r["source_url"], r["note"]), (None, "yours", None, "Your number."))
            self.assertTrue(r["hint"] and r["editable"])
        self.assertEqual(money.money_check(list(rows.values()))["status"], "missing_inputs")       # no posted hours here either

    def test_every_input_has_the_same_fields_in_the_agreed_order(self):
        rows = money.default_inputs(6.25, {"shops": 19, "hours_per_day": 10.0, "days_per_week": 7})
        self.assertEqual([r["id"] for r in rows], [
            "drink_price", "ingredient_and_cup_cost", "card_fee_pct", "hourly_wage", "payroll_overhead_pct", "staff_per_shift",
            "open_hours_per_day", "days_open_per_week", "rent_per_month", "other_fixed_per_month", "late_extra_hours_per_day"])
        for r in rows:
            self.assertLessEqual({"id", "label", "value", "unit", "source_url", "editable", "note"}, set(r))
            self.assertTrue(r["editable"] and r["label"] and r["note"], r["id"])
        got = {r["id"]: (r["value"], r["origin"]) for r in rows}
        self.assertEqual(got["drink_price"], (6.25, "run"))
        self.assertEqual((got["open_hours_per_day"], got["days_open_per_week"]), ((10.0, "run"), (7, "run")))
        self.assertEqual((got["staff_per_shift"], got["late_extra_hours_per_day"]), ((2, "assumption"), (2, "assumption")))
        self.assertEqual(money.money_check(rows)["status"], "add_rent")                 # the defaults alone never give a daily number

    def test_the_wage_is_the_calendar_entry_in_plays(self):
        event = next(e for e in plays.LOCAL_CALENDAR if e["id"] == money.WAGE["calendar_id"])
        self.assertIn(f"${money.WAGE['value']:.2f}", event["name"])                    # 22.14 lives in one place: keep them in step
        row = next(r for r in money.default_inputs(None, None) if r["id"] == "hourly_wage")
        self.assertEqual((row["value"], row["origin"], row["source_url"]), (22.14, "law", event["source_url"]))
        self.assertEqual((event["start"], row["note"]), ("2027-01-01", "Seattle's minimum wage from Jan 1, 2027."))

    def test_typical_week_from_posted_hours(self):
        shops = [
            {"name": "A", "hours_week": {d: "11 AM–10 PM" for d in extras.DAYS}},                       # 11 hours, 7 days
            {"name": "B", "hours_week": {**{d: "12–9:30 PM" for d in extras.DAYS}, "monday": "Closed"}},     # 9.5 hours, 6 days
            {"name": "C", "hours_week": {d: "11 AM–12 AM" for d in extras.DAYS}},                       # 13 hours, 7 days
            {"name": "D", "hours_week": {"monday": "11 AM–10 PM"}},                                             # six days unknown: left out
            {"name": "E"},
        ]
        self.assertEqual(extras.typical_week(shops),
                         {"shops": 3, "hours_per_day": 11.0, "days_per_week": 7, "weeknight_close": "10 PM", "source": "posted hours"})
        self.assertIsNone(extras.typical_week(shops[3:]))
        self.assertEqual(extras.open_spans("11 AM–3 PM, 5–9:30 PM"), [(660, 900), (1020, 1290)])
        self.assertEqual((extras.open_spans("Closed"), extras.open_spans("Open 24 hours"), extras.open_spans("by appointment")),
                         ([], [(0, 1440)], None))


class ParityTest(unittest.TestCase):
    """The same five input sets through money.py and web/lib/money.ts."""

    def test_python_matches_the_five_saved_cases(self):
        saved = cases()
        self.assertEqual(len(saved), 5)
        self.assertEqual({c["expected"]["status"] for c in saved}, {"ok", "add_rent", "no_margin", "missing_inputs"})
        for c in saved:
            self.assertEqual(money.money_check(c["inputs"]), c["expected"], c["name"])
        hand = next(c for c in saved if c["name"] == "round_numbers_hand_checked")
        self.assertEqual(hand["inputs"], ROUND)                        # the case worked by hand above is one of the five

    def test_typescript_matches_python_to_the_cent(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node is not installed")
        version = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=30).stdout.strip().lstrip("v")
        if tuple(int(x) for x in version.split(".")[:2]) < (22, 6):
            self.skipTest(f"Node {version} cannot load a .ts file as is (needs 22.6 or later)")
        run = subprocess.run([node, "--experimental-strip-types", "--no-warnings", CHECK_SCRIPT, "--print"],
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr)
        theirs = {r["name"]: r["outputs"] for r in json.loads(run.stdout)}
        self.assertEqual(len(theirs), 5)
        for c in cases():
            ours = json.loads(json.dumps(money.money_check(c["inputs"])))
            self.assertEqual(theirs[c["name"]], ours, c["name"])        # exact: every dollar figure to the cent, every drink count


class PureTest(unittest.TestCase):
    def test_money_needs_no_network(self):
        boom = AssertionError("the money check reached the network")
        with mock.patch.object(socket, "socket", side_effect=boom), \
                mock.patch.object(socket, "create_connection", side_effect=boom), \
                mock.patch.object(socket, "getaddrinfo", side_effect=boom):
            rows = money.default_inputs(6.25, {"shops": 19, "hours_per_day": 10.0, "days_per_week": 7})
            out = money.money_check(rows)
        self.assertEqual((out["status"], out["margin_per_drink"], out["late_hour_break_even_drinks"]), ("add_rent", 5.06, 10))        # 6.25 - 1.00 - 0.1875 = 5.0625; 48.708 / 5.0625 = 9.6

    def test_money_imports_nothing_that_calls_out(self):
        allowed = {"money.py": {"__future__", "math", "datetime", "urllib", "json", "plays"}, "plays.py": {"__future__", "datetime"}}
        for name, ok in allowed.items():
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                tree = ast.parse(f.read())
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported |= {a.name for a in node.names}
                elif isinstance(node, ast.ImportFrom):
                    imported.add(node.module or "")
            self.assertEqual({m.split(".")[0] for m in imported} - ok, set(), name)
            self.assertNotIn("urllib.request", imported, name)           # urllib.parse only: it splits a link, it never opens one


if __name__ == "__main__":
    unittest.main()
