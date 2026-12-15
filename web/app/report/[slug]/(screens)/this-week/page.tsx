// This week: what is coming up, which rival dipped further than chance explains, and copy ready to post.
import type { Metadata } from "next";
import { ThisWeekScreen } from "@/components/screens/this-week";
import { loadReport, screenTitle, slugParams } from "../../frame";

export const generateStaticParams = slugParams;

export async function generateMetadata({ params }: PageProps<"/report/[slug]/this-week">): Promise<Metadata> {
  const { report } = await loadReport((await params).slug);
  return { title: screenTitle("This week", report) };
}

export default async function ThisWeek({ params }: PageProps<"/report/[slug]/this-week">) {
  const { report, screens, base } = await loadReport((await params).slug);
  return <ThisWeekScreen report={report} screens={screens} base={base} />;
}
