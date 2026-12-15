// A live neighborhood scan: it streams its steps here, then the new Where to open page opens (/where/live).
import type { Metadata } from "next";
import { AppShell, Band } from "@/components/core/app-shell";
import { LiveBuild } from "@/components/live/live-build";
import { getLiveCosts, whereConcepts } from "@/lib/samples";

export const metadata: Metadata = { title: "Scanning the neighborhoods · Block Scout" };

export default async function LiveScanning() {
  const concept = (await whereConcepts())[0];
  return (
    <AppShell screens={[{ id: "how", label: "How it works", href: "/how-it-works" }]} navLabel="Block Scout">
      <Band>
        <div className="mx-auto w-full max-w-prose">
          <h1 className="sr-only">Scanning the neighborhoods</h1>
          <p className="mb-5 max-w-[60ch] text-lead text-ink-muted">A live scan reads today’s map listings in each neighborhood. It takes a minute or two; keep this tab open.</p>
          <LiveBuild kind="where" sampleHref={concept ? `/where/${concept}` : "/"} costs={await getLiveCosts()} />
        </div>
      </Band>
    </AppShell>
  );
}
