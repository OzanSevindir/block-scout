// Figures: in a phrase such as "14 of every 100" or "$6.77 (own menu)", the digits keep the text face with
// tabular figures (.num) and can be set a weight heavier. A figure that stands alone (a table cell, a big stat)
// is set the same way: there is one face for figures, and no mono.
import { Fragment } from "react";

export function Figures({ text, strong = true }: { text: string; strong?: boolean }) {
  const parts = text.split(/(\$?\d(?:[\d,.:]*\d)?%?)/);
  return (
    <>
      {parts.map((p, i) =>
        i % 2 === 1 ? (
          <span key={i} className={strong ? "num font-medium" : "num"}>
            {p}
          </span>
        ) : (
          <Fragment key={i}>{p}</Fragment>
        ),
      )}
    </>
  );
}

/** A figure that stands alone: a table cell, a big stat. The text face with tabular figures, like every figure. */
export function Num({ children, className }: { children: string; className?: string }) {
  return <span className={className ? `num ${className}` : "num"}>{children}</span>;
}
