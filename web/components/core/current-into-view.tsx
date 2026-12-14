"use client";

// On a phone the menu scrolls sideways. This brings the current screen's link into view once, so the
// owner always sees where they are.
import { useEffect, useRef } from "react";

export function CurrentIntoView() {
  const mark = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const nav = mark.current?.closest("nav");
    const here = nav?.querySelector<HTMLElement>('[aria-current="page"]');
    if (nav && here) nav.scrollLeft = Math.max(0, here.offsetLeft - (nav.clientWidth - here.offsetWidth) / 2);
  }, []);
  return <span ref={mark} hidden />;
}
