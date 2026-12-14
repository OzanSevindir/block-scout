"use client";

// On a phone the menu scrolls sideways. This brings the current screen's link to the left edge once, so the
// owner always sees where they are and no label is cut mid-word, and fades whichever edge has more to scroll.
import { useEffect, useRef } from "react";

const FADE = "2.5rem";

export function CurrentIntoView() {
  const mark = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const nav = mark.current?.closest("nav");
    if (!nav) return;
    const fade = () => {
      const left = nav.scrollLeft > 2;
      const right = nav.scrollLeft + nav.clientWidth < nav.scrollWidth - 2;
      const mask = left || right ? `linear-gradient(to right, ${left ? "transparent, black " + FADE : "black"}, ${right ? "black calc(100% - " + FADE + "), transparent" : "black"})` : "none";
      nav.style.maskImage = mask;
      nav.style.webkitMaskImage = mask;
    };
    const here = nav.querySelector<HTMLElement>('[aria-current="page"]')?.closest("li");
    if (here && nav.scrollWidth > nav.clientWidth) {
      // where each item starts, in the menu's own scroll coordinates
      const edge = nav.getBoundingClientRect().left - nav.scrollLeft;
      const starts = Array.from(nav.querySelectorAll("li")).map((li) => li.getBoundingClientRect().left - edge);
      const want = here.getBoundingClientRect().left - edge;
      const most = nav.scrollWidth - nav.clientWidth;
      // an item near the end cannot reach the left edge: start instead at the last item that can, so none is cut
      nav.scrollLeft = want <= most ? want : Math.max(0, ...starts.filter((s) => s <= most));
    }
    fade();
    nav.addEventListener("scroll", fade, { passive: true });
    window.addEventListener("resize", fade);
    return () => {
      nav.removeEventListener("scroll", fade);
      window.removeEventListener("resize", fade);
    };
  }, []);
  return <span ref={mark} hidden />;
}
