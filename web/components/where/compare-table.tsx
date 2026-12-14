"use client";

// Every number behind the ranking: one row per neighborhood, every measure in plain words. Any column sorts.
// It opens from "See all the numbers", at the page's full width. Shares show the raw count
// ("17 of 20"); the score uses the share pulled toward the average, and the note says so.
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowDown, ArrowUp, ArrowUpDown, Check, MapPin } from "lucide-react";
import type { WhereNeighborhood } from "@/lib/where";
import type { Ranked } from "@/lib/rank";
import { count, cx, oneDecimal } from "@/lib/format";
import { SureMeter } from "@/components/core/chips";
import { Figures, Mono } from "@/components/core/figures";
import { HoodName } from "@/components/where/ranked-cards";
import { Sheet, stateView, type StateProps } from "@/components/core/states";

type Col = { id: string; label: string; value: (n: WhereNeighborhood, r?: Ranked) => number | null; numeric?: boolean };

const COLS: Col[] = [
  { id: "rank", label: "Rank", value: (_n, r) => r?.rank ?? null },
  { id: "shops", label: "Shops", value: (n) => n.measures.shop_count },
  { id: "rating", label: "Typical rating", value: (n) => n.measures.median_rating },
  { id: "leaders", label: "Strong leaders", value: (n) => n.measures.strong_leaders },
  { id: "late", label: "Open late", value: (n) => n.measures.open_past_10pm_weeknights },
  { id: "below", label: "Rated below typical", value: (n) => n.measures.well_known_below_typical },
  { id: "residents", label: "Residents", value: (n) => n.measures.residents },
  { id: "age", label: "Median age", value: (n) => n.measures.median_age },
  { id: "per10k", label: "Shops per 10,000", value: (n) => n.measures.shops_per_10k_residents },
  { id: "steady", label: "How steady", value: (n) => n.stability?.share ?? null },
];


function Cell({ col, n, r }: { col: Col; n: WhereNeighborhood; r?: Ranked }) {
  const m = n.measures;
  const none = <span className="font-sans text-ink-muted">Not known</span>;
  switch (col.id) {
    case "rank":
      return r ? <span className="font-medium">{r.rank}</span> : <span className="font-sans text-ink-muted"><span aria-hidden="true">–</span><span className="sr-only">Not ranked</span></span>;
    case "shops":
      return m.shop_count === null ? none : <>{m.shop_count}<span className="block font-sans text-small text-ink-muted">{m.rated_shops ?? 0} rated</span></>;
    case "rating":
      return m.median_rating === null ? none : <>{oneDecimal(m.median_rating)}</>;
    case "late":
      return m.open_past_10pm_weeknights === null ? none : <>{m.open_past_10pm_weeknights}<span className="font-sans"> of </span>{m.shops_with_hours}</>;
    case "below":
      if (m.well_known_below_typical === null) return none;
      // none of none is not zero: with no well-known shop there is nothing to rate
      if (!m.well_known_shops) return <span className="font-sans text-ink-muted">None<span className="sr-only"> well known</span></span>;
      return <>{m.well_known_below_typical}<span className="font-sans"> of </span>{m.well_known_shops}</>;
    case "residents":
      return m.residents === null ? none : <Mono>{count(m.residents)}</Mono>;
    case "age":
      return m.median_age === null ? none : <>{oneDecimal(m.median_age)}</>;
    case "per10k":
      return m.shops_per_10k_residents === null ? none : <>{oneDecimal(m.shops_per_10k_residents)}</>;
    case "steady":
      return n.stability ? <span className="font-sans"><Figures strong={false} text={n.stability.short} /></span> : <span className="font-sans text-ink-muted"><span aria-hidden="true">–</span><span className="sr-only">Not ranked</span></span>;
    default: {
      const v = col.value(n, r);
      return v === null ? none : <>{v}</>;
    }
  }
}

export function CompareTable({
  neighborhoods,
  ranking,
  selected,
  bestFit,
  onSelect,
  note,
  columnNotes = [],
  steadyLabel,
  reportHref,
  status = "ready",
  onRetry,
}: {
  neighborhoods: WhereNeighborhood[];
  /** The ranking for the weights in force (from rank.ts). Neighborhoods without enough data are not in it. */
  ranking: Ranked[];
  selected?: string | null;
  /** The engine's pick: marked in words, whatever the sliders say. */
  bestFit?: string | null;
  onSelect?: (name: string) => void;
  note?: string;
  /** What each column counts, with the engine's cut-offs (WhereView.measure_notes). */
  columnNotes?: string[];
  /** The head of the steadiness column, with the scan's own numbers ("Top 2, of 10 settings"; WhereView.stability_column). */
  steadyLabel?: string;
  /** Where a neighborhood's full report lives, when it has one. Without it no link is shown. */
  reportHref?: (slug: string) => string;
} & StateProps) {
  const [sort, setSort] = useState<{ id: string; dir: 1 | -1 }>({ id: "rank", dir: 1 });
  // the right edge fades while more columns wait there, and stops fading at the end
  const scroller = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState(false);
  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    const check = () => setMore(el.scrollLeft + el.clientWidth < el.scrollWidth - 4);
    check();
    el.addEventListener("scroll", check, { passive: true });
    // the table may start hidden (behind "See all the numbers"): its size changes when it opens
    const watch = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(check);
    watch?.observe(el);
    window.addEventListener("resize", check);
    return () => {
      el.removeEventListener("scroll", check);
      watch?.disconnect();
      window.removeEventListener("resize", check);
    };
  }, [neighborhoods.length]);
  const state = stateView({
    status: neighborhoods.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the comparison",
    errorBody: "The scan itself is saved. Try again to see the neighborhoods side by side.",
    lines: 6,
    emptyTitle: "No neighborhoods scanned yet",
    emptyBody: "Run a scan to compare neighborhoods for your idea.",
  });
  if (state) return state;
  const byName = new Map(ranking.map((r) => [r.name, r]));
  const col = COLS.find((c) => c.id === sort.id) ?? COLS[0];
  const rows = [...neighborhoods].sort((a, b) => {
    const va = col.value(a, byName.get(a.name)), vb = col.value(b, byName.get(b.name));
    if (va === null && vb === null) return a.name.localeCompare(b.name);
    if (va === null) return 1; // unknown always sinks to the bottom
    if (vb === null) return -1;
    return (va - vb) * sort.dir || a.name.localeCompare(b.name);
  });
  return (
    <Sheet>
      <h3 className="text-h3">All the numbers, side by side</h3>
      {note ? <p className="mt-1 max-w-[60ch] text-ink-muted">{note}</p> : null}
      <div
        ref={scroller}
        className={cx("relative mt-4 overflow-x-auto", more && "[mask-image:linear-gradient(to_right,black_calc(100%-3rem),transparent)]")}
        tabIndex={0}
        role="region"
        aria-label="Neighborhood comparison, scrolls sideways"
      >
        <table className="w-full min-w-[42rem] border-collapse text-left">
          <caption className="sr-only">One row per neighborhood, one column per measure. A column head sorts the table.</caption>
          <thead>
            <tr>
              <th scope="col" className="sticky left-0 z-10 w-32 min-w-32 bg-sheet py-2 pr-3 pl-1 align-bottom text-small font-medium text-ink-muted sm:w-40 sm:min-w-40 lg:w-60 lg:min-w-60">Neighborhood</th>
              {COLS.map((c) => {
                const on = sort.id === c.id;
                const Icon = !on ? ArrowUpDown : sort.dir === 1 ? ArrowUp : ArrowDown;
                return (
                  <th key={c.id} scope="col" aria-sort={on ? (sort.dir === 1 ? "ascending" : "descending") : "none"} className="py-2 pl-1.5 text-right align-bottom">
                    <button
                      type="button"
                      onClick={() => setSort((s) => ({ id: c.id, dir: s.id === c.id ? (s.dir === 1 ? -1 : 1) : 1 }))}
                      className={cx("inline-flex min-h-11 cursor-pointer items-end gap-1 text-right text-small font-medium hover:text-ink", on ? "text-ink" : "text-ink-muted")}
                    >
                      <span className="max-w-[4.75rem] lg:max-w-[6.5rem]">{c.id === "steady" && steadyLabel ? steadyLabel : c.label}</span>
                      <Icon aria-hidden="true" className="mb-0.5 size-3.5 shrink-0" />
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {rows.map((n) => {
              const r = byName.get(n.name);
              const on = selected === n.name;
              return (
                <tr key={n.name} className={cx("ruled", on && "bg-cobalt-wash", !r && "text-ink-muted")}>
                  <th scope="row" className={cx("sticky left-0 z-10 w-32 min-w-32 py-1 pr-3 pl-1 text-left align-top font-normal sm:w-40 sm:min-w-40 lg:w-60 lg:min-w-60", on ? "bg-cobalt-wash" : "bg-sheet")}>
                    {onSelect ? (
                      <button type="button" onClick={() => onSelect(n.name)} aria-pressed={on} className="inline-flex min-h-11 cursor-pointer items-center gap-1.5 text-left font-medium text-ink hover:text-cobalt">
                        <span>
                          <HoodName name={n.name} />
                          <span className="sr-only">, outline on the map</span>
                        </span>
                        <MapPin aria-hidden="true" className={cx("size-3.5 shrink-0", on ? "text-cobalt" : "text-ink-muted")} strokeWidth={1.75} />
                      </button>
                    ) : (
                      <span className="font-medium">
                        <HoodName name={n.name} />
                      </span>
                    )}
                    <span className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-small text-ink-muted">
                      {n.how_sure ? (
                        <span className="inline-flex items-center gap-1.5">
                          <SureMeter level={n.how_sure === "Thin" ? "thin" : "fair"} />
                          {n.how_sure === "Thin" ? `Thin: only ${n.measures.shop_count} ${n.measures.shop_count === 1 ? "shop" : "shops"}` : "Fair"}
                        </span>
                      ) : null}
                      {n.polygon_label ? <span>{n.polygon_label}</span> : null}
                      {/* not ranked: the row stays, greyed, and says why */}
                      {!r ? <span>Not ranked. {n.not_enough_data.join(" ")}</span> : null}
                    </span>
                    {bestFit === n.name ? (
                      <span className="mt-1 flex items-center gap-1 text-small font-medium text-ink">
                        <Check aria-hidden="true" className="size-3.5" strokeWidth={2.5} />
                        Best fit
                      </span>
                    ) : null}
                    {on ? <span className="mt-1 block text-small font-medium text-cobalt">Outlined on the map</span> : null}
                    {n.full_report_slug && reportHref ? (
                      <Link href={reportHref(n.full_report_slug)} aria-label={`Read the full report for ${n.name}`} className="link inline-flex min-h-11 w-fit items-center text-small">
                        Read the full report
                      </Link>
                    ) : null}
                  </th>
                  {COLS.map((c) => (
                    <td key={c.id} className="figure py-3.5 pl-1.5 text-right align-top whitespace-nowrap">
                      <Cell col={c} n={n} r={r} />
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {more ? <p className="mt-2 text-small text-ink-muted">More columns to the right: scroll the table sideways.</p> : null}
      {columnNotes.length > 0 ? (
        <ul className="ruled mt-2 pt-3 text-small text-ink-muted">
          {columnNotes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      ) : null}
    </Sheet>
  );
}
