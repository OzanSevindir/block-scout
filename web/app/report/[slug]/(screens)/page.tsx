// Summary: the answer first. The verdict beside the money headline, the three reasons in a row,
// then what to watch out for and what to do first, as ruled rows.
import type { Metadata } from "next";
import { SummaryScreen } from "@/components/screens/summary";
import { loadReport, screenTitle, slugParams } from "../frame";

export const generateStaticParams = slugParams;

export async function generateMetadata({ params }: PageProps<"/report/[slug]">): Promise<Metadata> {
  const { report } = await loadReport((await params).slug);
  return { title: screenTitle("Summary", report), description: report.verdict_sentence };
}

export default async function Summary({ params }: PageProps<"/report/[slug]">) {
  const { report, screens, base } = await loadReport((await params).slug);
  return <SummaryScreen report={report} screens={screens} base={base} />;
}
