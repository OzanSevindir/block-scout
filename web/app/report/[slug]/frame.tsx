// Loading a shipped sample report for its screens. The screens themselves are in components/screens, shared
// with the live report (/report/live), which loads its view in the visitor's tab instead.
import { notFound } from "next/navigation";
import type { ReportView } from "@/lib/report";
import { getReport, reportSlugs, whereFor } from "@/lib/samples";
import { reportScreens, type Screen } from "@/components/core/app-shell";

export { screenTitle } from "@/components/screens/frame";

export async function slugParams() {
  return (await reportSlugs()).map((slug) => ({ slug }));
}

export async function loadReport(slug: string): Promise<{ report: ReportView; screens: Screen[]; base: string; whereHref: string | null }> {
  const report = await getReport(slug);
  if (!report) notFound();
  const concept = await whereFor(slug);
  return { report, screens: reportScreens(slug, concept), base: `/report/${slug}`, whereHref: concept ? `/where/${concept}` : null };
}
