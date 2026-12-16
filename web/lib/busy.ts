// Reading the busy-hours strip: which heat step an hour is on, and the week's busiest hour. Formatting and a
// maximum only: every figure is the report's own.
import type { BusyHours } from "@/lib/report";

/** The six words of the heat scale, very quiet to busiest. */
export const BUSY_WORDS = ["Very quiet", "Quiet", "Moderate", "Fairly busy", "Busy", "Busiest"] as const;

/** 0 to 100 -> step 1 to 6 on the heat scale */
export function seqStep(busyness: number): number {
  return Math.min(6, Math.max(1, Math.floor(busyness / (100 / 6)) + 1));
}

/** The week's busiest hour: of each day's own busiest hour as the report names it (`peak_label`, an hour when at
 *  least half the shops with data are open), the one with the highest busyness. Null when no day has one. */
export function busiestHour(busy: BusyHours | null | undefined): { day: string; label: string; busyness: number; shops: number } | null {
  let best: { day: string; label: string; busyness: number; shops: number } | null = null;
  for (const d of busy?.days ?? []) {
    const peak = d.peak_label ? d.hours.find((h) => h.label === d.peak_label) : null;
    if (peak && (!best || peak.busyness > best.busyness)) best = { day: d.day, label: peak.label, busyness: peak.busyness, shops: peak.shops };
  }
  return best;
}
