---
name: Block Scout
description: Clear. A plain answer on a white page, cobalt for you, and six status roles that each come with a word and an icon.
colors:
  page: "#ffffff"
  surface-subtle: "#f6f7f9"
  border: "#e4e7ec"
  border-strong: "#7d8799"
  text-strong: "#0f172a"
  text: "#334155"
  text-muted: "#475569"
  text-subtle: "#64748b"
  cobalt: "#1f2de6"
  cobalt-deep: "#1722b8"
  cobalt-wash: "#eef0ff"
  on-cobalt: "#ffffff"
  good: "#15803d"
  good-tint: "#f0fdf4"
  good-edge: "#16a34a"
  careful: "#b45309"
  careful-tint: "#fffbeb"
  careful-edge: "#d97706"
  risk: "#b91c1c"
  risk-tint: "#fef2f2"
  risk-edge: "#dc2626"
  neutral: "#475569"
  neutral-tint: "#f1f5f9"
  neutral-edge: "#7d8799"
  info: "#0369a1"
  info-tint: "#f0f9ff"
  info-edge: "#0284c7"
  idea: "#6d28d9"
  idea-tint: "#f5f3ff"
  idea-edge: "#8b5cf6"
  on-solid: "#ffffff"
  map-1: "#ccebe6"
  map-2: "#8fd3c8"
  map-3: "#3fae9f"
  map-4: "#0f7f73"
  map-5: "#0b4f49"
  heat-1: "#86efac"
  heat-2: "#facc15"
  heat-3: "#f59e0b"
  heat-4: "#ea580c"
  heat-5: "#dc2626"
  heat-6: "#991b1b"
  chart-you: "#1f2de6"
  chart-vermilion: "#c2410c"
  chart-green: "#00735c"
  chart-ochre: "#a16207"
  chart-sky: "#2f7fb5"
typography:
  hero:
    fontFamily: "Funnel Display, ui-sans-serif, system-ui, sans-serif"
    fontSize: "3.5rem"
    fontWeight: 500
    lineHeight: 1.04
    letterSpacing: "-0.035em"
  hero-phone:
    fontFamily: "Funnel Display, ui-sans-serif, system-ui, sans-serif"
    fontSize: "2.25rem"
    fontWeight: 500
    lineHeight: 1.1
    letterSpacing: "-0.03em"
  ask:
    fontFamily: "Funnel Display, ui-sans-serif, system-ui, sans-serif"
    fontSize: "2.5rem"
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: "-0.03em"
  ask-phone:
    fontFamily: "Funnel Display, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 500
    lineHeight: 1.25
    letterSpacing: "-0.025em"
  display:
    fontFamily: "Funnel Display, ui-sans-serif, system-ui, sans-serif"
    fontSize: "2.75rem"
    fontWeight: 500
    lineHeight: 1.06
    letterSpacing: "-0.035em"
  h1:
    fontFamily: "Funnel Display, ui-sans-serif, system-ui, sans-serif"
    fontSize: "2.125rem"
    fontWeight: 500
    lineHeight: 1.12
    letterSpacing: "-0.03em"
  h2:
    fontFamily: "Funnel Display, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.625rem"
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: "-0.025em"
  h3:
    fontFamily: "Funnel Display, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 500
    lineHeight: 1.3
    letterSpacing: "-0.015em"
  lead:
    fontFamily: "Funnel Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 400
    lineHeight: 1.556
  body:
    fontFamily: "Funnel Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  small:
    fontFamily: "Funnel Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.43
  label:
    fontFamily: "Funnel Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 500
    lineHeight: 1.43
  figure:
    fontFamily: "Funnel Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
rounded:
  mark: "2px"
  chip: "6px"
  control: "10px"
  card: "14px"
  bubble: "18px"
  panel: "20px"
  full: "9999px"
spacing:
  "1": "4px"
  "2": "8px"
  "3": "12px"
  "4": "16px"
  "6": "24px"
  "8": "32px"
  "12": "48px"
  "16": "64px"
  "24": "96px"
components:
  card:
    backgroundColor: "{colors.page}"
    textColor: "{colors.text}"
    rounded: "{rounded.card}"
    padding: "32px"
  button-primary:
    backgroundColor: "{colors.cobalt}"
    textColor: "{colors.on-cobalt}"
    rounded: "{rounded.control}"
    height: "44px"
    padding: "0 20px"
  button-primary-hover:
    backgroundColor: "{colors.cobalt-deep}"
  button-secondary:
    backgroundColor: "{colors.page}"
    textColor: "{colors.text-strong}"
    rounded: "{rounded.control}"
    height: "44px"
    padding: "0 16px"
  status-chip-good:
    backgroundColor: "{colors.good-tint}"
    textColor: "{colors.good}"
    typography: "{typography.label}"
    rounded: "{rounded.chip}"
    height: "28px"
    padding: "0 8px"
  status-chip-careful:
    backgroundColor: "{colors.careful-tint}"
    textColor: "{colors.careful}"
    rounded: "{rounded.chip}"
    height: "28px"
  status-chip-risk:
    backgroundColor: "{colors.risk-tint}"
    textColor: "{colors.risk}"
    rounded: "{rounded.chip}"
    height: "28px"
  verdict-pill:
    backgroundColor: "{colors.good}"
    textColor: "{colors.on-solid}"
    rounded: "{rounded.full}"
    height: "40px"
  icon-tile:
    backgroundColor: "{colors.info-tint}"
    textColor: "{colors.info}"
    rounded: "{rounded.control}"
    size: "32px"
  chat-question:
    backgroundColor: "{colors.cobalt}"
    textColor: "{colors.on-cobalt}"
    rounded: "{rounded.bubble}"
    padding: "12px 20px"
  chat-answer:
    backgroundColor: "{colors.page}"
    textColor: "{colors.text}"
    rounded: "{rounded.bubble}"
    padding: "24px"
  field:
    backgroundColor: "{colors.page}"
    textColor: "{colors.text-strong}"
    rounded: "{rounded.control}"
    height: "48px"
---

# Design System: Block Scout

This file is the single source of truth for how Block Scout looks, moves and speaks. The values above are
normative. They live in `web/app/globals.css` as CSS variables mapped onto the Tailwind theme, and every
token and component is rendered at `/design-system`. Change the three together (and
`web/app/design-system/tokens.ts`, which the gallery reads, and `.impeccable/design.json`).

This is version 2, "Clear". It replaced "Survey sheet" (kept as a record in `docs/design/survey-sheet-v1.md`)
after a product designer reviewed the screens: the beige page read as sad, status colours were not recognisable
(tints about 1.2:1 from their cards, map greys 1.3 to 2:1 apart), the Home hero was busy, the question was
nearly invisible, and the verdict took seconds to parse. Clear keeps the structure, the plain words, the honesty
and the rule that colour never works alone. It replaces the world, the palette, the surfaces, the depth and the
motion. D1 piloted it on `/design-system`, Home and the top of Summary; D2 rolled it out to every screen, the
live and error pages included, applied the logo, and removed the earlier look's token names: nothing reads
`--paper`, `--ink`, `--rule` or their kin any more, and `tests/test_web_tokens.py` keeps it so.

## Overview

**Creative North Star: "A clear answer"**

Block Scout reads like a good advisor answering a question you asked. You ask, in your own words, in cobalt.
The answer comes back on a white page: a plain verdict you can read in one second, each condition once with
whether to do it or test it first, how sure we are, and the proof one click away. White keeps it light; the
status colours do one job each and are learned once.

It is an Operate surface with one persuading screen (Home). Its ambition is that nothing needs decoding: the
same status looks the same on every screen, a number always sits beside its reference point, and doubt is said
in words. It rejects the dashboard look (dark panels, glowing charts, a grid of metric cards), the generic
AI-product look (purple gradients, glass, sparkles everywhere) and anything that makes a thin sample look sure
of itself.

**Key Characteristics:**

- White and light: a white page, white cards with a hairline and the softest shadow, one grey band for a change
  of subject.
- Cobalt means you: your question, your shop, what you press, where focus is.
- Six status roles, each a word and an icon as well as a colour: Good, Careful, Risk, Neutral, Info and
  Claude's idea.
- The answer is a conversation: your question in a bubble, the answer in a card.
- Honest about doubt: thin evidence is dashed, dotted, hatched, and says so in words.

## Colors

A white ground, slate text, one saturated accent, and six status roles. Every pair is checked on its real
background by `tests/test_web_tokens.py`: text at 4.5:1 or more, an edge or a mark that carries meaning at 3:1 or
more.

### Surfaces

- **Page** (#ffffff): the page, and every card on it.
- **Surface, subtle** (#f6f7f9): a band for a change of subject, table heads, the idea form, the stage of Home's answer.
- **Border** (#e4e7ec): card hairlines. 1.24:1 on the page: decoration only, never the one thing that says
  something.
- **Border, strong** (#7d8799): fields, neutral chip edges, a pressable card under the pointer. 3.62:1 on the page,
  3.38:1 on the subtle surface.

### Text

- **Text, strong** (#0f172a): headings and numbers. 17.9:1 on the page.
- **Text** (#334155): body. 10.4:1.
- **Text, muted** (#475569): secondary text, and any text on a tint. 7.6:1 on the page, 6.7:1 or more on every tint.
- **Text, subtle** (#64748b): captions on white only. 4.76:1 on the page; 4.44:1 on the subtle surface, so never
  there.

### Cobalt

- **Cobalt** (#1f2de6) means you: your question, your shop in every chart, buttons, links, the focus ring, the text
  caret, the selection. 8.2:1 on the page; white on it is 8.2:1.
- **Cobalt, deep** (#1722b8): the accent under the pointer or the finger.
- **Cobalt wash** (#eef0ff): small things only, such as a hovered menu item or a pin's fill. Never behind a
  paragraph or a whole card: what you picked is shown by a border (see The Border Rule).

### Status roles

Each role is a text and icon colour, a tint and an edge. Good, Careful and Risk also make a solid pill with white
text. A role is always shown with a word and an icon.

| Role | Text and icon | Tint | Edge | On its tint | Edge on tint | White on solid |
|---|---|---|---|---|---|---|
| Good | #15803d | #f0fdf4 | #16a34a | 4.79:1 | 3.15:1 | 5.02:1 |
| Careful | #b45309 | #fffbeb | #d97706 | 4.84:1 | 3.07:1 | 5.02:1 |
| Risk | #b91c1c | #fef2f2 | #dc2626 | 5.91:1 | 4.41:1 | 6.47:1 |
| Neutral | #475569 | #f1f5f9 | #7d8799 | 6.92:1 | 3.31:1 | |
| Info | #0369a1 | #f0f9ff | #0284c7 | 5.57:1 | 3.84:1 | |
| Claude's idea | #6d28d9 | #f5f3ff | #8b5cf6 | 6.48:1 | 3.86:1 | |

Every signal has one role and one icon, set in `web/components/core/status.tsx` (`SIGNALS`):

- **The verdict** (from `verdict` and the number of verdict clauses): go "Yes", Good, circle-check; go with a twist
  "Yes, with 3 conditions", Good, circle-check; no go "Not yet", Risk, circle-x.
- **A condition of the verdict** (from each clause's stance): "Do this", Good, check; "Test this first", Info,
  flask.
- **Stakes**: Win here, Good, target (it left the complaint colour: it is where a new shop stands out); Must
  match, Careful, equals; Low stakes, Neutral, minus; No clear link to stars, Neutral with a dashed edge, question
  mark.
- **A rival's recent reviews**: Steady, Neutral, minus; Possible dip, Careful, falling line; Unusual dip, Risk,
  falling line; Quiet, Neutral with a dashed edge, dashed ring.
- **A tested hunch**: Holds, Good, check; Mixed, Careful, scale; Does not hold, Risk, cross.
- **A review excerpt**: Praise, Good, heart; A complaint, Risk, speech bubble; A wish, Info, lightbulb.
- **Claude's idea**: violet, sparkles. **The sample banner**: Info, the info mark.
- **The best fit** (Where to open): Good, badge-check.
- **How sure** keeps its three-bar meter: Strong, Fair, Thin. It is not good or bad news, so its filled bars are
  Info and its empty bars are outlines.

### Colour by meaning

Black (text-strong) is for text only. Every bar, meter, mark and icon takes the colour of what it means and keeps
a second cue: a direction, a shape, a count or a word. A mark sits on white, where each holds 3:1, and a role's
mark colour is its edge colour. The track behind a bar is a one-pixel #e4e7ec outline, never a grey fill (amber
on #f1f5f9 is only 2.91:1).

| Meaning | Mark | Text | Mark on white |
|---|---|---|---|
| Better than average; good news | Good #16a34a | #15803d | 3.30:1 |
| Below average; watch | Careful #d97706 | #b45309 | 3.19:1 |
| Bad news | Risk #dc2626 | #b91c1c | 4.83:1 |
| A fact with no good or bad in it: a share, a count, another shop's price, how sure, how steady | Info #0284c7 | #0369a1 | 4.10:1 |
| Low stakes; an empty mark's outline | Neutral #7d8799 | #475569 | 3.62:1 |
| You and your pick | Cobalt #1f2de6 | #1f2de6 | 8.15:1 |
| Claude | Violet #8b5cf6 | #6d28d9 | 4.23:1 |
| Public data and maps | Teal #0f7f73 | #0b4f49 | 4.88:1 |

- **Group bars** (Where to open: People, Competition, Room to stand out): above the average a Good bar to the
  right of the line, below it a Careful bar to the left. The direction keeps the meaning without colour.
- **Rank steadiness** (ten marks) and **the how-sure meter**: filled marks in Info, empty marks as #7d8799
  outlines.
- **Stars at stake**: each bar in its group's role (Win here Good, Must match Careful, Low stakes Neutral), the
  likely-range bracket in the role's text colour; a range that reaches zero is hatched and dashed.
- **Who comes** and **the price bars**: Info; your own price is cobalt.
- **How a report is made**: code steps in Info, Claude's steps in violet, the sources in teal (a #ccebe6 tile, a
  #0b4f49 globe), the report in cobalt. The tag takes its step's text colour; the cards' borders stay neutral.

### Charts and the map

- **Categories**: a colour-blind-safe set after Okabe and Ito. Each group of shops has one hue and one shape:
  popular and well rated, bluish green #00735c, a circle; well rated, less known, sky #2f7fb5, a square; well
  known, rated below typical, vermilion #c2410c, a triangle; less known, rated below typical, ochre #a16207, a
  diamond. Filled means reviews read, a ring means listed only. A shop just outside the area is Neutral with a
  dashed ring. Cobalt is never a category: it is you.
- **The map scale**: five teal steps, #ccebe6, #8fd3c8, #3fae9f, #0f7f73, #0b4f49, low to high. A shape always
  carries its rank as a badge too; dark text sits on the first three steps, white on the last two.
- **Busy hours**: six heat steps, very quiet to busiest: #86efac, #facc15, #f59e0b, #ea580c, #dc2626, #991b1b
  (`--heat-1` to `--heat-6`), in the families of Good, Careful and Risk. Lightness falls at every step (L* 87,
  84, 72, 57, 48, 33), so the order survives greyscale, and neighbouring steps stay apart for the three common
  kinds of colour blindness. The six words (Very quiet to Busiest) are always shown, and the legend shows all six
  swatches. A cell keeps a one-pixel edge, so the first step shows on white. The few-shops dot is strong text on
  steps 1 to 4 and white on 5 and 6. The picked cell takes two pixels of white inside two of strong text (cobalt
  on red is only 1.7:1).
- **The street map**: OpenFreeMap's Liberty style (green parks, blue water, coloured roads), with its own pins,
  shop names and 3D buildings hidden, so the only pins are ours; streets, parks and neighborhoods keep their
  names. On it every mark has a two-pixel white halo; a shop whose reviews we read is 14 pixels and filled, a
  listed one 12 pixels, white, with a 2.5-pixel ring. The area's edge is a 2.5-pixel dashed cobalt line on a
  4-pixel white casing, with 6% cobalt inside. Neighborhood fills are laid at 70% with 1.5-pixel white lines
  between them; the picked one takes a 2-pixel cobalt outline on a white casing, a neighborhood with too little
  data is hatched in Neutral, and each ranked one carries a white 24-pixel rank badge. Without tiles the same
  marks and edge are drawn on #f6f7f9. Each legend shows the real shapes and colours.

### Named Rules

**The You Rule.** Cobalt marks what is yours or what you press. If something that is neither wants to be cobalt,
it is wrong.

**The Word First Rule.** No state is told by colour alone. Remove the colour and the word, the icon, the
pattern or the shape still says it.

**The One Role Rule.** A signal has one role on every screen. Good is never used for decoration, Risk never for
emphasis.

**The Text Only Rule.** Black is for text. A bar, a meter, a mark or an icon is never text-strong: it takes the
colour of what it means, and a second cue says the same.

**The Border Rule.** Selected means a border, never a fill. The selected card is white with a two-pixel cobalt
border, drawn as an inset ring so nothing moves, and its rank badge turns solid cobalt with a white number; a
selected row is white inside the same ring. Because a coloured border means "selected", no other card has one.

## Typography

**Display Font:** Funnel Display (with ui-sans-serif, system-ui)
**Body Font:** Funnel Sans (with ui-sans-serif, system-ui)
**Figure Font:** Funnel Sans, with tabular figures. There is no mono face for figures.

A humanist grotesque with a little width in its display cut: plain-spoken, not techy. Headings are Funnel
Display at weight 500 in the strong text colour, set tight. Every figure is Funnel Sans with tabular figures,
whether it stands in a sentence, a table cell, a big stat or a field. The mono face was dropped: it set "4.5" in
mono beside "of" in sans, slashed the zeros, and made a comma read as a gap. The one thing still set in the
system's mono is an API key in its field, which is a string of characters and not a figure.

### Hierarchy

A fixed rem scale (ratio about 1.25 above body). It does not flex with the viewport.

- **Hero** (500, 56/58, -0.035em): Home's promise from a laptop up; 36/40 on a phone (`hero-phone`).
- **Display** (500, 44/47, -0.035em): a page title. H1 size on a phone.
- **Ask** (500, 40/48, -0.03em): the one sentence of "Try your own idea", from a tablet up; 28/35 on a phone
  (`ask-phone`). The text typed into its two fields is H2 in Funnel Sans (H3 on a phone), on the sentence's
  baseline.
- **H1** (500, 34/38, -0.03em): a section of the page.
- **H2** (500, 26/31, -0.025em): a group inside a section, a large quote.
- **H3** (500, 20/26, -0.015em): the title of a card; the verdict pill; your question in its bubble (Funnel Sans
  there).
- **Lead** (400, 18/28): the one sentence that matters in a card; a condition of the verdict (500).
- **Body** (400, 16/24, measure at most 60ch, about 74 characters of Funnel Sans): everything people read.
- **Small** (400, 14/20): attributions, notes, legends, chips. The smallest text there is.
- **Label** (500, 14/20, text-muted): the name of a row. Sentence case, never tracked capitals.
- **Figure** (Funnel Sans 400 or 500, tabular; `.num`, set by `Num` or `Figures`). In a table, figures are right
  aligned under right-aligned heads.

### Named Rules

**The Fourteen Rule.** Nothing is under 14 pixels.

**The One Face Rule.** A figure is set in the text face with tabular figures, everywhere. No mono.

**The One Eyebrow Rule.** Home's hero has one line above its promise ("Seattle · free sample, no sign-up").
Nothing else gets a kicker.

## Layout

A page column 1280 pixels wide at most (`max-w-page`), with a side margin that grows with the screen (below).
A phone is one column. A desktop is a full layout, not a stretched phone column: from 1024 up a screen pairs what
belongs together (the verdict beside the money headline, the map beside the list or the table) and runs short
cards in a row of three. Running text keeps a measure of 60 to 75 characters whatever the column. Cards sit
24 pixels apart. Inside a card the unit is the row.

- **Padding grows with the screen.** A row is one unit tall to two wide. These are responsive tokens in
  `globals.css`; a component uses them (`.card-pad`, `.card-rows`, `.section`, `.row`, `py-row-y`, `px-row-x`,
  `px-cell`, `p-card`) and never a fixed value of its own, and `tests/test_web_tokens.py` checks it.

  | Token | Phone, under 640 | Tablet, 640 to 1279 | Laptop, 1280 and up |
  |---|---|---|---|
  | `--row-y` / `--row-x` (a list row; a table row at its outer ends) | 8 / 16 | 12 / 24 | 16 / 32 |
  | `--cell-gap` (each side, between two table columns) | 8 | 12 | 12 |
  | `--card-pad` | 16 | 20 | 24 |
  | `--section-gap` | 48 | 64 | 80 |
  | `--page-x` (the page's side margin) | 16 | 24 | 32 |

- **ListRow** (`components/core/list-row.tsx`) is the one row for every list: a leading badge, icon or marker; a
  title; one muted line; a trailing value, right aligned; a one-pixel divider. Rivals, who comes, what each
  complaint goes with, alerts, sources and the not-ranked list use it. As a card's own child a list reaches the
  card's two edges (`Sheet rows`), so its heading and its rows share an edge; deeper in a card its rows are flush
  with the text round them.
- **Tables** (the compare table first): striped rows (#f6f7f9 on every other row); pointing at a row darkens it
  to #f1f5f9 and turns its name cobalt, and the whole row is the target for the pointer, a press and the focus
  ring. Columns stand in groups under a head row ("The shops", "The people") with a one-pixel divider between
  groups. Figures are right aligned under right-aligned heads. Rank is the rank badge the map uses. The first
  column stays put while a tablet scrolls the table sideways; from 1280 up nothing scrolls sideways, so the head
  row stays under the report bar while the page scrolls. Under 640 the table becomes cards: each neighborhood's
  figures as rows.

- **Spacing scale** (4-pixel base): 4, 8, 12, 16, 24, 32, 48, 64, 96. No arbitrary value: `tests/test_web_tokens.py`
  fails on a bracketed spacing, radius or shadow class. Tight inside a group (4 to 12), a clear
  step between groups (24 to 32), 48 or more between sections. More space above a heading than below it.
- **Breakpoints**: under 640 one column; 640 (`sm`) label and value side by side; 768 (`md`) two-column lists;
  1024 (`lg`) cards pair up and the money check splits in two; 1280 (`xl`) content stops growing.
- **The frame**: the site header (logo, Home, How it works, Sample report, GitHub; behind "Menu" on a
  phone) scrolls away; a report's own bar (Summary, Competition, Customers, Plan, Where to open, This week) stays
  at the top of the window, and `scroll-padding-top` keeps a focused link clear of it. Where to open is a tab of
  the sample report at its own address (`/where/<concept>`), so "Sample report" is the current header link there
  too.
- **Sideways scroll** belongs only to a wide table or the report bar on a phone, inside its own scroller, with the first
  column pinned and a fade at the edge that still has more.
- **Optical balance** (D2b, D3; `python tools/check_optics.py` measures it in the browser). A block that stands in
  the middle of the page has its centre on the page's centre within 2 pixels (at 1440 and 1920 too) and its left
  edge on the page's left line, never a few pixels off it. Words, the text of a field and
  a mark beside them share one baseline. An icon alone in a tile or a button has its drawing, not its box, on the
  centre; an icon beside words sits between the middle of the small letters and the middle of the capitals. A
  chip, a badge or a pill has the same space left of its first mark as right of its last, measured from the ink
  (a status icon to the square its drawing lives in; an arrow, a chevron or a drawing of our own to its strokes):
  the verdict pill pads 14 on its icon's side and 16 on its words', a chip that opens with shop marks 10 and 12.
  Home's stage, with every piece that breaks out of it, is centred on the centre line of the headline block.
  Section heads, cards and lists start on the page's left line at every size.
- **Touch targets** are 44 pixels high for anything pressed outside running text. Two exceptions, both at least
  24 pixels: a chip inside a row (32 to the eye, 44 to the finger) and a cell of the busy-hours grid.
## Elevation & Depth

Light, in three steps, all from the strong text colour (#0f172a) at 4 to 12 percent. Depth says what can be
pressed or what floats; it is never decoration.

### Shadow Vocabulary

- **xs** (`0 1px 2px rgb(15 23 42 / 0.05), 0 1px 1px rgb(15 23 42 / 0.04)`): a card at rest, with its hairline.
- **sm** (`0 4px 10px -2px rgb(15 23 42 / 0.08), 0 2px 4px -2px rgb(15 23 42 / 0.06)`): a card that is pressed as a
  whole, under the pointer; its edge turns to the strong border. Also a proof chip on Home's stage.
- **md** (`0 14px 32px -10px rgb(15 23 42 / 0.12), 0 4px 10px -4px rgb(15 23 42 / 0.08)`): popovers, drawers, and
  the question and the answer that float above Home's stage (the stage itself is flat). On Summary the answer card
  keeps it.
- **Overlay** (`0 14px 36px -14px rgb(15 23 42 / 0.32), 0 2px 6px -2px rgb(15 23 42 / 0.14)`): dialogs only.

### Named Rules

**The Rest Rule.** At rest a card has the xs shadow and nothing more. A bigger shadow means "this floats" or
"this is under your pointer".

**The No Box In A Box Rule.** A card never holds another framed box of text. Inside a card, an empty or error
state is bare, and groups are separated by hairlines. The one exception is Home's stage, which is a room for
a conversation: a flat, subtle panel its question and its answer break out of.

## Shapes

Five radii and the full round: marks 2 (a bar, a legend swatch, anything under 16 pixels, where 6 would make a
dot), chips and badges 6, buttons and fields 10, cards 14, panels and Home's stage 20, pills, avatars and rank
badges full. A chat bubble is 18 with the speaker's corner at 6: bottom right on your question, top left on the
answer. Borders are one pixel: the hairline for structure, the strong border for fields and neutral chips, a
role's edge on its chip, a dashed edge for what is missing, quiet or unclear. Patterns carry doubt: hatching for
an estimate that reaches zero or a delivery-app price, a dot for an hour that rests on one or two shops.

## Logo

"Your block": a three-by-three grid of rounded city blocks in the strong text colour, with the middle block in
cobalt. It is the product in one picture: the block you are looking at, among the ones around it. The lockup
sets the mark beside "Block Scout" in Funnel Display 500, outlined to paths so it renders where there are no web
fonts (GitHub).

- **Files** (`docs/brand/`): `logo-light.svg` (the lockup for a light ground), `logo-dark.svg` (for a dark one),
  `mark.svg`, `mark-512.png`. `web/app/icon.svg` is the mark as the favicon. In the page the logo is drawn inline
  (`web/components/core/logo.tsx`: `LogoLockup` in the site header at 32 pixels high, `LogoMark` as Block Scout's
  avatar in the chat answer), in the tokens' colours, never as an image file: a browser paints an SVG image on
  the main thread in a document of its own, and that cost Summary a long task. A test keeps the inline drawing
  equal to the brand file.
- **Clear space**: the width of one block on every side of the mark or the lockup. Nothing enters it.
- **Minimum size**: 16 pixels for the mark (each block is then 4 pixels, each street 1). 24 pixels high for the
  lockup; below that, use the mark alone.
- **The only colours allowed**: on a light ground, strong text #0f172a with the cobalt block #1f2de6. On a dark
  ground, near-white #f8fafc with the lighter blue #525eff (cobalt is only 2.3:1 on GitHub's #0d1117). One block
  is coloured, always the middle one. No other tint, gradient, outline or shadow, and the mark is never rotated,
  stretched or re-drawn with a different count of blocks.
- The three options it was chosen from are kept in `docs/brand/options/` (sheet: `docs/design/d1/logo-options.png`).

## Components

All live in `web/components`, typed against `web/lib/report.ts` and `web/lib/where.ts`. Every one takes
`status` (ready, loading, empty, error) and `onRetry`, and holds long text without pushing the page sideways.
Loading is a skeleton where the content will be. Empty says what will appear and how to get it. An error says
what went wrong, that nothing was lost, and offers "Try again".

Where a component below still says "sheet", read "card": the component is named `Sheet` and draws a card.

### Core

- **SiteHeader, AppShell, ReportBar, SampleBanner**: the frame. The root layout draws the site header (the logo,
  then Home, How it works, Sample report, GitHub; behind "Menu" on a phone, the same four), the one `main` and
  the footer. A report's own screens are a sticky bar inside the page, each tab a 16-pixel mark before its name
  (Summary message-square-text, Competition store, Customers users, Plan list-checks, Where to open map, This
  week calendar-days; the mark takes the label's colour); on a phone the bar scrolls sideways with a fade at the
  edge that has more and keeps the current screen in view. The banner is an Info alert that names the sample and
  its day.
- **A tab or a header link** (D3) looks pressable, and the current one has its own colour. The current item is
  cobalt at medium weight over a cobalt line: the bar's sliding line under a tab, a 2-pixel line under the label
  in the header. Colour is never its only cue: the weight and the line say it too. Every other item is in the
  text colour (`text-text`, never muted); under the pointer or a press it stands on a `surface-subtle` pill at
  the control radius and its words go `text-strong`. The pill is always there, clear at rest, so the label
  keeps its place. Header links carry no icon but GitHub's external-link mark. A live report's bar has the same
  order (its own scan between Plan and This week), with its own How it works last.
- **StatusChip, VerdictPill, IconTile** (`status.tsx`): the status set. A chip is its role's tint, a one-pixel
  edge, a 16-pixel icon and the word (a dashed edge for No clear link and Quiet). The verdict pill is solid with
  white text, 40 high. An icon tile is a 32-pixel tinted square, radius 10, at the head of a row.
- **ChatAnswer** (`chat-answer.tsx`, shared by Home and Summary): your question in a right-aligned cobalt bubble,
  white text at 20 pixels (the page's first-level heading on Summary); under the sender line "Block Scout" with a
  24-pixel avatar, the answer as a left-aligned white card with the hairline and the md shadow: the verdict
  pill, each condition once as a row (icon tile, the condition, its stance word), "How sure: Fair" with the meter
  and the reason line, and "See the proof", which opens the first reason's proof on Summary. The stance word
  sits at the row's end where the card is 384 pixels wide or more inside, and under the condition where it is
  narrower (a container query, so the same card is right on Summary and on Home).
- **The stage** (`ChatAnswer framed`, Home's hero; D2b): the conversation on a subtle panel (radius 20, a
  hairline drawn inside it) that its two speakers break out of, both floating above it with the md shadow. From
  1024 up your question leaves the panel's top right corner by 24 pixels up and 32 right, and the answer its
  bottom left corner by 40 left and 32 down; under 1024 both leave by 12. The panel stands back from the column
  by the same amounts, so the answer's left edge and the question's right edge are the column's own and nothing
  enters the page's margin. Two **proof chips** (`components/home/stage-chips.tsx`; 32 high, radius 6, the strong
  border, the sm shadow): half outside the panel's top left corner, the four groups of shops as their marks with
  the number of shops in the area; under the answer's bottom edge, on the stage's right line, the six heat steps
  with the week's busiest hour (the highest of the days' own peak hours, `lib/busy.ts`). A chip stands 16 pixels
  or more clear of the question and of the answer and never sits on either (beside the condition rows the answer
  leaves only 24 pixels of panel, so the hour chip hangs under the answer). Their words and figures are the
  report's, real text read after the answer; the drawings are decoration. Under 640 the chips are hidden. On the
  stage "See the proof" has a line of its own at the left. The hero section clips what leaves it sideways
  (`overflow-x: clip`), never the page, so the header still sticks.
- **VerdictCard**: the earlier answer card. No screen shows it; it stays in the gallery, and its fact chip is
  what a hunch's checks are listed with.
- **ReasonCard**: led by the icon tile and the word of the part of the verdict it supports ("Do this" or "Test
  this first"), then the H3 headline, the number phrase in lead, the meaning, the proof drawer. A count of shops
  up to 30 is drawn one mark each, the counted ones in Info.
- **A step** (`StepItem`): its number in a 32-pixel tile, cobalt because a step is yours to do and violet when the
  step is Claude's idea (with the violet chip "Claude's idea, tested against the data"); then why, "How you'll
  know" and the proof. A watch-out is led by a Careful tile.
- **ListRow, ListRows** (`list-row.tsx`): the one row for every list (see Layout).
- **Illustration** (`illustrations.tsx`): three spot drawings in cobalt and muted text (reading reviews, weighing
  stars, a storefront), hidden from a screen reader. They stand at the head of three sections of How it works,
  and the storefront stands in an empty state that has a frame of its own.
- **CountUp** (`count-up.tsx`): the drinks-a-day number counts up once (see Motion).
- **PriceTip**: the tip, how sure, PriceBars, the caveat, "To do", the price sources.
- **StatChip**: icon, figure, unit. Unknown reads "Not known".
- **HowSureChip**: the three-bar meter and the word in a chip 32 pixels high to the eye with a 44-pixel hit
  area; press or point for the detail (what it rests on, shops agreeing, the likely range, what a full count can
  still get wrong).
- **StatusBadge**: a 28-pixel label with its icon and, under it, the fluke line.
- **RivalCard, RivalGroup, MoreShopsList**: the public figures with the six meta icons, love before
  complaints, the last 30 days, up to three excerpts; compact rows for shops we only listed.
- **QuoteCard**: a review excerpt in H2 (on its own) or lead (inline), with shop, source, month and kind.
- **ProofDrawer, SourceList**: "Why we say this", a native disclosure that opens in place; sources carry
  their fetched date.
- **ProgressStory**: the build steps in the owner's words (`BUILD_STEPS`), with "Step 3 of 6": done (check),
  current (spinning ring in cobalt), waiting (ring). When all are done, "Open your report" is the main action.
  The tools behind each step are named only on "How it works".
- **EmptyState, ErrorState**: framed on the page (dashed for empty, complaint tint for error), bare in a sheet.

### Market

- **MapPanel**: MapLibre GL on OpenFreeMap's free OpenStreetMap tiles, no token. Dashed ink outline for the
  area; a filled dot for a shop we read, a ring for one we listed, a dashed ring for one just outside. When the
  street map cannot load, the same outline and dots are drawn plainly and a line says so.
- **PriceBars**: one bar per posted price, yours in cobalt, a line at the typical price; hatched for a
  delivery app, dashed and left out for another size or drink.
- **BusyHoursStrip**: a table of weekday by hour on the six heat steps, with a readout in words, a dot on
  cells that rest on fewer than three shops, and the late check. Each cell is a button at least 24 pixels wide;
  the grid is one tab stop and the arrow keys walk it.
- **NewArrivals**: license rows with whether our search listed each one.

### Customers and plan

- **StarsAtStake**: a bar to the estimate and a bracket for its range per topic; hatched when the range
  reaches zero.
- **StakesGroups**: Win here, Must match, Low stakes, with what puts a topic in each.
- **HunchCard**: the ruling label (Holds, Mixed, Doesn't hold), the hunch, the ruling, the checks as fact chips.
- **MoneyCheck**: number fields with their sources on the left, results on the right, the price what-if, and
  the late-hour bar with its evidence. Rent is a dashed cobalt field that starts empty. Computed only by
  `web/lib/money.ts`.
- **CalendarStrip**, **CaptionCard**, **CostReceipt**.
- **InStoreSign**: the sign is the card itself: a sheet with a two-pixel ink frame and the words in H1, centred.

### Where to open

- **BestFit**, **WeightSliders** (native range inputs in cobalt, re-ranking with `web/lib/rank.ts`),
  **NeighborhoodMap** (shapes on the five teal steps with rank badges, hatched when unranked, a cobalt outline on the pick, the legend under the map),
  **CompareTable** (sortable, first column pinned, unknown sinks), **RankStability** (ten marks and a sentence).

### Live runs

Added with live runs (R6). Same rules as above.

- **KeysDialog**: the native `<dialog>` opened with `showModal()` (the page behind is inert, Tab stays inside,
  Escape closes it), one sheet with the overlay shadow. The run in one line, the cost note on a sunk panel
  (figures in `.num`), three password fields in mono with "Where to find it", the privacy line, then one filled
  button (Start), "Test keys" and the text button "Forget my keys". A key check is a word and an icon (check,
  cross, question mark), never colour alone.
- **LiveStart**: the button that opens it (secondary look, or a text link with an arrow). Without a live server it
  says so in place, on a sunk panel, with "See the sample instead".
- **LiveBuild, FriendlyFailure**: the ProgressStory of a live run, with "Waking the server, about a minute" as its
  first step when the server was asleep. A failure is an ErrorState in the sheet: its title in words, the
  server's own sentence, "See the sample instead" as the filled button, then "Check your keys" or "Try again".
  An interrupted run says so and never sends itself again.

### Screen pieces

Added with the nine screens (R4). They follow the same rules as the library above.

- **PageHead, Band, Section, NextScreen**: a screen is a run of sections inside the layout's one `main`, each holding the one page column
  (`.wrap`). The first band carries the screen's question as its only first-level heading; a Section opens with a
  second-level heading. Every report screen ends with the **Next card**: one pressable card the page's full
  width, "Next: Competition" with the question that screen answers under it, in that screen's own words
  (`SCREEN_QUESTION` in `app-shell.tsx` feeds both the heading and the card), and a cobalt arrow.
- **ShowMore**: the rest of a list, opened in place. A screen shows at most five sheets and one filled button;
  everything else waits behind "Show more" or a proof drawer.
- **WatchOutList, StepList, SureLine**: ruled rows that lie on the paper, three across on a wide screen. A list
  that would become a wall of cards is a list of rows. A how-sure chip in a row is followed by what it grades
  ("Based on a count of all 20 shops"), because the level belongs to the count, not to the advice built on it.
- **MoneyHeadline**: the drinks a day that cover the costs, with rent as the owner's number.
- **ReadShopsList, LovesAndWishes, WhoComes, PlanBoard, IdeaCard, ForMarketers, AlertList**: the lists of
  Competition, Customers, Plan and This week. A share out of 100 is drawn on a track of 100.
- **RankedCards, BestFit**: Where to open. The sliders sit beside the map they recolor; the ranking is cards, two
  to a row from a laptop up and one on a phone, with unranked neighborhoods in one quieter list; every number waits
  behind "See all the numbers" at full width. A name wraps between words or after a slash, never inside a word. A
  bar to the right of the line is above the average; an outline to the left is below it. Hatching is kept for doubt.
- **Pipeline, HowSureGuide, MethodNotes**: How it works. The steps are sheets set on the paper.
- **HomeStart, BuildReplay**: "Try your own idea" as a left-aligned block in the middle of the page (D3), with
  the section gap above and below: the heading at H1, the subline, then one sentence at the Ask size on one line
  with two comboboxes ("Kind of shop", "Neighborhood": the examples are options, any other words may be typed;
  56 high, 320 and 384 wide), then "Run a live report" with its note beside it, all on the block's left edge.
  From 1280 the line is 30 pixels short of the page column, so the two fields take that room: the block is the
  column, with the same space on both sides and its left edge on the page's line. Under 1280 the sentence wraps
  after the first blank, left-aligned. The sentence's words, the fields' text and the "?" stand on one baseline.
  On a phone the sentence stacks ("Should I open a", field, "shop in", field and "?") and the fields take the
  full width. And the replay of the build steps.

### Buttons and fields

- **Primary**: cobalt fill, white label, 44 high, 10 radius. One per view. Steps up 1 pixel on hover, down on press.
- **Secondary**: white fill, strong border, same size. Every other action shares it.
- **A button that ends in an arrow or a chevron** pads one step less on that side (16 for 20, 14 for 16): the
  glyph is narrower than its box, so equal padding would set the words left of centre.
- **Link**: cobalt, underlined in a lighter cobalt; the underline darkens on hover.
- **Field and combobox**: white fill, strong border, 56 high, 10 radius, its text at H2 in Funnel Sans (H3 on a
  phone) and its example one size down; the list opens under it as a card with the md shadow, the highlighted
  option on the cobalt wash.
- **Number field**: white fill, strong border, figures right-aligned, 44 high. Invalid: a Risk border and a line
  that says what to enter.
- **Focus**: a 2-pixel cobalt ring, 2 pixels off, on everything that takes focus.
## Motion

Motion shows a change of state and nothing else. Nothing moves on scroll. Each moment plays once; nothing loops
except a loading mark while something really is loading (the skeleton, the spinner of a live step of unknown
length), and nothing holds content back more than 400 ms. Four durations and two easings.

- **Quick** (120 ms): a press, a hover's change of colour.
- **Base** (200 ms): a popover opening; a pressable card under the pointer; the report bar's line.
- **Slow** (320 ms): a re-rank, a drawer, Show more, a bar finding its length.
- **Arrive** (400 ms): the answer arriving, the count-up.
- **Easing**: exponential ease-out `cubic-bezier(0.16, 1, 0.3, 1)` for things that arrive; a standard curve
  `cubic-bezier(0.2, 0, 0, 1)` for colour and shadow.

The authored moments, each one-shot:

- **A press** (`.press`): a button scales to 0.98 under the finger over 120 ms.
- **A pressable card** (`.card-press`: the Next card): under the pointer it lifts 2 pixels, its edge turns to
  the strong border and its shadow steps up to sm.
- **The report bar's line**: one cobalt line under the current screen. On the next screen it starts where the
  last screen's line stood and slides to the picked tab (200 ms), Where to open included, though it is another
  address. Without script the current tab keeps a rule of its own. A tab's or a header link's pill fades in
  under the pointer over 120 ms.
- **The answer arrives** (Home and Summary, once per browser session): your question is there at once; three dots
  wait 400 ms beside the sender's name; then the answer fades in and rises 8 pixels over 400 ms. The answer is in
  the server's HTML, so it reads without script; the dots are hidden from a screen reader and nothing is
  announced twice. On a later page of the same session the answer is simply there.
- **The stage arrives** (Home's hero; once per browser session, the first time a quarter of it is in view: at
  load on a laptop, and on a phone, where it starts below the fold, when the reader scrolls to it): the bubble slides in
  from the right and settles with a slight overshoot (320 ms); the answer rises 16 pixels and fades in 120 ms
  later (400 ms); its pill pops from 0.96 to 1; its three rows tick in 60 ms apart; the two chips drift in last.
  Every piece starts within 400 ms and all of it has ended by 800. There are no dots here. Home's headline, the
  largest thing the page paints, never animates. Until it is seen the stage's pieces wait unseen, and only the
  script that will show them hides them (`lib/stage.ts`, printed into the page right after the stage, so it runs
  before the first paint): without script nothing is hidden.
- **The stage follows the pointer** (with a mouse only): its pieces shift up to 6 pixels against the pointer,
  each at its own depth (the bubble 6, the shop chip 5, the answer 4, the hour chip 3, the panel 1), in whole
  pixels so the words stay sharp, and settle back over 200 ms when the pointer leaves the hero. The stage is
  still whenever the mouse is, and nothing loops. On touch there is no shift. Under reduced motion the stage does
  not move at all: no arrival, no shift, the end state at once.
- **The count-up** (the money headline): the drinks-a-day number counts from nothing to its value over 400 ms,
  the first time it scrolls into view. The value is in the server's HTML and is what a screen reader reads; a
  later change (the owner typing their rent) is shown at once.
- **A drawer** ("Why we say this" and every disclosure): it fades and grows open over 320 ms where the browser
  can size it (`::details-content`); elsewhere it opens at once with a short fade.
- **Cards set down** ("Show more"): the opened cards fade in and rise one after another (320 ms, 50 ms apart,
  capped at 150 ms).
- **The re-rank** (Where to open): when a slider changes the order, the cards that change places slide to
  their new places (first, last, invert, play; 320 ms); the others do not move.
- **The step under way** (the build replay): a line crosses the step's row for as long as the step takes, and a
  finished step's check is drawn (260 ms). A step of unknown length (a live run) spins instead.

- **Reduced motion**: with `prefers-reduced-motion: reduce`, each moment is replaced by its end state: every
  animation and transition is cut to nothing, the dots never show, a press and a hovered card do not move, the
  cards of a re-rank change place at once and the count-up shows its value.

## Voice & Tone

A friendly, plain-spoken local advisor: confident, honest about what it does not know, fair to every shop it
names. It says "you". The copy rules from R1 are enforced by `viewmodel.copy_problems`; the UI adds no claims.

- **Answer first.** "Yes, with 3 conditions": get the taste right, build in steady service, test later weeknight
  hours. Each condition is said once, with "Do this" or "Test this first".
- **Every number has a reference point.** "Only 3 of 20 shops open past 10 PM on weeknights."
- **Sentences under 20 words.** No marketing terms outside the marketers' block.
- **How sure, in the same breath.** "Fair evidence: 51 complaints about taste at 6 shops." "Thin: only 2 shops."
- **Uncertainty as odds a person can picture.** "A dip this deep happens about 1 time in 9 by chance (6 reviews)."
  Under one in a hundred: "less than 1 time in 100".
- **Goes with, never causes.** "A taste complaint goes with about 1.4 fewer stars."
- **Money is a bar to clear.** "Each extra late hour needs about 10 drinks to pay for its staff. This is the bar
  to clear, not a forecast." No line says how many drinks a shop will sell.
- **Unknown stays unknown.** "Hours not known." Never zero, never a guess.
- **Fair to every shop.** Love before complaints. "Customers mention long waits", never "their service is slow".
  Nothing about people, staff or hygiene. Captions and signs never name a rival.
- **Errors name the problem and the way out.** "We could not load the map. The shops are still listed below.
  Try again to see them on the map."
## Do's and Don'ts

### Do:

- **Do** keep cobalt (#1f2de6) for what is yours and what you press: your question, your shop, buttons, links,
  focus.
- **Do** pair every status colour with its word and its icon, and every doubt with a pattern (dashed, dotted,
  hatched).
- **Do** take a signal's role and icon from `SIGNALS`, so it looks the same on every screen.
- **Do** put text on a tint in text-muted or stronger, or in the role's own text colour.
- **Do** set every figure in Funnel Sans with tabular numerals, right aligned in a table.
- **Do** show an unknown value as "Not known" in muted text with a dashed edge.
- **Do** keep every text at 14 pixels or more and body copy at most 60ch wide (about 74 characters a line).
- **Do** give every component a loading skeleton, an empty state that teaches, and an error with "Try again".

### Don't:

- **Don't** use text-subtle on anything but white, or the hairline border as the only sign of a state.
- **Don't** use a gradient, glass, a glow, or a shadow bigger than xs on a card at rest.
- **Don't** put a framed box inside a card (Home's stage is the one room).
- **Don't** tell a state by colour alone, or use red and green as the only difference between two things.
- **Don't** type a colour, or a bracketed spacing, radius or shadow value, into a component: use a token.
- **Don't** use a mono face for anything but an API key in its field.
- **Don't** colour a bar, a meter or an icon black, fill a bar's track with grey, or show "selected" with a fill.
- **Don't** track capitals, add a kicker beyond Home's one eyebrow, or number sections that have no order.
- **Don't** fade sections in on scroll, add an entrance beyond the moments above, or move anything when reduced
  motion is on.
- **Don't** let the UI write or change a number, a price, a name or a quote: it renders the report.
