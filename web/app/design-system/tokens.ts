// The tokens as the /design-system page lists them. The values live in app/globals.css and are documented in
// DESIGN.md at the repo root; this file only names them for the page. Change all three together.

export type Swatch = { token: string; name: string; value: string; use: string; on?: string; contrast?: string };

export const COLOR_ROLES: Swatch[] = [
  { token: "--paper", name: "Paper", value: "#f3f0e8", use: "The page. Warm off-white, never pure white." },
  { token: "--sheet", name: "Sheet", value: "#fdfcf9", use: "Cards and panels. Always lighter than the page." },
  { token: "--sunk", name: "Sunk", value: "#ebe7dc", use: "Wells: tracks, skeletons, resting chips, the sample banner." },
  { token: "--ink", name: "Ink", value: "#1b1814", use: "Everything people read.", contrast: "15.5:1 on paper" },
  { token: "--ink-muted", name: "Ink, muted", value: "#504a43", use: "Reading labels and secondary lines.", contrast: "7.7:1 on paper" },
  { token: "--ink-faint", name: "Ink, faint", value: "#6b645b", use: "Dates and units only. Never a sentence.", contrast: "5.1:1 on paper" },
  { token: "--rule", name: "Rule", value: "ink at 13%", use: "The hairline between rows and round a sheet." },
  { token: "--rule-strong", name: "Rule, strong", value: "ink at 30%", use: "Frames of resting buttons and chips, and the underline of a link." },
  { token: "--rule-control", name: "Rule, control", value: "ink at 50%", use: "An edge that carries meaning: a field, an empty mark, a missing hour (3.3:1 on the sheet)." },
  { token: "--cobalt", name: "Cobalt", value: "#1f2de6", use: "The only accent: your shop, the main action, links in focus.", contrast: "7.2:1 on paper; white on it 8.2:1" },
  { token: "--cobalt-deep", name: "Cobalt, deep", value: "#1722b8", use: "The accent under the pointer or pressed." },
  { token: "--cobalt-wash", name: "Cobalt wash", value: "#e9eafb", use: "The row or shape you picked." },
];

export const SEMANTIC: (Swatch & { bg: string; word: string })[] = [
  { token: "--praised", name: "Praised", value: "#1f5a3c", bg: "#e2ecdf", word: "heart icon, “Praise”", use: "What people love; a hunch that holds; an event that helps sales.", contrast: "6.7:1 on its tint" },
  { token: "--mixed", name: "Mixed", value: "#6b4a00", bg: "#f2e6c4", word: "scale icon, “Mixed”", use: "Mixed views; a possible dip; Must match.", contrast: "6.5:1 on its tint" },
  { token: "--complaint", name: "Complaint", value: "#8f2f12", bg: "#f5ddd0", word: "speech bubble, “A complaint”", use: "What people complain about; an unusual dip; Fix first; an error.", contrast: "6.3:1 on its tint" },
  { token: "--nodata", name: "No data", value: "#504a43", bg: "#ebe7dc", word: "dashed ring, “Not known”", use: "Unknown is shown as unknown, never as zero.", contrast: "6.3:1 on its tint" },
];

export const CHART: Swatch[] = [
  { token: "--chart-you", name: "You", value: "#1f2de6", use: "Your shop, always and only." },
  { token: "--chart-1", name: "Vermilion", value: "#c2410c", use: "First category." },
  { token: "--chart-2", name: "Bluish green", value: "#00735c", use: "Second category." },
  { token: "--chart-3", name: "Ochre", value: "#a16207", use: "Third category." },
  { token: "--chart-4", name: "Sky", value: "#2f7fb5", use: "Fourth category." },
  { token: "--chart-5", name: "Warm grey", value: "#57514a", use: "Fifth category, or “other”." },
  { token: "--chart-rest", name: "Rest", value: "ink at 50%", use: "Every bar that is not the point of the chart (3.3:1 on the sheet)." },
];

export const SEQUENTIAL = ["#ebe7dc", "#d5cebf", "#b4ab99", "#8b8272", "#5d554a", "#2e2923"];

export const TYPE_SCALE = [
  { role: "Hero", cls: "font-display text-hero", spec: "Funnel Display 400 · 60/61 · -0.04em · Home only", sample: "Know your block" },
  { role: "Display", cls: "font-display text-display", spec: "Funnel Display 400 · 44/47 · -0.035em", sample: "Yes, if you get the taste right." },
  { role: "H1", cls: "font-display text-h1", spec: "Funnel Display 400 · 34/38 · -0.03em", sample: "Should I open a bubble tea shop here?" },
  { role: "H2", cls: "font-display text-h2", spec: "Funnel Display 400 · 26/31 · -0.025em", sample: "Popular and well rated" },
  { role: "H3", cls: "font-display text-h3", spec: "Funnel Display 400 · 20/26 · -0.015em", sample: "Few shops stay open late" },
  { role: "Lead", cls: "text-lead", spec: "Funnel Sans 400 · 18/28", sample: "Only 3 of 20 shops open past 10 PM on weeknights." },
  { role: "Body", cls: "text-body", spec: "Funnel Sans 400 · 16/24", sample: "Evenings here are thinly served, so later hours are worth a trial before you commit." },
  { role: "Small", cls: "text-small text-ink-muted", spec: "Funnel Sans 400 or 500 · 14/20 · the smallest text people read", sample: "Google review, Nov 2026" },
  { role: "Figure", cls: "figure text-lead", spec: "DM Mono 400 or 500 · tabular figures · a table cell, a big stat, a field", sample: "$6.50   4.5   92   0.3 mi" },
  { role: "Number in a sentence", cls: "num text-lead", spec: "Funnel Sans · tabular figures · never mono, so a comma reads as a comma", sample: "1,201 reviews at 6 of 20 shops" },
];

export const SPACING = [4, 8, 12, 16, 24, 32, 48, 64, 96];

export const RADII = [
  { name: "Control", value: 8, use: "Buttons, inputs, chips" },
  { name: "Panel", value: 12, use: "Maps, wells, popovers, notes" },
  { name: "Card", value: 20, use: "Sheets" },
];

export const BREAKPOINTS = [
  { name: "Phone", value: "under 640", use: "One column. Rows stack label over value." },
  { name: "sm", value: "640", use: "Label and value sit side by side." },
  { name: "md", value: "768", use: "Two-column lists." },
  { name: "lg", value: "1024", use: "Cards pair up; the money check splits in two." },
  { name: "xl", value: "1280", use: "The page column stops growing." },
];

export const MOTION = [
  { name: "Quick", value: "120 ms", use: "A press, a hover." },
  { name: "Base", value: "200 ms", use: "A drawer or a popover opening." },
  { name: "Slow", value: "320 ms", use: "A re-rank, a bar finding its length." },
];

export const VOICE = [
  { rule: "Answer first, in plain words", say: "Yes, if you get the taste right, build in steady service, and test later weeknight hours.", not: "Go-with-a-twist verdict: differentiated positioning recommended." },
  { rule: "Every number has a reference point", say: "Only 3 of 20 shops open past 10 PM on weeknights.", not: "3 shops are open late." },
  { rule: "Say how sure, in the same breath", say: "Thin: only 2 shops.", not: "Statistically insignificant (n=2)." },
  { rule: "Uncertainty as odds a person can picture", say: "A dip this deep happens about 1 time in 9 by chance (6 reviews).", not: "p = 0.11." },
  { rule: "Goes with, never causes", say: "A taste complaint goes with about 1.4 fewer stars.", not: "Bad taste costs you 1.4 stars." },
  { rule: "Money is a bar to clear", say: "Each extra late hour needs about 10 drinks to pay for its staff. This is the bar to clear, not a forecast.", not: "You will sell 10 drinks an hour." },
  { rule: "Unknown stays unknown", say: "Hours not known.", not: "Closed. / 0." },
  { rule: "Fair to every shop", say: "Customers mention long waits.", not: "Their service is slow." },
];
