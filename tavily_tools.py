"""Tavily wrappers. tavily() returns the run's client; search()/extract() never raise, except
offline.OfflineError when the offline guard is on (cached responses are still served) and keys.KeyProblem
when Tavily refuses the run's key.

search_cached()/extract_cached() return the raw response, cached 24 h in cache/tavily_*/, never raise for an
ordinary failure (errors come back as {"results": [], "error": ...}), and count live/cached calls and credits
per run. The key is the run's (keys.activate); nothing here reads one from the environment.
"""
from __future__ import annotations

import logging
import threading

from tavily import TavilyClient

import cache
import keys
import offline

log = logging.getLogger("tavily")
_client: TavilyClient | None = None
_lock = threading.Lock()
_run = {"live": 0, "cached": 0, "failed": 0, "credits": 0}


def _new_client(api_key: str):
    """The one place a Tavily client is made. Tests and the API's fake mode replace it."""
    return TavilyClient(api_key=api_key)


def _reset() -> None:
    global _client
    with _lock:
        _client = None


keys.on_change(_reset)


def tavily():
    """The run's Tavily client, shared by its threads. Raises offline.OfflineError when the offline guard is on
    or the run has no Tavily key."""
    global _client
    offline.guard("Tavily")
    with _lock:
        if _client is None:
            _client = _new_client(keys.current().tavily)
        return _client


def refusal(e: Exception) -> keys.KeyProblem | None:
    """What a Tavily error means for the key, or None when it is some other failure."""
    name, msg = type(e).__name__, str(e).lower()
    if name in ("InvalidAPIKeyError", "MissingAPIKeyError") or "unauthorized" in msg or "invalid api key" in msg:
        return keys.KeyProblem("Tavily", "invalid_key")
    if name == "UsageLimitExceededError" or "usage limit" in msg or "exceeds your plan" in msg or "credits" in msg and "limit" in msg:
        return keys.KeyProblem("Tavily", "out_of_credits")
    if "rate limit" in msg or "too many requests" in msg or "429" in msg:
        return keys.KeyProblem("Tavily", "rate_limited")
    if name == "ForbiddenError":
        return keys.KeyProblem("Tavily", "invalid_key")
    return None


def _failed(e: Exception, what: str) -> None:
    problem = refusal(e)
    if problem:
        raise problem from None
    log.warning("%s failed: %s", what, keys.scrub(f"{type(e).__name__}: {e}")[:300])


def search(query: str, **kw) -> list[dict]:
    """Tavily search results, or [] on any error but a refused key."""
    try:
        return tavily().search(query, **kw).get("results", []) or []
    except offline.OfflineError:
        raise
    except Exception as e:  # noqa: BLE001
        _failed(e, f"search {query!r}")
        return []


def extract(urls: list[str] | str, **kw) -> list[dict]:
    """Tavily extract results, or [] on any error but a refused key."""
    try:
        return tavily().extract(urls, **kw).get("results", []) or []
    except offline.OfflineError:
        raise
    except Exception as e:  # noqa: BLE001
        _failed(e, f"extract {urls!r}")
        return []


def _scrub(text: str) -> str:
    return keys.scrub(text)


def _cached(kind: str, args: dict, fn, refresh: bool) -> dict:
    key = cache.key_of({"kind": kind, **args})
    ns = f"tavily_{kind}"
    if not refresh:
        hit = cache.read(ns, key)
        if hit is not None:
            with _lock:
                _run["cached"] += 1
            return hit
    try:
        data = fn()
    except offline.OfflineError:
        raise
    except Exception as e:  # noqa: BLE001
        problem = refusal(e)
        if problem:
            raise problem from None
        with _lock:
            _run["failed"] += 1
        msg = _scrub(f"{type(e).__name__}: {e}")[:300]
        log.warning("tavily %s failed: %s", kind, msg)
        return {"results": [], "failed_results": [], "error": msg}
    with _lock:
        _run["live"] += 1
        _run["credits"] += (data.get("usage") or {}).get("credits") or 0
    cache.write(ns, key, data)
    return data


def search_cached(query: str, refresh: bool = False, **kw) -> dict:
    """Raw Tavily search response (cached 24 h)."""
    kw = {"include_usage": True, **kw}
    return _cached("search", {"query": query, **kw}, lambda: tavily().search(query, **kw), refresh)


def extract_cached(urls: list[str], refresh: bool = False, **kw) -> dict:
    """Raw Tavily extract response (cached 24 h)."""
    kw = {"include_usage": True, **kw}
    return _cached("extract", {"urls": list(urls), **kw}, lambda: tavily().extract(list(urls), **kw), refresh)


def start_run() -> None:
    with _lock:
        _run.update(live=0, cached=0, failed=0, credits=0)


def run_stats() -> dict:
    with _lock:
        return dict(_run)


if __name__ == "__main__":
    keys.load_local_env()
    with keys.activate(keys.Keys.from_env()):
        for r in search("bubble tea University District Seattle", max_results=3):
            print(r["title"], "|", r["url"])
