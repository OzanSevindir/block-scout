"""Test keys: the cheapest check for each service, made with the keys the request carries, in parallel.

  - Anthropic: list one model. Free.
  - Tavily: the usage endpoint. Free. When it cannot be reached nothing else is tried, so nothing is spent; the
    result says the key was not checked and the run will tell.
  - SerpApi: the account endpoint. Free. It also says how many searches are left this month and this hour,
    which is set against what a live report needs.
The keys are passed to each check and dropped with it: nothing is activated for the server as a whole, nothing
is logged, and no answer repeats a key.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import requests

import budget
import keys as keyring
import llm
import serp

TAVILY_USAGE_URL = "https://api.tavily.com/usage"
NAMES = {"Anthropic": "anthropic", "Tavily": "tavily", "SerpApi": "serpapi"}


def _http_get(url: str, params: dict, headers: dict, timeout: float):
    """The one place a key check leaves the server (Tavily usage, SerpApi account). Fakes replace it."""
    return requests.get(url, params=params, headers=headers, timeout=timeout)


def _refused(problem: keyring.KeyProblem) -> dict:
    words = {"invalid_key": "did not accept the key", "out_of_credits": "says the account is out of credits",
             "rate_limited": "is limiting this key right now"}
    return {"ok": False, "code": problem.kind, "message": f"{problem.service} {words[problem.kind]}."}


def _missing(service: str) -> dict:
    return {"ok": False, "code": "missing_key", "message": f"Add your {service} key."}


def _unreachable(service: str) -> dict:
    return {"ok": None, "code": "unchecked", "message": f"{service} could not be reached to check the key. The run will tell you if it is refused."}


def check_anthropic(key: str | None) -> dict:
    if not key:
        return _missing("Anthropic")
    try:
        llm._new_client(key).models.list(limit=1)
    except Exception as e:  # noqa: BLE001 - an error is a refusal or an outage, never shown as is
        problem = llm.refusal(e)
        return _refused(problem) if problem else _unreachable("Anthropic")
    return {"ok": True, "code": "ok", "message": "Anthropic accepted the key."}


def check_tavily(key: str | None) -> dict:
    if not key:
        return _missing("Tavily")
    try:
        r = _http_get(TAVILY_USAGE_URL, {}, {"Authorization": f"Bearer {key}"}, 15)
    except requests.RequestException:
        return _unreachable("Tavily")
    if r.status_code in (401, 403):
        return _refused(keyring.KeyProblem("Tavily", "invalid_key"))
    if r.status_code == 429:
        return _refused(keyring.KeyProblem("Tavily", "rate_limited"))
    if r.status_code != 200:
        return _unreachable("Tavily")
    try:
        usage = (r.json() or {}).get("key") or {}
    except ValueError:
        usage = {}
    used, limit = usage.get("usage"), usage.get("limit")
    if isinstance(used, (int, float)) and isinstance(limit, (int, float)):
        left = max(0, int(limit - used))
        return {"ok": left > 0, "code": "ok" if left > 0 else "out_of_credits", "credits_left": left,
                "message": f"Tavily accepted the key: {left:,} credits left." if left > 0 else "Tavily says the key has no credits left."}
    return {"ok": True, "code": "ok", "message": "Tavily accepted the key."}


def check_serpapi(key: str | None, plan: dict | None = None) -> dict:
    if not key:
        return _missing("SerpApi")
    try:
        r = _http_get(serp.ACCOUNT_URL, {"api_key": key}, {}, 20)
    except requests.RequestException:
        return _unreachable("SerpApi")
    try:
        d = r.json() or {}
    except ValueError:
        d = {}
    if r.status_code >= 400 or d.get("error"):
        problem = serp._refusal(r.status_code, str(d.get("error") or ""))
        return _refused(problem) if problem else _unreachable("SerpApi")
    account = {k: d.get(k) for k in serp.ACCOUNT_FIELDS}
    plan = plan or budget.plan_for_account(account)
    month, hour, limit = budget._left(account)
    short = budget.check_account(account, plan)
    parts = [f"{month:,} searches left this month" if month is not None else None,
             f"{hour} of {limit} left this hour" if hour is not None else None]
    said = "; ".join(p for p in parts if p)
    return {"ok": short is None, "code": short["code"] if short else "ok", "searches_left_month": month,
            "searches_left_hour": hour, "hour_limit": limit, "report_needs": plan["total"],
            "message": short["message"] if short else f"SerpApi accepted the key{': ' + said if said else ''}."}


def check_all(run_keys: keyring.Keys) -> dict:
    """{"anthropic": {...}, "tavily": {...}, "serpapi": {...}}, each {ok, code, message, ...}. ok is None when a
    service could not be reached, so its key is neither passed nor failed."""
    with ThreadPoolExecutor(max_workers=3) as pool:
        a = pool.submit(check_anthropic, run_keys.anthropic)
        t = pool.submit(check_tavily, run_keys.tavily)
        s = pool.submit(check_serpapi, run_keys.serpapi)
        out = {"anthropic": a.result(), "tavily": t.result(), "serpapi": s.result()}
    return {k: {f: (keyring.scrub(v, run_keys) if isinstance(v, str) else v) for f, v in r.items()} for k, r in out.items()}

