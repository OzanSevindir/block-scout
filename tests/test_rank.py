"""Where to open: measures to scores, a ranking, and how stable it is. Plain arithmetic; no network.

Run: python -m unittest discover -s tests -v
The TypeScript half needs Node 22.6 or later (it loads web/lib/rank.ts as is); without Node it is skipped.
"""
from __future__ import annotations

import json
import math
import os
import random
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import rank  # noqa: E402

CASES_PATH = os.path.join(ROOT, "tests", "fixtures", "rank_cases.json")
CHECK_SCRIPT = os.path.join(ROOT, "web", "scripts", "check-rank.mjs")


def load_cases():
    with open(CASES_PATH, encoding="utf-8") as f:
        return json.load(f)["cases"]


def row(name, residents, age, per10k, leaders, not_late, below, enough=True):
    return {"name": name, "enough_data": enough, "values": {
        "residents": residents, "median_age": age, "shops_per_10k_residents": per10k, "strong_leaders": leaders,
        "share_not_open_late": not_late, "share_well_known_below_typical": below}}


FOUR = [row("Alder", 24000, 23.2, 9.6, 5, 0.87, 0.0), row("Birch", 28000, 32.3, 4.3, 2, 0.9167, 0.2),
        row("Cedar", 6700, 40.9, 19.4, 4, 0.7692, 0.0), row("Dogwood", 13100, 29.0, 3.8, 1, 1.0, 0.75)]


class ZScoreTest(unittest.TestCase):
    def test_distance_from_the_average_in_standard_deviations(self):
        z = rank.z_scores([1.0, 2.0, 3.0])
        self.assertAlmostEqual(z[0], -math.sqrt(1.5), places=9)          # mean 2, spread sqrt(2/3)
        self.assertEqual(z[1], 0.0)
        self.assertAlmostEqual(z[2], math.sqrt(1.5), places=9)
        self.assertAlmostEqual(sum(rank.z_scores([3.0, 9.0, 4.0, 4.0])), 0.0, places=9)

    def test_ties_score_zero_and_a_single_neighborhood_scores_zero(self):
        self.assertEqual(rank.z_scores([5.0, 5.0, 5.0]), [0.0, 0.0, 0.0])           # nothing tells them apart
        self.assertEqual(rank.z_scores([7.0]), [0.0])
        self.assertEqual(rank.z_scores([]), [])
        two_tied = rank.z_scores([2.0, 2.0, 8.0])
        self.assertEqual(two_tied[0], two_tied[1])                                 # equal values, equal scores
        self.assertGreater(two_tied[2], 0)

    def test_an_unknown_value_is_left_out_not_counted_as_zero(self):
        self.assertEqual(rank.z_scores([None, None]), [None, None])
        z = rank.z_scores([1.0, None, 3.0])
        self.assertEqual((z[0], z[1], z[2]), (-1.0, None, 1.0))                    # the average is of the two known values


class RankTest(unittest.TestCase):
    def test_python_gives_what_the_shared_cases_expect(self):
        for c in load_cases():
            self.assertEqual(json.loads(json.dumps(rank.rank(c["measures"], c["weights"]))), c["expected"], c["name"])

    def test_typescript_gives_the_same_ranking(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node is not installed")
        version = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=30).stdout.strip().lstrip("v")
        if tuple(int(x) for x in version.split(".")[:2]) < (22, 6):
            self.skipTest(f"Node {version} cannot load a .ts file as is (needs 22.6 or later)")
        run = subprocess.run([node, "--experimental-strip-types", "--no-warnings", CHECK_SCRIPT, "--print"],
                             capture_output=True, text=True, timeout=120, cwd=os.path.join(ROOT, "web"))
        self.assertEqual(run.returncode, 0, run.stderr[-600:])
        got = {r["name"]: r["ranked"] for r in json.loads(run.stdout)}
        cases = load_cases()
        self.assertGreaterEqual(len(cases), 5)
        for c in cases:
            self.assertEqual(got[c["name"]], json.loads(json.dumps(rank.rank(c["measures"], c["weights"]))), c["name"])

    def test_higher_is_better_once_each_measure_is_signed(self):
        ranked = {x["name"]: x for x in rank.rank(FOUR)}
        self.assertEqual([x["name"] for x in rank.rank(FOUR)], ["Dogwood", "Birch", "Alder", "Cedar"])
        self.assertGreater(ranked["Alder"]["z"]["median_age"], 0)                  # the youngest: lower age is better
        self.assertGreater(ranked["Birch"]["z"]["residents"], 0)                   # the most residents
        self.assertLess(ranked["Cedar"]["z"]["shops_per_10k_residents"], 0)        # the most shops per resident: worse
        self.assertGreater(ranked["Dogwood"]["z"]["strong_leaders"], 0)            # the fewest strong leaders: better
        for x in ranked.values():                                                  # a group's score is the average of its two measures
            self.assertAlmostEqual(x["scores"]["people"], (x["z"]["residents"] + x["z"]["median_age"]) / 2, places=3)
            self.assertAlmostEqual(x["total"], sum(x["scores"].values()) / 3, places=3)
        self.assertEqual(rank.DEFAULT_WEIGHTS, {"people": 1.0, "competition": 1.0, "room": 1.0})

    def test_weights_change_the_ranking(self):
        people_first = rank.rank(FOUR, {"people": 1, "competition": 0, "room": 0})
        self.assertEqual(people_first[0]["name"], "Alder")                         # young and populous
        self.assertEqual(people_first[0]["total"], people_first[0]["scores"]["people"])
        self.assertEqual(rank.rank(FOUR, {"people": 0, "competition": 0, "room": 0}), rank.rank(FOUR))       # all zero: equal weights
        self.assertEqual(rank.rank(FOUR, {"people": 2, "competition": 2, "room": 2}), rank.rank(FOUR))       # only the mix matters
        self.assertEqual(rank.rank(FOUR, {"people": -5, "competition": 1, "room": 1}),
                         rank.rank(FOUR, {"people": 0, "competition": 1, "room": 1}))                         # below zero is zero

    def test_equal_totals_share_a_rank_and_are_listed_by_name(self):
        twins = [row("Twin B", 10000, 30.0, 5.0, 2, 0.5, 0.5), row("Twin A", 10000, 30.0, 5.0, 2, 0.5, 0.5),
                 row("Other", 20000, 30.0, 2.0, 0, 0.9, 0.5)]
        self.assertEqual([(x["rank"], x["name"]) for x in rank.rank(twins)], [(1, "Other"), (2, "Twin A"), (2, "Twin B")])
        self.assertEqual({x["z"]["median_age"] for x in rank.rank(twins)}, {0.0})                               # a flat measure scores zero

    def test_a_single_neighborhood_scores_zero_everywhere(self):
        only = rank.rank([row("Only", 12345, 31.0, 4.0, 1, 0.8, 0.1)])
        self.assertEqual((only[0]["rank"], only[0]["total"], set(only[0]["scores"].values())), (1, 0.0, {0.0}))

    def test_only_neighborhoods_with_enough_data_are_ranked(self):
        thin = FOUR + [row("Too thin", 90000, 18.0, 0.1, 0, 1.0, 1.0, enough=False)]
        self.assertEqual(rank.rank(thin), rank.rank(FOUR))                         # it changes no one's score either
        self.assertEqual(rank.rank([row("Too thin", 1, 1.0, 1.0, 1, 1.0, 1.0, enough=False)]), [])

    def test_a_missing_measure_is_left_out_of_its_group(self):
        rows = [row("Has all", 15000, 28.0, 6.0, 2, 0.8, 0.25), row("No well-known shops", 9000, 35.0, 2.0, 0, 1.0, None)]
        ranked = {x["name"]: x for x in rank.rank(rows)}
        missing = ranked["No well-known shops"]
        self.assertIsNone(missing["z"]["share_well_known_below_typical"])
        self.assertEqual(missing["scores"]["room"], missing["z"]["share_not_open_late"])                        # the group rests on what is known
        self.assertEqual(ranked["Has all"]["z"]["share_well_known_below_typical"], 0.0)                         # alone on the measure

    def test_inputs_flatten_the_scans_rows(self):
        got = rank.inputs([{"name": "A", "enough_data": True, "residents": 10, "median_age": 30.0, "shops_per_10k_residents": 2.0,
                            "strong_leaders": {"count": 3, "names": ["x", "y", "z"]}, "share_not_open_late": 0.5,
                            "share_not_open_late_shrunk": 0.6, "share_well_known_below_typical": 0.75,
                            "share_well_known_below_typical_shrunk": None, "per_capita_income": 99999},
                           {"name": "B", "enough_data": False, "strong_leaders": None}])
        self.assertEqual(got[0], {"name": "A", "enough_data": True, "values": {
            "residents": 10, "median_age": 30.0, "shops_per_10k_residents": 2.0, "strong_leaders": 3, "share_not_open_late": 0.6,
            "share_well_known_below_typical": None}})        # a share goes in shrunk, never raw; income is context: not a scored value
        self.assertEqual((got[1]["enough_data"], set(got[1]["values"].values())), (False, {None}))

    def test_rounding_is_halves_up_to_four_places(self):
        self.assertEqual((rank.r4(0.12345), rank.r4(0.12344), rank.r4(-0.5), rank.r4(2.0)), (0.1235, 0.1234, -0.5, 2.0))


class ShrinkTest(unittest.TestCase):
    """A share from a handful of shops is pulled toward the share across all scanned shops."""

    def test_the_formula(self):
        self.assertAlmostEqual(rank.shrink(3, 4, 0.15), (3 + 5 * 0.15) / (4 + 5))          # three of four is 0.42 now, not 0.75
        self.assertAlmostEqual(rank.shrink(3, 4, 0.15), 0.41667, places=5)
        self.assertAlmostEqual(rank.shrink(30, 40, 0.15), 0.68333, places=5)                 # thirty of forty barely moves
        self.assertEqual(rank.shrink(0, 0, 0.15), 0.15)                                      # no shops to take it over: the overall share
        self.assertEqual(rank.shrink(None, None, 0.15), 0.15)
        self.assertEqual(rank.shrink(2, 4, 0.5), 0.5)                                        # at the overall share nothing moves
        self.assertIsNone(rank.shrink(3, 4, None))                                           # no overall share, no shrunk share
        self.assertEqual(rank.shrink(3, 4, 0.15, weight=0), 0.75)                            # no weight, no pull
        self.assertAlmostEqual(rank.shrink(3, 4, 0.15, weight=20), (3 + 20 * 0.15) / 24)
        self.assertEqual(rank.SHRINK_SHOPS, 5)

    def test_it_always_lands_between_the_raw_share_and_the_overall_one(self):
        for k, n, overall in ((0, 5, 0.9), (5, 5, 0.1), (1, 13, 0.15), (11, 12, 0.88), (3, 4, 0.15)):
            got, raw = rank.shrink(k, n, overall), k / n
            self.assertTrue(min(raw, overall) <= got <= max(raw, overall), (k, n, overall))
        self.assertLess(abs(rank.shrink(30, 40, 0.15) - 0.75), abs(rank.shrink(3, 4, 0.15) - 0.75))   # more shops, less pull

    def test_every_share_in_the_scores_is_marked_shrunk(self):
        self.assertEqual(rank.SHARE_IDS, ["share_not_open_late", "share_well_known_below_typical"])
        marked = {m["id"]: m["shrunk"] for g in rank.GROUPS for m in g["measures"]}
        self.assertEqual({m for m, s in marked.items() if s}, {m for m in marked if m.startswith("share_")})


class StabilityTest(unittest.TestCase):
    def test_the_seed_makes_it_repeat(self):
        first, again = rank.stability(FOUR), rank.stability(FOUR)
        self.assertEqual(first, again)
        self.assertEqual((first["draws"], first["seed"], first["top"], first["ranked"]), (1000, rank.STABILITY_SEED, 2, 4))
        other = rank.stability(FOUR, seed=7)
        self.assertNotEqual({k: v["times"] for k, v in other["neighborhoods"].items()},
                            {k: v["times"] for k, v in first["neighborhoods"].items()})                         # another seed, other draws

    def test_shares_are_times_in_the_top_two_over_the_draws(self):
        got = rank.stability(FOUR, draws=200)
        times = {k: v["times"] for k, v in got["neighborhoods"].items()}
        self.assertEqual(sum(times.values()), 2 * 200)                             # two places in the top two per draw, no ties here
        for v in got["neighborhoods"].values():
            self.assertEqual(v["share"], rank.r4(v["times"] / 200))
        self.assertGreater(times["Dogwood"], times["Cedar"])                       # first by default beats last by default
        self.assertEqual(times["Cedar"], 0)                                        # last on every group: never in the top two

    def test_weightings_are_spread_over_every_mix(self):
        rng = random.Random(1)
        draws = [rank.random_weights(rng) for _ in range(2000)]
        for w in draws[:50]:
            self.assertAlmostEqual(sum(w.values()), 1.0, places=9)
            self.assertTrue(all(v >= 0 for v in w.values()))
        for g in rank.GROUP_IDS:                                                   # each group gets a third of the weight on average
            self.assertAlmostEqual(sum(w[g] for w in draws) / len(draws), 1 / 3, delta=0.03)
        self.assertGreater(max(w["people"] for w in draws), 0.9)                   # and some draws lean almost wholly on one group

    def test_neighborhoods_without_enough_data_are_not_counted(self):
        thin = FOUR + [row("Too thin", 90000, 18.0, 0.1, 0, 1.0, 1.0, enough=False)]
        got = rank.stability(thin, draws=100)
        self.assertNotIn("Too thin", got["neighborhoods"])
        self.assertEqual(got["ranked"], 4)
        self.assertEqual(got["neighborhoods"], rank.stability(FOUR, draws=100)["neighborhoods"])

    def test_the_copy(self):
        self.assertEqual(rank.stability_copy(0.7), "Top 2 in 7 of 10 slider settings")
        self.assertEqual(rank.stability_copy(0.137), "Top 2 in 1 of 10 slider settings")
        self.assertEqual(rank.stability_copy(0.984), "Top 2 in 10 of 10 slider settings")
        self.assertEqual(rank.stability_copy(0.0), "Top 2 in 0 of 10 slider settings")
        self.assertEqual(rank.stability(FOUR, draws=100)["neighborhoods"]["Cedar"]["copy"], "Top 2 in 0 of 10 slider settings")
        two = rank.stability(FOUR[:2], draws=20)                                   # with two ranked, both are always in the top two
        self.assertEqual({v["copy"] for v in two["neighborhoods"].values()}, {"Top 2 in 10 of 10 slider settings"})


if __name__ == "__main__":
    unittest.main()
