// This week of a live report: the same screen as the sample's, drawn from the report this tab ran
// (components/live/live-views.tsx). Nothing here is prerendered from data: the report lives in the tab.
import type { Metadata } from "next";
import { LiveReport } from "@/components/live/live-views";
import { defaultSlug } from "@/lib/samples";

export const metadata: Metadata = { title: "This week · Your live report · Block Scout" };

export default async function LiveThisWeek() {
  const slug = await defaultSlug();
  return <LiveReport screen="this-week" sampleHref={slug ? `/report/${slug}` : "/"} />;
}
