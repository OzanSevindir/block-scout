// The Clear half of /design-system: the colour roles with their contrast, every status with its role, the verdict
// pills, icon tiles, the chat answer, buttons, fields, cards and their shadows, the scales, the map steps and the
// chart hues. Everything is drawn from the tokens; the contrast figures are computed from them.
import type { ReactNode } from "react";
import { ArrowRight } from "lucide-react";
import type { ReportView } from "@/lib/report";
import { ChatAnswer } from "@/components/core/chat-answer";
import { ChatReplay } from "@/components/core/chat-arrival";
import { SureMeter } from "@/components/core/chips";
import { buttonPrimary, buttonSecondary, Sheet } from "@/components/core/states";
import { IconTile, SIGNALS, StatusChip, VerdictPill, type Signal } from "@/components/core/status";
import { BetaTag } from "@/components/live/beta";
import { ComboSpecimen } from "./specimens";
import { BREAKPOINTS, CHART_HUES, COBALT, contrast, MAP_LIGHT_FROM, MAP_STEPS, MOTION, RADII, ROLES, SHADOWS, SPACING, SURFACES, TEXT, TYPE_SCALE, VALUES, VOICE, type Swatch } from "./tokens";

function Block({ id, title, lead, children }: { id: string; title: string; lead?: string; children: ReactNode }) {
  return (
    <Sheet id={id}>
      <h3 className="text-h2">{title}</h3>
      {lead ? <p className="mt-1 max-w-[65ch] text-muted">{lead}</p> : null}
      <div className="mt-4">{children}</div>
    </Sheet>
  );
}

const FLOOR = { text: "text needs 4.5:1", mark: "an edge or mark needs 3:1", decor: "decoration: no floor" } as const;

function Row({ swatch }: { swatch: Swatch }) {
  return (
    <li className="ruled grid grid-cols-[auto_minmax(0,1fr)] items-start gap-x-4 py-3">
      <span aria-hidden="true" className="h-12 w-14 rounded-control border border-border" style={{ background: `var(${swatch.token})` }} />
      <div className="min-w-0">
        <p>
          <span className="font-medium text-strong">{swatch.name}</span> <span className="figure text-small text-muted">{swatch.value}</span>
        </p>
        <p className="text-small text-muted">{swatch.use}</p>
        {swatch.on ? (
          <p className="text-small text-muted">
            {swatch.on.map((bg) => `${contrast(swatch.token, bg)} on ${bg.slice(2)}`).join(" · ")}
            {swatch.kind ? ` (${FLOOR[swatch.kind]})` : null}
          </p>
        ) : null}
        <p className="figure text-small text-muted">{swatch.token}</p>
      </div>
    </li>
  );
}

// every signal with the word the report gives it, grouped as the screens meet them
const STATUSES: { group: string; items: { signal: Signal; word: string }[] }[] = [
  { group: "A condition of the verdict", items: [{ signal: SIGNALS.stance.commit, word: "Do this" }, { signal: SIGNALS.stance.test, word: "Test this first" }] },
  {
    group: "What costs stars",
    items: [
      { signal: SIGNALS.stakes.win_here, word: "Win here" },
      { signal: SIGNALS.stakes.must_match, word: "Must match" },
      { signal: SIGNALS.stakes.low_stakes, word: "Low stakes" },
      { signal: SIGNALS.stakes.no_clear_link, word: "No clear link to stars" },
    ],
  },
  {
    group: "A rival’s recent reviews",
    items: [
      { signal: SIGNALS.rival.steady, word: "Steady" },
      { signal: SIGNALS.rival.possible_dip, word: "Possible dip" },
      { signal: SIGNALS.rival.unusual_dip, word: "Unusual dip" },
      { signal: SIGNALS.rival.quiet, word: "Quiet" },
    ],
  },
  { group: "A tested hunch", items: [{ signal: SIGNALS.ruling.holds, word: "Holds" }, { signal: SIGNALS.ruling.mixed, word: "Mixed" }, { signal: SIGNALS.ruling.doesnt_hold, word: "Does not hold" }] },
  { group: "A review excerpt", items: [{ signal: SIGNALS.quote.pro, word: "Praise" }, { signal: SIGNALS.quote.con, word: "A complaint" }, { signal: SIGNALS.quote.wish, word: "A wish" }] },
  { group: "Claude and the sample", items: [{ signal: SIGNALS.idea, word: "Claude’s idea" }, { signal: SIGNALS.sample, word: "A sample report" }] },
];

const ROLE_WORD = { good: "Good", careful: "Careful", risk: "Risk", neutral: "Neutral", info: "Info", idea: "Claude’s idea" } as const;

function Shape({ shape, token, filled }: { shape: (typeof CHART_HUES)[number]["shape"]; token: string; filled: boolean }) {
  const paint = filled ? { fill: `var(${token})`, stroke: `var(${token})` } : { fill: "none", stroke: `var(${token})` };
  return (
    <svg viewBox="0 0 24 24" className="size-6" aria-hidden="true" strokeWidth={2} strokeLinejoin="round" {...paint}>
      {shape === "circle" ? <circle cx="12" cy="12" r="8" /> : shape === "square" ? <rect x="4.5" y="4.5" width="15" height="15" rx="1" /> : shape === "triangle" ? <path d="M12 3.5 21 19.5H3Z" /> : <path d="M12 2.5 21.5 12 12 21.5 2.5 12Z" />}
    </svg>
  );
}

export function TokenGallery({ report }: { report: ReportView }) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6">
      <Block id="color" title="Colour roles" lead="A white page, slate text and cobalt for you. Each figure is the contrast of the token on the ground it is used on, computed from the values.">
        <div className="grid gap-x-8 md:grid-cols-2">
          <div>
            <p className="label">Surfaces</p>
            <ul className="mt-1">{SURFACES.map((s) => <Row key={s.token} swatch={s} />)}</ul>
            <p className="label mt-6">Cobalt means you</p>
            <ul className="mt-1">{COBALT.map((s) => <Row key={s.token} swatch={s} />)}</ul>
          </div>
          <div>
            <p className="label">Text</p>
            <ul className="mt-1">{TEXT.map((s) => <Row key={s.token} swatch={s} />)}</ul>
          </div>
        </div>
      </Block>

      <Block id="status" title="Status roles" lead="Six roles, each a text colour, a tint and an edge. A role never works alone: every chip has its word and its icon.">
        {/* on a phone the table scrolls sideways: it takes focus so the arrow keys can scroll it */}
        <div className="overflow-x-auto" tabIndex={0} role="group" aria-label="The six status roles and their contrast">
          <table className="w-full min-w-[44rem] text-left text-small">
            <thead>
              <tr className="bg-surface-subtle text-muted">
                {["Role", "Chip", "Text on tint", "Edge on tint", "Text on white", "Solid pill", "Used for"].map((h) => (
                  <th key={h} scope="col" className="px-3 py-2 font-medium">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {ROLES.map((r) => {
                const sample: Signal = r.id === "good" ? SIGNALS.stance.commit : r.id === "careful" ? SIGNALS.stakes.must_match : r.id === "risk" ? SIGNALS.rival.unusual_dip : r.id === "neutral" ? SIGNALS.rival.steady : r.id === "info" ? SIGNALS.sample : SIGNALS.idea;
                return (
                  <tr key={r.id} className="ruled align-top">
                    <th scope="row" className="px-3 py-3 font-medium text-strong">
                      {r.name}
                      <span className="figure block font-normal text-muted">{VALUES[`--${r.id}`]}</span>
                    </th>
                    <td className="px-3 py-3">
                      <StatusChip signal={sample}>{r.name}</StatusChip>
                    </td>
                    <td className="figure px-3 py-3">{contrast(`--${r.id}`, `--${r.id}-tint`)}</td>
                    <td className="figure px-3 py-3">{contrast(`--${r.id}-edge`, `--${r.id}-tint`)}</td>
                    <td className="figure px-3 py-3">{contrast(`--${r.id}`, "--page")}</td>
                    <td className="figure px-3 py-3">{r.solid ? contrast("--on-solid", `--${r.id}`) : "none"}</td>
                    <td className="px-3 py-3 text-muted">{r.use}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="label mt-8">Every status, with its role</p>
        <ul className="mt-1 grid gap-x-8 md:grid-cols-2">
          {STATUSES.map((g) => (
            <li key={g.group} className="ruled py-3">
              <p className="text-small text-muted">{g.group}</p>
              <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-3">
                {g.items.map((x) => (
                  <li key={x.word} className="flex flex-col gap-1">
                    <StatusChip signal={x.signal}>{x.word}</StatusChip>
                    <span className="text-small text-muted">
                      {ROLE_WORD[x.signal.role]}
                      {"dashed" in x.signal && x.signal.dashed ? ", dashed" : ""}
                    </span>
                  </li>
                ))}
              </ul>
            </li>
          ))}
          <li className="ruled py-3">
            <p className="text-small text-muted">How sure: the three-bar meter, in Neutral</p>
            <ul className="mt-2 flex flex-wrap gap-x-6 gap-y-2">
              {(["strong", "fair", "thin"] as const).map((l) => (
                <li key={l} className="inline-flex items-center gap-2 text-small font-medium text-strong">
                  <SureMeter level={l} />
                  {l.charAt(0).toUpperCase() + l.slice(1)}
                </li>
              ))}
            </ul>
          </li>
        </ul>
      </Block>

      <Block id="verdict" title="Verdict pills and icon tiles" lead="The verdict is the one solid status on a view: white text on the role’s colour. An icon tile is a 32-pixel tinted square at the head of a row.">
        <ul className="flex flex-wrap items-center gap-3">
          <li>
            <VerdictPill verdict="go" conditions={0} />
          </li>
          <li>
            <VerdictPill verdict="go_with_twist" conditions={report.verdict_clauses.length} />
          </li>
          <li>
            <VerdictPill verdict="no_go" conditions={0} />
          </li>
        </ul>
        <ul className="mt-6 flex flex-wrap gap-x-6 gap-y-3">
          {[
            { signal: SIGNALS.stance.commit, word: "Do this" },
            { signal: SIGNALS.stance.test, word: "Test this first" },
            { signal: SIGNALS.stakes.win_here, word: "Win here" },
            { signal: SIGNALS.stakes.must_match, word: "Must match" },
            { signal: SIGNALS.rival.unusual_dip, word: "Unusual dip" },
            { signal: SIGNALS.rival.steady, word: "Steady" },
            { signal: SIGNALS.idea, word: "Claude’s idea" },
          ].map((x) => (
            <li key={x.word} className="inline-flex items-center gap-3">
              <IconTile signal={x.signal} />
              <span className="font-medium text-strong">{x.word}</span>
            </li>
          ))}
        </ul>
      </Block>

      <Block id="chat" title="The chat answer" lead="Your question in a cobalt bubble, the answer in a white card. On a first visit the answer arrives once: three dots for 400 ms, then a fade and an 8-pixel rise over 400 ms. Under reduced motion it is simply there.">
        <div className="max-w-prose">
          <ChatAnswer view={report} id="chat-specimen" framed />
        </div>
        <div className="mt-4">
          <ChatReplay targetId="chat-specimen" />
        </div>
      </Block>

      <Block id="controls" title="Buttons, fields and comboboxes" lead="One filled button on a view. A link is cobalt. A field has the strong border, so its edge reads at 3:1 or more.">
        <div className="flex flex-wrap items-center gap-4">
          <button type="button" className={buttonPrimary}>
            See a sample report
            <ArrowRight aria-hidden="true" className="size-4" />
          </button>
          <button type="button" className={buttonSecondary}>
            Run a live report
            <BetaTag />
          </button>
          <button type="button" className={buttonSecondary} disabled>
            Not available
          </button>
          <a href="#controls" className="link inline-flex min-h-11 items-center gap-1.5 font-medium">
            Compare neighborhoods
            <ArrowRight aria-hidden="true" className="size-4" />
          </a>
        </div>
        <div className="mt-6 grid max-w-prose gap-4">
          <label className="grid gap-2">
            <span className="label">A text field</span>
            <input type="text" placeholder="Monthly rent" className="h-12 w-full rounded-control border border-border-strong bg-page px-3 text-strong placeholder:text-subtle hover:border-strong sm:w-72" />
          </label>
          <div className="grid gap-2">
            <p className="label">Two comboboxes: the examples are options, any other words may be typed</p>
            <ComboSpecimen kinds={["bubble tea", "ramen", "coffee"]} areas={["University District", "Capitol Hill"]} />
          </div>
        </div>
      </Block>

      <Block id="cards" title="Cards and their shadows" lead="A card is white with a hairline and the xs shadow. A bigger shadow means it floats, or it is under your pointer.">
        <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {SHADOWS.map((s) => (
            <li key={s.name} className={`rounded-card border border-border bg-page p-4 ${s.cls}`}>
              <p className="font-medium text-strong">{s.name}</p>
              <p className="text-small text-muted">{s.use}</p>
            </li>
          ))}
        </ul>
        <a href="#cards" className="card card-press mt-6 block max-w-prose p-4">
          <span className="block font-medium text-strong">A card you press as a whole</span>
          <span className="block text-small text-muted">Point at it: the edge turns to the strong border and the shadow steps up to sm.</span>
        </a>
      </Block>

      <Block id="type" title="Type" lead="Funnel Display at 500 for headings, Funnel Sans for everything read, DM Mono for stand-alone figures. Nothing under 14 pixels.">
        <ul>
          {TYPE_SCALE.map((t) => (
            <li key={t.role} className="ruled grid gap-x-6 gap-y-1 py-3 md:grid-cols-[16rem_minmax(0,1fr)]">
              <p className="text-small text-muted">
                <span className="font-medium text-strong">{t.role}</span>
                <span className="block">{t.spec}</span>
              </p>
              <p className={`${t.cls} min-w-0 [overflow-wrap:anywhere]`}>{t.sample}</p>
            </li>
          ))}
        </ul>
      </Block>

      <Block id="scales" title="Spacing, radius and breakpoints" lead="A 4-pixel base. No arbitrary spacing, radius or shadow value appears in a component.">
        <ul className="flex flex-wrap items-end gap-x-6 gap-y-4">
          {SPACING.map((s) => (
            <li key={s} className="flex flex-col items-start gap-2">
              <span aria-hidden="true" className="h-4 rounded-mark bg-cobalt" style={{ width: s }} />
              <span className="figure text-small text-muted">{s}</span>
            </li>
          ))}
        </ul>
        <ul className="mt-8 grid grid-cols-2 gap-6 sm:grid-cols-4 lg:grid-cols-7">
          {RADII.map((r) => (
            <li key={r.name}>
              <span aria-hidden="true" className={`block h-16 border border-border-strong bg-surface-subtle ${r.cls} ${r.name === "Full" ? "w-16" : "w-full"}`} />
              <p className="mt-2 font-medium text-strong">
                {r.name} <span className="figure text-small font-normal text-muted">{r.value}</span>
              </p>
              <p className="text-small text-muted">{r.use}</p>
            </li>
          ))}
        </ul>
        <ul className="mt-8">
          {BREAKPOINTS.map((b) => (
            <li key={b.name} className="ruled grid grid-cols-[6rem_6rem_minmax(0,1fr)] gap-x-4 py-2 text-small">
              <span className="font-medium text-strong">{b.name}</span>
              <span className="figure text-muted">{b.value}</span>
              <span className="text-muted">{b.use}</span>
            </li>
          ))}
        </ul>
      </Block>

      <Block id="map" title="The map scale and the chart hues" lead="Five teal steps, low to high, and a rank badge on every shape so the order is a number as well as a colour. Four chart hues, each with its own shape: filled is measured, outlined is estimated.">
        <ol className="grid grid-cols-5 gap-2">
          {MAP_STEPS.map((token, i) => (
            <li key={token} className="relative flex h-24 items-end rounded-chip border border-border p-2" style={{ background: `var(${token})` }}>
              {/* the best score is the darkest step and rank 1 */}
              <span className="absolute top-2 right-2 inline-flex size-7 items-center justify-center rounded-full border border-border bg-page text-small font-medium text-strong shadow-xs">
                <span className="num">{MAP_STEPS.length - i}</span>
              </span>
              <span className={`figure text-small ${i + 1 >= MAP_LIGHT_FROM ? "text-on-solid" : "text-strong"}`}>{VALUES[token]}</span>
            </li>
          ))}
        </ol>
        <p className="mt-2 text-small text-muted">
          Text on a step: strong text on the first three ({contrast("--text-strong", "--map-3")} on the third), white on the last two ({contrast("--on-solid", "--map-4")} on the fourth).
        </p>
        <ul className="mt-8 grid gap-x-8 sm:grid-cols-2 lg:grid-cols-4">
          {CHART_HUES.map((h) => (
            <li key={h.token} className="ruled flex items-center gap-3 py-3">
              <Shape shape={h.shape} token={h.token} filled />
              <Shape shape={h.shape} token={h.token} filled={false} />
              <span className="min-w-0">
                <span className="block font-medium text-strong">
                  {h.name}, {h.shape}
                </span>
                <span className="figure block text-small text-muted">
                  {VALUES[h.token]} · {contrast(h.token, "--page")}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </Block>

      <Block id="motion" title="Motion" lead="A change of state and nothing else. Cut to nothing under reduced motion.">
        <ul>
          {MOTION.map((m) => (
            <li key={m.name} className="ruled grid grid-cols-[6rem_6rem_minmax(0,1fr)] gap-x-4 py-2 text-small">
              <span className="font-medium text-strong">{m.name}</span>
              <span className="figure text-muted">{m.value}</span>
              <span className="text-muted">{m.use}</span>
            </li>
          ))}
        </ul>
      </Block>

      <Block id="voice" title="Voice" lead="A friendly, plain-spoken local advisor: honest about what it does not know, fair to every shop it names.">
        <ul>
          {VOICE.map((v) => (
            <li key={v.rule} className="ruled grid gap-x-6 gap-y-1 py-3 md:grid-cols-3">
              <p className="font-medium text-strong">{v.rule}</p>
              <p>
                <StatusChip signal={SIGNALS.ruling.holds} className="mr-2">
                  Say
                </StatusChip>
                {v.say}
              </p>
              <p className="text-muted">
                <StatusChip signal={SIGNALS.ruling.doesnt_hold} className="mr-2">
                  Not
                </StatusChip>
                {v.not}
              </p>
            </li>
          ))}
        </ul>
      </Block>
    </div>
  );
}
