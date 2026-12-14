// A hunch the plan leans on: what Claude believed, the checks Python ran with the facts they returned,
// and the ruling. The ruling has a word and an icon; colour only repeats it.
import { Check, Scale, X, type LucideIcon } from "lucide-react";
import type { Hunch } from "@/lib/report";
import { FactChip } from "@/components/core/verdict-card";
import { Sheet, stateView, type StateProps } from "@/components/core/states";

const RULING: Record<Hunch["verdict"], { icon: LucideIcon; color: string; bg: string }> = {
  holds: { icon: Check, color: "var(--praised)", bg: "var(--praised-bg)" },
  mixed: { icon: Scale, color: "var(--mixed)", bg: "var(--mixed-bg)" },
  doesnt_hold: { icon: X, color: "var(--complaint)", bg: "var(--complaint-bg)" },
};

// the engine's short codes for a check's arguments, in plain words
const ARG_WORD: Record<string, string> = { neg: "complaints", pos: "praise", any: "any mention" };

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
  const r = RULING[hunch.verdict];
  const Icon = r.icon;
  return (
    <Sheet as="article">
      <span className="inline-flex min-h-7 py-1 items-center gap-1.5 rounded-control px-2 text-small font-medium" style={{ color: r.color, background: r.bg }}>
        <Icon aria-hidden="true" className="size-3.5" strokeWidth={2.25} />
        {hunch.verdict_label}
      </span>
      <h3 className="mt-3 text-h3 [overflow-wrap:anywhere]">{hunch.hunch}</h3>
      <p className="mt-3 max-w-[60ch]">{hunch.ruling}</p>
      <dl className="mt-5">
        <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
          <dt className="label">Why it matters</dt>
          <dd>{hunch.why_it_matters}</dd>
        </div>
        <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
          <dt className="label">If it fails</dt>
          <dd>{hunch.if_fails}</dd>
        </div>
      </dl>
      <details className="group ruled">
        <summary className="flex min-h-11 cursor-pointer list-none items-center py-2 font-medium [&::-webkit-details-marker]:hidden">
          <span className="link">
            The {hunch.checks.length === 1 ? "check" : `${hunch.checks.length} checks`} we ran
          </span>
        </summary>
        <ul className="drawer-body pb-2">
          {hunch.checks.map((c) => (
            <li key={`${c.check}-${c.args.map((a) => a.values.join()).join()}`} className="ruled py-3">
              <p className="font-medium">{c.asked}</p>
              {c.args.length > 0 ? (
                <p className="text-small text-ink-muted">
                  {c.args.map((a) => `${a.name}: ${a.values.map((v) => ARG_WORD[v] ?? v).join(", ")}`).join("; ")}
                </p>
              ) : null}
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
      </details>
    </Sheet>
  );
}
