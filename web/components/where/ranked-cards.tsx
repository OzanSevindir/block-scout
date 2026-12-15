"use client";

// The ranking as cards: one per ranked neighborhood, two to a row from a laptop up and one to a row on a
// phone. Each says its rank, how it does on the three groups, how sure we are, its take and how steady its
// place is. Neighborhoods without enough data stay on the page in one quieter list, each with the reason.
import { Fragment, useLayoutEffect, useRef, type ReactNode } from "react";
import Link from "next/link";
import { ArrowRight, MapPin } from "lucide-react";
import type { WeightGroup, WhereNeighborhood } from "@/lib/where";
import type { GroupId, Ranked } from "@/lib/rank";
import { cx } from "@/lib/format";
import { SureMeter } from "@/components/core/chips";
import { ListRow, ListRows } from "@/components/core/list-row";
import { Sheet, stateView, type StateProps } from "@/components/core/states";
import { SIGNALS, StatusChip } from "@/components/core/status";
import { RankBadge } from "@/components/market/markers";
import { RankStability } from "@/components/where/rank-stability";

/** A neighborhood's name, which may wrap after a slash or between words and never inside a word. */
export function HoodName({ name }: { name: string }) {
  const parts = name.split("/");
  return (
    <>
      {parts.map((p, i) => (
        <Fragment key={i}>
          {p}
          {i < parts.length - 1 ? (
            <>
              /<wbr />
            </>
          ) : null}
        </Fragment>
      ))}
    </>
  );
}

/** A neighborhood's evidence in the report's words: "Fair", or "Thin: only 5 shops". */
export function HoodSure({ hood }: { hood: WhereNeighborhood }) {
  if (!hood.how_sure) return null;
  const thin = hood.how_sure === "Thin";
  const shops = hood.measures.shop_count;
  return (
    <span className="inline-flex items-center gap-1.5 text-small text-muted">
      <SureMeter level={thin ? "thin" : "fair"} />
      {thin && shops !== null ? `Thin: only ${shops} ${shops === 1 ? "shop" : "shops"}` : hood.how_sure}
    </span>
  );
}

/** A group score against the average of the ranked neighborhoods. Above it: a Good bar to the right of the
 *  line. Below it: a Careful bar to the left. The direction carries the meaning; the colour repeats it. The
 *  track is an outline, never a grey fill. */
export function GroupBar({ label, value, span }: { label: string; value: number; span: number }) {
  const half = Math.min(Math.abs(value) / span, 1) * 50;
  const word = value > 0 ? "above average" : value < 0 ? "below average" : "at the average";
  return (
    <div className="grid grid-cols-[7.5rem_minmax(0,1fr)] items-center gap-x-3 text-small">
      <span className="text-muted">{label}</span>
      <span className="relative block h-3 rounded-mark border border-border" role="img" aria-label={`${label}: ${word}`}>
        <span className="absolute -inset-y-1 left-1/2 w-px bg-border-strong" />
        <span
          className={cx("settle absolute inset-y-0 rounded-mark", value >= 0 ? "bg-good-edge" : "bg-careful-edge")}
          style={value >= 0 ? { left: "50%", width: `${half}%` } : { right: "50%", width: `${half}%` }}
        />
      </span>
    </div>
  );
}

/** "320ms" or "0.32s" (how a browser may hand back a time token) -> 320 */
function ms(value: string): number {
  const v = value.trim();
  const n = parseFloat(v);
  if (!Number.isFinite(n)) return 0;
  return v.endsWith("ms") ? n : v.endsWith("s") ? n * 1000 : n;
}

/**
 * When the order changes, each card glides from where it was to where it is (first, last, invert, play),
 * so a re-rank reads as a move and not as a reshuffle. Under reduced motion the cards simply change place.
 */
function useGlide(order: string) {
  const list = useRef<HTMLOListElement>(null);
  const was = useRef(new Map<string, { left: number; top: number }>());
  useLayoutEffect(() => {
    const el = list.current;
    if (!el) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const slow = ms(getComputedStyle(document.documentElement).getPropertyValue("--duration-slow")) || 320;
    const now = new Map<string, { left: number; top: number }>();
    // places within the list, so a line appearing above it moves no card
    const box = el.getBoundingClientRect();
    for (const card of Array.from(el.children) as HTMLElement[]) {
      const name = card.dataset.name ?? "";
      const r = card.getBoundingClientRect();
      const at = { left: Math.round(r.left - box.left), top: Math.round(r.top - box.top) };
      now.set(name, at);
      const from = was.current.get(name);
      if (!still && from && (from.left !== at.left || from.top !== at.top) && typeof card.animate === "function") {
        // two cards that cross: the one moving up the ranking passes over the other
        const rising = at.top < from.top || (at.top === from.top && at.left < from.left);
        card.style.position = "relative";
        card.style.zIndex = rising ? "2" : "1";
        const glide = card.animate([{ transform: `translate(${from.left - at.left}px, ${from.top - at.top}px)` }, { transform: "none" }], { duration: slow, easing: "cubic-bezier(0.16, 1, 0.3, 1)" });
        const settle = () => {
          card.style.position = "";
          card.style.zIndex = "";
        };
        glide.onfinish = settle;
        glide.oncancel = settle;
      }
    }
    was.current = now;
  }, [order]);
  return list;
}

export function RankedCards({
  neighborhoods,
  ranking,
  groups,
  selected,
  bestFit,
  onSelect,
  reportHref,
  runHere,
  weightsMoved = false,
  className,
  status = "ready",
  onRetry,
}: {
  neighborhoods: WhereNeighborhood[];
  ranking: Ranked[];
  groups: WeightGroup[];
  selected?: string | null;
  /** The engine's pick: marked in words, whatever the sliders say. */
  bestFit?: string | null;
  onSelect?: (name: string) => void;
  reportHref?: (slug: string) => string;
  /** For a neighborhood with no report: the way to run one (a live run on the visitor's own keys). */
  runHere?: (n: WhereNeighborhood) => ReactNode;
  /** True when the sliders are off their defaults: the takes were written for equal weights, and the list says so. */
  weightsMoved?: boolean;
  className?: string;
} & StateProps) {
  const glide = useGlide(ranking.map((x) => x.name).join("|"));
  const state = stateView({
    status: neighborhoods.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the ranking",
    lines: 6,
    emptyTitle: "No neighborhoods scanned yet",
    emptyBody: "Run a scan to compare neighborhoods for your idea.",
  });
  if (state) return <div className={className}>{state}</div>;
  const byName = new Map(ranking.map((r) => [r.name, r]));
  const span = Math.max(1, ...ranking.flatMap((r) => Object.values(r.scores).map((v) => Math.abs(v))));
  const ranked = ranking.map((r) => neighborhoods.find((n) => n.name === r.name)).filter((n): n is WhereNeighborhood => Boolean(n));
  const unranked = neighborhoods.filter((n) => !byName.has(n.name));
  const pickable = (n: WhereNeighborhood, big: boolean) => {
    const on = selected === n.name;
    const cls = cx("text-left font-medium text-strong", big && "font-display text-h3");
    // a toggle, not a link: no underline; the pin says it marks the map, and aria-pressed says whether it does
    return onSelect ? (
      <button type="button" onClick={() => onSelect(n.name)} aria-pressed={on} className={cx("inline-flex min-h-11 cursor-pointer items-center gap-2 hover:text-cobalt", cls)}>
        <span>
          <HoodName name={n.name} />
          <span className="sr-only">, outline on the map</span>
        </span>
        <MapPin aria-hidden="true" className={cx("size-4 shrink-0", on ? "fill-cobalt-wash text-cobalt" : "text-muted")} strokeWidth={1.75} />
      </button>
    ) : (
      <p className={cls}>
        <HoodName name={n.name} />
      </p>
    );
  };
  return (
    <div className={className}>
      <h3 className="text-h3">The ranking</h3>
      <p className="mt-1 max-w-[60ch] text-muted">
        A bar to the right of the line is better than the average of the ranked neighborhoods. A bar to the left is below it.
        {weightsMoved ? " The order follows your sliders. Each line of words was written for equal weights." : ""}
      </p>
      {ranked.length === 0 ? (
        <Sheet className="mt-4">
          <p className="font-medium">No neighborhood has enough rated shops to rank yet.</p>
        </Sheet>
      ) : (
        <ol ref={glide} className="mt-4 grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-2">
          {ranked.map((n) => {
            const r = byName.get(n.name) as Ranked;
            const on = selected === n.name;
            return (
              // selected is a border, never a fill: two pixels of cobalt drawn inside the card, so nothing moves
              <Sheet as="li" key={n.name} data-name={n.name} className={cx("flex flex-col", on && "picked")}>
                <div className="grid grid-cols-[auto_minmax(0,1fr)] items-start gap-x-3">
                  <RankBadge rank={r.rank} picked={on} thin={n.how_sure === "Thin"} className="mt-2.5" />
                  <div className="min-w-0">
                    {pickable(n, true)}
                    <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
                      <HoodSure hood={n} />
                      {bestFit === n.name ? <StatusChip signal={SIGNALS.best_fit}>Best fit</StatusChip> : null}
                      {on ? <span className="text-small font-medium text-cobalt">Outlined on the map</span> : null}
                    </p>
                  </div>
                </div>
                <div className="mt-4 grid gap-2">
                  {groups.map((g) => (
                    <GroupBar key={g.id} label={g.label} value={r.scores[g.id as GroupId] ?? 0} span={span} />
                  ))}
                </div>
                <p className="mt-4 max-w-[60ch] pb-4">{n.take}</p>
                <div className="ruled mt-auto flex flex-wrap items-center justify-between gap-x-6 gap-y-1 pt-3">
                  {n.stability ? <RankStability stability={n.stability} compact /> : <span />}
                  {n.full_report_slug && reportHref ? (
                    <Link href={reportHref(n.full_report_slug)} aria-label={`Read the full report for ${n.name}`} className="link inline-flex min-h-11 items-center gap-1.5 font-medium">
                      Read the full report
                      <ArrowRight aria-hidden="true" className="size-4" />
                    </Link>
                  ) : runHere ? (
                    runHere(n)
                  ) : null}
                </div>
              </Sheet>
            );
          })}
        </ol>
      )}
      {unranked.length > 0 ? (
        <Sheet rows className="mt-5">
          <h3 className="text-h3">Not ranked: not enough data</h3>
          <p className="mt-1 mb-3 text-muted">These stay on the map, hatched. The sliders do not move them.</p>
          <ListRows className="grid grid-cols-[minmax(0,1fr)] lg:grid-cols-2">
            {unranked.map((n) => (
              <ListRow
                key={n.name}
                top
                picked={selected === n.name}
                lead={<span aria-hidden="true" className="hatch-neutral mt-3.5 size-6 rounded-full border border-border-strong" />}
                title={pickable(n, false)}
                line={
                  <>
                    {selected === n.name ? <span className="block font-medium text-cobalt">Outlined on the map</span> : null}
                    {n.not_enough_data.join(" ")}
                  </>
                }
              >
                <p className="max-w-[60ch]">{n.take}</p>
                {!n.full_report_slug && runHere ? runHere(n) : null}
              </ListRow>
            ))}
          </ListRows>
        </Sheet>
      ) : null}
      {/* said once for the whole list, not on every card */}
      {reportHref && !runHere && neighborhoods.some((n) => !n.full_report_slug) ? (
        <p className="mt-4 text-muted">A full report for a neighborhood without a link needs a live run.</p>
      ) : null}
    </div>
  );
}
