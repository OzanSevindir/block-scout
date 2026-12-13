"""Screenshot the design-direction comparison with headless Chromium (Playwright).

Dev-only, like tools/shoot.py:  pip install playwright && python -m playwright install chromium
Usage (with the web app running: `cd web && npm run build && npm run start -- --port 3210`):
    python tools/shoot_directions.py [--url http://localhost:3210] [--out docs/design/r2]

Saves, for 1440x900 and 390x844: the comparison page (first screen and full page) and each direction on
its own (full page). No clicks, no API calls.
"""
from __future__ import annotations

import argparse
import os

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES = [(1440, 900), (390, 844)]
PAGES = [("both", "/design-directions"), ("a", "/design-directions/a"), ("b", "/design-directions/b")]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3210")
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "design", "r2"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for w, h in SIZES:
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1,
                                      is_mobile=w < 500, has_touch=w < 500)
            page = ctx.new_page()
            for name, path in PAGES:
                page.goto(args.url + path, wait_until="networkidle")
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(300)
                if name == "both":
                    first = os.path.join(args.out, f"{w}x{h}-both-first-screen.png")
                    page.screenshot(path=first)
                    print("saved", os.path.relpath(first, ROOT))
                full = os.path.join(args.out, f"{w}x{h}-{name}.png")
                page.screenshot(path=full, full_page=True)
                size = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
                print("saved", os.path.relpath(full, ROOT), f"page {size[0]}x{size[1]}",
                      "(sideways scroll!)" if size[0] > w else "")
            ctx.close()
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
