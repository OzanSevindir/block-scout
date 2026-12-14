"use client";

// The money check: what one drink leaves, and how many drinks cover the costs.
// Four numbers sit up front: rent, the price of a drink, staff on a shift and hours open a day. The other
// assumptions wait under "Change the other assumptions". Every input can be changed and says where its
// default comes from. Rent and other fixed costs are the owner's own numbers: they start empty. Every result is computed by web/lib/money.ts (the twin of
// money.py) and by nothing else. It is a bar to clear, not a forecast.
import { useMemo, useState } from "react";
import { RotateCcw } from "lucide-react";
import type { MoneyCheck as Check, MoneyInput } from "@/lib/report";
import { moneyCheck, type MoneyOutputs } from "@/lib/money";
import { count, cx, dollars, money } from "@/lib/format";
import { Mono } from "@/components/core/figures";
import { Disclosure, SourceList } from "@/components/core/proof-drawer";
import { buttonSecondary, EmptyState, Sheet, stateView, type StateProps } from "@/components/core/states";
import { useKeptRent } from "@/components/plan/kept-rent";

const UNIT: Record<string, { before?: string; after?: string; step: number }> = {
  dollars: { before: "$", step: 0.25 },
  dollars_per_hour: { before: "$", after: "an hour", step: 0.25 },
  dollars_per_month: { before: "$", after: "a month", step: 100 },
  percent: { after: "%", step: 0.5 },
  people: { after: "people", step: 1 },
  hours: { after: "hours", step: 1 },
  days: { after: "days", step: 1 },
};

const UNIT_WORDS: Record<string, string> = {
  dollars: "dollars",
  dollars_per_hour: "dollars an hour",
  dollars_per_month: "dollars a month",
  percent: "percent",
  people: "people",
  hours: "hours",
  days: "days",
};

const ANSWER = "break_even_drinks_per_day";
// the numbers an owner reaches for first, in this order; every other input is an assumption that can wait
const FRONT = ["rent_per_month", "drink_price", "staff_per_shift", "open_hours_per_day"];

type OutKey = Exclude<keyof MoneyOutputs, "status" | "missing" | "assumed_zero" | "what_if" | "costs_per_month" | "late_hour_cost">;

/** A result as [figure, words after it]: "$14,775" and "a month". */
function shown(unit: string, v: number): [string, string] {
  if (unit === "dollars") return [money(v), ""];
  if (unit === "dollars_per_month") return [dollars(v), "a month"];
  if (unit === "drinks_per_day") return [count(v), "a day"];
  if (unit === "drinks_per_hour") return [count(v), "an hour"];
  if (unit === "drinks_per_night") return [count(v), "a night"];
  return [count(v), ""];
}

/** A default as the field shows it: dollars keep their cents ("6.50"), counts stay whole. */
function asTyped(i: MoneyInput): string {
  if (i.value === null) return "";
  return i.unit === "dollars" || i.unit === "dollars_per_hour" ? i.value.toFixed(2) : String(i.value);
}

export function MoneyCheck({ check, status = "ready", onRetry }: { check: Check | null } & StateProps) {
  const defaults = useMemo(() => Object.fromEntries((check?.inputs ?? []).map((i) => [i.id, asTyped(i)])), [check]);
  const [typed, setTyped] = useState<Record<string, string>>(defaults);
  // rent is kept for the visit and shared with Summary's money headline (it never leaves the browser)
  const [keptRent, keepRent] = useKeptRent();
  const text: Record<string, string> = { ...typed, rent_per_month: keptRent };
  const setText = (next: Record<string, string> | ((t: Record<string, string>) => Record<string, string>)) => {
    const value = typeof next === "function" ? next(text) : next;
    keepRent(value.rent_per_month ?? "");
    setTyped(value);
  };
  const state = stateView({
    status: check && check.available ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the money check",
    errorBody: "Nothing you typed was sent anywhere. Try again to load the starting numbers.",
    lines: 6,
    emptyTitle: "The money check needs a price first",
    emptyBody: "It starts from the price tip. This report found no posted prices to base one on.",
  });
  if (state || !check) return state;

  const values = check.inputs.map((i) => {
    const raw = (text[i.id] ?? "").trim();
    const n = raw === "" ? null : Number(raw);
    return { id: i.id, value: n !== null && Number.isFinite(n) && n >= 0 ? n : null };
  });
  const out = moneyCheck(values);
  const changed = check.inputs.some((i) => (text[i.id] ?? "") !== defaults[i.id]);
  const invalid = (i: MoneyInput) => {
    const raw = (text[i.id] ?? "").trim();
    return raw !== "" && !(Number.isFinite(Number(raw)) && Number(raw) >= 0);
  };
  const needsRent = out.status === "add_rent";
  // the answer the check exists for comes first; the late-hour rows sit together at the end
  const isLate = (id: string) => id.startsWith("late_");
  const ordered = [
    ...check.outputs.filter((o) => o.id === ANSWER),
    ...check.outputs.filter((o) => o.id !== ANSWER && !isLate(o.id)),
    ...check.outputs.filter((o) => isLate(o.id)),
  ];

  const front = FRONT.map((id) => check.inputs.find((i) => i.id === id)).filter((i): i is MoneyInput => Boolean(i));
  const others = check.inputs.filter((i) => !FRONT.includes(i.id));
  const othersChanged = others.filter((i) => (text[i.id] ?? "") !== defaults[i.id]).length;
  const field = (i: MoneyInput) => {
              const u = UNIT[i.unit] ?? { step: 1 };
              const bad = invalid(i);
              const empty = (text[i.id] ?? "").trim() === "";
              const yours = i.origin === "yours";
              return (
                <li key={i.id} className="ruled py-3">
                  <div className="grid grid-cols-1 items-center gap-x-4 gap-y-1.5 sm:grid-cols-[minmax(9rem,1fr)_auto]">
                    <label htmlFor={`money-${i.id}`} className="min-w-0 font-medium [overflow-wrap:anywhere]">
                      {i.label}
                      <span className="sr-only">, in {UNIT_WORDS[i.unit] ?? i.unit.replace(/_/g, " ")}</span>
                    </label>
                    <div className="flex items-center gap-1.5">
                      {u.before ? <span aria-hidden="true" className="figure text-ink-muted">{u.before}</span> : null}
                      <input
                        id={`money-${i.id}`}
                        type="number"
                        inputMode="decimal"
                        min={0}
                        step={u.step}
                        value={text[i.id] ?? ""}
                        placeholder={yours ? "Yours" : undefined}
                        readOnly={!i.editable}
                        aria-invalid={bad || undefined}
                        aria-describedby={`money-${i.id}-note`}
                        onChange={(e) => setText((t) => ({ ...t, [i.id]: e.target.value }))}
                        className={cx(
                          "figure h-11 w-28 scroll-mb-24 rounded-control border bg-paper px-3 text-right placeholder:font-sans placeholder:text-ink-faint read-only:text-ink-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt",
                          bad ? "border-complaint" : yours && empty ? "border-dashed border-cobalt" : "border-rule-control",
                        )}
                      />
                      {u.after ? <span aria-hidden="true" className="w-16 text-small text-ink-muted">{u.after}</span> : <span className="w-16" />}
                    </div>
                  </div>
                  <p id={`money-${i.id}-note`} className="mt-1 text-small text-ink-muted">
                    {bad ? (
                      <span className="text-complaint">Enter a number, zero or more. </span>
                    ) : null}
                    {yours ? <span className="font-medium">Your number. </span> : null}
                    {yours ? i.hint : i.note} {i.range ? i.range.text : ""}
                  </p>
                  {i.sources.length > 0 ? (
                    <Disclosure label={`The ${i.sources.length === 1 ? "source" : `${i.sources.length} sources`}`} className="mt-2 text-small">
                      <SourceList sources={i.sources.map((s) => ({ name: s.title, url: s.url, fetched_at: i.fetched_at }))} />
                    </Disclosure>
                  ) : null}
                </li>
              );
  };

  return (
    <Sheet>
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          <h3 className="text-h3">The money check</h3>
          <p className="mt-1 font-medium">{check.line}</p>
        </div>
        {changed ? (
          <button type="button" className={buttonSecondary} onClick={() => setText(defaults)}>
            <RotateCcw aria-hidden="true" className="size-4" />
            Back to the report’s numbers
          </button>
        ) : null}
      </div>

      <div className="mt-6 grid gap-x-10 gap-y-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        {/* inputs */}
        <form className="min-w-0 pb-2" onSubmit={(e) => e.preventDefault()} noValidate>
          <p className="label">Your numbers</p>
          <ul className="mt-2">{front.map(field)}</ul>
          {others.length > 0 ? (
            <Disclosure label={`Change the other assumptions${othersChanged > 0 ? ` (${othersChanged} changed)` : ""}`} className="border-b border-rule">
              <ul>{others.map(field)}</ul>
            </Disclosure>
          ) : null}
          {/* on a phone the results sit far below the fields: this line keeps the answer in sight while typing */}
          <p role="status" className="sticky bottom-3 mt-3 rounded-panel border border-rule-strong bg-sheet px-4 py-2.5 text-small shadow-overlay lg:static lg:sr-only">
            {out.margin_per_drink === null ? (
              "Fill in the numbers to see what a drink leaves."
            ) : (
              <>
                A drink leaves <span className="num font-medium">{money(out.margin_per_drink)}</span>.{" "}
                {out.break_even_drinks_per_day !== null ? (
                  <>
                    You need <span className="num font-medium">{count(out.break_even_drinks_per_day)}</span> drinks a day to cover your costs.
                  </>
                ) : out.staff_only_drinks_per_day !== null ? (
                  <>
                    You need <span className="num font-medium">{count(out.staff_only_drinks_per_day)}</span> drinks a day to pay the staff alone.
                  </>
                ) : null}
              </>
            )}
          </p>
        </form>

        {/* results: they stay in view on a wide screen while the fields scroll */}
        <div className="min-w-0 lg:sticky lg:top-20 lg:self-start">
          <p className="label">What it comes to</p>
          {out.status === "missing_inputs" ? (
            <EmptyState bare title="Fill in the numbers first" className="ruled mt-2 pt-4">
              The check needs a price, a cost for a drink, a wage and your opening hours.
            </EmptyState>
          ) : out.status === "no_margin" ? (
            <EmptyState bare title="At this price a drink leaves nothing" className="ruled mt-2 pt-4">
              Ingredients, the cup and card fees take the whole price. Raise the price or lower the cost of a drink.
            </EmptyState>
          ) : (
            <dl className="mt-2">
              {ordered.filter((o) => !isLate(o.id)).map((o) => {
                const v = out[o.id as OutKey];
                const waits = v === null || v === undefined;
                const answer = o.id === ANSWER;
                return (
                  <div key={o.id} className={cx("ruled grid grid-cols-[1fr_auto] items-baseline gap-x-4", answer ? "py-4 text-lead font-medium" : "py-3")}>
                    <dt className="min-w-0 [overflow-wrap:anywhere]">{o.label}</dt>
                    <dd className={cx("text-right", waits && "font-normal text-ink-muted")}>
                      {waits ? (
                        needsRent ? "Add your rent" : "Not known"
                      ) : (
                        <>
                          <Mono className="font-medium">{shown(o.unit, v as number)[0]}</Mono>
                          {shown(o.unit, v as number)[1] ? <span className="text-ink-muted"> {shown(o.unit, v as number)[1]}</span> : null}
                        </>
                      )}
                    </dd>
                  </div>
                );
              })}
            </dl>
          )}
          {out.what_if.length > 0 ? (
            <Disclosure label="If you moved the price">
              <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label="If you moved the price, scrolls sideways">
                <table className="w-full text-left">
                  <caption className="sr-only">The same check at a lower price, your price and a higher price</caption>
                  <thead>
                    <tr className="text-small text-ink-muted">
                      <th scope="col" className="py-2 pr-4 font-medium">Price</th>
                      <th scope="col" className="py-2 pr-4 text-right font-medium">A drink leaves</th>
                      <th scope="col" className="py-2 text-right font-medium">{needsRent ? "Drinks a day, staff only" : "Drinks a day to cover costs"}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {out.what_if.map((w) => {
                      const drinks = needsRent ? w.staff_only_drinks_per_day : w.break_even_drinks_per_day;
                      const now = w.price_change === 0;
                      return (
                        <tr key={w.price_change} className={cx("ruled", now && "font-medium")}>
                          <th scope="row" className={cx("py-2.5 pr-4", now ? "font-medium" : "font-normal")}>
                            <span className="figure">{money(w.drink_price)}</span>
                            {now ? <span className="block text-small font-normal text-ink-muted">your price</span> : null}
                          </th>
                          <td className="figure py-2.5 pr-4 text-right">{money(w.margin_per_drink)}</td>
                          <td className="py-2.5 text-right">{drinks === null ? <span className="text-ink-muted">Not known</span> : <span className="figure">{count(drinks)}</span>}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Disclosure>
          ) : null}
        </div>
      </div>

      {/* evidence beside the late-hour bar: never a forecast */}
      <div className="ruled mt-6 grid gap-x-6 gap-y-2 py-4 sm:grid-cols-[10rem_1fr]">
        <p className="label">Late hours</p>
        <div className="min-w-0">
          <p className="font-medium">
            {out.late_hour_break_even_drinks === null
              ? "Fill in the numbers above to see the bar for a late hour."
              : `Each extra late hour needs about ${count(out.late_hour_break_even_drinks)} drinks to pay for its staff.`}{" "}
            {check.late_evidence.line}
          </p>
          <Disclosure label="Late-hour numbers and evidence" className="mt-2">
            <dl>
              {ordered.filter((o) => isLate(o.id)).map((o) => {
                const v = out[o.id as OutKey];
                const waits = v === null || v === undefined;
                return (
                  <div key={o.id} className="ruled grid grid-cols-[1fr_auto] items-baseline gap-x-4 py-2.5">
                    <dt className="min-w-0 [overflow-wrap:anywhere]">{o.label}</dt>
                    <dd className={cx("text-right", waits && "text-ink-muted")}>
                      {waits ? (
                        "Not known"
                      ) : (
                        <>
                          <Mono className="font-medium">{shown(o.unit, v as number)[0]}</Mono>
                          {shown(o.unit, v as number)[1] ? <span className="text-ink-muted"> {shown(o.unit, v as number)[1]}</span> : null}
                        </>
                      )}
                    </dd>
                  </div>
                );
              })}
            </dl>
            <ul className="text-ink-muted">
              {[check.late_evidence.busy_sentence, check.late_evidence.mentions_sentence, check.late_evidence.open_late_sentence]
                .filter((x): x is string => Boolean(x))
                .map((x) => (
                  <li key={x} className="ruled py-2">{x}</li>
                ))}
            </ul>
            {check.late_evidence.busy_note ? <p className="ruled py-2 text-small text-ink-muted">{check.late_evidence.busy_note}</p> : null}
          </Disclosure>
        </div>
      </div>
      <Disclosure label="How this is counted" className="border-b border-rule">
        <ul className="text-small text-ink-muted">
          {check.notes.map((n) => (
            <li key={n} className="py-0.5">{n}</li>
          ))}
        </ul>
      </Disclosure>
    </Sheet>
  );
}
