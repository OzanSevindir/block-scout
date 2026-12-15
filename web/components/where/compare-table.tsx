"use client";

// Every number behind the ranking: one row per neighborhood, every measure in plain words. Any column sorts.
// It opens from "See all the numbers", at the page's full width. Shares show the raw count
// ("17 of 20"); the score uses the share pulled toward the average, and the note says so.
// The columns stand in two groups, the shops and the people. Rows are striped, and a whole row is the thing you
// point at, press or tab to. From a laptop up the head row stays under the report bar while the page scrolls;
// on a tablet the table scrolls sideways under its first column; on a phone each neighborhood is a card.
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowDown, ArrowUp, ArrowUpDown, MapPin } from "lucide-react";
import type { WhereNeighborhood } from "@/lib/where";
import type { Ranked } from "@/lib/rank";
import { count, cx, oneDecimal } from "@/lib/format";
import { SureMeter } from "@/components/core/chips";
import { Figures } from "@/components/core/figures";
import { ListRow, ListRows } from "@/components/core/list-row";
import { stateView, type StateProps } from "@/components/core/states";
import { SIGNALS, StatusChip } from "@/components/core/status";
import { RankBadge } from "@/components/market/markers";
import { HoodName } from "@/components/where/ranked-cards";

type Col = { id: string; label: string; value: (n: WhereNeighborhood, r?: Ranked) => number | null; group?: "shops" | "people" };

const COLS: Col[] = [
  { id: "rank", label: "Rank", value: (_n, r) => r?.rank ?? null },
  { id: "shops", label: "Shops", value: (n) => n.measures.shop_count, group: "shops" },
  { id: "rating", label: "Typical rating", value: (n) => n.measures.median_rating, group: "shops" },
  { id: "leaders", label: "Strong leaders", value: (n) => n.measures.strong_leaders, group: "shops" },
  { id: "late", label: "Open late", value: (n) => n.measures.open_past_10pm_weeknights, group: "shops" },
  { id: "below", label: "Rated below typical", value: (n) => n.measures.well_known_below_typical, group: "shops" },
  { id: "residents", label: "Residents", value: (n) => n.measures.residents, group: "people" },
  { id: "age", label: "Median age", value: (n) => n.measures.median_age, group: "people" },
  { id: "per10k", label: "Shops per 10,000", value: (n) => n.measures.shops_per_10k_residents, group: "people" },
  { id: "steady", label: "How steady", value: (n) => n.stability?.share ?? null },
];
// the two groups of columns, each under its own head
const GROUPS = [
  { id: "shops", label: "The shops" },
  { id: "people", label: "The people" },
] as const;
/** True for the first column of a group, and for the first one after a group: a hairline stands to its left. */
function starts(i: number): boolean {
  return i > 0 && COLS[i].group !== COLS[i - 1].group;
}

function Cell({ col, n, r, picked = false }: { col: Col; n: WhereNeighborhood; r?: Ranked; picked?: boolean }) {
  const m = n.measures;
  const none = <span className="text-muted">Not known</span>;
  const dash = (
    <span className="text-muted">
      <span aria-hidden="true">–</span>
      <span className="sr-only">Not ranked</span>
    </span>
  );
  switch (col.id) {
    case "rank":
      return r ? <RankBadge rank={r.rank} picked={picked} thin={n.how_sure === "Thin"} /> : dash;
    case "shops":
      return m.shop_count === null ? none : <>{m.shop_count}<span className="block text-small text-muted">{m.rated_shops ?? 0} rated</span></>;
    case "rating":
      return m.median_rating === null ? none : <>{oneDecimal(m.median_rating)}</>;
    case "late":
      return m.open_past_10pm_weeknights === null ? none : <>{m.open_past_10pm_weeknights} of {m.shops_with_hours}</>;
    case "below":
      if (m.well_known_below_typical === null) return none;
      // none of none is not zero: with no well-known shop there is nothing to rate
      if (!m.well_known_shops) return <span className="text-muted">None<span className="sr-only"> well known</span></span>;
      return <>{m.well_known_below_typical} of {m.well_known_shops}</>;
    case "residents":
      return m.residents === null ? none : <>{count(m.residents)}</>;
    case "age":
      return m.median_age === null ? none : <>{oneDecimal(m.median_age)}</>;
    case "per10k":
      return m.shops_per_10k_residents === null ? none : <>{oneDecimal(m.shops_per_10k_residents)}</>;
    case "steady":
      return n.stability ? <Figures strong={false} text={n.stability.short} /> : dash;
    default: {
      const v = col.value(n, r);
      return v === null ? none : <>{v}</>;
    }
  }
}

/** How sure, the polygon's kind and, for a neighborhood left out of the ranking, why. */
function HoodNotes({ n, ranked }: { n: WhereNeighborhood; ranked: boolean }) {
  return (
    <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-small text-muted">
      {n.how_sure ? (
        <span className="inline-flex items-center gap-1.5">
          <SureMeter level={n.how_sure === "Thin" ? "thin" : "fair"} />
          {n.how_sure === "Thin" ? `Thin: only ${n.measures.shop_count} ${n.measures.shop_count === 1 ? "shop" : "shops"}` : "Fair"}
        </span>
      ) : null}
      {n.polygon_label ? <span>{n.polygon_label}</span> : null}
      {/* not ranked: the row stays, muted, and says why */}
      {!ranked ? <span>Not ranked. {n.not_enough_data.join(" ")}</span> : null}
    </span>
  );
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
  const head = "text-small font-medium text-muted";
  const steady = steadyLabel ?? "How steady";
  return (
    <section className="card min-w-0">
      <div className="px-row-x pt-card">
        <h3 className="text-h3">All the numbers, side by side</h3>
        {note ? <p className="mt-1 max-w-[60ch] text-muted">{note}</p> : null}
      </div>

      {/* a phone: one card's worth of rows per neighborhood, in the order of the ranking */}
      <ul className="mt-4 sm:hidden">
        {[...neighborhoods]
          .sort((a, b) => (byName.get(a.name)?.rank ?? 99) - (byName.get(b.name)?.rank ?? 99) || a.name.localeCompare(b.name))
          .map((n) => {
            const r = byName.get(n.name);
            const on = selected === n.name;
            return (
              <li key={n.name} className={cx("border-t border-border py-row-y", on && "row-picked")}>
                <div className="flex items-start gap-3 px-row-x">
                  {r ? <RankBadge rank={r.rank} picked={on} thin={n.how_sure === "Thin"} className="mt-2.5" /> : null}
                  <div className="min-w-0">
                    {onSelect ? (
                      <button type="button" onClick={() => onSelect(n.name)} aria-pressed={on} className="inline-flex min-h-11 cursor-pointer items-center gap-1.5 text-left font-medium text-strong">
                        <span>
                          <HoodName name={n.name} />
                          <span className="sr-only">, outline on the map</span>
                        </span>
                        <MapPin aria-hidden="true" className={cx("size-4 shrink-0", on ? "fill-cobalt-wash text-cobalt" : "text-muted")} strokeWidth={1.75} />
                      </button>
                    ) : (
                      <p className="font-medium text-strong">
                        <HoodName name={n.name} />
                      </p>
                    )}
                    <HoodNotes n={n} ranked={Boolean(r)} />
                    {bestFit === n.name ? <StatusChip signal={SIGNALS.best_fit} className="mt-1">Best fit</StatusChip> : null}
                  </div>
                </div>
                {GROUPS.map((g) => (
                  <div key={g.id} className="mt-2">
                    <p className={cx("px-row-x", head)}>{g.label}</p>
                    <ListRows>
                      {COLS.filter((c) => c.group === g.id).map((c) => (
                        <ListRow key={c.id} className="row-pad border-t-0 py-1" title={<span className="font-normal text-text">{c.label}</span>} value={<span className="num"><Cell col={c} n={n} r={r} /></span>} />
                      ))}
                    </ListRows>
                  </div>
                ))}
                <ListRows className="mt-2">
                  <ListRow className="row-pad border-t-0 py-1" title={<span className="font-normal text-text">{steady}</span>} value={<span className="num"><Cell col={COLS[COLS.length - 1]} n={n} r={r} /></span>} />
                </ListRows>
                {n.full_report_slug && reportHref ? (
                  <Link href={reportHref(n.full_report_slug)} aria-label={`Read the full report for ${n.name}`} className="link mx-row-x inline-flex min-h-11 w-fit items-center text-small">
                    Read the full report
                  </Link>
                ) : null}
              </li>
            );
          })}
      </ul>

      {/* a tablet scrolls the table sideways under its first column; from a laptop up nothing scrolls, so the head row can stay under the report bar */}
      <div
        ref={scroller}
        className={cx("relative mt-4 hidden overflow-x-auto sm:block xl:overflow-visible", more && "max-xl:[mask-image:linear-gradient(to_right,black_calc(100%-3rem),transparent)]")}
        tabIndex={more ? 0 : undefined}
        role="group"
        aria-label="Neighborhood comparison"
      >
        <table className="w-full min-w-[62rem] border-separate border-spacing-0 text-left xl:min-w-0">
          <caption className="sr-only">One row per neighborhood, one column per measure, in two groups: the shops and the people. A column head sorts the table.</caption>
          <thead className="xl:sticky xl:top-(--sticky-top,0px) xl:z-20">
            {/* the two groups of columns, each named once */}
            <tr>
              <td className="sticky left-0 z-10 bg-surface-subtle" />
              <td className="bg-surface-subtle" />
              {GROUPS.map((g) => (
                <th key={g.id} scope="colgroup" colSpan={COLS.filter((c) => c.group === g.id).length} className={cx("border-l border-border bg-surface-subtle px-cell pt-row-y text-left", head)}>
                  {g.label}
                </th>
              ))}
              <td className="border-l border-border bg-surface-subtle" />
            </tr>
            <tr>
              <th scope="col" className={cx("sticky left-0 z-10 w-40 min-w-40 border-b border-border bg-surface-subtle py-row-y pr-cell pl-row-x align-bottom lg:w-60 lg:min-w-60", head)}>
                Neighborhood
              </th>
              {COLS.map((c, i) => {
                const on = sort.id === c.id;
                const Icon = !on ? ArrowUpDown : sort.dir === 1 ? ArrowUp : ArrowDown;
                return (
                  <th
                    key={c.id}
                    scope="col"
                    aria-sort={on ? (sort.dir === 1 ? "ascending" : "descending") : "none"}
                    className={cx("border-b border-border bg-surface-subtle px-cell py-row-y text-right align-bottom last:pr-row-x", starts(i) && "border-l")}
                  >
                    <button
                      type="button"
                      onClick={() => setSort((s) => ({ id: c.id, dir: s.id === c.id ? (s.dir === 1 ? -1 : 1) : 1 }))}
                      className={cx("inline-flex min-h-11 cursor-pointer items-end gap-1 text-right text-small font-medium hover:text-strong", on ? "text-strong" : "text-muted")}
                    >
                      <span className="max-w-[6.5rem]">{c.id === "steady" ? steady : c.label}</span>
                      <Icon aria-hidden="true" className="mb-0.5 size-3.5 shrink-0" />
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {rows.map((n, at) => {
              const r = byName.get(n.name);
              const on = selected === n.name;
              const stripe = at % 2 === 1 ? "bg-surface-subtle" : "bg-page";
              const cell = cx("border-t border-border transition-colors duration-(--duration-quick) group-hover:bg-neutral-tint", stripe);
              return (
                // the whole row is the target: pointing at it darkens it and turns the name cobalt, pressing it
                // anywhere picks it, and the ring of the name's own button is drawn round the row
                <tr
                  key={n.name}
                  onClick={onSelect ? (e) => !(e.target as HTMLElement).closest("a, button") && onSelect(n.name) : undefined}
                  className={cx("group", onSelect && "cursor-pointer", on && "cells-picked", "has-[button:focus-visible]:outline-2 has-[button:focus-visible]:-outline-offset-2 has-[button:focus-visible]:outline-cobalt", !r && "text-muted")}
                >
                  <th scope="row" className={cx("sticky left-0 z-10 w-40 min-w-40 py-row-y pr-cell pl-row-x text-left align-top font-normal lg:w-60 lg:min-w-60", cell)}>
                    {onSelect ? (
                      <button type="button" onClick={() => onSelect(n.name)} aria-pressed={on} className="inline-flex cursor-pointer items-center gap-1.5 text-left font-medium text-strong outline-none group-hover:text-cobalt">
                        <span>
                          <HoodName name={n.name} />
                          <span className="sr-only">, outline on the map</span>
                        </span>
                        <MapPin aria-hidden="true" className={cx("size-4 shrink-0", on ? "fill-cobalt-wash text-cobalt" : "text-muted")} strokeWidth={1.75} />
                      </button>
                    ) : (
                      <span className="font-medium text-strong">
                        <HoodName name={n.name} />
                      </span>
                    )}
                    <span className="mt-1 block">
                      <HoodNotes n={n} ranked={Boolean(r)} />
                    </span>
                    {bestFit === n.name ? <StatusChip signal={SIGNALS.best_fit} className="mt-1.5">Best fit</StatusChip> : null}
                    {on ? <span className="mt-1 block text-small font-medium text-cobalt">Outlined on the map</span> : null}
                    {n.full_report_slug && reportHref ? (
                      <Link href={reportHref(n.full_report_slug)} aria-label={`Read the full report for ${n.name}`} className="link inline-flex min-h-11 w-fit items-center text-small">
                        Read the full report
                      </Link>
                    ) : null}
                  </th>
                  {COLS.map((c, i) => (
                    <td key={c.id} className={cx("num px-cell py-row-y text-right align-top whitespace-nowrap last:pr-row-x", cell, starts(i) && "border-l")}>
                      <span className={c.id === "rank" ? "inline-flex justify-end" : undefined}>
                        <Cell col={c} n={n} r={r} picked={on} />
                      </span>
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="border-t border-border px-row-x pb-card">
        {more ? <p className="mt-2 hidden text-small text-muted sm:block xl:hidden">More columns to the right: scroll the table sideways.</p> : null}
        {columnNotes.length > 0 ? (
          <ul className="pt-3 text-small text-muted">
            {columnNotes.map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
        ) : null}
      </div>
    </section>
  );
}
