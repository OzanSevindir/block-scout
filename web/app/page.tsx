// Home: the promise, what you will sell and where, the way into the sample report, and a real piece of
// that report beside it. Then what a report answers (each line opens the sample at that screen) beside a
// real reason card, and why any claim can be checked, with the report's own evidence rules.
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowRight } from "lucide-react";
import { dayLabel } from "@/lib/format";
import { defaultSlug, getLiveCosts, getReport, getWhere, whereFor } from "@/lib/samples";
import { AppShell } from "@/components/core/app-shell";
import { Figures } from "@/components/core/figures";
import { ReasonCard } from "@/components/core/reason-card";
import { buttonPrimary } from "@/components/core/states";
import { VerdictCard } from "@/components/core/verdict-card";
import { HomeStart } from "@/components/home/start";
import { HowSureGuide } from "@/components/how/method-notes";

export const metadata: Metadata = {
  title: "Block Scout: know your block before you open your shop",
  description: "Block Scout reads the public reviews of the shops around you and answers your question first: should you open here, and how?",
};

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
    ...(concept && where ? [{ q: where.question, a: "Neighborhoods compared for the same idea, re-ranked as you move three sliders.", href: `/where/${concept}`, to: "Where to open" }] : []),
  ];
  const graded = report.proof.method_sections.filter((s) => s.id === "how_sure");
  return (
    <AppShell
      closing={
        <div>
          <h2 id="honest" className="max-w-[20ch] text-h1 sm:text-display">
            Check any claim yourself
          </h2>
          <div className="mt-8 grid grid-cols-[minmax(0,1fr)] items-start gap-x-6 gap-y-10 lg:grid-cols-12">
            <div className="min-w-0 lg:col-span-6 lg:pr-10">
              <dl>
                <div className="ruled py-4">
                  <dt className="font-display text-h3">Proof beside every claim</dt>
                  <dd className="mt-1 max-w-[50ch]">A number or a quote is one tap from where it came from: the counts, the source and the month.</dd>
                </div>
                <div className="ruled py-4">
                  <dt className="font-display text-h3">Counted by code</dt>
                  <dd className="mt-1 max-w-[50ch]">Claude, an AI model, reads and writes. Code does every count, and checks every number Claude wrote.</dd>
                </div>
                <div className="ruled py-4">
                  <dt className="font-display text-h3">Honest when it is thin</dt>
                  <dd className="mt-1 max-w-[50ch]">Each claim says how sure it is: Strong, Fair or Thin. A small sample is called a small sample.</dd>
                </div>
              </dl>
              <div className="mt-6 flex flex-wrap items-center gap-x-6 gap-y-2">
                <Link href={base} className={buttonPrimary}>
                  See a sample report
                  <ArrowRight aria-hidden="true" className="size-4" />
                </Link>
                <Link href="/how-it-works" className="link inline-flex min-h-11 items-center gap-1.5 font-medium">
                  See how a report is made
                  <ArrowRight aria-hidden="true" className="size-4" />
                </Link>
              </div>
            </div>
            <div data-ui className="min-w-0 lg:col-span-6">
              <p className="mb-3">The sample’s own rules for how sure a claim is.</p>
              <HowSureGuide sections={graded} />
            </div>
          </div>
        </div>
      }
      navLabel="Block Scout"
      screens={[
        { id: "sample", label: "Sample report", href: base },
        ...(concept ? [{ id: "where", label: "Where to open", href: `/where/${concept}` }] : []),
        { id: "how", label: "How it works", href: "/how-it-works" },
      ]}
    >
      {/* the hero is one screen on a laptop. On a phone: the promise and the way in, then a real piece of the
          sample, then the fields for your own idea */}
      <section data-enter aria-labelledby="promise" className="flex flex-col justify-center py-10 lg:min-h-[max(46rem,calc(100svh-3.5625rem))] lg:py-12">
        <div className="wrap grid grid-cols-[minmax(0,1fr)] items-center gap-x-6 gap-y-10 lg:grid-cols-12">
          <div className="hero-text contents min-w-0 lg:col-span-6 lg:block lg:pr-10">
          <div className="order-1 min-w-0">
            <h1 id="promise" className="max-w-[13ch] text-display lg:text-hero">
              Know your block before you open your shop
            </h1>
            <p className="mt-4 max-w-[52ch] text-lead">
              Block Scout reads the public reviews of the shops around you in Seattle. It answers your question first: should you open here, and how? Every claim shows its proof.
            </p>
            <div className="mt-6 flex flex-wrap items-center gap-x-6 gap-y-2">
              <Link href={base} className={buttonPrimary}>
                See a sample report
                <ArrowRight aria-hidden="true" className="size-4" />
              </Link>
              {concept ? (
                <Link href={`/where/${concept}`} className="link inline-flex min-h-11 items-center gap-1.5 font-medium">
                  Not sure where yet? Compare neighborhoods
                  <ArrowRight aria-hidden="true" className="size-4" />
                </Link>
              ) : null}
            </div>
            <p className="mt-2 flex flex-wrap items-center gap-x-2 text-ink-muted">
              <span>
                The sample: {report.concept} in the {report.area}.
              </span>
              <Link href={`${base}/building`} className="link inline-flex min-h-11 items-center text-ink">
                Watch how a report is built
              </Link>
            </p>
          </div>
          <div className="order-3 min-w-0 lg:mt-6">
            <div className="ruled pt-5">
              <HomeStart sample={{ concept: report.concept, area: report.area }} concepts={[report.concept, ...IDEAS]} areas={areas} costs={costs} sampleHref={base} />
            </div>
          </div>
          </div>
          <div data-ui className="enter-once order-2 min-w-0 lg:order-none lg:col-span-6 lg:col-start-7 lg:row-start-1">
            <p className="mb-3">
              <Figures strong={false} text={`From the sample report, as of ${dayLabel(report.proof.snapshot_date)}: ${report.customers.reviews_read} reviews read at ${report.customers.shops_read} of ${report.customers.shops_total} shops.`} />
            </p>
            <VerdictCard view={report} compact headingAs="p" />
          </div>
        </div>
      </section>

      <section aria-labelledby="answers" className="py-16 lg:py-24">
        <div className="wrap">
          <h2 id="answers" className="max-w-[20ch] text-h1 sm:text-display">
            What a report answers
          </h2>
          <div className="mt-8 grid grid-cols-[minmax(0,1fr)] items-start gap-x-6 gap-y-10 lg:grid-cols-12">
            <ul className="min-w-0 lg:col-span-6 lg:pr-10">
              {asks.map((x) => (
                <li key={x.href} className="ruled">
                  <Link href={x.href} className="group grid grid-cols-[minmax(0,1fr)_auto] items-start gap-x-6 gap-y-1 py-4">
                    <span className="min-w-0">
                      <span className="block font-display text-h3 [overflow-wrap:anywhere]">{x.q}</span>
                      <span className="mt-1 block max-w-[55ch]">{x.a}</span>
                    </span>
                    <span className="link inline-flex min-h-8 items-center gap-1.5 font-medium whitespace-nowrap">
                      {x.to}
                      <ArrowRight aria-hidden="true" className="size-4 transition-transform duration-(--duration-quick) ease-expo group-hover:translate-x-0.5" />
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
            <div data-ui className="min-w-0 lg:col-span-6">
              <p className="mb-3">One reason from the sample, as the report shows it. Open “Why we say this”.</p>
              <ReasonCard reason={report.reasons[2] ?? report.reasons[0]} />
            </div>
          </div>
        </div>
      </section>

    </AppShell>
  );
}
