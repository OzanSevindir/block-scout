"use client";

// A link to a proof drawer ("See the proof" goes to #proof-1) opens it. The drawer is a native <details>, so the
// link still lands on it without script; this opens it and brings it into view, on arrival and on every later jump.
import { useEffect } from "react";

export function OpenOnHash() {
  useEffect(() => {
    const open = () => {
      const id = decodeURIComponent(window.location.hash.slice(1));
      if (!id) return;
      const el = document.getElementById(id);
      if (!(el instanceof HTMLDetailsElement) || el.getClientRects().length === 0) return;
      el.open = true;
      el.scrollIntoView({ block: "center" });
      el.querySelector("summary")?.focus({ preventScroll: true });
    };
    open();
    window.addEventListener("hashchange", open);
    return () => window.removeEventListener("hashchange", open);
  }, []);
  return null;
}
