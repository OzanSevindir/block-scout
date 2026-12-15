"""Contrast, measured in the browser on the real background: every piece of text at 4.5:1 (3:1 for large text),
and every edge and mark that carries meaning at 3:1.

Dev-only (requirements-dev.txt): Playwright with Chromium. Usage, with the web app running
(`cd web && npm run build && npm run start -- --port 3210`):
    python tools/check_contrast.py [--url http://localhost:3210] [--only summary,where] [--closed]

For each screen at 1440 and 390 wide, with every drawer opened (pass --closed to leave them shut), the page is
walked in the browser:

  text   every element that holds text of its own: its colour against the background painted behind it (the
         nearest opaque ancestor, with any see-through layers laid over it). Large text (24 px, or 18.66 px bold)
         needs 3:1, the rest 4.5:1.
  icon   every drawn icon (an svg that takes the text colour): 3:1.
  edge   the border of a field, a button, a chip or a badge against the ground it stands on: 3:1. A filled button
         is judged by its fill instead.
  mark   a bar, a meter step, a dot or a swatch (a small element with a fill and no text): its fill against the
         ground: 3:1, unless it carries an edge of its own that does (a light heat step, a map swatch).

A card's hairline is decoration and is not checked: nothing depends on it. What cannot be judged (a colour over
a gradient or a picture, such as a label inside the street map) is counted and listed as "skipped", never passed
silently. Exits 1 on any finding. No API calls.
"""
from __future__ import annotations

import argparse
import os
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT = "/report/bubble-tea-university-district"
SCREENS = [
    ("home", "/"),
    ("building", REPORT + "/building"),
    ("summary", REPORT),
    ("competition", REPORT + "/competition"),
    ("customers", REPORT + "/customers"),
    ("plan", REPORT + "/plan"),
    ("this-week", REPORT + "/this-week"),
    ("where", "/where/bubble-tea"),
    ("how-it-works", "/how-it-works"),
    ("design-system", "/design-system"),
]

PROBE_JS = r"""
() => {
  const canvas = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  // any CSS colour -> [r, g, b, a], by letting the browser paint it
  const memo = new Map();
  const rgba = (c) => {
    if (memo.has(c)) return memo.get(c);
    canvas.clearRect(0, 0, 1, 1);
    canvas.fillStyle = '#000'; canvas.fillStyle = c;
    canvas.fillRect(0, 0, 1, 1);
    const d = canvas.getImageData(0, 0, 1, 1).data;
    const out = c === 'transparent' || /,\s*0\)$|\/\s*0\)$/.test(c) ? [0, 0, 0, 0] : [d[0], d[1], d[2], d[3] / 255];
    memo.set(c, out);
    return out;
  };
  const over = (top, under) => { const a = top[3]; return [top[0] * a + under[0] * (1 - a), top[1] * a + under[1] * (1 - a), top[2] * a + under[2] * (1 - a), 1]; };
  const lum = ([r, g, b]) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const ratio = (a, b) => { const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x); return (hi + 0.05) / (lo + 0.05); };
  const hex = (c) => '#' + c.slice(0, 3).map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');
  // the ground painted behind an element: see-through fills laid over the nearest opaque one. null: a picture or a gradient is in the way
  const ground = (el, self) => {
    const layers = [];
    for (let n = self ? el : el.parentElement; n; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (n.tagName === 'CANVAS' || n.closest('.maplibregl-map')) return null;
      if (s.backgroundImage !== 'none' && !n.classList.contains('hatch') && !n.classList.contains('hatch-neutral')) return null;
      const c = rgba(s.backgroundColor);
      if (c[3] > 0) layers.push(c);
      if (c[3] >= 1) break;
    }
    let base = [255, 255, 255, 1];
    for (let i = layers.length - 1; i >= 0; i--) base = over(layers[i], base);
    return base;
  };
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    for (let n = el; n; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (s.display === 'none' || s.visibility === 'hidden' || parseFloat(s.opacity) === 0) return false;
      if (n.inert || n.getAttribute('aria-hidden') === 'true' && n.tagName !== 'svg' && !n.closest('svg') && n !== el && s.position === 'absolute' && r.width <= 1) return false;
      if (s.clip === 'rect(0px, 0px, 0px, 0px)' || s.clipPath === 'inset(50%)') return false;      // sr-only
      if (n.tagName === 'DETAILS' && !n.open && !(el.closest('summary') && el.closest('details') === n)) return false;
    }
    return true;
  };
  const where = (el) => {
    const card = el.closest('section, article, li, tr, header, footer, nav');
    const head = card && card.querySelector('h1, h2, h3, th, p');
    return ((head && head.textContent) || el.textContent || el.className || '').toString().trim().replace(/\s+/g, ' ').slice(0, 44);
  };
  const out = { text: 0, icon: 0, edge: 0, mark: 0, skipped: [], low: [] };
  const judge = (kind, el, fg, bg, floor, what) => {
    out[kind] += 1;
    if (!bg) { out.skipped.push(`${kind}: ${what}`); return; }
    const colour = fg[3] < 1 ? over(fg, bg) : fg;
    const r = ratio(colour, bg);
    if (r < floor - 0.005) out.low.push(`${kind} ${r.toFixed(2)}:1 (needs ${floor}) ${hex(colour)} on ${hex(bg)}: ${what}`);
  };
  const HAIRLINE = getComputedStyle(document.documentElement).getPropertyValue('--border').trim().toLowerCase();
  const shadowEdge = (s) => { const m = s.boxShadow && s.boxShadow !== 'none' && s.boxShadow.match(/(rgba?\([^)]+\)|color\([^)]+\))[^,]*inset|inset[^,]*(rgba?\([^)]+\)|color\([^)]+\))/); return m ? rgba(m[1] || m[2]) : null; };
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('.maplibregl-map, nextjs-portal, script, style, noscript')) continue;
    const s = getComputedStyle(el);
    const tag = el.tagName.toLowerCase();
    // ---- text
    const own = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim().length > 0);
    if (own && tag !== 'option' && shown(el)) {
      const size = parseFloat(s.fontSize), bold = parseInt(s.fontWeight, 10) >= 700;
      const floor = size >= 24 || (size >= 18.66 && bold) ? 3 : 4.5;
      if (!(el.disabled || el.closest('[disabled], [aria-disabled=true]')))
        judge('text', el, rgba(s.color), ground(el, true), floor, `"${el.textContent.trim().replace(/\s+/g, ' ').slice(0, 40)}"`);
    }
    // ---- icon
    if (tag === 'svg' && shown(el) && (el.getAttribute('stroke') === 'currentColor' || el.getAttribute('fill') === 'currentColor'))
      judge('icon', el, rgba(s.color), ground(el, false), 3, `icon in ${where(el)}`);
    // ---- edge: a field, a button, a chip, a badge
    const bordered = parseFloat(s.borderTopWidth) > 0 && s.borderTopStyle !== 'none';
    const isControl = ['input', 'select', 'textarea', 'button'].includes(tag) || el.getAttribute('role') === 'button';
    const isChip = /\brounded-chip\b|\brank-badge\b/.test(el.className.toString());
    if (bordered && (isControl || isChip) && shown(el) && el.type !== 'range') {
      const outside = ground(el, false);
      const fill = rgba(s.backgroundColor);
      const filled = outside && fill[3] >= 1 && ratio(fill, outside) >= 3;      // a filled button is judged by its fill
      const edge = rgba(s.borderTopColor);
      // a chip's edge is read against its own tint as well as the ground round it: the better of the two is what the eye uses
      const inside = fill[3] > 0 && outside ? over(fill, outside) : outside;
      if (!filled && outside) {
        const best = Math.max(ratio(edge[3] < 1 ? over(edge, outside) : edge, outside), inside ? ratio(edge[3] < 1 ? over(edge, inside) : edge, inside) : 0);
        out.edge += 1;
        if (best < 2.995) out.low.push(`edge ${best.toFixed(2)}:1 (needs 3) ${hex(edge)} on ${hex(outside)}: ${tag} in ${where(el)}`);
      } else if (!outside) { out.edge += 1; out.skipped.push(`edge: ${tag} in ${where(el)}`); } else out.edge += 1;
    }
    // ---- mark: a small filled thing with no text (a bar, a meter step, a dot, a swatch)
    const r = el.getBoundingClientRect();
    const small = r.width >= 2 && r.height >= 2 && (r.height <= 16 || r.width <= 16) && r.width * r.height <= 16 * 2000;
    if (small && !isControl && el.children.length <= 1 && !el.textContent.trim() && !el.closest('svg') && shown(el) && !el.classList.contains('skeleton')) {
      const fill = rgba(s.backgroundColor);
      if (fill[3] >= 0.99) {
        const bg = ground(el, false);
        const sameAsHairline = hex(fill) === HAIRLINE;
        const edge = shadowEdge(s) || (bordered ? rgba(s.borderTopColor) : null);
        if (bg && !sameAsHairline) {
          out.mark += 1;
          const best = Math.max(ratio(fill, bg), edge ? ratio(edge[3] < 1 ? over(edge, bg) : edge, bg) : 0);
          if (ratio(fill, bg) > 1.02 && best < 2.995) out.low.push(`mark ${best.toFixed(2)}:1 (needs 3) ${hex(fill)} on ${hex(bg)}: in ${where(el)}`);
        }
      }
    }
  }
  return out;
}
"""

OPEN_JS = "() => { document.querySelectorAll('details').forEach((d) => { if (!d.closest('header')) d.open = true; }); }"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3210")
    ap.add_argument("--only", default="", help="comma-separated screen names")
    ap.add_argument("--closed", action="store_true", help="leave the drawers shut")
    args = ap.parse_args()
    only = {x for x in args.only.split(",") if x}
    findings: list[str] = []
    skipped: set[str] = set()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        for width, height in ((1440, 900), (390, 844)):
            ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, is_mobile=width < 500, has_touch=width < 500,
                                      reduced_motion="reduce")
            ctx.add_init_script("try { sessionStorage.setItem('bs-chat-seen', '1') } catch (e) {}")
            page = ctx.new_page()
            for name, path in SCREENS:
                if only and name not in only:
                    continue
                page.goto(args.url + path, wait_until="load")
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(900)
                # open what "Show more" holds back (a button that opens in place, not one that opens a panel over the page)
                page.evaluate("""() => document.querySelectorAll('main button[aria-expanded="false"]:not([aria-haspopup])').forEach((b) => b.click())""")
                if not args.closed:
                    page.evaluate(OPEN_JS)
                page.wait_for_timeout(500)
                got = page.evaluate(PROBE_JS)
                low = sorted(set(got["low"]))
                skipped.update(f"{name}: {x}" for x in got["skipped"])
                print(f"{name:14} {width}: text {got['text']:4}  icons {got['icon']:3}  edges {got['edge']:3}  marks {got['mark']:3}  "
                      f"low {len(low)}  skipped {len(set(got['skipped']))}")
                findings += [f"{name} {width}: {x}" for x in low]
            ctx.close()
        browser.close()
    if skipped:
        print(f"\nSkipped (a picture or a gradient behind it, so no single ground to measure against): {len(skipped)}")
        for x in sorted(skipped)[:12]:
            print("  " + x)
    print(f"\n{len(findings)} finding(s)")
    for x in findings[:80]:
        print("  " + x)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
