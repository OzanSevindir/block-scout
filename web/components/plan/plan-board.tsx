// The plan as one sheet: Do first, Next and Later side by side on a wide screen, in order on a phone.
// Step numbers run through the whole plan, because the order matters.
import type { ReactNode } from "react";
import { Sparkles } from "lucide-react";
import type { ForMarketers as Marketers, Hunch, RecipeStep as Step } from "@/lib/report";
import { cx, sentenceCase } from "@/lib/format";
import { RulingTag } from "@/components/core/chips";
import { StepItem } from "@/components/core/rows";
import { EmptyState, Sheet, stateView, type StateProps } from "@/components/core/states";

const COLUMNS = [
  { id: "do_first", label: "Do first" },
  { id: "next", label: "Next" },
  { id: "later", label: "Later" },
] as const;

export function PlanBoard({ steps, hunches = [], status = "ready", onRetry }: { steps: Step[]; hunches?: Hunch[] } & StateProps) {
  const state = stateView({
    status: steps.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the plan",
    lines: 6,
    emptyTitle: "No plan yet",
    emptyBody: "The plan is written once the hunches behind it have been tested.",
  });
  if (state) return state;
  const numbered = steps.map((s, i) => ({ step: s, number: i + 1 }));
  const used = COLUMNS.filter((c) => numbered.some((x) => x.step.timing === c.id));
  const unused = COLUMNS.filter((c) => !used.includes(c));
  return (
    <Sheet>
      <div className={cx("grid gap-x-10 gap-y-8", used.length === 2 ? "lg:grid-cols-2" : used.length >= 3 ? "lg:grid-cols-3" : "")}>
        {used.map((c) => {
          const mine = numbered.filter((x) => x.step.timing === c.id);
          return (
            <section key={c.id} aria-labelledby={`plan-${c.id}`} className="min-w-0">
              <h3 id={`plan-${c.id}`} className="flex items-baseline justify-between gap-3 text-h3">
                {c.label}
                <span className="font-sans text-small text-ink-muted">
                  <span className="figure">{mine.length}</span> {mine.length === 1 ? "step" : "steps"}
                </span>
              </h3>
              {mine.length === 0 ? (
                <EmptyState bare title="Nothing here yet" className="ruled mt-3 pt-4">
                  The plan puts no step this far out.
                </EmptyState>
              ) : (
                <ol className="mt-3">
                  {mine.map((x) => (
                    <StepItem key={x.step.title} step={x.step} number={x.number} hunch={hunches.find((h) => h.id === x.step.hunch_id)} />
                  ))}
                </ol>
              )}
            </section>
          );
        })}
      </div>
      {/* a stage with no step is said in a line, not given a column of its own */}
      {unused.length > 0 ? (
        <p className="ruled mt-2 pt-4 text-ink-muted">
          {unused.map((c) => c.label).join(" and ")}: the plan puts no step here yet.
        </p>
      ) : null}
    </Sheet>
  );
}

/** Claude's own idea, beside the hunch it rests on: the step, then the belief, its ruling and what changes if it fails. */
export function IdeaCard({
  step,
  hunch,
  stepNumber,
  status = "ready",
  onRetry,
}: {
  step: Step | null;
  hunch: Hunch | null;
  /** Its number in the plan above, so the card points at the step and does not repeat it. */
  stepNumber?: number;
} & StateProps) {
  const state = stateView({
    status: step ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "Claude’s idea",
    lines: 5,
    emptyTitle: "No idea beyond the usual plays",
    emptyBody: "Claude adds an idea of its own only when a tested hunch supports it. None did in this report.",
  });
  if (state || !step) return state;
  return (
    <Sheet>
      <div className="grid gap-x-10 gap-y-6 lg:grid-cols-2">
        <div className="min-w-0">
          <p className="inline-flex items-center gap-1.5 text-ink-muted">
            <Sparkles aria-hidden="true" className="size-4" strokeWidth={1.75} />
            {stepNumber ? `Step ${stepNumber} of the plan above` : "A step of the plan above"}
          </p>
          <h3 className="mt-2 text-h2 [overflow-wrap:anywhere]">{step.title}</h3>
          <p className="mt-3 max-w-[60ch] text-ink-muted">Not a standard move for a new shop. Claude, the AI model that wrote this plan, designed it for this market.</p>
        </div>
        <div className="ruled min-w-0 pt-5 lg:border-t-0 lg:border-l lg:border-rule lg:pt-0 lg:pl-10">
          <p className="label">The hunch it rests on</p>
          {hunch ? (
            <>
              <p className="mt-2 text-lead font-medium [overflow-wrap:anywhere]">{hunch.hunch}</p>
              <div className="mt-3">
                <RulingTag hunch={hunch} />
              </div>
              <p className="mt-3 max-w-[60ch]">{hunch.ruling}</p>
              <p className="mt-2 max-w-[60ch] text-ink-muted">{hunch.if_fails}</p>
            </>
          ) : (
            <EmptyState bare title="This idea rests on no tested hunch" className="mt-3">
              Treat it as a suggestion, and check it against your own numbers.
            </EmptyState>
          )}
        </div>
      </div>
    </Sheet>
  );
}

function Term({ term, children }: { term: string; children: ReactNode }) {
  return (
    <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
      <dt className="label">{term}</dt>
      <dd className="min-w-0 max-w-[75ch] [overflow-wrap:anywhere]">{children}</dd>
    </div>
  );
}

const ERRC_ORDER = ["eliminate", "reduce", "raise", "create"];

/** The same plan in marketing terms, for readers who want them. The only place those terms appear. */
export function ForMarketers({ block, status = "ready", onRetry }: { block: Marketers | null } & StateProps) {
  const state = stateView({
    status: block ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the marketing terms",
    lines: 5,
    emptyTitle: "No marketing summary for this report",
    emptyBody: "It is written with the plan.",
    framed: false,
    bare: true,
  });
  if (state || !block) return state;
  const errc = [...ERRC_ORDER.filter((k) => block.errc[k]), ...Object.keys(block.errc).filter((k) => !ERRC_ORDER.includes(k))];
  return (
    <div className="min-w-0">
      {block.trend_note ? <p className="mb-3 text-ink-muted">{block.trend_note}</p> : null}
      <p className="label">The marketing mix (4P)</p>
      <dl className="mt-1">
        <Term term="Product">{block.four_p.product}</Term>
        <Term term="Price">{block.four_p.price}</Term>
        <Term term="Place">{block.four_p.place}</Term>
        <Term term="Promotion">{block.four_p.promotion}</Term>
      </dl>
      <p className="label mt-6">Eliminate, reduce, raise, create (ERRC)</p>
      <dl className="mt-1">
        {errc.map((k) => (
          <Term key={k} term={sentenceCase(k)}>
            {block.errc[k].length === 0 ? (
              <span className="text-ink-muted">Nothing in this report.</span>
            ) : (
              <ul className="grid gap-2">
                {block.errc[k].map((x) => (
                  <li key={x.item}>
                    <span className="font-medium">{x.item}</span>
                    {x.evidence ? <span className="block text-small text-ink-muted">{x.evidence}</span> : null}
                  </li>
                ))}
              </ul>
            )}
          </Term>
        ))}
      </dl>
      <p className="label mt-6">Plays from the playbook</p>
      <ul className="mt-1">
        {block.playbook_refs.map((p) => (
          <li key={p.play_id} className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
            <p className="label">
              {p.lane}
              <span className={cx("block font-normal", p.condition_met === false && "text-ink-faint")}>
                {p.used_in.length > 0 ? `Used in ${p.used_in.map((u) => (u === "recipe" ? "the plan" : "this week")).join(" and ")}` : "Not used"}
              </span>
            </p>
            <div className="min-w-0 max-w-[75ch]">
              <p className="font-medium [overflow-wrap:anywhere]">{p.name}</p>
              {p.evidence ? <p className="mt-1 text-small text-ink-muted [overflow-wrap:anywhere]">{p.evidence}</p> : null}
              {p.kpi ? (
                <p className="mt-1 text-small text-ink-muted [overflow-wrap:anywhere]">
                  <span className="font-medium">KPI: </span>
                  {p.kpi}
                </p>
              ) : null}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
