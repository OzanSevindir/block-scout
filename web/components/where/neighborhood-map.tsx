"use client";

// The neighborhoods on a map, shaded by score: a darker shape scores higher for the weights in force.
// A neighborhood without enough data is hatched and says so. The one picked in the table is outlined in cobalt.
// The map opens fitted to the scanned neighborhoods and takes their shape, so it shows them and not the region.
import { useMemo } from "react";
import type { WhereNeighborhood } from "@/lib/where";
import type { Ranked } from "@/lib/rank";
import { Sheet, stateView, type StateProps } from "@/components/core/states";
import { boxAspect, MapPanel, shapesBox, type MapShape } from "@/components/market/map-panel";

/** A ranked neighborhood's total -> step 1 to 6, spread between the lowest and highest totals. */
export function scoreSteps(ranking: Ranked[]): Map<string, number> {
  const totals = ranking.map((r) => r.total);
  const lo = Math.min(...totals), hi = Math.max(...totals);
  return new Map(ranking.map((r) => [r.name, hi === lo ? 4 : 1 + Math.round(((r.total - lo) / (hi - lo)) * 5)]));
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
    return neighborhoods.map((n) => ({ name: n.name, geometry: n.geometry, step: steps.get(n.name) ?? null, selected: selected === n.name }));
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
      <div className="mt-4 flex flex-wrap items-start gap-x-8 gap-y-4">
        <div className="min-w-0 flex-[1_1_20rem]">
          <MapPanel
            bare
            shapes={shapes}
            aspect={aspect}
            onSelectShape={onSelect}
            label={`Map of ${neighborhoods.length} Seattle neighborhoods shaded by score for a ${concept} shop.${best ? ` ${best} scores highest.` : ""} The comparison holds the same figures.`}
          />
        </div>
        <ul className="grid min-w-0 flex-[1_1_14rem] gap-y-2 text-small text-ink-muted">
          <li className="flex items-center gap-2 whitespace-nowrap">
            Lower score
            <span aria-hidden="true" className="inline-flex gap-[3px]">
              {[1, 2, 3, 4, 5, 6].map((s) => (
                <span key={s} className="h-3.5 w-5 rounded-[2px] shadow-[inset_0_0_0_1px_var(--rule-control)]" style={{ background: `var(--seq-${s})` }} />
              ))}
            </span>
            Higher score
          </li>
          <li className="inline-flex items-center gap-2">
            <span aria-hidden="true" className="h-3.5 w-5 shrink-0 rounded-[2px] border border-rule-control bg-[repeating-linear-gradient(45deg,transparent_0_3px,var(--rule-control)_3px_4px)]" />
            Not enough data to rank
          </li>
          <li className="inline-flex items-center gap-2">
            <span aria-hidden="true" className="h-3.5 w-5 shrink-0 rounded-[2px] border-2 border-cobalt" />
            Outlined: the one selected
          </li>
        </ul>
      </div>
    </Sheet>
  );
}
