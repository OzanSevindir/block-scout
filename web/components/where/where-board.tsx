"use client";

// "Where to open", wired together: the sliders, the map, the ranked cards and the table share one ranking.
// Moving a slider re-ranks with web/lib/rank.ts and recolors the map beside it; picking a neighborhood
// outlines it on the map and marks its card.
import { useMemo, useState } from "react";
import type { LiveCosts } from "@/lib/live";
import type { WhereView } from "@/lib/where";
import { DEFAULT_WEIGHTS, rank, type GroupId, type MeasureRow, type Weights } from "@/lib/rank";
import { ShowMore } from "@/components/core/show-more";
import { CompareTable } from "@/components/where/compare-table";
import { NeighborhoodMap } from "@/components/where/neighborhood-map";
import { RankedCards } from "@/components/where/ranked-cards";
import { WeightSliders } from "@/components/where/weight-sliders";
import { LiveStart } from "@/components/live/keys-dialog";

export function WhereBoard({
  view,
  reportBase,
  live,
}: {
  view: WhereView;
  /** Where full reports live, e.g. "/report": a neighborhood with a shipped report links to reportBase/slug. */
  reportBase?: string;
  /** A neighborhood with no report offers "Run a full report here" (a live run on the visitor's own keys).
   *  costs: what a run uses; sampleHref: where to go instead when this site has no live server. */
  live?: { costs: LiveCosts | null; sampleHref: string };
}) {
  const reportHref = useMemo(() => (reportBase ? (slug: string) => `${reportBase}/${slug}` : undefined), [reportBase]);
  const runHere = live
    ? (n: WhereView["neighborhoods"][number]) => (
        <LiveStart
          job={{ kind: "report", concept: view.concept, area: n.asked_as ?? n.name }}
          costs={live.costs}
          sampleHref={live.sampleHref}
          look="link"
          label="Run a full report here"
        />
      )
    : undefined;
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
    <div className="grid grid-cols-[minmax(0,1fr)] gap-8">
      {/* the sliders beside the map they recolor; on a phone the map follows the sliders directly */}
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-2">
        <WeightSliders groups={view.groups} weights={weights} onChange={setWeights} onReset={() => setWeights({ ...DEFAULT_WEIGHTS })} result={ranking.length > 0 ? result : undefined} />
        <NeighborhoodMap neighborhoods={view.neighborhoods} ranking={ranking} selected={selected} onSelect={pick} concept={view.concept} />
      </div>
      {/* the same cards at every width: two to a row from a laptop up */}
      <RankedCards neighborhoods={view.neighborhoods} ranking={ranking} groups={view.groups} selected={selected} bestFit={best} onSelect={pick} reportHref={reportHref} runHere={runHere} weightsMoved={moved} />
      {/* every measure, for those who want the numbers: full width, opened in place */}
      <div>
        <ShowMore more="See all the numbers" less="Hide the numbers">
          <CompareTable neighborhoods={view.neighborhoods} ranking={ranking} selected={selected} bestFit={best} onSelect={pick} columnNotes={view.measure_notes} steadyLabel={view.stability_column} reportHref={reportHref} />
        </ShowMore>
      </div>
    </div>
  );
}
