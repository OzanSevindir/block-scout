// A rival, fairly told: the public figures first, what people love before what they complain about,
// its recent reviews with the odds that a dip is a fluke, and up to three short review excerpts.
import type { ReactNode } from "react";
import { Clock, ExternalLink, Heart, MapPin, MessageCircle, Star, Tag } from "lucide-react";
import type { NearbyShop, Rival, RivalGroup as Group } from "@/lib/report";
import { count, oneDecimal, sentenceCase } from "@/lib/format";
import { StatChip, StatusBadge } from "@/components/core/chips";
import { Disclosure, SourceList } from "@/components/core/proof-drawer";
import { QuoteCard } from "@/components/core/quote-card";
import { ListRow, ListRows } from "@/components/core/list-row";
import { EmptyState, Sheet, stateView, type StateProps } from "@/components/core/states";
import { ShopMark, type ShopGroup } from "@/components/market/markers";

function mapLink(links: { title: string; url: string }[]) {
  return links.find((l) => /google maps/i.test(l.title)) ?? links[0] ?? null;
}

export function RivalCard({
  rival,
  groupLabel,
  recentDays,
  status = "ready",
  onRetry,
}: {
  rival: Rival | null;
  groupLabel?: string;
  /** The length of the recent window a status is tested on (ReportView.recent_days). */
  recentDays?: number;
} & StateProps) {
  const state = stateView({
    status: rival ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "this shop",
    errorBody: "The other shops are still listed. Try again to see this one.",
    lines: 5,
    emptyTitle: "No shop to show",
    emptyBody: "Shops appear here once the map search has listed them.",
  });
  if (state || !rival) return state;
  const read = rival.depth === "read";
  // "$6.77 (own menu)" -> the figure and the note beside it; a price in another shape is shown whole
  const price = rival.price ? (rival.price.match(/^(\$+[\d.,]*)\s*(.*)$/) ?? ["", rival.price, ""]) : null;
  return (
    <Sheet as="article">
      <h3 className="text-h3 [overflow-wrap:anywhere]">{rival.name}</h3>
      {/* the same mark the shop has on the map, beside its group's name */}
      <p className="mt-1 flex items-center gap-2 text-muted">
        <ShopMark group={rival.group} kind={read ? "read" : "listed"} />
        {groupLabel}
      </p>
      <ul className="mt-4 flex flex-wrap gap-x-5 gap-y-2">
        <li>
          <StatChip icon={Star} value={rival.stars === null ? null : oneDecimal(rival.stars)} label={rival.reviews === null ? "stars" : `stars from ${count(rival.reviews)} Google reviews`} />
        </li>
        <li>
          {price ? (
            <span className="inline-flex items-center gap-1.5">
              <Tag aria-hidden="true" className="size-4 shrink-0 text-info" strokeWidth={1.75} />
              <span className="[overflow-wrap:anywhere]">
                <span className="num font-medium">{price[1]}</span>
                {price[2] ? <span className="text-muted"> {price[2]}</span> : null}
              </span>
            </span>
          ) : (
            <StatChip icon={Tag} value={null} />
          )}
        </li>
        <li className="inline-flex items-center gap-1.5">
          <Clock aria-hidden="true" className="size-4 text-info" strokeWidth={1.75} />
          {rival.hours_text ?? <span className="text-muted">Hours not known</span>}
        </li>
        {rival.distance_text ? (
          <li className="inline-flex items-center gap-1.5">
            <MapPin aria-hidden="true" className="size-4 text-info" strokeWidth={1.75} />
            {rival.distance_text}
          </li>
        ) : null}
      </ul>

      {read ? (
        <>
          <div className="ruled mt-5 grid gap-x-8 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
            <div className="py-4">
              <p className="label inline-flex items-center gap-1.5">
                <Heart aria-hidden="true" className="size-4 text-good" strokeWidth={1.75} />
                What people love
              </p>
              {rival.loves.length > 0 ? (
                <ul className="mt-2 grid gap-1.5">
                  {rival.loves.map((x) => (
                    <li key={x} className="[overflow-wrap:anywhere]">{sentenceCase(x)}</li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-muted">Nothing came up often enough to name.</p>
              )}
            </div>
            <div className="ruled py-4 sm:border-t-0 lg:border-t xl:border-t-0">
              <p className="label inline-flex items-center gap-1.5">
                <MessageCircle aria-hidden="true" className="size-4 text-risk" strokeWidth={1.75} />
                What they complain about
              </p>
              {rival.complaints.length > 0 ? (
                <ul className="mt-2 grid gap-1.5">
                  {rival.complaints.map((x) => (
                    <li key={x} className="[overflow-wrap:anywhere]">{sentenceCase(x)}</li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-muted">No complaint came up often enough to name.</p>
              )}
            </div>
          </div>
          <div className="ruled grid gap-x-6 gap-y-2 py-4 sm:grid-cols-[10rem_1fr]">
            <p className="label">{recentDays ? `Last ${recentDays} days` : "Recent reviews"}</p>
            <div className="min-w-0">
              <StatusBadge value={rival.status} label={rival.status_label} flukeLine={rival.fluke?.sentence ?? null} />
              {!rival.fluke ? <p className="mt-1.5 text-small text-muted">{rival.status_plain}</p> : null}
            </div>
          </div>
          {rival.excerpts.length > 0 ? (
            <ul className="ruled grid gap-4 py-4">
              {rival.excerpts.map((e) => (
                <li key={e.text}>
                  <QuoteCard excerpt={e} variant="inline" />
                </li>
              ))}
            </ul>
          ) : null}
        </>
      ) : (
        <p className="ruled mt-5 py-4 text-muted">{rival.status_plain}</p>
      )}
      {/* the proof: which reviews were counted, the rating the groups use, and where to read the reviews */}
      <Disclosure label="Why we say this">
        <dl>
          {rival.window ? (
            <div className="ruled py-2.5">
              <dt className="label">Reviews we counted</dt>
              <dd className="text-muted">{rival.window.text}</dd>
            </div>
          ) : null}
          {rival.stars !== null ? (
            <div className="ruled flex flex-wrap items-baseline justify-between gap-x-4 py-2.5">
              <dt>Google rating</dt>
              <dd className="num">{oneDecimal(rival.stars)}</dd>
            </div>
          ) : null}
          {rival.adjusted_stars !== null ? (
            <div className="ruled py-2.5">
              <div className="flex flex-wrap items-baseline justify-between gap-x-4">
                <dt>Rating, adjusted for how many reviews it has</dt>
                <dd className="num">{rival.adjusted_stars.toFixed(2)}</dd>
              </div>
              <p className="mt-1 text-small text-muted">Its group uses this figure, so a handful of reviews cannot carry a high rating.</p>
            </div>
          ) : null}
        </dl>
        {rival.links.length > 0 ? (
          <>
            <p className="label mt-3">Sources</p>
            <SourceList sources={rival.links} className="mt-1" />
          </>
        ) : null}
      </Disclosure>
    </Sheet>
  );
}

/** A group of shops by how popular and how well rated: its name, what puts a shop in it, and the shops. */
export function RivalGroup({ group, children, status = "ready", onRetry }: { group: Group | null; children?: ReactNode } & StateProps) {
  const state = stateView({
    status: group ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "this group of shops",
    emptyTitle: "No shops in this group",
    emptyBody: "Every listed shop falls in another group.",
    framed: false,
  });
  if (state || !group) return state;
  return (
    <section className="min-w-0">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 className="text-h2">{group.label}</h2>
        <p className="text-muted">
          <span className="num font-medium text-strong">{group.count}</span> {group.count === 1 ? "shop" : "shops"}
        </p>
      </div>
      <p className="mt-1 max-w-[60ch] text-muted">{group.meaning}</p>
      {group.count === 0 ? (
        <EmptyState title="No shops in this group" className="mt-4">
          Every listed shop falls in another group.
        </EmptyState>
      ) : (
        <div className="mt-5 grid gap-5 lg:grid-cols-2">{children}</div>
      )}
    </section>
  );
}

/** The shops whose reviews we read, one compact row each: the name, the Google rating, and its recent status. */
export function ReadShopsList({ shops, title, note, status = "ready", onRetry }: { shops: Rival[]; title: string; note?: string } & StateProps) {
  const state = stateView({
    status: shops.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the shops we read",
    lines: 4,
    emptyTitle: "No shop’s reviews were read",
    emptyBody: "The report reads the shops with the most reviews. None was read in this run.",
    framed: false,
    bare: true,
  });
  if (state) return state;
  return (
    <div className="min-w-0">
      <h2 className="text-h3">{title}</h2>
      {note ? <p className="mt-1 max-w-[60ch] text-muted">{note}</p> : null}
      <ListRows className="mt-3">
        {shops.map((s) => (
          <ListRow
            key={s.id}
            lead={<ShopMark group={s.group} kind="read" />}
            title={s.name}
            line={
              <span className="flex flex-wrap items-center gap-x-3 gap-y-0.5">
                <StatChip icon={Star} value={s.stars === null ? null : oneDecimal(s.stars)} label={s.reviews === null ? undefined : `(${count(s.reviews)})`} />
                {s.distance_text ? <span>{s.distance_text}</span> : null}
              </span>
            }
            value={<StatusBadge value={s.status} label={s.status_label} />}
          />
        ))}
      </ListRows>
    </div>
  );
}

type Row = Pick<Rival | NearbyShop, "id" | "name" | "stars" | "reviews" | "distance_text" | "links"> & { group?: ShopGroup | null };

/** The shops we listed but did not read, as compact rows: name, rating, distance, a map link. */
export function MoreShopsList({
  shops,
  title,
  note,
  bare = false,
  scroll = false,
  outside = false,
  status = "ready",
  onRetry,
}: {
  shops: Row[];
  title: string;
  note?: string;
  /** Shops past the area's edge: each takes the neutral dashed mark. */
  outside?: boolean;
  /** Inside a sheet (beside the map): no frame of its own. */
  bare?: boolean;
  /** Keep the list as tall as the map beside it and scroll the rest. */
  scroll?: boolean;
} & StateProps) {
  const state = stateView({
    status: shops.length > 0 ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the list of shops",
    lines: 4,
    emptyTitle: "No other shops listed",
    emptyBody: "The map search listed no shop beyond the ones above.",
    framed: !bare,
    bare: true,
  });
  if (state) return state;
  const Frame = bare ? "div" : Sheet;
  return (
    <Frame className="min-w-0">
      <h3 className="text-h3">{title}</h3>
      {note ? <p className="mt-1 max-w-[60ch] text-muted">{note}</p> : null}
      <ListRows
        className={scroll ? "mt-4 max-h-[26rem] overflow-y-auto overscroll-contain border-b border-border lg:max-h-[30rem]" : "mt-4"}
        tabIndex={scroll ? 0 : undefined}
        aria-label={scroll ? `${title}, scrolls` : undefined}
      >
        {shops.map((s) => {
          const map = mapLink(s.links);
          return (
            <ListRow
              key={s.id}
              lead={<ShopMark group={s.group} kind={outside ? "nearby" : "listed"} />}
              title={s.name}
              line={
                <span className="flex flex-wrap items-center gap-x-3 gap-y-0.5">
                  <StatChip icon={Star} value={s.stars === null ? null : oneDecimal(s.stars)} label={s.reviews === null ? undefined : `(${count(s.reviews)})`} />
                  <span className="inline-flex items-center gap-1.5 [overflow-wrap:anywhere]">
                    <MapPin aria-hidden="true" className="size-4 shrink-0 text-info" strokeWidth={1.75} />
                    {s.distance_text ?? "Distance not known"}
                  </span>
                </span>
              }
              value={
                map ? (
                  <a href={map.url} target="_blank" rel="noreferrer" className="link inline-flex min-h-11 items-center gap-1.5" aria-label={`${s.name} on the map (opens in a new tab)`}>
                    Map
                    <ExternalLink aria-hidden="true" className="size-3.5" />
                  </a>
                ) : (
                  <span className="text-muted">No link</span>
                )
              }
            />
          );
        })}
      </ListRows>
    </Frame>
  );
}
