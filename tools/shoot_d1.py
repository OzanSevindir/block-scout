"""D1's record: Home, the top of Summary and /design-system in Clear, and a clip of the chat answer arriving.

Dev-only (requirements-dev.txt): Playwright with Chromium. Usage, with the web app running
(`cd web && npm run build && npm run start -- --port 3210`):
    python tools/shoot_d1.py [--url http://localhost:3210] [--out docs/design/d1]

Writes home-1440x900-first, home-390x844-first, home-390x844-full, summary-1440x900-first, summary-390x844-first
(each after the answer has arrived), design-system-1440-full in slices of at most 16,000 pixels
(design-system-1440-full-01.png, ...), and chat-arrival.webm: a first visit to Home, where the question shows at
once, three dots wait and the answer fades in and rises. No API calls.
"""
from __future__ import annotations

import argparse
import glob
import os
import shutil
import tempfile

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT = "/report/bubble-tea-university-district"
SHOTS = [   # name, path, width, height, full page
    ("home-1440x900-first", "/", 1440, 900, False),
    ("home-390x844-first", "/", 390, 844, False),
    ("home-390x844-full", "/", 390, 844, True),
    ("summary-1440x900-first", REPORT, 1440, 900, False),
    ("summary-390x844-first", REPORT, 390, 844, False),
]
SLICE = 16000
ARRIVED_MS = 1600        # 400 of dots, 400 of arrival, and a margin


def shrink(folder: str) -> int:
    """Every PNG of the folder saved again with the best lossless compression, when Pillow is there: the same
    pixels in a smaller file. Never fewer colours: a 256-colour file turned the map's darkest teal purple
    (#312C4F for #0B4F49) and shifted the other steps. Returns the folder's PNGs in KB."""
    paths = sorted(glob.glob(os.path.join(folder, "*.png")))
    try:
        from PIL import Image
    except ImportError:
        return sum(os.path.getsize(x) for x in paths) // 1024
    for path in paths:
        with Image.open(path) as im:
            if im.mode == "P":
                continue            # an earlier 256-colour file: reshoot it, saving it again cannot bring its colours back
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
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "design", "d1"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        for name, path, w, h, full in SHOTS:
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=w < 500, has_touch=w < 500)
            page = ctx.new_page()
            page.goto(args.url + path, wait_until="load")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(ARRIVED_MS)
            page.screenshot(path=os.path.join(args.out, f"{name}.png"), full_page=full)
            size = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
            print(f"{name:26} page {size[0]}x{size[1]}", "(sideways scroll!)" if size[0] > w else "")
            ctx.close()
        # the design system page, whole, in slices a viewer can open
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        page.goto(args.url + "/design-system", wait_until="load")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(8000)          # the maps: tiles, or the plain outline once they give up
        height = page.evaluate("document.documentElement.scrollHeight")
        for old in glob.glob(os.path.join(args.out, "design-system-1440-full*.png")):
            os.remove(old)
        tops = list(range(0, height, SLICE))
        for i, top in enumerate(tops):
            suffix = f"-{i + 1:02d}" if len(tops) > 1 else ""
            page.screenshot(path=os.path.join(args.out, f"design-system-1440-full{suffix}.png"), full_page=True,
                            clip={"x": 0, "y": top, "width": 1440, "height": min(SLICE, height - top)})
        print(f"design-system-1440-full    page 1440x{height}, {len(tops)} slice(s), {shrink(args.out)} KB")
        ctx.close()
        # the arrival, recorded on a first visit
        with tempfile.TemporaryDirectory() as tmp:
            ctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1,
                                      record_video_dir=tmp, record_video_size={"width": 1280, "height": 720})
            page = ctx.new_page()
            page.goto(args.url + "/", wait_until="load")
            page.wait_for_timeout(2600)
            ctx.close()                     # the video is written when its context closes
            clips = glob.glob(os.path.join(tmp, "*.webm"))
            if clips:
                shutil.move(clips[0], os.path.join(args.out, "chat-arrival.webm"))
                print(f"chat-arrival.webm          {os.path.getsize(os.path.join(args.out, 'chat-arrival.webm')) // 1024} KB")
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
