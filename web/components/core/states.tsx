// The four states every component has: ready, loading, empty and error.
// Loading is a quiet well where the content will be. Empty teaches what will appear and how to get it.
// An error names what went wrong and what to do next.
import type { ReactNode } from "react";
import { CircleDashed, RotateCw, TriangleAlert } from "lucide-react";
import { cx } from "@/lib/format";
import { Illustration, type Spot } from "@/components/core/illustrations";

export type Status = "ready" | "loading" | "empty" | "error";

/** What a component needs to show its states. Every component in the library takes these two props. */
export type StateProps = {
  status?: Status;
  /** Called by the Try again button of the error state. Without it the button is not shown. */
  onRetry?: () => void;
};

/** A card: white, a hairline, the softest shadow. Its padding grows with the screen (--card-pad). A card of
 *  rows pads its sides as a row does, so its heading and its rows share one edge and a row's divider runs the
 *  card's full width. */
export function Sheet({
  as: Tag = "section",
  rows = false,
  className,
  children,
  ...rest
}: {
  as?: "section" | "article" | "div" | "li" | "aside";
  /** The card holds a list of rows (ListRows). */
  rows?: boolean;
  className?: string;
  children: ReactNode;
} & React.HTMLAttributes<HTMLElement>) {
  return (
    <Tag className={cx("card min-w-0", rows ? "card-rows" : "card-pad", className)} {...rest}>
      {children}
    </Tag>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <span aria-hidden="true" className={cx("skeleton block", className)} />;
}

/** A loading block: a heading well and a few line wells. Says "Loading" to a screen reader once. */
export function SkeletonBlock({ lines = 3, label, className }: { lines?: number; label: string; className?: string }) {
  return (
    <div role="status" className={cx("grid gap-3", className)}>
      <span className="sr-only">Loading {label}</span>
      <Skeleton className="h-6 w-2/5" />
      {Array.from({ length: lines }, (_, i) => (
        <Skeleton key={i} className={cx("h-4", i === lines - 1 ? "w-3/5" : "w-full")} />
      ))}
    </div>
  );
}

export function EmptyState({
  title,
  children,
  action,
  bare = false,
  art = "shop",
  className,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
  /** Inside a sheet: no frame of its own, so a box never sits in a box. */
  bare?: boolean;
  /** The spot illustration of a state that stands on its own. A state inside a card keeps the small dashed ring. */
  art?: Spot;
  className?: string;
}) {
  return (
    <div className={cx("flex items-start gap-3", bare ? "" : "flex-wrap items-center gap-x-5 rounded-card border border-dashed border-border-strong p-card", className)}>
      {bare ? <CircleDashed aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-neutral" strokeWidth={1.75} /> : <Illustration spot={art} className="w-20" />}
      <div className="min-w-0">
        <p className="font-medium">{title}</p>
        {children ? <div className="mt-1 text-muted">{children}</div> : null}
        {action ? <div className="mt-3">{action}</div> : null}
      </div>
    </div>
  );
}

export function ErrorState({
  title,
  children,
  onRetry,
  bare = false,
  className,
}: {
  title: string;
  children?: ReactNode;
  onRetry?: () => void;
  /** Inside a sheet: no frame of its own, so a box never sits in a box. */
  bare?: boolean;
  className?: string;
}) {
  return (
    <div role="alert" className={cx("flex items-start gap-3", bare ? "" : "rounded-card border border-risk-edge bg-risk-tint p-card", className)}>
      <TriangleAlert aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-risk" strokeWidth={1.75} />
      <div className="min-w-0">
        <p className="font-medium">{title}</p>
        {children ? <div className="mt-1 text-muted">{children}</div> : null}
        {onRetry ? (
          <button type="button" onClick={onRetry} className={cx(buttonSecondary, "mt-3")}>
            <RotateCw aria-hidden="true" className="size-4" />
            Try again
          </button>
        ) : null}
      </div>
    </div>
  );
}

/**
 * The state a component is in, as UI, or null when it is ready.
 * what: the thing in plain words ("the price comparison"). emptyTitle and emptyBody say what will appear.
 */
export function stateView({
  status = "ready",
  onRetry,
  what,
  lines = 3,
  emptyTitle,
  emptyBody,
  errorBody = "Nothing was lost. Check your connection, then try again.",
  framed = true,
  bare = framed,
}: StateProps & {
  what: string;
  lines?: number;
  emptyTitle: string;
  emptyBody?: string;
  /** What still works and what to do, in the component's own words. */
  errorBody?: string;
  /** Wrap the state in a sheet of its own. */
  framed?: boolean;
  /** No frame round the empty or error state: set when the component already sits in a sheet. */
  bare?: boolean;
}): ReactNode | null {
  if (status === "ready") return null;
  const inner =
    status === "loading" ? (
      <SkeletonBlock lines={lines} label={what} />
    ) : status === "empty" ? (
      <EmptyState title={emptyTitle} bare={bare}>{emptyBody}</EmptyState>
    ) : (
      <ErrorState title={`We could not load ${what}.`} onRetry={onRetry} bare={bare}>
        {errorBody}
      </ErrorState>
    );
  return framed ? <Sheet as="div">{inner}</Sheet> : inner;
}

// ---- the two button looks. One filled button a view; every other button shares the second look. ----
// A button that ends in an arrow or a chevron pads a little less on that side: the glyph is narrower than its
// box, so with equal padding the words would sit left of the button's centre.
export const buttonPrimary =
  "press inline-flex min-h-11 cursor-pointer items-center justify-center gap-2 rounded-control bg-cobalt px-5 font-medium text-on-cobalt hover:bg-cobalt-deep disabled:cursor-not-allowed disabled:opacity-50 has-[>svg:last-child]:pr-4";
export const buttonSecondary =
  "press inline-flex min-h-11 cursor-pointer items-center justify-center gap-2 rounded-control border border-border-strong bg-page px-4 font-medium text-strong hover:bg-surface-subtle disabled:cursor-not-allowed disabled:opacity-50 has-[>svg:last-child]:pr-3.5";
