"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";

/** One dot per shop; the first `filled` are marked. The count is also given in words beside it. */
export function Dots({
  filled,
  total,
  label,
  className,
  dotClassName,
  filledClassName,
}: {
  filled: number;
  total: number;
  label: string;
  className?: string;
  dotClassName: string;
  filledClassName: string;
}) {
  return (
    <div role="img" aria-label={label} className={className}>
      {Array.from({ length: total }, (_, i) => (
        <span key={i} aria-hidden="true" className={i < filled ? filledClassName : dotClassName} />
      ))}
    </div>
  );
}

/** Copies a caption to the clipboard and says so. */
export function CopyButton({ text, className }: { text: string; className?: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      className={className}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setCopied(true);
          window.setTimeout(() => setCopied(false), 2000);
        } catch {
          setCopied(false);
        }
      }}
    >
      {copied ? <Check aria-hidden="true" className="size-4" /> : <Copy aria-hidden="true" className="size-4" />}
      <span aria-live="polite">{copied ? "Copied" : "Copy caption"}</span>
    </button>
  );
}
