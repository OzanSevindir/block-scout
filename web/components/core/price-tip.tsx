// What to charge: the tip in one sentence, the prices it rests on, what could be off, and what to do.
import type { PriceTip as Tip } from "@/lib/report";
import { HowSureChip } from "@/components/core/chips";
import { SourceList } from "@/components/core/proof-drawer";
import { Sheet, stateView, type StateProps } from "@/components/core/states";
import { PriceBars } from "@/components/market/price-bars";

export function PriceTip({ tip, status = "ready", onRetry }: { tip: Tip | null } & StateProps) {
  const state = stateView({
    status: tip ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the price tip",
    lines: 4,
    emptyTitle: "No price tip for this area",
    emptyBody: "We found no posted prices for the same drink at a regular size. Check a few menus in person.",
  });
  if (state || !tip) return state;
  return (
    <Sheet>
      <h3 className="text-h3 [overflow-wrap:anywhere]">{tip.sentence}</h3>
      {tip.how_sure ? (
        <div className="mt-4">
          <HowSureChip sure={tip.how_sure} />
        </div>
      ) : null}
      <div className="mt-5">
        <PriceBars tip={tip} />
      </div>
      {tip.caveat ? <p className="ruled py-3 text-ink-muted">{tip.caveat}</p> : null}
      <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
        <p className="label">To do</p>
        <p>{tip.to_do}</p>
      </div>
      <details className="group ruled">
        <summary className="flex min-h-11 cursor-pointer list-none items-center py-2 font-medium [&::-webkit-details-marker]:hidden">
          <span className="link">Where these prices come from</span>
        </summary>
        <SourceList sources={tip.rival_prices.map((p) => p.source)} className="drawer-body" />
      </details>
    </Sheet>
  );
}
