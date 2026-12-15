"""The report contract (viewmodel.ReportView) on the shipped sample.

Run: python -m unittest discover -s tests -v
Standard library only, no network. The three contract tests asked for:
  - every field is filled for the sample;
  - a banned word outside for_marketers fails;
  - no excerpt in the report is missing from the sample.
Plus: the copy rules, the committed report and schema are current, and the template path stands on its own.
Fair evidence: the area's edge, how sure each claim is, ranges, fluke odds, and plain copy with no typed numbers.
"""
from __future__ import annotations

import copy
import json
import math
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]

try:
    import export_report
    import money as ledger
    import viewmodel as vm
    READY = True
except ImportError:  # pydantic not installed
    READY = False

SAMPLE = os.path.join(ROOT, "samples", "bubble-tea-university-district.json")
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
    (r"\.recipe\[\d+\]\.why$", "the step's own line would only repeat a reason, so it is left out"),
    (r"\.note$", "price taken from the shop's own menu"),
    (r"\.customers\.wishes\[\d+\]\.excerpt$", "the sample holds no excerpt for this wish"),
    (r"\.for_marketers\.errc\.\w+\[\d+\]\.evidence$", "the evidence was a review quote the sample withheld"),
    (r"\.counts\[\d+\]\.range$", "a range is only given for a share of a sample, not for a count of all shops or a raw total"),
    (r"\.(watch_outs|recipe|reasons)\[\d+\]\.proof\.how_sure$", "a dated fact from a public source, not a market claim"),
    (r"wishes\[\d+\]\.how_sure\.shops_(agreeing|total)$", "the run does not record which shops a wish came from"),
    (r"\.rivals\[\d+\]\.(window|status|status_label|adjusted_stars)$", "set only for shops whose reviews we read"),
    (r"\.rivals\[\d+\]\.fluke$", "no reviews in the last 30 days, or a shop we did not read"),
    (r"\.fluke\.sentence$", "no dip: the last 30 days are level with or above the older reviews"),
    (r"\.fluke\.(odds|one_in|earlier_stars)$", "too few older reviews to draw from"),
    (r"\.alerts\[\d+\]\.one_in$", "no random draw was as low: fewer than 1 in 10,000"),
    (r"\.how_sure\.caveat$", "only a count of every shop carries a caveat about the listing"),
    (r"\.supply_gaps\[\d+\]\.proof\.excerpts$", "a count from posted hours has no review to quote"),
    (r"\.topics\[\d+\]\.(praise_lift|praise_range|praise_sentence)$", "fewer than 10 reviews praise this topic"),
    (r"\.topics\[\d+\]\.close_call$", "no threshold within 0.1 would change this topic's group"),
    (r"\.recipe\[\d+\]\.hunch_id$", "a catalog play that rests on no tested hunch"),
    (r"\.no_clear_link\[\d+\]\.(close_call|praise_lift|praise_range|praise_sentence)$",
     "a topic in no group has no cut-off to hinge on; praise needs 10 mentions"),
    (r"\.stars_at_stake\.no_clear_link(_sentence)?$", "every Win here and Must match topic has a range clear of zero"),
    (r"\.stars_at_stake\.not_enough_(data|sentence)$", "every topic has 10 or more complaints"),
    (r"\.stars_at_stake\.groups\[\d+\]\.topics$", "no topic falls in this group"),
    (r"\.(busy_hours|features)\.sources\[\d+\]\.url$", "a SerpApi lookup has no public page to link to"),
    (r"\.features\.(counts\[\d+\]|study_friendly)\.shops$", "Google's listings did not say: unknown, never zero"),
    (r"\.new_arrivals\.arrivals\[\d+\]\.matched_shop$", "the license matches no shop our map search listed"),
    (r"\.fluke\.compared_with$", "too little history of the same source to compare with"),
    (r"\.rivals\[\d+\]\.(group|stars|reviews|adjusted_stars)$", "Google listed the shop without a rating and a lookup by place id found none"),
    (r"^\$\.also_nearby$", "every shop the search listed sits inside the area's edge in this run"),
    (r"(^\$\.area_radius_miles|\.area_drawn\.radius_miles)$", "the area is the neighborhood's polygon: a radius is only the fallback"),
    (r"\.hunches\[\d+\]\.checks\[\d+\]\.args$", "a check that takes no arguments, such as the late check"),
    (r"\.money_check\.inputs\[\d+\]\.value$", "rent and other fixed costs have no default: the owner's own number"),
    (r"\.money_check\.inputs\[\d+\]\.hint$", "only a number with no default needs a hint on where to find it"),
    (r"\.money_check\.inputs\[\d+\]\.(range|fetched_at)$", "only a researched default has a range from two sources"),
    (r"\.money_check\.inputs\[\d+\]\.(source_url|sources)$", "from this report, our labeled assumption, or the owner's own number"),
    (r"\.money_check\.outputs\[\d+\]\.(value|shown)$", "needs the owner's rent: the state says add_rent"),
    (r"\.money_check\.what_if\[\d+\]\.break_even_drinks_per_day$", "needs the owner's rent"),
    (r"\.money_check\.late_evidence\.sources\[\d+\]\.url$", "a SerpApi lookup has no public page to link to"),
]


@unittest.skipUnless(READY, "pydantic not installed")
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = load(SAMPLE)
        cls.plain = vm.saved_plain(cls.sample)          # the words the engine wrote, carried in the sample's plain stage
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
        signals = self.sample["stages"]["signals"]["data"]
        self.assertEqual(v.verdict, "go_with_twist")
        self.assertEqual(len(v.reasons), 3)
        self.assertTrue(3 <= len(v.recipe) <= 5)
        self.assertEqual(len(v.rivals), signals["universe_size"])
        rated = [r for r in v.rivals if r.stars is not None]
        self.assertEqual(sum(g.count for g in v.rival_groups), len(rated))          # a shop with no rating is in no group
        self.assertEqual([n.name for n in v.also_nearby], [n["name"] for n in signals["area"]["also_nearby"]])
        self.assertEqual((v.area_drawn.kind, v.area_drawn.name, v.area_drawn.buffer_miles, v.area_radius_miles),
                         ("polygon", "University District", 0.1, None))            # the neighborhood, not a circle
        self.assertIn("67cfe2dd8f0b475891b8feba89037303", v.area_drawn.source.url)
        self.assertEqual([(n.name, n.edge_text) for n in v.also_nearby], [("Young Tea", "0.7 mi past the neighborhood's edge")])
        self.assertEqual({r.group for r in rated}, {"strong_popular", "loved_small", "busy_slipping", "struggling"})
        self.assertLessEqual({s.kind for s in v.recipe}, {"playbook", "claude_idea"})
        self.assertLessEqual({s.timing for s in v.recipe}, {"do_first", "next", "later"})
        self.assertEqual(v.recipe[0].timing, "do_first")
        self.assertEqual(len(v.this_week.captions), 3)
        self.assertTrue(2 <= len(v.watch_outs) <= 3)
        self.assertEqual(v.verdict_sentence, self.plain["verdict_sentence"])        # the words the engine wrote
        self.assertTrue(v.verdict_sentence.startswith("Yes, if "))                  # go with a twist
        self.assertEqual(v.this_week.label, "Week of Dec 13, 2026, from the sample")
        self.assertEqual(v.price_tip.to_do, "Check the menu boards at 2 or 3 nearby shops before you set your price.")
        self.assertEqual({r.depth for r in v.rivals}, {"read", "map_only"})
        self.assertEqual(sum(r.depth == "read" for r in v.rivals), 6)
        self.assertEqual(v.proof.snapshot_date, "2026-12-13")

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
            self.assertRegex(r.number_phrase, r"\d")
            self.assertRegex(r.number_phrase, vm.REFERENCE_POINT)

    def test_a_reason_carries_the_stance_of_the_clause_it_supports(self):
        """Each reason card leads with "Do this" or "Test this first": the stance of the first verdict clause that
        shares a fact with it. The words stay the engine's (viewmodel.STANCE_LABEL)."""
        clauses = self.plain["verdict_clauses"]
        for written, reason in zip(self.plain["reasons"], self.view.reasons):
            used = {x for k in ("headline", "number_phrase", "meaning") for x in vm.SLOT.findall(written.get(k) or "")}
            want = next(c["stance"] for c in clauses if used & set(c["fact_ids"]))
            self.assertEqual((reason.stance, reason.stance_label), (want, vm.STANCE_LABEL[want]), reason.headline)
        self.assertEqual([r.stance for r in self.view.reasons], ["commit", "commit", "test"])
        # Python's own templates have no clauses: the card then leads with nothing
        bare = vm.build_report_view(self.sample, {})
        self.assertTrue(all(r.stance is None and r.stance_label is None for r in bare.reasons))

    def test_reasons_carry_proof_and_a_joint_point_is_as_sure_as_its_weakest_part(self):
        f = vm.Facts(self.sample)
        order = ("strong", "fair", "thin")
        for written, reason in zip(self.plain["reasons"], self.view.reasons):
            abouts = written["about"] if isinstance(written["about"], list) else [written["about"]]
            self.assertTrue(reason.proof.counts and reason.proof.sources, reason.headline)
            self.assertLessEqual(len(reason.proof.excerpts), 1)
            levels = [f.evidence(a).how_sure.level for a in abouts if f.evidence(a).how_sure]
            self.assertEqual(reason.proof.how_sure.level, max(levels, key=order.index), reason.headline)
            self.assertIn(reason.proof.how_sure.level, ("strong", "fair"))            # a reason never rests on thin proof
            self.assertEqual(reason.proof.counts[0], f.evidence(abouts[0]).counts[0])  # the main proof comes first
        who = f.evidence("who")
        shares = [c for c in who.counts if not c.raw]
        self.assertTrue(all(c.out_of == 100 for c in shares))                         # balanced shares first, each shop counted equally
        self.assertTrue(who.counts[-1].raw)                                           # then the raw total, marked raw
        self.assertEqual(who.counts[-1].out_of, self.view.customers.reviews_read)

    def test_watch_outs_have_a_number_and_proof(self):
        for x in self.view.watch_outs:
            self.assertRegex(x.sentence, r"\d")
            self.assertTrue(x.proof.counts and x.proof.sources)
        crowd = vm.Facts(self.sample).evidence("crowd")
        self.assertEqual(crowd.counts[0].out_of, len(self.view.rivals))
        text = json.dumps(self.data, ensure_ascii=False).lower()
        self.assertNotIn("campus empties", text)                                      # the data does not measure that
        self.assertTrue(any("Many students leave" in c.what for c in self.view.this_week.calendar))
        data = copy.deepcopy(self.data)
        data["watch_outs"][0]["sentence"] = "Many shops sell bubble tea here."
        self.flagged(data, "needs a number")

    def test_trend_claims_say_they_are_not_seattle_data(self):
        phrase = "trend articles are national or global, not seattle data"
        trend_urls = {s.url for s in self.view.proof.sources_by_section["trends"]}
        menus = vm.Facts(self.sample).evidence("menu")                              # the proof that leans on trend articles
        self.assertTrue(trend_urls & {x.url for x in menus.sources})
        self.assertIn(phrase, menus.summary.lower())
        for step in self.view.recipe:
            if trend_urls & {x.url for x in step.proof.sources}:
                self.assertIn(phrase, step.proof.summary.lower())
        self.assertIn(phrase, " ".join(self.view.proof.method_notes).lower())
        self.assertIn(phrase, self.view.for_marketers.trend_note.lower())
        data = copy.deepcopy(self.data)
        data["recipe"][0]["proof"] = {**menus.model_dump(mode="json"), "summary": "From 6 menus and 8 trend articles."}
        self.flagged(data, "relies on trend articles")

    def test_distance_is_measured_from_the_middle_of_all_shops(self):
        import area
        shape = area.shape("University District")
        center = self.view.area_center                                            # the middle of the neighborhood's polygon
        self.assertEqual((center.lat, center.lon), (round(shape["centroid"]["lat"], 6), round(shape["centroid"]["lng"], 6)))
        self.assertTrue(area.inside(shape["polygons"], center.lat, center.lon))
        self.assertIn("Distance is a straight line from the middle of the neighborhood.", self.view.proof.method_notes)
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
        shop = next(r for r in self.view.rivals if any(e.sentiment == "con" for e in r.excerpts))
        self.assertEqual(shop.complaints, [c["line"] for c in self.plain["rivals"][shop.id]["complaints"]])
        data = copy.deepcopy(self.data)
        next(r for r in data["rivals"] if r["id"] == shop.id)["complaints"] = []
        self.flagged(data, "complaint excerpt is shown but the complaints line is empty")
        # the plain block cannot leave out the topic of a complaint excerpt, or complain about a topic the reviews do not
        for bad in ([], [{"theme": "parking", "line": "no parking"}], [{"theme": "staff/service", "line": "curt service"}],
                    ["a bare line with no theme"]):
            plain = copy.deepcopy(self.plain)
            plain["rivals"][shop.id]["complaints"] = bad
            with self.subTest(complaints=bad), self.assertRaises(ValueError):
                vm.build_report_view(self.sample, plain)

    def test_alerts_on_few_reviews_say_small_sample(self):
        for a in self.view.this_week.alerts:
            if a.recent_reviews < 10:
                self.assertTrue(a.sentence.rstrip(".").endswith("a small sample"), a.sentence)
        data = copy.deepcopy(self.data)
        data["this_week"]["alerts"][0]["sentence"] = "Over the past month its 3 new reviews average 2.3 stars."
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
        for name, profile in ((p["place"]["name"], p) for p in self.sample["stages"]["profiles"]["data"]):
            for e in profile["excerpts"]:
                self.assertNotRegex(e["text"].lower(), r"\blocations?\b", name)   # a wish for a shop elsewhere is not shown

    def test_single_review_wishes_sit_in_the_proof_drawer(self):
        for wish in self.view.customers.wishes:
            self.assertGreaterEqual(wish.count, 2, wish.wish)
        single = self.view.proof.single_review_wishes
        asked = [w for w in self.sample["stages"]["analysis"]["data"]["wishes"] if not vm.ASKS_FOR_A_LOCATION.search(w["wish"])]
        self.assertEqual(len(single), sum(1 for w in asked if w["count"] < 2))
        self.assertEqual(len(self.view.customers.wishes), sum(1 for w in asked if w["count"] >= 2))
        self.assertTrue(all(x.count == 1 for x in single))
        for x in single + self.view.customers.wishes:
            self.assertEqual(x.how_sure.level, "thin")              # a handful of reviews is thin evidence, and says so

    def test_a_why_that_repeats_a_reason_is_left_out(self):
        """R4b: a step's why adds something the three reasons do not already say, or it is left out."""
        given = {"taste_stars_lost", "service_stars_lost", "late_weeknight", "hours_shops"}
        self.assertTrue(vm.repeats_a_reason({"why": "A taste complaint goes with about {taste_stars_lost} fewer stars."}, given))
        self.assertFalse(vm.repeats_a_reason({"why": "The typical shop replies to only {reply_share} reviews."}, given))
        self.assertFalse(vm.repeats_a_reason({"why": "Late shops stay at {late_busy_share} of peak, and {late_weeknight} open late."}, given))
        self.assertFalse(vm.repeats_a_reason({"why": "No number here."}, given))
        self.assertFalse(vm.repeats_a_reason(None, given))
        said = " ".join(r.number_phrase for r in self.view.reasons)
        whys = [s.why for s in self.view.recipe]
        self.assertIn(None, whys)                                    # the taste and service steps repeated their reasons
        self.assertTrue(any(whys))
        for why in filter(None, whys):
            numbers = set(re.findall(r"\d+(?:\.\d+)?", why))
            self.assertTrue(numbers - set(re.findall(r"\d+(?:\.\d+)?", said)), why)     # each line left says a number the reasons do not

    def test_a_count_shown_alone_carries_its_total(self):
        """R4b: "3 shops" of how many? A fact chip shows a count with its total; the slot text stays bare."""
        import facts
        table = vm.fact_table(vm.Facts(self.sample))
        known = facts.by_id(table)
        self.assertEqual(facts.shown(known["late_weeknight"], known), f"{known['late_weeknight']['value']} of {known['hours_shops']['value']}")
        self.assertEqual(known["late_weeknight"]["text"], str(known["late_weeknight"]["value"]))       # what fills a {slot} is unchanged
        self.assertEqual(facts.shown(known["popular_shops"], known), f"{known['popular_shops']['value']} of {known['shops_in_area']['value']}")
        self.assertEqual(facts.shown(known["taste_complaint_shops"], known), f"{known['taste_complaint_shops']['value']} of {known['taste_shops']['value']}")
        self.assertEqual(facts.shown(known["taste_complaints"], known), f"{known['taste_complaints']['value']} of {known['reviews_read']['value']}")
        self.assertEqual(facts.shown(known["taste_shops"], known), f"{known['taste_shops']['value']} of {known['shops_read']['value']}")
        for fid in ("hours_shops", "shops_in_area", "reviews_read", "taste_stars_lost", "taste_complaint_share_of_reviews", "typical_stars", "our_price"):
            self.assertEqual(facts.shown(known[fid], known), known[fid]["text"], fid)                   # a total, a rate or a price reads as it is
        self.assertIsNone(facts.total_of({"id": "late_weeknight", "value": 30, "unit": "shops"}, known))  # never "30 of 20"
        said = {"id": "said_late_any", "value": 7, "unit": "reviews", "n": 240}
        self.assertEqual(facts.shown({**said, "text": "7"}, known), "7 of 240")
        self.assertEqual(facts.shown({"id": "said_late_any_of", "value": 240, "unit": "reviews", "n": 240, "text": "240"}, known), "240")
        clause = next(c for c in self.view.verdict_clauses if any(x.id == "late_weeknight" for x in c.facts))
        self.assertRegex(next(x.text for x in clause.facts if x.id == "late_weeknight"), r"^\d+ of \d+$")
        low = vm.fact_ref(known["waiting_stars_lost_low"], known)
        self.assertEqual(low.text, "no clear effect")                 # the low end of a range that reaches zero, not "-0.4"

    def test_the_windows_come_from_the_settings(self):
        """R4b: "last 30 days" is never typed on a screen: the view carries the window's length."""
        import plays
        import settings
        self.assertEqual(self.view.recent_days, settings.RECENT_DAYS)
        self.assertEqual(self.view.this_week.calendar_days, plays.CALENDAR_DAYS)
        said = json.dumps(self.data)
        self.assertIn(f"the last {settings.RECENT_DAYS} days", said)             # the method note, built from the setting

    def test_every_how_sure_carries_its_basis(self):
        """R5: the line beside a chip ("Based on ...") comes from the view, not from a regex in the UI."""
        self.assertEqual(vm.based_on("Fair evidence: 51 complaints about taste at 6 shops."), "Based on 51 complaints about taste at 6 shops.")
        self.assertEqual(vm.based_on("Strong evidence: a count of all 20 shops."), "Based on a count of all 20 shops.")
        seen = 0

        def walk(x):
            nonlocal seen
            if isinstance(x, dict):
                if {"sentence", "basis", "level"} <= set(x):
                    seen += 1
                    self.assertTrue(x["basis"].startswith("Based on "), x["basis"])
                    self.assertEqual(x["basis"][len("Based on "):], x["sentence"].split(": ", 1)[1])
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(self.data)
        self.assertGreater(seen, 20)

    def test_recipe_why_is_one_sentence_with_a_number(self):
        for step in self.view.recipe:
            if step.why is None:              # left out: it would only repeat a reason (test_a_why_that_repeats_a_reason_is_left_out)
                continue
            self.assertEqual(len(vm.sentences(step.why)), 1, step.why)
            self.assertRegex(step.why, r"\d")
        data = copy.deepcopy(self.data)
        data["recipe"][0]["why"] = "People complain. A lot."
        self.flagged(data, "one sentence with one number")

    def test_numbers_come_from_the_sample(self):
        self.assertEqual(vm.ungrounded_numbers(self.view, self.sample), [])
        data = copy.deepcopy(self.data)
        data["reasons"][0]["meaning"] = "About 7654 shops get this wrong."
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
            self.assertEqual(watch[a.rival]["status"], "Unusual dip")
            self.assertRegex(a.sentence, r"happens (about|less than) 1 time in \d+ by chance \(\d+ reviews\)")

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


class FairEvidenceTest(Base):
    """E1: the area's edge, balanced shares, how sure, ranges, and fluke odds, as the report shows them."""

    def test_market_numbers_count_only_shops_inside_the_edge(self):
        signals = self.sample["stages"]["signals"]["data"]
        universe = self.sample["stages"]["competitors"]["data"]["universe"]
        inside = [p["name"] for p in universe if p.get("in_area", True)]
        outside = [p["name"] for p in universe if not p.get("in_area", True)]
        self.assertEqual((signals["universe_listed"], signals["universe_size"]), (len(universe), len(inside)))
        self.assertEqual([n["name"] for n in signals["area"]["also_nearby"]], outside)
        self.assertEqual(self.view.customers.shops_total, len(inside))
        self.assertEqual({r.name for r in self.view.rivals}, set(inside))
        self.assertEqual({n.name for n in self.view.also_nearby}, set(outside))
        import area
        shape = area.shape("University District")
        for p in universe:                                                             # the edge is the same rule for every shop
            spot = area.locate(shape, p["lat"], p["lng"])
            self.assertEqual((p["in_area"], p["area_where"]), (spot["in_area"], spot["where"]), p["name"])
        self.assertEqual(sorted(signals["area"]["on_boundary_streets"]),
                         sorted(p["name"] for p in universe if p["area_where"] == "boundary street"))
        self.assertEqual(signals["area"]["on_boundary_streets"], self.view.area_drawn.on_boundary_streets)
        self.assertTrue(all(n["edge_miles"] > signals["area"]["buffer_miles"] for n in signals["area"]["also_nearby"]))
        self.assertEqual([p["place"]["name"] for p in self.sample["stages"]["profiles"]["data"]],
                         [p["name"] for p in sorted((p for p in universe if p["in_area"] and p.get("review_count")),
                                                    key=lambda p: -p["review_count"])[:6]])       # the read set is picked inside the area

    def test_every_market_claim_says_how_sure(self):
        claims = [r.proof for r in self.view.reasons] + [x.proof for x in self.view.customers.complaints + self.view.customers.loves]
        for p in claims:
            self.assertIsNotNone(p.how_sure, p.summary)
            self.assertIn(p.how_sure.label, ("Strong", "Fair", "Thin"))
            self.assertTrue(p.how_sure.sentence.startswith(p.how_sure.label + " evidence"))
        for x in self.view.customers.who_comes:
            self.assertIsNotNone(x.how_sure, x.who)
        self.assertEqual(self.view.customers.who_comes[0].how_sure.level, "strong")       # regulars: 136 reviews, 6 of 6 shops
        for h in (p.how_sure for p in claims):                                             # the rule, re-checked on the report
            if h.counted_all:
                continue
            strong = h.n >= 100 and h.shops_agreeing >= 4
            fair = h.n >= 30 or h.shops_agreeing >= 3
            self.assertEqual(h.level, "strong" if strong else "fair" if fair else "thin", h.sentence)

    def test_shares_carry_a_range_and_raw_totals_are_marked(self):
        signals = self.sample["stages"]["signals"]["data"]
        totals = signals["theme_totals"]["taste"]
        taste = vm.Facts(self.sample).evidence("theme:taste")
        share = next(c for c in taste.counts if not c.raw and c.out_of == 100)
        self.assertEqual((share.value, share.raw), (round(totals["negative_share"] * 100), False))
        self.assertLess(share.range.low, share.value)
        self.assertGreater(share.range.high, share.value)
        raw = [c for c in taste.counts if c.raw]
        self.assertEqual([(c.value, c.out_of) for c in raw], [(totals["raw"]["neg"], totals["raw"]["mentions"])])
        self.assertTrue(raw[0].text.startswith("Raw count"))
        who, top = self.view.customers.who_comes[0], max(signals["segments"], key=lambda x: (x["share"], x["mentions"]))
        self.assertEqual((who.per_100, who.raw_mentions, who.raw_reviews, who.reviews_counted),
                         (round(top["share"] * 100), top["raw"]["mentions"], top["raw"]["text_reviews"], top["n"]))
        self.assertTrue(who.range.low <= who.per_100 <= who.range.high)
        self.assertLess(who.reviews_counted, who.raw_reviews)                          # the window counts fewer reviews than we read

    def test_each_read_shop_shows_its_window_and_source_mix(self):
        read = [r for r in self.view.rivals if r.depth == "read"]
        basis = {w["name"]: w for w in self.sample["stages"]["signals"]["data"]["review_basis"]["shops"]}
        self.assertEqual(sum(r.window.reviews for r in read), self.view.customers.reviews_counted)
        for r in read:
            self.assertIn(r.window.months, (12, 24))
            self.assertEqual(r.window.months, basis[r.name]["window_months"])
            self.assertEqual(r.window.months == 24, basis[r.name]["text_reviews_12_months"] < 15, r.name)   # 24 only under 15 reviews in 12
            self.assertEqual(r.window.google + r.window.yelp, r.window.reviews)

    def test_status_is_a_dip_with_its_odds_never_a_rough_patch(self):
        by = {r.id: r for r in self.view.rivals}
        watch = {r["name"]: r for r in self.sample["stages"]["signals"]["data"]["rival_watch"]}
        for r in self.view.rivals:
            if r.depth == "read":
                self.assertEqual(r.status_label, watch[r.name]["status"])
                self.assertEqual(r.status, vm.STATUS[watch[r.name]["status"]])
                if r.status == "quiet":
                    self.assertIsNone(r.fluke)
            else:
                self.assertIsNone(r.status)                                               # a shop we did not read has no status
        self.assertEqual((by["dont-yell-at-me"].status, by["boba-up"].status, by["tea-republik"].status),
                         ("unusual_dip", "possible_dip", "steady"))
        dip = by["boba-up"].fluke
        self.assertEqual(dip.one_in, round(1 / dip.odds))
        self.assertEqual(dip.sentence, f"A dip this deep happens about 1 time in {dip.one_in} by chance ({dip.recent_reviews} reviews).")
        self.assertIn(dip.sentence, by["boba-up"].status_plain)
        deep = by["dont-yell-at-me"].fluke
        words = "less than 1 time in 100" if deep.odds < 0.01 else f"about 1 time in {deep.one_in}"   # no false precision
        self.assertEqual(deep.sentence, f"A dip this deep happens {words} by chance ({deep.recent_reviews} reviews).")
        self.assertIsNone(by["tea-republik"].fluke.sentence)                              # no dip, so no odds to state
        text = json.dumps(self.data).lower() + json.dumps(self.sample["stages"]["signals"]).lower()
        for gone in ("rough patch", "rough_patch", "early warning"):
            self.assertNotIn(gone, text)
        # six shops are tested, so a possible dip somewhere is expected by chance: it stays on the card, no alert
        self.assertEqual([(a.rival, a.status) for a in self.view.this_week.alerts], [("Dont Yell At Me", "unusual_dip")])
        self.assertIn("Only an unusual dip raises an alert.", self.view.proof.method_notes)
        with self.assertRaises(ValueError):                                               # so plain copy cannot write one either
            vm.build_report_view(self.sample, {"this_week": {"alerts": {"boba-up": "Boba Up dipped."}}})

    def test_a_count_of_every_shop_is_strong_with_a_caveat_and_no_range(self):
        f = vm.Facts(self.sample)
        late, crowd, shops = f.evidence("hours:late_night"), f.evidence("crowd"), len(self.view.rivals)
        rated = sum(1 for r in self.view.rivals if r.stars is not None)
        self.assertLessEqual(rated, shops)                        # a shop with no rating on Google is not counted as rated
        for proof, counted, words in ((late, shops, f"a count of all {shops} shops."),
                                      (crowd, rated, f"a count of all {rated} shops" + (" that have a rating." if rated < shops else "."))):
            self.assertTrue(proof.how_sure.counted_all)
            self.assertEqual((proof.how_sure.level, proof.how_sure.n), ("strong", counted))
            self.assertEqual(proof.how_sure.sentence, "Strong evidence: " + words)
            self.assertTrue(all(c.range is None for c in proof.counts[:2]))
        self.assertEqual(late.how_sure.caveat, "Hours are as listed on Google Maps.")
        self.assertIn("as listed on Google Maps", crowd.how_sure.caveat)
        sampled = f.evidence("who").how_sure                                              # a sample keeps the usual rule
        self.assertEqual((sampled.counted_all, sampled.caveat), (False, None))

    def test_groups_use_the_adjusted_rating(self):
        coco = next(r for r in self.view.rivals if r.name == "CoCo Bubble Tea")
        self.assertEqual((coco.stars, coco.reviews), (4.9, 17))
        self.assertLess(coco.adjusted_stars, 4.7)                 # 17 reviews cannot carry a 4.9 on their own
        for r in self.view.rivals:
            if r.stars is None:                                   # no rating on Google: never guessed, and in no group
                self.assertEqual((r.adjusted_stars, r.group, r.reviews), (None, None, None), r.name)
            else:
                self.assertLessEqual(abs(r.adjusted_stars - r.stars), 0.3, r.name)
        # the Google rating is what a card shows; the adjustment is explained in the notes and the proof drawer
        self.assertNotIn("adjusted", " ".join(g.meaning for g in self.view.rival_groups))
        self.assertTrue(any("adjusted for how many reviews it has" in n for n in self.view.proof.method_notes))

    def test_stale_claude_stages_are_declared(self):
        stale = [k for k in ("analysis", "strategy", "moves") if self.sample["stages"][k].get("stale")]
        if stale:
            self.assertIn(vm.STALE_NOTE, self.view.proof.method_notes)
        else:
            self.assertNotIn(vm.STALE_NOTE, self.view.proof.method_notes)


class BusyFeaturesArrivalsTest(Base):
    """E3: busy hours, shop features and new arrivals, each with its source and the date it was fetched."""

    def test_busy_hours_are_relative_and_say_so(self):
        b = self.view.busy_hours
        self.assertTrue(b.available)
        busy = self.sample["stages"]["signals"]["data"]["busy_hours"]
        self.assertEqual((b.shops_with_data, b.shops_total), (busy["shops_with_data"], len(self.view.rivals)))
        self.assertLess(b.shops_with_data, b.shops_total)
        self.assertEqual(b.summary, f"Google shows busy hours for {b.shops_with_data} of the {b.shops_total} shops.")
        self.assertEqual(b.note, "Busyness is relative to each shop's own peak, not visitor counts.")
        self.assertEqual([d.day for d in b.days], ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])
        for d in b.days:
            for h in d.hours:
                self.assertTrue(0 <= h.busyness <= 100 and 1 <= h.shops <= b.shops_with_data, (d.day, h.label))
            peak = next(h for h in d.hours if h.label == d.peak_label)
            self.assertGreaterEqual(peak.shops * 2, b.shops_with_data)       # a peak needs at least half the shops open
        text = json.dumps(self.data["busy_hours"]).lower()
        for word in ("visitors per", "customers per", "people per"):
            self.assertNotIn(word, text)

    def test_the_late_check_covers_shops_open_past_ten(self):
        b = self.view.busy_hours
        late = {r.name for r in self.view.rivals if r.open_late}
        self.assertTrue(b.late_shops)
        for x in b.late_shops:
            self.assertIn(x.shop, late)
            self.assertTrue(0 <= x.busyness <= 100 and 1 <= x.nights <= 7)
            self.assertIn("of its own peak from 9 PM to close", x.sentence)
        self.assertRegex(b.late_sentence, r"^From 9 PM to close, the \d+ late shops with data run at about \d+% of their own peak\.$")

    def test_unknown_features_stay_unknown(self):
        ft = self.view.features
        self.assertFalse(ft.available)                    # Google returned no service, amenity or crowd details in Dec 2026
        self.assertEqual((ft.shops_checked, ft.shops_total), (0, len(self.view.rivals)))
        self.assertEqual(len(ft.counts), 6)
        for c in ft.counts + [ft.study_friendly]:
            self.assertIsNone(c.shops, c.feature)
            self.assertTrue(c.sentence.startswith("Unknown:"), c.sentence)
        self.assertEqual((ft.open_late.shops, ft.open_late.shops_checked), (6, len(self.view.rivals)))       # hours we do know
        self.assertEqual(self.view.area_drawn.kind, "polygon")
        self.assertEqual(ft.open_late.shops, sum(1 for r in self.view.rivals if r.open_late))

    def test_new_arrivals_show_trade_name_date_and_address_only(self):
        na = self.view.new_arrivals
        self.assertTrue(na.available)
        saved = self.sample["stages"]["signals"]["data"]["new_arrivals"]
        self.assertEqual((na.since, na.zips, len(na.arrivals)), (saved["since"], saved["zips"], len(saved["arrivals"])))
        self.assertEqual((na.since, na.zips), ("2025-06-13", ["98105"]))                 # 18 months back, the ZIP codes of the area's shops
        self.assertEqual(set(vm.NewArrival.model_fields), {"name", "name_on_license", "license_start", "started", "address", "zip",
                                                           "on_maps", "status_text", "matched_shop"})
        on = [x for x in na.arrivals if x.on_maps]
        self.assertEqual([(x.name, x.name_on_license, x.matched_shop, x.status_text) for x in on],
                         [("The Alley UW", "THE ALLEY UW", "The Alley UW", "On Google Maps")])
        self.assertEqual([x.name_on_license for x in na.arrivals], [x["trade_name"] for x in saved["arrivals"]])
        self.assertEqual(len(on), saved["on_maps"])
        self.assertEqual({x.status_text for x in na.arrivals if not x.on_maps}, {"Not on Maps yet"})
        self.assertEqual([x.license_start for x in na.arrivals], sorted((x.license_start for x in na.arrivals), reverse=True))
        self.assertIn("chain's new location may not get a new license", na.note)
        text = (json.dumps(self.data["new_arrivals"]) + json.dumps(self.sample["stages"]["signals"]["data"]["new_arrivals"])).lower()
        for gone in ("phone", "ubi", "city_account_number", "legal_name"):
            self.assertNotIn(gone, text)
        self.assertNotIn("licenses", self.sample["stages"])               # the raw stages stay out of the public sample
        self.assertNotIn("places", self.sample["stages"])

    def test_each_section_names_its_source_and_fetch_date(self):
        for section in (self.view.busy_hours, self.view.features, self.view.new_arrivals):
            self.assertTrue(section.sources)
            for src in section.sources:
                self.assertTrue(src.name)
                self.assertRegex(src.fetched_at, r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual(self.view.new_arrivals.sources[0].url, "https://data.seattle.gov/d/wnbq-64tb")
        self.assertIn("knowledge panel", self.view.busy_hours.sources[0].name)

    def test_dip_odds_name_the_history_they_were_tested_against(self):
        by = {r.id: r for r in self.view.rivals}
        self.assertEqual(by["boba-up"].fluke.compared_with, "all 1,201 of its Google ratings")
        self.assertIn("against a usual 4.5", by["boba-up"].status_plain)                  # the whole history is known
        mixed = by["dont-yell-at-me"]
        self.assertEqual(mixed.fluke.compared_with, "all 575 of its Google ratings and 48 older Yelp reviews")
        self.assertIn("in earlier reviews", mixed.status_plain)                           # Yelp's history is only what we fetched: not "usual"
        fetched = by["timeless-tea-dessert-cafe-uw"]                                      # Google gave no rating summary for this shop
        self.assertRegex(fetched.fluke.compared_with, r"^\d+ older Google reviews$")
        self.assertIn("in earlier reviews", fetched.status_plain)
        self.assertIn("Google ratings are tested against Google ratings, and Yelp against Yelp.", self.view.proof.method_notes)

    def test_a_run_without_the_stages_says_not_collected(self):
        doc = copy.deepcopy(self.sample)
        for key in ("busy_hours", "features", "new_arrivals"):
            doc["stages"]["signals"]["data"][key] = None
        doc["stages"].pop("hunches")                              # its checks leaned on those stages
        view = vm.build_report_view(doc, {})
        self.assertEqual((view.busy_hours.available, view.features.available, view.new_arrivals.available), (False, False, False))
        self.assertEqual(view.new_arrivals.summary, "Not collected for this run.")
        self.assertEqual(vm.copy_problems(view), [])


class MoneyCheckTest(Base):
    """E4: the money check for the sample's defaults. A bar to clear, not a forecast."""

    def test_the_eleven_inputs_say_where_they_come_from(self):
        mc = self.view.money_check
        self.assertEqual([i.id for i in mc.inputs], ledger.INPUT_IDS)
        by = {i.id: i for i in mc.inputs}
        self.assertEqual(by["drink_price"].value, self.view.price_tip.our_price)             # from the price tip
        self.assertEqual((by["hourly_wage"].value, by["hourly_wage"].origin), (22.14, "law"))
        self.assertIn("kiro7.com", by["hourly_wage"].source_url)                             # the calendar entry in plays.py
        self.assertEqual((by["open_hours_per_day"].value, by["days_open_per_week"].value), (10.0, 7.0))
        self.assertEqual((by["ingredient_and_cup_cost"].value, by["ingredient_and_cup_cost"].range.high), (1.0, 1.0))   # the top of the range
        self.assertIn(f"posted hours of {len(self.view.rivals)} shops", by["open_hours_per_day"].note)
        for key in ("ingredient_and_cup_cost", "card_fee_pct", "payroll_overhead_pct"):
            i = by[key]
            self.assertEqual((i.origin, len(i.sources)), ("sources", 2), key)
            self.assertTrue(i.range.low <= i.value <= i.range.high and i.fetched_at, key)
            self.assertTrue(i.note.startswith(("Two sources agree", "The top of the range two sources give")), key)
            self.assertTrue(i.range.text.startswith("The two sources give "), key)
        for key in ("staff_per_shift", "late_extra_hours_per_day"):
            self.assertEqual(by[key].origin, "assumption")
            self.assertTrue(by[key].note.startswith("Our assumption"), key)
        for i in mc.inputs:
            self.assertTrue(i.editable and i.note and i.shown, i.id)
            self.assertEqual(i.source_url, i.sources[0].url if i.sources else None, i.id)

    def test_rent_has_no_default_so_the_daily_number_asks_for_it(self):
        mc = self.view.money_check
        by_in, by_out = {i.id: i for i in mc.inputs}, {o.id: o for o in mc.outputs}
        for key in ("rent_per_month", "other_fixed_per_month"):
            self.assertIsNone(by_in[key].value)
            self.assertEqual((by_in[key].shown, by_in[key].origin), ("Your number", "yours"))
            self.assertTrue(by_in[key].hint)
        self.assertEqual((mc.available, mc.state), (True, "add_rent"))
        daily = by_out["break_even_drinks_per_day"]
        self.assertEqual((daily.value, daily.shown, daily.state), (None, None, "add_rent"))
        self.assertEqual(daily.sentence, "Add your rent to see how many drinks a day cover your costs.")
        self.assertEqual(by_out["fixed_per_month"].state, "add_rent")
        self.assertTrue(mc.summary.endswith(daily.sentence))
        self.assertTrue(all(x.break_even_drinks_per_day is None for x in mc.what_if))
        self.assertNotRegex(daily.sentence + by_out["fixed_per_month"].sentence, r"\d")       # no number is hinted at

    def test_outputs_are_the_engines_numbers_for_those_inputs(self):
        mc = self.view.money_check
        res = ledger.money_check({i.id: i.value for i in mc.inputs})
        for o in mc.outputs:
            self.assertEqual(o.value, res[o.id], o.id)
            self.assertEqual(o.state == "ok", o.value is not None, o.id)
        by = {o.id: o for o in mc.outputs}
        # worked by hand from the inputs: the price, less 1.00 for ingredients and cup, less 3% card fees
        price = next(i.value for i in mc.inputs if i.id == "drink_price")
        self.assertEqual(price, self.view.price_tip.our_price)                              # the money check uses the price tip
        margin, hour = price - 1.00 - price * 0.03, 2 * 22.14 * 1.10                        # 48.708 an hour for two on a shift
        up = lambda x: math.ceil(round(x, 4))                                               # noqa: E731  drinks are whole
        self.assertEqual((by["margin_per_drink"].value, by["late_hour_break_even_drinks"].value), (ledger.cents(margin), up(hour / margin)))
        self.assertEqual(by["labor_per_month"].value, 14774.76)                             # 48.708 x 10 hours x 7 x 52 / 12 days
        self.assertEqual((by["staff_only_drinks_per_day"].value, by["late_night_break_even_drinks"].value),
                         (up(hour * 10 / margin), up(hour * 2 / margin)))
        self.assertEqual(by["late_hour_break_even_drinks"].sentence,
                         f"Each extra late hour needs about {up(hour / margin)} drinks to pay for its staff.")
        self.assertEqual(by["staff_only_drinks_per_day"].sentence,
                         f"About {up(hour * 10 / margin)} drinks a day pay for the staff alone. Rent comes on top.")
        self.assertEqual([(x.price_change, x.label, x.drink_price) for x in mc.what_if],
                         [(-0.5, "50 cents less", round(price - 0.5, 2)), (0.0, "Your price", price), (0.5, "50 cents more", round(price + 0.5, 2))])
        self.assertEqual([x.model_dump(exclude={"label", "sentence"}) for x in mc.what_if], res["what_if"])
        margins = [x.margin_per_drink for x in mc.what_if]
        self.assertEqual(margins, sorted(margins))                                          # a higher price leaves more

    def test_late_hours_sit_next_to_evidence_not_a_forecast(self):
        le, busy = self.view.money_check.late_evidence, self.view.busy_hours
        self.assertEqual(le.line, "This is the bar to clear, not a forecast.")
        self.assertEqual(self.view.money_check.line, le.line)
        self.assertEqual((le.drinks_per_late_hour, le.busy_sentence, le.busy_note), (next(o.value for o in self.view.money_check.outputs if o.id == "late_hour_break_even_drinks"), busy.late_sentence, busy.note))
        gap = next(g for g in self.sample["stages"]["signals"]["data"]["supply_gaps"] if g["id"] == "hours:late_night")
        self.assertEqual(le.mentions, gap["mentions"])
        self.assertTrue(le.mentions_sentence.startswith(f"{gap['mentions']} reviews we counted mention opening hours or studying."))
        self.assertEqual(le.open_late_sentence, f"Only {gap['shops_open']} of {gap['shops']} shops are open past 10 PM on weeknights.")
        self.assertEqual(le.sources, busy.sources)
        text = json.dumps(self.data["money_check"]).lower()
        for word in ("forecast sales", "you will sell", "expected sales", "expect to sell", "projected", "revenue of"):
            self.assertNotIn(word, text)

    def test_missing_defaults_switch_the_check_off_instead_of_guessing(self):
        bare = copy.deepcopy(self.sample)
        for p in bare["stages"]["competitors"]["data"]["universe"]:
            p.pop("hours_week", None)
        mc = vm.build_report_view(bare, {}).money_check
        self.assertEqual((mc.available, mc.state, mc.what_if), (False, "missing_inputs", []))
        self.assertTrue(all(o.value is None and o.state == "missing_inputs" for o in mc.outputs))
        self.assertEqual({i.id for i in mc.inputs if i.value is None},
                         {"open_hours_per_day", "days_open_per_week", "rent_per_month", "other_fixed_per_month"})

    def test_sources_are_listed_in_the_proof_drawer(self):
        links = self.view.proof.sources_by_section["money_check"]
        self.assertEqual(len(links), 7)                                    # two each for the three researched defaults, one for the wage
        self.assertEqual(len({ledger.site(x.url) for x in links}), 7)
        notes = " ".join(self.view.proof.method_notes)
        self.assertIn("A money check default needs two sources that agree.", notes)
        self.assertIn("The money check is a bar to clear, not a sales forecast.", notes)

    def test_slots_carry_the_money_check_for_the_plain_copy(self):
        s = vm.slots(vm.Facts(self.sample, from_sample=True))
        by = {o.id: o.value for o in self.view.money_check.outputs}
        self.assertEqual((s["drink_margin"], s["late_hour_drinks"], s["staff_only_drinks"]),
                         (f"${by['margin_per_drink']:.2f}", str(int(by["late_hour_break_even_drinks"])), str(int(by["staff_only_drinks_per_day"]))))


class StarsAtStakeTest(Base):
    """E2: what a complaint costs, the three groups, and the late-night gap as a supply gap of its own."""

    def setUp(self):
        self.k = self.view.stars_at_stake
        self.lines = {x.topic: x for g in self.k.groups for x in g.topics}

    def test_three_groups_in_order(self):
        self.assertEqual([(g.group, g.label) for g in self.k.groups],
                         [("win_here", "Win here"), ("must_match", "Must match"), ("low_stakes", "Low stakes")])
        saved = self.sample["stages"]["signals"]["data"]["stars_at_stake"]["groups"]
        unclear = {x.topic for x in self.k.no_clear_link}
        self.assertEqual({g.label: sorted(x.topic for x in g.topics) for g in self.k.groups},
                         {label: sorted(set(vm.SHORT[t] for t in saved[label]) - unclear) for label in ("Win here", "Must match", "Low stakes")})
        self.assertIn("taste", [x.topic for x in self.k.groups[1].topics])                    # shops here mostly get taste right
        for g in self.k.groups:
            for x in g.topics:
                self.assertEqual(x.group, g.group)

    def test_method_notes_are_grouped_by_subject_each_once(self):
        """R4: How it works shows the notes by subject (balanced reviews, the area, stars at stake, hunches)."""
        proof = self.view.proof
        grouped = [n for s in proof.method_sections for n in s.notes]
        self.assertEqual(sorted(grouped), sorted(proof.method_notes))              # every note, once
        ids = [s.id for s in proof.method_sections]
        self.assertEqual(ids, [i for i in vm.METHOD_ORDER if i in ids])            # in reading order
        self.assertNotIn("other", ids)                                             # no note is left unsorted
        by = {s.id: s for s in proof.method_sections}
        self.assertEqual(by["reviews"].title, "Balanced reviews")
        self.assertTrue(any("counts equally" in n for n in by["reviews"].notes))
        self.assertTrue(any("neighborhood" in n and "boundary streets" in n for n in by["area"].notes))
        self.assertTrue(any("Win here" in n for n in by["stakes"].notes))
        self.assertTrue(any("Code ran each check" in n for n in by["hunches"].notes))
        self.assertEqual(vm.method_sections(["A line no rule knows."])[0].id, "other")

    def test_a_recipe_step_names_the_hunch_it_rests_on(self):
        tested = {h.id for h in self.view.hunches}
        plays = {p.get("play_id"): p for p in self.sample["stages"]["strategy"]["data"]["win_plays"]}
        idea = next(s for s in self.view.recipe if s.kind == "claude_idea")
        self.assertEqual(idea.hunch_id, plays[None]["hunch_id"])                   # Claude's own play has no catalog id
        self.assertIn(idea.hunch_id, tested)
        for s in self.view.recipe:
            self.assertTrue(s.hunch_id is None or s.hunch_id in tested)

    def test_the_calendar_names_the_true_span_of_its_events(self):
        events = [e for e in self.sample["stages"]["signals"]["data"]["calendar_next_30d"] if e.get("source_url")]
        first, last = min(e["start"] for e in events), max(e.get("end") or e["start"] for e in events)
        week = self.view.this_week
        self.assertEqual(week.calendar_range, f"{vm.md(vm.as_date(first))}, {first[:4]} to {vm.md(vm.as_date(last))}, {last[:4]}")
        self.assertNotEqual(week.calendar_range, week.date_range)                # the events run past the week itself

    def test_the_verdict_uses_the_how_sure_words(self):
        """R3b: one certainty vocabulary. The verdict is as sure as the weakest evidence its clauses rest on."""
        self.assertEqual((self.view.confidence_level, self.view.confidence_label), ("fair", "Fair"))
        self.assertNotIn("confidence_words", self.data)
        self.assertNotIn("onfident", json.dumps(self.data))
        cited = [f.how_sure for c in self.view.verdict_clauses for f in c.facts if f.how_sure]
        self.assertIn(self.view.confidence_level, cited)
        facts = vm.Facts(self.sample, from_sample=True)
        thin = [vm.VerdictClause(text="x", stance="test", stance_label="Test first",
                                 facts=[vm.FactRef(id="taste_stars_lost", text="1", meaning="m", how_sure="thin")])]
        self.assertEqual(vm.verdict_level(facts, thin), "thin")
        strong = [vm.VerdictClause(text="x", stance="commit", stance_label="Do it",
                                   facts=[vm.FactRef(id="late_weeknight", text="3", meaning="m", how_sure="strong")])]
        self.assertEqual(vm.verdict_level(facts, strong), "fair")              # never above the plan's own "medium"

    def test_the_area_outline_is_the_neighborhood_polygon(self):
        """R3b: the report carries the outline its area was drawn from, so the map needs nothing else."""
        import area
        o = self.view.area_drawn.outline
        self.assertEqual(o.type, "MultiPolygon")
        ring = o.coordinates[0][0]
        self.assertGreater(len(ring), 20)
        self.assertEqual(ring[0], ring[-1])                                    # closed
        self.assertTrue(all(-123 < lng < -122 and 47 < lat < 48 for lng, lat in ring))     # GeoJSON order: lng, lat
        shape = area.shape("University District", kind="CRA")
        c = self.view.area_center
        self.assertTrue(area.inside(shape["polygons"], c.lat, c.lon))
        self.assertLess(len(json.dumps(self.data["area_drawn"]["outline"])), 10_000)
        self.assertIsNone(vm.outline("No Such Place"))

    def test_a_range_that_crosses_zero_says_so_in_words(self):
        """R4b: no minus sign in front of stars. A range that reaches zero reads "from no clear effect up to"."""
        self.assertEqual(vm.star_range({"low": -0.38, "high": 1.55}).text, "From no clear effect up to 1.6 stars.")
        self.assertEqual(vm.star_range({"low": -0.02, "high": 0.33}).text, "From no clear effect up to 0.3 stars.")
        self.assertEqual(vm.star_range({"low": 0.03, "high": 0.39}).text, "From no clear effect up to 0.4 stars.")     # 0.03 prints as 0.0
        self.assertEqual(vm.star_range({"low": 0.9, "high": 1.8}).text, "Likely between 0.9 and 1.8 stars.")
        self.assertEqual(vm.star_range({"low": -0.4, "high": -0.04}).text, "No clear effect.")
        kept = vm.star_range({"low": -0.38, "high": 1.55})
        self.assertEqual((kept.low, kept.high), (-0.38, 1.55))                                 # the numbers themselves are untouched
        texts = [t.range.text for g in self.k.groups for t in g.topics] + [t.range.text for t in self.k.no_clear_link]
        texts += [t.praise_range.text for g in self.k.groups for t in g.topics if t.praise_range]
        self.assertTrue(texts)
        for text in texts:
            self.assertNotIn("-", text)
        self.assertEqual(self.k.no_clear_link[0].range.text, "From no clear effect up to 1.6 stars.")

    def test_the_no_clear_link_line_names_its_topics(self):
        self.assertEqual(vm.no_link_sentence(["waiting"]), "Waiting: reviews mention it, but it shows no clear link to stars.")
        self.assertEqual(vm.no_link_sentence(["waiting", "seating"]),
                         "Waiting and seating: reviews mention them, but they show no clear link to stars.")
        self.assertEqual(vm.no_link_sentence(["waiting", "seating", "price"]),
                         "Waiting, seating and price: reviews mention them, but they show no clear link to stars.")
        self.assertIsNone(vm.no_link_sentence([]))

    def test_a_range_that_reaches_zero_is_in_no_group(self):
        """R3b: "a real loss of stars" cannot be said of waiting, whose likely range reaches zero."""
        self.assertEqual([x.topic for x in self.k.no_clear_link], ["waiting"])
        waiting = self.k.no_clear_link[0]
        self.assertEqual((waiting.group, waiting.close_call), ("no_clear_link", None))
        self.assertLessEqual(waiting.range.low, 0)
        self.assertIn("no clear link", waiting.sentence)
        self.assertEqual(self.k.no_clear_link_label, "No clear link to stars")
        self.assertEqual(self.k.no_clear_link_sentence, "Waiting: reviews mention it, but it shows no clear link to stars.")
        for g in self.k.groups[:2]:                               # Win here and Must match hold only clear losses
            for x in g.topics:
                self.assertGreater(x.range.low, 0, x.topic)
        self.assertNotIn("waiting", self.lines)

    def test_the_groups_follow_the_rule(self):
        cfg = self.sample["stages"]["signals"]["data"]["stars_at_stake"]["settings"]
        self.assertEqual((cfg["stake_min_stars"], cfg["gap_min_share"], cfg["min_mentions"]), (0.5, 0.33, 10))
        for x in self.lines.values():
            costly = x.stars_lost >= cfg["stake_min_stars"]
            gap = x.shops_with_gap / x.shops_read + 1e-9 >= cfg["gap_min_share"]
            self.assertEqual(x.group, "win_here" if costly and gap else "must_match" if costly else "low_stakes", x.topic)
            self.assertGreaterEqual(x.complaints, cfg["min_mentions"])
        self.assertEqual((self.lines["taste"].shops_with_gap, self.lines["taste"].shops_read), (1, 6))

    def test_one_plain_line_per_topic(self):
        saved = {vm.SHORT[t["theme"]]: t for t in self.sample["stages"]["signals"]["data"]["stars_at_stake"]["themes"]}
        taste = self.lines["taste"]
        self.assertEqual(taste.sentence, f"A taste complaint goes with about {saved['taste']['stars_lost']:.1f} fewer stars.")
        self.assertTrue(taste.range.low < taste.stars_lost < taste.range.high)
        self.assertEqual(taste.gap_sentence, "1 of the 6 shops we read draws repeat complaints about taste.")
        self.assertEqual(taste.praise_sentence, f"Praise for taste goes with about {saved['taste']['praise_lift']:.1f} more stars.")
        self.assertEqual((taste.how_sure.level, taste.how_sure.n, taste.complaints),
                         ("fair", saved["taste"]["complaints"], saved["taste"]["complaints"]))
        for x in self.lines.values():                             # a close call is said out loud, and only then
            hinges = bool(saved[x.topic]["sensitivity"]["changes"])
            self.assertEqual(x.close_call is not None, hinges, x.topic)
            self.assertLessEqual(len(vm.sentences(x.sentence)), 1)
            if x.range.low <= 0:                                  # a range that reaches zero is not a loss of stars
                self.assertIn("no clear link", x.sentence, x.topic)
            else:
                self.assertRegex(x.sentence, r"goes with about \d\.\d fewer stars\.$")
        self.assertIsNone(taste.close_call)                       # no nearby threshold changes its group
        self.assertIsNotNone(self.lines["service"].close_call)    # with a gap threshold 0.1 higher it would be Must match
        self.assertIn("no clear link", self.k.no_clear_link[0].sentence)

    def test_topics_with_too_few_complaints_get_no_estimate(self):
        saved = self.sample["stages"]["signals"]["data"]["stars_at_stake"]["groups"]["Not enough data"]
        self.assertEqual(sorted(self.k.not_enough_data), sorted(vm.SHORT[t] for t in saved))
        self.assertIn("cleanliness", self.k.not_enough_data)
        self.assertTrue(self.k.not_enough_sentence.startswith("Fewer than 10 complaints each"))
        self.assertFalse(set(self.k.not_enough_data) & set(self.lines))

    def test_late_night_is_a_supply_gap_from_hours_not_reviews(self):
        self.assertEqual(len(self.k.supply_gaps), 1)
        gap = self.k.supply_gaps[0]
        self.assertEqual(gap.sentence, f"Only 3 of {len(self.view.rivals)} shops are open past 10 PM on weeknights.")
        self.assertTrue(gap.proof.how_sure.counted_all)
        self.assertNotIn("opening hours", self.lines)
        signals = self.sample["stages"]["signals"]["data"]
        self.assertNotIn("opportunities", signals)                                        # the score is gone
        self.assertEqual([g["id"] for g in signals["supply_gaps"]], ["hours:late_night"])
        self.assertEqual(signals["supply_gaps"][0]["source"], "posted hours")

    def test_it_never_claims_cause_and_never_ships_the_review_table(self):
        self.assertIn("does not prove", self.k.caution)
        text = json.dumps(self.data["stars_at_stake"]).lower()
        for word in ("causes", "because of", "will add", "will lose"):
            self.assertNotIn(word, text)
        at_stake = self.sample["stages"]["signals"]["data"]["stars_at_stake"]
        self.assertNotIn("table", at_stake)                       # one row per review never reaches a public sample
        self.assertEqual(at_stake["tagged_reviews"], self.view.customers.reviews_read)      # all the reviews read ...
        self.assertGreater(at_stake["tagged_reviews"], self.view.customers.reviews_counted)   # ... not only the ones in the window
        play = next(p for p in self.sample["stages"]["plays"]["data"] if p["id"] == 4)
        self.assertTrue(play["fires"])
        self.assertIn("Win here: ", play["evidence"])

    def test_slots_carry_stars_at_stake(self):
        numbers = vm.slots(vm.Facts(self.sample))
        saved = {t["theme"]: t for t in self.sample["stages"]["signals"]["data"]["stars_at_stake"]["themes"]}
        self.assertEqual((numbers["taste_stars_lost"], numbers["service_stars_lost"]),
                         (f"{saved['taste']['stars_lost']:.1f}", f"{saved['staff/service']['stars_lost']:.1f}"))
        self.assertNotIn("cleanliness_stars_lost", numbers)       # not enough data: no slot, so plain copy cannot cite it


class PlainCopySlotsTest(Base):
    """Numbers in plain copy are named slots filled from the run; a digit typed by hand fails the export."""

    def test_shipped_plain_copy_has_no_typed_digit(self):
        self.assertEqual(vm.plain_digit_problems(self.plain), [])
        self.assertIn("{shops_in_area}", json.dumps(self.plain))

    def test_slots_are_filled_from_the_run(self):
        numbers = vm.slots(vm.Facts(self.sample))
        signals = self.sample["stages"]["signals"]["data"]
        self.assertEqual((numbers["shops_in_area"], numbers["shops_read"], numbers["reviews_read"], numbers["late_weeknight"]),
                         (str(signals["universe_size"]), "6", str(self.view.customers.reviews_read), "3"))
        regulars = next(x for x in signals["segments"] if x["segment"] == "regulars")
        self.assertEqual(numbers["who_regulars_share"], f"{round(regulars['share'] * 100)} of every 100")
        self.assertEqual(numbers["uw_winter_break_days"], "16")
        self.assertEqual(self.view.confidence_reason,
                         f"We read {numbers['reviews_read']} reviews from {numbers['shops_read']} of the {numbers['shops_in_area']} shops.")
        self.assertNotIn("{", json.dumps([t for _, t in vm.copy_strings(self.data)]))      # no slot left unfilled

    def test_a_typed_digit_fails_the_export_check(self):
        caption, shop = next(iter(self.plain["this_week"]["captions"])), next(iter(self.plain["rivals"]))
        for path, typed in ((("verdict_sentence",), "Yes, if you beat the 7 leaders."),
                            (("recipe", 0, "why"), "Taste draws 46 complaints, more than any other topic."),
                            (("watch_outs", 0, "sentence"), "{shops_in_area} shops sell bubble tea here, and 7 are popular."),
                            (("this_week", "captions", caption, "when"), "Dec 12 to 18"),
                            (("rivals", shop, "loves", 0), "the top 3 fruit teas")):
            plain = copy.deepcopy(self.plain)
            node = plain
            for key in path[:-1]:
                node = node[key]
            node[path[-1]] = typed
            with self.subTest(path=path):
                self.assertTrue(vm.plain_digit_problems(plain), typed)
        # references to the run are not copy: play ids, wish indexes, calendar ids and slot names may hold digits
        self.assertEqual(vm.plain_digit_problems({"recipe": [{"play": 4, "about": "calendar:sea_min_wage_2027"}],
                                                  "price_tip": "Charge {our_price}, near {sea_min_wage_2027_amount}."}), [])

    def test_export_build_reports_typed_digits(self):
        import tempfile
        plain = copy.deepcopy(self.plain)
        plain["confidence_reason"] = "We read 303 reviews, but from only 6 of the 19 shops."
        with tempfile.TemporaryDirectory() as tmp:
            sample_path = os.path.join(tmp, "s.json")
            for path, obj in ((sample_path, self.sample), (os.path.join(tmp, "s.plain.json"), plain)):
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(obj, f)
            _, _, problems = export_report.build(sample_path)
        self.assertTrue(any("typed by hand" in p for p in problems), problems)

    def test_an_unknown_slot_is_an_error(self):
        plain = copy.deepcopy(self.plain)
        plain["confidence_reason"] = "We read {reviews_red} reviews."
        with self.assertRaises(ValueError):
            vm.build_report_view(self.sample, plain)
        plain = copy.deepcopy(self.plain)
        plain["this_week"].setdefault("alerts", {})["dont-yell-at-me"] = "Dont Yell At Me dipped: {no_such_number}."
        with self.assertRaises(ValueError):
            vm.build_report_view(self.sample, plain)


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
        self.assertTrue(view.verdict_sentence.startswith("Yes, if you compete on "))
        self.assertEqual(view.reasons[0].headline, "Customers here come back")
        self.assertNotEqual(view.verdict_sentence, self.view.verdict_sentence)      # the engine's words replace the template's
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
        same_topics = vm.build_report_view(self.sample, {"reasons": [{"about": r["about"]} for r in self.plain["reasons"]]})
        for a, b in zip(same_topics.reasons, self.view.reasons):                    # the same topic has the same proof, whatever the words
            # (the how-sure line follows the fact the words lean on: a rate says "shops agree", a stars-at-stake fact names its base)
            self.assertEqual((a.proof.counts, a.proof.sources, a.proof.summary, a.proof.excerpts),
                             (b.proof.counts, b.proof.sources, b.proof.summary, b.proof.excerpts))
        self.assertNotEqual([(r.headline, r.meaning) for r in same_topics.reasons],  # and the words are the writer's, not the template's
                            [(r.headline, r.meaning) for r in self.view.reasons])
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
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from test_sample_safety import synthetic_run
        doc = vm.as_sample(synthetic_run())
        profile = doc["stages"]["profiles"]["data"][0]
        self.assertNotIn("reviews", profile)
        self.assertLessEqual(len(profile["excerpts"]), 3)
        self.assertIs(vm.as_sample(self.sample), self.sample)

    def test_only_the_shipped_sample_is_labeled_as_the_sample(self):
        self.assertTrue(vm.Facts(self.sample, from_sample=True).from_sample)
        week = vm.this_week(vm.Facts(self.sample, from_sample=False), vm.Words({}))
        self.assertEqual(week.label, "Week of Dec 13, 2026")


if __name__ == "__main__":
    unittest.main()
