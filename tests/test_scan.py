"""E6: where to open, the data. A made-up layer and made-up map results; no network.

Run: python -m unittest discover -s tests -v
serp.search and the license download are replaced by fixtures, and requests.get fails on use, so nothing here
can call out even if the guards were broken.
"""
from __future__ import annotations

import ast
import json
import os
import sys
import unittest
from datetime import date
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import area  # noqa: E402
import cache  # noqa: E402
import enrich  # noqa: E402
import extras  # noqa: E402
import neighborhoods  # noqa: E402
import offline  # noqa: E402
import scan  # noqa: E402
import serp  # noqa: E402
import settings  # noqa: E402

FIXTURES = os.path.join(ROOT, "tests", "fixtures")
TODAY = date(2026, 12, 13)
PRIVATE = ("business_legal_name", "business_phone", "ubi", "city_account_number")


def load(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return json.load(f)


FIX = load("scan_fixture.json")
LICENSES = load("seattle_licenses.json")
ENTRIES = [{"name": "Notch Hill"}, {"name": "East Flat"}, {"name": "Harbor Center"}]


def no_network(*a, **k):
    raise AssertionError("a test tried to call out")


class Base(unittest.TestCase):
    def setUp(self):
        self.calls = []
        centroid = {}
        for name in FIX["pages"]:
            shape = self.with_layer(lambda: area.shape(name))
            centroid[scan.search_params("tea", shape["centroid"])["ll"]] = name

        def search(params, refresh=False, ttl=None, keep=None):
            self.calls.append(dict(params))
            page = FIX["pages"].get(centroid.get(params["ll"]), {}).get(str(params.get("start", 0)))
            if page is None:
                raise RuntimeError("SerpApi error: Google hasn't returned any results for this query.")
            data = {"local_results": page, "search_metadata": {"id": "fixture"}}
            return keep(data) if keep else data

        rows = [t for t in (enrich.trim_license(r) for r in LICENSES["rows"]) if t and extras.is_drink_business(t)]
        for p in (mock.patch.object(area, "_features", FIX["layer"]), mock.patch.object(serp, "search", search),
                  mock.patch.object(serp, "start_run", lambda: None),
                  mock.patch.object(serp, "run_counts", lambda: {"live": 0, "cached": len(self.calls), "skipped": 0}),
                  mock.patch.object(enrich, "business_licenses",
                                    lambda universe, today, refresh=False: {"source": enrich.SRC_LICENSES, "since": "2025-06-13",
                                                                            "zips": enrich.area_zips(universe), "fetched_at": "2026-12-13",
                                                                            "rows": rows}),
                  mock.patch("requests.get", no_network)):
            p.start()
            self.addCleanup(p.stop)

    @staticmethod
    def with_layer(fn):
        with mock.patch.object(area, "_features", FIX["layer"]):
            return fn()

    def scan(self, entries=ENTRIES):
        raw = scan.collect("tea", entries, today=TODAY)
        return raw, neighborhoods.measures(raw, TODAY)

    def row(self, out, name):
        return next(r for r in out["rows"] if r["name"] == name)


class PolygonTest(Base):
    def test_a_point_in_the_notch_of_a_concave_polygon_is_outside(self):
        polys = area.shape("Notch Hill")["polygons"]
        self.assertTrue(area.inside(polys, 47.606, -122.3085))         # the west arm
        self.assertTrue(area.inside(polys, 47.606, -122.3015))         # the east arm
        self.assertTrue(area.inside(polys, 47.601, -122.305))          # the base, under the notch
        self.assertFalse(area.inside(polys, 47.606, -122.305))         # the notch: inside the box, outside the U
        self.assertFalse(area.inside(polys, 47.611, -122.3085))        # north of an arm
        self.assertFalse(area.inside(polys, 47.606, -122.299))         # just east: the next neighborhood

    def test_only_shops_inside_the_polygon_are_kept_and_there_is_no_buffer(self):
        raw, out = self.scan()
        names = {s["name"] for s in self.row(out, "Notch Hill")["shops"]}
        self.assertFalse(names & {"Notch Tea A", "Notch Tea B", "Notch Tea C", "Far Tea A", "Far Tea B", "Far Tea C"})
        self.assertIn("Fixture Boba", names)
        self.assertEqual(self.row(out, "Notch Hill")["search"]["outside"], 6)      # 4 on page one, 2 on page two

    def test_a_shop_without_coordinates_is_not_counted_as_inside(self):
        polys = area.shape("Notch Hill")["polygons"]
        self.assertEqual(neighborhoods.inside_only([{"name": "x", "lat": None, "lng": None}], polys), [])


class SecondPageTest(Base):
    def test_the_rule_is_fifteen_of_the_first_twenty(self):
        polys = area.shape("Notch Hill")["polygons"]
        page = [neighborhoods.place(r) for r in FIX["pages"]["Notch Hill"]["0"]]
        self.assertEqual(len(neighborhoods.inside_only(page, polys)), 16)
        self.assertTrue(neighborhoods.needs_second_page(page, polys))
        fourteen = [s for s in page if s["name"] not in ("Fixture Tea 2", "Fixture Tea 3")]
        self.assertEqual(len(neighborhoods.inside_only(fourteen, polys)), 14)
        self.assertFalse(neighborhoods.needs_second_page(fourteen, polys))
        with mock.patch.object(settings, "SCAN_SECOND_PAGE_MIN_INSIDE", 14):       # the threshold lives in settings
            self.assertTrue(neighborhoods.needs_second_page(fourteen, polys))

    def test_start_20_is_asked_only_for_the_dense_neighborhood(self):
        raw, out = self.scan()
        second = [c for c in self.calls if c.get("start")]
        self.assertEqual(len(self.calls), 4)                                       # three first pages, one second page
        self.assertEqual([c["start"] for c in second], [20])
        self.assertEqual(second[0]["ll"], raw["neighborhoods"][0]["search"]["ll"])
        self.assertEqual(self.row(out, "Notch Hill")["search"]["pages"], 2)
        self.assertEqual(self.row(out, "East Flat")["search"]["pages"], 1)         # 5 of 20 inside
        for c in self.calls:
            self.assertEqual((c["engine"], c["type"], c["q"]), ("google_maps", "search", "tea"))
            self.assertRegex(c["ll"], r"^@-?\d+\.\d{6},-?\d+\.\d{6},15z$")


class DedupeTest(Base):
    def test_a_shop_on_both_pages_counts_once(self):
        raw, out = self.scan()
        ids = [s["place_id"] for s in self.row(out, "Notch Hill")["shops"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(self.row(out, "Notch Hill")["shop_count"], 18)            # 16 on page one, 2 new on page two

    def test_a_shop_in_two_polygons_belongs_to_the_first_on_the_list(self):
        raw, out = self.scan()
        self.assertIn("Shared Tea", [s["name"] for s in self.row(out, "East Flat")["shops"]])
        self.assertNotIn("Shared Tea", [s["name"] for s in self.row(out, "Harbor Center")["shops"]])
        self.assertEqual(self.row(out, "Harbor Center")["shop_count"], 1)
        self.assertEqual(out["in_two_neighborhoods"], [{"name": "Shared Tea", "place_id": "fixture-shared-tea",
                                                        "kept_in": "East Flat", "also_in": ["Harbor Center"]}])
        every = [s["place_id"] for r in out["rows"] for s in r["shops"]]
        self.assertEqual(len(every), len(set(every)))
        self.assertEqual(out["shops_scanned"], len(every))

    def test_the_list_order_decides(self):
        raw, out = self.scan(list(reversed(ENTRIES)))
        self.assertIn("Shared Tea", [s["name"] for s in self.row(out, "Harbor Center")["shops"]])
        self.assertNotIn("Shared Tea", [s["name"] for s in self.row(out, "East Flat")["shops"]])

    def test_a_shop_with_no_place_id_is_told_apart_by_name_and_coordinates(self):
        a = {"name": "No Id Tea", "place_id": None, "lat": 47.6, "lng": -122.3}
        kept, twice = neighborhoods.dedupe([("A", [a, dict(a)]), ("B", [dict(a), {**a, "lat": 47.7}])])
        self.assertEqual((len(kept["A"]), len(kept["B"])), (1, 1))
        self.assertEqual(twice[0]["also_in"], ["B"])


class MeasuresTest(Base):
    def test_every_measure_of_one_neighborhood(self):
        raw, out = self.scan()
        r = self.row(out, "Notch Hill")
        self.assertEqual((r["shop_count"], r["rated_shops"], r["enough_shops"]), (18, 17, True))
        self.assertEqual(out["median_review_count_all_shops"], 280)                # 22 scanned shops have a count: between 260 and 300
        # more reviews than 280 and rated 4.5 or better; more reviews than 280 and rated under 4.2 (4.2 itself is not under)
        self.assertEqual(r["strong_leaders"]["names"], ["Fixture Boba", "Fixture Tea 2", "Fixture Tea 9", "Fixture Tea 10"])
        self.assertEqual(r["well_known_below_typical"]["names"], ["Fixture Tea 4", "Fixture Tea 12", "Fixture Tea 14", "Fixture Tea 22"])
        self.assertEqual(r["open_past_10pm_weeknights"], {"shops": 3, "shops_with_hours": 18,
                                                          "names": ["Fixture Boba", "Fixture Tea 2", "Fixture Tea 3"]})
        self.assertEqual((r["residents"], r["adults_18_64"], r["adults_18_64_share"]), (20000, 15000, 0.75))
        self.assertEqual((r["median_age"], r["per_capita_income"], r["households_100k_share"]), (30.5, 50000, 0.4))
        self.assertEqual(r["shops_per_10k_residents"], 9.0)
        self.assertEqual(r["median_rating"], 4.4)
        for s in r["shops"]:
            self.assertEqual(set(s), {"name", "rating", "review_count", "hours", "place_id", "lat", "lng", "zip", "distance_miles"})
            self.assertLess(s["distance_miles"], 0.6)

    def test_a_shop_google_lists_without_a_rating_stays_unrated(self):
        raw, out = self.scan()
        unrated = [s for s in self.row(out, "Notch Hill")["shops"] if s["rating"] is None]
        self.assertEqual([s["name"] for s in unrated], ["Fixture Tea 6"])
        self.assertIsNone(unrated[0]["review_count"])
        self.assertEqual(self.row(out, "East Flat")["rated_shops"], 4)

    def test_few_shops_are_flagged_and_no_residents_gives_no_rate(self):
        raw, out = self.scan(ENTRIES + [{"name": "Old Mill"}])
        self.assertEqual(out["fewer_than_min_shops"], ["Harbor Center", "Old Mill"])
        mill = self.row(out, "Old Mill")
        self.assertEqual((mill["shop_count"], mill["residents"], mill["shops_per_10k_residents"]), (0, 0, None))
        self.assertIsNone(mill["new_licenses"])                # no shop, so no ZIP to count licenses in: unknown, not zero
        self.assertIsNone(mill["median_rating"])

    def test_measures_are_repeatable(self):
        raw, out = self.scan()
        self.assertEqual(json.dumps(out, sort_keys=True), json.dumps(neighborhoods.measures(raw, TODAY), sort_keys=True))


class ScanListTest(Base):
    def test_the_committed_list_is_the_default_eight(self):
        names = [e["name"] for e in neighborhoods.scan_list()]
        self.assertEqual(names, ["University District", "Capitol Hill", "Chinatown-International District", "Ballard",
                                 "Fremont", "South Lake Union", "Belltown", "Northgate"])

    def test_every_default_neighborhood_is_in_the_committed_layer(self):
        with mock.patch.object(area, "_features", None):       # the real, trimmed layer in data/
            for e in neighborhoods.scan_list():
                m = neighborhoods.resolve(e)
                self.assertIsNotNone(m, e["name"])
                self.assertIsNotNone(area.shape(m["layer_name"], kind=m["layer_type"]), e["name"])
                self.assertGreater(neighborhoods.people(neighborhoods.feature_of(m)["properties"])["residents"], 0)
            cid = neighborhoods.resolve({"name": "Chinatown-International District"})
            self.assertEqual((cid["layer_name"], cid["matched_by"]), ("Pioneer Square/International District", "part of the layer's name"))
            self.assertEqual(neighborhoods.resolve({"name": "South Lake Union"})["layer_type"], "CNTR")

    def test_how_a_name_is_matched(self):
        same = neighborhoods.resolve({"name": "East Flat"})
        self.assertEqual((same["layer_type"], same["matched_by"], same["also_in_layer"]), ("CRA", "same name", ["East Flat (Urban Center)"]))
        self.assertEqual(neighborhoods.resolve({"name": "Old Mill"})["layer_name"], "West End/Old Mill")
        self.assertEqual(neighborhoods.resolve({"name": "East Flat", "layer_type": "CNTR"})["layer_sub_type"], "Urban Center")
        by_hand = neighborhoods.resolve({"name": "The Harbor", "layer_name": "Harbor Center"})
        self.assertEqual((by_hand["layer_name"], by_hand["matched_by"]), ("Harbor Center", "set in the scan list"))
        self.assertIsNone(neighborhoods.resolve({"name": "Nowhere"}))
        self.assertIsNone(neighborhoods.resolve({"name": "x", "layer_name": "Nowhere"}))

    def test_a_neighborhood_the_layer_does_not_have_is_reported_not_guessed(self):
        raw, out = self.scan(ENTRIES + [{"name": "Nowhere"}])
        self.assertEqual(out["not_matched"], ["Nowhere"])
        self.assertEqual(len(out["rows"]), 3)

    def test_a_list_can_be_plain_names(self):
        path = os.path.join(FIXTURES, "_scan_list_tmp.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"neighborhoods": ["East Flat", {"name": "Notch Hill"}]}, f)
        self.addCleanup(os.remove, path)
        self.assertEqual(neighborhoods.scan_list(path), [{"name": "East Flat"}, {"name": "Notch Hill"}])


class LicenseTest(Base):
    def test_licenses_are_counted_by_kind_at_zip_level(self):
        raw, out = self.scan()
        lic = self.row(out, "Notch Hill")["new_licenses"]
        self.assertEqual((lic["level"], lic["zips"]), ("ZIP", ["98105"]))
        self.assertIn("not the neighborhood itself", lic["level_note"])
        # Fixture Boba matches a scanned shop (tea), New Leaf Tea Bar says tea, Fixture Juice says juice
        self.assertEqual({k: lic[k] for k in ("total", "tea", "coffee_or_juice", "unclear", "on_map")},
                         {"total": 3, "tea": 2, "coffee_or_juice": 1, "unclear": 0, "on_map": 1})
        self.assertEqual(self.row(out, "East Flat")["new_licenses"]["total"], 0)   # its ZIP has no new license in the fixture

    def test_no_license_row_leaks_a_legal_name_a_phone_or_an_account_number(self):
        raw, out = self.scan()
        text = json.dumps({"raw": raw, "out": out})
        for row in LICENSES["rows"]:
            for key in PRIVATE:
                self.assertNotIn(key, text)
                if row.get(key):
                    self.assertNotIn(str(row[key]), text, f"{key} leaked")
        kept = self.row(out, "Notch Hill")["new_licenses"]["licenses"]
        self.assertEqual({k for r in kept for k in r}, {"trade_name", "license_start_date", "street_address", "zip", "kind", "on_maps"})
        self.assertNotIn("", [r["trade_name"] for r in kept])                      # the row with no trade name is dropped

    def test_the_sort_by_trade_name(self):
        kinds = {n: extras.drink_kind(n) for n in ("NEW LEAF TEA BAR", "Boba Planet", "MINA'S MATCHA", "MOKA & CO",
                                                   "JOE & THE JUICE", "Corner Café", "THE ALLEY UW", "STEAMBOAT WILLIES", None)}
        self.assertEqual(kinds, {"NEW LEAF TEA BAR": "tea", "Boba Planet": "tea", "MINA'S MATCHA": "tea", "MOKA & CO": "coffee or juice",
                                 "JOE & THE JUICE": "coffee or juice", "Corner Café": "coffee or juice", "THE ALLEY UW": "unclear",
                                 "STEAMBOAT WILLIES": "unclear", None: "unclear"})
        counts = extras.license_counts([{"trade_name": "THE ALLEY UW", "on_maps": True}, {"trade_name": "MOKA & CO", "on_maps": False},
                                        {"trade_name": "STEAMBOAT WILLIES", "on_maps": False}])
        self.assertEqual(counts, {"total": 3, "tea": 1, "coffee_or_juice": 1, "unclear": 1, "on_map": 1})


class CollectingTest(Base):
    def test_only_shop_fields_are_stored_never_photos_or_review_text(self):
        kept = scan.trim_search({"local_results": FIX["pages"]["Notch Hill"]["0"], "search_metadata": {"id": "x"}})
        self.assertEqual(set(kept), {"fetched_at", "local_results"})
        for r in kept["local_results"]:
            self.assertEqual(set(r), set(scan.RESULT_KEYS))
        raw, out = self.scan()
        text = json.dumps(raw) + json.dumps(out)
        for word in ("user_review", "Made-up review text", "thumbnail", "photos_link"):
            self.assertNotIn(word, text)

    def test_a_failed_search_is_asked_once_more_then_marked_unknown_not_empty(self):
        asked = []

        def failing(params, refresh=False, ttl=None, keep=None):
            asked.append(dict(params))
            raise RuntimeError("SerpApi error: Failed to retrieve maps results.")
        with mock.patch.object(serp, "search", failing):
            raw = scan.collect("tea", [{"name": "East Flat"}], today=TODAY)
        self.assertEqual(len(asked), 2)                                            # once, then once fresh: never a third time
        self.assertEqual([a.get("no_cache") for a in asked], [None, "true"])
        out = neighborhoods.measures(raw, TODAY)
        r = out["rows"][0]
        self.assertIsNone(raw["neighborhoods"][0]["shops"])
        self.assertEqual((r["shop_count"], r["median_rating"], r["shops_per_10k_residents"], r["new_licenses"]), (None, None, None, None))
        self.assertIn("Failed to retrieve", r["error"])
        self.assertEqual((out["search_failed"], out["fewer_than_min_shops"]), (["East Flat"], []))
        self.assertEqual(r["residents"], 5000)                                     # the layer's numbers are still there

    def test_a_fresh_second_answer_is_cached_under_the_usual_key(self):
        written = []

        def flaky(params, refresh=False, ttl=None, keep=None):
            if not params.get("no_cache"):
                raise RuntimeError("SerpApi error: Failed to retrieve maps results.")
            return keep({"local_results": FIX["pages"]["East Flat"]["0"]})
        with mock.patch.object(serp, "search", flaky), mock.patch.object(cache, "write", lambda ns, key, data: written.append((ns, key))):
            raw = scan.collect("tea", [{"name": "East Flat"}], today=TODAY)
        shape = area.shape("East Flat")
        self.assertEqual(written, [(serp.NAMESPACE, cache.key_of(scan.search_params("tea", shape["centroid"])))])
        self.assertEqual(len(raw["neighborhoods"][0]["shops"]), 5)

    def test_a_page_google_has_nothing_for_is_empty_not_a_failure(self):
        def nothing(params, refresh=False, ttl=None, keep=None):
            raise RuntimeError("SerpApi error: Google hasn't returned any results for this query.")
        with mock.patch.object(serp, "search", nothing):
            raw = scan.collect("tea", [{"name": "East Flat"}], today=TODAY)
        self.assertEqual(raw["neighborhoods"][0]["shops"], [])

    def test_the_scan_stops_when_the_account_is_low(self):
        with mock.patch.object(serp, "serpapi_usage", lambda: {"plan_searches_left": scan.MIN_SEARCHES_LEFT - 1}):
            with self.assertRaises(scan.NotEnoughSearches):
                scan.check_account()
        with mock.patch.object(serp, "serpapi_usage", lambda: {"plan_searches_left": scan.MIN_SEARCHES_LEFT}):
            self.assertEqual(scan.check_account(), 40)


class NoNetworkTest(unittest.TestCase):
    def test_offline_the_scan_raises_and_never_carries_on(self):
        import importlib
        real = importlib.reload(serp)                                              # the real search, not a fixture
        self.addCleanup(importlib.reload, serp)
        with mock.patch.dict(os.environ, {offline.ENV_VAR: "1"}), mock.patch.object(area, "_features", FIX["layer"]), \
                mock.patch.object(cache, "read", lambda *a, **k: None), mock.patch("requests.get", no_network), \
                mock.patch.object(scan, "serp", real):
            with self.assertRaises(offline.OfflineError):
                scan.collect("tea", [{"name": "East Flat"}], today=TODAY)
            self.assertIsNone(scan.check_account())                                # offline, the account is not read either

    def test_the_measures_module_imports_nothing_that_calls_out(self):
        with open(os.path.join(ROOT, "neighborhoods.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add((node.module or "").split(".")[0])
        self.assertEqual(imported - {"__future__", "json", "os", "re", "statistics", "datetime",
                                     "analyze", "area", "extras", "facts", "settings"}, set())

    def test_the_scan_never_fetches_reviews_or_calls_claude(self):
        with open(os.path.join(ROOT, "scan.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        self.assertFalse(imported & {"llm", "reviews", "block_scout", "anthropic", "tavily_tools"})


class TrimmedLayerTest(unittest.TestCase):
    """The copy of the City layer in data/ is trimmed: few fields, simplified rings, its source noted inside."""

    def test_the_committed_file_is_small_and_says_where_it_came_from(self):
        path = os.path.join(ROOT, "data", "seattle_neighborhoods_top50_acs.geojson")
        self.assertLess(os.path.getsize(path), 300_000)
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        src = doc["source"]
        self.assertTrue(src["source_url"].endswith("67cfe2dd8f0b475891b8feba89037303"))
        self.assertRegex(src["downloaded"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual(src["acs_vintage"], "5Y24")
        with open(path.replace(".geojson", ".source.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), src)
        import fetch_neighborhoods as fetch
        self.assertIn(src["source_url"], fetch.__doc__)
        self.assertIn(src["downloaded"], fetch.__doc__)
        for feat in doc["features"]:
            self.assertEqual(list(feat["properties"]), fetch.KEEP_FIELDS)
            self.assertIn(feat["properties"]["NEIGH_TYPE"], ("CRA", "CNTR"))

    def test_simplifying_a_ring_moves_its_edge_by_less_than_the_tolerance(self):
        import math
        import fetch_neighborhoods as fetch
        # a square about 1.1 km wide with a point every 11 m on each side, each nudged by up to 3 m
        side = [i / 100 for i in range(100)]
        wobble = lambda i: 0.00003 * math.sin(i)  # noqa: E731
        pts = ([(-122.31 + 0.01 * t, 47.60 + wobble(i)) for i, t in enumerate(side)] + [(-122.30 + wobble(i), 47.60 + 0.01 * t) for i, t in enumerate(side)]
               + [(-122.30 - 0.01 * t, 47.61 + wobble(i)) for i, t in enumerate(side)] + [(-122.31 + wobble(i), 47.61 - 0.01 * t) for i, t in enumerate(side)])
        ring = [list(p) for p in pts + [pts[0]]]
        slim = fetch.simplify_ring(ring, 10.0)
        self.assertEqual(slim[0], slim[-1])                                        # still closed
        self.assertLess(len(slim), 20)
        self.assertGreaterEqual(len(slim), 5)
        polys = [[[(lat, lng) for lng, lat in slim]]]
        for lng, lat in pts:                                                       # no original point is 10 m from the new edge
            self.assertLess(area.miles_to_edge(polys, lat, lng) * 1609.34, 10.0)
        self.assertEqual(fetch.simplify_ring(ring[:4]), ring[:4])                  # too short to simplify: left alone


if __name__ == "__main__":
    unittest.main()
