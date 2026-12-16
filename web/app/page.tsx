// Home: the promise and the two ways in, beside the sample's answer on a stage (the question and the answer break
// out of a grey frame, with two proof chips on its corners). Then "Try your own idea" as one centred sentence,
// what a report answers (each line opens the sample at that screen), and how it works.
import { Fragment } from "react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowRight } from "lucide-react";
import { count } from "@/lib/format";
import { defaultSlug, getLiveCosts, getReport, getWhere, whereFor } from "@/lib/samples";
import { BadgeCheck, Calculator, FileSearch } from "lucide-react";
import { AppShell, SCREEN_QUESTION } from "@/components/core/app-shell";
import { ChatAnswer } from "@/components/core/chat-answer";
import { Figures } from "@/components/core/figures";
import { ReasonCard } from "@/components/core/reason-card";
import { buttonPrimary } from "@/components/core/states";
import { IconTile, type Signal } from "@/components/core/status";
import { StageChips } from "@/components/home/stage-chips";
import { HomeStart } from "@/components/home/start";
import { HowSureGuide } from "@/components/how/method-notes";

export const metadata: Metadata = {
  title: "Block Scout: know your block before you open your shop",
  description: "Block Scout reads your rivals’ reviews and shows what wins stars, with the proof one click away.",
};

// the promise, in the phrases it may break between
const PROMISE = ["Know your block", "before", "you open", "your shop"];

// example ideas for the first field. Words only: picking one starts nothing.
const IDEAS = ["ramen", "coffee"];

export default async function Home() {
  const slug = await defaultSlug();
  const report = slug ? await getReport(slug) : null;
  if (!slug || !report) notFound();
  const concept = await whereFor(slug);
  const where = concept ? await getWhere(concept) : null;
  const costs = await getLiveCosts();
  const base = `/report/${slug}`;
  const areas = [report.area, ...(where?.neighborhoods.map((n) => n.name).filter((n) => n !== report.area && n.length <= 14) ?? [])].slice(0, 2);
  const asks = [
    { q: report.question, a: "The verdict in one sentence, the three reasons behind it, and what to watch out for.", href: base, to: "Summary" },
    { q: "Who am I up against?", a: "Every shop on the map, what people love and complain about at each, and what they charge.", href: `${base}/competition`, to: "Competition" },
    { q: "Which complaints cost stars?", a: "What a complaint goes with in stars here, so you fix what matters first.", href: `${base}/customers`, to: "Customers" },
    { q: "What should I do, and does the money work?", a: "A short plan in order, the hunches behind it tested, and a money check you fill with your own rent.", href: `${base}/plan`, to: "Plan" },
    ...(concept && where ? [{ q: where.question, a: SCREEN_QUESTION.where, href: `/where/${concept}`, to: "Where to open" }] : []),
  ];
  const graded = report.proof.method_sections.filter((s) => s.id === "how_sure");
  // how it works, in three points, each led by an icon tile
  const how: { tile: Signal; title: string; body: string }[] = [
    { tile: { role: "info", icon: FileSearch }, title: "Proof beside every claim", body: "A number or a quote is one tap from where it came from: the counts, the source and the month." },
    { tile: { role: "info", icon: Calculator }, title: "Counted by code", body: "Claude, an AI model, reads and writes. Code does every count, and checks every number Claude wrote." },
    { tile: { role: "info", icon: BadgeCheck }, title: "Honest when it is thin", body: "Each claim says how sure it is: Strong, Fair or Thin. A small sample is called a small sample." },
  ];
  const hoods = where?.neighborhoods.length ?? null;
  return (
    <AppShell
      closing={
        <div>
          <h2 id="honest" className="max-w-[20ch] text-h1 sm:text-display">
            Check any claim yourself
          </h2>
          <div className="mt-8 grid grid-cols-[minmax(0,1fr)] items-start gap-x-6 gap-y-10 lg:grid-cols-12">
            <div className="min-w-0 lg:col-span-6 lg:pr-8">
              <ul>
                {how.map((x) => (
                  <li key={x.title} className="ruled flex items-start gap-4 py-4">
                    <IconTile signal={x.tile} className="mt-0.5" />
                    <div className="min-w-0">
                      <h3 className="text-h3">{x.title}</h3>
                      <p className="mt-1 max-w-[50ch]">{x.body}</p>
                    </div>
                  </li>
                ))}
              </ul>
              <div className="mt-6 flex flex-wrap items-center gap-x-6 gap-y-2">
                <Link href="/how-it-works" className="link inline-flex min-h-11 items-center gap-1.5 font-medium">
                  See how a report is made
                  <ArrowRight aria-hidden="true" className="size-4" />
                </Link>
                <Link href={`${base}/building`} className="link inline-flex min-h-11 items-center gap-1.5 font-medium">
                  Watch how a report is built
                  <ArrowRight aria-hidden="true" className="size-4" />
                </Link>
              </div>
            </div>
            <div className="min-w-0 lg:col-span-6">
              <p className="mb-3 text-muted">The sample’s own rules for how sure a claim is.</p>
              <HowSureGuide sections={graded} />
            </div>
          </div>
        </div>
      }
    >
      {/* the hero: the promise and the two ways in on the left, the sample's answer on its stage on the right. On a
          phone, one column: the promise, the two ways in, then the stage. The stage's pieces break out of its
          frame: what leaves the section sideways is clipped here, not on the page, so the header still sticks */}
      <section aria-labelledby="promise" className="overflow-x-clip py-10 lg:py-12">
        <div className="wrap grid grid-cols-[minmax(0,1fr)] items-center gap-x-12 gap-y-10 lg:grid-cols-2 xl:grid-cols-[minmax(0,13fr)_minmax(0,10fr)]">
          <div className="min-w-0">
            <p className="text-small font-medium text-muted">Seattle · free sample, no sign-up</p>
            {/* the promise breaks between phrases, never inside one: two lines on a laptop ("Know your block before /
                you open your shop"), three even ones on a phone */}
            <h1 id="promise" className="mt-3 max-w-[22ch] text-hero-phone text-balance lg:text-hero">
              {PROMISE.map((phrase, i) => (
                <Fragment key={phrase}>
                  {i > 0 ? " " : null}
                  <span className="inline-block">{phrase}</span>
                </Fragment>
              ))}
            </h1>
            <p className="mt-4 max-w-[46ch] text-lead">Block Scout reads your rivals’ reviews and shows what wins stars, with the proof one click away.</p>
            <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2">
              <Link href={base} className={buttonPrimary}>
                See a sample report
                <ArrowRight aria-hidden="true" className="size-4" />
              </Link>
              {concept ? (
                <Link href={`/where/${concept}`} className="link inline-flex min-h-11 items-center gap-1.5 font-medium">
                  Compare neighborhoods
                  <ArrowRight aria-hidden="true" className="size-4" />
                </Link>
              ) : null}
            </div>
            <p className="mt-6 text-small text-subtle">
              <Figures strong={false} text={`${count(report.customers.reviews_read)} reviews read · ${count(report.customers.shops_total)} shops${hoods ? ` · ${count(hoods)} neighborhoods` : ""}`} />
            </p>
          </div>
          <div className="min-w-0">
            <ChatAnswer
              view={report}
              framed
              proofHref={`${base}#proof-1`}
              chips={<StageChips groups={report.rival_groups} shops={report.customers.shops_total} busy={report.busy_hours} />}
            />
          </div>
        </div>
      </section>

      {/* your own idea: a full-width band right under the hero; its block is left-aligned and centred on the page */}
      <section className="border-y border-border bg-surface-subtle py-section">
        <div className="wrap">
          <HomeStart sample={{ concept: report.concept, area: report.area }} concepts={[report.concept, ...IDEAS]} areas={areas} costs={costs} sampleHref={base} />
        </div>
      </section>

      <section aria-labelledby="answers" className="py-section">
        <div className="wrap">
          <h2 id="answers" className="max-w-[20ch] text-h1 sm:text-display">
            What a report answers
          </h2>
          <div className="mt-8 grid grid-cols-[minmax(0,1fr)] items-start gap-x-6 gap-y-10 lg:grid-cols-12">
            <ul className="min-w-0 lg:col-span-6 lg:pr-8">
              {asks.map((x) => (
                <li key={x.href} className="ruled">
                  <Link href={x.href} className="group grid grid-cols-[minmax(0,1fr)_auto] items-start gap-x-6 gap-y-1 py-4">
                    <span className="min-w-0">
                      <span className="block font-display text-h3 text-strong [overflow-wrap:anywhere]">{x.q}</span>
                      <span className="mt-1 block max-w-[55ch]">{x.a}</span>
                    </span>
                    <span className="inline-flex min-h-8 items-center gap-1.5 font-medium whitespace-nowrap text-cobalt">
                      {x.to}
                      <ArrowRight aria-hidden="true" className="size-4 transition-transform duration-(--duration-quick) ease-expo group-hover:translate-x-0.5" />
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
            <div className="min-w-0 lg:col-span-6">
              <p className="mb-3 text-muted">One reason from the sample, as the report shows it. Open “Why we say this”.</p>
              <ReasonCard reason={report.reasons[2] ?? report.reasons[0]} />
            </div>
          </div>
        </div>
      </section>
    </AppShell>
  );
}
