"""Claude client + structured-output JSON helper (json_call / _json_call)."""
from __future__ import annotations

import json
import logging
import os
import re
import threading
from datetime import date

import anthropic
from dotenv import load_dotenv

import offline

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"), override=True)

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
EFFORT = os.getenv("CLAUDE_EFFORT", "low")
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


def client() -> anthropic.Anthropic:
    """Shared, thread-safe Anthropic client. Raises offline.OfflineError when the offline guard is on."""
    global _client
    offline.guard("Anthropic")
    with _lock:
        if _client is None:
            key = os.getenv("ANTHROPIC_API_KEY") or os.getenv("CLAUDE_API")
            _client = anthropic.Anthropic(api_key=key, timeout=600, max_retries=2)
        return _client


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


def _track(resp) -> None:
    with _lock:
        m = stats_by_model.setdefault(getattr(resp, "model", None) or "unknown",
                                      {"calls": 0, "input_tokens": 0, "output_tokens": 0})
        stats["calls"] += 1
        m["calls"] += 1
        u = getattr(resp, "usage", None)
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
) -> dict:
    """One Claude call that returns a dict matching `schema` (structured outputs).

    Falls back to prompt-only JSON if the API rejects the schema.
    """
    model = model or MODEL
    effort = effort or EFFORT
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
    _track(resp)
    if resp.stop_reason == "refusal":
        raise RuntimeError(f"Claude refused: {getattr(resp, 'stop_details', None)}")
    if resp.stop_reason == "max_tokens":
        log.warning("hit max_tokens=%s; JSON may be truncated", max_tokens)
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    return parse_json(text)


_json_call = json_call


if __name__ == "__main__":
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
    print(out, "| fallbacks on:", _use_fallbacks, "| model:", MODEL, "| effort:", EFFORT)
