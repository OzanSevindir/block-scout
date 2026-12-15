// What is coming up near the shop: dated events from public calendars, each saying whether it likely
// helps or hurts sales, in words and with an arrow.
import { ExternalLink } from "lucide-react";
import type { CalendarItem } from "@/lib/report";
import { Figures } from "@/components/core/figures";
import { ListRow, ListRows } from "@/components/core/list-row";
import { Sheet, stateView, type StateProps } from "@/components/core/states";
import { IconTile, SIGNALS, StatusChip } from "@/components/core/status";

export function CalendarStrip({
  items,
  rangeLabel,
  days,
  status = "ready",
  onRetry,
}: { items: CalendarItem[]; rangeLabel?: string; /** How many days ahead the calendar looks (this_week.calendar_days). */ days?: number } & StateProps) {
  const state = stateView({
    status: items.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the calendar",
    emptyTitle: "Nothing on the calendar",
    emptyBody: days ? `No dated event near the shop falls in the next ${days} days.` : "No dated event near the shop is coming up.",
  });
  if (state) return state;
  return (
    <Sheet rows>
      <div className="mb-4 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h3 className="text-h3">What is coming up?</h3>
        {rangeLabel ? <p className="text-muted">{rangeLabel}</p> : null}
      </div>
      <ListRows as="ol" className="grid md:grid-cols-2">
        {items.map((item) => {
          // helps sales: Good. Hurts sales or raises costs: Careful. The word says which; the arrow repeats it.
          const signal = SIGNALS.calendar[item.effect === "up" ? "up" : "down"];
          return (
            <ListRow
              key={`${item.date}-${item.what}`}
              top
              lead={<IconTile signal={signal} />}
              title={<Figures text={item.date} />}
              line={<span className="text-body text-text">{item.what}</span>}
            >
              <StatusChip signal={signal} className="mt-1">
                {item.effect === "up" ? "Tends to help sales" : "Tends to hurt sales or raise costs"}
              </StatusChip>
              <p>
                <a href={item.source.url} target="_blank" rel="noreferrer" className="link inline-flex min-h-11 items-center gap-1.5 text-small">
                  {item.source.title}
                  <ExternalLink aria-hidden="true" className="size-3.5" />
                  <span className="sr-only">(opens in a new tab)</span>
                </a>
              </p>
            </ListRow>
          );
        })}
      </ListRows>
    </Sheet>
  );
}
