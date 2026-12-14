// What is coming up near the shop: dated events from public calendars, each saying whether it likely
// helps or hurts sales, in words and with an arrow.
import { ExternalLink, TrendingDown, TrendingUp } from "lucide-react";
import type { CalendarItem } from "@/lib/report";
import { Figures } from "@/components/core/figures";
import { Sheet, stateView, type StateProps } from "@/components/core/states";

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
    <Sheet>
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h3 className="text-h3">What is coming up?</h3>
        {rangeLabel ? <p className="text-ink-muted">{rangeLabel}</p> : null}
      </div>
      <ol className="mt-4 grid gap-x-8 md:grid-cols-2">
        {items.map((item) => {
          const up = item.effect === "up";
          const Icon = up ? TrendingUp : TrendingDown;
          return (
            <li key={`${item.date}-${item.what}`} className="ruled min-w-0 py-4">
              <p className="font-medium [overflow-wrap:anywhere]">
                <Figures text={item.date} />
              </p>
              <p className="mt-1 [overflow-wrap:anywhere]">{item.what}</p>
              <p className="mt-2 inline-flex items-center gap-1.5 text-small font-medium" style={{ color: up ? "var(--praised)" : "var(--complaint)" }}>
                <Icon aria-hidden="true" className="size-4" strokeWidth={2} />
                {up ? "Tends to help sales" : "Tends to hurt sales or raise costs"}
              </p>
              <p>
                <a href={item.source.url} target="_blank" rel="noreferrer" className="link inline-flex min-h-11 items-center gap-1.5 text-small text-ink-muted">
                  {item.source.title}
                  <ExternalLink aria-hidden="true" className="size-3.5" />
                  <span className="sr-only">(opens in a new tab)</span>
                </a>
              </p>
            </li>
          );
        })}
      </ol>
    </Sheet>
  );
}
