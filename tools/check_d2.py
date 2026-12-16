"""The responsive and keyboard checks of D2, in a browser.

Dev-only (requirements-dev.txt): Playwright with Chromium. Usage, with the web app running, built with
`NEXT_PUBLIC_API_URL=http://localhost:3210` so the keys dialog opens
(`cd web && npm run build && npm run start -- --port 3210`):
    python tools/check_d2.py [--url http://localhost:3210] [--only reflow,tokens,focus,sliders,motion,live]

  reflow   every screen at 320, 390, 768, 1024 and 1440 wide: no sideways scroll of the page (a wide table and the
           report bar scroll inside themselves), and every pressed thing at least 44 px tall at 320 and 768.
           Home, Summary and Where to open also at 640 wide, which is a 1280 window at 200% zoom.
  tokens   the responsive paddings as the browser applies them at 390, 768 and 1440: the page margin, a card's
           padding, the gap between two sections.
  focus    Tab through every screen: the focused thing is never under the sticky report bar.
  sliders  each Where to open slider moves by keyboard and by a tap on its track, and the ranking follows.
  motion   the Next card and the report bar's line exist on every report screen; under reduced motion a press and
           a hover move nothing.
  live     a live run's progress is one polite status line that names the step; the key fields take a paste and
           do not turn a password manager away.

Exits 1 on any finding. No API calls: the live API is faked in the page (tools/live_pages.py).
"""
from __future__ import annotations

import argparse
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from live_pages import open_live, release  # noqa: E402

REPORT = "/report/bubble-tea-university-district"
WHERE = "/where/bubble-tea"
SCREENS = [
    ("home", "/"),
    ("building", REPORT + "/building"),
    ("summary", REPORT),
    ("competition", REPORT + "/competition"),
    ("customers", REPORT + "/customers"),
    ("plan", REPORT + "/plan"),
    ("this-week", REPORT + "/this-week"),
    ("where", WHERE),
    ("how-it-works", "/how-it-works"),
]
REPORT_SCREENS = ("summary", "competition", "customers", "plan", "where", "this-week")      # the bar's tabs, in order
# where each tab's Next card leads: the bar's order, then How it works
NEXT = {"summary": "Competition", "competition": "Customers", "customers": "Plan", "plan": "Where to open", "where": "This week", "this-week": "How it works"}
TABS = ["Summary", "Competition", "Customers", "Plan", "Where to open", "This week"]
WIDTHS = (320, 390, 768, 1024, 1440)
ZOOMED = ("home", "summary", "where")          # also at 640: a 1280 window at 200%

SMALL_JS = r"""
() => {
  // a pressed thing under 44 px tall, outside running text. A hit area extended by ::after counts; so does a
  // full-size control named by data-tap-equivalent that does the same job.
  const out = [];
  for (const el of document.querySelectorAll('a[href], button, summary, select, input:not([type=hidden]), [role=button]')) {
    const r = el.getBoundingClientRect();
    if (r.width <= 2 || r.height <= 2) continue;                    // shown to a screen reader only (the skip link until it takes focus)
    const s = getComputedStyle(el);
    if (s.visibility === 'hidden' || s.display === 'none' || el.closest('[inert], .maplibregl-map')) continue;
    if (el.closest('details:not([open])') && !el.matches('summary')) continue;
    if (s.display === 'inline' && el.closest('p, li, dd, figcaption, td, span')) continue;          // a link inside a sentence
    const after = getComputedStyle(el, '::after');
    const extra = after.content !== 'none' && after.position === 'absolute' ? -2 * parseFloat(after.top || '0') : 0;
    const tall = Math.max(r.height, r.height + (Number.isFinite(extra) ? extra : 0));
    const eq = el.closest('[data-tap-equivalent]');
    if (tall < 43.5 && !(eq && document.getElementById(eq.dataset.tapEquivalent))) out.push(`${el.tagName.toLowerCase()} "${(el.getAttribute('aria-label') || el.textContent || '').trim().slice(0, 30)}" ${Math.round(tall)}px`);
  }
  return out;
}
"""

FOCUS_JS = r"""
() => {
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  const r = el.getBoundingClientRect();
  const bar = [...document.querySelectorAll('nav[aria-label="Report"]')].map((n) => n.parentElement).find((n) => n && getComputedStyle(n).position === 'sticky' && n.getBoundingClientRect().height > 0);
  const b = bar ? bar.getBoundingClientRect() : null;
  const stuck = b && b.top <= 0.5;
  const under = stuck && !bar.contains(el) && r.height > 0 && r.top < b.bottom - 1 && r.bottom > b.top;
  return { key: el.tagName + '|' + (el.id || '') + '|' + Math.round(r.top + scrollY) + '|' + Math.round(r.left), under: Boolean(under),
           text: (el.getAttribute('aria-label') || el.textContent || '').trim().slice(0, 36), top: Math.round(r.top) };
}
"""


def context(browser, width: int, height: int = 900, **more):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, is_mobile=width < 500, has_touch=width < 500, **more)
    ctx.add_init_script("try { sessionStorage.setItem('bs-chat-seen', '1') } catch (e) {}")
    return ctx


def check_reflow(browser, url: str) -> list[str]:
    found = []
    for width in (*WIDTHS, 640):
        ctx = context(browser, width, 844 if width < 500 else 900)
        page = ctx.new_page()
        line = []
        for name, path in SCREENS:
            if width == 640 and name not in ZOOMED:
                continue
            page.goto(url + path, wait_until="load")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(400)
            wide = page.evaluate("document.documentElement.scrollWidth")
            if wide > width:
                found.append(f"reflow {name} at {width}: the page is {wide} wide")
            small = page.evaluate(SMALL_JS) if width in (320, 768) else []
            found += [f"tap {name} at {width}: {x}" for x in small[:6]]
            line.append(f"{name} {wide}")
        print(f"reflow {width:5}{' (200% zoom)' if width == 640 else ''}: " + ", ".join(line))
        ctx.close()
    return found


def check_tokens(browser, url: str) -> list[str]:
    found = []
    want = {390: (16, 16, 48), 768: (24, 20, 64), 1440: (32, 24, 80)}        # page margin, card padding, section gap
    for width, (page_x, card, gap) in want.items():
        ctx = context(browser, width)
        page = ctx.new_page()
        page.goto(url + REPORT, wait_until="load")
        got = page.evaluate("""() => {
          const wrap = document.querySelector('main .wrap').getBoundingClientRect();
          const card = document.querySelector('main .card-pad');
          const sections = [...document.querySelectorAll('main section.section')];
          const a = sections[0].getBoundingClientRect(), b = sections[1].getBoundingClientRect();
          const pad = (el, side) => parseFloat(getComputedStyle(el)['padding' + side]);
          return [Math.round(wrap.left), pad(card, 'Left'), pad(sections[0], 'Bottom') + pad(sections[1], 'Top'), Math.round(b.top - a.bottom)];
        }""")
        print(f"tokens {width:5}: page margin {got[0]}, card padding {got[1]:g}, between sections {got[2]:g}")
        if (got[0], got[1], got[2]) != (page_x, card, gap) and not (width == 1440 and got[0] > page_x):       # at 1440 the column is centred
            found.append(f"tokens at {width}: page margin {got[0]}, card {got[1]}, section gap {got[2]} (want {page_x}, {card}, {gap})")
        ctx.close()
    return found


def check_focus(browser, url: str) -> list[str]:
    found = []
    for width in (1440, 390):
        ctx = context(browser, width, 844 if width < 500 else 900)
        page = ctx.new_page()
        for name, path in SCREENS:
            page.goto(url + path, wait_until="load")
            page.wait_for_timeout(400)
            seen, under = set(), []
            for _ in range(400):
                page.keyboard.press("Tab")
                at = page.evaluate(FOCUS_JS)
                if not at or at["key"] in seen:
                    break
                seen.add(at["key"])
                if at["under"]:
                    under.append(at["text"])
            print(f"focus  {name:13} {width}: {len(seen)} stops, {len(under)} under the bar")
            found += [f"focus {name} at {width}: under the sticky bar: {x}" for x in under[:5]]
        ctx.close()
    return found


def check_sliders(browser, url: str) -> list[str]:
    found = []
    ctx = context(browser, 1440)
    page = ctx.new_page()
    page.goto(url + WHERE, wait_until="load")
    page.wait_for_timeout(600)
    sliders = page.locator('input[type="range"]')
    order = lambda: page.evaluate("[...document.querySelectorAll('ol > li[data-name]')].map((x) => x.dataset.name).join(' > ')")   # noqa: E731
    start = order()
    for i in range(sliders.count()):
        s = sliders.nth(i)
        s.scroll_into_view_if_needed()
        was = s.input_value()
        s.focus()
        page.keyboard.press("ArrowRight")
        by_key = s.input_value()
        box = s.bounding_box()
        # a tap on the track: near its high end on the first slider, near its low end on the others
        page.mouse.click(box["x"] + box["width"] * (0.94 if i == 0 else 0.06), box["y"] + box["height"] / 2)
        by_tap = s.input_value()
        label = s.get_attribute("aria-valuetext")
        print(f"slider {i + 1}: {was} -> {by_key} by the arrow key -> {by_tap} by a tap on the track (\"{label}\")")
        if by_key == was:
            found.append(f"slider {i + 1} did not move by keyboard")
        if by_tap == by_key:
            found.append(f"slider {i + 1} did not move by a tap on its track")
    page.wait_for_timeout(500)
    if order() == start:
        found.append("the ranking did not follow the sliders")
    else:
        print(f"ranking: {start}\n     now: {order()}")
    ctx.close()
    return found


def check_motion(browser, url: str) -> list[str]:
    found = []
    ctx = context(browser, 1440)
    page = ctx.new_page()
    for name, path in SCREENS:
        if name not in REPORT_SCREENS:
            continue
        page.goto(url + path, wait_until="load")
        page.wait_for_timeout(500)
        got = page.evaluate("""() => {
          const next = [...document.querySelectorAll('main a.card-press')].find((a) => /^Next: /.test(a.textContent.trim()));
          const line = document.querySelector('nav[aria-label="Report"] .bar-line');
          const here = document.querySelector('nav[aria-label="Report"] [aria-current="page"]');
          const l = line ? line.getBoundingClientRect() : null, h = here ? here.getBoundingClientRect() : null;
          const tabs = [...document.querySelectorAll('nav[aria-label="Report"] a')].filter((a) => a.getClientRects().length).map((a) => a.textContent.trim());
          return { tabs, here: here ? here.textContent.trim() : null, icons: [...document.querySelectorAll('nav[aria-label="Report"] a')].filter((a) => a.getClientRects().length).every((a) => a.querySelector('svg')),
                   next: next ? next.textContent.trim().replace(/\\s+/g, ' ') : null, width: next ? Math.round(next.getBoundingClientRect().width) : 0,
                   column: Math.round(document.querySelector('main .wrap').getBoundingClientRect().width),
                   lineUnder: l && h ? Math.abs(l.left - h.left) < 2 && Math.abs(l.width - h.width) < 2 : false };
        }""")
        print(f"next   {name:13}: {got['next']}  (line under the current tab: {got['lineUnder']})")
        if not got["next"] or got["width"] != got["column"]:
            found.append(f"{name}: no full-width Next card")
        if not got["lineUnder"]:
            found.append(f"{name}: the bar's line is not under the current tab")
        if got["tabs"] != TABS or not got["icons"]:
            found.append(f"{name}: the bar's tabs are {got['tabs']} (a mark on each: {got['icons']})")
        if got["here"] != TABS[REPORT_SCREENS.index(name)]:
            found.append(f"{name}: the current tab is {got['here']}")
        if got["next"] and not got["next"].startswith(f"Next: {NEXT[name]}"):
            found.append(f"{name}: the Next card leads to {got['next']!r}, not {NEXT[name]}")
    ctx.close()
    # reduced motion: the end state, at once
    ctx = context(browser, 1440, reduced_motion="reduce")
    page = ctx.new_page()
    page.goto(url + REPORT, wait_until="load")
    page.wait_for_timeout(300)
    card = page.locator("main a.card-press").last
    card.scroll_into_view_if_needed()
    card.hover()
    page.wait_for_timeout(100)
    moved = page.evaluate("getComputedStyle([...document.querySelectorAll('main a.card-press')].pop()).transform")
    slow = page.evaluate("Math.max(...[...document.querySelectorAll('main *')].slice(0, 4000).map((e) => parseFloat(getComputedStyle(e).transitionDuration) || 0))")
    number = page.evaluate("document.querySelector('main .text-display [aria-hidden]')?.textContent")
    print(f"reduced motion: a hovered card's transform is {moved}; the longest transition is {slow * 1000:g} ms; the drinks-a-day number reads {number} at once")
    if moved not in ("none", "matrix(1, 0, 0, 1, 0, 0)"):
        found.append("reduced motion: a hovered card still moves")
    if slow > 0.001:
        found.append(f"reduced motion: a transition of {slow}s is left")
    ctx.close()
    # with motion: the number counts up from nothing, and is its value 400 ms later
    ctx = context(browser, 1440)
    page = ctx.new_page()
    page.goto(url + REPORT, wait_until="commit")
    page.wait_for_selector("main .text-display [aria-hidden]")
    values = []
    for _ in range(12):
        values.append(page.evaluate("document.querySelector('main .text-display [aria-hidden]')?.textContent"))
        page.wait_for_timeout(60)
    print("count-up: " + " ".join(v or "?" for v in values))
    if len(set(values)) < 2 or values[-1] != page.evaluate("document.querySelector('main .text-display .sr-only')?.textContent"):
        found.append("the drinks-a-day number did not count up to its value")
    ctx.close()
    return found


def check_live(browser, url: str) -> list[str]:
    found = []
    ctx = context(browser, 1440)
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    # a run under way: one polite status line that names the step
    _, held = open_live(page, url, "live-progress")
    page.wait_for_timeout(600)
    status = page.evaluate("""() => [...document.querySelectorAll('main [role=status]')].filter((e) => e.textContent.trim()).map((e) => ({ text: e.textContent.trim().replace(/\\s+/g, ' ').slice(0, 90), live: e.getAttribute('aria-live') }))""")
    print(f"live progress: {status}")
    lines = [s for s in status if s["text"].startswith("Step ")]
    if len(lines) != 1 or lines[0]["live"] == "assertive" or ":" not in lines[0]["text"]:
        found.append(f"live progress: want one polite status line that names the step, got {status}")
    release(held)
    # the keys dialog: paste goes in, and nothing turns a password manager away
    _, held = open_live(page, url, "live-keys")
    page.wait_for_timeout(400)
    fields = page.locator('dialog[open] input[type="password"]')
    if fields.count() != 3:
        found.append(f"keys dialog: {fields.count()} password fields")
    else:
        page.evaluate("navigator.clipboard.writeText('sk-pasted-1234')")
        first = fields.first
        first.focus()
        page.keyboard.press("Control+A")
        page.keyboard.press("Control+V")
        attrs = page.evaluate("""() => [...document.querySelectorAll('dialog[open] input[type=password]')].map((e) => ({ name: e.name, auto: e.getAttribute('autocomplete'), ro: e.readOnly }))""")
        print(f"key fields: pasted value has {len(first.input_value())} characters; {attrs}")
        if first.input_value() != "sk-pasted-1234":
            found.append("keys dialog: a paste did not go in")
        if any(a["auto"] in ("off", "new-password") or not a["name"] or a["ro"] for a in attrs):
            found.append(f"keys dialog: a field turns a password manager away: {attrs}")
    release(held)
    ctx.close()
    return found


CHECKS = {"reflow": check_reflow, "tokens": check_tokens, "focus": check_focus, "sliders": check_sliders, "motion": check_motion, "live": check_live}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3210")
    ap.add_argument("--only", default="", help="comma-separated: " + ", ".join(CHECKS))
    args = ap.parse_args()
    only = [x for x in args.only.split(",") if x] or list(CHECKS)
    found: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        for name in only:
            found += CHECKS[name](browser, args.url)
        browser.close()
    print(f"\n{len(found)} finding(s)")
    for x in found:
        print("  " + x)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
