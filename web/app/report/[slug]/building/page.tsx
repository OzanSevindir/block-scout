// Building your report: the sample's steps, replayed in about six seconds, then the way into the report.
// Reached from "Watch how a report is built" on Home and on How it works; a live run will wait here.
import type { Metadata } from "next";
import { AppShell, Band } from "@/components/core/app-shell";
import { BuildReplay } from "@/components/home/build-replay";
import { loadReport, slugParams } from "../frame";

export const generateStaticParams = slugParams;

export const metadata: Metadata = { title: "How the sample report was made · Block Scout" };

export default async function Building({ params }: PageProps<"/report/[slug]/building">) {
  const { slug } = await params;
  const { base } = await loadReport(slug);
  return (
    <AppShell screens={[{ id: "how", label: "How it works", href: "/how-it-works" }]} navLabel="Block Scout">
      <Band>
      <div className="mx-auto w-full max-w-prose">
        <h1 className="sr-only">How the sample report was made</h1>
        <p className="mb-5 max-w-[60ch] text-lead text-ink-muted">A short replay. A live report runs the same steps on today’s listings and reviews.</p>
        <BuildReplay reportHref={base} />
      </div>
      </Band>
    </AppShell>
  );
}
