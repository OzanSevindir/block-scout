// How a report is made, as a line of steps: public sources go in, code counts, Claude sorts and writes,
// code checks every number, and the report comes out. The words of each step come from the report itself.
import { ArrowDown, ArrowRight, Calculator, FileText, Globe, Sparkles } from "lucide-react";
import { Fragment } from "react";
import { cx } from "@/lib/format";
import { stateView, type StateProps } from "@/components/core/states";

/** Who does a step, read from how the step itself begins ("Python lists...", "Claude sorts..."). */
function actor(step: string): { word: string; icon: typeof Sparkles } {
  return /^Claude\b/.test(step) ? { word: "Claude", icon: Sparkles } : { word: "Code", icon: Calculator };
}

function Arrow() {
  return (
    <li aria-hidden="true" className="flex items-center justify-center text-ink-faint">
      <ArrowDown className="size-5 lg:hidden" strokeWidth={1.75} />
      <ArrowRight className="hidden size-5 lg:block" strokeWidth={1.75} />
    </li>
  );
}

export function Pipeline({
  steps,
  sourcesLabel = "Public listings, reviews, menus and City data",
  status = "ready",
  onRetry,
}: { steps: string[]; sourcesLabel?: string } & StateProps) {
  const state = stateView({
    status: steps.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the steps",
    lines: 4,
    emptyTitle: "No steps recorded",
    emptyBody: "This report does not say how it was made.",
  });
  if (state) return state;
  const end = "flex min-w-0 flex-col items-start gap-2 py-4 lg:w-36 lg:shrink-0";
  return (
    <div className="min-w-0">
      <ol className="flex flex-col gap-3 lg:flex-row lg:items-stretch">
        <li className={end}>
          <Globe aria-hidden="true" className="size-5 text-ink-muted" strokeWidth={1.75} />
          <span className="font-medium">{sourcesLabel}</span>
        </li>
        {steps.map((s, i) => {
          const a = actor(s);
          const Icon = a.icon;
          return (
            <Fragment key={s}>
              <Arrow />
              <li className="sheet flex min-w-0 flex-1 flex-col gap-2 p-5">
                <span className="flex items-center justify-between gap-2 text-small text-ink-muted">
                  <span className="inline-flex items-center gap-1.5 font-medium">
                    <Icon aria-hidden="true" className="size-4" strokeWidth={1.75} />
                    {a.word}
                  </span>
                  <span className="figure">
                    <span className="sr-only">Step </span>
                    {i + 1}
                  </span>
                </span>
                <span className={cx("[overflow-wrap:anywhere]")}>{s}</span>
              </li>
            </Fragment>
          );
        })}
        <Arrow />
        <li className={end}>
          <FileText aria-hidden="true" className="size-5 text-ink-muted" strokeWidth={1.75} />
          <span className="font-medium">Your report, with the proof beside every claim</span>
        </li>
      </ol>
    </div>
  );
}
