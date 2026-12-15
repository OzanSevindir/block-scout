// The frame every screen sits in: the wordmark, the report's screens, and the sample banner.
import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { cx, dayLabel, placeName } from "@/lib/format";
import { CurrentIntoView } from "@/components/core/current-into-view";
import { Skeleton, type StateProps } from "@/components/core/states";

export type Screen = { id: string; label: string; href: string };

export type ScreenId = "summary" | "competition" | "customers" | "plan" | "this-week" | "where" | "how";

/** The seven screens of a report, in reading order. A screen whose data is missing (no scan for the idea) is left out. */
export function reportScreens(slug: string, whereConcept: string | null): Screen[] {
  const base = `/report/${slug}`;
  return [
    { id: "summary", label: "Summary", href: base },
    { id: "competition", label: "Competition", href: `${base}/competition` },
    { id: "customers", label: "Customers", href: `${base}/customers` },
    { id: "plan", label: "Plan", href: `${base}/plan` },
    { id: "this-week", label: "This week", href: `${base}/this-week` },
    ...(whereConcept ? [{ id: "where", label: "Where to open", href: `/where/${whereConcept}` }] : []),
    // a live report's own How it works shows its sources and what its calls cost
    { id: "how", label: "How it works", href: slug === "live" ? `${base}/how-it-works` : "/how-it-works" },
  ];
}

/** The top bar. The current screen is marked by weight and an ink rule, and named to a screen reader. */
export function TopNav({
  current,
  screens,
  label = "Report",
  skipTo,
  children,
  status = "ready",
}: {
  current?: string | null;
  screens: readonly Screen[];
  /** What the menu is, for a screen reader. */
  label?: string;
  /** The id the skip link jumps to. Without it there is no skip link. */
  skipTo?: string;
  /** What sits under the bar, inside the header: the sample banner. */
  children?: ReactNode;
} & StateProps) {
  const OUTSIDE = ["where", "how"];
  const firstOutside = screens.some((s) => s.id === "summary") ? screens.find((s) => OUTSIDE.includes(s.id))?.id : undefined;
  return (
    <header className="nav bg-paper">
      <div className="border-b border-rule">
      <div className="wrap flex flex-wrap items-center justify-between gap-x-8">
        {skipTo ? (
          <a href={`#${skipTo}`} className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-control focus:bg-sheet focus:px-3 focus:py-2">
            Skip to the page
          </a>
        ) : null}
        <Link href="/" className="flex min-h-14 items-center font-display text-h3 tracking-[-0.02em] transition-colors duration-(--duration-quick) hover:text-ink-muted active:text-ink-muted">
          Block Scout
        </Link>
        <nav
          aria-label={label}
          className="min-w-0 basis-full overflow-x-auto lg:basis-auto"
        >
          <CurrentIntoView />
          {status === "loading" ? (
            <div className="flex min-h-14 items-center gap-6" role="status">
              <span className="sr-only">Loading the menu</span>
              {["w-16", "w-24", "w-20", "w-14"].map((w) => (
                <Skeleton key={w} className={`h-4 ${w}`} />
              ))}
            </div>
          ) : status === "empty" || status === "error" || screens.length === 0 ? (
            <p className="flex min-h-14 items-center text-ink-muted">
              {status === "error" ? "The menu did not load. Reload the page." : "Start a report to see its screens."}
            </p>
          ) : (
            <ul className="flex w-max gap-x-1 pr-8 lg:pr-0">
              {screens.map((s) => {
                const here = s.id === current;
                return (
                  // "Where to open" and "How it works" are not parts of this report: a rule sets them apart
                  <li key={s.id} className={s.id === firstOutside ? "ml-2 border-l border-rule-strong pl-2" : undefined}>
                    <Link
                      href={s.href}
                      aria-current={here ? "page" : undefined}
                      className={cx(
                        "flex min-h-11 items-center border-b-2 px-2.5 whitespace-nowrap transition-colors duration-(--duration-quick) focus-visible:-outline-offset-2 lg:min-h-14",
                        here ? "border-ink font-medium text-ink" : "border-transparent text-ink-muted hover:text-ink active:border-rule-strong active:text-ink",
                      )}
                    >
                      {s.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          )}
        </nav>
      </div>
      </div>
      {children}
    </header>
  );
}

/** Says, on every screen, what this is (the shipped sample, or the visitor's own live report), which day it
 *  describes, and the fairness line. */
export function SampleBanner({
  concept,
  area,
  title,
  kind = "sample",
  snapshotDate,
  disclaimer,
  status = "ready",
}: {
  concept: string;
  area: string;
  /** sample: the shipped sample. live: a report the visitor ran with their own keys, kept in their tab only. */
  kind?: "sample" | "live";
  /** What this is, when it is not one neighborhood's report: "A sample scan: bubble tea across Seattle". */
  title?: string;
  /** YYYY-MM-DD */
  snapshotDate: string | null;
  disclaimer: string;
} & StateProps) {
  if (status === "loading")
    return (
      <div className="border-b border-rule bg-sunk">
        <div className="wrap py-3" role="status">
          <span className="sr-only">Loading the sample note</span>
          <Skeleton className="h-4 w-3/5 bg-paper" />
        </div>
      </div>
    );
  return (
    <aside aria-label="About this report" className="border-b border-rule bg-sunk">
      <p className="wrap py-3 text-small">
        {status === "error" ? (
          <span>We could not tell which report this is. Reload the page before you rely on it.</span>
        ) : status === "empty" ? (
          <span>No report is open. Start one from the home page.</span>
        ) : (
          <>
            <span className="font-medium">
              {title ?? (kind === "live" ? `Your live report: ${concept} in ${placeName(area)}` : `A sample report: ${concept} in ${placeName(area)}`)}
              {snapshotDate ? `, as of ${dayLabel(snapshotDate)}` : ""}.
            </span>{" "}
            {kind === "live" ? <span className="text-ink-muted">It is kept in this browser tab only. </span> : null}
            {/* on a phone the fairness line is in the footer of every screen; here it would cost a third line */}
            <span className="hidden text-ink-muted sm:inline">{disclaimer}</span>
          </>
        )}
      </p>
    </aside>
  );
}

export function AppShell({
  children,
  current,
  screens,
  banner,
  navLabel,
  closing,
}: {
  children: ReactNode;
  current?: string | null;
  screens: readonly Screen[];
  /** The sample banner, or nothing on a live report. */
  banner?: ReactNode;
  navLabel?: string;
  /** Home's closing call: it sits in the footer, above the legal line, and the footer takes a screen. */
  closing?: ReactNode;
}) {
  return (
    <>
      <TopNav current={current} screens={screens} label={navLabel} skipTo="main">
        {banner}
      </TopNav>
      {/* every child of main is a section (Band or Section) that holds the page column */}
      <main id="main" className={closing ? "flex-1" : "flex-1 pb-8 sm:pb-14"}>
        {children}
      </main>
      <footer className={cx("footer closing", closing ? "flex flex-col" : "border-t border-rule")}>
        <div className={cx("wrap", closing ? "flex flex-1 flex-col" : null)}>
          {closing ? <div className="py-16 lg:py-24">{closing}</div> : null}
          <p className={cx("py-6 text-small text-ink-muted", closing ? "ruled" : null)}>Block Scout reads public listings and reviews. A snapshot, not an endorsement or criticism.</p>
        </div>
      </footer>
    </>
  );
}

/** The way on, at the foot of a screen: the next screen of the report, by name. */
export function NextScreen({ screens, current }: { screens: readonly Screen[]; current: string }) {
  const next = screens[screens.findIndex((s) => s.id === current) + 1];
  if (!next) return null;
  return (
    <Band>
      <p className="ruled pt-4">
        <Link href={next.href} className="link inline-flex min-h-11 items-center gap-1.5 text-lead font-medium">
          Next: {next.label}
          <ArrowRight aria-hidden="true" className="size-4 text-ink-muted" />
        </Link>
      </p>
    </Band>
  );
}

/** A part of a screen with no heading of its own: the first band holds the page head and what leads the screen. */
export function Band({ children, className, id, ...rest }: { children: ReactNode; className?: string; id?: string } & React.HTMLAttributes<HTMLElement>) {
  return (
    <section id={id} className={cx("py-8 sm:py-10", className)} {...rest}>
      <div className="wrap">{children}</div>
    </section>
  );
}

/** The top of a screen: its question as the one h1, and a line that says what the screen holds. */
export function PageHead({
  title,
  lead,
  quiet = false,
  children,
}: {
  title: string;
  lead?: ReactNode;
  /** One step smaller: for a screen whose answer, just below, is the largest thing on it. */
  quiet?: boolean;
  children?: ReactNode;
}) {
  return (
    <header className="mb-8 sm:mb-10">
      <h1 className={cx("max-w-[24ch] [overflow-wrap:anywhere]", quiet ? "text-h1" : "text-h1 sm:text-display")}>{title}</h1>
      {lead ? <p className="mt-3 max-w-[60ch] text-lead text-ink-muted">{lead}</p> : null}
      {children}
    </header>
  );
}

/** A section of a screen: an h2, an optional line under it, and room above so sections read apart. */
export function Section({
  id,
  title,
  lead,
  children,
  className,
}: {
  id?: string;
  title: string;
  lead?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section id={id} aria-labelledby={id ? `${id}-title` : undefined} className={cx("scroll-mt-6 py-8 sm:py-10", className)}>
      <div className="wrap">
        <h2 id={id ? `${id}-title` : undefined} className="text-h2">
          {title}
        </h2>
        {lead ? <p className="mt-2 max-w-[60ch] text-ink-muted">{lead}</p> : null}
        <div className="mt-6">{children}</div>
      </div>
    </section>
  );
}
