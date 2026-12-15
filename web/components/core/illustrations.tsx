// Three spot illustrations: line drawings in cobalt and muted text, drawn in the page itself. They say nothing a
// reader needs (each is hidden from a screen reader): they give How it works and the empty states a face.
import { cx } from "@/lib/format";

export type Spot = "reviews" | "stars" | "shop";

const frame = { fill: "none", strokeWidth: 2, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
const muted = { ...frame, stroke: "var(--text-muted)" };
const cobalt = { ...frame, stroke: "var(--cobalt)" };

/** Reading reviews: two speech bubbles, one of them read through a magnifying glass. */
function Reviews() {
  return (
    <>
      <path {...muted} d="M14 22h50a6 6 0 0 1 6 6v22a6 6 0 0 1-6 6H38l-12 10V56H14a6 6 0 0 1-6-6V28a6 6 0 0 1 6-6Z" />
      <path {...muted} d="M20 34h22M20 44h14" />
      <path {...muted} d="M78 30h22a6 6 0 0 1 6 6v18a6 6 0 0 1-6 6h-4v8l-9-8" strokeDasharray="1 6" />
      <circle {...cobalt} cx="62" cy="58" r="15" />
      <path {...cobalt} d="m73 69 14 14" />
      <path {...cobalt} d="M55 55h14M55 62h8" />
    </>
  );
}

/** Weighing stars: a balance with a star on one pan and a small weight on the other. */
function Stars() {
  return (
    <>
      <path {...muted} d="M60 18v66M40 84h40" />
      <path {...muted} d="M22 32h76" />
      <path {...muted} d="M22 32 10 58h24L22 32ZM98 32 86 58h24L98 32Z" />
      <path {...muted} d="M10 58a12 6 0 0 0 24 0M86 58a12 6 0 0 0 24 0" />
      <circle {...muted} cx="60" cy="18" r="3" />
      <path {...cobalt} d="m22 6 2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L22 20.8l-5.8 3.1 1.1-6.5-4.7-4.6 6.5-.9L22 6Z" />
      <rect {...cobalt} x="92" y="12" width="12" height="12" rx="2" />
    </>
  );
}

/** A storefront: an awning, a window and a cobalt door. */
function Shop() {
  return (
    <>
      <path {...muted} d="M14 40v44h92V40" />
      <path {...muted} d="M8 40 18 16h84l10 24" />
      <path {...muted} d="M8 40a13 9 0 0 0 26 0 13 9 0 0 0 26 0 13 9 0 0 0 26 0 13 9 0 0 0 26 0" />
      <rect {...muted} x="24" y="54" width="34" height="20" rx="2" />
      <path {...muted} d="M4 84h112" />
      <rect {...cobalt} x="70" y="54" width="22" height="30" rx="2" />
      <path {...cobalt} d="M86 70v2" />
    </>
  );
}

export function Illustration({ spot, className }: { spot: Spot; className?: string }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 120 92" className={cx("h-auto w-24 shrink-0", className)}>
      {spot === "reviews" ? <Reviews /> : spot === "stars" ? <Stars /> : <Shop />}
    </svg>
  );
}
