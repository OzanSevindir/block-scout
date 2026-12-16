"use client";

// The component half of /design-system: every component, filled from the two shipped samples, in its
// ready, loading, empty, error and long-text states. The long-text specimens use made-up long words to
// stress the layout; they are labeled and are never sample data.
import { useState, type ReactNode } from "react";
import { Clock, MapPin, Star, Tag } from "lucide-react";
import { placeName } from "@/lib/format";
import { REPO_URL } from "@/lib/site";
import type { Excerpt, HowSure, ReportView, Rival } from "@/lib/report";
import { WAKING_STEP, WHERE_STEPS, type LiveCosts } from "@/lib/live";
import type { WhereView } from "@/lib/where";
import { DEFAULT_WEIGHTS, rank, type MeasureRow, type Weights } from "@/lib/rank";
import { ReportBar, SampleBanner } from "@/components/core/app-shell";
import { SiteLinks } from "@/components/core/site-links";
import { StatChip, StatusBadge } from "@/components/core/chips";
import { HowSureChip } from "@/components/core/how-sure-chip";
import { PriceTip } from "@/components/core/price-tip";
import { BUILD_STEPS, ProgressStory } from "@/components/core/progress-story";
import { ProofDrawer, SourceList } from "@/components/core/proof-drawer";
import { QuoteCard } from "@/components/core/quote-card";
import { ReasonCard } from "@/components/core/reason-card";
import { RecipeStep } from "@/components/core/recipe-step";
import { MoreShopsList, RivalCard, RivalGroup } from "@/components/core/rival-card";
import { buttonSecondary, EmptyState, ErrorState, Sheet, type Status } from "@/components/core/states";
import { VerdictCard } from "@/components/core/verdict-card";
import { BusyHoursStrip } from "@/components/market/busy-hours-strip";
import { MapLegend, MapPanel, type MapPoint } from "@/components/market/map-panel";
import { NewArrivals } from "@/components/market/new-arrivals";
import { PriceBars } from "@/components/market/price-bars";
import { CalendarStrip } from "@/components/plan/calendar-strip";
import { CaptionCard, InStoreSign } from "@/components/plan/caption-card";
import { CostReceipt } from "@/components/plan/cost-receipt";
import { HunchCard } from "@/components/plan/hunch-card";
import { MoneyCheck } from "@/components/plan/money-check";
import { StakesGroups, StarsAtStake } from "@/components/plan/stars-at-stake";
import { CompareTable } from "@/components/where/compare-table";
import { NeighborhoodMap } from "@/components/where/neighborhood-map";
import { RankStability } from "@/components/where/rank-stability";
import { WeightSliders } from "@/components/where/weight-sliders";
import { BestFit } from "@/components/where/best-fit";
import { RankedCards } from "@/components/where/ranked-cards";
import { PageHead, Section } from "@/components/core/app-shell";
import { StepList, WatchOutList } from "@/components/core/rows";
import { ShowMore } from "@/components/core/show-more";
import { LovesAndWishes, TopLoves, WhoComes } from "@/components/customers/voices";
import { BuildReplay } from "@/components/home/build-replay";
import { HomeStart } from "@/components/home/start";
import { BetaLine, BetaTag } from "@/components/live/beta";
import { KeysDialog, LiveStart } from "@/components/live/keys-dialog";
import { FriendlyFailure } from "@/components/live/live-build";
import { HowSureGuide, MethodNotes } from "@/components/how/method-notes";
import { Pipeline } from "@/components/how/pipeline";
import { MoneyHeadline } from "@/components/plan/money-headline";
import { ForMarketers, IdeaCard, PlanBoard } from "@/components/plan/plan-board";
import { AlertList } from "@/components/week/alert-list";

// ---- made-up long text, for the stress specimens only ----
const LONG_NAME = "The Extraordinarily Long-Named Tea, Dessert and Late-Night Study House of the Upper University District (Second Floor, Rear Entrance)";
const LONG_LINE = "This is a deliberately long line that keeps going well past what a card usually holds, so we can see that it wraps cleanly, keeps its measure and never pushes the layout sideways on a phone.";
const LONG_WORD = "Supercalifragilisticexpialidocious-unbroken-string-without-any-spaces-at-all";

type States = [label: string, node: ReactNode][];

/** The keys dialog opens from a button here whether or not this build has a live server. */
function KeysSpecimen({ costs, concept, area, hoods }: { costs: LiveCosts | null; concept: string; area: string; hoods: string[] }) {
  const [open, setOpen] = useState<null | "report" | "where">(null);
  return (
    <div className="flex flex-wrap gap-3">
      <button type="button" className={buttonSecondary} onClick={() => setOpen("report")}>
        Open it for a report
      </button>
      <button type="button" className={buttonSecondary} onClick={() => setOpen("where")}>
        Open it for a scan
      </button>
      <KeysDialog
        open={open !== null}
        onOpenChange={(o) => setOpen(o ? open : null)}
        job={open === "where" ? { kind: "where", concept, neighborhoods: hoods } : { kind: "report", concept, area }}
        costs={costs}
        onStart={() => setOpen(null)}
      />
    </div>
  );
}

function Specimen({ name, what, children, states }: { name: string; what: string; children: ReactNode; states?: States }) {
  const id = name.toLowerCase().replace(/[^a-z0-9]+/g, "-");
  return (
    <section id={id} aria-labelledby={`${id}-name`} className="min-w-0 scroll-mt-24 border-t border-border-strong pt-6">
      <h3 id={`${id}-name`} className="num text-lead font-medium">{name}</h3>
      <p className="mt-1 max-w-[65ch] text-muted">{what}</p>
      <div className="mt-5 min-w-0">{children}</div>
      {states ? (
        <div className="mt-5 grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-[repeat(2,minmax(0,1fr))]">
          {states.map(([label, node]) => (
            // a long-text specimen takes the full width, so it shows a layout a real screen can have
            <div key={label} className={label.startsWith("Long text") ? "min-w-0 lg:col-span-2" : "min-w-0"}>
              <p className="label mb-2">{label}</p>
              {node}
            </div>
          ))}
        </div>
      ) : null}
    </section>
  );
}

function Family({ id, title, lead, index, children }: { id: string; title: string; lead: string; index: string[]; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="min-w-0 scroll-mt-24">
      <h2 id={`${id}-title`} className="text-h1">{title}</h2>
      <p className="mt-2 max-w-[65ch] text-lead text-muted">{lead}</p>
      <nav aria-label={`${title} components`} className="mt-4">
        <ul className="flex flex-wrap gap-x-5 gap-y-1">
          {index.map((name) => (
            <li key={name}>
              <a href={`#${name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`} className="link num inline-flex min-h-11 items-center text-small">
                {name}
              </a>
            </li>
          ))}
        </ul>
      </nav>
      <div className="mt-8 grid grid-cols-[minmax(0,1fr)] gap-12">{children}</div>
    </section>
  );
}

export function ComponentGallery({ report, where, costs }: { report: ReportView; where: WhereView; costs: LiveCosts | null }) {
  const [note, setNote] = useState<string | null>(null);
  const retry = () => {
    setNote("This is a specimen. On a real screen, Try again loads the data once more.");
    window.setTimeout(() => setNote(null), 4000);
  };
  /** The three data states of a component, from one render function. */
  const three = (render: (status: Status) => ReactNode, long?: ReactNode): States => [
    ["Loading", render("loading")],
    ["Empty", render("empty")],
    ["Error", render("error")],
    ...(long ? ([["Long text (made-up words, a layout test)", long]] as States) : []),
  ];

  const r = report;
  const tip = r.price_tip;
  const rival = r.rivals.find((x) => x.depth === "read" && x.status === "possible_dip") ?? r.rivals[0];
  const dipped = r.rivals.find((x) => x.status === "unusual_dip") ?? rival;
  const quiet = r.rivals.find((x) => x.status === "quiet");
  const mapOnly = r.rivals.filter((x) => x.depth === "map_only");
  const group = r.rival_groups[0];
  const inGroup = r.rivals.filter((x) => x.group === group.group && x.depth === "read").slice(0, 2);
  const excerpt = (rival.excerpts[0] ?? null) as Excerpt | null;
  const strong = r.reasons[2].proof.how_sure as HowSure;
  const fair = r.reasons[0].proof.how_sure as HowSure;
  const thin = (r.customers.wishes[0]?.how_sure ?? r.customers.complaints.map((c) => c.proof.how_sure).find((h) => h?.level === "thin")) as HowSure;
  const who = r.customers.who_comes[0];
  const points: MapPoint[] = [
    ...r.rivals.filter((x) => x.lat !== null && x.lon !== null).map((x) => ({ id: x.id, name: x.name, lat: x.lat as number, lon: x.lon as number, kind: x.depth === "read" ? ("read" as const) : ("listed" as const), group: x.group })),
    ...r.also_nearby.filter((x) => x.lat !== null && x.lon !== null).map((x) => ({ id: x.id, name: x.name, lat: x.lat as number, lon: x.lon as number, kind: "nearby" as const })),
  ];
  const mapLabel = `Map of ${r.rivals.length} ${r.concept} shops in ${placeName(r.area)}. ${r.area_drawn.sentence} The shops are listed below the map.`;

  const longRival: Rival = { ...rival, name: LONG_NAME, loves: [LONG_LINE, LONG_WORD], complaints: [LONG_LINE], price: "$6.77 (own menu, large size, with every topping added)", excerpts: excerpt ? [{ ...excerpt, text: LONG_LINE, rival: LONG_NAME }] : [] };

  // where to open: one ranking shared by the sliders, the map and the table
  const [weights, setWeights] = useState<Weights>(where.weights_default as Weights);
  const [picked, setPicked] = useState<string | null>(where.best_fit?.name ?? null);
  const rows: MeasureRow[] = where.neighborhoods.map((n) => ({ name: n.name, enough_data: n.enough_data, values: n.rank_values as MeasureRow["values"] }));
  const ranking = rank(rows, weights);
  const ranked = where.neighborhoods.find((n) => n.stability) ?? null;
  const idea = r.recipe.find((x) => x.kind === "claude_idea") ?? null;
  const ideaHunch = r.hunches.find((h) => h.id === idea?.hunch_id) ?? null;
  const dipNote = r.proof.method_sections.find((x) => x.id === "dips")?.notes.filter((n) => /possible dip|alert/i.test(n)).join(" ");

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-20">
      {/* ------------------------------------------------------------ Core */}
      <Family id="core" title="Core" lead="The frame, the verdict and the pieces every screen is built from." index={["AppShell, ReportBar and SampleBanner", "VerdictCard", "ReasonCard", "RecipeStep", "PriceTip", "StatChip", "HowSureChip", "StatusBadge", "RivalCard", "RivalGroup", "MoreShopsList", "QuoteCard", "ProofDrawer and SourceList", "ProgressStory", "EmptyState and ErrorState"]}>
        <Specimen name="AppShell, ReportBar and SampleBanner" what="What a report screen puts under the site header: the report’s own screens, each a mark and a name, and the line that says this is a sample and which day it describes. The current tab is cobalt at medium weight over a cobalt line; the others are in the text colour and stand on a subtle pill under the pointer. The site header’s links follow the same rule, with the line under the label. The site header, the one main landmark, the skip link and the footer are the root layout’s.">
          <p className="label mb-2">The site header’s links, with one current</p>
          <div className="mb-5 flex justify-end rounded-card border border-border-strong bg-page px-4 py-1.5">
            <SiteLinks links={SITE_LINKS} fixed="/how-it-works" />
          </div>
          <div className="overflow-hidden rounded-card border border-border-strong">
            <ReportBar current="summary" screens={NAV} sticky={false} label="Report (specimen)" />
            <SampleBanner label="About this report (specimen)" concept={r.concept} area={r.area} snapshotDate={r.proof.snapshot_date} disclaimer={r.proof.disclaimer} />
            <div className="bg-page px-4 py-8 text-muted sm:px-6">The screen goes here.</div>
          </div>
          <div className="mt-5 grid items-start gap-5 lg:grid-cols-2">
            {(["loading", "empty", "error"] as const).map((s) => (
              <div key={s} className="min-w-0">
                <p className="label mb-2">{s.charAt(0).toUpperCase() + s.slice(1)}</p>
                <div className="overflow-hidden rounded-card border border-border-strong">
                  <ReportBar status={s} screens={NAV} sticky={false} label={`Report (specimen, ${s})`} />
                  <SampleBanner label={`About this report (specimen, ${s})`} status={s} concept={r.concept} area={r.area} snapshotDate={r.proof.snapshot_date} disclaimer={r.proof.disclaimer} />
                </div>
              </div>
            ))}
            <div className="min-w-0">
              <p className="label mb-2">Long text (made-up words, a layout test)</p>
              <div className="overflow-hidden rounded-card border border-border-strong">
                <ReportBar current="competition" screens={NAV} sticky={false} label="Report (specimen, long text)" />
                <SampleBanner label="About this report (specimen, long text)" concept={LONG_WORD} area={LONG_NAME} snapshotDate={r.proof.snapshot_date} disclaimer={LONG_LINE} />
              </div>
            </div>
          </div>
        </Specimen>

        <Specimen name="VerdictCard" what="The answer first. The question, the verdict in one sentence, then each part of it: do this, or test this first, with the facts it rests on." states={three((s) => <VerdictCard view={s === "empty" ? null : r} status={s} onRetry={retry} />, <VerdictCard view={{ ...r, verdict_sentence: `Yes, if ${LONG_LINE.toLowerCase()}`, verdict_clauses: [{ ...r.verdict_clauses[0], text: LONG_LINE, facts: [{ ...r.verdict_clauses[0].facts[0], meaning: LONG_LINE }] }] }} />)}>
          <VerdictCard view={r} reasonsHref="#reasoncard" />
        </Specimen>

        <Specimen name="ReasonCard" what="One reason, one claim: the headline, the number with its reference point, what it means, and the proof one tap away. A count of shops small enough to draw gets one mark per shop." states={three((s) => <ReasonCard reason={s === "empty" ? null : r.reasons[0]} status={s} onRetry={retry} />, <ReasonCard reason={{ ...r.reasons[0], headline: LONG_NAME, number_phrase: LONG_LINE, meaning: LONG_LINE }} />)}>
          <div className="grid gap-5 lg:grid-cols-3">
            {r.reasons.map((reason) => (
              <ReasonCard key={reason.headline} reason={reason} />
            ))}
          </div>
        </Specimen>

        <Specimen name="RecipeStep" what="A step of the plan, numbered because order matters: what to do, why in one sentence with one number, and how you will know it works. Claude’s own idea is marked." states={three((s) => <RecipeStep number={1} step={s === "empty" ? null : r.recipe[0]} status={s} onRetry={retry} />, <RecipeStep number={12} step={{ ...r.recipe[1], title: LONG_NAME, why: LONG_LINE, how_to_measure: LONG_LINE }} />)}>
          <div className="grid gap-5 lg:grid-cols-2">
            {r.recipe.slice(0, 2).map((step, i) => (
              <RecipeStep key={step.title} step={step} number={i + 1} />
            ))}
          </div>
        </Specimen>

        <Specimen name="PriceTip" what="What to charge, the prices it rests on, what could be off, and what to do. The suggested price is rounded to the nearest 25 cents; the typical price stays exact." states={three((s) => <PriceTip tip={s === "empty" ? null : tip} status={s} onRetry={retry} />, tip ? <PriceTip tip={{ ...tip, sentence: LONG_LINE, caveat: LONG_LINE, to_do: LONG_LINE, rival_prices: tip.rival_prices.map((p, i) => (i === 0 ? { ...p, name: LONG_NAME, note: LONG_LINE } : p)) }} /> : undefined)}>
          <PriceTip tip={tip} />
        </Specimen>

        <Specimen name="StatChip" what="One number with its unit, and a small icon that says what kind of number it is. Unknown reads “Not known”, never zero.">
          <Sheet as="div">
            <ul className="grid gap-3">
              <li className="flex flex-wrap gap-x-6 gap-y-2">
                <StatChip icon={Star} value={rival.stars?.toFixed(1) ?? null} label={`stars from ${rival.reviews?.toLocaleString("en-US")} Google reviews`} />
                <StatChip icon={Tag} value={rival.price} />
                <StatChip icon={MapPin} value={rival.distance_text} />
                <StatChip icon={Clock} value={String(r.features.open_late.shops)} label={`of ${r.features.open_late.shops_checked} shops open past 10 PM`} />
              </li>
              <li className="ruled flex flex-wrap items-center gap-x-6 gap-y-2 pt-3">
                <span className="label">Loading</span> <StatChip icon={Star} value="" status="loading" />
                <span className="label">Empty</span> <StatChip icon={Tag} value={null} />
                <span className="label">Error</span> <StatChip icon={Star} value="" status="error" />
              </li>
              <li className="ruled pt-3">
                <span className="label">Long text (made-up words, a layout test)</span>
                <div className="mt-1"><StatChip icon={Tag} value={LONG_WORD} label={LONG_LINE} /></div>
              </li>
            </ul>
          </Sheet>
        </Specimen>

        <Specimen name="HowSureChip" what="Strong, Fair or Thin, as three bars and a word. Press or point at it for what stands behind the claim: how many reviews or shops, how many shops agree, the likely range, and what a full count can still get wrong.">
          <Sheet as="div">
            <ul className="grid gap-3">
              <li className="flex flex-wrap items-center gap-3">
                <HowSureChip sure={strong} />
                <HowSureChip sure={fair} />
                <HowSureChip sure={who.how_sure} range={who.range?.text} />
                {thin ? <HowSureChip sure={thin} /> : null}
              </li>
              <li className="ruled flex flex-wrap items-center gap-x-6 gap-y-2 pt-3">
                <span className="label">Loading</span> <HowSureChip sure={null} status="loading" />
                <span className="label">Empty</span> <HowSureChip sure={null} />
                <span className="label">Error</span> <HowSureChip sure={null} status="error" />
              </li>
              <li className="ruled pt-3">
                <span className="label">Long text (made-up words, a layout test)</span>
                <div className="mt-1"><HowSureChip sure={{ ...fair, label: LONG_WORD, sentence: LONG_LINE, caveat: LONG_LINE }} range={LONG_LINE} /></div>
              </li>
            </ul>
          </Sheet>
        </Specimen>

        <Specimen name="StatusBadge" what="A rival’s recent reviews, with the odds that a dip is a fluke. Only an unusual dip raises an alert; a possible dip stays on the shop’s card.">
          <Sheet as="div">
            <ul className="grid gap-4 md:grid-cols-2">
              <li><StatusBadge value="steady" label="Steady" flukeLine={r.rivals.find((x) => x.status === "steady")?.fluke?.sentence} /></li>
              <li><StatusBadge value={rival.status} label={rival.status_label} flukeLine={rival.fluke?.sentence} /></li>
              <li><StatusBadge value={dipped.status} label={dipped.status_label} flukeLine={dipped.fluke?.sentence} /></li>
              <li><StatusBadge value="quiet" label="Quiet" flukeLine={quiet?.status_plain} /></li>
            </ul>
            <ul className="ruled mt-4 grid gap-3 pt-3">
              <li className="flex flex-wrap items-center gap-x-6 gap-y-2">
                <span className="label">Loading</span> <StatusBadge value={null} label={null} status="loading" />
                <span className="label">Empty</span> <StatusBadge value={null} label={null} />
                <span className="label">Error</span> <StatusBadge value={null} label={null} status="error" />
              </li>
              <li>
                <span className="label">Long text (made-up words, a layout test)</span>
                <div className="mt-1"><StatusBadge value="possible_dip" label={LONG_WORD} flukeLine={LONG_LINE} /></div>
              </li>
            </ul>
          </Sheet>
        </Specimen>

        <Specimen name="RivalCard" what="A rival, fairly told: public figures first, what people love before what they complain about, its recent reviews, up to three short excerpts. A shop we only listed says so." states={three((s) => <RivalCard rival={s === "empty" ? null : rival} status={s} onRetry={retry} />, <RivalCard rival={longRival} groupLabel={LONG_LINE} />)}>
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <RivalCard rival={rival} recentDays={r.recent_days} groupLabel={r.rival_groups.find((g) => g.group === rival.group)?.label} />
            <div className="grid gap-5">
              <RivalCard rival={dipped} recentDays={r.recent_days} groupLabel={r.rival_groups.find((g) => g.group === dipped.group)?.label} />
              {mapOnly[0] ? <RivalCard rival={mapOnly[0]} groupLabel={r.rival_groups.find((g) => g.group === mapOnly[0].group)?.label} /> : null}
            </div>
          </div>
        </Specimen>

        <Specimen name="RivalGroup" what="Shops grouped by how popular and how well rated, with what puts a shop in the group." states={three((s) => <RivalGroup group={s === "empty" ? { ...group, count: 0 } : group} status={s === "empty" ? "ready" : s} onRetry={retry} />, <RivalGroup group={{ ...group, label: LONG_NAME, meaning: LONG_LINE }}><RivalCard rival={mapOnly[0] ?? rival} /></RivalGroup>)}>
          <RivalGroup group={group}>
            {inGroup.map((x) => (
              <RivalCard key={x.id} rival={x} />
            ))}
          </RivalGroup>
        </Specimen>

        <Specimen name="MoreShopsList" what="The shops we listed but did not read, and the ones just outside the area, as compact rows: name, rating, distance, a map link." states={three((s) => <MoreShopsList title="On the map only" shops={s === "empty" ? [] : mapOnly} status={s} onRetry={retry} />, <MoreShopsList title={LONG_NAME} note={LONG_LINE} shops={[{ ...mapOnly[0], name: LONG_NAME, distance_text: LONG_WORD }, { ...mapOnly[1], stars: null, reviews: null, distance_text: null, links: [] }]} />)}>
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <MoreShopsList title="On the map only" note="We listed these shops and did not read their reviews." shops={mapOnly.slice(0, 6)} />
            <MoreShopsList title="Just outside the area" note="Listed by the search, past the neighborhood’s edge. They take no part in the numbers." shops={r.also_nearby} />
          </div>
        </Specimen>

        <Specimen name="QuoteCard" what="A short excerpt from a public review, with the shop, the source and the month, and whether it is praise, a complaint or a wish. Only excerpts already in the report appear." states={three((s) => <QuoteCard excerpt={s === "empty" ? null : excerpt} status={s} onRetry={retry} />, excerpt ? <QuoteCard excerpt={{ ...excerpt, text: `${LONG_LINE} ${LONG_WORD}`, rival: LONG_NAME }} /> : undefined)}>
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <QuoteCard excerpt={excerpt} />
            <Sheet as="div" className="grid gap-5">
              {rival.excerpts.slice(1).map((e) => (
                <QuoteCard key={e.text} excerpt={e} variant="inline" />
              ))}
              {r.customers.wishes[0]?.excerpt ? <QuoteCard excerpt={r.customers.wishes[0].excerpt} variant="inline" /> : null}
            </Sheet>
          </div>
        </Specimen>

        <Specimen name="ProofDrawer and SourceList" what="“Why we say this”: where the claim comes from, how sure we are, the counts (raw totals marked as raw), an excerpt when there is one, and links with the day each was fetched. It opens in place.">
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <Sheet as="div">
              <p className="font-medium">{r.reasons[0].headline}</p>
              <ProofDrawer proof={r.reasons[0].proof} defaultOpen className="mt-3" />
            </Sheet>
            <Sheet as="div">
              <p className="label">SourceList, with fetched dates</p>
              <SourceList sources={[...r.busy_hours.sources, ...r.new_arrivals.sources, ...(r.area_drawn.source ? [{ name: r.area_drawn.source.title, url: r.area_drawn.source.url, fetched_at: r.area_drawn.source_date }] : [])]} className="mt-2" />
            </Sheet>
            {(["loading", "empty", "error"] as const).map((s) => (
              <Sheet as="div" key={s}>
                <p className="label">{s.charAt(0).toUpperCase() + s.slice(1)}</p>
                <ProofDrawer proof={s === "empty" ? null : r.reasons[0].proof} status={s} onRetry={retry} defaultOpen className="mt-2" />
                <SourceList sources={[]} status={s} onRetry={retry} className="mt-3" />
              </Sheet>
            ))}
            <Sheet as="div">
              <p className="label">Long text (made-up words, a layout test)</p>
              <ProofDrawer defaultOpen label={LONG_LINE} proof={{ ...r.reasons[0].proof, summary: LONG_LINE, counts: [{ ...r.reasons[0].proof.counts[0], text: LONG_LINE }], sources: [{ title: `${LONG_NAME} ${LONG_WORD}`, url: r.reasons[0].proof.sources[0]?.url ?? "#proofdrawer-and-sourcelist" }] }} className="mt-2" />
            </Sheet>
          </div>
        </Specimen>

        <Specimen name="ProgressStory" what="“Building your report”: the steps in the owner’s words, with a count. Finished steps are checked, the current one is marked, the rest wait. When all are done, one button opens the report." states={three((s) => <ProgressStory steps={s === "empty" ? [] : BUILD_STEPS} current={1} status={s} onRetry={retry} />, <ProgressStory title={LONG_NAME} steps={[LONG_LINE, LONG_WORD, BUILD_STEPS[0]]} current={1} />)}>
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <ProgressStory steps={BUILD_STEPS} current={2} />
            <ProgressStory title="Your report is ready" steps={BUILD_STEPS} current={BUILD_STEPS.length} doneHref="#verdictcard" />
          </div>
        </Specimen>

        <Specimen name="EmptyState and ErrorState" what="Empty says what will appear and how to get it. An error says what went wrong, that nothing was lost, and offers one way forward.">
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <EmptyState title="No report yet">Type a business idea and a neighborhood to start one.</EmptyState>
            <ErrorState title="We could not reach Google Maps." onRetry={retry}>
              Nothing was lost. Check your connection, then try again.
            </ErrorState>
            <EmptyState title={LONG_NAME}>{LONG_LINE} {LONG_WORD}</EmptyState>
            <ErrorState title={LONG_NAME} onRetry={retry}>{LONG_LINE}</ErrorState>
          </div>
        </Specimen>
      </Family>

      {/* ------------------------------------------------------------ Market */}
      <Family id="market" title="Market" lead="Where the shops are, what they charge, when they are busy and who is new." index={["MapPanel", "PriceBars", "BusyHoursStrip", "NewArrivals"]}>
        <Specimen name="MapPanel" what="MapLibre GL on free OpenStreetMap-based tiles, no token. It draws the neighborhood outline the report uses as its area and every listed shop. If the street map cannot load, the same outline and points are drawn plainly." states={three((s) => <MapPanel label={mapLabel} points={s === "empty" ? [] : points} outline={s === "empty" ? null : r.area_drawn.outline} status={s} onRetry={retry} heightClass="h-56" />)}>
          <Sheet as="div">
            <MapPanel label={mapLabel} points={points} outline={r.area_drawn.outline} />
            <MapLegend groups={r.rival_groups} nearby outline />
            <p className="mt-2 text-small text-muted">{r.area_drawn.sentence}</p>
          </Sheet>
        </Specimen>

        <Specimen name="PriceBars" what="Each shop’s posted price for the same drink at a regular size, your suggested price in cobalt, and a line at the typical price. A delivery-app price is hatched; another size or drink is dashed and left out." states={three((s) => <Sheet as="div"><PriceBars tip={s === "empty" ? null : tip} status={s} onRetry={retry} /></Sheet>, tip ? <Sheet as="div"><PriceBars tip={{ ...tip, item: LONG_WORD, rival_prices: tip.rival_prices.map((p, i) => (i === 0 ? { ...p, name: LONG_NAME, note: LONG_LINE } : p)) }} /></Sheet> : undefined)}>
          <Sheet as="div">
            <PriceBars tip={tip} />
          </Sheet>
        </Specimen>

        <Specimen name="BusyHoursStrip" what="Hour by weekday, relative to each shop’s own peak, never visitor counts. A darker cell is a busier hour; a dotted cell rests on fewer than three shops. Point at a cell and it reads out in words, with how many shops are open." states={three((s) => <BusyHoursStrip busy={s === "empty" ? { ...r.busy_hours, available: false } : r.busy_hours} status={s === "empty" ? "ready" : s} onRetry={retry} />, <BusyHoursStrip busy={{ ...r.busy_hours, summary: LONG_LINE, late_sentence: LONG_LINE, late_shops: r.busy_hours.late_shops.slice(0, 1).map((x) => ({ ...x, shop: LONG_NAME })) }} />)}>
          <BusyHoursStrip busy={r.busy_hours} />
        </Specimen>

        <Specimen name="NewArrivals" what="New drink-shop licenses in the area’s ZIP codes, from public records: trade names only, with whether our map search listed each one." states={three((s) => <NewArrivals arrivals={s === "empty" ? { ...r.new_arrivals, arrivals: [] } : r.new_arrivals} status={s === "empty" ? "ready" : s} onRetry={retry} />, <NewArrivals arrivals={{ ...r.new_arrivals, summary: LONG_LINE, arrivals: [{ ...r.new_arrivals.arrivals[0], name: LONG_NAME, address: LONG_WORD, status_text: LONG_LINE }] }} />)}>
          <NewArrivals arrivals={r.new_arrivals} />
        </Specimen>
      </Family>

      {/* ------------------------------------------------------------ Customers and plan */}
      <Family id="plan" title="Customers and plan" lead="What costs stars, the hunches behind the plan, the money check, and what to do this week." index={["StarsAtStake", "StakesGroups", "HunchCard", "MoneyCheck", "CalendarStrip", "CaptionCard and InStoreSign", "CostReceipt"]}>
        <Specimen name="StarsAtStake" what="For each topic, how many fewer stars a complaint goes with: a bar for the estimate and a bracket for its likely range. A hatched bar has a range that reaches zero." states={three((s) => <StarsAtStake stakes={s === "empty" ? { ...r.stars_at_stake, groups: r.stars_at_stake.groups.map((g) => ({ ...g, topics: [] })) } : r.stars_at_stake} status={s === "empty" ? "ready" : s} onRetry={retry} />, <StarsAtStake stakes={{ ...r.stars_at_stake, summary: LONG_LINE, groups: r.stars_at_stake.groups.map((g, i) => ({ ...g, topics: i === 0 ? g.topics.map((t) => ({ ...t, topic: LONG_NAME, sentence: LONG_LINE })) : [] })) }} />)}>
          <StarsAtStake stakes={r.stars_at_stake} />
        </Specimen>

        <Specimen name="StakesGroups" what="Win here, Must match and Low stakes, each with what puts a topic in it, plus the topics we cannot estimate and the gaps in what shops offer." states={three((s) => <StakesGroups stakes={s === "empty" ? null : r.stars_at_stake} status={s} onRetry={retry} />, <StakesGroups stakes={{ ...r.stars_at_stake, not_enough_sentence: LONG_LINE, supply_gaps: [], groups: r.stars_at_stake.groups.map((g, i) => ({ ...g, meaning: LONG_LINE, topics: i === 1 ? g.topics.map((t) => ({ ...t, topic: LONG_WORD, sentence: LONG_LINE, gap_sentence: LONG_LINE })) : [] })) }} />)}>
          <StakesGroups stakes={r.stars_at_stake} />
        </Specimen>

        <Specimen name="HunchCard" what="A belief the plan leans on: what Claude thought, the checks Python ran with the facts they returned, and the ruling: holds, mixed or does not hold." states={three((s) => <HunchCard hunch={s === "empty" ? null : r.hunches[0]} status={s} onRetry={retry} />, <HunchCard hunch={{ ...r.hunches[0], hunch: LONG_LINE, ruling: LONG_LINE, why_it_matters: LONG_LINE, if_fails: LONG_LINE, verdict_label: LONG_WORD }} />)}>
          <div className="grid items-start gap-5 lg:grid-cols-2">
            {[r.hunches.find((h) => h.verdict === "holds"), r.hunches.find((h) => h.verdict === "mixed"), r.hunches.find((h) => h.verdict === "doesnt_hold")]
              .filter((h): h is NonNullable<typeof h> => Boolean(h))
              .map((h) => (
                <HunchCard key={h.id} hunch={h} />
              ))}
          </div>
        </Specimen>

        <Specimen name="MoneyCheck" what="What one drink leaves and how many drinks cover the costs. Change any number: each says where its default comes from. Rent is your number and starts empty. Every result is computed by web/lib/money.ts. It is a bar to clear, not a forecast." states={three((s) => <MoneyCheck check={s === "empty" ? { ...r.money_check, available: false } : r.money_check} status={s === "empty" ? "ready" : s} onRetry={retry} />, <MoneyCheck check={{ ...r.money_check, line: LONG_LINE, inputs: r.money_check.inputs.slice(0, 3).map((i, n) => (n === 0 ? { ...i, label: LONG_NAME, note: LONG_LINE } : i)), outputs: r.money_check.outputs.slice(0, 2).map((o) => ({ ...o, label: LONG_LINE })), notes: [LONG_LINE] }} />)}>
          <MoneyCheck check={r.money_check} />
        </Specimen>

        <Specimen name="CalendarStrip" what="Dated events near the shop from public calendars, each saying whether it likely helps or hurts sales, in words and with an arrow." states={three((s) => <CalendarStrip items={s === "empty" ? [] : r.this_week.calendar} status={s} onRetry={retry} />, <CalendarStrip rangeLabel={LONG_LINE} items={[{ ...r.this_week.calendar[0], date: LONG_WORD, what: LONG_LINE, source: { ...r.this_week.calendar[0].source, title: LONG_NAME } }]} />)}>
          <CalendarStrip items={r.this_week.calendar} rangeLabel={r.this_week.calendar_range ?? undefined} days={r.this_week.calendar_days} />
        </Specimen>

        <Specimen name="CaptionCard and InStoreSign" what="Copy the owner can post as it is, and the sign for the counter, each with a copy button that says when it worked. Neither ever names a rival.">
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <CaptionCard caption={r.this_week.captions[0]} />
            <InStoreSign text={r.this_week.captions[0].sign} />
            {(["loading", "empty", "error"] as const).map((s) => (
              <div key={s} className="grid gap-3">
                <p className="label">{s.charAt(0).toUpperCase() + s.slice(1)}</p>
                <CaptionCard caption={s === "empty" ? null : r.this_week.captions[0]} status={s} onRetry={retry} />
                <InStoreSign text={s === "empty" ? null : r.this_week.captions[0].sign} status={s} onRetry={retry} />
              </div>
            ))}
            <div className="grid gap-3">
              <p className="label">Long text (made-up words, a layout test)</p>
              <CaptionCard caption={{ title: LONG_NAME, caption: `${LONG_LINE} ${LONG_WORD}`, sign: LONG_LINE, when: LONG_LINE }} />
              <InStoreSign text={`${LONG_WORD} ${LONG_LINE}`} />
            </div>
          </div>
        </Specimen>

        <Specimen name="CostReceipt" what="What a run like this would cost at API list prices, step by step. Always labeled an estimate per run, never money spent." states={three((s) => <CostReceipt receipt={s === "empty" ? { ...r.how_it_works.cost, available: false } : r.how_it_works.cost} status={s === "empty" ? "ready" : s} onRetry={retry} />, <CostReceipt receipt={{ ...r.how_it_works.cost, note: LONG_LINE, lines: r.how_it_works.cost.lines.slice(0, 2).map((l) => ({ ...l, step: LONG_NAME, model: LONG_WORD })) }} />)}>
          <CostReceipt receipt={r.how_it_works.cost} />
        </Specimen>
      </Family>

      {/* ------------------------------------------------------------ Where to open */}
      <Family id="where" title="Where to open" lead="Neighborhoods compared for one idea. The sliders, the map, the cards and the table share one ranking: move a slider and they all follow." index={["BestFit", "WeightSliders", "NeighborhoodMap", "CompareTable", "RankStability"]}>
        <Specimen name="BestFit" what="The best fit is picked in code: the highest-ranked neighborhood with Fair or better evidence. A neighborhood that rests on a handful of shops can rank above it, and the line says so." states={three((s) => <BestFit view={s === "empty" ? null : where} status={s} onRetry={retry} />, <BestFit view={{ ...where, question: LONG_LINE, limit: LONG_LINE, best_fit: where.best_fit ? { ...where.best_fit, name: LONG_NAME, why: LONG_LINE } : null }} />)}>
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <BestFit view={where} />
            <div>
              <p className="label mb-2">When no ranked neighborhood has enough shops</p>
              <BestFit view={{ ...where, best_fit: null, no_best_fit: "No ranked neighborhood has enough shops for a firm pick, so there is no best fit yet. The scan needs more shops." }} />
            </div>
          </div>
        </Specimen>

        <Specimen name="WeightSliders" what="People, Competition and Room to stand out. Moving one re-ranks the neighborhoods with web/lib/rank.ts, the twin of the engine’s ranking." states={three((s) => <WeightSliders groups={s === "empty" ? [] : where.groups} weights={weights} onChange={setWeights} status={s} onRetry={retry} />, <WeightSliders groups={where.groups.slice(0, 1).map((g) => ({ ...g, label: LONG_NAME, measures: g.measures.map((m) => ({ ...m, label: LONG_LINE })) }))} weights={weights} onChange={setWeights} />)}>
          <WeightSliders groups={where.groups} weights={weights} onChange={setWeights} onReset={() => setWeights({ ...DEFAULT_WEIGHTS })} />
        </Specimen>

        <Specimen name="NeighborhoodMap" what="The MapPanel with neighborhood shapes shaded by score: darker is higher. A neighborhood without enough data is hatched. The one you pick is outlined in cobalt." states={three((s) => <NeighborhoodMap neighborhoods={s === "empty" ? [] : where.neighborhoods} ranking={ranking} concept={where.concept} status={s} onRetry={retry} />)}>
          <NeighborhoodMap neighborhoods={where.neighborhoods} ranking={ranking} selected={picked} onSelect={(n) => setPicked((p) => (p === n ? null : n))} concept={where.concept} />
        </Specimen>

        <Specimen name="CompareTable" what="One row per neighborhood, every column sortable, in plain words. Shares show raw counts. Unknown values sink to the bottom of any sort and read “Not known”." states={three((s) => <CompareTable neighborhoods={s === "empty" ? [] : where.neighborhoods} ranking={ranking} status={s} onRetry={retry} />, <CompareTable note={LONG_LINE} ranking={ranking} neighborhoods={where.neighborhoods.slice(0, 2).map((n, i) => (i === 0 ? { ...n, name: LONG_NAME, polygon_label: LONG_WORD } : n))} />)}>
          <CompareTable neighborhoods={where.neighborhoods} ranking={ranking} selected={picked} onSelect={(n) => setPicked((p) => (p === n ? null : n))} note={`${where.share_shrink.note} ${where.stability_note}`} columnNotes={where.measure_notes} />
        </Specimen>

        <Specimen name="RankStability" what="How much a place in the ranking depends on the weights, as ten marks and a sentence.">
          <Sheet as="div">
            <ul>
              {where.neighborhoods.filter((n) => n.stability).map((n) => (
                <li key={n.name} className="ruled grid gap-x-6 gap-y-1 py-2.5 sm:grid-cols-[16rem_1fr]">
                  <span className="[overflow-wrap:anywhere]">{n.name}</span>
                  <RankStability stability={n.stability} />
                </li>
              ))}
              <li className="ruled flex flex-wrap items-center gap-x-6 gap-y-2 py-3">
                <span className="label">Loading</span> <RankStability stability={null} status="loading" />
                <span className="label">Empty</span> <RankStability stability={null} />
                <span className="label">Error</span> <RankStability stability={null} status="error" />
              </li>
              {ranked?.stability ? (
                <li className="ruled py-3">
                  <span className="label">Long text (made-up words, a layout test)</span>
                  <div className="mt-1"><RankStability stability={{ ...ranked.stability, text: LONG_LINE }} /></div>
                </li>
              ) : null}
            </ul>
          </Sheet>
        </Specimen>
      </Family>

      {/* ------------------------------------------------------------ Screen pieces */}
      <Family
        id="screens"
        title="Screen pieces"
        lead="What the nine screens add to the library: the page head, ruled rows that lie on the paper, and the pieces of Home, Customers, Plan, This week, Where to open and How it works."
        index={["PageHead and Section", "ShowMore", "WatchOutList", "StepList", "MoneyHeadline", "TopLoves", "LovesAndWishes", "WhoComes", "PlanBoard", "IdeaCard", "ForMarketers", "AlertList", "RankedCards", "Pipeline", "HowSureGuide", "MethodNotes", "HomeStart", "BuildReplay"]}
      >
        <Specimen name="PageHead and Section" what="The top of a screen: its question as the one first-level heading, and a line that says what the screen holds. A section is a second-level heading with room above it. Neither has data states.">
          <div className="rounded-card border border-border-strong p-6">
            <PageHead headingAs="p" title={r.question} lead={r.confidence_reason} />
            <Section id="specimen-section" title="A section of the screen" lead="A line under the heading says what follows." className="mt-0 sm:mt-0">
              <p className="text-muted">The section’s sheets and rows go here.</p>
            </Section>
          </div>
          <div className="mt-5 rounded-card border border-border-strong p-6">
            <p className="label mb-2">Long text (made-up words, a layout test)</p>
            <PageHead headingAs="p" title={LONG_LINE} lead={LONG_LINE} />
          </div>
        </Specimen>

        <Specimen name="ShowMore" what="The rest of a list, opened in place. A screen shows a handful of cards and keeps the others here. When it opens, focus moves to what appeared.">
          <ShowMore more="Show the other 2 reasons" less="Show fewer reasons" className="grid gap-5 lg:grid-cols-2">
            {r.reasons.slice(1).map((x) => (
              <ReasonCard key={x.headline} reason={x} />
            ))}
          </ShowMore>
        </Specimen>

        <Specimen name="WatchOutList" what="What could go wrong, as ruled rows on the paper: a headline, one plain sentence, how sure we are, and the proof." states={three((s) => <WatchOutList items={s === "empty" ? [] : r.watch_outs} status={s} onRetry={retry} />, <WatchOutList items={[{ ...r.watch_outs[0], headline: LONG_NAME, sentence: LONG_LINE }]} />)}>
          <WatchOutList items={r.watch_outs} />
        </Specimen>

        <Specimen name="StepList" what="Steps of the plan as ruled rows on the paper. The numbering can start anywhere, so a part of the plan keeps the whole plan’s numbers." states={three((s) => <StepList steps={s === "empty" ? [] : r.recipe.slice(0, 1)} status={s} onRetry={retry} />, <StepList showTiming steps={[{ ...r.recipe[1], title: LONG_NAME, why: LONG_LINE, how_to_measure: LONG_LINE }]} />)}>
          <StepList steps={r.recipe.filter((x) => x.timing === "do_first")} />
        </Specimen>

        <Specimen name="MoneyHeadline" what="Drinks a day to cover the costs at the suggested price. Rent is your number and starts empty; until it is filled the card shows what the staff alone takes. Computed only by money.ts. A bar to clear, not a forecast." states={three((s) => <MoneyHeadline check={s === "empty" ? null : r.money_check} status={s} onRetry={retry} />)}>
          <div className="max-w-md">
            <MoneyHeadline check={r.money_check} detailHref="#moneycheck" />
          </div>
        </Specimen>

        <Specimen name="TopLoves" what="What people love, short: the top three lines, one sentence each, with how sure we are and the proof. It opens Customers, before anything that costs stars." states={three((s) => <TopLoves customers={s === "empty" ? null : r.customers} status={s} onRetry={retry} />, <TopLoves customers={{ ...r.customers, loves: r.customers.loves.slice(0, 2).map((l) => ({ ...l, sentence: LONG_LINE })) }} />)}>
          <TopLoves customers={r.customers} />
        </Specimen>

        <Specimen name="LovesAndWishes" what="What people love, then what they wish for. A wish only one review asks for waits in a drawer, because one review is not a pattern." states={three((s) => <LovesAndWishes customers={s === "empty" ? null : r.customers} status={s} onRetry={retry} />, <LovesAndWishes stacked customers={{ ...r.customers, loves: [{ ...r.customers.loves[0], sentence: LONG_LINE }], wishes: r.customers.wishes.slice(0, 1).map((w) => ({ ...w, wish: LONG_NAME })) }} />)}>
          <LovesAndWishes customers={r.customers} singleWishes={r.proof.single_review_wishes} />
        </Specimen>

        <Specimen name="WhoComes" what="Of every 100 reviews at a typical shop, how many name each group. The bar repeats the sentence; the sentence carries the number." states={three((s) => <WhoComes customers={s === "empty" ? { ...r.customers, who_comes: [] } : r.customers} status={s} onRetry={retry} />, <WhoComes customers={{ ...r.customers, who_comes: [{ ...r.customers.who_comes[0], sentence: LONG_LINE }] }} />)}>
          <div className="max-w-md">
            <WhoComes customers={r.customers} />
          </div>
        </Specimen>

        <Specimen name="PlanBoard" what="The plan as one sheet: Do first, Next and Later side by side on a wide screen. Numbers run through the whole plan. A stage with no step is said in a line, not given a column." states={three((s) => <PlanBoard steps={s === "empty" ? [] : r.recipe} status={s} onRetry={retry} />, <PlanBoard steps={[{ ...r.recipe[0], title: LONG_NAME, why: LONG_LINE, timing: "later" }]} />)}>
          <PlanBoard steps={r.recipe} />
        </Specimen>

        <Specimen name="IdeaCard" what="Claude’s own idea beside the hunch it rests on: the step, then the belief, its ruling and what changes if it fails." states={three((s) => <IdeaCard step={s === "empty" ? null : idea} hunch={ideaHunch} status={s} onRetry={retry} />, <IdeaCard step={idea ? { ...idea, title: LONG_NAME, why: LONG_LINE } : null} hunch={null} />)}>
          <IdeaCard step={idea} hunch={ideaHunch} />
        </Specimen>

        <Specimen name="ForMarketers" what="The same plan in marketing terms, for readers who want them. The only place those terms appear. On the Plan screen it sits behind a disclosure." states={three((s) => <Sheet as="div"><ForMarketers block={s === "empty" ? null : r.for_marketers} status={s} onRetry={retry} /></Sheet>)}>
          <Sheet as="div">
            <ForMarketers block={r.for_marketers} />
          </Sheet>
        </Specimen>

        <Specimen name="AlertList" what="A shop whose recent reviews dipped further than chance explains, with the odds. Only an unusual dip raises an alert." states={three((s) => <AlertList alerts={[]} status={s === "empty" ? "ready" : s} onRetry={retry} note={dipNote} />, <AlertList alerts={r.this_week.alerts.slice(0, 1).map((a) => ({ ...a, rival: LONG_NAME, sentence: LONG_LINE }))} note={LONG_LINE} />)}>
          <div className="max-w-md">
            <AlertList alerts={r.this_week.alerts} note={dipNote} />
          </div>
        </Specimen>

        <Specimen name="RankedCards" what="The ranking as cards, two to a row from a laptop up and one to a row on a phone: rank, three group bars against the average, how sure we are, the take and how steady the place is. Unranked neighborhoods stay in one quieter list, each with the reason." states={three((s) => <RankedCards neighborhoods={s === "empty" ? [] : where.neighborhoods} ranking={ranking} groups={where.groups} status={s} onRetry={retry} />, <RankedCards neighborhoods={where.neighborhoods.slice(0, 2).map((n) => ({ ...n, name: `${n.name}/${LONG_NAME}`, take: LONG_LINE }))} ranking={ranking.slice(0, 1).map((x) => ({ ...x, name: `${x.name}/${LONG_NAME}` }))} groups={where.groups} />)}>
          <RankedCards neighborhoods={where.neighborhoods} ranking={ranking} groups={where.groups} selected={picked} bestFit={where.best_fit?.name ?? null} onSelect={(n) => setPicked((p) => (p === n ? null : n))} reportHref={() => "#verdictcard"} />
        </Specimen>

        <Specimen name="Pipeline" what="How a report is made, as a line of steps. The words of each step come from the report; the tag says whether code or Claude does it." states={three((s) => <Pipeline steps={s === "empty" ? [] : r.how_it_works.steps} status={s} onRetry={retry} />, <Pipeline steps={[LONG_LINE, `Claude ${LONG_LINE}`]} sourcesLabel={LONG_NAME} />)}>
          <Pipeline steps={r.how_it_works.steps} />
        </Specimen>

        <Specimen name="HowSureGuide" what="The three evidence levels and the four statuses, each beside the report’s own rules for it." states={three((s) => <HowSureGuide sections={s === "empty" ? [] : r.proof.method_sections} status={s} onRetry={retry} />)}>
          <HowSureGuide sections={r.proof.method_sections} />
        </Specimen>

        <Specimen name="MethodNotes" what="Every other method note, grouped by subject. The notes are the report’s own." states={three((s) => <MethodNotes sections={s === "empty" ? [] : r.proof.method_sections} status={s} onRetry={retry} />, <MethodNotes sections={[{ id: "long", title: LONG_NAME, notes: [LONG_LINE, LONG_WORD] }]} />)}>
          <MethodNotes sections={r.proof.method_sections.slice(0, 2)} skip={[]} />
        </Specimen>

        <Specimen name="KeysDialog" what="A live run’s keys: the visitor’s own Anthropic, Tavily and SerpApi keys, what the run uses on their accounts (from the search plan and the sample’s receipt), Test keys with the free checks, and Forget my keys. Keys stay in this tab only. It has no data states: without the cost note it says the run spends on the visitor’s accounts.">
          <KeysSpecimen costs={costs} concept={r.concept} area={r.area} hoods={where.neighborhoods.map((n) => n.asked_as ?? n.name)} />
        </Specimen>

        <Specimen name="BetaTag and BetaLine" what="Live runs are new: every button that starts one, and the keys dialog, carry the Beta tag. The line says where to report a problem (the repo’s GitHub issues). A word in a hairline frame, no colour of its own.">
          <div className="grid gap-3">
            <p className="flex flex-wrap items-center gap-3">
              Run a live report <BetaTag />
            </p>
            <BetaLine />
          </div>
        </Specimen>

        <Specimen name="LiveStart" what="The button that opens the keys dialog for one run, with the Beta tag. On a site with no live server (as here, unless NEXT_PUBLIC_API_URL is set), or with NEXT_PUBLIC_LIVE off, it says so in place and points to the sample.">
          <div className="flex flex-wrap items-start gap-8">
            <LiveStart job={{ kind: "report", concept: r.concept, area: r.area }} costs={costs} sampleHref="#verdictcard" label="Run a live report" />
            <LiveStart job={{ kind: "report", concept: r.concept, area: "Capitol Hill" }} costs={costs} sampleHref="#verdictcard" look="link" label="Run a full report here" />
          </div>
        </Specimen>

        <Specimen name="FriendlyFailure" what="What went wrong in a live run, in the server’s own sentence, with See the sample instead first. A refused key also offers Check your keys; anything else, Try again. Never a stack trace.">
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <Sheet as="div">
              <FriendlyFailure failure={{ code: "rate_limited", service: "SerpApi", message: "This report needs about 45 searches; your SerpApi account has 31 left this hour." }} sampleHref="#verdictcard" onKeys={retry} />
            </Sheet>
            <Sheet as="div">
              <FriendlyFailure failure={{ code: "no_shops", message: `We found no ${r.concept} shops in Pioneer Square. Try another neighborhood, or a broader idea.` }} sampleHref="#verdictcard" onRetry={retry} />
            </Sheet>
            <Sheet as="div">
              <FriendlyFailure failure={{ code: "timeout", message: "The run took longer than 20 minutes and was stopped. Nothing was saved." }} sampleHref="#verdictcard" onRetry={retry} />
            </Sheet>
            <Sheet as="div">
              <FriendlyFailure failure={{ code: "unknown", message: LONG_LINE }} sampleHref="#verdictcard" />
            </Sheet>
          </div>
        </Specimen>

        <Specimen name="ProgressStory, live" what="A live run as it streams: when the server was asleep its first step is waking it; a scan has its own five steps.">
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <ProgressStory steps={[WAKING_STEP, ...BUILD_STEPS]} current={0} />
            <ProgressStory title="Scanning the neighborhoods" steps={WHERE_STEPS} current={3} />
          </div>
        </Specimen>

        <Specimen name="HomeStart" what="Where a visit starts: what you will sell and where, with examples one tap away, and Run a live report, which opens the keys dialog, or says in place that this site has no live server. It has no data states.">
          <Sheet as="div">
            <HomeStart sample={{ concept: r.concept, area: r.area }} concepts={[r.concept, "ramen", "coffee"]} areas={[r.area, "Capitol Hill", "Ballard"]} costs={costs} sampleHref="#" />
          </Sheet>
        </Specimen>

        <Specimen name="BuildReplay" what="Building your report, replayed: the sample’s steps tick by in about six seconds, then the report opens. The way past it is there from the first second.">
          <div className="max-w-xl">
            <BuildReplay reportHref="#verdictcard" />
          </div>
        </Specimen>
      </Family>

      <p role="status" aria-live="polite" className={note ? "fixed inset-x-4 bottom-4 z-50 mx-auto w-fit max-w-[calc(100vw-2rem)] rounded-card border border-border-strong bg-page px-4 py-3 shadow-overlay" : "sr-only"}>
        {note}
      </p>
    </div>
  );
}

// in the gallery the menu points at this page's own sections, so every link lands
const SITE_LINKS = [
  { id: "home", label: "Home", href: "#tokens", under: "/" },
  { id: "how", label: "How it works", href: "#core", under: "/how-it-works" },
  { id: "sample", label: "Sample report", href: "#core", under: "/report" },
  { id: "github", label: "GitHub", href: REPO_URL, under: REPO_URL, outside: true },
] as const;

const NAV = [
  { id: "summary", label: "Summary", href: "#core" },
  { id: "competition", label: "Competition", href: "#market" },
  { id: "customers", label: "Customers", href: "#plan" },
  { id: "plan", label: "Plan", href: "#plan" },
  { id: "where", label: "Where to open", href: "#where" },
  { id: "this-week", label: "This week", href: "#plan" },
  { id: "how", label: "How it works", href: "#tokens" },
] as const;
