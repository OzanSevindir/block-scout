// Where to open, for a shipped scan. The screen is components/screens/where.tsx, shared with a live scan
// (/where/live), which loads its view in the visitor's tab instead.
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { defaultSlug, getLiveCosts, getWhere, reportSlugs, whereConcepts } from "@/lib/samples";
import { reportScreens } from "@/components/core/app-shell";
import { WhereScreen } from "@/components/screens/where";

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
  // only a report that is shipped gets a link; the engine names the slug, the loader says whether it exists
  const hoods = view.neighborhoods.map((h) => (h.full_report_slug && slugs.includes(h.full_report_slug) ? h : { ...h, full_report_slug: null }));
  const screens = slug ? reportScreens(slug, concept) : [{ id: "where", label: "Where to open", href: `/where/${concept}` }, { id: "how", label: "How it works", href: "/how-it-works" }];
  return <WhereScreen view={{ ...view, neighborhoods: hoods }} screens={screens} costs={await getLiveCosts()} sampleHref={slug ? `/report/${slug}` : "/"} />;
}
