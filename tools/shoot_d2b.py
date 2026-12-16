"""D2b's record: Home's first screen and its "Try your own idea" band at five widths, and the stage arriving.

Dev-only (requirements-dev.txt): Playwright with Chromium. Usage, with the web app running
(`cd web && npm run build && npm run start -- --port 3210`):
    python tools/shoot_d2b.py [--url http://localhost:3210] [--out docs/design/d2b]

  home-<width>x<height>-first.png   Home's first screen, the stage in its end state (1440, 1024, 768, 390, 320)
  band-<width>.png                  the band, whole, at the same widths
  hero-arrival.webm                 a first visit with a mouse: the stage arrives, then its pieces follow the pointer
                                    across the hero and settle back when it leaves

Full colour, saved with lossless compression only. No API calls.
"""
from __future__ import annotations

import argparse
import glob
import os
import shutil
import sys
import tempfile

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES = [(1440, 900), (1024, 768), (768, 1024), (390, 844), (320, 640)]


def lossless(folder: str) -> int:
    """Every PNG of the folder saved again with the best lossless compression (the same pixels). Returns KB."""
    paths = sorted(glob.glob(os.path.join(folder, "*.png")))
    try:
        from PIL import Image
    except ImportError:
        return sum(os.path.getsize(x) for x in paths) // 1024
    for path in paths:
        with Image.open(path) as im:
            im.load()
            before = os.path.getsize(path)
            tmp = path + ".tmp"
            im.save(tmp, format="PNG", optimize=True, compress_level=9)
        if os.path.getsize(tmp) < before:
            os.replace(tmp, path)
        else:
            os.remove(tmp)
    return sum(os.path.getsize(x) for x in paths) // 1024


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3210")
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "design", "d2b"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width, height in SIZES:
            phone = width < 500
            ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2 if phone else 1, is_mobile=phone, has_touch=phone)
            ctx.add_init_script("try { sessionStorage.setItem('bs-chat-seen', '1') } catch (e) {}")     # the end state
            page = ctx.new_page()
            page.goto(args.url + "/", wait_until="load")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(900)
            page.screenshot(path=os.path.join(args.out, f"home-{width}x{height}-first.png"))
            band = page.locator("#own-idea").locator("xpath=ancestor::section[1]")
            band.scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            band.screenshot(path=os.path.join(args.out, f"band-{width}.png"))
            wide = page.evaluate("document.documentElement.scrollWidth")
            print(f"home-{width}x{height}-first.png, band-{width}.png   page {wide} px wide", "(sideways scroll!)" if wide > width else "")
            ctx.close()

        # the arrival, on a first visit with a mouse, then the pointer crossing the hero
        folder = tempfile.mkdtemp(prefix="d2b-clip-")
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1,
                                  record_video_dir=folder, record_video_size={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.mouse.move(700, 880)
        page.goto(args.url + "/", wait_until="load")
        page.wait_for_timeout(1800)
        for x, y in ((760, 400), (1000, 200), (1300, 160), (1320, 560), (900, 600), (880, 300), (1100, 380)):
            page.mouse.move(x, y, steps=18)
            page.wait_for_timeout(260)
        page.mouse.move(700, 880, steps=14)      # out of the hero: the pieces settle back
        page.wait_for_timeout(900)
        ctx.close()
        videos = glob.glob(os.path.join(folder, "*.webm"))
        if videos:
            target = os.path.join(args.out, "hero-arrival.webm")
            shutil.move(videos[0], target)
            print(f"hero-arrival.webm  {os.path.getsize(target) // 1024} KB")
        shutil.rmtree(folder, ignore_errors=True)
        browser.close()
    print(f"the folder's PNGs, full colour, lossless: {lossless(args.out)} KB in all")
    return 0


if __name__ == "__main__":
    sys.exit(main())
