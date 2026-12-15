import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { defaultSlug, getLiveCosts, getReport, getWhere, whereFor } from "@/lib/samples";
import { ComponentGallery } from "./component-gallery";
import { TokenGallery } from "./token-gallery";

export const metadata: Metadata = {
  title: "Design system · Block Scout",
  description: "Block Scout’s tokens and components: every token and every component in every state, filled from the sample report.",
};

const SECTIONS = [
  { href: "#tokens", label: "Tokens" },
  { href: "#core", label: "Core" },
  { href: "#market", label: "Market" },
  { href: "#plan", label: "Customers and plan" },
  { href: "#where", label: "Where to open" },
  { href: "#screens", label: "Screen pieces" },
];

// Every token and every component, in every state. The components are filled from the two shipped samples:
// the bubble tea report for the University District and the bubble tea "Where to open" scan.
export default async function DesignSystem() {
  const slug = await defaultSlug();
  const report = slug ? await getReport(slug) : null;
  const concept = await whereFor(slug);
  const where = concept ? await getWhere(concept) : null;
  if (!report || !where) notFound();
  return (
    <div className="flex min-h-full flex-1 flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-control focus:bg-sheet focus:px-3 focus:py-2">
        Skip to the tokens
      </a>
      <header className="sticky top-0 z-40 border-b border-rule bg-paper">
        <div className="wrap flex flex-wrap items-center gap-x-8">
          <Link href="/" className="flex min-h-14 items-center font-display text-h3 tracking-[-0.02em]">
            Block Scout
          </Link>
          <nav
            aria-label="Design system"
            className="min-w-0 basis-full overflow-x-auto [mask-image:linear-gradient(to_right,black_calc(100%-2.5rem),transparent)] sm:flex-1 sm:basis-0 sm:[mask-image:none]"
          >
            <ul className="flex w-max gap-x-1 pr-8 sm:pr-0">
              {SECTIONS.map((s) => (
                <li key={s.href}>
                  <a href={s.href} className="flex min-h-11 items-center px-2.5 whitespace-nowrap text-ink-muted transition-colors duration-150 first:pl-0 hover:text-ink sm:min-h-14 sm:first:pl-2.5">
                    {s.label}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </header>
      <main id="main" className="wrap flex-1 py-10 sm:py-14">
        <h1 className="max-w-[18ch] text-h1 sm:text-display">The Block Scout design system</h1>
        <p className="mt-4 max-w-[65ch] text-lead text-ink-muted">
          A survey sheet: warm paper, ink, flat white sheets ruled into rows, and one accent. Every token and every component is
          here in every state, filled from the sample report and the sample neighborhood scan.
        </p>
        <section id="tokens" aria-labelledby="tokens-title" className="mt-14 scroll-mt-24">
          <h2 id="tokens-title" className="text-h1">Tokens</h2>
          <p className="mt-2 mb-8 max-w-[65ch] text-lead text-ink-muted">The values live in one stylesheet and are documented in DESIGN.md.</p>
          <TokenGallery />
        </section>
        <div className="mt-20">
          <ComponentGallery report={report} where={where} costs={await getLiveCosts()} />
        </div>
      </main>
      <footer className="border-t border-rule">
        <p className="wrap py-6 text-small text-ink-muted">
          Shop names, figures and excerpts on this page come from the sample report. Based on public reviews. A snapshot, not an endorsement or criticism.
        </p>
      </footer>
    </div>
  );
}
