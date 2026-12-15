"""The report contract: build_report_view(run) -> ReportView, everything the screens show, in plain words.

Input is a saved run or a public sample. A raw run is first passed through tools/make_sample.build, so a
ReportView only ever carries the excerpts the sample policy allows (3 per rival, 25 words, source and month).
No network, no model calls: counts and proofs come from the run, words come from Python templates, and a
"plain" block (run["plain"], or the plain= argument) replaces the template words when there is one.

Copy rules (copy_problems checks them): no marketing jargon outside for_marketers, sentences under 20 words,
every headline number has a reference point, alerts never mention people, staff or hygiene, customer-facing
copy never names a rival, and every shop shows what people love before what they complain about.

Fair evidence: market numbers are balanced (each shop's last 12 or 24 months, every read shop counted
equally) and come from the signals stage (analyze.py). Every market-level claim carries how sure we are
(n, shops agreeing, Strong / Fair / Thin) and shares carry a 90% range; raw totals are kept and marked raw.

Stars at stake: for each topic, how many stars a complaint goes with (all reviews read, each shop compared
with itself), set against how many read shops draw repeat complaints: Win here, Must match, Low stakes.

Busy hours, shop features and new arrivals come from the places and licenses stages (enrich.py), each with
its source and the date it was fetched. Busyness is relative to each shop's own peak, never a visitor count,
and a feature Google does not list is shown as unknown, never as zero.

Money check (money.py): what one drink earns and how many drinks cover a month or one more late hour, from
inputs that each say where they come from. Rent has no default, so the daily figure asks for it instead of
guessing. It sits next to the busy-hours late check and the late-hours mentions as a bar to clear, not a forecast.

Numbers in a plain block are never typed by hand: they are named slots ("only {late_weeknight} of
{shops_in_area} shops") that slots() fills from the run, and plain_digit_problems() fails on any typed digit.

Schema: ReportView.model_json_schema() -> schema/report.schema.json (tools/export_report.py).
"""
from __future__ import annotations

import math
import os
import re
import statistics
import sys
from datetime import date, timedelta
from typing import Literal, Optional
from urllib.parse import quote_plus

from pydantic import BaseModel, ConfigDict, Field

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import analyze as engine  # noqa: E402  (pure Python: the same rules the signals were computed with)
import area as area_layer  # noqa: E402  (the City's neighborhood layer in data/: the outline the area was drawn from)
import facts as fact_book  # noqa: E402  (pure Python: every number the report can state, by name)
import money as ledger  # noqa: E402  (pure Python: the money check; "money" here is the dollar formatter)
import plays as calendar_book  # noqa: E402  (plain data: the calendar and how far ahead it looks)
import settings  # noqa: E402  (every tunable: the recent window)
DISCLAIMER = "Based on public reviews. A snapshot, not an endorsement or criticism."
MAX_SENTENCE_WORDS = 19
LATE_HOUR = "10 PM"
SMALL_SAMPLE = 10          # a rating built on fewer reviews than this is always called a small sample
ALERT_MIN_REVIEWS = 3      # a dip built on fewer recent reviews than this is a status, never an alert
STALE_NOTE = "The advice and captions were written before these numbers were recounted. They are due a refresh."
TREND_NOTE = "Trend articles are national or global, not Seattle data."
PRICE_TO_DO = "Check the menu boards at 2 or 3 nearby shops before you set your price."

Verdict = Literal["go", "go_with_twist", "no_go"]
Group = Literal["strong_popular", "loved_small", "busy_slipping", "struggling"]
Timing = Literal["do_first", "next", "later"]
Direction = Literal["up", "down"]
Level = Literal["strong", "fair", "thin"]
Status = Literal["unusual_dip", "possible_dip", "steady", "quiet"]
StakeCode = Literal["win_here", "must_match", "low_stakes"]
StakeShown = Literal["win_here", "must_match", "low_stakes", "no_clear_link"]
MoneyState = Literal["ok", "add_rent", "no_margin", "missing_inputs"]
MoneyOrigin = Literal["run", "law", "sources", "assumption", "yours"]


# ---------- the contract ----------

class Model(BaseModel):
    # every key is always present in the JSON (null when unknown), so the generated types have no optional keys
    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)


class SourceLink(Model):
    title: str
    url: str


class Excerpt(Model):
    """A short quote from a public review. Only excerpts already in the sample appear here."""
    rival: str
    text: str
    source: Literal["Google", "Yelp"]
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    sentiment: Optional[Literal["pro", "con", "wish"]] = None


class Range(Model):
    """A 90% range for a share, in "of every 100" units. For the proof drawer."""
    low: int
    high: int
    text: str = Field(description='Ready to show, e.g. "Likely between 13 and 27 of every 100."')


class Count(Model):
    """One number with its reference point, as a plain sentence and as values for a chart."""
    text: str
    value: float
    out_of: Optional[float] = None
    raw: bool = Field(default=False, description="True for a raw total: every review we read, no window, no equal weighting.")
    range: Optional[Range] = Field(default=None, description="Only on shares of a sample.")


class HowSure(Model):
    """How much evidence stands behind a market-level claim."""
    level: Level = Field(description="strong: n >= 100 and 4+ shops agree, or a count of every shop. fair: n >= 30 or 3 shops agree. thin: less.")
    label: str = Field(description='"Strong", "Fair" or "Thin".')
    n: int = Field(description="How many reviews, comments, shops or menus the claim rests on.")
    unit: Literal["reviews", "comments", "shops", "menus"]
    shops_agreeing: Optional[int] = Field(description="Null when the run does not record which shops.")
    shops_total: Optional[int]
    counted_all: bool = Field(description="True when the claim counts every shop in the area: nothing is sampled, so no range.")
    caveat: Optional[str] = Field(description='What a full count can still get wrong, e.g. "Hours are as listed on Google Maps."')
    sentence: str
    basis: str = Field(description='What the level grades, beside a chip that already shows the level: "Based on a count of all 20 shops."')


def based_on(sentence: str) -> str:
    """ "Fair evidence: 51 complaints about taste at 6 shops." -> "Based on 51 complaints about taste at 6 shops." """
    return "Based on " + sentence.split(": ", 1)[1] if ": " in sentence else sentence


class Proof(Model):
    """What a claim rests on. With no excerpt, the counts and source links carry it."""
    summary: str = Field(description='Where the claim comes from, e.g. "From 136 reviews at 6 shops, each shop counted equally."')
    how_sure: Optional[HowSure] = Field(description="Null for dated facts from a public source, such as a calendar.")
    counts: list[Count]
    excerpts: list[Excerpt] = Field(max_length=1)
    sources: list[SourceLink]


class Reason(Model):
    headline: str
    number_phrase: str = Field(description='A number with a comparison, e.g. "only 3 of 20 shops".')
    meaning: str
    proof: Proof
    stance: Optional[Literal["commit", "test"]] = Field(
        description="The stance of the verdict clause this reason supports (they share a fact), so the card can lead "
                    "with it. Null when the words are Python's templates, which have no clauses.")
    stance_label: Optional[str] = Field(description='"Do this" or "Test this first". Null with stance.')


class RecipeStep(Model):
    title: str
    why: Optional[str] = Field(description="One sentence with one number that the three reasons do not already give. "
                                           "Null when the step's own line would only repeat a reason.")
    how_to_measure: str
    timing: Timing
    kind: Literal["playbook", "claude_idea"]
    hunch_id: Optional[str] = Field(description="The tested hunch this step rests on (an id in hunches). Null when it rests on none.")
    proof: Proof


class WatchOut(Model):
    headline: str
    sentence: str = Field(description="Plain words, with a number.")
    proof: Proof


class LatLon(Model):
    lat: float
    lon: float


class RivalPrice(Model):
    name: str
    price: float
    item: str
    from_delivery_app: bool
    compared: bool = Field(default=True, description="False for another size or another drink: shown, but left out of the typical price.")
    note: Optional[str] = None
    source: SourceLink


class PriceTip(Model):
    sentence: str
    item: str
    our_price: float
    typical_price: float
    how_sure: Optional[HowSure]
    caveat: Optional[str] = None
    to_do: str
    rival_prices: list[RivalPrice]


class RivalGroup(Model):
    group: Group
    label: str
    meaning: str
    count: int


class Fluke(Model):
    """Is a shop's last-30-day dip more than chance? Ratings drawn at random from its older reviews."""
    recent_reviews: int
    recent_stars: float
    earlier_reviews: int
    earlier_stars: Optional[float]
    compared_with: Optional[str] = Field(description='The history the last 30 days are tested against, like with like, e.g. "all 1,201 of its Google ratings".')
    odds: Optional[float] = Field(description="Share of 10,000 random draws that average as low as the last 30 days.")
    one_in: Optional[int] = Field(description="Round(1 / odds). The sentence says 'less than 1 time in 100' when odds are under 0.01.")
    sentence: Optional[str]


class ReviewWindow(Model):
    """Which of a shop's reviews count toward the market numbers, and where they come from."""
    months: int = Field(description="12, or 24 when the shop has fewer than 15 text reviews in 12 months.")
    reviews: int
    google: int
    yelp: int
    text: str


class NearbyShop(Model):
    """Listed by the search but outside the area's edge: shown for reference, left out of every market number."""
    id: str
    name: str
    stars: Optional[float]
    reviews: Optional[int]
    lat: Optional[float]
    lon: Optional[float]
    distance_miles: Optional[float]
    distance_text: Optional[str]
    edge_miles: Optional[float] = Field(default=None, description="How far past the neighborhood's edge it sits.")
    edge_text: Optional[str] = None
    links: list[SourceLink]


class Rival(Model):
    id: str
    group: Optional[Group]
    name: str
    stars: Optional[float]
    adjusted_stars: Optional[float] = Field(description="The Google rating adjusted for how many reviews it has: pulled toward the area "
                                                        "average with the weight of 20 reviews. Groups use this; it is shown in "
                                                        "the proof drawer, never in place of the Google rating.")
    reviews: Optional[int] = Field(description="Number of Google reviews.")
    price: Optional[str] = Field(description="Null when no price was found.")
    open_late: Optional[bool] = Field(description="Open past 10 PM at least one night a week.")
    hours_text: Optional[str] = Field(description='Ready to show: "Open past 10 PM" or "Closes by 10 PM". Null when hours are not posted.')
    lat: Optional[float]
    lon: Optional[float]
    distance_miles: Optional[float] = Field(description="Straight-line miles from the area's center.")
    distance_text: Optional[str] = Field(description='Ready to show, e.g. "0.3 mi away".')
    depth: Literal["read", "map_only"] = Field(description="read: we read its reviews. map_only: listed, not read.")
    reviews_read: int = Field(description="Reviews we read for this shop. 0 when depth is map_only.")
    window: Optional[ReviewWindow] = Field(description="Null when depth is map_only.")
    loves: list[str] = Field(description="Shown before complaints, always.")
    complaints: list[str]
    status: Optional[Status] = Field(description="Null when depth is map_only.")
    status_label: Optional[str] = Field(description='"Unusual dip", "Possible dip", "Steady" or "Quiet".')
    status_plain: str
    fluke: Optional[Fluke] = Field(description="Null when the shop has no reviews in the last 30 days.")
    excerpts: list[Excerpt] = Field(max_length=3)
    links: list[SourceLink]


class TopicLine(Model):
    sentence: str
    shops_with_it: int
    shops_total: int
    proof: Proof


class Wish(Model):
    wish: str
    count: int = Field(description="How many reviews ask for it.")
    how_sure: HowSure
    excerpt: Optional[Excerpt]


class WhoComes(Model):
    who: str
    per_100: int = Field(description="Of every 100 reviews at a typical shop, how many name this group (shops counted equally).")
    range: Optional[Range]
    how_sure: Optional[HowSure]
    mentions: int = Field(description="Reviews naming the group, inside the review window.")
    reviews_counted: int
    raw_mentions: int = Field(description="Raw: in every review we read.")
    raw_reviews: int
    sentence: str


class Customers(Model):
    reviews_read: int = Field(description="Raw: every review we read.")
    reviews_counted: int = Field(description="Reviews inside each shop's 12 or 24 month window. Market numbers use these.")
    shops_read: int
    shops_total: int
    complaints: list[TopicLine]
    loves: list[TopicLine]
    wishes: list[Wish] = Field(description="Asked for in 2 or more reviews. Single-review wishes are in proof.single_review_wishes.")
    who_comes: list[WhoComes]


class CalendarItem(Model):
    date: str
    what: str
    effect: Direction = Field(description="up: likely helps sales. down: likely hurts sales or margins.")
    source: SourceLink


class Alert(Model):
    rival: str
    trend: Direction
    status: Literal["unusual_dip"] = Field(description="Only an unusual dip raises an alert. A possible dip stays on the rival's card.")
    status_label: str
    recent_reviews: int = Field(description="Reviews behind this alert. Under 10, the sentence ends with 'a small sample'.")
    odds: float = Field(description="Chance that a dip this deep is a fluke.")
    one_in: Optional[int]
    sentence: str


class Caption(Model):
    title: str
    caption: str = Field(description="Ready-to-post copy. Never names a rival.")
    sign: str
    when: str


class ThisWeek(Model):
    label: str = Field(description='Names the week the data is from, e.g. "Week of Dec 12, 2026, from the sample".')
    date_range: str
    calendar_range: Optional[str] = Field(description='The true span of the calendar\'s events, first start to last end, '
                                                      'e.g. "Dec 12, 2026 to Jan 4, 2027". Null with no events.')
    calendar_days: int = Field(description="How many days ahead the calendar looks for dated events.")
    calendar: list[CalendarItem]
    alerts: list[Alert]
    captions: list[Caption]


class StarRange(Model):
    """A 90% range in stars, from 1,000 resamples of the reviews."""
    low: float
    high: float
    text: str


class StakeLine(Model):
    """One topic: what a complaint about it goes with in stars, and how many shops here draw repeat complaints."""
    topic: str
    group: StakeShown = Field(description="no_clear_link: the likely range of the loss reaches zero, so the topic is in no group.")
    sentence: str = Field(description='e.g. "A taste complaint goes with about 1.1 fewer stars."')
    stars_lost: float = Field(description="Stars a review with this complaint falls short by, next to the same shop's other reviews.")
    range: StarRange
    complaints: int = Field(description="Reviews with this complaint, out of all we read.")
    how_sure: HowSure
    shops_with_gap: int = Field(description="Read shops with repeat complaints on this topic, in the recent window.")
    shops_read: int
    gap_sentence: str
    praise_lift: Optional[float] = Field(description="Stars a review praising this topic sits above the rest. Null under 10 mentions.")
    praise_range: Optional[StarRange]
    praise_sentence: Optional[str]
    close_call: Optional[str] = Field(description="Set when moving a threshold by 0.1 would change the group.")


class StakeGroup(Model):
    group: StakeCode
    label: str
    meaning: str
    topics: list[StakeLine]


class SupplyGap(Model):
    """Something few shops offer. Counted from listings, not from reviews."""
    headline: str
    sentence: str
    proof: Proof


class StarsAtStake(Model):
    """What costs stars: the three groups, the topics with too little data, and gaps in what shops offer."""
    summary: str
    caution: str
    range_note: str = Field(description="How to read a bar and its bracket, with how often the range holds.")
    groups: list[StakeGroup] = Field(description="Always three, in order: win_here, must_match, low_stakes.")
    no_clear_link: list[StakeLine] = Field(description="Topics that would be Win here or Must match by their estimate, but whose "
                                                       "likely range reaches zero. Shown on one muted line, in no group.")
    no_clear_link_label: str = Field(description='The name of the line, e.g. "No clear link to stars".')
    no_clear_link_sentence: Optional[str] = Field(description='e.g. "Waiting: reviews mention it, but it shows no clear link to stars."')
    not_enough_data: list[str] = Field(description="Topics with fewer than 10 complaints: no estimate.")
    not_enough_sentence: Optional[str]
    supply_gaps: list[SupplyGap]


class DataSource(Model):
    """Where a section's data came from, and when it was fetched."""
    name: str
    url: Optional[str]
    fetched_at: Optional[str] = Field(description="YYYY-MM-DD. Null when the run did not collect it.")


class BusyHour(Model):
    hour: int = Field(description="0 to 23.")
    label: str
    busyness: int = Field(description="0 to 100: the average of the shops' curves, each relative to its own weekly peak.")
    shops: int = Field(description="Shops open with data at this hour.")


class BusyDay(Model):
    day: str
    peak_label: Optional[str] = Field(description="The busiest hour among hours where at least half the shops with data are open.")
    hours: list[BusyHour]


class LateShop(Model):
    shop: str
    nights: int = Field(description="Nights a week it is open past 10 PM.")
    busyness: int = Field(description="Average from 9 PM to close, as a share of its own weekly peak (0 to 100).")
    sentence: str


class BusyHours(Model):
    """When the area's shops are busy. Relative to each shop's own peak, not visitor counts."""
    available: bool
    note: str
    summary: str
    shops_with_data: int
    shops_total: int
    days: list[BusyDay] = Field(description="Monday to Sunday: the market strip.")
    thin_under_shops: int = Field(description="An hour that rests on fewer shops than this is marked thin on the strip.")
    late_label: str = Field(description='The late check\'s row label, e.g. "After 9 PM".')
    late_sentence: Optional[str]
    late_shops: list[LateShop]
    sources: list[DataSource]


class FeatureCount(Model):
    feature: str
    shops: Optional[int] = Field(description="Null when Google's listings did not say: unknown, not zero.")
    shops_checked: int
    sentence: str


class Features(Model):
    """What shops offer, as their Google listings say. Unknown stays unknown."""
    available: bool = Field(description="False when no listing carried service, amenity or crowd details.")
    note: Optional[str]
    shops_checked: int
    shops_total: int
    counts: list[FeatureCount]
    open_late: FeatureCount
    study_friendly: FeatureCount = Field(description="Wi-Fi + dine-in + open past 10 PM.")
    sources: list[DataSource]


class NewArrival(Model):
    name: str = Field(description="Trade name as shown: title case when the license holds it in capitals, no company suffix.")
    name_on_license: str = Field(description="Trade name, as written on the license.")
    license_start: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    started: str = Field(description='Ready to show, e.g. "Jul 2026".')
    address: Optional[str]
    zip: Optional[str]
    on_maps: bool = Field(description="True when it matches a shop our map search listed (name and street number).")
    status_text: str
    matched_shop: Optional[str]


class NewArrivals(Model):
    """New business licenses for drink shops in the area's ZIP codes. Public records; trade names only."""
    available: bool
    summary: str
    note: str = Field(description="A chain's new location may not get a new license.")
    match_note: str
    since: Optional[str]
    zips: list[str]
    arrivals: list[NewArrival]
    sources: list[DataSource]


class MoneyRange(Model):
    low: float
    high: float
    text: str


class MoneyInput(Model):
    """One number the money check starts from. Every one can be changed; each says where its default comes from."""
    id: str
    label: str
    value: Optional[float] = Field(description="Null when there is no default: the owner's own number.")
    shown: str = Field(description='Ready to show, e.g. "$6.25" or "Your number".')
    unit: str
    source_url: Optional[str]
    editable: bool
    note: str
    origin: MoneyOrigin = Field(description="run: from this report; law: a legal minimum; sources: two sources that agree; "
                                            "assumption: ours, labeled; yours: no default.")
    hint: Optional[str] = Field(description="For a number with no default: where the owner finds it.")
    range: Optional[MoneyRange] = Field(description="What the two cited sources state, low to high.")
    sources: list[SourceLink]
    fetched_at: Optional[str]


class MoneyOutput(Model):
    id: str
    label: str
    value: Optional[float] = Field(description="Null unless state is ok.")
    shown: Optional[str]
    unit: str
    state: MoneyState = Field(description="add_rent: needs the owner's rent, so there is no number to show.")
    sentence: str


class PriceWhatIf(Model):
    price_change: float
    label: str
    drink_price: float
    margin_per_drink: float
    break_even_drinks_per_day: Optional[int]
    staff_only_drinks_per_day: Optional[int]
    late_hour_break_even_drinks: Optional[int]
    sentence: str


class LateEvidence(Model):
    """What sits next to the late-hour bar: evidence about late demand, never a sales forecast."""
    line: str = Field(description='Always "This is the bar to clear, not a forecast."')
    drinks_per_late_hour: Optional[int]
    bar_sentence: str
    busy_sentence: Optional[str] = Field(description="The busy-hours late check.")
    busy_note: Optional[str] = Field(description="Busyness is relative to each shop's own peak, not visitor counts.")
    mentions: Optional[int] = Field(description="Reviews we counted that mention opening hours or studying.")
    mentions_sentence: Optional[str]
    open_late_sentence: Optional[str]
    sources: list[DataSource]


class MoneyCheck(Model):
    """What one drink earns and how many drinks cover the costs, for the default inputs. A bar to clear, not a forecast.
    The screens recompute it with web/lib/money.ts when the owner changes an input."""
    available: bool = Field(description="False when a required input has no default in this run.")
    state: MoneyState
    summary: str
    line: str
    inputs: list[MoneyInput]
    outputs: list[MoneyOutput]
    what_if: list[PriceWhatIf] = Field(description="The same check at 50 cents less, the current price and 50 cents more.")
    late_evidence: LateEvidence
    notes: list[str]


class FactRef(Model):
    """A number the report states, by name, with how sure we are."""
    id: str
    text: str = Field(description='As it reads alone, a count with its total: "18 of every 100", "3 of 20".')
    meaning: str
    how_sure: Optional[Level]


class CheckArg(Model):
    name: str
    values: list[str]


class HunchCheck(Model):
    check: str = Field(description="Which check from the menu Python ran.")
    asked: str = Field(description="What the check answers, in words.")
    args: list[CheckArg] = Field(description="What it was asked about: days, hours, a theme, words to look for.")
    facts: list[FactRef]


class Hunch(Model):
    """A belief the plan leans on: Claude proposed it, Python ran the checks, Claude ruled on the results."""
    id: str
    hunch: str
    why_it_matters: str
    if_fails: str = Field(description='Starts "If this fails, the plan changes by".')
    verdict: Literal["holds", "mixed", "doesnt_hold"]
    verdict_label: str
    ruling: str = Field(description="One plain sentence; its numbers are the facts in cited.")
    cited: list[FactRef]
    checks: list[HunchCheck]


class CostLine(Model):
    step: str
    model: str = Field(description='The model in words, e.g. "Claude Opus 5.5".')
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: Optional[float]


class CostReceipt(Model):
    """What a run like this would cost at API list prices. An estimate of cost per run, never money spent."""
    available: bool
    label: str = Field(description='"Estimated cost per run at API prices, not counting thinking" (a sample, its tokens '
                                   'estimated or handed off), or "Cost of this run at API prices, thinking included" (a live '
                                   'run, from the token counts the API reported).')
    measured: bool = Field(default=False, description="True for a live run's own receipt: the API's token counts, thinking included.")
    note: str
    lines: list[CostLine]
    input_tokens: int
    output_tokens: int
    total_usd: Optional[float]


class HowItWorks(Model):
    steps: list[str]
    cost: CostReceipt


class VerdictClause(Model):
    """One part of the verdict. commit: the evidence carries it. test: try it first, the evidence is not settled."""
    text: str
    stance: Literal["commit", "test"]
    stance_label: str
    facts: list[FactRef]


class Geometry(Model):
    """A neighborhood's polygon, simplified. GeoJSON order: [longitude, latitude]."""
    type: Literal["MultiPolygon"]
    coordinates: list[list[list[list[float]]]]


class AreaView(Model):
    """How the area was drawn: the neighborhood's polygon with a small buffer, or a radius when there is no polygon."""
    kind: Literal["polygon", "radius"]
    name: str
    sentence: str
    buffer_miles: Optional[float]
    radius_miles: Optional[float]
    on_boundary_streets: list[str]
    source: Optional[SourceLink]
    source_date: Optional[str]
    outline: Optional[Geometry] = Field(description="The polygon the area was drawn from (before the buffer), for the map. "
                                                    "Null when the area is a radius.")


class MethodSection(Model):
    """The method notes on one subject, for the How it works screen."""
    id: str
    title: str
    notes: list[str]


class PageProof(Model):
    sources_by_section: dict[str, list[SourceLink]]
    single_review_wishes: list[Wish] = Field(description="Wishes only 1 review asks for: for the proof drawer, not the Customers list.")
    method_notes: list[str]
    method_sections: list[MethodSection] = Field(description="The same notes, each once, grouped by subject and in reading order.")
    snapshot_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    disclaimer: str


class FourP(Model):
    product: str
    price: str
    place: str
    promotion: str


class ErrcItem(Model):
    item: str
    evidence: Optional[str]
    excerpt: Optional[Excerpt]


class PlaybookRef(Model):
    play_id: int
    name: str
    lane: str
    fires_when: str
    condition_met: Optional[bool]
    evidence: Optional[str]
    kpi: Optional[str]
    used_in: list[Literal["recipe", "this_week"]]


class ForMarketers(Model):
    """The only place marketing terms are allowed."""
    trend_note: Optional[str] = Field(description="Shown wherever this block cites trend articles.")
    four_p: FourP
    errc: dict[Literal["eliminate", "reduce", "raise", "create"], list[ErrcItem]]
    playbook_refs: list[PlaybookRef]


class ReportView(Model):
    concept: str
    area: str
    question: str
    verdict: Verdict
    verdict_sentence: str
    verdict_clauses: list[VerdictClause] = Field(description="The verdict in parts, each with its facts and whether to commit or test.")
    confidence_level: Level = Field(description="How sure the verdict is, in the report's one vocabulary: the weakest "
                                                "evidence its clauses rest on, never above the plan's own confidence.")
    confidence_label: str = Field(description='"Strong", "Fair" or "Thin".')
    confidence_reason: str
    reasons: list[Reason] = Field(min_length=3, max_length=3)
    recipe: list[RecipeStep] = Field(min_length=3, max_length=5)
    watch_outs: list[WatchOut] = Field(min_length=2, max_length=3)
    price_tip: Optional[PriceTip]
    area_center: Optional[LatLon] = Field(description="Middle of all listed shops; distances are measured from here.")
    area_radius_miles: Optional[float] = Field(description="Only when the area is a radius: the fallback for a place with no polygon.")
    area_drawn: AreaView
    rival_groups: list[RivalGroup]
    rivals: list[Rival] = Field(description="Shops inside the area's edge. Market numbers count these.")
    recent_days: int = Field(description="How many days count as a shop's recent reviews: the window its status is tested on.")
    also_nearby: list[NearbyShop]
    customers: Customers
    stars_at_stake: StarsAtStake
    busy_hours: BusyHours
    features: Features
    new_arrivals: NewArrivals
    money_check: MoneyCheck
    hunches: list[Hunch] = Field(description="Beliefs the plan leans on, each tested against the data.")
    how_it_works: HowItWorks
    this_week: ThisWeek
    proof: PageProof
    for_marketers: ForMarketers


# ---------- plain words for the engine's labels ----------

SHORT = fact_book.SHORT
COMPLAINT = {"taste": "how the drinks taste", "sweetness control": "drinks that are too sweet",
             "toppings/texture": "toppings and texture", "price/value": "prices", "wait time": "long waits",
             "hours": "opening hours", "seating/space": "too little seating",
             "cups/straws/packaging": "cups and packaging", "music/vibe": "noise or atmosphere",
             "ordering/app": "ordering"}
LOVE = {"taste": "the taste of the drinks", "sweetness control": "choosing their own sweetness",
        "toppings/texture": "the toppings", "price/value": "good value", "wait time": "quick service",
        "hours": "the opening hours", "seating/space": "room to sit", "cups/straws/packaging": "the cups and packaging",
        "music/vibe": "the atmosphere", "staff/service": "friendly service", "cleanliness": "a clean shop",
        "ordering/app": "easy ordering"}
TWIST = {"theme:taste": "taste", "theme:sweetness control": "sweetness", "theme:seating/space": "seating",
         "theme:price/value": "price", "theme:wait time": "speed", "theme:toppings/texture": "fresh toppings",
         "theme:music/vibe": "atmosphere", "hours:late_night": "late hours", "menu:diet": "dairy-free options",
         "reply:owner_replies": "replying to reviews"}
WHO = {"regulars": "Regulars", "friends/groups": "Groups of friends", "studiers/remote workers": "People studying or working",
       "first-timers": "First-time visitors", "tourists/visitors": "Visitors from out of town", "students": "Students",
       "couples": "Couples", "families": "Families", "dairy-free/vegan": "People avoiding dairy",
       "health-conscious": "People watching sugar"}
GROUPS = {"Leaders": "strong_popular", "Hidden gems": "loved_small", "Vulnerable incumbents": "busy_slipping",
          "Strugglers": "struggling"}
GROUP_ORDER = ["strong_popular", "loved_small", "busy_slipping", "struggling"]
EFFECT = {"finals": "up", "quarter_start": "up", "holiday": "up", "event": "up", "break": "down", "rain": "down",
          "wage": "down", "tax": "down"}
# Named shops are never shown through complaints about people or hygiene.
SENSITIVE_THEMES = {"staff/service", "cleanliness"}
PLAY_ABOUT = {1: "hours:late_night", 6: "menu", 7: "theme:price/value", 8: "menu", 9: "reply:owner_replies",
              10: "theme:wait time"}
JARGON_SWAPS = [(r"\bKPIs?\b", "measure"), (r"\bquadrants?\b", "group"), (r"\bsegments\b", "customer groups"),
                (r"\bsegment\b", "customer group"), (r"\bwildcards?\b", "long shot"), (r"\bplaybooks?\b", "list of plays"),
                (r"\bopportunity scores?\b", "gap size"), (r"\bdeep sets?\b", "shops we read"), (r"\blog[- ]scale\b", "scale"),
                (r"\b4\s?Ps\b|\b4P\b", "marketing mix"), (r"\bERRC\b", "keep-or-cut list"),
                (r"\(n=(\d+)[^)]*\)", r"(\1 reviews)")]

BANNED = [("4P", r"\b4\s?p'?s?\b"), ("ERRC", r"\berrc\b"), ("KPI", r"\bkpis?\b"), ("quadrant", r"\bquadrants?\b"),
          ("segment", r"\bsegment\w*\b"), ("wildcard", r"\bwild[- ]?cards?\b"), ("playbook", r"\bplaybooks?\b"),
          ("opportunity score", r"\bopportunity scores?\b"), ("deep set", r"\bdeep[- ]sets?\b"),
          ("log scale", r"\blog[- ]scales?\b")]
REFERENCE_POINT = re.compile(r"\b(of|than|vs|versus|out of|typical|usual|every|in \d+|against|compared|under|over|below|above)\b", re.I)
PEOPLE_STAFF_HYGIENE = re.compile(
    r"\b(staff|employees?|workers?|cashiers?|baristas?|owners?|managers?|servers?|guys?|girls?|lady|ladies|man|men|woman|"
    r"women|he|she|him|his|her|rude|hygiene|clean\w*|dirty|filthy|sanitary|unsanitary|sick|hair|bugs?|roach\w*|mou?ld\w*|"
    r"rats?|pests?|health)\b", re.I)


def plain_words(text: str | None) -> str:
    """Engine or model text with marketing terms swapped for everyday ones (template path only)."""
    out = text or ""
    for rx, repl in JARGON_SWAPS:
        out = re.sub(rx, repl, out, flags=re.I)
    return out


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if s]


def shorten(text: str, limit: int = MAX_SENTENCE_WORDS) -> str:
    """First sentence, cut at a clause break if it runs long (template path only)."""
    first = (sentences(text) or [""])[0].split(";")[0].strip()
    words = first.split()
    if len(words) <= limit:
        return first
    cut = " ".join(words[:limit])
    comma = cut.rfind(",")
    return (cut[:comma] if comma > 20 else cut).rstrip(",:") + "."


def money(x: float) -> str:
    return f"${x:.2f}"


def half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def per_100(share: float | None) -> int:
    """A share as "of every 100", from the rounded share the signals carry."""
    return half_up((share or 0.0) * 100)


def as_range(r: dict | None) -> Range | None:
    if not r:
        return None
    low, high = per_100(r["low"]), per_100(r["high"])
    return Range(low=low, high=high, text=f"Likely between {low} and {high} of every 100.")


def sure(claim: dict | None) -> HowSure | None:
    """How sure we are about one of the signals' claims, in plain words."""
    if not claim:
        return None
    label, n, unit = claim["level"], int(claim["n"]), claim["n_unit"]
    k, total = claim.get("shops_agreeing"), claim.get("shops_total")
    # a menu page often leaves out milk swaps: an absence on a menu is not an absence in the shop (runs saved
    # before the claim carried this caveat get it here)
    note = claim.get("caveat") or (fact_book.MENU_CAVEAT_SENTENCE if claim.get("kind") == "menu" else None)
    if claim.get("census"):          # every shop in the area was counted: nothing sampled, so Strong and no range
        whole = (f"Strong evidence: a count of all {n} shops"     # a shop Google does not rate cannot be counted as well rated: say so
                 + (" that have a rating." if ((claim.get("raw") or {}).get("shops_in_area") or n) > n else "."))
        return HowSure(level="strong", label="Strong", n=n, unit=unit, shops_agreeing=k, shops_total=total, counted_all=True,
                       caveat=claim.get("caveat"), sentence=whole, basis=based_on(whole))
    if claim.get("kind") == "stars at stake":     # an effect, not a rate: name what it was estimated from, not who "agrees"
        short = SHORT.get(claim.get("label"), claim.get("label"))
        sentence = f"{label} evidence: {n} {'complaint' if n == 1 else 'complaints'} about {short} at {total} shops."
    elif unit in ("reviews", "comments"):
        sentence = f"{label} evidence: {n} {unit}, and {k} of {total} shops agree."
    elif unit == "shops":
        sentence = f"{label} evidence: a count of {n} shops, and {k} fit the claim."
    else:
        sentence = f"{label} evidence: {n} menus checked, and {k} fit the claim."
    return HowSure(level=label.lower(), label=label, n=n, unit=unit, shops_agreeing=k, shops_total=total, counted_all=False,
                   caveat=note, sentence=sentence, basis=based_on(sentence))


def sure_of_count(n: int) -> HowSure:
    """For a claim that is only a number of reviews (a wish): the run does not record which shops."""
    label = engine.how_sure(n, 0)
    sentence = f"{label} evidence: {n} {'review' if n == 1 else 'reviews'}."
    return HowSure(level=label.lower(), label=label, n=n, unit="reviews", shops_agreeing=None, shops_total=None,
                   counted_all=False, caveat=None, sentence=sentence, basis=based_on(sentence))


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def as_date(iso: str | None) -> date | None:
    try:
        return date.fromisoformat((iso or "")[:10])
    except ValueError:
        return None


def md(d: date) -> str:
    return f"{d:%b} {d.day}"


def date_span(start: date, end: date | None) -> str:
    if not end or end == start:
        return md(start)
    return f"{md(start)} to {end.day}" if (start.year, start.month) == (end.year, end.month) else f"{md(start)} to {md(end)}"


miles_between = engine.miles_between


def distance_text(miles: float | None) -> str | None:
    return None if miles is None else "under 0.1 mi away" if miles < 0.1 else f"{miles:.1f} mi away"


def pretty_dates(text: str) -> str:
    return re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", lambda m: md(date(int(m[1]), int(m[2]), int(m[3]))), text or "")


# ---------- facts from the run ----------

def as_sample(run: dict) -> dict:
    """A run in sample form. Raw runs are sanitized first, so no review text beyond the allowed excerpts gets in."""
    profs = ((run.get("stages") or {}).get("profiles") or {}).get("data") or []
    raw = any(isinstance(p, dict) and ("reviews" in p or "review_tags" in (p.get("analysis") or {})) for p in profs)
    if run.get("snapshot_date") and not raw:
        return run
    tools = os.path.join(ROOT, "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import make_sample
    return make_sample.build(run, run.get("as_of") or date.today().isoformat())


class Facts:
    def __init__(self, doc: dict, from_sample: bool = True):
        self.from_sample = from_sample
        stages = doc.get("stages") or {}
        st = {k: (v or {}).get("data") for k, v in stages.items()}
        self.doc = doc
        self.concept, self.area = doc.get("concept") or "", doc.get("area") or ""
        self.comp = st.get("competitors") or {}
        self.sig, self.an = st.get("signals") or {}, st.get("analysis") or {}
        self.plays = {p["id"]: p for p in st.get("plays") or [] if isinstance(p, dict) and "id" in p}
        self.moves = (st.get("moves") or {}).get("moves") or []
        self.strat = st.get("strategy") or {}
        # the area's edge: shops outside it are listed as nearby and stay out of every market number
        self.listed = self.comp.get("universe") or []
        self.universe = [p for p in self.listed if p.get("in_area", True)]
        self.nearby = [p for p in self.listed if not p.get("in_area", True)]
        inside = {p["name"] for p in self.universe}
        self.profs = [p for p in st.get("profiles") or [] if p["place"]["name"] in inside]
        self.place = {p["name"]: p for p in self.listed}
        self.prof = {p["place"]["name"]: p for p in self.profs}
        # raw: every review we read. counted: the ones inside each shop's window, which market numbers use.
        self.reviews_read = sum((p.get("analysis") or {}).get("reviews_analyzed") or 0 for p in self.profs)
        self.basis = self.sig.get("review_basis") or {}
        self.window = {w["name"]: w for w in self.basis.get("shops") or []}
        self.reviews_counted = self.basis.get("text_reviews") or self.reviews_read
        self.shops_read, self.shops_total, self.shops_listed = len(self.profs), len(self.universe), len(self.listed)
        self.themes = self.sig.get("theme_totals") or {}
        self.share = {c["theme"]: c for c in self.sig.get("complaint_share") or []}
        self.matrix = {r["theme"]: r.get("cells") or [] for r in self.sig.get("pain_matrix") or []}
        self.claims = {c["id"]: c for c in self.sig.get("claims") or []}
        self.segments = {x["segment"]: x for x in self.sig.get("segments") or []}
        self.at_stake = self.sig.get("stars_at_stake") or {}
        self.stake = {t["theme"]: t for t in self.at_stake.get("themes") or []}
        self.supply = {g["id"]: g for g in self.sig.get("supply_gaps") or []}
        self.priorities = engine.priorities(self.sig)        # Win here, then open supply gaps, then Must match
        self.watch = {r["name"]: r for r in self.sig.get("rival_watch") or []}
        self.stale = [k for k in ("analysis", "strategy", "moves") if (stages.get(k) or {}).get("stale")]
        self.today = as_date(doc.get("as_of")) or date.today()
        self.sentiment: dict = {}
        self.tagged = [(e.get("theme"), self.excerpt(e, p["place"]["name"]))
                       for p in self.profs for e in p.get("excerpts") or []]
        self.sentiment = {(e.rival, e.text): e.sentiment for _, e in self.tagged}

    # excerpts: only ever the ones the sample already holds
    def excerpt(self, e: dict | None, rival: str | None = None) -> Excerpt | None:
        if not e:
            return None
        name = e.get("rival") or rival
        return Excerpt(rival=name, text=e["text"], source=e["source"], month=e["month"],
                       sentiment=e.get("sentiment") or self.sentiment.get((name, e["text"])))

    def excerpt_for(self, theme: str, sentiment: str) -> Excerpt | None:
        """An excerpt that fits the topic. A complaint is never illustrated with a shop where that topic is
        mostly praised (and the reverse); shops where it is typical come first."""
        avoid, prefer = ("praised", "complained") if sentiment == "con" else ("complained", "praised")
        value = {c["competitor"]: c.get("value") for c in self.matrix.get(theme) or []}
        fits = [e for t, e in self.tagged if t == theme and e.sentiment == sentiment and value.get(e.rival) != avoid]
        fits.sort(key=lambda e: value.get(e.rival) != prefer)
        return fits[0] if fits else None

    # links
    def maps_link(self, name: str) -> SourceLink:
        p = self.place.get(name) or {}
        return SourceLink(title=f"{name} on Google Maps", url="https://www.google.com/maps/search/?api=1&query="
                          + quote_plus(f"{name} {p.get('address') or self.area}"))

    def review_links(self, name: str) -> list[SourceLink]:
        p = self.place.get(name) or {}
        out = [self.maps_link(name)]
        if p.get("yelp_link"):
            out.append(SourceLink(title=f"{name} on Yelp", url=p["yelp_link"]))
        return out

    def links_for(self, names: list[str], limit: int = 3) -> list[SourceLink]:
        return [l for n in names[:limit] for l in self.review_links(n)]

    def weeknights_late(self) -> tuple[int, int, list[str]]:
        per = (self.sig.get("hours_gap") or {}).get("per_day") or {}
        days = [per[d] for d in ("monday", "tuesday", "wednesday", "thursday") if d in per]
        if not days:
            return 0, 0, []
        typical = sorted(days, key=lambda d: d.get("past_10pm") or 0)[len(days) // 2]
        return typical.get("past_10pm") or 0, typical.get("shops_reporting") or 0, typical.get("past_10pm_names") or []

    def weekend_late(self) -> int:
        per = (self.sig.get("hours_gap") or {}).get("per_day") or {}
        return max(((per.get(d) or {}).get("past_10pm") or 0 for d in ("friday", "saturday")), default=0)

    def open_late_names(self) -> set[str]:
        per = (self.sig.get("hours_gap") or {}).get("per_day") or {}
        return {n for d in per.values() for n in d.get("past_10pm_names") or []}

    def center(self) -> tuple[float, float] | None:
        """Middle of the area: the median latitude and longitude of every listed shop."""
        saved = (self.sig.get("area") or {}).get("center")
        if saved:
            return saved["lat"], saved["lng"]
        pts = [(p["lat"], p["lng"]) for p in self.listed if p.get("lat") is not None and p.get("lng") is not None]
        if not pts:
            return None
        return statistics.median(a for a, _ in pts), statistics.median(b for _, b in pts)

    def miles(self, p: dict) -> float | None:
        if p.get("distance_miles") is not None:
            return round(p["distance_miles"], 1)
        center = self.center()
        if center and p.get("lat") is not None and p.get("lng") is not None:
            return round(miles_between(center, (p["lat"], p["lng"])), 1)
        return None

    def leaders(self) -> list[dict]:
        return sorted((p for p in self.universe if p.get("quadrant") == "Leaders"),
                      key=lambda p: -(p.get("review_count") or 0))

    def who(self) -> list[dict]:
        """Customer groups, biggest first: balanced share, counts inside the window, and the raw totals."""
        if self.segments:
            return sorted(self.segments.values(), key=lambda x: (-x["share"], -x["mentions"]))
        totals = self.sig.get("segment_totals") or {}      # a run scored before review windows: pooled counts only
        n = self.reviews_read or 1
        return [{"segment": g, "mentions": m, "share": round(m / n, 4), "n": self.reviews_read,
                 "raw": {"mentions": m, "text_reviews": self.reviews_read}}
                for g, m in sorted(totals.items(), key=lambda kv: -kv[1])]

    def event(self, event_id: str) -> dict | None:
        return next((e for e in self.sig.get("calendar_next_30d") or []
                     if e.get("id") == event_id and e.get("source_url") and as_date(e.get("start"))), None)

    def valid_about(self, about) -> bool:
        """Is this something the run can prove? (a topic, the hours gap, menus, replies, prices, who comes,
        how crowded the area is, a calendar event, or how much we read)"""
        if isinstance(about, list):
            return bool(about) and all(isinstance(a, str) and self.valid_about(a) for a in about)
        kind, _, key = about.partition(":")
        if kind in ("theme", "love"):
            return key in self.themes
        if kind == "calendar":
            return self.event(key) is not None
        return kind in ("hours", "menu", "reply", "price", "who", "crowd", "reading")

    def top_about(self) -> str:
        return self.priorities[0]["id"] if self.priorities else "reviews"

    def review_summary(self) -> str:
        if self.basis:
            return f"From {self.reviews_counted} reviews at {self.shops_read} shops, each shop counted equally."
        return f"From {self.reviews_read} reviews of {self.shops_read} shops."

    def raw_count(self, what: str, k: int, n: int) -> Count:
        """A pooled total over every review we read: kept for the proof drawer, always labeled raw."""
        return Count(text=f"Raw count, all {self.reviews_read} reviews we read: {k} of {n} {what}", value=k, out_of=n, raw=True)

    def evidence(self, about: str | list[str], excerpt: Excerpt | None = None) -> Proof:
        """Counts, how sure we are, source links and (when the sample has one) an excerpt for a topic, or
        for several topics that make one point together."""
        if isinstance(about, list):
            parts = [self.evidence(a) for a in about]
            counts, seen = [], set()
            for a, p in zip(about, parts):
                for c in p.counts[:1 if a.startswith("love:") else 2]:
                    if c.text not in seen:
                        seen.add(c.text)
                        counts.append(c)
            chosen = excerpt or next((p.excerpts[0] for p in parts if p.excerpts), None)
            weakest = max((p.how_sure for p in parts if p.how_sure), default=None,
                          key=lambda h: ("strong", "fair", "thin").index(h.level))   # a joint point is as sure as its weakest part
            return Proof(summary=parts[0].summary, how_sure=weakest, counts=counts, excerpts=[chosen] if chosen else [],
                         sources=unique([s for p in parts for s in p.sources])[:6])
        kind, _, key = about.partition(":")
        counts: list[Count] = []
        sources: list[SourceLink] = []
        summary, default, claim = self.review_summary(), None, self.claims.get(about)
        if kind in ("theme", "love") and key in self.themes:
            tt, sh, cells = self.themes[key], self.share.get(key) or {}, self.matrix.get(key) or []
            short, raw, n_shops = SHORT.get(key, key), tt.get("raw") or tt, tt.get("shops_with_data") or sh.get("shops_with_data")
            rng = as_range((claim or {}).get("range_90"))
            if kind == "theme":
                if tt.get("negative_share") is not None:
                    counts.append(Count(text=f"{per_100(tt['negative_share'])} of every 100 comments about {short} are complaints",
                                        value=per_100(tt["negative_share"]), out_of=100, range=rng))
                else:
                    counts.append(Count(text=f"{tt['neg']} of {tt['mentions']} comments about {short} are complaints",
                                        value=tt["neg"], out_of=tt["mentions"]))
                if n_shops:
                    counts.append(Count(text=f"A frequent complaint about {short} at {sh.get('shops_complaining') or 0} of {n_shops} shops",
                                        value=sh.get("shops_complaining") or 0, out_of=n_shops))
                if tt.get("complaint_rate") is not None:
                    counts.append(Count(text=f"{per_100(tt['complaint_rate'])} of every 100 reviews complain about {short}",
                                        value=per_100(tt["complaint_rate"]), out_of=100))
                cost = self.stake.get(key) or {}
                if cost.get("stars_lost") is not None and cost["stars_lost_range_90"]["low"] > 0:
                    counts.append(Count(text=stake_sentence(short, cost).rstrip("."), value=round(cost["stars_lost"], 1)))
                if "raw" in tt:
                    counts.append(self.raw_count(f"comments about {short} are complaints", raw["neg"], raw["mentions"]))
                ranked = sorted(cells, key=lambda c: -(c.get("neg") or 0))
                default = self.excerpt_for(key, "con")
            else:
                praised = tt.get("shops_praising")
                if praised is None:
                    praised = sum(1 for c in cells if c.get("value") == "praised")
                if tt.get("positive_share") is not None:
                    counts.append(Count(text=f"{per_100(tt['positive_share'])} of every 100 comments about {short} are positive",
                                        value=per_100(tt["positive_share"]), out_of=100, range=rng))
                else:
                    counts.append(Count(text=f"{tt['pos']} of {tt['mentions']} comments about {short} are positive",
                                        value=tt["pos"], out_of=tt["mentions"]))
                if n_shops:
                    counts.append(Count(text=f"Mostly praise for {short} at {praised} of {n_shops} shops",
                                        value=praised, out_of=n_shops))
                if "raw" in tt:
                    counts.append(self.raw_count(f"comments about {short} are positive", raw["pos"], raw["mentions"]))
                ranked = sorted(cells, key=lambda c: -(c.get("pos") or 0))
                default = self.excerpt_for(key, "pro")
            sources = self.links_for([c["competitor"] for c in ranked if (c.get("count") or 0) > 0])
            if key in SENSITIVE_THEMES:      # service and cleanliness are market-level: every shop we read, in no ranking
                sources = self.links_for([p["place"]["name"] for p in self.profs], limit=99)
        elif kind == "hours":
            k, n, names = self.weeknights_late()
            weekend = self.weekend_late()
            counts.append(Count(text=f"{k} of {n} shops are open past {LATE_HOUR} on weeknights", value=k, out_of=n))
            counts.append(Count(text=f"{weekend} of {n} shops are open past {LATE_HOUR} on Fridays or Saturdays",
                                value=weekend, out_of=n))
            demand = (self.supply.get("hours:late_night") or {}).get("mentions_per_100_reviews")
            if demand:
                counts.append(Count(text=f"{half_up(demand)} of every 100 reviews mention opening hours or studying",
                                    value=half_up(demand), out_of=100))
            sources = [self.maps_link(n) for n in names[:3]]
            summary = f"From the opening hours of {n} shops on Google Maps."
            claim = self.claims.get("hours:late_night")
        elif kind == "menu":
            menus = sum(1 for p in self.profs if p.get("menu"))
            for g in (self.an.get("menu_gaps") or [])[:3]:
                item = re.sub(r"\s*/\s*", " or ", (g.get("item_or_option") or "").strip()).lower()
                n = g.get("offered_by_count") or 0
                counts.append(Count(text=f"{n} of {menus} menus we checked {'offers' if n == 1 else 'offer'} {item}",
                                    value=n, out_of=menus))
            trends = self.comp.get("trends") or []
            sources = [SourceLink(**t) for t in trends[:3]]
            summary = f"From {menus} menus and {len(trends)} trend articles. {TREND_NOTE}"
            claim = self.claims.get("menu:diet")
        elif kind == "reply":
            rate, claim = self.sig.get("median_owner_reply_rate"), self.claims.get("reply:owner_replies")
            if rate is not None:
                counts.append(Count(text=f"The typical shop replies to {half_up(rate * 100)} of every 100 reviews",
                                    value=half_up(rate * 100), out_of=100))
            if claim:
                counts.append(Count(text=f"{claim['shops_agreeing']} of {claim['shops_total']} shops reply to fewer than half their reviews",
                                    value=claim["shops_agreeing"], out_of=claim["shops_total"]))
            sources = self.links_for([p["place"]["name"] for p in self.profs])
            if claim:
                summary = f"From {claim['n']} rated reviews at {claim['shops_total']} shops, inside each shop's review window."
        elif kind == "price":
            tip = price_tip(self, {})
            if tip:
                counts.append(Count(text=f"{money(tip.our_price)} against a typical {money(tip.typical_price)}",
                                    value=tip.our_price, out_of=tip.typical_price))
                sources = [r.source for r in tip.rival_prices[:3]]
                summary = f"From {len(tip.rival_prices)} menus with a posted price."
        elif kind == "who":
            rows = self.who()
            for x in rows[:3]:
                g = x["segment"]
                counts.append(Count(text=f"{WHO.get(g, cap(g))} are named in {per_100(x['share'])} of every 100 reviews",
                                    value=per_100(x["share"]), out_of=100,
                                    range=as_range((self.claims.get(f'who:{g}') or {}).get("range_90"))))
            if rows and self.basis:
                top = rows[0]
                counts.append(self.raw_count(f"name {WHO.get(top['segment'], top['segment']).lower()}",
                                             top["raw"]["mentions"], top["raw"]["text_reviews"]))
            claim = self.claims.get(f"who:{rows[0]['segment']}") if rows else None
            sources = self.links_for([p["place"]["name"] for p in self.profs])
            card = next((c for c in self.an.get("insight_cards") or []
                         if "who are the customers" in (c.get("question") or "").lower()), None)
            default = self.excerpt((card or {}).get("excerpt"))
        elif kind == "crowd":
            leaders = self.leaders()
            counts.append(Count(text=f"{len(leaders)} of {self.shops_total} shops are popular and well rated",
                                value=len(leaders), out_of=self.shops_total))
            stars, typical = self.sig.get("median_rating"), self.sig.get("median_review_count")
            if stars is not None and typical is not None:
                counts.append(Count(text=f"The typical shop has {stars} stars from {half_up(typical)} reviews", value=stars))
            sources = [self.maps_link(p["name"]) for p in leaders[:3]]
            summary = f"From {self.shops_total} shops on Google Maps and Yelp."
        elif kind == "calendar" and (ev := self.event(key)):
            start, end = as_date(ev["start"]), as_date(ev.get("end"))
            if end and end > start:
                days = (end - start).days + 1
                counts.append(Count(text=f"{ev['name']} runs {days} days, {date_span(start, end)}", value=days))
            ahead = (start - self.today).days
            if ahead > 0:
                counts.append(Count(text=f"{ev['name']}: {md(start)}, {ahead} days after this snapshot", value=ahead))
            sources = [SourceLink(title=ev["name"], url=ev["source_url"])]
            summary = "From the public source linked here."
        elif kind == "reading":
            counts.append(Count(text=f"We read reviews from {self.shops_read} of {self.shops_total} shops",
                                value=self.shops_read, out_of=self.shops_total))
            sources = self.links_for([p["place"]["name"] for p in self.profs])
        if not counts and about != self.top_about() and self.priorities:
            return self.evidence(self.top_about(), excerpt)
        if not counts:
            counts.append(Count(text=f"{self.reviews_read} reviews read, from {self.shops_read} of {self.shops_total} shops",
                                value=self.reviews_read))
            sources = self.links_for([p["place"]["name"] for p in self.profs])
        chosen = None if key in SENSITIVE_THEMES else (excerpt or default)    # service and cleanliness: market-level, no excerpt
        return Proof(summary=summary, how_sure=sure(claim), counts=counts, excerpts=[chosen] if chosen else [], sources=sources)


PLAIN_KEYS = {"about", "question", "verdict_sentence", "verdict_clauses", "confidence_words", "confidence_reason", "reasons", "recipe",
              "watch_outs", "price_tip", "rivals", "customers", "this_week", "method_notes"}


SLOT = re.compile(r"\{([a-z0-9_]+)\}")
# Keys of a plain block that point at something in the run. Their values are references, not copy.
REFERENCE_KEYS = {"about", "play", "index", "theme", "group", "shops", "timing", "fact_ids", "stance"}
LATER = ("this_week", "alerts")       # filled per rival, with that rival's own numbers


def fill(text: str, slots: dict[str, str], where: str = "plain block") -> str:
    """Replace every {slot} with its value from the run. A slot the run cannot fill is an error."""
    def value(m: re.Match) -> str:
        if m[1] not in slots:
            raise ValueError(f"{where}: no slot named {{{m[1]}}} in this run")
        return slots[m[1]]
    return SLOT.sub(value, text)


def plain_copy(plain: dict | None):
    """(path, text) for every line of hand-written copy in a plain block: values only, references skipped."""
    def walk(x, path):
        if isinstance(x, dict):
            for k, v in x.items():
                if k not in REFERENCE_KEYS:
                    yield from walk(v, f"{path}.{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                yield from walk(v, f"{path}[{i}]")
        elif isinstance(x, str):
            yield path, x
    yield from walk(plain or {}, "plain")


ASKS_FOR_A_LOCATION = fact_book.ASKS_FOR_A_LOCATION
HEDGES = re.compile(r"\b(may|might|could|can|some|many|often|likely|about|early|suggests?|hints?|appears?|seems?|"
                    r"small sample|so far|tends? to|roughly)\b", re.I)
ABSOLUTES = re.compile(r"\b(empties|everyone|everybody|nobody|no one|guarantee\w*|all students|will sell|will flock|certain to)\b", re.I)
GROUP_LABELS = re.compile(r"\b(win[- ]here|must[- ]match|low[- ]stakes)\b", re.I)
SERVICE_WORD = re.compile(r"\bservice\b", re.I)


def hinge_themes(f: Facts) -> set[str]:
    """Themes whose group would change if a threshold moved a little: copy leans on their stars, not the label."""
    return {t for t, row in f.stake.items() if ((row.get("sensitivity") or {}).get("changes"))}


TRIAL_WORDS = re.compile(r"\b(try|trial|test|tests|testing|pilot)\b", re.I)
# words that put a commitment itself in doubt ("test it first"), not ordinary caution ("an average drink may not stand out")
DOUBT_WORDS = re.compile(r"\b(test|trial|try|unproven|thin|thinly|small sample|before you commit|uncertain|unclear|not settled)\b", re.I)
PRICED_BELOW = re.compile(r"\b(under|below|beneath|less than|lower than|cheaper|undercuts?)\b", re.I)
VERDICT_LEAD = {"go": "Yes: ", "go_with_twist": "Yes, if you ", "no_go": "Not yet: "}
MAX_VERDICT_CLAUSES = 3               # the verdict stays punchy: what does not make the cut goes to the recipe
REPLY_ABOUT = "reply:owner_replies"
HABIT_ABOUTS = {REPLY_ABOUT}          # habits that would work anywhere: the recipe's business, never a verdict clause
STANCE_LABEL = {"commit": "Do this", "test": "Test this first"}


def verdict_code(f: Facts) -> str | None:
    raw = re.sub(r"[^a-z]+", " ", (f.strat.get("verdict") or "").lower()).strip()
    return {"go": "go", "go with a twist": "go_with_twist", "no go": "no_go"}.get(raw)


def verdict_from_clauses(code: str | None, clauses: list[dict]) -> str:
    """The verdict sentence, put together from its clauses: "Yes, if you a, b and c." """
    parts = [c["text"].strip().rstrip(".") for c in clauses if (c.get("text") or "").strip()]
    body = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + (", and " if len(parts) > 2 else " and ") + parts[-1]
    lead = VERDICT_LEAD.get(code, "")
    return (lead + body if lead else cap(body)) + "."


def reply_play(f: Facts) -> str | None:
    """The plan's play about replying to reviews, as the recipe names it ("9"), or None when the plan has none."""
    for p in f.strat.get("win_plays") or []:
        if p.get("play_id") is not None and PLAY_ABOUT.get(p["play_id"]) == REPLY_ABOUT:
            return str(p["play_id"])
    return None


def hunch_facts(f: Facts, hunch_id: str | None) -> set[str]:
    """Every fact a hunch rests on: the ones its ruling cites, the ones it names itself, and what its checks returned."""
    h = next((x for x in (fact_book.stage(f.doc, "hunches") or {}).get("hunches") or [] if x.get("id") == hunch_id), None)
    if h is None:
        return set()
    return (set(h.get("fact_ids") or []) | set(SLOT.findall(h.get("hunch") or ""))
            | {x["id"] for c in h.get("checks") or [] for x in c.get("facts") or [] if x.get("id")})


def test_only_facts(f: Facts, table: list[dict] | None = None) -> dict[str, str]:
    """{fact id: why} for facts a verdict may lean on only as a trial: evidence a hunch that did not hold leaned
    on, stars at stake whose range reaches zero, and the count behind a group that hinges on its threshold.
    Context facts (totals and denominators such as hours_shops) do not spread a hunch's doubt: only evidence does."""
    table = fact_table(f) if table is None else table
    by_id = fact_book.by_id(table)
    known, out = set(by_id), {}
    for h in (fact_book.stage(f.doc, "hunches") or {}).get("hunches") or []:
        if h.get("verdict") != "holds":
            ruling = "mixed" if h.get("verdict") == "mixed" else "did not hold"
            for fid in sorted(set(h.get("fact_ids") or []) | set(SLOT.findall(h.get("hunch") or ""))):
                if fid in known and fact_book.is_evidence(by_id[fid]):
                    out.setdefault(fid, f"hunch {h['id']} leans on it and was ruled {ruling}")
    for theme, row in f.stake.items():
        t, rng = slug(SHORT.get(theme, theme)), row.get("stars_lost_range_90") or {}
        if rng and rng.get("low") is not None and rng["low"] <= 0:
            for fid in (f"{t}_stars_lost", f"{t}_stars_lost_low", f"{t}_stars_lost_high"):
                if fid in known:
                    out[fid] = "its likely range reaches zero"
        if (row.get("sensitivity") or {}).get("changes") and f"{t}_complaint_shops" in known:
            out[f"{t}_complaint_shops"] = "its group hinges on this count: a small change of threshold moves it"
    return out


def gap_demand(table: list[dict], gap: dict, limits: dict[str, str] | None = None) -> list[str]:
    """The demand facts a commit clause could put beside a gap: they meet the bar for a verdict fact (Strong or
    Fair, and at least ten mentions when the fact counts reviews) and are not test-only."""
    return [x["id"] for x in table if fact_book.demand_for(gap, x) and fact_book.meets_bar(x) and x["id"] not in (limits or {})]


def local_gaps(table: list[dict], limits: dict[str, str] | None = None) -> list[dict]:
    """Every local gap in the table with the demand facts that can back it, as the writer is shown them.
    demand_below_bar: demand about the same thing that is too small to commit on; it belongs in the recipe."""
    return [{"supply_fact": g["id"], "about": g.get("about"), "caveat": fact_book.caveat(g),
             "demand_facts": gap_demand(table, g, limits),
             "test_only_demand": [x["id"] for x in table if fact_book.demand_for(g, x) and fact_book.meets_bar(x) and x["id"] in (limits or {})],
             "demand_below_bar": [x["id"] for x in table if fact_book.demand_for(g, x) and not fact_book.meets_bar(x)
                                  and x.get("how_sure") in ("Strong", "Fair")]}
            for g in table if fact_book.is_gap(g)]


def idea_test(f: Facts) -> dict | None:
    """The trial behind Claude's own play, when that play is a time-boxed test of a hunch that did not hold."""
    play = next((p for p in f.strat.get("win_plays") or [] if p.get("original") or p.get("play_id") is None), None)
    return (play or {}).get("test") or None


def plain_rule_problems(plain: dict | None, f: Facts, table: list[dict] | None = None) -> list[str]:
    """Rules for an engine-written plain block that the view alone cannot check.
    Wording: nothing about people, staff or hygiene in a rival's lines (advice about the new shop's own staffing
    is fine); service never in a shop's lines; no rival named in customer-facing copy; thin facts only in a hedged
    watch-out; no absolutes about what the data does not measure; no group label for a theme whose group hinges
    on a threshold.
    Logic: one reason, one claim (its numbers share its proof's topic); verdict clauses commit only to what the
    evidence carries and read as a trial otherwise; every reason supports a clause; no watch-out doubts a
    commitment; a local gap (what shops here lack) commits only with a demand fact beside its supply fact, and is
    a test with supply evidence alone; the price tip follows the price rule; Claude's test play states its
    keep-or-stop number.
    Typed digits are plain_digit_problems; jargon and sentence length are copy_problems."""
    plain = plain or {}
    table = fact_table(f) if table is None else table
    by_id = fact_book.by_id(table)
    weak, out = fact_book.weak_ids(table), []
    names = [p["name"] for p in f.listed if p.get("name")]
    hinge = hinge_themes(f)
    hinge_words = {w.lower() for t in hinge for w in (t, SHORT.get(t, t))}
    for path, text in plain_copy(plain):
        inside = path.split(".")[1].split("[")[0] if "." in path else ""
        word = PEOPLE_STAFF_HYGIENE.search(text) if inside == "rivals" else None      # rivals only: never the new shop's own plans
        if word:
            out.append(f"{path}: a rival's lines never mention people, staff or hygiene ('{word.group()}')")
        if inside == "rivals" and SERVICE_WORD.search(text):
            out.append(f"{path}: service is never tied to a shop; it appears only as a market-level line")
        absolute = ABSOLUTES.search(text)
        if absolute:
            out.append(f"{path}: '{absolute.group()}' claims more than the data measures; hedge it (many, some, may)")
        label = GROUP_LABELS.search(text)
        if label and any(re.search(rf"\b{re.escape(w)}\b", text, re.I) for w in hinge_words):
            out.append(f"{path}: '{label.group()}' hinges on a threshold for this topic; lean on its stars at stake instead")
        thin = sorted(set(SLOT.findall(text)) & weak)
        if thin and inside != "watch_outs":
            out.append(f"{path}: {thin} are thin facts; only a hedged watch-out may use them")
        elif thin and not HEDGES.search(text):
            out.append(f"{path}: uses thin facts {thin} without a hedge (may, might, could, some, early sign)")
    for key, item in ((plain.get("this_week") or {}).get("captions") or {}).items():
        for field in ("title", "when"):
            for name in names:
                if re.search(rf"\b{re.escape(name)}\b", (item or {}).get(field) or "", re.I):
                    out.append(f"plain.this_week.captions.{key}.{field}: customer-facing copy names a rival ({name})")

    def slots_of(item: dict, fields: tuple[str, ...]) -> set[str]:
        return {m for k in fields for m in SLOT.findall(item.get(k) or "")}

    # one reason, one claim: the headline, the number and the proof are about the same fact
    reasons = plain.get("reasons") or []
    for i, r in enumerate(reasons):
        about = r.get("about")
        if not isinstance(about, str):
            out.append(f"plain.reasons[{i}]: one reason makes one claim; about must be a single key, not {about!r}")
            continue
        other = sorted(m for m in slots_of(r, ("headline", "number_phrase", "meaning"))
                       if m in by_id and by_id[m].get("about") not in (about, "reading"))
        if other:
            out.append(f"plain.reasons[{i}]: about is {about!r} but {other} belong to another topic "
                       f"({', '.join(sorted({str(by_id[m].get('about')) for m in other}))}); one reason, one claim")

    # the verdict, clause by clause
    clauses = plain.get("verdict_clauses")
    if clauses is not None:
        limits = test_only_facts(f, table)
        if not 1 <= len(clauses) <= MAX_VERDICT_CLAUSES:
            out.append(f"plain.verdict_clauses: needs 1 to {MAX_VERDICT_CLAUSES} clauses, has {len(clauses)}; keep the ones "
                       "the plan turns on and move the rest to the recipe")
        for i, c in enumerate(clauses):
            ids, where = list(c.get("fact_ids") or []), f"plain.verdict_clauses[{i}]"
            missing = [x for x in ids if x not in by_id]
            if missing or not ids:
                out.append(f"{where}: fact_ids must name facts that exist ({missing or 'none given'})")
            thin = sorted(set(ids) & weak)
            if thin:
                out.append(f"{where}: {thin} are thin facts; the verdict rests only on Strong or Fair facts")
            forced = {x: limits[x] for x in ids if x in limits}
            trial = bool(TRIAL_WORDS.search(c.get("text") or ""))
            if forced and c.get("stance") != "test":
                why = "; ".join(f"{k}: {v}" for k, v in sorted(forced.items()))
                out.append(f"{where}: must have stance test and read as a trial ({why})")
            if c.get("stance") == "test" and not trial:
                out.append(f"{where}: a test clause must read as a trial (try, test)")
            if c.get("stance") == "commit" and trial:
                out.append(f"{where}: a commit clause must not read as a trial; make it stance test or reword it")
        if plain.get("verdict_sentence") != verdict_from_clauses(verdict_code(f), clauses):
            out.append("plain.verdict_sentence: must be the clauses put together")
        cited = [set(c.get("fact_ids") or []) for c in clauses]
        for i, r in enumerate(reasons):                      # every reason supports a clause: they share a fact
            used = slots_of(r, ("headline", "number_phrase", "meaning"))
            if not any(used & ids for ids in cited):
                out.append(f"plain.reasons[{i}]: supports no verdict clause; it must share a fact id with one "
                           f"(it uses {sorted(used)})")
        commits = [(c, set(c.get("fact_ids") or [])) for c in clauses if c.get("stance") == "commit"]
        for i, w_out in enumerate(plain.get("watch_outs") or []):      # no watch-out doubts what the verdict commits to
            used = slots_of(w_out, ("headline", "sentence"))
            topics = {w_out.get("about")} | {by_id[m].get("about") for m in used if m in by_id}
            text = f"{w_out.get('headline') or ''} {w_out.get('sentence') or ''}"
            for c, ids in commits:
                same = used & ids or (topics & {by_id[x].get("about") for x in ids if x in by_id}) - {"reading", "crowd", None}
                if same and DOUBT_WORDS.search(text):
                    out.append(f"plain.watch_outs[{i}]: doubts what the verdict commits to (\"{c.get('text')}\"); "
                               "make that clause a test, or drop the doubt")

        # the verdict is about this area: one clause at least rests on a local fact, and no clause is only a habit
        cited_facts = [[by_id[x] for x in c.get("fact_ids") or [] if x in by_id] for c in clauses]
        if clauses and not any(fact_book.is_local(x) for facts_ in cited_facts for x in facts_):
            out.append("plain.verdict_clauses: no clause is specific to this area; at least one must rest on a local fact "
                       "(what shops here offer, lack or charge, who comes, the calendar), as a test if its evidence is mixed")
        for i, facts_ in enumerate(cited_facts):
            if facts_ and all(x.get("about") in HABIT_ABOUTS for x in facts_):
                out.append(f"plain.verdict_clauses[{i}]: a habit that would work anywhere belongs in the recipe, not the verdict "
                           f"(\"{clauses[i].get('text')}\")")
        # a local gap needs both sides: what shops here lack (supply) and a sign customers want it (demand).
        # With supply evidence only, nobody knows the gap is worth filling: the clause is a test.
        for i, facts_ in enumerate(cited_facts):
            open_gaps = [g for g in facts_ if fact_book.is_gap(g)
                         and not any(fact_book.demand_for(g, x) and fact_book.meets_bar(x) for x in facts_)]
            if open_gaps and clauses[i].get("stance") != "test":
                can_back = gap_demand(table, open_gaps[0], limits)
                small = sorted(x["id"] for g in open_gaps for x in facts_ if fact_book.demand_for(g, x))
                out.append(f"plain.verdict_clauses[{i}]: a local gap needs a supply fact and a demand fact that meets the bar "
                           f"(Strong or Fair, and at least {fact_book.settings.DEMAND_MIN_MENTIONS} mentions when it counts reviews); "
                           f"{sorted(g['id'] for g in open_gaps)} "
                           + (f"has only {small}, which is too small to commit on" if small else "is supply only")
                           + ". Add a demand fact (review mentions, wishes or busy hours"
                           + (f", such as {can_back[:6]}" if can_back else "; none here meets the bar and is free of doubt")
                           + "), make the clause a test, or move it to the recipe")
        # replying to reviews is a habit: when the plan has it, it is the first step of the recipe
        replies, steps = reply_play(f), plain.get("recipe") or []
        if replies and steps and str(steps[0].get("play")) != replies:
            out.append(f"plain.recipe: replying to reviews is a habit, not a verdict clause, so play {replies} must be the first step")

    # the price tip follows the price rule
    ours, typical = by_id.get("our_price"), by_id.get("typical_price")
    tip = plain.get("price_tip")
    if tip and ours and typical and ours["value"] >= typical["value"] - fact_book.settings.PRICE_STEP / 2 and PRICED_BELOW.search(tip):
        out.append("plain.price_tip: the price is at the typical level (rounded to the nearest 25 cents), not under it; say "
                   "\"about the typical\"")
    if tip and ours and "{our_price}" not in tip:
        out.append("plain.price_tip: must state {our_price}")

    # Claude's own play is backed by the hunch it rests on: its step names a fact from that hunch
    idea = next((p for p in f.strat.get("win_plays") or [] if p.get("original") or p.get("play_id") is None), None)
    idea_step = next((x for x in plain.get("recipe") or [] if x.get("play") == "idea"), None)
    if idea and idea.get("hunch_id") and idea_step is not None:
        rests_on = hunch_facts(f, idea["hunch_id"])
        if rests_on and not slots_of(idea_step, ("title", "why", "how_to_measure")) & rests_on:
            out.append(f"plain.recipe: the \"idea\" step rests on hunch {idea['hunch_id']} and must name at least one of its facts "
                       f"({sorted(rests_on)[:8]})")

    # Claude's own play, when it is a trial: the recipe step reads as one and states its keep-or-stop number
    trial_play = idea_test(f)
    if trial_play:
        step = next((x for x in plain.get("recipe") or [] if x.get("play") == "idea"), None)
        if step is None:
            out.append("plain.recipe: Claude's own play (\"idea\") is a trial and must be one of the steps")
        else:
            if not TRIAL_WORDS.search(f"{step.get('title') or ''} {step.get('why') or ''} {step.get('how_to_measure') or ''}"):
                out.append("plain.recipe: the \"idea\" step is a time-boxed trial and must read as one (try, test)")
            if not slots_of(step, ("how_to_measure",)) & set(trial_play.get("fact_ids") or []):
                out.append(f"plain.recipe: the \"idea\" step's how_to_measure must state its keep-or-stop number "
                           f"(one of {sorted(trial_play.get('fact_ids') or [])})")
    return out


def plain_problems(run: dict, plain: dict) -> list[str]:
    """Everything that must stop a plain block: it has to build, and the built report has to pass every copy
    check. The engine's write_plain stage sends these back to Claude; the export refuses to write with any."""
    doc = as_sample(run)
    f = Facts(doc, from_sample=doc is run)
    out = plain_digit_problems(plain) + plain_rule_problems(plain, f)
    try:
        view = build_report_view(doc, plain)
    except ValueError as e:
        return out + [str(e)]
    except Exception as e:  # noqa: BLE001  (pydantic: a list too short or long, a wrong value)
        return out + [f"the report does not build with this copy: {str(e)[:300]}"]
    for i, r in enumerate(view.reasons):          # a reason is only as sure as the weakest thing it points at
        if r.proof.how_sure and r.proof.how_sure.level == "thin":
            out.append(f"plain.reasons[{i}]: its proof is thin; a reason may rest only on Strong or Fair evidence "
                       "(pick about keys that are not thin)")
    return out + copy_problems(view) + ungrounded_numbers(view, doc)


def plain_digit_problems(plain: dict | None) -> list[str]:
    """Numbers in plain copy must be slots the run fills. Any digit typed by hand is a problem."""
    out = []
    for path, text in plain_copy(plain):
        typed = re.findall(r"\S*\d\S*", SLOT.sub("", text))
        if typed:
            out.append(f"{path}: number typed by hand ({', '.join(typed[:3])}); use a named slot from the run")
    return out


def check_facts(doc: dict) -> list[dict]:
    """Facts the hunch checks returned, saved with the hunches stage."""
    out, seen = [], set()
    for h in ((fact_book.stage(doc, "hunches") or {}).get("hunches") or []):
        for c in h.get("checks") or []:
            for x in c.get("facts") or []:
                if x.get("id") and x["id"] not in seen:
                    seen.add(x["id"])
                    out.append(x)
    return out


def fact_table(f: Facts) -> list[dict]:
    """Every number this report can state, by name: facts.build on the run, plus the facts the hunch checks returned."""
    return fact_book.build(f.doc, check_facts(f.doc))


def slots(f: Facts) -> dict[str, str]:
    """Every number a plain block may use, by name: {fact id: its text}. A share is a whole phrase,
    "18 of every 100", so the hundred is never typed by hand either."""
    return fact_book.slots(fact_table(f))


def alert_slots(row: dict) -> dict[str, str]:
    """A rival's own numbers, for its alert sentence."""
    fl = fluke(row)
    out = {"recent_reviews": row.get("last_30d_count"), "recent_stars": f"{row['last_30d_rating']:.1f}",
           "earlier_stars": f"{row['older_rating']:.1f}", "earlier_reviews": row.get("older_count"),
           "overall_stars": row.get("rating"), "one_in": row.get("fluke_one_in"), "against": against(row),
           "dip_odds": fl.sentence if fl else None}
    return {k: str(v) for k, v in out.items() if v is not None}


class Words:
    """The plain block, with its {slots} filled from the run. Template words are used wherever it is silent."""

    def __init__(self, plain: dict | None, numbers: dict[str, str] | None = None):
        unknown = set(plain or {}) - PLAIN_KEYS
        if unknown:
            raise ValueError(f"plain block: unknown keys {sorted(unknown)}")
        self.slots = numbers or {}
        self.raw = plain or {}             # the block as written, slots unfilled: which facts a line leans on

        def filled(x, path: tuple):
            if isinstance(x, dict):
                return {k: v if k in REFERENCE_KEYS else filled(v, path + (k,)) for k, v in x.items()}
            if isinstance(x, list):
                return [filled(v, path) for v in x]
            if isinstance(x, str) and path[:2] != LATER:
                return fill(x, self.slots, "plain block: " + ".".join(path))
            return x

        self.d = filled(plain or {}, ())

    def check_refs(self, f: "Facts", week: "ThisWeek") -> None:
        """A plain block may only speak about things this run holds: stale or mistyped keys are an error."""
        ids = {p["name"]: p.get("id") for p in f.listed}
        allowed = {
            ("rivals",): {ids[n] for n in f.prof},
            ("this_week", "calendar"): {e.get("id") for e in f.sig.get("calendar_next_30d") or [] if e.get("source_url")},
            ("this_week", "alerts"): {ids.get(a.rival) for a in week.alerts},
            ("this_week", "captions"): {str(m.get("play_id")) for m in f.moves},
        }
        for path, valid in allowed.items():
            extra = set(self.get(*path, default={})) - valid
            if extra:
                raise ValueError(f"plain block: {'.'.join(path)} has entries this run does not: {sorted(extra)}")

    def get(self, *path, default=None):
        cur = self.d
        for k in path:
            if isinstance(cur, dict) and k in cur:
                cur = cur[k]
            else:
                return default
        return default if cur in (None, "") else cur


# ---------- sections ----------

def verdict_block(f: Facts, w: Words) -> dict:
    raw = re.sub(r"[^a-z]+", " ", (f.strat.get("verdict") or "").lower()).strip()
    verdict = {"go": "go", "go with a twist": "go_with_twist", "no go": "no_go"}.get(raw)
    if verdict is None:
        raise ValueError(f"run has no usable verdict ({f.strat.get('verdict')!r}); a report needs a strategy stage")
    twists = [TWIST.get(o["id"]) or SHORT.get(o.get("label"), o.get("label")) for o in f.priorities[:2]]
    sentence = {"go": "Yes. The gaps here are clear and still open.",
                "go_with_twist": "Yes, if you compete on " + " and ".join(t for t in twists if t) + "."
                                 if any(twists) else "Yes, with a clear specialty.",
                "no_go": "Not yet. The shops here already cover what customers ask for."}[verdict]
    clauses = verdict_clauses(f, w)
    level = verdict_level(f, clauses)
    return {
        "question": w.get("question", default=f"Should I open a {f.concept} shop in {f.area}?"),
        "verdict": verdict,
        "verdict_sentence": w.get("verdict_sentence", default=sentence),
        "verdict_clauses": clauses,
        "confidence_level": level, "confidence_label": level.capitalize(),
        "confidence_reason": w.get("confidence_reason", default=f"We read {f.reviews_read} reviews from {f.shops_read} "
                                                                f"of the {f.shops_total} shops."),
    }


LEVEL_ORDER = ("thin", "fair", "strong")
PLAN_CONFIDENCE = {"high": "strong", "medium": "fair", "low": "thin"}


def verdict_level(f: Facts, clauses: list[VerdictClause]) -> str:
    """How sure the verdict is, in the same words as every other claim: the weakest evidence fact its clauses cite,
    and never above the plan's own confidence. Context facts (totals, denominators) do not count."""
    known = fact_book.by_id(fact_table(f))
    cited = [c.how_sure for clause in clauses for c in clause.facts
             if c.how_sure and (known.get(c.id) or {}).get("role") != "context"]
    plan = PLAN_CONFIDENCE.get((f.strat.get("confidence") or "").lower())
    levels = cited + ([plan] if plan else [])
    return min(levels, key=LEVEL_ORDER.index) if levels else "fair"


def verdict_clauses(f: Facts, w: Words) -> list[VerdictClause]:
    """The verdict's clauses with their facts. Empty when the words are Python's templates."""
    known = fact_book.by_id(fact_table(f))
    out = []
    for c in w.get("verdict_clauses", default=[]):
        stance = c.get("stance")
        if stance not in STANCE_LABEL:
            raise ValueError(f"plain block: a verdict clause's stance must be commit or test, not {stance!r}")
        missing = [x for x in c.get("fact_ids") or [] if x not in known]
        if missing:
            raise ValueError(f"plain block: verdict clause cites facts this run does not have: {missing}")
        out.append(VerdictClause(text=c.get("text") or "", stance=stance, stance_label=STANCE_LABEL[stance],
                                 facts=[fact_ref(known[x], known) for x in c.get("fact_ids") or []]))
    return out


def area_drawn(f: Facts) -> AreaView:
    a = f.sig.get("area") or {}
    src = a.get("source") or {}
    if a.get("kind") == "polygon":
        sentence = (f"The area is the City of Seattle's {a.get('name')} neighborhood, plus {a.get('buffer_miles'):g} mile "
                    "for shops on its boundary streets.")
    else:
        sentence = f"The area is every listed shop within {a.get('radius_miles') or engine.area_radius():g} mile of the middle of the shops."
    used = (a.get("features") or [{}])[0]
    return AreaView(kind="polygon" if a.get("kind") == "polygon" else "radius", name=a.get("name") or f.area, sentence=sentence,
                    buffer_miles=a.get("buffer_miles"), radius_miles=a.get("radius_miles"),
                    on_boundary_streets=a.get("on_boundary_streets") or [],
                    source=SourceLink(title=src["title"], url=src["url"]) if src.get("url") else None,
                    source_date=src.get("downloaded"),
                    outline=outline(used.get("name") or a.get("name"), used.get("type")) if a.get("kind") == "polygon" else None)


COORD_DECIMALS = 5      # about one metre: the layer in data/ is already simplified to about ten


def outline(name: str | None, kind: str | None = None) -> Optional[Geometry]:
    """The polygon of the neighborhood called name, from the trimmed City layer in data/ (the one analyze drew the
    area from). kind ("CRA" or "CNTR") picks that feature type. None when the layer has no such neighborhood."""
    shape = area_layer.shape(name, kind=kind)
    if not shape:
        return None
    return Geometry(type="MultiPolygon", coordinates=[[[[round(lng, COORD_DECIMALS), round(lat, COORD_DECIMALS)] for lat, lng in ring]
                                                       for ring in poly] for poly in shape["polygons"]])


def reason_words(f: Facts, about: str | list[str], proof: Proof) -> dict:
    kind, _, key = (about[0] if isinstance(about, list) else about).partition(":")
    first = proof.counts[0].text
    if kind == "who":
        top = (f.who() or [{"segment": ""}])[0]["segment"]
        loyal = top == "regulars"
        return {"headline": "Customers here come back" if loyal else f"{WHO.get(top, cap(top))} are the biggest group here",
                "number_phrase": first[:1].lower() + first[1:],
                "meaning": "A shop that earns loyalty has a steady base." if loyal else "Build the shop around them."}
    if kind == "theme":
        return {"headline": f"People complain about {COMPLAINT.get(key, key)}", "number_phrase": first,
                "meaning": f"A shop that gets {SHORT.get(key, key)} right gives people a reason to switch."}
    if kind == "hours":
        return {"headline": "Few shops stay open late", "number_phrase": "only " + first,
                "meaning": "Late evenings are open ground for a new shop."}
    if kind == "menu":
        return {"headline": "Menus here miss what people ask for", "number_phrase": first,
                "meaning": "A menu that covers it has little competition."}
    if kind == "reply":
        return {"headline": "Owners rarely reply to reviews", "number_phrase": first,
                "meaning": "Replying to every review is an easy way to stand out."}
    opp = next((o for o in f.priorities if o["id"] == about), {})
    return {"headline": cap(plain_words(opp.get("label") or "A gap in this market")), "number_phrase": first,
            "meaning": "This is a gap a new shop can fill."}


def reasons(f: Facts, w: Words) -> list[Reason]:
    gaps = {g.get("opportunity_id"): g for g in f.an.get("gaps") or []}
    written = w.get("reasons")
    # the yes (people here come back) and the twist (the two biggest gaps)
    ranked = [a for a in ([*gaps] + [o["id"] for o in f.priorities if o["id"] not in gaps]) if f.valid_about(a)]
    ranked.sort(key=lambda a: (f.claims.get(a) or {}).get("level") == "Thin")        # a reason rests on Strong or Fair proof when it can
    picks = written or [{"about": a} for a in (["who"] if f.who() else []) + ranked][:3]
    as_written = (getattr(w, "raw", {}).get("reasons") or []) if written else []
    clauses = (getattr(w, "raw", {}).get("verdict_clauses") or []) if written else []
    out = []
    for i, item in enumerate(picks):
        about = item["about"]
        if not f.valid_about(about):
            raise ValueError(f"plain block: reason about {about!r} is not something this run can prove")
        cited = next((gaps[a]["excerpt"] for a in (about if isinstance(about, list) else [about])
                      if (gaps.get(a) or {}).get("excerpt")), None)
        proof = stake_proof(f, about, as_written[i] if i < len(as_written) else item, f.evidence(about, f.excerpt(cited)))
        words = {**reason_words(f, about, proof), **{k: v for k, v in item.items() if k != "about" and v}}
        # the clause this reason supports: the first one that shares a fact with it (plain_rule_problems requires one)
        raw = as_written[i] if i < len(as_written) else {}
        used = {x for k in ("headline", "number_phrase", "meaning") for x in SLOT.findall(str(raw.get(k) or ""))}
        stance = next((c.get("stance") for c in clauses if used & set(c.get("fact_ids") or [])), None)
        stance = stance if stance in STANCE_LABEL else None
        out.append(Reason(proof=proof, stance=stance, stance_label=STANCE_LABEL.get(stance), **words))
    return out


def stake_proof(f: Facts, about, item: dict, proof: Proof) -> Proof:
    """When the words rest on a stars-at-stake fact (what a complaint costs), the proof's how-sure line is that
    fact's own: the complaints it was estimated from and the shops compared, not how many shops share the
    complaint. A complaint or praise rate keeps "shops agree"."""
    if not isinstance(about, str) or not about.startswith("theme:"):
        return proof
    key = about.partition(":")[2]
    used = {m for v in item.values() if isinstance(v, str) for m in SLOT.findall(v)}
    if not any(m.startswith(f"{slug(SHORT.get(key, key))}_stars_lost") for m in used):
        return proof
    own = sure(f.claims.get(f"stake:{key}"))
    return proof.model_copy(update={"how_sure": own}) if own else proof


def recipe(f: Facts, w: Words) -> tuple[list[RecipeStep], list]:
    """The steps, and the play ids they came from (for the marketers' references)."""
    plays = f.strat.get("win_plays") or []
    tested = {h.get("id") for h in (fact_book.stage(f.doc, "hunches") or {}).get("hunches") or []}
    is_idea = lambda p: bool(p.get("original")) or p.get("play_id") is None  # noqa: E731
    written = w.get("recipe")
    if written:
        picks = []
        for item, raw in zip(written, getattr(w, "raw", {}).get("recipe") or written):
            item = {**item, "_as_written": raw}
            ref = item.get("play")
            play = next((p for p in plays if (is_idea(p) if ref == "idea" else p.get("play_id") == ref)), None)
            if play is None:
                raise ValueError(f"plain block: recipe play {ref!r} is not in this run's plays")
            picks.append((play, item))
    else:
        chosen = plays[:5]
        idea = next((p for p in plays if is_idea(p)), None)
        if idea is not None and idea not in chosen:
            chosen = plays[:4] + [idea]
        picks = [(p, {}) for p in chosen]
    top_complaint = next((c["theme"] for c in f.sig.get("complaint_share") or []), None)
    # the facts the three reasons already give: a step's why that names only these adds nothing, so it is left out
    given = {s for r in (getattr(w, "raw", {}) or {}).get("reasons") or [] for s in SLOT.findall(r.get("number_phrase") or "")}
    out = []
    for i, (play, item) in enumerate(picks):
        pid = play.get("play_id")
        about = item.get("about") or PLAY_ABOUT.get(pid) or (
            f"theme:{top_complaint}" if pid == 4 and top_complaint else f.top_about())
        if item.get("about") and not f.valid_about(about):
            raise ValueError(f"plain block: recipe about {about!r} is not something this run can prove")
        proof = stake_proof(f, about, item.get("_as_written") or item, f.evidence(about, f.excerpt(play.get("excerpt"))))
        out.append(RecipeStep(
            title=item.get("title") or plain_words(play.get("play")),
            why=None if repeats_a_reason(item.get("_as_written"), given) else item.get("why") or proof.counts[0].text + ".",
            how_to_measure=item.get("how_to_measure") or cap(shorten(plain_words(play.get("kpi") or "Track weekly sales"))),
            timing=item.get("timing") or ("do_first" if i < 2 else "next" if i < 4 else "later"),
            kind="claude_idea" if is_idea(play) else "playbook",
            hunch_id=play.get("hunch_id") if play.get("hunch_id") in tested else None,
            proof=proof))
    return out, [play.get("play_id") for play, _ in picks]


def repeats_a_reason(written: dict | None, given: set[str]) -> bool:
    """True when a step's why, as written, names only facts a reason's number already gives."""
    named = set(SLOT.findall((written or {}).get("why") or ""))
    return bool(named) and named <= given


def watch_words(f: Facts, about: str) -> dict:
    kind, _, key = about.partition(":")
    if kind == "crowd":
        popular = len(f.leaders())
        return {"headline": "A crowded block",
                "sentence": f"{f.shops_total} shops sell {f.concept} here, and {popular} are popular and well rated."}
    if kind == "calendar" and (ev := f.event(key)):
        effect = cap(shorten(plain_words((ev.get("demand_effect") or "").replace(":", ",", 1)))).rstrip(".")
        return {"headline": plain_words(ev["name"]),
                "sentence": f"{date_span(as_date(ev['start']), as_date(ev.get('end')))}. {effect}."}
    return {"headline": "We read only part of the market",
            "sentence": f"Reviews come from {f.shops_read} of the {f.shops_total} shops."}


def watch_outs(f: Facts, w: Words) -> list[WatchOut]:
    """What could go wrong: how crowded the area is, then the calendar events that cut sales or raise costs."""
    written = w.get("watch_outs")
    if written:
        picks = written
    else:
        downs = sorted((e for e in f.sig.get("calendar_next_30d") or []
                        if f.event(e.get("id")) and EFFECT.get(e.get("kind")) == "down"), key=lambda e: e["start"])
        picks = [{"about": "crowd"}] + [{"about": f"calendar:{e['id']}"} for e in downs[:2]]
        if len(picks) < 2:
            picks.append({"about": "reading"})
    out = []
    for item in picks:
        about = item.get("about")
        if not isinstance(about, str) or not f.valid_about(about):
            raise ValueError(f"plain block: watch-out about {about!r} is not something this run can prove")
        words = {**watch_words(f, about), **{k: item[k] for k in ("headline", "sentence") if item.get(k)}}
        out.append(WatchOut(proof=f.evidence(about), **words))
    return out


def price_tip(f: Facts, w: Words | dict) -> PriceTip | None:
    rec, ladder = f.strat.get("recommended_price") or {}, f.sig.get("price_ladder") or {}
    ours, typical = rec.get("price"), ladder.get("median")
    listed = [e for e in ladder.get("entries") or [] if e.get("price") is not None and e.get("url")]
    entries = [e for e in listed if e.get("compared", True)]         # like for like: the same drink at a regular size
    if ours is None or typical is None or not entries:
        return None
    item = re.sub(r"^regular\s+", "", rec.get("item") or ladder.get("benchmark_item") or "drink")
    near = abs(ours - typical) <= fact_book.settings.PRICE_STEP / 2          # the typical price, rounded to the nearest 25 cents
    where = "at" if ours == typical else "about" if near else "just under" if ours < typical else "above"
    apps, left_out = sum(bool(e.get("likely_marked_up")) for e in entries), len(listed) - len(entries)
    sentence = f"Charge {money(ours)} for a {item}, {where} the typical {money(typical)} here."
    notes = {"small size": "A small size, so it is not compared.", "large size": "A large size, so it is not compared.",
             "a different drink": "A different drink, so it is not compared."}
    caveats = ([f"{apps} of the {len(entries)} prices compared {'comes' if apps == 1 else 'come'} from delivery apps, which often charge more."]
               if apps else []) + (
        [f"{left_out} more {'price is' if left_out == 1 else 'prices are'} for another size or drink and left out."] if left_out else [])
    return PriceTip(
        sentence=(w.get("price_tip") if isinstance(w, Words) else None) or sentence,
        item=item, our_price=ours, typical_price=typical, how_sure=sure(f.claims.get("price")),
        caveat=" ".join(caveats) or None,
        to_do=PRICE_TO_DO,
        rival_prices=[RivalPrice(name=e["name"], price=e["price"], item=e.get("item") or item,
                                 from_delivery_app=bool(e.get("likely_marked_up")), compared=e.get("compared", True),
                                 note=notes.get(e.get("not_compared")) or (
                                     "Delivery-app price, often higher than in the shop." if e.get("likely_marked_up") else None),
                                 source=SourceLink(title=f"{e['name']} menu ({e.get('price_source') or 'menu page'})", url=e["url"]))
                      for e in listed])


def rival_groups(f: Facts) -> list[RivalGroup]:
    stars, n = f.sig.get("median_shrunk_rating") or f.sig.get("median_rating"), f.sig.get("median_review_count")
    if stars is None or n is None:
        return []
    n = half_up(n)
    text = {
        "strong_popular": ("Popular and well rated", f"Rated {stars} or higher, with at least the typical {n} reviews."),
        "loved_small": ("Well rated, less known", f"Rated {stars} or higher, with fewer reviews than the typical {n}."),
        "busy_slipping": ("Well known, rated below typical", f"At least the typical {n} reviews, and rated under {stars}."),
        "struggling": ("Less known, rated below typical", f"Fewer reviews than the typical {n}, and rated under {stars}."),
    }
    counts = {g: sum(1 for p in f.universe if GROUPS.get(p.get("quadrant")) == g) for g in GROUP_ORDER}
    return [RivalGroup(group=g, label=text[g][0], meaning=text[g][1], count=counts[g]) for g in GROUP_ORDER]


STATUS = {"Unusual dip": "unusual_dip", "Possible dip": "possible_dip", "Steady": "steady", "Quiet": "quiet"}


def compared_with(baseline: dict | None) -> str | None:
    """The history a shop's last 30 days are tested against, source by source, in plain words."""
    parts = []
    for source, b in sorted((baseline or {}).items()):
        site = {"google": "Google", "yelp": "Yelp"}.get(source, source.title())
        if "rating summary" in (b.get("from") or "").lower():
            parts.append(f"all {b['n']:,} of its {site} ratings")
        else:
            parts.append(f"{b['n']} older {site} reviews")
    return " and ".join(parts) or None


def against(row: dict) -> str:
    """What the last 30 days are set against: "a usual 4.5" when the shop's whole rating history is known,
    "4.3 in earlier reviews" when only the older reviews we fetched are."""
    baseline = row.get("baseline") or {}
    whole = bool(baseline) and all("rating summary" in (b.get("from") or "").lower() for b in baseline.values())
    return f"a usual {row['older_rating']:.1f}" if whole else f"{row['older_rating']:.1f} in earlier reviews"


def fluke(row: dict | None) -> Fluke | None:
    """The odds that a shop's last 30 days are a fluke, in the words the report shows."""
    n = (row or {}).get("last_30d_count") or 0
    if not row or not n or row.get("last_30d_rating") is None:
        return None
    reviews = f"{n} review{'' if n == 1 else 's'}"
    recent, earlier, odds, one_in = row["last_30d_rating"], row.get("older_rating"), row.get("fluke_p"), row.get("fluke_one_in")
    if odds is None or earlier is None:
        sentence = None
    elif recent >= earlier:
        sentence = None                     # no dip, so no odds to state
    else:
        sentence = f"A dip this deep happens {engine.odds_words(odds, one_in)} by chance ({reviews})."
    return Fluke(recent_reviews=n, recent_stars=recent, earlier_reviews=row.get("older_count") or 0, earlier_stars=earlier,
                 compared_with=compared_with(row.get("baseline")), odds=odds, one_in=one_in, sentence=sentence)


def status_plain(row: dict | None) -> str:
    if not row:
        return "On the map only. We did not read its reviews."
    fl = fluke(row)
    if fl is None:
        return f"No new reviews in the last {settings.RECENT_DAYS} days."
    last = "Its last review is" if fl.recent_reviews == 1 else f"Its last {fl.recent_reviews} reviews average"
    if fl.earlier_stars is None or fl.odds is None:
        return f"{last} {fl.recent_stars:.1f} stars. Too few older reviews to compare."
    if fl.sentence is None:
        return f"No dip. {last} {fl.recent_stars:.1f} stars, against {against(row)}."
    tail = " That is a small sample." if fl.recent_reviews < SMALL_SAMPLE else ""
    return f"{last} {fl.recent_stars:.1f} stars, against {against(row)}. {fl.sentence}{tail}"


def review_window(f: Facts, name: str) -> ReviewWindow | None:
    win = f.window.get(name)
    if not win:
        return None
    by = win.get("by_source") or {}
    google, yelp = (by.get("google") or {}).get("text_reviews") or 0, (by.get("yelp") or {}).get("text_reviews") or 0
    mix = f"{google} from Google and {yelp} from Yelp" if google and yelp else "all from Google" if google else "all from Yelp"
    return ReviewWindow(months=win["window_months"], reviews=win["text_reviews"], google=google, yelp=yelp,
                        text=f"{win['text_reviews']} reviews from the last {win['window_months']} months, {mix}.")


def rivals(f: Facts, w: Words) -> list[Rival]:
    late, ladder = f.open_late_names(), {e["name"]: e for e in (f.sig.get("price_ladder") or {}).get("entries") or []}
    out = []
    for p in f.universe:
        name, prof = p["name"], f.prof.get(p["name"])
        an = (prof or {}).get("analysis") or {}
        loves = [LOVE.get(x["theme"], x["theme"]) for x in sorted(an.get("pros") or [], key=lambda x: -(x.get("count") or 0))
                 if x["theme"] not in SENSITIVE_THEMES][:3]         # service is never tied to a shop
        cons = [x for x in an.get("cons") or [] if (x.get("count") or 0) >= 2 and x["theme"] not in SENSITIVE_THEMES]
        # a shop's complaints line always names the topic of any complaint excerpt shown next to it
        shown = [e["theme"] for e in (prof or {}).get("excerpts") or [] if e.get("sentiment") == "con" and e.get("theme")]
        topics = [x["theme"] for x in sorted(cons, key=lambda x: -x["count"])[:2]]
        topics += [t for t in shown if t not in topics and t not in SENSITIVE_THEMES]
        complaints = [COMPLAINT.get(t, t) for t in topics]
        written = w.get("rivals", p.get("id"), "complaints")
        if written is not None and prof:
            known = {x["theme"] for x in an.get("cons") or []} - SENSITIVE_THEMES
            for item in written:
                if not isinstance(item, dict) or item.get("theme") not in known or not item.get("line"):
                    raise ValueError(f"plain block: {name}: each complaint needs a line and a theme this shop's reviews "
                                     f"complain about, never staff or cleanliness (got {item!r})")
            missing = set(shown) - {item["theme"] for item in written}
            if missing:
                raise ValueError(f"plain block: {name} shows a complaint excerpt about {sorted(missing)}; "
                                 "its complaints must name that topic")
            complaints = [item["line"] for item in written]
        here = (p["lat"], p["lng"]) if p.get("lat") is not None and p.get("lng") is not None else None
        miles = f.miles(p)
        entry = ladder.get(name)
        price = (f"{money(entry['price'])} ({'delivery app' if entry.get('likely_marked_up') else 'own menu'})" if entry
                 else f"{p['yelp_price']} on Yelp" if p.get("yelp_price") else None)
        excerpts = [f.excerpt(e, name) for e in (prof or {}).get("excerpts") or []]
        excerpts.sort(key=lambda e: e.sentiment != "pro")            # what people love comes first
        links = f.review_links(name) + ([SourceLink(title=f"{name} website", url=p["website"])] if p.get("website") else [])
        row = f.watch.get(name) if prof else None
        out.append(Rival(
            id=p.get("id") or name, group=GROUPS.get(p.get("quadrant")), name=name, stars=p.get("rating"),
            adjusted_stars=p.get("shrunk_rating"),
            reviews=p.get("review_count"), price=price,
            open_late=(name in late) if p.get("hours_week") else None,
            hours_text=(f"Open past {LATE_HOUR}" if name in late else f"Closes by {LATE_HOUR}") if p.get("hours_week") else None,
            lat=round(here[0], 6) if here else None, lon=round(here[1], 6) if here else None,
            distance_miles=miles, distance_text=distance_text(miles),
            depth="read" if prof else "map_only", reviews_read=an.get("reviews_analyzed") or 0,
            window=review_window(f, name) if prof else None,
            loves=w.get("rivals", p.get("id"), "loves", default=loves),
            complaints=complaints if prof else [],
            status=STATUS.get((row or {}).get("status")), status_label=(row or {}).get("status") if row else None,
            status_plain=w.get("rivals", p.get("id"), "status_plain", default=status_plain(row)),
            fluke=fluke(row), excerpts=excerpts, links=links))
    out.sort(key=lambda r: (GROUP_ORDER.index(r.group) if r.group else 9, -(r.reviews or 0)))
    return out


def also_nearby(f: Facts) -> list[NearbyShop]:
    """Shops the search listed that sit outside the area's edge, nearest first."""
    out = []
    past = {x["name"]: x.get("edge_miles") for x in (f.sig.get("area") or {}).get("also_nearby") or []}
    for p in f.nearby:
        here = (p["lat"], p["lng"]) if p.get("lat") is not None and p.get("lng") is not None else None
        miles, edge = f.miles(p), past.get(p["name"])
        out.append(NearbyShop(id=p.get("id") or p["name"], name=p["name"], stars=p.get("rating"), reviews=p.get("review_count"),
                              lat=round(here[0], 6) if here else None, lon=round(here[1], 6) if here else None,
                              distance_miles=miles, distance_text=distance_text(miles), edge_miles=edge,
                              edge_text=None if edge is None else f"{edge:.1f} mi past the neighborhood's edge",
                              links=f.review_links(p["name"])))
    return sorted(out, key=lambda r: r.distance_miles if r.distance_miles is not None else 1e9)


def customers(f: Facts, w: Words) -> Customers:
    def topic(kind: str, theme: str, sentence: str | None) -> TopicLine:
        proof = f.evidence(f"{kind}:{theme}")
        if kind == "theme":
            sh = f.share.get(theme) or {}
            k, n = sh.get("shops_complaining") or 0, sh.get("shops_with_data") or 0
            default = f"People complain about {COMPLAINT.get(theme, theme)} at {k} of {n} shops."
        else:
            cells = [c for c in f.matrix.get(theme) or [] if c.get("value") != "no data"]
            praised = (f.themes.get(theme) or {}).get("shops_praising")
            k, n = sum(c.get("value") == "praised" for c in cells) if praised is None else praised, len(cells)
            default = f"People praise {LOVE.get(theme, theme)} at {k} of {n} shops."
        return TopicLine(sentence=sentence or default, shops_with_it=k, shops_total=n, proof=proof)

    def listed(key: str, fallback: list[str]) -> list[tuple[str, str | None]]:
        written = w.get("customers", key)
        if not written:
            return [(t, None) for t in fallback]
        for item in written:
            if item["theme"] not in f.themes:
                raise ValueError(f"plain block: customers.{key} theme {item['theme']!r} is not in this run")
        return [(item["theme"], item.get("sentence")) for item in written]

    top_complaints = [c["theme"] for c in f.sig.get("complaint_share") or []
                      if (c.get("shops_complaining") or 0) >= 1 and c["theme"] not in SENSITIVE_THEMES][:5]
    top_loves = [t for t, v in sorted(f.themes.items(), key=lambda kv: -(kv[1].get("praise_rate") or kv[1].get("pos") or 0))
                 if v.get("pos")][:4]
    wishes_in = f.an.get("wishes") or []
    wishes = []
    # a wish for a shop somewhere else says nothing about what to offer here: it is not listed
    listed_wishes = [{"index": i} for i, x in enumerate(wishes_in) if not ASKS_FOR_A_LOCATION.search(x.get("wish") or "")]
    for item in w.get("customers", "wishes", default=listed_wishes):
        if "index" in item:           # a wish the run grouped across shops, with its count and excerpt
            if not isinstance(item["index"], int) or not 0 <= item["index"] < len(wishes_in):
                raise ValueError(f"plain block: customers.wishes index {item['index']!r} is not in this run")
            x = wishes_in[item["index"]]
            wishes.append(Wish(wish=item.get("wish") or plain_words(x.get("wish")), count=x.get("count") or 0,
                               how_sure=sure_of_count(x.get("count") or 0), excerpt=f.excerpt(x.get("excerpt"))))
        else:                         # single shops' wishes, counted one review each, shown without an excerpt
            ids = {p.get("id"): p["name"] for p in f.universe}
            n = 0
            for shop, asked in (item.get("shops") or {}).items():
                have = {x.get("wish") for x in ((f.prof.get(ids.get(shop)) or {}).get("analysis") or {}).get("wishes") or []}
                if not asked or set(asked) - have:
                    raise ValueError(f"plain block: customers.wishes: {shop} has no such wish in this run: {asked!r}")
                n += len(asked)
            if not n or not item.get("wish"):
                raise ValueError("plain block: customers.wishes entries need an index, or shops and a wish")
            wishes.append(Wish(wish=item["wish"], count=n, how_sure=sure_of_count(n), excerpt=None))
    who_written = {x["group"]: x for x in w.get("customers", "who_comes", default=[])}
    rows = {x["segment"]: x for x in f.who() if x["mentions"]}
    unknown = set(who_written) - set(rows)
    if unknown:
        raise ValueError(f"plain block: customers.who_comes groups not in this run: {sorted(unknown)}")
    who = []
    for g in list(who_written) or list(rows)[:5]:
        x, claim = rows[g], f.claims.get(f"who:{g}")
        label = who_written.get(g, {}).get("who") or WHO.get(g, cap(g))
        who.append(WhoComes(who=label, per_100=per_100(x["share"]), range=as_range((claim or {}).get("range_90")),
                            how_sure=sure(claim), mentions=x["mentions"], reviews_counted=x["n"],
                            raw_mentions=x["raw"]["mentions"], raw_reviews=x["raw"]["text_reviews"],
                            sentence=who_written.get(g, {}).get("sentence")
                            or f"{label} appear in {per_100(x['share'])} of every 100 reviews."))
    return Customers(
        reviews_read=f.reviews_read, reviews_counted=f.reviews_counted, shops_read=f.shops_read, shops_total=f.shops_total,
        complaints=[topic("theme", t, s) for t, s in listed("complaints", top_complaints)],
        loves=[topic("love", t, s) for t, s in listed("loves", top_loves)],
        wishes=wishes, who_comes=who)


STAKE_GROUPS = {"Win here": "win_here", "Must match": "must_match", "Low stakes": "low_stakes"}
NO_CLEAR_LINK = "No clear link to stars"
STAKE_TEXT = {
    "win_here": ("Win here", "A complaint here goes with a real loss of stars, and shops here draw repeat complaints."),
    "must_match": ("Must match", "A complaint here goes with a real loss of stars, but shops here mostly get it right."),
    "low_stakes": ("Low stakes", "Complaints here go with little or no loss of stars in these reviews."),
}


def a_or_an(word: str) -> str:
    return "An" if word[:1].lower() in "aeiou" else "A"


NO_CLEAR_EFFECT = "no clear effect"


def star_range(r: dict) -> StarRange:
    """A likely range in words. One that reaches zero says so: a minus sign in front of stars reads as a typo."""
    low, high = round(r["low"], 1), round(r["high"], 1)
    if high <= 0:
        text = f"{cap(NO_CLEAR_EFFECT)}."
    elif low <= 0:
        text = f"From {NO_CLEAR_EFFECT} up to {high:.1f} stars."
    else:
        text = f"Likely between {low:.1f} and {high:.1f} stars."
    return StarRange(low=r["low"], high=r["high"], text=text)


def no_link_sentence(topics: list[str]) -> Optional[str]:
    """ "Waiting: reviews mention it, but it shows no clear link to stars." """
    if not topics:
        return None
    names = topics[0] if len(topics) == 1 else f"{', '.join(topics[:-1])} and {topics[-1]}"
    it, shows = ("it", "it shows") if len(topics) == 1 else ("them", "they show")
    return f"{cap(names)}: reviews mention {it}, but {shows} no clear link to stars."


def stake_sentence(short: str, cost: dict) -> str:
    """The one plain line per topic. With a range that reaches zero, the honest line is that no link shows."""
    if cost["stars_lost_range_90"]["low"] <= 0:
        return f"{a_or_an(short)} {short} complaint shows no clear link to stars."
    return f"{a_or_an(short)} {short} complaint goes with about {cost['stars_lost']:.1f} fewer stars."


def stars_at_stake(f: Facts) -> StarsAtStake:
    """What costs stars: each topic's line, in its group; the topics we cannot estimate; and supply gaps."""
    groups: dict[str, list[StakeLine]] = {code: [] for code in STAKE_TEXT}
    not_enough = []
    for row in f.at_stake.get("themes") or []:
        short, code = SHORT.get(row["theme"], row["theme"]), STAKE_GROUPS.get(row["group"])
        if code is None or row.get("stars_lost") is None:
            not_enough.append(short)
            continue
        gap, changes = row["gap"], (row.get("sensitivity") or {}).get("changes") or {}
        k, n = gap["shops_with_repeat_complaints"], gap["shops_read"]
        lift, lift_range = row.get("praise_lift"), row.get("praise_lift_range_90")
        praise = None
        if lift is not None:
            praise = (f"Praise for {short} goes with about {lift:.1f} more stars." if lift_range["low"] > 0
                      else f"Praise for {short} shows no clear link to stars.")
        moves_to = sorted({STAKE_TEXT[STAKE_GROUPS[g]][0] for g in changes.values() if g in STAKE_GROUPS})
        # "a real loss of stars" cannot be said of a loss whose likely range reaches zero: such a topic is in no group
        if code != "low_stakes" and row["stars_lost_range_90"]["low"] <= 0:
            code, moves_to = "no_clear_link", []            # in no group, so no cut-off can move it to another
        groups.setdefault(code, []).append(StakeLine(
            topic=short, group=code, sentence=stake_sentence(short, row),
            stars_lost=row["stars_lost"], range=star_range(row["stars_lost_range_90"]), complaints=row["complaints"],
            how_sure=sure(f.claims.get(f"stake:{row['theme']}")) or sure_of_count(row["complaints"]),
            shops_with_gap=k, shops_read=n,
            gap_sentence=(f"{k} of the {n} shops we read {'draws' if k == 1 else 'draw'} repeat complaints about {short}." if k
                          else f"None of the {n} shops we read draws repeat complaints about {short}."),
            praise_lift=lift, praise_range=star_range(lift_range) if lift_range else None, praise_sentence=praise,
            close_call=f"A close call: a slightly different cut-off would make this {' or '.join(moves_to)}." if moves_to else None))
    need = (f.at_stake.get("settings") or {}).get("min_mentions")
    unclear = groups.pop("no_clear_link", [])
    gaps = []
    if "hours:late_night" in f.supply:
        g = f.supply["hours:late_night"]
        gaps.append(SupplyGap(headline="Few shops stay open late",
                              sentence=f"Only {g['shops_open']} of {g['shops']} shops are open past {LATE_HOUR} on weeknights.",
                              proof=f.evidence("hours:late_night")))
    return StarsAtStake(
        summary=(f"From all {f.at_stake.get('tagged_reviews', f.reviews_read)} reviews we read at {f.at_stake.get('shops', f.shops_read)} "
                 "shops, comparing each shop with itself."),
        caution="This shows what goes together in reviews. It does not prove that a fix adds stars.",
        range_note="The bar is the estimate. The bracket is its likely range, 9 times in 10.",
        groups=[StakeGroup(group=code, label=STAKE_TEXT[code][0], meaning=STAKE_TEXT[code][1], topics=groups[code])
                for code in STAKE_TEXT],
        no_clear_link=unclear,
        no_clear_link_label=NO_CLEAR_LINK,
        no_clear_link_sentence=no_link_sentence([x.topic for x in unclear]),
        not_enough_data=not_enough,
        not_enough_sentence=(f"Fewer than {need} complaints each, too few to estimate: {', '.join(not_enough)}."
                             if not_enough and need else None),
        supply_gaps=gaps)


FAIR_SHOPS = 3                                             # the how-sure rule: 3 shops agreeing is Fair, fewer is Thin
LATE_LABEL = f"After {engine.extras.LATE_FROM - 12} PM"     # the late check runs from 9 PM to close


DAY_NAMES = {"monday": "Monday", "tuesday": "Tuesday", "wednesday": "Wednesday", "thursday": "Thursday",
             "friday": "Friday", "saturday": "Saturday", "sunday": "Sunday"}
NOT_COLLECTED = "Not collected for this run."
FEATURE_WORDS = {   # id: (the topic when unknown, the verb phrase when counted)
    "wifi": ("Wi-Fi", "list Wi-Fi"), "dine_in": ("dine-in", "list dine-in"),
    "laptop": ("working on a laptop", "are listed as good for working on a laptop"),
    "college_students": ("college students in the crowd", "list college students in their crowd"),
    "late_night": ("late-night food or drinks", "list late-night food or drinks"),
    "delivery": ("delivery", "list delivery"),
}
LICENSE_URL = "https://data.seattle.gov/d/"


def busy_hours(f: Facts) -> BusyHours:
    """The market strip per weekday and the late check. Every figure is relative to a shop's own peak."""
    b = f.sig.get("busy_hours") or {}
    note = "Busyness is relative to each shop's own peak, not visitor counts."
    sources = [DataSource(name=b.get("source") or "Google popular times", url=None, fetched_at=b.get("fetched_at"))]
    with_data, total = b.get("shops_with_data") or 0, b.get("shops_in_area") or f.shops_total
    if not with_data:
        return BusyHours(available=False, note=note, shops_with_data=0, shops_total=total, days=[], late_sentence=None, late_shops=[],
                         thin_under_shops=FAIR_SHOPS, late_label=LATE_LABEL,
                         summary=NOT_COLLECTED if not b else f"Google showed busy hours for none of the {total} shops.",
                         sources=sources if b else [])
    days = []
    for day in engine.extras.DAYS:
        hours = [BusyHour(hour=x["hour"] % 24, label=x["label"], busyness=x["busyness"], shops=x["shops"])
                 for x in (b.get("market") or {}).get(day) or []]
        full = [h for h in hours if h.shops * 2 >= with_data]       # one early or late shop does not make a market peak
        peak = max(full, key=lambda h: h.busyness, default=None)
        days.append(BusyDay(day=DAY_NAMES[day], peak_label=peak.label if peak else None, hours=hours))
    late = (b.get("late_check") or {})
    late_shops = [LateShop(shop=x["name"], nights=x["nights"], busyness=x["average"],
                           sentence=f"{x['name']} runs at about {x['average']}% of its own peak from 9 PM to close.")
                  for x in late.get("shops") or []]
    return BusyHours(
        available=True, note=note, shops_with_data=with_data, shops_total=total, days=days,
        thin_under_shops=FAIR_SHOPS, late_label=LATE_LABEL,
        summary=f"Google shows busy hours for {with_data} of the {total} shops.",
        late_sentence=(f"From 9 PM to close, the {len(late_shops)} late shops with data run at about {late['average']}% of their own peak."
                       if late_shops and late.get("average") is not None else None),
        late_shops=late_shops, sources=sources)


def features(f: Facts) -> Features:
    """How many shops list each feature. When Google's listings carry no such details the counts are unknown."""
    x = f.sig.get("features") or {}
    total, checked = x.get("shops_in_area") or f.shops_total, x.get("shops_with_listings") or 0
    sources = [DataSource(name=x.get("source") or "Google Maps place details", url=None, fetched_at=x.get("fetched_at"))] if x else []

    def count(fid: str, label: str, n: int | None) -> FeatureCount:
        topic, listed = FEATURE_WORDS.get(fid, (label, f"list {label}"))
        sentence = (f"Unknown: Google's listings did not cover {topic}." if n is None
                    else f"{n} of {checked} shops {listed}.")
        return FeatureCount(feature=label, shops=n, shops_checked=checked, sentence=sentence)

    late = x.get("open_past_10pm") or {}
    late_n = late.get("shops") if x else len({n for n in f.open_late_names() if n in {p['name'] for p in f.universe}})
    study = (x.get("study_friendly") or {}).get("shops")
    return Features(
        available=bool(checked), note=x.get("note") if x else NOT_COLLECTED, shops_checked=checked, shops_total=total,
        counts=[count(row["id"], row["label"], row["shops"]) for row in x.get("features") or []],
        open_late=FeatureCount(feature="open past 10 PM", shops=late_n, shops_checked=total,
                               sentence=f"{late_n} of {total} shops are open past {LATE_HOUR} at least one night a week."),
        study_friendly=FeatureCount(
            feature="study-friendly", shops=study, shops_checked=checked,
            sentence=(f"{study} of {checked} shops have Wi-Fi, dine-in and hours past {LATE_HOUR}." if study is not None
                      else "Unknown: it needs Wi-Fi and dine-in details, which Google's listings did not give.")),
        sources=sources)


def new_arrivals(f: Facts) -> NewArrivals:
    """New business licenses for drink shops nearby: trade name, start date and address, matched to the map."""
    x = f.sig.get("new_arrivals") or {}
    match_note = "Not on Maps yet means Google Maps did not list it in our search for this kind of shop."
    note = x.get("note") or engine.extras.CHAIN_NOTE
    if not x:
        return NewArrivals(available=False, summary=NOT_COLLECTED, note=note, match_note=match_note, since=None, zips=[],
                           arrivals=[], sources=[])
    shown = engine.extras.shown_name
    rows = [NewArrival(name=shown(r["trade_name"]) or r["trade_name"], name_on_license=r["trade_name"],
                       license_start=r["license_start_date"], started=f"{as_date(r['license_start_date']):%b %Y}",
                       address=shown(r.get("street_address"), drop_suffix=False), zip=r.get("zip"),
                       on_maps=r["on_maps"], status_text="On Google Maps" if r["on_maps"] else "Not on Maps yet",
                       matched_shop=r.get("matched_shop")) for r in x.get("arrivals") or []]
    since, on = as_date(x.get("since")), sum(r.on_maps for r in rows)
    where = "ZIP " + " and ".join(x.get("zips") or []) if x.get("zips") else "this area"
    summary = (f"{len(rows)} new drink-shop licenses in {where} since {md(since)}, {since.year}. "
               f"{on} of them {'is' if on == 1 else 'are'} on our map." if rows and since
               else f"No new drink-shop licenses in {where} in the last 18 months.")
    return NewArrivals(available=True, summary=summary, note=note, match_note=match_note, since=x.get("since"),
                       zips=x.get("zips") or [], arrivals=rows,
                       sources=[DataSource(name=x.get("source") or "Seattle open data",
                                           url=LICENSE_URL + x["dataset"] if x.get("dataset") else None,
                                           fetched_at=x.get("fetched_at"))])


MONEY_OUTPUTS = [   # id, label, unit
    ("margin_per_drink", "What a drink leaves", "dollars"),
    ("labor_per_month", "Staff cost a month", "dollars_per_month"),
    ("fixed_per_month", "Rent and other fixed costs a month", "dollars_per_month"),
    ("break_even_drinks_per_day", "Drinks a day to cover your costs", "drinks_per_day"),
    ("staff_only_drinks_per_day", "Drinks a day to pay the staff alone", "drinks_per_day"),
    ("late_hour_break_even_drinks", "Drinks to pay for one more late hour", "drinks_per_hour"),
    ("late_night_break_even_drinks", "Extra drinks a night for the late hours", "drinks_per_night"),
    ("late_labor_per_month", "Staff cost of the late hours a month", "dollars_per_month"),
]
MONEY_STATE_WORDS = {"no_margin": "At this price a drink does not cover its own costs.",
                     "missing_inputs": "Fill in every number above to see this."}
MONEY_NOTES = [
    "The defaults are starting points. Replace them with your own numbers.",
    "Drinks are rounded up to the next whole drink.",
    "A month counts as one twelfth of a year.",
    "Staff cost covers opening hours only. Prep and closing time come on top.",
    "Card fees are a share of the price, so they move with it.",
]


def dollars(x: float) -> str:
    return f"${half_up(x):,}"


def plural(n: float, word: str) -> str:
    return f"{n:g} {word}" if n == 1 else f"{n:g} {word}s"


def money_shown(value: float | None, unit: str) -> str | None:
    if value is None:
        return None
    return {"dollars": money(value), "percent": f"{value:g}%", "dollars_per_hour": f"{money(value)} an hour",
            "dollars_per_month": f"{dollars(value)} a month", "people": plural(value, "person") if value == 1 else f"{value:g} people",
            "hours": plural(value, "hour"), "days": plural(value, "day"),
            "drinks_per_day": f"{value:g} a day", "drinks_per_hour": f"{value:g} an hour",
            "drinks_per_night": f"{value:g} a night"}.get(unit, f"{value:g}")


def money_inputs(f: Facts, tip: PriceTip | None) -> list[dict]:
    """The money check's inputs for this run: the price tip, the typical shop's posted hours, and the defaults."""
    return ledger.default_inputs(tip.our_price if tip else None, engine.extras.typical_week(f.universe))


def money_check(f: Facts, tip: PriceTip | None, busy: BusyHours) -> MoneyCheck:
    """The money check for the default inputs. Arithmetic is money.py's; this only puts it into sentences."""
    rows = money_inputs(f, tip)
    res, v = ledger.money_check(rows), ledger.values(rows)
    status = res["status"]

    def view_range(row: dict) -> MoneyRange | None:
        r = row.get("range")
        if not r:
            return None
        low, high = money_shown(r["low"], row["unit"]), money_shown(r["high"], row["unit"])
        return MoneyRange(low=r["low"], high=r["high"], text=f"The two sources give {low} to {high}.")

    inputs = [MoneyInput(id=r["id"], label=r["label"], value=r["value"], unit=r["unit"], source_url=r["source_url"],
                         shown=money_shown(r["value"], r["unit"]) or "Your number", editable=r["editable"],
                         note=r["note"] or "Your number.", origin=r["origin"], hint=r["hint"], range=view_range(r),
                         sources=[SourceLink(**x) for x in r["sources"]], fetched_at=r["fetched_at"]) for r in rows]

    staff, hours, late = v["staff_per_shift"], v["open_hours_per_day"], v["late_extra_hours_per_day"]
    words = {    # what each output says when it has a number
        "margin_per_drink": lambda x: f"A {money(v['drink_price'])} drink leaves about {money(x)} after ingredients, cup and card fees.",
        "labor_per_month": lambda x: f"Staff cost about {dollars(x)} a month, for {staff:g} on a shift over {plural(hours, 'hour')} a day.",
        "fixed_per_month": lambda x: f"Rent and other fixed costs come to {dollars(x)} a month.",
        "break_even_drinks_per_day": lambda x: f"You need about {x} drinks a day to cover staff, rent and other fixed costs.",
        "staff_only_drinks_per_day": lambda x: f"About {x} drinks a day pay for the staff alone. Rent comes on top.",
        "late_hour_break_even_drinks": lambda x: f"Each extra late hour needs about {x} drinks to pay for its staff.",
        "late_night_break_even_drinks": lambda x: f"Staying open {plural(late, 'more hour')} needs about {x} extra drinks a night.",
        "late_labor_per_month": lambda x: f"Those late hours add about {dollars(x)} a month in staff cost.",
    }
    needs_rent = {"fixed_per_month": "Add your rent to see your fixed costs.",
                  "break_even_drinks_per_day": "Add your rent to see how many drinks a day cover your costs."}
    outputs = []
    for oid, label, unit in MONEY_OUTPUTS:
        value = res.get(oid)
        if value is not None:
            state, sentence = "ok", words[oid](value)
        elif status == "missing_inputs" or (status == "ok" and oid.startswith("late_")):
            state, sentence = "missing_inputs", MONEY_STATE_WORDS["missing_inputs"]
        elif oid in needs_rent and v["rent_per_month"] is None:
            state, sentence = "add_rent", needs_rent[oid]
        elif status == "no_margin":
            state, sentence = "no_margin", MONEY_STATE_WORDS["no_margin"]
        else:
            state, sentence = "missing_inputs", MONEY_STATE_WORDS["missing_inputs"]
        outputs.append(MoneyOutput(id=oid, label=label, value=value, shown=money_shown(value, unit), unit=unit,
                                   state=state, sentence=sentence))
    by_id = {o.id: o for o in outputs}

    what_if = []
    for row in res["what_if"]:
        step, bar = row["price_change"], row["late_hour_break_even_drinks"]
        label = "Your price" if step == 0 else f"{half_up(abs(step) * 100)} cents {'less' if step < 0 else 'more'}"
        leaves = f"At {money(row['drink_price'])} a drink leaves {money(row['margin_per_drink'])}"
        sentence = (MONEY_STATE_WORDS["no_margin"] if bar is None
                    else f"{leaves}, so about {row['break_even_drinks_per_day']} drinks a day cover your costs."
                    if row["break_even_drinks_per_day"] is not None
                    else f"{leaves}. The staff alone need about {row['staff_only_drinks_per_day']} drinks a day.")
        what_if.append(PriceWhatIf(label=label, sentence=sentence, **row))

    gap = f.supply.get("hours:late_night") or {}
    mentions, rate = gap.get("mentions"), gap.get("mentions_per_100_reviews")
    evidence = LateEvidence(
        line=ledger.BAR_LINE, drinks_per_late_hour=res["late_hour_break_even_drinks"],
        bar_sentence=by_id["late_hour_break_even_drinks"].sentence,
        busy_sentence=busy.late_sentence, busy_note=busy.note if busy.late_sentence else None,
        mentions=mentions,
        mentions_sentence=(f"{mentions} reviews we counted mention opening hours or studying."
                           + (f" That is about {half_up(rate)} of every 100, each shop counted equally." if rate else "")
                           if mentions else None),
        open_late_sentence=(f"Only {gap['shops_open']} of {gap['shops']} shops are open past {LATE_HOUR} on weeknights."
                            if gap.get("shops") else None),
        sources=busy.sources if busy.late_sentence else [])

    margin = by_id["margin_per_drink"]
    daily = by_id["break_even_drinks_per_day"]
    summary = (MONEY_STATE_WORDS["missing_inputs"].replace("above ", "") if status == "missing_inputs"
               else f"{margin.sentence} {daily.sentence if status != 'no_margin' else MONEY_STATE_WORDS['no_margin']}")
    return MoneyCheck(available=status != "missing_inputs", state=status, summary=summary, line=ledger.BAR_LINE,
                      inputs=inputs, outputs=outputs, what_if=what_if, late_evidence=evidence, notes=MONEY_NOTES)


def this_week(f: Facts, w: Words) -> ThisWeek:
    calendar, span = [], []
    for ev in sorted((e for e in f.sig.get("calendar_next_30d") or [] if e.get("source_url") and as_date(e.get("start"))),
                     key=lambda e: e["start"]):
        span += [as_date(ev["start"]), as_date(ev.get("end")) or as_date(ev["start"])]
        default = f"{ev['name']}. {cap(shorten(plain_words((ev.get('demand_effect') or '').replace(':', ',', 1))))}."
        calendar.append(CalendarItem(
            date=date_span(as_date(ev["start"]), as_date(ev.get("end"))),
            what=w.get("this_week", "calendar", ev.get("id"), default=re.sub(r"\.\.$", ".", default)),
            effect=EFFECT.get(ev.get("kind"), "up"),
            source=SourceLink(title=ev["name"], url=ev["source_url"])))
    alerts = []
    for name, row in f.watch.items():
        fl, status = fluke(row), STATUS.get(row.get("status"))
        if status != "unusual_dip" or fl is None or fl.sentence is None or fl.recent_reviews < ALERT_MIN_REVIEWS:
            continue   # several shops are tested at once, so a possible dip somewhere is expected by chance: no alert
        default = (f"{name}'s last {fl.recent_reviews} reviews average {fl.recent_stars:.1f} stars, against "
                   f"{against(row)}. {fl.sentence}"
                   + (" That is a small sample." if fl.recent_reviews < SMALL_SAMPLE else ""))
        written = w.get("this_week", "alerts", (f.place.get(name) or {}).get("id"))
        alerts.append(Alert(rival=name, trend="down", status=status, status_label=row["status"],
                            recent_reviews=fl.recent_reviews, odds=fl.odds, one_in=fl.one_in,
                            sentence=fill(written, {**w.slots, **alert_slots(row)}, f"plain block: alert for {name}")
                            if written else default))
    alerts.sort(key=lambda a: a.odds)        # the dip least likely to be chance first
    captions = []
    for m in f.moves:
        if not m.get("promo_copy"):
            continue
        key = str(m.get("play_id"))
        play = f.plays.get(m.get("play_id")) or {}
        captions.append(Caption(
            title=w.get("this_week", "captions", key, "title", default=plain_words(play.get("play") or shorten(m.get("move") or "This week", 8))),
            caption=m["promo_copy"], sign=m.get("in_store_sign") or "",
            when=w.get("this_week", "captions", key, "when", default=shorten(pretty_dates(m.get("when") or "This week")).rstrip("."))))
    label = f"Week of {md(f.today)}, {f.today.year}" + (", from the sample" if f.from_sample else "")
    first, last = (min(span), max(span)) if span else (None, None)
    return ThisWeek(label=label, date_range=f"{md(f.today)} to {md(f.today + timedelta(days=6))}, {(f.today + timedelta(days=6)).year}",
                    calendar_range=(f"{md(first)}, {first.year}" + ("" if first == last else f" to {md(last)}, {last.year}")) if span else None,
                    calendar_days=calendar_book.CALENDAR_DAYS, calendar=calendar, alerts=alerts, captions=captions)


def unique(links: list[SourceLink]) -> list[SourceLink]:
    seen, out = set(), []
    for l in links:
        if l.url and l.url not in seen:
            seen.add(l.url)
            out.append(l)
    return out


def stake_notes(f: Facts) -> list[str]:
    cfg = f.at_stake.get("settings")
    if not cfg:
        return []
    shops = math.ceil(cfg["gap_min_share"] * f.shops_read - 1e-9)
    return [
        f"Stars at stake use all {f.at_stake['tagged_reviews']} reviews, because what a complaint costs changes slowly.",
        "Each shop is compared with itself, and Google and Yelp reviews are told apart.",
        f"Win here: a complaint goes with {cfg['stake_min_stars']} fewer stars or more, at {shops} or more shops.",
        "Must match: the same loss of stars, with repeat complaints at fewer shops.",
        "No clear link: the likely range of the loss reaches zero, so the topic is in neither group.",
        f"A topic needs {cfg['min_mentions']} complaints before we estimate what it costs.",
        f"Star ranges come from drawing the reviews again {cfg['bootstrap_resamples']:,} times.",
    ]


METHOD_SECTIONS = [   # id, title, what puts a note in it (the first match wins)
    ("how_sure", "How sure we are", r"Strong evidence|Fair means|strong evidence too|A range shows"),
    ("dips", "Dips and fluke odds", r"\b[Dd]ips?\b|Recent ratings cover|tested against Google"),
    ("hunches", "Hunches, tested", r"\b[Hh]unch"),
    ("stakes", "What costs stars", r"Stars at stake|compared with itself|Win here|Must match|No clear link|complaints before we estimate|"
                                   r"Star ranges|frequent complaint"),
    ("money", "Prices and money", r"[Pp]rices?\b|money check"),
    ("area", "The area and its shops", r"We listed|search plan|To fit, it skipped|main Google listing|on the side are not counted|Market numbers count only|listed as nearby|"
                                       r"The area is|Distance is|Google rating|adjustment|Open late means|Typical means|Hours and ratings"),
    ("reviews", "Balanced reviews", r"We read|go back to|Market numbers use|gets \d+ months|counts equally|Raw counts|rate per 100|"
                                    r"sorted each review"),
    ("fairness", "Fairness", r"Excerpts|never show|Trend articles|written before these numbers"),
]
METHOD_ORDER = ["area", "reviews", "how_sure", "dips", "stakes", "hunches", "money", "fairness", "other"]


def method_sections(notes: list[str]) -> list[MethodSection]:
    """The method notes grouped by subject, each note once. A note no rule knows goes under "More about the method"."""
    found: dict[str, list[str]] = {}
    titles = {sid: title for sid, title, _ in METHOD_SECTIONS} | {"other": "More about the method"}
    for note in notes:
        sid = next((sid for sid, _, pattern in METHOD_SECTIONS if re.search(pattern, note)), "other")
        found.setdefault(sid, []).append(note)
    return [MethodSection(id=sid, title=titles[sid], notes=found[sid]) for sid in METHOD_ORDER if sid in found]


def page_proof(f: Facts, w: Words, view_week: ThisWeek, tip: PriceTip | None, single_wishes: list[Wish]) -> PageProof:
    press = [SourceLink(title=x["title"], url=x["url"]) for p in f.universe for x in p.get("press") or [] if x.get("title")]
    oldest = min((v.get("oldest") or "9999" for p in f.profs
                  for v in ((p.get("stats") or {}).get("by_source") or {}).values()), default="9999")[:4]
    radius = (f.sig.get("area") or {}).get("radius_miles")
    months = sorted({x["window_months"] for x in f.window.values()})
    rule = engine
    notes = [
        f"We listed {f.shops_listed} {f.concept} shops from Google Maps and Yelp.",
        *(["Shops count by their main Google listing.",
           f"Cafes, restaurants and donut shops that sell {f.concept} on the side are not counted."] if f.doc.get("area_list") else []),
        *([f"{f.shops_total} sit within {radius:g} mile of the middle. Market numbers count only those.",
           f"The other {len(f.nearby)} {'is' if len(f.nearby) == 1 else 'are'} listed as nearby, with no part in the numbers."]
          if f.nearby and radius else []),
        f"We read the {f.reviews_read} newest reviews from {f.shops_read} of them, the ones with the most reviews.",
        *([f"Some of those reviews go back to {oldest}."] if oldest.isdigit() and int(oldest) < f.today.year else []),
        *([f"Market numbers use {f.reviews_counted} of the {f.reviews_read}: each shop's last {rule.WINDOW_MONTHS} months of reviews.",
           f"A shop with under {rule.MIN_WINDOW_TEXT} reviews in {rule.WINDOW_MONTHS} months gets {rule.WINDOW_FALLBACK_MONTHS} months instead.",
           "Each shop we read counts equally, however many reviews it has.",
           f"Raw counts cover all {f.reviews_read} reviews, with no time limit, and a busy shop counts for more.",
           "Strong evidence means 100 or more reviews and 4 or more shops agreeing.",
           "Fair means 30 or more reviews, or 3 shops agreeing. Thin is anything less.",
           f"A count of all {f.shops_total} shops is strong evidence too: nothing is sampled.",
           "Hours and ratings are as listed on Google Maps.",
           "A range shows where a share likely sits, 9 times in 10.",
           f"Dip odds compare the last {settings.RECENT_DAYS} days with {rule.FLUKE_DRAWS:,} random draws from a shop's own rating history.",
           "Google ratings are tested against Google ratings, and Yelp against Yelp.",
           *([f"We check {f.shops_read} shops for dips, so a possible dip somewhere is expected by chance.",
              "Only an unusual dip raises an alert."] if f.watch else []),
           *stake_notes(f),
           "Each shop shows its Google rating. Groups use that rating adjusted for how many reviews it has.",
           f"The adjustment pulls a rating toward the area average, with the weight of {rule.SHRINK_REVIEWS} reviews."]
          if months else []),
        *([STALE_NOTE] if f.stale else []),
        "Claude sorted each review by topic. Code did all the counting.",
        "A frequent complaint means at least 3 in 10 comments on that topic are negative.",
        "Typical means the middle value: half the shops are above it and half below.",
        f"Open late means open past {LATE_HOUR} at least one night a week.",
        "Prices come from a shop's own menu when we found one. Delivery-app prices are marked.",
        "A money check default needs two sources that agree. Anything else is your number or a labeled assumption.",
        "The money check is a bar to clear, not a sales forecast.",
        "Excerpts are short quotes from public reviews, at most 3 per shop.",
        "We never show excerpts or alerts about staff, named people or hygiene.",
        *([area_drawn(f).sentence] if (f.sig.get("area") or {}).get("kind") == "polygon" else []),
        *(["Claude proposed the hunches the plan leans on. Code ran each check, and Claude ruled on the results.",
           "A hunch holds only when its evidence is Fair or Strong."] if (fact_book.stage(f.doc, "hunches") or {}).get("hunches") else []),
        f"Recent ratings cover the {settings.RECENT_DAYS} days before {md(f.today)}, {f.today.year}.",
        ("Distance is a straight line from the middle of the neighborhood." if (f.sig.get("area") or {}).get("kind") == "polygon"
         else f"Distance is a straight line from the middle of the {f.shops_listed} listed shops."),
        *(["A rate per 100 reviews counts reviews of 20 words or more, the ones that describe a visit."]
          if (f.sig.get("review_basis") or {}).get("min_visit_words") else []),
        "Prices are compared for the same drink at a regular size.",
        *([TREND_NOTE] if f.comp.get("trends") else []),
    ]
    plan_said = (((f.doc.get("meta") or {}).get("search_plan") or {}).get("note") or "")
    plan_notes = [s if s.endswith(".") else s + "." for s in re.split(r"(?<=\.) ", plan_said) if s.strip()]
    return PageProof(
        sources_by_section={
            "rivals": unique(press)[:12],
            "customers": unique(f.links_for([p["place"]["name"] for p in f.profs], limit=99)),
            "price_tip": unique([r.source for r in tip.rival_prices]) if tip else [],
            "trends": unique([SourceLink(**t) for t in f.comp.get("trends") or []]),
            "this_week": unique([c.source for c in view_week.calendar]),
        },
        single_review_wishes=single_wishes,
        method_notes=w.get("method_notes", default=notes) + plan_notes,
        method_sections=method_sections(w.get("method_notes", default=notes) + plan_notes),
        snapshot_date=f.doc.get("snapshot_date") or f.today.isoformat(), disclaimer=DISCLAIMER)


CHECK_WORDS = {"busy_share": "How busy the shops are in those hours", "late_check": "Who is open late, and how busy",
               "mentions": "How often reviews bring it up", "stars_at_stake": "What a complaint goes with, in stars",
               "price_position": "Where a price sits among posted prices", "new_arrivals": "New licenses nearby",
               "calendar": "Dated events coming up"}
VERDICT_WORDS = {"holds": ("holds", "Holds"), "mixed": ("mixed", "Mixed"), "doesn't hold": ("doesnt_hold", "Does not hold")}
COST_STEPS = {"coming_soon": "Finding new openings in the news", "menu": "Reading menu pages", "themes": "Choosing review topics",
              "tagging": "Sorting reviews by topic", "analysis": "Reading the market", "hunches": "Proposing hunches",
              "judge": "Ruling on the hunches", "strategy": "Writing the plan", "moves": "Planning this week",
              "write_plain": "Writing the report in plain words"}
COST_LABEL = "Estimated cost per run at API prices, not counting thinking"
COST_LABEL_MEASURED = "Cost of this run at API prices, thinking included"
MODEL_ID = re.compile(r"^claude-([a-z]+)-(\d+)-(\d+)")


def model_name(model_id: str | None) -> str:
    """ "claude-opus-5-5" -> "Claude Opus 5.5". An id in another shape is shown as it is."""
    m = MODEL_ID.match(model_id or "")
    return f"Claude {m.group(1).capitalize()} {m.group(2)}.{m.group(3)}" if m else (model_id or "Not recorded")

HOW_STEPS = [
    "Code lists the shops, reads their reviews and counts everything.",
    "Claude sorts each review by topic and proposes hunches about this market.",
    "Code tests each hunch against the data, and Claude rules on the results.",
    "Claude writes the plan and the words. Code fills in every number and checks the words.",
]


def fact_ref(x: dict, known: dict[str, dict] | None = None) -> FactRef:
    """A fact as a chip shows it, alone: a count carries its total, and the low end of a range that reaches zero
    reads as what it means."""
    text = fact_book.shown(x, known or {})
    if x["id"].endswith("_stars_lost_low") and isinstance(x.get("value"), (int, float)) and round(x["value"], 1) <= 0:
        text = NO_CLEAR_EFFECT
    return FactRef(id=x["id"], text=text, meaning=x["label"], how_sure=(x.get("how_sure") or "").lower() or None)


def hunches(f: Facts) -> list[Hunch]:
    """The tested hunches, with their numbers filled in and the facts each ruling cites."""
    stage = fact_book.stage(f.doc, "hunches") or {}
    table = fact_table(f)
    known, numbers = fact_book.by_id(table), fact_book.slots(table)
    out = []
    for h in stage.get("hunches") or []:
        code, label = VERDICT_WORDS.get(h.get("verdict"), ("mixed", "Mixed"))
        checks = []
        for c in h.get("checks") or []:
            args = [CheckArg(name=k.replace("_", " "), values=[str(x) for x in (v if isinstance(v, list) else [v])])
                    for k, v in (c.get("args") or {}).items()]
            checks.append(HunchCheck(check=c["check"], asked=CHECK_WORDS.get(c["check"], c["check"]), args=args,
                                     facts=[fact_ref(x, known) for x in c.get("facts") or []]))
        out.append(Hunch(
            id=h["id"], hunch=fill(h["hunch"], numbers, "hunch"), why_it_matters=fill(h.get("why_it_matters") or "", numbers, "hunch"),
            if_fails=fill(h["if_fails"], numbers, "hunch"), verdict=code, verdict_label=label,
            ruling=fill(h["sentence"], numbers, "hunch ruling"),
            cited=[fact_ref(known[i], known) for i in h.get("fact_ids") or [] if i in known], checks=checks))
    return out


def how_it_works(f: Facts) -> HowItWorks:
    receipt = f.doc.get("cost_receipt") or {}
    lines = [CostLine(step=COST_STEPS.get(r["stage"], cap(r["stage"].replace("_", " "))), model=model_name(r["model"]), calls=r["calls"],
                      input_tokens=r["input_tokens"], output_tokens=r["output_tokens"], cost_usd=r.get("cost_usd"))
             for r in receipt.get("stages") or []]
    whole = bool(receipt.get("measured"))
    if whole:
        note = ("What this run's calls to Claude cost at API list prices, from the token counts Anthropic reported. "
                "Thinking is billed as output and is included.")
    else:
        note = ("What Claude's steps would cost at list prices for one clean run, each step asked once. "
                + ("Tokens are estimated from the length of the text. " if receipt.get("tokens_estimated") else "")
                + "Thinking is billed as output and is not counted, so a real run costs more.")
    return HowItWorks(steps=HOW_STEPS, cost=CostReceipt(
        available=bool(lines), label=COST_LABEL_MEASURED if whole else COST_LABEL, measured=whole,
        note=note if lines else "Not recorded for this run.", lines=lines,
        input_tokens=receipt.get("input_tokens") or 0, output_tokens=receipt.get("output_tokens") or 0,
        total_usd=receipt.get("total_usd") if lines else None))


def for_marketers(f: Facts, recipe_ids: list) -> ForMarketers:
    mix = f.strat.get("marketing_mix") or {}
    used: dict[int, list[str]] = {}
    for pid in recipe_ids:
        if isinstance(pid, int):
            used.setdefault(pid, []).append("recipe")
    for m in f.moves:
        if isinstance(m.get("play_id"), int) and "this_week" not in used.setdefault(m["play_id"], []):
            used[m["play_id"]].append("this_week")
    refs = [PlaybookRef(play_id=pid, name=p.get("play") or "", lane=p.get("lane") or "", fires_when=p.get("fires_when") or "",
                        condition_met=p.get("fires"), evidence=p.get("evidence"), kpi=p.get("kpi"), used_in=where)
            for pid, where in sorted(used.items()) if (p := f.plays.get(pid))]
    errc = {k: [ErrcItem(item=i.get("item") or "", evidence=i.get("evidence"), excerpt=f.excerpt(i.get("excerpt")))
                for i in (f.an.get("errc") or {}).get(k) or []] for k in ("eliminate", "reduce", "raise", "create")}
    return ForMarketers(trend_note=TREND_NOTE if f.comp.get("trends") else None, four_p=FourP(**{k: mix.get(k) or "" for k in ("product", "price", "place", "promotion")}),
                        errc=errc, playbook_refs=refs)


def saved_plain(run: dict) -> dict | None:
    """The plain block a run or sample carries: written by the engine's write_plain stage (or run["plain"])."""
    stage = (fact_book.stage(run, "plain") or {})
    return run.get("plain") or (stage.get("block") if isinstance(stage, dict) else None)


def build_report_view(run: dict, plain: dict | None = None) -> ReportView:
    """Everything the screens show. plain (or run["plain"]) replaces template words; facts always come from the run."""
    doc = as_sample(run)
    f = Facts(doc, from_sample=doc is run)
    w = Words(plain if plain is not None else saved_plain(run), slots(f))
    week, tip = this_week(f, w), price_tip(f, w)
    w.check_refs(f, week)
    steps, play_ids = recipe(f, w)
    center = f.center()
    said = customers(f, w)
    # a wish only one review asks for is not a pattern: it moves from the Customers list to the proof drawer
    single = [x for x in said.wishes if x.count < 2]
    said = said.model_copy(update={"wishes": [x for x in said.wishes if x.count >= 2]})
    busy = busy_hours(f)
    cash = money_check(f, tip, busy)
    proof = page_proof(f, w, week, tip, single)
    proof.sources_by_section["money_check"] = unique([s for i in cash.inputs for s in i.sources])
    return ReportView(
        concept=f.concept, area=f.area, **verdict_block(f, w),
        reasons=reasons(f, w), recipe=steps, watch_outs=watch_outs(f, w), price_tip=tip,
        area_center=LatLon(lat=round(center[0], 6), lon=round(center[1], 6)) if center else None,
        area_radius_miles=(f.sig.get("area") or {}).get("radius_miles"), area_drawn=area_drawn(f),
        rival_groups=rival_groups(f), rivals=rivals(f, w), recent_days=settings.RECENT_DAYS, also_nearby=also_nearby(f),
        customers=said, stars_at_stake=stars_at_stake(f), busy_hours=busy, features=features(f),
        new_arrivals=new_arrivals(f), money_check=cash, hunches=hunches(f), how_it_works=how_it_works(f),
        this_week=week, proof=proof,
        for_marketers=for_marketers(f, play_ids))


# ---------- checks ----------

SKIP_KEYS = {"url", "id", "group", "verdict", "timing", "kind", "effect", "trend", "source", "month", "sentiment",
             "snapshot_date", "concept", "area", "name", "rival", "item", "depth", "level", "unit", "status",
             "address", "zip", "since", "zips", "fetched_at", "license_start", "matched_shop", "shop", "day",
             "state", "origin", "source_url", "model", "check"}


def copy_strings(view: ReportView | dict):
    """(path, text) for every line of copy we wrote: no codes, links, names, review excerpts or for_marketers."""
    def walk(x, path):
        if isinstance(x, dict):
            if "text" in x and "month" in x:          # a review excerpt: verbatim, not our copy
                return
            if set(x) == {"title", "url"}:            # a source link: someone else's page title
                return
            for k, v in x.items():
                if k == "for_marketers" or k in SKIP_KEYS:
                    continue
                yield from walk(v, f"{path}.{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                yield from walk(v, f"{path}[{i}]")
        elif isinstance(x, str):
            yield path, x

    data = view.model_dump(mode="json") if isinstance(view, BaseModel) else view
    yield from walk(data, "$")


def copy_problems(view: ReportView | dict) -> list[str]:
    """Every way the copy breaks the rules. Empty list = fit to show."""
    data = view.model_dump(mode="json") if isinstance(view, BaseModel) else view
    out = []
    for path, text in copy_strings(data):
        for word, rx in BANNED:
            if re.search(rx, text, re.I):
                out.append(f"{path}: jargon '{word}' outside for_marketers")
        for s in sentences(text):
            if len(s.split()) > MAX_SENTENCE_WORDS:
                out.append(f"{path}: sentence has {len(s.split())} words (max {MAX_SENTENCE_WORDS}): {s[:60]}...")
    for i, r in enumerate(data.get("reasons") or []):
        phrase = r.get("number_phrase") or ""
        if not re.search(r"\d", phrase) or not REFERENCE_POINT.search(phrase):
            out.append(f"$.reasons[{i}].number_phrase: needs a number with a comparison")
        if not (r.get("proof") or {}).get("counts") or not (r.get("proof") or {}).get("sources"):
            out.append(f"$.reasons[{i}].proof: needs counts and source links")
    for i, s in enumerate(data.get("recipe") or []):
        if s.get("why") is not None and (len(sentences(s["why"])) != 1 or not re.search(r"\d", s["why"])):
            out.append(f"$.recipe[{i}].why: must be one sentence with one number")
        if not (s.get("proof") or {}).get("counts") or not (s.get("proof") or {}).get("sources"):
            out.append(f"$.recipe[{i}].proof: needs counts and source links")
    for i, x in enumerate(data.get("watch_outs") or []):
        if not re.search(r"\d", x.get("sentence") or ""):
            out.append(f"$.watch_outs[{i}].sentence: needs a number")
        if not (x.get("proof") or {}).get("counts") or not (x.get("proof") or {}).get("sources"):
            out.append(f"$.watch_outs[{i}].proof: needs counts and source links")
    trend_urls = {s.get("url") for s in ((data.get("proof") or {}).get("sources_by_section") or {}).get("trends") or []}

    def proofs(x, path):
        if isinstance(x, dict):
            if {"summary", "counts", "sources"} <= set(x):
                yield path, x
            for k, v in x.items():
                yield from proofs(v, f"{path}.{k}")
        elif isinstance(x, list):
            for j, v in enumerate(x):
                yield from proofs(v, f"{path}[{j}]")

    for path, p in proofs(data, "$"):
        if trend_urls & {s.get("url") for s in p["sources"]} and TREND_NOTE.lower() not in (p["summary"] or "").lower():
            out.append(f"{path}: relies on trend articles without saying they are not Seattle data")
    names = [r["name"] for r in data.get("rivals") or []]
    for i, r in enumerate(data.get("rivals") or []):
        if r.get("complaints") and not r.get("loves"):
            out.append(f"$.rivals[{i}]: complaints shown without what people love")
        ex = r.get("excerpts") or []
        if any(e.get("sentiment") == "con" for e in ex) and not r.get("complaints"):
            out.append(f"$.rivals[{i}]: a complaint excerpt is shown but the complaints line is empty")
        if any(e.get("sentiment") == "pro" for e in ex) and ex[0].get("sentiment") != "pro":
            out.append(f"$.rivals[{i}].excerpts: praise must come first")
        for field in ("complaints", "status_plain"):
            for line in ([r.get(field)] if isinstance(r.get(field), str) else r.get(field) or []):
                if PEOPLE_STAFF_HYGIENE.search(line):
                    out.append(f"$.rivals[{i}].{field}: mentions people, staff or hygiene")
    week = data.get("this_week") or {}
    for i, a in enumerate(week.get("alerts") or []):
        if PEOPLE_STAFF_HYGIENE.search(a.get("sentence") or ""):
            out.append(f"$.this_week.alerts[{i}]: mentions people, staff or hygiene")
        small = (a.get("recent_reviews") or 0) < SMALL_SAMPLE
        if small and not (a.get("sentence") or "").rstrip(" .").endswith("a small sample"):
            out.append(f"$.this_week.alerts[{i}]: built on under {SMALL_SAMPLE} reviews, so it must end with 'a small sample'")
    for i, c in enumerate(week.get("captions") or []):
        for name in names:
            if any(re.search(rf"\b{re.escape(name)}\b", c.get(k) or "", re.I) for k in ("caption", "sign")):
                out.append(f"$.this_week.captions[{i}]: customer-facing copy names a rival ({name})")
    return out


def all_excerpts(x) -> list[tuple[str, str]]:
    """(rival, text) for every review excerpt anywhere in a report or a sample."""
    out = []
    if isinstance(x, dict):
        if "text" in x and "month" in x:
            out.append((x.get("rival"), x["text"]))
        for v in x.values():
            out += all_excerpts(v)
    elif isinstance(x, list):
        for v in x:
            out += all_excerpts(v)
    return out


def sample_excerpts(sample: dict) -> set[tuple[str, str]]:
    found = set()
    for p in ((sample.get("stages") or {}).get("profiles") or {}).get("data") or []:
        for e in p.get("excerpts") or []:
            found.add((p["place"]["name"], e["text"]))
    return found | {(r, t) for r, t in all_excerpts(sample) if r}


def foreign_excerpts(view: ReportView | dict, sample: dict) -> list[str]:
    """Excerpts in the report that the sample does not hold. Must be empty."""
    data = view.model_dump(mode="json") if isinstance(view, BaseModel) else view
    known = sample_excerpts(sample)
    return [f"{rival}: {text}" for rival, text in all_excerpts(data) if (rival, text) not in known]


def _numbers(x, found: set[float]) -> None:
    if isinstance(x, bool):
        return
    if isinstance(x, (int, float)):
        found.update({float(x), float(half_up(x)), round(float(x), 1), round(float(x) * 100, 2), float(half_up(x * 100))})
    elif isinstance(x, str):
        for m in re.findall(r"\d+(?:\.\d+)?", x.replace(",", "")):
            found.add(float(m))
    elif isinstance(x, dict):
        for v in x.values():
            _numbers(v, found)
    elif isinstance(x, list):
        for v in x:
            _numbers(v, found)


def ungrounded_numbers(view: ReportView | dict, sample: dict) -> list[str]:
    """Numbers in the copy that appear neither in the sample nor in the report's own counted fields."""
    data = view.model_dump(mode="json") if isinstance(view, BaseModel) else view
    known: set[float] = set()
    _numbers(sample, known)
    structured: set[float] = set()

    def fields(x):
        if isinstance(x, dict):
            for v in x.values():
                fields(v)
        elif isinstance(x, list):
            for v in x:
                fields(v)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            _numbers(x, structured)

    fields(data)
    out = []
    for path, text in copy_strings(data):
        for m in re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")):
            if float(m) not in known and float(m) not in structured:
                out.append(f"{path}: {m} is not a number from the run")
    return out


# ---------- readable text ----------

def render_text(view: ReportView) -> str:
    L: list[str] = []
    add = L.append

    def proof(p: Proof, pad: str = "      ") -> None:
        add(f"{pad}Proof: {p.summary}")
        if p.how_sure:
            add(f"{pad}  How sure: {p.how_sure.sentence}" + (f" {p.how_sure.caveat}" if p.how_sure.caveat else ""))
        for c in p.counts:
            add(f"{pad}  - {c.text}" + (f"  [{c.range.text}]" if c.range else ""))
        for e in p.excerpts:
            add(f'{pad}  "{e.text}" ({e.rival}, {e.source} review, {e.month})')
        if p.sources:
            add(f"{pad}  Sources: " + "; ".join(s.title for s in p.sources))

    add(view.question.upper())
    add(f"Verdict: {view.verdict}  |  {view.verdict_sentence}")
    for c in view.verdict_clauses:
        add(f"    [{c.stance}] {c.text}  ({', '.join(f'{x.id} = {x.text}' for x in c.facts)})")
    add(f"Area: {view.area_drawn.sentence}")
    add(f"How sure: {view.confidence_label}. {view.confidence_reason}")
    add("\nWHY (3 reasons)")
    for i, r in enumerate(view.reasons, 1):
        add(f"  {i}. {r.headline}")
        add(f"      {r.number_phrase}")
        add(f"      {r.meaning}")
        proof(r.proof)
    add("\nTHE RECIPE")
    for i, s in enumerate(view.recipe, 1):
        add(f"  {i}. {s.title}  [{s.timing}, {s.kind}]")
        if s.why:
            add(f"      Why: {s.why}")
        add(f"      Measure: {s.how_to_measure}")
        proof(s.proof)
    add("\nWATCH OUT")
    for i, x in enumerate(view.watch_outs, 1):
        add(f"  {i}. {x.headline}")
        add(f"      {x.sentence}")
        proof(x.proof)
    if view.price_tip:
        t = view.price_tip
        add("\nPRICE TIP")
        add(f"  {t.sentence}")
        add(f"  Ours {money(t.our_price)} | typical {money(t.typical_price)} | item: {t.item}")
        if t.caveat:
            add(f"  {t.caveat}")
        add(f"  To do: {t.to_do}")
        for r in t.rival_prices:
            add(f"    {money(r.price)}  {r.name} ({r.item})" + (f"  {r.note}" if r.note else ""))
    add("\nRIVALS")
    by_group = {g.group: g for g in view.rival_groups}
    for g in GROUP_ORDER:
        members = [r for r in view.rivals if r.group == g]
        if g in by_group:
            add(f"  {by_group[g].label} ({by_group[g].count}): {by_group[g].meaning}")
        for r in members:
            late = {True: "open late", False: "closes by 10 PM", None: "hours unknown"}[r.open_late]
            add(f"    {r.name} [{r.depth}]: {r.stars} stars (adjusted {r.adjusted_stars}), {r.reviews} reviews, "
                f"{r.price or 'no price found'}, {late}, {r.distance_text}, ({r.lat}, {r.lon})")
            if r.window:
                add(f"      Counted: {r.window.text}")
            if r.loves:
                add(f"      Loves: {'; '.join(r.loves)}")
            if r.complaints:
                add(f"      Complaints: {'; '.join(r.complaints)}")
            add(f"      Status: {(r.status_label + '. ') if r.status_label else ''}{r.status_plain}")
            for e in r.excerpts:
                add(f'      "{e.text}" ({e.source}, {e.month})')
    if view.also_nearby:
        add("  Just outside the area (not in the market numbers)")
        for r in view.also_nearby:
            add(f"    {r.name}: {r.stars} stars, {r.reviews} reviews, {r.distance_text}")
    c = view.customers
    add(f"\nCUSTOMERS ({c.reviews_read} reviews read, {c.reviews_counted} counted, from {c.shops_read} of {c.shops_total} shops)")
    add("  What they love")
    for x in c.loves:
        add(f"    {x.sentence}  [{x.shops_with_it} of {x.shops_total} shops]")
        proof(x.proof)
    add("  What they complain about")
    for x in c.complaints:
        add(f"    {x.sentence}  [{x.shops_with_it} of {x.shops_total} shops]")
        proof(x.proof)
    add("  What they wish for")
    for x in c.wishes:
        add(f"    {x.wish} ({x.count} {'review' if x.count == 1 else 'reviews'})  [{x.how_sure.label}]")
        if x.excerpt:
            add(f'      "{x.excerpt.text}" ({x.excerpt.rival}, {x.excerpt.source}, {x.excerpt.month})')
    add("  Who comes")
    for x in c.who_comes:
        add(f"    {x.who}: {x.sentence}  [{x.how_sure.label if x.how_sure else 'n/a'}"
            + (f"; {x.range.text}" if x.range else "") + f"; raw {x.raw_mentions} of {x.raw_reviews}]")
    k = view.stars_at_stake
    add("\nWHAT COSTS STARS")
    add(f"  {k.summary} {k.caution}")
    for g in k.groups:
        add(f"  {g.label}: {g.meaning}")
        for x in g.topics:
            add(f"    {x.sentence}  [{x.range.text} {x.how_sure.sentence}]")
            add(f"      {x.gap_sentence}" + (f" {x.praise_sentence}" if x.praise_sentence else "")
                + (f" {x.close_call}" if x.close_call else ""))
    if k.not_enough_sentence:
        add(f"  {k.not_enough_sentence}")
    for x in k.supply_gaps:
        add(f"  Supply gap: {x.headline}. {x.sentence}")
        proof(x.proof, "    ")
    def sources(items: list[DataSource]) -> str:
        return "; ".join(f"{x.name}, fetched {x.fetched_at}" for x in items) or "none"

    bh = view.busy_hours
    add("\nBUSY HOURS")
    add(f"  {bh.summary} {bh.note}")
    for d in bh.days:
        add(f"  {d.day:<9} peak {d.peak_label}: " + " ".join(f"{h.label.replace(' ', '')}:{h.busyness}({h.shops})" for h in d.hours))
    if bh.late_sentence:
        add(f"  {bh.late_sentence}")
    for x in bh.late_shops:
        add(f"    {x.sentence} ({x.nights} nights a week)")
    add(f"  Sources: {sources(bh.sources)}")
    ft = view.features
    add("\nFEATURES")
    if ft.note:
        add(f"  {ft.note}")
    for x in ft.counts + [ft.open_late, ft.study_friendly]:
        add(f"  {x.sentence}")
    add(f"  Sources: {sources(ft.sources)}")
    na = view.new_arrivals
    add("\nNEW ARRIVALS")
    add(f"  {na.summary} {na.note} {na.match_note}")
    for x in na.arrivals:
        add(f"    {x.name}: license from {x.started}, {x.address} {x.zip}. {x.status_text}.")
    add(f"  Sources: {sources(na.sources)}")
    mc = view.money_check
    add("\nMONEY CHECK")
    add(f"  {mc.summary}")
    add("  Inputs")
    for x in mc.inputs:
        where = f"  [{x.range.text}]" if x.range else ""
        add(f"    {x.label}: {x.shown}  ({x.origin}) {x.note}{where}" + (f" Hint: {x.hint}" if x.hint else ""))
        for src in x.sources:
            add(f"        source: {src.title}")
    add("  Outputs")
    for x in mc.outputs:
        add(f"    [{x.state}] {x.sentence}")
    add("  Price what-if")
    for x in mc.what_if:
        add(f"    {x.label}: {x.sentence}")
    le = mc.late_evidence
    add(f"  Late hours: {le.bar_sentence} {le.line}")
    for line in (le.open_late_sentence, le.busy_sentence, le.busy_note, le.mentions_sentence):
        if line:
            add(f"    {line}")
    for n in mc.notes:
        add(f"  - {n}")
    wk = view.this_week
    add(f"\nTHIS WEEK: {wk.label} ({wk.date_range})")
    add("  Calendar")
    for x in wk.calendar:
        add(f"    {x.date} [{x.effect}] {x.what}  (source: {x.source.title})")
    add("  Alerts")
    for x in wk.alerts:
        add(f"    [{x.status_label}, {x.recent_reviews} reviews] {x.sentence}")
    add("  Captions")
    for x in wk.captions:
        add(f"    {x.title} ({x.when})")
        add(f"      Post: {x.caption}")
        add(f"      Sign: {x.sign}")
    p = view.proof
    add(f"\nPROOF (snapshot {p.snapshot_date})")
    add(f"  {p.disclaimer}")
    if p.single_review_wishes:
        add("  Asked for in one review only")
        for x in p.single_review_wishes:
            add(f"    {x.wish}  [{x.how_sure.label}]")
    add("  How we did it")
    for n in p.method_notes:
        add(f"    - {n}")
    add("  Sources by section")
    for section, links in p.sources_by_section.items():
        add(f"    {section} ({len(links)}): " + "; ".join(s.title for s in links))
    m = view.for_marketers
    add("\nHUNCHES, TESTED")
    for h in view.hunches:
        add(f"  [{h.verdict_label}] {h.hunch}")
        add(f"      Ruling: {h.ruling}")
        add(f"      {h.if_fails}")
        for c in h.checks:
            add(f"      Check: {c.asked}" + "".join(f"; {a.name}: {', '.join(a.values)}" for a in c.args))
            for x in c.facts:
                add(f"        {x.id} = {x.text}  ({x.meaning}; {x.how_sure or 'n/a'})")
    hw = view.how_it_works
    add("\nHOW IT WORKS")
    for x in hw.steps:
        add(f"  - {x}")
    add(f"  {hw.cost.label}: " + (f"${hw.cost.total_usd:.2f}" if hw.cost.total_usd is not None else "not recorded")
        + f"  ({hw.cost.input_tokens:,} tokens in, {hw.cost.output_tokens:,} out). {hw.cost.note}")
    for x in hw.cost.lines:
        add(f"    {x.step:<36} {x.model:<18} {x.calls:>2} calls {x.input_tokens:>8,} in {x.output_tokens:>7,} out"
            + (f"  ${x.cost_usd:.2f}" if x.cost_usd is not None else ""))
    add("\nFOR MARKETERS")
    if m.trend_note:
        add(f"  Note: {m.trend_note}")
    for k, v in m.four_p.model_dump().items():
        add(f"  4P {k}: {v}")
    for k, items in m.errc.items():
        for it in items:
            add(f"  ERRC {k}: {it.item}" + (f" | {it.evidence}" if it.evidence else "")
                + (f' | "{it.excerpt.text}" ({it.excerpt.rival})' if it.excerpt else ""))
    for r in m.playbook_refs:
        add(f"  Playbook #{r.play_id} {r.name} ({r.lane}; used in {', '.join(r.used_in)}): {r.evidence} | KPI: {r.kpi}")
    return "\n".join(L)
