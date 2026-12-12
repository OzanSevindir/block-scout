"""Tavily wrappers. tavily() returns the shared client; search()/extract() never raise."""
from __future__ import annotations

import logging
import os
import threading

from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"), override=True)

log = logging.getLogger("tavily")
_client: TavilyClient | None = None
_lock = threading.Lock()


def tavily() -> TavilyClient:
    """Shared, thread-safe Tavily client."""
    global _client
    with _lock:
        if _client is None:
            key = os.getenv("TAVILY_API_KEY") or os.getenv("Tavily_API")
            _client = TavilyClient(api_key=key)
        return _client


def search(query: str, **kw) -> list[dict]:
    """Tavily search results, or [] on any error."""
    try:
        return tavily().search(query, **kw).get("results", []) or []
    except Exception as e:
        log.warning("search failed %r: %s", query, e)
        return []


def extract(urls: list[str] | str, **kw) -> list[dict]:
    """Tavily extract results, or [] on any error."""
    try:
        return tavily().extract(urls, **kw).get("results", []) or []
    except Exception as e:
        log.warning("extract failed %r: %s", urls, e)
        return []


if __name__ == "__main__":
    for r in search("bubble tea University District Seattle", max_results=3):
        print(r["title"], "|", r["url"])
