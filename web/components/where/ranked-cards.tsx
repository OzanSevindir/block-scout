// The comparison on a phone: one ranked row per neighborhood in place of the wide table. Each says its rank,
// its score, how it does on the three groups, how sure we are, and its take. A neighborhood without enough
// data stays in the list, greyed, with the reason.
import Link from "next/link";
import type { WeightGroup, WhereNeighborhood } from "@/lib/where";
import type { GroupId, Ranked } from "@/lib/rank";
import { cx } from "@/lib/format";
import { Check } from "lucide-react";
import { SureMeter } from "@/components/core/chips";
import { RankStability } from "@/components/where/rank-stability";
import { Sheet, stateView, type StateProps } from "@/components/core/states";

/** A neighborhood's evidence in the report's words: "Fair", or "Thin: only 5 shops". */
export function HoodSure({ hood }: { hood: WhereNeighborhood }) {
  if (!hood.how_sure) return null;
  const thin = hood.how_sure === "Thin";
  const shops = hood.measures.shop_count;
  return (
    <span className="inline-flex items-center gap-1.5 text-small text-ink-muted">
      <SureMeter level={thin ? "thin" : "fair"} />
      {thin && shops !== null ? `Thin: only ${shops} ${shops === 1 ? "shop" : "shops"}` : hood.how_sure}
    </span>
  );
}

/** A group score against the average of the ranked neighborhoods: a bar to the right is better than average. */
export function GroupBar({ label, value, span }: { label: string; value: number; span: number }) {
  const half = Math.min(Math.abs(value) / span, 1) * 50;
  const word = value > 0.05 ? "above average" : value < -0.05 ? "below average" : "about average";
  return (
    <div className="grid grid-cols-[7.5rem_minmax(0,1fr)] items-center gap-x-3 text-small">
      <span className="text-ink-muted [overflow-wrap:anywhere]">{label}</span>
      <span className="relative block h-3" role="img" aria-label={`${label}: ${word}`}>
        <span className="absolute inset-y-0 left-1/2 w-px bg-rule-control" />
        {/* above the average: a filled bar. Below it: an outline. Hatching is kept for doubt elsewhere. */}
        <span
          className={cx("settle absolute inset-y-0.5 rounded-[2px]", value >= 0 ? "bg-ink" : "border border-rule-control")}
          style={value >= 0 ? { left: "50%", width: `${half}%` } : { right: "50%", width: `${half}%` }}
        />
      </span>
    </div>
  );
}

export function RankedCards({
  neighborhoods,
  ranking,
  groups,
  selected,
  bestFit,
  onSelect,
  reportHref,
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
  className?: string;
} & StateProps) {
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
  const ordered = [
    ...ranking.map((r) => neighborhoods.find((n) => n.name === r.name)).filter((n): n is WhereNeighborhood => Boolean(n)),
    ...neighborhoods.filter((n) => !byName.has(n.name)),
  ];
  return (
    <Sheet className={className}>
      <h3 className="text-h3">Ranked</h3>
      <p className="mt-1 text-small text-ink-muted">A filled bar to the right of the line is better than the average of the ranked neighborhoods. An outline to the left is below it.</p>
      <ol className="mt-3">
        {ordered.map((n) => {
          const r = byName.get(n.name);
          const on = selected === n.name;
          return (
            <li key={n.name} className={cx("ruled -mx-3 px-3 py-4", on && "bg-cobalt-wash", !r && "text-ink-muted")}>
              <div className="grid grid-cols-[2.25rem_minmax(0,1fr)] items-start gap-x-3">
                <span className={cx("figure flex size-8 items-center justify-center rounded-full border font-medium", r && n.how_sure !== "Thin" ? "border-rule-control text-ink" : "border-dashed border-rule-control", r && "text-ink")}>
                  {r ? (
                    <>
                      <span className="sr-only">Rank </span>
                      {r.rank}
                    </>
                  ) : (
                    <span aria-hidden="true">–</span>
                  )}
                </span>
                <div className="min-w-0">
                  {onSelect ? (
                    <button type="button" onClick={() => onSelect(n.name)} aria-pressed={on} className="link inline-flex min-h-11 cursor-pointer items-center text-left text-lead font-medium text-ink [overflow-wrap:anywhere]">
                      {n.name}
                    </button>
                  ) : (
                    <p className="text-lead font-medium text-ink [overflow-wrap:anywhere]">{n.name}</p>
                  )}
                  <p className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-0.5">
                    {r ? <HoodSure hood={n} /> : <span className="text-small">Not ranked</span>}
                    {bestFit === n.name ? (
                      <span className="inline-flex items-center gap-1 text-small font-medium text-ink">
                        <Check aria-hidden="true" className="size-3.5" strokeWidth={2.5} />
                        Best fit
                      </span>
                    ) : null}
                    {on ? <span className="text-small font-medium text-cobalt">Outlined on the map</span> : null}
                  </p>
                </div>
              </div>
              {r ? (
                <div className="mt-3 grid gap-1.5">
                  {groups.map((g) => (
                    <GroupBar key={g.id} label={g.label} value={r.scores[g.id as GroupId] ?? 0} span={span} />
                  ))}
                </div>
              ) : (
                <p className="mt-2 text-small">{n.not_enough_data.join(" ")}</p>
              )}
              <p className={cx("mt-3 [overflow-wrap:anywhere]", r && "text-ink")}>{n.take}</p>
              {r && n.stability ? (
                <p className="mt-2">
                  <RankStability stability={n.stability} compact />
                </p>
              ) : null}
              {n.full_report_slug && reportHref ? (
                <Link href={reportHref(n.full_report_slug)} aria-label={`Read the full report for ${n.name}`} className="link inline-flex min-h-11 items-center font-medium text-ink">
                  Read the full report
                </Link>
              ) : null}
            </li>
          );
        })}
      </ol>
    </Sheet>
  );
}
