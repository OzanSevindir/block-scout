"""The live pages, for the browser checks (tools/shoot_screens.py and tools/check_a11y.py).

A live run needs the live API and the visitor's keys. The checks need neither: Playwright answers the page's
requests to /api/* itself (page.route), with made-up answers, and puts a made-up run in the tab's storage. No
request leaves the browser and no key exists. Four pages, each in one state:

  live-keys         Home with the keys dialog open (needs a build with live runs on, see below)
  live-progress     a live report under way: the server is awake and the run's first step is running
  live-interrupted  a live report whose page was reloaded mid-run: it says so and offers to start again
  live-error        a live report that ended in a friendly failure: SerpApi did not accept the key

The keys dialog opens only in a build with live runs on. Build the app for the checks with the API at its own
address, which Playwright answers:
    cd web && NEXT_PUBLIC_API_URL=http://localhost:3210 npm run build && npm run start -- --port 3210
In a build with live runs off, live-keys is skipped with a note; the other three still show.
"""
from __future__ import annotations

import json

REPORT_BUILDING = "/report/live/building"
LIVE_PAGES = [   # name, path, milliseconds to wait before the full-page shot
    ("live-keys", "/", 900),
    ("live-progress", REPORT_BUILDING, 900),
    ("live-interrupted", REPORT_BUILDING, 900),
    ("live-error", REPORT_BUILDING, 900),
]
NAMES = {name for name, _, _ in LIVE_PAGES}

JOB = {"kind": "report", "concept": "bubble tea", "area": "Capitol Hill"}
KEYS = {"anthropic": "made-up-anthropic-key", "tavily": "made-up-tavily-key", "serpapi": "made-up-serpapi-key"}
HEALTH = {"ok": True, "live": True, "fake_clients": True, "runs": 0, "max_runs": 1, "heartbeat_seconds": 15}
REFUSED = {"code": "invalid_key", "service": "SerpApi",
           "message": "SerpApi did not accept the key. Check it in the keys dialog and try again."}


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _store(page, state: str) -> None:
    """The run and keys this tab holds before its first script runs."""
    job = json.dumps({**JOB, "state": state})
    page.add_init_script(f"""
      try {{
        sessionStorage.setItem('blockscout:job', {json.dumps(job)});
        sessionStorage.setItem('blockscout:keys', {json.dumps(json.dumps(KEYS))});
      }} catch (e) {{}}""")


def _answer_api(page, report: str) -> list:
    """Answer the page's requests to the live API. report: "hold" keeps the run's request open (the run is under
    way), "refuse" ends it with a refused key. Returns the held requests, so they are not collected."""
    held: list = []
    page.route("**/api/health", lambda route: route.fulfill(status=200, content_type="application/json",
                                                             body=json.dumps(HEALTH)))

    def run(route):
        if report == "hold":
            held.append(route)          # never answered while the page is open: the run is still going
            return
        body = _sse("plan", {"plan": {"total": 45}}) + _sse("step", {"index": 0, "stage": "competitors"}) + _sse("error", REFUSED)
        route.fulfill(status=200, headers={"content-type": "text/event-stream", "cache-control": "no-store"}, body=body)

    page.route("**/api/report", run)
    return held


def release(held: list) -> None:
    """Let go of the requests a page held open, before the page closes."""
    for route in held:
        try:
            route.abort()
        except Exception:  # noqa: BLE001 - the page may be closing already
            pass
    held.clear()


def open_live(page, base: str, name: str) -> tuple[str | None, list]:
    """Open a live page in its state. Returns (None, held) when it is shown, or (why it was skipped, held)."""
    if name == "live-keys":
        _answer_api(page, "hold")
        page.goto(base + "/", wait_until="load")
        # by attribute, not by role: while one combobox lists its options the rest of the page is hidden from the role tree
        page.locator('input[aria-label="Kind of shop"]').fill(JOB["concept"])
        page.locator('input[aria-label="Neighborhood"]').fill(JOB["area"])
        page.locator('form[aria-labelledby="own-idea"] button[type="submit"]').click()
        try:
            page.locator("dialog[open]").wait_for(state="visible", timeout=4000)
        except Exception:  # noqa: BLE001 - a build with live runs off shows a note instead of the dialog
            return "live runs are off in this build (build with NEXT_PUBLIC_API_URL set to see the keys dialog)", []
        page.wait_for_timeout(400)
        return None, []
    state = "started" if name == "live-interrupted" else "pending"
    _store(page, state)
    held = _answer_api(page, "hold" if name == "live-progress" else "refuse")
    page.goto(base + REPORT_BUILDING, wait_until="load")
    expect = {"live-progress": "Listing the shops in your area", "live-interrupted": "The run was interrupted",
              "live-error": "A key was not accepted"}[name]
    try:
        page.get_by_text(expect).first.wait_for(state="visible", timeout=8000)
    except Exception:  # noqa: BLE001
        return f'the page never showed "{expect}"', held
    page.wait_for_timeout(1200 if name == "live-progress" else 400)
    return None, held
