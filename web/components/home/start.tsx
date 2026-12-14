"use client";

// "Your own idea": what you will sell and where, with examples one tap away, and "Run a live report".
// A live run needs the owner's own keys, which arrive in the next release; the line under the button says so
// before it is pressed, and pressing it explains in place. Nothing typed here is sent anywhere.
import { useId, useState } from "react";
import { buttonSecondary } from "@/components/core/states";
import { cx } from "@/lib/format";

function Field({
  label,
  value,
  onChange,
  placeholder,
  examples,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  placeholder: string;
  examples: string[];
}) {
  const id = useId();
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="font-medium">
        {label}
      </label>
      <input
        id={id}
        type="text"
        value={value}
        placeholder={placeholder}
        autoComplete="off"
        onChange={(e) => onChange(e.target.value)}
        className="mt-2 h-12 w-full rounded-control border border-rule-control bg-sheet px-3 placeholder:text-ink-faint focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt"
      />
      <ul className="mt-2 flex flex-wrap gap-2" aria-label={`Examples for: ${label}`}>
        {examples.map((x) => (
          <li key={x}>
            <button
              type="button"
              onClick={() => onChange(x)}
              aria-pressed={value.trim().toLowerCase() === x.toLowerCase()}
              className={cx(
                "press min-h-11 cursor-pointer rounded-control border px-3 text-small",
                value.trim().toLowerCase() === x.toLowerCase() ? "border-ink bg-sunk font-medium" : "border-rule-strong bg-sheet hover:border-ink",
              )}
            >
              {x}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function HomeStart({
  sample,
  concepts,
  areas,
}: {
  /** The shipped sample's idea and neighborhood: shown as the fields' placeholders. */
  sample: { concept: string; area: string };
  /** Example ideas and neighborhoods. Words only: picking one fills the field and starts nothing. */
  concepts: string[];
  areas: string[];
}) {
  const [concept, setConcept] = useState("");
  const [area, setArea] = useState("");
  const [asked, setAsked] = useState(false);
  const what = concept.trim() && area.trim() ? `${concept.trim()} (${area.trim()})` : concept.trim() || area.trim() || "your own idea";
  return (
    <form
      noValidate
      aria-labelledby="own-idea"
      onSubmit={(e) => {
        e.preventDefault();
        setAsked(true);
      }}
    >
      <p id="own-idea" className="text-lead font-medium">
        Your own idea
      </p>
      <p className="mt-1 text-ink-muted">Seattle neighborhoods only, for now.</p>
      <div className="mt-4 grid gap-x-6 gap-y-5 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
        <Field label="What will you sell?" value={concept} onChange={(v) => { setConcept(v); setAsked(false); }} placeholder={`For example, ${sample.concept}`} examples={concepts} />
        <Field label="In which neighborhood?" value={area} onChange={(v) => { setArea(v); setAsked(false); }} placeholder={`For example, ${sample.area}`} examples={areas} />
      </div>
      <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2">
        <button type="submit" className={buttonSecondary} aria-expanded={asked} aria-controls="live-run-note">
          Run a live report
        </button>
        {asked ? null : <span className="text-ink-muted">Live reports open in the next release.</span>}
      </div>
      {/* said in place, not in a modal: there is nothing to confirm */}
      <div id="live-run-note" role="status" className={cx(asked ? "mt-4 max-w-[60ch] rounded-panel bg-sunk p-4" : "sr-only")}>
        {asked ? (
          <>
            <p className="font-medium">A live report for {what} needs your own keys.</p>
            <p className="mt-1 text-ink-muted">
              A live report reads today’s listings and reviews through paid data services (SerpApi, Tavily and Claude), so it runs on your own keys. Adding them comes in the next release. Nothing you typed was sent anywhere.
            </p>
          </>
        ) : null}
      </div>
    </form>
  );
}
