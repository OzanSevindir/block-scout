"""Screenshot the Block Scout UI in demo mode with headless Chromium (Playwright).

Dev-only tool, not an app dependency:
    pip install playwright && python -m playwright install chromium
Usage (with `streamlit run app.py` running in legacy/):
    python legacy/tools/shoot.py [--url http://localhost:8501] [--sizes 1600x1000,1280x800]

Clicks Run (demo mode replays the latest saved run, no API calls), waits for the replay to finish,
clicks through every tab and sub-tab, and saves full-page PNGs to shots/{W}x{H}-{tab}.png.
It never clicks "Check rivals now" (that button makes live API calls).
"""
from __future__ import annotations

import argparse
import io
import os
import re
import sys

from PIL import Image
from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the repo root
OUT = os.path.join(ROOT, "shots")
TOP_TABS = ["Open a business", "Run your business"]
OPEN_SUBTABS = ["Overview", "Competition", "Customers", "Gaps", "Plan"]

HEIGHT_JS = """() => Math.max(...[document.body, document.documentElement,
  document.querySelector('[data-testid="stMain"]'), document.querySelector('[data-testid="stAppViewContainer"]'),
  document.querySelector('section.main')].filter(Boolean).map(e => e.scrollHeight))"""


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


SCROLLER_JS = """() => {
  const c = [...document.querySelectorAll('[data-testid="stMain"],[data-testid="stAppViewContainer"],section.main')]
    .find(e => e.scrollHeight > e.clientHeight + 5);
  if (!c) return null;
  c.setAttribute('data-shoot', '1');
  return [c.scrollHeight, c.clientHeight, Math.round(c.getBoundingClientRect().top)];
}"""
MAX_TILE = 6000  # Chromium wraps captures taller than ~8000 px, so stitch tiles instead


def snap(page, path: str, w: int, h: int) -> None:
    page.wait_for_timeout(700)
    full = int(page.evaluate(HEIGHT_JS))
    vh = min(max(h, full), MAX_TILE)
    page.set_viewport_size({"width": w, "height": vh})
    page.wait_for_timeout(1800)  # let charts and the map re-layout
    info = page.evaluate(SCROLLER_JS) if full > vh else None
    if not info:
        page.screenshot(path=path)
    else:
        scroll_h, client_h, top = info
        canvas = Image.new("RGB", (w, top + scroll_h))
        y, first = 0, True
        while True:
            actual = page.evaluate(f"(() => {{ const c = document.querySelector('[data-shoot]'); c.scrollTop = {y}; return c.scrollTop; }})()")
            page.wait_for_timeout(600)
            tile = Image.open(io.BytesIO(page.screenshot()))
            if first:
                canvas.paste(tile.crop((0, 0, w, top)), (0, 0))
                first = False
            canvas.paste(tile.crop((0, top, w, top + client_h)), (0, top + int(actual)))
            if actual + client_h >= scroll_h - 1:
                break
            y = int(actual) + client_h
        canvas.save(path)
    page.set_viewport_size({"width": w, "height": h})
    print("saved", os.path.relpath(path, ROOT))


def tab(page, name: str):
    loc = page.locator('[role="tab"]', has_text=name)
    return loc.first if loc.count() else None


def shoot(url: str, w: int, h: int) -> list[str]:
    saved = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        page.goto(url, wait_until="networkidle")
        run_btn = page.get_by_role("button", name=re.compile(r"(^|\s)Run$"))  # label may carry an icon ligature
        run_btn.wait_for(timeout=60000)
        run_btn.click()
        page.get_by_text("Done:", exact=False).first.wait_for(timeout=120000)
        try:  # let the script finish and toasts go away
            page.locator('[data-testid="stStatusWidget"]').wait_for(state="detached", timeout=20000)
        except PWTimeout:
            pass
        for btn in page.locator('[data-testid="stToast"] button').all():  # close toasts so they don't cover content
            try:
                btn.click(timeout=2000)
            except PWTimeout:
                pass
        page.wait_for_timeout(800)
        for top in TOP_TABS:
            t = tab(page, top)
            if t is None:
                continue
            t.click()
            page.wait_for_timeout(500)
            subs = [s for s in OPEN_SUBTABS if tab(page, s) is not None] if top == TOP_TABS[0] else []
            if not subs:
                path = os.path.join(OUT, f"{w}x{h}-{_slug(top)}.png")
                snap(page, path, w, h)
                saved.append(path)
                continue
            for s in subs:
                tab(page, s).click()
                path = os.path.join(OUT, f"{w}x{h}-{_slug(top)}-{_slug(s)}.png")
                snap(page, path, w, h)
                saved.append(path)
        browser.close()
    return saved


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:8501")
    ap.add_argument("--sizes", default="1600x1000,1280x800")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    for size in args.sizes.split(","):
        w, h = (int(x) for x in size.lower().split("x"))
        shoot(args.url, w, h)
    return 0


if __name__ == "__main__":
    sys.exit(main())
