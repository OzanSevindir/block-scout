// Where to open: neighborhoods compared for one idea. The shipped scan is a tab of the sample report (between
// Plan and This week), under the report's bar and with the Next card at its foot; it keeps its own address and
// its own banner. The best fit first; the sliders beside the map they
// recolor; the ranked cards; then every number behind "See all the numbers". The shipped scan and a live scan
// render the same WhereView; a neighborhood without a report offers "Run a full report here".
import type { LiveCosts } from "@/lib/live";
import type { WhereView } from "@/lib/where";
import { AppShell, Band, NextScreen, PageHead, SampleBanner, Section, type Screen } from "@/components/core/app-shell";
import { Disclosure, SourceList } from "@/components/core/proof-drawer";
import { LiveStart } from "@/components/live/keys-dialog";
import { BestFit } from "@/components/where/best-fit";
import { WhereBoard } from "@/components/where/where-board";

export function WhereScreen({
  view,
  screens,
  live = false,
  costs,
  sampleHref,
}: {
  view: WhereView;
  /** The screens of the report this scan sits among: the sample report's, or a live report's. */
  screens?: Screen[];
  /** A scan the visitor ran with their own keys, rather than the shipped one. */
  live?: boolean;
  /** What a live run uses, for the keys dialog. */
  costs: LiveCosts | null;
  /** The sample report: where "See the sample instead" goes when this site has no live server. */
  sampleHref: string;
}) {
  const n = view.neighborhoods.length;
  return (
    <AppShell
      screens={screens}
      current="where"
      banner={
        <SampleBanner
          concept={view.concept}
          area="Seattle"
          kind={live ? "live" : "sample"}
          title={live ? `Your live scan: ${view.concept} across ${n} Seattle neighborhoods` : `A sample scan: ${view.concept} across ${n} Seattle neighborhoods`}
          snapshotDate={view.as_of}
          disclaimer={view.note}
        />
      }
    >
      <Band>
      <PageHead
        quiet
        title={view.question}
        lead={`${view.ranked} of ${n} neighborhoods have enough rated shops to rank. The others are listed with the reason.`}
      />
      <BestFit view={view} showQuestion={false} />
      {live ? null : (
        <LiveStart
          className="mt-5"
          job={{ kind: "where", concept: view.concept, neighborhoods: view.neighborhoods.map((h) => h.asked_as ?? h.name) }}
          costs={costs}
          sampleHref={sampleHref}
          look="link"
          label="Scan these neighborhoods again, live"
        />
      )}
      </Band>
      <Section id="compare" title="How do the neighborhoods compare?" lead="Set what matters to you. The map and the ranking follow.">
        <WhereBoard view={view} reportBase="/report" live={{ costs, sampleHref }} />
      </Section>
      <Band>
      <div className="border-b border-border">
        <Disclosure label="How the neighborhoods were compared">
          <p className="max-w-[70ch] text-muted">
            {view.share_shrink.note} {view.stability_note}
          </p>
          <ul className="mt-2">
            {view.method_notes.map((m) => (
              <li key={m} className="ruled max-w-[70ch] py-2.5">{m}</li>
            ))}
          </ul>
          <p className="label mt-4">Sources</p>
          <SourceList sources={view.sources} className="mt-1" />
        </Disclosure>
      </div>
      </Band>
      {screens && !live ? <NextScreen screens={screens} current="where" /> : null}
    </AppShell>
  );
}
