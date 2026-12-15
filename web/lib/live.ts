// Live runs: the visitor's own keys run a report or a neighborhood scan on the live API (api/app.py).
// The API's address comes from NEXT_PUBLIC_API_URL at build time; with none set, live runs are off and every
// live button says so and points to the samples. NEXT_PUBLIC_LIVE (default on) turns live runs off without a
// code change: off, 0, false or no.
// Keys live in sessionStorage only: this tab, until it closes or "Forget my keys". They leave the browser only
// in the headers of a request to the live API. Finished views are kept in sessionStorage too, so a live report
// survives a reload of its tab and nothing else.
import type { ReportView } from "@/lib/report";
import type { WhereView } from "@/lib/where";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").trim().replace(/\/+$/, "");
export const liveSwitchedOn = !["off", "0", "false", "no"].includes((process.env.NEXT_PUBLIC_LIVE ?? "on").trim().toLowerCase());
export const liveEnabled = liveSwitchedOn && API_URL !== "";

export type LiveKind = "report" | "where";
export type LiveKeys = { anthropic: string; tavily: string; serpapi: string };
export type LiveJob = {
  kind: LiveKind;
  concept: string;
  area?: string;
  neighborhoods?: string[];
  /** pending: asked for, not started. started: the request went out (a reload must not send it again). */
  state: "pending" | "started";
};
export type LiveFailure = { code: string; message: string; service?: string | null; needs?: number; left?: number };
export type KeyCheck = { ok: boolean | null; code: string; message: string };
export type LiveCosts = {
  report_searches_max: number;
  /** The plan an account short of room this hour gets. */
  report_searches_capped?: number;
  report_tavily_credits_max: number;
  where_searches_least: number;
  where_searches_most: number;
  where_claude_calls: number;
  claude_usd_low?: number;
  claude_usd_high?: number;
};

export const KEY_FIELDS: { id: keyof LiveKeys; service: string; header: string; where: string; label: string }[] = [
  { id: "anthropic", service: "Anthropic", header: "X-Anthropic-Key", where: "https://console.anthropic.com/settings/keys", label: "Anthropic API key" },
  { id: "tavily", service: "Tavily", header: "X-Tavily-Key", where: "https://app.tavily.com/home", label: "Tavily API key" },
  { id: "serpapi", service: "SerpApi", header: "X-SerpApi-Key", where: "https://serpapi.com/manage-api-key", label: "SerpApi API key" },
];

const KEYS = "blockscout:keys";
const JOB = "blockscout:job";
const VIEW = { report: "blockscout:live-report", where: "blockscout:live-where" } as const;
export const STORE_EVENT = "blockscout:live-store";

function store(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.sessionStorage;
  } catch {
    return null; // storage turned off: live runs still work, nothing is remembered
  }
}

function read<T>(key: string): T | null {
  const raw = store()?.getItem(key);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

function write(key: string, value: unknown | null) {
  const s = store();
  if (!s) return;
  if (value === null) s.removeItem(key);
  else s.setItem(key, JSON.stringify(value));
  window.dispatchEvent(new Event(STORE_EVENT));
}

export const loadKeys = (): LiveKeys | null => read<LiveKeys>(KEYS);
export const saveKeys = (k: LiveKeys) => write(KEYS, k);
export const forgetKeys = () => write(KEYS, null);
export const loadJob = (): LiveJob | null => read<LiveJob>(JOB);
export const saveJob = (j: LiveJob | null) => write(JOB, j);
export const loadView = (kind: LiveKind): string | null => store()?.getItem(VIEW[kind]) ?? null;
export const saveView = (kind: LiveKind, view: ReportView | WhereView) => write(VIEW[kind], view);

/** Subscribe to the stored keys, job and views (this tab's own writes and another tab's). */
export function subscribeStore(change: () => void) {
  window.addEventListener(STORE_EVENT, change);
  window.addEventListener("storage", change);
  return () => {
    window.removeEventListener(STORE_EVENT, change);
    window.removeEventListener("storage", change);
  };
}

export function keysComplete(k: LiveKeys | null): k is LiveKeys {
  return Boolean(k && k.anthropic.trim() && k.tavily.trim() && k.serpapi.trim());
}

function headers(k: LiveKeys): Record<string, string> {
  return Object.fromEntries(KEY_FIELDS.map((f) => [f.header, k[f.id].trim()]));
}

const UNREACHABLE: LiveFailure = { code: "unreachable", message: "We could not reach the live server. Check your connection and try again." };

/** The server's health, which also wakes it. Resolves false when it cannot be reached in time. */
export async function wake(signal?: AbortSignal): Promise<boolean> {
  try {
    const r = await fetch(`${API_URL}/api/health`, { signal, cache: "no-store" });
    return r.ok && Boolean((await r.json())?.live);
  } catch {
    return false;
  }
}

export async function checkKeys(k: LiveKeys, signal?: AbortSignal): Promise<Record<keyof LiveKeys, KeyCheck> | LiveFailure> {
  try {
    const r = await fetch(`${API_URL}/api/keys/check`, { method: "POST", headers: headers(k), signal, cache: "no-store" });
    const body = await r.json();
    return r.ok ? body.keys : (body as LiveFailure);
  } catch {
    return UNREACHABLE;
  }
}

export type LiveEvent =
  | { event: "plan"; data: { plan: { total: number } } }
  | { event: "step"; data: { index: number; stage: string } }
  | { event: "result"; data: { kind: LiveKind; view: ReportView | WhereView } }
  | { event: "error"; data: LiveFailure };

/** The events of a Server-Sent Events body. Comment lines (the heartbeat) are skipped. */
export async function* sseEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<{ event: string; data: unknown }> {
  const reader = body.getReader();
  const text = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += text.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    let cut: number;
    while ((cut = buf.indexOf("\n\n")) >= 0) {
      const block = buf.slice(0, cut);
      buf = buf.slice(cut + 2);
      let event = "message";
      const data: string[] = [];
      for (const line of block.split("\n")) {
        if (line.startsWith(":")) continue;
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data.push(line.slice(5).replace(/^ /, ""));
      }
      if (data.length) {
        try {
          yield { event, data: JSON.parse(data.join("\n")) };
        } catch {
          // a line that is not JSON is not an event of ours
        }
      }
    }
  }
}

/** Start a run and hand each event to onEvent. Ends with a result or an error event, always. */
export async function runLive(job: LiveJob, k: LiveKeys, onEvent: (e: LiveEvent) => void, signal?: AbortSignal): Promise<void> {
  const body = job.kind === "report" ? { concept: job.concept, area: job.area } : { concept: job.concept, neighborhoods: job.neighborhoods ?? [] };
  let r: Response;
  try {
    r = await fetch(`${API_URL}/api/${job.kind}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...headers(k) },
      body: JSON.stringify(body),
      signal,
      cache: "no-store",
    });
  } catch {
    if (!signal?.aborted) onEvent({ event: "error", data: UNREACHABLE });
    return;
  }
  if (!r.ok || !r.body || !(r.headers.get("content-type") ?? "").startsWith("text/event-stream")) {
    let failure: LiveFailure = UNREACHABLE;
    try {
      const b = await r.json();
      if (b?.code && b?.message) failure = b;
    } catch {
      // not our JSON: the plain line above
    }
    onEvent({ event: "error", data: failure });
    return;
  }
  let ended = false;
  try {
    for await (const e of sseEvents(r.body)) {
      if (e.event === "plan" || e.event === "step" || e.event === "result" || e.event === "error") {
        onEvent(e as LiveEvent);
        if (e.event === "result" || e.event === "error") ended = true;
      }
    }
  } catch {
    // the connection broke: said below
  }
  if (!ended && !signal?.aborted) {
    onEvent({ event: "error", data: { code: "dropped", message: "The connection to the live server dropped before the run finished. Nothing was saved." } });
  }
}

/** The steps a run shows, in the owner's words, in the order the server numbers them. */
export const REPORT_STEPS = [
  "Listing the shops in your area",
  "Reading their public reviews",
  "Checking menus, prices and opening hours",
  "Counting what people love and complain about",
  "Testing the plan's hunches against the data",
  "Writing your report",
];
export const WHERE_STEPS = [
  "Searching each neighborhood's map",
  "Filling in missing ratings",
  "Reading residents and new business licenses",
  "Ranking the neighborhoods",
  "Writing a take on each neighborhood",
];
export const WAKING_STEP = "Waking the server, about a minute";
// The first step of every run, shown from the moment the request goes out until the server names its own first
// step: the run's process starts, loads the engine and checks the SerpApi account before anything is fetched.
export const STARTING_STEP = "Starting the run (up to 30 s on the free server)";
