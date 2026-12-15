// Competition: where the shops are, fairly told. The map beside the shop list; the shops we read as full
// cards (two shown, the rest behind "Show more"); then prices and new arrivals.
// The page is long, so what sits below the first screen, or in a closed drawer, is wrapped in Suspense: React then
// hydrates it as its own piece after the first screen, with breaks between, instead of in one long task.
import { Suspense } from "react";
import { Band, PageHead, Section } from "@/components/core/app-shell";
import { PriceTip } from "@/components/core/price-tip";
import { Disclosure } from "@/components/core/proof-drawer";
import { MoreShopsList, ReadShopsList, RivalCard } from "@/components/core/rival-card";
import { ShowMore } from "@/components/core/show-more";
import { Sheet } from "@/components/core/states";
import { MapLegend, MapPanel, type MapPoint } from "@/components/market/map-panel";
import { NewArrivals } from "@/components/market/new-arrivals";
import { placeName, plural } from "@/lib/format";
import { ReportFrame, type ScreenProps } from "@/components/screens/frame";

const SHOWN = 2; // full cards on the screen before "Show more"

export function CompetitionScreen({ report, screens, live = false }: ScreenProps) {
  const read = report.rivals.filter((r) => r.depth === "read");
  const listed = report.rivals.filter((r) => r.depth !== "read");
  const groupLabel = new Map(report.rival_groups.map((g) => [g.group, g.label]));
  const points: MapPoint[] = [
    ...report.rivals.filter((x) => x.lat !== null && x.lon !== null).map((x) => ({ id: x.id, name: x.name, lat: x.lat as number, lon: x.lon as number, kind: x.depth === "read" ? ("read" as const) : ("listed" as const) })),
    ...report.also_nearby.filter((x) => x.lat !== null && x.lon !== null).map((x) => ({ id: x.id, name: x.name, lat: x.lat as number, lon: x.lon as number, kind: "nearby" as const })),
  ];
  const rest = read.slice(SHOWN);
  // the answer first, in the report's own counts and its own name for the strongest group
  const top = report.rival_groups[0];
  const lead = `${plural(report.rivals.length, `${report.concept} shop`)} in ${placeName(report.area)}${top ? `, and ${top.count} of them ${top.count === 1 ? "is" : "are"} ${top.label.toLowerCase()}` : ""}. We read the reviews of ${read.length}.`;
  return (
    <ReportFrame report={report} screens={screens} live={live} current="competition">
      <Band>
      <PageHead title="Who am I up against?" lead={lead} />
      <Sheet>
        <div className="grid grid-cols-[minmax(0,1fr)] gap-x-8 gap-y-8 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
          <div className="min-w-0">
            <ReadShopsList title={read.length === 1 ? "The shop we read" : `The ${read.length} shops we read`} note="The ones with the most reviews. Their full cards are below." shops={read} />
            <Suspense>
            {listed.length > 0 ? (
              <Disclosure label={`${plural(listed.length, "more shop")} in the area`} className="mt-4">
                <p className="text-ink-muted">On the map and in every count. We did not read their reviews.</p>
                <MoreShopsList bare title="Listed, not read" shops={listed} />
              </Disclosure>
            ) : null}
            {report.also_nearby.length > 0 ? (
              <Disclosure label={`Just outside the area (${report.also_nearby.length})`} className="border-b border-rule">
                <p className="text-ink-muted">Listed by the search, past the neighborhood’s edge. They take no part in the numbers.</p>
                <MoreShopsList bare title="Past the edge" shops={report.also_nearby} />
              </Disclosure>
            ) : null}
            </Suspense>
          </div>
          {/* the list first: on a phone it leads and the map loads when it scrolls into view; on a laptop the map
              takes the left column (lg:order-first) and loads once the page is idle */}
          <div className="min-w-0 lg:order-first">
            <MapPanel
              bare
              points={points}
              outline={report.area_drawn.outline}
              heightClass="h-[340px] sm:h-[460px] lg:h-[34rem]"
              label={`Map of ${report.rivals.length} ${report.concept} shops in ${placeName(report.area)}. ${report.area_drawn.sentence} The same shops are listed with the map.`}
            />
            <MapLegend items={["read", "listed", ...(report.also_nearby.length > 0 ? (["nearby"] as const) : []), ...(report.area_drawn.outline ? (["outline"] as const) : [])]} />
            <p className="mt-2 text-small text-ink-muted">{report.area_drawn.sentence}</p>
          </div>
        </div>
      </Sheet>
      </Band>

      <Suspense>
      {read.length > 0 ? (
      <Section id="read" title="What do people say at each shop?" lead={`What people love comes first, then what they complain about, then each shop’s last ${report.recent_days} days.`}>
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-2">
          {read.slice(0, SHOWN).map((r) => (
            <RivalCard key={r.id} rival={r} recentDays={report.recent_days} groupLabel={r.group ? groupLabel.get(r.group) : undefined} />
          ))}
        </div>
        <Suspense>
        {rest.length > 0 ? (
          <ShowMore more={`Show the other ${rest.length} ${rest.length === 1 ? "shop" : "shops"}`} less="Show fewer shops" className="mt-5 grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-2">
            {rest.map((r) => (
              <RivalCard key={r.id} rival={r} recentDays={report.recent_days} groupLabel={r.group ? groupLabel.get(r.group) : undefined} />
            ))}
          </ShowMore>
        ) : null}
        </Suspense>
      </Section>
      ) : null}
      </Suspense>

      <Suspense>
      <Section id="prices" title="What do they charge, and who is new?">
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-2">
          <PriceTip tip={report.price_tip} />
          <NewArrivals arrivals={report.new_arrivals} />
        </div>
      </Section>
      </Suspense>
    </ReportFrame>
  );
}
