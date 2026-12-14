// "Building your report": what is happening, step by step, in the report's own words.
// Finished steps are checked (the mark is drawn as a step finishes), the current one says so and, in a replay,
// an ink line crosses its row for as long as the step takes; the rest wait.
import type { ReactNode } from "react";
import { ArrowRight, Check, Circle, LoaderCircle } from "lucide-react";
import { cx } from "@/lib/format";
import { buttonPrimary, EmptyState, ErrorState, Sheet, SkeletonBlock, type StateProps } from "@/components/core/states";

/** What a run does, in the owner's words. The tools behind each step are named on "How it works", not here. */
export const BUILD_STEPS = [
  "Listing the shops in your area",
  "Reading their public reviews",
  "Checking menus, prices and opening hours",
  "Counting what people love and complain about",
  "Testing the plan's hunches against the data",
  "Writing your report",
];

export function ProgressStory({
  steps,
  current,
  title = "Building your report",
  doneHref,
  doneLabel = "Open your report",
  action,
  stepMs,
  status = "ready",
  onRetry,
}: {
  steps: string[];
  /** Index of the step under way. steps.length means all are done. */
  current: number;
  title?: string;
  /** Where the finished report opens. Shown as the main action once every step is done. */
  doneHref?: string;
  doneLabel?: string;
  /** What sits beside the title: the way past a replay. */
  action?: ReactNode;
  /** How long a step takes, when that is known (a replay): an ink line crosses the step under way in that time. */
  stepMs?: number;
} & StateProps) {
  const allDone = steps.length > 0 && current >= steps.length;
  return (
    <Sheet>
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <h2 className="text-h2">{title}</h2>
        {action}
      </div>
      {status === "loading" ? (
        <SkeletonBlock lines={4} label="the steps" className="mt-5" />
      ) : status === "error" ? (
        <ErrorState bare title="The report stopped before it finished." onRetry={onRetry} className="mt-5">
          What was collected is saved. Try again to pick up where it stopped.
        </ErrorState>
      ) : status === "empty" || steps.length === 0 ? (
        <EmptyState bare title="Nothing is running" className="mt-5">
          Start a report with a business idea and a neighborhood.
        </EmptyState>
      ) : (
        <p className="mt-1 text-ink-muted" role="status">
          {allDone ? `All ${steps.length} steps are done.` : `Step ${Math.min(current + 1, steps.length)} of ${steps.length}`}
          {allDone ? null : <span className="sr-only">: {steps[Math.min(current, steps.length - 1)]}</span>}
          {allDone ? null : "."}
        </p>
      )}
      {status === "ready" && steps.length > 0 ? (
        <ol className="mt-4">
          {steps.map((step, i) => {
            const done = i < current;
            const now = i === current;
            // a step whose length is known shows its progress as the ink line; only an open-ended one spins
            const Icon = done ? Check : now && !stepMs ? LoaderCircle : Circle;
            return (
              <li
                key={step}
                className={cx("ruled flex items-start gap-3 py-3.5", now && stepMs ? "step-now" : "")}
                style={now && stepMs ? ({ "--step-ms": `${stepMs}ms` } as React.CSSProperties) : undefined}
                aria-current={now ? "step" : undefined}
              >
                <Icon
                  aria-hidden="true"
                  strokeWidth={done ? 2.25 : 1.75}
                  className={cx("mt-0.5 size-5 shrink-0", done ? "check-draw text-ink" : now ? (stepMs ? "fill-cobalt text-cobalt" : "animate-spin text-cobalt [animation-duration:1.4s]") : "text-ink-faint")}
                />
                <p className={cx("min-w-0 [overflow-wrap:anywhere]", !done && !now && "text-ink-muted", now && "font-medium")}>
                  {step}
                  <span className="sr-only">{done ? " Done." : now ? " In progress." : " Waiting."}</span>
                </p>
              </li>
            );
          })}
        </ol>
      ) : null}
      {status === "ready" && allDone && doneHref ? (
        <p className="mt-5">
          <a href={doneHref} className={buttonPrimary}>
            {doneLabel}
            <ArrowRight aria-hidden="true" className="size-4" />
          </a>
        </p>
      ) : null}
    </Sheet>
  );
}
