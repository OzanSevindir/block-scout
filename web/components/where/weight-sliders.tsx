"use client";

// What matters most to you: three sliders, one per group of measures. Moving one re-ranks the
// neighborhoods at once, with the same arithmetic as the engine (web/lib/rank.ts, the twin of rank.py).
import { RotateCcw } from "lucide-react";
import type { WeightGroup } from "@/lib/where";
import type { GroupId, Weights } from "@/lib/rank";
import { buttonSecondary, Sheet, stateView, type StateProps } from "@/components/core/states";

// the slider runs from 0 to 2 in halves; every group starts at 1
const WORD: Record<string, string> = { "0": "Ignore it", "0.5": "Matters less", "1": "Matters", "1.5": "Matters more", "2": "Matters most" };

export function WeightSliders({
  groups,
  weights,
  onChange,
  onReset,
  result,
  status = "ready",
  onRetry,
}: {
  groups: WeightGroup[];
  weights: Weights;
  onChange: (next: Weights) => void;
  /** Back to equal weights. Shown only when a slider has moved. */
  onReset?: () => void;
  /** What the weights give, in words: "First: Capitol Hill. Second: Ballard." Read out when it changes. */
  result?: string;
} & StateProps) {
  const state = stateView({
    status: groups.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the weights",
    emptyTitle: "Nothing to weigh yet",
    emptyBody: "The sliders appear once at least two neighborhoods are ranked.",
  });
  if (state) return state;
  const moved = groups.some((g) => (weights[g.id as GroupId] ?? g.weight_default) !== g.weight_default);
  const allZero = groups.every((g) => (weights[g.id as GroupId] ?? g.weight_default) === 0);
  return (
    <Sheet className="flex flex-col">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          <h3 className="text-h3">What matters most to you?</h3>
          <p className="mt-1 text-ink-muted">Move a slider and the map and the ranking follow. They all start equal.</p>
        </div>
        {moved && onReset ? (
          <button type="button" className={buttonSecondary} onClick={onReset}>
            <RotateCcw aria-hidden="true" className="size-4" />
            Reset to equal weights
          </button>
        ) : null}
      </div>
      <ul className="mt-4">
        {groups.map((g) => {
          const value = weights[g.id as GroupId] ?? g.weight_default;
          return (
            <li key={g.id} className="ruled grid gap-x-8 gap-y-2 py-4 md:grid-cols-[1fr_minmax(14rem,20rem)] lg:grid-cols-1">
              <div className="min-w-0">
                <label htmlFor={`weight-${g.id}`} className="font-medium">
                  {g.label}
                </label>
                <p className="text-small text-ink-muted">
                  {g.measures.map((m) => `${m.label} (${m.better} is better)`).join(". ")}.
                </p>
              </div>
              <div className="min-w-0">
                <input
                  id={`weight-${g.id}`}
                  type="range"
                  min={0}
                  max={2}
                  step={0.5}
                  value={value}
                  aria-valuetext={WORD[String(value)] ?? String(value)}
                  onChange={(e) => onChange({ ...weights, [g.id]: Number(e.target.value) })}
                  className="h-11 w-full cursor-pointer accent-cobalt"
                />
                <p className="text-small text-ink-muted" aria-hidden="true">{WORD[String(value)] ?? value}</p>
              </div>
            </li>
          );
        })}
      </ul>
      {result ? (
        <p role="status" className="ruled mt-auto pt-3 font-medium">
          {result}
        </p>
      ) : null}
      {allZero ? <p className="ruled pt-3 text-small text-ink-muted">Every group is set to ignore, so they are counted equally.</p> : null}
    </Sheet>
  );
}
