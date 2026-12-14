// One step of the plan: what to do, why (one sentence, one number), how the owner will know it works.
// The steps are numbered because their order matters: the first is the most urgent.
import { Sparkles } from "lucide-react";
import type { RecipeStep as Step } from "@/lib/report";
import { ProofDrawer } from "@/components/core/proof-drawer";
import { Sheet, stateView, type StateProps } from "@/components/core/states";

const TIMING = { do_first: "Do first", next: "Next", later: "Later" } as const;

export function RecipeStep({
  step,
  number,
  status = "ready",
  onRetry,
}: { step: Step | null; number: number } & StateProps) {
  const state = stateView({
    status: step ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "this step",
    emptyTitle: "No step here yet",
    emptyBody: "Steps appear once the plan is written.",
  });
  if (state || !step) return state;
  return (
    <Sheet as="article">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-small text-ink-muted">
        <span className="figure flex size-7 items-center justify-center rounded-full border border-rule-control font-medium text-ink">
          <span className="sr-only">Step </span>
          {number}
        </span>
        <span className="font-medium">{TIMING[step.timing]}</span>
        {step.kind === "claude_idea" ? (
          <span className="inline-flex items-center gap-1">
            <Sparkles aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
            Claude’s idea, tested against the data
          </span>
        ) : null}
      </div>
      <h3 className="mt-3 text-h3 [overflow-wrap:anywhere]">{step.title}</h3>
      {step.why ? <p className="mt-3 max-w-[60ch]">{step.why}</p> : null}
      <dl className="mt-5 mb-1">
        <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
          <dt className="label">How you’ll know</dt>
          <dd>{step.how_to_measure}</dd>
        </div>
      </dl>
      <ProofDrawer proof={step.proof} />
    </Sheet>
  );
}
