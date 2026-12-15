// GENERATED from schema/report.schema.json by web/scripts/sync-report.mjs. Do not edit.
// The contract is defined in viewmodel.py (ReportView). Change it there, run
// `python tools/export_report.py`, then `npm run sync:report`.

export interface ReportView {
  concept: string;
  area: string;
  question: string;
  verdict: "go" | "go_with_twist" | "no_go";
  verdict_sentence: string;
  /**
   * The verdict in parts, each with its facts and whether to commit or test.
   */
  verdict_clauses: VerdictClause[];
  /**
   * How sure the verdict is, in the report's one vocabulary: the weakest evidence its clauses rest on, never above the plan's own confidence.
   */
  confidence_level: "strong" | "fair" | "thin";
  /**
   * "Strong", "Fair" or "Thin".
   */
  confidence_label: string;
  confidence_reason: string;
  /**
   * @minItems 3
   * @maxItems 3
   */
  reasons: [Reason, Reason, Reason];
  /**
   * @minItems 3
   * @maxItems 5
   */
  recipe:
    | [RecipeStep, RecipeStep, RecipeStep]
    | [RecipeStep, RecipeStep, RecipeStep, RecipeStep]
    | [RecipeStep, RecipeStep, RecipeStep, RecipeStep, RecipeStep];
  /**
   * @minItems 2
   * @maxItems 3
   */
  watch_outs: [WatchOut, WatchOut] | [WatchOut, WatchOut, WatchOut];
  price_tip: PriceTip | null;
  /**
   * Middle of all listed shops; distances are measured from here.
   */
  area_center: LatLon | null;
  /**
   * Only when the area is a radius: the fallback for a place with no polygon.
   */
  area_radius_miles: number | null;
  area_drawn: AreaView;
  rival_groups: RivalGroup[];
  /**
   * Shops inside the area's edge. Market numbers count these.
   */
  rivals: Rival[];
  /**
   * How many days count as a shop's recent reviews: the window its status is tested on.
   */
  recent_days: number;
  also_nearby: NearbyShop[];
  customers: Customers;
  stars_at_stake: StarsAtStake;
  busy_hours: BusyHours;
  features: Features;
  new_arrivals: NewArrivals;
  money_check: MoneyCheck;
  /**
   * Beliefs the plan leans on, each tested against the data.
   */
  hunches: Hunch[];
  how_it_works: HowItWorks;
  this_week: ThisWeek;
  proof: PageProof;
  for_marketers: ForMarketers;
}
/**
 * One part of the verdict. commit: the evidence carries it. test: try it first, the evidence is not settled.
 */
export interface VerdictClause {
  text: string;
  stance: "commit" | "test";
  stance_label: string;
  facts: FactRef[];
}
/**
 * A number the report states, by name, with how sure we are.
 */
export interface FactRef {
  id: string;
  /**
   * As it reads alone, a count with its total: "18 of every 100", "3 of 20".
   */
  text: string;
  meaning: string;
  how_sure: ("strong" | "fair" | "thin") | null;
}
export interface Reason {
  headline: string;
  /**
   * A number with a comparison, e.g. "only 3 of 20 shops".
   */
  number_phrase: string;
  meaning: string;
  proof: Proof;
  /**
   * The stance of the verdict clause this reason supports (they share a fact), so the card can lead with it. Null when the words are Python's templates, which have no clauses.
   */
  stance: ("commit" | "test") | null;
  /**
   * "Do this" or "Test this first". Null with stance.
   */
  stance_label: string | null;
}
/**
 * What a claim rests on. With no excerpt, the counts and source links carry it.
 */
export interface Proof {
  /**
   * Where the claim comes from, e.g. "From 136 reviews at 6 shops, each shop counted equally."
   */
  summary: string;
  /**
   * Null for dated facts from a public source, such as a calendar.
   */
  how_sure: HowSure | null;
  counts: Count[];
  /**
   * @maxItems 1
   */
  excerpts: [] | [Excerpt];
  sources: SourceLink[];
}
/**
 * How much evidence stands behind a market-level claim.
 */
export interface HowSure {
  /**
   * strong: n >= 100 and 4+ shops agree, or a count of every shop. fair: n >= 30 or 3 shops agree. thin: less.
   */
  level: "strong" | "fair" | "thin";
  /**
   * "Strong", "Fair" or "Thin".
   */
  label: string;
  /**
   * How many reviews, comments, shops or menus the claim rests on.
   */
  n: number;
  unit: "reviews" | "comments" | "shops" | "menus";
  /**
   * Null when the run does not record which shops.
   */
  shops_agreeing: number | null;
  shops_total: number | null;
  /**
   * True when the claim counts every shop in the area: nothing is sampled, so no range.
   */
  counted_all: boolean;
  /**
   * What a full count can still get wrong, e.g. "Hours are as listed on Google Maps."
   */
  caveat: string | null;
  sentence: string;
  /**
   * What the level grades, beside a chip that already shows the level: "Based on a count of all 20 shops."
   */
  basis: string;
}
/**
 * One number with its reference point, as a plain sentence and as values for a chart.
 */
export interface Count {
  text: string;
  value: number;
  out_of: number | null;
  /**
   * True for a raw total: every review we read, no window, no equal weighting.
   */
  raw: boolean;
  /**
   * Only on shares of a sample.
   */
  range: Range | null;
}
/**
 * A 90% range for a share, in "of every 100" units. For the proof drawer.
 */
export interface Range {
  low: number;
  high: number;
  /**
   * Ready to show, e.g. "Likely between 13 and 27 of every 100."
   */
  text: string;
}
/**
 * A short quote from a public review. Only excerpts already in the sample appear here.
 */
export interface Excerpt {
  rival: string;
  text: string;
  source: "Google" | "Yelp";
  month: string;
  sentiment: ("pro" | "con" | "wish") | null;
}
export interface SourceLink {
  title: string;
  url: string;
}
export interface RecipeStep {
  title: string;
  /**
   * One sentence with one number that the three reasons do not already give. Null when the step's own line would only repeat a reason.
   */
  why: string | null;
  how_to_measure: string;
  timing: "do_first" | "next" | "later";
  kind: "playbook" | "claude_idea";
  /**
   * The tested hunch this step rests on (an id in hunches). Null when it rests on none.
   */
  hunch_id: string | null;
  proof: Proof;
}
export interface WatchOut {
  headline: string;
  /**
   * Plain words, with a number.
   */
  sentence: string;
  proof: Proof;
}
export interface PriceTip {
  sentence: string;
  item: string;
  our_price: number;
  typical_price: number;
  how_sure: HowSure | null;
  caveat: string | null;
  to_do: string;
  rival_prices: RivalPrice[];
}
export interface RivalPrice {
  name: string;
  price: number;
  item: string;
  from_delivery_app: boolean;
  /**
   * False for another size or another drink: shown, but left out of the typical price.
   */
  compared: boolean;
  note: string | null;
  source: SourceLink;
}
export interface LatLon {
  lat: number;
  lon: number;
}
/**
 * How the area was drawn: the neighborhood's polygon with a small buffer, or a radius when there is no polygon.
 */
export interface AreaView {
  kind: "polygon" | "radius";
  name: string;
  sentence: string;
  buffer_miles: number | null;
  radius_miles: number | null;
  on_boundary_streets: string[];
  source: SourceLink | null;
  source_date: string | null;
  /**
   * The polygon the area was drawn from (before the buffer), for the map. Null when the area is a radius.
   */
  outline: Geometry | null;
}
/**
 * A neighborhood's polygon, simplified. GeoJSON order: [longitude, latitude].
 */
export interface Geometry {
  type: "MultiPolygon";
  coordinates: number[][][][];
}
export interface RivalGroup {
  group: "strong_popular" | "loved_small" | "busy_slipping" | "struggling";
  label: string;
  meaning: string;
  count: number;
}
export interface Rival {
  id: string;
  group: ("strong_popular" | "loved_small" | "busy_slipping" | "struggling") | null;
  name: string;
  stars: number | null;
  /**
   * The Google rating adjusted for how many reviews it has: pulled toward the area average with the weight of 20 reviews. Groups use this; it is shown in the proof drawer, never in place of the Google rating.
   */
  adjusted_stars: number | null;
  /**
   * Number of Google reviews.
   */
  reviews: number | null;
  /**
   * Null when no price was found.
   */
  price: string | null;
  /**
   * Open past 10 PM at least one night a week.
   */
  open_late: boolean | null;
  /**
   * Ready to show: "Open past 10 PM" or "Closes by 10 PM". Null when hours are not posted.
   */
  hours_text: string | null;
  lat: number | null;
  lon: number | null;
  /**
   * Straight-line miles from the area's center.
   */
  distance_miles: number | null;
  /**
   * Ready to show, e.g. "0.3 mi away".
   */
  distance_text: string | null;
  /**
   * read: we read its reviews. map_only: listed, not read.
   */
  depth: "read" | "map_only";
  /**
   * Reviews we read for this shop. 0 when depth is map_only.
   */
  reviews_read: number;
  /**
   * Null when depth is map_only.
   */
  window: ReviewWindow | null;
  /**
   * Shown before complaints, always.
   */
  loves: string[];
  complaints: string[];
  /**
   * Null when depth is map_only.
   */
  status: ("unusual_dip" | "possible_dip" | "steady" | "quiet") | null;
  /**
   * "Unusual dip", "Possible dip", "Steady" or "Quiet".
   */
  status_label: string | null;
  status_plain: string;
  /**
   * Null when the shop has no reviews in the last 30 days.
   */
  fluke: Fluke | null;
  /**
   * @maxItems 3
   */
  excerpts: [] | [Excerpt] | [Excerpt, Excerpt] | [Excerpt, Excerpt, Excerpt];
  links: SourceLink[];
}
/**
 * Which of a shop's reviews count toward the market numbers, and where they come from.
 */
export interface ReviewWindow {
  /**
   * 12, or 24 when the shop has fewer than 15 text reviews in 12 months.
   */
  months: number;
  reviews: number;
  google: number;
  yelp: number;
  text: string;
}
/**
 * Is a shop's last-30-day dip more than chance? Ratings drawn at random from its older reviews.
 */
export interface Fluke {
  recent_reviews: number;
  recent_stars: number;
  earlier_reviews: number;
  earlier_stars: number | null;
  /**
   * The history the last 30 days are tested against, like with like, e.g. "all 1,201 of its Google ratings".
   */
  compared_with: string | null;
  /**
   * Share of 10,000 random draws that average as low as the last 30 days.
   */
  odds: number | null;
  /**
   * Round(1 / odds). The sentence says 'less than 1 time in 100' when odds are under 0.01.
   */
  one_in: number | null;
  sentence: string | null;
}
/**
 * Listed by the search but outside the area's edge: shown for reference, left out of every market number.
 */
export interface NearbyShop {
  id: string;
  name: string;
  stars: number | null;
  reviews: number | null;
  lat: number | null;
  lon: number | null;
  distance_miles: number | null;
  distance_text: string | null;
  /**
   * How far past the neighborhood's edge it sits.
   */
  edge_miles: number | null;
  edge_text: string | null;
  links: SourceLink[];
}
export interface Customers {
  /**
   * Raw: every review we read.
   */
  reviews_read: number;
  /**
   * Reviews inside each shop's 12 or 24 month window. Market numbers use these.
   */
  reviews_counted: number;
  shops_read: number;
  shops_total: number;
  complaints: TopicLine[];
  loves: TopicLine[];
  /**
   * Asked for in 2 or more reviews. Single-review wishes are in proof.single_review_wishes.
   */
  wishes: Wish[];
  who_comes: WhoComes[];
}
export interface TopicLine {
  sentence: string;
  shops_with_it: number;
  shops_total: number;
  proof: Proof;
}
export interface Wish {
  wish: string;
  /**
   * How many reviews ask for it.
   */
  count: number;
  how_sure: HowSure;
  excerpt: Excerpt | null;
}
export interface WhoComes {
  who: string;
  /**
   * Of every 100 reviews at a typical shop, how many name this group (shops counted equally).
   */
  per_100: number;
  range: Range | null;
  how_sure: HowSure | null;
  /**
   * Reviews naming the group, inside the review window.
   */
  mentions: number;
  reviews_counted: number;
  /**
   * Raw: in every review we read.
   */
  raw_mentions: number;
  raw_reviews: number;
  sentence: string;
}
/**
 * What costs stars: the three groups, the topics with too little data, and gaps in what shops offer.
 */
export interface StarsAtStake {
  summary: string;
  caution: string;
  /**
   * How to read a bar and its bracket, with how often the range holds.
   */
  range_note: string;
  /**
   * Always three, in order: win_here, must_match, low_stakes.
   */
  groups: StakeGroup[];
  /**
   * Topics that would be Win here or Must match by their estimate, but whose likely range reaches zero. Shown on one muted line, in no group.
   */
  no_clear_link: StakeLine[];
  /**
   * The name of the line, e.g. "No clear link to stars".
   */
  no_clear_link_label: string;
  /**
   * e.g. "Waiting: reviews mention it, but it shows no clear link to stars."
   */
  no_clear_link_sentence: string | null;
  /**
   * Topics with fewer than 10 complaints: no estimate.
   */
  not_enough_data: string[];
  not_enough_sentence: string | null;
  supply_gaps: SupplyGap[];
}
export interface StakeGroup {
  group: "win_here" | "must_match" | "low_stakes";
  label: string;
  meaning: string;
  topics: StakeLine[];
}
/**
 * One topic: what a complaint about it goes with in stars, and how many shops here draw repeat complaints.
 */
export interface StakeLine {
  topic: string;
  /**
   * no_clear_link: the likely range of the loss reaches zero, so the topic is in no group.
   */
  group: "win_here" | "must_match" | "low_stakes" | "no_clear_link";
  /**
   * e.g. "A taste complaint goes with about 1.1 fewer stars."
   */
  sentence: string;
  /**
   * Stars a review with this complaint falls short by, next to the same shop's other reviews.
   */
  stars_lost: number;
  range: StarRange;
  /**
   * Reviews with this complaint, out of all we read.
   */
  complaints: number;
  how_sure: HowSure;
  /**
   * Read shops with repeat complaints on this topic, in the recent window.
   */
  shops_with_gap: number;
  shops_read: number;
  gap_sentence: string;
  /**
   * Stars a review praising this topic sits above the rest. Null under 10 mentions.
   */
  praise_lift: number | null;
  praise_range: StarRange | null;
  praise_sentence: string | null;
  /**
   * Set when moving a threshold by 0.1 would change the group.
   */
  close_call: string | null;
}
/**
 * A 90% range in stars, from 1,000 resamples of the reviews.
 */
export interface StarRange {
  low: number;
  high: number;
  text: string;
}
/**
 * Something few shops offer. Counted from listings, not from reviews.
 */
export interface SupplyGap {
  headline: string;
  sentence: string;
  proof: Proof;
}
/**
 * When the area's shops are busy. Relative to each shop's own peak, not visitor counts.
 */
export interface BusyHours {
  available: boolean;
  note: string;
  summary: string;
  shops_with_data: number;
  shops_total: number;
  /**
   * Monday to Sunday: the market strip.
   */
  days: BusyDay[];
  /**
   * An hour that rests on fewer shops than this is marked thin on the strip.
   */
  thin_under_shops: number;
  /**
   * The late check's row label, e.g. "After 9 PM".
   */
  late_label: string;
  late_sentence: string | null;
  late_shops: LateShop[];
  sources: DataSource[];
}
export interface BusyDay {
  day: string;
  /**
   * The busiest hour among hours where at least half the shops with data are open.
   */
  peak_label: string | null;
  hours: BusyHour[];
}
export interface BusyHour {
  /**
   * 0 to 23.
   */
  hour: number;
  label: string;
  /**
   * 0 to 100: the average of the shops' curves, each relative to its own weekly peak.
   */
  busyness: number;
  /**
   * Shops open with data at this hour.
   */
  shops: number;
}
export interface LateShop {
  shop: string;
  /**
   * Nights a week it is open past 10 PM.
   */
  nights: number;
  /**
   * Average from 9 PM to close, as a share of its own weekly peak (0 to 100).
   */
  busyness: number;
  sentence: string;
}
/**
 * Where a section's data came from, and when it was fetched.
 */
export interface DataSource {
  name: string;
  url: string | null;
  /**
   * YYYY-MM-DD. Null when the run did not collect it.
   */
  fetched_at: string | null;
}
/**
 * What shops offer, as their Google listings say. Unknown stays unknown.
 */
export interface Features {
  /**
   * False when no listing carried service, amenity or crowd details.
   */
  available: boolean;
  note: string | null;
  shops_checked: number;
  shops_total: number;
  counts: FeatureCount[];
  open_late: FeatureCount;
  study_friendly: FeatureCount1;
  sources: DataSource[];
}
export interface FeatureCount {
  feature: string;
  /**
   * Null when Google's listings did not say: unknown, not zero.
   */
  shops: number | null;
  shops_checked: number;
  sentence: string;
}
/**
 * Wi-Fi + dine-in + open past 10 PM.
 */
export interface FeatureCount1 {
  feature: string;
  /**
   * Null when Google's listings did not say: unknown, not zero.
   */
  shops: number | null;
  shops_checked: number;
  sentence: string;
}
/**
 * New business licenses for drink shops in the area's ZIP codes. Public records; trade names only.
 */
export interface NewArrivals {
  available: boolean;
  summary: string;
  /**
   * A chain's new location may not get a new license.
   */
  note: string;
  match_note: string;
  since: string | null;
  zips: string[];
  arrivals: NewArrival[];
  sources: DataSource[];
}
export interface NewArrival {
  /**
   * Trade name as shown: title case when the license holds it in capitals, no company suffix.
   */
  name: string;
  /**
   * Trade name, as written on the license.
   */
  name_on_license: string;
  license_start: string;
  /**
   * Ready to show, e.g. "Jul 2026".
   */
  started: string;
  address: string | null;
  zip: string | null;
  /**
   * True when it matches a shop our map search listed (name and street number).
   */
  on_maps: boolean;
  status_text: string;
  matched_shop: string | null;
}
/**
 * What one drink earns and how many drinks cover the costs, for the default inputs. A bar to clear, not a forecast.
 * The screens recompute it with web/lib/money.ts when the owner changes an input.
 */
export interface MoneyCheck {
  /**
   * False when a required input has no default in this run.
   */
  available: boolean;
  state: "ok" | "add_rent" | "no_margin" | "missing_inputs";
  summary: string;
  line: string;
  inputs: MoneyInput[];
  outputs: MoneyOutput[];
  /**
   * The same check at 50 cents less, the current price and 50 cents more.
   */
  what_if: PriceWhatIf[];
  late_evidence: LateEvidence;
  notes: string[];
}
/**
 * One number the money check starts from. Every one can be changed; each says where its default comes from.
 */
export interface MoneyInput {
  id: string;
  label: string;
  /**
   * Null when there is no default: the owner's own number.
   */
  value: number | null;
  /**
   * Ready to show, e.g. "$6.25" or "Your number".
   */
  shown: string;
  unit: string;
  source_url: string | null;
  editable: boolean;
  note: string;
  /**
   * run: from this report; law: a legal minimum; sources: two sources that agree; assumption: ours, labeled; yours: no default.
   */
  origin: "run" | "law" | "sources" | "assumption" | "yours";
  /**
   * For a number with no default: where the owner finds it.
   */
  hint: string | null;
  /**
   * What the two cited sources state, low to high.
   */
  range: MoneyRange | null;
  sources: SourceLink[];
  fetched_at: string | null;
}
export interface MoneyRange {
  low: number;
  high: number;
  text: string;
}
export interface MoneyOutput {
  id: string;
  label: string;
  /**
   * Null unless state is ok.
   */
  value: number | null;
  shown: string | null;
  unit: string;
  /**
   * add_rent: needs the owner's rent, so there is no number to show.
   */
  state: "ok" | "add_rent" | "no_margin" | "missing_inputs";
  sentence: string;
}
export interface PriceWhatIf {
  price_change: number;
  label: string;
  drink_price: number;
  margin_per_drink: number;
  break_even_drinks_per_day: number | null;
  staff_only_drinks_per_day: number | null;
  late_hour_break_even_drinks: number | null;
  sentence: string;
}
/**
 * What sits next to the late-hour bar: evidence about late demand, never a sales forecast.
 */
export interface LateEvidence {
  /**
   * Always "This is the bar to clear, not a forecast."
   */
  line: string;
  drinks_per_late_hour: number | null;
  bar_sentence: string;
  /**
   * The busy-hours late check.
   */
  busy_sentence: string | null;
  /**
   * Busyness is relative to each shop's own peak, not visitor counts.
   */
  busy_note: string | null;
  /**
   * Reviews we counted that mention opening hours or studying.
   */
  mentions: number | null;
  mentions_sentence: string | null;
  open_late_sentence: string | null;
  sources: DataSource[];
}
/**
 * A belief the plan leans on: Claude proposed it, Python ran the checks, Claude ruled on the results.
 */
export interface Hunch {
  id: string;
  hunch: string;
  why_it_matters: string;
  /**
   * Starts "If this fails, the plan changes by".
   */
  if_fails: string;
  verdict: "holds" | "mixed" | "doesnt_hold";
  verdict_label: string;
  /**
   * One plain sentence; its numbers are the facts in cited.
   */
  ruling: string;
  cited: FactRef[];
  checks: HunchCheck[];
}
export interface HunchCheck {
  /**
   * Which check from the menu Python ran.
   */
  check: string;
  /**
   * What the check answers, in words.
   */
  asked: string;
  /**
   * What it was asked about: days, hours, a theme, words to look for.
   */
  args: CheckArg[];
  facts: FactRef[];
}
export interface CheckArg {
  name: string;
  values: string[];
}
export interface HowItWorks {
  steps: string[];
  cost: CostReceipt;
}
/**
 * What a run like this would cost at API list prices. An estimate of cost per run, never money spent.
 */
export interface CostReceipt {
  available: boolean;
  /**
   * "Estimated cost per run at API prices, not counting thinking" (a sample, its tokens estimated or handed off), or "Cost of this run at API prices, thinking included" (a live run, from the token counts the API reported).
   */
  label: string;
  /**
   * True for a live run's own receipt: the API's token counts, thinking included.
   */
  measured: boolean;
  note: string;
  lines: CostLine[];
  input_tokens: number;
  output_tokens: number;
  total_usd: number | null;
}
export interface CostLine {
  step: string;
  /**
   * The model in words, e.g. "Claude Opus 5.5".
   */
  model: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number | null;
}
export interface ThisWeek {
  /**
   * Names the week the data is from, e.g. "Week of Dec 12, 2026, from the sample".
   */
  label: string;
  date_range: string;
  /**
   * The true span of the calendar's events, first start to last end, e.g. "Dec 12, 2026 to Jan 4, 2027". Null with no events.
   */
  calendar_range: string | null;
  /**
   * How many days ahead the calendar looks for dated events.
   */
  calendar_days: number;
  calendar: CalendarItem[];
  alerts: Alert[];
  captions: Caption[];
}
export interface CalendarItem {
  date: string;
  what: string;
  /**
   * up: likely helps sales. down: likely hurts sales or margins.
   */
  effect: "up" | "down";
  source: SourceLink;
}
export interface Alert {
  rival: string;
  trend: "up" | "down";
  /**
   * Only an unusual dip raises an alert. A possible dip stays on the rival's card.
   */
  status: "unusual_dip";
  status_label: string;
  /**
   * Reviews behind this alert. Under 10, the sentence ends with 'a small sample'.
   */
  recent_reviews: number;
  /**
   * Chance that a dip this deep is a fluke.
   */
  odds: number;
  one_in: number | null;
  sentence: string;
}
export interface Caption {
  title: string;
  /**
   * Ready-to-post copy. Never names a rival.
   */
  caption: string;
  sign: string;
  when: string;
}
export interface PageProof {
  sources_by_section: {
    [k: string]: SourceLink[];
  };
  /**
   * Wishes only 1 review asks for: for the proof drawer, not the Customers list.
   */
  single_review_wishes: Wish[];
  method_notes: string[];
  /**
   * The same notes, each once, grouped by subject and in reading order.
   */
  method_sections: MethodSection[];
  snapshot_date: string;
  disclaimer: string;
}
/**
 * The method notes on one subject, for the How it works screen.
 */
export interface MethodSection {
  id: string;
  title: string;
  notes: string[];
}
/**
 * The only place marketing terms are allowed.
 */
export interface ForMarketers {
  /**
   * Shown wherever this block cites trend articles.
   */
  trend_note: string | null;
  four_p: FourP;
  errc: {
    [k: string]: ErrcItem[];
  };
  playbook_refs: PlaybookRef[];
}
export interface FourP {
  product: string;
  price: string;
  place: string;
  promotion: string;
}
export interface ErrcItem {
  item: string;
  evidence: string | null;
  excerpt: Excerpt | null;
}
export interface PlaybookRef {
  play_id: number;
  name: string;
  lane: string;
  fires_when: string;
  condition_met: boolean | null;
  evidence: string | null;
  kpi: string | null;
  used_in: ("recipe" | "this_week")[];
}
