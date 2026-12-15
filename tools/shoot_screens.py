"""Screenshot every screen of the web app with headless Chromium (Playwright).

Dev-only (requirements-dev.txt):  pip install playwright && python -m playwright install chromium webkit
Usage (with the web app running: `cd web && npm run build && npm run start -- --port 3210`):
    python tools/shoot_screens.py [--url http://localhost:3210] [--out docs/design/r5] [--only home,summary]
                                  [--engine chromium|webkit] [--first-only]

For each screen and each size (1440x900 and 390x844) it saves <screen>-<size>-first.png (the first screen) and
<screen>-<size>-full.png (the full page), and prints the page's width, so a sideways scroll shows up as a number.
No API calls. The maps ask OpenFreeMap for tiles; when they do not load, the page draws its plain outline.
The live pages (keys dialog, a run under way, an interrupted run, a failure) come last, with the live API faked
in the page by tools/live_pages.py, which says how to build the app so the keys dialog opens.
"""
from __future__ import annotations

import argparse
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from live_pages import LIVE_PAGES, NAMES as LIVE_NAMES, open_live, release  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES = [(1440, 900), (390, 844)]
REPORT = "/report/bubble-tea-university-district"
SCREENS = [   # name, path, milliseconds to wait before the full-page shot (maps, the build replay)
    ("home", "/", 1200),
    ("building", REPORT + "/building", 7600),
    ("summary", REPORT, 1200),
    ("competition", REPORT + "/competition", 9000),
    ("customers", REPORT + "/customers", 1200),
    ("plan", REPORT + "/plan", 1200),
    ("this-week", REPORT + "/this-week", 1200),
    ("where", "/where/bubble-tea", 9000),
    ("how-it-works", "/how-it-works", 1200),
    *LIVE_PAGES,
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3210")
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "design", "r5"))
    ap.add_argument("--engine", default="chromium", choices=["chromium", "webkit"], help="webkit is Safari's engine")
    ap.add_argument("--first-only", action="store_true", help="only the first-screen shots")
    ap.add_argument("--only", default="", help="comma-separated screen names")
    ap.add_argument("--sizes", default="", help="comma-separated widths, e.g. 390")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    only = {x for x in args.only.split(",") if x}
    widths = {int(x) for x in args.sizes.split(",") if x}
    bad = 0
    with sync_playwright() as p:
        if args.engine == "webkit":
            browser = p.webkit.launch()
        else:
            browser = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        for w, h in SIZES:
            if widths and w not in widths:
                continue
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1,
                                      is_mobile=w < 500 and args.engine == "chromium", has_touch=w < 500)
            for name, path, wait in SCREENS:
                if only and name not in only:
                    continue
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                held: list = []
                if name in LIVE_NAMES:
                    skipped, held = open_live(page, args.url, name)
                    if skipped:
                        print(f"{name:16} {w}x{h}  skipped: {skipped}")
                        release(held)
                        page.close()
                        continue
                else:
                    page.goto(args.url + path, wait_until="load")   # not networkidle: a map keeps asking for tiles
                    # a screen with a map gets time for its tiles before the first-screen shot; the build replay does not
                    page.wait_for_timeout(6000 if wait >= 9000 else 700)
                page.screenshot(path=os.path.join(args.out, f"{name}-{w}x{h}-first.png"))
                if args.first_only:
                    size = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
                    bad += size[0] > w
                    print(f"{name:16} {w}x{h}  page {size[0]}x{size[1]}" + ("  SIDEWAYS SCROLL" if size[0] > w else ""))
                    release(held)
                    page.close()
                    continue
                # walk the page so every map near the screen starts, then go back to the top
                height = page.evaluate("document.documentElement.scrollHeight")
                for y in range(0, height, h):
                    page.evaluate(f"window.scrollTo(0, {y})")
                    page.wait_for_timeout(120)
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(wait)
                page.screenshot(path=os.path.join(args.out, f"{name}-{w}x{h}-full.png"), full_page=True)
                size = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
                wide = size[0] > w
                bad += wide
                real = [e for e in errors if "tiles.openfreemap" not in e and "Failed to load resource" not in e]
                print(f"{name:16} {w}x{h}  page {size[0]}x{size[1]}" + ("  SIDEWAYS SCROLL" if wide else "")
                      + (f"  errors: {real[:2]}" if real else ""))
                release(held)
                page.close()
            ctx.close()
        browser.close()
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
