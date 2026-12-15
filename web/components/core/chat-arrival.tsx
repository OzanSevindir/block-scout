"use client";

// The chat answer arrives once per browser session. The stylesheet plays it from the first paint while the
// document carries .chat-first (set by a line in the layout's head); this notes that the session has seen it
// and takes the class away once it has played, so the next page's answer is simply there.
import { useEffect } from "react";
import { RotateCw } from "lucide-react";
import { buttonSecondary } from "@/components/core/states";

export const CHAT_SEEN_KEY = "bs-chat-seen";
const PLAYED_MS = 1000;      // 400 of dots, 400 of arrival, and a margin

export function ChatArrival() {
  useEffect(() => {
    try {
      window.sessionStorage.setItem(CHAT_SEEN_KEY, "1");
    } catch {
      // storage is off: the arrival plays on each full load, which is harmless
    }
    const t = window.setTimeout(() => document.documentElement.classList.remove("chat-first"), PLAYED_MS);
    return () => window.clearTimeout(t);
  }, []);
  return null;
}

/** Plays the arrival again on one chat (the design system's specimen). Under reduced motion nothing moves. */
export function ChatReplay({ targetId }: { targetId: string }) {
  return (
    <button
      type="button"
      className={buttonSecondary}
      onClick={() => {
        const el = document.getElementById(targetId);
        if (!el) return;
        el.classList.remove("chat-arriving");
        void el.offsetWidth;        // the browser must see the class gone before it comes back
        el.classList.add("chat-arriving");
        window.setTimeout(() => el.classList.remove("chat-arriving"), PLAYED_MS);
      }}
    >
      <RotateCw aria-hidden="true" className="size-4" />
      Replay
    </button>
  );
}
