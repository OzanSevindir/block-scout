"""stakes.py: what a complaint costs in stars, on made-up reviews where the true answer is known.

Run: python -m unittest discover -s tests -v
Standard library only, no network. The three tests asked for:
  - a theme that truly costs 2 stars is recovered within its range;
  - shop fixed effects remove a shop-quality confound;
  - themes with fewer than 10 mentions are withheld.
"""
from __future__ import annotations

import ast
import os
import random
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]

import analyze  # noqa: E402
import plays  # noqa: E402
import settings  # noqa: E402
import stakes  # noqa: E402
from test_analyze import TODAY, fixture, profile, shop  # noqa: E402


def row(shop_name, stars, complained=(), praised=(), source="google", themes=("slow", "decor")):
    return {"shop": shop_name, "source": source, "date": "2026-06-01", "stars": float(stars),
            "complained": {t: t in complained for t in themes}, "praised": {t: t in praised for t in themes}}


def lost(est, theme):
    """Stars lost with a complaint, as (value, low, high)."""
    c = est["columns"][("complained", theme)]
    return -c["value"], -c["high"], -c["low"]


def made_up(seed: int, true_cost: float = 2.0, shops: int = 6, per_shop: int = 50, rate: float = 0.15) -> list[dict]:
    """Reviews for shops of different quality, at about the size of a real run. A "slow" complaint truly costs
    `true_cost` stars; a "decor" complaint costs nothing. Star noise is about as wide as in real reviews."""
    rng = random.Random(seed)
    table = []
    for i in range(shops):
        base = 4.0 + 0.1 * i
        for _ in range(per_shop):
            slow, decor = rng.random() < rate, rng.random() < rate
            stars = base - (true_cost if slow else 0.0) + rng.choice((-1.0, -0.5, 0.0, 0.0, 0.5, 1.0))
            table.append(row(f"Shop {i}", stars, [t for t, on in (("slow", slow), ("decor", decor)) if on]))
    return table


class RecoveryTest(unittest.TestCase):
    """Six shops of different quality. A "slow" complaint truly costs 2 stars; a "decor" complaint costs nothing.
    A 90% range is built to miss now and then: of made-up sets 1 to 8, the ranges of sets 1 and 7 miss the true
    2.0 by a hair. Set 4 is the worked example here; the coverage test below is the check that does not lean
    on which set was picked."""

    @classmethod
    def setUpClass(cls):
        cls.table = made_up(seed=4)
        cls.est = stakes.estimate(cls.table, ["slow", "decor"])

    def test_a_theme_that_costs_two_stars_is_recovered_within_its_range(self):
        value, low, high = lost(self.est, "slow")
        self.assertLessEqual(low, 2.0)
        self.assertGreaterEqual(high, 2.0)
        self.assertAlmostEqual(value, 2.0, delta=0.25)
        self.assertLess(high - low, 0.8)
        for seed in range(1, 9):                     # every set lands near 2 stars, whether or not its range holds it
            self.assertAlmostEqual(lost(stakes.estimate(made_up(seed), ["slow", "decor"], draws=0), "slow")[0], 2.0, delta=0.25)

    def test_the_range_holds_the_truth_about_nine_times_in_ten(self):
        # not one lucky seed: 60 made-up sets, each with its own range (200 resamples to keep the test quick)
        hits = 0
        for seed in range(100, 160):
            _, low, high = lost(stakes.estimate(made_up(seed), ["slow", "decor"], draws=200, seed=seed), "slow")
            hits += low <= 2.0 <= high
        self.assertGreaterEqual(hits, 48)            # 80% or better; a 90% range from a bootstrap runs a little short
        self.assertLessEqual(hits, 59)               # and it is not simply too wide to miss

    def test_a_theme_that_costs_nothing_has_a_range_around_zero(self):
        value, low, high = lost(self.est, "decor")
        self.assertLessEqual(low, 0.0)
        self.assertGreaterEqual(high, 0.0)
        self.assertAlmostEqual(value, 0.0, delta=0.15)

    def test_the_seed_makes_it_repeatable(self):
        again = stakes.estimate(self.table, ["slow", "decor"])
        self.assertEqual(again, self.est)
        other = stakes.estimate(self.table, ["slow", "decor"], seed=5)
        self.assertEqual(lost(other, "slow")[0], lost(self.est, "slow")[0])           # the point estimate has no randomness
        self.assertNotEqual(lost(other, "slow")[1:], lost(self.est, "slow")[1:])      # the range comes from the resamples
        self.assertEqual((self.est["resamples"], self.est["tagged_reviews"], self.est["shops"]), (1000, 300, 6))

    def test_ridge_pulls_a_rare_flag_toward_zero(self):
        table = self.table + [row("Shop 0", 1.0, ["rare"], themes=("slow", "decor", "rare"))]
        for r in self.table:
            r["complained"].setdefault("rare", False)
            r["praised"].setdefault("rare", False)
        themes = ["slow", "decor", "rare"]
        loose = lost(stakes.estimate(table, themes, ridge=0.001, draws=0), "rare")[0]
        firm = lost(stakes.estimate(table, themes, ridge=5.0, draws=0), "rare")[0]
        self.assertGreater(loose, 2.5)                            # one 1-star review, taken at face value
        self.assertLess(firm, 1.0)                                # a single review is not allowed to say that much
        for r in self.table:
            del r["complained"]["rare"], r["praised"]["rare"]


class FixedEffectsTest(unittest.TestCase):
    """A good shop and a bad shop. "decor" complaints pile up at the bad shop, but cost nothing in either."""

    @classmethod
    def setUpClass(cls):
        rng = random.Random(3)
        cls.table = []
        for name, base, rate in (("Good", 4.75, 0.05), ("Bad", 2.5, 0.6)):
            for _ in range(150):
                decor = rng.random() < rate
                cls.table.append(row(name, base + rng.choice((-0.25, 0.0, 0.25)), ["decor"] if decor else []))

    def test_without_shop_effects_the_bad_shop_is_blamed_on_the_theme(self):
        naive = lost(stakes.estimate(self.table, ["decor"], fixed_effects=False), "decor")
        self.assertGreater(naive[0], 1.0)                         # looks like decor costs over a star
        self.assertGreater(naive[1], 0.8)                         # and the range is nowhere near zero

    def test_shop_fixed_effects_remove_the_confound(self):
        value, low, high = lost(stakes.estimate(self.table, ["decor"]), "decor")
        self.assertAlmostEqual(value, 0.0, delta=0.1)
        self.assertLessEqual(low, 0.0)
        self.assertGreaterEqual(high, 0.0)

    def test_the_source_term_takes_up_a_google_yelp_difference(self):
        rng = random.Random(8)
        table = []
        for name in ("P", "Q"):
            for _ in range(150):
                yelp, decor = rng.random() < 0.5, rng.random() < 0.3
                stars = 4.5 - (0.5 if yelp else 0.0) - (1.0 if decor else 0.0) + rng.choice((-0.25, 0.0, 0.25))
                table.append(row(name, stars, ["decor"] if decor else [], source="yelp" if yelp else "google"))
        est = stakes.estimate(table, ["decor"])
        self.assertAlmostEqual(est["columns"][("source", "yelp")]["value"], -0.5, delta=0.1)
        self.assertAlmostEqual(lost(est, "decor")[0], 1.0, delta=0.1)
        self.assertEqual(est["baseline_source"], "google")


class WithheldTest(unittest.TestCase):
    """Through the whole path: profiles in, groups out."""

    def profiles(self, rare_complaints: int):
        place = shop("One", 47.66, -122.313, 4.4, 300)
        rows = [(30 + i, 5, ["taste"], [], []) for i in range(30)] + [(40 + i, 2, [], ["taste"], []) for i in range(12)]
        rows += [(50 + i, 1, [], ["wait time"], []) for i in range(rare_complaints)]
        return [profile(place, rows)]

    def test_under_ten_mentions_is_not_enough_data(self):
        out = stakes.stars_at_stake(self.profiles(9), ["taste", "wait time"], {"taste": (1, 1), "wait time": (1, 1)})
        by = {t["theme"]: t for t in out["themes"]}
        self.assertEqual((by["wait time"]["complaints"], by["wait time"]["stars_lost"], by["wait time"]["group"]),
                         (9, None, "Not enough data"))
        self.assertIsNone(by["wait time"]["stars_lost_range_90"])
        self.assertIsNone(by["wait time"]["sensitivity"])
        self.assertIsNone(by["wait time"]["praise_lift"])           # nobody praised it: no lift either
        self.assertEqual(out["groups"]["Not enough data"], ["wait time"])
        self.assertIsNotNone(by["taste"]["stars_lost"])             # 12 complaints: reported
        self.assertIsNotNone(by["taste"]["praise_lift"])            # 30 praise mentions: reported

    def test_ten_mentions_is_enough(self):
        out = stakes.stars_at_stake(self.profiles(10), ["taste", "wait time"], {"taste": (1, 1), "wait time": (1, 1)})
        wait = next(t for t in out["themes"] if t["theme"] == "wait time")
        self.assertEqual(wait["complaints"], 10)
        self.assertGreater(wait["stars_lost"], 1.0)
        self.assertEqual(out["settings"]["min_mentions"], 10)
        with mock.patch.object(settings, "STAKE_MIN_MENTIONS", 20):
            out = stakes.stars_at_stake(self.profiles(10), ["taste", "wait time"], {})
        self.assertEqual({t["theme"]: t["stars_lost"] is None for t in out["themes"]}, {"taste": True, "wait time": True})


class GroupsTest(unittest.TestCase):
    def test_the_three_groups(self):
        self.assertEqual(stakes.group_of(0.5, 2 / 6), "Fix first")          # 2 of 6 read shops is a gap of 0.33
        self.assertEqual(stakes.group_of(1.2, 0.5), "Fix first")
        self.assertEqual(stakes.group_of(0.5, 1 / 6), "Must match")
        self.assertEqual(stakes.group_of(1.3, 0.0), "Must match")
        self.assertEqual(stakes.group_of(0.49, 1.0), "Low stakes")
        self.assertEqual(stakes.group_of(-0.1, 1.0), "Low stakes")
        self.assertEqual(stakes.group_of(None, 1.0), "Not enough data")

    def test_thresholds_live_in_settings(self):
        self.assertEqual((settings.STAKE_MIN_STARS, settings.GAP_MIN_SHARE, settings.SENSITIVITY_STEP), (0.5, 0.33, 0.1))
        with mock.patch.object(settings, "STAKE_MIN_STARS", 0.3):
            self.assertEqual(stakes.group_of(0.35, 0.4), "Fix first")
        with mock.patch.object(settings, "GAP_MIN_SHARE", 0.5):
            self.assertEqual(stakes.group_of(1.2, 2 / 6), "Must match")

    def test_sensitivity_names_the_threshold_that_would_change_the_group(self):
        steady = stakes.sensitivity(1.3, 0.0)                               # far from both lines
        self.assertEqual(steady, {"stable": True, "changes": {}})
        near_gap = stakes.sensitivity(1.1, 2 / 6)                           # a gap threshold of 0.43 would exclude it
        self.assertEqual(near_gap, {"stable": False, "changes": {"gap threshold 0.43": "Must match"}})
        near_stars = stakes.sensitivity(0.55, 0.5)
        self.assertEqual(near_stars["changes"], {"stars threshold 0.6": "Low stakes"})
        self.assertEqual(stakes.sensitivity(0.45, 0.1)["changes"], {"stars threshold 0.4": "Must match"})


class ReviewTableTest(unittest.TestCase):
    def setUp(self):
        self.run = fixture()
        self.profiles = self.run["stages"]["profiles"]["data"]

    def test_one_row_per_tagged_review_not_only_the_window(self):
        table = stakes.review_table(self.profiles, ["taste", "wait time"])
        self.assertEqual(len(table), 76)                                    # the window holds 56 of them
        self.assertEqual(set(table[0]), {"shop", "source", "date", "stars", "complained", "praised"})
        self.assertEqual({r["shop"] for r in table}, {"Big", "Small"})
        old = [r for r in table if r["date"] < "2025-12-12"]
        self.assertGreaterEqual(len(old), 20)
        first = table[0]
        self.assertEqual((first["stars"], first["complained"], first["praised"]),
                         (5.0, {"taste": False, "wait time": False}, {"taste": True, "wait time": False}))
        self.profiles[0]["analysis"]["review_tags"][0]["rating"] = None      # no stars, no row
        self.assertEqual(len(stakes.review_table(self.profiles, ["taste"])), 75)

    def test_signals_carry_the_groups_and_no_opportunity_score(self):
        sig = analyze.analyze(self.run)
        self.assertNotIn("opportunities", sig)
        at_stake = sig["stars_at_stake"]
        self.assertEqual((at_stake["tagged_reviews"], at_stake["shops"]), (76, 2))
        self.assertNotIn("table", at_stake)
        taste = next(t for t in at_stake["themes"] if t["theme"] == "taste")
        self.assertEqual(taste["complaints"], 42)
        self.assertGreater(taste["stars_lost"], 1.0)                        # 5-star praise against 1 and 2-star complaints
        self.assertEqual(taste["gap"], {"shops_with_repeat_complaints": 1, "shops_read": 2, "share": 0.5})   # from the window
        self.assertEqual((taste["group"], taste["level"]), ("Fix first", analyze.how_sure(42, taste["shops_agreeing"])))
        self.assertEqual(at_stake["groups"]["Not enough data"], ["wait time"])
        claim = next(c for c in sig["claims"] if c["id"] == "stake:taste")
        self.assertEqual((claim["n"], claim["stars_lost"], claim["group"]), (42, taste["stars_lost"], "Fix first"))
        self.assertEqual(sig["today"], TODAY.isoformat())

    def test_priorities_fix_first_then_supply_gaps_then_must_match(self):
        sig = analyze.analyze(self.run)
        ids = [p["id"] for p in analyze.priorities(sig)]
        self.assertEqual(ids, ["theme:taste", "hours:late_night"])          # no shop in the fixture is open past 10 PM
        gap = sig["supply_gaps"][0]
        self.assertEqual((gap["shops_open"], gap["shops"], gap["source"]), (0, 4, "posted hours"))
        with mock.patch.object(settings, "GAP_MIN_SHARE", 0.9):             # a stricter gap: taste becomes Must match
            sig = analyze.analyze(self.run)
        self.assertEqual([(p["id"], p["group"]) for p in analyze.priorities(sig)],
                         [("hours:late_night", "Supply gap"), ("theme:taste", "Must match")])
        old = {"opportunities": [{"id": "theme:taste", "label": "taste", "demand": 9, "failing_share": 0.5, "score": 4.5, "evidence": "x"}]}
        self.assertEqual(analyze.priorities(old)[0]["score"], 4.5)          # signals scored before E2 still read

    def test_the_fix_play_fires_on_the_fix_first_group(self):
        sig = analyze.analyze(self.run)
        play = next(p for p in plays.evaluate(sig, []) if p["id"] == 4)
        self.assertTrue(play["fires"])
        self.assertIn("Fix first: taste", play["evidence"])
        with mock.patch.object(settings, "STAKE_MIN_STARS", 9.0):
            play = next(p for p in plays.evaluate(analyze.analyze(self.run), []) if p["id"] == 4)
        self.assertFalse(play["fires"])
        self.assertIsNone(next(p for p in plays.evaluate({}, []) if p["id"] == 4)["fires"])   # no stars at stake: undecided


class PureTest(unittest.TestCase):
    def test_stakes_and_settings_import_nothing_that_calls_out(self):
        allowed = {"stakes.py": {"__future__", "random", "datetime", "settings"}, "settings.py": {"__future__"}}
        for name, ok in allowed.items():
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
