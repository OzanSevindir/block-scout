// The site's own frame, drawn once by the root layout around the one main landmark: the skip link, the logo and
// the site's four links (Home, How it works, Sample report, GitHub), and the footer line. A report's own screens
// are a bar inside the page (ReportBar); the sample's scan, Where to open, is one of its tabs, so "Sample report"
// is the current link there too.
import { Suspense } from "react";
import Link from "next/link";
import { defaultSlug, whereFor } from "@/lib/samples";
import { REPO_URL } from "@/lib/site";
import { LogoLockup } from "@/components/core/logo";
import { SiteLinks, type SiteLink } from "@/components/core/site-links";

export const MAIN_ID = "main";

export function SkipLink() {
  return (
    <a
      href={`#${MAIN_ID}`}
      className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-control focus:bg-page focus:px-3 focus:py-2 focus:text-cobalt focus:shadow-md"
    >
      Skip to the page
    </a>
  );
}

/** The logo, "Your block": nine city blocks with the middle one in cobalt, beside the wordmark. The lockup is
 *  drawn in the page (components/core/logo.tsx, the drawing of docs/brand/logo-light.svg), 32 pixels high here. */
export function Logo() {
  return (
    <Link href="/" className="flex min-h-14 items-center">
      <LogoLockup className="h-8 w-auto" />
    </Link>
  );
}

export async function SiteHeader() {
  const slug = await defaultSlug();
  const concept = await whereFor(slug);
  const links: SiteLink[] = [
    { id: "home", label: "Home", href: "/", under: "/" },
    { id: "how", label: "How it works", href: "/how-it-works", under: "/how-it-works" },
    ...(slug ? [{ id: "sample", label: "Sample report", href: `/report/${slug}`, under: concept ? [`/report/${slug}`, `/where/${concept}`] : `/report/${slug}` }] : []),
    { id: "github", label: "GitHub", href: REPO_URL, under: REPO_URL, outside: true },
  ];
  return (
    <header className="border-b border-border bg-page">
      <div className="wrap flex items-center justify-between gap-x-8">
        <Logo />
        <nav aria-label="Block Scout">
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
    <footer className="border-t border-border">
      <p className="wrap py-6 text-small text-muted">Block Scout reads public listings and reviews. A snapshot, not an endorsement or criticism.</p>
    </footer>
  );
}
