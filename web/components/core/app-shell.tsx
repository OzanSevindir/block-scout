// The frame every screen sits in: the wordmark, the report's screens, and the sample banner.
import type { ReactNode } from "react";
import Link from "next/link";
import { cx, dayLabel } from "@/lib/format";
import { CurrentIntoView } from "@/components/core/current-into-view";
import { Skeleton, type StateProps } from "@/components/core/states";

export const SCREENS = [
  { id: "summary", label: "Summary", href: "/report" },
  { id: "competition", label: "Competition", href: "/report/competition" },
  { id: "customers", label: "Customers", href: "/report/customers" },
  { id: "plan", label: "Plan", href: "/report/plan" },
  { id: "this-week", label: "This week", href: "/report/this-week" },
  { id: "where", label: "Where to open", href: "/where" },
  { id: "how", label: "How it works", href: "/how-it-works" },
] as const;

export type ScreenId = (typeof SCREENS)[number]["id"];

/** The top bar. The current screen is marked by weight and an ink rule, and named to a screen reader. */
export function TopNav({
  current,
  screens = SCREENS,
  status = "ready",
}: {
  current?: ScreenId | null;
  screens?: readonly { id: string; label: string; href: string }[];
} & StateProps) {
  return (
    <header className="border-b border-rule bg-paper">
      <div className="mx-auto flex w-full max-w-page flex-wrap items-center gap-x-8 px-4 sm:px-6">
        <Link href="/" className="flex min-h-14 items-center font-display text-h3 tracking-[-0.02em]">
          Block Scout
        </Link>
        <nav
          aria-label="Report"
          className="-mx-4 min-w-0 basis-full overflow-x-auto px-4 [mask-image:linear-gradient(to_right,black_calc(100%-2.5rem),transparent)] sm:mx-0 sm:flex-1 sm:basis-0 sm:px-0 sm:[mask-image:none]"
        >
          <CurrentIntoView />
          {status === "loading" ? (
            <div className="flex min-h-14 items-center gap-6" role="status" aria-label="Loading the menu">
              {["w-16", "w-24", "w-20", "w-14"].map((w) => (
                <Skeleton key={w} className={`h-4 ${w}`} />
              ))}
            </div>
          ) : status === "empty" || status === "error" || screens.length === 0 ? (
            <p className="flex min-h-14 items-center text-ink-muted">
              {status === "error" ? "The menu did not load. Reload the page." : "Start a report to see its screens."}
            </p>
          ) : (
            <ul className="flex w-max gap-x-1 pr-8 sm:pr-0">
              {screens.map((s) => {
                const here = s.id === current;
                return (
                  <li key={s.id}>
                    <Link
                      href={s.href}
                      aria-current={here ? "page" : undefined}
                      className={cx(
                        "flex min-h-11 items-center border-b-2 px-2.5 whitespace-nowrap transition-colors duration-(--duration-quick) focus-visible:-outline-offset-2 sm:min-h-14",
                        here ? "border-ink font-medium text-ink" : "border-transparent text-ink-muted hover:text-ink",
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
    </header>
  );
}

/** Says, on every screen, that this is the shipped sample, which week it describes, and the fairness line. */
export function SampleBanner({
  concept,
  area,
  snapshotDate,
  disclaimer,
  status = "ready",
}: {
  concept: string;
  area: string;
  /** YYYY-MM-DD */
  snapshotDate: string | null;
  disclaimer: string;
} & StateProps) {
  if (status === "loading")
    return (
      <div className="border-b border-rule bg-sunk">
        <div className="mx-auto w-full max-w-page px-4 py-3 sm:px-6" role="status" aria-label="Loading the sample note">
          <Skeleton className="h-4 w-3/5 bg-paper" />
        </div>
      </div>
    );
  return (
    <aside aria-label="About this report" className="border-b border-rule bg-sunk">
      <p className="mx-auto w-full max-w-page px-4 py-3 text-small sm:px-6">
        {status === "error" ? (
          <span>We could not tell which report this is. Reload the page before you rely on it.</span>
        ) : status === "empty" ? (
          <span>No report is open. Start one from the home page.</span>
        ) : (
          <>
            <span className="font-medium">
              A sample report: {concept} in the {area}
              {snapshotDate ? `, as of ${dayLabel(snapshotDate)}` : ""}.
            </span>{" "}
            <span className="text-ink-muted">{disclaimer}</span>
          </>
        )}
      </p>
    </aside>
  );
}

export function AppShell({
  children,
  current,
  banner,
}: {
  children: ReactNode;
  current?: ScreenId | null;
  /** The sample banner, or nothing on a live report. */
  banner?: ReactNode;
}) {
  return (
    <div className="flex min-h-full flex-1 flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-control focus:bg-sheet focus:px-3 focus:py-2">
        Skip to the report
      </a>
      <TopNav current={current} />
      {banner}
      <main id="main" className="mx-auto w-full max-w-page flex-1 px-4 py-8 sm:px-6 sm:py-12">
        {children}
      </main>
      <footer className="border-t border-rule">
        <p className="mx-auto w-full max-w-page px-4 py-6 text-small text-ink-muted sm:px-6">
          Block Scout reads public listings and reviews. A snapshot, not an endorsement or criticism.
        </p>
      </footer>
    </div>
  );
}
