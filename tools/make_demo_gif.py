"""The README's walkthrough GIF (docs/demo.gif) and screenshots (docs/screenshots/), from the samples.

Dev-only (requirements-dev.txt: Playwright, and ffmpeg from imageio-ffmpeg). With the web app running:
    cd web && npm run build && npm run start -- --port 3210
    python tools/make_demo_gif.py [--url http://localhost:3210] [--gif-only | --shots-only]

The walkthrough, at 1280x800: Home, Where to open with one slider moved, then the University District report:
Summary, Competition, Customers and Plan. Frames are screenshots taken as the page moves (crisp text, real
timing), joined by ffmpeg with their own durations, then cut to 12 frames a second, at most 1000 pixels wide,
with one palette for the whole GIF. It must come out under 8 MB.

The screenshots: summary, where-to-open, competition, customers (what costs stars), plan (the money check) at
1280x800, and phone-summary at 390x844 (twice the pixels, for a sharp phone shot). Only the samples are shown:
no live run, no key, no API call. The maps ask OpenFreeMap for tiles.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT = "/report/bubble-tea-university-district"
WHERE = "/where/bubble-tea"
GIF = os.path.join(ROOT, "docs", "demo.gif")
SHOTS = os.path.join(ROOT, "docs", "screenshots")
GIF_LIMIT = 8 * 1024 * 1024
LAUNCH = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader"]


class Recorder:
    """Screenshots as the page moves, each with the time it was taken."""

    def __init__(self, page, folder: str):
        self.page, self.folder, self.frames = page, folder, []

    def shot(self) -> None:
        path = os.path.join(self.folder, f"{len(self.frames):05d}.jpg")
        self.page.screenshot(path=path, type="jpeg", quality=92)
        self.frames.append((path, time.monotonic()))

    def hold(self, seconds: float) -> None:
        end = time.monotonic() + seconds
        self.shot()
        while time.monotonic() < end:
            self.shot()

    def scroll_to(self, selector: str, seconds: float, offset: int = 96) -> None:
        """Glide the page so the element's top sits just under the menu."""
        top = self.page.evaluate(f"(o) => document.querySelector({selector!r}).getBoundingClientRect().top + scrollY - o", offset)
        self.scroll_by(top - self.page.evaluate("scrollY"), seconds)

    def scroll_by(self, dy: float, seconds: float) -> None:
        start, t0 = self.page.evaluate("scrollY"), time.monotonic()
        while True:
            k = min(1.0, (time.monotonic() - t0) / seconds)
            ease = 1 - (1 - k) ** 3
            self.page.evaluate(f"window.scrollTo(0, {start + dy * ease})")
            self.shot()
            if k >= 1:
                return

    def click(self, name: str, role: str = "link", seconds: float = 0.0) -> None:
        self.page.get_by_role(role, name=name, exact=True).first.click()
        self.page.wait_for_load_state("load")
        self.page.evaluate("window.scrollTo(0, 0)")
        if seconds:
            self.hold(seconds)

    def drag_slider(self, index: int, to: float, seconds: float) -> None:
        """Drag a range input's thumb to a fraction of its track, with the mouse, as a person would."""
        s = self.page.locator('input[type="range"]').nth(index)
        box = s.bounding_box()
        lo, hi = float(s.get_attribute("min") or 0), float(s.get_attribute("max") or 1)
        value = float(s.input_value())
        y = box["y"] + box["height"] / 2
        x0 = box["x"] + box["width"] * (value - lo) / (hi - lo)
        x1 = box["x"] + box["width"] * to
        self.page.mouse.move(x0, y)
        self.page.mouse.down()
        t0 = time.monotonic()
        while True:
            k = min(1.0, (time.monotonic() - t0) / seconds)
            self.page.mouse.move(x0 + (x1 - x0) * k, y)
            self.shot()
            if k >= 1:
                break
        self.page.mouse.up()

    def concat_list(self, path: str) -> float:
        """An ffmpeg concat list: every frame for as long as it was on screen. Returns the total length."""
        lines, total = [], 0.0
        for i, (frame, t) in enumerate(self.frames):
            nxt = self.frames[i + 1][1] if i + 1 < len(self.frames) else t + 0.5
            lines += [f"file '{frame.replace(os.sep, '/')}'", f"duration {nxt - t:.3f}"]
            total += nxt - t
        lines.append(f"file '{self.frames[-1][0].replace(os.sep, '/')}'")      # the concat demuxer's last frame
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return total


def walkthrough(browser, url: str, folder: str) -> Recorder:
    ctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
    page = ctx.new_page()
    for path in (WHERE, REPORT + "/competition"):                  # warm the map tiles, so no frame waits on them
        page.goto(url + path, wait_until="load")
        page.wait_for_timeout(5000)
    page.goto(url + "/", wait_until="load")
    page.wait_for_timeout(900)
    rec = Recorder(page, folder)
    rec.hold(2.4)                                                   # Home: the promise and the sample
    rec.click("Compare neighborhoods", seconds=1.6)
    rec.scroll_to("#compare", 1.0)                                  # the sliders beside the map
    rec.hold(0.6)
    rec.drag_slider(0, 0.0, 1.0)                                    # People down to nothing: the map and ranking move
    rec.hold(2.2)
    rec.click("Sample report", seconds=2.6)                         # the report: the answer and its conditions
    rec.scroll_to("#reasons", 1.1)
    rec.hold(1.3)
    rec.click("Competition", seconds=3.0)                           # the map beside the shop list
    rec.click("Customers", seconds=0.8)
    rec.scroll_to("#stars", 1.1)                                    # what costs stars
    rec.hold(2.2)
    rec.click("Plan", seconds=0.8)
    rec.scroll_to("#money-check", 1.2)                              # the money check
    rec.hold(2.4)
    ctx.close()
    return rec


def make_gif(rec: Recorder, folder: str, fps: int, width: int) -> int:
    listing = os.path.join(folder, "frames.txt")
    length = rec.concat_list(listing)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    graph = (f"fps={fps},scale={width}:-1:flags=lanczos,split[a][b];"
             "[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle")
    os.makedirs(os.path.dirname(GIF), exist_ok=True)
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listing,
                    "-vf", graph, "-loop", "0", GIF], check=True)
    size = os.path.getsize(GIF)
    print(f"docs/demo.gif: {length:.1f} s, {len(rec.frames)} frames taken, {fps} fps, {width} px wide, {size / 1024 / 1024:.2f} MB")
    return size


def screenshots(browser, url: str) -> None:
    os.makedirs(SHOTS, exist_ok=True)
    ctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
    page = ctx.new_page()
    # (name, page, what to scroll to, how long to wait, a drawer to open first)
    for name, path, anchor, wait, opened in (("summary", REPORT, None, 900, None), ("where-to-open", WHERE, None, 6000, None),
                                             ("proof", REPORT, "#reasons", 900, "#proof-1 summary"),
                                             ("competition", REPORT + "/competition", None, 6000, None),
                                             ("customers", REPORT + "/customers", "#stars", 900, None),
                                             ("plan", REPORT + "/plan", "#money-check", 900, None)):
        page.goto(url + path, wait_until="load")
        page.wait_for_timeout(wait)
        if opened:
            page.click(opened)
            page.wait_for_timeout(500)
        if anchor:
            page.evaluate(f"window.scrollTo(0, document.querySelector({anchor!r}).getBoundingClientRect().top + scrollY - 96)")
            page.wait_for_timeout(700)
        out = os.path.join(SHOTS, f"{name}.png")
        page.screenshot(path=out)
        print(f"docs/screenshots/{name}.png")
    ctx.close()
    phone = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = phone.new_page()
    page.goto(url + REPORT, wait_until="load")
    page.wait_for_timeout(900)
    page.screenshot(path=os.path.join(SHOTS, "phone-summary.png"))
    print("docs/screenshots/phone-summary.png")
    phone.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3210")
    ap.add_argument("--gif-only", action="store_true")
    ap.add_argument("--shots-only", action="store_true")
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--width", type=int, default=1000)
    args = ap.parse_args()
    folder = tempfile.mkdtemp(prefix="demo-gif-")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=LAUNCH)
            if not args.shots_only:
                size = make_gif(walkthrough(browser, args.url, folder), folder, args.fps, args.width)
                if size >= GIF_LIMIT:
                    print("over 8 MB: try --width 900", file=sys.stderr)
                    return 1
            if not args.gif_only:
                screenshots(browser, args.url)
            browser.close()
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
