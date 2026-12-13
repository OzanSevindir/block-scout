"""Find sources for the money check's default costs. Tavily only; prints what each page says.

The defaults themselves are written by hand in money.py after reading these pages: a default is used only
when two independent sources agree, and both are cited with the range they give. This script is the search
log: it keeps the queries fixed, goes through tavily_tools (so the offline guard and the 24 h cache apply),
and stops before it would spend more than MAX_CREDITS.

Usage: BLOCKSCOUT_OFFLINE=0 python tools/money_sources.py [--only ID] [--extract URL ...] [--out PATH]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]

import tavily_tools  # noqa: E402

MAX_CREDITS = 10
QUERIES = {
    "ingredient_and_cup_cost": "bubble tea shop cost to make one drink ingredients cup lid straw cost per cup",
    "card_fee_pct": "average credit card processing fee percentage small business in-person transactions",
    "payroll_overhead_pct": "employer payroll taxes and workers compensation cost as a percentage of wages hourly employee small business",
}
MORE_QUERIES = {
    "ingredient_and_cup_cost_2": "boba milk tea cost of goods per drink tapioca pearls tea milk cup dollars",
    "payroll_overhead_pct_2": "restaurant payroll taxes percentage of wages employer FICA unemployment workers comp rule of thumb",
    "card_fee_pct_2": "credit card processing fees range percent per transaction 2026 merchants pay",
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", action="append", help="run just this query id (repeatable)")
    ap.add_argument("--extract", nargs="*", default=[], help="read these pages in full (1 credit per 5 pages)")
    ap.add_argument("--out", help="also save the raw results to this JSON file (keep it out of the repo)")
    ap.add_argument("--chars", type=int, default=700)
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    tavily_tools.start_run()
    every = {**QUERIES, **MORE_QUERIES}
    saved = {}
    for qid in args.only or ([] if args.extract else list(QUERIES)):
        if tavily_tools.run_stats()["credits"] >= MAX_CREDITS:
            print(f"Stopped: {MAX_CREDITS} credits used.")
            break
        res = tavily_tools.search_cached(every[qid], search_depth="basic", max_results=8)
        saved[qid] = res
        print(f"\n=== {qid}: {every[qid]}")
        if res.get("error"):
            print("  error:", res["error"])
        for r in res.get("results") or []:
            print(f"- {r.get('title')}\n  {r.get('url')}\n  {(r.get('content') or '')[:args.chars]}")
    if args.extract and tavily_tools.run_stats()["credits"] < MAX_CREDITS:
        res = tavily_tools.extract_cached(args.extract)
        saved["extract"] = res
        for r in res.get("results") or []:
            print(f"\n=== {r.get('url')}\n{(r.get('raw_content') or '')[:args.chars * 12]}")
        for r in res.get("failed_results") or []:
            print("failed:", r.get("url"), r.get("error"))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(saved, f, ensure_ascii=False, indent=1)
    s = tavily_tools.run_stats()
    print(f"\nTavily: {s['live']} live, {s['cached']} cached, {s['failed']} failed, {s['credits']} credits this run.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
