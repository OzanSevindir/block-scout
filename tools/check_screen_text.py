"""Two checks on the text people actually see, read from every screen in a real browser (Playwright).

Dev-only:  pip install playwright && python -m playwright install chromium
Usage (with the web app running: `cd web && npm run build && npm run start -- --port 3210`):
    python tools/check_screen_text.py [--url http://localhost:3210] [--only home,summary] [--show]

  jargon   every word on screen outside "For marketers" is checked against a list of marketing, statistics and
           software terms an owner should not have to know. The text of closed drawers counts: it is one tap away.
  numbers  every number on screen must come from the sample JSON (as a value, or inside one of its sentences or
           dates), from the money check's own arithmetic (web/lib/money.ts recomputes the sample's figures) or
           from the ranking (ranks and tenths). What is left over was typed into a component, or computed by one.
           A short list of numbers that are structure, not data, is allowed and printed (see ALLOWED).

No API calls. Exit code 1 when a jargon word or an untraced number is found.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "web", "public", "samples")
REPORT = "/report/bubble-tea-university-district"
SCREENS = [
    ("home", "/"),
    ("building", REPORT + "/building"),
    ("summary", REPORT),
    ("competition", REPORT + "/competition"),
    ("customers", REPORT + "/customers"),
    ("plan", REPORT + "/plan"),
    ("this-week", REPORT + "/this-week"),
    ("where", "/where/bubble-tea"),
    ("how-it-works", "/how-it-works"),
]

# Terms an owner should not have to know. The engine's own list (viewmodel.copy_problems) comes first.
JARGON = [
    "4P", "ERRC", "KPI", "quadrant", "segment", "segments", "wildcard", "playbook", "opportunity score", "deep set", "log scale",
    # marketing and business school
    "persona", "funnel", "conversion", "churn", "upsell", "cross-sell", "SKU", "ROI", "CTA", "SEO", "USP", "TAM", "positioning",
    "value proposition", "go-to-market", "touchpoint", "daypart", "footfall", "benchmark", "leverage", "synergy", "stakeholder",
    "actionable", "insight", "insights", "optimize", "optimise", "monetize",
    # statistics
    "regression", "bootstrap", "ridge", "p-value", "percentile", "z-score", "standard deviation", "variance", "confidence interval",
    "Wilson", "shrunk", "shrinkage", "fixed effects", "resample", "resamples", "coefficient", "outlier", "normalize", "normalized",
    "weighted", "weighting", "weightings", "median", "mean", "denominator", "statistically", "significant", "correlation", "sample size",
    # software and data
    "Python", "API", "JSON", "schema", "cache", "cached", "token", "tokens", "prompt", "LLM", "backend", "pipeline", "payload",
    "polygon", "centroid", "NAICS", "dataset", "endpoint", "slug", "render", "regex", "algorithm", "heuristic", "parse", "parsed",
    "scrape", "scraped", "query", "queries", "metadata", "boolean", "null", "undefined", "NaN",
]
# A word from the list that may stand where it stands. Each needs its reason, and the words that must be near it.
PLAIN_HERE = {
    "mean": ("as a verb (\"what a dip's odds mean\")", r"\b(odds|it|they|what|does|do|not)\s+mean\b"),
    "api": ("the owner's own label for the receipt: \"Estimated cost per run at API prices\"; and \"API key\", each service's own name "
            "for what the keys dialog asks the owner to paste", r"at API prices|API key"),
    "token": ("the cost receipt explains the word where it uses it", r"A token is a small piece of text"),
    "tokens": ("the cost receipt's column heads, explained under the table", r"(in tokens|Tokens are estimated)"),
    "median": ("the City's own name for the figure, explained in the notes (\"half the residents are younger\")", r"median age"),
}
# Names, not terms: the services a live run needs keys for and the sources' own names (SerpApi, Tavily), and the
# event Block Scout was built for. They are not in the list above.

# Numbers that are structure, not data: the scale a share is told on, the ten marks of a steadiness line.
ALLOWED = {
    "100": "the scale of a share: \"of every 100\"",
    "10": "the ten marks of a steadiness line, and \"9 times in 10\"",
    "2": "\"Top 2\", from the scan's own setting, and step and rank numbers",
}

GRAB = """
() => {
  const skip = '#marketers, script, style, noscript, .maplibregl-map, [aria-hidden="true"]';
  // every text node, one per piece, so two table cells never run together into one number
  // a stand-alone figure is one piece too, though its thousands comma sits in a span of its own
  const whole = (e) => Boolean(e) && [...e.children].every((c) => c.textContent === ',');
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => (n.parentElement && (n.parentElement.closest(skip) || whole(n.parentElement.closest('.figure'))) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT) });
  const parts = [...document.querySelectorAll('.figure')].filter((e) => !e.closest(skip) && whole(e)).map((e) => e.textContent.trim());
  while (walker.nextNode()) { const t = walker.currentNode.nodeValue.trim(); if (t) parts.push(t); }
  // attributes people hear or see: labels read out, placeholders, titles
  const extra = [...document.querySelectorAll('[aria-label], [placeholder], [title]')]
    .filter((e) => !e.closest('#marketers') && !e.closest('.maplibregl-map'))
    .map((e) => [e.getAttribute('aria-label'), e.getAttribute('placeholder'), e.getAttribute('title')].filter(Boolean).join(' '));
  const fields = [...document.querySelectorAll('input')].map((e) => e.value).filter(Boolean);
  return { text: parts.join(' \u00b7 '), extra: extra.join(' | '), fields: fields.join(' | ') };
}
"""
NUMBER = re.compile(r"(?<![A-Za-z])\$?\d[\d,]*(?:\.\d+)?%?")


def plain(n: str) -> str:
    """A number as a bare string: no dollar sign, percent sign or thousands commas; "6.50" stays "6.50"."""
    return n.strip("$%").replace(",", "")


def variants(x) -> set[str]:
    """Every way a screen may print a value the sample holds: whole, one decimal, cents, rounded."""
    out = set()
    if isinstance(x, bool) or x is None:
        return out
    if isinstance(x, (int, float)):
        out |= {f"{x:g}", f"{x:.1f}", f"{x:.2f}", str(round(x)), f"{abs(x):g}", f"{abs(x):.1f}"}
        if isinstance(x, float) and x == int(x):
            out.add(str(int(x)))
    return out


def known_numbers() -> tuple[set[str], set[str]]:
    """(numbers the samples hold, numbers the money check and the ranking compute from them)."""
    held: set[str] = set()

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str):
            held.update(plain(m) for m in NUMBER.findall(x))
            held.update(str(int(m)) for m in re.findall(r"\d+", x))      # "2026-12-13" -> 2026, 12, 13
        else:
            held.update(variants(x))

    report = None
    for name in sorted(os.listdir(SAMPLES)):
        if name.endswith(".json"):
            with open(os.path.join(SAMPLES, name), encoding="utf-8") as f:
                data = json.load(f)
            walk(data)
            if name.endswith(".report.json"):
                report = data
    computed: set[str] = set()
    if report:
        sys.path.insert(0, ROOT)
        import money as ledger                                           # the twin of web/lib/money.ts, equal to the cent

        def take(x):
            if isinstance(x, dict):
                for v in x.values():
                    take(v)
            elif isinstance(x, list):
                for v in x:
                    take(v)
            else:
                computed.update(variants(x))

        take(ledger.money_check([{"id": i["id"], "value": i["value"]} for i in report["money_check"]["inputs"]]))
    return held, computed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3210")
    ap.add_argument("--only", default="")
    ap.add_argument("--show", action="store_true", help="print every traced number per screen as well")
    args = ap.parse_args()
    only = {x for x in args.only.split(",") if x}
    held, computed = known_numbers()
    words = re.compile(r"(?<![A-Za-z0-9-])(" + "|".join(re.escape(w) for w in sorted(JARGON, key=len, reverse=True)) + r")(?![A-Za-z0-9-])", re.I)
    bad = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        page = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
        for name, path in SCREENS:
            if only and name not in only:
                continue
            page.goto(args.url + path, wait_until="load")
            page.wait_for_timeout(7500 if name == "building" else 1200)
            # open every drawer and "show more", so what is one tap away is read too
            page.evaluate("document.querySelectorAll('details').forEach((d) => { d.open = true; })")
            for b in page.locator('button[aria-expanded="false"]').all():
                try:
                    if b.is_visible() and not b.get_attribute("aria-haspopup"):
                        b.click(timeout=800)
                except Exception:
                    pass
            page.wait_for_timeout(300)
            got = page.evaluate(GRAB)
            text = " ".join([got["text"], got["extra"], got["fields"]])
            hits = []
            for m in words.finditer(text):
                w = m.group(1)
                if w.lower() in PLAIN_HERE and re.search(PLAIN_HERE[w.lower()][1], text[max(0, m.start() - 40):m.end() + 45], re.I):
                    continue
                hits.append(f'{w}: "...{text[max(0, m.start() - 45):m.end() + 35].strip()}..."'.replace("\n", " "))
            seen = {plain(m) for m in NUMBER.findall(text)}
            untraced = sorted((n for n in seen if n not in held and n not in computed and n not in ALLOWED
                               and n.lstrip("0") not in held and f"{float(n):g}" not in held | computed), key=lambda n: float(n))
            where = []
            for n in untraced:
                m = next((x for x in NUMBER.finditer(text) if plain(x.group()) == n), None)
                where.append(f'{n}: "...{text[max(0, (m.start() if m else 0) - 40):(m.end() if m else 0) + 30].strip()}..."'.replace("\n", " "))
            print(f"{name:13} {len(seen):3} numbers, {len(untraced)} untraced; {len(hits)} jargon")
            for h in dict.fromkeys(hits):
                print("    jargon  ", h)
            for wv in where:
                print("    number  ", wv)
            if args.show:
                print("    traced  ", " ".join(sorted(seen - set(untraced), key=lambda n: float(n))))
            bad += len(hits) + len(untraced)
        browser.close()
    print("\nAllowed as structure: " + "; ".join(f"{k} ({v})" for k, v in ALLOWED.items()))
    print("Words allowed where they stand: " + "; ".join(f"{k} ({v[0]})" for k, v in PLAIN_HERE.items()))
    print(f"{bad} finding(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
