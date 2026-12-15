// Customers of a live report: the same screen as the sample's, drawn from the report this tab ran
// (components/live/live-views.tsx). Nothing here is prerendered from data: the report lives in the tab.
import type { Metadata } from "next";
import { LiveReport } from "@/components/live/live-views";
import { defaultSlug } from "@/lib/samples";

export const metadata: Metadata = { title: "Customers · Your live report · Block Scout" };

export default async function LiveCustomers() {
  const slug = await defaultSlug();
  return <LiveReport screen="customers" sampleHref={slug ? `/report/${slug}` : "/"} />;
}
