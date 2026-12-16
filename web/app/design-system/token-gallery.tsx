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
import { BREAKPOINTS, CHART_HUES, COBALT, contrast, HEAT_LIGHT_FROM, HEAT_STEPS, MAP_LIGHT_FROM, MAP_STEPS, MARKS, MOTION, PADDING, RADII, ROLES, SHADOWS, SPACING, SURFACES, TEXT, TYPE_SCALE, VALUES, VOICE, type Swatch } from "./tokens";
import { NextScreen, SCREEN_QUESTION } from "@/components/core/app-shell";
import { CountUp } from "@/components/core/count-up";
import { Illustration } from "@/components/core/illustrations";
import { LogoLockup, LogoMark } from "@/components/core/logo";
import { ListRow, ListRows } from "@/components/core/list-row";
import { StageChips } from "@/components/home/stage-chips";
import { EdgeMark, RankBadge, ShopMark } from "@/components/market/markers";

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
          <span className="font-medium text-strong">{swatch.name}</span> <span className="num text-small text-muted">{swatch.value}</span>
        </p>
        <p className="text-small text-muted">{swatch.use}</p>
        {swatch.on ? (
          <p className="text-small text-muted">
            {swatch.on.map((bg) => `${contrast(swatch.token, bg)} on ${bg.slice(2)}`).join(" · ")}
            {swatch.kind ? ` (${FLOOR[swatch.kind]})` : null}
          </p>
        ) : null}
        <p className="num text-small text-muted">{swatch.token}</p>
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
                      <span className="num block font-normal text-muted">{VALUES[`--${r.id}`]}</span>
                    </th>
                    <td className="px-3 py-3">
                      <StatusChip signal={sample}>{r.name}</StatusChip>
                    </td>
                    <td className="num px-3 py-3">{contrast(`--${r.id}`, `--${r.id}-tint`)}</td>
                    <td className="num px-3 py-3">{contrast(`--${r.id}-edge`, `--${r.id}-tint`)}</td>
                    <td className="num px-3 py-3">{contrast(`--${r.id}`, "--page")}</td>
                    <td className="num px-3 py-3">{r.solid ? contrast("--on-solid", `--${r.id}`) : "none"}</td>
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
          <ChatAnswer view={report} id="chat-specimen" />
        </div>
        <div className="mt-4">
          <ChatReplay targetId="chat-specimen" />
        </div>
      </Block>

      <Block id="stage" title="The stage" lead="Home’s hero. The question breaks out of the panel’s top right corner and the answer out of its bottom left, both floating above it; one proof chip sits half outside the top left corner and one hangs under the answer, each 16 pixels or more clear of the question and the answer (hidden on a phone). It arrives once, the first time it is in view (the bubble slides in and settles, the answer rises 16 pixels, its pill pops, its rows tick in, the chips drift in last, all over by 800 ms). With a mouse its pieces then shift up to 6 pixels against the pointer. Under reduced motion nothing moves.">
        <div className="max-w-prose py-2">
          <ChatAnswer
            view={report}
            id="stage-specimen"
            framed
            chips={<StageChips groups={report.rival_groups} shops={report.customers.shops_total} busy={report.busy_hours} />}
          />
        </div>
        <div className="mt-6">
          <ChatReplay targetId="stage-specimen" />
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
        <div className="mt-6 grid gap-6 sm:grid-cols-2">
          <a href="#cards" className="card card-press card-pad block">
            <span className="block font-medium text-strong">A card you press as a whole</span>
            <span className="block text-small text-muted">Point at it: the edge turns to the strong border, it lifts two pixels and the shadow steps up to sm.</span>
          </a>
          <div className="card card-pad picked">
            <span className="flex items-center gap-2 font-medium text-strong">
              <RankBadge rank={2} picked />A selected card
            </span>
            <span className="block text-small text-muted">Selected means a border, never a fill: two pixels of cobalt drawn inside the card, so nothing moves, and a solid cobalt badge. No other card has a coloured border.</span>
          </div>
        </div>
      </Block>

      <Block id="type" title="Type" lead="Funnel Display at 500 for headings, Funnel Sans for everything read, figures included: one face for figures, tabular, and no mono. Nothing under 14 pixels.">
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
              <span className="num text-small text-muted">{s}</span>
            </li>
          ))}
        </ul>
        <ul className="mt-8 grid grid-cols-2 gap-6 sm:grid-cols-4 lg:grid-cols-7">
          {RADII.map((r) => (
            <li key={r.name}>
              <span aria-hidden="true" className={`block h-16 border border-border-strong bg-surface-subtle ${r.cls} ${r.name === "Full" ? "w-16" : "w-full"}`} />
              <p className="mt-2 font-medium text-strong">
                {r.name} <span className="num text-small font-normal text-muted">{r.value}</span>
              </p>
              <p className="text-small text-muted">{r.use}</p>
            </li>
          ))}
        </ul>
        <div className="mt-8 overflow-x-auto" tabIndex={0} role="group" aria-label="Padding by screen size, scrolls sideways">
          <table className="w-full min-w-[36rem] border-separate border-spacing-0 text-left text-small">
            <caption className="pb-2 text-left text-muted">Padding grows with the screen. A row is one unit tall to two wide. Components use these tokens, never a value of their own.</caption>
            <thead>
              <tr>
                {["Token", "Used for", "Phone, under 640", "Tablet, 640 to 1279", "Laptop, 1280 and up"].map((h, i) => (
                  <th key={h} scope="col" className={`border-b border-border bg-surface-subtle px-cell py-2 font-medium text-muted first:pl-row-x last:pr-row-x ${i > 1 ? "text-right" : ""}`}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {PADDING.map((p, i) => (
                <tr key={p.token} className={i % 2 === 1 ? "bg-surface-subtle" : undefined}>
                  <th scope="row" className="py-row-y pr-cell pl-row-x font-medium whitespace-nowrap text-strong">{p.token}</th>
                  <td className="px-cell py-row-y text-muted">{p.use}</td>
                  <td className="num px-cell py-row-y text-right">{p.phone}</td>
                  <td className="num px-cell py-row-y text-right">{p.tablet}</td>
                  <td className="num py-row-y pr-row-x pl-cell text-right">{p.laptop}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="card card-rows mt-8 max-w-prose">
          <p className="mb-3 font-medium text-strong">ListRow: one row for every list</p>
          <ListRows>
            <ListRow lead={<RankBadge rank={1} />} title="A leading badge, icon or marker" line="A title, then one muted line" value={<span className="num font-medium text-strong">4.5</span>} />
            <ListRow lead={<ShopMark group="strong_popular" kind="read" />} title="A trailing value, right aligned" line="A hairline between rows; padding from --row-y and --row-x" value={<span className="num font-medium text-strong">1,201</span>} />
            <ListRow picked lead={<RankBadge rank={2} picked />} title="A selected row" line="The same two-pixel cobalt ring, inside the row" value={<span className="num font-medium text-strong">7 of 10</span>} />
          </ListRows>
        </div>
        <ul className="mt-8">
          {BREAKPOINTS.map((b) => (
            <li key={b.name} className="ruled grid grid-cols-[6rem_6rem_minmax(0,1fr)] gap-x-4 py-2 text-small">
              <span className="font-medium text-strong">{b.name}</span>
              <span className="num text-muted">{b.value}</span>
              <span className="text-muted">{b.use}</span>
            </li>
          ))}
        </ul>
      </Block>

      <Block id="marks" title="Colour by meaning" lead="Black is for text only. A bar, a meter, a mark or an icon takes the colour of what it means and keeps a second cue: a direction, a shape, a count or a word. Marks sit on white, where each holds 3:1; the track behind a bar is a one-pixel outline, never a grey fill.">
        <ul className="grid gap-x-8 sm:grid-cols-2">
          {MARKS.map((m) => (
            <li key={m.token} className="ruled grid grid-cols-[6rem_minmax(0,1fr)] items-center gap-x-4 py-3">
              <span aria-hidden="true" className="h-2.5 rounded-mark border border-border">
                <span className="block h-full w-2/3 rounded-mark" style={{ background: `var(${m.token})` }} />
              </span>
              <span className="min-w-0">
                <span className="block font-medium text-strong">
                  {m.name} <span className="num text-small font-normal text-muted">{VALUES[m.token]} · {contrast(m.token, "--page")} on white</span>
                </span>
                <span className="block text-small text-muted">{m.means}</span>
              </span>
            </li>
          ))}
        </ul>
      </Block>

      <Block id="map" title="The map scale, the heat steps and the chart hues" lead="Five teal steps for a score on the map, low to high, with a rank badge on every shape so the order is a number as well as a colour. Six heat steps for busy hours. Four chart hues, each with its own shape: filled means reviews read, a ring means listed only.">
        <ol className="grid grid-cols-5 gap-2">
          {MAP_STEPS.map((token, i) => (
            <li key={token} className="relative flex h-24 items-end rounded-chip p-2 edge-in" style={{ background: `var(${token})` }}>
              {/* the best score is the darkest step and rank 1 */}
              <RankBadge rank={MAP_STEPS.length - i} className="absolute top-2 right-2" />
              <span className={`num text-small ${i + 1 >= MAP_LIGHT_FROM ? "text-on-solid" : "text-strong"}`}>{VALUES[token]}</span>
            </li>
          ))}
        </ol>
        <p className="mt-2 text-small text-muted">
          Text on a step: strong text on the first three ({contrast("--text-strong", "--map-3")} on the third), white on the last two ({contrast("--on-solid", "--map-4")} on the fourth). On the street map the steps are laid at 70% and parted by white lines.
        </p>
        <ol className="mt-8 grid grid-cols-3 gap-2 sm:grid-cols-6">
          {HEAT_STEPS.map((h, i) => (
            <li key={h.token} className="relative flex h-20 flex-col justify-end rounded-chip p-2 edge-in" style={{ background: `var(${h.token})` }}>
              {/* the few-shops dot: strong text on the first four steps, white on the last two */}
              <span aria-hidden="true" className={`absolute top-2 right-2 size-1.5 rounded-full ${i + 1 >= HEAT_LIGHT_FROM ? "bg-on-solid" : "bg-strong"}`} />
              <span className={`text-small font-medium ${i + 1 >= HEAT_LIGHT_FROM ? "text-on-solid" : "text-strong"}`}>{h.word}</span>
              <span className={`num text-small ${i + 1 >= HEAT_LIGHT_FROM ? "text-on-solid" : "text-strong"}`}>{VALUES[h.token]}</span>
            </li>
          ))}
        </ol>
        <p className="mt-2 text-small text-muted">
          Busy hours, very quiet to busiest, in the families of Good, Careful and Risk. Lightness falls at every step, so the order holds in greyscale; every cell keeps a one-pixel edge, and the picked cell takes a white ring inside a strong ring.
        </p>
        <ul className="mt-8 grid gap-x-8 sm:grid-cols-2 lg:grid-cols-4">
          {CHART_HUES.map((h) => (
            <li key={h.token} className="ruled flex items-center gap-3 py-3">
              <ShopMark group={h.group} kind="read" />
              <ShopMark group={h.group} kind="listed" />
              <span className="min-w-0">
                <span className="block font-medium text-strong">
                  {h.name}, {h.shape}
                </span>
                <span className="block text-small text-muted">{h.means}</span>
                <span className="num block text-small text-muted">
                  {VALUES[h.token]} · {contrast(h.token, "--page")}
                </span>
              </span>
            </li>
          ))}
        </ul>
        <ul className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-small text-muted">
          <li className="inline-flex items-center gap-2"><ShopMark kind="nearby" />Just outside the area: neutral, a dashed ring</li>
          <li className="inline-flex items-center gap-2"><EdgeMark />The area’s edge: dashed cobalt on a white casing</li>
        </ul>
      </Block>

      <Block id="pieces" title="The logo, the Next card and the illustrations" lead="The logo is “Your block”: nine city blocks, the middle one yours. Every report screen ends with one card that leads on. Three line drawings in cobalt and muted text stand at the head of How it works and in an empty state that has room.">
        <div className="flex flex-wrap items-center gap-x-10 gap-y-6">
          <LogoLockup className="h-10 w-auto" />
          {[16, 32, 64].map((size) => (
            <span key={size} className="inline-flex" style={{ width: size, height: size }}>
              <LogoMark className="h-full w-full" />
            </span>
          ))}
          <p className="max-w-[44ch] text-small text-muted">Clear space: one block’s width on every side. Smallest: 16 pixels for the mark, 24 pixels high for the lockup. Colours: strong text and cobalt on a light ground; near-white and the lighter blue on a dark one (docs/brand/logo-dark.svg).</p>
        </div>
        <div className="mt-8">
          <NextScreen current="summary" screens={[{ id: "summary", label: "Summary", href: "#pieces" }, { id: "competition", label: "Competition", href: "#pieces", question: SCREEN_QUESTION.competition }]} />
        </div>
        <ul className="mt-2 flex flex-wrap gap-x-12 gap-y-6">
          {(["reviews", "stars", "shop"] as const).map((spot) => (
            <li key={spot} className="flex items-center gap-4">
              <Illustration spot={spot} />
              <span className="text-small text-muted">{spot === "reviews" ? "Reading reviews" : spot === "stars" ? "Weighing stars" : "A storefront"}</span>
            </li>
          ))}
        </ul>
        <p className="mt-8 flex items-baseline gap-3">
          <CountUp value={report.money_check.outputs.find((o) => o.id === "staff_only_drinks_per_day")?.value ?? 0} className="num font-display text-display text-strong" />
          <span className="text-small text-muted">A number that counts up once, over 400 ms, the first time it scrolls into view.</span>
        </p>
      </Block>

      <Block id="motion" title="Motion" lead="A change of state and nothing else. Each plays once; nothing loops, and nothing holds content back more than 400 ms. Under reduced motion each is replaced by its end state.">
        <ul>
          {MOTION.map((m) => (
            <li key={m.name} className="ruled grid grid-cols-[6rem_6rem_minmax(0,1fr)] gap-x-4 py-2 text-small">
              <span className="font-medium text-strong">{m.name}</span>
              <span className="num text-muted">{m.value}</span>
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
