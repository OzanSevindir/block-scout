"use client";

// Copy the owner can post as it is, and the sign that goes on the counter. Neither names a rival.
import { useState } from "react";
import { Check, Copy } from "lucide-react";
import type { Caption } from "@/lib/report";
import { buttonPrimary, buttonSecondary, Sheet, stateView, type StateProps } from "@/components/core/states";

function CopyButton({ text, what, primary = false }: { text: string; what: string; primary?: boolean }) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  return (
    <>
    <button
      type="button"
      className={primary ? buttonPrimary : buttonSecondary}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setState("copied");
        } catch {
          setState("failed"); // the page was not allowed to use the clipboard
        }
        window.setTimeout(() => setState("idle"), 2400);
      }}
    >
      {state === "copied" ? <Check aria-hidden="true" className="size-4" /> : <Copy aria-hidden="true" className="size-4" />}
      {/* the button keeps one name; what happened is said beside it */}
      <span>{`Copy the ${what}`}</span>
    </button>
    {state === "copied" ? <span aria-hidden="true" className="ml-3 text-small font-medium">Copied</span> : null}
    {state === "failed" ? <span className="ml-3 text-small text-complaint">Could not copy. Select the text instead.</span> : null}
    <span className="sr-only" role="status">
      {state === "copied" ? `The ${what} is copied.` : state === "failed" ? "Could not copy. Select the text instead." : ""}
    </span>
    </>
  );
}

export function CaptionCard({
  caption,
  primary = false,
  headingAs: Heading = "h3",
  status = "ready",
  onRetry,
}: {
  caption: Caption | null;
  /** "h2" where the card sits directly under the page's own heading. */
  headingAs?: "h2" | "h3";
  /** The screen's one filled button: set on the first caption only. */
  primary?: boolean;
} & StateProps) {
  const state = stateView({
    status: caption ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "this caption",
    emptyTitle: "No caption this week",
    emptyBody: "Captions are written for the moves the plan picks. This week it picked none.",
  });
  if (state || !caption) return state;
  return (
    <Sheet as="article">
      <Heading className="text-h3 [overflow-wrap:anywhere]">{caption.title}</Heading>
      <p className="mt-4 max-w-[52ch] text-lead [overflow-wrap:anywhere]">{caption.caption}</p>
      <dl className="mt-5">
        <div className="ruled grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
          <dt className="label">When to post</dt>
          <dd>{caption.when}</dd>
        </div>
      </dl>
      <div className="ruled pt-4">
        <CopyButton text={caption.caption} what="caption" primary={primary} />
      </div>
    </Sheet>
  );
}

/** The sign for the counter, set the way it would hang: large, centred, with a frame. */
export function InStoreSign({ text, status = "ready", onRetry }: { text: string | null } & StateProps) {
  const state = stateView({
    status: text ? status : status === "ready" ? "empty" : status,
    onRetry,
    what: "the counter sign",
    lines: 2,
    emptyTitle: "No sign for this move",
    emptyBody: "This move works online only, so it has no sign.",
  });
  if (state || !text) return state;
  return (
    <article className="min-w-0">
      <p className="label">Sign for the counter</p>
      <div className="mt-2 flex min-h-44 items-center justify-center rounded-card border-2 border-ink bg-sheet p-6 text-center sm:p-8">
        <p className="max-w-[18ch] font-display text-h1 text-balance [overflow-wrap:anywhere]">{text}</p>
      </div>
      <div className="mt-4">
        <CopyButton text={text} what="sign text" />
      </div>
    </article>
  );
}
