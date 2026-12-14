"use client";

// "Where to open", wired together: the sliders, the map, the table and the takes share one ranking.
// Moving a slider re-ranks with web/lib/rank.ts; picking a neighborhood marks it on the map and in the table.
import { useMemo, useState } from "react";
import type { WhereView } from "@/lib/where";
import { DEFAULT_WEIGHTS, rank, type GroupId, type MeasureRow, type Weights } from "@/lib/rank";
import { CompareTable } from "@/components/where/compare-table";
import { NeighborhoodMap } from "@/components/where/neighborhood-map";
import { RankedCards } from "@/components/where/ranked-cards";
import { TakesList } from "@/components/where/takes-list";
import { WeightSliders } from "@/components/where/weight-sliders";

export function WhereBoard({
  view,
  reportBase,
}: {
  view: WhereView;
  /** Where full reports live, e.g. "/report": a neighborhood with a shipped report links to reportBase/slug. */
  reportBase?: string;
}) {
  const reportHref = useMemo(() => (reportBase ? (slug: string) => `${reportBase}/${slug}` : undefined), [reportBase]);
  const [weights, setWeights] = useState<Weights>(view.weights_default as Weights);
  const [selected, setSelected] = useState<string | null>(view.best_fit?.name ?? null);
  const rows: MeasureRow[] = useMemo(
    () => view.neighborhoods.map((n) => ({ name: n.name, enough_data: n.enough_data, values: n.rank_values as MeasureRow["values"] })),
    [view],
  );
  const ranking = useMemo(() => rank(rows, weights), [rows, weights]);
  const pick = (name: string) => setSelected((s) => (s === name ? null : name));
  const moved = view.groups.some((g) => (weights[g.id as GroupId] ?? g.weight_default) !== g.weight_default);
  const best = view.best_fit?.name ?? null;
  // what the weights give, in words, right where the sliders are
  const places = ["First", "Second", "Third"];
  const result = ranking.slice(0, 3).map((r, i) => `${places[i]}: ${r.name}.`).join(" ") + (moved ? "" : " These are the equal weights.");
  return (
    <div className="grid gap-5">
      {/* the sliders sit above what they re-rank, and say the new order in place */}
      <WeightSliders groups={view.groups} weights={weights} onChange={setWeights} onReset={() => setWeights({ ...DEFAULT_WEIGHTS })} result={ranking.length > 0 ? result : undefined} />
      {/* the map beside the table from a laptop up; on a phone ranked rows stand in for the table */}
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 xl:grid-cols-[minmax(0,13fr)_minmax(0,35fr)]">
        {/* the map stays in view while the table beside it is read */}
        <div className="min-w-0 xl:sticky xl:top-5">
          <NeighborhoodMap neighborhoods={view.neighborhoods} ranking={ranking} selected={selected} onSelect={pick} concept={view.concept} />
        </div>
        <div className="min-w-0">
          <RankedCards className="lg:hidden" neighborhoods={view.neighborhoods} ranking={ranking} groups={view.groups} selected={selected} bestFit={best} onSelect={pick} reportHref={reportHref} />
          <div className="hidden lg:block">
            <CompareTable neighborhoods={view.neighborhoods} ranking={ranking} selected={selected} bestFit={best} onSelect={pick} columnNotes={view.measure_notes} reportHref={reportHref} />
          </div>
        </div>
      </div>
      {/* on a phone the ranked rows above already carry each take: the list would say it twice */}
      <div className="hidden lg:block">
        <TakesList neighborhoods={view.neighborhoods} ranking={ranking} reportHref={reportHref} weightsMoved={moved} />
      </div>
    </div>
  );
}
