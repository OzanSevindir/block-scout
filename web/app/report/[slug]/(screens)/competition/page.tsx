// Competition: where the shops are, fairly told. The map beside the shop list; the shops we read as full
// cards (two shown, the rest behind "Show more"); then prices and new arrivals.
import type { Metadata } from "next";
import { CompetitionScreen } from "@/components/screens/competition";
import { loadReport, screenTitle, slugParams } from "../../frame";

export const generateStaticParams = slugParams;

export async function generateMetadata({ params }: PageProps<"/report/[slug]/competition">): Promise<Metadata> {
  const { report } = await loadReport((await params).slug);
  return { title: screenTitle("Competition", report) };
}

export default async function Competition({ params }: PageProps<"/report/[slug]/competition">) {
  const { report, screens, base } = await loadReport((await params).slug);
  return <CompetitionScreen report={report} screens={screens} base={base} />;
}
