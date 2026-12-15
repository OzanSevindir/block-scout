"use client";

// When the area's shops are busy: one row per weekday, one cell per hour.
// A hotter cell is a busier hour, on six heat steps from very quiet (light green) to busiest (dark red),
// relative to each shop's own peak (never visitor counts). The steps also darken one by one, so the order holds
// without colour, and the busiest hour is named in words under the strip.
// Each cell also knows how many shops are open with data at that hour; a cell that rests on too few
// shops is dotted, and pointing at any cell reads it out in words. Below a laptop the day and the hour can also
// be picked from two full-size lists, because a cell is smaller than a fingertip.
import { useEffect, useId, useRef, useState } from "react";
import type { BusyHours } from "@/lib/report";
import { cx } from "@/lib/format";
import { SourceList } from "@/components/core/proof-drawer";
import { Sheet, stateView, type StateProps } from "@/components/core/states";

const WORDS = ["Very quiet", "Quiet", "Moderate", "Fairly busy", "Busy", "Busiest"];

/** "10 AM" -> "10a", for the narrow column heads; the full label is read to a screen reader */
function shortHour(label: string): string {
  return label.replace(" AM", "a").replace(" PM", "p");
}

/** 0 to 100 -> step 1 to 6 on the heat scale */
export function seqStep(busyness: number): number {
  return Math.min(6, Math.max(1, Math.floor(busyness / (100 / 6)) + 1));
}

export function BusyHoursStrip({
  busy,
  title = "When shops here are busy",
  status = "ready",
  onRetry,
}: { busy: BusyHours | null; title?: string } & StateProps) {
  const [picked, setPicked] = useState<string | null>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const pickId = useId();
  // on a narrow screen the evening is off to the right: open the strip on the busiest hour
  useEffect(() => {
    const el = scroller.current;
    const cell = el?.querySelector<HTMLElement>('[tabindex="0"]');
    if (el && cell && el.scrollWidth > el.clientWidth) el.scrollLeft = Math.max(0, cell.offsetLeft + cell.offsetWidth - el.clientWidth + 12);
  }, []);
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
  const few = busy.thin_under_shops;
  const hours = [...new Set(busy.days.flatMap((d) => d.hours.map((h) => h.hour)))].sort((a, b) => a - b);
  const labelOf = new Map(busy.days.flatMap((d) => d.hours.map((h) => [h.hour, h.label] as const)));
  const cells = busy.days.flatMap((d) => d.hours.map((h) => ({ ...h, day: d.day, key: `${d.day}-${h.hour}` })));
  const busiest = cells.reduce((a, b) => (b.busyness > a.busyness ? b : a), cells[0]);
  const shown = cells.find((c) => c.key === picked) ?? busiest;
  const dayNames = busy.days.map((d) => d.day);
  const has = new Set(cells.map((c) => c.key));
  const go = (key: string) => {
    setPicked(key);
    document.getElementById(`busy-${key}`)?.focus();
  };
  /** Arrow keys walk the grid: left and right by hour, up and down by day, skipping hours with no data. Home and End jump along the day. */
  const move = (e: React.KeyboardEvent, day: string, hour: number) => {
    if (e.key === "Home" || e.key === "End") {
      const row = hours.filter((h) => has.has(`${day}-${h}`));
      if (row.length === 0) return;
      e.preventDefault();
      return go(`${day}-${e.key === "Home" ? row[0] : row[row.length - 1]}`);
    }
    const step = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0] }[e.key];
    if (!step) return;
    e.preventDefault();
    let di = dayNames.indexOf(day), hi = hours.indexOf(hour);
    for (let n = 0; n < hours.length + dayNames.length; n++) {
      di += step[0];
      hi += step[1];
      if (di < 0 || di >= dayNames.length || hi < 0 || hi >= hours.length) return;
      const key = `${dayNames[di]}-${hours[hi]}`;
      if (has.has(key)) return go(key);
    }
  };
  return (
    <Sheet>
      <h3 className="text-h3">{title}</h3>
      <p className="mt-1 max-w-[60ch] text-muted">
        {busy.summary} {busy.note}
      </p>
      {/* a cell is smaller than a fingertip, so below a laptop the same pick is offered as two full-size lists */}
      <div id={pickId} className="mt-4 flex flex-wrap items-end gap-x-4 gap-y-2 lg:hidden">
        <label className="grid gap-1 text-small font-medium text-muted">
          Day
          <select
            value={shown.day}
            onChange={(e) => {
              const day = e.target.value;
              const row = hours.filter((h) => has.has(`${day}-${h}`));
              // the same hour on the new day, or that day's nearest hour with data
              const hour = row.includes(shown.hour) ? shown.hour : row.reduce((a, b) => (Math.abs(b - shown.hour) < Math.abs(a - shown.hour) ? b : a), row[0]);
              if (hour !== undefined) setPicked(`${day}-${hour}`);
            }}
            className="h-11 min-w-32 cursor-pointer rounded-control border border-border-strong bg-page px-3 text-body font-normal text-strong"
          >
            {dayNames.map((d) => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>
        </label>
        <label className="grid gap-1 text-small font-medium text-muted">
          Hour
          <select
            value={shown.hour}
            onChange={(e) => setPicked(`${shown.day}-${e.target.value}`)}
            className="h-11 min-w-28 cursor-pointer rounded-control border border-border-strong bg-page px-3 text-body font-normal text-strong"
          >
            {hours.filter((h) => has.has(`${shown.day}-${h}`)).map((h) => (
              <option key={h} value={h}>{labelOf.get(h)}</option>
            ))}
          </select>
        </label>
      </div>
      {/* on a narrow screen the strip scrolls sideways under a pinned day column */}
      <div ref={scroller} data-tap-equivalent={pickId} className="relative mt-4 overflow-x-auto pb-1" tabIndex={-1}>
        <table
          role="grid"
          aria-label="Busyness by weekday and hour, from 0 to 100 against each shop’s own peak, with the number of shops open. Arrow keys move between hours."
          className="w-full min-w-(--strip-min) table-fixed border-separate border-spacing-[2px] md:min-w-0 sm:border-spacing-[3px]"
          style={{ "--strip-min": `calc(3.5rem + ${hours.length} * 1.625rem)` } as React.CSSProperties}
        >
          <thead>
            <tr>
              <th scope="col" className="sticky left-0 z-10 w-12 bg-page text-left text-small font-medium text-muted md:w-28">Day</th>
              {hours.map((h, i) => (
                <th key={h} scope="col" className="num overflow-visible text-left text-small font-normal whitespace-nowrap text-muted">
                  <span aria-hidden="true">{i % 3 === 0 ? shortHour(labelOf.get(h) ?? "") : ""}</span>
                  <span className="sr-only">{labelOf.get(h)}</span>
                </th>
              ))}
              <th scope="col" className="hidden w-16 pl-3 text-left text-small font-medium text-muted md:table-cell">Peak</th>
            </tr>
          </thead>
          <tbody>
            {busy.days.map((d) => {
              const byHour = new Map(d.hours.map((h) => [h.hour, h]));
              return (
                <tr key={d.day}>
                  <th scope="row" className="sticky left-0 z-10 bg-page text-left font-normal whitespace-nowrap">
                    <span className="md:hidden">{d.day.slice(0, 3)}</span>
                    <span className="hidden md:inline">{d.day}</span>
                  </th>
                  {hours.map((h) => {
                    const cell = byHour.get(h);
                    const key = `${d.day}-${h}`;
                    if (!cell)
                      return (
                        <td key={h} role="gridcell" className="h-7 rounded-mark border border-dashed border-border-strong">
                          <span className="sr-only">No data</span>
                        </td>
                      );
                    const step = seqStep(cell.busyness);
                    const thin = cell.shops < few;
                    return (
                      <td key={h} role="gridcell" aria-selected={shown.key === key} className="p-0">
                        <button
                          type="button"
                          id={`busy-${key}`}
                          tabIndex={shown.key === key ? 0 : -1}
                          onMouseEnter={() => setPicked(key)}
                          onFocus={() => setPicked(key)}
                          onClick={() => setPicked(key)}
                          onKeyDown={(e) => move(e, d.day, h)}
                          aria-label={`${d.day}, ${cell.label}: ${cell.busyness} of 100, ${cell.shops} ${cell.shops === 1 ? "shop" : "shops"} open`}
                          className={cx(
                            // the inner edge keeps a quiet hour visible on white, and apart from an hour with no data.
                            // Picked: a white ring inside a strong ring, which shows on every step (cobalt on red does not)
                            "relative block h-7 w-full cursor-pointer rounded-mark focus-visible:outline-offset-1",
                            shown.key === key ? "cell-picked" : "edge-in",
                          )}
                          style={{ background: `var(--heat-${step})` }}
                        >
                          {thin ? (
                            <span aria-hidden="true" className={cx("absolute top-1/2 left-1/2 size-1.5 -translate-1/2 rounded-full", step > 4 ? "bg-on-solid" : "bg-strong")} />
                          ) : null}
                        </button>
                      </td>
                    );
                  })}
                  <td className="hidden pl-3 text-small whitespace-nowrap text-muted md:table-cell">
                    {d.peak_label ? <span className="num">{d.peak_label}</span> : "Not known"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="mt-2 text-small text-muted md:hidden">Scroll the strip sideways for the other hours.</p>
      <p className="ruled mt-4 pt-3">
        <span className="font-medium">
          {shown.day}, {shown.label}:
        </span>{" "}
        <span className="num">{shown.busyness}%</span> of each shop’s own peak ({WORDS[seqStep(shown.busyness) - 1].toLowerCase()}), from{" "}
        <span className="num">{shown.shops}</span> {shown.shops === 1 ? "shop" : "shops"} open with data.
        {shown.shops < few ? <span className="text-muted"> Thin: only {shown.shops} {shown.shops === 1 ? "shop" : "shops"}.</span> : null}
      </p>
      {/* all six steps, each with its word */}
      <ul className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-small text-muted">
        {WORDS.map((word, i) => (
          <li key={word} className="inline-flex items-center gap-1.5">
            <span aria-hidden="true" className="h-3.5 w-5 rounded-mark edge-in" style={{ background: `var(--heat-${i + 1})` }} />
            {word}
          </li>
        ))}
      </ul>
      <ul className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-small text-muted">
        <li className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="relative h-3.5 w-5 rounded-mark bg-heat-2 edge-in">
            <span className="absolute top-1/2 left-1/2 size-1.5 -translate-1/2 rounded-full bg-strong" />
          </span>
          Fewer than {few} shops open
        </li>
        <li className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="h-3.5 w-5 rounded-mark border border-dashed border-border-strong" />
          No data
        </li>
      </ul>
      {busy.late_sentence ? (
        <div className="ruled mt-5 grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
          <p className="label">{busy.late_label}</p>
          <div className="min-w-0">
            <p>{busy.late_sentence}</p>
            {busy.late_shops.length > 0 ? (
              <ul className="mt-2">
                {busy.late_shops.map((s) => (
                  <li key={s.shop} className="ruled flex items-baseline justify-between gap-4 py-2 text-small">
                    <span className="min-w-0 [overflow-wrap:anywhere]">{s.shop}</span>
                    <span className="shrink-0 text-muted">
                      <span className="num text-strong">{s.busyness}%</span> of its own peak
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
