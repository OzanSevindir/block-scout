"""Tavily wrappers. tavily() returns the shared client; search()/extract() never raise, except
offline.OfflineError when the offline guard is on (cached responses are still served).

search_cached()/extract_cached() return the raw response, cached 24 h in cache/tavily_*/, never raise
(errors come back as {"results": [], "error": ...}), and count live/cached calls and credits per run.
"""
from __future__ import annotations

import logging
import os
import threading

from dotenv import load_dotenv
from tavily import TavilyClient

import cache
import offline

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"), override=True)

log = logging.getLogger("tavily")
_client: TavilyClient | None = None
_lock = threading.Lock()
_run = {"live": 0, "cached": 0, "failed": 0, "credits": 0}


def tavily() -> TavilyClient:
    """Shared, thread-safe Tavily client. Raises offline.OfflineError when the offline guard is on."""
    global _client
    offline.guard("Tavily")
    with _lock:
        if _client is None:
            key = os.getenv("TAVILY_API_KEY") or os.getenv("Tavily_API")
            _client = TavilyClient(api_key=key)
        return _client


def search(query: str, **kw) -> list[dict]:
    """Tavily search results, or [] on any error."""
    try:
        return tavily().search(query, **kw).get("results", []) or []
    except offline.OfflineError:
        raise
    except Exception as e:
        log.warning("search failed %r: %s", query, e)
        return []


def extract(urls: list[str] | str, **kw) -> list[dict]:
    """Tavily extract results, or [] on any error."""
    try:
        return tavily().extract(urls, **kw).get("results", []) or []
    except offline.OfflineError:
        raise
    except Exception as e:
        log.warning("extract failed %r: %s", urls, e)
        return []


def _scrub(text: str) -> str:
    for var in ("TAVILY_API_KEY", "Tavily_API"):
        k = (os.getenv(var) or "").strip()
        if len(k) > 6:
            text = text.replace(k, "***")
    return text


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
    except Exception as e:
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
    for r in search("bubble tea University District Seattle", max_results=3):
        print(r["title"], "|", r["url"])
