"""D2's record beside the screen shots: the two maps with their legends, and three short clips.

Dev-only (requirements-dev.txt): Playwright with Chromium. Usage, with the web app running
(`cd web && npm run build && npm run start -- --port 3210`):
    python tools/shoot_d2.py [--url http://localhost:3210] [--out docs/design/d2]

Every screen at both sizes comes from `python tools/shoot_screens.py --out docs/design/d2`. This adds:

  map-competition-<width>.png   the street map of the area with the shops' marks, and its legend
  map-where-<width>.png         the neighborhoods shaded by score with their rank badges, and its legend
  chat-arrival.webm             a first visit to Home: the question, three dots, the answer fading in and rising
  re-rank.webm                  Where to open: a slider moves (from the keyboard) and the cards slide to their new places
  count-up.webm                 Summary: the drinks-a-day number counting up once

Run it after shoot_screens: it ends by saving every PNG of the folder again with lossless compression (full colour).
No API calls. The maps ask OpenFreeMap for tiles; when they do not load, the page draws the same marks without them.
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
REPORT = "/report/bubble-tea-university-district"
WHERE = "/where/bubble-tea"
MAP_WAIT_MS = 10000

MAPS = [   # name, path, the element that holds the map and its legend
    ("map-competition", REPORT + "/competition", "document.querySelector('main figure')?.parentElement"),
    ("map-where", WHERE, "[...document.querySelectorAll('main h3')].find((h) => /On the map/.test(h.textContent))?.closest('.card')"),
]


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


def clip(browser, out: str, name: str, width: int, height: int, play) -> None:
    """Record what `play(page)` does, as <name>.webm."""
    folder = tempfile.mkdtemp(prefix="d2-clip-")
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1,
                              record_video_dir=folder, record_video_size={"width": width, "height": height})
    page = ctx.new_page()
    play(page)
    ctx.close()                     # the video is written when the context closes
    videos = glob.glob(os.path.join(folder, "*.webm"))
    if videos:
        target = os.path.join(out, f"{name}.webm")
        shutil.move(videos[0], target)
        print(f"{name}.webm  {os.path.getsize(target) // 1024} KB")
    shutil.rmtree(folder, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3210")
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "design", "d2"))
    ap.add_argument("--maps-only", action="store_true", help="shoot the two maps again and leave the clips as they are")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    seen = "try { sessionStorage.setItem('bs-chat-seen', '1') } catch (e) {}"
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        for width, height in ((1440, 900), (390, 844)):
            ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2 if width < 500 else 1,
                                      is_mobile=width < 500, has_touch=width < 500)
            ctx.add_init_script(seen)
            page = ctx.new_page()
            for name, path, find in MAPS:
                page.goto(args.url + path, wait_until="load")
                page.evaluate("document.fonts.ready")
                el = page.evaluate_handle(find).as_element()
                if not el:
                    print(f"{name} {width}: not found")
                    continue
                el.scroll_into_view_if_needed()
                page.wait_for_timeout(MAP_WAIT_MS)
                live = page.evaluate("Boolean(document.querySelector('.maplibregl-canvas'))")
                el.screenshot(path=os.path.join(args.out, f"{name}-{width}.png"))
                print(f"{name}-{width}.png  ({'street map' if live else 'drawn without tiles'})")
            ctx.close()

        def chat(page):
            page.goto(args.url + "/", wait_until="load")
            page.wait_for_timeout(2200)

        def rerank(page):
            # the cards in view, the sliders moved from the keyboard (focus without scrolling), so the slide is on film
            page.add_init_script(seen)
            page.goto(args.url + WHERE, wait_until="load")
            page.wait_for_timeout(800)
            page.evaluate("""() => { const h = [...document.querySelectorAll('main h3')].find((x) => x.textContent.trim() === 'The ranking'); window.scrollTo(0, h.getBoundingClientRect().top + scrollY - 24); }""")
            page.wait_for_timeout(900)
            for index, key, times in ((0, "ArrowRight", 2), (1, "ArrowLeft", 2), (0, "ArrowLeft", 2), (1, "ArrowRight", 2)):
                page.evaluate("(i) => document.querySelectorAll('input[type=range]')[i].focus({ preventScroll: true })", index)
                for _ in range(times):
                    page.keyboard.press(key)
                    page.wait_for_timeout(450)
                page.wait_for_timeout(900)

        def count(page):
            page.add_init_script(seen)
            page.goto(args.url + REPORT, wait_until="load")
            page.wait_for_timeout(1800)

        if not args.maps_only:
            clip(browser, args.out, "chat-arrival", 1280, 720, chat)
            clip(browser, args.out, "re-rank", 1280, 800, rerank)
            clip(browser, args.out, "count-up", 1280, 720, count)
        browser.close()
    print(f"the folder's PNGs, full colour, lossless: {shrink(args.out)} KB in all")
    return 0


if __name__ == "__main__":
    sys.exit(main())
