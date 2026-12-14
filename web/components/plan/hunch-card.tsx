// A hunch the plan leans on: what Claude believed, the checks Python ran with the facts they returned,
// and the ruling. The ruling has a word and an icon; colour only repeats it.
import type { Hunch } from "@/lib/report";
import { RulingTag } from "@/components/core/chips";
import { Disclosure } from "@/components/core/proof-drawer";
import { FactChip } from "@/components/core/verdict-card";
import { Sheet, stateView, type StateProps } from "@/components/core/states";

export function HunchCard({ hunch, status = "ready", onRetry }: { hunch: Hunch | null } & StateProps) {
  const state = stateView({
    status: hunch ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "this hunch",
    lines: 4,
    emptyTitle: "No hunches were tested",
    emptyBody: "A hunch needs a check the data can answer. This run had none.",
  });
  if (state || !hunch) return state;
  return (
    <Sheet as="article">
      <RulingTag hunch={hunch} />
      <h3 className="mt-3 text-h3 [overflow-wrap:anywhere]">{hunch.hunch}</h3>
      <p className="mt-3 max-w-[60ch]">{hunch.ruling}</p>
      <Disclosure label={`Why it matters, and the ${hunch.checks.length === 1 ? "check" : `${hunch.checks.length} checks`}`} className="mt-4">
        <dl>
          <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
            <dt className="label">Why it matters</dt>
            <dd>{hunch.why_it_matters}</dd>
          </div>
          <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
            <dt className="label">What is at stake</dt>
            <dd>{hunch.if_fails}</dd>
          </div>
        </dl>
        <ul>
          {hunch.checks.map((c) => (
            <li key={`${c.check}-${c.args.map((a) => a.values.join()).join()}`} className="ruled py-3">
              <p className="font-medium">{c.asked}</p>
              <ul className="mt-2 grid gap-1.5">
                {c.facts.map((f) => (
                  <li key={f.id}>
                    <FactChip fact={f} />
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      </Disclosure>
    </Sheet>
  );
}
