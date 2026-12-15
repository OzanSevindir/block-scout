"use client";

// On a phone the report bar scrolls sideways. This brings the current screen's link wholly into view once, so the
// owner always sees where they are, and fades whichever edge has more to scroll. It also places the bar's one
// cobalt line under the current screen: the line starts where the last screen's stood and slides over (the
// stylesheet's transition; under reduced motion it is simply there).
import { useEffect, useRef } from "react";

const FADE = "2.5rem";
// where the line stood on the screen you came from; each screen draws its own bar, so this is what joins them
let lineWas: { x: number; w: number } | null = null;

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
      // bring the current screen wholly into view, clear of the fade at either edge, moving the bar as little as that takes
      const pad = parseFloat(getComputedStyle(document.documentElement).fontSize) * 2.5;
      const box = nav.getBoundingClientRect();
      const item = here.getBoundingClientRect();
      const most = nav.scrollWidth - nav.clientWidth;
      if (item.right > box.right - pad) nav.scrollLeft = Math.min(most, nav.scrollLeft + item.right - (box.right - pad));
      else if (item.left < box.left + pad && nav.scrollLeft > 0) nav.scrollLeft = Math.max(0, nav.scrollLeft - (box.left + pad - item.left));
    }
    fade();
    // the line under the current screen
    const line = nav.querySelector<HTMLElement>(".bar-line");
    const link = nav.querySelector<HTMLElement>('[aria-current="page"]');
    const place = (at: { x: number; w: number }) => {
      line?.style.setProperty("--bar-x", `${at.x}px`);
      line?.style.setProperty("--bar-w", String(at.w));
    };
    const settle = () => {
      const item = link?.closest("li");
      if (!line || !item) return null;
      const at = { x: item.offsetLeft, w: item.offsetWidth };
      place(at);
      return at;
    };
    if (line && link) {
      const from = lineWas;
      if (!from) {
        // the first screen of a visit: the line is simply there, it has nowhere to slide from
        line.style.transition = "none";
        settle();
        void line.offsetWidth;
        line.style.transition = "";
      }
      if (from) {
        // start where the last screen's line stood, then let the transition carry it over
        line.style.transition = "none";
        place(from);
        void line.offsetWidth;
        line.style.transition = "";
      }
      lineWas = settle();
    }
    const resized = () => {
      fade();
      lineWas = settle() ?? lineWas;
    };
    nav.addEventListener("scroll", fade, { passive: true });
    window.addEventListener("resize", resized);
    return () => {
      nav.removeEventListener("scroll", fade);
      window.removeEventListener("resize", resized);
    };
  }, []);
  return <span ref={mark} hidden />;
}
