// What every report screen shares: the report itself, the menu, and the banner that says what it is: the
// shipped sample, or the visitor's own live report (kept in their tab only). The screens render the same
// ReportView either way; only the way it was loaded differs (lib/samples.ts on the server, lib/live.ts in the tab).
import type { ReactNode } from "react";
import type { ReportView } from "@/lib/report";
import { AppShell, NextScreen, SampleBanner, type Screen, type ScreenId } from "@/components/core/app-shell";
import { placeName } from "@/lib/format";

export type ScreenProps = {
  report: ReportView;
  screens: Screen[];
  /** Where this report's screens live: /report/<slug>, or /report/live. */
  base: string;
  /** A live report the visitor ran with their own keys, rather than the shipped sample. */
  live?: boolean;
};

export function ReportFrame({
  report,
  screens,
  current,
  live = false,
  children,
}: {
  report: ReportView;
  screens: Screen[];
  current: ScreenId;
  live?: boolean;
  children: ReactNode;
}) {
  return (
    <AppShell
      screens={screens}
      current={current}
      banner={
        <SampleBanner
          concept={report.concept}
          area={report.area}
          kind={live ? "live" : "sample"}
          snapshotDate={report.proof.snapshot_date}
          disclaimer={report.proof.disclaimer}
        />
      }
    >
      {children}
      <NextScreen screens={screens} current={current} />
    </AppShell>
  );
}

/** "Summary · bubble tea in the University District · Block Scout" */
export function screenTitle(screen: string, report: ReportView): string {
  return `${screen} · ${report.concept} in ${placeName(report.area)} · Block Scout`;
}
