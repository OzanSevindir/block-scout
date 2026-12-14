// What every report screen shares: the report itself, the menu, and the sample banner.
import type { ReactNode } from "react";
import { notFound } from "next/navigation";
import type { ReportView } from "@/lib/report";
import { getReport, reportSlugs, whereFor } from "@/lib/samples";
import { AppShell, NextScreen, reportScreens, SampleBanner, type Screen, type ScreenId } from "@/components/core/app-shell";

export async function slugParams() {
  return (await reportSlugs()).map((slug) => ({ slug }));
}

export async function loadReport(slug: string): Promise<{ report: ReportView; screens: Screen[]; base: string; whereHref: string | null }> {
  const report = await getReport(slug);
  if (!report) notFound();
  const concept = await whereFor(slug);
  return { report, screens: reportScreens(slug, concept), base: `/report/${slug}`, whereHref: concept ? `/where/${concept}` : null };
}

export function ReportFrame({
  report,
  screens,
  current,
  children,
}: {
  report: ReportView;
  screens: Screen[];
  current: ScreenId;
  children: ReactNode;
}) {
  return (
    <AppShell
      screens={screens}
      current={current}
      banner={<SampleBanner concept={report.concept} area={report.area} snapshotDate={report.proof.snapshot_date} disclaimer={report.proof.disclaimer} />}
    >
      {children}
      <NextScreen screens={screens} current={current} />
    </AppShell>
  );
}

/** "Summary · bubble tea in the University District · Block Scout" */
export function screenTitle(screen: string, report: ReportView): string {
  return `${screen} · ${report.concept} in the ${report.area} · Block Scout`;
}
