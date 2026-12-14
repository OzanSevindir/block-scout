"""Build the report for a sample and export it with its JSON Schema.

  samples/{name}.json (its plain stage holds the words the engine wrote; samples/{name}.plain.json overrides it, optional)
      ->  samples/{name}.report.json     the ReportView the screens render
      ->  schema/report.schema.json      the contract (TypeScript types are generated from it)

No network and no model calls. Nothing is written unless the report passes the copy rules, holds only
excerpts that are in the sample, uses only numbers from the sample, passes the sample safety checks, and the
plain copy has no number typed by hand (numbers there are named slots, filled from the sample).

Usage: python tools/export_report.py [--sample PATH] [--check] [--quiet]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]

import sample_safety as safety  # noqa: E402
import viewmodel as vm  # noqa: E402

DEFAULT_SAMPLE = os.path.join(ROOT, "samples", "bubble-tea-university-district.json")
SCHEMA_PATH = os.path.join(ROOT, "schema", "report.schema.json")


def load(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def render(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1) + "\n"


def schema() -> dict:
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            **vm.ReportView.model_json_schema(mode="serialization")}


def paths(sample_path: str) -> tuple[str, str]:
    stem = sample_path[:-len(".json")]
    return stem + ".plain.json", stem + ".report.json"


def build(sample_path: str) -> tuple[vm.ReportView, dict, list[str]]:
    """The view, its JSON form, and every problem that should stop an export."""
    sample = load(sample_path)
    plain_path, _ = paths(sample_path)
    # the words: a plain file next to the sample if there is one, else the block the engine wrote into the run
    plain = load(plain_path) if os.path.exists(plain_path) else vm.saved_plain(sample)
    view = vm.build_report_view(sample, plain)
    data = view.model_dump(mode="json")
    problems = (vm.plain_digit_problems(plain) + vm.plain_rule_problems(plain, vm.Facts(sample)) + vm.copy_problems(view)
                + ["excerpt not in the sample: " + e for e in vm.foreign_excerpts(view, sample)]
                + vm.ungrounded_numbers(view, sample) + safety.problems(data))
    return view, data, problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sample", default=DEFAULT_SAMPLE)
    ap.add_argument("--check", action="store_true", help="build and verify, but do not write")
    ap.add_argument("--quiet", action="store_true", help="do not print the report text")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    view, data, problems = build(args.sample)
    plain_path, report_path = paths(args.sample)
    if not args.quiet:
        print(vm.render_text(view))
        print()
    words = ("a plain file" if os.path.exists(plain_path) else "engine-written plain copy" if vm.saved_plain(load(args.sample))
             else "Python templates")
    print(f"Report built from samples/{os.path.basename(args.sample)} ({words}).")
    if problems:
        print(f"NOT WRITTEN: {len(problems)} problem(s)")
        for p in problems[:40]:
            print("  -", p)
        return 2
    print("Checks passed: no typed numbers in plain copy, copy rules, excerpts and numbers all from the sample, safety.")
    if args.check:
        print("Check only: nothing written.")
        return 0
    os.makedirs(os.path.dirname(SCHEMA_PATH), exist_ok=True)
    for path, obj in ((report_path, data), (SCHEMA_PATH, schema())):
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(render(obj))
        print(f"Wrote {os.path.relpath(path, ROOT).replace(os.sep, '/')} ({os.path.getsize(path) / 1024:,.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
