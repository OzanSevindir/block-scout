// How it works: the steps, where the data comes from and when it was fetched, how sure we are and what a
// dip's odds mean, the method notes, and what a run like this would cost.
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import Link from "next/link";
import { ArrowRight, ExternalLink } from "lucide-react";
import type { DataSource } from "@/lib/report";
import { dayLabel } from "@/lib/format";
import { defaultSlug, getReport, whereFor } from "@/lib/samples";
import { HACKATHON_URL } from "@/lib/site";
import { AppShell, Band, PageHead, reportScreens, SampleBanner, Section } from "@/components/core/app-shell";
import { Disclosure, SourceList } from "@/components/core/proof-drawer";
import { Sheet } from "@/components/core/states";
import { HowSureGuide, MethodNotes } from "@/components/how/method-notes";
import { Pipeline } from "@/components/how/pipeline";
import { CostReceipt } from "@/components/plan/cost-receipt";

export const metadata: Metadata = {
  title: "How it works · Block Scout",
  description: "How a Block Scout report is made: the steps, the sources, how sure we are, and what a run costs.",
};

// the report's own names for its link lists, in plain words
const LINKS: Record<string, string> = {
  rivals: "Shop listings and review pages",
  customers: "Review pages we read",
  price_tip: "Menu pages",
  this_week: "Calendars",
  money_check: "Money check sources",
  trends: "Trend articles",
};

export default async function HowItWorks() {
  const slug = await defaultSlug();
  const report = slug ? await getReport(slug) : null;
  if (!slug || !report) notFound();
  const concept = await whereFor(slug);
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
      screens={reportScreens(slug, concept)}
      current="how"
      banner={<SampleBanner concept={report.concept} area={report.area} snapshotDate={p.snapshot_date} disclaimer={p.disclaimer} />}
    >
      <Band>
        <PageHead title="How Block Scout works" lead="Code does the counting, Claude does the reading and the writing, and every number is checked before you see it." />
        <Pipeline steps={report.how_it_works.steps} />
        <p className="mt-4">
          <Link href={`/report/${slug}/building`} className="link inline-flex min-h-11 items-center gap-1.5 font-medium">
            Watch how a report is built
            <ArrowRight aria-hidden="true" className="size-4 text-ink-muted" />
          </Link>
        </p>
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
        This sample is a snapshot from {dayLabel(p.snapshot_date)}. Block Scout began at the Claude x Tavily Build Day in Seattle.{" "}
        <a href={HACKATHON_URL} target="_blank" rel="noreferrer" className="link inline-flex items-center gap-1.5 text-ink">
          See the hackathon version
          <ExternalLink aria-hidden="true" className="size-3.5" />
          <span className="sr-only">(opens in a new tab)</span>
        </a>
      </p>
      </Band>
    </AppShell>
  );
}
