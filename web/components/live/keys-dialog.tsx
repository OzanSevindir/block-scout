"use client";

// The keys dialog: the visitor's own Anthropic, Tavily and SerpApi keys for one live run, what the run will use
// on their accounts (from the search plan and the sample's cost receipt), "Test keys" with the free checks, and
// "Forget my keys". Keys stay in sessionStorage: this tab only. LiveStart is the button that opens it; with no
// live server configured it says so in place and points to the samples.
import { useEffect, useId, useRef, useState, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Check, CircleHelp, X } from "lucide-react";
import { buttonPrimary, buttonSecondary } from "@/components/core/states";
import { BetaLine, BetaTag } from "@/components/live/beta";
import { cx, placeName } from "@/lib/format";
import {
  checkKeys,
  forgetKeys,
  KEY_FIELDS,
  keysComplete,
  liveEnabled,
  loadKeys,
  saveJob,
  saveKeys,
  type KeyCheck,
  type LiveCosts,
  type LiveJob,
  type LiveKeys,
} from "@/lib/live";

const EMPTY: LiveKeys = { anthropic: "", tavily: "", serpapi: "" };
export type LiveAsk = Omit<LiveJob, "state">;

/** Where a run waits while it streams. */
export function buildingHref(kind: LiveJob["kind"]): string {
  return kind === "report" ? "/report/live/building" : "/where/live/building";
}

function CostNote({ job, costs }: { job: LiveAsk; costs: LiveCosts | null }) {
  if (!costs) return <p className="text-muted">A live run spends searches and credits on your own accounts.</p>;
  if (job.kind === "where")
    return (
      <p>
        On your own accounts, this scan uses <span className="num font-medium">{costs.where_searches_least}</span> to{" "}
        <span className="num font-medium">{costs.where_searches_most}</span> SerpApi searches and one Claude call.
      </p>
    );
  return (
    <p>
      On your own accounts, a report uses up to <span className="num font-medium">{costs.report_searches_max}</span> SerpApi searches
      {costs.report_searches_capped && costs.report_searches_capped < costs.report_searches_max ? (
        <>
          {" "}
          (<span className="num font-medium">{costs.report_searches_capped}</span> when your account has less room this hour)
        </>
      ) : null}{" "}
      and up to <span className="num font-medium">{costs.report_tavily_credits_max}</span> Tavily credits.
      {costs.claude_usd_low && costs.claude_usd_high ? (
        <>
          {" "}
          Claude costs about <span className="num font-medium">${costs.claude_usd_low}</span> to <span className="num font-medium">${costs.claude_usd_high}</span> at API prices.
        </>
      ) : null}
    </p>
  );
}

function Verdict({ check }: { check: KeyCheck }) {
  const Icon = check.ok === true ? Check : check.ok === false ? X : CircleHelp;
  return (
    <span className={cx("inline-flex items-start gap-1.5 text-small", check.ok === false ? "text-risk" : "text-muted")}>
      <Icon aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
      <span>
        <span className="sr-only">{check.ok === true ? "Passed: " : check.ok === false ? "Failed: " : "Not checked: "}</span>
        {check.message}
      </span>
    </span>
  );
}

export function KeysDialog({
  open,
  onOpenChange,
  job,
  costs,
  onStart,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  job: LiveAsk;
  costs: LiveCosts | null;
  /** Instead of going to the run's page: for the run's page itself, which starts the run again in place. */
  onStart?: () => void;
}) {
  const router = useRouter();
  const formId = useId();
  const ref = useRef<HTMLDialogElement>(null);
  // the native dialog, opened with showModal(): the page behind is inert, Tab stays inside, Escape closes it.
  // It is portalled to the body, so a dialog opened from inside a form is never a form inside a form.
  const client = useSyncExternalStore(
    () => () => {},
    () => true,
    () => false,
  );
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open, client]);
  const [keys, setKeys] = useState<LiveKeys>(EMPTY);
  const [checks, setChecks] = useState<Partial<Record<keyof LiveKeys, KeyCheck>> | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [testing, setTesting] = useState(false);

  useEffect(() => {
    if (!open) return;
    // the keys this tab already holds fill the fields when the dialog opens
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setKeys(loadKeys() ?? EMPTY);
    setChecks(null);
    setNote(null);
  }, [open]);

  const title = job.kind === "report" ? "Run a live report" : "Scan the neighborhoods live";
  const what = job.kind === "report" ? `${job.concept} in ${placeName(job.area ?? "")}` : `${job.concept} across ${job.neighborhoods?.length ?? 0} Seattle neighborhoods`;

  async function test() {
    if (!keysComplete(keys)) {
      setNote("Add all three keys to test them.");
      return;
    }
    setTesting(true);
    setNote(null);
    const out = await checkKeys(keys);
    setTesting(false);
    if ("code" in out && "message" in out && typeof out.message === "string") setNote(out.message as string);
    else setChecks(out as Record<keyof LiveKeys, KeyCheck>);
  }

  function start(e: React.FormEvent) {
    e.preventDefault();
    if (!keysComplete(keys)) {
      setNote("A live run needs all three keys.");
      return;
    }
    saveKeys({ anthropic: keys.anthropic.trim(), tavily: keys.tavily.trim(), serpapi: keys.serpapi.trim() });
    saveJob({ ...job, state: "pending" });
    onOpenChange(false);
    if (onStart) onStart();
    else router.push(buildingHref(job.kind));
  }

  if (!client) return null;
  return createPortal(
    <dialog
      ref={ref}
      onClose={() => onOpenChange(false)}
      aria-labelledby={`${formId}-title`}
      aria-describedby={`${formId}-what`}
      className="m-auto max-h-[calc(100svh-2rem)] w-[min(38rem,calc(100vw-2rem))] overflow-y-auto rounded-card bg-page p-6 text-strong shadow-overlay backdrop:bg-strong/35 sm:p-8"
    >
          <div className="flex items-start justify-between gap-4">
            <h2 id={`${formId}-title`} className="flex flex-wrap items-center gap-x-3 gap-y-1 text-h2">
              {title}
              <BetaTag />
            </h2>
            <button type="button" onClick={() => onOpenChange(false)} aria-label="Close" className="press -mt-1 -mr-2 inline-flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-control hover:bg-surface-subtle">
              <X aria-hidden="true" className="size-5" />
            </button>
          </div>
          <p id={`${formId}-what`} className="mt-1 text-muted [overflow-wrap:anywhere]">For {what}. It runs on your own keys.</p>
          <div className="mt-4 rounded-control bg-surface-subtle p-4">
            <CostNote job={job} costs={costs} />
          </div>
          <BetaLine className="mt-3" />

          <form id={formId} noValidate onSubmit={start} className="mt-5">
            <ul className="grid gap-4">
              {KEY_FIELDS.map((f) => (
                <li key={f.id}>
                  <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                    <label htmlFor={`${formId}-${f.id}`} className="font-medium">
                      {f.label}
                    </label>
                    <a href={f.where} target="_blank" rel="noreferrer" className="link inline-flex min-h-11 items-center text-small text-muted">
                      Where to find it<span className="sr-only"> (opens {f.service} in a new tab)</span>
                    </a>
                  </div>
                  <input
                    id={`${formId}-${f.id}`}
                    type="password"
                    // a name of its own and no autocomplete="off": a password manager can fill and save each key,
                    // and pasting is never blocked
                    name={`${f.id}-api-key`}
                    value={keys[f.id]}
                    spellCheck={false}
                    onChange={(e) => {
                      setKeys({ ...keys, [f.id]: e.target.value });
                      setChecks(null);
                    }}
                    aria-describedby={checks?.[f.id] ? `${formId}-${f.id}-check` : undefined}
                    className="mt-1 h-12 w-full rounded-control border border-border-strong bg-page px-3 font-mono text-small focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt"
                  />
                  {checks?.[f.id] ? (
                    <p id={`${formId}-${f.id}-check`} className="mt-1.5">
                      <Verdict check={checks[f.id] as KeyCheck} />
                    </p>
                  ) : null}
                </li>
              ))}
            </ul>
            <p className="mt-4 text-small text-muted">
              Your keys stay in this browser tab. They go only to the live server, with each run, and it keeps none of them.
            </p>
            <p role="status" className={cx(note ? "mt-3 font-medium" : "sr-only")}>
              {note ?? (testing ? "Testing the keys." : "")}
            </p>
            <div className="mt-5 flex flex-wrap items-center gap-3">
              <button type="submit" className={buttonPrimary}>
                {job.kind === "report" ? "Start the report" : "Start the scan"}
                <ArrowRight aria-hidden="true" className="size-4" />
              </button>
              <button type="button" onClick={test} disabled={testing} className={buttonSecondary}>
                {testing ? "Testing…" : "Test keys"}
              </button>
              <button
                type="button"
                onClick={() => {
                  forgetKeys();
                  setKeys(EMPTY);
                  setChecks(null);
                  setNote("Your keys are forgotten in this tab.");
                }}
                className="link inline-flex min-h-11 cursor-pointer items-center px-1 font-medium"
              >
                Forget my keys
              </button>
            </div>
          </form>
    </dialog>,
    document.body,
  );
}

/** The button that opens the keys dialog for one run. With no live server, it explains in place instead. */
export function LiveStart({
  job,
  costs,
  label,
  look = "secondary",
  sampleHref,
  className,
}: {
  job: LiveAsk | null;
  costs: LiveCosts | null;
  label: string;
  look?: "secondary" | "link";
  /** Where "See the sample instead" goes when live runs are off. */
  sampleHref: string;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [explained, setExplained] = useState(false);
  const noteId = useId();
  return (
    <div className={className}>
      <button
        type="button"
        onClick={() => (liveEnabled && job ? setOpen(true) : setExplained(true))}
        aria-expanded={liveEnabled ? undefined : explained}
        aria-controls={liveEnabled ? undefined : noteId}
        className={look === "secondary" ? buttonSecondary : "link inline-flex min-h-11 cursor-pointer items-center gap-1.5 font-medium"}
      >
        {label}
        <BetaTag />
        {look === "link" ? <ArrowRight aria-hidden="true" className="size-4 text-muted" /> : null}
      </button>
      {liveEnabled ? null : (
        <div id={noteId} role="status" className={cx(explained ? "mt-3 max-w-[60ch] rounded-card bg-surface-subtle p-4" : "sr-only")}>
          {explained ? (
            <>
              <p className="font-medium">Live runs are off on this site.</p>
              <p className="mt-1 text-muted">It has no live server to run them. The sample shows what a run makes, from the same steps.</p>
              <Link href={sampleHref} className="link mt-1 inline-flex min-h-11 items-center gap-1.5 font-medium">
                See the sample instead
                <ArrowRight aria-hidden="true" className="size-4 text-muted" />
              </Link>
            </>
          ) : null}
        </div>
      )}
      {liveEnabled && job ? <KeysDialog open={open} onOpenChange={setOpen} job={job} costs={costs} /> : null}
    </div>
  );
}
