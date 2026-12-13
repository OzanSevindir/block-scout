// GENERATED from schema/report.schema.json by web/scripts/sync-report.mjs. Do not edit.
// The contract is defined in viewmodel.py (ReportView). Change it there, run
// `python tools/export_report.py`, then `npm run sync:report`.

export interface ReportView {
  concept: string;
  area: string;
  question: string;
  verdict: "go" | "go_with_twist" | "no_go";
  verdict_sentence: string;
  confidence_words: string;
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
  rival_groups: RivalGroup[];
  rivals: Rival[];
  customers: Customers;
  this_week: ThisWeek;
  proof: PageProof;
  for_marketers: ForMarketers;
}
export interface Reason {
  headline: string;
  /**
   * A number with a comparison, e.g. "only 3 of 20 shops".
   */
  number_phrase: string;
  meaning: string;
  proof: Proof;
}
/**
 * What a claim rests on. With no excerpt, the counts and source links carry it.
 */
export interface Proof {
  /**
   * Where the claim comes from, e.g. "From 303 reviews of 6 shops."
   */
  summary: string;
  counts: Count[];
  /**
   * @maxItems 1
   */
  excerpts: [] | [Excerpt];
  sources: SourceLink[];
}
/**
 * One number with its reference point, as a plain sentence and as values for a chart.
 */
export interface Count {
  text: string;
  value: number;
  out_of: number | null;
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
   * One sentence with one number.
   */
  why: string;
  how_to_measure: string;
  timing: "do_first" | "next" | "later";
  kind: "playbook" | "claude_idea";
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
  caveat: string | null;
  to_do: string;
  rival_prices: RivalPrice[];
}
export interface RivalPrice {
  name: string;
  price: number;
  item: string;
  from_delivery_app: boolean;
  note: string | null;
  source: SourceLink;
}
export interface LatLon {
  lat: number;
  lon: number;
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
   * Shown before complaints, always.
   */
  loves: string[];
  complaints: string[];
  status_plain: string;
  /**
   * @maxItems 3
   */
  excerpts: [] | [Excerpt] | [Excerpt, Excerpt] | [Excerpt, Excerpt, Excerpt];
  links: SourceLink[];
}
export interface Customers {
  reviews_read: number;
  shops_read: number;
  shops_total: number;
  complaints: TopicLine[];
  loves: TopicLine[];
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
  excerpt: Excerpt | null;
}
export interface WhoComes {
  who: string;
  mentions: number;
  reviews_read: number;
  sentence: string;
}
export interface ThisWeek {
  /**
   * Names the week the data is from, e.g. "Week of Dec 12, 2026, from the sample".
   */
  label: string;
  date_range: string;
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
   * Reviews behind this alert. Under 10, the sentence ends with 'a small sample'.
   */
  recent_reviews: number;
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
  method_notes: string[];
  snapshot_date: string;
  disclaimer: string;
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
