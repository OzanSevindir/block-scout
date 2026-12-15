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


if __name__ == "__main__":
    unittest.main()
