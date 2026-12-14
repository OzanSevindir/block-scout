// Ruled rows that lie on the page itself, not in a sheet: watch-outs, and the steps of the plan.
// A screen keeps its sheets for claims; a list that would become a wall of cards is a list of rows.
import { Sparkles } from "lucide-react";
import type { HowSure, Hunch, RecipeStep as Step, WatchOut } from "@/lib/report";
import { RulingTag } from "@/components/core/chips";
import { HowSureChip } from "@/components/core/how-sure-chip";
import { ProofDrawer } from "@/components/core/proof-drawer";
import { stateView, type StateProps } from "@/components/core/states";

/**
 * How sure we are, with what the level grades said beside it ("Strong evidence: a count of all 20 shops").
 * The level belongs to the count behind a claim, not to the advice built on it, so the words say which.
 */
export function SureLine({ sure, className }: { sure: HowSure; className?: string }) {
  return (
    <p className={["flex flex-wrap items-center gap-x-3 gap-y-1", className].filter(Boolean).join(" ")}>
      <HowSureChip sure={sure} />
      <span className="min-w-0 text-small text-ink-muted [overflow-wrap:anywhere]">{sure.sentence.replace(/^(Strong|Fair|Thin) evidence:\s*/i, "Based on ")}</span>
    </p>
  );
}

/** What could go wrong: a headline, one plain sentence with a number, how sure we are, and the proof. */
export function WatchOutList({ items, status = "ready", onRetry }: { items: WatchOut[] } & StateProps) {
  const state = stateView({
    status: items.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the watch-outs",
    emptyTitle: "Nothing to watch out for yet",
    emptyBody: "Watch-outs appear once the report has counted the shops and the calendar.",
    framed: false,
    bare: false,
  });
  if (state) return state;
  return (
    <ul className="grid grid-cols-[minmax(0,1fr)] gap-x-6 lg:grid-cols-3">
      {items.map((w) => (
        <li key={w.headline} className="ruled flex min-w-0 flex-col py-5">
          <h3 className="text-h3 [overflow-wrap:anywhere]">{w.headline}</h3>
          <p className="mt-2 max-w-[60ch] [overflow-wrap:anywhere]">{w.sentence}</p>
          {w.proof.how_sure ? <SureLine sure={w.proof.how_sure} className="mt-3" /> : null}
          <div className="mt-auto pt-4">
            <ProofDrawer proof={w.proof} />
          </div>
        </li>
      ))}
    </ul>
  );
}

const TIMING = { do_first: "Do first", next: "Next", later: "Later" } as const;

/** One step as a row: its number, what to do, why (one sentence, one number), how you'll know, and the proof. */
export function StepItem({
  step,
  number,
  showTiming = false,
  hunch,
}: {
  step: Step;
  number: number;
  showTiming?: boolean;
  /** The tested hunch this step rests on. When it did not simply hold, the step says so. */
  hunch?: Pick<Hunch, "verdict" | "verdict_label"> | null;
}) {
  return (
    <li className="ruled grid grid-cols-[2.25rem_minmax(0,1fr)] gap-x-3 py-5">
      <span className="figure flex size-8 items-center justify-center rounded-full border border-rule-control font-medium">
        <span className="sr-only">Step </span>
        {number}
      </span>
      <div className="min-w-0">
        <h3 className="text-h3 [overflow-wrap:anywhere]">{step.title}</h3>
        <p className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-small text-ink-muted">
          {showTiming ? <span className="font-medium">{TIMING[step.timing]}</span> : null}
          {step.kind === "claude_idea" ? (
            <span className="inline-flex items-center gap-1">
              <Sparkles aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
              Claude’s idea, tested against the data
            </span>
          ) : null}
        </p>
        <p className="mt-2 max-w-[60ch] [overflow-wrap:anywhere]">{step.why}</p>
        <p className="mt-2 max-w-[60ch] text-ink-muted [overflow-wrap:anywhere]">
          <span className="font-medium text-ink">How you’ll know: </span>
          {step.how_to_measure}
        </p>
        {hunch && hunch.verdict !== "holds" ? (
          <p className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1">
            <RulingTag hunch={hunch} prefix="The hunch behind it is" />
            <span className="text-small text-ink-muted">So treat this step as a trial.</span>
          </p>
        ) : null}
        {step.proof.how_sure ? <SureLine sure={step.proof.how_sure} className="mt-3" /> : null}
        <ProofDrawer proof={step.proof} className="mt-3" />
      </div>
    </li>
  );
}

/** Steps as ruled rows on the page. startAt keeps the numbering of the whole plan when only a part is shown. */
export function StepList({
  steps,
  startAt = 1,
  showTiming = false,
  hunches = [],
  status = "ready",
  onRetry,
}: { steps: Step[]; startAt?: number; showTiming?: boolean; hunches?: Hunch[] } & StateProps) {
  const state = stateView({
    status: steps.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the steps",
    emptyTitle: "No steps here yet",
    emptyBody: "Steps appear once the plan is written.",
    framed: false,
    bare: false,
  });
  if (state) return state;
  return (
    <ol className="grid grid-cols-[minmax(0,1fr)] gap-x-6 lg:grid-cols-3">
      {steps.map((s, i) => (
        <StepItem key={s.title} step={s} number={startAt + i} showTiming={showTiming} hunch={hunches.find((h) => h.id === s.hunch_id)} />
      ))}
    </ol>
  );
}
