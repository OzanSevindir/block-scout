// Small labels that carry one fact: a stat, how sure a single fact is, a rival's recent reviews.
// Colour never works alone here: each chip has a word, and a shape or an icon.
// (HowSureChip, which opens a panel, lives in how-sure-chip.tsx.)
import type { ReactNode } from "react";
import { CircleDashed, type LucideIcon } from "lucide-react";
import { cx } from "@/lib/format";
import { Figures } from "@/components/core/figures";
import { Skeleton, type StateProps } from "@/components/core/states";
import { SIGNALS, StatusChip, type Signal } from "@/components/core/status";

// a rival whose reviews were not read: neutral, dashed
const NOT_READ: Signal = { role: "neutral", icon: CircleDashed, dashed: true };

// ---------------------------------------------------------------- StatChip

/** One number with its unit, and a small icon that says what kind of number it is. */
export function StatChip({
  icon: Icon,
  value,
  label,
  status = "ready",
  className,
}: {
  icon?: LucideIcon;
  /** Null when the report does not know it: shown as "Not known", never as zero. */
  value: ReactNode | null;
  label?: string;
  className?: string;
} & StateProps) {
  if (status === "loading") return <Skeleton className={cx("inline-block h-5 w-24 align-middle", className)} />;
  const unknown = value === null || status === "empty" || status === "error";
  return (
    <span className={cx("inline-flex max-w-full min-w-0 items-center gap-1.5 align-middle", className)}>
      {Icon ? <Icon aria-hidden="true" className="size-4 shrink-0 text-muted" strokeWidth={1.75} /> : null}
      {unknown ? (
        <span className="text-muted">{status === "error" ? "Could not load" : "Not known"}</span>
      ) : (
        <span className="min-w-0 [overflow-wrap:anywhere]">
          {typeof value === "string" ? <Figures text={value} /> : <span className="num font-medium">{value}</span>}
          {label ? (
            <span>
              {" "}
              <Figures text={label} strong={false} />
            </span>
          ) : null}
        </span>
      )}
    </span>
  );
}

// ---------------------------------------------------------------- how sure

const SURE_STEPS = { strong: 3, fair: 2, thin: 1 } as const;
export type Level = keyof typeof SURE_STEPS;

/** Three bars: all filled is Strong, two is Fair, one is Thin. The word says the same. A bar not reached is an
 *  outline, so the meter always reads as "of three". Info: how sure is a fact about the count, not good or bad news. */
export function SureMeter({ level }: { level: Level }) {
  return (
    <span aria-hidden="true" className="sure-meter inline-flex items-end gap-0.5">
      {[1, 2, 3].map((step) => (
        <span
          key={step}
          className={cx("w-1.5 rounded-mark", step <= SURE_STEPS[level] ? "bg-info-edge" : "edge-in")}
          style={{ height: 4 + step * 3 }}
        />
      ))}
    </span>
  );
}

/** How sure a single fact is, when all the report gives is the level: the meter and the word. */
export function SureWord({ level }: { level: Level | null }) {
  if (!level) return null;
  return (
    <span className="inline-flex items-center gap-1.5 text-small whitespace-nowrap text-muted">
      <SureMeter level={level} />
      {level.charAt(0).toUpperCase() + level.slice(1)} evidence
    </span>
  );
}

// ---------------------------------------------------------------- StatusBadge

type RivalStatus = keyof typeof SIGNALS.rival;

/**
 * A rival's recent reviews: Steady, Possible dip, Unusual dip or Quiet, with the odds that the dip is a fluke
 * ("A dip this deep happens about 1 time in 9 by chance (6 reviews).").
 */
export function StatusBadge({
  value,
  label,
  flukeLine,
  status = "ready",
  className,
}: {
  /** The rival's status. Null when its reviews were not read. */
  value: RivalStatus | null;
  label: string | null;
  /** The fluke odds sentence, shown under the badge. */
  flukeLine?: string | null;
  className?: string;
} & StateProps) {
  if (status === "loading") return <Skeleton className={cx("h-7 w-28", className)} />;
  const known = status === "ready" && value ? SIGNALS.rival[value] : null;
  if (!known || !label) {
    return (
      <StatusChip signal={NOT_READ} className={className}>
        {status === "error" ? "Could not load its recent reviews" : "Reviews not read"}
      </StatusChip>
    );
  }
  return (
    <span className={cx("inline-flex max-w-full min-w-0 flex-col gap-1.5", className)}>
      <StatusChip signal={known}>{label}</StatusChip>
      {flukeLine ? <span className="text-small text-muted">{flukeLine}</span> : null}
    </span>
  );
}

// ---------------------------------------------------------------- RulingTag

type Ruling = keyof typeof SIGNALS.ruling;

/** How a tested belief came out: Holds, Mixed or Does not hold. A word and an icon; colour only repeats it. */
export function RulingTag({ hunch, prefix }: { hunch: { verdict: Ruling; verdict_label: string }; prefix?: string }) {
  return <StatusChip signal={SIGNALS.ruling[hunch.verdict]}>{prefix ? `${prefix} ${hunch.verdict_label.toLowerCase()}` : hunch.verdict_label}</StatusChip>;
}
