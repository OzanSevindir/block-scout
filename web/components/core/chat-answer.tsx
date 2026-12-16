// The answer as a short conversation: your question in a cobalt bubble, and Block Scout's answer in a white card.
// The answer is the verdict as a pill, each condition once as a row (do it, or test it first), how sure we are
// and the way to the proof. Summary shows it at full width. Home shows it on a stage (`framed`): a grey frame the
// question breaks out of at the top right and the answer at the bottom left, both floating above it, with two
// small proof chips on its other two corners (`chips`). The numbers, the evidence and the proof belong to the
// reason cards below it, so nothing is said twice.
// Everything is in the server's HTML: the arrival is the stylesheet's (globals.css).
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import type { ReportView } from "@/lib/report";
import { cx, sentenceCase } from "@/lib/format";
import { STAGE_SCRIPT } from "@/lib/stage";
import { ChatArrival, StageDrift } from "@/components/core/chat-arrival";
import { SureMeter } from "@/components/core/chips";
import { Figures } from "@/components/core/figures";
import { LogoMark } from "@/components/core/logo";
import { stateView, type StateProps } from "@/components/core/states";
import { IconTile, roleText, SIGNALS, VerdictPill } from "@/components/core/status";

export type ChatView = Pick<ReportView, "question" | "verdict" | "verdict_clauses" | "confidence_level" | "confidence_label" | "confidence_reason">;

export function ChatAnswer({
  view,
  proofHref,
  questionAs: Question = "p",
  framed = false,
  chips,
  id,
  status = "ready",
  onRetry,
  className,
}: {
  view: ChatView | null;
  /** Where "See the proof" goes: the first reason's proof drawer on Summary. Without it there is no link. */
  proofHref?: string;
  /** "h1" on Summary, where your question is the page's heading. */
  questionAs?: "h1" | "p";
  /** On a stage: a grey frame the question and the answer break out of (Home). */
  framed?: boolean;
  /** The stage's proof chips, on its two free corners. Real text, read after the answer. */
  chips?: React.ReactNode;
  id?: string;
  className?: string;
} & StateProps) {
  const state = stateView({
    status: view ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the answer",
    errorBody: "The rest of the report is still here. Try again to see the answer.",
    lines: 4,
    emptyTitle: "No answer yet",
    emptyBody: "The answer appears when the report has read the shops and their reviews.",
  });
  if (state || !view) return state;
  return (
    <div
      id={id}
      // the stage's own script marks it before React arrives (lib/stage.ts)
      suppressHydrationWarning={framed}
      className={cx(
        "min-w-0",
        // the frame stands back from the column's edges by as much as its pieces break out of it, so the answer's
        // left edge and the question's right edge are the column's own
        // (its hairline is a ring drawn inside, so the break-outs are whole steps of the scale)
        framed && "stage relative m-3 rounded-panel bg-surface-subtle p-4 ring-1 ring-border ring-inset sm:p-6 lg:mt-6 lg:mr-8 lg:mb-8 lg:ml-10",
        // a chip hangs 16 pixels under the answer, so the stage is taller by the chip and its gap
        framed && chips ? "sm:mb-15 lg:mb-20" : null,
        className,
      )}
    >
      <ChatArrival />
      {framed ? <StageDrift /> : null}
      {/* your question: right-aligned, cobalt, the speaker's corner at the bottom right. On the stage it breaks
          out of the frame's top right corner */}
      <div className={cx("flex justify-end pl-8 sm:pl-16", framed && "stage-bubble relative z-10 -mt-7 -mr-7 sm:-mt-9 sm:-mr-9 lg:-mt-12 lg:-mr-14")}>
        <Question className={cx("max-w-[26ch] rounded-bubble rounded-br-chip bg-cobalt px-5 py-3 font-sans text-h3 font-medium text-on-cobalt [overflow-wrap:anywhere]", framed && "shadow-md")}>
          <span className="sr-only">Your question: </span>
          {view.question}
        </Question>
      </div>
      {/* Block Scout's answer: left-aligned, under the sender line */}
      <p className={cx("mt-4 flex items-center gap-2 text-small font-medium text-strong", framed && "stage-sender")}>
        {/* the logo's mark as Block Scout's avatar */}
        <LogoMark className="size-6" />
        Block Scout
        {framed ? null : (
          <span aria-hidden="true" className="chat-dots items-center gap-1 pl-1">
            <span className="size-1.5 rounded-full bg-neutral" />
            <span className="size-1.5 rounded-full bg-neutral" />
            <span className="size-1.5 rounded-full bg-neutral" />
          </span>
        )}
      </p>
      {/* on the stage the answer breaks out of the frame's bottom left corner */}
      <div
        className={cx(
          "@container mt-2 rounded-bubble rounded-tl-chip border border-border bg-page p-4 shadow-md sm:p-6",
          framed ? "stage-card relative z-10 -mb-7 -ml-7 sm:-mb-9 sm:-ml-9 lg:-mb-14 lg:-ml-16" : "chat-reply",
        )}
      >
        <div className="stage-pill w-fit origin-left">
          <VerdictPill verdict={view.verdict} conditions={view.verdict_clauses.length} />
        </div>
        <ul className="mt-4">
          {view.verdict_clauses.map((clause, i) => {
            const signal = SIGNALS.stance[clause.stance];
            return (
              <li
                key={clause.text}
                style={{ "--i": i } as React.CSSProperties}
                className="stage-row ruled grid grid-cols-[auto_minmax(0,1fr)] items-start gap-x-3 gap-y-1 py-3 @sm:grid-cols-[auto_minmax(0,1fr)_auto]"
              >
                <IconTile signal={signal} className="@sm:self-center" />
                <p className="min-w-0 self-center text-lead font-medium text-strong [overflow-wrap:anywhere]">{sentenceCase(clause.text)}</p>
                {/* the stance word comes right after the condition, to the eye and to a screen reader; where the card is wide enough it sits at the row's end */}
                <p className={cx("col-start-2 text-small font-medium whitespace-nowrap @sm:col-start-3 @sm:self-center", roleText(signal.role))}>{clause.stance_label}</p>
              </li>
            );
          })}
        </ul>
        {/* on the stage the link has a line of its own, at the left */}
        <div className={cx("ruled flex gap-x-6 gap-y-1 pt-3", framed ? "flex-col items-start" : "flex-wrap items-center justify-between")}>
          <p className="min-w-0">
            <span className="mr-2 inline-flex items-center gap-2 font-medium text-strong">
              <SureMeter level={view.confidence_level} />
              How sure: {view.confidence_label}.
            </span>
            <span className="text-muted">
              <Figures text={view.confidence_reason} strong={false} />
            </span>
          </p>
          {proofHref ? (
            <Link href={proofHref} className="link inline-flex min-h-11 items-center gap-1.5 font-medium whitespace-nowrap">
              See the proof
              <ArrowRight aria-hidden="true" className="size-4" />
            </Link>
          ) : null}
        </div>
      </div>
      {framed ? chips : null}
      {/* last, so every piece is there when it runs: the stage waits unseen until it is first in view */}
      {framed ? <script dangerouslySetInnerHTML={{ __html: STAGE_SCRIPT }} /> : null}
    </div>
  );
}
