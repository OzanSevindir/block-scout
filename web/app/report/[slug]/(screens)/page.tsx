// Summary: the answer first. The verdict beside the money headline, the three reasons in a row,
// then what to watch out for and what to do first, as ruled rows.
import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { Band, PageHead, Section } from "@/components/core/app-shell";
import { ReasonCard } from "@/components/core/reason-card";
import { StepList, WatchOutList } from "@/components/core/rows";
import { VerdictCard } from "@/components/core/verdict-card";
import { MoneyHeadline } from "@/components/plan/money-headline";
import { loadReport, ReportFrame, screenTitle, slugParams } from "../frame";

export const generateStaticParams = slugParams;

export async function generateMetadata({ params }: PageProps<"/report/[slug]">): Promise<Metadata> {
  const { report } = await loadReport((await params).slug);
  return { title: screenTitle("Summary", report), description: report.verdict_sentence };
}

export default async function Summary({ params }: PageProps<"/report/[slug]">) {
  const { report, screens, base } = await loadReport((await params).slug);
  const first = report.recipe.filter((s) => s.timing === "do_first");
  const later = report.recipe.length - first.length;
  return (
    <ReportFrame report={report} screens={screens} current="summary">
      <Band>
      <PageHead title={report.question} quiet />
      {/* a twelve-column grid with 24-pixel gutters: every card starts and ends on one of its lines */}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 sm:grid-cols-2 lg:grid-cols-12">
        <div className="grid min-w-0 lg:col-span-7">
          <VerdictCard view={report} showQuestion={false} headingAs="p" reasonsHref={`${base}/plan`} actionLabel="See the full plan" />
        </div>
        <div className="grid min-w-0 lg:col-span-5">
          <MoneyHeadline check={report.money_check} detailHref={`${base}/plan#money-check`} />
        </div>
      </div>
      </Band>

      <Section id="reasons" title="Why this answer?">
        {/* two columns on a tablet (the third reason spans both), three on a laptop */}
        <div className="grid grid-cols-[minmax(0,1fr)] gap-6 sm:grid-cols-2 lg:grid-cols-3 sm:[&>*:last-child:nth-child(odd)]:col-span-2 lg:[&>*:last-child:nth-child(odd)]:col-span-1">
          {report.reasons.map((r) => (
            <ReasonCard key={r.headline} reason={r} />
          ))}
        </div>
      </Section>

      <Section id="watch-outs" title="What could go wrong?">
        <WatchOutList items={report.watch_outs} />
      </Section>

      <Section id="do-first" title="What should I do first?">
        {first.length > 0 ? (
          <StepList steps={first} hunches={report.hunches} />
        ) : (
          <p className="max-w-[60ch] text-ink-muted">The plan puts no step first. Its steps, in order, are on the plan.</p>
        )}
        <p className="mt-2">
          <Link href={`${base}/plan`} className="link inline-flex min-h-11 items-center gap-1.5 font-medium">
            {later > 0 ? `See the full plan, with ${later} more ${later === 1 ? "step" : "steps"}` : "See the full plan"}
            <ArrowRight aria-hidden="true" className="size-4 text-ink-muted" />
          </Link>
        </p>
      </Section>
    </ReportFrame>
  );
}
