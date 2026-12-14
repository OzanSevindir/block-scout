// Where to open: measures to scores, scores to a ranking. The twin of rank.py at the repo root.
// Same order of operations and the same rounding (r4), so both give the same scores:
// tests/test_rank.py and `npm run test:rank` run both on tests/fixtures/rank_cases.json.
// The browser calls rank() again when a person moves the weight sliders.
// A share reaches rank() already shrunk toward the share across all scanned shops (rank.py's shrink):
// the page shows the raw share and ranks on the shrunk one, which the view carries in rank_values.
// Keep this file free of imports: the test loads it with plain Node.

export const GROUPS = [
  {
    id: "people",
    label: "People",
    measures: [
      { id: "residents", label: "Residents", better: "higher", shrunk: false },
      { id: "median_age", label: "Median age", better: "lower", shrunk: false },
    ],
  },
  {
    id: "competition",
    label: "Competition",
    measures: [
      { id: "shops_per_10k_residents", label: "Shops per 10,000 residents", better: "lower", shrunk: false },
      { id: "strong_leaders", label: "Strong leaders", better: "lower", shrunk: false },
    ],
  },
  {
    id: "room",
    label: "Room to stand out",
    measures: [
      { id: "share_not_open_late", label: "Share of shops not open past 10 PM on weeknights", better: "higher", shrunk: true },
      {
        id: "share_well_known_below_typical",
        label: "Share of well-known shops rated below typical",
        better: "higher",
        shrunk: true,
      },
    ],
  },
] as const;

export type GroupId = (typeof GROUPS)[number]["id"];
export type MeasureId = (typeof GROUPS)[number]["measures"][number]["id"];
export type Weights = Partial<Record<GroupId, number | null>>;
export type MeasureRow = { name: string; enough_data: boolean; values: Partial<Record<MeasureId, number | null>> };
export type Ranked = {
  name: string;
  rank: number;
  total: number;
  scores: Record<GroupId, number>;
  z: Record<MeasureId, number | null>;
};

export const GROUP_IDS: GroupId[] = GROUPS.map((g) => g.id);
export const MEASURE_IDS: MeasureId[] = GROUPS.flatMap((g) => g.measures.map((m) => m.id));
export const DEFAULT_WEIGHTS: Record<GroupId, number> = { people: 1, competition: 1, room: 1 };

/** Round to four places, halves up: the same rule in rank.py. */
export function r4(x: number): number {
  return Math.floor(x * 10000 + 0.5) / 10000;
}

/** Each value's distance from the average of the known values, in standard deviations.
 *  0 for all when they do not differ or there is one; null where the value is unknown. */
export function zScores(values: (number | null | undefined)[]): (number | null)[] {
  const known: number[] = [];
  for (const v of values) if (v !== null && v !== undefined) known.push(v);
  if (known.length === 0) return values.map(() => null);
  let sum = 0;
  for (const v of known) sum += v;
  const mean = sum / known.length;
  let squares = 0;
  for (const v of known) squares += (v - mean) * (v - mean);
  const spread = Math.sqrt(squares / known.length);
  return values.map((v) => (v === null || v === undefined ? null : spread === 0 ? 0 : (v - mean) / spread));
}

/** The ranked neighborhoods, best first. Only rows with enough data are ranked. Equal weights by default;
 *  when every weight is 0 the weights are taken as equal. Equal totals share a rank, and are listed by name. */
export function rank(measures: MeasureRow[], weights?: Weights | null): Ranked[] {
  const rows = measures.filter((m) => m.enough_data);
  const given = weights ?? DEFAULT_WEIGHTS;
  let w = {} as Record<GroupId, number>;
  let weightSum = 0;
  for (const g of GROUP_IDS) {
    w[g] = Math.max(Number(given[g] ?? 0) || 0, 0);
    weightSum += w[g];
  }
  if (weightSum === 0) w = { ...DEFAULT_WEIGHTS };
  const signed = {} as Record<MeasureId, (number | null)[]>;
  for (const group of GROUPS) {
    for (const m of group.measures) {
      const sign = m.better === "higher" ? 1 : -1;
      signed[m.id] = zScores(rows.map((r) => r.values[m.id])).map((z) => (z === null ? null : sign * z));
    }
  }
  const out: Ranked[] = rows.map((r, i) => {
    const scores = {} as Record<GroupId, number>;
    let total = 0;
    let weight = 0;
    for (const group of GROUPS) {
      let have = 0;
      let count = 0;
      for (const m of group.measures) {
        const z = signed[m.id][i];
        if (z !== null) {
          have += z;
          count += 1;
        }
      }
      const score = count ? have / count : 0; // nothing known in a group: neutral
      scores[group.id] = r4(score);
      total += w[group.id] * score;
      weight += w[group.id];
    }
    const z = {} as Record<MeasureId, number | null>;
    for (const m of MEASURE_IDS) z[m] = signed[m][i] === null ? null : r4(signed[m][i] as number);
    return { name: r.name, rank: 0, total: r4(total / weight), scores, z };
  });
  out.sort((a, b) => b.total - a.total || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
  out.forEach((x, i) => {
    x.rank = i > 0 && x.total === out[i - 1].total ? out[i - 1].rank : i + 1;
  });
  return out;
}
