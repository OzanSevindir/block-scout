// The Figures Only Rule: in a phrase such as "14 of every 100" or "$6.77 (own menu)", the digits go in the
// mono face and the words stay in the text face.
import { Fragment } from "react";

export function Figures({ text, strong = true }: { text: string; strong?: boolean }) {
  const parts = text.split(/(\$?\d(?:[\d,.:]*\d)?%?)/);
  return (
    <>
      {parts.map((p, i) =>
        i % 2 === 1 ? (
          <span key={i} className={strong ? "figure font-medium" : "figure"}>
            {p}
          </span>
        ) : (
          <Fragment key={i}>{p}</Fragment>
        ),
      )}
    </>
  );
}
