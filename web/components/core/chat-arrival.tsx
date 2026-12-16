"use client";

// The chat answer arrives once per browser session. The stylesheet plays it from the first paint while the
// document carries .chat-first (set by a line in the layout's head). This notes that the session has seen it.
// The class stays on the document: taking it off the root would make the browser restyle the whole page. A later
// answer in the same visit (the next screen, or this one shown again) is marked on its own element instead,
// before it is painted, so it is simply there.
import { useEffect, useLayoutEffect, useRef } from "react";
import { RotateCw } from "lucide-react";
import { buttonSecondary } from "@/components/core/states";
import { watchStage } from "@/lib/stage";

export const CHAT_SEEN_KEY = "bs-chat-seen";
const PLAYED_MS = 1000;      // 400 of dots, 400 of arrival, and a margin (the stage: all of it ends by 800)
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

/** The stage's two motions. Its arrival, once, the first time it is in view (lib/stage.ts: the page's own script
 *  has usually started the watch already; this starts it for a Home reached by moving between pages). And with a
 *  mouse, its pieces shift a few pixels against the pointer, each at its own depth (the stylesheet reads --sx and
 *  --sy, each from -1 to 1), and settle back when it leaves the hero: the stage is still whenever the mouse is.
 *  On touch there is no shift; under reduced motion there is neither. */
export function StageDrift() {
  const mark = useRef<HTMLSpanElement>(null);
  useBeforePaint(() => {
    watchStage(mark.current?.closest<HTMLElement>(".stage") ?? null);
  }, []);
  useEffect(() => {
    const stage = mark.current?.closest<HTMLElement>(".stage");
    if (!stage) return;
    if (!window.matchMedia("(hover: hover) and (pointer: fine)").matches || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const zone: HTMLElement = stage.closest("section") ?? stage;
    let frame = 0;
    let at: { x: number; y: number } | null = null;
    const draw = () => {
      frame = 0;
      if (!at) {
        stage.style.removeProperty("--sx");
        stage.style.removeProperty("--sy");
        return;
      }
      const box = stage.getBoundingClientRect();
      const around = zone.getBoundingClientRect();
      // from the stage's centre to the hero's edge on the pointer's side is the full shift, on every side
      const part = (v: number, mid: number, from: number, to: number) => Math.max(-1, Math.min(1, (v - mid) / Math.max(1, v > mid ? to - mid : mid - from))).toFixed(3);
      stage.style.setProperty("--sx", part(at.x, box.left + box.width / 2, around.left, around.right));
      stage.style.setProperty("--sy", part(at.y, box.top + box.height / 2, around.top, around.bottom));
    };
    const ask = () => {
      if (!frame) frame = window.requestAnimationFrame(draw);
    };
    const move = (e: PointerEvent) => {
      if (e.pointerType !== "mouse") return;
      at = { x: e.clientX, y: e.clientY };
      ask();
    };
    const leave = () => {
      at = null;
      ask();
    };
    zone.addEventListener("pointermove", move, { passive: true });
    zone.addEventListener("pointerleave", leave, { passive: true });
    return () => {
      zone.removeEventListener("pointermove", move);
      zone.removeEventListener("pointerleave", leave);
      if (frame) window.cancelAnimationFrame(frame);
      stage.style.removeProperty("--sx");
      stage.style.removeProperty("--sy");
    };
  }, []);
  return <span ref={mark} hidden />;
}
