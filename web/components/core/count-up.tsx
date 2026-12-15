"use client";

// A number that counts up once, the first time it scrolls into view: 400 ms from nothing to its value. The value
// is in the server's HTML and is what a screen reader reads; under reduced motion, without script or on a later
// change of the value it is simply shown. While it counts, the figure is written straight into its own box (no
// re-render, and the box keeps its width), so the count costs the page nothing.
import { useEffect, useRef } from "react";
import { count } from "@/lib/format";

export function CountUp({
  value,
  format = count,
  className,
}: {
  value: number;
  /** How the number is written; a whole number with its thousands comma unless said otherwise. A server page leaves it out. */
  format?: (n: number) => string;
  className?: string;
}) {
  const figure = useRef<HTMLSpanElement>(null);
  const played = useRef(false);
  const shown = format(value);
  // what the box should read once the count is over, whatever the value has become meanwhile
  const latest = useRef(shown);
  useEffect(() => {
    latest.current = shown;
  }, [shown]);
  useEffect(() => {
    const node = figure.current;
    if (!node || played.current) return;
    played.current = true;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || typeof IntersectionObserver === "undefined") return;
    let frame = 0;
    // the figure's own text node is written to, never replaced, so a later render still finds it
    const write = (text: string) => {
      if (node.firstChild) node.firstChild.nodeValue = text;
    };
    const seen = new IntersectionObserver((entries) => {
      if (!entries.some((x) => x.isIntersecting)) return;
      seen.disconnect();
      // the token may come back as "400ms" or as ".4s"
      const token = getComputedStyle(document.documentElement).getPropertyValue("--duration-arrive").trim();
      const ms = (token.endsWith("ms") ? parseFloat(token) : parseFloat(token) * 1000) || 400;
      // the clock starts at the first frame: a frame's own time can be earlier than the moment it was asked for
      let from: number | null = null;
      const step = (now: number) => {
        from ??= now;
        const t = Math.min(1, Math.max(0, (now - from) / ms));
        // ease out: fast first, settling on the value
        write(t >= 1 ? latest.current : format(Math.round(value * (1 - (1 - t) ** 3))));
        if (t < 1) frame = requestAnimationFrame(step);
      };
      frame = requestAnimationFrame(step);
    });
    seen.observe(node);
    return () => {
      seen.disconnect();
      cancelAnimationFrame(frame);
      write(latest.current);
    };
    // once: a later change of the value (the owner typing their rent) is shown at once
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return (
    <span className={className}>
      {/* its own box, as wide as the value: the digits change inside it and nothing round it moves */}
      <span ref={figure} aria-hidden="true" className="inline-block [contain:content]" style={{ minWidth: `${shown.length}ch` }}>
        {shown}
      </span>
      <span className="sr-only">{shown}</span>
    </span>
  );
}
