"""The report contract (viewmodel.ReportView) on the shipped sample.

Run: python -m unittest discover -s tests -v
Standard library only, no network. The three contract tests asked for:
  - every field is filled for the sample;
  - a banned word outside for_marketers fails;
  - no excerpt in the report is missing from the sample.
Plus: the copy rules, the committed report and schema are current, and the template path stands on its own.
"""
from __future__ import annotations

import copy
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]

try:
    import export_report
    import viewmodel as vm
    READY = True
except ImportError:  # pydantic not installed
    READY = False

SAMPLE = os.path.join(ROOT, "samples", "bubble-tea-university-district.json")
PLAIN = os.path.join(ROOT, "samples", "bubble-tea-university-district.plain.json")
REPORT = os.path.join(ROOT, "samples", "bubble-tea-university-district.report.json")
SCHEMA = os.path.join(ROOT, "schema", "report.schema.json")
BANNED_WORDS = ["4P", "4Ps", "ERRC", "KPI", "quadrant", "segment", "segments", "wildcard", "playbook",
                "opportunity score", "deep set", "log scale"]


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def empties(x, path="$"):
    """Paths whose value is missing: None, an empty string, or an empty list or object."""
    if x is None or x == "" or x == [] or x == {}:
        yield path
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from empties(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from empties(v, f"{path}[{i}]")


# The only places a value may be missing, and why.
MAY_BE_EMPTY = [
    (r"\.rivals\[\d+\]\.price$", "no price found for this shop: null, never a guess"),
    (r"\.rivals\[\d+\]\.complaints$", "nothing was complained about twice"),
    (r"\.excerpt$", "the sample holds no excerpt for this item"),
    (r"\.proof\.excerpts$", "the sample holds no excerpt: counts and source links carry the proof"),
    (r"\.sentiment$", "excerpt cited by an insight, tone not recorded"),
    (r"\.out_of$", "a count with no denominator"),
    (r"\.note$", "price taken from the shop's own menu"),
    (r"\.customers\.wishes\[\d+\]\.excerpt$", "the sample holds no excerpt for this wish"),
    (r"\.for_marketers\.errc\.\w+\[\d+\]\.evidence$", "the evidence was a review quote the sample withheld"),
]


@unittest.skipUnless(READY, "pydantic not installed")
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample, cls.plain = load(SAMPLE), load(PLAIN)
        cls.view = vm.build_report_view(cls.sample, cls.plain)
        cls.data = cls.view.model_dump(mode="json")


class ContractTest(Base):
    def test_every_field_is_filled(self):
        on_map_only = {i for i, r in enumerate(self.data["rivals"]) if r["reviews_read"] == 0}
        missing = []
        for path in empties(self.data):
            m = re.match(r"\$\.rivals\[(\d+)\]\.(loves|complaints|excerpts)$", path)
            if m and int(m.group(1)) in on_map_only:
                continue      # we did not read this shop's reviews, so there is nothing to show
            if not any(re.search(rx, path) for rx, _ in MAY_BE_EMPTY):
                missing.append(path)
        self.assertEqual(missing, [])

    def test_shape(self):
        v = self.view
        self.assertEqual(v.verdict, "go_with_twist")
        self.assertEqual(len(v.reasons), 3)
        self.assertTrue(3 <= len(v.recipe) <= 5)
        self.assertEqual(len(v.rivals), 20)
        self.assertEqual(sum(g.count for g in v.rival_groups), 20)
        self.assertEqual({r.group for r in v.rivals}, {"strong_popular", "loved_small", "busy_slipping", "struggling"})
        self.assertEqual({s.kind for s in v.recipe}, {"playbook", "claude_idea"})
        self.assertEqual({s.timing for s in v.recipe}, {"do_first", "next", "later"})
        self.assertEqual(len(v.this_week.captions), 3)
        self.assertTrue(2 <= len(v.watch_outs) <= 3)
        self.assertEqual(v.verdict_sentence, "Yes, if you win on fresh taste, real sweetness control and late hours.")
        self.assertEqual(v.this_week.label, "Week of Dec 12, 2026, from the sample")
        self.assertEqual(v.price_tip.to_do, "Check the menu boards at 2 or 3 nearby shops before you set your price.")
        self.assertEqual({r.depth for r in v.rivals}, {"read", "map_only"})
        self.assertEqual(sum(r.depth == "read" for r in v.rivals), 6)
        self.assertEqual(v.proof.snapshot_date, "2026-12-12")
        self.assertEqual(v.proof.disclaimer, "Based on public reviews. A snapshot, not an endorsement or criticism.")
        self.assertEqual(v.price_tip.our_price, 6.25)
        self.assertEqual(v.price_tip.typical_price, 6.3)

    def test_banned_word_outside_for_marketers_fails(self):
        self.assertEqual(vm.copy_problems(self.view), [])
        places = [("reasons", 0, "headline"), ("recipe", 1, "why"), ("customers", "complaints", 0, "sentence"),
                  ("rivals", 0, "status_plain"), ("this_week", "captions", 0, "caption"), ("proof", "method_notes", 0),
                  ("verdict_sentence",), ("price_tip", "sentence"), ("reasons", 2, "proof", "summary"),
                  ("watch_outs", 0, "sentence"), ("price_tip", "to_do"), ("this_week", "label"), ("rivals", 0, "distance_text")]
        for word in BANNED_WORDS:
            for place in places:
                with self.subTest(word=word, place=place):
                    data = copy.deepcopy(self.data)
                    node = data
                    for key in place[:-1]:
                        node = node[key]
                    node[place[-1]] = f"Our {word} says yes."
                    self.assertTrue(any("jargon" in p for p in vm.copy_problems(data)), vm.copy_problems(data))

    def test_banned_words_are_allowed_inside_for_marketers(self):
        data = copy.deepcopy(self.data)
        data["for_marketers"]["four_p"]["product"] = "4P, ERRC, KPI, quadrant, segment, wildcard, playbook, opportunity score."
        self.assertEqual(vm.copy_problems(data), [])
        self.assertTrue(self.data["for_marketers"]["playbook_refs"])

    def test_enum_codes_are_not_copy(self):
        # recipe.kind is "playbook" by contract; it is a code for the UI, never shown as a word
        self.assertIn("playbook", {s["kind"] for s in self.data["recipe"]})
        self.assertFalse(any(path.endswith(".kind") for path, _ in vm.copy_strings(self.data)))

    def test_no_excerpt_is_missing_from_the_sample(self):
        self.assertEqual(vm.foreign_excerpts(self.view, self.sample), [])
        self.assertGreater(len(vm.all_excerpts(self.data)), 20)
        data = copy.deepcopy(self.data)
        data["reasons"][0]["proof"]["excerpts"] = [{"rival": "Boba Up", "text": "A quote nobody wrote.", "source": "Yelp",
                                                    "month": "2026-11", "sentiment": "con"}]
        self.assertEqual(vm.foreign_excerpts(data, self.sample), ["Boba Up: A quote nobody wrote."])
        data = copy.deepcopy(self.data)      # a real excerpt pinned on the wrong shop is also foreign
        data["rivals"][0]["excerpts"][0]["rival"] = "Sip House"
        self.assertEqual(len(vm.foreign_excerpts(data, self.sample)), 1)

    def test_committed_report_holds_only_sample_excerpts(self):
        self.assertEqual(vm.foreign_excerpts(load(REPORT), self.sample), [])


class CopyRulesTest(Base):
    def flagged(self, data, needle):
        found = vm.copy_problems(data)
        self.assertTrue(any(needle in p for p in found), f"expected {needle!r} in {found}")

    def test_long_sentence_fails(self):
        data = copy.deepcopy(self.data)
        data["reasons"][0]["meaning"] = " ".join(["word"] * 20) + "."
        self.flagged(data, "sentence has 20 words")
        data["reasons"][0]["meaning"] = " ".join(["word"] * 19) + ". " + " ".join(["word"] * 19) + "."
        self.assertEqual(vm.copy_problems(data), [])

    def test_number_needs_a_reference_point(self):
        data = copy.deepcopy(self.data)
        data["reasons"][0]["number_phrase"] = "46 complaints"
        self.flagged(data, "needs a number with a comparison")
        data["reasons"][0]["number_phrase"] = "many complaints"
        self.flagged(data, "needs a number with a comparison")
        for r in self.view.reasons:
            self.assertRegex(r.number_phrase, r"\d+ of (the )?\d+")

    def test_reasons_cover_the_yes_and_the_twist(self):
        demand, late, quality = self.view.reasons
        self.assertEqual(demand.headline, "Customers here come back")
        self.assertEqual([(c.value, c.out_of) for c in demand.proof.counts], [(49, 303), (41, 303), (33, 303)])
        self.assertEqual((late.proof.counts[0].value, late.proof.counts[0].out_of), (3, 20))
        texts = [c.text for c in quality.proof.counts]
        for needle in ("sweetness at 3 of 5", "toppings at 2 of 5", "46 of 213", "167 of 213"):
            self.assertTrue(any(needle in t for t in texts), needle)
        self.assertLessEqual(len(quality.proof.excerpts), 1)

    def test_watch_outs_have_a_number_and_proof(self):
        for x in self.view.watch_outs:
            self.assertRegex(x.sentence, r"\d")
            self.assertTrue(x.proof.counts and x.proof.sources)
        self.assertEqual(self.view.watch_outs[0].proof.counts[0].out_of, 20)
        data = copy.deepcopy(self.data)
        data["watch_outs"][0]["sentence"] = "Many shops sell bubble tea here."
        self.flagged(data, "needs a number")

    def test_trend_claims_say_they_are_not_seattle_data(self):
        phrase = "trend articles are national or global, not seattle data"
        trend_urls = {s.url for s in self.view.proof.sources_by_section["trends"]}
        relying = [s for s in self.view.recipe if trend_urls & {x.url for x in s.proof.sources}]
        self.assertTrue(relying)
        for step in relying:
            self.assertIn(phrase, step.proof.summary.lower())
        self.assertIn(phrase, " ".join(self.view.proof.method_notes).lower())
        self.assertIn(phrase, self.view.for_marketers.trend_note.lower())
        data = copy.deepcopy(self.data)
        step = next(s for s in data["recipe"] if trend_urls & {x["url"] for x in s["proof"]["sources"]})
        step["proof"]["summary"] = "From 6 menus and 8 trend articles."
        self.flagged(data, "relies on trend articles")

    def test_distance_is_measured_from_the_middle_of_all_shops(self):
        import statistics
        universe = self.sample["stages"]["competitors"]["data"]["universe"]
        center = self.view.area_center
        self.assertEqual(center.lat, round(statistics.median(p["lat"] for p in universe), 6))
        self.assertEqual(center.lon, round(statistics.median(p["lng"] for p in universe), 6))
        for r in self.view.rivals:
            self.assertIsNotNone(r.distance_miles, r.name)
            self.assertRegex(r.distance_text, r"^(under 0\.1|\d+\.\d) mi away$")
            self.assertEqual(r.lat, round(r.lat, 6))
            self.assertEqual(r.lon, round(r.lon, 6))
        near = [r for r in self.view.rivals if r.distance_miles <= 0.5]
        self.assertGreaterEqual(len(near), 17)          # nearly all sit within half a mile of the middle

    def test_a_complaint_excerpt_is_named_in_the_complaints_line(self):
        for r in self.view.rivals:
            if any(e.sentiment == "con" for e in r.excerpts):
                self.assertTrue(r.complaints, r.name)
        bear = next(r for r in self.view.rivals if r.id == "oh-bear-cafe-teahouse")
        self.assertEqual(bear.complaints, ["coffee that misses at times"])
        data = copy.deepcopy(self.data)
        shop = next(r for r in data["rivals"] if r["id"] == "oh-bear-cafe-teahouse")
        shop["complaints"] = []
        self.flagged(data, "complaint excerpt is shown but the complaints line is empty")
        # the plain block cannot leave out the topic of a complaint excerpt, or complain about a topic the reviews do not
        for bad in ([], [{"theme": "wait time", "line": "slow at times"}], [{"theme": "parking", "line": "no parking"}],
                    [{"theme": "staff/service", "line": "curt service"}], ["coffee that misses at times"]):
            plain = copy.deepcopy(self.plain)
            plain["rivals"]["oh-bear-cafe-teahouse"]["complaints"] = bad
            with self.subTest(complaints=bad), self.assertRaises(ValueError):
                vm.build_report_view(self.sample, plain)

    def test_alerts_on_few_reviews_say_small_sample(self):
        for a in self.view.this_week.alerts:
            if a.recent_reviews < 10:
                self.assertTrue(a.sentence.rstrip(".").endswith("a small sample"), a.sentence)
        data = copy.deepcopy(self.data)
        data["this_week"]["alerts"][0]["sentence"] = "In the last 30 days Boba Up averaged 3.6 stars from 5 reviews."
        self.flagged(data, "must end with 'a small sample'")
        data["this_week"]["alerts"][0]["recent_reviews"] = 12
        self.assertEqual(vm.copy_problems(data), [])

    def test_claims_the_data_cannot_back_are_gone(self):
        text = json.dumps(self.data, ensure_ascii=False).lower()
        self.assertNotIn("busiest in the afternoon", text)
        for wish in self.view.customers.wishes:
            self.assertNotIn("location", wish.wish.lower())
            if wish.excerpt:
                self.assertNotIn("location", wish.excerpt.text.lower())
        comfort = self.view.customers.wishes[-1]
        self.assertEqual((comfort.count, comfort.excerpt), (1, None))     # one review asks for it; no excerpt to show

    def test_recipe_why_is_one_sentence_with_a_number(self):
        for step in self.view.recipe:
            self.assertEqual(len(vm.sentences(step.why)), 1, step.why)
            self.assertRegex(step.why, r"\d")
        data = copy.deepcopy(self.data)
        data["recipe"][0]["why"] = "People complain. A lot."
        self.flagged(data, "one sentence with one number")

    def test_numbers_come_from_the_sample(self):
        self.assertEqual(vm.ungrounded_numbers(self.view, self.sample), [])
        data = copy.deepcopy(self.data)
        data["reasons"][0]["meaning"] = "About 72% of shops get this wrong."
        self.assertEqual(len(vm.ungrounded_numbers(data, self.sample)), 1)

    def test_love_comes_before_complaints(self):
        for r in self.view.rivals:
            if r.complaints:
                self.assertTrue(r.loves, r.name)
            if any(e.sentiment == "pro" for e in r.excerpts):
                self.assertEqual(r.excerpts[0].sentiment, "pro", r.name)
        fields = list(vm.Rival.model_fields)
        self.assertLess(fields.index("loves"), fields.index("complaints"))   # the order the schema and JSON carry
        data = copy.deepcopy(self.data)
        shop = next(r for r in data["rivals"] if r["complaints"])
        shop["loves"] = []
        self.flagged(data, "complaints shown without what people love")
        data = copy.deepcopy(self.data)
        shop = next(r for r in data["rivals"] if len(r["excerpts"]) == 3)
        shop["excerpts"].reverse()
        self.flagged(data, "praise must come first")

    def test_alerts_never_mention_people_staff_or_hygiene(self):
        self.assertTrue(self.view.this_week.alerts)
        for bad in ("The staff seemed rushed.", "A customer says the owner was short with her.", "Reviews mention a dirty counter.",
                    "One employee was working.", "Reviews mention hygiene."):
            data = copy.deepcopy(self.data)
            data["this_week"]["alerts"][0]["sentence"] = bad
            self.flagged(data, "mentions people, staff or hygiene")

    def test_alerts_need_enough_recent_reviews(self):
        watch = {r["name"]: r for r in self.sample["stages"]["signals"]["data"]["rival_watch"]}
        for a in self.view.this_week.alerts:
            self.assertGreaterEqual(watch[a.rival]["last_30d_count"], 3)
            self.assertRegex(a.sentence, r"from \d+ reviews")

    def test_named_shops_are_not_shown_through_staff_or_hygiene_complaints(self):
        for r in self.view.rivals:
            for line in r.complaints + [r.status_plain]:
                self.assertIsNone(vm.PEOPLE_STAFF_HYGIENE.search(line), f"{r.name}: {line}")

    def test_customer_facing_copy_never_names_a_rival(self):
        data = copy.deepcopy(self.data)
        data["this_week"]["captions"][0]["caption"] = "Fresher than Boba Up, every day."
        self.flagged(data, "names a rival")

    def test_every_proof_has_counts_and_source_links(self):
        proofs = [r.proof for r in self.view.reasons] + [s.proof for s in self.view.recipe] \
            + [x.proof for x in self.view.watch_outs] \
            + [c.proof for c in self.view.customers.complaints + self.view.customers.loves]
        self.assertTrue(any(not p.excerpts for p in proofs), "the sample has items with no excerpt")
        for p in proofs:
            self.assertTrue(p.summary and p.counts and p.sources)
            self.assertLessEqual(len(p.excerpts), 1)
            for c in p.counts:
                self.assertRegex(c.text, r"\d")
        for section, links in self.view.proof.sources_by_section.items():
            self.assertTrue(links, section)


class ExportTest(Base):
    def test_committed_report_is_current(self):
        self.assertEqual(load(REPORT), self.data, "run: python tools/export_report.py")

    def test_committed_schema_is_current(self):
        self.assertEqual(load(SCHEMA), export_report.schema(), "run: python tools/export_report.py")

    def test_report_file_validates_against_the_contract(self):
        vm.ReportView.model_validate(load(REPORT))
        broken = load(REPORT)
        broken["verdict"] = "maybe"
        with self.assertRaises(ValueError):
            vm.ReportView.model_validate(broken)
        extra = load(REPORT)
        extra["surprise"] = 1
        with self.assertRaises(ValueError):
            vm.ReportView.model_validate(extra)

    def test_schema_names_every_section_and_has_no_optional_keys(self):
        schema = load(SCHEMA)
        self.assertEqual(set(schema["required"]), set(schema["properties"]))
        for name, d in schema["$defs"].items():
            self.assertEqual(set(d.get("required", [])), set(d.get("properties", {})), name)
        self.assertEqual(schema["properties"]["verdict"]["enum"], ["go", "go_with_twist", "no_go"])

    def test_web_copy_of_the_report_is_current(self):
        web_copy = os.path.join(ROOT, "web", "public", "samples", os.path.basename(REPORT))
        if not os.path.exists(web_copy):
            self.skipTest("web/ not set up")
        self.assertEqual(load(web_copy), load(REPORT), "run: cd web && npm run sync:report")

    def test_export_has_no_problems(self):
        _, _, problems = export_report.build(SAMPLE)
        self.assertEqual(problems, [])


class TemplateAndPlainBlockTest(Base):
    def test_templates_alone_meet_the_copy_rules(self):
        view = vm.build_report_view(self.sample, {})
        self.assertEqual(vm.copy_problems(view), [])
        self.assertEqual(vm.foreign_excerpts(view, self.sample), [])
        self.assertEqual(vm.ungrounded_numbers(view, self.sample), [])
        self.assertEqual(view.verdict_sentence, "Yes, if you compete on taste and late hours.")
        self.assertEqual([r.headline for r in view.reasons][:2], ["Customers here come back", "People complain about how the drinks taste"])
        self.assertNotEqual(view.reasons[2].headline, self.view.reasons[2].headline)
        self.assertTrue(2 <= len(view.watch_outs) <= 3)
        for a in view.this_week.alerts:
            self.assertTrue(a.sentence.endswith("a small sample."))

    def test_a_runs_own_plain_block_is_used(self):
        view = vm.build_report_view({**self.sample, "plain": self.plain})
        self.assertEqual(view.model_dump(mode="json"), self.data)

    def test_plain_block_changes_words_not_facts(self):
        template = vm.build_report_view(self.sample, {})
        for a, b in zip(sorted(template.rivals, key=lambda r: r.id), sorted(self.view.rivals, key=lambda r: r.id)):
            self.assertEqual((a.stars, a.reviews, a.price, a.open_late, a.group, a.excerpts),
                             (b.stars, b.reviews, b.price, b.open_late, b.group, b.excerpts))
        self.assertEqual(template.price_tip.rival_prices, self.view.price_tip.rival_prices)
        self.assertEqual(template.reasons[0].proof, self.view.reasons[0].proof)
        self.assertEqual([(r.id, r.distance_miles, r.depth) for r in template.rivals],
                         [(r.id, r.distance_miles, r.depth) for r in self.view.rivals])

    def test_plain_block_cannot_point_at_things_the_run_lacks(self):
        for bad in ({"rivals": {"no-such-shop": {"loves": ["x"]}}},
                    {"this_week": {"alerts": {"tea-republik": "Tea Republik is slipping."}}},   # 2 recent reviews: no alert
                    {"reasons": [{"about": "theme:parking"}] * 3},
                    {"recipe": [{"play": 99}] * 3},
                    {"customers": {"complaints": [{"theme": "parking"}]}},
                    {"customers": {"wishes": [{"index": 9, "wish": "A drive-through"}]}},
                    {"customers": {"wishes": [{"shops": {"macu-tea": ["A drive-through"]}, "wish": "A drive-through"}]}},
                    {"watch_outs": [{"about": "calendar:no_such_event"}, {"about": "crowd"}]},
                    {"reasons": [{"about": ["theme:taste", "theme:parking"]}] * 3},
                    {"headline": "typo"}):
            with self.subTest(plain=bad), self.assertRaises(ValueError):
                vm.build_report_view(self.sample, bad)

    def test_raw_runs_are_sanitized_before_anything_is_shown(self):
        from test_sample_safety import synthetic_run
        doc = vm.as_sample(synthetic_run())
        profile = doc["stages"]["profiles"]["data"][0]
        self.assertNotIn("reviews", profile)
        self.assertLessEqual(len(profile["excerpts"]), 3)
        self.assertIs(vm.as_sample(self.sample), self.sample)

    def test_only_the_shipped_sample_is_labeled_as_the_sample(self):
        self.assertTrue(vm.Facts(self.sample, from_sample=True).from_sample)
        week = vm.this_week(vm.Facts(self.sample, from_sample=False), vm.Words({}))
        self.assertEqual(week.label, "Week of Dec 12, 2026")


if __name__ == "__main__":
    unittest.main()
