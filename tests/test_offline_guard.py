"""Offline guard: with BLOCKSCOUT_OFFLINE on, no engine call reaches SerpApi, Tavily or Anthropic.

Run: python -m unittest discover -s tests -v
Every test also replaces the network entry points with mocks that fail on use, so nothing here can call out
even if the guard were broken.
"""
from __future__ import annotations

import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import keys  # noqa: E402
import offline  # noqa: E402

try:
    import block_scout  # noqa: E402
    import llm  # noqa: E402
    import reviews  # noqa: E402
    import serp  # noqa: E402
    import tavily_tools  # noqa: E402
    ENGINE = True
except ImportError:  # dependencies not installed: the env-only tests below still run
    ENGINE = False

KEY_VARS = [v for names in offline.KEY_VARS.values() for v in names]


def env(**values):
    """Environment with no API keys and no offline switch, plus the given values."""
    drop = {k.upper() for k in KEY_VARS + [offline.ENV_VAR, "SERPAPI_MODE"]}   # Windows upper-cases env names
    clean = {k: v for k, v in os.environ.items() if k.upper() not in drop}
    return mock.patch.dict(os.environ, {**clean, **values}, clear=True)


class DefaultsTest(unittest.TestCase):
    def test_on_by_default_without_keys(self):
        with env():
            self.assertTrue(offline.is_offline())
            self.assertEqual(offline.reason(), "no API keys configured")
            with self.assertRaises(offline.OfflineError):
                offline.guard("Tavily")

    def test_off_by_default_with_a_key(self):
        with env(), keys.activate(keys.Keys(tavily="placeholder")):
            self.assertFalse(offline.is_offline())
            offline.guard("Tavily")  # does not raise

    def test_a_key_in_the_environment_alone_counts_for_nothing(self):
        # keys come from the run (keys.activate), never from the environment by themselves
        with env(TAVILY_API_KEY="placeholder", ANTHROPIC_API_KEY="placeholder", SERPAPI_API_KEY="placeholder"):
            self.assertTrue(offline.is_offline())
            self.assertEqual(offline.reason(), "no API keys configured")
            with self.assertRaises(offline.OfflineError):
                offline.guard("Tavily")

    def test_the_guard_holds_without_keys_even_when_switched_off(self):
        # BLOCKSCOUT_OFFLINE=0 with no keys: no call goes out, whatever the switch says
        with env(BLOCKSCOUT_OFFLINE="0"):
            for service in ("Anthropic", "Tavily", "SerpApi"):
                with self.assertRaises(offline.OfflineError) as cm:
                    offline.guard(service)
                self.assertIn(f"no {service} key", str(cm.exception))
            offline.guard("Seattle open data")     # needs no key: the switch alone decides

    def test_a_service_without_its_key_is_not_called(self):
        with env(BLOCKSCOUT_OFFLINE="0"), keys.activate(keys.Keys(serpapi="placeholder")):
            offline.guard("SerpApi")
            with self.assertRaises(offline.OfflineError):
                offline.guard("Anthropic")

    def test_explicit_switch_wins_both_ways(self):
        with env(BLOCKSCOUT_OFFLINE="1", ANTHROPIC_API_KEY="placeholder", SERPAPI_API_KEY="placeholder"):
            self.assertTrue(offline.is_offline())
        with env(BLOCKSCOUT_OFFLINE="0"):
            self.assertFalse(offline.is_offline())

    def test_unknown_value_fails_safe(self):
        with env(BLOCKSCOUT_OFFLINE="maybe", TAVILY_API_KEY="placeholder"):
            self.assertTrue(offline.is_offline())

    def test_error_and_status_never_show_keys(self):
        with env(BLOCKSCOUT_OFFLINE="1"), keys.activate(keys.Keys(anthropic="placeholder-key-value")):
            with self.assertRaises(offline.OfflineError) as cm:
                offline.guard("Anthropic")
            self.assertNotIn("placeholder-key-value", str(cm.exception))
            self.assertNotIn("placeholder-key-value", repr(offline.status()))
            self.assertEqual(offline.status()["keys"]["Anthropic"], True)

    def test_not_a_runtime_error(self):
        # the engine catches RuntimeError for "service unavailable"; offline must not be swallowed there
        self.assertFalse(issubclass(offline.OfflineError, RuntimeError))


@unittest.skipUnless(ENGINE, "engine dependencies not installed")
class EngineTest(unittest.TestCase):
    def setUp(self):
        boom = AssertionError("network entry point reached while offline")
        patches = [
            env(BLOCKSCOUT_OFFLINE="1", ANTHROPIC_API_KEY="placeholder", TAVILY_API_KEY="placeholder",
                SERPAPI_API_KEY="placeholder"),
            mock.patch("requests.get", side_effect=boom),
            mock.patch("requests.post", side_effect=boom),
            mock.patch("requests.Session.request", side_effect=boom),
            mock.patch.object(llm.anthropic, "Anthropic", side_effect=boom),
            mock.patch.object(tavily_tools, "TavilyClient", side_effect=boom),
            mock.patch.object(llm, "_client", None),
            mock.patch.object(tavily_tools, "_client", None),
            mock.patch("cache.read", return_value=None),   # nothing cached: every call would go live
            mock.patch("cache.write"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        serp.start_run()

    def test_anthropic(self):
        with self.assertRaises(offline.OfflineError):
            llm.client()
        with self.assertRaises(offline.OfflineError):
            llm.json_call("system", "prompt", {"type": "object"})
        with self.assertRaises(offline.OfflineError):
            block_scout._claude("test", "system", "prompt", {"type": "object"}, llm.EXTRACT_MODEL, "low", 100, False)

    def test_tavily(self):
        with self.assertRaises(offline.OfflineError):
            tavily_tools.tavily()
        # these wrappers swallow every other error; offline must come through
        for call in (lambda: tavily_tools.search("q"), lambda: tavily_tools.extract(["https://example.com"]),
                     lambda: tavily_tools.search_cached("q"), lambda: tavily_tools.extract_cached(["https://example.com"])):
            with self.assertRaises(offline.OfflineError):
                call()

    def test_serpapi(self):
        with self.assertRaises(offline.OfflineError):
            serp.search({"engine": "google_maps", "q": "bubble tea"})
        with self.assertRaises(offline.OfflineError):
            serp._get({"engine": "google_maps"})
        usage = serp.serpapi_usage()          # the UI footer must not call the Account API, or raise
        self.assertTrue(usage["offline"])
        self.assertIsNone(usage["plan_searches_left"])

    def test_cached_responses_still_served(self):
        with mock.patch("cache.read", return_value={"results": [], "cached": True}):
            self.assertEqual(serp.search({"engine": "google_maps", "q": "bubble tea"})["cached"], True)
            self.assertEqual(tavily_tools.search_cached("q")["cached"], True)

    def test_pipeline_does_not_swallow_it(self):
        place = {"name": "Test Shop", "data_id": "test", "yelp_place_id": None}
        with self.assertRaises(offline.OfflineError):
            reviews.deep_dive(place, [], False)       # has a catch-all that turns errors into notes
        with self.assertRaises(offline.OfflineError):
            block_scout._profile(place, "bubble tea", [], False)
        with self.assertRaises(offline.OfflineError):
            list(block_scout.scout("bubble tea", "University District"))


if __name__ == "__main__":
    unittest.main()
