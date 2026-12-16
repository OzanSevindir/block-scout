"""Optical balance, measured in the browser (D2b): what the eye reads as off-centre or off-line.

Dev-only (requirements-dev.txt): Playwright with Chromium. Usage, with the web app running
(`cd web && npm run build && npm run start -- --port 3210`):
    python tools/check_optics.py [--url http://localhost:3210] [--only band,baseline,icons,chips,hero,edges] [-v]

  band      Home's "Try your own idea": the block's centre is on the page's centre (2 px, also at 1920), its heading,
            sentence and button start on its left edge, and from 1280 the sentence is one line that ends on the
            column's right line
  baseline  the sentence's words, the text of its two fields and the "?" stand on one baseline (1 px)
  icons     an icon alone in a tile or a button has its drawing (not its box) on the box's centre (0.75 px); an
            icon beside words has its drawing between the middle of the small letters and the middle of the capitals
  chips     a chip, a badge or a pill has the same space left of its first mark as right of its last (1.5 px), from
            the ink, not from the boxes
  hero      Home's stage (its frame and every piece that breaks out of it) is centred on the centre line of the
            headline block, at 1440 and at 1024 (2 px), and each proof chip stands 16 px or more clear of the
            question and of the answer
  edges     section heads, cards and lists start on the page's left line at every size: nothing starts a few pixels
            off it

Exits 1 on a finding. No API calls.
"""
from __future__ import annotations

import argparse
import sys

from playwright.sync_api import sync_playwright

REPORT = "/report/bubble-tea-university-district"
SCREENS = [
    ("home", "/"),
    ("summary", REPORT),
    ("competition", REPORT + "/competition"),
    ("customers", REPORT + "/customers"),
    ("plan", REPORT + "/plan"),
    ("this-week", REPORT + "/this-week"),
    ("where", "/where/bubble-tea"),
    ("how-it-works", "/how-it-works"),
]
SIZES = [(1920, 1080), (1440, 900), (1024, 768), (768, 1024), (390, 844), (320, 640)]

HELPERS = r"""
window.__optics = (() => {
  const canvas = document.createElement('canvas').getContext('2d');
  const shown = (el) => {
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    if (!(r.width > 0 && r.height > 0) || cs.visibility === 'hidden' || el.closest('[hidden], .sr-only')) return false;
    const closed = el.closest('details:not([open])');          // what a closed drawer holds keeps its boxes
    return !(closed && !el.closest('summary'));
  };
  const fontOf = (cs) => `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
  // the baseline of the first line of text in an element: the top of its first run of words plus the font's
  // ascent (a run's box is the font's ascent and descent, whatever the line height). Nothing is added to the page.
  const baselineOf = (el) => {
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, { acceptNode: (n) => n.nodeValue.trim() && !n.parentElement.closest('.sr-only') ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP });
    const node = walker.nextNode();
    if (!node) return null;
    const range = document.createRange(); range.selectNodeContents(node);
    const first = [...range.getClientRects()].find((r) => r.width > 0); if (!first) return null;
    const cs = getComputedStyle(node.parentElement);
    canvas.font = fontOf(cs);
    const m = canvas.measureText('Hx');
    return { y: first.top + m.fontBoundingBoxAscent, x: canvas.measureText('x').actualBoundingBoxAscent, cap: canvas.measureText('H').actualBoundingBoxAscent, top: first.top, bottom: first.bottom };
  };
  // the baseline of a one-line field's text: its line is centred in its content box
  const fieldBaseline = (input) => {
    const r = input.getBoundingClientRect(); const cs = getComputedStyle(input);
    const top = r.top + parseFloat(cs.borderTopWidth) + parseFloat(cs.paddingTop);
    const h = r.height - parseFloat(cs.borderTopWidth) - parseFloat(cs.borderBottomWidth) - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
    canvas.font = fontOf(cs);
    const m = canvas.measureText('Hx');
    return top + h / 2 + (m.fontBoundingBoxAscent - m.fontBoundingBoxDescent) / 2;
  };
  // where an icon's drawing is, on the screen (its strokes included)
  const inkOf = (svg) => {
    const r = svg.getBoundingClientRect();
    let bb; try { bb = svg.getBBox(); } catch (e) { return null; }
    const vb = svg.viewBox.baseVal; const w = vb && vb.width ? vb.width : r.width; const hgt = vb && vb.height ? vb.height : r.height;
    const sx = r.width / w, sy = r.height / hgt;
    const cs = getComputedStyle(svg);
    const stroke = cs.stroke !== 'none' && svg.getAttribute('stroke') !== 'none' ? (parseFloat(svg.getAttribute('stroke-width') || cs.strokeWidth) || 0) : 0;
    const pad = svg.classList.contains('lucide') ? stroke / 2 : 0;
    const x0 = (vb ? vb.x : 0), y0 = (vb ? vb.y : 0);
    return { left: r.left + (bb.x - x0 - pad) * sx, right: r.left + (bb.x - x0 + bb.width + pad) * sx, top: r.top + (bb.y - y0 - pad) * sy, bottom: r.top + (bb.y - y0 + bb.height + pad) * sy };
  };
  // the square an icon's drawing lives in (the icon set keeps two of its 24 units clear on every side), strokes
  // included: what a padding is measured to, so a narrow glyph (a dash, a check) does not read as more padding
  const liveOf = (svg) => {
    const r = svg.getBoundingClientRect();
    if (!svg.classList.contains('lucide')) return r;
    const stroke = parseFloat(svg.getAttribute('stroke-width') || '2') || 0;
    const inset = (2 - stroke / 2) * (r.width / 24);
    return { left: r.left + inset, right: r.right - inset, top: r.top + inset, bottom: r.bottom - inset, width: r.width - 2 * inset, height: r.height - 2 * inset };
  };
  const textRects = (el) => {
    const out = [];
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      if (!n.nodeValue.trim() || n.parentElement.closest('.sr-only')) continue;
      const range = document.createRange(); range.selectNodeContents(n);
      // the words only: a text node's first and last spaces are not ink
      const text = n.nodeValue; const a = text.length - text.trimStart().length; const b = text.trimEnd().length;
      range.setStart(n, a); range.setEnd(n, b);
      for (const r of range.getClientRects()) if (r.width > 1.5) out.push(r);
    }
    return out;
  };
  const name = (el) => `${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''} "${(el.innerText || el.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ').slice(0, 40)}"`;
  return { shown, baselineOf, fieldBaseline, inkOf, liveOf, textRects, name };
})();
"""

BAND = r"""() => {
  const o = window.__optics; const head = document.getElementById('own-idea'); if (!head) return null;
  const section = head.closest('section'); const band = section.getBoundingClientRect(); const mid = band.left + band.width / 2;
  const form = head.closest('form'); const block = head.parentElement; const b = block.getBoundingClientRect();
  const column = block.closest('.wrap').getBoundingClientRect();
  const sentence = block.querySelector(':scope > div');
  // the sentence's ink: its words and its two fields
  const boxes = [...o.textRects(sentence), ...[...sentence.querySelectorAll('input')].map((x) => x.getBoundingClientRect()).filter((r) => r.width > 2)];
  const lines = [];
  for (const box of boxes.sort((x, y) => x.top - y.top)) { const m = box.top + box.height / 2; const line = lines.find((l) => Math.abs(l.mid - m) < 30); if (line) line.boxes.push(box); else lines.push({ mid: m, boxes: [box] }); }
  const left = (el) => Math.min(...o.textRects(el).map((r) => r.left));
  const button = form.querySelector('button[type=submit]');
  const pad = getComputedStyle(section);
  return { off: +(b.left + b.width / 2 - mid).toFixed(2), width: b.width, column: column.width, inColumn: b.left >= column.left - 0.5 && b.right <= column.right + 0.5,
           lines: lines.length, sentenceRight: +(Math.max(...boxes.map((x) => x.right)) - column.right).toFixed(2),
           lefts: [['the heading', left(head)], ['the line under it', left(head.nextElementSibling)], ...lines.map((l, i) => [`sentence line ${i + 1}`, Math.min(...l.boxes.map((x) => x.left))]), ['the button', button.getBoundingClientRect().left]].map(([what, x]) => ({ what, off: +(x - b.left).toFixed(2) })),
           padTop: pad.paddingTop, padBottom: pad.paddingBottom };
}"""

BASELINE = r"""() => {
  const o = window.__optics; const head = document.getElementById('own-idea'); if (!head) return null;
  const out = [];
  for (const line of head.parentElement.querySelectorAll(':scope > div > span')) {
    const parts = [];
    const walk = (el) => { for (const c of el.children) { if (c.matches('span') && !c.querySelector('input, span') && c.innerText.trim()) { const b = o.baselineOf(c); parts.push({ what: c.innerText.trim(), y: b.y }); } else if (c.matches('input')) parts.push({ what: 'field: ' + c.getAttribute('aria-label'), y: o.fieldBaseline(c), top: c.getBoundingClientRect().top }); else walk(c); } };
    walk(line);
    // on a phone the words and the field are on lines of their own: only what shares a line is compared
    const groups = [];
    for (const p of parts) { const g = groups.find((x) => Math.abs(x[0].y - p.y) < 20); if (g) g.push(p); else groups.push([p]); }
    for (const g of groups) if (g.length > 1) out.push(g.map((p) => ({ what: p.what, y: +p.y.toFixed(2) })));
  }
  return out;
}"""

ICONS = r"""() => {
  const o = window.__optics; const alone = [], beside = [];
  for (const svg of document.querySelectorAll('main svg, header svg, dialog svg')) {
    if (!o.shown(svg)) continue;
    const box = svg.parentElement; const cs = getComputedStyle(box);
    const ink = o.inkOf(svg); if (!ink) continue;
    const r = box.getBoundingClientRect();
    const words = o.textRects(box);
    const boxed = cs.backgroundColor !== 'rgba(0, 0, 0, 0)' || parseFloat(cs.borderTopWidth) > 0;
    if (words.length === 0 && box.children.length === 1 && boxed && r.width <= 64 && r.height <= 64) {
      // an icon alone in a tile or a button
      const dx = (ink.left + ink.right) / 2 - (r.left + r.width / 2), dy = (ink.top + ink.bottom) / 2 - (r.top + r.height / 2);
      alone.push({ what: o.name(box.closest('a, button, li, p, div') || box), icon: (svg.getAttribute('class') || '').match(/lucide-[a-z0-9-]+/)?.[0] || 'drawing', dx: +dx.toFixed(2), dy: +dy.toFixed(2) });
    } else if (words.length > 0 && /flex/.test(cs.display) && cs.alignItems === 'center' && svg.classList.contains('lucide')) {
      // an icon beside words, on the same line
      const b = o.baselineOf(box); if (!b) continue;
      // a star's weight sits under the middle of its box (its two legs reach less far down than its point reaches up)
      const mid = (ink.top + ink.bottom) / 2 + (svg.classList.contains('lucide-star') ? 0.0475 * (ink.bottom - ink.top) : 0);
      if (Math.max(...words.map((w) => w.bottom)) - Math.min(...words.map((w) => w.top)) > 1.6 * (b.bottom - b.top)) continue;      // the words take more than one line: the icon is centred on all of them
      beside.push({ what: o.name(box), icon: (svg.getAttribute('class') || '').match(/lucide-[a-z0-9-]+/)?.[0], size: +svg.getBoundingClientRect().height.toFixed(1), above_small: +((b.y - b.x / 2) - mid).toFixed(2), above_caps: +((b.y - b.cap / 2) - mid).toFixed(2) });
    }
  }
  return { alone, beside };
}"""

CHIPS = r"""() => {
  const o = window.__optics; const out = [];
  for (const el of document.querySelectorAll('main span, main p, main a, main button, main li, header a, header button, dialog span, dialog button')) {
    if (!o.shown(el)) continue;
    const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
    if (!/flex/.test(cs.display) || r.height < 18 || r.height > 60 || r.width > 420) continue;
    if (parseFloat(cs.borderTopLeftRadius) === 0) continue;
    if (cs.backgroundColor === 'rgba(0, 0, 0, 0)' && parseFloat(cs.borderTopWidth) === 0) continue;
    if (cs.flexDirection !== 'row' || el.querySelector('input, select')) continue;
    if (el.querySelector(':scope > span.absolute, :scope > .rank-badge')) continue;
    const boxes = [...o.textRects(el)];
    // a status icon is measured to the square its drawing lives in; an arrow or a chevron that ends a button, and
    // any drawing of our own, to its ink
    const glyph = (svg) => !svg.classList.contains('lucide') || (el.matches('a, button') && svg === el.lastElementChild && /arrow|chevron/.test(svg.getAttribute('class')));
    for (const svg of el.querySelectorAll('svg')) { if (o.shown(svg)) boxes.push(glyph(svg) ? (o.inkOf(svg) || svg.getBoundingClientRect()) : o.liveOf(svg)); }
    // a tag inside a button (Beta) is ink as a box
    for (const inner of el.querySelectorAll(':scope > span')) { const ics = getComputedStyle(inner); if (o.shown(inner) && parseFloat(ics.borderTopWidth) > 0) boxes.push(inner.getBoundingClientRect()); }
    for (const mark of el.querySelectorAll(':scope span[style*="background"], :scope .sure-meter > span')) { if (o.shown(mark)) boxes.push(mark.getBoundingClientRect()); }
    if (boxes.length === 0) continue;
    const lines = new Set(boxes.map((b) => Math.round(b.top / 16))); if (lines.size > 2) continue;      // wrapped: its last line is short
    const left = Math.min(...boxes.map((b) => b.left)) - r.left - parseFloat(cs.borderLeftWidth);
    const right = r.right - parseFloat(cs.borderRightWidth) - Math.max(...boxes.map((b) => b.right));
    if (el.matches('.rank-badge') || (r.width <= 34 && boxes.length === 1)) continue;        // a number or an icon alone: see icons
    out.push({ what: o.name(el), cls: (el.className.baseVal ?? el.className).split(' ').filter((c) => /^(p[xlr]?-|rounded|min-w|w-)/.test(c)).join(' '), left: +left.toFixed(2), right: +right.toFixed(2), w: Math.round(r.width) });
  }
  return out;
}"""

HERO = r"""() => {
  const stage = document.querySelector('.stage'); if (!stage) return null;
  const pieces = [stage, ...stage.querySelectorAll(':scope > .stage-bubble > *, :scope > .stage-card, :scope > .stage-chip')].filter((el) => el.getBoundingClientRect().width > 0);
  const rs = pieces.map((el) => el.getBoundingClientRect());
  const top = Math.min(...rs.map((r) => r.top)), bottom = Math.max(...rs.map((r) => r.bottom)), left = Math.min(...rs.map((r) => r.left)), right = Math.max(...rs.map((r) => r.right));
  const head = document.getElementById('promise'); const block = head.parentElement.getBoundingClientRect();
  const wrap = head.closest('.wrap').getBoundingClientRect();
  const frame = stage.getBoundingClientRect(); const bubble = stage.querySelector('.stage-bubble > *').getBoundingClientRect(); const card = stage.querySelector('.stage-card').getBoundingClientRect();
  return {
    stage_centre: +((top + bottom) / 2).toFixed(1), block_centre: +(block.top + block.height / 2).toFixed(1), off: +((top + bottom) / 2 - (block.top + block.height / 2)).toFixed(1),
    frame_width: Math.round(frame.width), stage_left_to_wrap: +(left - wrap.left).toFixed(1), stage_right_to_wrap: +(wrap.right - right).toFixed(1), columns: getComputedStyle(head.closest('.wrap')).gridTemplateColumns,
    bubble_out: [+(frame.top - bubble.top).toFixed(1), +(bubble.right - frame.right).toFixed(1)], card_out: [+(frame.left - card.left).toFixed(1), +(card.bottom - frame.bottom).toFixed(1)],
    window: [innerWidth, document.documentElement.scrollWidth],
    // how far each chip stands from the question and from the answer: the wider of the two gaps between their boxes
    clear: [...stage.querySelectorAll(':scope > .stage-chip')].filter((c) => c.getBoundingClientRect().width > 0).flatMap((c) => {
      const a = c.getBoundingClientRect();
      return [['the question', bubble], ['the answer', card]].map(([what, b]) => ({ chip: c.innerText.trim().replace(/\s+/g, ' '), what, gap: +Math.max(b.left - a.right, a.left - b.right, b.top - a.bottom, a.top - b.bottom).toFixed(1) }));
    }),
  };
}"""

EDGES = r"""() => {
  const o = window.__optics; const out = [];
  for (const wrap of document.querySelectorAll('main .wrap')) {
    const line = wrap.getBoundingClientRect().left;
    for (const el of wrap.querySelectorAll('h1, h2, h3, .card, ul, ol, table, p, form')) {
      if (!o.shown(el) || el.closest('.stage, nav')) continue;
      if (el.parentElement.closest('.card, .chat-reply, table, li, details, dialog, [role=dialog], .text-center')) continue;      // inside a card it follows the card's padding; a centred column has no left line
      if (getComputedStyle(el).textAlign === 'center') continue;
      const r = el.getBoundingClientRect();
      const off = r.left - line;
      if (Math.abs(off) > 0.6 && Math.abs(off) < 40) out.push({ what: o.name(el), off: +off.toFixed(1) });
    }
  }
  return out;
}"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3210")
    ap.add_argument("--only", default="band,baseline,icons,chips,hero,edges")
    ap.add_argument("-v", "--verbose", action="store_true", help="print every measurement, not only the findings")
    args = ap.parse_args()
    only = set(args.only.split(","))
    findings = 0

    def note(ok: bool, line: str) -> None:
        nonlocal findings
        if not ok:
            findings += 1
        if not ok or args.verbose:
            print(("  ok   " if ok else "  FIND ") + line)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width, height in SIZES:
            phone = width < 500
            ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, is_mobile=phone, has_touch=phone)
            ctx.add_init_script("try { sessionStorage.setItem('bs-chat-seen', '1') } catch (e) {}")
            page = ctx.new_page()
            for name, path in SCREENS:
                home = name == "home"
                if not home and width not in (1440, 768, 390):
                    continue
                page.goto(args.url + path, wait_until="load")
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(700)
                page.evaluate(HELPERS)
                print(f"{name} at {width}")
                if home and "band" in only:
                    band = page.evaluate(BAND)
                    note(band["padTop"] == band["padBottom"], f"band: {band['padTop']} above, {band['padBottom']} below; the block is {band['width']:.0f} px wide in a column of {band['column']:.0f}")
                    note(band["inColumn"], "band: the block stays inside the page column")
                    note(abs(band["off"]) <= 2, f"band: the block's centre is {band['off']:+.2f} px from the page's centre")
                    for row in band["lefts"]:
                        note(abs(row["off"]) <= 1, f"band: {row['what']} starts {row['off']:+.2f} px from the block's left edge")
                    if width >= 1280:
                        note(band["lines"] == 1, f"band: the sentence is on {band['lines']} line(s) from 1280")
                        note(abs(band["sentenceRight"]) <= 2, f"band: the sentence ends {band['sentenceRight']:+.2f} px from the column's right line")
                    elif width < 640:
                        note(band["lines"] == 4, f"band: on a phone the sentence stacks on {band['lines']} lines")
                if home and "baseline" in only:
                    for group in page.evaluate(BASELINE):
                        ys = [g["y"] for g in group]
                        note(max(ys) - min(ys) <= 1, "baseline: " + ", ".join(f"{g['what']} {g['y']:.1f}" for g in group))
                if home and "hero" in only:
                    hero = page.evaluate(HERO)
                    note(hero["window"][1] <= hero["window"][0], f"hero: the page is {hero['window'][1]} px wide in a {hero['window'][0]} px window")
                    if width >= 1024:
                        note(abs(hero["off"]) <= 2, f"hero: the stage's centre is {hero['off']:+.1f} px from the headline block's centre line ({hero['stage_centre']} and {hero['block_centre']})")
                    for row in hero["clear"]:
                        note(row["gap"] >= 16, f"hero: the chip \"{row['chip']}\" stands {row['gap']} px clear of {row['what']}")
                    note(hero["stage_left_to_wrap"] >= -0.6 and hero["stage_right_to_wrap"] >= -0.6,
                         f"hero: the stage ends {hero['stage_right_to_wrap']} px inside the page's right line; frame {hero['frame_width']} px; the bubble is out by {hero['bubble_out']}, the card by {hero['card_out']}")
                if "icons" in only and width in (1440, 390):
                    icons = page.evaluate(ICONS)
                    seen = set()
                    for row in icons["alone"]:
                        key = (row["icon"], row["dx"], row["dy"])
                        if key in seen:
                            continue
                        seen.add(key)
                        note(abs(row["dx"]) <= 0.75 and abs(row["dy"]) <= 0.75, f"icon alone: {row['icon']} in {row['what']}: {row['dx']:+.2f} right, {row['dy']:+.2f} down of its box's centre")
                    for row in icons["beside"]:
                        key = (row["icon"], row["size"], row["above_small"])
                        if key in seen:
                            continue
                        seen.add(key)
                        # the drawing's middle between the middle of the small letters and the middle of the capitals, give or take
                        ok = row["above_caps"] <= 0.75 and row["above_small"] >= -0.75
                        note(ok, f"icon beside words: {row['icon']} ({row['size']} px) in {row['what']}: its middle is {-row['above_small']:+.2f} px from the small letters' middle, {-row['above_caps']:+.2f} from the capitals'")
                if "chips" in only and width in (1440, 390):
                    seen = set()
                    for row in page.evaluate(CHIPS):
                        key = (row["cls"], round(row["left"]), round(row["right"]))
                        if key in seen:
                            continue
                        seen.add(key)
                        note(abs(row["left"] - row["right"]) <= 1.5, f"chip: {row['what']} [{row['cls']}]: {row['left']} px left of its ink, {row['right']} right")
                if "edges" in only:
                    for row in page.evaluate(EDGES):
                        note(False, f"edge: {row['what']} starts {row['off']:+.1f} px off the page's left line")
            ctx.close()
        browser.close()
    print(f"{findings} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
