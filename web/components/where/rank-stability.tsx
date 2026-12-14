// How much a neighborhood's place depends on the sliders: "Top 2 in 7 of 10 slider settings",
// drawn as ten marks so the share reads at a glance and in words. Pointing at it or pressing it says
// what a slider setting is: one of the random weightings we tried.
import type { Stability } from "@/lib/where";
import { cx } from "@/lib/format";
import { Hint } from "@/components/core/hint";
import { Skeleton, type StateProps } from "@/components/core/states";

export function RankStability({
  stability,
  compact = false,
  status = "ready",
}: { stability: Stability | null; compact?: boolean } & StateProps) {
  if (status === "loading") return <Skeleton className="h-5 w-44" />;
  if (status === "error") return <span className="text-ink-muted">Could not load how steady this rank is</span>;
  if (status === "empty" || !stability) return <span className="text-ink-muted">Not ranked, so no steadiness to show</span>;
  return (
    <Hint
      triggerClassName={cx("flex-wrap gap-x-2.5 gap-y-1 rounded-control text-left", compact && "text-small")}
      trigger={
        <>
          <span aria-hidden="true" className="inline-flex gap-[3px]">
            {Array.from({ length: 10 }, (_, i) => (
              <span key={i} className={cx("h-3.5 w-1.5 rounded-[1px]", i < stability.tenths ? "bg-ink" : "border border-rule-control")} />
            ))}
          </span>
          <span className="min-w-0 underline decoration-rule-control decoration-dotted underline-offset-4 [overflow-wrap:anywhere]">{stability.text}</span>
          <span className="sr-only">. What a slider setting is: show the detail</span>
        </>
      }
      title={stability.detail}
    >
      <p className="mt-2 text-ink-muted">A neighborhood that stays near the top however you set the sliders is a steadier pick.</p>
    </Hint>
  );
}
