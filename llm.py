"""Claude client + structured-output JSON helper (json_call / _json_call).

Two backends, chosen by BLOCKSCOUT_LLM:
  - "api" (default): the Anthropic API, through the offline guard.
  - "handoff": no API call. json_call hashes the request (model, effort, system, prompt, schema). If
    runs/handoff/<stage>-<hash>.answer.json exists and matches the schema it is returned; otherwise
    <stage>-<hash>.request.json is written and HandoffPending is raised. Whoever answers reads only that
    request file, acts as the model it names, and writes the answer file. An answer that breaks the schema is
    moved aside and the request is written again carrying the errors, as the API retry loop would.

Keys: the Anthropic key is the run's (keys.activate); nothing here reads one from the environment. A refused
key, an account out of credits or a rate limit raises keys.KeyProblem, so the run stops and says why.

Usage: every call is logged in usage_log with its stage. The API reports real tokens; a handoff answer or a
cached answer is estimated at characters / 4 and marked estimated. receipt() prices the log at API list prices.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import threading
from datetime import date

import keys
import offline


class _LazySDK:
    """The Anthropic SDK, imported when it is first used and not when the engine is imported. It is by far the
    engine's slowest import (about 28 of the 31 seconds a live run took to start on a 0.1 CPU machine), and a run
    sends its search plan and checks the visitor's SerpApi account long before it first calls Claude."""

    def __getattr__(self, name: str):
        import anthropic as sdk
        return getattr(sdk, name)


anthropic = _LazySDK()

MODEL = "claude-sonnet-5-5"     # the default for a call that names no model; CLAUDE_MODEL overrides it when called
EFFORT = "low"                  # likewise CLAUDE_EFFORT
EXTRACT_MODEL = "claude-sonnet-5-5"  # extraction / tagging, run at low effort
REASON_MODEL = "claude-opus-5-5"     # verdict and moves
FALLBACK_BETA = "server-side-fallback-2026-07-01"

log = logging.getLogger("llm")
_client: anthropic.Anthropic | None = None
_lock = threading.Lock()
# Server-side refusal fallbacks are on by default; set CLAUDE_FALLBACKS=0 to disable.
_use_fallbacks = os.getenv("CLAUDE_FALLBACKS", "1") == "1"
stats = {"calls": 0, "input_tokens": 0, "output_tokens": 0}
stats_by_model: dict[str, dict] = {}  # model -> {calls, input_tokens, output_tokens}

BACKEND_VAR = "BLOCKSCOUT_LLM"
HANDOFF_DIR_VAR = "BLOCKSCOUT_HANDOFF_DIR"
HANDOFF_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs", "handoff")
HOW_TO_ANSWER = ('You are answering as the model named in "model". Follow "system" and "prompt", and return one JSON '
                 'object that matches "schema". Write only that JSON object, as UTF-8, to the file named in '
                 '"answer_file", in the same folder as this request. Read no other file. If "rejected" is not empty, '
                 "your earlier answer broke the schema in the ways listed: fix them.")
# API list prices, dollars per million tokens (input, output). Used only to estimate what a run would cost.
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0)}
RECEIPT_LABEL = "estimated at API prices, not counting thinking"      # thinking bills as output and is not counted
RECEIPT_COVERS = "one clean run: each stage asked once, and the per-shop stages only for the shops read"
MEASURED_LABEL = "this run at API prices, thinking included"   # the API's own token counts, thinking billed as output
MEASURED_COVERS = "every call this run made to the API, retries included"
PER_SUBJECT_STAGES = {"tagging", "menu"}     # stages asked once per shop: the usage log names the shop as the subject
usage_log: list[dict] = []     # one entry per call: {stage, model, effort, input_tokens, output_tokens, estimated, cached}
_pending: list[dict] = []      # handoff requests waiting for an answer


class HandoffPending(Exception):
    """A handoff request was written and has no valid answer yet. Not an error: answer it and run again."""

    def __init__(self, stage: str, request_path: str, rejected: int = 0):
        self.stage, self.request_path, self.rejected = stage, request_path, rejected
        super().__init__(f"waiting for an answer to {os.path.basename(request_path)}"
                         + (f" (an earlier answer was rejected {rejected} time(s))" if rejected else ""))


def backend() -> str:
    """"handoff" or "api". Read from the environment on every call."""
    return "handoff" if (os.getenv(BACKEND_VAR) or "").strip().lower() == "handoff" else "api"


def handoff_dir() -> str:
    return os.getenv(HANDOFF_DIR_VAR) or HANDOFF_DIR


def pending() -> list[dict]:
    with _lock:
        return [dict(p) for p in _pending]


def clear_pending() -> None:
    with _lock:
        _pending.clear()


def estimate_tokens(*texts: str) -> int:
    """Characters / 4, rounded up. An estimate, always labeled as one."""
    return math.ceil(sum(len(t) for t in texts) / 4)


def log_usage(stage: str, model: str, effort: str | None, input_tokens: int, output_tokens: int,
              estimated: bool, cached: bool = False, subject: str | None = None) -> None:
    with _lock:
        usage_log.append({"stage": stage, "model": model, "effort": effort, "input_tokens": int(input_tokens),
                          "output_tokens": int(output_tokens), "estimated": estimated, "cached": cached,
                          "subject": subject})


def log_estimate(stage: str, model: str, effort: str | None, system: str, prompt: str, schema: dict, answer,
                 cached: bool = False, subject: str | None = None) -> None:
    """Log a call whose tokens the API did not report (a handoff answer or a cached answer)."""
    log_usage(stage, model, effort, estimate_tokens(system, prompt, json.dumps(schema)),
              estimate_tokens(json.dumps(answer, ensure_ascii=False)), estimated=True, cached=cached, subject=subject)


def clean_run(log: list[dict], subjects: set[str] | None = None) -> list[dict]:
    """The calls one clean run makes, out of everything a run's log holds: one ask per stage (per shop for a
    per-shop stage), where the last ask counts, so a retry or an earlier draft is left out; and, when subjects
    is given, per-shop calls only for those shops. A per-shop call the log does not name a shop for is kept."""
    last: dict[tuple, dict] = {}
    for i, e in enumerate(log):
        subject = e.get("subject")
        if subject is None and e["stage"] in PER_SUBJECT_STAGES:
            last[(e["stage"], i)] = e
        elif subject is None or subjects is None or subject in subjects:
            last[(e["stage"], subject)] = e
    return list(last.values())


def measured(log: list[dict]) -> bool:
    """True when the API reported the tokens of every call that reached it: a run on the API backend. Its
    output tokens include thinking, which bills as output. A call answered from the cache reached nothing."""
    asked = [e for e in log if not e.get("cached")]
    return bool(asked) and not any(e.get("estimated") for e in asked)


def receipt(log: list[dict], subjects: set[str] | None = None) -> dict:
    """Tokens per stage and what each stage costs at API list prices, never money spent.

    A run whose every call the API answered (measured()) gets its own receipt: every call it made, retries and
    shops that left the read set included, from the token counts the API reported, thinking included; a call
    answered from the cache cost nothing and is left out. Any other run (handed off, or estimated) gets an
    estimate of cost per run: one clean run (clean_run), where a cached or handed-off call is still priced and
    retries, earlier drafts and shops that left the read set are not in it."""
    rows: dict[tuple, dict] = {}
    asked = len(log)
    whole = measured(log)
    log = [e for e in log if not e.get("cached")] if whole else clean_run(log, subjects)
    for e in log:
        r = rows.setdefault((e["stage"], e["model"]), {"stage": e["stage"], "model": e["model"], "calls": 0,
                                                       "input_tokens": 0, "output_tokens": 0, "estimated": False})
        r["calls"] += 1
        r["input_tokens"] += e["input_tokens"]
        r["output_tokens"] += e["output_tokens"]
        r["estimated"] = r["estimated"] or bool(e.get("estimated"))
    out = []
    for r in rows.values():
        price = PRICES.get(r["model"])
        cost = None if price is None else round((r["input_tokens"] * price[0] + r["output_tokens"] * price[1]) / 1e6, 4)
        out.append({**r, "price_per_million": None if price is None else {"input": price[0], "output": price[1]},
                    "cost_usd": cost})
    known = [r["cost_usd"] for r in out if r["cost_usd"] is not None]
    return {"label": MEASURED_LABEL if whole else RECEIPT_LABEL, "covers": MEASURED_COVERS if whole else RECEIPT_COVERS,
            "measured": whole, "calls": len(log), "calls_left_out": asked - len(log),
            "tokens_estimated": any(r["estimated"] for r in out),
            "token_rule": "characters / 4 where the API did not report tokens",
            "stages": out, "input_tokens": sum(r["input_tokens"] for r in out),
            "output_tokens": sum(r["output_tokens"] for r in out), "total_usd": round(sum(known), 4)}


# ---------- schema check (the subset of JSON Schema the engine's schemas use) ----------

_TYPES = {"string": str, "boolean": bool, "object": dict, "array": list, "null": type(None)}


def _is_type(value, name: str) -> bool:
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if name == "integer":
        return (isinstance(value, int) and not isinstance(value, bool)) or (isinstance(value, float) and value.is_integer())
    return isinstance(value, _TYPES.get(name, ()))


def schema_errors(value, schema: dict, path: str = "$") -> list[str]:
    """Every way value breaks schema. Covers type, enum, const, properties, required, additionalProperties,
    items, minItems, maxItems and anyOf: what the engine's schemas use. Empty list = valid."""
    if "anyOf" in schema:
        tries = [schema_errors(value, s, path) for s in schema["anyOf"]]
        return [] if any(not t for t in tries) else [f"{path}: matches none of the allowed shapes ({min(tries, key=len)[0]})"]
    errors = []
    kinds = schema.get("type")
    if kinds is not None:
        kinds = kinds if isinstance(kinds, list) else [kinds]
        if not any(_is_type(value, k) for k in kinds):
            return [f"{path}: expected {' or '.join(kinds)}, got {type(value).__name__}"]
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} is not one of {schema['enum'][:12]}")
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: must be {schema['const']!r}")
    if isinstance(value, dict):
        props = schema.get("properties") or {}
        for key in schema.get("required") or []:
            if key not in value:
                errors.append(f"{path}: missing {key!r}")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}: unexpected key {key!r}")
        for key, sub in props.items():
            if key in value:
                errors += schema_errors(value[key], sub, f"{path}.{key}")
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: needs at least {schema['minItems']} items, has {len(value)}")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: allows at most {schema['maxItems']} items, has {len(value)}")
        if isinstance(schema.get("items"), dict):
            for i, item in enumerate(value):
                errors += schema_errors(item, schema["items"], f"{path}[{i}]")
    return errors


# ---------- handoff backend ----------

def request_hash(model: str, effort: str, system: str, prompt: str, schema: dict) -> str:
    """Stable id of a request: the same model, effort, system, prompt and schema always give the same hash."""
    blob = json.dumps({"model": model, "effort": effort, "system": system, "prompt": prompt, "schema": schema},
                      sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def handoff_paths(stage: str, model: str, effort: str, system: str, prompt: str, schema: dict) -> tuple[str, str]:
    """(request file, answer file) for a request."""
    name = re.sub(r"[^a-z0-9_]+", "-", stage.lower()).strip("-") or "call"
    base = os.path.join(handoff_dir(), f"{name}-{request_hash(model, effort, system, prompt, schema)}")
    return base + ".request.json", base + ".answer.json"


def _write_json(path: str, obj) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _handoff(stage: str, system: str, prompt: str, schema: dict, model: str, effort: str, max_tokens: int,
             subject: str | None = None) -> dict:
    req_path, ans_path = handoff_paths(stage, model, effort, system, prompt, schema)
    rejected: list[dict] = []
    if os.path.exists(req_path):
        try:
            with open(req_path, encoding="utf-8") as f:
                rejected = list(json.load(f).get("rejected") or [])
        except (OSError, ValueError):
            rejected = []
    if os.path.exists(ans_path):
        try:
            with open(ans_path, encoding="utf-8-sig") as f:
                answer = json.load(f)
            errors = schema_errors(answer, schema)
        except ValueError as e:
            answer, errors = None, [f"the answer file is not valid JSON: {e}"]
        if not errors:
            log_estimate(stage, model, effort, f"Today's date is {today()}.\n\n{system}", prompt, schema, answer, subject=subject)
            return answer
        os.replace(ans_path, ans_path[:-len(".answer.json")] + f".rejected-{len(rejected) + 1}.json")
        rejected.append({"errors": errors[:30]})
        log.warning("handoff answer for %s rejected: %s", stage, "; ".join(errors[:3]))
    _write_json(req_path, {
        "handoff": 1, "stage": stage, "hash": request_hash(model, effort, system, prompt, schema), "model": model,
        "effort": effort, "max_tokens": max_tokens, "how_to_answer": HOW_TO_ANSWER,
        "answer_file": os.path.basename(ans_path), "rejected": rejected,
        "system": f"Today's date is {today()}.\n\n{system}", "prompt": prompt, "schema": schema})
    with _lock:
        if not any(p["request"] == req_path for p in _pending):
            _pending.append({"stage": stage, "model": model, "effort": effort, "request": req_path,
                             "answer": ans_path, "rejected": len(rejected)})
    raise HandoffPending(stage, req_path, len(rejected))


def default_model() -> str:
    return (os.getenv("CLAUDE_MODEL") or "").strip() or MODEL


def default_effort() -> str:
    return (os.getenv("CLAUDE_EFFORT") or "").strip() or EFFORT


def _new_client(api_key: str):
    """The one place an Anthropic client is made. Tests and the API's fake mode replace it."""
    return anthropic.Anthropic(api_key=api_key, timeout=600, max_retries=2)


def _reset() -> None:
    global _client
    with _lock:
        _client = None


keys.on_change(_reset)


def client() -> anthropic.Anthropic:
    """The run's Anthropic client, shared by its threads. Raises offline.OfflineError when the offline guard is
    on or the run has no Anthropic key."""
    global _client
    offline.guard("Anthropic")
    with _lock:
        if _client is None:
            _client = _new_client(keys.current().anthropic)
        return _client


def refusal(e: Exception) -> keys.KeyProblem | None:
    """What an Anthropic error means for the key, or None when it is some other failure."""
    msg = str(getattr(e, "message", "") or e).lower()
    if isinstance(e, (anthropic.AuthenticationError, anthropic.PermissionDeniedError)):
        return keys.KeyProblem("Anthropic", "invalid_key")
    if isinstance(e, anthropic.RateLimitError):
        return keys.KeyProblem("Anthropic", "rate_limited")
    if isinstance(e, anthropic.BadRequestError) and ("credit balance" in msg or "billing" in msg):
        return keys.KeyProblem("Anthropic", "out_of_credits")
    return None


def today() -> str:
    return date.today().isoformat()


def fallbacks_on() -> bool:
    return _use_fallbacks


def create(**kw):
    """messages.create with server-side refusal fallbacks.

    Drops to plain client.messages.create for the rest of the process if the SDK
    or the API rejects the betas/fallbacks arguments.
    """
    global _use_fallbacks
    if _use_fallbacks:
        try:
            return client().beta.messages.create(betas=[FALLBACK_BETA], fallbacks="default", **kw)
        except TypeError as e:
            log.warning("fallbacks unsupported by SDK (%s); using plain create", e)
            _use_fallbacks = False
        except anthropic.BadRequestError as e:
            msg = str(e).lower()
            if "fallback" not in msg and "beta" not in msg:
                raise
            log.warning("fallbacks rejected by API; using plain create")
            _use_fallbacks = False
    return client().messages.create(**kw)


def _track(resp, stage: str = "call", effort: str | None = None, subject: str | None = None) -> None:
    u = getattr(resp, "usage", None)
    log_usage(stage, getattr(resp, "model", None) or "unknown", effort, getattr(u, "input_tokens", 0) or 0,
              getattr(u, "output_tokens", 0) or 0, estimated=False, subject=subject)
    with _lock:
        m = stats_by_model.setdefault(getattr(resp, "model", None) or "unknown",
                                      {"calls": 0, "input_tokens": 0, "output_tokens": 0})
        stats["calls"] += 1
        m["calls"] += 1
        if u:
            for k in ("input_tokens", "output_tokens"):
                n = getattr(u, k, 0) or 0
                stats[k] += n
                m[k] += n


def parse_json(text: str):
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        return json.loads(text[start:end + 1])
    raise ValueError(f"No JSON in model output: {text[:200]!r}")


def json_call(
    system: str,
    prompt: str,
    schema: dict,
    *,
    model: str | None = None,
    effort: str | None = None,
    max_tokens: int = 12000,
    stage: str = "call",
    subject: str | None = None,
) -> dict:
    """One Claude call that returns a dict matching `schema` (structured outputs).

    Falls back to prompt-only JSON if the API rejects the schema. With BLOCKSCOUT_LLM=handoff nothing is
    called: the request is answered through a file (see the module docstring) and HandoffPending is raised
    until a valid answer is there. stage names the call in the usage log and in the handoff file name;
    subject names the shop a per-shop call is about, for the cost receipt (it is not part of the request).
    """
    model = model or default_model()
    effort = effort or default_effort()
    if backend() == "handoff":
        return _handoff(stage, system, prompt, schema, model, effort, max_tokens, subject)
    try:
        return _api_call(system, prompt, schema, model, effort, max_tokens, stage, subject)
    except anthropic.APIError as e:
        problem = refusal(e)
        if problem:
            raise problem from None
        raise


def _api_call(system: str, prompt: str, schema: dict, model: str, effort: str, max_tokens: int, stage: str,
              subject: str | None) -> dict:
    sys_full = f"Today's date is {today()}.\n\n{system}"
    msgs = [{"role": "user", "content": prompt}]
    try:
        resp = create(
            model=model,
            max_tokens=max_tokens,
            system=sys_full,
            messages=msgs,
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        )
    except anthropic.BadRequestError as e:
        if "schema" not in str(e).lower() and "format" not in str(e).lower():
            raise
        log.warning("structured output rejected (%s); retrying with prompt-only JSON", str(e)[:200])
        resp = create(
            model=model,
            max_tokens=max_tokens,
            system=sys_full
            + "\n\nRespond with ONLY a JSON object (no prose, no code fences) matching this JSON Schema:\n"
            + json.dumps(schema),
            messages=msgs,
            output_config={"effort": effort},
        )
    _track(resp, stage, effort, subject)
    if resp.stop_reason == "refusal":
        raise RuntimeError(f"Claude refused: {getattr(resp, 'stop_details', None)}")
    if resp.stop_reason == "max_tokens":
        log.warning("hit max_tokens=%s; JSON may be truncated", max_tokens)
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    return parse_json(text)


_json_call = json_call


if __name__ == "__main__":
    keys.load_local_env()
    keys.activate(keys.Keys.from_env()).__enter__()
    out = json_call(
        "You answer in JSON.",
        "Say hello and give the capital of Washington state.",
        {
            "type": "object",
            "properties": {"hello": {"type": "string"}, "capital": {"type": "string"}},
            "required": ["hello", "capital"],
            "additionalProperties": False,
        },
    )
    print(out, "| fallbacks on:", _use_fallbacks, "| model:", default_model(), "| effort:", default_effort())
