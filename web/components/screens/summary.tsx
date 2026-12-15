// Summary: the answer first, as a short conversation (your question, then the verdict, its conditions and how
// sure) beside the money headline; then the three reasons, each led by whether to do it or test it first, with
// the numbers and the proof; then what to watch out for and what to do first.
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { Band, Section } from "@/components/core/app-shell";
import { ChatAnswer } from "@/components/core/chat-answer";
import { OpenOnHash } from "@/components/core/open-on-hash";
import { ReasonCard } from "@/components/core/reason-card";
import { StepList, WatchOutList } from "@/components/core/rows";
import { buttonPrimary } from "@/components/core/states";
import { MoneyHeadline } from "@/components/plan/money-headline";
import { ReportFrame, type ScreenProps } from "@/components/screens/frame";

export function SummaryScreen({ report, screens, base, live = false }: ScreenProps) {
  const first = report.recipe.filter((s) => s.timing === "do_first");
  const later = report.recipe.length - first.length;
  return (
    <ReportFrame report={report} screens={screens} live={live} current="summary">
      <OpenOnHash />
      {/* the answer first, as a short conversation (your question is the page's heading), beside what it takes
          in drinks a day. The numbers behind each condition are in the reason cards below, once. */}
      <Band>
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 sm:grid-cols-2 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:gap-8">
          <ChatAnswer view={report} questionAs="h1" proofHref="#proof-1" />
          <MoneyHeadline check={report.money_check} detailHref={`${base}/plan#money-check`} />
        </div>
      </Band>

      <Section id="reasons" title="Why this answer?">
        {/* two columns on a tablet (the third reason spans both), three on a laptop */}
        <div className="grid grid-cols-[minmax(0,1fr)] gap-6 sm:grid-cols-2 lg:grid-cols-3 sm:[&>*:last-child:nth-child(odd)]:col-span-2 lg:[&>*:last-child:nth-child(odd)]:col-span-1">
          {report.reasons.map((r, i) => (
            <ReasonCard key={r.headline} reason={r} proofId={`proof-${i + 1}`} />
          ))}
        </div>
        <p className="mt-6">
          <Link href={`${base}/plan`} className={buttonPrimary}>
            See the full plan
            <ArrowRight aria-hidden="true" className="size-4" />
          </Link>
        </p>
      </Section>

      <Section id="watch-outs" title="What could go wrong?">
        <WatchOutList items={report.watch_outs} />
      </Section>

      <Section id="do-first" title="What should I do first?">
        {first.length > 0 ? (
          <StepList steps={first} hunches={report.hunches} />
        ) : (
          <p className="max-w-[60ch] text-muted">The plan puts no step first. Its steps, in order, are on the plan.</p>
        )}
        <p className="mt-2">
          <Link href={`${base}/plan`} className="link inline-flex min-h-11 items-center gap-1.5 font-medium">
            {later > 0 ? `See the full plan, with ${later} more ${later === 1 ? "step" : "steps"}` : "See the full plan"}
            <ArrowRight aria-hidden="true" className="size-4 text-muted" />
          </Link>
        </p>
      </Section>
    </ReportFrame>
  );
}
