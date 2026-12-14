"use client";

// A small panel that opens from a chip or a line of text: by pointing at it, pressing it, or with Enter.
// It carries the detail behind a short label (how sure we are, what a slider setting is).
import type { ReactNode } from "react";
import { Popover } from "@base-ui/react/popover";
import { cx } from "@/lib/format";

export function Hint({
  trigger,
  triggerClassName,
  title,
  children,
}: {
  /** What is always on screen. It must make sense on its own: the panel only adds detail. */
  trigger: ReactNode;
  triggerClassName?: string;
  /** The panel's first line, read as its name. */
  title: ReactNode;
  children?: ReactNode;
}) {
  return (
    <Popover.Root>
      <Popover.Trigger
        openOnHover
        delay={150}
        className={cx(
          // 32 pixels to the eye, 44 to the finger: the pseudo-element extends the hit area
          "press relative inline-flex min-h-8 max-w-full cursor-pointer items-center gap-2 after:absolute after:inset-x-0 after:-inset-y-1.5",
          triggerClassName,
        )}
      >
        {trigger}
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Positioner sideOffset={8} align="start" className="z-50">
          <Popover.Popup className="w-[min(20rem,calc(100vw-2rem))] rounded-panel border border-rule-strong bg-sheet p-4 text-small shadow-overlay transition-[opacity,transform] duration-(--duration-base) ease-expo data-[ending-style]:opacity-0 data-[starting-style]:-translate-y-1 data-[starting-style]:opacity-0">
            <Popover.Title render={<p />} className="font-sans text-body font-medium">
              {title}
            </Popover.Title>
            {children}
          </Popover.Popup>
        </Popover.Positioner>
      </Popover.Portal>
    </Popover.Root>
  );
}
