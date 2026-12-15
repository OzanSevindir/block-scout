"""Screenshot /design-system with headless Chromium (Playwright).

Dev-only (requirements-dev.txt):  pip install playwright && python -m playwright install chromium
Usage (with the web app running: `cd web && npm run build && npm run start -- --port 3210`):
    python tools/shoot_design_system.py [--url http://localhost:3210] [--out docs/design/r3] [--tiles]

Saves, for 1440x900 and 390x844: the first screen and the full page. --tiles also cuts the full page into
screen-high tiles under <out>/tiles/, which are easier to review one by one. No API calls. The maps ask
OpenFreeMap for tiles; when they do not load, the page draws its plain outline instead.
"""
from __future__ import annotations

import argparse
import os

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES = [(1440, 900), (390, 844)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3210")
    ap.add_argument("--path", default="/design-system")
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "design", "r3"))
    ap.add_argument("--tiles", action="store_true", help="also save the page as screen-high tiles")
    ap.add_argument("--wait", type=int, default=10000, help="milliseconds to let the maps settle (default 10000)")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        for w, h in SIZES:
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1,
                                      is_mobile=w < 500, has_touch=w < 500)
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.goto(args.url + args.path, wait_until="load")      # not networkidle: a map keeps asking for tiles
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(args.wait)     # the maps: tiles, or the plain outline once they give up
            first = os.path.join(args.out, f"{w}x{h}-first-screen.png")
            page.screenshot(path=first)
            full = os.path.join(args.out, f"{w}x{h}-design-system.png")
            page.screenshot(path=full, full_page=True)
            size = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
            print("saved", os.path.relpath(full, ROOT), f"page {size[0]}x{size[1]}", "(sideways scroll!)" if size[0] > w else "")
            if args.tiles:
                tiles = os.path.join(args.out, "tiles")
                os.makedirs(tiles, exist_ok=True)
                step = 1800 if w > 500 else 1688
                for i, top in enumerate(range(0, size[1], step)):
                    page.screenshot(path=os.path.join(tiles, f"{w}-{i:02d}.png"), full_page=True,
                                    clip={"x": 0, "y": top, "width": w, "height": min(step, size[1] - top)})
                print("  tiles:", len(range(0, size[1], step)))
            for e in errors[:8]:
                print("  page error:", e[:200])
            ctx.close()
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
