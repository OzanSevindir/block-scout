"use client";

// How the sample report was made, replayed: its steps tick by in about six seconds, then the report opens
// from a button. Nobody has to wait: the way past it sits beside the title from the first second.
import { useEffect, useState } from "react";
import Link from "next/link";
import { BUILD_STEPS, ProgressStory } from "@/components/core/progress-story";
import { buttonSecondary } from "@/components/core/states";

// the same steps in the sample's words: it is not the reader's report, and not their area
const SAMPLE_STEPS = BUILD_STEPS.map((s) => s.replace("your area", "the area").replace("your report", "the report"));

export function BuildReplay({ reportHref, stepMs = 1000 }: { reportHref: string; stepMs?: number }) {
  const [current, setCurrent] = useState(0);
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
