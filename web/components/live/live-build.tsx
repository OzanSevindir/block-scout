"use client";

// A live run, as it happens: the server is woken first ("Waking the server, about a minute" when it was
// asleep), then the run streams its steps into the progress story, and the finished report or scan opens.
// A run is sent once: the job is marked started when its request goes out, so a reload never spends the
// searches twice; it says the run was interrupted and lets the visitor start it again on purpose.
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight } from "lucide-react";
import { ProgressStory } from "@/components/core/progress-story";
import { buttonPrimary, buttonSecondary, EmptyState, ErrorState, Sheet } from "@/components/core/states";
import { KeysDialog } from "@/components/live/keys-dialog";
import {
  keysComplete,
  loadJob,
  loadKeys,
  REPORT_STEPS,
  runLive,
  STARTING_STEP,
  saveJob,
  saveView,
  WAKING_STEP,
  wake,
  WHERE_STEPS,
  type LiveCosts,
  type LiveFailure,
  type LiveJob,
  type LiveKind,
} from "@/lib/live";

const WAKE_AFTER_MS = 2500;      // a server that has not answered by then was asleep: say so

const TITLES: Record<string, string> = {
  invalid_key: "A key was not accepted",
  missing_key: "A key is missing",
  out_of_credits: "Not enough credits for this run",
  rate_limited: "Too many searches this hour",
  no_shops: "No shops found",
  no_neighborhoods: "No shops found",
  timeout: "The run took too long",
  busy: "A run is already going",
  server_busy: "The server is busy",
  unreachable: "The live server could not be reached",
  dropped: "The connection dropped",
  live_off: "Live runs are off",
};
const KEY_TROUBLE = new Set(["invalid_key", "missing_key", "out_of_credits", "rate_limited"]);

/** What went wrong, in a sentence, with the way to the sample. Never a stack trace: the server sends a code and a sentence. */
export function FriendlyFailure({
  failure,
  sampleHref,
  onKeys,
  onRetry,
}: {
  failure: LiveFailure;
  sampleHref: string;
  /** Open the keys dialog again: offered when a key was refused or short. */
  onKeys?: () => void;
  /** Start the same run again. */
  onRetry?: () => void;
}) {
  return (
    <ErrorState bare title={TITLES[failure.code] ?? "The run stopped"}>
      <p className="max-w-[60ch]">{failure.message}</p>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <Link href={sampleHref} className={buttonPrimary}>
          See the sample instead
          <ArrowRight aria-hidden="true" className="size-4" />
        </Link>
        {onKeys && KEY_TROUBLE.has(failure.code) ? (
          <button type="button" onClick={onKeys} className={buttonSecondary}>
            Check your keys
          </button>
        ) : onRetry ? (
          <button type="button" onClick={onRetry} className={buttonSecondary}>
            Try again
          </button>
        ) : null}
      </div>
    </ErrorState>
  );
}

type Phase = "reading" | "nothing" | "interrupted" | "running" | "failed";

export function LiveBuild({ kind, sampleHref, costs }: { kind: LiveKind; sampleHref: string; costs: LiveCosts | null }) {
  const router = useRouter();
  const [phase, setPhase] = useState<Phase>("reading");
  const [job, setJob] = useState<LiveJob | null>(null);
  const [waking, setWaking] = useState(false);
  const [woke, setWoke] = useState(false);
  const [current, setCurrent] = useState(0);
  const [stepped, setStepped] = useState(false);     // the server has named its first step: the run has started
  const [failure, setFailure] = useState<LiveFailure | null>(null);
  const [keysOpen, setKeysOpen] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const sent = useRef(false);

  useEffect(() => {
    const j = loadJob();
    const k = loadKeys();
    /* eslint-disable react-hooks/set-state-in-effect -- the run is read from this tab's storage once, on arrival */
    setJob(j);
    if (!j || j.kind !== kind) return setPhase("nothing");
    if (j.state === "started") return setPhase("interrupted");
    if (!keysComplete(k)) {
      setFailure({ code: "missing_key", message: "Your keys are not in this tab any more. Add them again to run it." });
      return setPhase("failed");
    }
    setPhase("running");
    setFailure(null);
    setCurrent(0);
    setStepped(false);
    setWaking(false);
    setWoke(false);
    /* eslint-enable react-hooks/set-state-in-effect */
    const ac = new AbortController();
    sent.current = false;
    // a page that is being reloaded or closed drops its request: that is not the run failing, and the stored
    // run must stay "started" so the next page says it was interrupted instead of sending it again
    let leaving = false;
    const leave = () => {
      leaving = true;
    };
    window.addEventListener("pagehide", leave);
    window.addEventListener("beforeunload", leave);
    const slow = window.setTimeout(() => setWaking(true), WAKE_AFTER_MS);
    (async () => {
      const awake = await wake(ac.signal);
      window.clearTimeout(slow);
      if (ac.signal.aborted) return;
      if (!awake) {
        setFailure({ code: "unreachable", message: "We could not reach the live server. It may be starting or down. Try again in a minute." });
        setPhase("failed");
        return;
      }
      setWoke(true);
      saveJob({ ...j, state: "started" });     // from here a reload must not send the run again
      sent.current = true;
      await runLive(j, k, (e) => {
        if (leaving) return;
        if (e.event === "step") {
          setStepped(true);
          setCurrent(e.data.index);
        } else if (e.event === "result") {
          saveView(kind, e.data.view);
          saveJob(null);
          router.replace(kind === "report" ? "/report/live" : "/where/live");
        } else if (e.event === "error") {
          saveJob(null);
          setFailure(e.data);
          setPhase("failed");
        }
      }, ac.signal);
    })();
    return () => {
      window.removeEventListener("pagehide", leave);
      window.removeEventListener("beforeunload", leave);
      window.clearTimeout(slow);
      ac.abort();
      // left before the request went out (or React's development double run): the run was never sent
      if (!sent.current) saveJob({ ...j, state: "pending" });
    };
  }, [kind, router, attempt]);

  const steps = kind === "report" ? REPORT_STEPS : WHERE_STEPS;
  // "Starting the run" leads every run, so the page never looks stuck while the server gets going
  const shown = [...(waking ? [WAKING_STEP] : []), STARTING_STEP, ...steps];
  const lead = waking ? 1 : 0;
  const at = waking && !woke ? 0 : stepped ? lead + 1 + current : lead;
  const title = kind === "report" ? "Building your report" : "Scanning the neighborhoods";
  const again = () => {
    if (!job) return;
    saveJob({ ...job, state: "pending" });
    setAttempt((a) => a + 1);
  };

  if (phase === "reading") return <ProgressStory steps={shown} current={0} title={title} status="loading" />;
  if (phase === "nothing")
    return (
      <Sheet>
        <EmptyState bare title="Nothing is running in this tab">
          <p>Start a live report from the home page, or a live scan from Where to open.</p>
          <Link href={sampleHref} className="link mt-2 inline-flex min-h-11 items-center gap-1.5 font-medium text-ink">
            See the sample instead
            <ArrowRight aria-hidden="true" className="size-4 text-ink-muted" />
          </Link>
        </EmptyState>
      </Sheet>
    );
  if (phase === "interrupted")
    return (
      <Sheet>
        <h2 className="text-h2">The run was interrupted</h2>
        <p className="mt-2 max-w-[60ch] text-ink-muted">
          The page was reloaded or left while the run was going, so it stopped. Nothing was saved. Starting again spends searches again.
        </p>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Link href={sampleHref} className={buttonPrimary}>
            See the sample instead
            <ArrowRight aria-hidden="true" className="size-4" />
          </Link>
          <button type="button" onClick={again} className={buttonSecondary}>
            Start it again
          </button>
        </div>
      </Sheet>
    );
  return (
    <div className="grid gap-5">
      {phase === "failed" && failure ? (
        <Sheet>
          <FriendlyFailure failure={failure} sampleHref={sampleHref} onKeys={() => setKeysOpen(true)} onRetry={failure.code === "missing_key" ? undefined : again} />
        </Sheet>
      ) : null}
      {phase === "running" || stepped ? <ProgressStory steps={shown} current={at} title={title} /> : null}
      {job && phase === "failed" ? (
        <KeysDialog
          open={keysOpen}
          onOpenChange={setKeysOpen}
          job={{ kind: job.kind, concept: job.concept, area: job.area, neighborhoods: job.neighborhoods }}
          costs={costs}
          onStart={() => setAttempt((a) => a + 1)}
        />
      ) : null}
    </div>
  );
}
