"""analyze.py on a small made-up run: the area's edge, balanced reviews, how sure, ranges, fluke odds.

Run: python -m unittest discover -s tests -v
Standard library only. No network: analyze(run) must work with every socket and HTTP entry point blocked,
and --rescore must keep Claude's saved stages untouched.
"""
from __future__ import annotations

import copy
import json
import os
import socket
import sys
import tempfile
import unittest
from datetime import date, timedelta
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import analyze  # noqa: E402

try:
    import block_scout  # noqa: E402
    ENGINE = True
except ImportError:  # anthropic / tavily / requests not installed
    ENGINE = False

TODAY = date(2026, 12, 12)
THEMES = ["taste", "wait time"]


def iso(days_ago: int) -> str:
    return (TODAY - timedelta(days=days_ago)).isoformat() + "T12:00:00Z"


def shop(name, lat, lng, rating, count, **kw):
    return {"name": name, "lat": lat, "lng": lng, "rating": rating, "review_count": count, "data_id": name,
            "hours_week": {d: "11 AM–9 PM" for d in analyze._DAYS}, **kw}


def profile(place, rows):
    """rows: (days_ago, rating, pos themes, neg themes, groups[, source[, words]]). A review is 25 words long unless
    the row says otherwise: long enough to describe a visit, so it counts in the rates per 100 reviews."""
    reviews, tags = [], []
    for i, row in enumerate(rows):
        days, rating, pos, neg, groups = row[:5]
        source = row[5] if len(row) > 5 else "google"
        words = row[6] if len(row) > 6 else 25
        rid = f"{place['name']}-{i}"
        reviews.append({"review_id": rid, "source": source, "rating": rating, "iso_date": iso(days),
                        "snippet": " ".join(["word"] * words), "has_owner_response": i % 2 == 0})
        tags.append({"review_id": rid, "source": source, "rating": rating, "iso_date": iso(days), "pos": pos, "neg": neg,
                     "segments": groups, "quotes": {**{f"pos:{t}": f"good {t} {i}" for t in pos},
                                                    **{f"neg:{t}": f"bad {t} {i}" for t in neg}}})
    seg = {}
    for t in tags:
        for g in t["segments"]:
            seg[g] = seg.get(g, 0) + 1
    return {"place": place, "reviews": reviews, "stats": {"owner_response_rate": 0.5},
            "analysis": {"reviews_analyzed": len(tags), "review_tags": tags, "pros": [], "cons": [], "wishes": [],
                         "segments": [{"segment": g, "count": n} for g, n in seg.items()]},
            "menu": {"benchmark_price": 6.0, "benchmark_item": "milk tea", "source_urls": ["https://a.example/menu"],
                     "notable_options": ["oat milk"]}}


def fixture() -> dict:
    """Four shops around one corner and one 3 miles north. Two are read:
    Big has 40 reviews in the last year and 10 taste complaints (25%); Small has 16 in two years and 12 (75%)."""
    big = shop("Big", 47.6600, -122.3130, 4.5, 900)
    small = shop("Small", 47.6605, -122.3135, 4.0, 60)
    universe = [big, small, shop("Third", 47.6610, -122.3140, 4.2, 300), shop("Fourth", 47.6603, -122.3128, 4.9, 6),
                shop("Far", 47.7040, -122.3130, 4.8, 500)]
    big_rows = [(40 + i * 8, 5, ["taste"], [], ["regulars"]) for i in range(30)]
    big_rows += [(45 + i * 8, 2, [], ["taste"], []) for i in range(10)]
    big_rows += [(500 + i, 1, [], ["taste"], ["students"]) for i in range(20)]          # older than a year: raw only
    # Small: 13 text reviews in the last 12 months (under 15), 16 in the last 24
    small_rows = [(35 + i * 40, 2, [], ["taste"], []) for i in range(12)] + [(50 + i * 60, 5, ["taste"], [], ["regulars"]) for i in range(4)]
    return {"concept": "bubble tea", "area": "Testville", "as_of": TODAY.isoformat(), "themes": THEMES,
            "stages": {"competitors": {"source": "test", "data": {"universe": universe, "coming_soon": [], "trends": []}},
                       "profiles": {"source": "test", "data": [profile(big, big_rows), profile(small, small_rows)]}}}


class AreaEdgeTest(unittest.TestCase):
    def setUp(self):
        self.run = fixture()
        self.sig = analyze.analyze(self.run)

    def test_radius_filter(self):
        area = self.sig["area"]
        self.assertEqual((area["shops_listed"], area["shops_in_area"], area["radius_miles"]), (5, 4, 1.0))
        self.assertEqual([n["name"] for n in area["also_nearby"]], ["Far"])
        self.assertGreater(area["also_nearby"][0]["distance_miles"], 2.5)
        self.assertEqual(self.sig["universe_size"], 4)
        self.assertNotIn("Far", [n for names in self.sig["quadrants"].values() for n in names])
        self.assertEqual(self.sig["hours_gap"]["per_day"]["monday"]["shops_reporting"], 4)
        far = next(s for s in self.sig["shops"] if s["name"] == "Far")
        self.assertEqual((far["in_area"], far["quadrant"], far["shrunk_rating"]), (False, None, None))

    def test_center_is_the_median_of_every_listed_shop(self):
        center = self.sig["area"]["center"]
        self.assertEqual((center["lat"], center["lng"]), (47.6605, -122.3130))     # the far shop counts toward the center
        for s in self.sig["shops"]:
            self.assertIsNotNone(s["distance_miles"])

    def test_radius_can_be_widened(self):
        wide = analyze.analyze(self.run, radius=5.0)
        self.assertEqual((wide["universe_size"], wide["area"]["also_nearby"]), (5, []))
        with mock.patch.dict(os.environ, {"AREA_RADIUS_MI": "5"}):
            self.assertEqual(analyze.analyze(self.run)["universe_size"], 5)

    def test_a_shop_with_no_coordinates_stays_in(self):
        run = fixture()
        run["stages"]["competitors"]["data"]["universe"].append({"name": "Yelp only", "lat": None, "lng": None,
                                                                 "rating": None, "review_count": None})
        row = next(s for s in analyze.analyze(run)["shops"] if s["name"] == "Yelp only")
        self.assertEqual((row["in_area"], row["distance_miles"]), (True, None))

    def test_groups_use_the_shrunk_rating(self):
        # Fourth: 4.9 from 6 reviews is pulled most of the way to the area average (4.4)
        self.assertEqual(self.sig["area_average_rating"], 4.4)
        rows = {s["name"]: s for s in self.sig["shops"]}
        self.assertEqual(rows["Fourth"]["shrunk_rating"], analyze.shrunk_rating(4.9, 6, 4.4))
        self.assertLess(rows["Fourth"]["shrunk_rating"], 4.55)
        self.assertEqual(rows["Big"]["shrunk_rating"], 4.5)                       # 900 reviews barely move
        self.assertEqual(analyze.shrunk_rating(4.4, 575, 4.4), 4.4)               # no float noise at the median


class VisitReviewsTest(unittest.TestCase):
    """Rates per 100 reviews count reviews that describe the visit: 20 words or more."""

    def run_with(self, rows_a, rows_b=None):
        a, b = shop("A", 47.6600, -122.3130, 4.5, 900), shop("B", 47.6605, -122.3135, 4.0, 60)
        profs = [profile(a, rows_a)] + ([profile(b, rows_b)] if rows_b else [])
        return {"concept": "bubble tea", "area": "Testville", "as_of": TODAY.isoformat(), "themes": THEMES,
                "stages": {"competitors": {"source": "test", "data": {"universe": [a, b], "coming_soon": [], "trends": []}},
                           "profiles": {"source": "test", "data": profs}}}

    def test_short_reviews_are_not_in_the_denominator(self):
        long = [(10 + i, 5, ["taste"], [], ["regulars"] if i < 5 else []) for i in range(10)]            # 10 long, 5 name regulars
        short = [(40 + i, 5, [], [], [], "google", 6) for i in range(30)]                                 # 30 of six words, nothing to tag
        sig = analyze.analyze(self.run_with(long + short))
        regulars = next(s for s in sig["segments"] if s["segment"] == "regulars")
        self.assertEqual((regulars["share"], regulars["n"], regulars["mentions"]), (0.5, 10, 5))          # 5 of the 10 that describe a visit
        self.assertEqual(regulars["share_all_reviews"], 0.125)                                            # 5 of 40: what it was before
        taste = sig["theme_totals"]["taste"]
        self.assertEqual((taste["praise_rate"], taste["praise_rate_all_reviews"]), (1.0, 0.25))
        basis = sig["review_basis"]
        self.assertEqual((basis["min_visit_words"], basis["visit_reviews"], basis["text_reviews"]), (20, 10, 40))
        self.assertEqual(basis["shops"][0]["visit_reviews"], 10)
        self.assertEqual(taste["positive_share"], 1.0)                                                    # a share of comments is unchanged

    def test_twenty_words_count_and_nineteen_do_not(self):
        rows = [(10, 5, ["taste"], [], ["regulars"], "google", 20), (11, 5, ["taste"], [], ["regulars"], "google", 19),
                (12, 5, [], [], [], "google", 40)]
        sig = analyze.analyze(self.run_with(rows))
        self.assertEqual(sig["review_basis"]["visit_reviews"], 2)
        self.assertEqual(next(s for s in sig["segments"] if s["segment"] == "regulars")["share"], 0.5)   # 1 of 2

    def test_the_rate_no_longer_depends_on_the_source_mix(self):
        # The same customers, twice: once mostly through long Yelp reviews, once with a flood of short Google ones added.
        yelp = [(10 + i, 5, [], [], ["regulars"] if i < 6 else [], "yelp", 60) for i in range(20)]        # 6 of 20 long reviews
        flood = [(40 + i, 5, [], [], [], "google", 5) for i in range(60)]                                 # 60 short ones
        before = analyze.analyze(self.run_with(yelp))
        after = analyze.analyze(self.run_with(yelp + flood))
        share = lambda sig: next(s for s in sig["segments"] if s["segment"] == "regulars")                # noqa: E731
        self.assertEqual(share(before)["share"], share(after)["share"])                                   # 30 of every 100, both times
        self.assertEqual((share(before)["share_all_reviews"], share(after)["share_all_reviews"]), (0.3, 0.075))   # the old rate fell fourfold
        row = next(r for r in after["rates_by_source"]["rates"] if r["id"] == "who:regulars")
        self.assertEqual(after["rates_by_source"]["review_counts"], {"google": {"all": 60, "of_20_words_or_more": 0},
                                                               "yelp": {"all": 20, "of_20_words_or_more": 20}})
        self.assertEqual(row["before"], {"google": 0.0, "yelp": 0.3, "overall": 0.075})
        self.assertEqual(row["after"], {"google": None, "yelp": 0.3, "overall": 0.3})                      # no long Google review: no rate, not zero

    def test_a_shop_with_only_short_reviews_is_left_out_of_the_rates(self):
        long = [(10 + i, 5, [], ["taste"], []) for i in range(10)]
        short = [(10 + i, 5, [], [], [], "google", 4) for i in range(20)]
        sig = analyze.analyze(self.run_with(long, short))
        self.assertEqual(sig["theme_totals"]["taste"]["complaint_rate"], 1.0)                             # one shop has a rate; the other has none to average


class PriceLadderTest(unittest.TestCase):
    """Like for like: the same drink at a regular size."""

    def test_size_is_read_from_the_menu_line(self):
        for item, size in (("MILK TEA (S)", "small"), ("Milk Tea - Small", "small"), ("Milk Tea 12oz", "small"),
                           ("MILK TEA (L)", "large"), ("Large Black Milk Tea", "large"), ("Milk Tea 24 oz", "large"),
                           ("Milk Tea (M)", "regular"), ("Regular Milk Tea", "regular"), ("Milk Tea 16oz", "regular"),
                           ("Black Milk Tea", None), ("M01. Black Milk Tea (iced)", None), (None, None)):
            self.assertEqual(analyze.drink_size(item), size, item)

    def test_a_classic_milk_tea_has_no_flavor_words(self):
        for item in ("Black Milk Tea", "Milk Black Tea", "M01. Black Milk Tea (iced)", "Classic Milk Tea", "House Milk Tea (M)",
                     "Boba Milk Tea", "regular classic milk tea"):
            self.assertTrue(analyze.is_classic_milk_tea(item), item)
        for item in ("Osmanthus Jasmine Milk Tea", "Taro Milk Tea", "Brown Sugar Boba Milk", "Matcha Latte", "Thai Milk Tea", ""):
            self.assertFalse(analyze.is_classic_milk_tea(item), item)
        self.assertEqual(analyze.like_for_like("MILK TEA (S)", True), "small size")
        self.assertEqual(analyze.like_for_like("Taro Milk Tea (L)", True), "large size")                  # the size is said first
        self.assertEqual(analyze.like_for_like("Taro Milk Tea", True), "a different drink")
        self.assertIsNone(analyze.like_for_like("Taro Milk Tea", False))                                  # another concept: no classic to hold it to
        self.assertIsNone(analyze.like_for_like("Black Milk Tea", True))

    def test_the_typical_price_leaves_out_other_sizes_and_other_drinks(self):
        run = fixture()
        names = ["Big", "Small", "Third", "Fourth"]
        menus = [("MILK TEA (S)", 4.5), ("Black Milk Tea", 6.0), ("Milk Black Tea", 6.6), ("Osmanthus Jasmine Milk Tea", 7.5)]
        places = {p["name"]: p for p in run["stages"]["competitors"]["data"]["universe"]}
        run["stages"]["profiles"]["data"] = [
            {**profile(places[n], [(10, 5, [], [], [])]), "menu": {"benchmark_price": price, "benchmark_item": item,
                                                                  "benchmark_url": "https://a.example/menu"}}
            for n, (item, price) in zip(names, menus)]
        ladder = analyze.analyze(run)["price_ladder"]
        self.assertEqual([(e["price"], e["compared"], e["not_compared"]) for e in ladder["entries"]],
                         [(4.5, False, "small size"), (6.0, True, None), (6.6, True, None), (7.5, False, "a different drink")])
        self.assertEqual((ladder["median"], ladder["prices_compared"], ladder["prices_found"]), (6.3, 2, 4))    # (6.00 + 6.60) / 2
        self.assertEqual(ladder["median_all_prices"], 6.3)                                                # (6.00 + 6.60) / 2 here too, by chance
        self.assertEqual(ladder["entries"][0]["size"], "small")
        price = next(c for c in analyze.analyze(run)["claims"] if c["id"] == "price")
        self.assertEqual(price["n"], 2)                                                                   # only the prices compared stand behind it


class NeighborhoodTest(unittest.TestCase):
    """The area is the neighborhood's polygon plus a small buffer; a radius is only the fallback."""

    SQUARE = [[(47.650, -122.320), (47.650, -122.300), (47.670, -122.300), (47.670, -122.320)]]          # about 1.4 by 0.9 miles

    def shape(self, buffer=0.1):
        import area
        return {"name": "Squareville", "polygons": [self.SQUARE], "centroid": dict(zip(("lat", "lng"), area.centroid([self.SQUARE]))),
                "buffer_miles": buffer, "features": [{"name": "Squareville", "type": "CRA"}], "not_used": [], "source": {"url": "x"}}

    def test_inside_on_a_boundary_street_and_outside(self):
        import area
        shape = self.shape()
        mile_lng = 1 / (area.MILES_PER_DEGREE * 0.6736)                                                   # one mile east, in degrees, at this latitude
        for lat, lng, where, ok in ((47.660, -122.310, "inside", True),
                                    (47.660, -122.300 + 0.05 * mile_lng, "boundary street", True),       # 0.05 mi past the east edge
                                    (47.660, -122.300 + 0.30 * mile_lng, "outside", False),              # 0.3 mi past it
                                    (47.660, -122.320 - 0.72 * mile_lng, "outside", False)):             # west of the west edge
            spot = area.locate(shape, lat, lng)
            self.assertEqual((spot["where"], spot["in_area"]), (where, ok), (lat, lng))
        self.assertAlmostEqual(area.locate(shape, 47.660, -122.300 + 0.30 * mile_lng)["edge_miles"], 0.30, places=2)
        self.assertEqual(area.locate(shape, 47.660, -122.310)["edge_miles"], 0.0)
        self.assertEqual(area.locate(shape, None, None), {"where": "unknown", "edge_miles": None, "in_area": True})
        tight = self.shape(buffer=0.01)                                                                   # the buffer is what lets a boundary street in
        self.assertFalse(area.locate(tight, 47.660, -122.300 + 0.05 * mile_lng)["in_area"])

    def test_the_centroid_is_the_middle_and_holes_are_outside(self):
        import area
        lat, lng = area.centroid([self.SQUARE])
        self.assertAlmostEqual(lat, 47.660, places=4)
        self.assertAlmostEqual(lng, -122.310, places=4)
        hole = [(47.658, -122.312), (47.658, -122.308), (47.662, -122.308), (47.662, -122.312)]
        self.assertFalse(area.inside([[self.SQUARE[0], hole]], 47.660, -122.310))
        self.assertTrue(area.inside([[self.SQUARE[0], hole]], 47.652, -122.318))

    def test_the_analysis_uses_the_polygon_when_the_place_has_one(self):
        import area
        run = fixture()
        run["area"] = "Squareville"
        with mock.patch.object(area, "shape", lambda name, buffer_miles=None: self.shape() if name == "Squareville" else None):
            sig = analyze.analyze(run)
            marked = analyze.mark_area(run["stages"]["competitors"]["data"]["universe"], area_name="Squareville")
        a = sig["area"]
        self.assertEqual((a["kind"], a["name"], a["radius_miles"], a["buffer_miles"]), ("polygon", "Squareville", None, 0.1))
        self.assertEqual((a["shops_in_area"], [n["name"] for n in a["also_nearby"]]), (4, ["Far"]))       # Far is 2 miles north of the edge
        self.assertGreater(a["also_nearby"][0]["edge_miles"], 2.0)
        self.assertAlmostEqual(a["center"]["lat"], 47.660, places=4)                                      # distances start at the centroid
        self.assertEqual(marked["kind"], "polygon")
        far = next(p for p in run["stages"]["competitors"]["data"]["universe"] if p["name"] == "Far")
        self.assertEqual((far["in_area"], far["area_where"]), (False, "outside"))

    def test_a_place_with_no_polygon_falls_back_to_the_radius(self):
        sig = analyze.analyze(fixture())                                                                  # "Testville" is in no city layer
        self.assertEqual((sig["area"]["kind"], sig["area"]["radius_miles"], sig["area"]["buffer_miles"]), ("radius", 1.0, None))
        self.assertEqual(sig["area"]["features"], [])

    def test_the_university_district_is_the_citys_reporting_area(self):
        import area
        shape = area.shape("University District")
        self.assertIsNotNone(shape, "data/seattle_neighborhoods_top50_acs.geojson is missing: run tools/fetch_neighborhoods.py")
        self.assertEqual([(f["name"], f["type"]) for f in shape["features"]], [("University District", "CRA")])
        self.assertEqual([(f["name"], f["type"]) for f in shape["not_used"]], [("University District", "CNTR")])
        self.assertEqual((shape["buffer_miles"], shape["source"]["acs_vintage"]), (0.1, "5Y24"))
        self.assertIn("67cfe2dd8f0b475891b8feba89037303", shape["source"]["url"])
        on_the_ave = area.locate(shape, 47.6614, -122.3131)                                               # University Way NE near NE 45th St
        wallingford = area.locate(shape, 47.6613, -122.3341)                                              # N 45th St, west of I-5
        self.assertEqual((on_the_ave["where"], wallingford["where"]), ("inside", "outside"))
        self.assertGreater(wallingford["edge_miles"], 0.5)
        self.assertIsNone(area.shape("Atlantis"))


class BalancedReviewsTest(unittest.TestCase):
    def setUp(self):
        self.sig = analyze.analyze(fixture())
        self.taste = self.sig["theme_totals"]["taste"]

    def test_window_and_source_mix_are_recorded(self):
        basis = {s["name"]: s for s in self.sig["review_basis"]["shops"]}
        self.assertEqual((basis["Big"]["window_months"], basis["Big"]["text_reviews"], basis["Big"]["text_reviews_fetched"]), (12, 40, 60))
        self.assertEqual(basis["Small"]["window_months"], 24)                     # 13 text reviews in 12 months: under 15
        self.assertEqual(basis["Small"]["text_reviews"], 16)
        self.assertEqual(basis["Big"]["by_source"], {"google": {"text_reviews": 40, "ratings": 40}})
        self.assertEqual((self.sig["review_basis"]["text_reviews"], self.sig["review_basis"]["text_reviews_raw"]), (56, 76))

    def test_each_shop_counts_equally(self):
        # Big 10 of 40 (25%), Small 12 of 16 (75%): the market share is their average, not 22 of 56
        self.assertEqual(self.taste["complaint_rate"], 0.5)
        self.assertEqual(self.taste["negative_share"], 0.5)
        self.assertNotEqual(self.taste["complaint_rate"], round(22 / 56, 4))
        self.assertEqual((self.taste["neg"], self.taste["mentions"]), (22, 56))   # windowed counts are still there

    def test_raw_totals_are_kept_and_labeled(self):
        self.assertEqual(self.taste["raw"], {"mentions": 76, "pos": 34, "neg": 42, "text_reviews": 76})
        row = next(c for c in self.sig["complaint_share"] if c["theme"] == "taste")
        self.assertEqual(row["raw"]["complaints"], 42)
        self.assertEqual(row["raw"]["complaint_rate_pooled"], round(42 / 76, 4))
        regulars = next(s for s in self.sig["segments"] if s["segment"] == "regulars")
        self.assertEqual(regulars["share"], round((30 / 40 + 4 / 16) / 2, 4))
        self.assertEqual(regulars["raw"], {"mentions": 34, "text_reviews": 76})
        students = next(s for s in self.sig["segments"] if s["segment"] == "students")
        self.assertEqual((students["mentions"], students["raw"]["mentions"]), (0, 20))    # all older than the window

    def test_effective_n_shrinks_when_shops_are_lopsided(self):
        self.assertEqual(analyze.effective_n([50, 50]), 100)
        self.assertLess(analyze.effective_n([40, 16]), 56)
        self.assertEqual(analyze.equal_weight([0.25, 0.75]), 0.5)

    def test_runs_without_per_review_groups_fall_back_to_raw_and_say_so(self):
        run = fixture()
        for p in run["stages"]["profiles"]["data"]:
            for t in p["analysis"]["review_tags"]:
                del t["segments"]
        basis = analyze.analyze(run)["review_basis"]["shops"]
        self.assertEqual({s["customer_groups_from"] for s in basis}, {"all fetched reviews"})


class HowSureTest(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(analyze.how_sure(100, 4), "Strong")
        self.assertEqual(analyze.how_sure(99, 4), "Fair")          # 4 shops, but under 100
        self.assertEqual(analyze.how_sure(500, 3), "Fair")         # plenty of reviews, only 3 shops
        self.assertEqual(analyze.how_sure(30, 0), "Fair")
        self.assertEqual(analyze.how_sure(5, 3), "Fair")
        self.assertEqual(analyze.how_sure(29, 2), "Thin")

    def test_every_claim_has_n_shops_and_a_level(self):
        sig = analyze.analyze(fixture())
        ids = {c["id"] for c in sig["claims"]}
        self.assertTrue({"theme:taste", "love:taste", "who:regulars", "hours:late_night", "crowd"} <= ids)
        for c in sig["claims"]:
            self.assertEqual(c["level"], "Strong" if c["census"] else analyze.how_sure(c["n"], c["shops_agreeing"]), c["id"])
            self.assertIn(c["level"], analyze.LEVELS)
        taste = next(c for c in sig["claims"] if c["id"] == "theme:taste")
        self.assertEqual((taste["n"], taste["n_unit"], taste["shops_agreeing"], taste["shops_total"], taste["level"]),
                         (56, "comments", 1, 2, "Fair"))            # only Small complains often enough (30%+)
        wait = next(c for c in sig["claims"] if c["id"] == "theme:wait time")
        self.assertEqual((wait["n"], wait["level"]), (0, "Thin"))

    def test_wilson_range(self):
        low, high = analyze.wilson(0.5, 100)
        self.assertAlmostEqual(low, 0.4187, places=3)
        self.assertAlmostEqual(high, 0.5813, places=3)
        self.assertAlmostEqual(low + high, 1.0, places=3)           # symmetric around one half
        narrow, wide = analyze.wilson(0.2, 400), analyze.wilson(0.2, 20)
        self.assertLess(narrow[1] - narrow[0], wide[1] - wide[0])
        self.assertEqual(analyze.wilson(0.0, 10)[0], 0.0)           # never below 0 or above 1
        self.assertEqual(analyze.wilson(1.0, 10)[1], 1.0)
        self.assertGreater(analyze.wilson(0.0, 10)[1], 0.0)         # none seen in 10 is not proof of none
        self.assertIsNone(analyze.wilson(0.5, 0))

    def test_shares_of_a_sample_carry_the_range(self):
        sig = analyze.analyze(fixture())
        taste = next(c for c in sig["claims"] if c["id"] == "theme:taste")
        rng = taste["range_90"]
        self.assertTrue(rng["low"] < taste["share"] < rng["high"])
        self.assertEqual((rng["low"], rng["high"]), analyze.wilson(0.5, analyze.effective_n([40, 16])))
        hours = next(c for c in sig["claims"] if c["id"] == "hours:late_night")
        self.assertIsNone(hours["range_90"])                        # a count of every shop, not a sample

    def test_a_count_of_every_shop_is_strong_with_a_caveat(self):
        claims = {c["id"]: c for c in analyze.analyze(fixture())["claims"]}
        for cid in ("hours:late_night", "crowd"):
            c = claims[cid]
            self.assertEqual((c["census"], c["level"], c["n"], c["n_unit"], c["range_90"]), (True, "Strong", 4, "shops", None), cid)
            self.assertNotEqual(analyze.how_sure(c["n"], c["shops_agreeing"]), "Strong")  # the sample rule would not have said so
        self.assertEqual(claims["hours:late_night"]["caveat"], "Hours are as listed on Google Maps.")
        self.assertIn("as listed on Google Maps", claims["crowd"]["caveat"])
        self.assertEqual((claims["theme:taste"]["census"], claims["theme:taste"]["caveat"]), (False, None))


class FlukeOddsTest(unittest.TestCase):
    OLDER = [5] * 30 + [4] * 10 + [3] * 5 + [1] * 5

    def test_odds_fall_as_the_dip_deepens(self):
        odds = [analyze.fluke_odds(recent, self.OLDER)["p"] for recent in ([5, 5, 4], [4, 4, 4], [4, 3, 3], [3, 2, 2], [1, 1, 2])]
        self.assertEqual(odds, sorted(odds, reverse=True))
        self.assertGreater(odds[0], 0.5)
        self.assertLess(odds[-1], 0.05)
        self.assertGreater(len(set(odds)), 3)

    def test_the_seed_makes_it_repeatable(self):
        a, b = analyze.fluke_odds([3, 2, 4], self.OLDER), analyze.fluke_odds([3, 2, 4], self.OLDER)
        self.assertEqual(a, b)
        self.assertEqual((a["draws"], a["seed"]), (10_000, analyze.FLUKE_SEED))
        other = analyze.fluke_odds([3, 2, 4], self.OLDER, seed=7)
        self.assertNotEqual(a["p"], other["p"])                     # another seed, another draw
        self.assertAlmostEqual(a["p"], other["p"], delta=0.02)      # but the same answer to two places
        first, again = analyze.analyze(fixture()), analyze.analyze(fixture())
        self.assertEqual(first["rival_watch"], again["rival_watch"])

    def test_one_in_n_and_status(self):
        dip = analyze.fluke_odds([4, 3, 3], self.OLDER)
        self.assertGreater(dip["p"], 0.01)
        self.assertEqual(dip["one_in"], analyze.half_up(1 / dip["p"]))
        self.assertEqual(analyze.fluke_phrase(dip), f"a dip this deep happens about 1 time in {dip['one_in']} by chance (3 reviews)")
        rare = analyze.fluke_odds([1, 1, 2], self.OLDER)             # under 1 in 100: said so, not "1 in 3,333"
        self.assertLess(rare["p"], 0.01)
        self.assertEqual(analyze.fluke_phrase(rare), "a dip this deep happens less than 1 time in 100 by chance (3 reviews)")
        self.assertEqual(analyze.odds_words(0.0099, 101), "less than 1 time in 100")
        self.assertEqual(analyze.odds_words(0.01, 100), "about 1 time in 100")
        self.assertEqual(analyze.odds_words(0.0, None), "less than 1 time in 100")
        self.assertEqual(analyze.dip_status({"p": 0.049}), "Unusual dip")
        self.assertEqual(analyze.dip_status({"p": 0.05}), "Possible dip")
        self.assertEqual(analyze.dip_status({"p": 0.199}), "Possible dip")
        self.assertEqual(analyze.dip_status({"p": 0.2}), "Steady")
        self.assertEqual(analyze.dip_status(None), "Quiet")         # no reviews in the last 30 days
        self.assertIsNone(analyze.fluke_odds([], self.OLDER))
        self.assertIsNone(analyze.fluke_odds([1, 1], [5, 5])["p"])  # too few older ratings to draw from
        self.assertIn("no dip", analyze.fluke_phrase(analyze.fluke_odds([5, 5], self.OLDER)))

    def test_rival_watch_uses_fluke_odds(self):
        run = fixture()
        big = run["stages"]["profiles"]["data"][0]
        for days in (3, 9, 20):                                     # three 1-star reviews this month at a 4.5 shop
            big["reviews"].append({"review_id": f"new-{days}", "source": "google", "rating": 1, "iso_date": iso(days), "snippet": ""})
        watch = {r["name"]: r for r in analyze.analyze(run)["rival_watch"]}
        self.assertEqual(watch["Big"]["status"], "Unusual dip")
        self.assertEqual(watch["Big"]["last_30d_count"], 3)
        self.assertLess(watch["Big"]["fluke_p"], 0.05)
        self.assertIn("by chance (3 reviews)", watch["Big"]["status_reason"])
        self.assertEqual(watch["Small"]["status"], "Quiet")
        for row in watch.values():
            self.assertFalse({"rough_patch", "rough_patch_reason", "slipping"} & set(row))
        self.assertEqual(set(analyze.STATUS_ORDER), {"Unusual dip", "Possible dip", "Quiet", "Steady"})

    def test_several_shops_tested_means_a_possible_dip_is_expected(self):
        run = fixture()
        for p in run["stages"]["profiles"]["data"]:
            p["reviews"].append({"review_id": "new", "source": "google", "rating": 4, "iso_date": iso(2), "snippet": ""})
        test = analyze.analyze(run)["dip_test"]
        self.assertEqual(test, {"shops_tested": 2, "possible_dips_expected_by_chance": 0.4, "alert_on": "Unusual dip"})


class PureTest(unittest.TestCase):
    def test_analyze_needs_no_network(self):
        boom = AssertionError("analyze() reached the network")
        with mock.patch.object(socket, "socket", side_effect=boom), \
                mock.patch.object(socket, "create_connection", side_effect=boom), \
                mock.patch.object(socket, "getaddrinfo", side_effect=boom):
            sig = analyze.analyze(fixture())
        self.assertEqual(sig["universe_size"], 4)
        self.assertEqual(sig["today"], TODAY.isoformat())           # the run's own date, not the clock

    def test_analyze_imports_nothing_that_calls_out(self):
        import ast
        with open(os.path.join(ROOT, "analyze.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add((node.module or "").split(".")[0])
        self.assertEqual(imported - {"__future__", "math", "os", "random", "re", "statistics", "zlib", "datetime", "plays",
                                     "settings", "stakes", "extras", "area"}, set())   # the last five are pure too (see their tests)
        with open(os.path.join(ROOT, "area.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        local = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        self.assertEqual(local - {"json", "math", "os", "re", "settings"}, set())       # area.py reads a saved file, never the network

    def test_analyze_leaves_the_run_untouched(self):
        run = fixture()
        before = json.dumps(run, sort_keys=True)
        analyze.analyze(run)
        self.assertEqual(json.dumps(run, sort_keys=True), before)
        analyze.annotate(run, analyze.analyze(run))                 # annotate is the step that writes
        places = {p["name"]: p for p in run["stages"]["competitors"]["data"]["universe"]}
        self.assertEqual((places["Far"]["in_area"], places["Big"]["in_area"]), (False, True))
        self.assertIsNotNone(places["Big"]["quadrant"])

    def test_same_run_same_signals(self):
        self.assertEqual(json.dumps(analyze.analyze(fixture()), sort_keys=True),
                         json.dumps(analyze.analyze(fixture()), sort_keys=True))


SAVED_CLAUDE_STAGES = ("analysis", "strategy", "moves")     # the Claude stages this small fixture run holds


@unittest.skipUnless(ENGINE, "engine dependencies not installed")
class RescoreTest(unittest.TestCase):
    """python block_scout.py --rescore: Python stages recomputed, Claude's stages kept and flagged, no API calls."""

    def saved_run(self, tmp: str) -> str:
        run = fixture()
        sig = analyze.analyze(run)
        analyze.annotate(run, sig)
        st = run["stages"]
        st["signals"] = {"source": "Python", "data": sig}
        st["analysis"] = {"source": "Claude", "data": {"gaps": [{"opportunity_id": "theme:taste", "gap": "written by Claude"}],
                                                      "menu_gaps": []}}
        st["plays"] = {"source": "Python", "data": block_scout.plays.evaluate(sig, [])}
        st["moves"] = {"source": "Claude", "data": {"moves": [{"play_id": 4, "promo_copy": "kept word for word"}]}}
        st["strategy"] = {"source": "Claude", "data": {"verdict": "go", "win_plays": []}}
        path = os.path.join(tmp, "bubble-tea-testville-20261212-000000.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(run, f)
        return path

    def rescored(self, path: str) -> dict:
        boom = AssertionError("rescore reached an API")
        with mock.patch.dict(os.environ, {"BLOCKSCOUT_OFFLINE": "1"}), \
                mock.patch("requests.get", side_effect=boom), mock.patch("requests.post", side_effect=boom), \
                mock.patch.object(block_scout.llm, "json_call", side_effect=boom), \
                mock.patch.object(block_scout.tv, "search_cached", side_effect=boom), \
                mock.patch.object(block_scout.serp, "search", side_effect=boom):
            out = block_scout.rescore(path)
        self.assertEqual(os.path.dirname(out), os.path.dirname(path))        # next to the old one
        self.assertNotEqual(out, path)
        return block_scout.load_run(out)

    def test_unchanged_inputs_are_not_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.saved_run(tmp)
            old, new = block_scout.load_run(path), self.rescored(path)
        for name in SAVED_CLAUDE_STAGES:
            self.assertEqual(new["stages"][name]["data"], old["stages"][name]["data"], name)
            self.assertEqual((new["stages"][name]["stale"], new["stages"][name]["stale_inputs"]), (False, []), name)
        self.assertEqual(new["stages"]["signals"]["data"], old["stages"]["signals"]["data"])
        self.assertEqual(new["rescored"]["from"], os.path.basename(path))

    def test_changed_inputs_flag_the_claude_stages_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.saved_run(tmp)
            old = block_scout.load_run(path)
            # the saved signals came from a wider edge that counted the far shop: re-scoring drops it
            wide = analyze.analyze(old, radius=5.0)
            old["stages"]["signals"]["data"] = wide
            with open(path, "w", encoding="utf-8") as f:
                json.dump(old, f)
            new = self.rescored(path)
        self.assertEqual((wide["universe_size"], new["stages"]["signals"]["data"]["universe_size"]), (5, 4))
        for name in SAVED_CLAUDE_STAGES:
            self.assertEqual(new["stages"][name]["data"], old["stages"][name]["data"], name)   # kept exactly
        self.assertTrue(new["stages"]["analysis"]["stale"])
        self.assertIn("universe_size", new["stages"]["analysis"]["stale_inputs"])
        self.assertTrue(new["stages"]["strategy"]["stale"])
        self.assertIn("analysis (stale)", new["stages"]["strategy"]["stale_inputs"])
        self.assertEqual(new["rescored"]["stale"]["analysis"], True)

    def test_stale_stays_stale_until_claude_rewrites_the_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.saved_run(tmp)
            old = block_scout.load_run(path)
            old["stages"]["signals"]["data"] = analyze.analyze(old, radius=5.0)       # first re-score: inputs change
            with open(path, "w", encoding="utf-8") as f:
                json.dump(old, f)
            first = self.rescored(path)
            first_path = os.path.join(tmp, "first.json")
            with open(first_path, "w", encoding="utf-8") as f:
                json.dump(first, f)
            second = self.rescored(first_path)                                        # second re-score: nothing changes
        self.assertEqual(second["stages"]["signals"]["data"], first["stages"]["signals"]["data"])
        for name in SAVED_CLAUDE_STAGES:
            self.assertTrue(second["stages"][name]["stale"], name)                    # still written from the old numbers
            self.assertEqual(second["stages"][name]["stale_inputs"], first["stages"][name]["stale_inputs"], name)
        self.assertEqual(second["rescored"]["original"], os.path.basename(path))

    def test_deep_set_is_picked_inside_the_area(self):
        universe = copy.deepcopy(fixture()["stages"]["competitors"]["data"]["universe"])
        with mock.patch.object(block_scout.reviews, "DEEP_SET_SIZE", 2):
            block_scout.keep_deep_set_in_area(universe)
        self.assertEqual([p["name"] for p in universe if p["deep"]], ["Big", "Third"])   # Far has 500 reviews but is 3 mi out


if __name__ == "__main__":
    unittest.main()
