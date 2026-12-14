// This week: what is coming up, which rival dipped further than chance explains, and copy ready to post.
import type { Metadata } from "next";
import { Band, PageHead, Section } from "@/components/core/app-shell";
import { ShowMore } from "@/components/core/show-more";
import { CalendarStrip } from "@/components/plan/calendar-strip";
import { CaptionCard, InStoreSign } from "@/components/plan/caption-card";
import { AlertList } from "@/components/week/alert-list";
import { loadReport, ReportFrame, screenTitle, slugParams } from "../../frame";

export const generateStaticParams = slugParams;

export async function generateMetadata({ params }: PageProps<"/report/[slug]/this-week">): Promise<Metadata> {
  const { report } = await loadReport((await params).slug);
  return { title: screenTitle("This week", report) };
}

export default async function ThisWeek({ params }: PageProps<"/report/[slug]/this-week">) {
  const { report, screens } = await loadReport((await params).slug);
  const week = report.this_week;
  // the report's own lines on why a possible dip raises no alert
  const dipNote = report.proof.method_sections.find((s) => s.id === "dips")?.notes.filter((n) => /possible dip|alert/i.test(n)).join(" ");
  const [first, ...rest] = week.captions;
  return (
    <ReportFrame report={report} screens={screens} current="this-week">
      <Band>
        <PageHead title="What should I do this week?" lead={`${week.date_range}.`} />
        {/* the answer first: this week's moves, one line each */}
        {week.captions.length > 0 ? (
          <ol className="mb-8 border-b border-rule">
            {week.captions.map((c, i) => (
              <li key={c.title} className="ruled grid grid-cols-[2.25rem_minmax(0,1fr)] items-baseline gap-x-3 py-3 lg:grid-cols-[2.25rem_minmax(0,1fr)_minmax(0,1fr)]">
                <span className="figure text-ink-muted">
                  <span className="sr-only">Move </span>
                  {i + 1}
                </span>
                <span className="text-lead font-medium [overflow-wrap:anywhere]">{c.title}</span>
                <span className="col-start-2 text-ink-muted lg:col-start-3 [overflow-wrap:anywhere]">{c.when}</span>
              </li>
            ))}
          </ol>
        ) : null}
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
          <CaptionCard caption={first ?? null} primary headingAs="h2" />
          {first ? <InStoreSign text={first.sign || null} /> : null}
        </div>
        {rest.length > 0 ? (
          <ShowMore more={`Show the ${rest.length === 1 ? "other caption" : `other ${rest.length} captions`} and ${rest.length === 1 ? "its sign" : "their signs"}`} less="Show fewer captions" className="mt-5 grid gap-5">
            {rest.map((c) => (
              <div key={c.title} className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
                <CaptionCard caption={c} headingAs="h2" />
                <InStoreSign text={c.sign || null} />
              </div>
            ))}
          </ShowMore>
        ) : null}
      </Band>

      <Section id="why" title="Why these moves?" lead="What is coming up near the shop, and which shop slipped further than chance explains.">
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-[minmax(0,8fr)_minmax(0,4fr)]">
          <CalendarStrip items={week.calendar} rangeLabel={week.calendar_range ?? undefined} days={week.calendar_days} />
          <AlertList alerts={week.alerts} note={dipNote} />
        </div>
      </Section>
    </ReportFrame>
  );
}
