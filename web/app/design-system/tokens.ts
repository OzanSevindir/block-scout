// The tokens of Clear as the /design-system page lists them. The values live in app/globals.css and are documented
// in DESIGN.md at the repo root; this file only names them for the page (tests/test_web_tokens.py keeps every hex
// here equal to the stylesheet's). Contrast is computed from the values, never typed.

export type Swatch = { token: string; name: string; value: string; use: string; /** Tokens this one is read on. */ on?: string[]; /** text: 4.5:1. mark: 3:1. decor: no floor. */ kind?: "text" | "mark" | "decor" };

export const VALUES: Record<string, string> = {
  "--page": "#ffffff",
  "--surface-subtle": "#f6f7f9",
  "--border": "#e4e7ec",
  "--border-strong": "#7d8799",
  "--text-strong": "#0f172a",
  "--text": "#334155",
  "--text-muted": "#475569",
  "--text-subtle": "#64748b",
  "--cobalt": "#1f2de6",
  "--cobalt-deep": "#1722b8",
  "--cobalt-wash": "#eef0ff",
  "--on-cobalt": "#ffffff",
  "--good": "#15803d",
  "--good-tint": "#f0fdf4",
  "--good-edge": "#16a34a",
  "--careful": "#b45309",
  "--careful-tint": "#fffbeb",
  "--careful-edge": "#d97706",
  "--risk": "#b91c1c",
  "--risk-tint": "#fef2f2",
  "--risk-edge": "#dc2626",
  "--neutral": "#475569",
  "--neutral-tint": "#f1f5f9",
  "--neutral-edge": "#7d8799",
  "--info": "#0369a1",
  "--info-tint": "#f0f9ff",
  "--info-edge": "#0284c7",
  "--idea": "#6d28d9",
  "--idea-tint": "#f5f3ff",
  "--idea-edge": "#8b5cf6",
  "--on-solid": "#ffffff",
  "--map-1": "#ccebe6",
  "--map-2": "#8fd3c8",
  "--map-3": "#3fae9f",
  "--map-4": "#0f7f73",
  "--map-5": "#0b4f49",
  "--heat-1": "#86efac",
  "--heat-2": "#facc15",
  "--heat-3": "#f59e0b",
  "--heat-4": "#ea580c",
  "--heat-5": "#dc2626",
  "--heat-6": "#991b1b",
  "--chart-1": "#c2410c",
  "--chart-2": "#00735c",
  "--chart-3": "#a16207",
  "--chart-4": "#2f7fb5",
};

function luminance(hex: string): number {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
}

/** The WCAG contrast of two tokens, as "7.58:1". */
export function contrast(a: string, b: string): string {
  const [hi, lo] = [luminance(VALUES[a]), luminance(VALUES[b])].sort((x, y) => y - x);
  return `${((hi + 0.05) / (lo + 0.05)).toFixed(2)}:1`;
}

export const SURFACES: Swatch[] = [
  { token: "--page", name: "Page", value: VALUES["--page"], use: "The page, and every card on it." },
  { token: "--surface-subtle", name: "Surface, subtle", value: VALUES["--surface-subtle"], use: "Bands, table heads, the idea form, the stage of Home’s answer." },
  { token: "--border", name: "Border", value: VALUES["--border"], use: "Card hairlines. Decoration only.", on: ["--page"], kind: "decor" },
  { token: "--border-strong", name: "Border, strong", value: VALUES["--border-strong"], use: "Fields, neutral chip edges, a pressable card under the pointer.", on: ["--page", "--surface-subtle"], kind: "mark" },
];

export const TEXT: Swatch[] = [
  { token: "--text-strong", name: "Text, strong", value: VALUES["--text-strong"], use: "Headings and numbers.", on: ["--page", "--surface-subtle"], kind: "text" },
  { token: "--text", name: "Text", value: VALUES["--text"], use: "Body.", on: ["--page", "--surface-subtle"], kind: "text" },
  { token: "--text-muted", name: "Text, muted", value: VALUES["--text-muted"], use: "Secondary text, and any text on a tint.", on: ["--page", "--surface-subtle", "--careful-tint"], kind: "text" },
  { token: "--text-subtle", name: "Text, subtle", value: VALUES["--text-subtle"], use: "Captions on white only: under 4.5:1 on the subtle surface, so never there.", on: ["--page"], kind: "text" },
];

export const COBALT: Swatch[] = [
  { token: "--cobalt", name: "Cobalt", value: VALUES["--cobalt"], use: "You: your question, your shop, buttons, links, focus.", on: ["--page", "--surface-subtle", "--cobalt-wash"], kind: "text" },
  { token: "--on-cobalt", name: "On cobalt", value: VALUES["--on-cobalt"], use: "The label of a button, the words of your question.", on: ["--cobalt", "--cobalt-deep"], kind: "text" },
  { token: "--cobalt-deep", name: "Cobalt, deep", value: VALUES["--cobalt-deep"], use: "The accent under the pointer or the finger." },
  { token: "--cobalt-wash", name: "Cobalt wash", value: VALUES["--cobalt-wash"], use: "Small things only: a hovered menu item, a pin’s fill. Never behind a paragraph or a card." },
];

export type RoleId = "good" | "careful" | "risk" | "neutral" | "info" | "idea";
export const ROLES: { id: RoleId; name: string; use: string; solid: boolean }[] = [
  { id: "good", name: "Good", use: "Yes; do this; Win here; a hunch that holds; praise.", solid: true },
  { id: "careful", name: "Careful", use: "Must match; a possible dip; a mixed ruling.", solid: true },
  { id: "risk", name: "Risk", use: "Not yet; an unusual dip; a hunch that does not hold; a complaint; an error.", solid: true },
  { id: "neutral", name: "Neutral", use: "Steady; Low stakes; Quiet and No clear link (dashed); a shop just outside the area.", solid: false },
  { id: "info", name: "Info", use: "Test this first; a wish; the sample banner; facts with no good or bad in them: shares, counts, other shops’ prices, how sure, how steady.", solid: false },
  { id: "idea", name: "Claude’s idea", use: "A play Claude proposed and the data tested.", solid: false },
];

export const MAP_STEPS = ["--map-1", "--map-2", "--map-3", "--map-4", "--map-5"];
/** From this step up a rank badge is white; below it, strong text. */
export const MAP_LIGHT_FROM = 4;

/** Busy hours: six heat steps, very quiet to busiest. */
export const HEAT_STEPS = [
  { token: "--heat-1", word: "Very quiet" },
  { token: "--heat-2", word: "Quiet" },
  { token: "--heat-3", word: "Moderate" },
  { token: "--heat-4", word: "Fairly busy" },
  { token: "--heat-5", word: "Busy" },
  { token: "--heat-6", word: "Busiest" },
];
/** From this step up the few-shops dot is white; below it, strong text. */
export const HEAT_LIGHT_FROM = 5;

/** A mark is a bar, a meter or a dot on white: it takes the colour of what it means. */
export const MARKS: { token: string; name: string; means: string }[] = [
  { token: "--good-edge", name: "Good", means: "Better than average; good news." },
  { token: "--careful-edge", name: "Careful", means: "Below average; watch." },
  { token: "--risk-edge", name: "Risk", means: "Bad news." },
  { token: "--info-edge", name: "Info", means: "A fact with no good or bad in it: a share, a count, another shop’s price, how sure, how steady." },
  { token: "--neutral-edge", name: "Neutral", means: "Low stakes; an empty mark’s outline." },
  { token: "--cobalt", name: "Cobalt", means: "You and your pick." },
  { token: "--idea-edge", name: "Violet", means: "Claude." },
  { token: "--map-4", name: "Teal", means: "Public data and maps." },
];

// each group of shops has a hue and a shape; filled means reviews read, a ring means listed only
export const CHART_HUES = [
  { token: "--chart-2", name: "Bluish green", shape: "circle", group: "strong_popular", means: "Popular and well rated" },
  { token: "--chart-4", name: "Sky", shape: "square", group: "loved_small", means: "Well rated, less known" },
  { token: "--chart-1", name: "Vermilion", shape: "triangle", group: "busy_slipping", means: "Well known, rated below typical" },
  { token: "--chart-3", name: "Ochre", shape: "diamond", group: "struggling", means: "Less known, rated below typical" },
] as const;

/** Padding that grows with the screen. */
export const PADDING = [
  { token: "--row-y / --row-x", use: "A list row; a table row at its outer ends", phone: "8 / 16", tablet: "12 / 24", laptop: "16 / 32" },
  { token: "--cell-gap", use: "Each side, between two table columns", phone: "8", tablet: "12", laptop: "12" },
  { token: "--card-pad", use: "A card", phone: "16", tablet: "20", laptop: "24" },
  { token: "--section-gap", use: "Between two sections of a page", phone: "48", tablet: "64", laptop: "80" },
  { token: "--page-x", use: "The page’s side margin", phone: "16", tablet: "24", laptop: "32" },
];

export const TYPE_SCALE = [
  { role: "Hero", cls: "font-display text-hero text-strong", spec: "Funnel Display 500 · 56/58 · -0.035em · Home, from a laptop up", sample: "Know your block" },
  { role: "Hero, phone", cls: "font-display text-hero-phone text-strong", spec: "Funnel Display 500 · 36/40 · -0.03em · Home, on a phone", sample: "Know your block" },
  { role: "Display", cls: "font-display text-display text-strong", spec: "Funnel Display 500 · 44/47 · -0.035em", sample: "What a report answers" },
  { role: "Ask", cls: "font-display text-ask text-strong", spec: "Funnel Display 500 · 40/48 · -0.03em · the sentence of Try your own idea, from a tablet up", sample: "Should I open a" },
  { role: "Ask, phone", cls: "font-display text-ask-phone text-strong", spec: "Funnel Display 500 · 28/35 · -0.025em · the same sentence on a phone", sample: "Should I open a" },
  { role: "H1", cls: "font-display text-h1 text-strong", spec: "Funnel Display 500 · 34/38 · -0.03em", sample: "Why this answer?" },
  { role: "H2", cls: "font-display text-h2 text-strong", spec: "Funnel Display 500 · 26/31 · -0.025em", sample: "Try your own idea" },
  { role: "H3", cls: "font-display text-h3 text-strong", spec: "Funnel Display 500 · 20/26 · -0.015em", sample: "Few shops stay open late" },
  { role: "Lead", cls: "text-lead", spec: "Funnel Sans 400 · 18/28", sample: "Only 3 of 20 shops open past 10 PM on weeknights." },
  { role: "Body", cls: "text-body", spec: "Funnel Sans 400 · 16/24", sample: "Evenings here are thinly served, so later hours are worth a trial before you commit." },
  { role: "Small", cls: "text-small text-muted", spec: "Funnel Sans 400 or 500 · 14/20 · the smallest text there is", sample: "Google review, Nov 2026" },
  { role: "Figure", cls: "num text-lead font-medium text-strong", spec: "Funnel Sans 400 or 500 · tabular figures · a table cell, a big stat, a field. No mono face", sample: "$6.50   4.5   92   0.3 mi" },
  { role: "Number in a sentence", cls: "num text-lead", spec: "Funnel Sans · tabular figures · the same face as the words round it", sample: "1,201 reviews at 6 of 20 shops" },
];

export const SPACING = [4, 8, 12, 16, 24, 32, 48, 64, 96];

export const RADII = [
  { name: "Mark", cls: "rounded-mark", value: "2", use: "A bar, a swatch, a mark under 16 pixels" },
  { name: "Chip", cls: "rounded-chip", value: "6", use: "Chips, badges" },
  { name: "Control", cls: "rounded-control", value: "10", use: "Buttons, fields, icon tiles" },
  { name: "Card", cls: "rounded-card", value: "14", use: "Cards" },
  { name: "Bubble", cls: "rounded-bubble", value: "18", use: "A chat bubble; the speaker’s corner is 6" },
  { name: "Panel", cls: "rounded-panel", value: "20", use: "Panels, the stage of Home’s answer" },
  { name: "Full", cls: "rounded-full", value: "full", use: "Pills, avatars, rank badges" },
];

export const SHADOWS = [
  { name: "xs", cls: "shadow-xs", use: "A card at rest." },
  { name: "sm", cls: "shadow-sm", use: "A pressable card under the pointer." },
  { name: "md", cls: "shadow-md", use: "Popovers, drawers, the question and the answer floating above Home’s stage." },
  { name: "Overlay", cls: "shadow-overlay", use: "Dialogs only." },
];

export const BREAKPOINTS = [
  { name: "Phone", value: "under 640", use: "One column. Rows stack label over value. A wide table becomes cards." },
  { name: "sm", value: "640", use: "Label and value sit side by side. Padding steps up." },
  { name: "md", value: "768", use: "Two-column lists." },
  { name: "lg", value: "1024", use: "Cards pair up; the site menu sits in the header." },
  { name: "xl", value: "1280", use: "The page column stops growing. Padding steps up again." },
];

export const MOTION = [
  { name: "Quick", value: "120 ms", use: "A button scales to 0.98 under the finger; a hover changes a colour." },
  { name: "Base", value: "200 ms", use: "A popover opens; a pressable card lifts 2 pixels with the sm shadow; the report bar’s line slides to the picked tab; the stage’s pieces follow the pointer and settle back." },
  { name: "Slow", value: "320 ms", use: "Where to open cards slide to their new places when a slider moves; a drawer and Show more fade and grow; the question slides onto Home’s stage." },
  { name: "Arrive", value: "400 ms", use: "The answer arriving (400 of dots, then 400 of fade and rise; on Home’s stage, a rise of 16 pixels with no dots, all of it over by 800); the drinks-a-day number counting up once." },
];

export const VOICE = [
  { rule: "Answer first, in plain words", say: "Yes, with 3 conditions.", not: "Go-with-a-twist verdict: differentiated positioning recommended." },
  { rule: "Every number has a reference point", say: "Only 3 of 20 shops open past 10 PM on weeknights.", not: "3 shops are open late." },
  { rule: "Say how sure, in the same breath", say: "Thin: only 2 shops.", not: "Statistically insignificant (n=2)." },
  { rule: "Uncertainty as odds a person can picture", say: "A dip this deep happens about 1 time in 9 by chance (6 reviews).", not: "p = 0.11." },
  { rule: "Goes with, never causes", say: "A taste complaint goes with about 1.4 fewer stars.", not: "Bad taste costs you 1.4 stars." },
  { rule: "Money is a bar to clear", say: "Each extra late hour needs about 10 drinks to pay for its staff. This is the bar to clear, not a forecast.", not: "You will sell 10 drinks an hour." },
  { rule: "Unknown stays unknown", say: "Hours not known.", not: "Closed. / 0." },
  { rule: "Fair to every shop", say: "Customers mention long waits.", not: "Their service is slow." },
];
