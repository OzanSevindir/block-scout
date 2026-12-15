"""Rebuild the three logo options: dark marks, lockups with the outlined wordmark, and the comparison sheet.

Dev-only, and not in requirements.txt. It needs:
  - fonttools, to pin Funnel Display at weight 500 and outline "Block Scout" to paths
    (pip install fonttools), and uharfbuzz for the font's own kerning (pip install uharfbuzz;
    without it the letters are placed by their advance widths alone, and the script says so);
  - Funnel Display's variable TTF (OFL, github.com/google/fonts, ofl/funneldisplay/FunnelDisplay[wght].ttf),
    kept outside the repo and passed with --font;
  - Playwright with Chromium for the sheet (requirements-dev.txt). When this Python has no Playwright,
    the sheet is drawn by the repo's own .venv.

Usage:
    python tools/make_logo_options.py --font "path/to/FunnelDisplay[wght].ttf"
    python tools/make_logo_options.py --only sheet

Hand-drawn, and never written by this script: docs/brand/options/{a-your-block,b-survey-sheet,c-storefront}-mark.svg.
Written from them: each mark's -mark-dark.svg, -lockup-light.svg and -lockup-dark.svg, and
docs/design/d1/logo-options.png. No text element and no font reference reaches an SVG: GitHub draws SVG
without web fonts.
"""
from __future__ import annotations

import argparse
import io
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OPTIONS = os.path.join(ROOT, "docs", "brand", "options")
SHEET = os.path.join(ROOT, "docs", "design", "d1", "logo-options.png")

# (file stem, label on the sheet, empty margin inside the mark's 64 x 64 box)
MARKS = [
    ("a-your-block", "A. Your block", 4),
    ("b-survey-sheet", "B. Survey sheet", 0),
    ("c-storefront", "C. Storefront", 0),
]

INK, COBALT = "#0F172A", "#1F2DE6"              # the light versions use these two only
ON_DARK, COBALT_ON_DARK = "#F8FAFC", "#525EFF"  # the dark versions, on GitHub's dark background
GITHUB_DARK = "#0d1117"
BACKGROUNDS = [("#FFFFFF", "light"), ("#F6F7F9", "light"), (GITHUB_DARK, "dark")]
MIN_CONTRAST = 3.0

TEXT = "Block Scout"
WEIGHT = 500
TRACKING_EM = -0.02     # letter-spacing
CAP_SHARE = 0.5         # the wordmark's cap height, as a share of the mark's height
GAP_SHARE = 0.35        # mark to wordmark, as a share of the mark's width
CLEAR_SHARE = 0.125     # clear space kept inside the lockup's own box, on every side
SIZES = [16, 32, 64]
TITLE = "Block Scout"


def luminance(color: str) -> float:
    """WCAG relative luminance of #RRGGBB."""
    parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def num(value: float) -> str:
    """A coordinate with at most two decimals and no trailing zeros."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def on_dark(svg: str) -> str:
    return svg.replace(INK, ON_DARK).replace(COBALT, COBALT_ON_DARK)


def mark_body(svg: str) -> str:
    """The drawing inside a mark's <svg>, without its title and comments."""
    inner = re.search(r"<svg[^>]*>(.*)</svg>", svg, re.S).group(1)
    inner = re.sub(r"<title>.*?</title>|<!--.*?-->", "", inner, flags=re.S)
    return "\n".join(line.rstrip() for line in inner.splitlines() if line.strip())


def wordmark(font_path: str) -> dict:
    """Outline TEXT at WEIGHT: one path string per letter in font units (y up, baseline 0), plus its metrics."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer

    font = instancer.instantiateVariableFont(TTFont(font_path), {"wght": WEIGHT})
    upem = font["head"].unitsPerEm
    glyphs = font.getGlyphSet()
    tracking = TRACKING_EM * upem
    try:
        import uharfbuzz as hb
    except ImportError:
        hb = None
    placed = []                              # (glyph name, x, y)
    x = 0.0
    if hb:
        data = io.BytesIO()
        font.save(data)
        hb_font = hb.Font(hb.Face(data.getvalue()))
        buf = hb.Buffer()
        buf.add_str(TEXT)
        buf.guess_segment_properties()
        hb.shape(hb_font, buf, {"kern": True, "liga": False})
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            placed.append((font.getGlyphName(info.codepoint), x + pos.x_offset, pos.y_offset))
            x += pos.x_advance + tracking
    else:
        cmap = font.getBestCmap()
        for char in TEXT:
            name = cmap[ord(char)]
            placed.append((name, x, 0))
            x += font["hmtx"][name][0] + tracking
    letters = []
    bounds = BoundsPen(glyphs)
    for name, gx, gy in placed:
        rec = RecordingPen()
        glyphs[name].draw(rec)
        if rec.value:
            letters.append((rec.value, gx, gy))
            rec.replay(TransformPen(bounds, (1, 0, 0, 1, gx, gy)))
    return {"letters": letters, "bounds": bounds.bounds, "upem": upem, "glyphs": glyphs,
            "cap_height": font["OS/2"].sCapHeight, "shaped": bool(hb)}


def wordmark_path(word: dict, scale: float, left: float, baseline: float) -> str:
    """The wordmark as SVG path data, one line per letter: its ink starts at `left` and stands on `baseline`."""
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen

    shift = left - word["bounds"][0] * scale
    lines = []
    for outline, gx, gy in word["letters"]:
        pen = SVGPathPen(word["glyphs"], ntos=num)
        to_svg = TransformPen(pen, (scale, 0, 0, -scale, shift + gx * scale, baseline - gy * scale))
        for operator, operands in outline:
            getattr(to_svg, operator)(*operands)
        lines.append(pen.getCommands())
    return "\n".join(lines)


def lockup(mark_svg: str, margin: int, word: dict, ink: str) -> str:
    """The mark, then the wordmark to its right on the same centre line, with clear space around both."""
    size = 64 - 2 * margin                  # the mark's drawn height and width
    clear = round(size * CLEAR_SHARE)
    gap = round(size * GAP_SHARE)
    cap = size * CAP_SHARE
    scale = cap / word["cap_height"]
    left = clear + size + gap
    baseline = clear + size / 2 + cap / 2   # the capitals' middle sits on the mark's middle
    x_min, _, x_max, _ = word["bounds"]
    width = left + (x_max - x_min) * scale + clear
    width = int(width) + (width > int(width))
    height = size + 2 * clear
    body = "\n".join("  " + line for line in mark_body(mark_svg).splitlines())
    path = wordmark_path(word, scale, left, baseline).replace("\n", "\n    ")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img">
  <title>{TITLE}</title>
  <!-- Made by tools/make_logo_options.py: the mark, then "{TEXT}" in Funnel Display {WEIGHT}, outlined, one line a letter. -->
  <g transform="translate({clear - margin} {clear - margin})">
{body}
  </g>
  <path fill="{ink}" d="
    {path}"/>
</svg>
"""


def build_svgs(font_path: str) -> None:
    word = wordmark(font_path)
    print("wordmark:", "shaped with HarfBuzz (the font's kerning)" if word["shaped"]
          else "advance widths only, no kerning (uharfbuzz is not installed)",
          f"plus {TRACKING_EM} em letter-spacing")
    for stem, _, margin in MARKS:
        with open(os.path.join(OPTIONS, f"{stem}-mark.svg"), encoding="utf-8") as fh:
            light = fh.read()
        outputs = {
            f"{stem}-mark-dark.svg": on_dark(light).replace(
                "<title>", f"<!-- Made by tools/make_logo_options.py from {stem}-mark.svg, for {GITHUB_DARK}. -->\n  <title>", 1),
            f"{stem}-lockup-light.svg": lockup(light, margin, word, INK),
            f"{stem}-lockup-dark.svg": lockup(on_dark(light), margin, word, ON_DARK),
        }
        for name, svg in outputs.items():
            with open(os.path.join(OPTIONS, name), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(svg)
            print("wrote", os.path.relpath(os.path.join(OPTIONS, name), ROOT), f"{len(svg.encode('utf-8')):,} bytes")


def problems() -> list[str]:
    """What must never be in a logo file, and the colours each version may use."""
    found = []
    for stem, _, _ in MARKS:
        for kind in ("mark", "mark-dark", "lockup-light", "lockup-dark"):
            name = f"{stem}-{kind}.svg"
            path = os.path.join(OPTIONS, name)
            if not os.path.exists(path):
                found.append(f"{name}: missing")
                continue
            with open(path, encoding="utf-8") as fh:
                svg = fh.read()
            for banned in ("<text", "font-family", "<image", "href=", "<script", "Gradient", "filter"):
                if banned in svg:
                    found.append(f"{name}: holds {banned}")
            allowed = {ON_DARK, COBALT_ON_DARK} if "dark" in kind else {INK, COBALT}
            for color in set(re.findall(r"#[0-9A-Fa-f]{6}\b", re.sub(r"<!--.*?-->", "", svg, flags=re.S))):
                if color not in allowed:
                    found.append(f"{name}: colour {color}")
            if "<title>" not in svg or 'role="img"' not in svg:
                found.append(f"{name}: no title or role")
    return found


def sheet_html() -> str:
    def uri(name: str) -> str:
        return pathlib.Path(os.path.join(OPTIONS, name)).as_uri()

    blocks = []
    for stem, label, _ in MARKS:
        sizes = ""
        for tone, name in (("light", f"{stem}-mark.svg"), ("dark", f"{stem}-mark-dark.svg")):
            cells = "".join(
                f'<figure><span class="box"><img src="{uri(name)}" width="{s}" height="{s}" alt=""></span>'
                f"<figcaption>{s} px</figcaption></figure>" for s in SIZES)
            sizes += f'<div class="sizes {tone}">{cells}</div>'
        lockups = ""
        for color, tone in BACKGROUNDS:
            lockups += (f'<figure class="tile {tone}" style="background:{color}">'
                        f'<img src="{uri(f"{stem}-lockup-{tone}.svg")}" height="60" alt="">'
                        f"<figcaption>{tone} lockup on {color}</figcaption></figure>")
        blocks.append(f'<section><h2>{label}</h2><div class="row"><div class="marks">{sizes}</div>{lockups}</div></section>')
    ratio = contrast(COBALT_ON_DARK, GITHUB_DARK)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Block Scout logo options</title>
<style>
  * {{ box-sizing: border-box; margin: 0; }}
  body {{ width: 1280px; padding: 32px 36px 28px; background: #FFFFFF; color: #1F2328;
         font: 13px/1.4 system-ui, -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; }}
  h1 {{ font-size: 20px; font-weight: 600; }}
  p {{ color: #59636E; margin-top: 4px; }}
  section {{ margin-top: 28px; }}
  h2 {{ font-size: 15px; font-weight: 600; margin-bottom: 10px; }}
  .row {{ display: grid; grid-template-columns: 228px repeat(3, 1fr); gap: 12px; }}
  .marks {{ display: grid; grid-template-rows: 1fr 1fr; border: 1px solid #D1D9E0; border-radius: 6px; overflow: hidden; }}
  .sizes {{ display: flex; align-items: flex-end; justify-content: space-around; padding: 14px 10px 8px; }}
  .sizes.dark, .tile.dark {{ background: {GITHUB_DARK}; color: #9198A1; }}
  .sizes figure {{ display: flex; flex-direction: column; align-items: center; gap: 6px; }}
  .box {{ display: flex; align-items: center; justify-content: center; height: 64px; }}
  .box img, .tile img {{ display: block; }}
  figcaption {{ font-size: 11px; color: #59636E; }}
  .dark figcaption {{ color: #9198A1; }}
  .tile {{ position: relative; display: flex; align-items: center; justify-content: center; min-height: 200px;
           border: 1px solid #D1D9E0; border-radius: 6px; }}
  .tile figcaption {{ position: absolute; left: 12px; bottom: 8px; }}
</style></head><body>
<h1>Block Scout: three logo options</h1>
<p>Each mark at 16, 32 and 64 px (light and dark version), then its lockup on white, light grey and GitHub dark.
Wordmark: Funnel Display {WEIGHT}, outlined. Light: {INK} and {COBALT}. Dark: {ON_DARK} and {COBALT_ON_DARK}
({ratio:.2f} to 1 on {GITHUB_DARK}).</p>
{"".join(blocks)}
</body></html>
"""


def build_sheet() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        for candidate in (os.path.join(ROOT, ".venv", "Scripts", "python.exe"), os.path.join(ROOT, ".venv", "bin", "python")):
            if os.path.exists(candidate) and os.path.abspath(candidate) != os.path.abspath(sys.executable):
                sys.stdout.flush()
                return subprocess.call([candidate, os.path.abspath(__file__), "--only", "sheet"])
        print("The sheet needs Playwright with Chromium (requirements-dev.txt); run --only sheet with a Python that has it.")
        return 1
    os.makedirs(os.path.dirname(SHEET), exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        page_file = os.path.join(folder, "logo-options.html")
        with open(page_file, "w", encoding="utf-8") as fh:
            fh.write(sheet_html())
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=2)
            page.goto(pathlib.Path(page_file).as_uri(), wait_until="load")
            page.screenshot(path=SHEET, full_page=True)
            browser.close()
    print("wrote", os.path.relpath(SHEET, ROOT))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--font", help="Funnel Display's variable TTF (kept outside the repo)")
    ap.add_argument("--only", choices=["svgs", "sheet"], help="rebuild one half (default: both)")
    args = ap.parse_args()
    ratio = contrast(COBALT_ON_DARK, GITHUB_DARK)
    if ratio < MIN_CONTRAST:
        print(f"{COBALT_ON_DARK} is {ratio:.2f} to 1 on {GITHUB_DARK}: under {MIN_CONTRAST}")
        return 1
    if args.only != "sheet":
        if not args.font:
            ap.error("--font is needed to outline the wordmark (or pass --only sheet)")
        build_svgs(args.font)
        print(f"cobalt on dark: {COBALT_ON_DARK}, {ratio:.2f} to 1 on {GITHUB_DARK}")
    found = problems()
    for line in found:
        print("problem:", line)
    if found:
        return 1
    if args.only != "svgs":
        return build_sheet()
    return 0


if __name__ == "__main__":
    sys.exit(main())
