"use client";

// When the area's shops are busy: one row per weekday, one cell per hour.
// A darker cell is a busier hour, relative to each shop's own peak (never visitor counts).
// Each cell also knows how many shops are open with data at that hour; a cell that rests on one or two
// shops is dotted, and pointing at any cell reads it out in words.
import { useState } from "react";
import type { BusyHours } from "@/lib/report";
import { cx } from "@/lib/format";
import { SourceList } from "@/components/core/proof-drawer";
import { Sheet, stateView, type StateProps } from "@/components/core/states";

const WORDS = ["Very quiet", "Quiet", "Moderate", "Fairly busy", "Busy", "Busiest"];
const FEW_SHOPS = 3;

/** "10 AM" -> "10a", for the narrow column heads; the full label is read to a screen reader */
function shortHour(label: string): string {
  return label.replace(" AM", "a").replace(" PM", "p");
}

/** 0 to 100 -> step 1 to 6 on the sequential scale */
export function seqStep(busyness: number): number {
  return Math.min(6, Math.max(1, Math.floor(busyness / (100 / 6)) + 1));
}

export function BusyHoursStrip({ busy, status = "ready", onRetry }: { busy: BusyHours | null } & StateProps) {
  const [picked, setPicked] = useState<string | null>(null);
  const state = stateView({
    status: busy && busy.available && busy.days.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the busy hours",
    errorBody: "The shops and their opening hours are still listed. Try again to see when they are busy.",
    lines: 5,
    emptyTitle: "No busy-hours data for these shops",
    emptyBody: busy?.summary ?? "Google shows busy hours only for some shops. None of the shops here has them.",
  });
  if (state || !busy) return state;
  const hours = [...new Set(busy.days.flatMap((d) => d.hours.map((h) => h.hour)))].sort((a, b) => a - b);
  const labelOf = new Map(busy.days.flatMap((d) => d.hours.map((h) => [h.hour, h.label] as const)));
  const cells = busy.days.flatMap((d) => d.hours.map((h) => ({ ...h, day: d.day, key: `${d.day}-${h.hour}` })));
  const busiest = cells.reduce((a, b) => (b.busyness > a.busyness ? b : a), cells[0]);
  const shown = cells.find((c) => c.key === picked) ?? busiest;
  const dayNames = busy.days.map((d) => d.day);
  const has = new Set(cells.map((c) => c.key));
  /** Arrow keys walk the grid: left and right by hour, up and down by day, skipping hours with no data. */
  const move = (e: React.KeyboardEvent, day: string, hour: number) => {
    const step = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0] }[e.key];
    if (!step) return;
    e.preventDefault();
    let di = dayNames.indexOf(day), hi = hours.indexOf(hour);
    for (let n = 0; n < hours.length + dayNames.length; n++) {
      di += step[0];
      hi += step[1];
      if (di < 0 || di >= dayNames.length || hi < 0 || hi >= hours.length) return;
      const key = `${dayNames[di]}-${hours[hi]}`;
      if (has.has(key)) {
        setPicked(key);
        document.getElementById(`busy-${key}`)?.focus();
        return;
      }
    }
  };
  return (
    <Sheet>
      <h3 className="text-h3">When shops here are busy</h3>
      <p className="mt-1 max-w-[65ch] text-ink-muted">
        {busy.summary} {busy.note}
      </p>
      <div className="relative mt-5 overflow-x-auto [mask-image:linear-gradient(to_right,black_calc(100%-1.5rem),transparent)] sm:[mask-image:none]">
        <table className="w-full min-w-[25rem] table-fixed border-separate border-spacing-[2px] sm:min-w-0 sm:border-spacing-[3px]">
          <caption className="sr-only">Busyness by weekday and hour, from 0 to 100 against each shop’s own peak, with the number of shops open. Use the arrow keys to move between hours.</caption>
          <thead>
            <tr>
              <th scope="col" className="w-12 text-left text-small font-medium text-ink-muted sm:w-28">Day</th>
              {hours.map((h, i) => (
                <th key={h} scope="col" className="figure overflow-visible text-left text-small font-normal whitespace-nowrap text-ink-faint">
                  <span aria-hidden="true">{i % 3 === 0 ? shortHour(labelOf.get(h) ?? "") : ""}</span>
                  <span className="sr-only">{labelOf.get(h)}</span>
                </th>
              ))}
              <th scope="col" className="hidden w-16 pl-3 text-left text-small font-medium text-ink-muted sm:table-cell">Peak</th>
            </tr>
          </thead>
          <tbody>
            {busy.days.map((d) => {
              const byHour = new Map(d.hours.map((h) => [h.hour, h]));
              return (
                <tr key={d.day}>
                  <th scope="row" className="text-left font-normal whitespace-nowrap">
                    <span className="sm:hidden">{d.day.slice(0, 3)}</span>
                    <span className="hidden sm:inline">{d.day}</span>
                  </th>
                  {hours.map((h) => {
                    const cell = byHour.get(h);
                    const key = `${d.day}-${h}`;
                    if (!cell)
                      return (
                        <td key={h} className="h-7 rounded-[3px] border border-dashed border-rule">
                          <span className="sr-only">No data</span>
                        </td>
                      );
                    const step = seqStep(cell.busyness);
                    const few = cell.shops < FEW_SHOPS;
                    return (
                      <td key={h} className="p-0">
                        <button
                          type="button"
                          id={`busy-${key}`}
                          tabIndex={shown.key === key ? 0 : -1}
                          onMouseEnter={() => setPicked(key)}
                          onFocus={() => setPicked(key)}
                          onClick={() => setPicked(key)}
                          onKeyDown={(e) => move(e, d.day, h)}
                          aria-label={`${d.day}, ${cell.label}: ${cell.busyness} of 100, ${cell.shops} ${cell.shops === 1 ? "shop" : "shops"} open`}
                          aria-pressed={shown.key === key}
                          className={cx("relative block h-7 w-full cursor-pointer rounded-[3px]", shown.key === key && "outline-2 outline-offset-1 outline-cobalt")}
                          style={{ background: `var(--seq-${step})` }}
                        >
                          {few ? (
                            <span aria-hidden="true" className="absolute top-1/2 left-1/2 size-1.5 -translate-1/2 rounded-full" style={{ background: step > 3 ? "var(--sheet)" : "var(--ink)" }} />
                          ) : null}
                        </button>
                      </td>
                    );
                  })}
                  <td className="figure hidden pl-3 text-small whitespace-nowrap text-ink-muted sm:table-cell">{d.peak_label ?? "Not known"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="ruled mt-4 pt-3" aria-live="polite">
        <span className="font-medium">
          {shown.day}, {shown.label}:
        </span>{" "}
        <span className="figure">{shown.busyness}%</span> of each shop’s own peak ({WORDS[seqStep(shown.busyness) - 1].toLowerCase()}), from{" "}
        <span className="figure">{shown.shops}</span> {shown.shops === 1 ? "shop" : "shops"} open with data.
        {shown.shops < FEW_SHOPS ? <span className="text-ink-muted"> Thin: only {shown.shops} {shown.shops === 1 ? "shop" : "shops"}.</span> : null}
      </p>
      <ul className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-small text-ink-muted">
        <li className="inline-flex items-center gap-2">
          Quiet
          <span aria-hidden="true" className="inline-flex gap-[3px]">
            {[1, 2, 3, 4, 5, 6].map((s) => (
              <span key={s} className="h-3.5 w-5 rounded-[2px]" style={{ background: `var(--seq-${s})` }} />
            ))}
          </span>
          Busy
        </li>
        <li className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="relative h-3.5 w-5 rounded-[2px] bg-seq-2">
            <span className="absolute top-1/2 left-1/2 size-1.5 -translate-1/2 rounded-full bg-ink" />
          </span>
          Fewer than {FEW_SHOPS} shops open
        </li>
        <li className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="h-3.5 w-5 rounded-[2px] border border-dashed border-rule-strong" />
          No data
        </li>
      </ul>
      {busy.late_sentence ? (
        <div className="ruled mt-5 grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
          <p className="label">After 9 PM</p>
          <div className="min-w-0">
            <p>{busy.late_sentence}</p>
            {busy.late_shops.length > 0 ? (
              <ul className="mt-2">
                {busy.late_shops.map((s) => (
                  <li key={s.shop} className="ruled flex items-baseline justify-between gap-4 py-2 text-small">
                    <span className="min-w-0 [overflow-wrap:anywhere]">{s.shop}</span>
                    <span className="shrink-0 text-ink-muted">
                      <span className="figure text-ink">{s.busyness}%</span> of its own peak
                    </span>
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        </div>
      ) : null}
      <SourceList sources={busy.sources} className="mt-1" />
    </Sheet>
  );
}
