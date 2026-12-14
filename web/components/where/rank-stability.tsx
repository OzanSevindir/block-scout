// How much a neighborhood's place depends on the weights: "Top 2 in 7 of 10 weightings",
// drawn as ten marks so the share reads at a glance and in words.
import type { Stability } from "@/lib/where";
import { cx } from "@/lib/format";
import { Skeleton, type StateProps } from "@/components/core/states";

export function RankStability({
  stability,
  compact = false,
  status = "ready",
}: { stability: Stability | null; compact?: boolean } & StateProps) {
  if (status === "loading") return <Skeleton className="h-5 w-44" />;
  if (status === "error") return <span className="text-ink-muted">Could not load how steady this rank is</span>;
  if (status === "empty" || !stability) return <span className="text-ink-muted">Not ranked, so no steadiness to show</span>;
  const tenths = Math.floor(stability.share * 10 + 0.5);
  return (
    <span className={cx("inline-flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1", compact && "text-small")}>
      <span aria-hidden="true" className="inline-flex gap-[3px]">
        {Array.from({ length: 10 }, (_, i) => (
          <span key={i} className={cx("h-3.5 w-1.5 rounded-[1px]", i < tenths ? "bg-ink" : "border border-rule-strong")} />
        ))}
      </span>
      <span>{stability.text}</span>
    </span>
  );
}
