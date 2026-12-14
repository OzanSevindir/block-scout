// A short excerpt from a public review: the words, whose shop, where it was posted and when.
// Only excerpts the report already holds are ever shown.
import { Heart, Lightbulb, MessageCircle } from "lucide-react";
import type { Excerpt } from "@/lib/report";
import { cx, monthLabel } from "@/lib/format";
import { Sheet, stateView, type StateProps } from "@/components/core/states";

const KIND = {
  pro: { icon: Heart, word: "Praise" },
  con: { icon: MessageCircle, word: "A complaint" },
  wish: { icon: Lightbulb, word: "A wish" },
} as const;

export function QuoteCard({
  excerpt,
  variant = "sheet",
  status = "ready",
  onRetry,
  className,
}: {
  excerpt: Excerpt | null;
  /** sheet: on its own, large. inline: inside a card or a proof drawer. */
  variant?: "sheet" | "inline";
  className?: string;
} & StateProps) {
  const state = stateView({
    status: excerpt ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the review excerpt",
    lines: 2,
    emptyTitle: "No excerpt for this",
    emptyBody: "The counts and the source links carry this claim.",
    framed: variant === "sheet",
    bare: true,
  });
  if (state || !excerpt) return <div className={className}>{state}</div>;
  const kind = excerpt.sentiment ? KIND[excerpt.sentiment] : null;
  const Icon = kind?.icon;
  const body = (
    <figure className="min-w-0">
      <blockquote
        className={cx(
          "[overflow-wrap:anywhere] text-pretty",
          variant === "sheet" ? "max-w-[42ch] font-display text-h2" : "max-w-[65ch] text-lead",
        )}
      >
        “{excerpt.text}”
      </blockquote>
      <figcaption className={cx("flex flex-wrap items-center gap-x-4 gap-y-1 text-small text-ink-muted", variant === "sheet" ? "ruled mt-6 pt-3" : "mt-2")}>
        <span className="font-medium text-ink">{excerpt.rival}</span>
        <span>
          {excerpt.source} review, {monthLabel(excerpt.month)}
        </span>
        {kind && Icon ? (
          <span className="inline-flex items-center gap-1">
            <Icon aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
            {kind.word}
          </span>
        ) : null}
      </figcaption>
    </figure>
  );
  return variant === "sheet" ? <Sheet className={className}>{body}</Sheet> : <div className={className}>{body}</div>;
}
