// Prices side by side: each shop's posted price for the same drink in Info (a fact, neither good nor bad),
// your suggested price in cobalt, and a line at the typical price. A delivery-app price is hatched and says so; a price for another
// size or drink is shown, marked, and left out of the comparison.
import type { PriceTip } from "@/lib/report";
import { cx, money } from "@/lib/format";
import { stateView, type StateProps } from "@/components/core/states";

export function PriceBars({ tip, status = "ready", onRetry }: { tip: PriceTip | null } & StateProps) {
  const state = stateView({
    status: tip && tip.rival_prices.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the price comparison",
    lines: 4,
    emptyTitle: "No posted prices found",
    emptyBody: "We found no menu price for the same drink at a regular size, so there is nothing to compare.",
    errorBody: "The price tip above still stands. Try again to see the prices behind it.",
    framed: false,
    bare: true,
  });
  if (state || !tip) return state;
  const rows = [
    ...tip.rival_prices.map((p) => ({ name: p.name, price: p.price, ours: false, app: p.from_delivery_app, compared: p.compared, note: p.note })),
    { name: "Your shop", price: tip.our_price, ours: true, app: false, compared: true, note: null as string | null },
  ].sort((a, b) => a.price - b.price);
  const max = Math.max(...rows.map((r) => r.price), tip.typical_price);
  const typicalAt = `${(tip.typical_price / max) * 100}%`;
  return (
    <div className="min-w-0">
      <ul>
        {rows.map((r) => (
          <li key={r.name} className="ruled py-3">
            <div className="flex items-baseline justify-between gap-4">
              <p className={cx("min-w-0 [overflow-wrap:anywhere]", r.ours && "font-medium text-cobalt", !r.compared && "text-muted")}>{r.name}</p>
              <p className={cx("num shrink-0", r.ours && "font-medium text-cobalt", !r.compared && "text-muted")}>{money(r.price)}</p>
            </div>
            <div className="relative mt-2 h-2">
              <div
                className={cx("settle h-full rounded-mark", r.ours ? "bg-cobalt" : r.compared ? "bg-info-edge" : "border border-dashed border-border-strong", r.app && r.compared && "hatch")}
                style={{ width: `${(r.price / max) * 100}%` }}
              />
              <span aria-hidden="true" className="absolute -top-1.5 -bottom-1.5 w-0.5 bg-info" style={{ left: typicalAt }} />
            </div>
            {/* the pattern never works alone: a delivery-app price says so in words, compared or not */}
            {r.note || r.app ? (
              <p className="mt-1.5 text-small text-muted">
                {r.app && !/delivery/i.test(r.note ?? "") ? "A delivery-app price. " : ""}
                {r.note}
              </p>
            ) : null}
          </li>
        ))}
      </ul>
      <p className="ruled flex items-center gap-2.5 py-3">
        <span aria-hidden="true" className="h-4 w-0.5 shrink-0 bg-info" />
        <span>
          Typical price here: <span className="num font-medium">{money(tip.typical_price)}</span> for a {tip.item}
        </span>
      </p>
    </div>
  );
}
