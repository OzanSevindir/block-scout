"""Where to open, the data. A made-up layer and made-up map results; no network.

Run: python -m unittest discover -s tests -v
serp.search and the license download are replaced by fixtures, and requests.get fails on use, so nothing here
can call out even if the guards were broken.
"""
from __future__ import annotations

import ast
import json
import logging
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
import rank  # noqa: E402
import scan  # noqa: E402
import serp  # noqa: E402
import settings  # noqa: E402

FIXTURES = os.path.join(ROOT, "tests", "fixtures")
TODAY = date(2026, 12, 13)
PRIVATE = ("business_legal_name", "business_phone", "ubi", "city_account_number")
logging.getLogger("scan").setLevel(logging.ERROR)


def load(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return json.load(f)


FIX = load("scan_fixture.json")
LICENSES = load("seattle_licenses.json")
ENTRIES = [{"name": "Notch Hill"}, {"name": "East Flat"}, {"name": "Harbor Center"}]


def no_network(*a, **k):
    raise AssertionError("a test tried to call out")


def fixture_search(calls: list, ratings: dict | None = None):
    """Stands in for serp.search: map pages by centroid and start, place lookups by place id."""
    ratings = FIX["ratings"] if ratings is None else ratings
    with mock.patch.object(area, "_features", FIX["layer"]):
        where = {}
        for name in FIX["pages"]:
            m = neighborhoods.resolve({"name": name})
            shape = area.shape(m["layer_name"], kind=m["layer_type"])
            where[scan.search_params("tea", shape["centroid"], neighborhoods.zoom_for(shape["polygons"]))["ll"]] = name

    def search(params, refresh=False, ttl=None, keep=None):
        calls.append(dict(params))
        if "place_id" in params:
            data = {"place_results": {"title": "x", "place_id": params["place_id"], **(ratings.get(params["place_id"]) or {})}}
        else:
            page = FIX["pages"].get(where.get(params["ll"]), {}).get(str(params.get("start", 0)))
            if page is None:
                raise RuntimeError("SerpApi error: Google hasn't returned any results for this query.")
            data = {"local_results": page, "search_metadata": {"id": "fixture"}}
        return keep(data) if keep else data
    return search


def license_rows():
    return [t for t in (enrich.trim_license(r) for r in LICENSES["rows"]) if t and extras.is_drink_business(t)]


def fake_licenses(universe, today, refresh=False):
    return {"source": enrich.SRC_LICENSES, "url": enrich.LICENSE_PAGE, "since": "2025-06-13", "zips": enrich.area_zips(universe),
            "fetched_at": "2026-12-13", "rows": license_rows()}


class Base(unittest.TestCase):
    def setUp(self):
        self.calls = []
        for p in (mock.patch.object(area, "_features", FIX["layer"]), mock.patch.object(serp, "search", fixture_search(self.calls)),
                  mock.patch.object(serp, "start_run", lambda **kw: None),
                  mock.patch.object(serp, "run_counts", lambda: {"live": 0, "cached": len(self.calls), "skipped": 0}),
                  mock.patch.object(cache, "write", lambda *a, **k: None),
                  mock.patch.object(cache, "read", lambda *a, **k: None),           # nothing held: a test never reads the real cache
                  mock.patch.object(enrich, "business_licenses", fake_licenses),
                  mock.patch("requests.get", no_network)):
            p.start()
            self.addCleanup(p.stop)

    def scan(self, entries=ENTRIES, **kw):
        raw = scan.collect("tea", entries, today=TODAY, **kw)
        return raw, neighborhoods.measures(raw, TODAY)

    def row(self, out, name):
        return next(r for r in out["rows"] if r["name"] == name)

    def names(self, out, name):
        return [s["name"] for s in self.row(out, name)["shops"]]


class AreaRuleTest(Base):
    def test_a_point_in_the_notch_of_a_concave_polygon_is_outside(self):
        polys = area.shape("Notch Hill")["polygons"]
        self.assertTrue(area.inside(polys, 47.618, -122.326))          # the west arm
        self.assertTrue(area.inside(polys, 47.618, -122.304))          # the east arm
        self.assertTrue(area.inside(polys, 47.605, -122.315))          # the base, under the notch
        self.assertFalse(area.inside(polys, 47.622, -122.315))         # the notch: inside the box, outside the U
        self.assertFalse(area.inside(polys, 47.631, -122.326))         # north of an arm
        self.assertFalse(area.inside(polys, 47.618, -122.299))         # just east: the next neighborhood

    def test_the_scan_uses_the_reports_rule_polygon_plus_buffer(self):
        raw, out = self.scan()
        shops = {s["name"]: s for s in self.row(out, "Notch Hill")["shops"]}
        self.assertEqual(shops["Boundary Tea"]["where"], "boundary street")         # 0.03 mile past the edge: in, as in a report
        self.assertEqual(shops["Fixture Boba"]["where"], "inside")
        self.assertFalse(set(shops) & {"Notch Tea A", "Notch Tea B", "Far Tea 1"})  # the notch is a third of a mile from either arm
        self.assertIn(f"within {settings.AREA_BUFFER_MI:g} mile", out["rules"]["area"])
        shape = area.shape("Notch Hill")
        self.assertEqual(neighborhoods.in_area_only([{"name": "x", "lat": None, "lng": None}], shape), [])   # no coordinates, no neighborhood

    def test_the_zoom_fits_the_polygon(self):
        self.assertEqual(neighborhoods.zoom_for(area.shape("Notch Hill")["polygons"]), 15)      # two miles across
        self.assertEqual(neighborhoods.zoom_for(area.shape("Pocket")["polygons"]), 16)          # under a mile
        width, height = neighborhoods.box_miles(area.shape("Pocket")["polygons"])
        self.assertAlmostEqual(height, 0.69, places=2)
        self.assertLess(width, height)
        with mock.patch.object(settings, "SCAN_SMALL_MAX_SIDE_MI", 3.0):                         # the threshold lives in settings
            self.assertEqual(neighborhoods.zoom_for(area.shape("Notch Hill")["polygons"]), 16)
        raw, out = self.scan()
        self.assertEqual(self.row(out, "Notch Hill")["search"]["zoom"], 15)
        for c in self.calls:
            if "ll" in c:
                self.assertEqual((c["engine"], c["type"], c["q"]), ("google_maps", "search", "tea"))
                self.assertRegex(c["ll"], r"^@-?\d+\.\d{6},-?\d+\.\d{6},15z$")


class KindTest(Base):
    def test_only_shops_of_this_kind_count(self):
        raw, out = self.scan()
        row = self.row(out, "Notch Hill")
        self.assertEqual([o["name"] for o in row["other_kinds"]], ["Fixture Noodles", "Fixture Games"])   # in the area, not tea shops
        self.assertFalse({"Fixture Noodles", "Fixture Games"} & set(self.names(out, "Notch Hill")))
        self.assertIn("Corner Tea Cafe", self.names(out, "Notch Hill"))             # its main type is Cafe: kept by its name
        corner = next(s for s in row["shops"] if s["name"] == "Corner Tea Cafe")
        self.assertEqual((corner["type"], corner["kind_by"]), ("Cafe", "name"))

    def test_the_main_type_or_the_name_decides(self):
        kind = lambda **s: neighborhoods.of_kind(s, "bubble tea")  # noqa: E731
        for main in ("Bubble tea store", "Tea house", "Tea store", "Juice shop", "Dessert shop"):      # Google's main type is this kind
            self.assertTrue(kind(name="Dont Yell At Me", type=main), main)
        for name in ("MACU TEA", "Boba Up", "Grean Matcha", "Milk Tea Lab", "OH! Bear Cafe & TeaHouse", "heytea (South Lake Union)",
                     "ComeBuyTEA Seattle"):                                                             # or its name holds the word
            self.assertTrue(kind(name=name, type="Cafe"), name)
        self.assertFalse(kind(name="Atulea", type="Cafe", types=["Cafe", "Coffee shop", "Tea house"]))  # a secondary type does not count
        self.assertFalse(kind(name="Joe's", type="Coffee shop", types=["Coffee shop", "Bubble tea store"]))
        self.assertFalse(kind(name="Hot Cakes", type="Dessert restaurant"))          # a main type that says restaurant is a restaurant
        self.assertFalse(kind(name="Taste of Xi'an", type="Chinese restaurant"))
        self.assertFalse(kind(name="Pink Gorilla Games", type="Video game store"))
        self.assertFalse(kind(name="Steakhouse Team", type="Restaurant"))           # "tea" inside another word does not count
        self.assertFalse(kind(name="Chateau Steam", type="Cafe"))
        self.assertTrue(neighborhoods.of_kind({"name": "Joe's", "type": "Coffee shop"}, "coffee"))      # another concept, its own words
        self.assertFalse(neighborhoods.of_kind({"name": "Joe's", "type": "Coffee shop"}, "bubble tea"))

    def test_a_restaurant_with_a_tea_type_is_out(self):
        """Boiling Point: a hot pot restaurant that also sells bubble tea."""
        kind = lambda s: neighborhoods.of_kind(s, "bubble tea")  # noqa: E731
        others = ["Asian restaurant", "Hot pot restaurant", "Chinese restaurant", "Soup restaurant"]
        # its main type is a restaurant: out, though a secondary type says bubble tea
        self.assertFalse(kind({"name": "Boiling Point", "type": "Hot pot restaurant", "types": ["Hot pot restaurant", "Bubble tea store"] + others}))
        # the map search for bubble tea lists the searched type first, so the listing alone keeps it: and says it is not verified
        listed = {"name": "Boiling Point", "type": "Bubble tea store", "types": ["Bubble tea store"] + others}
        self.assertTrue(kind(listed))
        self.assertTrue(neighborhoods.type_unverified(listed, "bubble tea"))
        # a place lookup gives the main type, and then it is out
        looked_up = {**listed, "main_type": "Hot pot restaurant"}
        self.assertEqual(neighborhoods.main_type(looked_up), "Hot pot restaurant")
        self.assertFalse(kind(looked_up))
        self.assertFalse(neighborhoods.type_unverified(looked_up, "bubble tea"))
        # nothing to verify: one type only; a name that settles it; other types of this kind; a listed type that is not the search's
        unverified = lambda **s: neighborhoods.type_unverified(s, "bubble tea")  # noqa: E731
        self.assertFalse(unverified(name="Dont Yell At Me", type="Bubble tea store", types=["Bubble tea store"]))
        self.assertFalse(unverified(name="Boba Up", type="Bubble tea store", types=["Bubble tea store", "Asian restaurant"]))
        self.assertFalse(unverified(name="Ding", type="Bubble tea store", types=["Bubble tea store", "Tea house", "Juice shop"]))
        self.assertFalse(unverified(name="Miro", type="Tea house", types=["Tea house", "Breakfast restaurant"]))
        self.assertFalse(unverified(name="Atulea", type="Cafe", types=["Cafe", "Tea house"]))             # already out


class NameSearchTest(unittest.TestCase):
    """A shop the place lookup cannot rate, searched once by name: only its own listing counts."""

    def shop(self):
        return {"name": "Quiet Tea", "rating": None, "review_count": None, "place_id": "pid-quiet", "data_id": "did-quiet",
                "address": "1 Main St, Seattle, WA 98107", "lat": 47.66, "lng": -122.38}

    def run_search(self, answer, names=("Quiet Tea",)):
        hoods, calls = [{"name": "Notch Hill", "shops": [self.shop()]}], []

        def search(params, refresh=False, ttl=None, keep=None):
            calls.append(dict(params))
            return keep(answer) if keep else answer
        with mock.patch.object(serp, "search", search):
            out = scan.rate_by_name(hoods, list(names))
        return hoods[0]["shops"][0], out, calls

    def test_its_own_listing_fills_the_rating(self):
        shop, out, calls = self.run_search({"place_results": {"title": "Quiet Tea", "place_id": "pid-quiet", "rating": 4.7, "reviews": 1003,
                                                              "phone": "+1 206-555-0100", "user_reviews": {"most_relevant": [{"description": "Lovely"}]},
                                                              "images": [{"thumbnail": "https://example.com/x.jpg"}]}})
        self.assertEqual((shop["rating"], shop["review_count"], shop["rating_source"]), (4.7, 1003, scan.SRC_NAME_SEARCH))
        self.assertEqual(out, [{"name": "Quiet Tea", "neighborhood": "Notch Hill", "filled": True, "rating": 4.7, "review_count": 1003}])
        self.assertEqual(len(calls), 1)                                                        # one search per shop
        self.assertEqual((calls[0]["engine"], calls[0]["q"]), ("google_maps", "Quiet Tea 1 Main St, Seattle, WA 98107"))
        self.assertTrue(calls[0]["ll"].endswith(",17z"))

    def test_nothing_but_listing_fields_is_kept(self):
        kept = scan.trim_named({"place_results": {"title": "Quiet Tea", "place_id": "pid-quiet", "rating": 4.7, "reviews": 3, "phone": "+1 206-555-0100",
                                                  "user_reviews": {"most_relevant": [{"description": "Lovely"}]}, "images": [{"thumbnail": "u"}]},
                                "local_results": [{"title": "Other", "place_id": "p2", "rating": 4.0, "reviews": 9, "phone": "x", "thumbnail": "u"}]})
        self.assertEqual(set(kept["place_results"]), set(scan.PLACE_KEYS))
        self.assertEqual(set(kept["local_results"][0]), set(scan.RESULT_KEYS))
        self.assertNotIn("Lovely", json.dumps(kept))
        self.assertNotIn("555", json.dumps(kept))

    def test_a_look_alike_is_never_taken_for_the_shop(self):
        shop, out, _ = self.run_search({"local_results": [{"title": "Quiet Tea", "place_id": "pid-other", "rating": 4.9, "reviews": 50}]})
        self.assertIsNone(shop["rating"])
        self.assertEqual((out[0]["filled"], out[0]["why"]), (False, "the search by name did not return this place"))
        shop, out, _ = self.run_search({"local_results": [{"title": "Quiet Tea", "place_id": "pid-quiet"}]})       # its own listing, still unrated
        self.assertEqual((shop["rating"], out[0]["why"]), (None, "the search by name lists it without a rating too"))

    def test_only_named_unrated_shops_are_searched(self):
        _, out, calls = self.run_search({"local_results": []}, names=("Some Other Shop",))
        self.assertEqual((out, calls), ([], []))


class LookupTest(unittest.TestCase):
    """Place lookups: main types for places kept on a listed type alone, and one neighborhood at a time."""
    TYPES = {"p-hotpot": ["Hot pot restaurant", "Asian restaurant", "Bubble tea store"], "p-real": ["Bubble tea store", "Snack bar"]}

    def hoods(self):
        both = ["Bubble tea store", "Asian restaurant"]
        return [{"name": "A/B", "layer": {"asked": "A"}, "shops": [
                    {"name": "Boiling Point", "place_id": "p-hotpot", "rating": 4.2, "review_count": 1406, "type": "Bubble tea store", "types": both},
                    {"name": "Real Spot", "place_id": "p-real", "rating": 4.5, "review_count": 90, "type": "Bubble tea store",
                     "types": ["Bubble tea store", "Snack bar"]},
                    {"name": "MACU TEA", "place_id": "p-macu", "rating": 4.7, "review_count": 429, "type": "Bubble tea store", "types": both}]},
                {"name": "C", "layer": {"asked": "C"}, "shops": [
                    {"name": "Unrated Tea", "place_id": "p-unrated", "rating": None, "review_count": None, "type": "Tea house", "types": ["Tea house"]}]}]

    def run_lookup(self, cached=None, **kw):
        calls, hoods = [], self.hoods()

        def search(params, refresh=False, ttl=None, keep=None):
            calls.append(dict(params))
            pid = params["place_id"]
            return keep({"place_results": {"title": "x", "place_id": pid, "type": self.TYPES.get(pid), "phone": "555-0100",
                                           **({"rating": 4.4, "reviews": 77} if pid == "p-unrated" else {})}})
        with mock.patch.object(serp, "search", search), mock.patch.object(cache, "write", lambda *a, **k: None), \
                mock.patch.object(cache, "read", lambda *a, **k: cached), mock.patch("requests.get", no_network):
            done = scan.look_up(hoods, "bubble tea", **kw)
            left = scan.drop_other_kinds(hoods, "bubble tea")
        return hoods, done, left, calls

    def test_a_lookup_gives_the_main_type_and_a_restaurant_leaves(self):
        hoods, done, left, calls = self.run_lookup(types=True)
        self.assertEqual({c["place_id"] for c in calls}, {"p-hotpot", "p-real", "p-unrated"})       # MACU TEA: its name settles it
        self.assertEqual([(d["name"], d["listed_as"], d["main_type"], d["this_kind"]) for d in done["types_checked"]],
                         [("Boiling Point", "Bubble tea store", "Hot pot restaurant", False),
                          ("Real Spot", "Bubble tea store", "Bubble tea store", True)])
        self.assertEqual(left, [{"name": "Boiling Point", "neighborhood": "A/B", "listed_as": "Bubble tea store", "main_type": "Hot pot restaurant"}])
        self.assertEqual([s["name"] for s in hoods[0]["shops"]], ["Real Spot", "MACU TEA"])
        self.assertEqual(hoods[0]["other_kinds"], [{"name": "Boiling Point", "type": "Hot pot restaurant", "listed_as": "Bubble tea store",
                                                    "place_id": "p-hotpot"}])       # the id lets a report drop the same place; it never reaches a sample
        self.assertEqual(hoods[0]["shops"][0]["main_type_source"], enrich.SRC_PLACE_TYPE)
        self.assertNotIn("555-0100", json.dumps(hoods))                                              # the trim keeps types, never a phone

    def test_without_verify_types_nothing_is_checked_and_the_scan_says_so(self):
        hoods, done, left, calls = self.run_lookup()
        self.assertEqual([c["place_id"] for c in calls], ["p-unrated"])                              # ratings only
        self.assertEqual((done["types_checked"], left), ([], []))
        self.assertEqual([(d["name"], d["why"]) for d in done["types_not_checked"]],
                         [("Boiling Point", "main types are checked only with --verify-types"),
                          ("Real Spot", "main types are checked only with --verify-types")])
        self.assertEqual(len(hoods[0]["shops"]), 3)                                                  # kept on the listing

    def test_lookups_can_be_kept_to_one_neighborhood(self):
        hoods, done, left, calls = self.run_lookup(types=True, only=["C"])
        self.assertEqual([c["place_id"] for c in calls], ["p-unrated"])                              # nothing live outside C
        self.assertEqual(done["ratings_filled"], [{"name": "Unrated Tea", "neighborhood": "C", "filled": True, "rating": 4.4, "review_count": 77}])
        self.assertEqual({d["why"] for d in done["types_not_checked"]}, {scan.NOT_THIS_TIME})
        hoods, done, left, calls = self.run_lookup(types=True, only=["A"],                         # by the name the list asks for
                                                   cached=None)
        self.assertEqual({c["place_id"] for c in calls}, {"p-hotpot", "p-real"})
        self.assertEqual([(d["name"], d["why"]) for d in done["ratings_not_filled"]], [("Unrated Tea", scan.NOT_THIS_TIME)])

    def test_a_neighborhood_left_out_still_uses_what_the_cache_holds(self):
        cached = {"title": "x", "place_id": "any", "rating": 4.1, "reviews": 50, "rating_summary": [], "types": ["Hot pot restaurant"]}
        hoods, done, left, calls = self.run_lookup(cached=cached, types=True, only=["nowhere"])
        self.assertEqual(calls, [])
        self.assertEqual([d["name"] for d in done["ratings_filled"]], ["Unrated Tea"])
        self.assertEqual([d["name"] for d in left], ["Boiling Point", "Real Spot"])                  # the cached main type is a restaurant


class PagingTest(Base):
    def test_pages_are_fetched_while_five_of_the_last_twenty_count(self):
        raw, out = self.scan()
        pages = self.row(out, "Notch Hill")["search"]["pages"]
        self.assertEqual([(p["start"], p["results"], p["in_area"], p["of_kind_in_area"]) for p in pages],
                         [(0, 20, 17, 15), (20, 20, 7, 7), (40, 20, 2, 2)])
        self.assertEqual([p["of_kind_in_area"] for p in self.row(out, "East Flat")["search"]["pages"]], [4])    # under 5: one page
        self.assertEqual(sorted(c.get("start") or 0 for c in self.calls if "ll" in c), [0, 0, 0, 20, 40])   # three first pages, then two more
        self.assertEqual(self.row(out, "Notch Hill")["shop_count"], 23)             # 15, then 6 new, then 2 new

    def test_what_makes_a_count_complete(self):
        raw, out = self.scan()
        self.assertEqual((self.row(out, "Notch Hill")["complete"], self.row(out, "Notch Hill")["coverage"]),
                         (True, "the last page had fewer than 5 shops of this kind in the area"))
        self.assertEqual((self.row(out, "Harbor Center")["complete"], self.row(out, "Harbor Center")["coverage"]), (True, "the results ran out"))
        page = lambda results, kind: {"start": 0, "results": results, "in_area": kind, "of_kind_in_area": kind}  # noqa: E731
        self.assertEqual(neighborhoods.coverage({"pages": [page(20, 15), page(20, 7), page(20, 6)]})[0], False)   # three pages and still going
        self.assertIn("there may be more", neighborhoods.coverage({"pages": [page(20, 15), page(20, 7), page(20, 6)]})[1])
        self.assertEqual(neighborhoods.coverage({"pages": [page(20, 15)], "page_error": "SerpApi error"})[0], False)
        self.assertEqual(neighborhoods.coverage({"pages": [], "error": "SerpApi error"})[0], False)
        self.assertEqual(neighborhoods.coverage({"pages": [page(20, 4)]})[0], True)

    def test_three_pages_at_most(self):
        with mock.patch.object(settings, "SCAN_NEXT_PAGE_MIN_INSIDE", 1):           # every page of the fixture would ask for another
            raw, out = self.scan()
        row = self.row(out, "Notch Hill")
        self.assertEqual(len(row["search"]["pages"]), settings.SCAN_MAX_PAGES)
        with mock.patch.object(settings, "SCAN_NEXT_PAGE_MIN_INSIDE", 1):
            again = neighborhoods.measures(raw, TODAY)["rows"][0]
        self.assertFalse(again["complete"])
        self.assertFalse(again["enough_data"])                                      # not complete: shown, not ranked
        self.assertIn("its count is not complete", again["not_enough_data"][0])

    def test_a_copy_saved_with_fewer_fields_is_asked_for_again(self):
        asked = []

        def old_copy(params, refresh=False, ttl=None, keep=None):
            asked.append(refresh)
            data = keep({"local_results": FIX["pages"]["Harbor Center"]["0"]})
            return data if refresh else {**data, "fields": ["title"]}
        with mock.patch.object(serp, "search", old_copy):
            raw = scan.collect("tea", [{"name": "Harbor Center"}], today=TODAY)
        self.assertEqual(asked, [False, True])
        self.assertEqual(len(raw["neighborhoods"][0]["shops"]), 3)


class DedupeTest(Base):
    def test_a_shop_on_two_pages_counts_once(self):
        raw, out = self.scan()
        ids = [s["place_id"] for s in self.row(out, "Notch Hill")["shops"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(self.names(out, "Notch Hill").count("Fixture Tea 2"), 1)   # it is on pages one and two

    def test_each_shop_belongs_to_one_neighborhood(self):
        raw, out = self.scan()
        self.assertIn("Shared Tea", self.names(out, "East Flat"))                   # inside both: the first on the list
        self.assertNotIn("Shared Tea", self.names(out, "Harbor Center"))
        self.assertIn("Edge Tea", self.names(out, "Harbor Center"))                 # inside one, on the other's boundary street: the one it is inside
        self.assertNotIn("Edge Tea", self.names(out, "East Flat"))
        self.assertEqual(sorted((x["name"], x["kept_in"], tuple(x["also_in"])) for x in out["in_two_neighborhoods"]),
                         [("Edge Tea", "Harbor Center", ("East Flat",)), ("Shared Tea", "East Flat", ("Harbor Center",))])
        every = [s["place_id"] for r in out["rows"] for s in r["shops"]]
        self.assertEqual(len(every), len(set(every)))
        self.assertEqual(out["shops_scanned"], len(every))

    def test_the_list_order_decides_only_between_equals(self):
        raw, out = self.scan(list(reversed(ENTRIES)))
        self.assertIn("Shared Tea", self.names(out, "Harbor Center"))
        self.assertIn("Edge Tea", self.names(out, "Harbor Center"))                 # still where it is inside

    def test_a_shop_with_no_place_id_is_told_apart_by_name_and_coordinates(self):
        a = {"name": "No Id Tea", "place_id": None, "lat": 47.6, "lng": -122.3}
        kept, twice = neighborhoods.dedupe([("A", [a, dict(a)]), ("B", [dict(a), {**a, "lat": 47.7}])])
        self.assertEqual((len(kept["A"]), len(kept["B"])), (1, 1))
        self.assertEqual(twice[0]["also_in"], ["B"])


class RatingsTest(Base):
    def test_an_unrated_shop_is_looked_up_by_place_id(self):
        raw, out = self.scan()
        self.assertEqual(raw["ratings_filled"], [{"name": "Flat Tea 2", "neighborhood": "East Flat", "filled": True, "rating": 4.3, "review_count": 260}])
        flat = next(s for s in self.row(out, "East Flat")["shops"] if s["name"] == "Flat Tea 2")
        self.assertEqual((flat["rating"], flat["review_count"], flat["rating_source"]), (4.3, 260, enrich.SRC_RATING))
        looked = [c for c in self.calls if "place_id" in c]
        self.assertEqual({c["place_id"] for c in looked}, {"fixture-flat-tea-2", "fixture-fixture-tea-6"})

    def test_a_shop_the_lookup_cannot_rate_stays_unrated(self):
        raw, out = self.scan()
        self.assertEqual([(d["name"], d["why"]) for d in raw["ratings_not_filled"]], [("Fixture Tea 6", "the place lookup has no rating either")])
        six = next(s for s in self.row(out, "Notch Hill")["shops"] if s["name"] == "Fixture Tea 6")
        self.assertIsNone(six["rating"])
        self.assertIsNone(six["review_count"])
        self.assertEqual(self.row(out, "Notch Hill")["rated_shops"], 22)
        tries = [c for c in self.calls if c.get("place_id") == "fixture-fixture-tea-6"]
        self.assertEqual([c.get("no_cache") for c in tries], [None, "true"])        # asked once more, fresh, and never a third time

    def test_the_search_budget_is_a_hard_cap(self):
        seen, inner = [], fixture_search([])

        def watching(*a, **k):
            seen.append(serp.MAX_CALLS_PER_RUN)
            return inner(*a, **k)
        with mock.patch.object(serp, "MAX_CALLS_PER_RUN", 60), mock.patch.object(serp, "search", watching):
            raw = scan.collect("tea", [{"name": "Harbor Center"}], today=TODAY, max_searches=7)
            self.assertEqual(serp.MAX_CALLS_PER_RUN, 60)                            # put back afterwards
        self.assertEqual(set(seen), {7})
        self.assertEqual(raw["serpapi"]["cap"], 7)
        self.assertEqual((scan.MAX_SEARCHES, scan.MIN_SEARCHES_LEFT), (50, 60))


class MeasuresTest(Base):
    def test_every_measure_of_one_neighborhood(self):
        raw, out = self.scan()
        r = self.row(out, "Notch Hill")
        self.assertEqual((r["shop_count"], r["rated_shops"], r["enough_shops"], r["enough_data"]), (23, 22, True, True))
        self.assertEqual(out["median_review_count_all_shops"], 220)                 # 27 scanned shops have a count: the 14th
        # more reviews than 220 and rated 4.5 or better; more reviews than 220 and rated under 4.2 (4.2 itself is not under)
        self.assertEqual(r["strong_leaders"], {"count": 4, "names": ["Fixture Boba", "Fixture Tea 2", "Fixture Tea 9", "Fixture Tea 10"]})
        self.assertEqual(r["well_known_below_typical"]["names"], ["Fixture Tea 4", "Fixture Tea 12", "Fixture Tea 14", "Second Tea 2"])
        self.assertEqual((r["well_known_shops"], r["share_well_known_below_typical"]), (10, 0.4))
        self.assertEqual(r["open_past_10pm_weeknights"], {"shops": 3, "shops_with_hours": 23,
                                                          "names": ["Fixture Boba", "Fixture Tea 2", "Fixture Tea 3"]})
        self.assertEqual(r["share_not_open_late"], 0.8696)                          # 20 of 23
        self.assertEqual((r["residents"], r["median_age"], r["per_capita_income"], r["households_100k_share"]), (20000, 30.5, 50000, 0.4))
        self.assertEqual(r["shops_per_10k_residents"], 11.5)
        self.assertEqual(r["median_rating"], 4.4)
        for s in r["shops"]:
            self.assertEqual(set(s), {"name", "rating", "review_count", "hours", "place_id", "lat", "lng", "type", "main_type", "kind_by",
                                      "zip", "where", "rating_source", "distance_miles"})

    def test_shares_are_shrunk_toward_the_share_across_all_scanned_shops(self):
        raw, out = self.scan()
        rows = [r for r in out["rows"] if r["shops"] is not None]
        late, below = out["overall_shares"]["share_not_open_late"], out["overall_shares"]["share_well_known_below_typical"]
        hours = sum(r["open_past_10pm_weeknights"]["shops_with_hours"] for r in rows)
        self.assertEqual((late["count"], late["of"]), (hours - sum(r["open_past_10pm_weeknights"]["shops"] for r in rows), hours))
        self.assertEqual((below["count"], below["of"]), (sum(r["well_known_below_typical"]["count"] for r in rows),
                                                         sum(r["well_known_shops"] for r in rows)))
        self.assertEqual((late["weight_shops"], settings.SCAN_SHARE_PRIOR_SHOPS), (5, 5))
        notch, harbor = self.row(out, "Notch Hill"), self.row(out, "Harbor Center")
        self.assertEqual(notch["share_not_open_late"], 0.8696)                      # the raw share stays in the table: 20 of 23
        self.assertEqual(notch["share_not_open_late_shrunk"], round((20 + 5 * late["share"]) / (23 + 5), 4))
        self.assertEqual(notch["share_well_known_below_typical_shrunk"], round((4 + 5 * below["share"]) / (10 + 5), 4))
        # a few shops move far: Harbor Center's shares are mostly the overall share
        k, n = harbor["well_known_below_typical"]["count"], harbor["well_known_shops"]
        self.assertEqual(harbor["share_well_known_below_typical_shrunk"], round((k + 5 * below["share"]) / (n + 5), 4))
        self.assertLess(abs(harbor["share_well_known_below_typical_shrunk"] - below["share"]),
                        abs((harbor["share_well_known_below_typical"] or 0) - below["share"]) + 1e-9)
        # the score uses the shrunk share
        values = {r["name"]: r["values"] for r in rank.inputs(out["rows"])}
        self.assertEqual(values["Notch Hill"]["share_not_open_late"], notch["share_not_open_late_shrunk"])
        self.assertEqual(values["Notch Hill"]["share_well_known_below_typical"], notch["share_well_known_below_typical_shrunk"])
        self.assertIn("(count + 5 x overall share) / (shops + 5)", out["rules"]["shares"])

    def test_a_row_with_fewer_than_eight_shops_is_thin(self):
        raw, out = self.scan()
        self.assertEqual({r["name"]: (r["shop_count"], r["how_sure"]) for r in out["rows"]},
                         {"Notch Hill": (23, "Fair"), "East Flat": (3, "Thin"), "Harbor Center": (2, "Thin")})
        self.assertEqual(settings.SCAN_THIN_SHOPS, 8)

    def test_a_neighborhood_needs_a_complete_count_and_three_rated_shops(self):
        raw, out = self.scan()
        self.assertEqual(out["not_enough_data"], ["Harbor Center"])
        harbor = self.row(out, "Harbor Center")
        self.assertEqual((harbor["complete"], harbor["rated_shops"], harbor["enough_data"]), (True, 2, False))
        self.assertEqual(harbor["not_enough_data"], ["only 2 of its shops have a rating (it needs 3)"])
        self.assertTrue(self.row(out, "East Flat")["enough_data"])                  # three shops, the third rated by the lookup
        self.assertIsNone(harbor["share_well_known_below_typical"])                 # no well-known shop: no share, not zero

    def test_the_youth_measure_is_median_age_and_income_is_context(self):
        import rank
        raw, out = self.scan()
        self.assertIn("median age", out["rules"]["youth"])
        self.assertIn("no college-enrollment or 18-to-24 field", out["rules"]["youth"])
        self.assertIn("context only", out["rules"]["income"])
        self.assertNotIn("per_capita_income", rank.MEASURE_IDS)
        self.assertNotIn("adults_18_64_share", rank.MEASURE_IDS)

    def test_measures_are_repeatable(self):
        raw, out = self.scan()
        self.assertEqual(json.dumps(out, sort_keys=True), json.dumps(neighborhoods.measures(raw, TODAY), sort_keys=True))


class PolygonChoiceTest(Base):
    def test_the_committed_list_is_the_default_eight(self):
        names = [e["name"] for e in neighborhoods.scan_list()]
        self.assertEqual(names, ["University District", "Capitol Hill", "Chinatown-International District", "Ballard",
                                 "Fremont", "South Lake Union", "Belltown", "Northgate"])

    def test_a_reporting_area_wherever_one_exists(self):
        with mock.patch.object(area, "_features", None):       # the real, trimmed layer in data/
            got = {e["name"]: neighborhoods.resolve(e) for e in neighborhoods.scan_list()}
            for name, m in got.items():
                self.assertIsNotNone(m, name)
                self.assertIsNotNone(area.shape(m["layer_name"], kind=m["layer_type"]), name)
                self.assertGreater(neighborhoods.people(neighborhoods.feature_of(m)["properties"])["residents"], 0)
            self.assertEqual({k: (m["name"], m["layer_type"]) for k, m in got.items()}, {
                "University District": ("University District", "CRA"), "Capitol Hill": ("Capitol Hill", "CRA"),
                "Chinatown-International District": ("Pioneer Square/International District", "CRA"), "Ballard": ("Ballard", "CRA"),
                "Fremont": ("Fremont", "CRA"), "South Lake Union": ("South Lake Union", "CNTR"), "Belltown": ("Belltown", "CRA"),
                "Northgate": ("Northgate/Maple Leaf", "CRA")})                       # not the regional center of the same name
            self.assertEqual(got["South Lake Union"]["label"], "Regional Center: the layer has no reporting area of this name")
            self.assertIsNone(got["Northgate"]["label"])
            self.assertEqual(got["Northgate"]["asked"], "Northgate")

    def test_how_a_name_is_matched(self):
        same = neighborhoods.resolve({"name": "East Flat"})
        self.assertEqual((same["layer_type"], same["matched_by"], same["also_in_layer"]), ("CRA", "same name", ["East Flat (Urban Center)"]))
        part = neighborhoods.resolve({"name": "Old Mill"})                           # a reporting area's part beats a center's whole name
        self.assertEqual((part["name"], part["layer_type"], part["matched_by"]), ("West End/Old Mill", "CRA", "part of the layer's name"))
        center = neighborhoods.resolve({"name": "Harbor Center"})
        self.assertEqual((center["layer_type"], center["matched_by"]), ("CNTR", "same name, no reporting area"))
        self.assertEqual(neighborhoods.resolve({"name": "East Flat", "layer_type": "CNTR"})["layer_sub_type"], "Urban Center")
        by_hand = neighborhoods.resolve({"name": "The Harbor", "layer_name": "Harbor Center"})
        self.assertEqual((by_hand["layer_name"], by_hand["matched_by"]), ("Harbor Center", "set in the scan list"))
        self.assertIsNone(neighborhoods.resolve({"name": "Nowhere"}))
        self.assertIsNone(neighborhoods.resolve({"name": "x", "layer_name": "Nowhere"}))

    def test_a_row_is_named_as_the_layer_names_it(self):
        raw, out = self.scan([{"name": "Old Mill"}])
        self.assertEqual((out["rows"][0]["name"], out["rows"][0]["asked"]), ("West End/Old Mill", "Old Mill"))
        raw, out = self.scan(ENTRIES + [{"name": "Nowhere"}])
        self.assertEqual(out["not_matched"], ["Nowhere"])
        self.assertEqual(self.row(out, "Harbor Center")["layer_label"], "Regional Center: the layer has no reporting area of this name")

    def test_a_list_can_be_plain_names(self):
        path = os.path.join(FIXTURES, "_scan_list_tmp.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"neighborhoods": ["East Flat", {"name": "Notch Hill"}]}, f)
        self.addCleanup(os.remove, path)
        self.assertEqual(neighborhoods.scan_list(path), [{"name": "East Flat"}, {"name": "Notch Hill"}])


class OneListTest(Base):
    def test_a_shop_the_full_reports_search_listed_joins_the_scans_list(self):
        known = {"east flat": [
            {"name": "Report Only Tea", "place_id": "fixture-report-only", "rating": 4.6, "review_count": 131, "type": "Tea house",
             "address": "9 Test Ave NE, Seattle, WA 98199", "lat": 47.612, "lng": -122.290, "hours_week": None},
            {"name": "Flat Tea 1", "place_id": "fixture-flat-tea-1", "rating": 4.6, "review_count": 500, "type": "Bubble tea store",
             "address": "x", "lat": 47.615, "lng": -122.298},                       # the scan has it already
            {"name": "Report Noodles", "place_id": "fixture-report-noodles", "rating": 4.0, "review_count": 9, "type": "Restaurant",
             "address": "x", "lat": 47.612, "lng": -122.291},                       # not this kind
            {"name": "Report Far Tea", "place_id": "fixture-report-far", "rating": 4.0, "review_count": 9, "type": "Tea house",
             "address": "x", "lat": 47.700, "lng": -122.291}]}                      # not in the area
        raw, out = self.scan(known=known)
        self.assertEqual(self.names(out, "East Flat"), ["Flat Tea 1", "Flat Tea 2", "Shared Tea", "Report Only Tea"])
        self.assertEqual(self.row(out, "East Flat")["search"]["from_full_report"], ["Report Only Tea"])
        self.assertEqual(self.row(out, "Notch Hill")["search"]["from_full_report"], [])

    def test_known_shops_come_from_a_saved_run_with_no_calls(self):
        path = os.path.join(FIXTURES, "_run_tmp.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"area": "East Flat", "stages": {"competitors": {"data": {"universe": [
                {"name": "In", "in_area": True}, {"name": "Out", "in_area": False}]}}}}, f)
        self.addCleanup(os.remove, path)
        self.assertEqual({k: [p["name"] for p in v] for k, v in scan.known_shops([path]).items()}, {"east flat": ["In"]})
        self.assertEqual(scan.known_shops(None), {})


class LicenseTest(Base):
    def test_licenses_are_counted_by_kind_at_zip_level(self):
        raw, out = self.scan()
        lic = self.row(out, "Notch Hill")["new_licenses"]
        self.assertEqual((lic["level"], lic["zips"]), ("ZIP", ["98105"]))
        self.assertIn("not the neighborhood itself", lic["level_note"])
        # Fixture Boba matches a scanned shop (tea), New Leaf Tea Bar says tea, Fixture Juice says juice
        self.assertEqual({k: lic[k] for k in ("total", "tea", "coffee_or_juice", "unclear", "on_map")},
                         {"total": 3, "tea": 2, "coffee_or_juice": 1, "unclear": 0, "on_map": 1})
        self.assertEqual(self.row(out, "East Flat")["new_licenses"]["total"], 0)    # its ZIP has no new license in the fixture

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
        self.assertNotIn("", [r["trade_name"] for r in kept])                       # the row with no trade name is dropped

    def test_the_sort_by_trade_name(self):
        kinds = {n: extras.drink_kind(n) for n in ("NEW LEAF TEA BAR", "Boba Planet", "MINA'S MATCHA", "MOKA & CO",
                                                   "JOE & THE JUICE", "Corner Café", "THE ALLEY UW", "STEAMBOAT WILLIES", None)}
        self.assertEqual(kinds, {"NEW LEAF TEA BAR": "tea", "Boba Planet": "tea", "MINA'S MATCHA": "tea", "MOKA & CO": "coffee or juice",
                                 "JOE & THE JUICE": "coffee or juice", "Corner Café": "coffee or juice", "THE ALLEY UW": "unclear",
                                 "STEAMBOAT WILLIES": "unclear", None: "unclear"})


class CollectingTest(Base):
    def test_only_shop_fields_are_stored_never_photos_or_review_text(self):
        kept = scan.trim_search({"local_results": FIX["pages"]["Notch Hill"]["0"], "search_metadata": {"id": "x"}})
        self.assertEqual(set(kept), {"fetched_at", "fields", "local_results"})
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
        self.assertEqual([a.get("no_cache") for a in asked], [None, "true"])        # once, then once fresh: never a third time
        out = neighborhoods.measures(raw, TODAY)
        r = out["rows"][0]
        self.assertIsNone(raw["neighborhoods"][0]["shops"])
        self.assertEqual((r["shop_count"], r["median_rating"], r["shops_per_10k_residents"], r["new_licenses"]), (None, None, None, None))
        self.assertIn("Failed to retrieve", r["error"])
        self.assertEqual((out["search_failed"], out["fewer_than_min_shops"], out["not_enough_data"]), (["East Flat"], [], ["East Flat"]))
        self.assertEqual(r["residents"], 5000)                                      # the layer's numbers are still there

    def test_a_later_page_that_fails_leaves_the_count_not_complete(self):
        good = fixture_search([])

        def second_page_fails(params, refresh=False, ttl=None, keep=None):
            if params.get("start"):
                raise RuntimeError("SerpApi error: Failed to retrieve maps results.")
            return good(params, refresh, ttl, keep)
        with mock.patch.object(serp, "search", second_page_fails):
            raw = scan.collect("tea", [{"name": "Notch Hill"}], today=TODAY)
        row = neighborhoods.measures(raw, TODAY)["rows"][0]
        self.assertEqual((row["shop_count"], row["complete"], row["enough_data"]), (15, False, False))
        self.assertIn("a later page failed", row["coverage"])

    def test_a_page_google_has_nothing_for_is_empty_not_a_failure(self):
        def nothing(params, refresh=False, ttl=None, keep=None):
            raise RuntimeError("SerpApi error: Google hasn't returned any results for this query.")
        with mock.patch.object(serp, "search", nothing):
            raw = scan.collect("tea", [{"name": "East Flat"}], today=TODAY)
        self.assertEqual(raw["neighborhoods"][0]["shops"], [])
        self.assertTrue(neighborhoods.measures(raw, TODAY)["rows"][0]["complete"])  # the results ran out

    def test_the_scan_stops_when_the_account_is_low(self):
        with mock.patch.object(serp, "serpapi_usage", lambda: {"plan_searches_left": scan.MIN_SEARCHES_LEFT - 1}):
            with self.assertRaises(scan.NotEnoughSearches):
                scan.check_account()
        with mock.patch.object(serp, "serpapi_usage", lambda: {"plan_searches_left": scan.MIN_SEARCHES_LEFT}):
            self.assertEqual(scan.check_account(), 60)


class NoNetworkTest(unittest.TestCase):
    def test_offline_the_scan_raises_and_never_carries_on(self):
        import importlib
        real = importlib.reload(serp)                                               # the real search, not a fixture
        self.addCleanup(importlib.reload, serp)
        with mock.patch.dict(os.environ, {offline.ENV_VAR: "1"}), mock.patch.object(area, "_features", FIX["layer"]), \
                mock.patch.object(cache, "read", lambda *a, **k: None), mock.patch("requests.get", no_network), \
                mock.patch.object(scan, "serp", real):
            with self.assertRaises(offline.OfflineError):
                scan.collect("tea", [{"name": "East Flat"}], today=TODAY)
            self.assertIsNone(scan.check_account())                                 # offline, the account is not read either

    def test_the_measures_and_the_ranking_import_nothing_that_calls_out(self):
        for module, allowed in (("neighborhoods.py", {"__future__", "json", "math", "os", "re", "statistics", "datetime",
                                                      "analyze", "area", "extras", "facts", "rank", "settings"}),
                                ("rank.py", {"__future__", "math", "random"})):
            with open(os.path.join(ROOT, module), encoding="utf-8") as f:
                tree = ast.parse(f.read())
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported |= {a.name.split(".")[0] for a in node.names}
                elif isinstance(node, ast.ImportFrom):
                    imported.add((node.module or "").split(".")[0])
            self.assertEqual(imported - allowed, set(), module)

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
        self.assertEqual(slim[0], slim[-1])                                         # still closed
        self.assertLess(len(slim), 20)
        self.assertGreaterEqual(len(slim), 5)
        polys = [[[(lat, lng) for lng, lat in slim]]]
        for lng, lat in pts:                                                        # no original point is 10 m from the new edge
            self.assertLess(area.miles_to_edge(polys, lat, lng) * 1609.34, 10.0)
        self.assertEqual(fetch.simplify_ring(ring[:4]), ring[:4])                   # too short to simplify: left alone


if __name__ == "__main__":
    unittest.main()
