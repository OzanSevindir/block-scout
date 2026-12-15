// How it works, for the shipped sample: the screen is components/screens/how.tsx, shared with a live report's
// own How it works (/report/live/how-it-works).
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { defaultSlug, getReport, whereFor } from "@/lib/samples";
import { reportScreens } from "@/components/core/app-shell";
import { HowScreen } from "@/components/screens/how";

export const metadata: Metadata = {
  title: "How it works · Block Scout",
  description: "How a Block Scout report is made: the steps, the sources, how sure we are, and what a run costs.",
};

export default async function HowItWorks() {
  const slug = await defaultSlug();
  const report = slug ? await getReport(slug) : null;
  if (!slug || !report) notFound();
  const concept = await whereFor(slug);
  return <HowScreen report={report} screens={reportScreens(slug, concept)} buildingHref={`/report/${slug}/building`} />;
}
