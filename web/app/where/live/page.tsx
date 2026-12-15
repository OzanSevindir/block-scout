// Where to open, for a scan this tab ran live: the same screen as the shipped scan, drawn from the tab
// (components/live/live-views.tsx). Every neighborhood offers "Run a full report here".
import type { Metadata } from "next";
import { LiveWhere } from "@/components/live/live-views";
import { getLiveCosts, whereConcepts } from "@/lib/samples";

export const metadata: Metadata = { title: "Where to open · Your live scan · Block Scout" };

export default async function LiveWherePage() {
  const concept = (await whereConcepts())[0];
  return <LiveWhere sampleHref={concept ? `/where/${concept}` : "/"} costs={await getLiveCosts()} />;
}
