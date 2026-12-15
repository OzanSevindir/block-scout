"""Engine-written copy on the shipped sample: slots are filled from the facts table, the validator catches what
it must (a stray number, a rival's name, people or staff, thin facts, absolutes, a label that hinges on a
threshold), write_plain sends a rejection back to Claude, and the report shows the tested hunches and the
estimated cost per run without saying which backend made the calls. No network.

Run: python -m unittest discover -s tests -v
"""
from __future__ import annotations

import copy
import json
import os
import re
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools"), os.path.dirname(os.path.abspath(__file__))]

try:
    import block_scout
    import facts as fact_book
    import llm
    import viewmodel as vm
    READY = True
except ImportError:  # pydantic or the engine's dependencies are not installed
    READY = False

SAMPLE = os.path.join(ROOT, "samples", "bubble-tea-university-district.json")
REPORT = os.path.join(ROOT, "samples", "bubble-tea-university-district.report.json")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@unittest.skipUnless(READY, "pydantic or engine dependencies not installed")
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = load(SAMPLE)
        cls.plain = vm.saved_plain(cls.sample)
        cls.f = vm.Facts(cls.sample)
        cls.table = vm.fact_table(cls.f)
        cls.view = vm.build_report_view(cls.sample)
        cls.data = cls.view.model_dump(mode="json")

    def problems(self, plain):
        return vm.plain_problems(self.sample, plain)

    def changed(self, **edits):
        plain = copy.deepcopy(self.plain)
        plain.update(edits)
        return plain


class SlotsTest(Base):
    def test_the_sample_carries_the_words_the_engine_wrote(self):
        self.assertEqual(self.sample["stages"]["plain"]["source"], "Claude (claude-opus-5-5)")
        self.assertTrue(self.plain and not os.path.exists(SAMPLE.replace(".json", ".plain.json")))
        for key in ("verdict_sentence", "verdict_clauses", "reasons", "recipe", "watch_outs", "price_tip", "rivals", "this_week"):
            self.assertIn(key, self.plain)
        self.assertEqual(len(self.plain["reasons"]), 3)
        self.assertEqual(self.problems(self.plain), [])                      # the shipped copy passes every rule

    def test_every_number_in_the_copy_is_a_fact_and_python_fills_it(self):
        known = fact_book.slots(self.table)
        used = set()
        for path, text in vm.plain_copy(self.plain):
            self.assertNotRegex(vm.SLOT.sub("", text), r"\d", path)          # no digit outside a slot
            for slot in vm.SLOT.findall(text):
                if not path.startswith("plain.this_week.alerts"):
                    self.assertIn(slot, known, path)
                    used.add(slot)
        self.assertGreater(len(used), 8)
        self.assertNotIn("{", json.dumps([t for _, t in vm.copy_strings(self.data)]))       # nothing left unfilled in the report
        for written, shown in zip(self.plain["reasons"], self.view.reasons):
            self.assertEqual(shown.number_phrase, vm.fill(written["number_phrase"], known))
            self.assertRegex(shown.number_phrase, r"\d")
        self.assertEqual(self.view.price_tip.sentence, vm.fill(self.plain["price_tip"], known))
        self.assertIn(known["our_price"], self.view.price_tip.sentence)

    def test_the_saved_facts_table_is_the_one_python_builds(self):
        saved = self.sample["stages"]["facts"]["data"]
        self.assertEqual({x["id"]: x["text"] for x in saved}, fact_book.slots(self.table))
        self.assertEqual([x["id"] for x in saved], [x["id"] for x in self.table])
        for x in saved:
            self.assertIn(x["how_sure"], ("Strong", "Fair", "Thin"), x["id"])

    def test_the_verdict_and_reasons_rest_on_strong_or_fair_evidence(self):
        weak = fact_book.weak_ids(self.table)
        for r in self.plain["reasons"]:
            for field in ("headline", "number_phrase", "meaning"):
                self.assertFalse(set(vm.SLOT.findall(r[field])) & weak, r[field])
        for c in self.plain["verdict_clauses"]:
            self.assertFalse(set(c["fact_ids"]) & weak, c["text"])
        for r in self.view.reasons:
            self.assertIn(r.proof.how_sure.level, ("strong", "fair"), r.headline)
        for path, text in vm.plain_copy(self.plain):                         # a thin fact: only in a watch-out, and hedged
            thin = set(vm.SLOT.findall(text)) & weak
            if thin:
                self.assertTrue(path.startswith("plain.watch_outs"), path)
                self.assertRegex(text, vm.HEDGES)


class ValidatorTest(Base):
    def test_a_stray_number_is_caught(self):
        for plain in (self.changed(price_tip=self.plain["price_tip"] + " Save 50 cents on Mondays."),
                      self.changed(verdict_sentence="Yes, with 3 changes."),
                      self.changed(watch_outs=[{**self.plain["watch_outs"][0], "headline": "Top 5 risk"}] + self.plain["watch_outs"][1:])):
            self.assertTrue(any("number typed by hand" in p for p in self.problems(plain)))

    def test_a_rivals_name_in_customer_facing_copy_is_caught(self):
        rival = self.view.rivals[0].name
        plain = copy.deepcopy(self.plain)
        key = next(iter(plain["this_week"]["captions"]))
        plain["this_week"]["captions"][key]["title"] = f"Better tea than {rival}"
        hits = [p for p in self.problems(plain) if "names a rival" in p]
        self.assertEqual(len(hits), 1)
        self.assertIn(rival, hits[0])

    def test_people_staff_and_hygiene_are_caught_in_a_rivals_lines_only(self):
        shop = next(iter(self.plain["rivals"]))
        for line in ("friendly staff", "a clean, bright shop", "the owner remembers regulars"):
            plain = copy.deepcopy(self.plain)
            plain["rivals"][shop]["loves"] = [line]
            self.assertTrue(any("never mention people, staff or hygiene" in p for p in self.problems(plain)), line)
        # advice about the new shop's own staffing is allowed
        first = self.plain["watch_outs"][0]
        own = self.changed(watch_outs=[{**first, "sentence": first["sentence"] + " Late hours need a second person on shift, and more staff."}]
                           + self.plain["watch_outs"][1:])
        self.assertFalse(any("people, staff or hygiene" in p for p in self.problems(own)))

    def test_service_is_never_tied_to_a_shop(self):
        plain = copy.deepcopy(self.plain)
        shop = next(iter(plain["rivals"]))
        plain["rivals"][shop]["loves"] = ["friendly service"] + plain["rivals"][shop]["loves"][1:]
        self.assertTrue(any("service is never tied to a shop" in p for p in self.problems(plain)))
        text = json.dumps([[r["loves"], r["complaints"], r["status_plain"], [e["text"] for e in r["excerpts"]]] for r in self.data["rivals"]]).lower()
        self.assertNotRegex(text, r"\bservice\b")                            # not in a line, not in an excerpt, on any rival's card
        lines = [x for g in self.view.stars_at_stake.groups for x in g.topics if x.topic == "service"]
        for x in lines:                                                      # only the market-level line
            self.assertRegex(x.sentence, r"^A service complaint (goes with about \d\.\d fewer stars|shows no clear link to stars)\.$")
        for section in (self.view.customers.loves, self.view.customers.complaints):
            for line in section:
                if "service" in line.sentence.lower():
                    self.assertEqual(line.proof.excerpts, [])                # and never with an excerpt

    def test_a_thin_fact_is_caught_outside_a_hedged_watch_out(self):
        thin = sorted(fact_book.weak_ids(self.table))[0]
        reasons = copy.deepcopy(self.plain["reasons"])
        reasons[0]["meaning"] = "It comes up in {%s} cases." % thin
        self.assertTrue(any("thin facts" in p and "plain.reasons[0]" in p for p in self.problems(self.changed(reasons=reasons))))
        clauses = copy.deepcopy(self.plain["verdict_clauses"])
        clauses[0]["fact_ids"] = clauses[0]["fact_ids"] + [thin]
        self.assertTrue(any("plain.verdict_clauses[0]" in p and "thin facts" in p for p in self.problems(self.changed(verdict_clauses=clauses))))
        recipe = copy.deepcopy(self.plain["recipe"])
        recipe[0]["why"] = "It comes up in {%s} cases here." % thin
        self.assertTrue(any("thin facts" in p and "plain.recipe[0]" in p for p in self.problems(self.changed(recipe=recipe))))
        first = self.plain["watch_outs"][0]
        bare = self.changed(watch_outs=[{**first, "sentence": "It comes up in {%s} cases." % thin}] + self.plain["watch_outs"][1:])
        self.assertTrue(any("without a hedge" in p for p in self.problems(bare)))
        hedged = self.changed(watch_outs=[{**first, "sentence": "It may come up in {%s} cases." % thin}] + self.plain["watch_outs"][1:])
        self.assertFalse(any("thin fact" in p or "without a hedge" in p for p in self.problems(hedged)))

    def test_a_reason_cannot_point_at_thin_proof(self):
        thin_about = next(f"theme:{c['id'].split(':', 1)[1]}" for c in self.sample["stages"]["signals"]["data"]["claims"]
                          if c["id"].startswith("theme:") and c["level"] == "Thin")
        reasons = copy.deepcopy(self.plain["reasons"])
        reasons[0]["about"] = thin_about
        self.assertTrue(any("its proof is thin" in p for p in self.problems(self.changed(reasons=reasons))))

    def test_claims_the_data_does_not_measure_must_be_hedged(self):
        first = self.plain["watch_outs"][0]
        for sentence in ("Campus empties for the {uw_winter_break_days}-day break.", "Everyone leaves for the {uw_winter_break_days}-day break.",
                         "A late hour is guaranteed to sell {late_hour_drinks} drinks."):
            plain = self.changed(watch_outs=[{**first, "sentence": sentence}] + self.plain["watch_outs"][1:])
            self.assertTrue(any("claims more than the data measures" in p for p in self.problems(plain)), sentence)
        fine = self.changed(watch_outs=[{**first, "sentence": "Many students leave for the {uw_winter_break_days}-day break."}]
                            + self.plain["watch_outs"][1:])
        self.assertFalse(any("claims more than the data measures" in p for p in self.problems(fine)))

    def test_a_group_label_is_caught_when_the_group_hinges_on_a_threshold(self):
        hinge = vm.hinge_themes(self.f)
        self.assertTrue(hinge, "this sample has themes whose group hinges on a threshold")
        word = vm.SHORT[sorted(hinge)[0]]
        first = self.plain["watch_outs"][0]
        plain = self.changed(watch_outs=[{**first, "sentence": f"{word.capitalize()} is a win here topic for {{popular_shops}} shops."}]
                             + self.plain["watch_outs"][1:])
        self.assertTrue(any("hinges on a threshold" in p for p in self.problems(plain)))
        self.assertFalse(any("hinges on a threshold" in p for p in self.problems(self.plain)))    # the shipped copy leans on stars
        firm = sorted(set(self.f.stake) - hinge)                             # a theme whose group is firm may be called by its group
        if firm:
            named = self.changed(watch_outs=[{**first, "sentence": f"{vm.SHORT[firm[0]].capitalize()} is a must match topic for {{popular_shops}} shops."}]
                                 + self.plain["watch_outs"][1:])
            self.assertFalse(any("hinges on a threshold" in p for p in self.problems(named)))

    def test_jargon_and_long_sentences_are_caught(self):
        plain = self.changed(verdict_sentence="Yes, if you win the student segment.")
        self.assertTrue(any("jargon 'segment'" in p for p in self.problems(plain)))
        long = "Yes, " + "and you ".join(["keep the tea fresh "] * 8) + "every single day."
        self.assertTrue(any("words (max" in p for p in self.problems(self.changed(verdict_sentence=long))))

    def test_an_unknown_fact_or_a_topic_the_run_cannot_prove_is_caught(self):
        self.assertTrue(any("no slot named {made_up_fact}" in p for p in self.problems(self.changed(price_tip="Charge {made_up_fact}."))))
        reasons = copy.deepcopy(self.plain["reasons"])
        reasons[0]["about"] = "theme:parking"
        self.assertTrue(any("not something this run can prove" in p for p in self.problems(self.changed(reasons=reasons))))


def as_answer(block: dict) -> dict:
    """A plain block back in the shape write_plain's schema asks Claude for."""
    return {
        "verdict": [dict(c) for c in block["verdict_clauses"]],
        "reasons": [dict(r) for r in block["reasons"]],
        "recipe": [{**r, "play": str(r["play"])} for r in block["recipe"]],
        "watch_outs": block["watch_outs"], "price_tip": block["price_tip"],
        "rivals": [{"id": k, **v} for k, v in block["rivals"].items()],
        "captions": [{"play": k, **v} for k, v in block["this_week"]["captions"].items()],
    }


class ClauseRulesTest(Base):
    """The verdict in clauses: commit only to what the evidence carries, test the rest."""

    def setUp(self):
        self.limits = vm.test_only_facts(self.f, self.table)
        self.clauses = self.plain["verdict_clauses"]

    def with_clauses(self, clauses):
        return self.changed(verdict_clauses=clauses, verdict_sentence=vm.verdict_from_clauses(vm.verdict_code(self.f), clauses))

    def test_the_sentence_is_the_clauses_put_together(self):
        self.assertEqual(self.view.verdict_sentence, vm.verdict_from_clauses("go_with_twist", self.clauses))
        one, two, three = [{"text": "a"}], [{"text": "a"}, {"text": "b"}], [{"text": "a"}, {"text": "b."}, {"text": "c"}]
        self.assertEqual([vm.verdict_from_clauses("go_with_twist", x) for x in (one, two, three)],
                         ["Yes, if you a.", "Yes, if you a and b.", "Yes, if you a, b, and c."])
        self.assertEqual((vm.verdict_from_clauses("go", two), vm.verdict_from_clauses("no_go", one)), ("Yes: a and b.", "Not yet: a."))
        loose = self.changed(verdict_sentence="Yes, if you do everything at once.")
        self.assertTrue(any("must be the clauses put together" in p for p in self.problems(loose)))
        self.assertEqual([(c.text, c.stance) for c in self.view.verdict_clauses], [(c["text"], c["stance"]) for c in self.clauses])
        self.assertEqual({c.stance_label for c in self.view.verdict_clauses} - {"Do this", "Test this first"}, set())

    def test_what_makes_a_fact_test_only(self):
        hunches = self.sample["stages"]["hunches"]["data"]["hunches"]
        known = fact_book.by_id(self.table)
        unsettled = [h for h in hunches if h["verdict"] != "holds"]
        self.assertTrue(unsettled)
        for h in unsettled:
            for fid in h["fact_ids"]:
                if fact_book.is_evidence(known[fid]):
                    self.assertIn(fid, self.limits)                          # evidence of a hunch that did not hold: only as a trial
        for fid in self.limits:                                              # context never spreads a hunch's doubt
            self.assertTrue(fact_book.is_evidence(known[fid]), fid)
        cited = {fid for h in unsettled for fid in h["fact_ids"]}
        self.assertIn("hours_shops", cited)                                  # the mixed late-hours hunch cites the denominator
        self.assertNotIn("hours_shops", self.limits)
        self.assertIn("late_weeknight", self.limits)
        for row in self.sample["stages"]["signals"]["data"]["stars_at_stake"]["themes"]:
            t = vm.slug(vm.SHORT[row["theme"]])
            rng = row.get("stars_lost_range_90")
            if rng and rng["low"] <= 0:
                self.assertEqual(self.limits[f"{t}_stars_lost"], "its likely range reaches zero")
            if (row.get("sensitivity") or {}).get("changes"):
                self.assertIn(f"{t}_complaint_shops", self.limits)           # the count its group hinges on
        self.assertNotIn("reply_share", self.limits)
        self.assertIn("waiting_stars_lost", self.limits)                     # the waiting effect's range reaches zero

    def test_the_shipped_clauses_follow_the_rules(self):
        self.assertTrue(2 <= len(self.clauses) <= vm.MAX_VERDICT_CLAUSES)
        known = fact_book.by_id(self.table)
        for c in self.clauses:
            self.assertTrue(c["fact_ids"] and all(x in known for x in c["fact_ids"]), c)
            forced = any(x in self.limits for x in c["fact_ids"])
            if forced:
                self.assertEqual(c["stance"], "test", c["text"])
            self.assertEqual(bool(vm.TRIAL_WORDS.search(c["text"])), c["stance"] == "test", c["text"])   # a test reads as a trial, a commit does not
        self.assertIn("commit", {c["stance"] for c in self.clauses})

    def test_a_clause_on_unsettled_evidence_must_be_a_test(self):
        clauses = copy.deepcopy(self.clauses)
        clauses[0] = {"text": "stay open later on weeknights", "fact_ids": ["late_weeknight"], "stance": "commit"}
        hits = [p for p in self.problems(self.with_clauses(clauses)) if "plain.verdict_clauses[0]" in p]
        self.assertTrue(any("must have stance test and read as a trial" in p and "late_weeknight" in p for p in hits), hits)
        clauses[0] = {"text": "keep orders on time", "fact_ids": ["waiting_stars_lost"], "stance": "commit"}
        hits = [p for p in self.problems(self.with_clauses(clauses)) if "plain.verdict_clauses[0]" in p]
        self.assertTrue(any("its likely range reaches zero" in p for p in hits), hits)
        clauses[0] = {"text": "stay open later on weeknights", "fact_ids": ["late_weeknight"], "stance": "test"}
        hits = [p for p in self.problems(self.with_clauses(clauses)) if "plain.verdict_clauses[0]" in p]
        self.assertTrue(any("a test clause must read as a trial" in p for p in hits), hits)       # the stance alone is not enough
        clauses[0] = {"text": "try later weeknight hours first", "fact_ids": ["late_weeknight"], "stance": "test"}
        self.assertFalse([p for p in self.problems(self.with_clauses(clauses)) if "plain.verdict_clauses[0]" in p])

    def test_a_clause_that_cites_only_the_denominator_of_a_mixed_hunch_may_commit(self):
        clauses = copy.deepcopy(self.clauses)
        clauses[0] = {"text": "open where the shops are", "fact_ids": ["hours_shops"], "stance": "commit"}
        hits = [p for p in self.problems(self.with_clauses(clauses)) if "plain.verdict_clauses[0]" in p and "stance test" in p]
        self.assertEqual(hits, [])

    def test_the_verdict_has_at_most_three_clauses(self):
        self.assertEqual(vm.MAX_VERDICT_CLAUSES, 3)
        four = copy.deepcopy(self.clauses)[:3] + [{"text": "know your prices", "fact_ids": ["typical_price"], "stance": "commit"}]
        hits = self.problems(self.with_clauses(four[:4]))
        self.assertEqual(len(four), 4)
        self.assertTrue(any("needs 1 to 3 clauses, has 4" in p and "move the rest to the recipe" in p for p in hits), hits)

    def test_a_habit_goes_to_the_recipe_never_the_verdict(self):
        known = fact_book.by_id(self.table)
        self.assertEqual(vm.reply_play(self.f), "9")
        for c in self.clauses:                                               # no shipped clause rests only on replying to reviews
            self.assertFalse(all(known[x]["about"] in vm.HABIT_ABOUTS for x in c["fact_ids"]), c["text"])
        self.assertEqual(str(self.plain["recipe"][0]["play"]), "9")          # it leads the recipe instead
        habit = copy.deepcopy(self.clauses)
        habit[0] = {"text": "answer every review", "fact_ids": ["reply_share"], "stance": "commit"}
        hits = vm.plain_rule_problems(self.with_clauses(habit), self.f, self.table)
        self.assertTrue(any("plain.verdict_clauses[0]: a habit that would work anywhere belongs in the recipe" in p for p in hits), hits)
        recipe = copy.deepcopy(self.plain["recipe"])
        replies = next(s for s in recipe if str(s["play"]) == "9")
        last = [s for s in recipe if s is not replies] + [replies]
        said = "replying to reviews is a habit, not a verdict clause, so play 9 must be the first step"
        self.assertTrue(any(said in p for p in vm.plain_rule_problems({**self.plain, "recipe": last}, self.f, self.table)))
        self.assertFalse(any(said in p for p in vm.plain_rule_problems(self.plain, self.f, self.table)))

    def test_one_clause_at_least_is_specific_to_this_area(self):
        known = fact_book.by_id(self.table)
        local = [c for c in self.clauses if any(fact_book.is_local(known[x]) for x in c["fact_ids"])]
        self.assertTrue(local)                                               # the shipped verdict has one
        general = [{"text": "get service right", "fact_ids": ["service_stars_lost"], "stance": "commit"},
                   {"text": "match the leaders on taste", "fact_ids": ["taste_praise_lift"], "stance": "commit"}]
        hits = vm.plain_rule_problems(self.with_clauses(general), self.f, self.table)
        self.assertTrue(any("no clause is specific to this area" in p for p in hits), hits)
        self.assertIn("as a test if its evidence is mixed", next(p for p in hits if "specific to this area" in p))
        with_gap = general + [{"text": "try later weeknight hours", "fact_ids": ["late_weeknight"], "stance": "test"}]
        hits = vm.plain_rule_problems(self.with_clauses(with_gap), self.f, self.table)
        self.assertFalse(any("specific to this area" in p for p in hits), hits)                 # a local gap, as a test
        framed = general + [{"text": "open where the shops are", "fact_ids": ["hours_shops"], "stance": "commit"}]
        hits = vm.plain_rule_problems(self.with_clauses(framed), self.f, self.table)
        self.assertTrue(any("specific to this area" in p for p in hits))                        # a total is context, not a local gap

    def test_a_local_gap_needs_a_supply_fact_and_a_demand_fact(self):
        known = fact_book.by_id(self.table)
        limits = vm.test_only_facts(self.f, self.table)
        said = "a local gap needs a supply fact and a demand fact"
        keep = [c for c in self.clauses if not any(fact_book.is_gap(known[x]) for x in c["fact_ids"])][:2]

        def hits(clause):
            return [p for p in vm.plain_rule_problems(self.with_clauses(keep + [clause]), self.f, self.table) if said in p]
        for gap in ("menus_with_dairy_free", "late_weeknight"):
            self.assertTrue(fact_book.is_gap(known[gap]), gap)
            alone = hits({"text": "fill the gap", "fact_ids": [gap], "stance": "commit"})
            self.assertEqual(len(alone), 1, alone)                           # supply evidence only: it cannot commit
            self.assertIn(f"['{gap}'] is supply only", alone[0])
            self.assertIn("make the clause a test, or move it to the recipe", alone[0])
            self.assertEqual(hits({"text": "try filling the gap for a term", "fact_ids": [gap], "stance": "test"}), [])   # as a test it may stand
            other = hits({"text": "fill the gap", "fact_ids": [gap, "taste_praise_share_of_comments"], "stance": "commit"})
            self.assertEqual(len(other), 1, other)                           # demand for something else is not demand for this
            for demand in vm.gap_demand(self.table, known[gap], limits)[:3]:
                self.assertEqual(hits({"text": "fill the gap", "fact_ids": [gap, demand], "stance": "commit"}), [], demand)
        # a clause about something that is not a gap needs no demand fact
        self.assertEqual(hits({"text": "match the typical rating", "fact_ids": ["typical_stars"], "stance": "commit"}), [])
        # the writer is shown each gap with the demand facts that can back a commitment, and the menu caveat
        shown = {g["supply_fact"]: g for g in vm.local_gaps(self.table, limits)}
        self.assertEqual(shown["menus_with_dairy_free"]["caveat"], "menus checked online; ask in store")
        self.assertIsNone(shown["late_weeknight"]["caveat"])
        for g in shown.values():
            for fid in g["demand_facts"]:
                self.assertIn(known[fid]["how_sure"], ("Strong", "Fair"))
                self.assertTrue(fact_book.meets_bar(known[fid]), fid)
                self.assertNotIn(fid, limits)
                self.assertEqual(fact_book.side(known[fid]), "demand")
            self.assertTrue(set(g["test_only_demand"]) <= set(limits))
            for fid in g["demand_below_bar"]:                                # Fair or Strong, yet under ten mentions: for the recipe
                self.assertLess(fact_book.mentions(known[fid]), 10, fid)
        # demand under the bar cannot carry a commitment: a few reviews in a hundred is a sign, not a market
        small = shown["menus_with_dairy_free"]["demand_below_bar"]
        self.assertIn("who_dairy_free_vegan_share", small)
        self.assertNotIn("who_dairy_free_vegan_share", shown["menus_with_dairy_free"]["demand_facts"])
        weak = hits({"text": "fill the gap", "fact_ids": ["menus_with_dairy_free", "who_dairy_free_vegan_share"], "stance": "commit"})
        self.assertEqual(len(weak), 1, weak)
        self.assertIn("has only ['who_dairy_free_vegan_share'], which is too small to commit on", weak[0])
        self.assertEqual(hits({"text": "try plant milks for a term", "fact_ids": ["menus_with_dairy_free", "who_dairy_free_vegan_share"],
                               "stance": "test"}), [])
        self.assertFalse([p for p in self.problems(self.plain) if said in p])                   # the shipped verdict follows the rule

    def test_a_stars_at_stake_fact_names_its_base_not_who_agrees(self):
        stake = {"id": "stake:taste", "kind": "stars at stake", "label": "taste", "level": "Fair", "n": 51, "n_unit": "reviews",
                 "shops_agreeing": 6, "shops_total": 6}
        self.assertEqual(vm.sure(stake).sentence, "Fair evidence: 51 complaints about taste at 6 shops.")
        rate = {"id": "theme:taste", "kind": "complaint", "label": "taste", "level": "Fair", "n": 169, "n_unit": "comments",
                "shops_agreeing": 1, "shops_total": 6}
        self.assertEqual(vm.sure(rate).sentence, "Fair evidence: 169 comments, and 1 of 6 shops agree.")       # a rate keeps "shops agree"
        for line in self.view.stars_at_stake.groups:
            for t in line.topics:
                self.assertRegex(t.how_sure.sentence, r"^(Strong|Fair|Thin) evidence: \d+ complaints? about .+ at \d+ shops\.$")
        # a reason or a step that leans on what a complaint costs carries that fact's own how-sure line
        for item in list(self.view.reasons) + list(self.view.recipe):
            if "complaints about" in item.proof.how_sure.sentence:
                self.assertNotIn("agree", item.proof.how_sure.sentence)

    def test_a_menu_claim_says_the_menus_were_checked_online(self):
        claim = {"id": "menu:diet", "kind": "menu", "level": "Fair", "n": 6, "n_unit": "menus", "shops_agreeing": 4, "shops_total": 6}
        self.assertEqual(vm.sure(claim).caveat, "Menus checked online; ask in store.")           # also for a run saved before the caveat
        self.assertEqual(vm.sure({**claim, "caveat": "Menus checked online; ask in store."}).caveat, "Menus checked online; ask in store.")
        self.assertIsNone(vm.sure({**claim, "id": "theme:taste", "kind": "theme", "n_unit": "reviews"}).caveat)

    def test_claudes_idea_names_a_fact_from_the_hunch_it_rests_on(self):
        idea = next(p for p in self.sample["stages"]["strategy"]["data"]["win_plays"] if p.get("original"))
        rests_on = vm.hunch_facts(self.f, idea["hunch_id"])
        self.assertTrue(rests_on)
        step = next(s for s in self.plain["recipe"] if s["play"] == "idea")
        used = {m for k in ("title", "why", "how_to_measure") for m in vm.SLOT.findall(step[k])}
        self.assertTrue(used & rests_on, (used, sorted(rests_on)))           # the shipped step does
        other = next(x["id"] for x in self.table if x["id"] not in rests_on and x["how_sure"] == "Strong" and x["about"] == "crowd")
        recipe = copy.deepcopy(self.plain["recipe"])
        mine = next(s for s in recipe if s["play"] == "idea")
        mine.update(why="Shops here are well rated: {%s}." % other, how_to_measure="Count the remakes each week.", title="A promise")
        hits = vm.plain_rule_problems({**self.plain, "recipe": recipe}, self.f, self.table)
        self.assertTrue(any(f"the \"idea\" step rests on hunch {idea['hunch_id']} and must name at least one of its facts" in p for p in hits), hits)
        self.assertEqual(vm.hunch_facts(self.f, "h99"), set())

    def test_a_commit_clause_cannot_read_as_a_trial_or_cite_nothing(self):
        clauses = copy.deepcopy(self.clauses)
        clauses[0] = {"text": "try answering every review", "fact_ids": ["reply_share"], "stance": "commit"}
        self.assertTrue(any("a commit clause must not read as a trial" in p for p in self.problems(self.with_clauses(clauses))))
        clauses[0] = {"text": "answer every review", "fact_ids": ["made_up_fact"], "stance": "commit"}
        self.assertTrue(any("fact_ids must name facts that exist" in p for p in self.problems(self.with_clauses(clauses))))

    def test_every_reason_supports_a_clause(self):
        cited = set().union(*(set(c["fact_ids"]) for c in self.clauses))
        for r in self.plain["reasons"]:
            used = {m for k in ("headline", "number_phrase", "meaning") for m in vm.SLOT.findall(r[k])}
            self.assertTrue(used & cited, r["headline"])
        clauses = [c for c in copy.deepcopy(self.clauses)]
        for c in clauses:                                                   # the clauses now cite something no reason uses
            c["fact_ids"] = ["shops_listed"]
        self.assertTrue(any("supports no verdict clause" in p for p in self.problems(self.with_clauses(clauses))))

    def test_one_reason_one_claim(self):
        known = fact_book.by_id(self.table)
        for r in self.plain["reasons"]:
            self.assertIsInstance(r["about"], str)
            for k in ("headline", "number_phrase", "meaning"):
                for slot in vm.SLOT.findall(r[k]):
                    self.assertIn(known[slot]["about"], (r["about"], "reading"), (r["headline"], slot))
        for written, shown in zip(self.plain["reasons"], self.view.reasons):       # the proof is that topic's proof, nothing joined to it
            own = vm.stake_proof(self.f, written["about"], written, self.f.evidence(written["about"]))   # its how-sure line follows the fact it leans on
            self.assertEqual((shown.proof.counts, shown.proof.how_sure, shown.proof.sources, shown.proof.summary),
                             (own.counts, own.how_sure, own.sources, own.summary))
        late = self.f.evidence("hours:late_night")
        self.assertEqual(late.how_sure.sentence, f"Strong evidence: a count of all {len(self.view.rivals)} shops.")   # a count of every shop
        reasons = copy.deepcopy(self.plain["reasons"])
        reasons[0] = {"about": "hours:late_night", "headline": "Room on hours and price",
                      "number_phrase": "only {late_weeknight} of {hours_shops} shops stay open past {late_hour} on weeknights",
                      "meaning": "A price under the typical {typical_price} adds a second draw."}
        hits = [p for p in self.problems(self.changed(reasons=reasons)) if "plain.reasons[0]" in p]
        self.assertTrue(any("one reason, one claim" in p and "typical_price" in p for p in hits), hits)
        reasons[0]["about"] = ["hours:late_night", "price"]
        self.assertTrue(any("about must be a single key" in p for p in self.problems(self.changed(reasons=reasons))))

    def test_no_watch_out_doubts_a_commitment(self):
        commit = next(c for c in self.clauses if c["stance"] == "commit")
        fact = commit["fact_ids"][0]
        first = self.plain["watch_outs"][0]
        doubt = {**first, "headline": "Not settled yet", "sentence": "This rests on {%s}. Test it before you commit." % fact}
        hits = self.problems(self.changed(watch_outs=[doubt] + self.plain["watch_outs"][1:]))
        self.assertTrue(any("doubts what the verdict commits to" in p for p in hits), hits)
        plain_fact = {**first, "headline": "Worth knowing", "sentence": "This rests on {%s}, a figure to keep in view." % fact}
        self.assertFalse(any("doubts what the verdict commits to" in p
                             for p in self.problems(self.changed(watch_outs=[plain_fact] + self.plain["watch_outs"][1:]))))
        for w in self.plain["watch_outs"]:                                   # the shipped watch-outs doubt only what is being tested
            self.assertFalse(any("doubts what the verdict commits to" in p for p in self.problems(self.plain)))

    def test_the_price_tip_follows_the_price_hunch(self):
        strat = self.sample["stages"]["strategy"]["data"]
        rule, ladder, rec = strat["price_rule"], self.sample["stages"]["signals"]["data"]["price_ladder"], strat["recommended_price"]
        held = any(h["verdict"] == "holds" for h in rule["price_hunches"])
        if held:                                                             # the price hunch holds: the strategist's price stands
            self.assertEqual(rule["price_is"], "the strategist's choice, rounded to the nearest 25 cents")
        else:                                                                # otherwise Python sets the typical price for the same size
            self.assertEqual((rec["price"], rule["price_is"]), (fact_book.to_step(ladder["median"]),
                                                                "the typical price, rounded to the nearest 25 cents: no hunch about price holds"))
        self.assertEqual(rec["price"] * 4, int(rec["price"] * 4))            # a price a menu board carries: a multiple of 25 cents
        self.assertEqual(self.view.price_tip.our_price, rec["price"])
        self.assertEqual(self.view.price_tip.typical_price, ladder["median"])
        self.assertEqual(next(i.value for i in self.view.money_check.inputs if i.id == "drink_price"), rec["price"])   # the money check uses it
        self.assertIn(fact_book.slots(self.table)["our_price"], self.view.price_tip.sentence)
        silent = self.changed(price_tip="Price the classic milk tea like the shops around you.")
        self.assertTrue(any("must state {our_price}" in p for p in self.problems(silent)))
        # a price at the typical level is never called "under" it: the same sample, with the price the rule would set
        # (rounding to the nearest 25 cents is not a lower price either)
        for price in (ladder["median"], fact_book.to_step(ladder["median"])):
            doc = copy.deepcopy(self.sample)
            doc["stages"]["strategy"]["data"]["recommended_price"]["price"] = price
            under = self.changed(price_tip="Charge {our_price} for a classic milk tea, just under the typical {typical_price} here.")
            self.assertTrue(any("not under it" in p for p in vm.plain_rule_problems(under, vm.Facts(doc))), price)
            level = self.changed(price_tip="Charge {our_price} for a classic milk tea, about the typical {typical_price} here.")
            self.assertFalse(any("price_tip" in p for p in vm.plain_rule_problems(level, vm.Facts(doc))), price)
        # like for like: the same drink at a regular size; other sizes and drinks are shown, marked, and left out
        compared = [e for e in ladder["entries"] if e["compared"]]
        self.assertEqual([r.compared for r in self.view.price_tip.rival_prices], [e["compared"] for e in ladder["entries"]])
        self.assertEqual((len(compared), ladder["prices_found"]), (ladder["prices_compared"], len(ladder["entries"])))
        self.assertLess(len(compared), len(ladder["entries"]))
        for r in self.view.price_tip.rival_prices:
            if not r.compared:
                self.assertRegex(r.note, r"^(A small size|A large size|A different drink), so it is not compared\.$")
        small = next(e for e in ladder["entries"] if e["not_compared"] == "small size")
        self.assertLess(small["price"], ladder["median"])                    # the small cup was pulling the typical price down

    def test_claudes_idea_rests_on_a_hunch_that_holds_or_tests_a_mixed_one(self):
        hunches = {h["id"]: h["verdict"] for h in self.sample["stages"]["hunches"]["data"]["hunches"]}
        plays = self.sample["stages"]["strategy"]["data"]["win_plays"]
        idea = next(p for p in plays if p.get("original"))
        self.assertIsNone(idea["play_id"])                                   # Claude's own design, not a catalog play
        self.assertTrue(all(p["test"] is None for p in plays if not p.get("original")))
        if "holds" in hunches.values():
            self.assertEqual((hunches[idea["hunch_id"]], idea["test"], idea["label"]), ("holds", None, "Claude's idea"))
        else:
            self.assertEqual((hunches[idea["hunch_id"]], idea["label"]), ("mixed", "Claude's idea: a test"))
            self.assertTrue(set(idea["test"]["fact_ids"]) & set(fact_book.MONEY_FACTS))
        self.assertIn("claude_idea", {x.kind for x in self.view.recipe})
        # when no hunch holds, the play is a time-boxed test, and its step must read as one and state the keep-or-stop number
        doc = copy.deepcopy(self.sample)
        mine = next(p for p in doc["stages"]["strategy"]["data"]["win_plays"] if p.get("original"))
        mine["test"] = {"weeks": 6, "keep_if": "each late hour sells the break-even", "stop_if": "it does not", "fact_ids": ["late_hour_drinks"]}
        f = vm.Facts(doc)
        recipe = copy.deepcopy(self.plain["recipe"])
        step = next(x for x in recipe if x["play"] == "idea")
        step.update(title="Keep later hours", how_to_measure="See how it feels after a few weeks.")
        hits = vm.plain_rule_problems(self.changed(recipe=recipe), f)
        self.assertTrue(any("must read as one (try, test)" in p for p in hits), hits)
        self.assertTrue(any("must state its keep-or-stop number" in p and "late_hour_drinks" in p for p in hits), hits)
        step.update(title="Try later hours for six weeks", how_to_measure="Keep them only while each late hour sells {late_hour_drinks} drinks.")
        self.assertFalse(any("plain.recipe" in p for p in vm.plain_rule_problems(self.changed(recipe=recipe), f)))
        without = [x for x in self.plain["recipe"] if x["play"] != "idea"]
        self.assertTrue(any("must be one of the steps" in p for p in vm.plain_rule_problems(self.changed(recipe=without), f)))


class WritePlainTest(Base):
    """write_plain with a fake Claude: Python fills the slots, runs the checks, and sends a rejection back."""

    def fake(self, *answers):
        prompts, queue = [], list(answers)

        def call(tag, system, prompt, schema, model, effort, max_tokens, refresh=False, subject=None):
            self.assertEqual((tag, model), ("write_plain", "claude-opus-5-5"))
            answer = queue.pop(0)
            self.assertEqual(llm.schema_errors(answer, schema), [])
            prompts.append(prompt)
            return copy.deepcopy(answer)
        return call, prompts

    def test_a_clean_answer_is_accepted_and_round_trips(self):
        call, prompts = self.fake(as_answer(self.plain))
        with mock.patch.object(block_scout, "_claude", call):
            out = block_scout.write_plain(self.sample)
        self.assertEqual((out["attempts"], out["block"]), (1, self.plain))
        self.assertIn("STYLE EXAMPLE", prompts[0])
        shown = json.loads(prompts[0].split("DATA:\n", 1)[1].split("\n\nSTYLE EXAMPLE", 1)[0])
        self.assertEqual({x["id"] for x in shown["facts"]}, {x["id"] for x in self.table})
        self.assertEqual({x["how_sure"] for x in shown["facts"]}, {"Strong", "Fair", "Thin"})
        self.assertNotIn("reviews", json.dumps(shown["shops_we_read"][0].keys().__repr__()))      # themes and counts, never review text
        for t in shown["themes"]:
            if t["group"]:
                self.assertEqual(t["group_is_firm"], t["theme"] not in vm.hinge_themes(self.f))
        self.assertEqual({x["id"] for x in shown["test_only_facts"]}, set(vm.test_only_facts(self.f, self.table)))   # what may only be a trial
        self.assertEqual(shown["price_rule"], self.sample["stages"]["strategy"]["data"]["price_rule"])
        self.assertEqual(shown["local_gaps"], vm.local_gaps(self.table, vm.test_only_facts(self.f, self.table)))   # each gap, with its demand

    def test_a_rejected_answer_goes_back_with_the_problems(self):
        bad = as_answer(self.plain)
        bad["price_tip"] += " Save 50 cents."
        bad["captions"][0]["title"] = f"Beat {self.view.rivals[0].name}"
        call, prompts = self.fake(bad, as_answer(self.plain))
        with mock.patch.object(block_scout, "_claude", call):
            out = block_scout.write_plain(self.sample)
        self.assertEqual((out["attempts"], out["block"]), (2, self.plain))
        retry = prompts[1]
        self.assertTrue(retry.startswith(prompts[0]))
        for said in ("PREVIOUS ANSWER:", "PROBLEMS:", "number typed by hand (50)", "customer-facing copy names a rival"):
            self.assertIn(said, retry)

    def test_copy_that_never_passes_is_never_used(self):
        bad = as_answer(self.plain)
        bad["price_tip"] += " Save 50 cents."
        call, prompts = self.fake(*[bad] * block_scout.WRITE_ATTEMPTS)
        with mock.patch.object(block_scout, "_claude", call), self.assertRaises(RuntimeError):
            block_scout.write_plain(self.sample)
        self.assertEqual(len(prompts), block_scout.WRITE_ATTEMPTS)


    def test_rewrite_plain_keeps_every_other_stage(self):
        import tempfile
        call, _ = self.fake(as_answer(self.plain))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "run.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({**self.sample, "usage_log": [{"stage": "write_plain", "model": "claude-opus-5-5", "effort": "medium",
                                                         "input_tokens": 5, "output_tokens": 5, "estimated": True, "cached": False},
                                                        {"stage": "strategy", "model": "claude-opus-5-5", "effort": "medium",
                                                         "input_tokens": 1000, "output_tokens": 100, "estimated": True, "cached": False}]}, f)
            with mock.patch.object(block_scout, "_claude", call):
                out = block_scout.rewrite_plain(path)
            new = load(out)
        self.assertNotEqual(out, path)                                                  # the old run is left as it was
        self.assertEqual(new["stages"]["plain"]["data"], {"block": self.plain, "attempts": 1})
        for name in ("signals", "strategy", "moves", "hunches"):
            self.assertEqual(new["stages"][name], self.sample["stages"][name], name)
        self.assertEqual([e["stage"] for e in new["usage_log"]], ["strategy"])           # the fake logged no call of its own
        self.assertEqual(new["cost_receipt"]["label"], "estimated at API prices, not counting thinking")
        self.assertEqual(new["plain_rewritten"]["from"], "run.json")


class HunchesAndCostTest(Base):
    def test_each_hunch_shows_its_ruling_checks_and_facts(self):
        saved = self.sample["stages"]["hunches"]["data"]["hunches"]
        self.assertTrue(3 <= len(saved) <= 4)
        self.assertEqual([h.id for h in self.view.hunches], [h["id"] for h in saved])
        known = fact_book.by_id(self.table)
        for h, raw in zip(self.view.hunches, saved):
            self.assertIn(h.verdict, ("holds", "mixed", "doesnt_hold"))
            self.assertTrue(h.if_fails.startswith("If this fails, the plan changes by"))
            self.assertTrue(1 <= len(h.checks) <= 3)
            self.assertEqual(len(vm.sentences(h.ruling)), 1)
            self.assertNotIn("{", h.hunch + h.ruling + h.if_fails)
            self.assertTrue(h.cited)
            for x in h.cited:
                self.assertIn(x.id, known)                                   # a ruling cites only facts that exist
                self.assertEqual(x.text, vm.fact_ref(known[x.id], known).text)       # as it reads alone: a count carries its total
                self.assertTrue(x.text.startswith(known[x.id]["text"]) or x.text == vm.NO_CLEAR_EFFECT)
            for slot in vm.SLOT.findall(raw["sentence"]):
                self.assertIn(slot, raw["fact_ids"])
            for c in h.checks:
                self.assertIn(c.check, ("busy_share", "late_check", "mentions", "stars_at_stake", "price_position", "new_arrivals", "calendar"))
                self.assertTrue(c.facts)

    def test_claudes_idea_rests_on_a_hunch(self):
        hunches = {h["id"]: h["verdict"] for h in self.sample["stages"]["hunches"]["data"]["hunches"]}
        ideas = [p for p in self.sample["stages"]["strategy"]["data"]["win_plays"] if p.get("original")]
        self.assertLessEqual(len(ideas), 1)
        for p in ideas:                               # it rests on a hunch that holds, or it is a test of a mixed one
            self.assertIn(hunches[p["hunch_id"]], ("holds", "mixed"))
            self.assertEqual(p["test"] is None, hunches[p["hunch_id"]] == "holds")

    def test_cost_is_an_estimate_per_run_at_api_prices(self):
        cost = self.view.how_it_works.cost
        self.assertTrue(cost.available)
        self.assertEqual(cost.label, "Estimated cost per run at API prices, not counting thinking")
        self.assertIn("estimated", cost.note.lower())
        self.assertIn("Thinking is billed as output and is not counted", cost.note)
        self.assertIn("for one clean run, each step asked once", cost.note)
        calls = {x.step: x.calls for x in cost.lines}
        read = len(self.sample["stages"]["profiles"]["data"])
        self.assertEqual((calls["Sorting reviews by topic"], calls["Reading menu pages"]), (read, read))     # only the shops we read
        self.assertEqual({v for k, v in calls.items() if k not in ("Sorting reviews by topic", "Reading menu pages")}, {1})   # one ask per step
        self.assertAlmostEqual(sum(x.cost_usd for x in cost.lines), cost.total_usd, places=3)
        self.assertEqual(sum(x.input_tokens for x in cost.lines), cost.input_tokens)
        prices = {"Claude Opus 5.5": (4, 20), "Claude Sonnet 5.5": (2, 10)}       # models are named in words
        self.assertEqual((vm.model_name("claude-opus-5-5"), vm.model_name("claude-haiku-5-5-20261001"), vm.model_name("other")),
                         ("Claude Opus 5.5", "Claude Haiku 5.5", "other"))
        for x in cost.lines:
            i, o = prices[x.model]
            self.assertAlmostEqual(x.cost_usd, (x.input_tokens * i + x.output_tokens * o) / 1e6, delta=0.0001)
        self.assertEqual({x.model for x in cost.lines}, set(prices))
        text = json.dumps(self.data["how_it_works"]).lower()
        for word in ("spent", "paid", "invoice", "was billed", "were billed", "charged"):      # an estimate, never money spent
            self.assertNotIn(word, text)

    def test_the_backend_is_not_in_the_sample_or_the_report(self):
        docs = (os.path.join(ROOT, "README.md"), os.path.join(ROOT, "docs", "engine.md"))
        for path in (SAMPLE, REPORT, *docs):
            with open(path, encoding="utf-8") as f:
                text = f.read().lower()
            for word in ("llm_backend", "blockscout_llm", "subagent", "runs/handoff", "handoff backend", ".request.json", ".answer.json"):
                self.assertNotIn(word, text, path)
            # the bare word may only be a shop's own counter routine ("order-check and handoff routine"), never the backend
            for hit in re.finditer(r"hand-?off", text):
                self.assertNotIn(path, docs, "the README and the engine notes never use the word")
                self.assertRegex(text[max(hit.start() - 60, 0):hit.end() + 30], r"(greeting|order|counter|drink|cup)")
        self.assertNotIn("meta", self.sample)
        self.assertNotIn("usage_log", self.sample)


if __name__ == "__main__":
    unittest.main()
