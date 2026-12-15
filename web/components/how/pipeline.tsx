// How a report is made, as a line of steps: public sources go in, code counts, Claude sorts and writes,
// code checks every number, and the report comes out. The words of each step come from the report itself.
import { ArrowDown, ArrowRight, Calculator, FileText, Globe, Sparkles } from "lucide-react";
import { Fragment } from "react";
import { cx } from "@/lib/format";
import { stateView, type StateProps } from "@/components/core/states";
import { IconTile, roleText, type Signal } from "@/components/core/status";

// who does what, each in its own colour: code in Info, Claude in violet, the public sources in teal, the report in cobalt
const CODE: Signal = { role: "info", icon: Calculator };
const CLAUDE: Signal = { role: "idea", icon: Sparkles };

/** Who does a step, read from how the step itself begins ("Python lists...", "Claude sorts..."). */
function actor(step: string): { word: string; signal: Signal } {
  return /^Claude\b/.test(step) ? { word: "Claude", signal: CLAUDE } : { word: "Code", signal: CODE };
}

function Arrow() {
  return (
    <li aria-hidden="true" className="flex items-center justify-center text-border-strong">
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
  const tile = "inline-flex size-8 shrink-0 items-center justify-center rounded-control";
  return (
    <div className="min-w-0">
      <ol className="flex flex-col gap-3 lg:flex-row lg:items-stretch">
        <li className={end}>
          <span aria-hidden="true" className={cx(tile, "bg-map-1 text-map-5")}>
            <Globe className="size-4" strokeWidth={2} />
          </span>
          <span className="font-medium text-strong">{sourcesLabel}</span>
        </li>
        {steps.map((s, i) => {
          const a = actor(s);
          return (
            <Fragment key={s}>
              <Arrow />
              {/* the card's border stays neutral: a coloured border means "selected" */}
              <li className="card flex min-w-0 flex-1 flex-col gap-3 p-card">
                <span className="flex items-center justify-between gap-2 text-small">
                  <span className={cx("inline-flex items-center gap-2 font-medium", roleText(a.signal.role))}>
                    <IconTile signal={a.signal} />
                    {a.word}
                  </span>
                  <span className="num text-muted">
                    <span className="sr-only">Step </span>
                    {i + 1}
                  </span>
                </span>
                <span className="[overflow-wrap:anywhere]">{s}</span>
              </li>
            </Fragment>
          );
        })}
        <Arrow />
        <li className={end}>
          <span aria-hidden="true" className={cx(tile, "bg-cobalt-wash text-cobalt")}>
            <FileText className="size-4" strokeWidth={2} />
          </span>
          <span className="font-medium text-strong">Your report, with the proof beside every claim</span>
        </li>
      </ol>
    </div>
  );
}
