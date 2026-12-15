// Plan: what to do and in what order; Claude's own idea beside the hunch it rests on; what we checked;
// the money check; and, for those who want them, the marketing terms.
import type { Metadata } from "next";
import { PlanScreen } from "@/components/screens/plan";
import { loadReport, screenTitle, slugParams } from "../../frame";

export const generateStaticParams = slugParams;

export async function generateMetadata({ params }: PageProps<"/report/[slug]/plan">): Promise<Metadata> {
  const { report } = await loadReport((await params).slug);
  return { title: screenTitle("Plan", report) };
}

export default async function Plan({ params }: PageProps<"/report/[slug]/plan">) {
  const { report, screens, base } = await loadReport((await params).slug);
  return <PlanScreen report={report} screens={screens} base={base} />;
}
