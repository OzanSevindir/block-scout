// One line per neighborhood: its rank, the take, how steady the rank is, and how sure we are.
// The neighborhood with a full sample report links to it; the others say what a full report needs.
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import type { WhereNeighborhood } from "@/lib/where";
import type { Ranked } from "@/lib/rank";
import { cx } from "@/lib/format";
import { Sheet, stateView, type StateProps } from "@/components/core/states";
import { HoodSure } from "@/components/where/ranked-cards";
import { RankStability } from "@/components/where/rank-stability";

export function TakesList({
  neighborhoods,
  ranking,
  limit,
  reportHref,
  weightsMoved = false,
  status = "ready",
  onRetry,
}: {
  neighborhoods: WhereNeighborhood[];
  ranking: Ranked[];
  /** The one honest limit of the whole comparison. */
  limit?: string;
  reportHref?: (slug: string) => string;
  /** True when the sliders are off their defaults: the takes were written for equal weights, and the list says so. */
  weightsMoved?: boolean;
} & StateProps) {
  const state = stateView({
    status: neighborhoods.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the takes",
    lines: 6,
    emptyTitle: "No neighborhoods scanned yet",
    emptyBody: "Run a scan to read a line on each neighborhood.",
  });
  if (state) return state;
  const byName = new Map(ranking.map((r) => [r.name, r]));
  const ordered = [
    ...ranking.map((r) => neighborhoods.find((n) => n.name === r.name)).filter((n): n is WhereNeighborhood => Boolean(n)),
    ...neighborhoods.filter((n) => !byName.has(n.name)),
  ];
  return (
    <Sheet>
      <h3 className="text-h3">Each neighborhood in one line</h3>
      {weightsMoved ? <p className="mt-1 text-ink-muted">The order follows your sliders. Each line was written for equal weights.</p> : null}
      <ol className="mt-4">
        {ordered.map((n) => {
          const r = byName.get(n.name);
          return (
            <li key={n.name} className={cx("ruled grid gap-x-8 gap-y-2 py-4 lg:grid-cols-[minmax(0,16rem)_minmax(0,1fr)_minmax(0,16rem)]", !r && "text-ink-muted")}>
              <div className="flex min-w-0 items-start gap-3">
                <span className={cx("figure flex size-8 shrink-0 items-center justify-center rounded-full border font-medium", r && n.how_sure !== "Thin" ? "border-rule-control" : "border-dashed border-rule-control", r && "text-ink")}>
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
                  <p className="font-medium text-ink [overflow-wrap:anywhere]">{n.name}</p>
                  <p>{r ? <HoodSure hood={n} /> : <span className="text-small">Not ranked</span>}</p>
                </div>
              </div>
              <div className="min-w-0">
                <p className={cx("max-w-[65ch] [overflow-wrap:anywhere]", r && "text-ink")}>{n.take}</p>
              </div>
              <div className="min-w-0">
                {r ? <RankStability stability={n.stability} compact /> : null}
                {n.full_report_slug && reportHref ? (
                  <p>
                    <Link href={reportHref(n.full_report_slug)} aria-label={`Read the full report for ${n.name}`} className="link inline-flex min-h-11 items-center gap-1.5 font-medium text-ink">
                      Read the full report
                      <ArrowRight aria-hidden="true" className="size-4 text-ink-muted" />
                    </Link>
                  </p>
                ) : null}
              </div>
            </li>
          );
        })}
      </ol>
      {/* said once for the whole list, not on every row */}
      {ordered.some((n) => !n.full_report_slug) ? (
        <p className="ruled pt-3 text-ink-muted">{limit ? `${limit} ` : ""}A full report for a neighborhood without a link needs a live run.</p>
      ) : limit ? (
        <p className="ruled pt-3 text-ink-muted">{limit}</p>
      ) : null}
    </Sheet>
  );
}
