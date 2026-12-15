// What Claude's part costs at API list prices, step by step: for the sample an estimate of cost per run; for a
// live report what that run's calls cost, from the API's own token counts (receipt.measured).
import type { CostReceipt as Receipt } from "@/lib/report";
import { count } from "@/lib/format";
import { Mono } from "@/components/core/figures";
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
      <p className="mt-1 max-w-[60ch] text-ink-muted">{receipt.note}</p>
      {/* the total up front: on a phone the table's last column is off to the right */}
      <p className="mt-3 text-lead font-medium">
        {receipt.measured ? (
          <>
            This run: <span className="num">{usd(receipt.total_usd)}</span>.
          </>
        ) : (
          <>
            About <span className="num">{usd(receipt.total_usd)}</span> a run.
          </>
        )}
      </p>
      <div className="relative mt-4 overflow-x-auto" tabIndex={0} role="region" aria-label="Cost by step">
        <table className="w-full text-left sm:min-w-[30rem]">
          <caption className="sr-only">{receipt.label}, by step</caption>
          <thead>
            <tr className="text-small text-ink-muted">
              <th scope="col" className="sticky left-0 z-10 bg-sheet py-2 pr-4 font-medium">Step</th>
              <th scope="col" className="hidden py-2 pr-4 font-medium sm:table-cell">Model</th>
              <th scope="col" className="hidden py-2 pr-4 text-right font-medium sm:table-cell">Calls</th>
              <th scope="col" className="hidden py-2 pr-4 text-right font-medium sm:table-cell">Text in, in tokens</th>
              <th scope="col" className="hidden py-2 pr-4 text-right font-medium sm:table-cell">Text out, in tokens</th>
              <th scope="col" className="py-2 text-right font-medium">Cost</th>
            </tr>
          </thead>
          <tbody>
            {receipt.lines.map((l) => (
              <tr key={`${l.step}-${l.model}`} className="ruled">
                <th scope="row" className="sticky left-0 z-10 max-w-40 bg-sheet py-2.5 pr-4 font-normal sm:max-w-none">{l.step}</th>
                <td className="hidden py-2.5 pr-4 text-small whitespace-nowrap text-ink-muted sm:table-cell">{l.model}</td>
                <td className="figure hidden py-2.5 pr-4 text-right sm:table-cell">{count(l.calls)}</td>
                <td className="hidden py-2.5 pr-4 text-right sm:table-cell"><Mono>{count(l.input_tokens)}</Mono></td>
                <td className="hidden py-2.5 pr-4 text-right sm:table-cell"><Mono>{count(l.output_tokens)}</Mono></td>
                <td className="figure py-2.5 text-right whitespace-nowrap">{usd(l.cost_usd)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="border-t border-ink font-medium">
              <th scope="row" className="py-3 pr-4">Estimated cost per run</th>
              <td className="hidden sm:table-cell" colSpan={2} />
              <td className="hidden py-3 pr-4 text-right sm:table-cell"><Mono>{count(receipt.input_tokens)}</Mono></td>
              <td className="hidden py-3 pr-4 text-right sm:table-cell"><Mono>{count(receipt.output_tokens)}</Mono></td>
              <td className="figure py-3 text-right">{usd(receipt.total_usd)}</td>
            </tr>
          </tfoot>
        </table>
      </div>
      <p className="mt-2 hidden text-small text-ink-muted sm:block">A token is a small piece of text, shorter than a word, that a model reads or writes.</p>
    </Sheet>
  );
}
