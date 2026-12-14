// Where to open: neighborhoods compared for one idea. The best fit first; the sliders beside the map they
// recolor; the ranked cards; then every number behind "See all the numbers".
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { defaultSlug, getWhere, reportSlugs, whereConcepts } from "@/lib/samples";
import { AppShell, Band, PageHead, reportScreens, SampleBanner, Section } from "@/components/core/app-shell";
import { Disclosure, SourceList } from "@/components/core/proof-drawer";
import { BestFit } from "@/components/where/best-fit";
import { WhereBoard } from "@/components/where/where-board";


export async function generateStaticParams() {
  return (await whereConcepts()).map((concept) => ({ concept }));
}

async function load(concept: string) {
  const view = await getWhere(concept);
  if (!view) notFound();
  const slugs = await reportSlugs();
  // the report the menu points at: the one this scan links to, else the first shipped report
  const linked = view.neighborhoods.map((n) => n.full_report_slug).find((s): s is string => Boolean(s && slugs.includes(s)));
  return { view, slug: linked ?? (await defaultSlug()), slugs };
}

export async function generateMetadata({ params }: PageProps<"/where/[concept]">): Promise<Metadata> {
  const { view } = await load((await params).concept);
  return { title: `Where to open · ${view.concept} · Block Scout`, description: view.question };
}

export default async function Where({ params }: PageProps<"/where/[concept]">) {
  const { concept } = await params;
  const { view, slug, slugs } = await load(concept);
  const n = view.neighborhoods.length;
  // only a report that is shipped gets a link; the engine names the slug, the loader says whether it exists
  const hoods = view.neighborhoods.map((h) => (h.full_report_slug && slugs.includes(h.full_report_slug) ? h : { ...h, full_report_slug: null }));
  return (
    <AppShell
      screens={slug ? reportScreens(slug, concept) : [{ id: "where", label: "Where to open", href: `/where/${concept}` }, { id: "how", label: "How it works", href: "/how-it-works" }]}
      current="where"
      banner={<SampleBanner concept={view.concept} area="Seattle" title={`A sample scan: ${view.concept} across ${n} Seattle neighborhoods`} snapshotDate={view.as_of} disclaimer={view.note} />}
    >
      <Band>
      <PageHead
        quiet
        title={view.question}
        lead={`${view.ranked} of ${n} neighborhoods have enough rated shops to rank. The others are listed with the reason.`}
      />
      <BestFit view={view} showQuestion={false} />
      </Band>
      <Section id="compare" title="How do the neighborhoods compare?" lead="Set what matters to you. The map and the ranking follow.">
        <WhereBoard view={{ ...view, neighborhoods: hoods }} reportBase="/report" />
      </Section>
      <Band>
      <div className="border-b border-rule">
        <Disclosure label="How the neighborhoods were compared">
          <p className="max-w-[70ch] text-ink-muted">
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
    </AppShell>
  );
}
