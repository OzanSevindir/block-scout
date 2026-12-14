"""The handoff backend and the stages that lean on it: request files, answers, schema rejections, the stable
hash, estimated usage and the cost receipt; then, with a fake Claude, hunch checks, fact ids and the strategy's
"Claude's idea" play. No network, no API: every test runs with the offline guard on.

Run: python -m unittest discover -s tests -v
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import socket
import sys
import tempfile
import unittest
from datetime import date
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]

from test_analyze import TODAY, fixture  # noqa: E402

try:
    import block_scout  # noqa: E402
    import llm  # noqa: E402
    ENGINE = True
except ImportError:  # anthropic / requests / dotenv not installed
    ENGINE = False

SCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}, "score": {"type": "integer"}},
          "required": ["answer", "score"], "additionalProperties": False}
CALL = dict(model="claude-opus-5-5", effort="medium", stage="demo")


@unittest.skipUnless(ENGINE, "engine dependencies not installed")
class HandoffCase(unittest.TestCase):
    """Each test gets its own handoff folder, the handoff backend, and the offline guard."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="handoff-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        env = mock.patch.dict(os.environ, {"BLOCKSCOUT_LLM": "handoff", "BLOCKSCOUT_HANDOFF_DIR": self.dir,
                                           "BLOCKSCOUT_OFFLINE": "1"})
        env.start()
        self.addCleanup(env.stop)
        llm.clear_pending()
        self.mark = len(llm.usage_log)

    def paths(self, system="sys", prompt="ask", schema=SCHEMA, **kw):
        c = {**CALL, **kw}
        return llm.handoff_paths(c["stage"], c["model"], c["effort"], system, prompt, schema)

    def answer(self, value, **kw):
        _, ans = self.paths(**kw)
        with open(ans, "w", encoding="utf-8") as f:
            json.dump(value, f)

    def load(self, path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)


class BackendTest(HandoffCase):
    def test_a_request_file_is_written_and_the_call_stops(self):
        with self.assertRaises(llm.HandoffPending) as stop:
            llm.json_call("sys", "ask", SCHEMA, **CALL)
        req, ans = self.paths()
        self.assertEqual(stop.exception.request_path, req)
        self.assertTrue(os.path.exists(req) and not os.path.exists(ans))
        doc = self.load(req)
        self.assertEqual((doc["stage"], doc["model"], doc["effort"]), ("demo", "claude-opus-5-5", "medium"))
        self.assertEqual((doc["prompt"], doc["schema"], doc["rejected"]), ("ask", SCHEMA, []))
        self.assertTrue(doc["system"].endswith("\n\nsys") and doc["system"].startswith("Today's date is "))
        self.assertEqual(doc["answer_file"], os.path.basename(ans))
        self.assertIn("Read no other file", doc["how_to_answer"])
        self.assertEqual([p["request"] for p in llm.pending()], [req])
        self.assertEqual(len(llm.usage_log), self.mark)                     # nothing was answered, nothing is counted
        with self.assertRaises(llm.HandoffPending):                         # asking again is the same request, listed once
            llm.json_call("sys", "ask", SCHEMA, **CALL)
        self.assertEqual(len(llm.pending()), 1)
        self.assertEqual(sorted(os.listdir(self.dir)), [os.path.basename(req)])

    def test_a_valid_answer_is_picked_up(self):
        self.answer({"answer": "yes", "score": 3})
        self.assertEqual(llm.json_call("sys", "ask", SCHEMA, **CALL), {"answer": "yes", "score": 3})
        self.assertEqual(llm.pending(), [])
        entry = llm.usage_log[-1]
        self.assertEqual((entry["stage"], entry["model"], entry["estimated"], entry["cached"]), ("demo", "claude-opus-5-5", True, False))
        system = f"Today's date is {llm.today()}.\n\nsys"
        self.assertEqual(entry["input_tokens"], llm.estimate_tokens(system, "ask", json.dumps(SCHEMA)))        # characters / 4
        self.assertEqual(entry["output_tokens"], llm.estimate_tokens(json.dumps({"answer": "yes", "score": 3})))
        self.assertEqual(llm.estimate_tokens("abcd", "e"), 2)                                                   # 5 characters, rounded up

    def test_an_answer_that_breaks_the_schema_is_rejected_and_the_request_carries_the_errors(self):
        req, ans = self.paths()
        self.answer({"answer": 7, "extra": True})
        with self.assertRaises(llm.HandoffPending) as stop:
            llm.json_call("sys", "ask", SCHEMA, **CALL)
        self.assertEqual(stop.exception.rejected, 1)
        self.assertFalse(os.path.exists(ans))                               # moved aside, never returned
        self.assertTrue(os.path.exists(ans.replace(".answer.json", ".rejected-1.json")))
        errors = self.load(req)["rejected"][0]["errors"]
        self.assertEqual(sorted(errors), ["$.answer: expected string, got int", "$: missing 'score'", "$: unexpected key 'extra'"])
        self.assertEqual(len(llm.usage_log), self.mark)
        with open(ans, "w", encoding="utf-8") as f:                         # not JSON at all: rejected the same way
            f.write("here is my answer")
        with self.assertRaises(llm.HandoffPending):
            llm.json_call("sys", "ask", SCHEMA, **CALL)
        self.assertEqual(len(self.load(req)["rejected"]), 2)
        self.answer({"answer": "ok", "score": 1})                           # a fixed answer is accepted
        self.assertEqual(llm.json_call("sys", "ask", SCHEMA, **CALL), {"answer": "ok", "score": 1})

    def test_the_hash_is_stable_and_covers_exactly_the_request(self):
        base = llm.request_hash("claude-opus-5-5", "medium", "sys", "ask", SCHEMA)
        self.assertEqual(base, llm.request_hash("claude-opus-5-5", "medium", "sys", "ask", copy.deepcopy(SCHEMA)))
        reordered = {"additionalProperties": False, "required": ["answer", "score"], "type": "object",
                     "properties": {"score": {"type": "integer"}, "answer": {"type": "string"}}}
        self.assertEqual(base, llm.request_hash("claude-opus-5-5", "medium", "sys", "ask", reordered))          # key order does not matter
        self.assertRegex(base, r"^[0-9a-f]{16}$")
        changed = [llm.request_hash("claude-sonnet-5-5", "medium", "sys", "ask", SCHEMA),
                   llm.request_hash("claude-opus-5-5", "low", "sys", "ask", SCHEMA),
                   llm.request_hash("claude-opus-5-5", "medium", "sys!", "ask", SCHEMA),
                   llm.request_hash("claude-opus-5-5", "medium", "sys", "ask?", SCHEMA),
                   llm.request_hash("claude-opus-5-5", "medium", "sys", "ask", {**SCHEMA, "required": ["answer"]})]
        self.assertEqual(len({base, *changed}), 6)
        with mock.patch.object(llm, "today", return_value="2031-01-01"):                                        # the date is not part of it
            self.assertEqual(self.paths(), llm.handoff_paths("demo", "claude-opus-5-5", "medium", "sys", "ask", SCHEMA))
        self.assertTrue(os.path.basename(self.paths()[0]).startswith(f"demo-{base}."))

    def test_a_semantic_retry_is_a_new_request(self):
        first = self.paths()[0]
        second = self.paths(prompt="ask\n\nYour previous answer had these problems; fix them:\n- too long")[0]
        self.assertNotEqual(first, second)                                  # the errors travel in the prompt, as with the API

    def test_handoff_never_touches_the_network_or_the_api(self):
        boom = AssertionError("the handoff backend reached the network")
        self.answer({"answer": "yes", "score": 3})
        with mock.patch.object(socket, "socket", side_effect=boom), mock.patch.object(socket, "create_connection", side_effect=boom), \
                mock.patch.object(llm, "client", side_effect=boom), mock.patch.object(llm, "create", side_effect=boom):
            self.assertEqual(llm.json_call("sys", "ask", SCHEMA, **CALL)["score"], 3)
            with self.assertRaises(llm.HandoffPending):
                llm.json_call("sys", "something new", SCHEMA, **CALL)

    def test_the_api_backend_is_the_default_and_still_guarded(self):
        import offline
        with mock.patch.dict(os.environ, {"BLOCKSCOUT_LLM": ""}):
            self.assertEqual(llm.backend(), "api")
            with self.assertRaises(offline.OfflineError):
                llm.json_call("sys", "ask", SCHEMA, **CALL)
        self.assertEqual(llm.backend(), "handoff")

    def test_schema_check_covers_what_the_engines_schemas_use(self):
        nullable = {"anyOf": [{"type": "integer"}, {"type": "null"}]}
        schema = {"type": "object", "additionalProperties": False, "required": ["items", "pick"], "properties": {
            "items": {"type": "array", "minItems": 1, "maxItems": 2, "items": {"type": "string", "enum": ["a", "b"]}},
            "pick": nullable, "n": {"type": "number"}}}
        self.assertEqual(llm.schema_errors({"items": ["a"], "pick": None, "n": 1.5}, schema), [])
        self.assertEqual(llm.schema_errors({"items": ["b", "a"], "pick": 4}, schema), [])
        bad = llm.schema_errors({"items": ["a", "c", "b"], "pick": "x", "n": True}, schema)
        self.assertEqual(len(bad), 4)
        self.assertTrue(any("at most 2" in e for e in bad) and any("'c' is not one of" in e for e in bad))
        self.assertTrue(any("$.pick: matches none" in e for e in bad) and any("$.n: expected number" in e for e in bad))
        self.assertEqual(llm.schema_errors({"items": [], "pick": None}, schema), ["$.items: needs at least 1 items, has 0"])
        self.assertEqual(llm.schema_errors([1], {"type": "object"}), ["$: expected object, got list"])


class ReceiptTest(HandoffCase):
    def test_tokens_per_stage_priced_at_api_list_prices(self):
        log = [{"stage": "tagging", "model": "claude-sonnet-5-5", "effort": "low", "input_tokens": 400_000, "output_tokens": 100_000, "estimated": True, "cached": False},
               {"stage": "tagging", "model": "claude-sonnet-5-5", "effort": "low", "input_tokens": 100_000, "output_tokens": 0, "estimated": True, "cached": False},
               {"stage": "strategy", "model": "claude-opus-5-5", "effort": "medium", "input_tokens": 250_000, "output_tokens": 50_000, "estimated": False, "cached": False}]
        r = llm.receipt(log)
        self.assertEqual(r["label"], "estimated at API prices")
        rows = {x["stage"]: x for x in r["stages"]}
        # Sonnet 5.5: $2 and $10 per million. 500,000 in = $1.00, 100,000 out = $1.00
        self.assertEqual((rows["tagging"]["calls"], rows["tagging"]["cost_usd"], rows["tagging"]["estimated"]), (2, 2.0, True))
        # Opus 5.5: $4 and $20 per million. 250,000 in = $1.00, 50,000 out = $1.00
        self.assertEqual((rows["strategy"]["cost_usd"], rows["strategy"]["estimated"]), (2.0, False))
        self.assertEqual(rows["strategy"]["price_per_million"], {"input": 4.0, "output": 20.0})
        self.assertEqual((r["total_usd"], r["input_tokens"], r["output_tokens"], r["tokens_estimated"]), (4.0, 750_000, 150_000, True))
        self.assertNotIn("handoff", json.dumps(r).lower())                  # which backend made the calls is not on the receipt
        unknown = llm.receipt([{**log[0], "model": "some-other-model"}])
        self.assertIsNone(unknown["stages"][0]["cost_usd"])                 # no price list, no invented price


class FixedDate(date):
    """The engine's clock, held at the fixture's day."""

    @classmethod
    def today(cls):
        return cls(TODAY.year, TODAY.month, TODAY.day)


def stub_collect():
    """Patches that replace the collect half of the engine with the small analyze fixture."""
    run = fixture()
    comp, profs = run["stages"]["competitors"]["data"], run["stages"]["profiles"]["data"]
    return [mock.patch.object(block_scout, "competitors", return_value=copy.deepcopy(comp)),
            mock.patch.object(block_scout, "profiles", return_value=copy.deepcopy(profs)),
            mock.patch.object(block_scout, "collect_extras", return_value=iter(())),
            mock.patch.object(block_scout.reviews, "themes_for", return_value=run["themes"]),
            mock.patch.object(block_scout, "RUNS_DIR", None)]


class EngineStopsCleanlyTest(HandoffCase):
    def scout(self, **kw):
        patches = stub_collect()
        patches[-1] = mock.patch.object(block_scout, "RUNS_DIR", os.path.join(self.dir, "runs"))
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        with mock.patch.object(block_scout, "date", FixedDate):
            return list(block_scout.scout("bubble tea", "Test District", **kw))

    def test_a_run_stops_at_the_first_claude_stage_and_picks_up_from_there(self):
        events = self.scout()
        done = [e["name"] for e in events if e["type"] == "stage"]
        self.assertEqual(done, ["competitors", "profiles", "signals"])
        last = events[-1]
        self.assertEqual((last["type"], last["stages_done"]), ("waiting", ["competitors", "profiles", "signals"]))
        self.assertEqual([(r["stage"], r["model"]) for r in last["requests"]], [("analysis", "claude-sonnet-5-5")])
        request = last["requests"][0]["request"]
        self.assertTrue(os.path.exists(request) and os.path.exists(last["progress_path"]))
        self.assertFalse(os.path.exists(os.path.join(self.dir, "runs")))                    # no half-finished run is saved as a run
        progress = self.load(last["progress_path"])
        self.assertEqual((progress["as_of"], progress["meta"]["llm_backend"]), (TODAY.isoformat(), "handoff"))
        self.assertEqual(sorted(progress["stages"]), ["competitors", "profiles", "signals"])

        # answer the request as the engine's own schema asks, then run again: the saved stages are not redone
        doc = self.load(request)
        self.assertEqual(llm.schema_errors(MINIMAL_ANALYSIS, doc["schema"]), [])
        with open(os.path.join(self.dir, doc["answer_file"]), "w", encoding="utf-8") as f:
            json.dump(MINIMAL_ANALYSIS, f)
        with mock.patch.object(block_scout.analyze, "analyze", side_effect=AssertionError("signals were recomputed")):
            again = self.scout(until="analysis")
        self.assertEqual([e["name"] for e in again if e["type"] == "stage"], ["analysis", "plays"])
        self.assertEqual(again[-1]["requests"], [])
        progress = self.load(last["progress_path"])
        self.assertEqual([(e["stage"], e["estimated"]) for e in progress["usage_log"]], [("analysis", True)])
        self.assertEqual(progress["stages"]["analysis"]["source"], "Claude (claude-sonnet-5-5)")

    def test_fresh_drops_saved_progress(self):
        self.scout()
        with mock.patch.object(block_scout.analyze, "analyze", wraps=block_scout.analyze.analyze) as scored:
            self.scout(fresh=True)
        self.assertEqual(scored.call_count, 1)                                              # everything ran again


MINIMAL_ANALYSIS = {"gaps": [], "insight_cards": [], "wishes": [], "menu_gaps": [],
                    "errc": {"eliminate": [], "reduce": [], "raise": [], "create": []}, "coming_soon_threats": []}


class FakeClaude:
    """Stands in for block_scout._claude: hands back queued answers per stage and keeps every prompt it was shown."""

    def __init__(self, **answers):
        self.answers = {k: list(v) for k, v in answers.items()}
        self.prompts: dict[str, list[str]] = {}

    def __call__(self, tag, system, prompt, schema, model, effort, max_tokens, refresh=False):
        self.prompts.setdefault(tag, []).append(prompt)
        answer = self.answers[tag].pop(0)
        errors = llm.schema_errors(answer, schema)
        assert not errors, f"the fake's {tag} answer breaks the engine's schema: {errors}"
        return copy.deepcopy(answer)


def check(name, **args):
    base = {"check": name, "days": None, "from_hour": None, "to_hour": None, "theme": None, "terms": None,
            "sentiment": None, "price": None, "months": None, "days_ahead": None}
    return {**base, **args}


def hunch(text, checks, if_fails="If this fails, the plan changes by closing at the usual hour."):
    return {"hunch": text, "why_it_matters": "The plan leans on it.", "checks": checks, "if_fails": if_fails}


@unittest.skipUnless(ENGINE, "engine dependencies not installed")
class HunchTest(unittest.TestCase):
    """Claude proposes and rules; Python runs the checks and refuses what it cannot stand behind."""

    @classmethod
    def setUpClass(cls):
        cls.saved = fixture()
        sig = block_scout.analyze.analyze(cls.saved, TODAY)
        block_scout.analyze.annotate(cls.saved, sig)
        cls.saved["stages"]["signals"] = {"source": "Python", "data": sig}
        cls.saved["stages"]["plays"] = {"source": "Python", "data": block_scout.plays.evaluate(sig, [])}
        cls.table = block_scout.facts.build(cls.saved)
        cls.theme = next(iter(sig["theme_totals"]))

    def good(self):
        return {"hunches": [hunch("Few shops stay open past {late_hour}.", [check("late_check")]),
                            hunch("Reviews here bring up the main topic often.", [check("mentions", theme=self.theme, sentiment="any")]),
                            hunch("Students come up in reviews.", [check("mentions", terms=["student", "study"], sentiment="any")])]}

    def test_hunches_run_their_checks_and_get_ids(self):
        fake = FakeClaude(hunches=[self.good()])
        with mock.patch.object(block_scout, "_claude", fake):
            out = block_scout.hunches("bubble tea", "Test District", self.saved, self.table)
        self.assertEqual([h["id"] for h in out], ["h1", "h2", "h3"])
        for h in out:
            for c in h["checks"]:
                self.assertIsNone(c["error"])
                self.assertTrue(c["facts"] and all(x["id"] and x["text"] for x in c["facts"]))
        self.assertEqual(len(fake.prompts["hunches"]), 1)
        self.assertIn('"check_menu"', fake.prompts["hunches"][0])

    def test_a_check_that_cannot_run_a_typed_number_or_an_unknown_fact_goes_back_once(self):
        bad = self.good()
        bad["hunches"][0] = hunch("About 3 shops stay open past {closing_bell}.", [check("busy_share", days=["monday"], from_hour=9, to_hour=5)],
                                  if_fails="We would close early.")
        fake = FakeClaude(hunches=[bad, self.good()])
        with mock.patch.object(block_scout, "_claude", fake):
            out = block_scout.hunches("bubble tea", "Test District", self.saved, self.table)
        self.assertEqual(len(out), 3)
        retry = fake.prompts["hunches"][1]
        self.assertIn("Your previous answer had these problems", retry)
        for said in ("check busy_share cannot run", "no fact has the id {closing_bell}", "number typed by hand (3)",
                     'if_fails must start with "If this fails, the plan changes by"'):
            self.assertIn(said, retry)
        with mock.patch.object(block_scout, "_claude", FakeClaude(hunches=[bad, bad])):
            with self.assertRaises(RuntimeError):                           # never accepted on the quiet
                block_scout.hunches("bubble tea", "Test District", self.saved, self.table)

    def judged(self, rulings):
        fake = FakeClaude(hunches=[self.good()], judge=rulings)
        with mock.patch.object(block_scout, "_claude", fake):
            return block_scout.hunch_stage("bubble tea", "Test District", self.saved), fake

    def test_rulings_may_cite_only_facts_that_exist(self):
        ok = {"rulings": [{"id": "h1", "verdict": "holds", "sentence": "Only {late_weeknight} of {hours_shops} shops stay open late.",
                           "fact_ids": ["late_weeknight", "hours_shops"]},
                          {"id": "h2", "verdict": "mixed", "sentence": "The reviews point both ways.", "fact_ids": ["shops_read"]},
                          {"id": "h3", "verdict": "doesn't hold", "sentence": "Few reviews say so.", "fact_ids": ["reviews_counted"]}]}
        invented = copy.deepcopy(ok)
        invented["rulings"][0].update(sentence="Only {late_weeknight} of 9 shops stay open late, by {made_up_fact}.",
                                      fact_ids=["late_weeknight", "made_up_fact"])
        invented["rulings"][1]["fact_ids"] = ["not_a_fact"]
        out, fake = self.judged([invented, ok])
        retry = fake.prompts["judge"][1]
        for said in ("h1: fact_ids names facts that do not exist: ['made_up_fact']", "no fact has the id {made_up_fact}",
                     "number typed by hand (9)", "h2: fact_ids names facts that do not exist: ['not_a_fact']"):
            self.assertIn(said, retry)
        self.assertEqual([h["verdict"] for h in out["hunches"]], ["holds", "mixed", "doesn't hold"])
        self.assertEqual(out["counts"], {"holds": 1, "mixed": 1, "doesn't hold": 1})
        numbers = block_scout.facts.slots(self.table)
        first = out["hunches"][0]
        self.assertEqual(first["sentence_filled"],                           # slots are filled by Python, from the table
                         f"Only {numbers['late_weeknight']} of {numbers['hours_shops']} shops stay open late.")
        self.assertNotIn("{", first["sentence_filled"] + first["hunch_filled"])
        with self.assertRaises(RuntimeError):
            self.judged([invented, invented])

    def test_a_ruling_must_list_the_facts_it_uses_and_cover_every_hunch(self):
        short = {"rulings": [{"id": "h1", "verdict": "holds", "sentence": "Only {late_weeknight} shops stay open late. That is few.",
                              "fact_ids": ["hours_shops"]}]}
        fake = FakeClaude(hunches=[self.good()], judge=[short, short])
        with mock.patch.object(block_scout, "_claude", fake), self.assertRaises(RuntimeError):
            block_scout.hunch_stage("bubble tea", "Test District", self.saved)
        retry = fake.prompts["judge"][1]
        for said in ("the sentence uses ['late_weeknight'] but fact_ids does not list them", "must be exactly one sentence",
                     "h2: no ruling", "h3: no ruling"):
            self.assertIn(said, retry)

    def strategy(self, plays, tested):
        answer = {"verdict": "go with a twist", "confidence": "medium", "positioning": "x",
                  "target_segment": {"segment": "students", "why": "x", "evidence": "x"},
                  "marketing_mix": {"product": "x", "price": "x", "place": "x", "promotion": "x"},
                  "recommended_price": {"item": "milk tea", "price": 6.0, "rationale": "x"},
                  "win_plays": plays, "reasons": ["a", "b", "c"], "risks": ["r"]}
        fake = FakeClaude(strategy=[answer, answer])
        sig, evaluated = self.saved["stages"]["signals"]["data"], self.saved["stages"]["plays"]["data"]
        with mock.patch.object(block_scout, "_claude", fake):
            out = block_scout.strategy("bubble tea", "Test District", {}, sig, evaluated, table=self.table, tested=tested)
        return out, fake

    def test_claudes_idea_must_cite_a_hunch_that_holds(self):
        tested = {"hunches": [{"id": "h1", "hunch": "a", "verdict": "holds", "sentence": "s", "if_fails": "f"},
                              {"id": "h2", "hunch": "b", "verdict": "mixed", "sentence": "s", "if_fails": "f"},
                              {"id": "h3", "hunch": "c", "verdict": "doesn't hold", "sentence": "s", "if_fails": "f"}]}
        idea = {"play_id": None, "play": "A new idea", "lane": "Product", "why_now": "x", "what_to_do": "x", "kpi": "x", "wildcard": False}
        out, fake = self.strategy([{**idea, "hunch_id": "h1"}], tested)
        self.assertEqual([(p["label"], p["hunch_id"]) for p in out["win_plays"]], [("Claude's idea", "h1")])
        self.assertEqual(len(fake.prompts["strategy"]), 1)
        shown = json.loads(fake.prompts["strategy"][0].split("DATA:\n", 1)[1])
        self.assertEqual([h["id"] for h in shown["hunches"]], ["h1", "h2"])                   # the hunch that failed is not passed on
        self.assertEqual(len(shown["facts"]), len(self.table))
        for leaning_on in ("h2", "h3", None, "h9"):                                           # mixed, failed, none, made up
            out, fake = self.strategy([{**idea, "hunch_id": leaning_on}], tested)
            self.assertEqual(out["win_plays"], [], leaning_on)
            self.assertEqual(out["notes"], ["No original play: none cited a hunch that holds"])
            self.assertIn("must cite a hunch that holds", fake.prompts["strategy"][1])


if __name__ == "__main__":
    unittest.main()
