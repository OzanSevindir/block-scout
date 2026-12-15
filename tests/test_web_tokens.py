"""The map's colours are typed into the map code (MapLibre paints on a canvas and cannot read CSS variables).
They must equal the design tokens in web/app/globals.css, and no other colour may be typed there. Standard
library only: the files are read as text."""
from __future__ import annotations

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSS = os.path.join(ROOT, "web", "app", "globals.css")
MAP = os.path.join(ROOT, "web", "components", "market", "map-panel.tsx")
OTHER_MAP_CODE = [os.path.join(ROOT, "web", "components", "where", "neighborhood-map.tsx")]
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")


def tokens() -> dict[str, str]:
    """--name: #hex from the :root block of globals.css (the first value wins, as in the cascade's :root)."""
    with open(CSS, encoding="utf-8") as f:
        css = f.read()
    root = re.search(r":root\s*\{(.*?)\n\}", css, re.S)
    out: dict[str, str] = {}
    for name, value in re.findall(r"(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{3,8})\s*;", root.group(1) if root else ""):
        out.setdefault(name, value.lower())
    return out


def map_block() -> tuple[dict[str, str], str]:
    """The MAP_TOKENS pairs, and the map file with that block cut out."""
    with open(MAP, encoding="utf-8") as f:
        code = f.read()
    m = re.search(r"export const MAP_TOKENS = \{(.*?)\} as const;", code, re.S)
    if not m:
        return {}, code
    pairs = dict((k, v.lower()) for k, v in re.findall(r'"(--[a-z0-9-]+)":\s*"(#[0-9a-fA-F]{3,8})"', m.group(1)))
    return pairs, code[:m.start()] + code[m.end():]


class MapColoursTest(unittest.TestCase):
    def test_every_map_colour_equals_its_token(self):
        pairs, _ = map_block()
        self.assertTrue(pairs, "map-panel.tsx declares its colours in MAP_TOKENS")
        css = tokens()
        for name, value in pairs.items():
            self.assertIn(name, css, f"{name} is not a token in globals.css")
            self.assertEqual(value, css[name], f"the map's {name} is {value}, globals.css says {css[name]}")

    def test_no_other_colour_is_typed_into_the_map_code(self):
        _, rest = map_block()
        self.assertEqual(HEX.findall(rest), [], "a colour typed outside MAP_TOKENS in map-panel.tsx")
        for path in OTHER_MAP_CODE:
            with open(path, encoding="utf-8") as f:
                self.assertEqual(HEX.findall(f.read()), [], f"a colour typed into {os.path.basename(path)}")

    def test_the_sequential_scale_is_complete(self):
        pairs, _ = map_block()
        self.assertEqual([k for k in pairs if k.startswith("--seq-")], [f"--seq-{i}" for i in range(1, 7)])


if __name__ == "__main__":
    unittest.main()
