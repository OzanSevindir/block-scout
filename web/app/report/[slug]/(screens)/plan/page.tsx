// Plan: what to do and in what order; Claude's own idea beside the hunch it rests on; what we checked;
// the money check; and, for those who want them, the marketing terms.
import type { Metadata } from "next";
import { Band, PageHead, Section } from "@/components/core/app-shell";
import { Disclosure } from "@/components/core/proof-drawer";
import { ShowRest } from "@/components/core/show-more";
import { HunchCard } from "@/components/plan/hunch-card";
import { MoneyCheck } from "@/components/plan/money-check";
import { ForMarketers, IdeaCard, PlanBoard } from "@/components/plan/plan-board";
import { loadReport, ReportFrame, screenTitle, slugParams } from "../../frame";

export const generateStaticParams = slugParams;

export async function generateMetadata({ params }: PageProps<"/report/[slug]/plan">): Promise<Metadata> {
  const { report } = await loadReport((await params).slug);
  return { title: screenTitle("Plan", report) };
}

export default async function Plan({ params }: PageProps<"/report/[slug]/plan">) {
  const { report, screens } = await loadReport((await params).slug);
  const idea = report.recipe.find((s) => s.kind === "claude_idea") ?? null;
  const ideaHunch = idea?.hunch_id ? (report.hunches.find((h) => h.id === idea.hunch_id) ?? null) : null;
  // the hunch beside Claude's idea is shown there; the cards below hold the others first
  const hunches = [...report.hunches.filter((h) => h.id !== ideaHunch?.id), ...report.hunches.filter((h) => h.id === ideaHunch?.id)];
  return (
    <ReportFrame report={report} screens={screens} current="plan">
      <Band>
        <PageHead title="What should I do, and in what order?" lead={report.verdict_sentence} />
        <PlanBoard steps={report.recipe} hunches={report.hunches} />
      </Band>

      <Section id="idea" title="What would Claude add?" lead={idea ? "One step is the idea of Claude, an AI model, and not a standard move for a new shop. It stays in the plan only because a tested hunch supports it." : undefined}>
        <IdeaCard step={idea} hunch={ideaHunch} stepNumber={idea ? report.recipe.indexOf(idea) + 1 : undefined} />
      </Section>

      <Section id="checked" title="Do the plan’s hunches hold up?" lead="Each hunch behind the plan was tested against the data before the plan was written.">
        {hunches.length === 0 ? <HunchCard hunch={null} /> : null}
        {/* one card on a phone and two on a laptop before "Show all"; every card is in the page once */}
        {hunches.length > 0 ? (
          <ShowRest more={`Show all ${hunches.length} hunches`} less="Show fewer hunches" className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-2">
            {hunches.map((h) => (
              <HunchCard key={h.id} hunch={h} />
            ))}
          </ShowRest>
        ) : null}
      </Section>

      <Section id="money-check" title="Does the money work?">
        <MoneyCheck check={report.money_check} />
      </Section>

      <Section id="marketers" title="For marketers">
        <Disclosure label="Show the same plan in marketing terms" className="border-b border-rule">
          <p className="mb-3 text-ink-muted">Nothing here is new: it restates the plan above.</p>
          <ForMarketers block={report.for_marketers} />
        </Disclosure>
      </Section>
    </ReportFrame>
  );
}
