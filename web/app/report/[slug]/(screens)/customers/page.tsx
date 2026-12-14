// Customers: what people love first, in three lines; then what costs stars (Fix first leads) beside what
// people wish for; then when they come and who they are.
import type { Metadata } from "next";
import { Band, PageHead, Section } from "@/components/core/app-shell";
import { LovesAndWishes, TopLoves, WhoComes } from "@/components/customers/voices";
import { BusyHoursStrip } from "@/components/market/busy-hours-strip";
import { StakesGroups, StarsAtStake } from "@/components/plan/stars-at-stake";
import { loadReport, ReportFrame, screenTitle, slugParams } from "../../frame";

export const generateStaticParams = slugParams;

export async function generateMetadata({ params }: PageProps<"/report/[slug]/customers">): Promise<Metadata> {
  const { report } = await loadReport((await params).slug);
  return { title: screenTitle("Customers", report) };
}

const LOVES_FIRST = 3; // lines of love the screen opens with

export default async function Customers({ params }: PageProps<"/report/[slug]/customers">) {
  const { report, screens } = await loadReport((await params).slug);
  // "Fix first: service. Must match: taste." Groups with no topic are left out; low stakes is not the answer
  const answer = report.stars_at_stake.groups
    .filter((g) => g.group !== "low_stakes" && g.topics.length > 0)
    .map((g) => `${g.label}: ${g.topics.map((t) => t.topic).join(", ")}.`);
  return (
    <ReportFrame report={report} screens={screens} current="customers">
      <Band>
      <PageHead
        title="What do customers love and complain about?"
        lead={
          <>
            {/* the answer first, in the report's own group names and topics; how much was read comes after */}
            {answer.length > 0 ? <span className="block font-medium text-ink">{answer.join(" ")}</span> : null}
            {report.confidence_reason}
          </>
        }
      />
      {/* love before complaints: the top lines, one sentence each */}
      <TopLoves customers={report.customers} limit={LOVES_FIRST} />
      </Band>

      <Section id="stars" title="Which complaints cost stars?">
      <StakesGroups stakes={report.stars_at_stake} headingless />
      <div className="mt-5 grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <StarsAtStake stakes={report.stars_at_stake} />
        <LovesAndWishes stacked skipLoves={LOVES_FIRST} customers={report.customers} singleWishes={report.proof.single_review_wishes} />
      </div>
      </Section>

      <Section id="when" title="When do people come, and who are they?">
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-[minmax(0,8fr)_minmax(0,4fr)]">
          <BusyHoursStrip busy={report.busy_hours} title="When people come" />
          <WhoComes customers={report.customers} />
        </div>
      </Section>
    </ReportFrame>
  );
}
