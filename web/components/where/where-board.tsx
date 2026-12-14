"use client";

// "Where to open", wired together: the best fit, the sliders, the map and the table share one ranking.
// Moving a slider re-ranks with web/lib/rank.ts; picking a neighborhood marks it on the map and in the table.
import { useMemo, useState } from "react";
import type { WhereView } from "@/lib/where";
import { DEFAULT_WEIGHTS, rank, type MeasureRow, type Weights } from "@/lib/rank";
import { Sheet, stateView, type StateProps } from "@/components/core/states";
import { CompareTable } from "@/components/where/compare-table";
import { NeighborhoodMap } from "@/components/where/neighborhood-map";
import { RankStability } from "@/components/where/rank-stability";
import { WeightSliders } from "@/components/where/weight-sliders";

/** The best fit, as the engine picked it: never a neighborhood that rests on a handful of shops. */
export function BestFit({ view, status = "ready", onRetry }: { view: WhereView | null } & StateProps) {
  const state = stateView({
    status: view ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the best fit",
    emptyTitle: "No best fit yet",
    emptyBody: "Run a scan to compare neighborhoods for your idea.",
  });
  if (state || !view) return state;
  const best = view.best_fit;
  const hood = best ? view.neighborhoods.find((n) => n.name === best.name) : null;
  return (
    <Sheet>
      <p className="text-lead text-ink-muted">{view.question}</p>
      {best ? (
        <>
          <h2 className="mt-6 text-h1 sm:text-display [overflow-wrap:anywhere]">{best.name}</h2>
          <p className="mt-3 max-w-[65ch] text-lead">{best.why}</p>
          <dl className="mt-6">
            <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
              <dt className="label">How it was picked</dt>
              <dd>{best.picked_by}</dd>
            </div>
            {hood?.stability ? (
              <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
                <dt className="label">How steady</dt>
                <dd><RankStability stability={hood.stability} /></dd>
              </div>
            ) : null}
            <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
              <dt className="label">Keep in mind</dt>
              <dd>{view.limit}</dd>
            </div>
          </dl>
        </>
      ) : (
        <>
          <h2 className="mt-6 text-h1">No best fit yet</h2>
          <p className="mt-3 max-w-[65ch] text-lead">{view.no_best_fit}</p>
        </>
      )}
    </Sheet>
  );
}

export function WhereBoard({ view, reportHref }: { view: WhereView; reportHref?: (slug: string) => string }) {
  const [weights, setWeights] = useState<Weights>(view.weights_default as Weights);
  const [selected, setSelected] = useState<string | null>(view.best_fit?.name ?? null);
  const rows: MeasureRow[] = useMemo(
    () => view.neighborhoods.map((n) => ({ name: n.name, enough_data: n.enough_data, values: n.rank_values as MeasureRow["values"] })),
    [view],
  );
  const ranking = useMemo(() => rank(rows, weights), [rows, weights]);
  const pick = (name: string) => setSelected((s) => (s === name ? null : name));
  return (
    <div className="grid gap-5">
      <BestFit view={view} />
      <WeightSliders groups={view.groups} weights={weights} onChange={setWeights} onReset={() => setWeights({ ...DEFAULT_WEIGHTS })} />
      <NeighborhoodMap neighborhoods={view.neighborhoods} ranking={ranking} selected={selected} onSelect={pick} concept={view.concept} />
      <CompareTable neighborhoods={view.neighborhoods} ranking={ranking} selected={selected} onSelect={pick} note={`${view.share_shrink.note} ${view.stability_note}`} columnNotes={view.measure_notes} reportHref={reportHref} />
    </div>
  );
}
