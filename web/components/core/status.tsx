// The status set of Clear: six roles (Good, Careful, Risk, Neutral, Info, Claude's idea), each a text colour, a
// tint and an edge, and three ways to show one: a chip, a solid pill for the verdict, and an icon tile.
// A role never works alone: every use carries a word and an icon. Which signal takes which role and icon is
// decided in one place, SIGNALS below, so the same thing looks the same on every screen.
import type { ReactNode } from "react";
import {
  BadgeCheck,
  Check,
  CircleCheck,
  CircleDashed,
  CircleHelp,
  CircleX,
  Equal,
  FlaskConical,
  Heart,
  Info,
  Lightbulb,
  MessageCircle,
  Minus,
  Scale,
  Sparkles,
  Target,
  TrendingDown,
  TrendingUp,
  TriangleAlert,
  X,
  type LucideIcon,
} from "lucide-react";
import { cx } from "@/lib/format";

export type Role = "good" | "careful" | "risk" | "neutral" | "info" | "idea";

// the classes are written out in full: the stylesheet is built from the class names it can read here
const ROLE: Record<Role, { text: string; tint: string; edge: string; solid: string | null }> = {
  good: { text: "text-good", tint: "bg-good-tint", edge: "border-good-edge", solid: "bg-good" },
  careful: { text: "text-careful", tint: "bg-careful-tint", edge: "border-careful-edge", solid: "bg-careful" },
  risk: { text: "text-risk", tint: "bg-risk-tint", edge: "border-risk-edge", solid: "bg-risk" },
  neutral: { text: "text-neutral", tint: "bg-neutral-tint", edge: "border-neutral-edge", solid: null },
  info: { text: "text-info", tint: "bg-info-tint", edge: "border-info-edge", solid: null },
  idea: { text: "text-idea", tint: "bg-idea-tint", edge: "border-idea-edge", solid: null },
};

/** The role's text colour, for a word that stands beside its icon tile. */
export function roleText(role: Role): string {
  return ROLE[role].text;
}

export type Signal = { role: Role; icon: LucideIcon; /** A dashed edge: nothing was found, which is not the same as nothing there. */ dashed?: boolean };

/** Every signal the report shows, with its role and icon. The word always comes from the report. */
export const SIGNALS = {
  verdict: {
    go: { role: "good", icon: CircleCheck },
    go_with_twist: { role: "good", icon: CircleCheck },
    no_go: { role: "risk", icon: CircleX },
  },
  // a part of the verdict: do it, or try it first
  stance: {
    commit: { role: "good", icon: Check },
    test: { role: "info", icon: FlaskConical },
  },
  // what costs stars
  stakes: {
    win_here: { role: "good", icon: Target },
    must_match: { role: "careful", icon: Equal },
    low_stakes: { role: "neutral", icon: Minus },
    no_clear_link: { role: "neutral", icon: CircleHelp, dashed: true },
  },
  // a rival's recent reviews
  rival: {
    steady: { role: "neutral", icon: Minus },
    possible_dip: { role: "careful", icon: TrendingDown },
    unusual_dip: { role: "risk", icon: TrendingDown },
    quiet: { role: "neutral", icon: CircleDashed, dashed: true },
  },
  // how a tested hunch came out
  ruling: {
    holds: { role: "good", icon: Check },
    mixed: { role: "careful", icon: Scale },
    doesnt_hold: { role: "risk", icon: X },
  },
  // what a review excerpt is
  quote: {
    pro: { role: "good", icon: Heart },
    con: { role: "risk", icon: MessageCircle },
    wish: { role: "info", icon: Lightbulb },
  },
  // what could go wrong
  watch_out: { role: "careful", icon: TriangleAlert },
  // what a dated event near the shop tends to do to sales
  calendar: {
    up: { role: "good", icon: TrendingUp },
    down: { role: "careful", icon: TrendingDown },
  },
  // the neighborhood the scan picked
  best_fit: { role: "good", icon: BadgeCheck },
  idea: { role: "idea", icon: Sparkles },
  sample: { role: "info", icon: Info },
} as const satisfies Record<string, Signal | Record<string, Signal>>;

/** A status as a chip: its tint, a one-pixel edge, a 16-pixel icon and the word. */
export function StatusChip({
  signal,
  children,
  className,
}: {
  signal: Signal;
  /** The word. Never left out: the colour only repeats it. */
  children: ReactNode;
  className?: string;
}) {
  const r = ROLE[signal.role];
  const Icon = signal.icon;
  return (
    <span
      className={cx(
        "inline-flex min-h-7 w-fit max-w-full min-w-0 items-center gap-1.5 rounded-chip border px-2 py-0.5 text-small font-medium",
        r.text,
        r.tint,
        r.edge,
        signal.dashed && "border-dashed",
        className,
      )}
    >
      <Icon aria-hidden="true" className="size-4 shrink-0" strokeWidth={2} />
      <span className="min-w-0 [overflow-wrap:anywhere]">{children}</span>
    </span>
  );
}

/** A 32-pixel tinted square with the role's icon: the mark at the head of a row. */
export function IconTile({ signal, className }: { signal: Signal; className?: string }) {
  const r = ROLE[signal.role];
  const Icon = signal.icon;
  return (
    <span aria-hidden="true" className={cx("inline-flex size-8 shrink-0 items-center justify-center rounded-control", r.text, r.tint, className)}>
      <Icon className="size-4" strokeWidth={2} />
    </span>
  );
}

type Verdict = keyof typeof SIGNALS.verdict;

/** The verdict in words: "Yes", "Yes, with 3 conditions", or "Not yet". The count is the number of parts the verdict lists. */
export function verdictWords(verdict: Verdict, conditions: number): string {
  if (verdict === "no_go") return "Not yet";
  if (verdict === "go" || conditions === 0) return "Yes";
  return `Yes, with ${conditions} ${conditions === 1 ? "condition" : "conditions"}`;
}

/** The verdict as a solid pill with white text: the one loud status on a view. */
export function VerdictPill({ verdict, conditions, className }: { verdict: Verdict; conditions: number; className?: string }) {
  const signal = SIGNALS.verdict[verdict];
  const Icon = signal.icon;
  return (
    <span
      className={cx(
        "inline-flex min-h-10 w-fit max-w-full items-center gap-2 rounded-full py-1.5 pr-4 pl-3.5 font-display text-h3 text-on-solid",
        ROLE[signal.role].solid,
        className,
      )}
    >
      <Icon aria-hidden="true" className="size-5 shrink-0" strokeWidth={2} />
      <span className="min-w-0 [overflow-wrap:anywhere]">
        <span className="num">{verdictWords(verdict, conditions)}</span>
      </span>
    </span>
  );
}

export const ROLE_NAMES: Record<Role, string> = { good: "Good", careful: "Careful", risk: "Risk", neutral: "Neutral", info: "Info", idea: "Claude’s idea" };
