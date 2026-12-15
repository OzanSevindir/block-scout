"use client";

// A live report or scan, read from this tab's storage and drawn by the same screens as the samples. Before the
// tab is read (the server's render) it shows the screen loading; with nothing stored it says so and points to
// the sample. The view is the server's ReportView or WhereView as it arrived: nothing here computes a number.
import { useMemo, useSyncExternalStore } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import type { ReportView } from "@/lib/report";
import type { WhereView } from "@/lib/where";
import { AppShell, Band, reportScreens, type Screen } from "@/components/core/app-shell";
import { EmptyState, Sheet, SkeletonBlock } from "@/components/core/states";
import { CompetitionScreen } from "@/components/screens/competition";
import { CustomersScreen } from "@/components/screens/customers";
import { HowScreen } from "@/components/screens/how";
import { PlanScreen } from "@/components/screens/plan";
import { SummaryScreen } from "@/components/screens/summary";
import { ThisWeekScreen } from "@/components/screens/this-week";
import { WhereScreen } from "@/components/screens/where";
import { loadView, subscribeStore, type LiveCosts, type LiveKind } from "@/lib/live";

const BASE = "/report/live";
const SCREENS = { summary: SummaryScreen, competition: CompetitionScreen, customers: CustomersScreen, plan: PlanScreen, "this-week": ThisWeekScreen };
export type LiveScreen = keyof typeof SCREENS | "how";

/** The stored view of a kind: undefined before the tab is read, null when there is none. */
function useStored<T>(kind: LiveKind): T | null | undefined {
  const raw = useSyncExternalStore(subscribeStore, () => loadView(kind), () => undefined);
  return useMemo(() => {
    if (raw === undefined) return undefined;
    if (raw === null) return null;
    try {
      return JSON.parse(raw) as T;
    } catch {
      return null;
    }
  }, [raw]);
}

/** The live report's screens, with the live scan's page among them when this tab holds one. */
function liveScreens(hasWhere: boolean): Screen[] {
  return reportScreens("live", hasWhere ? "live" : null);
}

function Nothing({ what, sampleHref }: { what: string; sampleHref: string }) {
  return (
    <AppShell screens={[{ id: "how", label: "How it works", href: "/how-it-works" }]} navLabel="Block Scout">
      <Band>
        <h1 className="sr-only">{what}</h1>
        <Sheet>
          <EmptyState bare title={`No ${what} in this tab`}>
            <p>A live run is kept in the browser tab that ran it, until the tab closes. Start one from the home page.</p>
            <Link href={sampleHref} className="link mt-2 inline-flex min-h-11 items-center gap-1.5 font-medium text-ink">
              See the sample instead
              <ArrowRight aria-hidden="true" className="size-4 text-ink-muted" />
            </Link>
          </EmptyState>
        </Sheet>
      </Band>
    </AppShell>
  );
}

function Reading({ what }: { what: string }) {
  return (
    <AppShell screens={[{ id: "how", label: "How it works", href: "/how-it-works" }]} navLabel="Block Scout">
      <Band>
        <h1 className="sr-only">{what}</h1>
        <Sheet>
          <SkeletonBlock lines={5} label={what} />
        </Sheet>
      </Band>
    </AppShell>
  );
}

export function LiveReport({ screen, sampleHref }: { screen: LiveScreen; sampleHref: string }) {
  const report = useStored<ReportView>("report");
  const where = useStored<WhereView>("where");
  if (report === undefined) return <Reading what="your live report" />;
  if (report === null) return <Nothing what="live report" sampleHref={sampleHref} />;
  if (screen === "how") return <HowScreen report={report} screens={liveScreens(Boolean(where))} live />;
  const Screen = SCREENS[screen];
  return <Screen report={report} screens={liveScreens(Boolean(where))} base={BASE} live />;
}

export function LiveWhere({ sampleHref, costs }: { sampleHref: string; costs: LiveCosts | null }) {
  const where = useStored<WhereView>("where");
  const report = useStored<ReportView>("report");
  if (where === undefined) return <Reading what="your live scan" />;
  if (where === null) return <Nothing what="live scan" sampleHref={sampleHref} />;
  const screens = report ? liveScreens(true) : [{ id: "where", label: "Where to open", href: "/where/live" }, { id: "how", label: "How it works", href: "/how-it-works" }];
  return <WhereScreen view={where} screens={screens} live costs={costs} sampleHref={sampleHref} />;
}
