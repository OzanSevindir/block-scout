"""analyze.py on a small made-up run: the area's edge, balanced reviews, how sure, ranges, fluke odds.

Run: python -m unittest discover -s tests -v
Standard library only. No network: analyze(run) must work with every socket and HTTP entry point blocked,
and --rescore must keep Claude's saved stages untouched.
"""
from __future__ import annotations

import copy
import json
import os
import socket
import sys
import tempfile
import unittest
from datetime import date, timedelta
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import analyze  # noqa: E402

try:
    import block_scout  # noqa: E402
    ENGINE = True
except ImportError:  # anthropic / tavily / requests not installed
    ENGINE = False

TODAY = date(2026, 12, 12)
THEMES = ["taste", "wait time"]


def iso(days_ago: int) -> str:
    return (TODAY - timedelta(days=days_ago)).isoformat() + "T12:00:00Z"


def shop(name, lat, lng, rating, count, **kw):
    return {"name": name, "lat": lat, "lng": lng, "rating": rating, "review_count": count, "data_id": name,
            "hours_week": {d: "11 AM–9 PM" for d in analyze._DAYS}, **kw}


def profile(place, rows):
    """rows: (days_ago, rating, pos themes, neg themes, groups[, source])."""
    reviews, tags = [], []
    for i, row in enumerate(rows):
        days, rating, pos, neg, groups = row[:5]
        source = row[5] if len(row) > 5 else "google"
        rid = f"{place['name']}-{i}"
        reviews.append({"review_id": rid, "source": source, "rating": rating, "iso_date": iso(days),
                        "snippet": f"review {i}", "has_owner_response": i % 2 == 0})
        tags.append({"review_id": rid, "source": source, "rating": rating, "iso_date": iso(days), "pos": pos, "neg": neg,
                     "segments": groups, "quotes": {**{f"pos:{t}": f"good {t} {i}" for t in pos},
                                                    **{f"neg:{t}": f"bad {t} {i}" for t in neg}}})
    seg = {}
    for t in tags:
        for g in t["segments"]:
            seg[g] = seg.get(g, 0) + 1
    return {"place": place, "reviews": reviews, "stats": {"owner_response_rate": 0.5},
            "analysis": {"reviews_analyzed": len(tags), "review_tags": tags, "pros": [], "cons": [], "wishes": [],
                         "segments": [{"segment": g, "count": n} for g, n in seg.items()]},
            "menu": {"benchmark_price": 6.0, "benchmark_item": "milk tea", "source_urls": ["https://a.example/menu"],
                     "notable_options": ["oat milk"]}}


def fixture() -> dict:
    """Four shops around one corner and one 3 miles north. Two are read:
    Big has 40 reviews in the last year and 10 taste complaints (25%); Small has 16 in two years and 12 (75%)."""
    big = shop("Big", 47.6600, -122.3130, 4.5, 900)
    small = shop("Small", 47.6605, -122.3135, 4.0, 60)
    universe = [big, small, shop("Third", 47.6610, -122.3140, 4.2, 300), shop("Fourth", 47.6603, -122.3128, 4.9, 6),
                shop("Far", 47.7040, -122.3130, 4.8, 500)]
    big_rows = [(40 + i * 8, 5, ["taste"], [], ["regulars"]) for i in range(30)]
    big_rows += [(45 + i * 8, 2, [], ["taste"], []) for i in range(10)]
    big_rows += [(500 + i, 1, [], ["taste"], ["students"]) for i in range(20)]          # older than a year: raw only
    # Small: 13 text reviews in the last 12 months (under 15), 16 in the last 24
    small_rows = [(35 + i * 40, 2, [], ["taste"], []) for i in range(12)] + [(50 + i * 60, 5, ["taste"], [], ["regulars"]) for i in range(4)]
    return {"concept": "bubble tea", "area": "Testville", "as_of": TODAY.isoformat(), "themes": THEMES,
            "stages": {"competitors": {"source": "test", "data": {"universe": universe, "coming_soon": [], "trends": []}},
                       "profiles": {"source": "test", "data": [profile(big, big_rows), profile(small, small_rows)]}}}


class AreaEdgeTest(unittest.TestCase):
    def setUp(self):
        self.run = fixture()
        self.sig = analyze.analyze(self.run)

    def test_radius_filter(self):
        area = self.sig["area"]
        self.assertEqual((area["shops_listed"], area["shops_in_area"], area["radius_miles"]), (5, 4, 1.0))
        self.assertEqual([n["name"] for n in area["also_nearby"]], ["Far"])
        self.assertGreater(area["also_nearby"][0]["distance_miles"], 2.5)
        self.assertEqual(self.sig["universe_size"], 4)
        self.assertNotIn("Far", [n for names in self.sig["quadrants"].values() for n in names])
        self.assertEqual(self.sig["hours_gap"]["per_day"]["monday"]["shops_reporting"], 4)
        far = next(s for s in self.sig["shops"] if s["name"] == "Far")
        self.assertEqual((far["in_area"], far["quadrant"], far["shrunk_rating"]), (False, None, None))

    def test_center_is_the_median_of_every_listed_shop(self):
        center = self.sig["area"]["center"]
        self.assertEqual((center["lat"], center["lng"]), (47.6605, -122.3130))     # the far shop counts toward the center
        for s in self.sig["shops"]:
            self.assertIsNotNone(s["distance_miles"])

    def test_radius_can_be_widened(self):
        wide = analyze.analyze(self.run, radius=5.0)
        self.assertEqual((wide["universe_size"], wide["area"]["also_nearby"]), (5, []))
        with mock.patch.dict(os.environ, {"AREA_RADIUS_MI": "5"}):
            self.assertEqual(analyze.analyze(self.run)["universe_size"], 5)

    def test_a_shop_with_no_coordinates_stays_in(self):
        run = fixture()
        run["stages"]["competitors"]["data"]["universe"].append({"name": "Yelp only", "lat": None, "lng": None,
                                                                 "rating": None, "review_count": None})
        row = next(s for s in analyze.analyze(run)["shops"] if s["name"] == "Yelp only")
        self.assertEqual((row["in_area"], row["distance_miles"]), (True, None))

    def test_groups_use_the_shrunk_rating(self):
        # Fourth: 4.9 from 6 reviews is pulled most of the way to the area average (4.4)
        self.assertEqual(self.sig["area_average_rating"], 4.4)
        rows = {s["name"]: s for s in self.sig["shops"]}
        self.assertEqual(rows["Fourth"]["shrunk_rating"], analyze.shrunk_rating(4.9, 6, 4.4))
        self.assertLess(rows["Fourth"]["shrunk_rating"], 4.55)
        self.assertEqual(rows["Big"]["shrunk_rating"], 4.5)                       # 900 reviews barely move
        self.assertEqual(analyze.shrunk_rating(4.4, 575, 4.4), 4.4)               # no float noise at the median


class BalancedReviewsTest(unittest.TestCase):
    def setUp(self):
        self.sig = analyze.analyze(fixture())
        self.taste = self.sig["theme_totals"]["taste"]

    def test_window_and_source_mix_are_recorded(self):
        basis = {s["name"]: s for s in self.sig["review_basis"]["shops"]}
        self.assertEqual((basis["Big"]["window_months"], basis["Big"]["text_reviews"], basis["Big"]["text_reviews_fetched"]), (12, 40, 60))
        self.assertEqual(basis["Small"]["window_months"], 24)                     # 13 text reviews in 12 months: under 15
        self.assertEqual(basis["Small"]["text_reviews"], 16)
        self.assertEqual(basis["Big"]["by_source"], {"google": {"text_reviews": 40, "ratings": 40}})
        self.assertEqual((self.sig["review_basis"]["text_reviews"], self.sig["review_basis"]["text_reviews_raw"]), (56, 76))

    def test_each_shop_counts_equally(self):
        # Big 10 of 40 (25%), Small 12 of 16 (75%): the market share is their average, not 22 of 56
        self.assertEqual(self.taste["complaint_rate"], 0.5)
        self.assertEqual(self.taste["negative_share"], 0.5)
        self.assertNotEqual(self.taste["complaint_rate"], round(22 / 56, 4))
        self.assertEqual((self.taste["neg"], self.taste["mentions"]), (22, 56))   # windowed counts are still there

    def test_raw_totals_are_kept_and_labeled(self):
        self.assertEqual(self.taste["raw"], {"mentions": 76, "pos": 34, "neg": 42, "text_reviews": 76})
        row = next(c for c in self.sig["complaint_share"] if c["theme"] == "taste")
        self.assertEqual(row["raw"]["complaints"], 42)
        self.assertEqual(row["raw"]["complaint_rate_pooled"], round(42 / 76, 4))
        regulars = next(s for s in self.sig["segments"] if s["segment"] == "regulars")
        self.assertEqual(regulars["share"], round((30 / 40 + 4 / 16) / 2, 4))
        self.assertEqual(regulars["raw"], {"mentions": 34, "text_reviews": 76})
        students = next(s for s in self.sig["segments"] if s["segment"] == "students")
        self.assertEqual((students["mentions"], students["raw"]["mentions"]), (0, 20))    # all older than the window

    def test_effective_n_shrinks_when_shops_are_lopsided(self):
        self.assertEqual(analyze.effective_n([50, 50]), 100)
        self.assertLess(analyze.effective_n([40, 16]), 56)
        self.assertEqual(analyze.equal_weight([0.25, 0.75]), 0.5)

    def test_runs_without_per_review_groups_fall_back_to_raw_and_say_so(self):
        run = fixture()
        for p in run["stages"]["profiles"]["data"]:
            for t in p["analysis"]["review_tags"]:
                del t["segments"]
        basis = analyze.analyze(run)["review_basis"]["shops"]
        self.assertEqual({s["customer_groups_from"] for s in basis}, {"all fetched reviews"})


class HowSureTest(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(analyze.how_sure(100, 4), "Strong")
        self.assertEqual(analyze.how_sure(99, 4), "Fair")          # 4 shops, but under 100
        self.assertEqual(analyze.how_sure(500, 3), "Fair")         # plenty of reviews, only 3 shops
        self.assertEqual(analyze.how_sure(30, 0), "Fair")
        self.assertEqual(analyze.how_sure(5, 3), "Fair")
        self.assertEqual(analyze.how_sure(29, 2), "Thin")

    def test_every_claim_has_n_shops_and_a_level(self):
        sig = analyze.analyze(fixture())
        ids = {c["id"] for c in sig["claims"]}
        self.assertTrue({"theme:taste", "love:taste", "who:regulars", "hours:late_night", "crowd"} <= ids)
        for c in sig["claims"]:
            self.assertEqual(c["level"], "Strong" if c["census"] else analyze.how_sure(c["n"], c["shops_agreeing"]), c["id"])
            self.assertIn(c["level"], analyze.LEVELS)
        taste = next(c for c in sig["claims"] if c["id"] == "theme:taste")
        self.assertEqual((taste["n"], taste["n_unit"], taste["shops_agreeing"], taste["shops_total"], taste["level"]),
                         (56, "comments", 1, 2, "Fair"))            # only Small complains often enough (30%+)
        wait = next(c for c in sig["claims"] if c["id"] == "theme:wait time")
        self.assertEqual((wait["n"], wait["level"]), (0, "Thin"))

    def test_wilson_range(self):
        low, high = analyze.wilson(0.5, 100)
        self.assertAlmostEqual(low, 0.4187, places=3)
        self.assertAlmostEqual(high, 0.5813, places=3)
        self.assertAlmostEqual(low + high, 1.0, places=3)           # symmetric around one half
        narrow, wide = analyze.wilson(0.2, 400), analyze.wilson(0.2, 20)
        self.assertLess(narrow[1] - narrow[0], wide[1] - wide[0])
        self.assertEqual(analyze.wilson(0.0, 10)[0], 0.0)           # never below 0 or above 1
        self.assertEqual(analyze.wilson(1.0, 10)[1], 1.0)
        self.assertGreater(analyze.wilson(0.0, 10)[1], 0.0)         # none seen in 10 is not proof of none
        self.assertIsNone(analyze.wilson(0.5, 0))

    def test_shares_of_a_sample_carry_the_range(self):
        sig = analyze.analyze(fixture())
        taste = next(c for c in sig["claims"] if c["id"] == "theme:taste")
        rng = taste["range_90"]
        self.assertTrue(rng["low"] < taste["share"] < rng["high"])
        self.assertEqual((rng["low"], rng["high"]), analyze.wilson(0.5, analyze.effective_n([40, 16])))
        hours = next(c for c in sig["claims"] if c["id"] == "hours:late_night")
        self.assertIsNone(hours["range_90"])                        # a count of every shop, not a sample

    def test_a_count_of_every_shop_is_strong_with_a_caveat(self):
        claims = {c["id"]: c for c in analyze.analyze(fixture())["claims"]}
        for cid in ("hours:late_night", "crowd"):
            c = claims[cid]
            self.assertEqual((c["census"], c["level"], c["n"], c["n_unit"], c["range_90"]), (True, "Strong", 4, "shops", None), cid)
            self.assertNotEqual(analyze.how_sure(c["n"], c["shops_agreeing"]), "Strong")  # the sample rule would not have said so
        self.assertEqual(claims["hours:late_night"]["caveat"], "Hours are as listed on Google Maps.")
        self.assertIn("as listed on Google Maps", claims["crowd"]["caveat"])
        self.assertEqual((claims["theme:taste"]["census"], claims["theme:taste"]["caveat"]), (False, None))


class FlukeOddsTest(unittest.TestCase):
    OLDER = [5] * 30 + [4] * 10 + [3] * 5 + [1] * 5

    def test_odds_fall_as_the_dip_deepens(self):
        odds = [analyze.fluke_odds(recent, self.OLDER)["p"] for recent in ([5, 5, 4], [4, 4, 4], [4, 3, 3], [3, 2, 2], [1, 1, 2])]
        self.assertEqual(odds, sorted(odds, reverse=True))
        self.assertGreater(odds[0], 0.5)
        self.assertLess(odds[-1], 0.05)
        self.assertGreater(len(set(odds)), 3)

    def test_the_seed_makes_it_repeatable(self):
        a, b = analyze.fluke_odds([3, 2, 4], self.OLDER), analyze.fluke_odds([3, 2, 4], self.OLDER)
        self.assertEqual(a, b)
        self.assertEqual((a["draws"], a["seed"]), (10_000, analyze.FLUKE_SEED))
        other = analyze.fluke_odds([3, 2, 4], self.OLDER, seed=7)
        self.assertNotEqual(a["p"], other["p"])                     # another seed, another draw
        self.assertAlmostEqual(a["p"], other["p"], delta=0.02)      # but the same answer to two places
        first, again = analyze.analyze(fixture()), analyze.analyze(fixture())
        self.assertEqual(first["rival_watch"], again["rival_watch"])

    def test_one_in_n_and_status(self):
        dip = analyze.fluke_odds([4, 3, 3], self.OLDER)
        self.assertGreater(dip["p"], 0.01)
        self.assertEqual(dip["one_in"], analyze.half_up(1 / dip["p"]))
        self.assertEqual(analyze.fluke_phrase(dip), f"a dip this deep happens about 1 time in {dip['one_in']} by chance (3 reviews)")
        rare = analyze.fluke_odds([1, 1, 2], self.OLDER)             # under 1 in 100: said so, not "1 in 3,333"
        self.assertLess(rare["p"], 0.01)
        self.assertEqual(analyze.fluke_phrase(rare), "a dip this deep happens less than 1 time in 100 by chance (3 reviews)")
        self.assertEqual(analyze.odds_words(0.0099, 101), "less than 1 time in 100")
        self.assertEqual(analyze.odds_words(0.01, 100), "about 1 time in 100")
        self.assertEqual(analyze.odds_words(0.0, None), "less than 1 time in 100")
        self.assertEqual(analyze.dip_status({"p": 0.049}), "Unusual dip")
        self.assertEqual(analyze.dip_status({"p": 0.05}), "Possible dip")
        self.assertEqual(analyze.dip_status({"p": 0.199}), "Possible dip")
        self.assertEqual(analyze.dip_status({"p": 0.2}), "Steady")
        self.assertEqual(analyze.dip_status(None), "Quiet")         # no reviews in the last 30 days
        self.assertIsNone(analyze.fluke_odds([], self.OLDER))
        self.assertIsNone(analyze.fluke_odds([1, 1], [5, 5])["p"])  # too few older ratings to draw from
        self.assertIn("no dip", analyze.fluke_phrase(analyze.fluke_odds([5, 5], self.OLDER)))

    def test_rival_watch_uses_fluke_odds(self):
        run = fixture()
        big = run["stages"]["profiles"]["data"][0]
        for days in (3, 9, 20):                                     # three 1-star reviews this month at a 4.5 shop
            big["reviews"].append({"review_id": f"new-{days}", "source": "google", "rating": 1, "iso_date": iso(days), "snippet": ""})
        watch = {r["name"]: r for r in analyze.analyze(run)["rival_watch"]}
        self.assertEqual(watch["Big"]["status"], "Unusual dip")
        self.assertEqual(watch["Big"]["last_30d_count"], 3)
        self.assertLess(watch["Big"]["fluke_p"], 0.05)
        self.assertIn("by chance (3 reviews)", watch["Big"]["status_reason"])
        self.assertEqual(watch["Small"]["status"], "Quiet")
        for row in watch.values():
            self.assertFalse({"rough_patch", "rough_patch_reason", "slipping"} & set(row))
        self.assertEqual(set(analyze.STATUS_ORDER), {"Unusual dip", "Possible dip", "Quiet", "Steady"})

    def test_several_shops_tested_means_a_possible_dip_is_expected(self):
        run = fixture()
        for p in run["stages"]["profiles"]["data"]:
            p["reviews"].append({"review_id": "new", "source": "google", "rating": 4, "iso_date": iso(2), "snippet": ""})
        test = analyze.analyze(run)["dip_test"]
        self.assertEqual(test, {"shops_tested": 2, "possible_dips_expected_by_chance": 0.4, "alert_on": "Unusual dip"})


class PureTest(unittest.TestCase):
    def test_analyze_needs_no_network(self):
        boom = AssertionError("analyze() reached the network")
        with mock.patch.object(socket, "socket", side_effect=boom), \
                mock.patch.object(socket, "create_connection", side_effect=boom), \
                mock.patch.object(socket, "getaddrinfo", side_effect=boom):
            sig = analyze.analyze(fixture())
        self.assertEqual(sig["universe_size"], 4)
        self.assertEqual(sig["today"], TODAY.isoformat())           # the run's own date, not the clock

    def test_analyze_imports_nothing_that_calls_out(self):
        import ast
        with open(os.path.join(ROOT, "analyze.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add((node.module or "").split(".")[0])
        self.assertEqual(imported - {"__future__", "math", "os", "random", "re", "statistics", "zlib", "datetime", "plays",
                                     "settings", "stakes", "extras"}, set())   # the last four are pure too (see their tests)

    def test_analyze_leaves_the_run_untouched(self):
        run = fixture()
        before = json.dumps(run, sort_keys=True)
        analyze.analyze(run)
        self.assertEqual(json.dumps(run, sort_keys=True), before)
        analyze.annotate(run, analyze.analyze(run))                 # annotate is the step that writes
        places = {p["name"]: p for p in run["stages"]["competitors"]["data"]["universe"]}
        self.assertEqual((places["Far"]["in_area"], places["Big"]["in_area"]), (False, True))
        self.assertIsNotNone(places["Big"]["quadrant"])

    def test_same_run_same_signals(self):
        self.assertEqual(json.dumps(analyze.analyze(fixture()), sort_keys=True),
                         json.dumps(analyze.analyze(fixture()), sort_keys=True))


SAVED_CLAUDE_STAGES = ("analysis", "strategy", "moves")     # the Claude stages this small fixture run holds


@unittest.skipUnless(ENGINE, "engine dependencies not installed")
class RescoreTest(unittest.TestCase):
    """python block_scout.py --rescore: Python stages recomputed, Claude's stages kept and flagged, no API calls."""

    def saved_run(self, tmp: str) -> str:
        run = fixture()
        sig = analyze.analyze(run)
        analyze.annotate(run, sig)
        st = run["stages"]
        st["signals"] = {"source": "Python", "data": sig}
        st["analysis"] = {"source": "Claude", "data": {"gaps": [{"opportunity_id": "theme:taste", "gap": "written by Claude"}],
                                                      "menu_gaps": []}}
        st["plays"] = {"source": "Python", "data": block_scout.plays.evaluate(sig, [])}
        st["moves"] = {"source": "Claude", "data": {"moves": [{"play_id": 4, "promo_copy": "kept word for word"}]}}
        st["strategy"] = {"source": "Claude", "data": {"verdict": "go", "win_plays": []}}
        path = os.path.join(tmp, "bubble-tea-testville-20261212-000000.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(run, f)
        return path

    def rescored(self, path: str) -> dict:
        boom = AssertionError("rescore reached an API")
        with mock.patch.dict(os.environ, {"BLOCKSCOUT_OFFLINE": "1"}), \
                mock.patch("requests.get", side_effect=boom), mock.patch("requests.post", side_effect=boom), \
                mock.patch.object(block_scout.llm, "json_call", side_effect=boom), \
                mock.patch.object(block_scout.tv, "search_cached", side_effect=boom), \
                mock.patch.object(block_scout.serp, "search", side_effect=boom):
            out = block_scout.rescore(path)
        self.assertEqual(os.path.dirname(out), os.path.dirname(path))        # next to the old one
        self.assertNotEqual(out, path)
        return block_scout.load_run(out)

    def test_unchanged_inputs_are_not_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.saved_run(tmp)
            old, new = block_scout.load_run(path), self.rescored(path)
        for name in SAVED_CLAUDE_STAGES:
            self.assertEqual(new["stages"][name]["data"], old["stages"][name]["data"], name)
            self.assertEqual((new["stages"][name]["stale"], new["stages"][name]["stale_inputs"]), (False, []), name)
        self.assertEqual(new["stages"]["signals"]["data"], old["stages"]["signals"]["data"])
        self.assertEqual(new["rescored"]["from"], os.path.basename(path))

    def test_changed_inputs_flag_the_claude_stages_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.saved_run(tmp)
            old = block_scout.load_run(path)
            # the saved signals came from a wider edge that counted the far shop: re-scoring drops it
            wide = analyze.analyze(old, radius=5.0)
            old["stages"]["signals"]["data"] = wide
            with open(path, "w", encoding="utf-8") as f:
                json.dump(old, f)
            new = self.rescored(path)
        self.assertEqual((wide["universe_size"], new["stages"]["signals"]["data"]["universe_size"]), (5, 4))
        for name in SAVED_CLAUDE_STAGES:
            self.assertEqual(new["stages"][name]["data"], old["stages"][name]["data"], name)   # kept exactly
        self.assertTrue(new["stages"]["analysis"]["stale"])
        self.assertIn("universe_size", new["stages"]["analysis"]["stale_inputs"])
        self.assertTrue(new["stages"]["strategy"]["stale"])
        self.assertIn("analysis (stale)", new["stages"]["strategy"]["stale_inputs"])
        self.assertEqual(new["rescored"]["stale"]["analysis"], True)

    def test_stale_stays_stale_until_claude_rewrites_the_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.saved_run(tmp)
            old = block_scout.load_run(path)
            old["stages"]["signals"]["data"] = analyze.analyze(old, radius=5.0)       # first re-score: inputs change
            with open(path, "w", encoding="utf-8") as f:
                json.dump(old, f)
            first = self.rescored(path)
            first_path = os.path.join(tmp, "first.json")
            with open(first_path, "w", encoding="utf-8") as f:
                json.dump(first, f)
            second = self.rescored(first_path)                                        # second re-score: nothing changes
        self.assertEqual(second["stages"]["signals"]["data"], first["stages"]["signals"]["data"])
        for name in SAVED_CLAUDE_STAGES:
            self.assertTrue(second["stages"][name]["stale"], name)                    # still written from the old numbers
            self.assertEqual(second["stages"][name]["stale_inputs"], first["stages"][name]["stale_inputs"], name)
        self.assertEqual(second["rescored"]["original"], os.path.basename(path))

    def test_deep_set_is_picked_inside_the_area(self):
        universe = copy.deepcopy(fixture()["stages"]["competitors"]["data"]["universe"])
        with mock.patch.object(block_scout.reviews, "DEEP_SET_SIZE", 2):
            block_scout.keep_deep_set_in_area(universe)
        self.assertEqual([p["name"] for p in universe if p["deep"]], ["Big", "Third"])   # Far has 500 reviews but is 3 mi out


if __name__ == "__main__":
    unittest.main()
