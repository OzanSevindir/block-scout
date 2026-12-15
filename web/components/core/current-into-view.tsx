"use client";

// On a phone the report bar scrolls sideways. This brings the current screen's link wholly into view once, so the
// owner always sees where they are, and fades whichever edge has more to scroll.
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
      // bring the current screen wholly into view, clear of the fade at either edge, moving the bar as little as that takes
      const pad = parseFloat(getComputedStyle(document.documentElement).fontSize) * 2.5;
      const box = nav.getBoundingClientRect();
      const item = here.getBoundingClientRect();
      const most = nav.scrollWidth - nav.clientWidth;
      if (item.right > box.right - pad) nav.scrollLeft = Math.min(most, nav.scrollLeft + item.right - (box.right - pad));
      else if (item.left < box.left + pad && nav.scrollLeft > 0) nav.scrollLeft = Math.max(0, nav.scrollLeft - (box.left + pad - item.left));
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
