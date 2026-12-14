"use client";

// The rent an owner types is kept for the visit, so Summary's money headline and the full money check on
// Plan show the same figure. It lives in this browser tab only (session storage) and is never sent anywhere.
import { useSyncExternalStore } from "react";

const KEY = "blockscout:rent";
const CHANGED = "blockscout:rent-changed";
let memory: string | null = null; // the fallback when the browser refuses storage

function read(): string {
  if (memory !== null) return memory;
  try {
    return window.sessionStorage.getItem(KEY) ?? "";
  } catch {
    return "";
  }
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener(CHANGED, onChange);
  return () => window.removeEventListener(CHANGED, onChange);
}

/** The kept rent as typed ("" when none), and the way to change it. */
export function useKeptRent(): [string, (value: string) => void] {
  const value = useSyncExternalStore(subscribe, read, () => "");
  const keep = (next: string) => {
    memory = next;
    try {
      window.sessionStorage.setItem(KEY, next);
    } catch {}
    window.dispatchEvent(new Event(CHANGED));
  };
  return [value, keep];
}
