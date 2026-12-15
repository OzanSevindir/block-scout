"""Probe what SerpApi (Google Maps, Google reviews, Yelp) and Tavily return for one concept + area.

No Claude calls. Raw JSON of every call is saved under cache/probe/ and reused for 24 h
(the SerpApi account check is always live).

Usage: python probe.py ["bubble tea"] ["University District"] [--fresh]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(ROOT, ".env"), override=True)

import keys  # noqa: E402
import offline  # noqa: E402
import tavily_tools  # noqa: E402

keys.activate(keys.Keys.from_env()).__enter__()      # a local script: the run is the whole process

CACHE_DIR = os.path.join(ROOT, "cache", "probe")
TTL_SECONDS = 24 * 3600
SERP_URL = "https://serpapi.com/search.json"
SERP_ACCOUNT_URL = "https://serpapi.com/account.json"
SECRET_VARS = ("ANTHROPIC_API_KEY", "CLAUDE_API", "TAVILY_API_KEY", "Tavily_API", "SERPAPI_API_KEY")

FRESH = False  # --fresh skips cache reads
_stats: dict[tuple[str, str], dict] = {}
_stats_lock = threading.Lock()


# ---------- plumbing ----------

def scrub(text: str) -> str:
    """Remove API key values from text (for printing and for files on disk)."""
    for var in SECRET_VARS:
        val = (os.getenv(var) or "").strip()
        if len(val) > 6:
            text = text.replace(val, "***")
    return text


def _slug(s: str, n: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:n]


def cached_call(service: str, endpoint: str, label: str, params: dict, fetch, use_cache: bool = True):
    """Return fetch() result, reusing cache/probe/ JSON younger than 24 h. Records timing per endpoint."""
    digest = hashlib.sha1(json.dumps([service, endpoint, params], sort_keys=True).encode()).hexdigest()[:10]
    path = os.path.join(CACHE_DIR, f"{_slug(service)}-{endpoint}-{_slug(label)}-{digest}.json")
    t0 = time.perf_counter()
    kind = "live"
    try:
        if use_cache and not FRESH and os.path.exists(path) and time.time() - os.path.getmtime(path) < TTL_SECONDS:
            kind = "cached"
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        data = fetch()
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(scrub(json.dumps(data, ensure_ascii=False, indent=2)))
        return data
    except Exception:
        kind = "failed"
        raise
    finally:
        with _stats_lock:
            s = _stats.setdefault((service, endpoint), {"live": 0, "cached": 0, "failed": 0, "secs": 0.0})
            s[kind] += 1
            s["secs"] += time.perf_counter() - t0


def serp(engine: str, label: str, **params) -> dict:
    """One SerpApi search (cached). Raises on API error."""
    params = {"engine": engine, **params}

    def fetch():
        offline.guard("SerpApi")
        r = requests.get(SERP_URL, params={**params, "api_key": os.getenv("SERPAPI_API_KEY")}, timeout=90)
        try:
            data = r.json()
        except ValueError:
            r.raise_for_status()
            raise
        if data.get("error"):
            raise RuntimeError(data["error"])
        return data

    return cached_call("SerpApi", engine, label, params, fetch)


def serp_account() -> dict:
    """SerpApi Account API (free, always live). Identity fields are dropped before saving."""
    def fetch():
        offline.guard("SerpApi")
        r = requests.get(SERP_ACCOUNT_URL, params={"api_key": os.getenv("SERPAPI_API_KEY")}, timeout=30)
        r.raise_for_status()
        data = r.json()
        for k in ("api_key", "account_id", "account_email"):
            data.pop(k, None)
        return data

    return cached_call("SerpApi", "account", "account", {}, fetch, use_cache=False)


def tavily_search(query: str, **kw) -> dict:
    """One Tavily search (cached). Raises on error, unlike tavily_tools.search."""
    kw = {"include_usage": True, **kw}
    return cached_call("Tavily", "search", query, {"query": query, **kw},
                       lambda: tavily_tools.tavily().search(query, **kw))


def attempt(fn, *a, **kw):
    """(result, None) or (None, error string)."""
    try:
        return fn(*a, **kw), None
    except Exception as e:
        return None, scrub(f"{type(e).__name__}: {e}")


# ---------- formatting ----------

def _clip(s, n: int) -> str:
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def today_hours(place: dict) -> str:
    day = datetime.now().strftime("%A").lower()
    hours = (place.get("operating_hours") or {}).get(day)
    status = place.get("hours") or place.get("open_state")
    parts = [f"{day[:3]} {hours}" if hours else f"{day[:3]} hours n/a"]
    if status:
        parts.append(f"[{status}]")
    return " ".join(parts)


def review_text(rv: dict) -> str:
    snip = rv.get("snippet") or (rv.get("extracted_snippet") or {}).get("original") or ""
    return snip


def domain(url: str) -> str:
    host = urlparse(url or "").netloc.lower()
    return host[4:] if host.startswith("www.") else host


def header(title: str) -> None:
    print()
    print(title)
    print("-" * len(title))


# ---------- main ----------

def main() -> int:
    global FRESH
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("concept", nargs="?", default="bubble tea")
    ap.add_argument("area", nargs="?", default="University District")
    ap.add_argument("--fresh", action="store_true", help="ignore cache/probe/ and call live")
    args = ap.parse_args()
    FRESH = args.fresh
    concept, area = args.concept, args.area
    maps_q = f"{concept} in {area}, Seattle, WA"
    yelp_loc = f"{area}, Seattle, WA"

    t_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=6) as pool:
        # Phase 1: independent searches.
        f_maps = pool.submit(attempt, serp, "google_maps", maps_q, type="search", q=maps_q, hl="en")
        f_yelp = pool.submit(attempt, serp, "yelp", f"{concept} {yelp_loc}", find_desc=concept, find_loc=yelp_loc)
        maps, maps_err = f_maps.result()
        places = ((maps or {}).get("local_results") or [])[:8]

        # Phase 2: depends on the top places.
        f_reviews = [
            (p, pool.submit(attempt, serp, "google_maps_reviews", p.get("title", "place"),
                            data_id=p["data_id"], sort_by="newestFirst", hl="en"))
            for p in places[:2] if p.get("data_id")
        ]
        top_name = places[0].get("title") if places else None
        tav_queries = []
        if top_name:
            tav_queries = [
                (f"{top_name} {area} Seattle reviews", {"search_depth": "advanced", "max_results": 6}),
                (f"{top_name} Seattle menu prices", {"max_results": 5}),
            ]
        f_tav = [(q, kw, pool.submit(attempt, tavily_search, q, **kw)) for q, kw in tav_queries]

        reviews = [(p, *f.result()) for p, f in f_reviews]
        tav = [(q, kw, *f.result()) for q, kw, f in f_tav]
        yelp, yelp_err = f_yelp.result()
    wall = time.perf_counter() - t_start
    account, account_err = attempt(serp_account)  # last, so usage includes this run

    print(f"PROBE: {concept} in {area}   ({datetime.now():%Y-%m-%d %H:%M})   raw JSON -> cache/probe/")

    # 1. Google Maps search
    header(f'1. Google Maps search  [SerpApi google_maps]  q="{maps_q}"')
    if maps_err:
        print(f"   FAIL {maps_err}")
    else:
        print(f"   {len(maps.get('local_results') or [])} places returned, showing top {len(places)}")
        for i, p in enumerate(places, 1):
            rating = p.get("rating", "n/a")
            print(f" {i}. {p.get('title')}  |  {rating} ({p.get('reviews', 'n/a')} reviews)  |  "
                  f"price {p.get('price') or 'n/a'}  |  website: {'yes' if p.get('website') else 'no'}")
            print(f"    {p.get('address') or 'address n/a'}  |  today: {today_hours(p)}")
            print(f"    data_id: {p.get('data_id')}")

    # 2. Google reviews
    header("2. Google reviews, top 2 places  [SerpApi google_maps_reviews, sort_by=newestFirst, hl=en]")
    if not reviews:
        print("   skipped (no places with data_id)")
    for p, data, err in reviews:
        print(f" {p.get('title')}")
        if err:
            print(f"   FAIL {err}")
            continue
        topics = data.get("topics") or []
        print(f"   topics ({len(topics)}): " + (", ".join(f"{t.get('keyword')} ({t.get('mentions')})" for t in topics) or "none"))
        rvs = data.get("reviews") or []
        print(f"   reviews on page 1: {len(rvs)}; newest 5:")
        for rv in rvs[:5]:
            iso = (rv.get("iso_date") or "")[:10] or "n/a"
            replied = "yes" if rv.get("response") else "no"
            print(f"    {iso} ({rv.get('date', '?')})  {rv.get('rating', '?')}/5  owner replied: {replied}")
            text = review_text(rv)
            print(f'      "{_clip(text, 120)}"' if text.strip() else "      (rating only, no text)")
        token = (data.get("serpapi_pagination") or {}).get("next_page_token")
        print(f"   next_page_token: {'yes' if token else 'no'}")

    # 3. Tavily
    header(f'3. Tavily search for top place "{top_name or "n/a"}"  [Tavily Search]')
    if not tav:
        print("   skipped (no top place)")
    for q, kw, data, err in tav:
        depth = kw.get("search_depth", "basic")
        print(f' q="{q}"  ({depth}, max {kw["max_results"]})')
        if err:
            print(f"   FAIL {err}")
            continue
        credits = (data.get("usage") or {}).get("credits")
        print(f"   {len(data.get('results') or [])} results, response_time {data.get('response_time')} s"
              + (f", credits {credits}" if credits is not None else ""))
        for r in data.get("results") or []:
            print(f"   - {domain(r.get('url'))}  |  {_clip(r.get('title'), 70)}  |  "
                  f"published: {r.get('published_date') or 'n/a'}  |  {len(r.get('content') or '')} chars")

    # 4. Yelp
    header(f'4. Yelp search  [SerpApi yelp]  find_desc="{concept}", find_loc="{yelp_loc}"')
    if yelp_err:
        print(f"   FAIL {yelp_err}")
    else:
        organic = yelp.get("organic_results") or []
        print(f"   {len(organic)} organic results (ads excluded), top 5:")
        for i, b in enumerate(organic[:5], 1):
            print(f" {i}. {b.get('title')}  |  {b.get('rating', 'n/a')} ({b.get('reviews', 'n/a')} reviews)")

    # 5. Calls, timing, quota
    header("5. Calls and timing")
    for service in ("SerpApi", "Tavily"):
        rows = {ep: s for (svc, ep), s in sorted(_stats.items()) if svc == service}
        tot = {k: sum(s[k] for s in rows.values()) for k in ("live", "cached", "failed", "secs")}
        print(f" {service}: {tot['live']} live, {tot['cached']} cached, {tot['failed']} failed, {tot['secs']:.2f} s")
        for ep, s in rows.items():
            print(f"   {ep:<22} live {s['live']}  cached {s['cached']}  failed {s['failed']}  {s['secs']:6.2f} s")
    print(f" wall clock (steps 1-4, parallel): {wall:.2f} s")
    if account_err:
        print(f" SerpApi account: FAIL {account_err}")
    else:
        print(f" SerpApi searches left: {account.get('total_searches_left')}  "
              f"(plan {account.get('plan_name')}: used {account.get('this_month_usage')} of "
              f"{account.get('searches_per_month')} this month)")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
