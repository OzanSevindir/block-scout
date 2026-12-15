"""The live API: a visitor's own keys run a live report or a live neighborhood scan.

    GET  /api/health       is the server up, is it live, and what a run uses (also wakes a sleeping server)
    POST /api/keys/check   the cheapest check of each key (api/keycheck.py)
    POST /api/report       {"concept", "area"}: a live report, streamed as Server-Sent Events
    POST /api/where        {"concept", "neighborhoods"}: a live neighborhood scan, streamed the same way
Keys travel in request headers (X-Anthropic-Key, X-Tavily-Key, X-SerpApi-Key), never in a body or a URL.

A stream sends: plan (the search plan, before any paid call), step (a step of the run has started), then
exactly one of result ({kind, view}: a ReportView or a WhereView) or error ({code, message, service}). A comment
line (": heartbeat") goes out every HEARTBEAT_SECONDS so proxies keep the connection open.

Safety:
  - Keys are never stored, logged, cached or echoed. Each run is its own process (api/worker.py) that gets the
    keys on stdin; its files live in a temporary folder deleted when the run ends, however it ends.
  - The access log is the server's own line (method, path, status, time): no header, no body, no query.
  - CORS allows the site's own origins (BLOCKSCOUT_SITE_ORIGINS, comma-separated) and localhost; a request from
    any other origin is refused before anything runs.
  - One run at a time per client, and MAX_RUNS at a time in all. A run that outlives its timeout is stopped.
  - Live runs call Claude with the visitor's key: the server refuses to start with BLOCKSCOUT_LLM=handoff.
  - An error is a plain sentence with a code. Never a stack trace.
Start it with: uvicorn --factory api.app:create_app --no-access-log
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
import sys
import tempfile
import time
from dataclasses import dataclass, field

import anyio
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import budget  # noqa: E402
import keys as keyring  # noqa: E402
from api import keycheck  # noqa: E402

log = logging.getLogger("blockscout.api")
KEY_HEADERS = {"anthropic": "x-anthropic-key", "tavily": "x-tavily-key", "serpapi": "x-serpapi-key"}
SERVICE_OF = {"anthropic": "Anthropic", "tavily": "Tavily", "serpapi": "SerpApi"}
LOCALHOST = re.compile(r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d{1,5})?$")
WORDS = re.compile(r"^[\w][\w .,'’&()/-]{1,59}$", re.UNICODE)
KEEP_ENV = {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "LANG",
            "LC_ALL", "PYTHONPATH", "VIRTUAL_ENV"}
LIVE_OFF = {"code": "live_off", "message": "Live runs are off on this server."}


@dataclass
class Settings:
    origins: list[str] = field(default_factory=list)
    fake: bool = False
    heartbeat: float = 15.0
    report_timeout: float = 20 * 60
    where_timeout: float = 8 * 60
    max_runs: int = 1          # Render's free machine is small: one run at a time unless BLOCKSCOUT_MAX_RUNS says more
    live: bool = True
    worker: list[str] = field(default_factory=lambda: [sys.executable, "-m", "api.worker"])


def _settings(**overrides) -> Settings:
    raw = (os.getenv("BLOCKSCOUT_OFFLINE") or "").strip().lower()
    s = Settings(
        origins=[o.strip().rstrip("/") for o in (os.getenv("BLOCKSCOUT_SITE_ORIGINS") or "").split(",") if o.strip()],
        fake=os.getenv("BLOCKSCOUT_FAKE_CLIENTS") == "1",
        heartbeat=float(os.getenv("BLOCKSCOUT_HEARTBEAT_SECONDS") or 15),
        max_runs=int(os.getenv("BLOCKSCOUT_MAX_RUNS") or 1),
        live=raw in ("", "0", "false", "no", "off"),   # the API is the live path: only an explicit switch turns it off
    )
    for k, v in overrides.items():
        setattr(s, k, v)
    return s


def allowed_origin(origin: str, s: Settings) -> bool:
    return origin.rstrip("/") in s.origins or bool(LOCALHOST.match(origin))


class OriginGuard:
    """Refuses a request from an origin CORS would not allow, before anything runs, and writes the access log
    line: method, path, status, milliseconds. Never a header, a body or a query string."""

    def __init__(self, app, settings: Settings):
        self.app, self.s = app, settings

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        origin = next((v.decode("latin-1") for k, v in scope.get("headers") or [] if k == b"origin"), None)
        t0, status = time.monotonic(), {"code": 0}
        if origin and not allowed_origin(origin, self.s):
            status["code"] = 403
            res = JSONResponse({"code": "forbidden_origin", "message": "This server answers only its own site."}, 403)
            await res(scope, receive, send)
        else:
            async def tracked(message):
                if message["type"] == "http.response.start":
                    status["code"] = message["status"]
                await send(message)
            await self.app(scope, receive, tracked)
        log.info("%s %s %s %dms", scope.get("method"), scope.get("path"), status["code"], (time.monotonic() - t0) * 1000)


class ReportRequest(BaseModel):
    concept: str = Field(min_length=2, max_length=60)
    area: str = Field(min_length=2, max_length=60)


class WhereRequest(BaseModel):
    concept: str = Field(min_length=2, max_length=60)
    neighborhoods: list[str] = Field(default_factory=list, max_length=budget.SCAN_MAX_HOODS)


def _client_id(request: Request) -> str:
    """Who is asking, for one run at a time per client: the first address a proxy forwarded for, else the peer."""
    fwd = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    return fwd or (request.client.host if request.client else "unknown")


def _keys_from(request: Request) -> keyring.Keys:
    return keyring.Keys(**{f: request.headers.get(h) for f, h in KEY_HEADERS.items()})


class EventStream(StreamingResponse):
    """A stream of Server-Sent Events that ends its run however the visitor leaves. It watches for the
    disconnect itself (Starlette's own response does not on every ASGI version) and stops reading at once, then
    always closes the event generator, whose cleanup stops the worker, deletes its folder and frees the slot."""

    async def __call__(self, scope, receive, send):
        async with anyio.create_task_group() as tg:
            async def watch():
                while (await receive())["type"] != "http.disconnect":
                    pass
                tg.cancel_scope.cancel()          # the visitor left: stop reading the run

            tg.start_soon(watch)
            try:
                await send({"type": "http.response.start", "status": self.status_code, "headers": self.raw_headers})
                async for chunk in self.body_iterator:
                    await send({"type": "http.response.body", "body": chunk, "more_body": True})
                await send({"type": "http.response.body", "body": b"", "more_body": False})
            except OSError:
                pass
            finally:
                with anyio.CancelScope(shield=True):
                    await self.body_iterator.aclose()
                tg.cancel_scope.cancel()


def _sse(event: str, data) -> bytes:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n".encode("utf-8")


def _worker_env(s: Settings) -> dict:
    """The worker's environment: what Python needs to start, plus the live switches. No key, ever."""
    env = {k: v for k, v in os.environ.items() if k.upper() in KEEP_ENV}
    env.update(BLOCKSCOUT_OFFLINE="0", BLOCKSCOUT_LLM="api", SERPAPI_MODE="live", PYTHONIOENCODING="utf-8",
               PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1")
    if s.fake:
        env["BLOCKSCOUT_FAKE_CLIENTS"] = "1"
    return env


def create_app(**overrides) -> FastAPI:
    if (os.getenv("BLOCKSCOUT_LLM") or "").strip().lower() == "handoff":
        raise RuntimeError("Refusing to start: BLOCKSCOUT_LLM=handoff. A live run calls Claude with the visitor's own "
                           "key; unset BLOCKSCOUT_LLM or set it to api.")
    s = _settings(**overrides)
    logging.getLogger("uvicorn.access").disabled = True          # its line would carry the query string
    if not log.handlers:                                          # the server's own access line: method, path, status, time
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        log.propagate = False
    if s.fake:
        # the key checks run in this process, the runs in their workers: both get the fakes
        from api import fakes
        restore_fakes = fakes.install()
        log.warning("FAKE CLIENTS: every run and key check is answered by api/fakes.py; nothing reaches SerpApi, Tavily or Anthropic")
    app = FastAPI(title="Block Scout live API", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = s
    app.state.restore_fakes = restore_fakes if s.fake else (lambda: None)
    app.state.running = {}          # client -> kind; changed only between awaits, so no lock is needed
    app.add_middleware(CORSMiddleware, allow_origins=s.origins, allow_origin_regex=LOCALHOST.pattern,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type", *[h for h in KEY_HEADERS.values()]],
                       max_age=600)
    app.add_middleware(OriginGuard, settings=s)

    @app.exception_handler(RequestValidationError)
    async def bad_request(request: Request, exc: RequestValidationError):
        return JSONResponse({"code": "bad_request", "message": "Name an idea and a neighborhood, in a few words each."}, 400)

    @app.exception_handler(Exception)
    async def server_error(request: Request, exc: Exception):
        log.error("unexpected %s on %s", type(exc).__name__, request.url.path)
        return JSONResponse({"code": "server_error", "message": "Something went wrong on the server."}, 500)

    @app.get("/api/health")
    async def health():
        return {"ok": True, "live": s.live, "fake_clients": s.fake, "runs": len(app.state.running), "max_runs": s.max_runs,
                "costs": budget.cost_note(), "heartbeat_seconds": s.heartbeat}

    @app.post("/api/keys/check")
    async def check_keys(request: Request):
        if not s.live:
            return JSONResponse(LIVE_OFF, 503)
        results = await asyncio.to_thread(keycheck.check_all, _keys_from(request))
        return {"keys": results, "ok": all(r.get("ok") is not False for r in results.values())}

    async def start(request: Request, kind: str, job: dict, timeout: float):
        if not s.live:
            return JSONResponse(LIVE_OFF, 503)
        run_keys = _keys_from(request)
        missing = [SERVICE_OF[f] for f in KEY_HEADERS if not getattr(run_keys, f)]
        if missing:
            return JSONResponse({"code": "missing_key", "missing": missing,
                                 "message": "A live run needs all three keys: " + ", ".join(missing) + " missing."}, 400)
        for text in [job.get("concept"), job.get("area"), *(job.get("neighborhoods") or [])]:
            if text is not None and not WORDS.match(text.strip()):
                return JSONResponse({"code": "bad_request", "message": "Use plain words for the idea and the neighborhood."}, 400)
        who = _client_id(request)
        return EventStream(_stream(app, s, who, kind, job, run_keys, timeout), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"})

    @app.post("/api/report")
    async def report(body: ReportRequest, request: Request):
        return await start(request, "report", {"concept": body.concept.strip(), "area": body.area.strip()}, s.report_timeout)

    @app.post("/api/where")
    async def where(body: WhereRequest, request: Request):
        return await start(request, "where", {"concept": body.concept.strip(),
                                              "neighborhoods": [n.strip() for n in body.neighborhoods if n.strip()]}, s.where_timeout)

    return app


BUSY = {"code": "busy", "message": "A run from this browser is still going. Wait for it to finish."}
SERVER_BUSY = {"code": "server_busy", "message": "The server is busy with other runs. Try again in a few minutes."}


async def _stream(app: FastAPI, s: Settings, who: str, kind: str, job: dict, run_keys: keyring.Keys, timeout: float):
    """Run one worker and turn its lines into events. The client's slot is taken here, where the stream starts,
    so a stream that never starts holds nothing. However it ends (done, failed, timed out, or the visitor went
    away), the worker is stopped, its folder deleted and the slot given back."""
    busy = BUSY if who in app.state.running else SERVER_BUSY if len(app.state.running) >= s.max_runs else None
    if not busy:
        app.state.running[who] = kind
    if busy:
        yield _sse("error", busy)
        return
    workdir = tempfile.mkdtemp(prefix="blockscout-run-")
    proc = stderr = None
    ended = False
    try:
        proc = await asyncio.create_subprocess_exec(*s.worker, cwd=ROOT, env=_worker_env(s), limit=64 * 1024 * 1024,
                                                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                                    stderr=asyncio.subprocess.PIPE)
        payload = {**job, "kind": kind, "workdir": workdir,
                   "keys": {"anthropic": run_keys.anthropic, "tavily": run_keys.tavily, "serpapi": run_keys.serpapi}}
        proc.stdin.write((json.dumps(payload) + "\n").encode("utf-8"))
        await proc.stdin.drain()
        proc.stdin.close()
        del payload
        stderr = asyncio.create_task(_drain_stderr(proc, run_keys))
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        yield b": connected\n\n"
        while True:
            left = deadline - loop.time()
            if left <= 0:
                minutes = round(timeout / 60)
                yield _sse("error", {"code": "timeout", "message": f"The run took longer than {minutes} minutes and was stopped. Nothing was saved."})
                ended = True
                break
            try:
                line = await asyncio.wait_for(proc.stdout.readline(), timeout=min(s.heartbeat, left))
            except asyncio.TimeoutError:
                yield b": heartbeat\n\n"
                continue
            if not line:
                break
            try:          # the worker never writes a key; scrubbing its lines anyway costs three replacements
                event = json.loads(keyring.scrub(line.decode("utf-8", "replace"), run_keys))
            except ValueError:
                continue
            kind_of = event.pop("type", None)
            if kind_of in ("plan", "step", "result", "error"):
                yield _sse(kind_of, event)
            if kind_of in ("result", "error"):
                ended = True
                break
        if not ended:
            yield _sse("error", {"code": "engine_failed", "message": "The run stopped before the report was finished. Nothing was saved."})
    finally:
        # shielded: a visitor who left cancels the stream, and that must not cancel its cleanup
        app.state.running.pop(who, None)
        with anyio.CancelScope(shield=True):
            if stderr is not None:          # the worker's last log lines (its peak memory) before it is stopped
                try:
                    await asyncio.wait_for(asyncio.shield(stderr), timeout=0.5)
                except (asyncio.TimeoutError, asyncio.CancelledError, Exception):  # noqa: BLE001
                    pass
                stderr.cancel()
            if proc is not None and proc.returncode is None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
            if proc is not None:
                try:
                    await asyncio.wait_for(proc.wait(), timeout=10)
                except (asyncio.TimeoutError, ProcessLookupError):
                    pass
            shutil.rmtree(workdir, ignore_errors=True)


async def _drain_stderr(proc, run_keys: keyring.Keys) -> None:
    """The worker's log, into the server's, scrubbed of the run's keys line by line."""
    while True:
        line = await proc.stderr.readline()
        if not line:
            return
        text = keyring.scrub(line.decode("utf-8", "replace").rstrip(), run_keys)
        if text:
            log.warning("worker: %s", text[:500])
