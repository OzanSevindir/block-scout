"""The design tokens of Clear (DESIGN.md v2), checked where they are written. Standard library only: the files are
read as text.

  - Colours live in web/app/globals.css and nowhere else. A component never types a colour. The few places that
    must (TYPED_COLOURS below, each with its reason) are checked value by value against the stylesheet.
  - No arbitrary Tailwind value for spacing, radius or shadow in a component (p-[13px], rounded-[3px],
    shadow-[...]): the scales are the tokens'.
  - Every text pair is at least 4.5:1 and every edge or mark that carries meaning at least 3:1, on the ground it
    is used on (WCAG contrast, computed from the stylesheet's values).
  - Padding grows with the screen from the responsive tokens (--row-y, --row-x, --cell-gap, --card-pad,
    --section-gap, --page-x); a card, a section or a table cell never types a padding of its own.
  - One face for figures: no mono face in a component (an API key in its field is the one exception).
"""
from __future__ import annotations

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
CSS = os.path.join(WEB, "app", "globals.css")
MAP = os.path.join(WEB, "components", "market", "map-panel.tsx")
GALLERY_TOKENS = os.path.join(WEB, "app", "design-system", "tokens.ts")
LAYOUT = os.path.join(WEB, "app", "layout.tsx")
HEX = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b")

# The places a colour is typed outside the stylesheet, and why. Each is checked against the stylesheet below.
TYPED_COLOURS = {
    MAP: "MapLibre paints on a canvas and cannot read CSS variables: MAP_TOKENS copies the tokens it needs",
    GALLERY_TOKENS: "the design system page prints each token's value and computes its contrast: VALUES copies them",
    LAYOUT: "the theme-color meta tag cannot read a CSS variable: it copies --page",
}
GENERATED = {os.path.join(WEB, "lib", "report.ts"), os.path.join(WEB, "lib", "where.ts")}

# An arbitrary value for spacing, radius or shadow. Sizes (w-[..], max-w-[60ch], grid-cols-[..]) are layout, not scale.
ARBITRARY = re.compile(
    r"(?<![\w-])-?(?:"
    r"(?:p[xytrblse]?|m[xytrblse]?|gap(?:-[xy])?|space-[xy]|inset(?:-[xy])?|top|right|bottom|left|start|end|scroll-[mp][xytrblse]?)"
    r"|rounded(?:-[a-z]{1,2}){0,2}"
    r"|(?:shadow|drop-shadow|inset-shadow)"
    r")-\[[^\]]+\]")
# Arbitrary values that must stay, each with a one-line reason. Empty: none is needed.
ARBITRARY_ALLOWED: dict[str, str] = {}


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def root_block() -> str:
    return re.search(r":root\s*\{(.*?)\n\}", read(CSS), re.S).group(1)


def declared() -> dict[str, str]:
    """--name: value for every custom property of :root, as written (the first wins)."""
    out: dict[str, str] = {}
    for name, value in re.findall(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", root_block()):
        out.setdefault(name, value.strip())
    return out


def tokens() -> dict[str, str]:
    """--name: #hex for every colour token, with var(--other) followed to its value. Mixed colours are left out."""
    raw = declared()
    out: dict[str, str] = {}
    for name in raw:
        value, seen = raw[name], set()
        while (m := re.fullmatch(r"var\((--[a-z0-9-]+)\)", value)) and m.group(1) in raw and m.group(1) not in seen:
            seen.add(m.group(1))
            value = raw[m.group(1)]
        if HEX.fullmatch(value):
            out[name] = value.lower()
    return out


def luminance(hex_: str) -> float:
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4   # noqa: E731
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def sources(*tops: str, ext: tuple[str, ...] = (".tsx", ".ts")) -> list[str]:
    out = []
    for top in tops:
        for folder, _, files in os.walk(os.path.join(WEB, top)):
            out += [os.path.join(folder, f) for f in files if f.endswith(ext)]
    return sorted(out)


ROLES = ("good", "careful", "risk", "neutral", "info", "idea")
TINTS = tuple(f"--{r}-tint" for r in ROLES)

# text (4.5:1): token -> the grounds it is read on
TEXT_PAIRS: dict[str, tuple[str, ...]] = {
    "--text-strong": ("--page", "--surface-subtle", "--cobalt-wash", *TINTS, "--map-1", "--map-2", "--map-3",
                      "--heat-1", "--heat-2", "--heat-3", "--heat-4"),          # a word or the few-shops dot on the lighter steps
    "--text": ("--page", "--surface-subtle", "--cobalt-wash", *TINTS),
    "--text-muted": ("--page", "--surface-subtle", "--cobalt-wash", *TINTS),     # any text on a tint is muted or stronger
    "--text-subtle": ("--page",),                                                 # captions on white only
    "--cobalt": ("--page", "--surface-subtle", "--cobalt-wash"),
    "--on-cobalt": ("--cobalt", "--cobalt-deep"),
    "--on-solid": ("--good", "--careful", "--risk", "--map-4", "--map-5", "--heat-5", "--heat-6"),   # the solid pills; text on the dark map and heat steps
    **{f"--{r}": (f"--{r}-tint", "--page") for r in ROLES},
}
# an edge or a mark that carries meaning (3:1)
MARK_PAIRS: dict[str, tuple[str, ...]] = {
    "--border-strong": ("--page", "--surface-subtle"),          # fields, neutral chip edges
    **{f"--{r}-edge": (f"--{r}-tint", "--page") for r in ROLES if r != "info"},
    "--info-edge": ("--info-tint", "--page", "--surface-subtle"),   # the how-sure meter and the steadiness marks, on a striped row too
    "--info": ("--page",),                                      # the typical-price line
    "--map-4": ("--page",), "--map-5": ("--map-1",),            # public data: the globe on its teal tile
    "--cobalt": ("--page", "--surface-subtle"),                 # your shop in a chart, the focus ring
    "--chart-1": ("--page",), "--chart-2": ("--page",), "--chart-3": ("--page",), "--chart-4": ("--page",),
}
# decoration only: no floor, and so never the one thing that says something
DECORATION = ("--border",)


def map_block() -> tuple[dict[str, str], str]:
    """The MAP_TOKENS pairs, and the map file with that block cut out."""
    code = read(MAP)
    m = re.search(r"export const MAP_TOKENS = \{(.*?)\} as const;", code, re.S)
    if not m:
        return {}, code
    pairs = dict((k, v.lower()) for k, v in re.findall(r'"(--[a-z0-9-]+)":\s*"(#[0-9a-fA-F]{3,8})"', m.group(1)))
    return pairs, code[:m.start()] + code[m.end():]


class TypedColoursTest(unittest.TestCase):
    def test_no_component_types_a_colour(self):
        for path in sources("app", "components", "lib"):
            if path in TYPED_COLOURS or path in GENERATED:
                continue
            self.assertEqual(HEX.findall(read(path)), [], f"a colour typed into {os.path.relpath(path, WEB)}: use a token")

    def test_every_map_colour_equals_its_token(self):
        pairs, rest = map_block()
        self.assertTrue(pairs, "map-panel.tsx declares its colours in MAP_TOKENS")
        css = tokens()
        for name, value in pairs.items():
            self.assertIn(name, css, f"{name} is not a token in globals.css")
            self.assertEqual(value, css[name], f"the map's {name} is {value}, globals.css says {css[name]}")
        self.assertEqual(HEX.findall(rest), [], "a colour typed outside MAP_TOKENS in map-panel.tsx")
        self.assertEqual([k for k in pairs if k.startswith("--map-")], [f"--map-{i}" for i in range(1, 6)])     # the five teal steps

    def test_the_gallerys_values_equal_the_stylesheet(self):
        code = read(GALLERY_TOKENS)
        m = re.search(r"export const VALUES: Record<string, string> = \{(.*?)\n\};", code, re.S)
        pairs = dict((k, v.lower()) for k, v in re.findall(r'"(--[a-z0-9-]+)":\s*"(#[0-9a-fA-F]{3,8})"', m.group(1)))
        css = tokens()
        self.assertGreater(len(pairs), 30)
        for name, value in pairs.items():
            self.assertEqual(value, css.get(name), f"tokens.ts says {name} is {value}, globals.css says {css.get(name)}")
        self.assertEqual(HEX.findall(code[:m.start()] + code[m.end():]), [], "a colour typed outside VALUES in tokens.ts")

    def test_the_theme_colour_is_the_page(self):
        typed = HEX.findall(read(LAYOUT))
        self.assertEqual([x.lower() for x in typed], [tokens()["--page"]])


class ScalesTest(unittest.TestCase):
    def test_no_arbitrary_spacing_radius_or_shadow(self):
        found = []
        for path in sources("app", "components", ext=(".tsx",)):
            for m in ARBITRARY.finditer(read(path)):
                if m.group(0) not in ARBITRARY_ALLOWED:
                    found.append(f"{os.path.relpath(path, WEB)}: {m.group(0)}")
        self.assertEqual(found, [], "use the spacing, radius and shadow scales")

    def test_the_scales_are_the_specs(self):
        raw = declared()
        self.assertEqual([raw[f"--radius-{n}"] for n in ("chip", "control", "card", "panel", "bubble")], ["6px", "10px", "14px", "20px", "18px"])
        self.assertEqual([raw[f"--duration-{n}"] for n in ("quick", "base", "slow", "arrive")], ["120ms", "200ms", "320ms", "400ms"])
        for name in ("xs", "sm", "md"):                       # shadows from the strong text colour, at 4 to 12 percent
            alphas = [float(a) for a in re.findall(r"rgb\(15 23 42 / ([0-9.]+)\)", raw[f"--shadow-{name}"])]
            self.assertTrue(alphas and all(0.04 <= a <= 0.12 for a in alphas), f"--shadow-{name}: {alphas}")
        css = read(CSS)
        self.assertIn("--radius-*: initial;", css)            # the framework's own radius and shadow steps are off
        self.assertIn("--shadow-*: initial;", css)
        self.assertRegex(css, r"--text-hero:\s*3\.5rem")      # 56 on a desktop
        self.assertRegex(css, r"--text-hero-phone:\s*2\.25rem")   # 36 on a phone
        self.assertRegex(css, r"--text-small:\s*0\.875rem")   # 14: the smallest
        sizes = [float(x) for x in re.findall(r"--text-[a-z0-9-]+:\s*([0-9.]+)rem", css)]
        self.assertGreaterEqual(min(sizes), 0.875)


class ContrastTest(unittest.TestCase):
    def check(self, pairs: dict[str, tuple[str, ...]], floor: float):
        css = tokens()
        low = []
        for fg, grounds in pairs.items():
            for bg in grounds:
                self.assertIn(fg, css, f"{fg} is not a colour token")
                self.assertIn(bg, css, f"{bg} is not a colour token")
                ratio = contrast(css[fg], css[bg])
                if ratio < floor:
                    low.append(f"{fg} on {bg}: {ratio:.2f}:1")
        self.assertEqual(low, [], f"under {floor}:1")

    def test_every_text_pair_is_at_least_4_5(self):
        self.check(TEXT_PAIRS, 4.5)

    def test_every_edge_and_mark_is_at_least_3(self):
        self.check(MARK_PAIRS, 3.0)

    def test_subtle_text_is_for_white_only(self):
        css = tokens()
        self.assertLess(contrast(css["--text-subtle"], css["--surface-subtle"]), 4.5)       # which is why it is never used there
        offenders = [os.path.relpath(p, WEB) for p in sources("app", "components", ext=(".tsx",))
                     if re.search(r'"[^"\n]*\bbg-(?:surface-subtle|[a-z]+-tint)\b[^"\n]*\btext-subtle\b|"[^"\n]*\btext-subtle\b[^"\n]*\bbg-(?:surface-subtle|[a-z]+-tint)\b', read(p))]
        self.assertEqual(offenders, [], "text-subtle set on a subtle surface or a tint")

    def test_the_hairline_is_decoration(self):
        css = tokens()
        for name in DECORATION:
            self.assertLess(contrast(css[name], css["--page"]), 3.0)      # so it must never be the only sign of a state

    def test_every_spec_value(self):
        css = tokens()
        spec = {"--page": "#ffffff", "--surface-subtle": "#f6f7f9", "--border": "#e4e7ec", "--border-strong": "#7d8799",
                "--text-strong": "#0f172a", "--text": "#334155", "--text-muted": "#475569", "--text-subtle": "#64748b",
                "--cobalt": "#1f2de6", "--cobalt-wash": "#eef0ff",
                "--good": "#15803d", "--good-tint": "#f0fdf4", "--good-edge": "#16a34a",
                "--careful": "#b45309", "--careful-tint": "#fffbeb", "--careful-edge": "#d97706",
                "--risk": "#b91c1c", "--risk-tint": "#fef2f2", "--risk-edge": "#dc2626",
                "--neutral": "#475569", "--neutral-tint": "#f1f5f9", "--neutral-edge": "#7d8799",
                "--info": "#0369a1", "--info-tint": "#f0f9ff", "--info-edge": "#0284c7",
                "--idea": "#6d28d9", "--idea-tint": "#f5f3ff", "--idea-edge": "#8b5cf6",
                "--map-1": "#ccebe6", "--map-2": "#8fd3c8", "--map-3": "#3fae9f", "--map-4": "#0f7f73", "--map-5": "#0b4f49",
                "--heat-1": "#86efac", "--heat-2": "#facc15", "--heat-3": "#f59e0b", "--heat-4": "#ea580c", "--heat-5": "#dc2626", "--heat-6": "#991b1b",
                "--chart-1": "#c2410c", "--chart-2": "#00735c", "--chart-3": "#a16207", "--chart-4": "#2f7fb5"}
        self.assertEqual({k: css.get(k) for k in spec}, spec)

    def test_the_heat_steps_darken_one_by_one(self):
        css = tokens()
        lum = [luminance(css[f"--heat-{i}"]) for i in range(1, 7)]
        self.assertEqual(lum, sorted(lum, reverse=True), "the order must hold without colour")
        self.assertNotIn("--seq-", read(CSS))                  # the teal steps left the busy hours
        self.assertEqual([p for p in sources("app", "components") if "--seq-" in read(p) or "bg-seq-" in read(p)], [])


def at_width(width: int) -> dict[str, str]:
    """The responsive tokens as they stand at a window width: :root, then each min-width block that applies."""
    css = read(CSS)
    out = declared()
    for rem, block in re.findall(r"@media \(min-width: (\d+)rem\) \{\s*:root \{(.*?)\}\s*\}", css, re.S):
        if width >= int(rem) * 16:
            out.update((k, v.strip()) for k, v in re.findall(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", block))
    return out


class ResponsivePaddingTest(unittest.TestCase):
    NAMES = ("--row-y", "--row-x", "--cell-gap", "--card-pad", "--section-gap", "--page-x")

    def test_the_paddings_grow_with_the_screen(self):
        want = {390: ("8px", "16px", "8px", "16px", "48px", "16px"),
                768: ("12px", "24px", "12px", "20px", "64px", "24px"),
                1279: ("12px", "24px", "12px", "20px", "64px", "24px"),
                1280: ("16px", "32px", "12px", "24px", "80px", "32px")}
        for width, values in want.items():
            got = at_width(width)
            self.assertEqual(tuple(got[n] for n in self.NAMES), values, f"at {width}")
            self.assertTrue(all(int(v[:-2]) % 4 == 0 for v in values))            # on the 4-pixel grid
            self.assertEqual(int(got["--row-x"][:-2]), 2 * int(got["--row-y"][:-2]))   # one unit tall to two wide

    def test_the_page_the_sections_the_cards_and_the_rows_use_them(self):
        css = read(CSS)
        for rule, token in ((r"\.wrap\s*\{[^}]*", "--page-x"), (r"\.section\s*\{[^}]*", "--section-gap"), (r"\.card-pad\s*\{[^}]*", "--card-pad"),
                            (r"\.row\s*\{[^}]*", "--row-y"), (r"\.row\.row-pad\s*\{[^}]*", "--row-x")):
            self.assertIn(token, re.search(rule, css).group(0), f"{rule} does not use {token}")

    def test_no_component_types_a_card_section_or_cell_padding(self):
        fixed = r"-?p[xytrblse]?-(?:\d|\[)"
        found = []
        for path in sources("app", "components", ext=(".tsx",)):
            code = read(path)
            name = os.path.relpath(path, WEB)
            # a card (.card, .sheet) with a padding typed beside it; a section with its own block padding
            for m in re.finditer(r'"(?:[^"\n]*[\s])?(?:card|sheet)(?![\w-])[^"\n]*"', code):
                if re.search(r"(?<![\w-])" + fixed, m.group(0)):
                    found.append(f"{name}: {m.group(0)[:70]}")
            for m in re.finditer(r"<(?:Sheet|Band|Section)\b[^>]*className=\"([^\"]*)\"", code):
                if re.search(r"(?<![\w:-])" + fixed, m.group(1)):
                    found.append(f"{name}: {m.group(0)[:70]}")
            # a table cell pads with --row-y, --row-x and --cell-gap
            if name.replace(os.sep, "/") == "components/where/compare-table.tsx":
                for m in re.finditer(r"<t[dh]\b[^>]*>", code):
                    if re.search(r"(?<![\w-])" + fixed, m.group(0)):
                        found.append(f"{name}: {m.group(0)[:70]}")
        self.assertEqual(found, [], "use the responsive padding tokens (card-pad, section, py-row-y, px-row-x, px-cell)")


class NoOldNamesTest(unittest.TestCase):
    """D2 removed the earlier look's token names: nothing reads them any more."""
    OLD = r"(?:paper|sheet|sunk|ink|ink-muted|ink-faint|rule|rule-strong|rule-control|praised|mixed|complaint|nodata|seq-\d|chart-5|chart-rest)"

    def test_the_stylesheet_has_no_alias(self):
        css = read(CSS)
        self.assertEqual(re.findall(r"--(?:color-)?" + self.OLD + r"(?:-bg)?\s*:", css), [])
        self.assertEqual(re.findall(r"var\(--" + self.OLD + r"(?:-bg)?\)", css), [])
        self.assertEqual(re.findall(r"--(?:status|sure|stake)-[a-z-]+\s*:", css), [])

    def test_no_component_uses_an_old_name(self):
        klass = re.compile(r"(?<![\w-])(?:text|bg|border|ring|fill|stroke|decoration|outline|divide|from|to|via)-" + self.OLD + r"(?:-bg)?(?![\w-])")
        found = []
        for path in sources("app", "components", "lib"):
            if path in GENERATED:
                continue
            code = read(path)
            hits = klass.findall(code) + re.findall(r"var\(--" + self.OLD + r"(?:-bg)?\)", code)
            if hits:
                found.append(f"{os.path.relpath(path, WEB)}: {sorted(set(hits))[:4]}")
        self.assertEqual(found, [])


class OneFaceForFiguresTest(unittest.TestCase):
    KEY_FIELD = os.path.join("components", "live", "keys-dialog.tsx")       # an API key in its field: characters, not a figure

    def test_no_mono_face_for_figures(self):
        css = read(CSS)
        self.assertNotIn("dm-mono", css.lower())
        self.assertNotIn("DM_Mono", read(LAYOUT))
        block = re.search(r"\.num,\s*\.figure\s*\{(.*?)\}", css, re.S) or re.search(r"\.num\s*\{(.*?)\}", css, re.S)
        self.assertIn("tabular-nums", block.group(1))
        self.assertNotIn("font-family", block.group(1))
        users = [os.path.relpath(p, WEB) for p in sources("app", "components", ext=(".tsx",)) if "font-mono" in read(p)]
        self.assertEqual(users, [self.KEY_FIELD])


if __name__ == "__main__":
    unittest.main()
