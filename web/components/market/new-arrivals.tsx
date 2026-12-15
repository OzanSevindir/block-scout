// New drink-shop licenses near the area: public records, trade names only.
// Each row says whether our map search listed the shop, in words and with a mark.
import { CircleDashed, MapPinCheck } from "lucide-react";
import type { NewArrivals as Arrivals } from "@/lib/report";
import { Figures } from "@/components/core/figures";
import { SourceList } from "@/components/core/proof-drawer";
import { Sheet, stateView, type StateProps } from "@/components/core/states";

/** Names and addresses arrive ready to show: the engine sets a name the City holds in capitals in title case
 *  and drops a company suffix ("BREW CULTURE LLC" reads "Brew Culture"; "UW" stays). Nothing is re-cased here. */
export function NewArrivals({ arrivals, status = "ready", onRetry }: { arrivals: Arrivals | null } & StateProps) {
  const state = stateView({
    status: arrivals && arrivals.available && arrivals.arrivals.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the new licenses",
    lines: 4,
    emptyTitle: "No new drink-shop licenses here",
    emptyBody: arrivals?.note ?? "The City lists no new license of this kind in these ZIP codes.",
  });
  if (state || !arrivals) return state;
  return (
    <Sheet>
      <h3 className="text-h3">New arrivals</h3>
      <p className="mt-1 max-w-[60ch] text-muted">{arrivals.summary}</p>
      <ul className="mt-4">
        {arrivals.arrivals.map((a) => {
          const Icon = a.on_maps ? MapPinCheck : CircleDashed;
          return (
            <li key={`${a.name}-${a.license_start}`} className="ruled grid grid-cols-[minmax(0,1fr)] gap-x-6 gap-y-1 py-3 sm:grid-cols-[minmax(0,1fr)_auto]">
              <div className="min-w-0">
                <p className="font-medium [overflow-wrap:anywhere]">{a.name}</p>
                {a.address ? (
                  <p className="max-w-[60ch] text-small text-muted [overflow-wrap:anywhere]">
                    {a.address}
                    {a.zip ? `, ${a.zip}` : ""}
                  </p>
                ) : null}
              </div>
              <div className="min-w-0 sm:text-right">
                <p className="inline-flex items-start gap-1.5">
                  <Icon aria-hidden="true" className={a.on_maps ? "mt-1 size-4 shrink-0 text-info" : "mt-1 size-4 shrink-0 text-neutral"} strokeWidth={1.75} />
                  <span className={a.on_maps ? "" : "text-muted"}>{a.status_text}</span>
                </p>
                <p className="text-small text-muted">
                  Licensed <Figures text={a.started} strong={false} />
                </p>
              </div>
            </li>
          );
        })}
      </ul>
      <p className="ruled py-3 text-small text-muted">
        {arrivals.match_note} {arrivals.note}
      </p>
      <SourceList sources={arrivals.sources} />
    </Sheet>
  );
}
