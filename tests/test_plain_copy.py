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
        for key in ("verdict_sentence", "reasons", "recipe", "watch_outs", "price_tip", "rivals", "this_week"):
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
        self.assertFalse(set(vm.SLOT.findall(self.plain["verdict_sentence"])) & weak)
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

    def test_people_staff_and_hygiene_are_caught_everywhere(self):
        first = self.plain["watch_outs"][0]
        for sentence in ("Late hours need more staff, about {late_hour_drinks} drinks an hour.", "The owner of a rival may reply to {reply_share} reviews.",
                         "Shops here are clean, and {popular_shops} are well rated."):
            plain = self.changed(watch_outs=[{**first, "sentence": sentence}] + self.plain["watch_outs"][1:])
            self.assertTrue(any("people, staff or hygiene" in p for p in self.problems(plain)), sentence)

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
        plain = self.changed(watch_outs=[{**first, "sentence": f"{word.capitalize()} is a fix first topic for {{popular_shops}} shops."}]
                             + self.plain["watch_outs"][1:])
        self.assertTrue(any("hinges on a threshold" in p for p in self.problems(plain)))
        for path, text in vm.plain_copy(self.plain):                         # the shipped copy leans on stars, not labels
            self.assertNotRegex(text, vm.GROUP_LABELS, path)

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
        "verdict_sentence": block["verdict_sentence"],
        "reasons": [{**r, "about": r["about"] if isinstance(r["about"], list) else [r["about"]]} for r in block["reasons"]],
        "recipe": [{**r, "play": str(r["play"])} for r in block["recipe"]],
        "watch_outs": block["watch_outs"], "price_tip": block["price_tip"],
        "rivals": [{"id": k, **v} for k, v in block["rivals"].items()],
        "captions": [{"play": k, **v} for k, v in block["this_week"]["captions"].items()],
    }


class WritePlainTest(Base):
    """write_plain with a fake Claude: Python fills the slots, runs the checks, and sends a rejection back."""

    def fake(self, *answers):
        prompts, queue = [], list(answers)

        def call(tag, system, prompt, schema, model, effort, max_tokens, refresh=False):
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
        bad["verdict_sentence"] = "Yes, with 3 changes."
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
        self.assertEqual(new["cost_receipt"]["label"], "estimated at API prices")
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
                self.assertEqual(x.text, known[x.id]["text"])
            for slot in vm.SLOT.findall(raw["sentence"]):
                self.assertIn(slot, raw["fact_ids"])
            for c in h.checks:
                self.assertIn(c.check, ("busy_share", "late_check", "mentions", "stars_at_stake", "price_position", "new_arrivals", "calendar"))
                self.assertTrue(c.facts)

    def test_claudes_idea_is_kept_only_when_it_cites_a_hunch_that_holds(self):
        holds = {h["id"] for h in self.sample["stages"]["hunches"]["data"]["hunches"] if h["verdict"] == "holds"}
        ideas = [p for p in self.sample["stages"]["strategy"]["data"]["win_plays"] if p.get("original")]
        for p in ideas:
            self.assertIn(p["hunch_id"], holds)
        if not holds:
            self.assertEqual(ideas, [])
            self.assertEqual({s.kind for s in self.view.recipe}, {"playbook"})

    def test_cost_is_an_estimate_per_run_at_api_prices(self):
        cost = self.view.how_it_works.cost
        self.assertTrue(cost.available)
        self.assertEqual(cost.label, "Estimated cost per run at API prices")
        self.assertIn("estimated", cost.note.lower())
        self.assertAlmostEqual(sum(x.cost_usd for x in cost.lines), cost.total_usd, places=3)
        self.assertEqual(sum(x.input_tokens for x in cost.lines), cost.input_tokens)
        prices = {"claude-opus-5-5": (4, 20), "claude-sonnet-5-5": (2, 10)}
        for x in cost.lines:
            i, o = prices[x.model]
            self.assertAlmostEqual(x.cost_usd, (x.input_tokens * i + x.output_tokens * o) / 1e6, places=4)
        self.assertEqual({x.model for x in cost.lines}, set(prices))
        text = json.dumps(self.data["how_it_works"]).lower()
        for word in ("spent", "paid", "billed", "invoice"):
            self.assertNotIn(word, text)

    def test_the_backend_is_not_in_the_sample_or_the_report(self):
        for path in (SAMPLE, REPORT, os.path.join(ROOT, "README.md")):
            with open(path, encoding="utf-8") as f:
                text = f.read().lower()
            for word in ("handoff", "llm_backend", "subagent"):
                self.assertNotIn(word, text, path)
        self.assertNotIn("meta", self.sample)
        self.assertNotIn("usage_log", self.sample)


if __name__ == "__main__":
    unittest.main()
