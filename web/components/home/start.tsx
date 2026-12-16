"use client";

// "Try your own idea": a left-aligned block in the middle of the page. The heading, then one sentence at display
// size on one line, "Should I open a [kind] shop in [neighborhood] ?", then "Run a live report" and its note
// under it, all on the block's left edge. From 1280 the line is 30 pixels short of the page column, so the two
// blanks take that room and the block is the column: the same space on both sides, and its left edge on the
// page's line, not 15 pixels off it. Where the line does not fit, the sentence wraps after the first blank; on a
// phone each part takes a line of its own and the blanks take the full width. Each blank is a combobox: the examples are its options and anything else may be
// typed. A live run needs the owner's own keys: the button opens the keys dialog. With no live server configured
// it explains in place and points to the sample. Nothing typed here is sent anywhere until a run starts.
import { useState } from "react";
import Link from "next/link";
import { Autocomplete } from "@base-ui/react/autocomplete";
import { ArrowRight, ChevronDown } from "lucide-react";
import { BetaLine, BetaTag } from "@/components/live/beta";
import { KeysDialog } from "@/components/live/keys-dialog";
import { buttonSecondary } from "@/components/core/states";
import { cx, placeName } from "@/lib/format";
import { liveEnabled, type LiveCosts } from "@/lib/live";

/** A blank of the sentence: a field that lists its examples and takes any other words. */
export function Blank({
  name,
  value,
  onChange,
  options,
  placeholder,
  className,
}: {
  /** The field's name, for a screen reader and for voice control: "Kind of shop". */
  name: string;
  value: string;
  onChange: (v: string) => void;
  options: string[];
  placeholder: string;
  className?: string;
}) {
  return (
    <Autocomplete.Root items={options} value={value} onValueChange={onChange} openOnInputClick>
      <span className={cx("relative inline-flex min-w-0 items-baseline", className)}>
        <Autocomplete.Input
          aria-label={name}
          placeholder={placeholder}
          autoComplete="off"
          className="h-14 w-full min-w-0 rounded-control border border-border-strong bg-page pr-11 pl-4 font-sans text-h3 font-medium tracking-normal text-strong placeholder:text-body placeholder:font-normal sm:placeholder:text-lead placeholder:text-subtle hover:border-strong focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt sm:text-h2"
        />
        <ChevronDown aria-hidden="true" className="pointer-events-none absolute top-1/2 right-4 size-5 -translate-y-1/2 text-muted" />
      </span>
      <Autocomplete.Portal>
        <Autocomplete.Positioner sideOffset={4} align="start" className="z-50">
          <Autocomplete.Popup className="w-(--anchor-width) max-w-(--available-width) overflow-hidden rounded-card border border-border bg-page py-1 shadow-md">
            <Autocomplete.Empty>
              <p className="px-3 py-2 text-small text-muted">Not in the examples. Any words will do.</p>
            </Autocomplete.Empty>
            <Autocomplete.List>
              {(item: string) => (
                <Autocomplete.Item
                  key={item}
                  value={item}
                  className="flex min-h-11 cursor-pointer items-center px-3 text-text select-none data-highlighted:bg-cobalt-wash data-highlighted:text-strong"
                >
                  {item}
                </Autocomplete.Item>
              )}
            </Autocomplete.List>
          </Autocomplete.Popup>
        </Autocomplete.Positioner>
      </Autocomplete.Portal>
    </Autocomplete.Root>
  );
}

export function HomeStart({
  sample,
  concepts,
  areas,
  costs,
  sampleHref,
}: {
  /** The shipped sample's idea and neighborhood: shown as the blanks' placeholders. */
  sample: { concept: string; area: string };
  /** Example ideas and neighborhoods: the options of the two blanks. Picking one starts nothing. */
  concepts: string[];
  areas: string[];
  /** What a live run uses (the search plan and the sample's receipt), for the keys dialog. */
  costs: LiveCosts | null;
  /** The sample report, for "See the sample instead". */
  sampleHref: string;
}) {
  const [concept, setConcept] = useState("");
  const [area, setArea] = useState("");
  const [asked, setAsked] = useState(false);
  const [open, setOpen] = useState(false);
  const named = Boolean(concept.trim() && area.trim());
  return (
    <form
      noValidate
      aria-labelledby="own-idea"
      onSubmit={(e) => {
        e.preventDefault();
        if (named && liveEnabled) setOpen(true);
        else setAsked(true);
      }}
    >
      <div>
        <h2 id="own-idea" className="text-h1">
          Try your own idea
        </h2>
        <p className="mt-2 text-muted">Seattle neighborhoods only, for now.</p>
        {/* one sentence with two blanks, its words, the blanks' text and the "?" on one baseline. It may break
            after the first blank; on a phone each part takes a line of its own */}
        <div className="mt-8 flex flex-col gap-x-4 gap-y-3 font-display text-ask-phone text-strong sm:flex-row sm:flex-wrap sm:items-baseline sm:gap-y-4 sm:text-ask">
          <span className="flex min-w-0 flex-col gap-x-4 gap-y-3 sm:flex-row sm:items-baseline xl:grow">
            <span className="shrink-0 whitespace-nowrap">Should I open a</span>
            <Blank name="Kind of shop" value={concept} onChange={(v) => { setConcept(v); setAsked(false); }} options={concepts} placeholder={`for example, ${sample.concept}`} className="w-full sm:w-80 xl:grow" />
          </span>
          <span className="flex min-w-0 flex-col gap-x-4 gap-y-3 sm:flex-row sm:items-baseline xl:grow">
            <span className="shrink-0 whitespace-nowrap">shop in</span>
            <span className="flex min-w-0 items-baseline gap-2 xl:grow">
              <Blank name="Neighborhood" value={area} onChange={(v) => { setArea(v); setAsked(false); }} options={areas} placeholder={`for example, ${placeName(sample.area)}`} className="w-full sm:w-96 xl:grow" />
              <span>?</span>
            </span>
          </span>
        </div>
        <div className="mt-8 flex flex-wrap items-center gap-x-4 gap-y-2">
          <button type="submit" className={buttonSecondary} aria-expanded={asked} aria-controls="live-run-note">
            Run a live report
            <BetaTag />
          </button>
          {asked ? null : <span className="text-muted">{liveEnabled ? "Uses your own API keys. They stay in this tab." : "Live runs are off on this site."}</span>}
        </div>
        {liveEnabled ? <BetaLine className="mt-2" /> : null}
        {/* said in place, not in a modal: there is nothing to confirm */}
        <div id="live-run-note" role="status" className={cx(asked ? "mt-4 max-w-[60ch] rounded-card border border-border bg-page p-4" : "sr-only")}>
          {asked && !named ? (
            <p className="font-medium text-strong">Name the kind of shop and the neighborhood first.</p>
          ) : asked ? (
            <>
              <p className="font-medium text-strong">Live runs are off on this site.</p>
              <p className="mt-1 text-muted">
                A live report reads today’s listings and reviews through paid services (SerpApi, Tavily and Claude), on your own keys. This site has no live server to run one. Nothing you typed was sent anywhere.
              </p>
              <Link href={sampleHref} className="link mt-1 inline-flex min-h-11 items-center gap-1.5 font-medium">
                See the sample instead
                <ArrowRight aria-hidden="true" className="size-4" />
              </Link>
            </>
          ) : null}
        </div>
      </div>
      {liveEnabled && named ? (
        <KeysDialog open={open} onOpenChange={setOpen} job={{ kind: "report", concept: concept.trim(), area: area.trim() }} costs={costs} />
      ) : null}
    </form>
  );
}
