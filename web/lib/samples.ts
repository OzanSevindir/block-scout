// The one loader. Everything a screen shows is read from web/public/samples/ through this file: no number,
// name or quote is written in the UI. It runs on the server; each read is cached ("use cache"), so the pages
// it feeds are prerendered at build time.
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import type { LiveCosts } from "@/lib/live";
import type { ReportView } from "@/lib/report";
import type { WhereView } from "@/lib/where";

const DIR = path.join(process.cwd(), "public", "samples");
const REPORT = ".report.json";
const WHERE = ".where.json";

async function files(): Promise<string[]> {
  "use cache";
  try {
    return (await readdir(DIR)).sort();
  } catch {
    return [];
  }
}

async function read(file: string): Promise<unknown> {
  "use cache";
  // a slug is a file name we listed ourselves: nothing typed into a URL is ever joined into a path
  if (!(await files()).includes(file)) return null;
  try {
    return JSON.parse(await readFile(path.join(DIR, file), "utf8"));
  } catch {
    return null;
  }
}

/** The slugs of the shipped reports, e.g. "bubble-tea-university-district". */
export async function reportSlugs(): Promise<string[]> {
  return (await files()).filter((f) => f.endsWith(REPORT)).map((f) => f.slice(0, -REPORT.length));
}

/** The concepts with a shipped neighborhood scan, e.g. "bubble-tea". */
export async function whereConcepts(): Promise<string[]> {
  return (await files()).filter((f) => f.endsWith(WHERE)).map((f) => f.slice(0, -WHERE.length));
}

export async function getReport(slug: string): Promise<ReportView | null> {
  return (await read(`${slug}${REPORT}`)) as ReportView | null;
}

export async function getWhere(concept: string): Promise<WhereView | null> {
  return (await read(`${concept}${WHERE}`)) as WhereView | null;
}

/** What a live run uses, for the keys dialog: written by tools/export_report.py from the search plan and the
 *  sample's cost receipt. Null when the file is missing. */
export async function getLiveCosts(): Promise<LiveCosts | null> {
  return (await read("live.costs.json")) as LiveCosts | null;
}

/** The sample the home page and "How it works" point at: the first shipped report. */
export async function defaultSlug(): Promise<string | null> {
  return (await reportSlugs())[0] ?? null;
}

/** The scan that goes with a report: the one whose concept the report's slug starts with. None when no scan matches. */
export async function whereFor(slug: string | null): Promise<string | null> {
  const concepts = await whereConcepts();
  return concepts.find((c) => slug?.startsWith(`${c}-`)) ?? null;
}
