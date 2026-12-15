"""A stand-in for api/worker.py in the API tests: python stub_worker.py <mode>, the job on stdin.

  replay  the plan, the steps, then the committed sample's view as the result (ReportView, or WhereView for a scan)
  sleep   the plan, then nothing for a long time (for the timeout and the heartbeat)
  crash   the plan, then exits without a result or an error
  leaky   writes the job's keys to stderr and into an error message (the API must scrub both)
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def emit(event):
    sys.stdout.write(json.dumps(event) + "\n")
    sys.stdout.flush()


job = json.loads(sys.stdin.readline())
mode = sys.argv[1]
emit({"type": "plan", "plan": {"total": 45, "budget": 45, "rows": [], "dropped": []}})
if mode == "replay":
    kind = job.get("kind", "report")
    name = "bubble-tea-university-district.report.json" if kind == "report" else "bubble-tea.where.json"
    with open(os.path.join(ROOT, "samples", name), encoding="utf-8") as f:
        view = json.load(f)
    for i in range(6 if kind == "report" else 5):
        if os.environ.get("STUB_STEP_SECONDS"):
            time.sleep(float(os.environ["STUB_STEP_SECONDS"]))
        emit({"type": "step", "index": i, "stage": f"s{i}"})
    emit({"type": "result", "kind": kind, "view": view})
elif mode == "sleep":
    time.sleep(60)
elif mode == "crash":
    sys.exit(3)
elif mode == "leaky":
    k = job["keys"]
    print(f"debug: anthropic={k['anthropic']} tavily={k['tavily']} serpapi={k['serpapi']}", file=sys.stderr, flush=True)
    emit({"type": "error", "code": "invalid_key", "message": f"SerpApi said: Invalid API key {k['serpapi']}", "service": "SerpApi"})
