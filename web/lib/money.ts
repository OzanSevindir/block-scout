// Money check: how many drinks cover the costs. The twin of money.py at the repo root.
// Same order of operations and the same two rounding rules, so both give the same results to the cent:
// tests/test_money.py and `npm run test:money` run both on tests/fixtures/money_cases.json.
// It is a bar to clear, not a forecast. Keep this file free of imports: the test loads it with plain Node.

export const INPUT_IDS = [
  "drink_price",
  "ingredient_and_cup_cost",
  "card_fee_pct",
  "hourly_wage",
  "payroll_overhead_pct",
  "staff_per_shift",
  "open_hours_per_day",
  "days_open_per_week",
  "rent_per_month",
  "other_fixed_per_month",
  "late_extra_hours_per_day",
] as const;

export type MoneyInputId = (typeof INPUT_IDS)[number];
export type MoneyValues = Partial<Record<MoneyInputId, number | null>>;
export type MoneyInputRow = { id: string; value?: number | null };
export type MoneyStatus = "ok" | "add_rent" | "no_margin" | "missing_inputs";

export type PriceWhatIf = {
  price_change: number;
  drink_price: number;
  margin_per_drink: number;
  break_even_drinks_per_day: number | null;
  staff_only_drinks_per_day: number | null;
  late_hour_break_even_drinks: number | null;
};

export type MoneyOutputs = {
  status: MoneyStatus;
  missing: MoneyInputId[];
  assumed_zero: MoneyInputId[];
  margin_per_drink: number | null;
  labor_per_month: number | null;
  fixed_per_month: number | null;
  costs_per_month: number | null;
  break_even_drinks_per_day: number | null;
  staff_only_drinks_per_day: number | null;
  late_hour_cost: number | null;
  late_hour_break_even_drinks: number | null;
  late_night_break_even_drinks: number | null;
  late_labor_per_month: number | null;
  what_if: PriceWhatIf[];
};

const WEEKS_PER_YEAR = 52;
const MONTHS_PER_YEAR = 12; // a month is one twelfth of a 52-week year
export const PRICE_STEPS = [-0.5, 0.0, 0.5];
export const BAR_LINE = "This is the bar to clear, not a forecast.";

const REQUIRED: MoneyInputId[] = [
  "drink_price",
  "ingredient_and_cup_cost",
  "card_fee_pct",
  "hourly_wage",
  "payroll_overhead_pct",
  "staff_per_shift",
  "open_hours_per_day",
  "days_open_per_week",
];
const MUST_BE_POSITIVE = new Set<MoneyInputId>(["drink_price", "open_hours_per_day", "days_open_per_week"]);
const LIMITS: Partial<Record<MoneyInputId, number>> = {
  card_fee_pct: 100,
  open_hours_per_day: 24,
  days_open_per_week: 7,
  late_extra_hours_per_day: 24,
};

/** Money to the cent, halves up. */
export function cents(x: number): number {
  return Math.floor(x * 100 + 0.5) / 100;
}

/** Drinks are whole: needing 9.2 means selling 10. Rounded to 4 places first so 9.00000001 stays 9. */
export function wholeUp(x: number): number {
  return Math.ceil(Math.floor(x * 10000 + 0.5) / 10000);
}

/** {id: number or null}. A value that is not a finite number, is negative, is over its limit, or is zero
 *  where zero makes no sense, counts as missing. */
export function values(inputs: MoneyValues | MoneyInputRow[]): Record<MoneyInputId, number | null> {
  const raw: Record<string, unknown> = {};
  if (Array.isArray(inputs)) {
    for (const row of inputs) raw[row.id] = row.value;
  } else {
    Object.assign(raw, inputs);
  }
  const out = {} as Record<MoneyInputId, number | null>;
  for (const key of INPUT_IDS) {
    const v = raw[key];
    let ok = typeof v === "number" && Number.isFinite(v) && v >= 0;
    if (ok && ((v as number) > (LIMITS[key] ?? Infinity) || (v === 0 && MUST_BE_POSITIVE.has(key)))) ok = false;
    out[key] = ok ? (v as number) : null;
  }
  return out;
}

/** What one drink earns, what a month costs, and how many drinks cover it. Pure. See money.py. */
export function moneyCheck(inputs: MoneyValues | MoneyInputRow[]): MoneyOutputs {
  const v = values(inputs);
  const out: MoneyOutputs = {
    status: "ok",
    missing: REQUIRED.filter((k) => v[k] === null),
    assumed_zero: [],
    margin_per_drink: null,
    labor_per_month: null,
    fixed_per_month: null,
    costs_per_month: null,
    break_even_drinks_per_day: null,
    staff_only_drinks_per_day: null,
    late_hour_cost: null,
    late_hour_break_even_drinks: null,
    late_night_break_even_drinks: null,
    late_labor_per_month: null,
    what_if: [],
  };
  if (out.missing.length > 0) {
    out.status = "missing_inputs";
    return out;
  }
  const price = v.drink_price as number;
  const cost = v.ingredient_and_cup_cost as number;
  const fee = v.card_fee_pct as number;
  const hours = v.open_hours_per_day as number;
  const daysPerMonth = ((v.days_open_per_week as number) * WEEKS_PER_YEAR) / MONTHS_PER_YEAR;
  const hourCost =
    (v.staff_per_shift as number) * (v.hourly_wage as number) * (1 + (v.payroll_overhead_pct as number) / 100);
  const labor = hourCost * hours * daysPerMonth;
  const rent = v.rent_per_month;
  const other = v.other_fixed_per_month;
  const late = v.late_extra_hours_per_day;
  const fixed = rent === null ? null : rent + (other ?? 0);
  if (rent !== null && other === null) out.assumed_zero.push("other_fixed_per_month");

  const at = (p: number) => {
    const margin = p - cost - (p * fee) / 100;
    const earns = p > 0 && cents(margin) > 0;
    return {
      drink_price: cents(p),
      margin_per_drink: cents(margin),
      break_even_drinks_per_day: earns && fixed !== null ? wholeUp((labor + fixed) / margin / daysPerMonth) : null,
      staff_only_drinks_per_day: earns ? wholeUp((hourCost * hours) / margin) : null,
      late_hour_break_even_drinks: earns ? wholeUp(hourCost / margin) : null,
      late_night_break_even_drinks: earns && late !== null ? wholeUp((hourCost * late) / margin) : null,
    };
  };

  const now = at(price);
  out.margin_per_drink = now.margin_per_drink;
  out.labor_per_month = cents(labor);
  out.fixed_per_month = fixed === null ? null : cents(fixed);
  out.costs_per_month = fixed === null ? null : cents(labor + fixed);
  out.break_even_drinks_per_day = now.break_even_drinks_per_day;
  out.staff_only_drinks_per_day = now.staff_only_drinks_per_day;
  out.late_hour_cost = cents(hourCost);
  out.late_hour_break_even_drinks = now.late_hour_break_even_drinks;
  out.late_night_break_even_drinks = now.late_night_break_even_drinks;
  out.late_labor_per_month = late === null ? null : cents(hourCost * late * daysPerMonth);
  for (const step of PRICE_STEPS) {
    const row = at(price + step);
    out.what_if.push({
      price_change: step,
      drink_price: row.drink_price,
      margin_per_drink: row.margin_per_drink,
      break_even_drinks_per_day: row.break_even_drinks_per_day,
      staff_only_drinks_per_day: row.staff_only_drinks_per_day,
      late_hour_break_even_drinks: row.late_hour_break_even_drinks,
    });
  }
  if (now.late_hour_break_even_drinks === null) out.status = "no_margin";
  else if (fixed === null) out.status = "add_rent";
  return out;
}
