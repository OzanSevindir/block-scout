// How it works for a live report: the same screen as the sample's, with the live run's own sources, method
// notes (the search plan it used among them) and cost, from the token counts the API reported.
import type { Metadata } from "next";
import { LiveReport } from "@/components/live/live-views";
import { defaultSlug } from "@/lib/samples";

export const metadata: Metadata = { title: "How it works · Your live report · Block Scout" };

export default async function LiveHowItWorks() {
  const slug = await defaultSlug();
  return <LiveReport screen="how" sampleHref={slug ? `/report/${slug}` : "/"} />;
}
