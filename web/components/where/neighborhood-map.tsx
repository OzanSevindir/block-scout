"use client";

// The neighborhoods on a map, shaded by score: a darker shape scores higher for the weights in force, and each
// ranked one carries its rank as a badge. A neighborhood without enough data is hatched and says so. The one
// picked is outlined in cobalt. The legend sits under the map, in the real colours and marks.
// The map opens fitted to the scanned neighborhoods and takes their shape, so it shows them and not the region.
import { useMemo } from "react";
import type { WhereNeighborhood } from "@/lib/where";
import type { Ranked } from "@/lib/rank";
import { Sheet, stateView, type StateProps } from "@/components/core/states";
import { boxAspect, MapPanel, shapesBox, type MapShape } from "@/components/market/map-panel";

/** A ranked neighborhood's total -> step 1 to 5 of the map scale, spread between the lowest and highest totals. */
export function scoreSteps(ranking: Ranked[]): Map<string, number> {
  const totals = ranking.map((r) => r.total);
  const lo = Math.min(...totals), hi = Math.max(...totals);
  return new Map(ranking.map((r) => [r.name, hi === lo ? 3 : 1 + Math.round(((r.total - lo) / (hi - lo)) * 4)]));
}

export function NeighborhoodMap({
  neighborhoods,
  ranking,
  selected,
  onSelect,
  concept,
  title = "On the map",
  status = "ready",
  onRetry,
}: {
  neighborhoods: WhereNeighborhood[];
  ranking: Ranked[];
  selected?: string | null;
  onSelect?: (name: string) => void;
  concept: string;
  title?: string;
} & StateProps) {
  const shapes: MapShape[] = useMemo(() => {
    const steps = scoreSteps(ranking);
    const ranks = new Map(ranking.map((r) => [r.name, r.rank]));
    return neighborhoods.map((n) => ({ name: n.name, geometry: n.geometry, step: steps.get(n.name) ?? null, rank: ranks.get(n.name) ?? null, selected: selected === n.name }));
  }, [neighborhoods, ranking, selected]);
  // the panel takes the shape of the scanned neighborhoods, kept between a tall and a wide limit
  const aspect = useMemo(() => {
    const box = shapesBox(neighborhoods);
    return box ? Math.min(1.5, Math.max(0.7, boxAspect(box))) : 1;
  }, [neighborhoods]);
  const state = stateView({
    status: neighborhoods.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the neighborhood map",
    lines: 5,
    emptyTitle: "No neighborhoods to map yet",
    emptyBody: "Run a scan to see the neighborhoods shaded by score.",
  });
  if (state) return state;
  const best = ranking[0]?.name;
  return (
    <Sheet>
      <h3 className="text-h3">{title}</h3>
      <div className="mt-4">
        <MapPanel
          bare
          shapes={shapes}
          aspect={aspect}
          onSelectShape={onSelect}
          label={`Map of ${neighborhoods.length} Seattle neighborhoods shaded by score for a ${concept} shop.${best ? ` ${best} scores highest.` : ""} The comparison holds the same figures.`}
        />
      </div>
      <ul className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-2 text-small text-muted">
        <li className="flex items-center gap-2 whitespace-nowrap">
          Lower score
          <span aria-hidden="true" className="inline-flex gap-0.5">
            {[1, 2, 3, 4, 5].map((s) => (
              <span key={s} className="h-3.5 w-5 rounded-mark edge-in" style={{ background: `var(--map-${s})` }} />
            ))}
          </span>
          Higher score
        </li>
        {ranking[0] ? (
          <li className="inline-flex items-center gap-2">
            <span aria-hidden="true" className="rank-badge">{ranking[0].rank}</span>
            Rank
          </li>
        ) : null}
        <li className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="hatch-neutral h-3.5 w-5 shrink-0 rounded-mark border border-border-strong" />
          Not enough data to rank
        </li>
        <li className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="h-3.5 w-5 shrink-0 rounded-mark border-2 border-cobalt" />
          Outlined: the one selected
        </li>
      </ul>
    </Sheet>
  );
}
