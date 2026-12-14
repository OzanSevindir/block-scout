"""Every tunable number of the analysis, in one place. Plain constants, standard library only.

analyze.py and stakes.py read these. The grouping thresholds (STAKE_MIN_STARS, GAP_MIN_SHARE) are read when
a function runs, so a caller or a test can change them here; the signals record the values they were
computed with, and how each theme's group would change if a threshold moved by SENSITIVITY_STEP.
"""
from __future__ import annotations

# --- area edge
AREA_BUFFER_MI = 0.1          # a shop this close to the neighborhood's edge is on a boundary street: still in the area
AREA_RADIUS_MI = 1.0          # the fallback for a place with no polygon; the AREA_RADIUS_MI environment variable overrides it

# --- where to open: the neighborhood scan
SCAN_ZOOM_SMALL = 16          # the map search is centred on the polygon's centroid; a 16z view is about a mile wide
SCAN_ZOOM_LARGE = 15          # and a 15z view about two
SCAN_SMALL_MAX_SIDE_MI = 1.25  # a polygon whose bounding box is at most this long on its longer side is searched at 16z
SCAN_PAGE_SIZE = 20           # shops per page of map results
SCAN_MAX_PAGES = 3
SCAN_NEXT_PAGE_MIN_INSIDE = 5  # the next page is fetched while this many of the last 20 are this kind of shop, in the area
SCAN_MIN_SHOPS = 3            # a neighborhood with fewer shops than this is flagged
SCAN_MIN_RATED = 3            # with fewer rated shops than this a neighborhood is "not enough data": shown, not ranked
LEADER_MIN_RATING = 4.5       # a strong leader: rated this or better, with more reviews than the median scanned shop
BELOW_TYPICAL_RATING = 4.2    # well known but rated below this: more reviews than the median scanned shop, fewer stars
SCAN_SHARE_PRIOR_SHOPS = 5    # a share in the scores is pulled toward the share across all scanned shops, with the weight of this many shops
SCAN_THIN_SHOPS = 8           # a neighborhood with fewer shops than this is Thin: its shares rest on a handful

# --- the plan
PRICE_STEP = 0.25             # the suggested price is rounded to the nearest 25 cents; the typical price stays exact
DEMAND_MIN_MENTIONS = 10      # a demand fact that counts reviews backs a commitment only with this many mentions

# --- collecting reviews
UNRATED_RETRY_SHARE_DEN = 4    # the map search is asked once more when 1 in 4 or more of its shops has no rating
GOOGLE_REVIEW_PAGES = 3       # pages of newest Google reviews per read shop (10 on the first page, up to 20 on each later one)

# --- balanced reviews
MIN_VISIT_WORDS = 20          # a rate per 100 reviews counts reviews this long or longer: the ones that describe a visit
WINDOW_MONTHS = 12
WINDOW_FALLBACK_MONTHS = 24
MIN_WINDOW_TEXT = 15          # under this many text reviews in 12 months, a shop's window is 24 months

# --- groups by rating
SHRINK_REVIEWS = 20           # a shop's rating is pulled toward the area average with the weight of 20 reviews

# --- fluke odds
RECENT_DAYS = 30
FLUKE_DRAWS = 10_000
FLUKE_SEED = 20261212
MIN_OLDER_RATINGS = 5         # with fewer older ratings there is nothing to compare the last 30 days with
UNUSUAL_DIP_P = 0.05          # below this: Unusual dip (the only status that raises an alert)
POSSIBLE_DIP_P = 0.2          # below this: Possible dip (shown on the rival card only)
RARE_DIP_P = 0.01             # below this the copy says "less than 1 time in 100" instead of 1 in N

# --- stars at stake: what a complaint costs
STAKE_MIN_MENTIONS = 10       # a complaint (or praise) effect is reported only with this many reviews behind it
# Ridge penalty on the theme flags (shop and source terms are not penalized). Kept light on purpose: on made-up
# reviews with a known 2-star effect and about 15 complaints, a penalty of 1.0 shrank the estimate to 1.85 and the
# 90% range held the truth only 72% of the time; at 0.25 it holds it 86 to 88% of the time (tests/test_stakes.py).
STAKE_RIDGE = 0.25
STAKE_BOOTSTRAP = 1_000       # resamples for the 90% range
STAKE_SEED = 20261213
STAKE_MIN_STARS = 0.5         # Fix first and Must match: a complaint goes with at least this many fewer stars
GAP_MIN_SHARE = 0.33          # Fix first: repeat complaints at this share of the read shops (2 of 6) or more
SENSITIVITY_STEP = 0.1        # each threshold is moved by this much to see which themes would change group


def snapshot() -> dict:
    """The stars-at-stake settings as the signals record them."""
    return {"min_mentions": STAKE_MIN_MENTIONS, "ridge": STAKE_RIDGE, "bootstrap_resamples": STAKE_BOOTSTRAP,
            "seed": STAKE_SEED, "stake_min_stars": STAKE_MIN_STARS, "gap_min_share": GAP_MIN_SHARE,
            "sensitivity_step": SENSITIVITY_STEP}
