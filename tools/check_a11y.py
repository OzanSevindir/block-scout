"""Accessibility checks on every screen of the web app, in a real browser (Playwright).

Dev-only:  pip install playwright && python -m playwright install chromium webkit
Usage (with the web app running: `cd web && npm run build && npm run start -- --port 3210`):
    python tools/check_a11y.py [--url http://localhost:3210] [--axe path/to/axe.min.js] [--engine chromium|webkit]
                               [--only home,summary] [--sliders]

Per screen, at 1440x900 and at 390x844 (touch):
  axe        violations by impact, when --axe points at axe-core's axe.min.js (`npm pack axe-core` gives one).
             Serious and critical ones fail the run.
  tap        on the phone size, every link, button, field and summary outside running text whose hit area is under
             44 CSS pixels in height, or under 44 wide with another target closer than 8 pixels. Any fails the run.
             The hit area counts an ::after that extends the control (a 32-pixel chip with a 44-pixel hit area).
             A link shown only on keyboard focus (the skip link) is not a touch target. Small targets inside
             [data-tap-equivalent="id"] pass when #id holds a control of 44 pixels that does the same job
             (WCAG 2.5.5, the "equivalent" exception): the busy-hours cells and their Day and Hour lists.
  focus      every element Tab can reach shows a focus ring (an outline or a ring shadow) when focused.
  alt        every <img> has an alt attribute; every role="img" has a name.
  sideways   the page is no wider than the screen.
  landmark   once per size, moving between pages by their links (Home, Summary, Competition, Where to open, How it
             works): after each move the document holds exactly one <main> and one #main (Next keeps the page
             you left in the document, hidden), and "Skip to the page" moves focus to it, with the visible page's
             heading inside. Any other count fails the run.
--sliders (phone size, Where to open): drags each slider with a touch and checks the ranking's status line changed.
The live pages (keys dialog, a run under way, an interrupted run, a failure) come last, with the live API faked in
the page by tools/live_pages.py, which says how to build the app so the keys dialog opens.

No API calls. Prints one line per screen and size, then the failures. Exit code 1 when anything fails.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from live_pages import LIVE_PAGES, NAMES as LIVE_NAMES, open_live, release  # noqa: E402

SIZES = [(1440, 900), (390, 844)]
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
    *[(name, path) for name, path, _ in LIVE_PAGES],
]
MIN_TAP = 44

# What the page is asked. Everything is measured in the page, on what is rendered.
TAP_JS = """
(min) => {
  const shown = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && !el.closest('[inert]') && !el.closest('[hidden]'); };
  const inText = (el) => { // a link inside a sentence is running text: the line is the target's context
    if (el.tagName !== 'A') return false;
    const p = el.parentElement; if (!p) return false;
    const own = (el.textContent || '').trim().length;
    const around = [...p.childNodes].filter((n) => n !== el).map((n) => (n.textContent || '').trim()).join('').length;
    return getComputedStyle(el).display === 'inline' && around > own; };
  const equivalent = (el) => { // a full-size control elsewhere on the page does the same job
    const box = el.closest('[data-tap-equivalent]'); if (!box) return false;
    const other = document.getElementById(box.getAttribute('data-tap-equivalent')); if (!other || !shown(other)) return false;
    return [...other.querySelectorAll('select, button, input, a[href]')].some((c) => c.getBoundingClientRect().height >= min - 0.5); };
  const hit = (el) => { // the box a finger can land on: the element, grown by an ::after that overhangs it
    const r = el.getBoundingClientRect(); let { top, bottom, left, right } = r;
    const a = getComputedStyle(el, '::after');
    if (a.content !== 'none' && a.position === 'absolute') {
      const n = (v) => (Number.isFinite(parseFloat(v)) ? parseFloat(v) : 0);
      top += Math.min(0, n(a.top)); bottom -= Math.min(0, n(a.bottom)); left += Math.min(0, n(a.left)); right -= Math.min(0, n(a.right)); }
    return { top, bottom, left, right, width: right - left, height: bottom - top }; };
  const els = [...document.querySelectorAll('a[href], button, input, select, textarea, summary, [role=button], [tabindex="0"]')]
    .filter(shown).filter((el) => !el.closest('.maplibregl-ctrl-attrib') && !el.classList.contains('maplibregl-canvas'))
    .filter((el) => { const r = el.getBoundingClientRect(); return r.width > 2 && r.height > 2; })   // clipped until focused: the skip link
    .filter((el) => !equivalent(el));
  const boxes = els.map((el) => ({ el, r: hit(el) }));
  const out = [];
  for (const { el, r } of boxes) {
    if (inText(el) || el.getAttribute('tabindex') === '0' && !['A', 'BUTTON', 'INPUT', 'SUMMARY'].includes(el.tagName)) continue;
    const near = boxes.some((b) => b.el !== el && !b.el.contains(el) && !el.contains(b.el)
      && Math.max(b.r.left - r.right, r.left - b.r.right) < 8 && Math.max(b.r.top - r.bottom, r.top - b.r.bottom) < 8);
    const small = r.height < min - 0.5 || (r.width < min - 0.5 && near);
    if (small) out.push(`${el.tagName.toLowerCase()} "${(el.getAttribute('aria-label') || el.textContent || el.id || '').trim().slice(0, 40)}" ${Math.round(r.width)}x${Math.round(r.height)}`);
  }
  return out;
}
"""
ALT_JS = """
() => [...document.querySelectorAll('img:not([alt])')].map((e) => 'img ' + (e.getAttribute('src') || '').slice(0, 60))
  .concat([...document.querySelectorAll('[role=img]')].filter((e) => !(e.getAttribute('aria-label') || e.getAttribute('aria-labelledby')))
    .map((e) => 'role=img with no name: ' + e.outerHTML.slice(0, 80)))
"""
FOCUS_JS = """
() => {
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  // a control may hand its ring to the row it stands for (a table row that is pressed as a whole): the row's counts
  const drawn = (x) => { const s = getComputedStyle(x); return (parseFloat(s.outlineWidth) > 0 && s.outlineStyle !== 'none') || (s.boxShadow && s.boxShadow !== 'none'); };
  const row = el.closest('tr');
  const ring = drawn(el) || (row && parseFloat(getComputedStyle(row).outlineWidth) > 0 && getComputedStyle(row).outlineStyle !== 'none');
  const r = el.getBoundingClientRect();
  return { ring: Boolean(ring), tag: el.tagName.toLowerCase(), text: (el.getAttribute('aria-label') || el.textContent || el.id || '').trim().slice(0, 40),
           seen: r.width > 0 && r.height > 0, key: el.tagName + '|' + (el.id || '') + '|' + Math.round(r.top + scrollY) + '|' + Math.round(r.left) };
}
"""


def walk_focus(page, limit: int = 400) -> tuple[int, list[str]]:
    """Tab through the page. Returns how many stops it made and the ones with no visible ring."""
    bad, seen = [], set()
    page.evaluate("window.scrollTo(0, 0); document.activeElement && document.activeElement.blur()")
    for _ in range(limit):
        page.keyboard.press("Tab")
        at = page.evaluate(FOCUS_JS)
        if at is None or at["key"] in seen:
            break
        seen.add(at["key"])
        if not at["ring"] or not at["seen"]:
            bad.append(f'{at["tag"]} "{at["text"]}"' + ("" if at["seen"] else " (not visible)"))
    return len(seen), bad


# after a move: how many mains the document holds (hidden ones count), and whether the one with id "main" is shown
MAIN_JS = """
() => { const mains = [...document.querySelectorAll('main, [role=main]')]; const m = document.getElementById('main');
  return { mains: mains.length, ids: document.querySelectorAll('[id="main"]').length,
           shown: !!m && m.getClientRects().length > 0 && getComputedStyle(m).display !== 'none' }; }
"""
# after the skip link: where focus is, and the visible h1 inside it
SKIP_JS = """
() => { const a = document.activeElement; const shown = (el) => el.getClientRects().length > 0;
  const h1 = a ? [...a.querySelectorAll('h1')].filter(shown).map((h) => h.textContent.trim()) : [];
  return { id: a ? a.id : null, tag: a ? a.tagName.toLowerCase() : null, shown: !!a && shown(a), h1 }; }
"""
WALK = ["Sample report", "Competition", "Where to open", "How it works"]      # link names, pressed in this order from Home


def walk_landmarks(page, url: str, phone: bool) -> tuple[int, list[str]]:
    """Move between pages by their links, as a visitor does, and check the one <main> and the skip link each time."""
    problems = []
    page.goto(url + "/", wait_until="load")
    page.wait_for_timeout(800)
    stops = ["Home"] + WALK
    for i, name in enumerate(stops):
        if i:
            link = page.get_by_role("link", name=name, exact=True).first
            if link.count() == 0:        # on a phone the site's links are behind "Menu"
                page.locator("header summary", has_text="Menu").click()
                link = page.get_by_role("link", name=name, exact=True).first
            link.scroll_into_view_if_needed()
            before = page.url
            link.click()
            page.wait_for_url(lambda u: u != before, timeout=15000)
            page.wait_for_timeout(700)
        got = page.evaluate(MAIN_JS)
        if got["mains"] != 1 or got["ids"] != 1 or not got["shown"]:
            problems.append(f'after moving to {name}: {got["mains"]} <main>, {got["ids"]} with id "main", shown: {got["shown"]}')
        if phone:
            continue                 # the skip link is a keyboard's first stop
        # after a move by a link, focus is still where the link was: go to the skip link itself, as Shift+Tab would
        skips = page.locator("a", has_text="Skip to the page")
        if skips.count() != 1:
            problems.append(f"on {name}: {skips.count()} skip links in the document")
            continue
        skips.first.focus()
        page.keyboard.press("Enter")
        page.wait_for_timeout(150)
        at = page.evaluate(SKIP_JS)
        if at["id"] != "main" or not at["shown"] or len(at["h1"]) != 1:
            problems.append(f'on {name}: the skip link left focus on <{at["tag"]} id="{at["id"]}"> (shown: {at["shown"]}) with {len(at["h1"])} visible h1')
    return len(stops), problems


def drag_sliders(page) -> list[str]:
    """Drag each range input with a finger and check the status line under the sliders changed."""
    problems = []
    sliders = page.locator('input[type="range"]')
    status = page.locator('[role="status"]').filter(has_text="First:")
    for i in range(sliders.count()):
        s = sliders.nth(i)
        s.scroll_into_view_if_needed()
        box = s.bounding_box()
        before, value = status.first.inner_text(), s.input_value()
        y = box["y"] + box["height"] / 2
        x0 = box["x"] + box["width"] * (float(value) / 2)
        x1 = box["x"] + box["width"] * 0.04
        cdp = page.context.new_cdp_session(page)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": y}]})
        for k in range(1, 9):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x0 + (x1 - x0) * k / 8, "y": y}]})
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        page.wait_for_timeout(250)
        after, now = status.first.inner_text(), s.input_value()
        label = s.get_attribute("id")
        if now == value:
            problems.append(f"{label}: a touch drag did not move it (still {value})")
        elif after == before and i == 0:
            problems.append(f"{label}: moved to {now} but the ranking line did not change")
        print(f"    slider {label}: {value} -> {now} by touch; ranking line {'changed' if after != before else 'unchanged'}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3210")
    ap.add_argument("--axe", default="", help="path to axe-core's axe.min.js")
    ap.add_argument("--engine", default="chromium", choices=["chromium", "webkit"])
    ap.add_argument("--only", default="")
    ap.add_argument("--sliders", action="store_true")
    args = ap.parse_args()
    only = {x for x in args.only.split(",") if x}
    axe = open(args.axe, encoding="utf-8").read() if args.axe else None
    failures: list[str] = []
    with sync_playwright() as p:
        launch = {"args": ["--use-gl=swiftshader", "--enable-unsafe-swiftshader"]} if args.engine == "chromium" else {}
        browser = getattr(p, args.engine).launch(**launch)
        for w, h in SIZES:
            phone = w < 500
            ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=phone and args.engine == "chromium", has_touch=phone)
            for name, path in SCREENS:
                if only and name not in only:
                    continue
                page = ctx.new_page()
                where = f"{name} {w}x{h}"
                held: list = []
                if name in LIVE_NAMES:
                    skipped, held = open_live(page, args.url, name)
                    if skipped:
                        print(f"{where:24}skipped: {skipped}")
                        release(held)
                        page.close()
                        continue
                else:
                    page.goto(args.url + path, wait_until="load")
                    page.wait_for_timeout(7500 if name == "building" else 1500)
                line = [f"{where:24}"]
                if axe:
                    page.evaluate(axe)
                    res = page.evaluate("axe.run(document, { resultTypes: ['violations'] })")
                    counts: dict[str, int] = {}
                    for v in res["violations"]:
                        counts[v["impact"]] = counts.get(v["impact"], 0) + 1
                        note = f'{where}: axe {v["impact"]} {v["id"]} ({len(v["nodes"])}): {v["nodes"][0]["target"]} {v["help"]}'
                        if v["impact"] in ("serious", "critical"):
                            failures.append(note)
                        else:
                            print("   ", note)
                    line.append("axe " + (json.dumps(counts) if counts else "clean"))
                if phone:
                    small = page.evaluate(TAP_JS, MIN_TAP)
                    line.append(f"tap {len(small)} small")
                    failures += [f"{where}: tap target {x}" for x in small]
                alt = page.evaluate(ALT_JS)
                failures += [f"{where}: {x}" for x in alt]
                size = page.evaluate("[document.documentElement.scrollWidth, innerWidth]")
                if size[0] > size[1]:
                    failures.append(f"{where}: sideways scroll, page {size[0]} wide on a {size[1]} screen")
                if not phone:
                    stops, noring = walk_focus(page)
                    line.append(f"focus {stops} stops, {len(noring)} without a ring")
                    failures += [f"{where}: no focus ring on {x}" for x in noring]
                print("  ".join(line))
                if args.sliders and phone and name == "where" and args.engine == "chromium":
                    failures += [f"{where}: {x}" for x in drag_sliders(page)]
                release(held)
                page.close()
            if not only or "landmark" in only:
                page = ctx.new_page()
                moves, bad = walk_landmarks(page, args.url, phone)
                print(f"{'landmark ' + str(w) + 'x' + str(h):24}{moves} pages by their links, {len(bad)} problem(s)")
                failures += [f"landmark {w}x{h}: {x}" for x in bad]
                page.close()
            ctx.close()
        browser.close()
    print(f"\n{len(failures)} failure(s)" + (":" if failures else ""))
    for f in failures:
        print("  " + f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
