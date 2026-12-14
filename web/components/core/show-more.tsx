"use client";

// "Show more": the rest of a list, opened in place. A screen shows a handful of cards; the others wait here.
// When it opens, focus moves to the new content, so a keyboard or screen-reader user lands on what appeared.
import { Children, useEffect, useRef, useState, type ReactNode } from "react";
import { ChevronDown } from "lucide-react";
import { buttonSecondary } from "@/components/core/states";
import { cx } from "@/lib/format";

export function ShowMore({
  more,
  less,
  children,
  className,
}: {
  /** What the button says when closed: it names what will appear ("Show the other 4 shops we read"). */
  more: string;
  /** What it says when open. */
  less: string;
  children: ReactNode;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const region = useRef<HTMLDivElement>(null);
  const opened = useRef(false);
  useEffect(() => {
    if (open && opened.current) region.current?.focus({ preventScroll: true });
  }, [open]);
  return (
    <>
      <div ref={region} tabIndex={-1} className={cx("outline-none", className, open ? "set-down" : "js:hidden")}>
        {children}
      </div>
      {/* without script the content above is simply shown, and the button that could not work is not */}
      <p className="mt-5 nojs:hidden">
        <button
          type="button"
          aria-expanded={open}
          className={buttonSecondary}
          onClick={() => {
            opened.current = true;
            setOpen((o) => !o);
          }}
        >
          {open ? less : more}
          <ChevronDown aria-hidden="true" className={cx("size-4 transition-transform duration-(--duration-base) ease-expo", open && "rotate-180")} />
        </button>
      </p>
    </>
  );
}

/**
 * A grid of cards that shows the first one on a phone and the first two from a laptop up, with the rest opened
 * in place. Every card is in the page from the start, so nothing is rendered twice.
 */
export function ShowRest({ more, less, children, className }: { more: string; less: string; children: ReactNode; className?: string }) {
  const [open, setOpen] = useState(false);
  const region = useRef<HTMLDivElement>(null);
  const cards = Children.count(children);
  return (
    <>
      <div
        ref={region}
        tabIndex={-1}
        className={cx("outline-none", className, open ? "set-down-rest" : "js:[&>*:nth-child(n+3)]:hidden js:max-lg:[&>*:nth-child(2)]:hidden")}
      >
        {children}
      </div>
      {/* with one card there is nothing more to show; with two, only a phone hides one; without script all show */}
      <p className={cx("mt-5 nojs:hidden", cards <= 1 && "hidden", cards === 2 && "lg:hidden")}>
        <button
          type="button"
          aria-expanded={open}
          className={buttonSecondary}
          onClick={() => {
            setOpen((o) => !o);
            if (!open) region.current?.focus({ preventScroll: true });
          }}
        >
          {open ? less : more}
          <ChevronDown aria-hidden="true" className={cx("size-4 transition-transform duration-(--duration-base) ease-expo", open && "rotate-180")} />
        </button>
      </p>
    </>
  );
}
