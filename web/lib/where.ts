// GENERATED from schema/where.schema.json by web/scripts/sync-report.mjs. Do not edit.
// The contract is defined in whereview.py (WhereView). Change it there, run
// `python tools/export_where.py`, then `npm run sync:report`.

/**
 * Which neighborhood to open in: measures, scores, a default ranking, and one take per neighborhood.
 */
export interface WhereView {
  concept: string;
  question: string;
  as_of: string;
  note: string;
  neighborhoods: WhereNeighborhood[];
  ranked: number;
  not_ranked: string[];
  weights_default: {
    [k: string]: number;
  };
  groups: WeightGroup[];
  share_shrink: ShareShrink;
  thin_under_shops: number;
  stability_note: string;
  /**
   * The table's column head for steadiness, e.g. "Top 2, of 10 settings".
   */
  stability_column: string;
  /**
   * What each column of the comparison counts, with the cut-offs the engine used.
   */
  measure_notes: string[];
  /**
   * Null when no ranked neighborhood is rated Fair or better.
   */
  best_fit: BestFit | null;
  /**
   * What the page says instead when there is no best fit.
   */
  no_best_fit: string | null;
  limit: string;
  method_notes: string[];
  sources: DataSource[];
  cost: CostReceipt;
}
export interface WhereNeighborhood {
  /**
   * As the City's layer names it.
   */
  name: string;
  /**
   * The name on the scan list, when it differs.
   */
  asked_as: string | null;
  /**
   * A plain note, set when the polygon is a center, not a reporting area.
   */
  polygon_label: string | null;
  geometry: Geometry;
  centroid: Point;
  enough_data: boolean;
  /**
   * Why the neighborhood is not ranked. Empty when it is.
   */
  not_enough_data: string[];
  /**
   * Thin with fewer than eight shops: its shares rest on a handful.
   */
  how_sure: ("Fair" | "Thin") | null;
  measures: WhereMeasures;
  /**
   * One number per scored measure, for rank() in the browser.
   */
  rank_values: {
    [k: string]: number | null;
  };
  /**
   * Null when the neighborhood is not ranked.
   */
  scores: WhereScores | null;
  /**
   * Place in the ranking with equal weights. Null when not ranked.
   */
  rank_default: number | null;
  stability: Stability | null;
  take: string;
  /**
   * The sample report for this neighborhood, when there is one.
   */
  full_report_slug: string | null;
  coverage: Coverage;
  shops: WhereShop[];
}
/**
 * A neighborhood's polygon, simplified. GeoJSON order: [longitude, latitude].
 */
export interface Geometry {
  type: "MultiPolygon";
  coordinates: number[][][][];
}
export interface Point {
  lat: number;
  lng: number;
}
export interface WhereMeasures {
  shop_count: number | null;
  rated_shops: number | null;
  median_rating: number | null;
  strong_leaders: number | null;
  strong_leader_names: string[];
  well_known_shops: number | null;
  well_known_below_typical: number | null;
  open_past_10pm_weeknights: number | null;
  shops_with_hours: number | null;
  /**
   * Raw share of shops with posted hours that are not open past 10 PM on a weeknight.
   */
  share_not_open_late: number | null;
  /**
   * The same share pulled toward the share across all scanned shops: what the score uses.
   */
  share_not_open_late_shrunk: number | null;
  /**
   * Raw share of well-known shops rated below typical. Null with no well-known shop.
   */
  share_well_known_below_typical: number | null;
  /**
   * The same share, shrunk: what the score uses.
   */
  share_well_known_below_typical_shrunk: number | null;
  residents: number | null;
  /**
   * The youth measure: lower is younger.
   */
  median_age: number | null;
  shops_per_10k_residents: number | null;
  /**
   * Context: not in the score.
   */
  per_capita_income: number | null;
  /**
   * Context: not in the score.
   */
  households_100k_share: number | null;
  new_licenses: Licenses | null;
}
/**
 * New drink-shop licenses in the ZIP codes the neighborhood's shops sit in. ZIP-level: context, never scored.
 */
export interface Licenses {
  level: "ZIP";
  zips: string[];
  total: number;
  tea: number;
  coffee_or_juice: number;
  unclear: number;
  note: string;
}
/**
 * Signed z-scores averaged within each group: higher is a better place to open. Equal weights.
 */
export interface WhereScores {
  total: number;
  people: number;
  competition: number;
  room: number;
}
export interface Stability {
  /**
   * Share of random slider settings in which the neighborhood lands in the top 2.
   */
  share: number;
  times: number;
  draws: number;
  /**
   * Ready to show, e.g. "Top 2 in 7 of 10 slider settings".
   */
  text: string;
  /**
   * The share in tenths, halves up: the 7 in the text. For the ten marks.
   */
  tenths: number;
  /**
   * For a table cell under the column head: "7 of 10".
   */
  short: string;
  /**
   * For the tooltip: how many random settings of the three sliders were tried, and how many it led.
   */
  detail: string;
}
/**
 * How the neighborhood was searched, and whether its count is complete.
 */
export interface Coverage {
  zoom: number;
  pages: number;
  /**
   * Per page of results: shops of this kind in the area.
   */
  shops_per_page: number[];
  complete: boolean;
  sentence: string;
}
/**
 * A shop the scan lists in the neighborhood. Public listing fields only.
 */
export interface WhereShop {
  name: string;
  /**
   * Google's rating. Null when Google lists the shop without one.
   */
  rating: number | null;
  review_count: number | null;
  lat: number;
  lng: number;
  /**
   * True when the shop is within the buffer of the polygon's edge, not inside it.
   */
  on_boundary_street: boolean;
}
export interface WeightGroup {
  id: string;
  label: string;
  weight_default: number;
  measures: ScoredMeasure[];
}
export interface ScoredMeasure {
  id: string;
  label: string;
  better: "higher" | "lower";
  /**
   * True for a share: the score uses the shrunk share, the table shows the raw one.
   */
  shrunk: boolean;
}
export interface ShareShrink {
  /**
   * The overall share counts as this many shops: (count + weight x overall) / (shops + weight).
   */
  weight_shops: number;
  overall: OverallShare[];
  note: string;
}
/**
 * A share across all scanned shops: what a neighborhood's own share is pulled toward.
 */
export interface OverallShare {
  id: string;
  count: number;
  of: number;
  share: number | null;
}
/**
 * Picked in code: the highest-ranked neighborhood rated Fair or better. Claude words why.
 */
export interface BestFit {
  name: string;
  why: string;
  picked_by: string;
  ranks_above_but_thin: ThinAbove[];
}
/**
 * A neighborhood that ranks above the best fit but rests on a handful of shops.
 */
export interface ThinAbove {
  name: string;
  rank: number;
  shop_count: number | null;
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
