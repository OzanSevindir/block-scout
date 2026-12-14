"use client";

// How the sample report was made, replayed: its steps tick by in about six seconds, then the report opens
// from a button. Nobody has to wait: the way past it sits beside the title from the first second.
import { useEffect, useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { BUILD_STEPS, ProgressStory } from "@/components/core/progress-story";
import { buttonSecondary } from "@/components/core/states";

// the same steps in the sample's words: it is not the reader's report, and not their area
const SAMPLE_STEPS = BUILD_STEPS.map((s) => s.replace("your area", "the area").replace("your report", "the report"));

const STILL = "(prefers-reduced-motion: reduce)";
function subscribe(change: () => void) {
  const q = window.matchMedia(STILL);
  q.addEventListener("change", change);
  return () => q.removeEventListener("change", change);
}

export function BuildReplay({ reportHref, stepMs = 1000 }: { reportHref: string; stepMs?: number }) {
  // under reduced motion there is no replay: every step shows as done, and the report is one press away
  const still = useSyncExternalStore(subscribe, () => window.matchMedia(STILL).matches, () => false);
  const [ticked, setCurrent] = useState(0);
  const current = still ? SAMPLE_STEPS.length : ticked;
  const done = current >= SAMPLE_STEPS.length;
  useEffect(() => {
    if (done) return;
    const t = window.setTimeout(() => setCurrent((c) => c + 1), stepMs);
    return () => window.clearTimeout(t);
  }, [current, done, stepMs]);
  return (
    <ProgressStory
      title={done ? "The sample report is ready" : "How the sample report was made"}
      steps={SAMPLE_STEPS}
      current={current}
      stepMs={stepMs}
      doneHref={reportHref}
      doneLabel="Open the sample report"
      action={
        done ? null : (
          <Link href={reportHref} className={buttonSecondary}>
            Skip to the report
          </Link>
        )
      }
    />
  );
}
