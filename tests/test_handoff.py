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
        self.assertEqual(r["label"], "estimated at API prices, before thinking tokens")       # thinking bills as output: not counted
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

    def test_the_receipt_covers_one_clean_run(self):
        call = lambda stage, tokens, subject=None, model="claude-sonnet-5-5": {  # noqa: E731
            "stage": stage, "model": model, "effort": "low", "input_tokens": tokens, "output_tokens": 0, "estimated": True,
            "cached": False, "subject": subject}
        log = [call("tagging", 100, "Shop A"), call("tagging", 200, "Shop B"), call("tagging", 400, "Shop Gone"),
               call("menu", 10, "Shop A"), call("menu", 20, "Shop Gone"),
               call("tagging", 150, "Shop A"),                               # asked again at higher effort: the last ask counts
               call("judge", 1000, model="claude-opus-5-5"), call("judge", 1100, model="claude-opus-5-5"),      # a ruling sent back once
               call("write_plain", 5000, model="claude-opus-5-5"), call("write_plain", 5200, model="claude-opus-5-5"),
               call("write_plain", 5300, model="claude-opus-5-5")]
        clean = llm.clean_run(log, {"Shop A", "Shop B"})
        self.assertEqual(sorted((e["stage"], e["subject"], e["input_tokens"]) for e in clean),
                         [("judge", None, 1100), ("menu", "Shop A", 10), ("tagging", "Shop A", 150), ("tagging", "Shop B", 200),
                          ("write_plain", None, 5300)])
        r = llm.receipt(log, {"Shop A", "Shop B"})
        self.assertEqual({x["stage"]: x["calls"] for x in r["stages"]}, {"tagging": 2, "menu": 1, "judge": 1, "write_plain": 1})
        self.assertEqual((r["calls"], r["calls_left_out"], r["input_tokens"]), (5, 6, 6760))
        self.assertIn("one clean run", r["covers"])
        self.assertEqual(len(llm.clean_run(log)), 7)                         # with no read set given, every shop's last ask stays
        old = [{k: v for k, v in e.items() if k != "subject"} for e in log[:3]]            # a log from before shops were named
        self.assertEqual(len(llm.clean_run(old, {"Shop A"})), 3)             # an unnamed per-shop call is kept, never guessed away

    def test_an_older_logs_per_shop_calls_are_named_from_their_requests(self):
        system, schema = "Tag these reviews.", {"type": "object"}
        prompts = {"Shop A": "Business: Shop A\nReviews: one", "Shop Gone": "Business: Shop Gone\nReviews: one two three four five"}
        for shop, prompt in prompts.items():
            with self.assertRaises(llm.HandoffPending) as waiting:
                llm.json_call(system, prompt, schema, model="claude-sonnet-5-5", effort="low", stage="tagging")
            with open(waiting.exception.request_path.replace(".request.json", ".answer.json"), "w", encoding="utf-8") as f:
                json.dump({"shop": shop}, f)
        mark = len(llm.usage_log)
        for prompt in prompts.values():
            llm.json_call(system, prompt, schema, model="claude-sonnet-5-5", effort="low", stage="tagging")
        log = [{k: v for k, v in e.items() if k != "subject"} for e in llm.usage_log[mark:]]
        log.append({"stage": "tagging", "model": "claude-sonnet-5-5", "effort": "low", "input_tokens": 7, "output_tokens": 7,
                    "estimated": True, "cached": False})                    # no request of that size: stays unnamed
        saved = {"usage_log": log, "stages": {"profiles": {"data": [{"place": {"name": "Shop A"}}]}}}
        self.assertEqual(block_scout.name_shop_calls(saved), 2)
        self.assertEqual([e.get("subject") for e in log], ["Shop A", "Shop Gone", None])
        r = block_scout._receipt(saved)
        self.assertEqual((r["calls"], r["calls_left_out"]), (2, 1))          # Shop Gone is not read any more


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

    def __call__(self, tag, system, prompt, schema, model, effort, max_tokens, refresh=False, subject=None):
        self.prompts.setdefault(tag, []).append(prompt)
        answer = self.answers[tag].pop(0)
        errors = llm.schema_errors(answer, schema)
        assert not errors, f"the fake's {tag} answer breaks the engine's schema: {errors}"
        return copy.deepcopy(answer)


def check(name, **args):
    base = {"check": name, "days": None, "from_hour": None, "to_hour": None, "theme": None, "terms": None,
            "sentiment": None, "price": None, "months": None, "days_ahead": None}
    return {**base, **args}


def hunch(text, checks, if_fails="If this fails, the plan changes by closing at the usual hour.", claim="other"):
    return {"hunch": text, "why_it_matters": "The plan leans on it.", "claim": claim, "checks": checks, "if_fails": if_fails}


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
        self.assertTrue(retry.startswith(fake.prompts["judge"][0]))
        self.assertIn("fix them and keep everything else exactly as it was", retry)
        previous = json.loads(retry.split("PREVIOUS ANSWER:\n", 1)[1])
        self.assertEqual(previous, invented)                                 # the answer travels with its problems, so only they change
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

    def test_a_hunch_about_an_effect_needs_a_stars_check(self):
        bad = self.good()
        bad["hunches"][1]["claim"] = "an effect"                             # tested with mentions only
        with mock.patch.object(block_scout, "_claude", FakeClaude(hunches=[bad, self.good()])) as fake:
            out = block_scout.hunches("bubble tea", "Test District", self.saved, self.table)
        self.assertIn('hunch 2: its claim is "an effect", so it needs a stars_at_stake check', fake.prompts["hunches"][1])
        self.assertEqual([h["claim"] for h in out], ["other", "other", "other"])

    def test_what_can_and_cannot_hold(self):
        fact = lambda fid, sure, role="evidence", rng=None: {"id": fid, "how_sure": sure, "role": role, "range": rng}  # noqa: E731
        by_id = {x["id"]: x for x in (
            fact("late_weeknight", "Strong"), fact("hours_shops", "Strong", "context"), fact("late_mentions", "Thin"),
            fact("thin_total", "Thin", "context"), fact("new_licenses_6m", "Thin"),
            fact("service_stars_lost", "Fair", rng={"low": 0.9, "high": 1.8}), fact("waiting_stars_lost", "Fair", rng={"low": -0.4, "high": 1.6}),
            fact("price_stars_lost", "Fair", rng={"low": -0.1, "high": 0.6}))}
        why = lambda claim, ids, text="A hunch.", verdict="holds": block_scout.hold_problems(  # noqa: E731
            {"id": "h1", "hunch": text, "claim": claim}, {"verdict": verdict, "fact_ids": ids}, by_id)
        self.assertEqual(why("other", ["late_weeknight", "hours_shops"]), [])               # strong evidence, framed by a total
        self.assertEqual(why("other", ["late_weeknight", "thin_total"]), [])                # a thin total is context: it does not count
        thin = why("other", ["late_weeknight", "late_mentions"])
        self.assertEqual(len(thin), 1)
        self.assertIn("['late_mentions'] are thin evidence", thin[0])
        self.assertIn("rule it mixed or doesn't hold", thin[0])
        self.assertTrue(why("other", ["new_licenses_6m"]))                                   # the steady-rival-field ruling of E5b
        self.assertTrue(any("thin evidence" in p for p in why("other", ["late_weeknight"], "Reviews ask for it: {late_mentions}.")))   # the hunch's own facts count too
        self.assertTrue(any("cites no evidence" in p for p in why("other", ["hours_shops"])))
        self.assertEqual(why("an effect", ["service_stars_lost"]), [])                       # the range stays clear of zero
        zero = why("an effect", ["waiting_stars_lost", "late_weeknight"])
        self.assertEqual(len(zero), 1)
        self.assertIn("the likely range of ['waiting_stars_lost'] reaches zero", zero[0])
        self.assertTrue(any("must cite it" in p for p in why("an effect", ["late_weeknight"])))   # an effect claimed, none cited
        wide = why("no effect", ["price_stars_lost"])                                        # up to 0.6 stars: an effect is not ruled out
        self.assertEqual(len(wide), 1)
        self.assertIn("reaches 0.5 stars or more, the Must match line", wide[0])
        by_id["tiny_stars_lost"] = fact("tiny_stars_lost", "Fair", rng={"low": -0.1, "high": 0.3})
        self.assertEqual(why("no effect", ["tiny_stars_lost"]), [])                          # the whole range is under half a star
        self.assertTrue(any("must cite the effect" in p for p in why("no effect", ["late_weeknight"])))
        for verdict in ("mixed", "doesn't hold"):                                            # the rule is about holding only
            self.assertEqual(why("an effect", ["waiting_stars_lost", "late_mentions"], verdict=verdict), [])

    def test_a_ruling_that_holds_on_thin_evidence_goes_back_with_the_reason(self):
        thin = next(x["id"] for x in block_scout.facts.build(self.saved) if x["how_sure"] == "Thin" and x["role"] == "evidence")
        held = {"rulings": [{"id": "h1", "verdict": "holds", "sentence": "Few shops stay open late, as {%s} shows." % thin,
                             "fact_ids": [thin]},
                            {"id": "h2", "verdict": "mixed", "sentence": "The reviews point both ways.", "fact_ids": ["shops_read"]},
                            {"id": "h3", "verdict": "doesn't hold", "sentence": "Few reviews say so.", "fact_ids": ["reviews_counted"]}]}
        fixed = copy.deepcopy(held)
        fixed["rulings"][0]["verdict"] = "mixed"
        out, fake = self.judged([held, fixed])
        retry = fake.prompts["judge"][1]
        self.assertIn(f"h1: cannot hold: ['{thin}'] are thin evidence", retry)
        self.assertEqual(out["hunches"][0]["verdict"], "mixed")
        self.assertIn('"role": "evidence"', fake.prompts["judge"][0])                        # the judge is shown each fact's role
        self.assertIn('"claim": "other"', fake.prompts["judge"][0])
        with self.assertRaises(RuntimeError):                                               # never accepted on the quiet
            self.judged([held, held])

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
        idea = {"play_id": None, "play": "A new idea", "lane": "Product", "why_now": "x", "what_to_do": "x", "kpi": "x",
                "wildcard": False, "test": None}
        out, fake = self.strategy([{**idea, "hunch_id": "h1"}], tested)
        self.assertEqual([(p["label"], p["hunch_id"], p["test"]) for p in out["win_plays"]], [("Claude's idea", "h1", None)])
        self.assertEqual(len(fake.prompts["strategy"]), 1)
        shown = json.loads(fake.prompts["strategy"][0].split("DATA:\n", 1)[1])
        self.assertEqual([h["id"] for h in shown["hunches"]], ["h1", "h2"])                   # the hunch that failed is not passed on
        self.assertEqual(len(shown["facts"]), len(self.table))
        for leaning_on in ("h2", "h3", None, "h9"):                                           # mixed, failed, none, made up
            out, fake = self.strategy([{**idea, "hunch_id": leaning_on}], tested)
            self.assertEqual(out["win_plays"], [], leaning_on)
            self.assertEqual(out["notes"], ["No original play: none rested on a hunch that holds or tested a mixed one"])
            self.assertIn("must cite a hunch that holds", fake.prompts["strategy"][1])

    def test_when_no_hunch_holds_claudes_idea_is_a_time_boxed_test_with_a_money_rule(self):
        tested = {"hunches": [{"id": "h1", "hunch": "a", "verdict": "mixed", "sentence": "s", "if_fails": "f"},
                              {"id": "h2", "hunch": "b", "verdict": "doesn't hold", "sentence": "s", "if_fails": "f"}]}
        money = {"id": "late_hour_drinks", "value": 11, "unit": "drinks", "n": None, "how_sure": "Fair", "source": "money check",
                 "as_of": TODAY.isoformat(), "text": "11", "label": "drinks that pay the staff for one more late hour", "about": "money"}
        table, self.table = self.table, self.table + [money]
        self.addCleanup(setattr, self, "table", table)
        trial = {"weeks": 6, "keep_if": "each late hour sells at least the break-even", "stop_if": "it does not", "fact_ids": ["late_hour_drinks"]}
        idea = {"play_id": None, "play": "Try late hours for six weeks", "lane": "Place", "why_now": "x", "what_to_do": "x", "kpi": "x",
                "wildcard": False, "hunch_id": "h1", "test": trial}
        out, fake = self.strategy([idea], tested)
        self.assertEqual(len(fake.prompts["strategy"]), 1)
        kept = out["win_plays"][0]
        self.assertEqual((kept["label"], kept["play_id"], kept["hunch_id"], kept["test"]), ("Claude's idea: a test", None, "h1", trial))
        for why, bad in (("must test a mixed hunch", {**idea, "hunch_id": "h2"}),                         # the failed hunch is not worth a trial
                         ("must be a time-boxed test", {**idea, "test": None}),
                         ("must run 1 to 13 weeks", {**idea, "test": {**trial, "weeks": 40}}),
                         ("must be measured against the money check", {**idea, "test": {**trial, "fact_ids": ["late_weeknight"]}}),
                         ("cites facts that do not exist", {**idea, "test": {**trial, "fact_ids": ["late_hour_drinks", "made_up"]}}),
                         ("needs both keep_if and stop_if", {**idea, "test": {**trial, "stop_if": " "}})):
            out, fake = self.strategy([bad], tested)
            self.assertEqual(out["win_plays"], [], why)
            self.assertIn(why, fake.prompts["strategy"][1])
        catalog = {**idea, "play_id": 1, "hunch_id": None}                                                # a catalog play is never the trial
        out, fake = self.strategy([catalog], tested)
        self.assertIn("add exactly one original play", fake.prompts["strategy"][1])
        self.assertTrue(all(p["test"] is None for p in out["win_plays"]))

    def test_the_price_follows_the_price_hunch(self):
        sig = copy.deepcopy(self.saved["stages"]["signals"]["data"])
        sig["price_ladder"] = {**sig["price_ladder"], "median": 6.56}
        priced = {"id": "h1", "hunch": "a", "sentence": "s", "if_fails": "f", "checks": [{"check": "price_position", "args": {"price": 5.5}}]}
        other = {"id": "h2", "hunch": "b", "sentence": "s", "if_fails": "f", "verdict": "holds", "checks": [{"check": "late_check", "args": {}}]}
        for verdict, planned in (("mixed", 6.5), ("doesn't hold", 6.5), ("holds", None)):       # the typical 6.56, to the nearest 25 cents
            rule = block_scout.price_rule(sig, {"hunches": [{**priced, "verdict": verdict}, other]})
            self.assertEqual(rule["planned_price"], planned, verdict)
            self.assertEqual(rule["price_hunches"], [{"id": "h1", "verdict": verdict}])
        self.assertEqual(block_scout.price_rule(sig, {"hunches": [other]})["planned_price"], 6.5)         # no price hunch at all: typical
        self.assertEqual(block_scout.price_rule(sig, None)["typical_price"], 6.56)                        # the typical price stays exact
        self.assertEqual(block_scout.price_rule(sig, None)["price_is"],
                         "the typical price, rounded to the nearest 25 cents: no hunch about price holds")
        # the strategy may suggest a lower price; Python sets the typical one and keeps the suggestion on record
        with mock.patch.dict(self.saved["stages"]["signals"]["data"], {"price_ladder": sig["price_ladder"]}):
            out, _ = self.strategy([], {"hunches": [{**priced, "verdict": "mixed"}]})
            self.assertEqual({k: out["recommended_price"][k] for k in ("price", "suggested_price")}, {"price": 6.5, "suggested_price": 6.0})
            held, _ = self.strategy([], {"hunches": [{**priced, "verdict": "holds"}]})
            self.assertEqual(held["recommended_price"]["price"], 6.0)                                     # the hunch holds: Claude's price stands
            self.assertNotIn("suggested_price", held["recommended_price"])
        # a saved plan follows the current rule on a re-score: the price is set again, Claude's suggestion stays on record
        old = {"recommended_price": {"item": "milk tea", "price": 6.56, "suggested_price": 6.0, "rule": "the typical price: no hunch about price holds"}}
        block_scout.settle_price(old, block_scout.price_rule(sig, None))
        self.assertEqual({k: old["recommended_price"][k] for k in ("price", "suggested_price")}, {"price": 6.5, "suggested_price": 6.0})
        own = {"recommended_price": {"item": "milk tea", "price": 5.9}}                                   # the strategist's own price is rounded too
        block_scout.settle_price(own, block_scout.price_rule(sig, {"hunches": [{**priced, "verdict": "holds"}]}))
        self.assertEqual({k: own["recommended_price"][k] for k in ("price", "suggested_price")}, {"price": 6.0, "suggested_price": 5.9})


@unittest.skipUnless(ENGINE, "engine dependencies not installed")
class SavedRunTest(unittest.TestCase):
    """Re-reading and re-planning a saved run: only what should change changes, and nothing stale leaks forward."""

    def saved(self, tmp: str) -> str:
        run = fixture()
        sig = block_scout.analyze.analyze(run, TODAY)
        block_scout.analyze.annotate(run, sig)
        st = run["stages"]
        for p in st["profiles"]["data"]:
            p["menu"]["benchmark_url"] = "https://a.example/menu"            # so the price ladder has posted prices to compare
        sig = block_scout.analyze.analyze(run, TODAY)
        st["signals"] = {"source": "Python", "data": sig}
        st["analysis"] = {"source": "Claude", "data": {"gaps": [], "menu_gaps": []}}
        st["plays"] = {"source": "Python", "data": block_scout.plays.evaluate(sig, [])}
        st["moves"] = {"source": "Claude", "data": {"moves": [{"play_id": 4, "promo_copy": "kept word for word"}]}}
        st["strategy"] = {"source": "Claude", "stale": True,
                          "data": {"verdict": "go", "win_plays": [], "recommended_price": {"item": "milk tea", "price": 5.95}}}
        st["plain"] = {"source": "Claude", "data": {"block": {"verdict_sentence": "old words"}}}
        for p in st["competitors"]["data"]["universe"]:
            p["deep"] = p["name"] in ("Big", "Small")
        path = os.path.join(tmp, "bubble-tea-testville-20261212-000000.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(run, f)
        return path

    def test_use_scan_makes_the_scans_list_the_runs_area_list(self):
        read = mock.patch.object(block_scout.reviews, "DEEP_SET_SIZE", 2)     # the fixture reads its two most-reviewed shops
        read.start()
        self.addCleanup(read.stop)
        with tempfile.TemporaryDirectory() as tmp:
            path = self.saved(tmp)
            run = block_scout.load_run(path)
            universe = run["stages"]["competitors"]["data"]["universe"]
            for i, p in enumerate(universe):                                  # the fixture's shops, with the ids a map search gives
                p.update(place_id=f"place-{i}", data_id=f"data-{i}")
                if not p.get("deep") and p.get("review_count"):               # the two shops it reads are its two most-reviewed
                    p["review_count"] = min(p["review_count"], 5)
            inside = [p for p in universe if p.get("in_area", True)]
            unrated = next(p for p in reversed(inside) if not p.get("deep"))
            unrated.update(rating=None, review_count=None)                    # one the report could not rate
            with open(path, "w", encoding="utf-8") as f:
                json.dump(run, f)
            as_scan = lambda p: {"name": p["name"], "place_id": p["place_id"], "data_id": p["data_id"], "rating": p.get("rating"),  # noqa: E731
                                 "review_count": p.get("review_count"), "lat": p.get("lat"), "lng": p.get("lng"),
                                 "address": p.get("address"), "type": "Bubble tea store", "hours": p.get("hours_week")}
            shops = [as_scan(p) for p in inside]
            next(s for s in shops if s["place_id"] == unrated["place_id"]).update(
                rating=4.3, review_count=4, rating_source="Google Maps place details (SerpApi)")                   # the scan looked it up
            new = {**as_scan(inside[0]), "name": "Scan Tea", "place_id": "place-new", "data_id": "data-new", "rating": 4.0, "review_count": 1}
            scan_path = os.path.join(tmp, "scan.json")
            doc = {"as_of": "2026-12-12", "source": "the scan", "neighborhoods": [
                {"name": "Somewhere Else", "layer": {"asked": "Elsewhere"}, "shops": []},
                {"name": run["area"], "layer": {"asked": run["area"]}, "shops": shops + [new]}]}
            with open(scan_path, "w", encoding="utf-8") as f:
                json.dump(doc, f)
            with mock.patch("requests.get", side_effect=AssertionError("no calls")):
                out = block_scout.load_run(block_scout.use_scan(path, scan_path))
            self.assertEqual(out["area_list"]["added"], ["Scan Tea"])
            self.assertEqual(out["area_list"]["rated_by_scan"], [unrated["name"]])
            self.assertEqual(out["area_list"]["shops_in_area"], out["area_list"]["scan_shops"])                    # both pages count the same shops
            self.assertEqual(out["area_list"]["in_area_not_on_scan"], [])
            after = out["stages"]["competitors"]["data"]["universe"]
            self.assertEqual(len(after), len(universe) + 1)
            added = next(p for p in after if p["name"] == "Scan Tea")
            self.assertEqual((added["deep"], added["presence"], added["listed_by"], added["yelp_place_id"]),
                             (False, "Google only", "the neighborhood scan", None))
            self.assertEqual(next(p for p in after if p["place_id"] == unrated["place_id"])["rating"], 4.3)
            self.assertEqual([p["place"]["name"] for p in out["stages"]["profiles"]["data"]],
                             [p["place"]["name"] for p in run["stages"]["profiles"]["data"]])                       # the read set stays
            self.assertEqual(out["stages"]["signals"]["data"]["universe_size"], len(inside) + 1)                    # re-scored on the new list
            self.assertTrue(out["rescored"])
            # a shop the scan ruled out as another kind of place (a restaurant, by its main type) leaves the report's list
            ruled_out = next(p for p in reversed(inside) if not p.get("deep") and p is not unrated)
            doc["neighborhoods"][1]["shops"] = [s for s in doc["neighborhoods"][1]["shops"] if s["place_id"] != ruled_out["place_id"]]
            doc["neighborhoods"][1]["other_kinds"] = [{"name": ruled_out["name"], "type": "Hot pot restaurant", "listed_as": "Bubble tea store",
                                                       "place_id": ruled_out["place_id"]},
                                                      {"name": "Never Listed Noodles", "type": "Restaurant", "place_id": "place-none"}]
            with open(scan_path, "w", encoding="utf-8") as f:
                json.dump(doc, f)
            out = block_scout.load_run(block_scout.use_scan(path, scan_path))
            self.assertEqual(out["area_list"]["removed_other_kind"], [{"name": ruled_out["name"], "main_type": "Hot pot restaurant"}])
            self.assertNotIn(ruled_out["name"], [p["name"] for p in out["stages"]["competitors"]["data"]["universe"]])
            self.assertEqual(out["area_list"]["shops_in_area"], out["area_list"]["scan_shops"])
            self.assertEqual(out["stages"]["signals"]["data"]["universe_size"], len(inside))                        # one added, one removed
            # a shop whose reviews were read cannot be dropped quietly: nothing is written
            deep = next(p for p in inside if p.get("deep"))
            doc["neighborhoods"][1]["other_kinds"].append({"name": deep["name"], "type": "Restaurant", "place_id": deep["place_id"]})
            with open(scan_path, "w", encoding="utf-8") as f:
                json.dump(doc, f)
            before = sorted(os.listdir(tmp))
            with self.assertRaises(RuntimeError) as stop:
                block_scout.use_scan(path, scan_path)
            self.assertIn("their reviews were read", str(stop.exception))
            self.assertEqual(sorted(os.listdir(tmp)), before)
            doc["neighborhoods"][1]["other_kinds"].pop()
            # a new shop that would enter the read set: nothing is written, and the message says what to do
            doc["neighborhoods"][1]["shops"][-1].update(review_count=999_999)
            with open(scan_path, "w", encoding="utf-8") as f:
                json.dump(doc, f)
            before = sorted(os.listdir(tmp))
            with self.assertRaises(RuntimeError) as stop:
                block_scout.use_scan(path, scan_path)
            self.assertIn("the read set would change", str(stop.exception))
            self.assertIn("--reread", str(stop.exception))
            self.assertEqual(sorted(os.listdir(tmp)), before)
            doc["neighborhoods"].pop()
            with open(scan_path, "w", encoding="utf-8") as f:
                json.dump(doc, f)
            with self.assertRaises(RuntimeError):                             # the scan does not cover this run's area
                block_scout.use_scan(path, scan_path)

    def test_replan_redoes_hunches_and_strategy_and_the_old_price_does_not_leak(self):
        theme = "taste"
        proposed = {"hunches": [hunch("Few shops stay open past {late_hour}.", [check("late_check")]),
                                hunch("Taste comes up often.", [check("mentions", theme=theme, sentiment="any")]),
                                hunch("A price near {typical_price} is fine.", [check("price_position", price=6.0)])]}
        rulings = {"rulings": [{"id": "h1", "verdict": "mixed", "sentence": "Only {late_weeknight} of {hours_shops} shops stay open late.",
                                "fact_ids": ["late_weeknight", "hours_shops"]},
                               {"id": "h2", "verdict": "holds", "sentence": "Reviews raise it often.", "fact_ids": ["typical_stars", "shops_read"]},
                               {"id": "h3", "verdict": "mixed", "sentence": "The typical price is {typical_price}.", "fact_ids": ["typical_price"]}]}
        plan = {"verdict": "go with a twist", "confidence": "medium", "positioning": "x",
                "target_segment": {"segment": "s", "why": "w", "evidence": "e"},
                "marketing_mix": {"product": "x", "price": "x", "place": "x", "promotion": "x"},
                "recommended_price": {"item": "milk tea", "price": 5.5, "rationale": "x"},
                "win_plays": [{"play_id": None, "play": "An idea", "lane": "Product", "why_now": "x", "what_to_do": "x", "kpi": "x",
                               "wildcard": False, "hunch_id": "h2", "test": None}], "reasons": ["a", "b", "c"], "risks": []}
        fake = FakeClaude(hunches=[proposed], judge=[rulings], strategy=[plan])
        with tempfile.TemporaryDirectory() as tmp:
            path = self.saved(tmp)
            with mock.patch.object(block_scout, "_claude", fake):
                new = block_scout.load_run(block_scout.replan(path))
            old = block_scout.load_run(path)
        self.assertEqual(new["replanned"]["stages"], ["hunches", "strategy"])                 # analysis and moves were not stale: kept
        self.assertEqual(new["stages"]["analysis"], old["stages"]["analysis"])
        self.assertEqual(new["stages"]["moves"], old["stages"]["moves"])
        self.assertNotIn("plain", new["stages"])                                              # the old words are gone: rewrite-plain is next
        shown = json.loads(fake.prompts["hunches"][0].split("DATA:\n", 1)[1])
        ids = {x["id"] for x in shown["facts"]}
        self.assertIn("typical_price", ids)
        self.assertFalse(ids & {"our_price", "drink_margin", "late_hour_drinks"})             # nothing from the stale strategy
        self.assertNotIn("5.95", fake.prompts["hunches"][0])
        seen = {x["id"]: x["reads"] for x in json.loads(fake.prompts["strategy"][0].split("DATA:\n", 1)[1])["facts"]}
        self.assertEqual((seen["our_price"], seen["typical_price"]), ("$6.00", "$6.00"))      # the price rule's price, so the money check is known
        self.assertIn("late_hour_drinks", seen)
        price = new["stages"]["strategy"]["data"]["recommended_price"]
        self.assertEqual((price["price"], price["suggested_price"]), (6.0, 5.5))              # no price hunch holds: typical, not Claude's 5.50
        facts_now = {x["id"]: x["text"] for x in new["stages"]["facts"]["data"]}
        self.assertEqual(facts_now["our_price"], "$6.00")
        self.assertEqual(new["stages"]["strategy"]["data"]["win_plays"][0]["label"], "Claude's idea")   # it rests on h2, which holds

    def test_reread_swaps_the_read_set_and_rescores(self):
        third = {"place": {"name": "Third"}, "reviews": [], "analysis": {"review_tags": [], "reviews_analyzed": 0, "segments": []},
                 "stats": {}, "menu": {}}

        def repick(universe, area=None):
            block_scout.analyze.mark_area(universe, area_name=area)
            for p in universe:
                p["deep"] = p["name"] in ("Big", "Third")

        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"BLOCKSCOUT_OFFLINE": "1"}), \
                mock.patch.object(block_scout, "keep_deep_set_in_area", repick), \
                mock.patch.object(block_scout, "_profile", lambda p, concept, themes, refresh: {**third, "place": p}), \
                mock.patch.object(block_scout, "collect_extras", lambda *a, **k: iter(())):
            path = self.saved(tmp)
            new = block_scout.load_run(block_scout.reread(path))
            self.assertEqual(len(os.listdir(tmp)), 2)                                         # the old run and the re-scored one: no leftovers
        self.assertEqual([p["place"]["name"] for p in new["stages"]["profiles"]["data"]], ["Big", "Third"])
        self.assertEqual((new["reread"]["read_set_added"], new["reread"]["read_set_dropped"]), (["Third"], ["Small"]))
        self.assertEqual(new["stages"]["competitors"]["data"]["deep_set"], ["Big", "Third"])
        self.assertIn("rescored", new)                                                        # signals recomputed, Claude's stages flagged
        self.assertEqual(new["stages"]["signals"]["data"]["review_basis"]["shops_read"], 2)


if __name__ == "__main__":
    unittest.main()
