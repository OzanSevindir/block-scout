// What customers say, in their own order of importance: what they love first, then what they wish for,
// and who they are. Every line carries how sure we are and its proof.
import { Heart, Lightbulb, Users } from "lucide-react";
import type { Customers, Wish } from "@/lib/report";
import { cx, sentenceCase } from "@/lib/format";
import { Figures } from "@/components/core/figures";
import { HowSureChip } from "@/components/core/how-sure-chip";
import { ListRow, ListRows } from "@/components/core/list-row";
import { Disclosure, ProofDrawer } from "@/components/core/proof-drawer";
import { QuoteCard } from "@/components/core/quote-card";
import { EmptyState, Sheet, stateView, type StateProps } from "@/components/core/states";

function WishRow({ wish }: { wish: Wish }) {
  return (
    <li className="ruled py-3">
      <p className="font-medium [overflow-wrap:anywhere]">{sentenceCase(wish.wish)}</p>
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-2">
        <span className="text-muted">
          Asked for in <span className="num text-strong">{wish.count}</span> {wish.count === 1 ? "review" : "reviews"}
        </span>
        <HowSureChip sure={wish.how_sure} />
      </div>
      {wish.excerpt ? <QuoteCard excerpt={wish.excerpt} variant="inline" className="mt-3" /> : null}
    </li>
  );
}

/** What people love, short: the top lines, one sentence each, before anything that costs stars. */
export function TopLoves({ customers, limit = 3, status = "ready", onRetry }: { customers: Customers | null; limit?: number } & StateProps) {
  const state = stateView({
    status: customers && customers.loves.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "what people love",
    lines: 3,
    emptyTitle: "Nothing came up often enough to name",
    emptyBody: "What people love appears once the report has read the shops’ reviews.",
  });
  if (state || !customers) return state;
  const top = customers.loves.slice(0, limit);
  return (
    <Sheet>
      <h2 className="inline-flex items-center gap-2 text-h3">
        <Heart aria-hidden="true" className="size-5 text-good" strokeWidth={1.75} />
        What people love
      </h2>
      <ul className="mt-3 grid grid-cols-[minmax(0,1fr)] gap-x-8 lg:grid-cols-3">
        {top.map((l) => (
          <li key={l.sentence} className="ruled flex flex-col py-3">
            <p className="font-medium [overflow-wrap:anywhere]">
              <Figures text={l.sentence} />
            </p>
            {l.proof.how_sure ? <HowSureChip sure={l.proof.how_sure} range={l.proof.counts[0]?.range?.text ?? null} className="mt-2" /> : null}
            <ProofDrawer proof={l.proof} className="mt-auto border-t-0 pt-1" />
          </li>
        ))}
      </ul>
    </Sheet>
  );
}

/** What people love beside what they wish for. A wish only one review asks for is not a pattern: it waits in a drawer. */
export function LovesAndWishes({
  customers,
  singleWishes = [],
  stacked = false,
  skipLoves = 0,
  status = "ready",
  onRetry,
}: {
  customers: Customers | null;
  singleWishes?: Wish[];
  /** In a narrow column: love above wishes, never side by side. */
  stacked?: boolean;
  /** How many loves the screen already showed above (TopLoves): this sheet lists the rest, or none. */
  skipLoves?: number;
} & StateProps) {
  const state = stateView({
    status: customers ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "what customers say",
    lines: 5,
    emptyTitle: "No reviews read yet",
    emptyBody: "What people love and wish for appears once the report has read the shops’ reviews.",
  });
  if (state || !customers) return state;
  const loves = customers.loves.slice(skipLoves);
  const showLoves = skipLoves === 0 || loves.length > 0;
  return (
    <Sheet>
      <div className={cx("grid gap-x-10 gap-y-8", !stacked && showLoves && "lg:grid-cols-2")}>
        {showLoves ? (
        <div role="group" aria-labelledby="loves-title" className="min-w-0">
          <h3 id="loves-title" className="inline-flex items-center gap-2 text-h3">
            <Heart aria-hidden="true" className="size-5 text-good" strokeWidth={1.75} />
            {skipLoves > 0 ? "What else people love" : "What people love"}
          </h3>
          {loves.length === 0 ? (
            <EmptyState bare title="Nothing came up often enough to name" className="mt-4" />
          ) : (
            <ul className="mt-4">
              {loves.map((l) => (
                <li key={l.sentence} className="ruled py-3">
                  <p className="[overflow-wrap:anywhere]">
                    <Figures text={l.sentence} />
                  </p>
                  {l.proof.how_sure ? <HowSureChip sure={l.proof.how_sure} range={l.proof.counts[0]?.range?.text ?? null} className="mt-2" /> : null}
                  <ProofDrawer proof={l.proof} className="mt-2 border-t-0" />
                </li>
              ))}
            </ul>
          )}
        </div>
        ) : null}
        <div role="group" aria-labelledby="wishes-title" className="min-w-0">
          <h3 id="wishes-title" className="inline-flex items-center gap-2 text-h3">
            <Lightbulb aria-hidden="true" className="size-5 text-info" strokeWidth={1.75} />
            What people wish for
          </h3>
          {customers.wishes.length === 0 ? (
            <EmptyState bare title="No wish came up in more than one review" className="mt-4">
              A wish is listed here once more than one review asks for it.
            </EmptyState>
          ) : (
            <ul className="mt-4">
              {customers.wishes.map((w) => (
                <WishRow key={w.wish} wish={w} />
              ))}
            </ul>
          )}
          {singleWishes.length > 0 ? (
            <Disclosure label={`${singleWishes.length === 1 ? "One wish" : `${singleWishes.length} wishes`} from a single review each`}>
              <p className="text-muted">One review is not a pattern, so these stay out of the list above.</p>
              <ul className="mt-2">
                {singleWishes.map((w) => (
                  <WishRow key={w.wish} wish={w} />
                ))}
              </ul>
            </Disclosure>
          ) : null}
        </div>
      </div>
    </Sheet>
  );
}

/** Who comes: of every 100 reviews at a typical shop, how many name each group. */
export function WhoComes({ customers, status = "ready", onRetry }: { customers: Customers | null } & StateProps) {
  const state = stateView({
    status: customers && customers.who_comes.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "who comes",
    lines: 4,
    emptyTitle: "The reviews do not say who comes",
    emptyBody: "A group is listed once reviews name it often enough to count.",
  });
  if (state || !customers) return state;
  return (
    <Sheet rows>
      <h3 className="inline-flex items-center gap-2 text-h3">
        <Users aria-hidden="true" className="size-5 text-info" strokeWidth={1.75} />
        Who comes
      </h3>
      <p className="mt-1 mb-4 text-muted">
        From <span className="num">{customers.reviews_counted}</span> reviews at <span className="num">{customers.shops_read}</span> shops, each shop counted equally.
      </p>
      <ListRows>
        {customers.who_comes.map((w) => (
          <ListRow
            key={w.who}
            title={
              <span className="font-normal text-text">
                <Figures text={w.sentence} />
              </span>
            }
          >
            {/* the track is all 100 reviews, so a bar is as long as its share and no longer: an outline, never a grey fill */}
            <div aria-hidden="true" className="mt-1 h-2.5 rounded-mark border border-border">
              <div className="settle h-full rounded-mark bg-info-edge" style={{ width: `${Math.min(w.per_100, 100)}%` }} />
            </div>
            {w.how_sure ? <HowSureChip sure={w.how_sure} range={w.range?.text ?? null} className="mt-3" /> : null}
          </ListRow>
        ))}
      </ListRows>
    </Sheet>
  );
}
