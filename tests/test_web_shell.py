"""One <main id="main"> for the whole site, drawn by the root layout.

Next keeps the page you came from in the document, hidden, so a <main> (or any fixed id) drawn by a page would
be there twice after a navigation, and "Skip to the page" could land on the hidden one. The browser half of this
check is in tools/check_a11y.py (one #main after moving between pages; the skip link focuses the visible page).
Standard library only: the files are read as text."""
from __future__ import annotations

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
LAYOUT = os.path.join(WEB, "app", "layout.tsx")
# the last line of defence replaces the root layout, <html> and all: it brings its own <main>
OWN_DOCUMENT = {os.path.join(WEB, "app", "global-error.tsx")}
MAIN = re.compile(r"<main[\s>]")


def sources() -> list[str]:
    out = []
    for top in ("app", "components"):
        for folder, _, files in os.walk(os.path.join(WEB, top)):
            out += [os.path.join(folder, f) for f in files if f.endswith(".tsx")]
    return sorted(out)


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


class OneMainTest(unittest.TestCase):
    def test_the_root_layout_draws_the_one_main(self):
        layout = read(LAYOUT)
        self.assertEqual(len(MAIN.findall(layout)), 1)
        self.assertRegex(layout, r"<main id=\{MAIN_ID\} tabIndex=\{-1\}")      # focusable, so the skip link lands on it
        self.assertIn("<SkipLink />", layout)
        self.assertLess(layout.index("<SkipLink />"), layout.index("<SiteHeader />"))      # the first stop of the page
        self.assertIn('export const MAIN_ID = "main";', read(os.path.join(WEB, "components", "core", "site-header.tsx")))

    def test_no_page_or_component_draws_another(self):
        for path in sources():
            if path == LAYOUT or path in OWN_DOCUMENT:
                continue
            code = read(path)
            name = os.path.relpath(path, WEB)
            self.assertEqual(MAIN.findall(code), [], f"{name} draws its own <main>: the root layout has the only one")
            self.assertNotRegex(code, r'\bid="main"', f'{name} uses id="main"')
            self.assertNotRegex(code, r'role="main"', f"{name} sets the main role")

    def test_the_site_header_and_footer_are_the_layouts(self):
        """A <header> or <footer> landmark drawn by a page would sit inside <main> and be kept twice as well."""
        layout = read(LAYOUT)
        self.assertIn("<SiteHeader />", layout)
        self.assertIn("<SiteFooter />", layout)
        for path in sources():
            if path in OWN_DOCUMENT or path.endswith(os.path.join("core", "site-header.tsx")):
                continue
            self.assertNotRegex(read(path), r"<footer[\s>]", f"{os.path.relpath(path, WEB)} draws a footer")


class StatusSetTest(unittest.TestCase):
    """Every signal has one role and one icon, decided in one place (DESIGN.md, Status roles)."""

    STATUS = os.path.join(WEB, "components", "core", "status.tsx")
    EXPECTED = {
        "go": ("good", "CircleCheck"), "go_with_twist": ("good", "CircleCheck"), "no_go": ("risk", "CircleX"),
        "commit": ("good", "Check"), "test": ("info", "FlaskConical"),
        "win_here": ("good", "Target"), "must_match": ("careful", "Equal"), "low_stakes": ("neutral", "Minus"),
        "no_clear_link": ("neutral", "CircleHelp"),
        "steady": ("neutral", "Minus"), "possible_dip": ("careful", "TrendingDown"), "unusual_dip": ("risk", "TrendingDown"),
        "quiet": ("neutral", "CircleDashed"),
        "holds": ("good", "Check"), "mixed": ("careful", "Scale"), "doesnt_hold": ("risk", "X"),
        "pro": ("good", "Heart"), "con": ("risk", "MessageCircle"), "wish": ("info", "Lightbulb"),
        "watch_out": ("careful", "TriangleAlert"), "up": ("good", "TrendingUp"), "down": ("careful", "TrendingDown"), "best_fit": ("good", "BadgeCheck"), "idea": ("idea", "Sparkles"), "sample": ("info", "Info"),
    }
    DASHED = {"no_clear_link", "quiet"}

    def test_every_signal_has_its_role_and_icon(self):
        code = read(self.STATUS)
        found = {k: (role, icon, bool(dashed)) for k, role, icon, dashed in
                 re.findall(r"^\s+([a-z_]+): \{ role: \"([a-z]+)\", icon: ([A-Za-z]+)(, dashed: true)? \},?$", code, re.M)}
        self.assertEqual({k: v[:2] for k, v in found.items()}, self.EXPECTED)
        self.assertEqual({k for k, v in found.items() if v[2]}, self.DASHED)       # a dashed edge: nothing found, or unclear

    def test_the_verdict_words(self):
        code = read(self.STATUS)
        for words in ('return "Not yet";', 'return "Yes";', "`Yes, with ${conditions} ${conditions === 1 ? \"condition\" : \"conditions\"}`"):
            self.assertIn(words, code)

    def test_no_component_decides_a_status_colour_itself(self):
        """The old per-component tables of status colours are gone: a status is drawn by StatusChip from SIGNALS."""
        for path in sources():
            if path == self.STATUS:
                continue
            code = read(path)
            self.assertNotRegex(code, r"var\(--(?:status|stake)-", f"{os.path.relpath(path, WEB)} picks a status colour itself")

    def test_the_chat_answer_reads_without_script(self):
        """The answer is in the server's HTML: the arrival is the stylesheet's, started by a class set in the head."""
        chat = read(os.path.join(WEB, "components", "core", "chat-answer.tsx"))
        self.assertNotIn('"use client"', chat)
        layout = read(LAYOUT)
        self.assertIn("chat-first", layout)
        self.assertIn("bs-chat-seen", layout)
        self.assertIn('CHAT_SEEN_KEY = "bs-chat-seen"', read(os.path.join(WEB, "components", "core", "chat-arrival.tsx")))
        css = read(os.path.join(WEB, "app", "globals.css"))
        self.assertRegex(css, r"@media \(prefers-reduced-motion: no-preference\) \{\s*\.chat-first \.chat-dots")     # nothing moves under reduced motion
        self.assertIn('aria-hidden="true" className="chat-dots', chat)                # the dots are not announced


class ClearEverywhereTest(unittest.TestCase):
    """D2: the logo, the Next card, the motion rules and the key fields, read from the sources."""

    def test_the_logo_is_your_block(self):
        mark = read(os.path.join(ROOT, "docs", "brand", "mark.svg"))
        icon = read(os.path.join(WEB, "app", "icon.svg"))
        for drawing in (mark, icon):
            self.assertEqual(len(re.findall(r"<rect ", drawing)), 9)                  # nine city blocks
            self.assertEqual(len(re.findall(r'fill="#1F2DE6"', drawing)), 1)          # one of them yours
        self.assertNotIn("<text", read(os.path.join(ROOT, "docs", "brand", "logo-light.svg")))     # outlined: GitHub has no web fonts
        self.assertIn("#525EFF", read(os.path.join(ROOT, "docs", "brand", "logo-dark.svg")).upper().replace("#525EFF", "#525EFF"))
        self.assertTrue(os.path.exists(os.path.join(ROOT, "docs", "brand", "mark-512.png")))
        # in the page the logo is drawn inline (an SVG image file is painted on the main thread in a document of its
        # own): the header's lockup and the chat avatar are the brand file's drawing, in the tokens' colours
        inline = read(os.path.join(WEB, "components", "core", "logo.tsx"))
        wordmark = re.search(r'<path fill="#0F172A" d="([^"]+)"/>', read(os.path.join(ROOT, "docs", "brand", "logo-light.svg"))).group(1)
        self.assertIn(f'd="{wordmark}"', inline)
        self.assertEqual(len(re.findall(r"\[\d+, \d+\]", inline)), 8)             # eight blocks in strong text, and the cobalt one
        self.assertNotRegex(inline, r"#[0-9a-fA-F]{6}")
        self.assertIn("<LogoLockup", read(os.path.join(WEB, "components", "core", "site-header.tsx")))
        self.assertIn("<LogoMark", read(os.path.join(WEB, "components", "core", "chat-answer.tsx")))     # the mark is the chat avatar
        for path in sources():
            self.assertNotRegex(read(path), r'src="/(?:logo|icon)\.svg"', path)

    def test_every_report_screen_ends_with_the_next_card(self):
        shell = read(os.path.join(WEB, "components", "core", "app-shell.tsx"))
        frame = read(os.path.join(WEB, "components", "screens", "frame.tsx"))
        self.assertIn("<NextScreen screens={screens} current={current} />", frame)
        self.assertRegex(shell, r"Next: \{next\.label\}")
        self.assertIn("next.question", shell)
        # a screen's heading and the Next card that leads to it read the same words
        for name in ("competition", "customers", "plan", "this-week"):
            code = read(os.path.join(WEB, "components", "screens", f"{name}.tsx"))
            self.assertRegex(code, r"SCREEN_QUESTION(\.|\[\")" + name.replace("-", r"\-"))

    def test_motion_plays_once_and_rests_under_reduced_motion(self):
        css = read(os.path.join(WEB, "app", "globals.css"))
        self.assertRegex(css, r"\.press:active\s*\{\s*transform: scale\(0\.98\)")
        self.assertRegex(css, r"\.card-press:hover\s*\{[^}]*translateY\(-2px\)")
        self.assertIn(".bar-line", css)
        self.assertIn("details.drawer::details-content", css)
        reduced = css[css.index("@media (prefers-reduced-motion: reduce)"):]
        self.assertIn("transition-duration: 0.01ms !important", reduced)
        self.assertRegex(reduced, r"\.press:active,\s*\.card-press:hover\s*\{\s*transform: none")
        loops = re.findall(r"animation:[^;]*infinite", css)
        self.assertEqual(len(loops), 1, loops)       # the loading well, while something loads; nothing else loops
        # the chat arrival is never switched off by changing the root element (that restyles the whole page):
        # a later answer is marked on its own element
        arrival = read(os.path.join(WEB, "components", "core", "chat-arrival.tsx"))
        self.assertNotIn('documentElement.classList.remove("chat-first")', arrival)
        self.assertIn('classList.add("chat-seen")', arrival)
        self.assertIn(".chat-first .chat-seen:not(.chat-arriving) .chat-reply", css)
        count = read(os.path.join(WEB, "components", "core", "count-up.tsx"))
        self.assertIn("prefers-reduced-motion: reduce", count)
        self.assertIn("sr-only", count)             # a screen reader reads the value, not the count

    def test_the_key_fields_take_a_paste_and_a_password_manager(self):
        code = read(os.path.join(WEB, "components", "live", "keys-dialog.tsx"))
        self.assertIn('type="password"', code)
        self.assertNotIn('autoComplete="off"', code)
        self.assertNotIn("onPaste", code)
        self.assertIn("name={`${f.id}-api-key`}", code)

    def test_selected_is_a_border_never_a_fill(self):
        for name in ("ranked-cards.tsx", "compare-table.tsx"):
            code = read(os.path.join(WEB, "components", "where", name))
            self.assertNotRegex(code, r"on && \"[^\"]*bg-cobalt-wash")
        css = read(os.path.join(WEB, "app", "globals.css"))
        self.assertRegex(css, r"\.picked\s*\{[^}]*inset 0 0 0 2px var\(--cobalt\)")


class SignOffTest(unittest.TestCase):
    """D2b: Home's stage and its motion, the centred band, and review shots that keep their colours."""

    def test_the_stage_breaks_out_of_its_frame_and_its_chips_are_real_text(self):
        chat = read(os.path.join(WEB, "components", "core", "chat-answer.tsx"))
        self.assertNotIn('"use client"', chat)                         # the answer is still the server's HTML
        # the chips come after the answer card, so they are read after it
        self.assertLess(chat.index("stage-card"), chat.index("{framed ? chips : null}"))
        self.assertIn("{framed ? null : (", chat)                        # no dots on the stage
        chips = read(os.path.join(WEB, "components", "home", "stage-chips.tsx"))
        self.assertNotIn('"use client"', chips)
        self.assertIn("hidden", chips)                                  # hidden on a phone
        self.assertIn("sm:inline-flex", chips)
        self.assertIn("plural(shops,", chips)                           # the report's own count
        self.assertIn("busiestHour(busy)", chips)                       # and its own busiest hour
        self.assertNotRegex(chips, r">\s*\d")                           # no figure typed into the chip
        home = read(os.path.join(WEB, "app", "page.tsx"))
        # what leaves the hero sideways is clipped on the hero, not on the page (the sticky header still works)
        self.assertRegex(home, r'<section aria-labelledby="promise" className="overflow-x-clip')
        self.assertNotIn("overflow-x-clip", read(LAYOUT))

    def test_the_stage_arrives_once_in_view_and_follows_only_a_mouse(self):
        css = read(os.path.join(WEB, "app", "globals.css"))
        mouse = "@media (hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference) {"
        self.assertEqual(css.count(mouse), 1)
        reduce = css.index("@media (prefers-reduced-motion: reduce)")
        drift = css[css.index(mouse):reduce]
        before = css[:css.index(mouse)]
        arrival = before[before.rindex("@media (prefers-reduced-motion: no-preference) {"):]
        outside = before[:before.rindex("@media (prefers-reduced-motion: no-preference) {")] + css[reduce:]
        # the pointer's shift is for a mouse only; the arrival plays on a phone too; neither under reduced motion
        self.assertIn("var(--sx", drift)
        self.assertNotIn("var(--sx", arrival + outside)
        self.assertNotRegex(drift + outside, r"animation:\s*stage-")
        for piece in ("stage-bubble-in", "stage-card-in", "stage-pop", "stage-tick", "stage-drift"):
            self.assertRegex(arrival, r"animation:\s*" + piece)
        self.assertNotIn("infinite", arrival + drift)                   # nothing loops
        self.assertNotRegex(arrival + drift, r"h1|#promise|\.text-hero")    # the headline is never part of it
        # it plays when the stage is first in view (or on Replay), never for an answer this visit has seen
        self.assertIn(":is(.stage.stage-in:not(.chat-seen), .stage.chat-arriving) > .stage-bubble", arrival)
        # only the script that will show the pieces hides them
        self.assertIn(".stage.stage-watch:not(.stage-in, .chat-seen, .chat-arriving)", arrival)
        self.assertEqual(len(re.findall(r"opacity: 0;", arrival)), 1)
        # every piece starts within 400 ms and all of it has ended by 800
        self.assertIn("stage-drift var(--duration-arrive) var(--ease-out-expo) 400ms both", arrival)
        self.assertIn("calc(280ms + var(--i, 0) * 60ms)", arrival)
        watch = read(os.path.join(WEB, "lib", "stage.ts"))
        self.assertIn('classList.contains("chat-first")', watch)        # once per browser session
        self.assertIn('"(prefers-reduced-motion: reduce)"', watch)
        self.assertIn("IntersectionObserver", watch)
        self.assertLess(watch.index('classList.add("stage-watch")'), watch.index('classList.add("stage-in")'))
        self.assertIn("seen.disconnect()", watch)                       # once
        chat = read(os.path.join(WEB, "components", "core", "chat-answer.tsx"))
        self.assertIn("dangerouslySetInnerHTML={{ __html: STAGE_SCRIPT }}", chat)     # before the first paint, without React
        moves = read(os.path.join(WEB, "components", "core", "chat-arrival.tsx"))
        self.assertIn("watchStage(", moves)                             # and for a Home reached by moving between pages
        self.assertIn('"(hover: hover) and (pointer: fine)"', moves)
        self.assertIn('"(prefers-reduced-motion: reduce)"', moves)
        self.assertIn('e.pointerType !== "mouse"', moves)

    def test_the_chips_stand_clear_of_the_question_and_the_answer(self):
        chips = read(os.path.join(WEB, "components", "home", "stage-chips.tsx"))
        # the hour chip hangs under the answer's bottom edge: 16 pixels under it at both break-outs (12 and 32)
        self.assertIn("stage-chip-b top-full -right-3 mt-7 px-3 lg:-right-8 lg:mt-12", chips)
        self.assertNotIn("-bottom-4", chips)
        self.assertIn("stage-chip", read(os.path.join(ROOT, "tools", "check_optics.py")))       # measured in the browser

    def test_try_your_own_idea_is_one_centred_column(self):
        start = read(os.path.join(WEB, "components", "home", "start.tsx"))
        self.assertIn("mx-auto flex max-w-220", start)                   # 880 pixels at most, centred
        self.assertIn('className="text-h1"', start)                      # the heading at h1 size
        self.assertIn("text-ask-phone", start)
        self.assertIn("sm:text-ask", start)
        self.assertIn("h-14", start)                                     # fields 56 high
        self.assertIn("sm:w-80", start)                                  # and at least 280 wide
        self.assertIn("sm:w-96", start)
        self.assertIn("sm:items-baseline", start)                        # words, fields and "?" on one baseline
        css = read(os.path.join(WEB, "app", "globals.css"))
        self.assertRegex(css, r"--text-ask:\s*2\.5rem")                  # 40 on a laptop
        self.assertRegex(css, r"--text-ask-phone:\s*1\.75rem")           # 28 on a phone
        home = read(os.path.join(WEB, "app", "page.tsx"))
        self.assertIn('className="border-y border-border bg-surface-subtle py-section"', home)     # the same space above and below

    def test_review_shots_keep_their_colours(self):
        for name in ("shoot_d1.py", "shoot_d2.py", "shoot_panels.py", "shoot_screens.py", "shoot_d2b.py"):
            code = read(os.path.join(ROOT, "tools", name))
            self.assertNotIn(".quantize(", code, name)
            self.assertNotIn("Quantize", code, name)


if __name__ == "__main__":
    unittest.main()
