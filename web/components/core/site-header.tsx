// The site's own frame, drawn once by the root layout around the one main landmark: the skip link, the wordmark and
// the ways into the sample, and the footer line. A report's own screens are a bar inside the page (ReportBar).
import { Suspense } from "react";
import Link from "next/link";
import { defaultSlug, whereFor } from "@/lib/samples";
import { SiteLinks, type SiteLink } from "@/components/core/site-links";

export const MAIN_ID = "main";

export function SkipLink() {
  return (
    <a
      href={`#${MAIN_ID}`}
      className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-control focus:bg-sheet focus:px-3 focus:py-2"
    >
      Skip to the page
    </a>
  );
}

export async function SiteHeader() {
  const slug = await defaultSlug();
  const concept = await whereFor(slug);
  const links: SiteLink[] = [
    ...(slug ? [{ id: "sample", label: "Sample report", href: `/report/${slug}`, under: `/report/${slug}` }] : []),
    ...(concept ? [{ id: "where", label: "Where to open", href: `/where/${concept}`, under: `/where/${concept}` }] : []),
    { id: "how", label: "How it works", href: "/how-it-works", under: "/how-it-works" },
  ];
  return (
    <header className="nav border-b border-rule bg-paper">
      <div className="wrap flex flex-wrap items-center justify-between gap-x-8">
        <Link href="/" className="flex min-h-14 items-center font-display text-h3 tracking-[-0.02em] transition-colors duration-(--duration-quick) hover:text-ink-muted active:text-ink-muted">
          Block Scout
        </Link>
        <nav aria-label="Block Scout" className="min-w-0 basis-full overflow-x-auto lg:basis-auto">
          {/* which link is the current one comes from the address: until it is known, the links without a mark */}
          <Suspense fallback={<SiteLinks links={links} fixed={null} />}>
            <SiteLinks links={links} />
          </Suspense>
        </nav>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="footer border-t border-rule">
      <p className="wrap py-6 text-small text-ink-muted">Block Scout reads public listings and reviews. A snapshot, not an endorsement or criticism.</p>
    </footer>
  );
}
