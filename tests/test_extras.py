"""Busy hours, shop features and new arrivals, on saved fixtures (tests/fixtures/). No network.

Run: python -m unittest discover -s tests -v
The fixtures keep the real response shapes (Dec 2026) with made-up names, ids, phone numbers and review text.
The three tests asked for: parsing (including a shop with no popular_times), equal weighting, and the
license privacy filter. Plus: nothing we must never keep survives the trim, the offline guard holds, and
fluke odds compare a source with itself.
"""
from __future__ import annotations

import ast
import json
import os
import sys
import unittest
from datetime import date
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]

import analyze  # noqa: E402
import extras  # noqa: E402
from test_analyze import TODAY, fixture, iso  # noqa: E402

try:
    import enrich  # noqa: E402
    import keys  # noqa: E402
    import offline  # noqa: E402
    import serp  # noqa: E402
    ENGINE = True
except ImportError:  # requests / dotenv not installed
    ENGINE = False

FIXTURES = os.path.join(HERE, "fixtures")
NEVER = ("business_phone", "ubi", "city_account_number", "business_legal_name")


def load(name: str) -> dict:
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return json.load(f)


def week(score_by_hour: dict[int, int], opens: str = "10 AM", closes: str = "10 PM") -> dict:
    """A trimmed place with the same curve every day."""
    rows = [{"time": extras.hour_label(h), "busyness_score": score_by_hour.get(h, 0)} for h in range(6, 24)]
    return {"hours": {d: {"opens": opens, "closes": closes} for d in extras.DAYS},
            "popular_times": {"graph_results": {d: list(rows) for d in extras.DAYS}}}


def area(*names: str, far: str | None = None) -> list[dict]:
    out = [{"name": n, "in_area": True, "address": f"{100 * (i + 1)} Test Ave NE, Seattle, WA 98105"} for i, n in enumerate(names)]
    return out + ([{"name": far, "in_area": False, "address": "9 Far Rd, Seattle, WA 98115"}] if far else [])


@unittest.skipUnless(ENGINE, "engine dependencies not installed")
class TrimTest(unittest.TestCase):
    """What is kept of a live response, and what never is."""

    def test_a_knowledge_panel_keeps_popular_times_and_hours_only(self):
        raw = load("serp_google_panel.json")
        kept = enrich.trim_panel(raw)
        self.assertEqual(set(kept), {"title", "place_id", "hours", "popular_times"})
        self.assertEqual(set(kept["popular_times"]), {"graph_results"})                 # the live reading is not kept
        graph = kept["popular_times"]["graph_results"]
        self.assertEqual(set(graph), set(extras.DAYS))
        self.assertEqual(set(graph["friday"][0]), {"time", "busyness_score"})
        self.assertEqual(len(graph["friday"]), 18)                                       # 6 AM to 11 PM
        self.assertIn(" ", json.dumps(raw, ensure_ascii=False))                     # Google's narrow no-break space
        blob = json.dumps(kept, ensure_ascii=False)
        self.assertNotIn(" ", blob)
        self.assertEqual(graph["friday"][15], {"time": "9 PM", "busyness_score": 100})
        self.assertEqual(kept["hours"]["friday"], {"opens": "11 AM", "closes": "12 AM"})
        for gone in ("Made-up", "user_reviews", "web_results", "555-0100", "example.com", "thumbnail", "profiles", "Usually"):
            self.assertNotIn(gone, blob)

    def test_a_place_with_no_popular_times_parses_to_none(self):
        kept = enrich.trim_place(load("serp_maps_place_no_popular_times.json"))
        self.assertEqual(set(kept), {"title", "place_id", "price", "types", "rating", "reviews", "rating_summary", "hours", "extensions",
                                     "popular_times"})
        self.assertIsInstance(kept["types"], list)                                       # Google's types, main type first: public categories
        self.assertIsNone(kept["popular_times"])
        self.assertIsNone(kept["price"])
        self.assertEqual(kept["extensions"], [])                                         # accessibility is not a group we keep
        self.assertEqual(sum(x["amount"] for x in kept["rating_summary"]), 581)
        self.assertEqual(kept["hours"][0], {"sunday": "10 AM–10 PM"})
        blob = json.dumps(kept, ensure_ascii=False)
        for gone in ("Made-up", "user_reviews", "most_relevant", "555-0101", "example.com", "images", "photos", " "):
            self.assertNotIn(gone, blob)
        self.assertIsNone(extras.shop_curve(kept))
        self.assertEqual(enrich.trim_place({}), {"title": None, "place_id": None, "price": None, "types": [], "rating": None, "reviews": None,
                                                 "rating_summary": [], "hours": None,
                                                 "extensions": [], "popular_times": None})

    def test_only_five_attribute_groups_are_kept(self):
        kept = enrich.trim_place(load("serp_maps_place_with_attributes.json"))
        self.assertEqual([next(iter(b)) for b in kept["extensions"]], ["service_options", "offerings", "amenities", "crowd", "highlights"])
        self.assertEqual(kept["price"], "$10–20")
        self.assertNotIn("Made-up", json.dumps(kept))

    def test_the_cached_copy_is_the_trimmed_copy(self):
        raw, written = load("serp_maps_place_no_popular_times.json"), {}
        with mock.patch.dict(os.environ, {"BLOCKSCOUT_OFFLINE": "0", "SERPAPI_MODE": "live"}), \
                keys.activate(keys.Keys(serpapi="test-serpapi-key")), \
                mock.patch("cache.read", return_value=None), \
                mock.patch("cache.write", side_effect=lambda ns, key, data: written.update(data=data)), \
                mock.patch.object(serp, "_get", return_value=raw), \
                mock.patch.object(serp, "_reserve_live_locked", return_value=None):
            out = serp.search({"engine": "google_maps", "place_id": "x"}, ttl=enrich.WEEK, keep=enrich.trim_place)
        self.assertEqual(out, written["data"])
        self.assertNotIn("user_reviews", json.dumps(written["data"]))
        self.assertEqual(enrich.WEEK, 7 * 24 * 3600)
        self.assertEqual((serp.MAX_CALLS_PER_RUN, enrich.MAX_PLACE_LOOKUPS), (60, 22))


class ParsingTest(unittest.TestCase):
    def test_times(self):
        self.assertEqual([extras.parse_hour(t) for t in ("6 AM", "12 PM", "12 AM", "9 PM", "9:30 PM", "Live", None)],
                         [6, 12, 0, 21, 21, None, None])
        self.assertEqual(extras.clean_time("9 PM"), "9 PM")
        self.assertEqual([extras.hour_label(h) for h in (0, 6, 12, 21, 24, 25)], ["12 AM", "6 AM", "12 PM", "9 PM", "12 AM", "1 AM"])

    @unittest.skipUnless(ENGINE, "engine dependencies not installed")
    def test_a_real_curve_is_relative_to_the_shops_own_peak_and_stops_at_closing(self):
        curve = extras.shop_curve(enrich.trim_panel(load("serp_google_panel.json")))
        self.assertEqual(set(curve), set(extras.DAYS))
        self.assertEqual(max(v for row in curve.values() for v in row.values()), 100)
        self.assertEqual(curve["friday"][21], 100)                                        # its weekly peak: Friday 9 PM
        self.assertEqual((min(curve["monday"]), max(curve["monday"])), (11, 22))         # open 11 AM to 11 PM
        self.assertEqual(max(curve["friday"]), 23)                                        # open to midnight: the 11 PM hour counts
        self.assertNotIn(6, curve["monday"])                                              # closed hours are not zeros in the curve

    def test_a_quiet_shop_is_scaled_to_its_own_peak(self):
        curve = extras.shop_curve(week({12: 10, 15: 20}))
        self.assertEqual((curve["monday"][12], curve["monday"][15]), (50, 100))
        self.assertIsNone(extras.shop_curve(week({})))                                    # a flat week of zeros is no data
        self.assertIsNone(extras.shop_curve(None))
        self.assertIsNone(extras.shop_curve({"hours": {}, "popular_times": None}))

    def test_hours_past_midnight_and_both_hour_shapes(self):
        late = week({22: 50, 23: 80}, opens="5 PM", closes="2 AM")
        late["popular_times"]["graph_results"]["monday"] += [{"time": "12 AM", "busyness_score": 40}, {"time": "1 AM", "busyness_score": 20}]
        curve = extras.shop_curve(late)
        self.assertEqual((curve["monday"][24], curve["monday"][25]), (50, 25))           # after midnight, on Monday's row
        maps_shape = {"hours": [{"monday": "5–10 PM"}, {"tuesday": "Closed"}, {"wednesday": "Open 24 hours"}],
                      "popular_times": {"graph_results": {d: [{"time": extras.hour_label(h), "busyness_score": 60} for h in range(6, 24)]
                                                          for d in ("monday", "tuesday", "wednesday")}}}
        curve = extras.shop_curve(maps_shape)
        self.assertEqual((min(curve["monday"]), max(curve["monday"])), (17, 21))
        self.assertEqual(len(curve["wednesday"]), 18)
        self.assertEqual(extras.hours_by_day(maps_shape)["tuesday"], "Closed")


class BusyHoursTest(unittest.TestCase):
    def setUp(self):
        # A peaks at 3 PM and is half as busy at noon; B is the reverse and opens later, so it has no 10 AM hour
        self.places = {"fetched_at": "2026-12-13", "busy_hours_source": "test", "shops": [
            {"name": "A", "panel": week({10: 20, 12: 50, 15: 100}), "place": None},
            {"name": "B", "panel": week({12: 80, 15: 40}, opens="11 AM"), "place": None},
            {"name": "No data", "panel": {"hours": {}, "popular_times": None}, "place": None},
            {"name": "Far", "panel": week({15: 100}), "place": None}]}
        self.out = extras.busy_hours(self.places, area("A", "B", "No data", far="Far"))

    def test_each_shop_counts_equally_in_the_market_strip(self):
        monday = {x["hour"]: x for x in self.out["market"]["monday"]}
        self.assertEqual((monday[12]["busyness"], monday[12]["shops"]), (75, 2))         # (50 + 100) / 2: B's 80 is its own peak
        self.assertEqual((monday[15]["busyness"], monday[15]["shops"]), (75, 2))         # (100 + 50) / 2
        self.assertEqual((monday[10]["busyness"], monday[10]["shops"]), (20, 1))         # only A is open at 10 AM
        self.assertEqual(monday[11]["shops"], 2)

    def test_shops_with_and_without_data_are_counted(self):
        self.assertEqual((self.out["shops_with_data"], self.out["shops_in_area"]), (2, 3))
        self.assertEqual(self.out["shops_without_data"], ["No data"])
        self.assertNotIn("Far", [s["name"] for s in self.out["shops"]])                   # outside the edge: never looked at
        self.assertEqual(self.out["label"], "relative to each shop's own peak, not visitor counts")
        self.assertEqual((self.out["fetched_at"], self.out["source"]), ("2026-12-13", "test"))
        self.assertEqual(self.out["shops"][0]["peak"], {"day": "monday", "hour": 15, "label": "3 PM"})

    def test_the_late_check_covers_only_shops_open_past_ten(self):
        self.assertEqual(self.out["late_check"]["shops"], [])                             # both close at 10 PM
        self.assertIsNone(self.out["late_check"]["average"])
        places = {"shops": [{"name": "Night", "panel": week({15: 100, 21: 60, 22: 40, 23: 20}, closes="12 AM"), "place": None},
                            {"name": "Day", "panel": week({15: 100, 21: 90}), "place": None}]}
        late = extras.busy_hours(places, area("Night", "Day"))["late_check"]
        self.assertEqual([x["name"] for x in late["shops"]], ["Night"])
        night = late["shops"][0]
        self.assertEqual((night["nights"], night["average"], night["peak"], night["closes"]), (7, 40, 60, "12 AM"))
        self.assertEqual([(h["label"], h["busyness"]) for h in night["by_hour"]], [("9 PM", 60), ("10 PM", 40), ("11 PM", 20)])
        self.assertEqual(late["average"], 40)

    def test_a_run_without_the_stage_has_no_busy_hours(self):
        self.assertIsNone(analyze.analyze(fixture())["busy_hours"])
        empty = extras.busy_hours({"shops": []}, area("A"))
        self.assertEqual((empty["shops_with_data"], empty["shops_without_data"]), (0, ["A"]))


@unittest.skipUnless(ENGINE, "engine dependencies not installed")
class FeaturesTest(unittest.TestCase):
    def test_counts_and_study_friendly(self):
        listed = enrich.trim_place(load("serp_maps_place_with_attributes.json"))
        bare = {"extensions": [{"service_options": ["Takeout"]}]}
        places = {"fetched_at": "2026-12-13", "features_source": "test",
                  "shops": [{"name": "Study", "place": listed}, {"name": "Counter", "place": bare}, {"name": "Silent", "place": {"extensions": []}}]}
        out = extras.features(places, area("Study", "Counter", "Silent"), {"Study", "Counter"})
        self.assertEqual((out["shops_in_area"], out["shops_with_listings"], out["note"]), (3, 2, None))
        self.assertEqual({f["id"]: f["shops"] for f in out["features"]},
                         {"wifi": 1, "dine_in": 1, "laptop": 1, "college_students": 1, "late_night": 1, "delivery": 1})
        self.assertEqual(out["study_friendly"], {"rule": "Wi-Fi + dine-in + open past 10 PM", "shops": 1, "names": ["Study"]})
        self.assertEqual(out["open_past_10pm"]["shops"], 2)
        out = extras.features(places, area("Study", "Counter", "Silent"), set())           # Wi-Fi and dine-in, but closes early
        self.assertEqual(out["study_friendly"]["shops"], 0)

    def test_no_listing_details_means_unknown_not_zero(self):
        place = enrich.trim_place(load("serp_maps_place_no_popular_times.json"))          # the shape Google returns today
        out = extras.features({"shops": [{"name": "A", "place": place}, {"name": "B", "place": None}]}, area("A", "B"), {"A"})
        self.assertEqual(out["shops_with_listings"], 0)
        self.assertTrue(all(f["shops"] is None and f["names"] is None for f in out["features"]))
        self.assertIsNone(out["study_friendly"]["shops"])
        self.assertIn("unknown", out["note"])
        self.assertEqual(out["open_past_10pm"], {"shops": 1, "names": ["A"], "source": "posted hours"})   # hours we do know


class NewArrivalsTest(unittest.TestCase):
    def setUp(self):
        self.rows = load("seattle_licenses.json")["rows"]
        self.universe = [{"name": "Fixture Boba", "address": "100 Test Ave NE #2, Seattle, WA 98105", "in_area": True},
                         {"name": "Old Shop", "address": "700 Test St, Seattle, WA 98105", "in_area": True}]

    @unittest.skipUnless(ENGINE, "engine dependencies not installed")
    def test_the_privacy_filter(self):
        kept = [enrich.trim_license(r) for r in self.rows]
        self.assertIsNone(kept[3])                                                        # no trade name: dropped
        for row in (k for k in kept if k):
            self.assertEqual(set(row), {"trade_name", "naics_code", "license_start_date", "street_address", "zip"})
        blob = json.dumps(kept)
        for field in NEVER:
            self.assertNotIn(field, blob)
        for value in ("555-01", "0009990", "6009990", "HOLDINGS", "PERSON", "MADE UP"):    # the values go too, not just the keys
            self.assertNotIn(value, blob)
        self.assertEqual(set(enrich.NEVER_KEEP), set(NEVER))
        self.assertFalse(set(enrich.LICENSE_FIELDS) & set(NEVER))
        self.assertIsNone(enrich.trim_license({"trade_name": "   ", "business_legal_name": "PERSON, MADE UP"}))

    @unittest.skipUnless(ENGINE, "engine dependencies not installed")
    def test_the_query_never_asks_for_private_columns(self):
        q = enrich.license_query(["98105", "98115", "98105'; drop"], date(2025, 6, 12))
        self.assertEqual(q["$select"], "trade_name,naics_code,license_start_date,street_address,zip")
        for field in NEVER:
            self.assertNotIn(field, json.dumps(q))
        self.assertIn("license_start_date >= '20250612'", q["$where"])
        self.assertIn("naics_code in('722515','722513')", q["$where"])
        self.assertIn("starts_with(zip,'98105') OR starts_with(zip,'98115')", q["$where"])
        self.assertNotIn("drop", q["$where"])                                             # only 5-digit ZIP codes get in
        self.assertEqual(enrich.months_back(date(2026, 12, 12), 18), date(2025, 6, 12))
        self.assertEqual(enrich.area_zips(self.universe + [{"name": "Far", "address": "1 Rd, Seattle, WA 98115", "in_area": False}]), ["98105"])

    def test_drink_shops_only(self):
        self.assertEqual([extras.is_drink_business(r) for r in self.rows], [True, True, False, True, True])
        self.assertTrue(extras.is_drink_business({"naics_code": "722513", "trade_name": "BOBA STREET"}))
        self.assertFalse(extras.is_drink_business({"naics_code": "722513", "trade_name": "TEAM PIZZA STEAKHOUSE"}))
        self.assertFalse(extras.is_drink_business({"naics_code": "445110", "trade_name": "TEA MARKET"}))

    def test_matching_and_output(self):
        stage = {"fetched_at": "2026-12-13", "source": "test", "dataset": "wnbq-64tb", "since": "2025-06-12", "zips": ["98105"],
                 "rows": self.rows}                                                       # untrimmed on purpose
        out = extras.new_arrivals(stage, self.universe, TODAY)
        self.assertEqual([(r["trade_name"], r["license_start_date"], r["status"]) for r in out["arrivals"]],
                         [("FIXTURE BOBA", "2026-06-15", "on Google Maps"), ("NEW LEAF TEA BAR", "2026-03-01", "not on Maps yet"),
                          ("FIXTURE JUICE", "2025-08-01", "not on Maps yet")])
        self.assertEqual((out["on_maps"], out["not_on_maps"]), (1, 2))
        self.assertEqual(out["arrivals"][0]["matched_shop"], "Fixture Boba")              # same street number, a shared name word
        self.assertEqual(out["arrivals"][0]["zip"], "98105")
        self.assertEqual(set(out["arrivals"][0]), {"trade_name", "license_start_date", "street_address", "zip", "kind", "on_maps",
                                                   "matched_shop", "status", "starts_after_snapshot"})
        self.assertEqual([r["kind"] for r in out["arrivals"]], ["tea", "tea", "coffee or juice"])          # by trade name alone
        self.assertEqual(out["by_kind"], {"tea": 2, "coffee or juice": 1, "unclear": 0})
        self.assertEqual(extras.license_counts(out["arrivals"]),
                         {"total": 3, "tea": 2, "coffee_or_juice": 1, "unclear": 0, "on_map": 1})
        blob = json.dumps(out)
        for gone in NEVER + ("555-01", "0009990", "6009990", "HOLDINGS", "PERSON"):       # even from rows nobody trimmed
            self.assertNotIn(gone, blob)
        self.assertIn("chain's new location may not get a new license", out["note"])
        self.assertIsNone(extras.match_shop("FIXTURE BOBA", "999 OTHER ST", self.universe))   # same name, another address
        self.assertIsNone(extras.match_shop("SOMETHING ELSE", "100 TEST AVE NE", self.universe))


@unittest.skipUnless(ENGINE, "engine dependencies not installed")
class OfflineTest(unittest.TestCase):
    def test_nothing_here_leaves_the_machine_when_offline(self):
        boom = AssertionError("network entry point reached while offline")
        universe = [{"name": "A", "place_id": "x", "deep": True, "in_area": True, "review_count": 9, "address": "1 Test St, Seattle, WA 98105"}]
        with mock.patch.dict(os.environ, {"BLOCKSCOUT_OFFLINE": "1", "SERPAPI_API_KEY": "placeholder"}), \
                mock.patch("requests.get", side_effect=boom), mock.patch("cache.read", return_value=None), mock.patch("cache.write"):
            with self.assertRaises(offline.OfflineError):
                enrich.business_licenses(universe, TODAY)
            with self.assertRaises(offline.OfflineError):
                enrich.place_details(universe)

    def test_cached_stages_are_served_offline(self):
        cached = {"fetched_at": "2026-12-13", "rows_returned": 1, "rows": [{"trade_name": "FIXTURE BOBA", "naics_code": "722515",
                                                                            "license_start_date": "20260615", "street_address": "1 TEST ST", "zip": "98105"}]}
        universe = [{"name": "A", "in_area": True, "address": "1 Test St, Seattle, WA 98105"}]
        with mock.patch.dict(os.environ, {"BLOCKSCOUT_OFFLINE": "1"}), mock.patch("cache.read", return_value=cached), \
                mock.patch("requests.get", side_effect=AssertionError("called out")):
            stage = enrich.business_licenses(universe, TODAY)
        self.assertEqual((stage["zips"], stage["since"], stage["dataset"], len(stage["rows"])), (["98105"], "2025-06-12", "wnbq-64tb", 1))


class LikeWithLikeTest(unittest.TestCase):
    """Fluke odds: a recent Google rating is drawn from the shop's Google history, a Yelp one from its Yelp history."""
    SUMMARY = [{"stars": 1, "amount": 10}, {"stars": 2, "amount": 10}, {"stars": 3, "amount": 20}, {"stars": 4, "amount": 160}, {"stars": 5, "amount": 800}]

    def profile(self, recent_google):
        reviews = [{"source": "google", "rating": r, "iso_date": iso(3 + i)} for i, r in enumerate(recent_google)]
        reviews += [{"source": "google", "rating": 5, "iso_date": iso(60 + i)} for i in range(6)]
        reviews += [{"source": "yelp", "rating": 3, "iso_date": iso(90 + i)} for i in range(40)]       # Yelp runs lower here
        return {"place": {"name": "Mixed"}, "reviews": reviews}

    def test_google_is_tested_against_the_google_rating_summary(self):
        out = analyze.shop_fluke(self.profile([4, 4, 4]), TODAY, {"rating_summary": self.SUMMARY})
        self.assertEqual(out["baseline"], {"google": {"from": "Google rating summary (every Google rating)", "n": 1000,
                                                      "average": 4.73, "recent": 3}})
        self.assertEqual((out["older_n"], out["older_average"], out["recent_average"]), (1000, 4.73, 4.0))
        self.assertLess(out["p"], 0.2)                            # three 4-star reviews are a possible dip for a 4.7 shop on Google
        self.assertGreater(out["p"], 0.05)                        # (about 1 time in 12), not an unusual one
        self.assertEqual(analyze.dip_status(out), "Possible dip")
        self.assertNotIn("yelp", out["baseline"])                 # 40 three-star Yelp reviews play no part

    def test_the_old_pooled_comparison_would_have_hidden_it(self):
        pooled = analyze.fluke_odds([4, 4, 4], [5] * 6 + [3] * 40)        # what E1 did: every older rating in one pot
        self.assertGreater(pooled["p"], 0.5)

    def test_without_a_summary_it_falls_back_to_the_same_sources_older_reviews(self):
        out = analyze.shop_fluke(self.profile([4, 4, 4]), TODAY, None)
        self.assertEqual(out["baseline"]["google"], {"from": "older fetched reviews", "n": 6, "average": 5.0, "recent": 3})
        self.assertEqual(out["p"], 0.0)                           # six 5-star Google reviews never draw a 4.0 average
        thin = self.profile([4, 4])
        thin["reviews"] = [r for r in thin["reviews"] if not (r["source"] == "google" and r["rating"] == 5)]
        self.assertIsNone(analyze.shop_fluke(thin, TODAY, None)["p"])     # no Google history to compare with: no verdict

    def test_each_source_draws_from_its_own_history(self):
        prof = self.profile([5, 5])
        prof["reviews"].append({"source": "yelp", "rating": 1, "iso_date": iso(5)})
        out = analyze.shop_fluke(prof, TODAY, {"rating_summary": self.SUMMARY})
        self.assertEqual({s: (b["n"], b["recent"]) for s, b in out["baseline"].items()}, {"google": (1000, 2), "yelp": (40, 1)})
        self.assertEqual(out["older_average"], round((4.73 * 2 + 3.0) / 3, 2))
        # the Yelp draw is always a 3 here, so the total only gets as low as 11 when both Google draws fall short of 5
        self.assertTrue(0.05 < out["p"] < 0.2, out["p"])
        again = analyze.shop_fluke(prof, TODAY, {"rating_summary": self.SUMMARY})
        self.assertEqual(out, again)                              # fixed seed

    def test_signals_use_the_places_stage(self):
        run = fixture()
        big = run["stages"]["profiles"]["data"][0]
        for days in (3, 9, 20):
            big["reviews"].append({"review_id": f"new-{days}", "source": "google", "rating": 3, "iso_date": iso(days), "snippet": ""})
        before = next(r for r in analyze.analyze(run)["rival_watch"] if r["name"] == "Big")
        run["stages"]["places"] = {"source": "test", "data": {"fetched_at": "2026-12-13", "shops": [
            {"name": "Big", "panel": None, "place": {"rating_summary": self.SUMMARY, "extensions": []}}]}}
        after = next(r for r in analyze.analyze(run)["rival_watch"] if r["name"] == "Big")
        self.assertEqual(before["baseline"]["google"]["from"], "older fetched reviews")
        self.assertEqual(after["baseline"]["google"]["from"], "Google rating summary (every Google rating)")
        self.assertEqual(after["older_count"], 1000)
        sig = analyze.analyze(run)
        self.assertEqual(sig["busy_hours"]["shops_with_data"], 0)
        self.assertIsNone(sig["new_arrivals"])                    # no licenses stage in this run


@unittest.skipUnless(ENGINE, "engine dependencies not installed")
class RatingLookupTest(unittest.TestCase):
    """A shop the map search lists without a rating is looked up by place id. Never guessed."""

    def test_rating_comes_from_googles_figures_or_its_rating_summary(self):
        self.assertEqual(enrich.listed_rating({"rating": 4.6, "reviews": 131}), (4.6, 131))
        summary = [{"stars": 5, "amount": 60}, {"stars": 4, "amount": 30}, {"stars": 1, "amount": 10}]
        self.assertEqual(enrich.listed_rating({"rating_summary": summary}), (4.3, 100))        # (300 + 120 + 10) / 100
        for nothing in (None, {}, {"rating": 4.5}, {"rating_summary": []}, {"rating_summary": [{"stars": 5, "amount": 0}]}):
            self.assertEqual(enrich.listed_rating(nothing), (None, None))

    def test_unrated_shops_are_filled_and_a_shop_the_lookup_cannot_rate_stays_unrated(self):
        universe = [{"name": "Rated", "place_id": "p1", "rating": 4.4, "review_count": 90},
                    {"name": "Looked up", "place_id": "p2", "rating": None, "review_count": None},
                    {"name": "Still unknown", "place_id": "p3", "rating": None, "review_count": None},
                    {"name": "No id", "rating": None, "review_count": None}]
        found = {"p2": {"rating": 4.2, "reviews": 234}, "p3": {"rating": None, "reviews": None, "rating_summary": []}}
        asked = []

        def search(params, refresh=False, ttl=None, keep=None):
            asked.append((params["place_id"], refresh))
            return found[params["place_id"]]

        with mock.patch.dict(os.environ, {"BLOCKSCOUT_OFFLINE": "1"}), mock.patch.object(serp, "search", search):
            filled = enrich.fill_ratings(universe)
        self.assertEqual(filled, ["Looked up"])
        self.assertEqual([(p["rating"], p["review_count"]) for p in universe], [(4.4, 90), (4.2, 234), (None, None), (None, None)])
        self.assertEqual(universe[1]["rating_source"], enrich.SRC_RATING)
        self.assertNotIn("rating_source", universe[0])
        self.assertEqual(sorted(asked), [("p2", False), ("p3", False)])            # offline: no second, live lookup

    def test_three_pages_of_google_reviews_per_read_shop(self):
        import reviews
        import settings
        self.assertEqual(settings.GOOGLE_REVIEW_PAGES, 3)
        calls = []
        with mock.patch.object(reviews, "fetch_reviews", lambda data_id, pages=1, refresh=False: calls.append(pages) or
                               {"source": "google", "source_label": "g", "reviews": [], "topics": [], "complete": True}), \
                mock.patch.object(reviews, "fetch_yelp_reviews", lambda *a, **k: None), \
                mock.patch.object(reviews, "analyze_reviews", lambda *a, **k: {}):
            reviews.deep_dive({"name": "X", "data_id": "d1", "yelp_place_id": "y1"}, [], False)
            reviews.deep_dive({"name": "Y", "data_id": "d2"}, [], False)
        self.assertEqual(calls, [3, 3])                                              # with or without a Yelp match


class ShownNameTest(unittest.TestCase):
    """R3b: a license name held in capitals is shown in title case, without a company suffix."""

    def test_capitals_become_title_case_and_the_suffix_goes(self):
        for written, shown in (("BREW CULTURE LLC", "Brew Culture"), ("THE ALLEY UW", "The Alley UW"),
                               ("MINA'S MATCHA", "Mina's Matcha"), ("JOE & THE JUICE", "Joe & The Juice"),
                               ("MOKA & CO", "Moka & Co"), ("TEA-TIME, INC.", "Tea-Time"), ("SIP BBQ CORP", "Sip BBQ")):
            self.assertEqual(extras.shown_name(written), shown)

    def test_a_name_with_its_own_casing_is_kept(self):
        self.assertEqual(extras.shown_name("DIY Tea Lab LLC"), "DIY Tea Lab")
        self.assertEqual(extras.shown_name("LLC"), "LLC")                         # a name is never emptied
        self.assertIsNone(extras.shown_name(None))

    def test_an_address_keeps_its_compass_points_and_loses_nothing(self):
        self.assertEqual(extras.shown_name("1116 NE 47TH ST", drop_suffix=False), "1116 NE 47th St")
        self.assertEqual(extras.shown_name("5200 ROOSEVELT WAY NE # A", drop_suffix=False), "5200 Roosevelt Way NE # A")


class PureTest(unittest.TestCase):
    def test_extras_imports_nothing_that_calls_out(self):
        with open(os.path.join(ROOT, "extras.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add((node.module or "").split(".")[0])
        self.assertEqual(imported - {"__future__", "re", "unicodedata", "datetime"}, set())


if __name__ == "__main__":
    unittest.main()
