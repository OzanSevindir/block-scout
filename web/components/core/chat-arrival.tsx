"use client";

// The chat answer arrives once per browser session. The stylesheet plays it from the first paint while the
// document carries .chat-first (set by a line in the layout's head). This notes that the session has seen it.
// The class stays on the document: taking it off the root would make the browser restyle the whole page. A later
// answer in the same visit (the next screen, or this one shown again) is marked on its own element instead,
// before it is painted, so it is simply there.
import { useEffect, useLayoutEffect, useRef } from "react";
import { RotateCw } from "lucide-react";
import { buttonSecondary } from "@/components/core/states";

export const CHAT_SEEN_KEY = "bs-chat-seen";
const PLAYED_MS = 1000;      // 400 of dots, 400 of arrival, and a margin
const useBeforePaint = typeof window === "undefined" ? useEffect : useLayoutEffect;
// the one answer that plays the arrival in this document, and when it began
let playing: { el: Element; at: number } | null = null;

export function ChatArrival() {
  const mark = useRef<HTMLSpanElement>(null);
  useBeforePaint(() => {
    const chat = mark.current?.parentElement;
    if (!chat) return;
    try {
      window.sessionStorage.setItem(CHAT_SEEN_KEY, "1");
    } catch {
      // storage is off: the arrival plays on each full load, which is harmless
    }
    const now = performance.now();
    if (!playing) playing = { el: chat, at: now };
    // any answer but the one still arriving is simply there
    else if (playing.el !== chat || now - playing.at > PLAYED_MS) chat.classList.add("chat-seen");
  }, []);
  return <span ref={mark} hidden />;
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
