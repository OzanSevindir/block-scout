// "Why we say this": the proof behind a claim, one tap away and opened in place.
// A native <details>, so it works without script, with the keyboard, and when printed.
import type { ReactNode } from "react";
import { ChevronDown, ExternalLink } from "lucide-react";
import type { DataSource, Proof, SourceLink } from "@/lib/report";
import { cx, dayLabel } from "@/lib/format";
import { HowSureChip } from "@/components/core/how-sure-chip";
import { ListRow, ListRows } from "@/components/core/list-row";
import { QuoteCard } from "@/components/core/quote-card";
import { EmptyState, ErrorState, SkeletonBlock, type StateProps } from "@/components/core/states";

type AnySource = SourceLink | DataSource;

/** Where the numbers come from: a link per source, with the day it was fetched when the report knows it. */
export function SourceList({
  sources,
  status = "ready",
  onRetry,
  className,
}: { sources: AnySource[]; className?: string } & StateProps) {
  if (status === "loading") return <SkeletonBlock lines={2} label="the sources" className={className} />;
  if (status === "error")
    return (
      <ErrorState bare title="We could not load the sources." onRetry={onRetry} className={className}>
        The claim above still stands. Try again to see where it comes from.
      </ErrorState>
    );
  if (status === "empty" || sources.length === 0)
    return (
      <EmptyState bare title="No source links for this" className={className}>
        This number was counted from the shops listed in the report.
      </EmptyState>
    );
  return (
    <ListRows className={cx("min-w-0", className)}>
      {sources.map((s, i) => {
        const title = "title" in s ? s.title : s.name;
        const fetched = "fetched_at" in s ? dayLabel(s.fetched_at) : null;
        return (
          // the link is the row's own height, so the row adds none
          <ListRow
            key={`${title}-${i}`}
            className="py-0"
            title={
              s.url ? (
                <a href={s.url} target="_blank" rel="noreferrer" className="link inline-flex min-h-11 min-w-0 items-center gap-1.5 py-1.5 font-normal [overflow-wrap:anywhere]">
                  {title}
                  <ExternalLink aria-hidden="true" className="size-3.5 shrink-0" />
                  <span className="sr-only">(opens in a new tab)</span>
                </a>
              ) : (
                <span className="block min-w-0 py-2.5 font-normal text-text [overflow-wrap:anywhere]">{title}</span>
              )
            }
            line={fetched ? <span className="-mt-1.5 block pb-2">Fetched {fetched}</span> : undefined}
          />
        );
      })}
    </ListRows>
  );
}

/** A line that opens in place to show more. One look for every disclosure: an underlined label and a chevron. */
export function Disclosure({
  label,
  children,
  defaultOpen = false,
  className,
  id,
}: {
  label: ReactNode;
  children: ReactNode;
  defaultOpen?: boolean;
  className?: string;
  /** A name a link can point at: a link to #id opens the drawer (components/core/open-on-hash.tsx). */
  id?: string;
}) {
  return (
    <details id={id} open={defaultOpen} className={cx("drawer group ruled min-w-0", className)}>
      <summary className="flex min-h-11 cursor-pointer scroll-mb-24 list-none items-center justify-between gap-3 py-2 font-medium lg:scroll-mb-0 [&::-webkit-details-marker]:hidden">
        <span className="link">{label}</span>
        <ChevronDown aria-hidden="true" className="size-4 shrink-0 text-muted transition-transform duration-(--duration-base) ease-expo group-open:rotate-180" />
      </summary>
      <div className="drawer-body pb-2">{children}</div>
    </details>
  );
}

/** What a proof holds, without its drawer: where it comes from, how sure, the counts, an excerpt, the sources. */
export function ProofBody({ proof }: { proof: Proof }) {
  // the range in the chip's panel is the headline count's own; the other counts print theirs beside them below
  const firstRange = proof.counts[0]?.range?.text ?? null;
  return (
    <>
            <p className="text-muted">{proof.summary}</p>
            {proof.how_sure ? (
              <div className="mt-3">
                <HowSureChip sure={proof.how_sure} range={firstRange} />
              </div>
            ) : null}
            {proof.counts.length > 0 ? (
              <ul className="mt-3">
                {proof.counts.map((c) => (
                  <li key={c.text} className="ruled py-2.5">
                    <span className={c.raw ? "text-muted" : ""}>{c.text}.</span>
                    {c.range ? <span className="text-muted"> {c.range.text}</span> : null}
                  </li>
                ))}
              </ul>
            ) : null}
            {proof.excerpts[0] ? <QuoteCard excerpt={proof.excerpts[0]} variant="inline" className="ruled mt-0 pt-4" /> : null}
            {proof.sources.length > 0 ? (
              <>
                <p className="label mt-4">Sources</p>
                <SourceList sources={proof.sources} className="mt-1" />
              </>
            ) : null}
    </>
  );
}

export function ProofDrawer({
  proof,
  label = "Why we say this",
  defaultOpen = false,
  status = "ready",
  onRetry,
  className,
  id,
}: {
  proof: Proof | null;
  label?: string;
  defaultOpen?: boolean;
  className?: string;
  id?: string;
} & StateProps) {
  return (
    <Disclosure label={label} defaultOpen={defaultOpen} className={className} id={id}>
        {status === "loading" ? (
          <SkeletonBlock lines={3} label="the proof" />
        ) : status === "error" ? (
          <ErrorState bare title="We could not load the proof." onRetry={onRetry}>
            The claim above still stands. Try again to see what it rests on.
          </ErrorState>
        ) : status === "empty" || !proof ? (
          <EmptyState bare title="No proof recorded for this">This line is advice, not a count from the data.</EmptyState>
        ) : (
          <ProofBody proof={proof} />
        )}
    </Disclosure>
  );
}
