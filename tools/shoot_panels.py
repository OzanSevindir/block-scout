"""Before and after shots of single panels, for a review that names them (D1b: busy hours, the two maps, the
compare table, a ranked card, the group bars and meters, the pipeline).

Dev-only (requirements-dev.txt): Playwright with Chromium. Usage, with the web app running
(`cd web && npm run build && npm run start -- --port 3210`):
    python tools/shoot_panels.py --tag before|after [--url http://localhost:3210] [--out docs/design/d1b]

Writes <panel>-<width>-<tag>.png at 1440 and 390 wide. A panel is found by the words of its heading, so the same
command finds it before and after a restyle. No API calls.
"""
from __future__ import annotations

import argparse
import os
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT = "/report/bubble-tea-university-district"
WHERE = "/where/bubble-tea"
MAP_WAIT_MS = 9000      # the street map: its tiles, or the plain drawing once it gives up

# name, path, a script that returns the element to shoot (or null), extra wait in ms, a button to press first
PANELS = [
    ("busy-hours", REPORT + "/customers", "[...document.querySelectorAll('h3')].find(h => /When people come|When shops here are busy/.test(h.textContent))?.closest('section, .card, .sheet')", 0, None),
    ("map-competition", REPORT + "/competition", "document.querySelector('figure')?.parentElement", MAP_WAIT_MS, None),
    ("map-where", WHERE, "[...document.querySelectorAll('h3')].find(h => /On the map/.test(h.textContent))?.closest('section, .card, .sheet')", MAP_WAIT_MS, None),
    ("compare-table", WHERE, "[...document.querySelectorAll('h3')].find(h => /All the numbers/.test(h.textContent))?.closest('section, .card, .sheet')", 400, "See all the numbers"),
    ("ranked-card", WHERE, "document.querySelector('ol > li[data-name]')", 0, None),
    ("bars-and-meters", WHERE, "[...document.querySelectorAll('h3')].find(h => /The ranking/.test(h.textContent))?.parentElement", 0, None),
    ("best-fit", WHERE, "[...document.querySelectorAll('p')].find(p => /is the best fit/.test(p.textContent))?.closest('section, .card, .sheet')", 0, None),
    ("stars-at-stake", REPORT + "/customers", "[...document.querySelectorAll('h3')].find(h => /What each complaint goes with/.test(h.textContent))?.closest('section, .card, .sheet')", 0, None),
    ("who-comes", REPORT + "/customers", "[...document.querySelectorAll('h3')].find(h => /Who comes/.test(h.textContent))?.closest('section, .card, .sheet')", 0, None),
    ("price-bars", REPORT + "/competition", "[...document.querySelectorAll('p')].find(p => /Typical price here/.test(p.textContent))?.closest('section, .card, .sheet')", 0, None),
    ("pipeline", "/how-it-works", "document.querySelector('main ol')", 0, None),
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tag", required=True, choices=["before", "after"])
    ap.add_argument("--url", default="http://localhost:3210")
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "design", "d1b"))
    ap.add_argument("--only", default="", help="a panel name, to shoot that one alone")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    missing = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        for width, height in ((1440, 900), (390, 844)):
            ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, is_mobile=width < 500, has_touch=width < 500)
            ctx.add_init_script("try { sessionStorage.setItem('bs-chat-seen', '1') } catch (e) {}")
            page = ctx.new_page()
            for name, path, find, wait, press in PANELS:
                if args.only and args.only != name:
                    continue
                page.goto(args.url + path, wait_until="load")
                page.evaluate("document.fonts.ready")
                if press:
                    button = page.get_by_role("button", name=press)
                    if button.count():
                        button.first.click()
                el = None
                for _ in range(10):       # a part below the first screen may stream in a moment after the load
                    el = page.evaluate_handle(find).as_element()
                    if el and el.is_visible():
                        break
                    page.wait_for_timeout(400)
                if not el or not el.is_visible():
                    print(f"{name:18} {width}: not on this page at this width")
                    missing += 1
                    continue
                el.scroll_into_view_if_needed()
                page.wait_for_timeout(600 + wait)
                out = os.path.join(args.out, f"{name}-{width}-{args.tag}.png")
                el.screenshot(path=out)
                box = el.bounding_box() or {"width": 0, "height": 0}
                print(f"{name:18} {width}: {round(box['width'])}x{round(box['height'])}")
            ctx.close()
        browser.close()
    return 0 if missing == 0 or args.tag == "before" else 1


if __name__ == "__main__":
    sys.exit(main())
