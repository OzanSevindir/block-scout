"use client";

// Small labels that carry one fact: a stat, how sure we are, a rival's last 30 days.
// Colour never works alone here: each chip has a word, and a shape or an icon.
import type { ReactNode } from "react";
import { Popover } from "@base-ui/react/popover";
import { CircleDashed, Minus, TrendingDown, type LucideIcon } from "lucide-react";
import type { HowSure } from "@/lib/report";
import { count, cx } from "@/lib/format";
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
          {typeof value === "string" ? <Figures text={value} /> : <span className="figure font-medium">{value}</span>}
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

// ---------------------------------------------------------------- HowSureChip

const SURE_STEPS = { strong: 3, fair: 2, thin: 1 } as const;
type Level = keyof typeof SURE_STEPS;

/** Three bars: all filled is Strong, two is Fair, one is Thin. The word says the same. */
export function SureMeter({ level }: { level: Level }) {
  return (
    <span aria-hidden="true" className="inline-flex items-end gap-[3px]">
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

function sureLabel(sure: Pick<HowSure, "level" | "label" | "n" | "unit" | "shops_agreeing" | "counted_all">): string {
  if (sure.level !== "thin") return sure.label;
  // thin evidence says why, in the chip itself, with the count it rests on: "Thin: only 2 shops"
  return `Thin: only ${count(sure.n)} ${sure.n === 1 ? sure.unit.replace(/s$/, "") : sure.unit}`;
}

/**
 * Strong, Fair or Thin. Pressing or pointing at it opens the detail: how many reviews or shops stand
 * behind the claim, how many shops agree, the likely range, and what a full count can still get wrong.
 */
export function HowSureChip({
  sure,
  range,
  status = "ready",
  className,
}: {
  sure: HowSure | null;
  /** The likely range, ready to read: "Likely between 13 and 27 of every 100." */
  range?: string | null;
  className?: string;
} & StateProps) {
  if (status === "loading") return <Skeleton className={cx("inline-block h-8 w-20 align-middle", className)} />;
  if (status === "error" || status === "empty" || !sure) {
    return (
      <span className={cx("inline-flex min-h-8 items-center gap-2 rounded-control border border-dashed border-rule-strong px-2.5 text-small text-ink-muted", className)}>
        <CircleDashed aria-hidden="true" className="size-3.5" />
        {status === "error" ? "Could not load how sure we are" : "No evidence level for this"}
      </span>
    );
  }
  return (
    <Popover.Root>
      <Popover.Trigger
        openOnHover
        delay={150}
        className={cx(
          // 32 pixels to the eye, 44 to the finger: the pseudo-element extends the hit area
          "press relative inline-flex min-h-8 max-w-full cursor-pointer items-center gap-2 rounded-control border border-rule-strong bg-sheet px-2.5 text-small font-medium after:absolute after:-inset-y-1.5 after:inset-x-0 hover:border-ink",
          sure.level === "thin" && "border-dashed",
          className,
        )}
      >
        <SureMeter level={sure.level} />
        <span className="min-w-0 truncate">{sureLabel(sure)}</span>
        <span className="sr-only">. How sure we are: show the detail</span>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Positioner sideOffset={8} align="start" className="z-50">
          <Popover.Popup className="w-[min(20rem,calc(100vw-2rem))] rounded-panel border border-rule-strong bg-sheet p-4 text-small shadow-overlay transition-[opacity,transform] duration-200 ease-expo data-[ending-style]:opacity-0 data-[starting-style]:-translate-y-1 data-[starting-style]:opacity-0">
            <Popover.Title className="font-sans text-body font-medium">{sure.sentence}</Popover.Title>
            <dl className="mt-3">
              <div className="ruled flex justify-between gap-4 py-2">
                <dt className="text-ink-muted">Rests on</dt>
                <dd className="figure text-right">
                  {count(sure.n)} {sure.n === 1 ? sure.unit.replace(/s$/, "") : sure.unit}
                </dd>
              </div>
              {sure.shops_agreeing !== null && sure.shops_total !== null && !sure.counted_all ? (
                <div className="ruled flex justify-between gap-4 py-2">
                  <dt className="text-ink-muted">Shops</dt>
                  <dd className="figure text-right">
                    {sure.shops_agreeing} of {sure.shops_total}
                  </dd>
                </div>
              ) : null}
              {range ? (
                <div className="ruled py-2">
                  <dt className="text-ink-muted">Likely range</dt>
                  <dd>{range}</dd>
                </div>
              ) : null}
              {sure.counted_all ? (
                <div className="ruled py-2">
                  <dt className="text-ink-muted">Range</dt>
                  <dd>None: every shop was counted, so nothing is estimated.</dd>
                </div>
              ) : null}
              {sure.caveat ? (
                <div className="ruled py-2">
                  <dt className="text-ink-muted">Keep in mind</dt>
                  <dd>{sure.caveat}</dd>
                </div>
              ) : null}
            </dl>
          </Popover.Popup>
        </Popover.Positioner>
      </Popover.Portal>
    </Popover.Root>
  );
}

/** How sure a single fact is, when all the report gives is the level: the meter and the word. */
export function SureWord({ level }: { level: Level | null }) {
  if (!level) return null;
  return (
    <span className="inline-flex items-center gap-1.5 text-small text-ink-muted">
      <SureMeter level={level} />
      {level.charAt(0).toUpperCase() + level.slice(1)}
    </span>
  );
}

// ---------------------------------------------------------------- StatusBadge

type RivalStatus = "unusual_dip" | "possible_dip" | "steady" | "quiet";

const STATUS: Record<RivalStatus, { icon: LucideIcon; text: string; bg: string; border: string }> = {
  steady: { icon: Minus, text: "var(--status-steady)", bg: "var(--status-steady-bg)", border: "transparent" },
  possible_dip: { icon: TrendingDown, text: "var(--status-possible)", bg: "var(--status-possible-bg)", border: "transparent" },
  unusual_dip: { icon: TrendingDown, text: "var(--status-unusual)", bg: "var(--status-unusual-bg)", border: "var(--status-unusual)" },
  quiet: { icon: CircleDashed, text: "var(--status-quiet)", bg: "var(--status-quiet-bg)", border: "var(--rule-strong)" },
};

/**
 * A rival's last 30 days: Steady, Possible dip, Unusual dip or Quiet, with the odds that the dip is a fluke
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
      <span className={cx("inline-flex min-h-7 py-1 items-center gap-1.5 rounded-control border border-dashed border-rule-strong px-2 text-small text-ink-muted", className)}>
        <CircleDashed aria-hidden="true" className="size-3.5" />
        {status === "error" ? "Could not load its last 30 days" : "Reviews not read"}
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
