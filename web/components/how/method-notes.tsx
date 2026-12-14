// The method, in plain words, grouped by subject. The notes are the report's own: nothing is typed here.
import type { MethodSection } from "@/lib/report";
import { StatusBadge, SureMeter } from "@/components/core/chips";
import { ShowMore } from "@/components/core/show-more";
import { Sheet, stateView, type StateProps } from "@/components/core/states";

function Notes({ section }: { section: MethodSection }) {
  return (
    <section aria-labelledby={`method-${section.id}`} className="min-w-0">
      <h3 id={`method-${section.id}`} className="text-h3">
        {section.title}
      </h3>
      <ul className="mt-3">
        {section.notes.map((n) => (
          <li key={n} className="ruled max-w-[70ch] py-2.5 [overflow-wrap:anywhere]">
            {n}
          </li>
        ))}
      </ul>
    </section>
  );
}

/** How sure we are, and what a dip's odds mean: the marks the report uses, beside the rules behind them. */
export function HowSureGuide({ sections, status = "ready", onRetry }: { sections: MethodSection[] } & StateProps) {
  const sure = sections.find((s) => s.id === "how_sure");
  const dips = sections.find((s) => s.id === "dips");
  const state = stateView({
    status: sure || dips ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "how sure we are",
    lines: 5,
    emptyTitle: "No evidence rules recorded",
    emptyBody: "This report does not say how it grades its evidence.",
  });
  if (state) return state;
  return (
    <Sheet>
      <div className={sure && dips ? "grid gap-x-10 gap-y-8 lg:grid-cols-2" : "grid gap-y-8"}>
        {sure ? (
          <div className="min-w-0">
            <Notes section={sure} />
            <ul className="ruled mt-0 flex flex-wrap gap-x-6 gap-y-2 pt-3 text-small text-ink-muted" aria-label="The three marks">
              {(["strong", "fair", "thin"] as const).map((l) => (
                <li key={l} className="inline-flex items-center gap-2">
                  <SureMeter level={l} />
                  {l.charAt(0).toUpperCase() + l.slice(1)}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        {dips ? (
          <div className="min-w-0">
            <Notes section={dips} />
            <ul className="ruled mt-0 flex flex-wrap gap-2 pt-3" aria-label="The four statuses">
              <li><StatusBadge value="steady" label="Steady" /></li>
              <li><StatusBadge value="possible_dip" label="Possible dip" /></li>
              <li><StatusBadge value="unusual_dip" label="Unusual dip" /></li>
              <li><StatusBadge value="quiet" label="Quiet" /></li>
            </ul>
          </div>
        ) : null}
      </div>
    </Sheet>
  );
}

/** Every other method note, by subject: the area, balanced reviews, what costs stars, hunches, money, fairness. */
export function MethodNotes({
  sections,
  skip = ["how_sure", "dips"],
  first = 2,
  status = "ready",
  onRetry,
}: {
  sections: MethodSection[];
  skip?: string[];
  /** How many subjects show before "Show more". */
  first?: number;
} & StateProps) {
  const shown = sections.filter((s) => !skip.includes(s.id));
  const state = stateView({
    status: shown.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the method notes",
    lines: 6,
    emptyTitle: "No method notes recorded",
    emptyBody: "This report does not say how its numbers were counted.",
  });
  if (state) return state;
  return (
    <Sheet>
      <div className="grid gap-x-10 gap-y-10 lg:grid-cols-2">
        {shown.slice(0, first).map((s) => (
          <Notes key={s.id} section={s} />
        ))}
      </div>
      {shown.length > first ? (
        <ShowMore more={`Show ${shown.length - first} more subjects: ${shown.slice(first).map((s) => s.title.toLowerCase()).join(", ")}`} less="Show fewer subjects" className="mt-10 grid gap-x-10 gap-y-10 lg:grid-cols-2">
          {shown.slice(first).map((s) => (
            <Notes key={s.id} section={s} />
          ))}
        </ShowMore>
      ) : null}
    </Sheet>
  );
}
