// The answer as a short conversation: your question in a cobalt bubble, and Block Scout's answer in a white card.
// The answer is the verdict as a pill, each condition once as a row (do it, or test it first), how sure we are
// and the way to the proof. Home shows it in a chat window; Summary shows it at full width with each
// condition's facts. Everything is in the server's HTML: the arrival is the stylesheet's (globals.css).
import Image from "next/image";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import type { ReportView } from "@/lib/report";
import { cx, sentenceCase } from "@/lib/format";
import { ChatArrival } from "@/components/core/chat-arrival";
import { SureMeter } from "@/components/core/chips";
import { Figures } from "@/components/core/figures";
import { stateView, type StateProps } from "@/components/core/states";
import { IconTile, roleText, SIGNALS, VerdictPill } from "@/components/core/status";
import { FactChip } from "@/components/core/verdict-card";

export type ChatView = Pick<ReportView, "question" | "verdict" | "verdict_clauses" | "confidence_level" | "confidence_label" | "confidence_reason">;

export function ChatAnswer({
  view,
  proofHref,
  questionAs: Question = "p",
  facts = false,
  framed = false,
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
  /** The facts under each condition (Summary). Home shows the conditions alone. */
  facts?: boolean;
  /** In a chat window: a panel of its own (Home). */
  framed?: boolean;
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
    <div id={id} className={cx("min-w-0", framed && "rounded-panel border border-border bg-surface-subtle p-4 shadow-md sm:p-6", className)}>
      <ChatArrival />
      {/* your question: right-aligned, cobalt, the speaker's corner at the bottom right */}
      <div className="flex justify-end pl-8 sm:pl-16">
        <Question className="max-w-[26ch] rounded-bubble rounded-br-chip bg-cobalt px-5 py-3 font-sans text-h3 font-medium text-on-cobalt [overflow-wrap:anywhere]">
          <span className="sr-only">Your question: </span>
          {view.question}
        </Question>
      </div>
      {/* Block Scout's answer: left-aligned, under the sender line */}
      <p className="mt-4 flex items-center gap-2 text-small font-medium text-strong">
        {/* today's favicon as the avatar; the logo takes its place in D2 */}
        <Image src="/icon.svg" alt="" width={24} height={24} unoptimized className="size-6 rounded-full" />
        Block Scout
        <span aria-hidden="true" className="chat-dots items-center gap-1 pl-1">
          <span className="size-1.5 rounded-full bg-neutral" />
          <span className="size-1.5 rounded-full bg-neutral" />
          <span className="size-1.5 rounded-full bg-neutral" />
        </span>
      </p>
      <div className="chat-reply mt-2 rounded-bubble rounded-tl-chip border border-border bg-page p-4 shadow-md sm:p-6">
        <VerdictPill verdict={view.verdict} conditions={view.verdict_clauses.length} />
        <ul className="mt-4">
          {view.verdict_clauses.map((clause) => {
            const signal = SIGNALS.stance[clause.stance];
            return (
              <li
                key={clause.text}
                className={cx(
                  "ruled grid grid-cols-[auto_minmax(0,1fr)] items-start gap-x-3 gap-y-1 py-3",
                  facts ? "lg:grid-cols-[auto_minmax(0,16rem)_minmax(0,1fr)_auto] lg:gap-x-6" : "sm:grid-cols-[auto_minmax(0,1fr)_auto]",
                )}
              >
                <IconTile signal={signal} className={facts ? "lg:self-center" : "sm:self-center"} />
                <p className="min-w-0 self-center text-lead font-medium text-strong [overflow-wrap:anywhere]">{sentenceCase(clause.text)}</p>
                {/* the stance word comes right after the condition, to the eye and to a screen reader; from a laptop up it sits at the row's end */}
                <p className={cx("col-start-2 text-small font-medium whitespace-nowrap", facts ? "lg:col-start-4 lg:row-start-1 lg:self-center" : "sm:col-start-3 sm:self-center", roleText(signal.role))}>
                  {clause.stance_label}
                </p>
                {facts ? (
                  <ul className="col-start-2 mt-1 grid gap-1.5 lg:col-start-3 lg:row-start-1 lg:mt-0 lg:self-center">
                    {clause.facts.map((f) => (
                      <li key={f.id}>
                        <FactChip fact={f} />
                      </li>
                    ))}
                  </ul>
                ) : null}
              </li>
            );
          })}
        </ul>
        <div className="ruled flex flex-wrap items-center justify-between gap-x-6 gap-y-1 pt-3">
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
    </div>
  );
}
