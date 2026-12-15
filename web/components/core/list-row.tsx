// One row for every list: a leading badge, icon or marker; a title; one muted line; a trailing value, right
// aligned; a hairline between rows. Its padding is one unit tall to two wide and grows with the screen
// (--row-y and --row-x in globals.css). Inside a card the rows reach the card's two edges.
import type { ReactNode } from "react";
import { cx } from "@/lib/format";

/** The list itself. `as="ol"` when the order is the point. */
export function ListRows({
  as: Tag = "ul",
  children,
  className,
  ...rest
}: { as?: "ul" | "ol"; children: ReactNode; className?: string } & React.HTMLAttributes<HTMLElement>) {
  return (
    <Tag className={cx("rows", className)} {...rest}>
      {children}
    </Tag>
  );
}

export function ListRow({
  lead,
  title,
  line,
  value,
  children,
  picked = false,
  top = false,
  className,
  ...rest
}: {
  /** A badge, an icon tile or a map marker. */
  lead?: ReactNode;
  title: ReactNode;
  /** One muted line under the title. */
  line?: ReactNode;
  /** The trailing value, right aligned: a figure, a chip or a link. */
  value?: ReactNode;
  /** What the row holds below its first line: a bar, a sentence, a drawer. */
  children?: ReactNode;
  /** Selected: a two-pixel cobalt ring inside the row, never a fill. */
  picked?: boolean;
  /** The lead sits at the top of a tall row instead of at its middle. */
  top?: boolean;
  className?: string;
} & Omit<React.LiHTMLAttributes<HTMLLIElement>, "title" | "value">) {
  return (
    <li className={cx("row flex min-w-0 gap-x-3", top || children ? "items-start" : "items-center", picked && "row-picked", className)} {...rest}>
      {lead ? <span className="inline-flex shrink-0">{lead}</span> : null}
      <div className="min-w-0 flex-1">
        {/* the value stays on the title's line while there is room, and drops under it on a narrow row */}
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
          <div className="min-w-0 flex-[1_1_9rem]">
            <div className="font-medium text-strong [overflow-wrap:anywhere]">{title}</div>
            {line ? <div className="text-small text-muted [overflow-wrap:anywhere]">{line}</div> : null}
          </div>
          {value ? <div className="min-w-0 text-right">{value}</div> : null}
        </div>
        {children ? <div className="mt-1 min-w-0">{children}</div> : null}
      </div>
    </li>
  );
}
