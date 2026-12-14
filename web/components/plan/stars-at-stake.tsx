// What costs stars: for each topic, how many fewer stars a complaint goes with, drawn as a bar with
// its likely range. The words say "goes with", never "causes".
import { CircleAlert, CircleDashed, Equal, Minus, type LucideIcon } from "lucide-react";
import type { StakeLine, StarsAtStake as Stakes } from "@/lib/report";
import { cx, oneDecimal, sentenceCase } from "@/lib/format";
import { HowSureChip } from "@/components/core/how-sure-chip";
import { ProofDrawer } from "@/components/core/proof-drawer";
import { EmptyState, Sheet, stateView, type StateProps } from "@/components/core/states";

type Code = StakeLine["group"];

const GROUP: Record<Code, { icon: LucideIcon; color: string; bg: string; border: string }> = {
  fix_first: { icon: CircleAlert, color: "var(--stake-fix)", bg: "var(--stake-fix-bg)", border: "transparent" },
  must_match: { icon: Equal, color: "var(--stake-match)", bg: "var(--stake-match-bg)", border: "transparent" },
  low_stakes: { icon: Minus, color: "var(--stake-low)", bg: "var(--stake-low-bg)", border: "transparent" },
  // in no group: the likely range of the loss reaches zero
  no_clear_link: { icon: CircleDashed, color: "var(--ink-muted)", bg: "transparent", border: "var(--rule-control)" },
};

export function StakeTag({ group, label }: { group: Code; label: string }) {
  const g = GROUP[group];
  const Icon = g.icon;
  return (
    <span
      className={cx("inline-flex min-h-7 w-fit items-center gap-1.5 rounded-control border px-2 py-1 text-small font-medium", group === "no_clear_link" && "border-dashed")}
      style={{ color: g.color, background: g.bg, borderColor: g.border }}
    >
      <Icon aria-hidden="true" className="size-3.5" strokeWidth={2} />
      {label}
    </span>
  );
}

/** "No clear link to stars: waiting." -> the label before the colon */
function unclearLabel(sentence: string | null): string {
  return (sentence ?? "No clear link").split(":")[0];
}

/** One bar per topic: the bar ends at the estimate, the bracket spans the likely range. */
export function StarsAtStake({ stakes, status = "ready", onRetry }: { stakes: Stakes | null } & StateProps) {
  const lines = stakes
    ? [
        ...stakes.groups.flatMap((g) => g.topics.map((t) => ({ ...t, label: g.label }))),
        ...stakes.no_clear_link.map((t) => ({ ...t, label: unclearLabel(stakes.no_clear_link_sentence) })),
      ]
    : [];
  const state = stateView({
    status: lines.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "what costs stars",
    errorBody: "What people love and complain about is still listed. Try again to see what each complaint goes with.",
    lines: 5,
    emptyTitle: "Not enough reviews to estimate this",
    emptyBody: stakes?.not_enough_sentence ?? "A topic needs enough complaints before we estimate what it goes with.",
  });
  if (state || !stakes) return state;
  const top = Math.max(...lines.map((l) => Math.max(l.range.high, l.stars_lost)));
  const max = Math.max(1, Math.ceil(top * 2) / 2);
  const ticks = Array.from({ length: Math.round(max / 0.5) + 1 }, (_, i) => i * 0.5);
  const at = (v: number) => `${(Math.min(Math.max(v, 0), max) / max) * 100}%`;
  return (
    <Sheet>
      <h3 className="text-h3">What each complaint goes with</h3>
      <p className="mt-1 max-w-[65ch] text-ink-muted">
        {stakes.summary} {stakes.caution}
      </p>
      <ul className="mt-5">
        {lines.sort((a, b) => b.stars_lost - a.stars_lost).map((l) => {
          const unclear = l.range.low <= 0;
          return (
            <li key={l.topic} className="ruled py-4">
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
                <p className="min-w-0 font-medium [overflow-wrap:anywhere]">{sentenceCase(l.topic)}</p>
                <div className="flex flex-wrap items-center gap-2">
                  <StakeTag group={l.group} label={l.label} />
                  <HowSureChip sure={l.how_sure} range={l.range.text} />
                </div>
              </div>
              {/* the sentence below says what the bar draws, so the bar itself is not read out */}
              <div className="mt-3 grid grid-cols-[1fr_auto] items-center gap-x-4">
                <div className="relative h-6" aria-hidden="true">
                  <span className="absolute inset-y-0 left-0 w-px bg-rule-control" />
                  <span className={cx("settle absolute top-1.5 left-0 h-3 rounded-[2px]", unclear ? "hatch bg-chart-rest" : "bg-ink")} style={{ width: at(l.stars_lost) }} />
                  {/* the likely range: a bracket from low to high */}
                  <span className="absolute top-1/2 h-px bg-ink" style={{ left: at(l.range.low), width: `calc(${at(l.range.high)} - ${at(l.range.low)})` }} />
                  {l.range.low >= 0 ? <span className="absolute top-0.5 bottom-0.5 w-px bg-ink" style={{ left: at(l.range.low) }} /> : null}
                  <span className="absolute top-0.5 bottom-0.5 w-px bg-ink" style={{ left: at(l.range.high) }} />
                </div>
                <p className="w-24 text-right">
                  <span className="figure font-medium">{oneDecimal(l.stars_lost)}</span> <span className="text-small text-ink-muted">stars</span>
                </p>
              </div>
              <p className="mt-2 max-w-[75ch] text-small text-ink-muted">
                {l.sentence} {l.range.text} {l.close_call ?? ""}
              </p>
            </li>
          );
        })}
      </ul>
      <div className="ruled grid grid-cols-[1fr_auto] gap-x-4 pt-2" aria-hidden="true">
        <div className="relative h-5">
          {ticks.map((t) => (
            // on a phone only the whole stars are labelled, so the marks never crowd
            <span key={t} className={cx("figure absolute -translate-x-1/2 text-small text-ink-faint first:translate-x-0 last:-translate-x-full", !Number.isInteger(t) && "hidden sm:inline")} style={{ left: at(t) }}>
              {oneDecimal(t)}
            </span>
          ))}
        </div>
        <span className="w-24" />
      </div>
      <p className="mt-2 max-w-[75ch] text-small text-ink-muted">
        Each bar is how many fewer stars go with a complaint. {stakes.range_note} A hatched bar means the loss may be nothing. A line with no left end may go below zero.
      </p>
    </Sheet>
  );
}

/** The three groups side by side: Fix first, Must match, Low stakes, each with what puts a topic in it. */
export function StakesGroups({ stakes, status = "ready", onRetry }: { stakes: Stakes | null } & StateProps) {
  const state = stateView({
    status: stakes && stakes.groups.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the three groups",
    lines: 5,
    emptyTitle: "No groups yet",
    emptyBody: "The groups appear once a topic has enough complaints to estimate.",
  });
  if (state || !stakes) return state;
  return (
    <Sheet>
      <h3 className="text-h3">Which complaints cost stars?</h3>
      <div className="mt-4 grid gap-x-8 lg:grid-cols-3">
        {stakes.groups.map((g) => (
          <section key={g.group} aria-label={g.label} className="ruled min-w-0 py-4">
            <StakeTag group={g.group} label={g.label} />
            <p className="mt-2 text-ink-muted">{g.meaning}</p>
            {g.topics.length === 0 ? (
              <EmptyState bare title="Nothing here" className="mt-3">
                No topic in this market falls in this group.
              </EmptyState>
            ) : g.group === "low_stakes" ? (
              <p className="ruled mt-3 pt-3 font-medium [overflow-wrap:anywhere]">{sentenceCase(g.topics.map((t) => t.topic).join(", "))}.</p>
            ) : (
              <ul className="mt-3">
                {g.topics.map((t) => (
                  <li key={t.topic} className="ruled py-3">
                    <p className="font-medium [overflow-wrap:anywhere]">{sentenceCase(t.topic)}</p>
                    <p className="mt-1">{t.sentence}</p>
                    <p className="mt-1 text-small text-ink-muted">{t.gap_sentence}</p>
                    {t.praise_sentence ? <p className="mt-1 text-small text-ink-muted">{t.praise_sentence}</p> : null}
                  </li>
                ))}
              </ul>
            )}
          </section>
        ))}
      </div>
      {/* in no group: one muted line each, never a card */}
      {stakes.no_clear_link_sentence ? <p className="ruled py-3 text-ink-muted">{stakes.no_clear_link_sentence}</p> : null}
      {stakes.not_enough_sentence ? <p className="ruled py-3 text-ink-muted">{stakes.not_enough_sentence}</p> : null}
      {stakes.supply_gaps.map((gap) => (
        <div key={gap.headline} className="ruled py-4">
          <p className="label">A gap in what shops offer</p>
          <p className="mt-1 font-medium">{gap.headline}</p>
          <p className="mt-1 mb-3">{gap.sentence}</p>
          <ProofDrawer proof={gap.proof} />
        </div>
      ))}
    </Sheet>
  );
}
