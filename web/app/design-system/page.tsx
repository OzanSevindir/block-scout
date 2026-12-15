import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { defaultSlug, getLiveCosts, getReport, getWhere, whereFor } from "@/lib/samples";
import { ComponentGallery } from "./component-gallery";
import { TokenGallery } from "./token-gallery";

export const metadata: Metadata = {
  title: "Design system · Block Scout",
  description: "Block Scout’s design system, Clear: every token and every component in every state, filled from the sample report.",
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
      {/* the page's own bar, under the site header: the families of the library */}
      <div className="sticky top-0 z-40 border-b border-rule bg-paper">
        <div className="wrap flex flex-wrap items-center gap-x-8">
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
      </div>
      <div className="wrap flex-1 py-10 sm:py-14">
        <h1 className="max-w-[18ch] text-h1 sm:text-display">The Block Scout design system</h1>
        <p className="mt-4 max-w-[65ch] text-lead text-ink-muted">
          Clear: a white page, slate text, cobalt for you, and six status roles that each come with a word and an icon. The
          tokens and the new pieces come first; below them, every component in every state, filled from the sample report
          and the sample neighborhood scan. The components D2 has yet to rebuild already render in the new colours.
        </p>
        <section id="tokens" aria-labelledby="tokens-title" className="mt-14 scroll-mt-24">
          <h2 id="tokens-title" className="text-h1">Tokens</h2>
          <p className="mt-2 mb-8 max-w-[65ch] text-lead text-muted">The values live in one stylesheet and are documented in DESIGN.md.</p>
          <TokenGallery report={report} />
        </section>
        <div className="mt-20">
          <ComponentGallery report={report} where={where} costs={await getLiveCosts()} />
        </div>
        <p className="ruled mt-16 pt-6 text-small text-ink-muted">Shop names, figures and excerpts on this page come from the sample report.</p>
      </div>
    </div>
  );
}
