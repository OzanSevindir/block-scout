// What a run like this would cost at API list prices, step by step. An estimate, never money spent.
import type { CostReceipt as Receipt } from "@/lib/report";
import { count } from "@/lib/format";
import { Sheet, stateView, type StateProps } from "@/components/core/states";

export function CostReceipt({ receipt, status = "ready", onRetry }: { receipt: Receipt | null } & StateProps) {
  const state = stateView({
    status: receipt && receipt.available && receipt.lines.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the cost estimate",
    lines: 5,
    emptyTitle: "No cost estimate for this run",
    emptyBody: receipt?.note ?? "This run did not record how much text each step read and wrote.",
  });
  if (state || !receipt) return state;
  // words stay in the text face; only the figure is set in mono
  const usd = (n: number | null) =>
    n === null ? (
      <span className="font-sans text-ink-muted">Not known</span>
    ) : n < 0.01 ? (
      <>
        <span className="font-sans">under </span>$0.01
      </>
    ) : (
      `$${n.toFixed(2)}`
    );
  return (
    <Sheet>
      <h3 className="text-h3">{receipt.label}</h3>
      <p className="mt-1 max-w-[65ch] text-ink-muted">{receipt.note}</p>
      <div className="relative mt-4 overflow-x-auto" tabIndex={0} role="region" aria-label="Cost by step, scrolls sideways">
        <table className="w-full min-w-[34rem] text-left">
          <caption className="sr-only">{receipt.label}, by step</caption>
          <thead>
            <tr className="text-small text-ink-muted">
              <th scope="col" className="sticky left-0 z-10 bg-sheet py-2 pr-4 font-medium">Step</th>
              <th scope="col" className="py-2 pr-4 font-medium">Model</th>
              <th scope="col" className="py-2 pr-4 text-right font-medium">Calls</th>
              <th scope="col" className="py-2 pr-4 text-right font-medium">Words in</th>
              <th scope="col" className="py-2 pr-4 text-right font-medium">Words out</th>
              <th scope="col" className="py-2 text-right font-medium">Cost</th>
            </tr>
          </thead>
          <tbody>
            {receipt.lines.map((l) => (
              <tr key={`${l.step}-${l.model}`} className="ruled">
                <th scope="row" className="sticky left-0 z-10 max-w-40 bg-sheet py-2.5 pr-4 font-normal sm:max-w-none">{l.step}</th>
                <td className="py-2.5 pr-4 text-small text-ink-muted">{l.model}</td>
                <td className="figure py-2.5 pr-4 text-right">{count(l.calls)}</td>
                <td className="figure py-2.5 pr-4 text-right">{count(l.input_tokens)}</td>
                <td className="figure py-2.5 pr-4 text-right">{count(l.output_tokens)}</td>
                <td className="figure py-2.5 text-right">{usd(l.cost_usd)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="border-t border-ink font-medium">
              <th scope="row" colSpan={3} className="py-3 pr-4">Estimated cost per run</th>
              <td className="figure py-3 pr-4 text-right">{count(receipt.input_tokens)}</td>
              <td className="figure py-3 pr-4 text-right">{count(receipt.output_tokens)}</td>
              <td className="figure py-3 text-right">{usd(receipt.total_usd)}</td>
            </tr>
          </tfoot>
        </table>
      </div>
      <p className="mt-2 text-small text-ink-muted">Words in and out are counted in tokens, the pieces of text a model reads and writes.</p>
    </Sheet>
  );
}
