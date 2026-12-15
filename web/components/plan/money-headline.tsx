"use client";

// The money headline: how many drinks a day cover the costs at the suggested price. Rent is the owner's
// own number, so it starts empty; until it is filled the card shows what the staff alone takes and says
// rent comes on top. The arithmetic is web/lib/money.ts and nothing else. A bar to clear, not a forecast.

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import type { MoneyCheck } from "@/lib/report";
import { moneyCheck } from "@/lib/money";
import { count, cx, dollars, money } from "@/lib/format";
import { CountUp } from "@/components/core/count-up";
import { Num } from "@/components/core/figures";
import { Sheet, stateView, type StateProps } from "@/components/core/states";
import { useKeptRent } from "@/components/plan/kept-rent";
import { useEffect, useState } from "react";

/** The answer, read out once typing pauses for 700 ms, not on every keystroke. */
function Announce({ text, wait = 700 }: { text: string; wait?: number }) {
  const [said, setSaid] = useState(text);
  useEffect(() => {
    const t = window.setTimeout(() => setSaid(text), wait);
    return () => window.clearTimeout(t);
  }, [text, wait]);
  return (
    <span className="sr-only" role="status">
      {said}
    </span>
  );
}

const RENT = "rent_per_month";

export function MoneyHeadline({
  check,
  detailHref,
  status = "ready",
  onRetry,
}: {
  check: MoneyCheck | null;
  /** Where the full money check lives: every input, with its source. */
  detailHref?: string;
} & StateProps) {
  // the rent typed here is kept for this visit, so the full money check opens with it (never sent anywhere)
  const [rent, keep] = useKeptRent();
  const state = stateView({
    status: check && check.available ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the money check",
    errorBody: "Nothing you typed was sent anywhere. Try again to load the starting numbers.",
    lines: 4,
    emptyTitle: "The money check needs a price first",
    emptyBody: "It starts from the price tip. This report found no posted prices to base one on.",
  });
  if (state || !check) return state;
  const rentInput = check.inputs.find((i) => i.id === RENT);
  const price = check.inputs.find((i) => i.id === "drink_price");
  const typed = rent.trim();
  const n = typed === "" ? null : Number(typed);
  const bad = typed !== "" && !(Number.isFinite(n) && (n as number) >= 0);
  const out = moneyCheck(check.inputs.map((i) => ({ id: i.id, value: i.id === RENT ? (bad ? null : n) : i.value })));
  const full = out.break_even_drinks_per_day;
  const staff = out.staff_only_drinks_per_day;
  const answer =
    full !== null
      ? `You need ${count(full)} drinks a day to cover your costs${price?.shown ? ` at ${price.shown}` : ""}.`
      : staff !== null
        ? `You need ${count(staff)} drinks a day to pay the staff alone${price?.shown ? ` at ${price.shown}` : ""}. Rent comes on top.`
        : "";
  const label = (id: string, fallback: string) => check.outputs.find((o) => o.id === id)?.label ?? fallback;
  const rows = [
    out.margin_per_drink !== null ? { label: label("margin_per_drink", "What a drink leaves"), figure: money(out.margin_per_drink), after: "" } : null,
    out.labor_per_month !== null ? { label: label("labor_per_month", "Staff cost a month"), figure: dollars(out.labor_per_month), after: "a month" } : null,
    // once rent is in, the headline is the full figure, so the staff-only one moves down here
    full !== null && staff !== null ? { label: label("staff_only_drinks_per_day", "Drinks a day to pay the staff alone"), figure: count(staff), after: "a day" } : null,
  ].filter((r): r is { label: string; figure: string; after: string } => r !== null);
  return (
    <Sheet className="flex flex-col">
      <p className="font-display text-h3">The money check</p>
      {/* the answer changes as rent is typed; a screen reader hears it once the typing pauses (below) */}
      <Announce text={answer} />
      <p className="mt-4">
        {full !== null ? (
          <>
            <span className="block text-lead font-medium">You need</span>
            <CountUp value={full} format={count} className="num mt-1 block font-display text-display leading-none text-strong" />
            <span className="mt-2 block text-lead font-medium">drinks a day to cover your costs{price?.shown ? ` at ${price.shown}` : ""}.</span>
          </>
        ) : staff !== null ? (
          <>
            <span className="block text-lead font-medium">You need</span>
            <CountUp value={staff} format={count} className="num mt-1 block font-display text-display leading-none text-strong" />
            <span className="mt-2 block text-lead font-medium">drinks a day to pay the staff alone{price?.shown ? ` at ${price.shown}` : ""}. Rent comes on top.</span>
          </>
        ) : (
          <span className="block text-lead font-medium">Open the full money check to fill in the numbers.</span>
        )}
      </p>
      <p className="mt-2 text-muted">{check.line}</p>
      {rentInput ? (
        <div className="ruled mt-5 pt-4">
          <label htmlFor="headline-rent" className="font-medium">
Your {rentInput.label.toLowerCase()} <span className="font-normal text-muted">(try any figure)</span>
          </label>
          <div className="mt-2 flex items-center gap-1.5">
            <span aria-hidden="true" className="num text-muted">$</span>
            <input
              id="headline-rent"
              type="number"
              inputMode="decimal"
              min={0}
              step={100}
              value={rent}
              placeholder="Yours"
              aria-invalid={bad || undefined}
              aria-describedby="headline-rent-note"
              onChange={(e) => keep(e.target.value)}
              className={cx(
                "num h-11 w-36 rounded-control border bg-page px-3 text-right placeholder:font-sans placeholder:text-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt",
                bad ? "border-risk-edge" : typed === "" ? "border-dashed border-cobalt" : "border-border-strong",
              )}
            />
            <span aria-hidden="true" className="text-small text-muted">a month</span>
          </div>
          <p id="headline-rent-note" className="mt-2 text-small text-muted">
            {bad ? <span className="text-risk">Enter a number, zero or more. </span> : null}
            {rentInput.hint}
          </p>
        </div>
      ) : null}
      {/* the figures behind the headline, under the report's own labels */}
      <dl className="mt-4">
        {rows.map((r) => (
          <div key={r.label} className="ruled flex items-baseline justify-between gap-4 py-3">
            <dt className="min-w-0 [overflow-wrap:anywhere]">{r.label}</dt>
            <dd className="shrink-0 text-right">
              <Num className="font-medium">{r.figure}</Num>
              {r.after ? <span className="text-muted"> {r.after}</span> : null}
            </dd>
          </div>
        ))}
      </dl>
      {detailHref ? (
        <p className="ruled mt-auto pt-2">
          <Link href={detailHref} className="link inline-flex min-h-11 items-center gap-1.5 font-medium">
            Open the full money check
            <ArrowRight aria-hidden="true" className="size-4 text-muted" />
          </Link>
        </p>
      ) : null}
    </Sheet>
  );
}
