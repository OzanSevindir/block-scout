// Building your report, live: the run streams its steps here, then the report opens (/report/live).
import type { Metadata } from "next";
import { AppShell, Band } from "@/components/core/app-shell";
import { LiveBuild } from "@/components/live/live-build";
import { defaultSlug, getLiveCosts } from "@/lib/samples";

export const metadata: Metadata = { title: "Building your report · Block Scout" };

export default async function LiveBuilding() {
  const slug = await defaultSlug();
  return (
    <AppShell screens={[{ id: "how", label: "How it works", href: "/how-it-works" }]} navLabel="Block Scout">
      <Band>
        <div className="mx-auto w-full max-w-prose">
          <h1 className="sr-only">Building your report</h1>
          <p className="mb-5 max-w-[60ch] text-lead text-ink-muted">A live report reads today’s listings and reviews. It takes a few minutes; keep this tab open.</p>
          <LiveBuild kind="report" sampleHref={slug ? `/report/${slug}` : "/"} costs={await getLiveCosts()} />
        </div>
      </Band>
    </AppShell>
  );
}
