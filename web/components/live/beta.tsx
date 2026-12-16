// Live runs are new: everything that starts one carries a small "Beta" tag, and the keys dialog and Home say
// where to report a problem. Word and frame, no colour of its own: the tag is a label, not a state.
import { ExternalLink } from "lucide-react";
import { cx } from "@/lib/format";
import { ISSUES_URL } from "@/lib/site";

export function BetaTag({ className }: { className?: string }) {
  return (
    <span className={cx("inline-flex shrink-0 items-center rounded-chip border border-border-strong px-1.5 text-small leading-5 font-medium text-muted", className)}>
      Beta
    </span>
  );
}

/** "Live runs are new. If something breaks, tell us", with the repo's issues behind "tell us". */
export function BetaLine({ className }: { className?: string }) {
  return (
    <p className={cx("text-small text-muted", className)}>
      Live runs are new. If something breaks,{" "}
      {/* the link and its mark stay on one line */}
      <a href={ISSUES_URL} target="_blank" rel="noreferrer" className="link whitespace-nowrap text-strong">
        tell us
        <ExternalLink aria-hidden="true" className="ml-0.5 inline size-3.5 align-[-0.1em]" />
        <span className="sr-only">(opens in a new tab)</span>
      </a>
      .
    </p>
  );
}
