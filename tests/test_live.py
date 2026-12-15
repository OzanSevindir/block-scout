"""Live runs with the visitor's own keys (R6): keys, the search plan, the account check, and the API.

No network: every service is a fake (api/fakes.py) at the engine's seams, or the worker is a stub
(tests/fixtures/stub_worker.py). The API tests start real worker processes, so they take a few seconds.
"""
from __future__ import annotations

import asyncio
import io
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]

import budget  # noqa: E402
import keys  # noqa: E402
import offline  # noqa: E402

try:
    from fastapi.testclient import TestClient  # noqa: E402

    import block_scout  # noqa: E402
    import cache  # noqa: E402
    import enrich  # noqa: E402
    import llm  # noqa: E402
    import reviews  # noqa: E402
    import scan  # noqa: E402
    import serp  # noqa: E402
    import settings  # noqa: E402
    import viewmodel  # noqa: E402
    import whereview  # noqa: E402
    from api import app as api_app  # noqa: E402
    from api import fakes, keycheck  # noqa: E402
    ENGINE = True
except ImportError:  # fastapi or an engine dependency is not installed: the pure tests still run
    ENGINE = False

# distinctive values, long enough to be scrubbed, and never real keys
KEYS = keys.Keys(anthropic="sk-ant-test-0f9e8d7c6b5a", tavily="tvly-test-1a2b3c4d5e6f", serpapi="serp-test-9z8y7x6w5v4u")
HEADERS = {"X-Anthropic-Key": KEYS.anthropic, "X-Tavily-Key": KEYS.tavily, "X-SerpApi-Key": KEYS.serpapi}
STUB = [sys.executable, os.path.join(HERE, "fixtures", "stub_worker.py")]
SITE = "https://blockscout.example"


def resolved(schema: dict, root: dict | None = None):
    """A JSON schema with every $ref to #/$defs/... written out, so llm.schema_errors can read it."""
    root = root or schema
    if isinstance(schema, dict):
        if "$ref" in schema:
            name = schema["$ref"].split("/")[-1]
            return resolved(root["$defs"][name], root)
        return {k: resolved(v, root) for k, v in schema.items() if k != "$defs"}
    if isinstance(schema, list):
        return [resolved(x, root) for x in schema]
    return schema


def schema_of(name: str) -> dict:
    with open(os.path.join(ROOT, "schema", name), encoding="utf-8") as f:
        return resolved(json.load(f))


def events(body: str) -> list[tuple[str, dict]]:
    """The (event, data) pairs of a Server-Sent Events body; comment lines are skipped."""
    out = []
    for block in body.split("\n\n"):
        lines = [x for x in block.split("\n") if x and not x.startswith(":")]
        name = next((x[7:] for x in lines if x.startswith("event: ")), None)
        data = "\n".join(x[6:] for x in lines if x.startswith("data: "))
        if name:
            out.append((name, json.loads(data)))
    return out


# ---------- the search plan (pure) ----------

class PlanTest(unittest.TestCase):
    def test_a_report_fits_in_45_searches(self):
        plan = budget.report_plan()
        self.assertEqual(plan["budget"], 45)
        self.assertLessEqual(plan["total"], 45)
        self.assertEqual(plan["total"], sum(r["searches"] for r in plan["rows"]))

    def test_the_drops_come_in_the_order_asked(self):
        plan = budget.report_plan()
        self.assertEqual([d["step"] for d in plan["dropped"]], ["busy_hours", "third_page"])
        self.assertEqual(plan["full_total"], 65)                       # every map shop's busy hours, three review pages
        self.assertEqual(plan["settings"], {"busy_hours_read_only": True, "google_review_pages": 2, "rating_lookups": 12})
        roomy = budget.report_plan(budget=60)                          # with room for it, only busy hours go
        self.assertEqual([d["step"] for d in roomy["dropped"]], ["busy_hours"])
        self.assertEqual(roomy["settings"]["google_review_pages"], 3)
        self.assertEqual(budget.report_plan(budget=100)["dropped"], [])

    def test_the_plan_stays_under_its_budget_whatever_the_counts(self):
        for read in (1, 6, 10):
            for area in (6, 20, 40):
                for pages in (1, 3, 5):
                    for ratings in (0, 12, 30):
                        p = budget.report_plan(read=read, area_shops=area, pages=pages, ratings=ratings)
                        if p["fits"]:
                            self.assertLessEqual(p["total"], 45, (read, area, pages, ratings))
                        else:   # only when the searches nothing may drop are over the budget on their own
                            floor = 3 + read * (min(pages, 2) + 1) + read + read
                            self.assertGreater(floor, 45, (read, area, pages, ratings))

    def test_a_scan_plan(self):
        plan = budget.where_plan(8)
        self.assertEqual((plan["least"], plan["total"]), (8, 16))      # the cost note: 8 to 16 searches
        self.assertFalse(plan["settings"]["verify_types"])
        self.assertFalse(budget.where_plan(30)["fits"])

    def test_the_plans_numbers_are_the_engines(self):
        if not ENGINE:
            self.skipTest("engine not installed")
        self.assertEqual(budget.READ_SHOPS, reviews.DEEP_SET_SIZE)
        self.assertEqual(budget.GOOGLE_REVIEW_PAGES, settings.GOOGLE_REVIEW_PAGES)
        self.assertEqual(budget.RATING_LOOKUPS, enrich.MAX_RATING_LOOKUPS)
        self.assertEqual(budget.MAP_PAGE, settings.SCAN_PAGE_SIZE)
        self.assertLessEqual(budget.MAP_PAGE, enrich.MAX_PLACE_LOOKUPS)


class AccountPlanTest(unittest.TestCase):
    """The plan a live report runs follows the account: the full plan when the month and the hour both have room
    for all of it, the 45 cap otherwise, and the run's notes say which."""

    def test_room_for_everything_gets_the_full_plan(self):
        plan = budget.plan_for_account({"total_searches_left": 5000, "this_hour_searches": 100, "account_rate_limit_per_hour": 1000})
        self.assertEqual((plan["chosen"], plan["total"], plan["dropped"]), ("full", 65, []))
        self.assertEqual(plan["settings"], {"busy_hours_read_only": False, "google_review_pages": 3, "rating_lookups": 12})
        self.assertEqual(plan["note"], "This report used the full search plan, up to 65 SerpApi searches. "
                                       "Your account had room for all of them.")

    def test_a_free_plan_hour_gets_the_cap(self):
        plan = budget.plan_for_account({"total_searches_left": 250, "this_hour_searches": 0, "account_rate_limit_per_hour": 50})
        self.assertEqual((plan["chosen"], plan["total"]), ("capped", 45))
        self.assertEqual(plan["note"], "This report used the smaller search plan, up to 45 of 65 SerpApi searches, to fit your "
                                       "account. To fit, it skipped busy hours for shops we did not read and a third page of reviews.")

    def test_a_short_month_or_hour_or_a_silent_account_gets_the_cap(self):
        for account in ({"total_searches_left": 60, "this_hour_searches": 0, "account_rate_limit_per_hour": 1000},
                        {"total_searches_left": 5000, "this_hour_searches": 950, "account_rate_limit_per_hour": 1000},
                        {"total_searches_left": 5000}, {}, None):
            self.assertEqual(budget.plan_for_account(account)["chosen"], "capped", account)

    def test_the_notes_sentences_are_short(self):
        for account in ({"total_searches_left": 5000, "this_hour_searches": 0, "account_rate_limit_per_hour": 1000}, {}):
            for sentence in re.split(r"(?<=\.) ", budget.plan_for_account(account)["note"]):
                self.assertLess(len(sentence.split()), 20, sentence)

    def test_the_report_says_which_plan_it_used(self):
        if not ENGINE:
            self.skipTest("engine not installed")
        import viewmodel
        with open(os.path.join(ROOT, "samples", "bubble-tea-university-district.json"), encoding="utf-8") as f:
            run = json.load(f)
        plan = budget.plan_for_account({"total_searches_left": 250, "this_hour_searches": 0, "account_rate_limit_per_hour": 50})
        run["meta"] = {**(run.get("meta") or {}), "search_plan": plan}
        view = viewmodel.build_report_view(run)
        area = next(s for s in view.proof.method_sections if s.id == "area")
        self.assertIn("This report used the smaller search plan, up to 45 of 65 SerpApi searches, to fit your account.", area.notes)
        self.assertIn("To fit, it skipped busy hours for shops we did not read and a third page of reviews.", area.notes)
        self.assertNotIn("other", [s.id for s in view.proof.method_sections])


class ReceiptTest(unittest.TestCase):
    """A live run's How it works shows its own receipt: every call it made, from the API's own token counts
    (thinking included); a handed-off or estimated run keeps the estimate of one clean run."""

    def log(self, **kw):
        base = {"stage": "plain", "model": "claude-opus-5-5", "effort": "high", "input_tokens": 1000, "output_tokens": 500,
                "estimated": False, "cached": False, "subject": None}
        return {**base, **kw}

    def test_an_api_run_gets_its_own_receipt_with_retries(self):
        import llm
        log = [self.log(), self.log(output_tokens=700), self.log(stage="tagging", model="claude-sonnet-5-5", subject="Left the read set")]
        r = llm.receipt(log, {"Another shop"})
        self.assertTrue(r["measured"])
        self.assertEqual((r["label"], r["calls"], r["calls_left_out"]), (llm.MEASURED_LABEL, 3, 0))
        self.assertEqual(r["output_tokens"], 1700)
        self.assertEqual(r["total_usd"], round((2000 * 4 + 1200 * 20) / 1e6 + (1000 * 2 + 500 * 10) / 1e6, 4))

    def test_a_cached_answer_cost_nothing_and_is_left_out(self):
        import llm
        r = llm.receipt([self.log(), self.log(stage="hunches", estimated=True, cached=True)])
        self.assertTrue(r["measured"])
        self.assertEqual([s["stage"] for s in r["stages"]], ["plain"])

    def test_a_handed_off_run_keeps_the_estimate_of_one_clean_run(self):
        import llm
        r = llm.receipt([self.log(estimated=True), self.log(estimated=True, output_tokens=900)])
        self.assertFalse(r["measured"])
        self.assertEqual((r["label"], r["calls"], r["calls_left_out"]), (llm.RECEIPT_LABEL, 1, 1))

    def test_the_view_says_which_receipt_it_is(self):
        if not ENGINE:
            self.skipTest("engine not installed")
        import llm
        import viewmodel
        with open(os.path.join(ROOT, "samples", "bubble-tea-university-district.json"), encoding="utf-8") as f:
            run = json.load(f)
        sample = viewmodel.build_report_view(run).how_it_works.cost
        self.assertEqual((sample.label, sample.measured), ("Estimated cost per run at API prices, not counting thinking", False))
        run["cost_receipt"] = llm.receipt([self.log()])
        live = viewmodel.build_report_view(run).how_it_works.cost
        self.assertEqual((live.label, live.measured), ("Cost of this run at API prices, thinking included", True))
        self.assertIn("Thinking is billed as output and is included.", live.note)


class ImageTest(unittest.TestCase):
    """The API image (api/Dockerfile, .dockerignore) holds every local module a live run imports, the ones it
    reaches through tools/ included, and nothing it does not need: never .env, runs/ or cache/."""

    def in_image(self, rel: str) -> bool:
        import fnmatch
        with open(os.path.join(ROOT, ".dockerignore"), encoding="utf-8") as f:
            rules = [line.strip() for line in f if line.strip() and not line.startswith("#")]
        kept = True
        for rule in rules:                                  # Docker: the last rule that matches wins
            neg, pat = rule.startswith("!"), rule.lstrip("!")
            hit = fnmatch.fnmatch(rel, pat) and ("/" in pat or "/" not in rel or pat == "**")
            if pat.endswith("/**"):
                hit = rel.startswith(pat[:-2])
            if pat.startswith("**/"):
                hit = fnmatch.fnmatch(rel.split("/")[-1], pat[3:]) or fnmatch.fnmatch(rel, pat[3:])
            if hit:
                kept = neg
        with open(os.path.join(ROOT, "api", "Dockerfile"), encoding="utf-8") as f:
            copies = [line.split()[1:-1] for line in f if line.startswith("COPY ")]
        copied = any(fnmatch.fnmatch(rel, src) if "/" not in rel else rel.startswith(src.rstrip("/") + "/") or rel == src
                     for srcs in copies for src in srcs)
        return kept and copied

    def local_imports(self, path: str) -> set[str]:
        import ast
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names.add(node.module.split(".")[0])
        return names

    def test_every_module_a_live_run_imports_is_in_the_image(self):
        todo, seen, missing = ["api/worker.py", "api/app.py", "api/keycheck.py"], set(), []
        while todo:
            rel = todo.pop()
            if rel in seen:
                continue
            seen.add(rel)
            if not self.in_image(rel):
                missing.append(rel)
            for name in self.local_imports(os.path.join(ROOT, rel)):
                # the repo root first, then api/, then tools/ (viewmodel puts tools/ on the path for make_sample)
                where = next((w for w in (f"{name}.py", f"api/{name}.py", f"tools/{name}.py") if os.path.exists(os.path.join(ROOT, w))), None)
                if where:
                    todo.append(where)
        self.assertIn("tools/make_sample.py", seen)            # viewmodel.as_sample builds the view from it
        self.assertEqual(missing, [], "add them to .dockerignore's allowlist and to a COPY line in api/Dockerfile")

    def render_filter(self) -> tuple[list[str], list[str]]:
        with open(os.path.join(ROOT, "render.yaml"), encoding="utf-8") as f:
            text = f.read()
        block = text[text.index("buildFilter:"):]
        def items(key):
            part = block[block.index(key + ":") + len(key) + 1:]
            out = []
            for line in part.splitlines()[1:]:
                s = line.strip()
                if not s.startswith("- "):
                    break
                out.append(s[2:].strip().strip('"'))
            return out
        return items("paths"), items("ignoredPaths")

    @staticmethod
    def glob_match(rel: str, pattern: str) -> bool:
        """Render's build filter globs: * and ? stop at a slash, ** crosses folders."""
        rx = re.escape(pattern).replace(r"\*\*", "\0").replace(r"\*", "[^/]*").replace(r"\?", "[^/]").replace("\0", ".*")
        return re.fullmatch(rx, rel) is not None

    def test_the_api_rebuilds_only_for_files_in_its_image(self):
        import subprocess
        paths, ignored = self.render_filter()
        files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
        rebuilds = lambda rel: any(self.glob_match(rel, p) for p in paths) and not any(self.glob_match(rel, p) for p in ignored)  # noqa: E731
        for rel in files:
            if self.in_image(rel):
                self.assertTrue(rebuilds(rel), f"{rel} is in the image but its change would not rebuild the API")
        for rel in ("web/app/page.tsx", "docs/engine.md", "README.md", "tests/test_live.py", "legacy/app.py"):
            self.assertFalse(rebuilds(rel), rel)
        self.assertTrue(rebuilds("api/Dockerfile") and rebuilds("viewmodel.py"))

    def test_nothing_private_gets_in(self):
        for rel in (".env", "runs/block_scout/x.json", "cache/serpapi/x.json", "legacy/app.py", "samples/x.json",
                    "web/package.json", "tools/export_report.py", "smoke.py"):
            self.assertFalse(self.in_image(rel), rel)


class AccountTest(unittest.TestCase):
    def setUp(self):
        self.plan = budget.report_plan()

    def test_a_short_month_stops_the_run_with_the_numbers(self):
        out = budget.check_account({"total_searches_left": 31, "this_hour_searches": 0, "account_rate_limit_per_hour": 50}, self.plan)
        self.assertEqual(out["code"], "out_of_credits")
        self.assertEqual(out["message"], "This report needs about 45 searches; your SerpApi account has 31 left this month.")

    def test_a_short_hour_stops_the_run_with_the_numbers(self):
        out = budget.check_account({"total_searches_left": 900, "this_hour_searches": 19, "account_rate_limit_per_hour": 50}, self.plan)
        self.assertEqual(out["code"], "rate_limited")
        self.assertEqual(out["message"], "This report needs about 45 searches; your SerpApi account has 31 left this hour.")

    def test_enough_left_passes_and_unknown_fields_are_not_held_against_it(self):
        self.assertIsNone(budget.check_account({"total_searches_left": 45, "this_hour_searches": 5, "account_rate_limit_per_hour": 50}, self.plan))
        self.assertIsNone(budget.check_account({}, self.plan))
        self.assertIsNone(budget.check_account({"plan_searches_left": 200}, self.plan))     # older accounts name it so

    def test_a_scan_says_scan(self):
        out = budget.check_account({"total_searches_left": 5}, budget.where_plan(8), "scan")
        self.assertTrue(out["message"].startswith("This scan needs about 16 searches"))


# ---------- keys ----------

class KeysTest(unittest.TestCase):
    def test_repr_says_which_keys_are_set_never_the_keys(self):
        text = repr(KEYS) + str(KEYS) + repr(keys.Keys(tavily="tvly-only-123456"))
        for v in KEYS.values():
            self.assertNotIn(v, text)
        self.assertIn("anthropic=set", text)
        self.assertIn("anthropic=missing", repr(keys.Keys(tavily="x")))

    def test_scrub_blanks_every_active_key(self):
        with keys.activate(KEYS):
            self.assertEqual(keys.scrub(f"url?api_key={KEYS.serpapi}&q=1 {KEYS.anthropic}"), "url?api_key=***&q=1 ***")
        self.assertEqual(keys.scrub(f"x {KEYS.tavily}", KEYS), "x ***")

    def test_activate_puts_back_what_was_there(self):
        self.assertFalse(keys.current().any())
        with keys.activate(KEYS):
            self.assertTrue(keys.current().has("SerpApi"))
            with keys.activate(keys.Keys(tavily="tvly-inner-123456")):
                self.assertFalse(keys.current().has("SerpApi"))
            self.assertEqual(keys.current(), KEYS)
        self.assertFalse(keys.current().any())

    def test_the_environment_is_read_only_when_asked(self):
        with mock.patch.dict(os.environ, {"SERPAPI_API_KEY": "serp-env-123456789"}):
            self.assertFalse(keys.current().has("SerpApi"))
            self.assertEqual(keys.Keys.from_env().serpapi, "serp-env-123456789")

    def test_a_refused_key_is_an_offline_error_so_nothing_swallows_it(self):
        self.assertTrue(issubclass(keys.KeyProblem, offline.OfflineError))
        self.assertFalse(issubclass(keys.KeyProblem, RuntimeError))
        self.assertNotIn(KEYS.serpapi, str(keys.KeyProblem("SerpApi", "invalid_key")))


@unittest.skipUnless(ENGINE, "engine dependencies not installed")
class KeysNeverLeakTest(unittest.TestCase):
    """A live run with fake services: the keys reach no cache file, no run file and no log line, even when a
    service's error message carries one."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="blockscout-test-")
        self.restore = fakes.install()
        self.addCleanup(self.restore)
        self.addCleanup(shutil.rmtree, self.dir, True)
        for p in (mock.patch.object(cache, "CACHE_ROOT", os.path.join(self.dir, "cache")),
                  mock.patch.object(block_scout, "RUNS_DIR", os.path.join(self.dir, "runs")),
                  mock.patch.object(scan, "RUNS_DIR", os.path.join(self.dir, "scan")),
                  mock.patch.dict(os.environ, {"BLOCKSCOUT_OFFLINE": "0", "BLOCKSCOUT_LLM": "api", "SERPAPI_MODE": "live"})):
            p.start()
            self.addCleanup(p.stop)
        self.log = io.StringIO()
        handler = logging.StreamHandler(self.log)
        handler.setFormatter(logging.Formatter("%(name)s %(message)s"))
        root = logging.getLogger()
        old = root.level
        root.addHandler(handler)
        root.setLevel(logging.DEBUG)
        self.addCleanup(root.removeHandler, handler)
        self.addCleanup(root.setLevel, old)

    def written(self) -> str:
        out = []
        for folder, _, files in os.walk(self.dir):
            for name in files:
                with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as f:
                    out.append(f.read())
        return "\n".join(out)

    def assert_no_keys(self, *texts):
        for text in texts:
            for v in KEYS.values():
                self.assertNotIn(v, text)

    def test_a_report_run_leaves_no_key_behind(self):
        real = fakes.serp_http_get

        def leaky(url, params, timeout):           # a service that repeats the key in its error, and in a log line
            if params.get("engine") == "yelp":
                logging.getLogger("serpapi").warning("asked %s with key %s", url, params.get("api_key"))
                return fakes.Response(500, {"error": f"Something failed for api_key={params.get('api_key')}"})
            return real(url, params, timeout)

        plan = budget.report_plan()
        with mock.patch.object(serp, "_http_get", leaky):
            events_ = list(block_scout.scout("bubble tea", "University District", fresh=True, until="plays", keys=KEYS, plan=plan))
        self.assertIn("plays", [e.get("name") for e in events_])
        self.assertFalse(keys.current().any(), "the keys are taken back when the run ends")
        text = self.written()
        self.assertIn("Fixture Tea", text)              # the run did write its files
        self.assertIn("api_key=***", self.log.getvalue())
        self.assert_no_keys(text, self.log.getvalue())

    def test_the_run_holds_to_its_plan(self):
        plan = budget.report_plan()
        caps = []
        real = serp.start_run
        with mock.patch.object(serp, "start_run", lambda **kw: (caps.append(kw), real(**kw))):
            list(block_scout.scout("bubble tea", "University District", fresh=True, until="competitors", keys=KEYS, plan=plan))
        self.assertEqual(caps, [{"cap": plan["total"], "min_left": 0}])
        self.assertLessEqual(serp.run_counts()["live"], plan["total"])

    def test_a_scan_leaves_no_key_behind(self):
        raw = scan.collect("bubble tea", None, max_searches=16, keys=KEYS, min_left=0)
        self.assertTrue(any(h.get("shops") for h in raw["neighborhoods"]))
        self.assertLessEqual(raw["serpapi"]["live"], 16)
        self.assert_no_keys(self.written(), self.log.getvalue(), json.dumps(raw))

    def test_the_guard_holds_without_keys(self):
        with self.assertRaises(offline.OfflineError):
            list(block_scout.scout("bubble tea", "University District", fresh=True, until="competitors", keys=keys.Keys()))
        self.assertEqual(os.listdir(os.path.join(self.dir, "cache")) if os.path.isdir(os.path.join(self.dir, "cache")) else [], [])


# ---------- the API ----------

@unittest.skipUnless(ENGINE, "fastapi or engine dependencies not installed")
class ApiTest(unittest.TestCase):
    def client(self, **overrides) -> TestClient:
        settings_ = {"origins": [SITE], "heartbeat": 15.0, "fake": True, **overrides}
        with mock.patch.dict(os.environ, {"BLOCKSCOUT_LLM": "", "BLOCKSCOUT_OFFLINE": ""}):
            app = api_app.create_app(**settings_)
        self.addCleanup(app.state.restore_fakes)          # a fake server fakes its own key checks too
        return TestClient(app)

    def post(self, c: TestClient, path: str, body: dict, headers: dict | None = None):
        r = c.post(path, json=body, headers={**HEADERS, **(headers or {})})
        return r, (events(r.text) if r.headers.get("content-type", "").startswith("text/event-stream") else None)

    def assert_clean(self, text: str):
        for v in KEYS.values():
            self.assertNotIn(v, text)
        self.assertNotIn("Traceback", text)

    def test_the_handoff_backend_is_refused_in_live_mode(self):
        with mock.patch.dict(os.environ, {"BLOCKSCOUT_LLM": "handoff"}):
            with self.assertRaises(RuntimeError) as cm:
                api_app.create_app()
        self.assertIn("handoff", str(cm.exception))
        env = api_app._worker_env(api_app._settings())
        self.assertEqual((env["BLOCKSCOUT_LLM"], env["BLOCKSCOUT_OFFLINE"]), ("api", "0"))
        self.assertFalse(any("KEY" in k.upper() or k in ("CLAUDE_API", "Tavily_API") for k in env), "no key reaches the worker's environment")

    def test_cors_rejects_other_origins(self):
        c = self.client()
        evil = {"Origin": "https://evil.example"}
        self.assertEqual(c.get("/api/health", headers=evil).status_code, 403)
        pre = c.options("/api/report", headers={**evil, "Access-Control-Request-Method": "POST",
                                                "Access-Control-Request-Headers": "x-serpapi-key,content-type"})
        self.assertEqual(pre.status_code, 403)
        r, _ = self.post(c, "/api/report", {"concept": "bubble tea", "area": "University District"}, evil)
        self.assertEqual(r.status_code, 403)
        for origin in (SITE, "http://localhost:3000", "http://127.0.0.1:3210"):
            ok = c.options("/api/report", headers={"Origin": origin, "Access-Control-Request-Method": "POST",
                                                   "Access-Control-Request-Headers": "x-serpapi-key,content-type"})
            self.assertEqual(ok.status_code, 200, origin)
            self.assertEqual(ok.headers.get("access-control-allow-origin"), origin)
        self.assertEqual(c.get("/api/health").status_code, 200)        # no Origin header: a health check, curl

    def test_health_says_what_a_run_uses(self):
        body = self.client().get("/api/health").json()
        self.assertTrue(body["ok"] and body["live"] and body["fake_clients"])
        self.assertEqual(body["costs"], {"report_searches_max": 65, "report_searches_capped": 45, "report_tavily_credits_max": 23,
                                         "where_searches_least": 8, "where_searches_most": 16, "where_claude_calls": 1})
        self.assertEqual(body["max_runs"], 1)                   # Render's free machine: one run at a time by default

    def test_the_steps_the_server_numbers_are_the_steps_the_browser_shows(self):
        from api import worker
        with open(os.path.join(ROOT, "web", "lib", "live.ts"), encoding="utf-8") as f:
            ts = f.read()
        for name, steps in (("REPORT_STEPS", worker.REPORT_STEPS), ("WHERE_STEPS", worker.WHERE_STEPS)):
            listed = re.search(rf"export const {name} = \[(.*?)\];", ts, re.S).group(1)
            self.assertEqual(re.findall(r'"([^"]+)"', listed), [label for label, _ in steps], name)
        # the browser's own first step, shown while the run's process starts: the page never looks stuck
        self.assertIn('export const STARTING_STEP = "Starting the run (up to 30 s on the free server)";', ts)

    def test_a_run_starts_without_loading_the_anthropic_sdk(self):
        """The SDK is the slowest import by far (about 28 of 31 s on a 0.1 CPU machine): a worker sends its plan
        and checks the SerpApi account before it is needed, so importing the engine must not import it."""
        code = ("import sys; import block_scout, budget, viewmodel, serp, scan, where, whereview, api.worker; "
                "print('anthropic' in sys.modules)")
        env = {**os.environ, "BLOCKSCOUT_OFFLINE": "1"}
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(out.stdout.strip(), "False", out.stderr[-400:])
        with open(os.path.join(ROOT, "api", "Dockerfile"), encoding="utf-8") as f:
            self.assertIn("python -m compileall -q /app", f.read())       # and the engine's bytecode is in the image

    def test_the_cost_note_comes_from_the_plan_and_the_samples_receipt(self):
        with open(os.path.join(ROOT, "samples", "live.costs.json"), encoding="utf-8") as f:
            note = json.load(f)
        with open(os.path.join(ROOT, "samples", "bubble-tea-university-district.report.json"), encoding="utf-8") as f:
            receipt = json.load(f)["how_it_works"]["cost"]["total_usd"]
        self.assertEqual({k: v for k, v in note.items() if k not in ("note", "from_sample")}, budget.cost_note(receipt))
        self.assertEqual((note["claude_usd_low"], note["claude_usd_high"]), (1, 2))      # $0.84 before thinking

    def test_missing_keys_and_bad_words_are_refused_before_anything_runs(self):
        c = self.client(worker=STUB + ["crash"])
        r = c.post("/api/report", json={"concept": "bubble tea", "area": "University District"}, headers={"X-Tavily-Key": KEYS.tavily})
        self.assertEqual((r.status_code, r.json()["code"]), (400, "missing_key"))
        self.assertEqual(r.json()["missing"], ["Anthropic", "SerpApi"])
        r, _ = self.post(c, "/api/report", {"concept": "<script>", "area": "University District"})
        self.assertEqual((r.status_code, r.json()["code"]), (400, "bad_request"))
        r, _ = self.post(c, "/api/report", {"concept": "q"})
        self.assertEqual(r.json(), {"code": "bad_request", "message": "Name an idea and a neighborhood, in a few words each."})

    def test_the_streamed_report_validates_against_its_schema(self):
        c = self.client(worker=STUB + ["replay"])
        r, evs = self.post(c, "/api/report", {"concept": "bubble tea", "area": "University District"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual([e for e, _ in evs], ["plan"] + ["step"] * 6 + ["result"])
        view = evs[-1][1]["view"]
        self.assertEqual(llm.schema_errors(view, schema_of("report.schema.json")), [])
        viewmodel.ReportView.model_validate(view)
        self.assertEqual(c.app.state.running, {})

    def test_a_live_scan_with_fake_clients_validates_against_its_schema(self):
        c = self.client()                                   # the real worker, with fake services
        r, evs = self.post(c, "/api/where", {"concept": "bubble tea", "neighborhoods": []})
        names = [e for e, _ in evs]
        self.assertEqual(names[0], "plan")
        self.assertEqual(names[-1], "result", evs[-1])
        self.assertEqual([d["index"] for e, d in evs if e == "step"], [0, 1, 2, 3, 4])
        out = evs[-1][1]
        self.assertLessEqual(out["searches"], out["plan_total"])
        self.assertEqual(llm.schema_errors(out["view"], schema_of("where.schema.json")), [])
        view = whereview.WhereView.model_validate(out["view"])
        self.assertTrue(all(n.full_report_slug is None for n in view.neighborhoods), "a live scan links to no saved report")
        self.assert_clean(r.text)

    def test_failures_fall_back_cleanly(self):
        c = self.client()
        cases = [({"X-SerpApi-Key": "serp-test-invalid"}, {"concept": "bubble tea", "area": "University District"}, "invalid_key"),
                 ({"X-SerpApi-Key": "serp-test-short-month"}, {"concept": "bubble tea", "area": "University District"}, "out_of_credits"),
                 ({"X-SerpApi-Key": "serp-test-short-hour"}, {"concept": "bubble tea", "area": "University District"}, "rate_limited"),
                 ({}, {"concept": "nothing at all", "area": "University District"}, "no_shops")]
        for headers, body, code in cases:
            with self.subTest(code=code):
                r, evs = self.post(c, "/api/report", body, headers)
                self.assertEqual(evs[-1][0], "error", evs)
                err = evs[-1][1]
                self.assertEqual(err["code"], code)
                self.assertTrue(err["message"].endswith("."))
                self.assert_clean(r.text)
                self.assertNotIn("serp-test-", r.text)
                self.assertEqual(c.app.state.running, {})
        r, evs = self.post(c, "/api/report", {"concept": "bubble tea", "area": "University District"}, {"X-SerpApi-Key": "serp-test-short-month"})
        self.assertEqual(evs[-1][1]["message"], "This report needs about 45 searches; your SerpApi account has 20 left this month.")
        self.assertEqual([e for e, _ in evs], ["plan", "error"], "the account is checked before any paid call")
        # a made-up SerpApi key: the plan still streams first, then the free account endpoint refuses the key
        r, evs = self.post(c, "/api/report", {"concept": "bubble tea", "area": "University District"}, {"X-SerpApi-Key": "serp-test-invalid"})
        self.assertEqual([e for e, _ in evs], ["plan", "error"])
        self.assertEqual((evs[0][1]["plan"]["total"], evs[-1][1]["code"], evs[-1][1]["service"]), (45, "invalid_key", "SerpApi"))

    def test_a_refused_claude_key_and_a_refused_tavily_key(self):
        c = self.client()
        for header, service in (("X-Anthropic-Key", "Anthropic"), ("X-Tavily-Key", "Tavily")):
            with self.subTest(service=service):
                r, evs = self.post(c, "/api/where" if service == "Anthropic" else "/api/report",
                                   {"concept": "bubble tea", "neighborhoods": ["Fremont", "Ballard", "Belltown"]} if service == "Anthropic"
                                   else {"concept": "bubble tea", "area": "University District"}, {header: f"{service.lower()}-test-invalid"})
                self.assertEqual((evs[-1][0], evs[-1][1]["code"], evs[-1][1]["service"]), ("error", "invalid_key", service))
                self.assert_clean(r.text)

    def test_a_timeout_and_a_crash_end_with_an_error_and_free_the_slot(self):
        c = self.client(worker=STUB + ["sleep"], report_timeout=1.5, heartbeat=0.3)
        r, evs = self.post(c, "/api/report", {"concept": "bubble tea", "area": "University District"})
        self.assertEqual((evs[-1][0], evs[-1][1]["code"]), ("error", "timeout"))
        self.assertIn(": heartbeat", r.text)
        self.assertEqual(c.app.state.running, {})
        c = self.client(worker=STUB + ["crash"])
        r, evs = self.post(c, "/api/report", {"concept": "bubble tea", "area": "University District"})
        self.assertEqual((evs[-1][0], evs[-1][1]["code"]), ("error", "engine_failed"))
        self.assertEqual(c.app.state.running, {})

    def test_a_visitor_who_leaves_mid_run_frees_the_slot_and_stops_the_worker(self):
        app = api_app.create_app(origins=[SITE], worker=STUB + ["sleep"], heartbeat=0.2)
        self.addCleanup(app.state.restore_fakes)
        before = set(os.listdir(tempfile.gettempdir()))
        sent, procs = [], []
        real_exec = asyncio.create_subprocess_exec

        async def spawn(*a, **kw):
            p = await real_exec(*a, **kw)
            procs.append(p)
            return p

        async def main():
            stream = api_app.EventStream(api_app._stream(app, app.state.settings, "visitor", "report",
                                                         {"concept": "bubble tea", "area": "University District"}, KEYS, 60),
                                         media_type="text/event-stream")
            calls = {"n": 0}

            async def receive():
                calls["n"] += 1
                if calls["n"] == 1:
                    return {"type": "http.request", "body": b"", "more_body": False}
                await asyncio.sleep(1.5)             # the visitor closes the tab mid-run
                return {"type": "http.disconnect"}

            async def send(message):
                sent.append(message)

            with mock.patch.object(asyncio, "create_subprocess_exec", spawn):
                await asyncio.wait_for(stream({"type": "http", "asgi": {"spec_version": "2.4"}}, receive, send), timeout=20)

        asyncio.run(main())
        self.assertEqual(app.state.running, {})
        self.assertEqual(len(procs), 1)
        self.assertIsNotNone(procs[0].returncode, "the worker was stopped")
        self.assertTrue(any(b"heartbeat" in m.get("body", b"") for m in sent))
        left = {d for d in set(os.listdir(tempfile.gettempdir())) - before if d.startswith("blockscout-run-")}
        self.assertEqual(left, set(), "the run's folder was deleted")

    def test_one_run_at_a_time_per_client(self):
        c = self.client(worker=STUB + ["crash"])
        c.app.state.running["testclient"] = "report"
        r, evs = self.post(c, "/api/report", {"concept": "bubble tea", "area": "University District"})
        self.assertEqual(evs, [("error", {"code": "busy", "message": "A run from this browser is still going. Wait for it to finish."})])
        c.app.state.running.clear()
        c.app.state.running.update({"a": "report", "b": "where"})
        r, evs = self.post(c, "/api/report", {"concept": "bubble tea", "area": "University District"})
        self.assertEqual(evs[0][1]["code"], "server_busy")

    def test_a_key_a_worker_lets_slip_is_scrubbed_from_the_stream_and_the_log(self):
        c = self.client(worker=STUB + ["leaky"])
        with self.assertLogs("blockscout.api", level="WARNING") as seen:
            r, evs = self.post(c, "/api/report", {"concept": "bubble tea", "area": "University District"})
        self.assertEqual(evs[-1][1]["message"], "SerpApi said: Invalid API key ***")
        self.assert_clean(r.text + "\n".join(seen.output))
        self.assertTrue(any("anthropic=***" in line for line in seen.output))

    def test_the_access_log_carries_no_header(self):
        c = self.client(worker=STUB + ["crash"])
        with self.assertLogs("blockscout.api", level="INFO") as seen:
            self.post(c, "/api/report", {"concept": "bubble tea", "area": "University District"})
        lines = [x for x in seen.output if "/api/report" in x]
        self.assertTrue(lines)
        self.assert_clean("\n".join(seen.output))
        self.assertNotIn("x-serpapi-key", "\n".join(seen.output).lower())

    def test_the_run_folder_is_deleted(self):
        before = set(os.listdir(tempfile.gettempdir()))
        c = self.client(worker=STUB + ["replay"])
        self.post(c, "/api/report", {"concept": "bubble tea", "area": "University District"})
        left = {d for d in set(os.listdir(tempfile.gettempdir())) - before if d.startswith("blockscout-run-")}
        self.assertEqual(left, set())

    def test_test_keys_uses_the_free_checks(self):
        c = self.client()                                  # fake mode: the checks themselves are faked
        self.assertIs(keycheck._http_get, fakes.keycheck_http_get)
        body = c.post("/api/keys/check", headers=HEADERS).json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["keys"]["serpapi"]["searches_left_month"], 1000)
        self.assertEqual(body["keys"]["tavily"]["credits_left"], 988)
        bad = c.post("/api/keys/check", headers={**HEADERS, "X-Anthropic-Key": "sk-ant-test-invalid", "X-SerpApi-Key": "serp-test-short-hour"}).json()
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["keys"]["anthropic"]["code"], "invalid_key")
        self.assertEqual(bad["keys"]["serpapi"]["message"], "This report needs about 45 searches; your SerpApi account has 15 left this hour.")
        self.assertNotIn("owner@example.com", json.dumps(bad))           # the account's email is never kept
        self.assert_clean(json.dumps(body) + json.dumps(bad))


if __name__ == "__main__":
    unittest.main()
