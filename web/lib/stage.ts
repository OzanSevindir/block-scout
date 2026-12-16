// When Home's stage arrives: once, the first time a quarter of it is in view. On a laptop that is at load; on a
// phone, where the stage starts below the fold, it is when the reader scrolls to it. Until then its pieces wait
// unseen (.stage-watch), and the one who hides them is the one who shows them (.stage-in): without script, on a
// later visit of the same browser session and under reduced motion nothing is ever hidden.
//
// The function is written to stand alone: ChatAnswer prints it into the page right after the stage, so it runs
// before the first paint and before React; StageDrift calls it too, for a Home reached by moving between pages
// (React does not run a script it inserts). It runs once per stage.
export function watchStage(stage: HTMLElement | null): void {
  type Marked = HTMLElement & { bsStage?: boolean };
  const el = stage as Marked | null;
  if (!el || el.bsStage) return;
  el.bsStage = true;
  if (!document.documentElement.classList.contains("chat-first") || el.classList.contains("chat-seen")) return;
  if (!("IntersectionObserver" in window) || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  el.classList.add("stage-watch");
  const seen = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          el.classList.add("stage-in");
          seen.disconnect();
        }
      }
    },
    { threshold: 0.25 },
  );
  seen.observe(el);
}

/** The same function as a script for the server's HTML: it watches the element it is printed in. */
export const STAGE_SCRIPT = `(${watchStage.toString()})(document.currentScript.parentElement)`;
