"""The facts table and the check menu, on the small analyze fixture. No network.

Run: python -m unittest discover -s tests -v
"""
from __future__ import annotations

import ast
import copy
import os
import socket
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]

import analyze  # noqa: E402
import checks  # noqa: E402
import facts  # noqa: E402
import plays  # noqa: E402
from test_analyze import TODAY, fixture  # noqa: E402

FIELDS = {"id", "value", "unit", "n", "how_sure", "source", "as_of", "text", "label", "about", "role", "range"}


def scored() -> dict:
    run = fixture()
    sig = analyze.analyze(run, TODAY)
    analyze.annotate(run, sig)
    run["stages"]["signals"] = {"source": "Python", "data": sig}
    run["stages"]["plays"] = {"source": "Python", "data": plays.evaluate(sig, [])}
    return run


class FactsTableTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = scored()
        cls.sig = cls.saved["stages"]["signals"]["data"]
        cls.table = facts.build(cls.saved)
        cls.by = facts.by_id(cls.table)

    def test_every_fact_has_the_seven_fields_an_id_and_a_text(self):
        self.assertGreater(len(self.table), 40)
        self.assertEqual(len(self.by), len(self.table))                      # ids are unique
        for x in self.table:
            self.assertEqual(set(x), FIELDS, x["id"])
            self.assertRegex(x["id"], r"^[a-z0-9_]+$")                       # a fact id is a slot name
            self.assertTrue(x["text"] and x["label"] and x["source"], x["id"])
            self.assertIn(x["how_sure"], facts.LEVELS, x["id"])
            self.assertEqual(x["as_of"], TODAY.isoformat())
        self.assertEqual(facts.slots(self.table), {x["id"]: x["text"] for x in self.table})

    def test_facts_come_from_the_signals(self):
        universe = [p for p in self.saved["stages"]["competitors"]["data"]["universe"] if p.get("in_area", True)]
        self.assertEqual(self.by["shops_in_area"]["value"], len(universe))
        self.assertEqual(self.by["shops_in_area"]["value"], self.sig["universe_size"])
        self.assertEqual(self.by["reviews_counted"]["value"], self.sig["review_basis"]["text_reviews"])
        late, reporting, _ = facts.weeknights_late(self.sig)
        self.assertEqual((self.by["late_weeknight"]["value"], self.by["hours_shops"]["value"]), (late, reporting))
        self.assertEqual(self.by["late_hour"]["text"], "10 PM")
        for theme, tt in self.sig["theme_totals"].items():
            t = facts.slug(facts.SHORT.get(theme, theme))
            if tt.get("complaint_rate") is not None:
                x = self.by[f"{t}_complaint_share_of_reviews"]
                self.assertEqual(x["text"], f"{facts.per_100(tt['complaint_rate'])} of every 100")       # a share is a whole phrase
                self.assertEqual(x["unit"], "share")
        claims = {c["id"]: c for c in self.sig["claims"]}
        for x in facts.who(self.sig, 0):
            self.assertEqual(self.by[f"who_{facts.slug(x['segment'])}_share"]["how_sure"], claims[f"who:{x['segment']}"]["level"])

    def test_how_sure_follows_the_claims_and_counts_of_everything_are_strong(self):
        claims = {c["id"]: c for c in self.sig["claims"]}
        for theme in self.sig["theme_totals"]:
            t = facts.slug(facts.SHORT.get(theme, theme))
            if f"{t}_complaint_shops" in self.by and f"theme:{theme}" in claims:
                self.assertEqual(self.by[f"{t}_complaint_shops"]["how_sure"], claims[f"theme:{theme}"]["level"], theme)
        for fid in ("shops_listed", "shops_read", "reviews_read", "late_hour", "day_1"):
            self.assertEqual(self.by[fid]["how_sure"], "Strong", fid)
        weak = facts.weak_ids(self.table)
        self.assertEqual(weak, {x["id"] for x in self.table if x["how_sure"] == "Thin"})
        self.assertTrue(weak, "the small fixture should have thin facts")

    def test_the_price_and_money_facts_wait_for_the_strategy(self):
        self.assertNotIn("our_price", self.by)
        self.assertNotIn("drink_margin", self.by)                            # no price, no margin: never a guess
        run = copy.deepcopy(self.saved)
        run["stages"]["signals"]["data"]["price_ladder"] = {
            "median": 6.0, "entries": [{"name": n, "price": p, "url": "https://example.com/menu"} for n, p in (("A", 5.5), ("B", 6.0), ("C", 6.5))]}
        run["stages"]["strategy"] = {"source": "Claude", "data": {"recommended_price": {"item": "milk tea", "price": 5.75}}}
        by = facts.by_id(facts.build(run))
        self.assertEqual((by["our_price"]["text"], by["typical_price"]["text"], by["our_price"]["n"]), ("$5.75", "$6.00", 3))
        price_claim = next((c for c in run["stages"]["signals"]["data"]["claims"] if c["id"] == "price"), None)
        self.assertEqual(by["our_price"]["how_sure"], price_claim["level"] if price_claim else "Fair")       # the signals' own claim decides
        run["stages"]["signals"]["data"]["claims"] = [c for c in run["stages"]["signals"]["data"]["claims"] if c["id"] != "price"]
        self.assertEqual(facts.by_id(facts.build(run))["our_price"]["how_sure"], "Fair")                    # no claim: three posted prices are Fair
        self.assertIn("drink_margin", by)

    def test_extra_facts_are_appended_once(self):
        extra = [{"id": "said_study_any", "value": 4, "unit": "reviews", "n": 40, "how_sure": "Thin", "source": "s", "as_of": "d",
                  "text": "4", "label": "l"}, {**self.by["shops_in_area"], "text": "999"}]
        table = facts.build(self.saved, extra)
        self.assertEqual(len(table), len(self.table) + 1)
        self.assertEqual(facts.by_id(table)["shops_in_area"]["text"], self.by["shops_in_area"]["text"])     # the table's own fact wins
        self.assertEqual(table[-1]["id"], "said_study_any")

    def test_brief_is_what_claude_is_shown(self):
        row = facts.brief(self.table)[0]
        self.assertEqual(set(row), {"id", "is", "reads", "n", "how_sure", "about", "role", "local"})
        effects = [r for r in facts.brief(self.table) if "range" in r]
        self.assertTrue(effects)
        for r in effects:                                                    # an effect is shown with its range and what the range allows
            self.assertEqual(set(r["range"]), {"low", "high", "clear_of_zero", "upper_end_under_must_match"})
            self.assertEqual(r["range"]["clear_of_zero"], r["range"]["low"] > 0)
            self.assertEqual(r["range"]["upper_end_under_must_match"], r["range"]["high"] < 0.5)
            self.assertFalse(r["local"])                                     # an effect is how reviews work, not a local fact

    def test_which_facts_are_about_this_area_in_particular(self):
        local = {x["id"] for x in self.table if facts.is_local(x)}
        for fid in ("late_weeknight", "late_weekend", "popular_shops", "typical_stars"):
            self.assertIn(fid, local)                                        # what shops here offer, lack or charge
        for fid in ("reply_share", "hours_shops", "shops_in_area", "reviews_read", "day_1"):
            self.assertNotIn(fid, local)                                     # a habit that works anywhere; totals; the week
        for x in self.table:
            if x["range"] or x["about"] in facts.GENERAL_TOPICS or x["role"] == "context":
                self.assertFalse(facts.is_local(x), x["id"])
            if x["id"].endswith(("_complaint_shops", "_complaint_share_of_reviews")):
                self.assertTrue(facts.is_local(x), x["id"])                  # how shops here do on a topic
        self.assertTrue(facts.under_must_match({"range": {"low": -0.1, "high": 0.3}}))
        self.assertFalse(facts.under_must_match({"range": {"low": -0.1, "high": 0.5}}))    # half a star is the Must match line
        self.assertIsNone(facts.under_must_match({"range": None}))

    def test_every_fact_is_evidence_or_context(self):
        for x in self.table:
            self.assertIn(x["role"], facts.ROLES, x["id"])
        context = {x["id"] for x in self.table if not facts.is_evidence(x)}
        # totals and denominators frame a number; they prove nothing by themselves
        for fid in ("shops_in_area", "shops_listed", "shops_read", "reviews_read", "reviews_counted", "hours_shops", "late_hour", "day_1"):
            self.assertIn(fid, context)
        for fid in ("late_weeknight", "late_weekend", "popular_shops", "typical_stars", "reply_share"):
            self.assertNotIn(fid, context)
        for x in self.table:
            if x["id"].endswith(("_stars_lost", "_praise_lift", "_complaint_shops", "_share_of_reviews")):
                self.assertTrue(facts.is_evidence(x), x["id"])
            if x["id"].endswith("_complaints") or (x["id"].endswith("_shops") and x["about"].startswith("theme:") and "_complaint_" not in x["id"] and "_praise_" not in x["id"]):
                self.assertFalse(facts.is_evidence(x), x["id"])              # the n behind an estimate, the shops with data
        self.assertTrue(facts.is_evidence({"id": "an_older_fact_with_no_role"}))          # a fact saved before roles: evidence

    def test_only_an_effect_has_a_range(self):
        for x in self.table:
            is_effect = x["id"].endswith(("_stars_lost", "_stars_lost_low", "_stars_lost_high", "_praise_lift"))
            self.assertEqual(x["range"] is not None, is_effect, x["id"])
            self.assertEqual(facts.clear_of_zero(x), None if not is_effect else x["range"]["low"] > 0, x["id"])
        self.assertIsNone(facts.effect_range({"low": None, "high": 1.0}))
        self.assertTrue(facts.clear_of_zero({"range": {"low": 0.1, "high": 0.9}}))
        self.assertFalse(facts.clear_of_zero({"range": {"low": 0.0, "high": 0.9}}))       # reaching zero is not clear of it
        self.assertFalse(facts.clear_of_zero({"range": {"low": -0.4, "high": 1.6}}))

    def test_a_license_count_is_thin_evidence_about_rivals(self):
        rows = [{"trade_name": "THE ALLEY UW", "on_maps": True}, {"trade_name": "MINA'S MATCHA", "on_maps": False},
                {"trade_name": "MOKA & CO", "on_maps": False}, {"trade_name": "MUDDY WATERS", "on_maps": False}]
        got = {x["id"]: x for x in facts.license_facts(rows, "new_licenses", "in the last 18 months", "Seattle open data")}
        self.assertEqual({k: (v["value"], v["how_sure"]) for k, v in got.items()},
                         {"new_licenses": (4, "Thin"), "new_licenses_tea": (2, "Thin"), "new_licenses_on_map": (1, "Fair")})
        for x in got.values():                                               # the caveat travels with every one of them
            self.assertIn("coffee and juice bars included", x["source"])
            self.assertIn("a chain's new location may not get a new license", x["source"])

    def test_every_fact_has_a_topic(self):
        self.assertEqual(self.by["late_weeknight"]["about"], "hours:late_night")
        self.assertEqual(self.by["shops_in_area"]["about"], "crowd")
        self.assertEqual(self.by["reviews_read"]["about"], "reading")
        for theme in self.sig["theme_totals"]:
            t = facts.slug(facts.SHORT.get(theme, theme))
            self.assertEqual(self.by[f"{t}_complaint_shops"]["about"], f"theme:{theme}")
            if f"{t}_praise_shops" in self.by:
                self.assertEqual(self.by[f"{t}_praise_shops"]["about"], f"love:{theme}")
        self.assertTrue(all(x["about"] for x in self.table))

    def test_a_planned_price_stands_in_until_the_strategy_sets_one(self):
        run = copy.deepcopy(self.saved)
        run["stages"]["signals"]["data"]["price_ladder"] = {
            "median": 6.0, "entries": [{"name": n, "price": p, "url": "https://example.com/menu", "compared": c}
                                       for n, p, c in (("A", 4.5, False), ("B", 6.0, True), ("C", 6.0, True))]}
        self.assertNotIn("our_price", facts.by_id(facts.build(run)))
        by = facts.by_id(facts.build(run, planned_price=6.0))
        self.assertEqual((by["our_price"]["text"], by["our_price"]["n"], by["our_price"]["about"]), ("$6.00", 2, "price"))   # only prices compared
        self.assertEqual(by["drink_margin"]["about"], "money")
        self.assertEqual(set(facts.MONEY_FACTS) - set(by), set())
        run["stages"]["strategy"] = {"source": "Claude", "data": {"recommended_price": {"price": 5.5}}}
        self.assertEqual(facts.by_id(facts.build(run, planned_price=6.0))["our_price"]["text"], "$5.50")    # the strategy's price wins once set

    def test_a_tiny_negative_never_reads_as_minus_zero(self):
        self.assertEqual([facts.one_place(x) for x in (-0.04, 0.04, -0.06, 1.25, 0)], ["0.0", "0.0", "-0.1", "1.2", "0.0"])


class CheckMenuTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = scored()
        cls.sig = cls.saved["stages"]["signals"]["data"]
        cls.theme = next(iter(cls.sig["theme_totals"]))

    def ask(self, name, **args):
        return checks.run_check(self.saved, {"check": name, **args})

    def test_the_menu_names_the_seven_checks(self):
        self.assertEqual(checks.CHECKS, ["busy_share", "late_check", "mentions", "stars_at_stake", "price_position",
                                         "new_arrivals", "calendar"])
        for m in checks.MENU:
            self.assertTrue(m["args"] and m["returns"])

    def test_every_check_returns_facts_with_ids_or_says_why_not(self):
        asked = [self.ask("late_check"), self.ask("mentions", theme=self.theme, sentiment="neg"),
                 self.ask("mentions", terms=["boba", "tea"], sentiment="any"), self.ask("calendar", days_ahead=30),
                 self.ask("busy_share", days=["friday"], from_hour=20, to_hour=23), self.ask("stars_at_stake", theme=self.theme),
                 self.ask("price_position", price=6.0), self.ask("new_arrivals", months=12)]
        for r in asked:
            self.assertEqual(set(r), {"check", "args", "facts", "note", "error"})
            self.assertTrue(bool(r["facts"]) != bool(r["error"]), r)              # facts, or a reason: never both, never neither
            for x in r["facts"]:
                self.assertEqual(set(x), FIELDS, x.get("id"))
                self.assertRegex(x["id"], r"^[a-z0-9_]+$")
        self.assertEqual([r["check"] for r in asked if not r["error"]][:4], ["late_check", "mentions", "mentions", "calendar"])

    def test_late_check_and_theme_mentions_reuse_the_tables_facts(self):
        table = facts.by_id(facts.build(self.saved))
        for r in (self.ask("late_check"), self.ask("mentions", theme=self.theme, sentiment="any")):
            for x in r["facts"]:
                self.assertEqual(x, table[x["id"]])                           # one number, one name, one value

    def test_a_word_search_counts_reviews_inside_the_window(self):
        r = self.ask("mentions", terms=["tea"], sentiment="any")
        hits, searched, shops = (x["value"] for x in r["facts"])
        self.assertEqual([x["id"] for x in r["facts"]], ["said_tea_any", "said_tea_any_of", "said_tea_any_shops"])
        self.assertEqual(searched, self.sig["review_basis"]["text_reviews"])
        self.assertTrue(0 <= hits <= searched and shops <= len(self.sig["review_basis"]["shops"]))
        self.assertEqual(r["facts"][0]["how_sure"], analyze.how_sure(hits, shops))
        low = self.ask("mentions", terms=["tea"], sentiment="neg")["facts"][0]["value"]
        high = self.ask("mentions", terms=["tea"], sentiment="pos")["facts"][0]["value"]
        self.assertLessEqual(low + high, hits)                                # 3-star reviews are neither
        self.assertEqual(self.ask("mentions", terms=["zzzzqq"], sentiment="any")["facts"][0]["value"], 0)
        again = self.ask("mentions", terms=["tea"], sentiment="any")
        self.assertEqual(again, r)                                            # the same question, the same ids and values

    def test_bad_arguments_come_back_as_errors_not_exceptions(self):
        for spec in ({"check": "nope"}, {"check": "busy_share", "days": ["monday"], "from_hour": 9, "to_hour": 5},
                     {"check": "busy_share", "days": ["someday"], "from_hour": 1, "to_hour": 2},
                     {"check": "mentions", "sentiment": "any"}, {"check": "mentions", "theme": "no such theme", "sentiment": "neg"},
                     {"check": "mentions", "terms": ["a"], "sentiment": "angry"}, {"check": "stars_at_stake", "theme": "nope"},
                     {"check": "price_position", "price": -1}, {"check": "new_arrivals", "months": 99},
                     {"check": "calendar", "days_ahead": 0}, None):
            r = checks.run_check(self.saved, spec)
            self.assertTrue(r["error"] and r["facts"] == [], spec)

    def test_calendar_lists_dated_events_only(self):
        r = self.ask("calendar", days_ahead=30)
        count = r["facts"][0]
        self.assertEqual(count["id"], "events_next_30d")
        dated = [e for e in self.sig["calendar_next_30d"] if not e.get("recurring_months")]
        self.assertEqual(count["value"], len(dated))
        self.assertTrue(all(x["how_sure"] == "Strong" for x in r["facts"]))


class PureTest(unittest.TestCase):
    def test_facts_and_checks_need_no_network(self):
        boom = AssertionError("the facts table reached the network")
        with mock.patch.object(socket, "socket", side_effect=boom), mock.patch.object(socket, "create_connection", side_effect=boom), \
                mock.patch.object(socket, "getaddrinfo", side_effect=boom):
            run = scored()
            table = facts.build(run)
            for name in checks.CHECKS:
                checks.run_check(run, {"check": name})
        self.assertTrue(table)

    def test_facts_and_checks_import_nothing_that_calls_out(self):
        allowed = {"facts.py": {"__future__", "math", "re", "datetime", "extras", "money", "settings"},
                   "checks.py": {"__future__", "re", "datetime", "analyze", "extras", "facts"}}
        self.assertTrue(all(x["about"] for name in checks.CHECKS for x in checks.run_check(scored(), {"check": name})["facts"]))
        for name, ok in allowed.items():                                      # the local modules are pure too (see their tests)
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                tree = ast.parse(f.read())
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported |= {a.name.split(".")[0] for a in node.names}
                elif isinstance(node, ast.ImportFrom):
                    imported.add((node.module or "").split(".")[0])
            self.assertEqual(imported - ok, set(), name)


if __name__ == "__main__":
    unittest.main()
