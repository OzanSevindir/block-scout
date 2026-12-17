"""The demo video's script and the pure parts of its tool (tools/make_demo.py). No browser, no network, no voice.

The tool is dev-only (requirements-dev.txt); without its packages these tests are skipped.
"""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
try:
    import yaml

    import make_demo as demo
except ImportError as e:  # pragma: no cover
    demo, WHY = None, str(e)
else:
    WHY = ""


def actions(scene: dict) -> list[dict]:
    return (scene.get("pre") or []) + (scene.get("actions") or []) + (scene.get("post") or [])


@unittest.skipIf(demo is None, f"the video tool's packages are not installed: {WHY}")
class DemoScriptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "tools", "demo_script.yaml"), encoding="utf-8") as f:
            cls.script = yaml.safe_load(f)
        cls.facts, cls.notes = demo.build_facts(cls.script)
        cls.scenes = demo.fill(cls.script["scenes"], cls.facts)

    def test_no_number_is_typed_into_the_narration(self):
        for scene in self.script["scenes"]:
            self.assertIsNone(re.search(r"\d", scene.get("voice") or ""), f"a digit typed into {scene['id']}: use a slot")

    def test_every_slot_is_a_fact_from_the_samples(self):
        for scene in self.script["scenes"]:
            for slot in re.findall(r"\{(\w+)\}", scene.get("voice") or ""):
                self.assertIn(slot, self.facts)
        for key, spec in self.script["facts"].items():
            self.assertRegex(spec["path"], r"^(report|where)\.")

    def test_the_numbers_are_the_samples(self):
        f = self.facts
        self.assertEqual((f["shops"], f["staff_drinks"], f["drink_price"], f["hoods"], f["thin_shops"]), ("20", "92", "$6.50", "eight", "5"))
        self.assertEqual(f["best_fit"], "Capitol Hill")
        self.assertIn("424 reviews from 6 of the 20 shops", f["read_line"])

    def test_a_difference_from_the_script_is_listed_and_the_sample_wins(self):
        self.assertTrue(any(n.startswith("question:") for n in self.notes))
        self.assertFalse(any(n.startswith("check failed") for n in self.notes), self.notes)
        spoken = " ".join(demo.spoken(s["voice"]) for s in self.scenes if s.get("voice"))
        self.assertIn(self.facts["question"], spoken)

    def test_tags_go_to_the_voice_and_never_to_a_caption(self):
        scene = next(s for s in self.scenes if "[" in (s.get("voice") or ""))
        clean = demo.spoken(scene["voice"])
        self.assertNotIn("[", clean)
        self.assertTrue(clean.startswith("Says who?"))
        times = demo.char_times(clean, None, 10.0)
        for cue in demo.caption_cues(clean, times, 10.0, 100):
            self.assertNotRegex(cue["text"], r"[\[\]]")

    def test_the_voice_timestamps_skip_the_tags(self):
        text = "[skeptical] Hi. [calm] Go on."
        chars = list(text)
        alignment = {"characters": chars, "character_start_times_seconds": [i * 0.1 for i in range(len(chars))],
                     "character_end_times_seconds": [(i + 1) * 0.1 for i in range(len(chars))]}
        clean = demo.spoken(text)
        times = demo.char_times(clean, alignment, 3.0)
        self.assertEqual(clean, "Hi. Go on.")
        self.assertAlmostEqual(times[0][0], text.index("H") * 0.1)
        self.assertAlmostEqual(times[clean.index("G")][0], text.index("G") * 0.1)
        cues = demo.caption_cues(clean, times, 3.0, 100)
        self.assertEqual([c["text"] for c in cues], ["Hi.", "Go on."])
        self.assertAlmostEqual(demo.anchor("Go on", clean, times, 3.0), text.index("G") * 0.1)
        self.assertEqual(demo.anchor("end", clean, times, 3.0), 3.0)

    def test_a_long_sentence_is_cut_at_a_comma_and_a_price_is_not_a_sentence_end(self):
        clean = "At $6.50 a drink, about 92 drinks a day just cover the staff, which is a long way to say very little at all really."
        times = demo.char_times(clean, None, 8.0)
        cues = demo.caption_cues(clean, times, 8.0, 60)
        self.assertEqual(len(cues), 2)
        self.assertTrue(cues[0]["text"].endswith(","))
        self.assertEqual(len(demo.split_sentences("It costs $6.50 a drink. Fine.")), 2)

    def test_a_pause_inside_a_take_moves_what_follows_it_and_nothing_before(self):
        clean = "Hi there. Go on."
        times = [(i * 0.1, i * 0.1 + 0.08) for i in range(len(clean))]
        cuts, later, length = demo.pause_cuts(clean, times, 2.0, [{"before": "Go on", "s": 1.0}])
        g = clean.index("G")
        self.assertEqual(length, 3.0)
        self.assertEqual(later[:g - 1], times[:g - 1])                 # the first sentence keeps its times
        self.assertAlmostEqual(later[g][0], times[g][0] + 1.0)         # the second starts a second later
        self.assertEqual(len(cuts), 1)
        self.assertTrue(times[g - 2][1] <= cuts[0][0] <= times[g][0])  # the cut falls in the gap between them
        with self.assertRaises(ValueError):
            demo.pause_cuts(clean, times, 2.0, [{"before": "never said", "s": 1.0}])

    def test_the_video_never_goes_where_it_must_not(self):
        text = yaml.safe_dump([actions(s) for s in self.scenes])
        for banned in ("This week", "Check rivals now", "Start the scan", "Start the report", "Test keys", "this-week"):
            self.assertNotIn(banned, text)
        kinds = {a["do"] for s in self.scenes for a in actions(s)}
        self.assertNotIn("type", kinds)          # nothing is ever typed, so no key can be
        self.assertLessEqual(kinds, {"title", "card", "spot", "unspot", "scroll", "glide", "hover", "click", "drag_slider", "key", "stage", "wait"})

    def test_the_credit_cap_and_the_first_and_last_cards(self):
        self.assertEqual(demo.MAX_CHARS, 3000)
        total = sum(len(s["voice"]) for s in self.scenes if s.get("voice"))
        self.assertLess(total, demo.MAX_CHARS)
        self.assertEqual(self.scenes[0]["id"], "title")
        self.assertFalse(self.scenes[0].get("voice"))
        end = next(a for a in actions(self.scenes[-1]) if a["do"] == "title")
        lines = [ln["text"] for ln in end["card"]["lines"]]
        self.assertIn("Voice by ElevenLabs", lines)
        self.assertIn("github.com/OzanSevindir/block-scout", lines)

    def test_the_key_is_never_part_of_what_the_tool_says(self):
        self.assertEqual(demo._scrub("ElevenLabs answered 401 for key sk_abc", "sk_abc"), "ElevenLabs answered 401 for key ***")
        with open(os.path.join(ROOT, "tools", "make_demo.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertNotRegex(src, r"print\([^)]*\bkey\b[^)]*\)")

    def test_the_spotlight_is_dark_never_cobalt(self):
        self.assertIn("outline: 3px solid ${INK}", demo.OVERLAY_JS)
        self.assertNotIn("1F2DE6", demo.OVERLAY_JS.upper())
        self.assertGreaterEqual(demo.SPOT_MIN, 1.5)

    def test_the_file_it_makes_fits_a_readme(self):
        self.assertEqual(demo.HARD_LIMIT, 10_000_000)                 # GitHub's limit for a README video
        self.assertLess(demo.TARGET_BYTES * 1.012, demo.HARD_LIMIT)   # the target, with its tolerance, stays under it
        with open(os.path.join(ROOT, "tools", "make_demo.py"), encoding="utf-8") as f:
            src = f.read()
        for flag in ('"-pass", "1"', '"-pass", "2"', '"-preset", "slow"', '"128k"', '"+faststart"'):
            self.assertIn(flag, src)
        self.assertEqual((demo.OUT_W, demo.OUT_H, demo.FPS), (1280, 720, 30))
        self.assertEqual((demo.VIEW_W, demo.VIEW_H), (1440, 810))


if __name__ == "__main__":
    unittest.main()
