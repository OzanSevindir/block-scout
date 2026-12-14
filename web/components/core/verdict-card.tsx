// The answer first: the owner's question, the verdict in one sentence, then the verdict in parts,
// each saying whether to do it or to test it first, with the facts it rests on.
import Link from "next/link";
import { ArrowRight, Check, FlaskConical } from "lucide-react";
import type { FactRef, ReportView } from "@/lib/report";
import { sentenceCase } from "@/lib/format";
import { SureMeter, SureWord } from "@/components/core/chips";
import { Figures } from "@/components/core/figures";
import { buttonPrimary, Sheet, stateView, type StateProps } from "@/components/core/states";

/** A fact the report states by name: the number as it reads, and what it counts. */
export function FactChip({ fact }: { fact: FactRef }) {
  return (
    <span className="flex max-w-full min-w-0 flex-wrap items-baseline gap-x-2 gap-y-0.5 text-small">
      <span className="min-w-0 [overflow-wrap:anywhere]">
        <span className="text-body">
          <Figures text={fact.text} />
        </span>{" "}
        <span className="text-ink-muted">{fact.meaning}</span>
      </span>
      {/* on a phone the level always takes its own line, so every fact wraps the same way */}
      <span className="basis-full sm:basis-auto">
        <SureWord level={fact.how_sure} />
      </span>
    </span>
  );
}

export function VerdictCard({
  view,
  reasonsHref,
  actionLabel = "See the three reasons",
  showQuestion = true,
  compact = false,
  headingAs: Heading = "h2",
  status = "ready",
  onRetry,
}: {
  view: Pick<ReportView, "question" | "verdict_sentence" | "verdict_clauses" | "confidence_level" | "confidence_label" | "confidence_reason"> | null;
  /** Where the card's one filled button goes. Without it there is no button. */
  reasonsHref?: string;
  actionLabel?: string;
  /** False when the screen's own heading already asks the question. */
  showQuestion?: boolean;
  /** The verdict and its parts without the facts under each part: for a preview that links to the full card. */
  compact?: boolean;
  /** "p" where the card is a preview under another heading (Home's hero), so it adds no heading of its own. */
  headingAs?: "h2" | "p";
} & StateProps) {
  const state = stateView({
    status: view ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the verdict",
    errorBody: "The rest of the report is still here. Try again to see the answer.",
    lines: 4,
    emptyTitle: "No verdict yet",
    emptyBody: "The verdict appears when the report has read the shops and their reviews.",
  });
  if (state || !view) return state;
  return (
    // the card lays itself out by its own width, not the screen's: beside the money check on a tablet it is narrow
    <Sheet className="@container">
      {showQuestion ? <p className="mb-6 text-lead text-ink-muted">{view.question}</p> : null}
      <Heading className="max-w-[22ch] font-display text-h1 text-balance @lg:text-display [overflow-wrap:anywhere]">{view.verdict_sentence}</Heading>
      {/* on a phone the way on sits right under the answer, so it is seen without scrolling past the parts */}
      {reasonsHref ? (
        <div className="mt-5 sm:hidden">
          <Link href={reasonsHref} className={buttonPrimary}>
            {actionLabel}
            <ArrowRight aria-hidden="true" className="size-4" />
          </Link>
        </div>
      ) : null}
      {/* the full card is ruled and signed as it arrives (globals.css, .ruled-in); a preview stays still */}
      <ul className={compact ? "mt-5" : "ruled-in mt-5"}>
        {view.verdict_clauses.map((clause, i) => {
          const test = clause.stance === "test";
          const Icon = test ? FlaskConical : Check;
          return (
            <li key={clause.text} style={{ "--i": i } as React.CSSProperties} className="ruled grid gap-x-6 gap-y-2 py-4 @lg:grid-cols-[10rem_1fr]">
              <p className="inline-flex items-center gap-2 self-start text-small font-medium text-ink-muted @lg:pt-1">
                <Icon aria-hidden="true" className="ink-mark size-4 shrink-0" strokeWidth={1.75} />
                {clause.stance_label}
              </p>
              <div className="min-w-0">
                <p className="max-w-[60ch] text-lead font-medium">{sentenceCase(clause.text)}</p>
                {compact ? null : (
                  <ul className="mt-2 grid gap-1.5">
                    {clause.facts.map((f) => (
                      <li key={f.id}>
                        <FactChip fact={f} />
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </li>
          );
        })}
        <li style={{ "--i": view.verdict_clauses.length } as React.CSSProperties} className="ruled grid gap-x-6 gap-y-1 py-4 @lg:grid-cols-[10rem_1fr]">
          <p className="label">How sure</p>
          <p>
            <span className="mr-2 inline-flex items-center gap-2 font-medium">
              <SureMeter level={view.confidence_level} />
              {view.confidence_label}.
            </span>
            {view.confidence_reason}
          </p>
        </li>
      </ul>
      {reasonsHref ? (
        <div className="mt-2 hidden sm:block">
          <Link href={reasonsHref} className={buttonPrimary}>
            {actionLabel}
            <ArrowRight aria-hidden="true" className="size-4" />
          </Link>
        </div>
      ) : null}
    </Sheet>
  );
}
