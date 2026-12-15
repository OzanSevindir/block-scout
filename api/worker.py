"""One live run, in its own process: python -m api.worker, with the job on stdin.

The API starts one worker per request, so a run's keys, counters, caches and files never meet another run's,
and stopping a run is stopping its process. The job arrives on stdin as one JSON object:
    {"kind": "report", "concept": ..., "area": ..., "keys": {"anthropic", "tavily", "serpapi"}, "workdir": ...}
    {"kind": "where", "concept": ..., "neighborhoods": [...], "keys": {...}, "workdir": ...}
Keys come only from there: never from the environment, never from a file. Events leave on stdout, one JSON
object per line (the API turns them into Server-Sent Events):
    {"type": "plan", "plan": {...}}                      the search plan, before any paid call (a report may send a
                                                         second one, the full plan, once its account shows room)
    {"type": "step", "index": i, "stage": "..."}         a step of the run has started
    {"type": "result", "kind": "report", "view": {...}}  the ReportView or WhereView
    {"type": "error", "code": "...", "message": "...", "service": ...}   a friendly failure; nothing else follows
Logs go to stderr, scrubbed of the keys. Every file the run writes lives under workdir, which the API deletes.
"""
from __future__ import annotations

import json
import logging
import os
import sys
import time
import traceback

STARTED = time.monotonic()          # the process's start, for the log line that says how long the run took to get going

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# a live run calls Claude with the visitor's key: never the handoff backend, never the offline switch
os.environ["BLOCKSCOUT_LLM"] = "api"
os.environ["BLOCKSCOUT_OFFLINE"] = "0"
os.environ["SERPAPI_MODE"] = "live"

import keys as keyring  # noqa: E402

REPORT_STEPS = [            # the six steps the progress story shows, and the engine stages each one covers
    ("Listing the shops in your area", ("competitors",)),
    ("Reading their public reviews", ("profiles",)),
    ("Checking menus, prices and opening hours", ("places", "licenses")),
    ("Counting what people love and complain about", ("signals", "analysis", "plays")),
    ("Testing the plan's hunches against the data", ("hunches", "moves", "strategy", "facts")),
    ("Writing your report", ("plain",)),
]
WHERE_STEPS = [
    ("Searching each neighborhood's map", ("pages",)),
    ("Filling in missing ratings", ("ratings",)),
    ("Reading residents and new business licenses", ("licenses",)),
    ("Ranking the neighborhoods", ("rank",)),
    ("Writing a take on each neighborhood", ("takes",)),
]
CLAUDE_STAGES = ("analysis", "hunches", "strategy", "moves", "plain")

MESSAGES = {
    "invalid_key": "{service} did not accept the key. Check it in the keys dialog and try again.",
    "out_of_credits": "Your {service} account is out of credits for this run.",
    "rate_limited": "{service} is limiting how fast this key can be used. Wait a while and try again.",
    "no_shops": "We found no {concept} shops in {area}. Try another neighborhood, or a broader idea.",
    "no_neighborhoods": "We found no {concept} shops in any of the neighborhoods asked for.",
    "engine_failed": "The run stopped before the report was finished. Nothing was saved.",
    "claude_failed": "Claude could not finish writing the report. Nothing was saved.",
}


class Stop(Exception):
    """A friendly failure: code, message and (when a service refused) the service."""

    def __init__(self, code: str, message: str, service: str | None = None, **extra):
        super().__init__(message)
        self.code, self.message, self.service, self.extra = code, message, service, extra


_said_ready = False


def emit(event: dict) -> None:
    global _said_ready
    if not _said_ready and event.get("type") == "plan":   # the first thing a run sends: how long it took to get here
        _said_ready = True
        print(f"[worker] plan sent {time.monotonic() - STARTED:.1f} s after the process started", file=sys.stderr, flush=True)
    if event.get("type") in ("result", "error"):       # the last event: say the run's peak memory first, in the log
        mb = peak_memory_mb()
        if mb is not None:
            print(f"[worker] peak memory {mb} MB", file=sys.stderr, flush=True)
    sys.stdout.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
    sys.stdout.flush()


def _point_files_at(workdir: str) -> None:
    """Every cache file and run file of this run goes under workdir, which the API deletes at the end."""
    import block_scout
    import cache
    import llm
    import scan
    import where
    cache.CACHE_ROOT = os.path.join(workdir, "cache")
    block_scout.RUNS_DIR = os.path.join(workdir, "runs", "block_scout")
    block_scout.WATCH_DIR = os.path.join(workdir, "runs", "watch")
    scan.RUNS_DIR = os.path.join(workdir, "runs", "scan")
    where.RUNS_DIR = os.path.join(workdir, "runs", "where")
    llm.HANDOFF_DIR = os.path.join(workdir, "runs", "handoff")


def _key_stop(e: "keyring.KeyProblem", concept: str = "", area: str = "") -> Stop:
    return Stop(e.kind, MESSAGES[e.kind].format(service=e.service, concept=concept, area=area), e.service)


def _account() -> dict:
    """The visitor's SerpApi account, from the free endpoint (no search is spent)."""
    import serp
    try:
        return serp.account()
    except keyring.KeyProblem:
        raise
    except RuntimeError as e:
        raise Stop("engine_failed", "We could not reach SerpApi to check your account. Try again in a minute.",
                   "SerpApi") from e


def _account_check(plan: dict, what: str, account: dict | None = None) -> None:
    """Stop before any paid call when the account's month or hour cannot cover the plan."""
    import budget
    account = _account() if account is None else account
    problem = budget.check_account(account, plan, what)
    if problem:
        raise Stop(problem["code"], problem["message"], "SerpApi", needs=problem["needs"], left=problem["left"], per=problem["per"])


def run_report(job: dict, run_keys: "keyring.Keys") -> dict:
    import block_scout
    import budget
    import viewmodel
    concept, area = job["concept"], job["area"]
    # the plan goes out before anything reaches SerpApi: the fitted plan, the most a run uses unless the account
    # has room for more; once the free account endpoint answers, a roomy account gets the full plan, sent again
    plan = budget.plan_for_account(None)
    emit({"type": "plan", "plan": plan, "text": budget.describe(plan)})
    with keyring.activate(run_keys):
        account = _account()
        roomy = budget.plan_for_account(account)
        if roomy["chosen"] != plan["chosen"]:
            plan = roomy
            emit({"type": "plan", "plan": plan, "text": budget.describe(plan)})
        _account_check(plan, "report", account)
        order = [s for _, stages in REPORT_STEPS for s in stages]
        group = {s: i for i, (_, stages) in enumerate(REPORT_STEPS) for s in stages}
        step, furthest = 0, -1
        emit({"type": "step", "index": 0, "stage": order[0]})
        events = block_scout.scout(concept, area, fresh=True, keys=run_keys, plan=plan)
        path = None
        try:
            for ev in events:
                if ev.get("type") == "stage" and ev.get("name") in group:
                    name = ev["name"]
                    if name == "competitors":
                        universe = (ev.get("data") or {}).get("universe") or []
                        if not [p for p in universe if p.get("in_area", True)]:
                            raise Stop("no_shops", MESSAGES["no_shops"].format(concept=concept, area=area))
                    # the step under way is the one holding the next stage the engine has not reached yet
                    furthest = max(furthest, order.index(name))
                    if furthest + 1 < len(order) and group[order[furthest + 1]] > step:
                        step = group[order[furthest + 1]]
                        emit({"type": "step", "index": step, "stage": order[furthest + 1]})
                elif ev.get("type") == "done":
                    path = ev["run_path"]
        finally:
            events.close()
    if not path:
        raise Stop("engine_failed", MESSAGES["engine_failed"])
    run = block_scout.load_run(path)
    failed = [k for k in CLAUDE_STAGES if isinstance((run["stages"].get(k) or {}).get("data"), dict)
              and run["stages"][k]["data"].get("error")]
    if "plain" not in run["stages"] or "plain" in failed or "strategy" in failed:
        for k in failed:
            print(f"[worker] {k} failed: {keyring.scrub(str(run['stages'][k]['data']['error']), run_keys)[:300]}", file=sys.stderr)
        raise Stop("claude_failed", MESSAGES["claude_failed"], "Anthropic")
    view = viewmodel.build_report_view(run).model_dump(mode="json")
    return {"type": "result", "kind": "report", "view": view,
            "searches": ((run.get("live_calls") or {}).get("serpapi_live")), "plan_total": plan["total"]}


def run_where(job: dict, run_keys: "keyring.Keys") -> dict:
    import budget
    import neighborhoods
    import scan
    import where
    import whereview
    concept = job["concept"]
    asked = [n for n in job.get("neighborhoods") or [] if isinstance(n, str) and n.strip()]
    listed = {e["name"]: e for e in neighborhoods.scan_list()}
    entries = [listed.get(n) or {"name": n} for n in asked] if asked else list(listed.values())
    plan = budget.where_plan(len(entries))
    emit({"type": "plan", "plan": plan, "text": budget.describe(plan)})
    step = {"i": -1}

    def progress(stage: str) -> None:
        i = next((k for k, (_, stages) in enumerate(WHERE_STEPS) if stage in stages), None)
        if i is not None and i > step["i"]:
            step["i"] = i
            emit({"type": "step", "index": i, "stage": stage})

    with keyring.activate(run_keys):
        _account_check(plan, "scan")
        raw = scan.collect(concept, entries, max_searches=plan["settings"]["max_searches"], keys=run_keys,
                           progress=progress, min_left=0, verify_types=False)
        if not any(h.get("shops") for h in raw.get("neighborhoods") or []):
            raise Stop("no_neighborhoods", MESSAGES["no_neighborhoods"].format(concept=concept))
        run = where.build_from(raw, "live scan", progress=progress)
    # a live scan links to no saved report: every row offers a full report of its own
    view = whereview.build_where_view(run, samples_dir=os.path.join(job["workdir"], "no-samples")).model_dump(mode="json")
    return {"type": "result", "kind": "where", "view": view, "searches": (raw.get("serpapi") or {}).get("live"),
            "plan_total": plan["total"]}


def peak_memory_mb() -> float | None:
    """This process's peak resident memory in MB (Linux and macOS; None where the platform cannot say)."""
    try:
        import resource
    except ImportError:
        return None
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)


def main() -> int:
    return _main()


def _main() -> int:
    logging.basicConfig(level=logging.WARNING, stream=sys.stderr, format="[%(name)s] %(levelname)s %(message)s")
    try:
        job = json.loads(sys.stdin.readline() or "{}")
    except ValueError:
        emit({"type": "error", "code": "bad_request", "message": "The run could not be read."})
        return 2
    k = job.pop("keys", None) or {}
    run_keys = keyring.Keys(anthropic=k.get("anthropic"), tavily=k.get("tavily"), serpapi=k.get("serpapi"))
    del k
    workdir = job.get("workdir") or ""
    if not workdir or not os.path.isdir(workdir):
        emit({"type": "error", "code": "bad_request", "message": "The run has no folder to work in."})
        return 2
    _point_files_at(workdir)
    if os.environ.get("BLOCKSCOUT_FAKE_CLIENTS") == "1":
        from api import fakes
        fakes.install()
    try:
        out = run_report(job, run_keys) if job.get("kind") == "report" else run_where(job, run_keys)
        emit(out)
        return 0
    except Stop as e:
        emit({"type": "error", "code": e.code, "message": e.message, "service": e.service, **e.extra})
    except keyring.KeyProblem as e:
        s = _key_stop(e, job.get("concept", ""), job.get("area", ""))
        emit({"type": "error", "code": s.code, "message": s.message, "service": s.service})
    except Exception:  # noqa: BLE001 - the visitor gets a plain sentence; the details stay in the server log
        print(keyring.scrub(traceback.format_exc(), run_keys), file=sys.stderr)
        emit({"type": "error", "code": "engine_failed", "message": MESSAGES["engine_failed"]})
    return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
