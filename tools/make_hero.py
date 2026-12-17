"""Make the hero image: docs/brand/hero.png, 1280x640, and the same file as the site's Open Graph image.

Dev-only (requirements-dev.txt: Playwright, Pillow). With the web app running on port 3210:
    python tools/make_hero.py [--url http://localhost:3210]

The logo, one sentence, and the sample's Summary in a simple browser frame, on white. It is the README's first
image, the repository's social preview (GitHub takes up to 1 MB) and what a shared link to the site shows
(web/app/opengraph-image.png, with its alt text beside it). The Summary is the real page, shot from the sample;
the words are set in the site's own faces, and the logo is docs/brand/logo-light.svg.
"""
from __future__ import annotations

import argparse
import base64
import io
import os
import re
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRAND = os.path.join(ROOT, "docs", "brand", "hero.png")
OG = os.path.join(ROOT, "web", "app", "opengraph-image.png")
OG_ALT = os.path.join(ROOT, "web", "app", "opengraph-image.alt.txt")
REPORT = "/report/bubble-tea-university-district"
W, H = 1280, 640
SHOT_W, SHOT_H, FRAME_W = 1056, 664, 684      # the Summary's window, and how wide it is drawn
HEADLINE = "Should you open here?"
LEAD = "Block Scout reads your rivals' reviews and answers first, with proof."
ALT = f"Block Scout. {HEADLINE} {LEAD} Beside it, the sample report's Summary: the question, the answer and the money check."
SITE = "block-scout-seattle.vercel.app"
SIZE_LIMIT = 1_000_000                          # GitHub's limit for a social preview


def logo_svg() -> str:
    with open(os.path.join(ROOT, "docs", "brand", "logo-light.svg"), encoding="utf-8") as f:
        return re.sub(r"<title>.*?</title>|<!--.*?-->", "", f.read(), flags=re.S)


COMPOSE = """([logo, headline, lead, shot, site, frameW, shotH]) => {
  const cs = getComputedStyle(document.body);
  const sans = cs.getPropertyValue('--font-funnel-sans') + ', system-ui, sans-serif';
  const display = cs.getPropertyValue('--font-funnel-display') + ', system-ui, sans-serif';
  const el = document.createElement('div');
  el.id = 'hero';
  el.innerHTML = `
    <style>
      #hero { position: fixed; inset: 0; z-index: 2147483647; background: #fff; color: #0F172A; font-family: ${sans}; }
      #hero .words { position: absolute; left: 64px; top: 0; bottom: 0; width: 430px; display: flex; flex-direction: column; justify-content: center; }
      #hero .logo svg { display: block; height: 44px; width: auto; }
      #hero h1 { margin: 44px 0 0; font: 500 56px/1.04 ${display}; letter-spacing: -.025em; text-wrap: balance; }
      #hero p { margin: 20px 0 0; font: 400 24px/1.36 ${sans}; color: #334155; max-width: 400px; text-wrap: pretty; }
      #hero .frame { position: absolute; right: 48px; top: 50%; width: ${frameW}px; transform: translateY(-50%); border: 1px solid #E4E7EC; border-radius: 14px;
        overflow: hidden; background: #fff; box-shadow: 0 18px 44px rgba(15,23,42,.13), 0 2px 6px rgba(15,23,42,.06); }
      #hero .bar { height: 38px; background: #F6F7F9; border-bottom: 1px solid #E4E7EC; display: flex; align-items: center; gap: 7px; padding: 0 14px; }
      #hero .bar i { width: 10px; height: 10px; border-radius: 50%; background: #CBD5E1; }
      #hero .bar span { margin-left: 14px; flex: 1; max-width: 330px; height: 22px; border-radius: 11px; background: #fff; border: 1px solid #E4E7EC;
        font: 400 12px/20px ${sans}; color: #475569; padding: 0 12px; }
      #hero .frame img { display: block; width: 100%; height: ${shotH}px; }
    </style>
    <div class="words"><div class="logo">${logo}</div><h1>${headline}</h1><p>${lead}</p></div>
    <div class="frame"><div class="bar"><i></i><i></i><i></i><span>${site}</span></div><img alt="" src="${shot}"></div>`;
  document.documentElement.appendChild(el);
  return document.fonts.ready.then(() => new Promise(done => { const img = el.querySelector('img'); img.complete ? done(true) : (img.onload = () => done(true)); }));
}"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3210")
    args = ap.parse_args()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": SHOT_W, "height": SHOT_H}, device_scale_factor=2)
        page = ctx.new_page()
        page.goto(args.url + REPORT, wait_until="networkidle")
        page.evaluate("() => document.fonts.ready")
        page.wait_for_timeout(1600)                       # the answer's arrival, once
        shot = "data:image/png;base64," + base64.b64encode(page.screenshot()).decode()
        ctx.close()
        ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=2)
        page = ctx.new_page()
        page.goto(args.url + "/how-it-works", wait_until="networkidle")     # any page of the site: for its faces
        page.evaluate(COMPOSE, [logo_svg(), HEADLINE, LEAD, shot, SITE, FRAME_W, round(FRAME_W * SHOT_H / SHOT_W)])
        page.wait_for_timeout(300)
        big = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
        browser.close()
    hero = big.resize((W, H), Image.LANCZOS)
    os.makedirs(os.path.dirname(BRAND), exist_ok=True)
    hero.save(BRAND, optimize=True)
    size = os.path.getsize(BRAND)
    if size > SIZE_LIMIT:                               # fewer colours only if it must: the page's colours come first
        hero.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(BRAND, optimize=True)
        size = os.path.getsize(BRAND)
    with open(BRAND, "rb") as src, open(OG, "wb") as dst:
        dst.write(src.read())
    with open(OG_ALT, "w", encoding="utf-8", newline="\n") as f:
        f.write(ALT + "\n")
    print(f"docs/brand/hero.png and web/app/opengraph-image.png: {W}x{H}, {size / 1000:.0f} KB")
    return 0 if size <= SIZE_LIMIT else 1


if __name__ == "__main__":
    sys.exit(main())
