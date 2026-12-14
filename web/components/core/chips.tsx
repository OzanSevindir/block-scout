// Small labels that carry one fact: a stat, how sure a single fact is, a rival's recent reviews.
// Colour never works alone here: each chip has a word, and a shape or an icon.
// (HowSureChip, which opens a panel, lives in how-sure-chip.tsx.)
import type { ReactNode } from "react";
import { Check, CircleDashed, Minus, Scale, TrendingDown, X, type LucideIcon } from "lucide-react";
import { cx } from "@/lib/format";
import { Figures } from "@/components/core/figures";
import { Skeleton, type StateProps } from "@/components/core/states";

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
      {Icon ? <Icon aria-hidden="true" className="size-4 shrink-0 text-ink-muted" strokeWidth={1.75} /> : null}
      {unknown ? (
        <span className="text-ink-muted">{status === "error" ? "Could not load" : "Not known"}</span>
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

/** Three bars: all filled is Strong, two is Fair, one is Thin. The word says the same. */
export function SureMeter({ level }: { level: Level }) {
  return (
    <span aria-hidden="true" className="sure-meter inline-flex items-end gap-[3px]">
      {[1, 2, 3].map((step) => (
        <span
          key={step}
          className="w-[5px] rounded-[1px]"
          style={{
            height: 4 + step * 3,
            background: step <= SURE_STEPS[level] ? "var(--sure-on)" : "var(--sure-off)",
          }}
        />
      ))}
    </span>
  );
}

/** How sure a single fact is, when all the report gives is the level: the meter and the word. */
export function SureWord({ level }: { level: Level | null }) {
  if (!level) return null;
  return (
    <span className="inline-flex items-center gap-1.5 text-small whitespace-nowrap text-ink-muted">
      <SureMeter level={level} />
      {level.charAt(0).toUpperCase() + level.slice(1)} evidence
    </span>
  );
}

// ---------------------------------------------------------------- StatusBadge

type RivalStatus = "unusual_dip" | "possible_dip" | "steady" | "quiet";

const STATUS: Record<RivalStatus, { icon: LucideIcon; text: string; bg: string; border: string }> = {
  steady: { icon: Minus, text: "var(--status-steady)", bg: "var(--status-steady-bg)", border: "transparent" },
  possible_dip: { icon: TrendingDown, text: "var(--status-possible)", bg: "var(--status-possible-bg)", border: "transparent" },
  unusual_dip: { icon: TrendingDown, text: "var(--status-unusual)", bg: "var(--status-unusual-bg)", border: "var(--status-unusual)" },
  quiet: { icon: CircleDashed, text: "var(--status-quiet)", bg: "var(--status-quiet-bg)", border: "var(--rule-control)" },
};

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
  const known = status === "ready" && value ? STATUS[value] : null;
  if (!known || !label) {
    return (
      <span className={cx("inline-flex min-h-7 py-1 items-center gap-1.5 rounded-control border border-dashed border-rule-control px-2 text-small text-ink-muted", className)}>
        <CircleDashed aria-hidden="true" className="size-3.5" />
        {status === "error" ? "Could not load its recent reviews" : "Reviews not read"}
      </span>
    );
  }
  const Icon = known.icon;
  return (
    <span className={cx("inline-flex max-w-full min-w-0 flex-col gap-1.5", className)}>
      <span
        className="inline-flex min-h-7 py-1 w-fit items-center gap-1.5 rounded-control border px-2 text-small font-medium"
        style={{ color: known.text, background: known.bg, borderColor: known.border }}
      >
        <Icon aria-hidden="true" className="size-3.5" strokeWidth={2} />
        {label}
      </span>
      {flukeLine ? <span className="text-small text-ink-muted">{flukeLine}</span> : null}
    </span>
  );
}

// ---------------------------------------------------------------- RulingTag

type Ruling = "holds" | "mixed" | "doesnt_hold";

const RULING: Record<Ruling, { icon: LucideIcon; color: string; bg: string }> = {
  holds: { icon: Check, color: "var(--praised)", bg: "var(--praised-bg)" },
  mixed: { icon: Scale, color: "var(--mixed)", bg: "var(--mixed-bg)" },
  doesnt_hold: { icon: X, color: "var(--complaint)", bg: "var(--complaint-bg)" },
};

/** How a tested belief came out: Holds, Mixed or Does not hold. A word and an icon; colour only repeats it. */
export function RulingTag({ hunch, prefix }: { hunch: { verdict: Ruling; verdict_label: string }; prefix?: string }) {
  const r = RULING[hunch.verdict];
  const Icon = r.icon;
  return (
    <span className="inline-flex min-h-7 w-fit items-center gap-1.5 rounded-control px-2 py-1 text-small font-medium" style={{ color: r.color, background: r.bg }}>
      <Icon aria-hidden="true" className="size-3.5" strokeWidth={2.25} />
      {prefix ? `${prefix} ${hunch.verdict_label.toLowerCase()}` : hunch.verdict_label}
    </span>
  );
}
