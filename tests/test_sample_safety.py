"""Public samples must never carry raw reviews, reviewer names, emails, internal IDs, keys or tokens.

Run: python -m unittest discover -s tests -v
Three layers:
1. every committed samples/*.json passes the checker;
2. the checker itself is proven on poisoned documents (it must fail on each kind of leak);
3. tools/make_sample.py is run on a synthetic run full of things that must not come through.
Standard library only, no network. Key-like strings are assembled at run time so this file holds none.
"""
from __future__ import annotations

import copy
import glob
import json
import os
import sys
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import make_sample  # noqa: E402
import sample_safety as safety  # noqa: E402

COSTS = os.path.join(ROOT, "samples", "live.costs.json")      # what a live run uses: numbers, not a sample of a run
SAMPLES = sorted(p for p in glob.glob(os.path.join(ROOT, "samples", "*.json")) if p != COSTS)
DEMO = os.path.join(ROOT, "samples", "bubble-tea-university-district.json")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def excerpt(text="The tea was fresh and not too sweet.", **kw):
    return {"rival": "Shop A", "text": text, "source": "Google", "month": "2026-11", **kw}


def clean_doc() -> dict:
    return {
        "concept": "bubble tea", "area": "Testville", "as_of": "2026-12-12", "snapshot_date": "2026-12-12",
        "note": safety.NOTE,
        "stages": {
            "competitors": {"source": "test", "data": {"universe": [{"id": "shop-a", "name": "Shop A", "rating": 4.5}],
                                                       "sources": [{"title": "A page", "url": "https://example.com/a?q=tea"}]}},
            "profiles": {"source": "test", "data": [{
                "place": {"id": "shop-a", "name": "Shop A"},
                "excerpts": [{"text": "The tea was fresh and not too sweet.", "sentiment": "pro", "theme": "taste",
                              "source": "Google", "month": "2026-11"}]}]},
            "analysis": {"source": "test", "data": {"gaps": [{"opportunity_id": "theme:taste", "gap": "Taste",
                                                              "excerpt": excerpt()}]}},
        },
    }


class CommittedSamplesTest(unittest.TestCase):
    def test_demo_sample_exists(self):
        self.assertTrue(os.path.exists(DEMO), "run: python tools/make_sample.py")

    def test_every_sample_is_safe(self):
        for path in SAMPLES:
            with self.subTest(sample=os.path.basename(path)):
                self.assertEqual(safety.problems(load(path)), [])

    def test_the_live_cost_note_holds_only_its_numbers(self):
        if not os.path.exists(COSTS):
            self.skipTest("no cost note")
        note = load(COSTS)
        allowed = {"note", "from_sample", "report_searches_max", "report_searches_capped", "report_tavily_credits_max", "where_searches_least",
                   "where_searches_most", "where_claude_calls", "claude_usd_low", "claude_usd_high", "claude_receipt_usd"}
        self.assertLessEqual(set(note), allowed)
        self.assertTrue(all(isinstance(v, (int, float)) for k, v in note.items() if k not in ("note", "from_sample")))

    def test_demo_sample_header(self):
        doc = load(DEMO)
        self.assertEqual(doc["snapshot_date"], "2026-12-13")
        self.assertEqual(doc["note"], "Based on public reviews. A snapshot, not an endorsement or criticism.")
        self.assertEqual((doc["concept"], doc["area"]), ("bubble tea", "University District"))

    def test_demo_sample_keeps_the_report(self):
        st = load(DEMO)["stages"]
        self.assertGreaterEqual(len(st["competitors"]["data"]["universe"]), 10)
        self.assertTrue(all(p.get("lat") and p.get("lng") for p in st["competitors"]["data"]["universe"]))
        self.assertTrue(st["signals"]["data"]["pain_matrix"])
        self.assertTrue(st["strategy"]["data"]["verdict"])
        self.assertEqual(len(st["moves"]["data"]["moves"]), 3)
        for p in st["profiles"]["data"]:
            self.assertLessEqual(len(p["excerpts"]), 3)
            self.assertNotIn("reviews", p)

    def test_no_review_text_outside_excerpts(self):
        """Stronger check, only where the original runs are on disk (runs/ is not in git)."""
        runs = glob.glob(os.path.join(ROOT, "runs", "block_scout", "bubble-tea-university-district-*.json"))
        if not runs:
            self.skipTest("runs/ not present")
        doc = load(DEMO)
        for path in runs:
            self.assertEqual(safety.review_leaks(doc, load(path)), [], os.path.basename(path))


class CheckerCatchesLeaksTest(unittest.TestCase):
    """Each poisoned document must be rejected, for the right reason."""

    def assertFlags(self, doc, needle):
        found = safety.problems(doc)
        self.assertTrue(any(needle in p for p in found), f"expected a problem containing {needle!r}, got {found}")

    def test_clean_document_passes(self):
        self.assertEqual(safety.problems(clean_doc()), [])

    def test_raw_review_array(self):
        doc = clean_doc()
        doc["stages"]["profiles"]["data"][0]["reviews"] = [{"rating": 5, "snippet": "Great tea."}]
        self.assertFlags(doc, "raw-material field")
        doc = clean_doc()   # same content under an innocent name
        doc["stages"]["profiles"]["data"][0]["latest"] = [{"rating": 1, "text": "Too sweet.", "date": "2026-12-01"}]
        self.assertFlags(doc, "raw review array")

    def test_review_tags_and_rival_check_news(self):
        for key in ("review_tags", "review_ids", "news", "last_result", "evidence_quotes"):
            doc = clean_doc()
            doc["stages"]["analysis"]["data"][key] = ["x"]
            self.assertFlags(doc, "raw-material field")

    def test_too_many_excerpts(self):
        doc = clean_doc()
        doc["stages"]["profiles"]["data"][0]["excerpts"] = [
            {"text": f"Excerpt number {i} about the tea.", "source": "Yelp", "month": "2026-10"} for i in range(4)]
        self.assertFlags(doc, "more than 3 excerpts")
        doc = clean_doc()   # three on the profile plus a fourth, different one on an insight
        doc["stages"]["profiles"]["data"][0]["excerpts"] = [
            {"text": f"Excerpt number {i} about the tea.", "source": "Yelp", "month": "2026-10"} for i in range(3)]
        self.assertFlags(doc, "distinct review excerpts")

    def test_more_than_one_excerpt_per_insight(self):
        doc = clean_doc()
        doc["stages"]["analysis"]["data"]["gaps"][0]["excerpt"] = [excerpt(), excerpt("Another one about the tea.")]
        self.assertFlags(doc, "must be one excerpt or null")

    def test_long_excerpt(self):
        doc = clean_doc()
        doc["stages"]["analysis"]["data"]["gaps"][0]["excerpt"] = excerpt(" ".join(["word"] * 26))
        self.assertFlags(doc, "26 words")

    def test_excerpt_needs_source_and_month(self):
        doc = clean_doc()
        doc["stages"]["analysis"]["data"]["gaps"][0]["excerpt"] = excerpt(source="TripAdvisor")
        self.assertFlags(doc, "source must be Google or Yelp")
        doc = clean_doc()
        doc["stages"]["analysis"]["data"]["gaps"][0]["excerpt"] = excerpt(month="2026-11-27T02:43:09Z")
        self.assertFlags(doc, "month must be YYYY-MM")

    def test_reviewer_names(self):
        for field in ("user", "author", "reviewer", "username", "contributor_id", "profile_url"):
            doc = clean_doc()
            doc["stages"]["analysis"]["data"]["gaps"][0][field] = "Jordan P."
            self.assertFlags(doc, "reviewer identity field")
        doc = clean_doc()
        doc["stages"]["analysis"]["data"]["gaps"][0]["excerpt"] = excerpt(name="Jordan P.")
        self.assertFlags(doc, "excerpt has extra fields")

    def test_review_and_place_ids(self):
        review_id = "Ci9DQUlRQUNv" + "ZENodHljRjlvT21Z" * 3
        doc = clean_doc()
        doc["stages"]["analysis"]["data"]["gaps"][0]["review_id"] = "r1"
        self.assertFlags(doc, "internal ID field")
        doc = clean_doc()
        doc["stages"]["analysis"]["data"]["gaps"][0]["ref"] = review_id
        self.assertFlags(doc, "internal ID")
        doc = clean_doc()
        doc["stages"]["competitors"]["data"]["universe"][0]["place"] = "ChIJ" + "P56j_coVkFQRvYmtsrRIjfo"
        self.assertFlags(doc, "Google place ID")

    def test_emails(self):
        doc = clean_doc()
        doc["stages"]["analysis"]["data"]["gaps"][0]["gap"] = "Write to owner" + "@" + "example.com for details."
        self.assertFlags(doc, "email address")

    def test_api_keys_and_tokens(self):
        fakes = {
            "Anthropic-style key": "sk-" + "ant-" + "api03-" + "Ab1" * 20,
            "Tavily-style key": "tvly-" + "dev-" + "Zx9" * 10,
            "hex token": "0a1b2c3d" * 8,
            "JWT": "eyJ" + "hbGciOiJIUzI1NiJ9" + "." + "eyJ" + "zdWIiOiIxMjM0NTY3ODkwIn0" + "." + "c2lnbmF0dXJl",
            "Google API key": "AIza" + "Sy" + "D4e" * 11,
            "bearer token": "Bearer " + "abcDEF123" * 4,
            "key assignment": "api_key" + "=" + "not-a-real-value",
            "key, token or internal ID": "q7" + "Xk29LmPq84ZrTn" * 2,
        }
        for label, fake in fakes.items():
            with self.subTest(kind=label):
                doc = clean_doc()
                doc["stages"]["analysis"]["data"]["gaps"][0]["gap"] = f"note {fake} end"
                self.assertFlags(doc, label)

    def test_key_in_url(self):
        doc = clean_doc()
        doc["stages"]["competitors"]["data"]["sources"][0]["url"] = "https://serpapi.com/search.json?engine=yelp&api_" + "key=abc123"
        self.assertFlags(doc, "may carry a credential")

    def test_configured_key_value(self):
        fake = "configured-" + "placeholder-" + "value-123"
        doc = clean_doc()
        doc["stages"]["analysis"]["data"]["gaps"][0]["gap"] = f"prefix {fake} suffix"
        with unittest.mock.patch.dict(os.environ, {"SERPAPI_API_KEY": fake}):
            self.assertFlags(doc, "configured API key")

    def test_api_metadata_and_raw_page_text(self):
        doc = clean_doc()
        doc["usage"] = {"calls": 3}
        self.assertFlags(doc, "API or run metadata field")
        doc = clean_doc()
        doc["stages"]["competitors"]["data"]["sources"][0]["content"] = "Page text."
        self.assertFlags(doc, "raw-material field")
        doc = clean_doc()
        doc["stages"]["competitors"]["data"]["sources"][0]["title"] = "page " * 200
        self.assertFlags(doc, "character string")

    def test_header_required(self):
        doc = clean_doc()
        del doc["snapshot_date"]
        self.assertFlags(doc, "snapshot_date")
        doc = clean_doc()
        doc["note"] = "Anything else"
        self.assertFlags(doc, "note missing or changed")

    def test_review_leak_check(self):
        run = {"stages": {"profiles": {"data": [{"reviews": [
            {"snippet": "We waited forty minutes for two drinks and the pearls were hard in the middle."}]}]}}}
        doc = clean_doc()
        self.assertEqual(safety.review_leaks(doc, run), [])
        doc["stages"]["analysis"]["data"]["gaps"][0]["gap"] = "One said we waited forty minutes for two drinks and the pearls were hard."
        self.assertTrue(safety.review_leaks(doc, run))


# ---------- the builder, on a synthetic run ----------

LONG = ("The brown sugar milk tea here is rich and smooth and the pearls are warm and chewy every single time "
        "we visit, which is honestly rare for a shop this busy on a weekend afternoon in the rain.")
REVIEWS_A = [
    ("a1", "google", 5, "2026-11-20T10:00:00Z", LONG),
    ("a2", "google", 2, "2026-11-18T10:00:00Z", "The line moved slowly and we waited nearly thirty minutes for two drinks."),
    ("a3", "yelp", 4, "2026-10-02T10:00:00Z", "Plenty of seats upstairs and the wifi was fast enough for a study session."),
    ("a4", "yelp", 1, "2026-09-12T10:00:00Z", "The guy at the register rolled his eyes when I asked for less sugar."),
    ("a5", "yelp", 3, "2026-08-30T10:00:00Z", "Half sugar still tasted like full sugar to me and my friend."),
    ("a6", "google", 5, "2026-08-01T10:00:00Z", "Mango green tea tasted like real fruit and was not syrupy at all."),
    ("a7", "google", 2, "2026-07-15T10:00:00Z", "I wish they would stay open later during exam weeks for students."),
]
TAGS_A = [
    ("a1", "pos:taste", LONG), ("a2", "neg:wait time", REVIEWS_A[1][4]), ("a3", "pos:seating/space", REVIEWS_A[2][4]),
    ("a4", "neg:staff/service", REVIEWS_A[3][4]), ("a5", "neg:sweetness control", REVIEWS_A[4][4]),
    ("a6", "pos:taste", REVIEWS_A[5][4]), ("a7", "wish", REVIEWS_A[6][4]),
]


def synthetic_run() -> dict:
    """A made-up run for two made-up shops, seeded with everything a sample must not carry."""
    by_id = {r[0]: r for r in REVIEWS_A}
    place = {"name": "Shop A", "place_id": "ChIJ" + "fakefakefakefakefake1234", "data_id": "0x1234567890ab:0xabcdef123456",
             "yelp_place_id": "fakeYelpId0000000000AA", "rating": 4.4, "review_count": 300, "lat": 47.66, "lng": -122.31,
             "hours_week": {"monday": "11 AM–10 PM"}, "website": "https://shop-a.example/?utm_source=google&fbclid=abc",
             "quadrant": "Leaders", "deep": True,
             "press": [{"title": "Best tea in Testville", "url": "https://news.example/best?utm_medium=x#top",
                        "domain": "news.example", "published_date": None, "kind": "best"}]}
    q = lambda rid, key: {"quote": by_id[rid][4], "iso_date": by_id[rid][3], "source": by_id[rid][1],  # noqa: E731
                          "theme": key.partition(":")[2], "count": 5}
    profile = {
        "place": place, "notes": ["Yelp reviews unavailable (HTTP 429)"],
        "reviewer_emails": ["someone" + "@" + "example.com"],          # a field the allowlist has never heard of
        "sources": {"google": {"label": "Google reviews (SerpApi)", "fetched": 4, "pages_fetched": 1, "complete": False,
                               "total_available": None}},
        "stats": {"overall_rating": 4.4, "overall_count": 300, "owner_response_rate": 0.2},
        "analysis": {
            "name": "Shop A", "source": "Claude", "reviews_analyzed": 7, "summary": "Customers praise taste and seating.",
            "pros": [q("a1", "pos:taste"), q("a3", "pos:seating/space"), q("a6", "pos:taste")],
            "cons": [dict(q("a4", "neg:staff/service"), count=9), q("a2", "neg:wait time"), q("a5", "neg:sweetness control")],
            "wishes": [{"wish": "later hours in exam weeks", **{k: v for k, v in q("a7", "wish").items() if k != "theme"}}],
            "review_tags": [{"review_id": rid, "source": by_id[rid][1], "rating": by_id[rid][2], "iso_date": by_id[rid][3],
                             "quotes": {key: text}} for rid, key, text in TAGS_A],
        },
        "rough_patch": {"flag": True, "reason": "wait time", "evidence_quotes": [q("a2", "neg:wait time")],
                        "recent_text_reviews": 9, "note": None},
        "reviews": [{"review_id": rid, "source": src, "rating": rating, "iso_date": iso, "snippet": text, "likes": 0,
                     "user": {"name": "Jordan P.", "link": "https://maps.example/contrib/123"},
                     "has_owner_response": False} for rid, src, rating, iso, text in REVIEWS_A],
        "menu": {"name": "Shop A", "benchmark_item": "classic milk tea", "benchmark_price": 6.0, "search_error": None,
                 "sources": [{"title": "Menu", "url": "https://shop-a.example/menu?ref=maps", "domain": "shop-a.example",
                              "extracted": True}]},
    }
    cell = {"competitor": "Shop A", "value": "mixed", "count": 4, "pos": 2, "neg": 2, "quote": q("a2", "neg:wait time")}
    return {
        "concept": "bubble tea", "area": "Testville", "as_of": "2026-12-12", "started_at": "2026-12-12T10:00:00",
        "timings": {"moves": 20.1}, "usage": {"serpapi": {"plan_searches_left": 200}, "claude": {"input_tokens": 9}},
        "stages": {
            "competitors": {"source": "Tavily List + Google Maps (SerpApi)", "data": {
                "universe": [place], "deep_set": ["Shop A"], "press_results": {"best": [{**place["press"][0], "businesses": ["Shop A"]}]},
                "coming_soon": [], "queries": {"best": "best bubble tea in Testville"}, "errors": {"trends": "HTTP 500"},
                "trends": [{"title": "Tea trends", "url": "https://trends.example/2026", "domain": "trends.example",
                            "content": "Raw page text. " * 100, "published_date": None}],
                "sources": [{"title": "Tea trends", "url": "https://trends.example/2026", "domain": "trends.example"}]}},
            "profiles": {"source": "Google reviews (SerpApi) + Claude", "data": [profile]},
            "signals": {"source": "Python", "data": {
                "universe_size": 1, "median_rating": 4.4, "pain_matrix": [{"theme": "wait time", "cells": [cell]}],
                "rival_watch": [{"name": "Shop A", "rating": 4.4, "status": "Steady", "data_id": place["data_id"],
                                 "newest_low_review": {"quote": REVIEWS_A[3][4], "iso_date": REVIEWS_A[3][3],
                                                       "rating": 1, "source": "yelp"}}],
                "opportunities": [{"id": "theme:wait time", "score": 40.0}]}},
            "analysis": {"source": "Claude", "data": {
                "gaps": [{"opportunity_id": "theme:wait time", "gap": "Waits are long.", "number": "4 complaints",
                          "evidence": f"12 wait complaints; Shop A: '{REVIEWS_A[1][4]}' Seating is praised.",
                          "how_to_win": "Staff two people at peak.", "score": 40.0},
                         {"opportunity_id": "theme:sweetness control", "gap": "Drinks run sweet.", "number": "1 complaint",
                          "evidence": f"Shop A: '{REVIEWS_A[4][4]}' Shop A: '{REVIEWS_A[5][4]}' Half the menu is sweet.",
                          "how_to_win": "Calibrate sugar levels.", "score": 20.0}],
                "insight_cards": [{"question": "What do customers love and hate here?", "headline": "Taste wins, waits lose",
                                   "number": "4 wait complaints", "so_what": "Speed matters.", "play": "Be fast.",
                                   "evidence": [{"kind": "quote", "text": REVIEWS_A[4][4], "source": "Shop A"},
                                                {"kind": "quote", "text": REVIEWS_A[5][4], "source": "Shop A"},
                                                {"kind": "stat", "text": "4 wait complaints", "source": "theme_totals"}]}],
                "wishes": [{"wish": "Later hours", "count": 1, "quote": REVIEWS_A[6][4]}],
                "errc": {"eliminate": [{"item": "Eye-rolling", "evidence": f"Shop A: '{REVIEWS_A[3][4]}'"}]},
                "pain_matrix": [{"theme": "wait time", "cells": [cell]}], "segments": [{"segment": "students", "mentions": 3}],
                "quotes_dropped": 0}},
            "plays": {"source": "Python", "data": [{"id": 1, "lane": "Place", "play": "Own the late night", "fires": True}]},
            "moves": {"source": "Claude", "data": {"moves": [{"play_id": 1, "lane": "Place", "move": "Open late.",
                                                             "why_now": "Finals start today.", "promo_copy": "Open late for finals.",
                                                             "in_store_sign": "Open late", "kpi": "late sales", "label": "Catalog"}],
                                                   "problems": []}},
            "strategy": {"source": "Claude", "data": {
                "verdict": "go with a twist", "confidence": "medium", "positioning": "The fast, fresh shop.",
                "win_plays": [{"play_id": 1, "play": "Be fast", "lane": "Place",
                               "why_now": f"Waits draw complaints. One Shop A reviewer wrote: '{REVIEWS_A[1][4]}' Speed is open ground.",
                               "what_to_do": "Add a pickup shelf.", "kpi": "wait time", "wildcard": False, "label": "Catalog",
                               "original": False}],
                "reasons": ["Waits are a visible gap."], "risks": ["Crowded field."], "notes": []}},
        },
    }


class BuilderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = synthetic_run()
        cls.doc = make_sample.build(copy.deepcopy(cls.source), "2026-12-12")
        cls.text = json.dumps(cls.doc, ensure_ascii=False)

    def test_output_is_safe(self):
        self.assertEqual(safety.problems(self.doc), [])
        self.assertEqual(safety.review_leaks(self.doc, self.source), [])

    def test_raw_material_is_gone(self):
        for gone in ("Jordan P.", "example.com/contrib", "Raw page text", "HTTP 429", "HTTP 500", "plan_searches_left",
                     "review_id", "ChIJ", "0x1234567890ab", "fakeYelpId", "utm_source", "fbclid", "someone@", "started_at"):
            self.assertNotIn(gone, self.text)
        profile = self.doc["stages"]["profiles"]["data"][0]
        self.assertNotIn("reviews", profile)
        self.assertNotIn("reviewer_emails", profile)   # not on the allowlist, so it never arrives
        self.assertNotIn("review_tags", profile["analysis"])

    def test_three_excerpts_with_source_and_month(self):
        ex = self.doc["stages"]["profiles"]["data"][0]["excerpts"]
        self.assertEqual(len(ex), 3)
        for e in ex:
            self.assertIn(e["source"], ("Google", "Yelp"))
            self.assertRegex(e["month"], r"^\d{4}-\d{2}$")
            self.assertLessEqual(safety.word_count(e["text"]), 25)
        self.assertTrue(any(e["sentiment"] == "pro" for e in ex), "praise keeps a slot")

    def test_long_excerpt_is_trimmed(self):
        every = [e["text"] for e in self.doc["stages"]["profiles"]["data"][0]["excerpts"]]
        trimmed = [t for t in every if t.endswith(safety.ELLIPSIS)]
        if any(LONG.startswith(t.rstrip(safety.ELLIPSIS)) for t in every):
            self.assertTrue(trimmed)
            self.assertEqual(safety.word_count(trimmed[0]), 25)

    def test_excerpt_about_a_person_is_never_published(self):
        self.assertNotIn("rolled his eyes", self.text)
        item = self.doc["stages"]["analysis"]["data"]["errc"]["eliminate"][0]
        self.assertIsNone(item["excerpt"])
        self.assertIsNone(item["evidence"])

    def test_prose_loses_the_quote_and_keeps_the_numbers(self):
        an = self.doc["stages"]["analysis"]["data"]
        self.assertEqual(an["gaps"][0]["evidence"], "12 wait complaints. Seating is praised.")
        why = self.doc["stages"]["strategy"]["data"]["win_plays"][0]["why_now"]
        self.assertEqual(why, "Waits draw complaints. Speed is open ground.")

    def test_two_quotes_in_a_row_are_two_quotes(self):
        # the second gap cites two reviews back to back; each is removed and the first becomes the excerpt
        gap = self.doc["stages"]["analysis"]["data"]["gaps"][1]
        self.assertEqual(gap["evidence"], "Half the menu is sweet.")
        self.assertEqual(gap["excerpt"]["text"], REVIEWS_A[4][4])

    def test_one_excerpt_per_insight(self):
        an = self.doc["stages"]["analysis"]["data"]
        card = an["insight_cards"][0]
        self.assertEqual([e["kind"] for e in card["evidence"]], ["stat"])
        self.assertIsInstance(card["excerpt"], dict)
        self.assertEqual(card["excerpt"]["rival"], "Shop A")
        chosen = {e["text"] for e in self.doc["stages"]["profiles"]["data"][0]["excerpts"]}
        for ins in (an["gaps"][0], card, an["wishes"][0]):
            if ins["excerpt"]:
                self.assertIn(ins["excerpt"]["text"], chosen)   # insights only reuse the rival's three

    def test_links_are_title_and_url_without_tracking(self):
        comp = self.doc["stages"]["competitors"]["data"]
        self.assertEqual(comp["trends"], [{"title": "Tea trends", "url": "https://trends.example/2026"}])
        self.assertEqual(comp["universe"][0]["website"], "https://shop-a.example/")
        self.assertEqual(comp["universe"][0]["press"][0]["url"], "https://news.example/best")
        self.assertEqual(comp["universe"][0]["id"], "shop-a")

    def test_aggregates_survive(self):
        st = self.doc["stages"]
        self.assertEqual(st["profiles"]["data"][0]["stats"]["overall_rating"], 4.4)
        self.assertEqual(st["signals"]["data"]["pain_matrix"][0]["cells"][0]["count"], 4)
        self.assertEqual(st["profiles"]["data"][0]["analysis"]["cons"][0], {"theme": "staff/service", "count": 9})
        self.assertEqual(st["strategy"]["data"]["verdict"], "go with a twist")
        low = st["signals"]["data"]["rival_watch"][0]["newest_low_review"]
        self.assertEqual((low["rating"], low["source"], low["review_month"], low["excerpt"]), (1, "Yelp", "2026-09", None))

    def test_deterministic(self):
        again = make_sample.build(copy.deepcopy(self.source), "2026-12-12")
        self.assertEqual(make_sample.render(again), make_sample.render(self.doc))


if __name__ == "__main__":
    unittest.main()
