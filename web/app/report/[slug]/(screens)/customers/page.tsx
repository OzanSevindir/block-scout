// Customers: what costs stars first (Fix first leads), then what people love and wish for,
// then when they come and who they are.
import type { Metadata } from "next";
import { Band, PageHead, Section } from "@/components/core/app-shell";
import { LovesAndWishes, WhoComes } from "@/components/customers/voices";
import { BusyHoursStrip } from "@/components/market/busy-hours-strip";
import { StakesGroups, StarsAtStake } from "@/components/plan/stars-at-stake";
import { loadReport, ReportFrame, screenTitle, slugParams } from "../../frame";

export const generateStaticParams = slugParams;

export async function generateMetadata({ params }: PageProps<"/report/[slug]/customers">): Promise<Metadata> {
  const { report } = await loadReport((await params).slug);
  return { title: screenTitle("Customers", report) };
}

export default async function Customers({ params }: PageProps<"/report/[slug]/customers">) {
  const { report, screens } = await loadReport((await params).slug);
  return (
    <ReportFrame report={report} screens={screens} current="customers">
      <Band>
      <PageHead title="What do customers love and complain about?" lead={report.confidence_reason} />
      <StakesGroups stakes={report.stars_at_stake} />
      <div className="mt-5 grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <StarsAtStake stakes={report.stars_at_stake} />
        <LovesAndWishes stacked customers={report.customers} singleWishes={report.proof.single_review_wishes} />
      </div>
      </Band>

      <Section id="when" title="When do people come, and who are they?">
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-[minmax(0,8fr)_minmax(0,4fr)]">
          <BusyHoursStrip busy={report.busy_hours} title="When people come" />
          <WhoComes customers={report.customers} />
        </div>
      </Section>
    </ReportFrame>
  );
}
