"""Where to open: the facts, Claude's takes and their validator, the view and the exported sample. No network.

Run: python -m unittest discover -s tests -v
The scan comes from the made-up fixture in tests/fixtures/scan_fixture.json; Claude is a fake that hands back
queued answers. Notch Hill and East Flat have enough data to rank; Harbor Center does not.
"""
from __future__ import annotations

import copy
import json
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

try:
    import area  # noqa: E402
    import block_scout  # noqa: E402
    import cache  # noqa: E402
    import enrich  # noqa: E402
    import export_where  # noqa: E402
    import llm  # noqa: E402
    import neighborhoods  # noqa: E402
    import rank  # noqa: E402
    import sample_safety as safety  # noqa: E402
    import scan  # noqa: E402
    import serp  # noqa: E402
    import settings  # noqa: E402
    import test_scan as scan_fixture  # noqa: E402
    import where  # noqa: E402
    import whereview as wv  # noqa: E402
    READY = True
except ImportError:  # pydantic or engine dependencies not installed
    READY = False

SAMPLE = os.path.join(ROOT, "samples", "bubble-tea.where.json")
SCHEMA = os.path.join(ROOT, "schema", "where.schema.json")

GOOD = {
    "takes": [
        {"neighborhood": "Notch Hill", "take": "Notch Hill has {notch_hill_shops} shops for {notch_hill_residents} residents, the busier field of the two ranked."},
        {"neighborhood": "East Flat", "take": "East Flat has only {east_flat_shops} shops for {east_flat_residents} residents, yet {east_flat_strong_leaders} are strong leaders."},
        {"neighborhood": "Harbor Center", "take": "Harbor Center has too little data to rank: only {harbor_center_rated_shops} of its shops have a rating."}],
    "best_fit": {"neighborhood": "Notch Hill", "why": "Notch Hill leaves room: {notch_hill_below_typical} of its {notch_hill_well_known_shops} well-known shops rate under typical."},
    "limit": "It counts residents, not workers or visitors.",
}


@unittest.skipUnless(READY, "pydantic or engine dependencies not installed")
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        calls = []
        patches = [mock.patch.object(area, "_features", scan_fixture.FIX["layer"]),
                   mock.patch.object(serp, "search", scan_fixture.fixture_search(calls)), mock.patch.object(serp, "start_run", lambda **kw: None),
                   mock.patch.object(cache, "write", lambda *a, **k: None),
                   mock.patch.object(enrich, "business_licenses", scan_fixture.fake_licenses)]
        for p in patches:
            p.start()
        try:
            cls.raw = scan.collect("tea", scan_fixture.ENTRIES, today=scan_fixture.TODAY)
        finally:
            for p in patches:
                p.stop()
        cls.out = neighborhoods.measures(cls.raw, scan_fixture.TODAY)
        cls.rows = rank.inputs(cls.out["rows"])
        cls.ranked, cls.stab = rank.rank(cls.rows), rank.stability(cls.rows, draws=200)
        cls.table = where.fact_table(cls.out, cls.ranked, cls.stab)
        cls.by = {x["id"]: x for x in cls.table}

    def problems(self, answer):
        return where.take_problems(answer, self.table, self.out, self.ranked)

    def changed(self, **edit):
        answer = copy.deepcopy(GOOD)
        for path, value in edit.items():
            if path.startswith("take_"):
                answer["takes"][int(path[5:])]["take"] = value
            elif path == "why":
                answer["best_fit"]["why"] = value
            else:
                answer[path] = value
        return answer


class FactsTest(Base):
    def test_a_block_of_facts_per_neighborhood_and_one_about_them_all(self):
        self.assertEqual({x["about"] for x in self.table}, {"all neighborhoods", "Notch Hill", "East Flat", "Harbor Center"})
        for x in self.table:
            self.assertEqual(set(x), {"id", "value", "unit", "n", "how_sure", "source", "as_of", "text", "label", "about", "role", "range",
                                      "mentions"})
            self.assertRegex(x["id"], r"^[a-z0-9_]+$")
        self.assertEqual((self.by["notch_hill_shops"]["text"], self.by["notch_hill_residents"]["text"]), ("23", "20,000"))
        self.assertEqual((self.by["neighborhoods_scanned"]["value"], self.by["neighborhoods_ranked"]["value"]), (3, 2))
        self.assertEqual(self.by["notch_hill_shops_per_10k"]["text"], "11.5")
        self.assertEqual(self.by["notch_hill_median_age"]["how_sure"], "Fair")     # a survey estimate
        self.assertEqual(self.by["notch_hill_new_tea_licenses"]["how_sure"], "Thin")   # ZIP-level
        self.assertIn("ZIP-level", self.by["notch_hill_new_tea_licenses"]["label"])

    def test_only_a_ranked_neighborhood_has_a_rank_and_a_stability_fact(self):
        self.assertEqual((self.by["notch_hill_rank"]["value"], self.by["east_flat_rank"]["value"]), (1, 2))
        self.assertEqual(self.by["notch_hill_top_two"]["text"], "10 of 10")        # with two ranked, both are always in the top two
        for g in rank.GROUP_IDS:
            self.assertIn(f"notch_hill_{g}_rank", self.by)
        self.assertFalse([i for i in self.by if i.startswith("harbor_center_") and ("rank" in i or "top_two" in i)])
        self.assertIn("harbor_center_shops", self.by)                              # its counts are still facts


class ValidatorTest(Base):
    def test_a_clean_answer_passes(self):
        self.assertEqual(self.problems(GOOD), [])

    def test_a_stray_number_is_rejected(self):
        hits = self.problems(self.changed(take_0="Notch Hill has 23 shops for {notch_hill_residents} residents."))
        self.assertTrue(any("take for Notch Hill: number typed by hand (23)" in p for p in hits), hits)
        hits = self.problems(self.changed(limit="It counts residents, not the 9-to-5 crowd."))
        self.assertTrue(any("limit: number typed by hand" in p for p in hits), hits)
        hits = self.problems(self.changed(why="Notch Hill ranks first with {notch_hill_shops} shops and 4 leaders."))
        self.assertTrue(any("best_fit why: number typed by hand (4)" in p for p in hits), hits)

    def test_a_fact_must_exist_and_belong_to_the_neighborhood(self):
        hits = self.problems(self.changed(take_0="Notch Hill has {notch_hill_cafes} cafes."))
        self.assertTrue(any("no fact has the id {notch_hill_cafes}" in p for p in hits), hits)
        hits = self.problems(self.changed(take_0="Notch Hill beats a field of {east_flat_shops} shops next door."))
        self.assertTrue(any("['east_flat_shops'] belong to another neighborhood" in p for p in hits), hits)
        shared = self.changed(take_0="Notch Hill has {notch_hill_shops} of the {shops_scanned} shops scanned.")
        self.assertEqual(self.problems(shared), [])                                # a fact about them all is fine

    def test_one_short_sentence_in_plain_words(self):
        two = self.problems(self.changed(take_0="Notch Hill has {notch_hill_shops} shops. That is a lot."))
        self.assertTrue(any("take for Notch Hill: must be exactly one sentence" in p for p in two), two)
        long_one = "Notch Hill has {notch_hill_shops} shops, which is many, and it also has plenty of residents, late hours, ratings and other things worth a look."
        self.assertTrue(any("words once the numbers are filled in" in p for p in self.problems(self.changed(take_0=long_one))))
        jargon = self.problems(self.changed(take_0="Notch Hill leads its segment with {notch_hill_shops} shops."))
        self.assertTrue(any("jargon 'segment'" in p for p in jargon), jargon)
        score = self.problems(self.changed(take_0="Notch Hill has a high z-score with {notch_hill_shops} shops."))
        self.assertTrue(any("jargon 'z-score'" in p for p in score), score)
        sure = self.problems(self.changed(take_0="Notch Hill will sell out with {notch_hill_shops} shops nearby."))
        self.assertTrue(any("claims more than the data measures" in p for p in sure), sure)

    def test_every_neighborhood_gets_one_take(self):
        missing = copy.deepcopy(GOOD)
        missing["takes"].pop()
        self.assertTrue(any("no take for Harbor Center" in p for p in self.problems(missing)))
        twice = copy.deepcopy(GOOD)
        twice["takes"][2] = dict(twice["takes"][0])
        hits = self.problems(twice)
        self.assertTrue(any("Notch Hill has more than one take" in p for p in hits) and any("no take for Harbor Center" in p for p in hits))
        bare = self.problems(self.changed(take_0="Notch Hill is a busy part of town."))
        self.assertTrue(any("take for Notch Hill: needs at least one fact" in p for p in bare), bare)

    def test_the_best_fit_is_picked_in_code_and_is_never_thin(self):
        self.assertEqual({r["name"]: r["how_sure"] for r in self.out["rows"]},
                         {"Notch Hill": "Fair", "East Flat": "Thin", "Harbor Center": "Thin"})
        rows = self.out["rows"]
        self.assertEqual(where.pick_best_fit(rows, self.ranked), {"name": "Notch Hill", "rank": 1, "thin_above": []})
        # a Thin neighborhood can rank first, but the best fit is the highest-ranked one rated Fair or better
        flipped = [{**x, "rank": 3 - x["rank"]} for x in self.ranked]
        pick = where.pick_best_fit(rows, flipped)
        self.assertEqual((pick["name"], pick["rank"]), ("Notch Hill", 2))
        self.assertEqual(pick["thin_above"], [{"name": "East Flat", "rank": 1, "shop_count": 3}])
        # no ranked neighborhood at Fair or better: no best fit at all
        self.assertIsNone(where.pick_best_fit(rows, [x for x in self.ranked if x["name"] == "East Flat"]))
        self.assertIsNone(where.pick_best_fit(rows, []))
        # the writer cannot choose another one
        other = copy.deepcopy(GOOD)
        other["best_fit"] = {"neighborhood": "East Flat", "why": "East Flat has only {east_flat_shops} shops for {east_flat_residents} residents."}
        hits = self.problems(other)
        self.assertTrue(any("Python picks the best fit" in p and "'Notch Hill', not 'East Flat'" in p for p in hits), hits)
        self.assertEqual(self.problems(GOOD), [])
        shown = where.takes_inputs("tea", self.out, self.ranked, self.stab, self.table)
        self.assertEqual({n["name"]: n["how_sure"] for n in shown["neighborhoods"]}["East Flat"], "Thin")
        self.assertEqual((shown["best_fit"]["neighborhood"], shown["best_fit"]["ranks_above_but_thin"]), ("Notch Hill", []))
        self.assertIn("pulled toward the share across all scanned shops", shown["how_it_is_ranked"]["shares"])

    def test_a_thin_neighborhood_above_the_best_fit_is_named_in_one_clause(self):
        flipped = [{**x, "rank": 3 - x["rank"]} for x in self.ranked]
        problems = lambda answer: where.take_problems(answer, self.table, self.out, flipped)  # noqa: E731
        silent = problems(GOOD)
        self.assertTrue(any("East Flat ranks above Notch Hill but is Thin" in p and "{east_flat_shops}" in p for p in silent), silent)
        named = self.changed(why="Notch Hill leaves room: {notch_hill_below_typical} of its {notch_hill_well_known_shops} well-known shops "
                                 "rate under typical. East Flat scores higher but rests on {east_flat_shops} shops.")
        self.assertEqual(problems(named), [])
        # the shop count is the only fact of the other neighborhood the line may borrow
        more = self.changed(why="Notch Hill has {notch_hill_shops} shops for {notch_hill_residents} residents. East Flat scores higher but "
                                "rests on {east_flat_shops} shops for {east_flat_residents} residents.")
        self.assertTrue(any("['east_flat_residents'] belong to another neighborhood" in p for p in problems(more)), problems(more))
        shown = where.takes_inputs("tea", self.out, flipped, self.stab, self.table)
        self.assertEqual(shown["best_fit"]["ranks_above_but_thin"], [{"name": "East Flat", "rank": 1, "shops_fact": "east_flat_shops"}])

    def test_with_no_fair_neighborhood_there_is_no_best_fit_to_word(self):
        only_thin = [x for x in self.ranked if x["name"] == "East Flat"]
        hits = where.take_problems(GOOD, self.table, self.out, only_thin)
        self.assertTrue(any("there is no best fit to word" in p for p in hits), hits)
        none = {k: v for k, v in GOOD.items() if k != "best_fit"}
        self.assertFalse(any("best_fit" in p for p in where.take_problems(none, self.table, self.out, only_thin)))
        self.assertIsNone(where.filled(none, self.table)["best_fit"])
        self.assertIn("The scan needs more shops.", where.NO_BEST_FIT)

    def test_an_unranked_neighborhood_must_say_its_data_is_thin(self):
        rosy = self.problems(self.changed(take_2="Harbor Center has just {harbor_center_shops} shops, so the field is open."))
        self.assertTrue(any("take for Harbor Center: it is not ranked" in p and "too little data to rank it" in p for p in rosy), rosy)
        best = copy.deepcopy(GOOD)
        best["best_fit"] = {"neighborhood": "Harbor Center", "why": "Harbor Center has {harbor_center_shops} shops."}
        self.assertTrue(any("Python picks the best fit" in p and "not 'Harbor Center'" in p for p in self.problems(best)))

    def test_the_limit_may_name_workers_but_a_take_says_nothing_of_staff(self):
        self.assertEqual(self.problems(self.changed(limit="It counts residents, not workers or visitors.")), [])
        staff = self.problems(self.changed(take_0="Notch Hill has {notch_hill_shops} shops with friendly staff."))
        self.assertTrue(any("says something about people, staff or hygiene" in p for p in staff), staff)


class FakeClaude:
    def __init__(self, *answers):
        self.answers, self.prompts = list(answers), []

    def __call__(self, tag, system, prompt, schema, model, effort, max_tokens, refresh=False, subject=None):
        assert (tag, model) == ("where_takes", "claude-opus-5-5")
        self.prompts.append(prompt)
        answer = self.answers.pop(0)
        errors = llm.schema_errors(answer, schema)
        assert not errors, errors
        return copy.deepcopy(answer)


class TakesTest(Base):
    def takes(self, *answers):
        fake = FakeClaude(*answers)
        with mock.patch.object(block_scout, "_claude", fake):
            return where.takes("tea", self.out, self.ranked, self.stab, self.table), fake

    def test_one_call_and_python_fills_the_numbers(self):
        got, fake = self.takes(GOOD)
        self.assertEqual((got["attempts"], len(fake.prompts)), (1, 1))
        words = where.filled(got["answer"], self.table)
        self.assertEqual(words["takes"]["Notch Hill"], "Notch Hill has 23 shops for 20,000 residents, the busier field of the two ranked.")
        self.assertNotIn("{", " ".join(list(words["takes"].values()) + [words["best_fit"]["why"], words["limit"]]))   # every slot is filled
        shown = json.loads(fake.prompts[0].split("DATA:\n", 1)[1])
        self.assertEqual([n["name"] for n in shown["neighborhoods"]], ["Notch Hill", "East Flat", "Harbor Center"])
        self.assertEqual([n["enough_data"] for n in shown["neighborhoods"]], [True, True, False])
        self.assertEqual(len(shown["facts"]), len(self.table))
        self.assertNotIn("place_id", fake.prompts[0])                              # facts only: no ids, no shop records

    def test_a_rejected_answer_goes_back_with_its_problems(self):
        bad = self.changed(take_0="Notch Hill has 23 shops for {notch_hill_residents} residents.")
        got, fake = self.takes(bad, GOOD)
        self.assertEqual(got["attempts"], 2)
        retry = fake.prompts[1]
        self.assertTrue(retry.startswith(fake.prompts[0]))
        self.assertIn("number typed by hand (23)", retry)
        self.assertEqual(json.loads(retry.split("PREVIOUS ANSWER:\n", 1)[1]), bad)
        with self.assertRaises(RuntimeError):                                      # never accepted on the quiet
            self.takes(bad, bad, bad)

    def test_the_request_names_every_neighborhood_and_the_best_fit_is_given_not_chosen(self):
        seen = {}

        def capture(tag, system, prompt, schema, model, effort, max_tokens, refresh=False, subject=None):
            seen.update(schema=schema, system=system)
            return copy.deepcopy(GOOD)
        with mock.patch.object(block_scout, "_claude", capture):
            where.takes("tea", self.out, self.ranked, self.stab, self.table)
        props = seen["schema"]["properties"]
        self.assertEqual(props["takes"]["items"]["properties"]["neighborhood"]["enum"], ["Notch Hill", "East Flat", "Harbor Center"])
        self.assertEqual((props["takes"]["minItems"], props["takes"]["maxItems"]), (3, 3))
        self.assertEqual(props["best_fit"]["properties"]["neighborhood"]["enum"], ["Notch Hill"])       # Python's pick: the only value allowed
        self.assertIn("Never type a digit", seen["system"])


class ViewTest(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        log = [{"stage": "where_takes", "model": "claude-opus-5-5", "effort": "medium", "input_tokens": 8000, "output_tokens": 500,
                "estimated": True, "cached": False, "subject": None}]
        cls.saved = {"concept": "tea", "as_of": "2026-12-13", "scan": {"source": scan.SRC, "licenses": {"source": enrich.SRC_LICENSES, "url": enrich.LICENSE_PAGE, "fetched_at": "2026-12-13"}},
                   "layers": {h["name"]: h["layer"] for h in cls.raw["neighborhoods"]}, "measures": cls.out, "rank_inputs": cls.rows,
                   "weights_default": dict(rank.DEFAULT_WEIGHTS), "ranking": cls.ranked, "stability": cls.stab, "facts": cls.table,
                   "takes": {"answer": GOOD, "attempts": 1, "filled": where.filled(GOOD, cls.table)},
                   "usage_log": log, "cost_receipt": llm.receipt(log), "meta": {"llm_backend": "handoff"}}
        with mock.patch.object(area, "_features", scan_fixture.FIX["layer"]):
            cls.view = wv.build_where_view(cls.saved, samples_dir=os.path.join(ROOT, "tests", "fixtures"))
        cls.data = cls.view.model_dump(mode="json")

    def hood(self, name):
        return next(n for n in self.data["neighborhoods"] if n["name"] == name)

    def test_the_view_has_what_the_page_needs(self):
        self.assertEqual(set(self.data), {"concept", "question", "as_of", "note", "neighborhoods", "ranked", "not_ranked", "weights_default",
                                          "groups", "share_shrink", "thin_under_shops", "stability_note", "stability_column", "measure_notes", "best_fit", "no_best_fit", "limit",
                                          "method_notes", "sources", "cost"})
        notch = self.hood("Notch Hill")
        for key in ("name", "geometry", "measures", "scores", "rank_default", "stability", "take", "full_report_slug"):
            self.assertIn(key, notch)
        self.assertEqual((notch["rank_default"], notch["stability"]["text"]), (1, "Top 2 in 10 of 10 slider settings"))
        self.assertEqual((notch["stability"]["short"], self.data["stability_column"]), ("10 of 10", "Top 2, of 10 settings"))   # the table types no number
        self.assertEqual(notch["stability"]["detail"],                            # the tooltip: what a slider setting is
                         "We tried 200 random settings of the three sliders. It landed in the top 2 in 200 of them.")
        self.assertEqual(notch["measures"]["shop_count"], 23)
        self.assertEqual(notch["geometry"]["type"], "MultiPolygon")
        self.assertEqual(len(notch["geometry"]["coordinates"][0][0]), 9)           # the U's eight corners and the closing point, [lng, lat]
        self.assertEqual(notch["geometry"]["coordinates"][0][0][0], [-122.33, 47.6])
        self.assertEqual((self.data["ranked"], self.data["not_ranked"]), (2, ["Harbor Center"]))
        self.assertEqual(self.data["weights_default"], {"people": 1.0, "competition": 1.0, "room": 1.0})
        self.assertEqual([g["id"] for g in self.data["groups"]], ["people", "competition", "room"])

    def test_the_table_shows_the_raw_share_and_the_score_uses_the_shrunk_one(self):
        notch, flat = self.hood("Notch Hill"), self.hood("East Flat")
        m = notch["measures"]
        self.assertEqual(m["share_not_open_late"], 0.8696)                         # raw: 20 of 23
        overall = {o["id"]: o for o in self.data["share_shrink"]["overall"]}
        self.assertEqual(set(overall), set(rank.SHARE_IDS))
        self.assertEqual(self.data["share_shrink"]["weight_shops"], 5)
        want = rank.shrink(20, 23, overall["share_not_open_late"]["share"], 5)
        self.assertAlmostEqual(m["share_not_open_late_shrunk"], want, places=4)
        for n in (notch, flat):
            for share in rank.SHARE_IDS:
                self.assertEqual(n["rank_values"][share], n["measures"][share + "_shrunk"])
        self.assertEqual({g["id"]: [x["shrunk"] for x in g["measures"]] for g in self.data["groups"]},
                         {"people": [False, False], "competition": [False, False], "room": [True, True]})
        self.assertEqual((notch["how_sure"], flat["how_sure"], self.hood("Harbor Center")["how_sure"]), ("Fair", "Thin", "Thin"))
        self.assertEqual(self.data["thin_under_shops"], 8)
        self.assertEqual(wv.where_problems(self.data, self.saved), [])
        # a raw share ranked as if it were the shrunk one, a shrunk share that is not the formula's, a missing chip: all caught
        raw_ranked = copy.deepcopy(self.data)
        raw_ranked["neighborhoods"][0]["rank_values"]["share_not_open_late"] = m["share_not_open_late"]
        self.assertTrue(any("is ranked on a value that is not its shrunk share" in p for p in wv.where_problems(raw_ranked, self.saved)))
        off = copy.deepcopy(self.data)
        off["neighborhoods"][0]["measures"]["share_not_open_late_shrunk"] = off["neighborhoods"][0]["rank_values"]["share_not_open_late"] = 0.5
        self.assertTrue(any("is not (count + weight x overall) / (shops + weight)" in p for p in wv.where_problems(off, self.saved)))
        chip = copy.deepcopy(self.data)
        next(n for n in chip["neighborhoods"] if n["name"] == "East Flat")["how_sure"] = "Fair"
        self.assertTrue(any("East Flat: 3 shops, yet how_sure is Fair" in p for p in wv.where_problems(chip, self.saved)))

    def test_a_neighborhood_without_enough_data_is_shown_and_not_ranked(self):
        harbor = self.hood("Harbor Center")
        self.assertEqual((harbor["enough_data"], harbor["rank_default"], harbor["scores"], harbor["stability"]), (False, None, None, None))
        self.assertEqual(harbor["not_enough_data"], ["Only 2 of its shops have a rating (it needs 3)."])
        self.assertEqual(harbor["polygon_label"], wv.CENTER_NOTE)      # in the owner's words, not the scan's own label
        self.assertTrue(harbor["shops"] and harbor["geometry"]["coordinates"])     # still on the map and in the table
        self.assertIn("too little data to rank", harbor["take"])

    def test_no_ids_and_no_review_text_reach_the_page(self):
        text = json.dumps(self.data)
        for word in ("place_id", "data_id", "fixture-", "user_review", "Made-up review text", "handoff"):
            self.assertNotIn(word, text)
        for shop in self.hood("Notch Hill")["shops"]:
            self.assertEqual(set(shop), {"name", "rating", "review_count", "lat", "lng", "on_boundary_street"})
        self.assertEqual([s["name"] for s in self.hood("Notch Hill")["shops"] if s["on_boundary_street"]], ["Boundary Tea"])
        self.assertEqual(safety.problems(self.data), [])
        self.assertEqual(self.data["note"], safety.WHERE_NOTE)

    def test_the_browser_can_rank_again_from_the_view_alone(self):
        rows = [{"name": n["name"], "enough_data": n["enough_data"], "values": n["rank_values"]} for n in self.data["neighborhoods"]]
        again = {x["name"]: x for x in rank.rank(rows, self.data["weights_default"])}
        for n in self.data["neighborhoods"]:
            if n["enough_data"]:
                self.assertEqual((n["rank_default"], n["scores"]["total"]), (again[n["name"]]["rank"], again[n["name"]]["total"]))
        self.assertEqual(set(self.hood("Notch Hill")["rank_values"]), set(rank.MEASURE_IDS))

    def test_the_full_report_is_linked_only_where_one_exists(self):
        self.assertEqual({n["full_report_slug"] for n in self.data["neighborhoods"]}, {None})        # no sample report for the fixture
        self.assertEqual(wv.report_slug("bubble tea", "University District"), "bubble-tea-university-district")
        self.assertIsNone(wv.report_slug("bubble tea", "Belltown"))

    def test_the_cost_is_an_estimate_for_one_call(self):
        cost = self.data["cost"]
        self.assertEqual(cost["label"], "Estimated cost per run at API prices, not counting thinking")
        self.assertEqual([(x["step"], x["calls"]) for x in cost["lines"]], [("Writing the neighborhood takes", 1)])
        self.assertAlmostEqual(cost["total_usd"], (8000 * 4 + 500 * 20) / 1e6, places=4)

    def test_what_stops_an_export(self):
        self.assertEqual(wv.where_problems(self.view, self.saved), [])
        tampered = copy.deepcopy(self.data)
        tampered["neighborhoods"][0]["take"] = "Notch Hill has 99 shops for 20,000 residents."
        self.assertTrue(any("numbers that are not this run's facts: ['99']" in p for p in wv.where_problems(tampered, self.saved)))
        tampered = copy.deepcopy(self.data)
        tampered["neighborhoods"][0]["rank_default"] = 2
        self.assertTrue(any("is not what rank.py gives" in p for p in wv.where_problems(tampered, self.saved)))
        tampered = copy.deepcopy(self.data)
        tampered["neighborhoods"][2]["rank_default"] = 3
        self.assertTrue(any("Harbor Center: not enough data, yet it carries a rank" in p for p in wv.where_problems(tampered, self.saved)))
        tampered = copy.deepcopy(self.data)
        tampered["limit"] = "It counts residents, which is one of the many, many things that a careful owner would want to know before signing any lease at all."
        self.assertTrue(any("$.limit: sentence has" in p for p in wv.where_problems(tampered, self.saved)))
        bad_run = {**self.saved, "takes": {**self.saved["takes"], "answer": {**GOOD, "limit": "It covers 3 neighborhoods."}}}
        self.assertTrue(any("limit: number typed by hand (3)" in p for p in wv.where_problems(self.view, bad_run)))
        with mock.patch.object(wv, "MAX_GEOMETRY_BYTES", 100):
            self.assertTrue(any("geometry is" in p for p in wv.where_problems(self.view, self.saved)))


@unittest.skipUnless(READY, "pydantic or engine dependencies not installed")
class SampleTest(unittest.TestCase):
    """The committed sample: samples/bubble-tea.where.json."""

    @classmethod
    def setUpClass(cls):
        with open(SAMPLE, encoding="utf-8") as f:
            cls.data = json.load(f)

    def test_it_is_a_where_view_and_the_schema_is_current(self):
        view = wv.WhereView.model_validate(self.data)
        self.assertEqual(view.model_dump(mode="json"), self.data)
        with open(SCHEMA, encoding="utf-8") as f:
            self.assertEqual(json.load(f), export_where.schema(), "run: python tools/export_where.py")
        self.assertEqual((self.data["concept"], self.data["note"]), ("bubble tea", safety.WHERE_NOTE))

    def test_it_passes_the_sample_rules(self):
        self.assertEqual(safety.problems(self.data), [])
        text = json.dumps(self.data, ensure_ascii=False)
        for word in ("place_id", "data_id", "ChIJ", "handoff", "snippet"):
            self.assertNotIn(word, text)
        size = len(json.dumps([n["geometry"] for n in self.data["neighborhoods"]], separators=(",", ":")))
        self.assertLess(size, 50_000)                                              # simplified polygons, under 50 KB in all

    def test_the_ranking_is_what_rank_gives_and_unranked_neighborhoods_carry_none(self):
        rows = [{"name": n["name"], "enough_data": n["enough_data"], "values": n["rank_values"]} for n in self.data["neighborhoods"]]
        again = {x["name"]: x for x in rank.rank(rows, self.data["weights_default"])}
        self.assertEqual(len(again), self.data["ranked"])
        for n in self.data["neighborhoods"]:
            if n["enough_data"]:
                self.assertEqual((n["rank_default"], n["scores"]["total"]), (again[n["name"]]["rank"], again[n["name"]]["total"]), n["name"])
                self.assertRegex(n["stability"]["text"], r"^Top 2 in \d+ of 10 slider settings$")
                self.assertTrue(n["coverage"]["complete"] and n["measures"]["rated_shops"] >= 3)
            else:
                self.assertEqual((n["rank_default"], n["scores"], n["stability"]), (None, None, None), n["name"])
                self.assertTrue(n["not_enough_data"])
                self.assertRegex(n["take"], where.THIN_WORDS)
        self.assertIn(self.data["best_fit"]["name"], again)
        fair = [n for n in self.data["neighborhoods"] if n["enough_data"] and n["how_sure"] != "Thin"]
        self.assertEqual(self.data["best_fit"]["name"], min(fair, key=lambda n: n["rank_default"])["name"])    # the highest-ranked Fair one
        self.assertIsNone(self.data["no_best_fit"])
        notes = " ".join(self.data["measure_notes"])                        # the cut-offs come from the engine's settings, never typed in the UI
        self.assertIn(f"rated {settings.LEADER_MIN_RATING:g} or higher", notes)
        self.assertIn(f"rated under {settings.BELOW_TYPICAL_RATING:g}", notes)
        self.assertEqual(sorted(self.data["not_ranked"]), sorted(n["name"] for n in self.data["neighborhoods"] if not n["enough_data"]))

    def test_names_are_the_layers_own_and_reporting_areas_come_first(self):
        names = [n["name"] for n in self.data["neighborhoods"]]
        self.assertIn("Pioneer Square/International District", names)
        self.assertIn("Northgate/Maple Leaf", names)
        labeled = {n["name"]: n["polygon_label"] for n in self.data["neighborhoods"] if n["polygon_label"]}
        self.assertEqual(labeled, {"South Lake Union": wv.CENTER_NOTE})

    def test_the_university_district_links_to_its_report_and_shows_the_same_count(self):
        ud = next(n for n in self.data["neighborhoods"] if n["name"] == "University District")
        self.assertEqual(ud["full_report_slug"], "bubble-tea-university-district")
        self.assertEqual({n["full_report_slug"] for n in self.data["neighborhoods"] if n is not ud}, {None})
        with open(os.path.join(ROOT, "samples", "bubble-tea-university-district.report.json"), encoding="utf-8") as f:
            report = json.load(f)
        self.assertEqual(len(report["rivals"]), ud["measures"]["shop_count"])      # one list: both pages count the same shops
        self.assertEqual(sorted(r["name"] for r in report["rivals"]), sorted(s["name"] for s in ud["shops"]))

    def test_the_web_copy_is_current(self):
        web = os.path.join(ROOT, "web", "public", "samples", "bubble-tea.where.json")
        if not os.path.exists(web):
            self.skipTest("the web app has no copy yet")
        with open(web, encoding="utf-8") as f:
            self.assertEqual(json.load(f), self.data, "run: cd web && npm run sync:report")


if __name__ == "__main__":
    unittest.main()
