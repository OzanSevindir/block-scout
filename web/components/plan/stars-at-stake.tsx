// What costs stars: for each topic, how many fewer stars a complaint goes with, drawn as a bar with
// its likely range. The words say "goes with", never "causes".
import type { StakeLine, StarsAtStake as Stakes } from "@/lib/report";
import { cx, oneDecimal, sentenceCase } from "@/lib/format";
import { HowSureChip } from "@/components/core/how-sure-chip";
import { ListRow, ListRows } from "@/components/core/list-row";
import { ProofDrawer } from "@/components/core/proof-drawer";
import { EmptyState, Sheet, stateView, type StateProps } from "@/components/core/states";
import { IconTile, SIGNALS, StatusChip } from "@/components/core/status";

type Code = StakeLine["group"];

// a bar takes its group's mark colour and the bracket its text colour; the classes are written out in full
const BAR: Record<Code, { bar: string; line: string }> = {
  win_here: { bar: "bg-good-edge", line: "bg-good" },
  must_match: { bar: "bg-careful-edge", line: "bg-careful" },
  low_stakes: { bar: "bg-neutral-edge", line: "bg-neutral" },
  no_clear_link: { bar: "bg-neutral-edge", line: "bg-neutral" },
};

/** A topic's group as a status chip. Win here is good news for a new shop: it is where to stand out. */
export function StakeTag({ group, label }: { group: Code; label: string }) {
  return <StatusChip signal={SIGNALS.stakes[group]}>{label}</StatusChip>;
}

/** One bar per topic: the bar ends at the estimate, the bracket spans the likely range. */
export function StarsAtStake({ stakes, status = "ready", onRetry }: { stakes: Stakes | null } & StateProps) {
  const lines = stakes
    ? [
        ...stakes.groups.flatMap((g) => g.topics.map((t) => ({ ...t, label: g.label }))),
        ...stakes.no_clear_link.map((t) => ({ ...t, label: stakes.no_clear_link_label })),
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
    <Sheet rows>
      <h3 className="text-h3">What each complaint goes with</h3>
      <p className="mt-1 max-w-[60ch] text-muted">
        {stakes.summary} {stakes.caution}
      </p>
      <ListRows className="mt-5">
        {lines.sort((a, b) => b.stars_lost - a.stars_lost).map((l) => {
          const unclear = l.range.low <= 0;
          return (
            <ListRow
              key={l.topic}
              lead={<IconTile signal={SIGNALS.stakes[l.group]} />}
              title={sentenceCase(l.topic)}
              value={
                <div className="flex flex-wrap items-center gap-2">
                  <StakeTag group={l.group} label={l.label} />
                  <HowSureChip sure={l.how_sure} range={l.range.text} />
                </div>
              }
            >
              {/* the sentence below says what the bar draws, so the bar itself is not read out */}
              <div className="mt-3 grid grid-cols-[1fr_auto] items-center gap-x-4">
                <div className="relative h-6" aria-hidden="true">
                  <span className="absolute inset-y-0 left-0 w-px bg-border-strong" />
                  {/* a loss that may be nothing: hatched, with a dashed range */}
                  <span className={cx("settle absolute top-1.5 left-0 h-3 rounded-mark", BAR[l.group].bar, unclear && "hatch")} style={{ width: at(l.stars_lost) }} />
                  {/* the likely range: a bracket from low to high, in the role's text colour */}
                  {unclear ? (
                    <span className={cx("absolute top-1/2 h-0 border-t border-dashed", l.group === "must_match" ? "border-careful" : l.group === "win_here" ? "border-good" : "border-neutral")} style={{ left: at(l.range.low), width: `calc(${at(l.range.high)} - ${at(l.range.low)})` }} />
                  ) : (
                    <span className={cx("absolute top-1/2 h-px", BAR[l.group].line)} style={{ left: at(l.range.low), width: `calc(${at(l.range.high)} - ${at(l.range.low)})` }} />
                  )}
                  {l.range.low >= 0 ? <span className={cx("absolute top-0.5 bottom-0.5 w-px", BAR[l.group].line)} style={{ left: at(l.range.low) }} /> : null}
                  <span className={cx("absolute top-0.5 bottom-0.5 w-px", BAR[l.group].line)} style={{ left: at(l.range.high) }} />
                </div>
                <p className="w-24 text-right">
                  <span className="num font-medium text-strong">{oneDecimal(l.stars_lost)}</span> <span className="text-small text-muted">stars</span>
                </p>
              </div>
              <p className="mt-2 max-w-[60ch] text-small text-muted">
                {l.sentence} {l.range.text} {l.close_call ?? ""}
              </p>
            </ListRow>
          );
        })}
      </ListRows>
      <div className="ruled grid grid-cols-[1fr_auto] gap-x-4 pt-2" aria-hidden="true">
        <div className="relative h-5">
          {ticks.map((t) => (
            // on a phone only the whole stars are labelled, so the marks never crowd
            <span key={t} className={cx("num absolute -translate-x-1/2 text-small text-muted first:translate-x-0 last:-translate-x-full", !Number.isInteger(t) && "hidden sm:inline")} style={{ left: at(t) }}>
              {oneDecimal(t)}
            </span>
          ))}
        </div>
        <span className="w-24" />
      </div>
      <p className="mt-2 max-w-[60ch] text-small text-muted">
        Each bar is how many fewer stars go with a complaint. {stakes.range_note} A hatched bar means the loss may be nothing. A line with no left end may go below zero.
      </p>
    </Sheet>
  );
}

/** The three groups side by side: Win here, Must match, Low stakes, each with what puts a topic in it. */
export function StakesGroups({
  stakes,
  headingless = false,
  status = "ready",
  onRetry,
}: {
  stakes: Stakes | null;
  /** True when the section above already asks "Which complaints cost stars?". */
  headingless?: boolean;
} & StateProps) {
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
      {headingless ? null : <h3 className="text-h3">Which complaints cost stars?</h3>}
      <div className={cx("grid gap-x-8 lg:grid-cols-3", !headingless && "mt-4")}>
        {stakes.groups.map((g) => (
          <div key={g.group} role="group" aria-label={g.label} className="ruled min-w-0 py-4">
            <p className="flex items-center gap-2.5">
              <IconTile signal={SIGNALS.stakes[g.group]} />
              <StakeTag group={g.group} label={g.label} />
            </p>
            <p className="mt-2 text-muted">{g.meaning}</p>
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
                    <p className="mt-1 text-small text-muted">{t.gap_sentence}</p>
                    {t.praise_sentence ? <p className="mt-1 text-small text-muted">{t.praise_sentence}</p> : null}
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
      </div>
      {/* in no group: one muted line each, never a card */}
      {stakes.no_clear_link_sentence ? <p className="ruled py-3 text-muted">{stakes.no_clear_link_sentence}</p> : null}
      {stakes.not_enough_sentence ? <p className="ruled py-3 text-muted">{stakes.not_enough_sentence}</p> : null}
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
