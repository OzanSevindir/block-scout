// What a screen puts inside the page: the report's bar, the sample banner, and the sections' frames.
import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowRight, CalendarDays, ListChecks, Map as MapIcon, MessageSquareText, Store, Users, Workflow, type LucideIcon } from "lucide-react";
import { cx, dayLabel, placeName } from "@/lib/format";
import { CurrentIntoView } from "@/components/core/current-into-view";
import { Illustration, type Spot } from "@/components/core/illustrations";
import { Skeleton, type StateProps } from "@/components/core/states";
import { SIGNALS } from "@/components/core/status";

export type Screen = {
  id: string;
  label: string;
  href: string;
  /** The question the screen answers, in its own words: its heading, or the line under it. Shown on the Next card. */
  question?: string;
  /** A page of the site, not of this report (How it works): it is in the site header, and only the "Next" link names it. */
  site?: boolean;
};

export type ScreenId = "summary" | "competition" | "customers" | "plan" | "this-week" | "where" | "how";

/** What each screen answers. A screen's own heading (or the line under it) reads from here, and so does the
 *  Next card that leads to it, so the two never drift apart. */
export const SCREEN_QUESTION = {
  competition: "Who am I up against?",
  customers: "What do customers love and complain about?",
  plan: "What should I do, and in what order?",
  "this-week": "What should I do this week?",
  where: "Neighborhoods compared for the same idea, re-ranked as you move three sliders.",
  how: "Code does the counting, Claude does the reading and the writing, and every number is checked before you see it.",
} as const;

/** Each screen's mark in the report bar, before its name. It takes the label's colour. */
export const SCREEN_ICON: Record<string, LucideIcon> = {
  summary: MessageSquareText,
  competition: Store,
  customers: Users,
  plan: ListChecks,
  where: MapIcon,
  "this-week": CalendarDays,
  how: Workflow,
};

/** The screens of a report, in reading order. A screen whose data is missing (no scan for the idea) is left out.
 *  The sample's scan is a tab of its report, between Plan and This week, and keeps its own address
 *  (/where/<concept>). A live report keeps its own order: its scan, when the tab holds one, after This week. */
export function reportScreens(slug: string, whereConcept: string | null): Screen[] {
  const base = `/report/${slug}`;
  const live = slug === "live";
  const where: Screen[] = whereConcept ? [{ id: "where", label: "Where to open", href: `/where/${whereConcept}`, question: SCREEN_QUESTION.where }] : [];
  return [
    { id: "summary", label: "Summary", href: base },
    { id: "competition", label: "Competition", href: `${base}/competition`, question: SCREEN_QUESTION.competition },
    { id: "customers", label: "Customers", href: `${base}/customers`, question: SCREEN_QUESTION.customers },
    { id: "plan", label: "Plan", href: `${base}/plan`, question: SCREEN_QUESTION.plan },
    ...(live ? [] : where),
    { id: "this-week", label: "This week", href: `${base}/this-week`, question: SCREEN_QUESTION["this-week"] },
    ...(live ? where : []),
    // How it works is in the site header; a live report's own (its sources and what its calls cost) is part of its bar
    { id: "how", label: "How it works", href: live ? `${base}/how-it-works` : "/how-it-works", site: !live, question: SCREEN_QUESTION.how },
  ];
}

/** A report's own menu: its screens, in a bar that stays at the top of the window while the page scrolls under
 *  it. Each tab is a mark and a name. The current one is cobalt, at medium weight, over a cobalt rule, and named
 *  to a screen reader; the others are in the text colour, and a hovered or pressed one stands on a subtle pill
 *  that is always there, so the label keeps its place. The rule is one line that slides from the screen you left
 *  to the one you opened. On a phone the bar scrolls sideways, fades at
 *  the edge that has more, and keeps the current screen in view (CurrentIntoView does all three). */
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
          <ul className="relative -ml-3 flex w-max gap-x-1 pr-8 lg:pr-0">
            {screens.map((s) => {
              const here = s.id === current;
              const Icon = SCREEN_ICON[s.id];
              return (
                <li key={s.id}>
                  <Link
                    href={s.href}
                    aria-current={here ? "page" : undefined}
                    className={cx(
                      // without script the current screen keeps a rule of its own; with it, the one sliding line below
                      "group flex min-h-12 items-center border-b-2 border-transparent px-1 whitespace-nowrap focus-visible:-outline-offset-2",
                      here ? "font-medium text-cobalt nojs:border-cobalt" : "text-text",
                    )}
                  >
                    <span
                      className={cx(
                        "flex min-h-9 items-center gap-2 rounded-control px-2 transition-colors duration-(--duration-quick) group-hover:bg-surface-subtle group-active:bg-surface-subtle",
                        !here && "group-hover:text-strong group-active:text-strong",
                      )}
                    >
                      {/* one pixel down: centred on the line, a mark's drawing stands above the middle of the capitals */}
                      {Icon ? <Icon aria-hidden="true" className="size-4 shrink-0 translate-y-px" /> : null}
                      {s.label}
                    </span>
                  </Link>
                </li>
              );
            })}
            <li aria-hidden="true" className="bar-line nojs:hidden" />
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

/** The way on, at the foot of a screen: one card the page's full width, with the next screen's name and the
 *  question it answers. */
export function NextScreen({ screens, current }: { screens: readonly Screen[]; current: string }) {
  const next = screens[screens.findIndex((s) => s.id === current) + 1];
  if (!next) return null;
  return (
    <Band>
      <Link href={next.href} className="card card-press card-pad group flex items-center justify-between gap-6">
        <span className="min-w-0">
          <span className="block font-display text-h3 text-strong transition-colors duration-(--duration-quick) group-hover:text-cobalt">Next: {next.label}</span>
          {next.question ? <span className="mt-1 block max-w-[60ch] text-muted">{next.question}</span> : null}
        </span>
        <ArrowRight aria-hidden="true" className="size-6 shrink-0 text-cobalt transition-transform duration-(--duration-quick) ease-expo group-hover:translate-x-1" />
      </Link>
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
  art,
  className,
}: {
  id?: string;
  title: string;
  lead?: ReactNode;
  children: ReactNode;
  /** A spot illustration at the head of the section, from a tablet up (How it works). */
  art?: Spot;
  className?: string;
}) {
  return (
    <section id={id} aria-labelledby={id ? `${id}-title` : undefined} className={cx("section", className)}>
      <div className="wrap">
        {art ? <Illustration spot={art} className="float-right -mt-4 ml-6 hidden sm:block" /> : null}
        <h2 id={id ? `${id}-title` : undefined} className="text-h2">
          {title}
        </h2>
        {lead ? <p className="mt-2 max-w-[60ch] text-muted">{lead}</p> : null}
        <div className="mt-6 clear-both">{children}</div>
      </div>
    </section>
  );
}
