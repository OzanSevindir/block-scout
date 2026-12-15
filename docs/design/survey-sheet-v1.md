---
name: Block Scout
description: A survey sheet for shop owners. Warm paper, ink, ruled white sheets and one accent.
colors:
  paper: "#f3f0e8"
  sheet: "#fdfcf9"
  sunk: "#ebe7dc"
  ink: "#1b1814"
  ink-muted: "#504a43"
  ink-faint: "#6b645b"
  cobalt: "#1f2de6"
  cobalt-deep: "#1722b8"
  cobalt-wash: "#e9eafb"
  on-cobalt: "#ffffff"
  praised: "#1f5a3c"
  praised-bg: "#e2ecdf"
  mixed: "#6b4a00"
  mixed-bg: "#f2e6c4"
  complaint: "#8f2f12"
  complaint-bg: "#f5ddd0"
  nodata: "#504a43"
  nodata-bg: "#ebe7dc"
  chart-you: "#1f2de6"
  chart-vermilion: "#c2410c"
  chart-green: "#00735c"
  chart-ochre: "#a16207"
  chart-sky: "#2f7fb5"
  chart-grey: "#57514a"
  seq-1: "#ebe7dc"
  seq-2: "#d5cebf"
  seq-3: "#b4ab99"
  seq-4: "#8b8272"
  seq-5: "#5d554a"
  seq-6: "#2e2923"
typography:
  hero:
    fontFamily: "Funnel Display, ui-sans-serif, system-ui, sans-serif"
    fontSize: "3.75rem"
    fontWeight: 400
    lineHeight: 1.02
    letterSpacing: "-0.04em"
  display:
    fontFamily: "Funnel Display, ui-sans-serif, system-ui, sans-serif"
    fontSize: "2.75rem"
    fontWeight: 400
    lineHeight: 1.06
    letterSpacing: "-0.035em"
  h1:
    fontFamily: "Funnel Display, ui-sans-serif, system-ui, sans-serif"
    fontSize: "2.125rem"
    fontWeight: 400
    lineHeight: 1.12
    letterSpacing: "-0.03em"
  h2:
    fontFamily: "Funnel Display, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.625rem"
    fontWeight: 400
    lineHeight: 1.2
    letterSpacing: "-0.025em"
  h3:
    fontFamily: "Funnel Display, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 400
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
    fontFamily: "DM Mono, ui-monospace, Menlo, Consolas, monospace"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "-0.01em"
    fontFeature: "tnum"
rounded:
  control: "8px"
  panel: "12px"
  card: "20px"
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
  sheet:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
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
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    height: "44px"
    padding: "0 16px"
  chip-how-sure:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.control}"
    height: "32px"
    padding: "0 10px"
  badge-unusual-dip:
    backgroundColor: "{colors.complaint-bg}"
    textColor: "{colors.complaint}"
    rounded: "{rounded.control}"
    height: "28px"
  badge-possible-dip:
    backgroundColor: "{colors.mixed-bg}"
    textColor: "{colors.mixed}"
    rounded: "{rounded.control}"
    height: "28px"
  input-number:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    typography: "{typography.figure}"
    rounded: "{rounded.control}"
    height: "44px"
    width: "112px"
---

# Design System: Block Scout

This file is the single source of truth for how Block Scout looks, moves and speaks. The values above are
normative. They live in `web/app/globals.css` as CSS variables mapped onto the Tailwind theme, and every
token and component is rendered in every state at `/design-system`. Change the three together.

The direction was chosen by the owner after the R2 comparison (`docs/design/r2/`): direction B, "Survey sheet",
warmed, with direction A's small meta icons.

## Overview

**Creative North Star: "The Survey Sheet"**

Block Scout reads like a surveyor's report on one city block: a warm paper page, near-black ink, flat white
sheets ruled into rows, and exactly one colour that is not ink. The owner arrives with one question and gets the
answer first. Everything after it is evidence, laid out so a number is never more than one tap from where it came
from. Warmth comes from the paper, the words and the type, not from decoration.

It is an Operate surface. Its ambition is precision: the same row, the same label, the same chip, on every
screen. It rejects the dashboard look (dark panels, glowing charts, a grid of metric cards), the marketing look
(gradients, big hero numbers) and anything that makes a thin sample look sure of itself.

**Key Characteristics:**

- Flat and ruled: sheets lie on the page, rows are separated by hairlines, nothing floats at rest.
- One accent: cobalt means your shop or the thing to press. Nothing else is cobalt.
- Words carry meaning, colour repeats it: every status has a word and a mark.
- Stand-alone figures in a mono face, everything else in a humanist sans.
- Honest about doubt: thin evidence is dashed, dotted, hatched, and says so in words.

## Colors

Warm neutrals with a single saturated accent. Text contrast is at least 4.5 to 1 everywhere it is read.

### Primary

- **Cobalt** (#1f2de6): the only accent. Your shop in every chart, the one filled button on a view, the focus
  ring, the text caret, the selection. 7.2:1 on paper, 8.0:1 on a sheet; white on it is 8.2:1.
- **Cobalt, deep** (#1722b8): the accent under the pointer or the finger.
- **Cobalt wash** (#e9eafb): the row or the shape the owner picked.

### Neutral

- **Paper** (#f3f0e8): the page. Warm off-white, never pure white.
- **Sheet** (#fdfcf9): cards and panels. Always lighter than the page, never darker.
- **Sunk** (#ebe7dc): wells: tracks, skeletons, resting chips, the sample banner.
- **Ink** (#1b1814): everything people read. 15.5:1 on paper.
- **Ink, muted** (#504a43): reading labels and secondary lines. 7.7:1 on paper, 7.1:1 on the sunk ground.
- **Ink, faint** (#6b645b): dates and units only, never a sentence. 5.1:1 on paper.
- **Rule** (ink at 13%), **Rule, strong** (ink at 30%) and **Rule, control** (ink at 50%): hairlines between rows;
  the frame of a resting button or chip; an edge that carries meaning (a field, an empty mark, an hour with no
  data), which needs 3:1 against the sheet.

### Semantic

Each is a text colour on its own tint (6.3:1 or better), and each is always shown with a word and an icon.

- **Praised** (#1f5a3c on #e2ecdf): what people love, a hunch that holds, an event that helps sales. Heart or
  check, "Praise".
- **Mixed** (#6b4a00 on #f2e6c4): mixed views, a possible dip, Must match. Scale or equals sign, "Mixed".
- **Complaint** (#8f2f12 on #f5ddd0): what people complain about, an unusual dip, Win here, an error. Speech
  bubble or alert, "A complaint".
- **No data** (#504a43 on #ebe7dc, dashed border): unknown, shown as "Not known", never as zero.

They map onto three families of labels:

- **Statuses** (a rival's last 30 days): Steady (muted on sunk, minus sign), Possible dip (mixed, falling line),
  Unusual dip (complaint, falling line, a border), Quiet (faint, dashed ring).
- **How sure**: Strong, Fair, Thin. Carried by a three-bar meter in ink and the word; no hue. Thin has a dashed
  border and says why: "Thin: only 2 shops".
- **Stakes groups**: Win here (complaint), Must match (mixed), Low stakes (muted on sunk).

### Charts

- **Categories**: a colour-blind-safe set after Okabe and Ito: vermilion #c2410c, bluish green #00735c, ochre
  #a16207, sky #2f7fb5, warm grey #57514a. Cobalt is never a category: it is you.
- **Rest** (ink at 50%): every bar that is not the point of the chart (3.3:1 on the sheet). Hatching on it is
  drawn in the sheet's colour.
- **Sequential** (six steps, #ebe7dc to #2e2923): quiet to busy in the busy-hours strip, low to high score on
  the neighborhood map. It is ink, lightness only, so it survives greyscale and leaves cobalt free.

### Named Rules

**The One Accent Rule.** Cobalt marks your shop and the main action. If a second thing on a view wants to be
cobalt, one of them is wrong.

**The Word First Rule.** No state is told by colour alone. Remove the colour and the label, the icon, the
pattern or the shape still says it.

**The Lighter Sheet Rule.** A card is lighter than the page it lies on, never darker.

## Typography

**Display Font:** Funnel Display (with ui-sans-serif, system-ui)
**Body Font:** Funnel Sans (with ui-sans-serif, system-ui)
**Figure Font:** DM Mono (with ui-monospace, Menlo, Consolas)

A humanist grotesque with a little width in its display cut: plain-spoken, not techy. Headings are set light
(weight 400) and tight, so size does the work. The mono face is for figures that stand alone: a table cell, a big
stat, a number in a ring, a field. A figure inside a sentence stays in Funnel Sans with tabular figures.

### Hierarchy

A fixed rem scale (ratio about 1.25 above body). It does not flex with the viewport; the display size steps down
one level on a phone.

- **Hero** (400, 60/61, -0.04em): Home's promise only, from a laptop up. Display size below that.
- **Display** (400, 44/47, -0.035em): the verdict sentence and a page title. H1 size on a phone.
- **H1** (400, 34/38, -0.03em): a section of the page.
- **H2** (400, 26/31, -0.025em): a group inside a section, a large quote.
- **H3** (400, 20/26, -0.015em): the title of a sheet.
- **Lead** (400, 18/28): the one sentence that matters in a card; a quote set inline.
- **Body** (400, 16/24, measure at most 60ch, about 74 characters of Funnel Sans): everything people read.
- **Small** (400, 14/20): attributions, notes, legends. The smallest text people read.
- **Label** (500, 14/20, ink-muted): the name of a row. Sentence case, never tracked capitals.
- **Figure** (DM Mono 400 or 500, tabular; `.figure`, or `Mono` where a thousands comma can occur): a table cell, a
  big stat, a number in a ring, a field.
- **Number in a sentence** (Funnel Sans, tabular figures; `.num`, set by `Figures`): "1,201 reviews", "14 of every
  100". A weight heavier where the number is the point.

### Named Rules

**The Fourteen Rule.** Nothing a person reads is under 14 pixels, and labels use the darker muted ink.

**The Figures Only Rule.** Mono is for a number that stands alone, with its unit sign: a table cell, a big stat, a
field. The words after it ("a month", "of its own peak") go back to the text face. A number inside a sentence is
never mono: a mono comma opens a gap as wide as a digit ("1 , 201"), so sentences use the text face with tabular
figures, and `Mono` pulls the comma in where a stand-alone figure has one.

## Layout

A page column 1280 pixels wide at most (`max-w-page`), with 16 pixels of margin on a phone and 24 from 640 up.
A phone is one column. A desktop is a full layout, not a stretched phone column: from 1024 up a screen pairs what
belongs together (the verdict beside the money headline, the map beside the list or the table) and runs short
cards in a row of three. Running text keeps a measure of 60 to 75 characters whatever the column. Sheets sit
20 pixels apart; sections are 64 to 96 apart. Inside a sheet the unit is the ruled row: a label column of
160 pixels beside the value from 640 up, label over value below it.

- **Spacing scale** (4-pixel base): 4, 8, 12, 16, 24, 32, 48, 64, 96. Tight inside a group (4 to 12), a clear
  step between groups (24 to 32), 48 or more between sections. More space above a heading than below it.
- **Breakpoints**: under 640 one column; 640 (`sm`) label and value side by side; 768 (`md`) two-column lists;
  1024 (`lg`) cards pair up and the money check splits in two; 1280 (`xl`) content stops growing.
- **Sideways scroll** belongs only to a wide table or the phone menu, inside its own scroller, with the first
  column pinned and a fade at the edge that still has more.
- **Touch targets** are 44 pixels high for anything pressed outside running text. Two exceptions, both at least
  24 pixels: a chip inside a row (32 to the eye, 44 to the finger) and a cell of the busy-hours grid.

## Elevation & Depth

Flat. A sheet does not cast a shadow; depth is the step from paper to sheet and the hairline round it.

### Shadow Vocabulary

- **Overlay** (`0 14px 36px -14px rgb(27 24 20 / 0.32), 0 2px 6px -2px rgb(27 24 20 / 0.14)`): only for what
  floats above the page: a popover, a notice.

### Named Rules

**The Flat At Rest Rule.** If it is not above the page, it has no shadow.

**The No Box In A Box Rule.** A sheet never holds another framed box of text. Inside a sheet, an empty or error
state is bare, and groups are separated by rules.

## Shapes

Soft corners in three sizes: controls 8 pixels, panels 12 (a map, a well, a popover), sheets 20. Borders are one
pixel: a hairline for structure, a strong rule for resting buttons and chips, a control rule for fields and
empty marks, a dashed rule for what is missing or thin. The one
two-pixel border is the frame of the counter sign and the cobalt outline of the picked shape. Patterns carry
doubt: hatching for an estimate that reaches zero or a delivery-app price, a dot for an hour that rests on one
or two shops.

## Components

All live in `web/components`, typed against `web/lib/report.ts` and `web/lib/where.ts`. Every one takes
`status` (ready, loading, empty, error) and `onRetry`, and holds long text without pushing the page sideways.
Loading is a skeleton where the content will be. Empty says what will appear and how to get it. An error says
what went wrong, that nothing was lost, and offers "Try again".

### Core

- **SiteHeader, AppShell, ReportBar, SampleBanner**: the frame. The root layout draws the site header (wordmark, Sample report, Where to open, How it works), the one `main` and the footer; a report's own screens are a bar inside the page. The current screen is marked by weight and an ink rule (never
  cobalt), the menu scrolls sideways on a phone, the banner names the sample and its week on sunk.
- **VerdictCard**: the question in lead, the verdict in display, then one ruled row per clause: "Do this" (check)
  or "Test this first" (flask), with fact chips. The one filled button on the view.
- **ReasonCard**: H3 headline, the number phrase in lead, the meaning, the proof drawer. A count of shops up to
  30 is drawn one mark each.
- **RecipeStep**: a numbered step (order matters), its timing, why, "How you'll know", proof.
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
- **BusyHoursStrip**: a table of weekday by hour in the sequential scale, with a readout in words, a dot on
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
  **NeighborhoodMap** (shapes in the sequential scale, hatched when unranked, a cobalt outline on the pick),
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
  second-level heading; the last band names the next screen.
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
- **HomeStart, BuildReplay**: Home's fields and actions, and the replay of the build steps.

### Buttons and fields

- **Primary**: cobalt fill, white label, 44 high, 8 radius. One per view. Steps up 1 pixel on hover, down on press.
- **Secondary**: sheet fill, strong rule, same size. Every other action shares it.
- **Link**: ink, underlined in the strong rule; the underline darkens on hover.
- **Number field**: paper fill, control rule, figures right-aligned, 44 high. Invalid: complaint border and a line
  that says what to enter.
- **Focus**: a 2-pixel cobalt ring, 2 pixels off, on everything that takes focus.

## Motion

Motion shows a change of state and nothing else. Nothing moves on scroll. On Home the sample's verdict sheet
settles in once on load (320 ms), because Home is the one screen that persuades. Beyond that, four authored
moments, each one-shot and made of the sheet's own material (a rule drawn, a mark inked), never a fade of words:

- **The verdict, ruled and signed** (Summary): each hairline of the full verdict card draws from the left
  (480 ms, rows 80 ms apart), each stance mark inks in as its line lands, and the meter on the "How sure" row
  fills last. The words are on the sheet from the first paint. The compact preview on Home stays still.
- **The step under way** (the build replay): an ink line crosses the step's row for as long as the step takes,
  and a finished step's check is drawn (260 ms). A step of unknown length (a live run) spins instead.
- **Cards set down** ("Show more"): the opened cards arrive one after another (320 ms, 50 ms apart, capped at
  150 ms).
- **The re-rank glide** (Where to open): when a slider changes the order, the cards that change places glide
  to their new places (320 ms); the others do not move.

- **Quick** (120 ms): a press, a hover.
- **Base** (200 ms): a drawer or a popover opening.
- **Slow** (320 ms): a re-rank, a bar finding its length.
- **Easing**: exponential ease-out `cubic-bezier(0.16, 1, 0.3, 1)` for things that arrive; a standard curve
  `cubic-bezier(0.2, 0, 0, 1)` for colour.
- **Reduced motion**: with `prefers-reduced-motion: reduce`, every animation and transition is cut to nothing
  and buttons do not move.

## Voice & Tone

A friendly, plain-spoken local advisor: confident, honest about what it does not know, fair to every shop it
names. It says "you". The copy rules from R1 are enforced by `viewmodel.copy_problems`; the UI adds no claims.

- **Answer first.** "Yes, if you get the taste right, build in steady service, and test later weeknight hours."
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

- **Do** keep cobalt (#1f2de6) for your shop and the one main action on a view.
- **Do** pair every status colour with its word and its icon, and every doubt with a pattern (dashed, dotted,
  hatched).
- **Do** set stand-alone figures in DM Mono with tabular numerals, and the words after them in Funnel Sans.
- **Do** separate rows with a hairline (ink at 13%) and keep sheets flat.
- **Do** show an unknown value as "Not known" in muted ink with the dashed ring.
- **Do** keep reading text at 14 pixels or more and body copy at most 60ch wide (about 74 characters a line).
- **Do** give every component a loading skeleton, an empty state that teaches, and an error with "Try again".

### Don't:

- **Don't** use a second accent, a gradient, glass, or a shadow on anything at rest.
- **Don't** make a card darker than the page, or put a framed box inside a sheet.
- **Don't** tell a state by colour alone, or use red and green as the only difference between two things.
- **Don't** set sentences, labels or buttons in the mono face, nor a number inside a sentence.
- **Don't** track capitals, add a kicker above a heading, or number sections that have no order.
- **Don't** fade words in, fade sections in on scroll, add an entrance beyond the four moments above, or move
  anything when reduced motion is on.
- **Don't** let the UI write or change a number, a price, a name or a quote: it renders the report.
