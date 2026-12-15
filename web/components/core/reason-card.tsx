// One reason, one claim: a headline, the number with its reference point, what it means, and the proof.
import type { Reason } from "@/lib/report";
import { sentenceCase } from "@/lib/format";
import { HowSureChip } from "@/components/core/how-sure-chip";
import { ProofDrawer } from "@/components/core/proof-drawer";
import { Sheet, stateView, type StateProps } from "@/components/core/states";
import { IconTile, roleText, SIGNALS } from "@/components/core/status";

/** One mark per shop, the first `filled` in Info (a count is a fact, neither good nor bad). The same count is always written beside it. */
export function Dots({ filled, total, label }: { filled: number; total: number; label: string }) {
  return (
    <div role="img" aria-label={label} className="grid w-fit grid-cols-10 gap-1.5">
      {Array.from({ length: total }, (_, i) => (
        <span
          key={i}
          aria-hidden="true"
          className={i < filled ? "size-3.5 rounded-mark bg-info-edge" : "edge-in size-3.5 rounded-mark"}
        />
      ))}
    </div>
  );
}

export function ReasonCard({
  reason,
  proofId,
  status = "ready",
  onRetry,
}: {
  reason: Reason | null;
  /** A name for the proof drawer, so a link can open it ("See the proof"). */
  proofId?: string;
} & StateProps) {
  const state = stateView({
    status: reason ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "this reason",
    emptyTitle: "No reason here yet",
    emptyBody: "A reason needs a number the report can prove.",
  });
  if (state || !reason) return state;
  const first = reason.proof.counts[0];
  // a count of shops small enough to draw one mark each: 3 of 20, not 14 of every 100
  const drawable =
    first && first.out_of !== null && Number.isInteger(first.value) && Number.isInteger(first.out_of) && first.out_of <= 30 && first.out_of !== 100;
  return (
    <Sheet as="article" className="flex flex-col">
      {/* led by the stance of the part of the verdict it supports: do this, or test this first */}
      {reason.stance && reason.stance_label ? (
        <p className={`mb-4 flex items-center gap-2.5 text-small font-medium ${roleText(SIGNALS.stance[reason.stance].role)}`}>
          <IconTile signal={SIGNALS.stance[reason.stance]} />
          {reason.stance_label}
        </p>
      ) : null}
      <h3 className="text-h3 [overflow-wrap:anywhere]">{reason.headline}</h3>
      <div className="mt-5 flex flex-wrap items-center gap-x-6 gap-y-4">
        {drawable ? <Dots filled={first.value} total={first.out_of ?? first.value} label={first.text} /> : null}
        <p className="min-w-0 max-w-[30ch] text-lead font-medium text-strong [overflow-wrap:anywhere]">{sentenceCase(reason.number_phrase)}</p>
      </div>
      <p className="mt-4 max-w-[60ch]">{reason.meaning}</p>
      {reason.proof.how_sure ? <HowSureChip sure={reason.proof.how_sure} range={reason.proof.counts[0]?.range?.text ?? null} className="mt-4" /> : null}
      <div className="mt-auto pt-6">
        <ProofDrawer proof={reason.proof} id={proofId} />
      </div>
    </Sheet>
  );
}
