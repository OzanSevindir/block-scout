"""Smoke test: one tiny call to Claude, Tavily and SerpApi. Prints OK or FAIL per service.

Uncached on purpose: it checks live connectivity and keys.
"""
from __future__ import annotations

import logging
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"), override=True)

import keys  # noqa: E402
import llm  # noqa: E402
import offline  # noqa: E402
import tavily_tools  # noqa: E402

keys.activate(keys.Keys.from_env()).__enter__()      # a local script: the run is the whole process

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
logging.basicConfig(level=logging.WARNING, format="  [%(name)s] %(levelname)s %(message)s")

SECRET_VARS = ("ANTHROPIC_API_KEY", "CLAUDE_API", "TAVILY_API_KEY", "Tavily_API", "SERPAPI_API_KEY")


def redact(text: str) -> str:
    """Strip any API key value from text before it is printed."""
    for var in SECRET_VARS:
        val = (os.getenv(var) or "").strip()
        if len(val) > 6:
            text = text.replace(val, "***")
    return text


def check_claude() -> list[str]:
    resp = llm.create(
        model=llm.MODEL,
        max_tokens=2000,
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": "Reply with one short sentence confirming you are online."}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError(f"refusal: {getattr(resp, 'stop_details', None)}")
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
    if not text:
        raise RuntimeError(f"empty reply (stop_reason={resp.stop_reason})")
    path = "beta.messages.create + fallbacks" if llm.fallbacks_on() else "plain messages.create"
    return [f"model={resp.model}  via {path}", f'reply: "{text}"']


def check_tavily() -> list[str]:
    # Call the client directly (tavily_tools.search swallows errors).
    results = tavily_tools.tavily().search("boba University District Seattle", max_results=3).get("results") or []
    if not results:
        raise RuntimeError("no results")
    return [f"{i}. {r.get('title')}  ({r.get('url')})" for i, r in enumerate(results[:3], 1)]


def check_serpapi() -> list[str]:
    key = os.getenv("SERPAPI_API_KEY")
    if not key:
        raise RuntimeError("SERPAPI_API_KEY not set")
    offline.guard("SerpApi")
    r = requests.get(
        "https://serpapi.com/search.json",
        params={
            "engine": "google_maps",
            "type": "search",
            "q": "bubble tea in University District, Seattle, WA",
            "api_key": key,
        },
        timeout=60,
    )
    try:
        data = r.json()
    except ValueError:
        r.raise_for_status()
        raise
    if data.get("error"):
        raise RuntimeError(data["error"])
    places = data.get("local_results") or ([data["place_results"]] if data.get("place_results") else [])
    if not places:
        raise RuntimeError("no places returned")
    return [
        f"{i}. {p.get('title')}  |  rating {p.get('rating')}  |  {p.get('reviews')} reviews"
        for i, p in enumerate(places[:3], 1)
    ]


CHECKS = [
    ("Claude (llm.create)", check_claude),
    ("Tavily Search", check_tavily),
    ("Google Maps (SerpApi)", check_serpapi),
]


def run(fn):
    try:
        return True, fn()
    except Exception as e:  # report every failure, keep going
        return False, [f"{type(e).__name__}: {e}"]


def main() -> int:
    with ThreadPoolExecutor(max_workers=len(CHECKS)) as pool:
        futures = [pool.submit(run, fn) for _, fn in CHECKS]
        results = [f.result() for f in futures]
    failed = 0
    for (name, _), (ok, lines) in zip(CHECKS, results):
        print(f"{'OK  ' if ok else 'FAIL'}  {name}")
        for line in lines:
            print(f"      {redact(str(line))}")
        failed += not ok
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
