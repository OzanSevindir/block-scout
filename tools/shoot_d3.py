"""D3's record: the "Try your own idea" band, the site header and the report bar in their three states, and
Where to open as a tab of the sample report.

Dev-only (requirements-dev.txt): Playwright with Chromium. Usage, with the web app running
(`cd web && npm run build && npm run start -- --port 3210`):
    python tools/shoot_d3.py [--url http://localhost:3210] [--out docs/design/d3]

  band-<width>.png              the band, whole, at 1920, 1440, 1024, 768 and 390
  header-1440.png               the site header on How it works: Home at rest, How it works current, Sample report
                                under the pointer
  bar-1440.png                  the report bar on Where to open: its tab current, Plan under the pointer, the others at rest
  header-390.png, bar-390.png   the same on a phone's width: the header's links are behind "Menu", so the menu is
                                open with one link pressed; in the bar a tab is pressed
  menu-390.png                  the phone menu open, at rest: the four links, Sample report current
  where-1440x900-first.png, where-390x844-first.png     Where to open's first screen, under the report's bar

The strips are shot at twice the pixels so a 2-pixel line can be seen. Full colour, saved with lossless
compression only. No API calls.
"""
from __future__ import annotations

import argparse
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shoot_d2b import lossless  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WHERE = "/where/bubble-tea"
BANDS = [(1920, 1080), (1440, 900), (1024, 768), (768, 1024), (390, 844)]


def settle(page, url: str, wait: int = 900) -> None:
    page.goto(url, wait_until="load")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(wait)


def strip(page, selector: str, path: str, below: int = 0) -> None:
    """The header or the bar, the window's full width, with `below` more pixels under it (an open menu)."""
    box = page.locator(selector).first.bounding_box()
    page.screenshot(path=path, clip={"x": 0, "y": box["y"], "width": page.viewport_size["width"], "height": box["height"] + below})


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3210")
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "design", "d3"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    out = lambda name: os.path.join(args.out, name)  # noqa: E731
    seen = "try { sessionStorage.setItem('bs-chat-seen', '1') } catch (e) {}"       # the end state, no arrival
    with sync_playwright() as p:
        browser = p.chromium.launch()
        # the band
        for width, height in BANDS:
            phone = width < 500
            ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2 if phone else 1, is_mobile=phone, has_touch=phone)
            ctx.add_init_script(seen)
            page = ctx.new_page()
            settle(page, args.url + "/")
            band = page.locator("#own-idea").locator("xpath=ancestor::section[1]")
            band.scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            band.screenshot(path=out(f"band-{width}.png"))
            wide = page.evaluate("document.documentElement.scrollWidth")
            print(f"band-{width}.png   page {wide} px wide", "(sideways scroll!)" if wide > width else "")
            ctx.close()

        # a laptop: the header and the bar, each with an item at rest, one under the pointer and the current one
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        ctx.add_init_script(seen)
        page = ctx.new_page()
        settle(page, args.url + "/how-it-works")
        page.locator("body > header").get_by_role("link", name="Sample report", exact=True).hover()
        page.wait_for_timeout(350)
        strip(page, "body > header", out("header-1440.png"))
        settle(page, args.url + WHERE, 1500)
        page.locator('nav[aria-label="Report"]').get_by_role("link", name="Plan", exact=True).hover()
        page.wait_for_timeout(350)
        strip(page, 'nav[aria-label="Report"]', out("bar-1440.png"))
        ctx.close()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        ctx.add_init_script(seen)
        page = ctx.new_page()
        settle(page, args.url + WHERE, 2500)
        page.screenshot(path=out("where-1440x900-first.png"))
        ctx.close()

        # a phone's width
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script(seen)
        page = ctx.new_page()
        settle(page, args.url + WHERE, 2500)
        page.screenshot(path=out("where-390x844-first.png"))
        page.locator("body > header summary").tap()
        page.wait_for_timeout(350)
        menu = page.locator("body > header details ul").bounding_box()
        page.screenshot(path=out("menu-390.png"), clip={"x": 0, "y": 0, "width": 390, "height": menu["y"] + menu["height"] + 16})
        ctx.close()
        # a press, held: a pointer that can be held down without leaving (a finger's press ends before a shot can be taken)
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        ctx.add_init_script(seen)
        page = ctx.new_page()
        settle(page, args.url + WHERE, 1500)
        page.locator("body > header summary").click()
        page.wait_for_timeout(300)
        link = page.locator("body > header details").get_by_role("link", name="How it works", exact=True)
        box = link.bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.down()
        page.wait_for_timeout(300)
        menu = page.locator("body > header details ul").bounding_box()
        page.screenshot(path=out("header-390.png"), clip={"x": 0, "y": 0, "width": 390, "height": menu["y"] + menu["height"] + 16})
        page.mouse.move(380, 800)          # let go away from the link, so nothing opens
        page.mouse.up()
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        tab = page.locator('nav[aria-label="Report"]').get_by_role("link", name="Plan", exact=True)
        box = tab.bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.down()
        page.wait_for_timeout(300)
        strip(page, 'nav[aria-label="Report"]', out("bar-390.png"))
        page.mouse.move(380, 800)
        page.mouse.up()
        ctx.close()
        browser.close()
    print(f"the folder's PNGs, full colour, lossless: {lossless(args.out)} KB in all")
    return 0


if __name__ == "__main__":
    sys.exit(main())
