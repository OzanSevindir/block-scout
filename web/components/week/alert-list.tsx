// Rival alerts: a shop whose recent reviews dipped further than chance explains, with the odds.
// Only an unusual dip raises an alert. A possible dip stays on the shop's card, because when several
// shops are checked at once, one possible dip is expected by chance.
import type { Alert } from "@/lib/report";
import { StatusBadge } from "@/components/core/chips";
import { ListRow, ListRows } from "@/components/core/list-row";
import { EmptyState, Sheet, stateView, type StateProps } from "@/components/core/states";
import { IconTile, SIGNALS } from "@/components/core/status";

export function AlertList({
  alerts,
  note,
  status = "ready",
  onRetry,
}: {
  alerts: Alert[];
  /** Why a quiet week is quiet: the method line about possible dips. */
  note?: string;
} & StateProps) {
  const state = stateView({ status, onRetry, what: "the rival alerts", lines: 3, emptyTitle: "No alerts this week", emptyBody: note });
  if (state) return state;
  return (
    <Sheet rows>
      <h3 className="text-h3">Who is slipping?</h3>
      {alerts.length === 0 ? (
        <EmptyState bare title="No unusual dips this week" className="mt-4">
          {note ?? "No shop’s recent reviews fell further than chance would explain."}
        </EmptyState>
      ) : (
        <ListRows className="mt-4">
          {alerts.map((a) => (
            <ListRow
              key={a.rival}
              top
              lead={<IconTile signal={SIGNALS.rival[a.status]} />}
              title={a.rival}
              line={
                <>
                  From <span className="num">{a.recent_reviews}</span> recent {a.recent_reviews === 1 ? "review" : "reviews"}
                </>
              }
              value={<StatusBadge value={a.status} label={a.status_label} />}
            >
              <p className="max-w-[60ch] [overflow-wrap:anywhere]">{a.sentence}</p>
            </ListRow>
          ))}
        </ListRows>
      )}
      {alerts.length > 0 && note ? <p className="ruled pt-3 text-small text-muted">{note}</p> : null}
    </Sheet>
  );
}
