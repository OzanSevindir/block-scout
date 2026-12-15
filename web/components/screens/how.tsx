// How it works: the steps, where the data comes from and when it was fetched, how sure we are and what a dip's
// odds mean, the method notes, and what Claude's part costs. The same screen for the shipped sample (an
// estimate of cost per run) and for a live report (what that run's calls cost, from the API's own counts).
import Link from "next/link";
import { ArrowRight, ExternalLink } from "lucide-react";
import type { DataSource, ReportView } from "@/lib/report";
import { dayLabel } from "@/lib/format";
import { HACKATHON_URL } from "@/lib/site";
import { AppShell, Band, PageHead, SampleBanner, Section, type Screen } from "@/components/core/app-shell";
import { Disclosure, SourceList } from "@/components/core/proof-drawer";
import { Sheet } from "@/components/core/states";
import { HowSureGuide, MethodNotes } from "@/components/how/method-notes";
import { Pipeline } from "@/components/how/pipeline";
import { CostReceipt } from "@/components/plan/cost-receipt";

// the report's own names for its link lists, in plain words
const LINKS: Record<string, string> = {
  rivals: "Shop listings and review pages",
  customers: "Review pages we read",
  price_tip: "Menu pages",
  this_week: "Calendars",
  money_check: "Money check sources",
  trends: "Trend articles",
};

export function HowScreen({
  report,
  screens,
  live = false,
  buildingHref,
}: {
  report: ReportView;
  /** A live report's screens: its own How it works is one of them. The sample's is in the site header. */
  screens?: Screen[];
  /** A live report the visitor ran with their own keys, rather than the shipped sample. */
  live?: boolean;
  /** Where "Watch how a report is built" goes; none for a live report. */
  buildingHref?: string | null;
}) {
  const p = report.proof;
  const fetched: DataSource[] = [];
  const add = (s: DataSource) => {
    if (!fetched.some((x) => x.name === s.name)) fetched.push(s);
  };
  [...report.busy_hours.sources, ...report.features.sources, ...report.new_arrivals.sources, ...report.money_check.late_evidence.sources].forEach(add);
  if (report.area_drawn.source) add({ name: report.area_drawn.source.title, url: report.area_drawn.source.url, fetched_at: report.area_drawn.source_date });
  const lists = Object.entries(p.sources_by_section).filter(([, links]) => links.length > 0);
  return (
    <AppShell
      screens={screens}
      current="how"
      banner={
        <SampleBanner concept={report.concept} area={report.area} kind={live ? "live" : "sample"} snapshotDate={p.snapshot_date} disclaimer={p.disclaimer} />
      }
    >
      <Band>
        <PageHead title="How Block Scout works" lead="Code does the counting, Claude does the reading and the writing, and every number is checked before you see it." />
        <Pipeline steps={report.how_it_works.steps} />
        {buildingHref ? (
          <p className="mt-4">
            <Link href={buildingHref} className="link inline-flex min-h-11 items-center gap-1.5 font-medium">
              Watch how a report is built
              <ArrowRight aria-hidden="true" className="size-4 text-ink-muted" />
            </Link>
          </p>
        ) : null}
      </Band>

      <Section id="sure" title="How we grade the evidence">
        <HowSureGuide sections={p.method_sections} />
      </Section>

      <Section id="method" title="How the numbers are counted">
        <MethodNotes sections={p.method_sections} />
      </Section>

      <Section id="sources" title="Sources and cost">
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
          <Sheet>
            <h3 className="text-h3">Where the data comes from</h3>
            <p className="mt-1 text-ink-muted">Each source, with the day it was fetched.</p>
            <SourceList sources={fetched} className="mt-3" />
            {lists.map(([key, links]) => (
              <Disclosure key={key} label={`${LINKS[key] ?? key} (${links.length})`}>
                <SourceList sources={links} />
              </Disclosure>
            ))}
          </Sheet>
          <CostReceipt receipt={report.how_it_works.cost} />
        </div>
      </Section>

      <Band>
        <p className="max-w-[70ch] text-ink-muted">
          {live ? `Your live report was made on ${dayLabel(p.snapshot_date)}.` : `This sample is a snapshot from ${dayLabel(p.snapshot_date)}.`} Block Scout
          began at the Claude x Tavily Build Day in Seattle.{" "}
          <a href={HACKATHON_URL} target="_blank" rel="noreferrer" className="link text-ink">
            See the hackathon version
            <ExternalLink aria-hidden="true" className="ml-1 inline size-3.5 align-[-0.1em]" />
            <span className="sr-only">(opens in a new tab)</span>
          </a>
        </p>
      </Band>
    </AppShell>
  );
}
