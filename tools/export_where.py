"""Export a "where to open" run as a public sample, with its JSON Schema.

  runs/where/{concept}-where-*.json (the newest, or --run PATH)
      ->  samples/{concept}.where.json     the WhereView the page renders
      ->  schema/where.schema.json         the contract (TypeScript types are generated from it)

No network and no model calls. The view is built by allowlist (whereview.py): shop names, ratings, counts and
coordinates from public listings; no place ids and no review text. Nothing is written unless the takes pass
the copy rules (no typed digit, no jargon, short sentences, every number one of the run's facts), the default
ranking is what rank.py gives for the view's own values, the geometry is under its size limit, and the file
passes the sample safety checks.

Usage: python tools/export_where.py [--concept "bubble tea"] [--run PATH] [--check] [--quiet]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]

import sample_safety as safety  # noqa: E402
import where  # noqa: E402
import whereview as wv  # noqa: E402

SCHEMA_PATH = os.path.join(ROOT, "schema", "where.schema.json")
SAMPLES = os.path.join(ROOT, "samples")


def load(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def render(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1) + "\n"


def schema() -> dict:
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", **wv.WhereView.model_json_schema(mode="serialization")}


def sample_path(concept: str) -> str:
    return os.path.join(SAMPLES, re.sub(r"[^a-z0-9]+", "-", concept.lower()).strip("-") + ".where.json")


def build(run: dict) -> tuple[dict, list[str]]:
    """The view's JSON form, and every problem that should stop an export."""
    view = wv.build_where_view(run)
    data = view.model_dump(mode="json")
    return data, wv.where_problems(view, run) + safety.problems(data)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--concept", default="bubble tea")
    ap.add_argument("--run", help="a saved where run (default: the newest for the concept)")
    ap.add_argument("--check", action="store_true", help="run the checks and write nothing")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    path = args.run or where.latest(args.concept)
    if not path:
        print(f"No saved where run for {args.concept!r}: run python where.py \"{args.concept}\" first.")
        return 2
    run = load(path)
    data, problems = build(run)
    if problems:
        print(f"NOT exported: {len(problems)} problem(s)")
        for p in problems[:40]:
            print(f"  - {p}")
        return 1
    out = sample_path(run["concept"])
    if not args.quiet:
        print(f"Where view built from {os.path.relpath(path, ROOT)}: {len(data['neighborhoods'])} neighborhoods, {data['ranked']} ranked.")
        print("Checks passed: no typed numbers in the takes, copy rules, every number one of the run's facts, the ranking "
              "matches rank.py, geometry size, safety.")
    if args.check:
        print("Check only: nothing written.")
        return 0
    for target, text in ((out, render(data)), (SCHEMA_PATH, render(schema()))):
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        if not args.quiet:
            print(f"Wrote {os.path.relpath(target, ROOT)} ({os.path.getsize(target) / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
