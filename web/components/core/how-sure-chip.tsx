// Strong, Fair or Thin. Pressing or pointing at the chip opens the detail: how many reviews or shops stand
// behind the claim, how many shops agree, the likely range, and what a full count can still get wrong.
import { CircleDashed } from "lucide-react";
import type { HowSure } from "@/lib/report";
import { count, cx } from "@/lib/format";
import { SureMeter } from "@/components/core/chips";
import { Hint } from "@/components/core/hint";
import { Skeleton, type StateProps } from "@/components/core/states";

function unitWord(sure: Pick<HowSure, "n" | "unit">): string {
  return sure.n === 1 ? sure.unit.replace(/s$/, "") : sure.unit;
}

function sureLabel(sure: Pick<HowSure, "level" | "label" | "n" | "unit">): string {
  if (sure.level !== "thin") return `${sure.label} evidence`;
  // thin evidence says why, in the chip itself, with the count it rests on: "Thin: only 2 shops"
  return `Thin: only ${count(sure.n)} ${unitWord(sure)}`;
}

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
      <span className={cx("inline-flex min-h-8 w-fit items-center gap-2 rounded-control border border-dashed border-rule-control px-2.5 text-small text-ink-muted", className)}>
        <CircleDashed aria-hidden="true" className="size-3.5" />
        {status === "error" ? "Could not load how sure we are" : "No evidence level for this"}
      </span>
    );
  }
  return (
    <Hint
      triggerClassName={cx("w-fit rounded-control border border-rule-control bg-sheet px-2.5 text-small font-medium hover:border-ink", sure.level === "thin" && "border-dashed", className)}
      trigger={
        <>
          <SureMeter level={sure.level} />
          <span className="min-w-0 text-left [overflow-wrap:anywhere]">{sureLabel(sure)}</span>
          <span className="sr-only">. How sure we are: show the detail</span>
        </>
      }
      title={sure.sentence}
    >
      <dl className="mt-3">
        <div className="ruled flex justify-between gap-4 py-2">
          <dt className="text-ink-muted">Rests on</dt>
          <dd className="text-right">
            <span className="num">{count(sure.n)}</span> {unitWord(sure)}
          </dd>
        </div>
        {sure.shops_agreeing !== null && sure.shops_total !== null && !sure.counted_all ? (
          <div className="ruled flex justify-between gap-4 py-2">
            <dt className="text-ink-muted">Shops that agree</dt>
            <dd className="text-right">
              <span className="num">{sure.shops_agreeing}</span> of <span className="num">{sure.shops_total}</span>
            </dd>
          </div>
        ) : null}
        {range ? (
          <div className="ruled py-2">
            <dt className="text-ink-muted">Range</dt>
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
    </Hint>
  );
}
