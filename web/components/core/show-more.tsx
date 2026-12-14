"use client";

// "Show more": the rest of a list, opened in place. A screen shows a handful of cards; the others wait here.
// When it opens, focus moves to the new content, so a keyboard or screen-reader user lands on what appeared.
import { useEffect, useRef, useState, type ReactNode } from "react";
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
      <div ref={region} hidden={!open} tabIndex={-1} className={cx("outline-none", className)}>
        {children}
      </div>
      <p className="mt-5">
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
