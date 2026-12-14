"""SerpApi client: 24 h cache in cache/serpapi/{sha1 of params}.json, credit guard, per-run counters.

SERPAPI_MODE in .env: "live" (default) or "cache_only" (never calls SerpApi; serves cached copies of any age).
Offline guard (offline.py): a search that would go live raises offline.OfflineError instead; fresh cache still serves.
Credit guard (live mode): the free Account API is read once per run. A live search is skipped, and an
older cached copy used instead (else SerpApiUnavailable), when this_hour_searches >= 40,
plan_searches_left < 20, or this run already made 45 live searches (place lookups have their own cap of 22,
in enrich.py).
"""
from __future__ import annotations

import json
import logging
import os
import threading

import requests
from dotenv import load_dotenv

import cache
import offline

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"), override=True)

SEARCH_URL = "https://serpapi.com/search.json"
ACCOUNT_URL = "https://serpapi.com/account.json"
NAMESPACE = "serpapi"
MAX_CALLS_PER_RUN = 60
MAX_HOUR_SEARCHES = 50      # the free plan's hourly limit
MIN_PLAN_LEFT = 20

log = logging.getLogger("serpapi")
_lock = threading.Lock()
_run = {"live": 0, "cached": 0, "skipped": 0}
_account: dict | None = None  # snapshot from the Account API
_account_read = False


class SerpApiUnavailable(RuntimeError):
    """No live call allowed (cache_only mode or credit guard) and nothing cached."""


def mode() -> str:
    m = (os.getenv("SERPAPI_MODE") or "live").strip().lower()
    return m if m in ("live", "cache_only") else "live"


def _api_key() -> str:
    return (os.getenv("SERPAPI_API_KEY") or "").strip()


def scrub(text: str) -> str:
    k = _api_key()
    return text.replace(k, "***") if len(k) > 6 else text


def start_run() -> None:
    """Reset per-run counters and re-read the Account API on the next live call (e.g. per UI run)."""
    global _account, _account_read
    with _lock:
        _run.update(live=0, cached=0, skipped=0)
        _account, _account_read = None, False


def _read_account_locked() -> None:
    global _account, _account_read
    if _account_read:
        return
    offline.guard("SerpApi")
    _account_read = True
    try:
        r = requests.get(ACCOUNT_URL, params={"api_key": _api_key()}, timeout=20)
        r.raise_for_status()
        d = r.json()
        _account = {
            "plan_searches_left": d.get("plan_searches_left"),
            "this_hour_searches": d.get("this_hour_searches"),
            "live_at_read": _run["live"],
        }
    except Exception as e:
        log.warning("SerpApi account check failed (%s); guarding on the per-run cap only", scrub(str(e)))
        _account = None


def _usage_locked() -> dict:
    """Account snapshot adjusted for live searches made since it was read."""
    left = hour = None
    if _account:
        since = _run["live"] - _account["live_at_read"]
        if _account["plan_searches_left"] is not None:
            left = _account["plan_searches_left"] - since
        if _account["this_hour_searches"] is not None:
            hour = _account["this_hour_searches"] + since
    return {"plan_searches_left": left, "this_hour_searches": hour}


def _reserve_live_locked() -> str | None:
    """Claim one live search for this run, or return why it is not allowed."""
    if _run["live"] >= MAX_CALLS_PER_RUN:
        return f"run cap reached ({MAX_CALLS_PER_RUN} live searches this run)"
    _read_account_locked()
    u = _usage_locked()
    if u["this_hour_searches"] is not None and u["this_hour_searches"] >= MAX_HOUR_SEARCHES:
        return f"{u['this_hour_searches']} searches this hour (limit {MAX_HOUR_SEARCHES})"
    if u["plan_searches_left"] is not None and u["plan_searches_left"] < MIN_PLAN_LEFT:
        return f"only {u['plan_searches_left']} plan searches left (floor {MIN_PLAN_LEFT})"
    _run["live"] += 1
    return None


def _count(kind: str) -> None:
    with _lock:
        _run[kind] += 1


def _get(params: dict) -> dict:
    offline.guard("SerpApi")
    try:
        r = requests.get(SEARCH_URL, params={**params, "api_key": _api_key()}, timeout=90)
    except requests.RequestException as e:
        raise RuntimeError(scrub(f"SerpApi request failed: {e}")) from None
    try:
        data = r.json()
    except ValueError:
        raise RuntimeError(f"SerpApi HTTP {r.status_code}: non-JSON response") from None
    if data.get("error"):
        raise RuntimeError(f"SerpApi error: {data['error']}")
    return data


def search(params: dict, refresh: bool = False, ttl: float = cache.DAY, keep=None) -> dict:
    """One SerpApi search, cached by sha1 of params (api_key never part of the key or the file).
    ttl: how long a cached copy counts as fresh (24 h by default).
    keep: a function that trims the response to what may be stored. With it, only the trimmed copy is cached
    and returned, so text we must never keep (reviews, photos) is dropped before anything is written."""
    params = {k: v for k, v in params.items() if k != "api_key"}
    key = cache.key_of(params)
    live_mode = mode() == "live"
    if not refresh or not live_mode:
        data = cache.read(NAMESPACE, key, ttl=ttl if live_mode else None)
        if data is not None:
            _count("cached")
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
        if mode() == "live" and not offline.is_offline():
            _read_account_locked()
        u = _usage_locked()
        return {**u, "mode": mode(), "offline": offline.is_offline(), "calls_this_run": _run["live"], "cached_this_run": _run["cached"],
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
