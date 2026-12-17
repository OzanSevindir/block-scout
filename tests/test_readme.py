"""The README, the hero image and what a shared link shows. Sources only: no browser, no network."""
import os
import re
import struct
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts: str) -> str:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class ReadmeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = read("README.md")

    def test_the_sections_come_in_order(self):
        heads = re.findall(r"^## (.+)$", self.text, flags=re.M)
        self.assertEqual(heads, ["Watch the tour (1:42)", "How to use", "Features", "How it works", "Method", "Data and ethics",
                                 "Tech stack", "Built for", "Credits", "License"])
        top = self.text.split("## Watch the tour")[0]
        self.assertLess(top.index("<picture>"), top.index("Know your block before you open your shop"))
        self.assertLess(top.index("Know your block before you open your shop"), top.index("img.shields.io"))
        self.assertLess(top.index("img.shields.io"), top.index("docs/brand/hero.png"))

    def test_the_logo_swaps_with_the_theme(self):
        self.assertIn('<source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo-dark.svg">', self.text)
        self.assertIn('<img src="docs/brand/logo-light.svg" alt="Block Scout"', self.text)

    def test_the_video_has_its_place_and_the_loop_is_folded(self):
        tour = self.text.split("## Watch the tour (1:42)")[1].split("## How to use")[0]
        self.assertIn("<!-- demo video: drag videos/block-scout-demo.mp4 here on github.com -->", tour)
        self.assertLess(tour.index("<details>"), tour.index("docs/demo.gif"))
        self.assertIn("<summary>No sound? The 30-second loop</summary>", tour)

    def test_every_image_has_alt_text_and_every_local_path_exists(self):
        images = re.findall(r"!\[([^\]]*)\]\(([^)\s]+)\)", self.text)
        self.assertGreaterEqual(len(images), 11)           # 3 badges, the hero, the loop, 6 features
        for alt, _ in images:
            self.assertGreater(len(alt.strip()), 8)
        for tag in re.findall(r"<img\b[^>]*>", self.text):
            self.assertRegex(tag, r'alt="[^"]+"')
        local = [p for _, p in images] + re.findall(r"(?<!!)\[[^\]]+\]\(([^)\s]+)\)", self.text) + re.findall(r'(?:src|srcset)="([^"]+)"', self.text)
        for path in local:
            if not path.startswith(("http://", "https://", "#")):
                self.assertTrue(os.path.exists(os.path.join(ROOT, path)), f"{path} is not in the repository")

    def test_six_features_each_with_its_screenshot(self):
        features = self.text.split("## Features")[1].split("## How it works")[0]
        shots = re.findall(r"docs/screenshots/([a-z-]+)\.png", features)
        self.assertEqual(shots, ["summary", "proof", "competition", "customers", "plan", "where-to-open"])
        for name in ("The answer first.", "The proof and how sure.", "The competition map.", "What costs stars.",
                     "The money check and first steps.", "Where to open."):
            self.assertIn(f"**{name}**", features)

    def test_the_pipeline_is_drawn_and_names_who_does_what(self):
        m = re.search(r"```mermaid\n(.+?)```", self.text, flags=re.S)
        self.assertIsNotNone(m)
        chart = m.group(1)
        self.assertTrue(chart.startswith("flowchart TD"))
        for words in ("Your question", "Market scan", "Reviews", "Web facts", "Claude Sonnet 5.5<br/>reads the reviews", "Python<br/>counts and grades",
                      "Claude Opus 5.5<br/>proposes hunches", "Python<br/>tests each hunch", "Claude Opus 5.5<br/>rules on them",
                      "Claude Opus 5.5<br/>writes the plan", "Python<br/>checks the words", "report.json", "The site"):
            self.assertIn(words, chart)
        # GitHub wraps a label after a few words, so a label is a name and a few words: the detail is in the list under the chart
        for label in re.findall(r'\["([^"]+)"\]', chart):
            for line in label.split("<br/>"):
                self.assertLessEqual(len(line), 18, line)
        steps = self.text.split("```mermaid")[1].split("```")[1].split("- **The engine**")[0]
        for words in ("1. **Collect.**", "2. **Read and count.**", "3. **Test.**", "4. **Write.**", "Claude Sonnet 5.5 tags every review",
                      "Claude Opus 5.5 proposes the hunches", "Claude Opus 5.5 rules", "Claude Opus 5.5 writes the verdict", "`report.json`"):
            self.assertIn(words, steps)
        # four rows, so the chart fits the page: steps are linked row to row, and across inside a row
        self.assertEqual(re.findall(r'subgraph \w+ \["([^"]+)"\]', chart), ["1. Collect", "2. Read and count", "3. Test", "4. Write"])
        self.assertEqual(chart.count("direction LR"), 4)
        self.assertIn("Q --> collect --> read --> test --> write --> D --> F", chart)
        # the models the chart names are the ones the engine calls for those stages
        llm = read("llm.py")
        self.assertIn('EXTRACT_MODEL = "claude-sonnet-5-5"', llm)
        self.assertIn('REASON_MODEL = "claude-opus-5-5"', llm)
        engine = read("block_scout.py")
        for stage in ("hunches", "judge", "strategy", "moves", "write_plain"):
            self.assertRegex(engine, rf'_claude\("{stage}",[^\n]*llm\.REASON_MODEL')

    def test_the_origin_is_one_quiet_line(self):
        built = self.text.split("## Built for")[1].split("## Credits")[0]
        self.assertIn("Built for Claude Community x Tavily Build Day, Seattle, December 2026.", built)
        self.assertLess(len(built.split()), 30)
        low = self.text.lower()
        for banned in ("hackathon", "rebuilt", "began", "what came after", "prize", "judg", "winner", "legacy/", "handoff"):
            self.assertNotIn(banned, low)

    def test_the_credits_name_what_the_site_and_the_tour_use(self):
        credits = self.text.split("## Credits")[1].split("## License")[0]
        for name in ("ElevenLabs", "OpenFreeMap", "OpenStreetMap", "MapLibre GL JS", "City of Seattle Open Data",
                     "Funnel Display", "Funnel Sans", "SIL Open Font License"):
            self.assertIn(name, credits)
        layout = read("web", "app", "layout.tsx")
        self.assertIn("Funnel_Display", layout)
        self.assertIn("Funnel_Sans", layout)
        self.assertIn("tiles.openfreemap.org", read("web", "components", "market", "map-panel.tsx"))

    def test_no_key_or_token_is_written_down(self):
        for path in (("README.md",), ("tools", "make_hero.py"), ("tools", "publish_space.py"), ("web", "lib", "site.ts")):
            self.assertNotRegex(read(*path), r"sk-ant-|sk_[0-9a-f]{20}|hf_[A-Za-z0-9]{20}|tvly-[A-Za-z0-9]{8}|[0-9a-f]{40}")


class HeroTest(unittest.TestCase):
    def test_the_hero_is_the_right_size_and_small_enough_for_a_social_preview(self):
        with open(os.path.join(ROOT, "docs", "brand", "hero.png"), "rb") as f:
            data = f.read()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", data[16:24]), (1280, 640))
        self.assertLess(len(data), 1_000_000)

    def test_a_shared_link_shows_the_same_image(self):
        with open(os.path.join(ROOT, "docs", "brand", "hero.png"), "rb") as a, open(os.path.join(ROOT, "web", "app", "opengraph-image.png"), "rb") as b:
            self.assertEqual(a.read(), b.read())
        self.assertIn("Should you open here?", read("web", "app", "opengraph-image.alt.txt"))
        layout, site = read("web", "app", "layout.tsx"), read("web", "lib", "site.ts")
        self.assertIn("metadataBase: new URL(SITE_URL)", layout)
        self.assertIn('card: "summary_large_image"', layout)
        self.assertIn('SITE_URL = "https://block-scout-seattle.vercel.app"', site)
        hero = read("tools", "make_hero.py")
        self.assertIn('HEADLINE = "Should you open here?"', hero)
        self.assertIn("LEAD = \"Block Scout reads your rivals' reviews and answers first, with proof.\"", hero)
        self.assertIn("Should you open here? Block Scout reads your rivals' reviews and answers first, with proof.", site)

    def test_the_space_card_carries_the_hero_and_the_promise(self):
        card = read("tools", "publish_space.py")
        self.assertIn("thumbnail: {hero}", card)
        self.assertIn("docs/brand/hero.png", card)
        self.assertIn('PROMISE = "Know your block before you open your shop"', card)


if __name__ == "__main__":
    unittest.main()
