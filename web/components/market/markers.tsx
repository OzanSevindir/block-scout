// The marks a shop takes on the map, in the list beside it and in the legend: one hue and one shape per group
// of shops, filled when we read its reviews and an outline when it is only listed. A shop just outside the area
// is neutral with a dashed ring. Shape and fill carry the meaning; the hue repeats it.
import { cx } from "@/lib/format";

export type ShopGroup = "strong_popular" | "loved_small" | "busy_slipping" | "struggling";
export type MarkShape = "circle" | "square" | "triangle" | "diamond";
/** read: we read its reviews. listed: on the map only. nearby: just outside the area. */
export type MarkKind = "read" | "listed" | "nearby";

/** Each group's shape and the token of its hue. A shop in no group (not rated) is a neutral circle. */
export const GROUP_MARK: Record<ShopGroup, { shape: MarkShape; token: "--chart-1" | "--chart-2" | "--chart-3" | "--chart-4" }> = {
  strong_popular: { shape: "circle", token: "--chart-2" }, // bluish green
  loved_small: { shape: "square", token: "--chart-4" }, // sky
  busy_slipping: { shape: "triangle", token: "--chart-1" }, // vermilion
  struggling: { shape: "diamond", token: "--chart-3" }, // ochre
};
export const NO_GROUP_MARK: { shape: MarkShape; token: "--border-strong" } = { shape: "circle", token: "--border-strong" };

export function markOf(group: ShopGroup | null | undefined) {
  return (group && GROUP_MARK[group]) || NO_GROUP_MARK;
}

/** A shape as an SVG path round (c, c) that fits a box of 2r: the same outline for the page and for the map's canvas. */
export function shapePath(shape: MarkShape, c: number, r: number): string {
  const f = (n: number) => n.toFixed(2);
  if (shape === "circle") return `M${f(c - r)},${f(c)}a${f(r)},${f(r)} 0 1,0 ${f(2 * r)},0a${f(r)},${f(r)} 0 1,0 ${f(-2 * r)},0Z`;
  if (shape === "square") {
    const h = r * 0.88;
    return `M${f(c - h)},${f(c - h)}H${f(c + h)}V${f(c + h)}H${f(c - h)}Z`;
  }
  if (shape === "triangle") return `M${f(c)},${f(c - r)}L${f(c + r)},${f(c + r * 0.8)}L${f(c - r)},${f(c + r * 0.8)}Z`;
  return `M${f(c)},${f(c - r * 1.08)}L${f(c + r * 1.08)},${f(c)}L${f(c)},${f(c + r * 1.08)}L${f(c - r * 1.08)},${f(c)}Z`;
}

/** What a mark is made of, in pixels: its size, its ring and the white halo that keeps it readable on a park or a road. */
export const MARK = { read: 14, listed: 12, ring: 2.5, halo: 2 } as const;

/** A shop's mark as a small drawing: filled (reviews read), a ring (listed only), or a dashed neutral ring (just outside). */
export function ShopMark({ group, kind, className }: { group?: ShopGroup | null; kind: MarkKind; className?: string }) {
  const mark = kind === "nearby" ? { ...markOf(group), token: "--border-strong" as const } : markOf(group);
  const size = kind === "read" ? MARK.read : MARK.listed;
  const box = size + 2 * MARK.halo;
  const c = box / 2;
  const colour = `var(${mark.token})`;
  return (
    <svg aria-hidden="true" width={box} height={box} viewBox={`0 0 ${box} ${box}`} className={cx("shrink-0", className)}>
      {/* the halo */}
      <path d={shapePath(mark.shape, c, size / 2)} fill="var(--page)" stroke="var(--page)" strokeWidth={2 * MARK.halo} strokeLinejoin="round" />
      {kind === "read" ? (
        <path d={shapePath(mark.shape, c, size / 2)} fill={colour} />
      ) : (
        <path
          d={shapePath(mark.shape, c, size / 2 - MARK.ring / 2)}
          fill="var(--page)"
          stroke={colour}
          strokeWidth={kind === "nearby" ? 2 : MARK.ring}
          strokeDasharray={kind === "nearby" ? "2.6 2.2" : undefined}
          strokeLinejoin="round"
        />
      )}
    </svg>
  );
}

/** The area's edge as the legend draws it: a dashed cobalt line. */
export function EdgeMark({ className }: { className?: string }) {
  return (
    <svg aria-hidden="true" width="22" height="10" viewBox="0 0 22 10" className={cx("shrink-0", className)}>
      <line x1="1" y1="5" x2="21" y2="5" stroke="var(--cobalt)" strokeWidth="2.5" strokeDasharray="5 3.5" />
    </svg>
  );
}

/** A place in the ranking: a white 24-pixel circle with the number, on the map, on a card and in the table.
 *  Picked, it turns solid cobalt with a white number. A rank that rests on few shops has a dashed edge. */
export function RankBadge({
  rank,
  picked = false,
  thin = false,
  className,
  style,
}: {
  rank: number;
  picked?: boolean;
  thin?: boolean;
  className?: string;
  style?: React.CSSProperties;
}) {
  return (
    <span style={style} className={cx("rank-badge", picked && "rank-badge-picked", thin && !picked && "border-dashed", className)}>
      <span className="sr-only">Rank </span>
      {rank}
    </span>
  );
}
