// What a screen puts inside the page: the report's bar, the sample banner, and the sections' frames.
import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { cx, dayLabel, placeName } from "@/lib/format";
import { CurrentIntoView } from "@/components/core/current-into-view";
import { Skeleton, type StateProps } from "@/components/core/states";
import { SIGNALS } from "@/components/core/status";

export type Screen = {
  id: string;
  label: string;
  href: string;
  /** A page of the site, not of this report: it is in the site header, and only the "Next" link names it. */
  site?: boolean;
};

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
    // the sample's scan and How it works are in the site header; a live run's own are part of its bar
    ...(whereConcept ? [{ id: "where", label: "Where to open", href: `/where/${whereConcept}`, site: slug !== "live" }] : []),
    // a live report's own How it works shows its sources and what its calls cost
    { id: "how", label: "How it works", href: slug === "live" ? `${base}/how-it-works` : "/how-it-works", site: slug !== "live" },
  ];
}

/** A report's own menu: its screens, in a bar that stays at the top of the window while the page scrolls under
 *  it. The current screen is marked by weight and a cobalt rule, and named to a screen reader. On a phone the bar
 *  scrolls sideways, fades at the edge that has more, and keeps the current screen in view (CurrentIntoView). */
export function ReportBar({
  current,
  screens,
  label = "Report",
  sticky = true,
  status = "ready",
}: {
  current?: string | null;
  screens: readonly Screen[];
  /** What the menu is, for a screen reader. */
  label?: string;
  /** False where the bar is a specimen and must stay in its place (the design system). */
  sticky?: boolean;
} & StateProps) {
  return (
    <div className={cx("border-b border-border bg-page", sticky && "sticky top-0 z-30")}>
      <nav aria-label={label} className="wrap overflow-x-auto">
        <CurrentIntoView />
        {status === "loading" ? (
          <div className="flex min-h-12 items-center gap-6" role="status">
            <span className="sr-only">Loading the menu</span>
            {["w-16", "w-24", "w-20", "w-14"].map((w) => (
              <Skeleton key={w} className={`h-4 ${w}`} />
            ))}
          </div>
        ) : status === "empty" || status === "error" || screens.length === 0 ? (
          <p className="flex min-h-12 items-center text-muted">
            {status === "error" ? "The menu did not load. Reload the page." : "Start a report to see its screens."}
          </p>
        ) : (
          <ul className="-ml-3 flex w-max gap-x-1 pr-8 lg:pr-0">
            {screens.map((s) => {
              const here = s.id === current;
              return (
                <li key={s.id}>
                  <Link
                    href={s.href}
                    aria-current={here ? "page" : undefined}
                    className={cx(
                      "flex min-h-12 items-center border-b-2 px-3 whitespace-nowrap transition-colors duration-(--duration-quick) focus-visible:-outline-offset-2",
                      here ? "border-cobalt font-medium text-strong" : "border-transparent text-muted hover:text-strong active:text-strong",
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
  label = "About this report",
  status = "ready",
}: {
  /** The note's name, for a screen reader. A page that shows more than one (the design system) names each. */
  label?: string;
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
  const frame = "wrap mt-4";
  const box = "flex items-start gap-3 rounded-card border border-info-edge bg-info-tint px-4 py-3 text-small";
  if (status === "loading")
    return (
      <div className={frame} role="status">
        <span className="sr-only">Loading the sample note</span>
        <Skeleton className="h-11 w-full" />
      </div>
    );
  const Icon = SIGNALS.sample.icon;
  return (
    // an Info alert: it says what you are looking at before you read a number
    <aside aria-label={label} className={frame}>
      <div className={box}>
        <Icon aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-info" strokeWidth={2} />
        <p className="min-w-0 text-muted">
          {status === "error" ? (
            <span>We could not tell which report this is. Reload the page before you rely on it.</span>
          ) : status === "empty" ? (
            <span>No report is open. Start one from the home page.</span>
          ) : (
            <>
              <span className="font-medium text-strong">
                {title ?? (kind === "live" ? `Your live report: ${concept} in ${placeName(area)}` : `A sample report: ${concept} in ${placeName(area)}`)}
                {snapshotDate ? `, as of ${dayLabel(snapshotDate)}` : ""}.
              </span>{" "}
              {kind === "live" ? <span>It is kept in this browser tab only. </span> : null}
              {/* on a phone the fairness line is in the footer of every screen; here it would cost a third line */}
              <span className="hidden sm:inline">{disclaimer}</span>
            </>
          )}
        </p>
      </div>
    </aside>
  );
}

export function AppShell({
  children,
  current,
  screens,
  banner,
  closing,
}: {
  children: ReactNode;
  current?: string | null;
  /** The report's own screens, for its bar. None on a page that is not part of a report. */
  screens?: readonly Screen[];
  /** The sample banner, or the live one. */
  banner?: ReactNode;
  /** Home's closing call: the last section of the page. */
  closing?: ReactNode;
}) {
  const bar = (screens ?? []).filter((s) => !s.site);
  return (
    <>
      {bar.length > 0 ? <ReportBar current={current} screens={bar} /> : null}
      {banner}
      {/* every child is a section (Band or Section) that holds the page column. Under a report bar, anything that
          sticks to the top of the window (a table's head row) stops below the bar */}
      <div className={closing ? undefined : "pb-8 sm:pb-14"} style={bar.length > 0 ? ({ "--sticky-top": "var(--bar-height)" } as React.CSSProperties) : undefined}>
        {children}
      </div>
      {closing ? (
        <section className="closing">
          <div className="wrap py-section">{closing}</div>
        </section>
      ) : null}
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
          <ArrowRight aria-hidden="true" className="size-4 text-muted" />
        </Link>
      </p>
    </Band>
  );
}

/** A part of a screen with no heading of its own: the first band holds the page head and what leads the screen. */
export function Band({ children, className, id, ...rest }: { children: ReactNode; className?: string; id?: string } & React.HTMLAttributes<HTMLElement>) {
  return (
    <section id={id} className={cx("section", className)} {...rest}>
      <div className="wrap">{children}</div>
    </section>
  );
}

/** The top of a screen: its question as the one h1, and a line that says what the screen holds. */
export function PageHead({
  title,
  lead,
  quiet = false,
  headingAs: Heading = "h1",
  children,
}: {
  /** "p" where the head is a specimen on another page, so that page keeps its one first-level heading. */
  headingAs?: "h1" | "p";
  title: string;
  lead?: ReactNode;
  /** One step smaller: for a screen whose answer, just below, is the largest thing on it. */
  quiet?: boolean;
  children?: ReactNode;
}) {
  return (
    <header className="mb-8 sm:mb-10">
      <Heading className={cx("max-w-[24ch] font-display text-strong text-balance [overflow-wrap:anywhere]", quiet ? "text-h1" : "text-h1 sm:text-display")}>{title}</Heading>
      {lead ? <p className="mt-3 max-w-[60ch] text-lead text-muted">{lead}</p> : null}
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
    <section id={id} aria-labelledby={id ? `${id}-title` : undefined} className={cx("section", className)}>
      <div className="wrap">
        <h2 id={id ? `${id}-title` : undefined} className="text-h2">
          {title}
        </h2>
        {lead ? <p className="mt-2 max-w-[60ch] text-muted">{lead}</p> : null}
        <div className="mt-6">{children}</div>
      </div>
    </section>
  );
}
