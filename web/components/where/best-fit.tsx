// The best fit, as the engine picked it: never a neighborhood that rests on a handful of shops.
import type { WhereView } from "@/lib/where";
import { Sheet, stateView, type StateProps } from "@/components/core/states";
import { RankStability } from "@/components/where/rank-stability";

export function BestFit({
  view,
  showQuestion = true,
  status = "ready",
  onRetry,
}: {
  view: WhereView | null;
  /** False when the screen's own heading already asks the question. */
  showQuestion?: boolean;
} & StateProps) {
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
      {showQuestion ? <p className="mb-6 text-lead text-ink-muted">{view.question}</p> : null}
      {best ? (
        <div className="grid gap-x-6 gap-y-6 lg:grid-cols-2">
          <div className="min-w-0 lg:pr-6">
            <p className="font-display text-h1 text-balance sm:text-display [overflow-wrap:anywhere]">
              <span className="sr-only">The best fit: </span>
              {best.name}
              <span aria-hidden="true" className="block font-sans text-body font-medium tracking-normal text-ink-muted">is the best fit</span>
            </p>
            <p className="mt-3 max-w-[60ch] text-lead">{best.why}</p>
          </div>
          <dl className="min-w-0">
            <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[9rem_1fr]">
              <dt className="label">How it was picked</dt>
              <dd>{best.picked_by}</dd>
            </div>
            {hood?.stability ? (
              <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[9rem_1fr]">
                <dt className="label">How steady</dt>
                <dd><RankStability stability={hood.stability} /></dd>
              </div>
            ) : null}
            <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[9rem_1fr]">
              <dt className="label">Keep in mind</dt>
              <dd>{view.limit}</dd>
            </div>
          </dl>
        </div>
      ) : (
        <>
          <p className="font-display text-h1">No best fit yet</p>
          <p className="mt-3 max-w-[60ch] text-lead">{view.no_best_fit}</p>
        </>
      )}
    </Sheet>
  );
}
