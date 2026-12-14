// Figures in a sentence: in a phrase such as "14 of every 100" or "$6.77 (own menu)", the digits keep the
// text face with tabular figures (.num) and can be set a weight heavier. The mono face is kept for figures
// that stand alone: a table cell, a big stat. There a thousands comma would open a gap as wide as a digit,
// so Mono pulls it in.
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

/** A stand-alone figure in the mono face, with its thousands commas pulled in: "14,775", not "14 , 775". */
export function Mono({ children, className }: { children: string; className?: string }) {
  const parts = children.split(",");
  return (
    <span className={className ? `figure ${className}` : "figure"}>
      {parts.map((p, i) => (
        <Fragment key={i}>
          {i > 0 ? <span className="-mx-[0.14em]">,</span> : null}
          {p}
        </Fragment>
      ))}
    </span>
  );
}
