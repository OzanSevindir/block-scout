"""SerpApi client: 24 h cache in cache/serpapi/{sha1 of params}.json, credit guard, per-run counters.

SERPAPI_MODE: "live" (default) or "cache_only" (never calls SerpApi; serves cached copies of any age).
Keys: the key is the run's (keys.activate); nothing here reads one from the environment.
Offline guard (offline.py): a search that would go live raises offline.OfflineError instead; fresh cache still serves.
Credit guard (live mode): the free Account API is read once per run. A live search is skipped, and an
older cached copy used instead (else SerpApiUnavailable), when the account's searches this hour reach its
hourly limit (MAX_HOUR_SEARCHES when the account does not say), when fewer than the run's floor are left this
month, or when this run already made its cap of live searches (start_run sets both; place lookups have their
own cap of 22, in enrich.py).
A refusal (an invalid key, an account out of searches, the hourly limit) raises keys.KeyProblem: the run stops.
"""
from __future__ import annotations

import json
import logging
import os
import threading

import requests

import cache
import keys
import offline

SEARCH_URL = "https://serpapi.com/search.json"
ACCOUNT_URL = "https://serpapi.com/account.json"
NAMESPACE = "serpapi"
MAX_CALLS_PER_RUN = 60
MAX_HOUR_SEARCHES = 50      # the free plan's hourly limit, used when the account does not give its own
MIN_PLAN_LEFT = 20
# the free account endpoint's fields we read; everything else it returns (the key, the email) is never kept
ACCOUNT_FIELDS = ("plan_searches_left", "total_searches_left", "this_hour_searches", "account_rate_limit_per_hour",
                  "searches_per_month", "this_month_usage")

log = logging.getLogger("serpapi")
_lock = threading.Lock()
_run = {"live": 0, "cached": 0, "skipped": 0}
_limits = {"cap": None, "min_left": None}     # this run's cap and floor; None: the module defaults
_account: dict | None = None  # snapshot from the Account API
_account_read = False


class SerpApiUnavailable(RuntimeError):
    """No live call allowed (cache_only mode or credit guard) and nothing cached."""


def _http_get(url: str, params: dict, timeout: float):
    """The one place a request leaves for SerpApi. Tests and the API's fake mode replace it."""
    return requests.get(url, params=params, timeout=timeout)


def mode() -> str:
    m = (os.getenv("SERPAPI_MODE") or "live").strip().lower()
    return m if m in ("live", "cache_only") else "live"


def _api_key() -> str:
    return keys.current().serpapi or ""


def scrub(text: str) -> str:
    return keys.scrub(text)


def _reset() -> None:
    """New keys mean a new account: read it again on the next live call."""
    global _account, _account_read
    with _lock:
        _account, _account_read = None, False


keys.on_change(_reset)


def start_run(cap: int | None = None, min_left: int | None = None) -> None:
    """Reset per-run counters and re-read the Account API on the next live call (e.g. per UI run).
    cap: at most this many live searches this run (MAX_CALLS_PER_RUN when None). min_left: stop going live
    when fewer than this many searches are left this month (MIN_PLAN_LEFT when None; a live API run whose
    plan the account was checked against first passes 0)."""
    global _account, _account_read
    with _lock:
        _run.update(live=0, cached=0, skipped=0)
        _limits.update(cap=cap, min_left=min_left)
        _account, _account_read = None, False


def run_cap() -> int:
    return MAX_CALLS_PER_RUN if _limits["cap"] is None else min(MAX_CALLS_PER_RUN, _limits["cap"])


def _refusal(status: int | None, message: str) -> keys.KeyProblem | None:
    """What a SerpApi error means for the key, or None when it is some other failure."""
    m = (message or "").lower()
    if status == 401 or "invalid api key" in m or "api key" in m and ("invalid" in m or "missing" in m):
        return keys.KeyProblem("SerpApi", "invalid_key")
    if "run out of searches" in m or "out of searches" in m or "plan searches" in m and "exceeded" in m:
        return keys.KeyProblem("SerpApi", "out_of_credits")
    if status == 429 or "hourly" in m or "rate limit" in m or "too many requests" in m:
        return keys.KeyProblem("SerpApi", "rate_limited")
    return None


def account() -> dict:
    """The free Account API, read for the run's key: only ACCOUNT_FIELDS are kept. Raises keys.KeyProblem when
    the key is refused, RuntimeError when SerpApi cannot be reached, offline.OfflineError when offline."""
    offline.guard("SerpApi")
    try:
        r = _http_get(ACCOUNT_URL, {"api_key": _api_key()}, 20)
    except requests.RequestException as e:
        raise RuntimeError(scrub(f"SerpApi account check failed: {e}")) from None
    try:
        d = r.json()
    except ValueError:
        d = {}
    if r.status_code >= 400 or d.get("error"):
        problem = _refusal(r.status_code, str(d.get("error") or ""))
        if problem:
            raise problem
        raise RuntimeError(f"SerpApi account check failed: HTTP {r.status_code}")
    return {k: d.get(k) for k in ACCOUNT_FIELDS}


def _read_account_locked() -> None:
    global _account, _account_read
    if _account_read:
        return
    offline.guard("SerpApi")
    _account_read = True
    try:
        d = account()
        _account = {**d, "live_at_read": _run["live"]}
    except keys.KeyProblem:
        raise
    except Exception as e:  # noqa: BLE001 - an unreadable account leaves only the per-run cap
        log.warning("SerpApi account check failed (%s); guarding on the per-run cap only", scrub(str(e)))
        _account = None


def _usage_locked() -> dict:
    """Account snapshot adjusted for live searches made since it was read."""
    left = hour = None
    limit = MAX_HOUR_SEARCHES
    if _account:
        since = _run["live"] - _account["live_at_read"]
        if _account.get("plan_searches_left") is not None:
            left = _account["plan_searches_left"] - since
        if _account.get("this_hour_searches") is not None:
            hour = _account["this_hour_searches"] + since
        if _account.get("account_rate_limit_per_hour"):
            limit = _account["account_rate_limit_per_hour"]
    return {"plan_searches_left": left, "this_hour_searches": hour, "hour_limit": limit}


def _reserve_live_locked() -> str | None:
    """Claim one live search for this run, or return why it is not allowed."""
    cap = run_cap()
    if _run["live"] >= cap:
        return f"run cap reached ({cap} live searches this run)"
    _read_account_locked()
    u = _usage_locked()
    if u["this_hour_searches"] is not None and u["this_hour_searches"] >= u["hour_limit"]:
        return f"{u['this_hour_searches']} searches this hour (limit {u['hour_limit']})"
    floor = MIN_PLAN_LEFT if _limits["min_left"] is None else _limits["min_left"]
    if u["plan_searches_left"] is not None and u["plan_searches_left"] < max(floor, 1):
        return f"only {u['plan_searches_left']} plan searches left (floor {floor})"
    _run["live"] += 1
    return None


def _count(kind: str) -> None:
    with _lock:
        _run[kind] += 1


def _get(params: dict) -> dict:
    offline.guard("SerpApi")
    try:
        r = _http_get(SEARCH_URL, {**params, "api_key": _api_key()}, 90)
    except requests.RequestException as e:
        raise RuntimeError(scrub(f"SerpApi request failed: {e}")) from None
    try:
        data = r.json()
    except ValueError:
        problem = _refusal(r.status_code, "")
        if problem:
            raise problem from None
        raise RuntimeError(f"SerpApi HTTP {r.status_code}: non-JSON response") from None
    if data.get("error"):
        problem = _refusal(r.status_code, str(data["error"]))
        if problem:
            raise problem
        raise RuntimeError(scrub(f"SerpApi error: {data['error']}"))
    return data


_last = threading.local()


def last_was_cached() -> bool:
    """Whether this thread's last search() was served from the cache (a saved answer, not a fresh one)."""
    return bool(getattr(_last, "cached", False))


def search(params: dict, refresh: bool = False, ttl: float = cache.DAY, keep=None) -> dict:
    """One SerpApi search, cached by sha1 of params (api_key never part of the key or the file).
    ttl: how long a cached copy counts as fresh (24 h by default).
    keep: a function that trims the response to what may be stored. With it, only the trimmed copy is cached
    and returned, so text we must never keep (reviews, photos) is dropped before anything is written."""
    params = {k: v for k, v in params.items() if k != "api_key"}
    key = cache.key_of(params)
    live_mode = mode() == "live"
    _last.cached = False
    if not refresh or not live_mode:
        data = cache.read(NAMESPACE, key, ttl=ttl if live_mode else None)
        if data is not None:
            _count("cached")
            _last.cached = True
            return data
    if not live_mode:
        _count("skipped")
        raise SerpApiUnavailable(f"SERPAPI_MODE=cache_only and no cached {params.get('engine')} response")
    offline.guard("SerpApi")  # nothing fresh in the cache and the next step is the network
    with _lock:
        reason = _reserve_live_locked()
    if reason:
        _count("skipped")
        stale = cache.read(NAMESPACE, key, ttl=None)
        if stale is not None:
            log.warning("SerpApi live call skipped (%s); using older cached copy", reason)
            _count("cached")
            _last.cached = True
            return stale
        raise SerpApiUnavailable(f"SerpApi live call skipped: {reason}")
    data = _get(params)
    if keep is not None:
        data = keep(data)
    data = json.loads(scrub(json.dumps(data, ensure_ascii=False)))
    cache.write(NAMESPACE, key, data)
    return data


def serpapi_usage() -> dict:
    """{plan_searches_left, this_hour_searches} for the UI, plus mode and this run's counters.

    Values are None when unknown (cache_only mode and the offline guard never call SerpApi, not even the
    Account API).
    """
    with _lock:
        if mode() == "live" and not offline.is_offline() and keys.current().has("SerpApi"):
            _read_account_locked()
        u = _usage_locked()
        return {"plan_searches_left": u["plan_searches_left"], "this_hour_searches": u["this_hour_searches"],
                "mode": mode(), "offline": offline.is_offline(), "calls_this_run": _run["live"], "cached_this_run": _run["cached"],
                "skipped_this_run": _run["skipped"]}


def run_counts() -> dict:
    """This run's counters: {"live", "cached", "skipped"}."""
    with _lock:
        return dict(_run)


def run_summary() -> str:
    with _lock:
        msg = f"SerpApi calls this run: {_run['live']} (cached: {_run['cached']})"
        if _run["skipped"]:
            msg += f", skipped by guard/mode: {_run['skipped']}"
    log.info(msg)
    return msg
