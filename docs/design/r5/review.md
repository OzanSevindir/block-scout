# R5: the quality pass

No new features. R4b (the touch-ups from the R4 review) shipped first, on its own, as `beab9f0`. This file
records what the R5 checks found, what was fixed and what was left, with the reason.

Screens are in this folder under the R4 names (`<screen>-<size>-first.png`, `<screen>-<size>-full.png`).

## Scores

| Check | Before | After |
|---|---|---|
| Lighthouse, Summary on a phone (mobile emulation, simulated 4x CPU) | not measured in R4 | final build, three runs: performance 94, 89 and 93 (median 93); accessibility 100 and best practices 100 every run |
| axe-core, nine screens at 1440 and 390, Chromium | 2 serious (How it works), 2 moderate (Plan, This week) | none |
| axe-core, the same in WebKit | not run | none |
| Tap targets under 44 px at 390 (`tools/check_a11y.py`) | 165 flagged (93 busy-hours cells, 62 chips already 44 px by their hit area, 9 skip links, 1 link) | 0 |
| Tab stops without a visible focus ring, 1440 | 0 | 0 |
| Jargon outside For marketers (`tools/check_screen_text.py`) | 8 hits | 0 |
| Numbers on screen not traced to the sample or to money.ts and rank.ts | 1 (the table's "Top 2, of 10" head) | 0 |
| Plan's height on a phone | 7,734 px (R4) | 4,996 px |
| Sideways scroll at 1440 and 390, Chromium and WebKit | none | none |
| impeccable audit (accessibility, performance, theming, responsive, integrity, each of 4) | R3b code scan: 3 on each of five, 15/20 | 15/20 (3 on each), before the fixes below; not re-scored after |
| ui-ux-pro-max pre-delivery checklist | not run | 7 FAIL, all fixed |

Lighthouse, run by run: 79 on the first run, with two review agents loading the machine; 94 and 95 on the
next two before the review fixes; 94, 89 and 93 on the final build. The largest paint is the verdict sentence at
3.0 s on the simulated slow phone, and nothing shifts (layout shift 0). The spread comes from total blocking
time (90 to 250 ms between runs of the same build, one framework chunk's long task varying from 89 to 187 ms).
The review fixes added 12 KB of script (the error page boundary and the rent announcer). One of the three final
runs is under 90; the median is above it.

## R4b: the touch-ups (commit `beab9f0`)

- Home's "See a sample report" opens Summary; the replay is behind "Watch how a report is built" on Home and
  How it works.
- Customers opens with three lines of what people love, then what costs stars.
- Where to open: sliders beside the map, ranked cards two to a row, every number behind "See all the numbers".
- Wording: "Top 2 in 9 of 10 slider settings"; "Waiting: reviews mention it, but it shows no clear link to
  stars."; a range that reaches zero reads "From no clear effect up to 1.6 stars."
- A step's why that only repeats a reason is left out (the taste and service steps); a fact chip shows a count
  with its total ("3 of 20").
- "Last 30 days" and the calendar's look-ahead come from the view (`recent_days`, `calendar_days`).
- Money check: four fields up front, seven under "Change the other assumptions".
- Summary uses two columns from 640 to 1023 px; the verdict card lays itself out by its own width.
- Numbers in sentences use the text face with tabular figures; DM Mono stays for stand-alone figures, with its
  thousands comma pulled in.

## 1. Five-second test

Each screen's first view at 1440x900 and 390x844, read for five seconds. The message it should give, and
whether the hierarchy gave it:

| Screen | The message | Result |
|---|---|---|
| Home | Know your block before you open; see a sample report. | Gets it: the promise, then the one filled button. |
| Building | This is how the sample was made, step by step. | Gets it. |
| Summary | Yes, if you get taste and service right and test late hours; 92 drinks a day pays the staff. | Gets it: the verdict is the largest thing, the money figure beside it. |
| Competition | 20 shops, 6 popular and well rated; two have dipped lately. | Gets it: the lead sentence, then the map beside the six read shops with their status. |
| Customers | Service costs the most stars, taste must match; people love taste, service and atmosphere. | **Missed.** The lead said how many reviews were read. Fixed: the lead now opens with the answer in the report's own group names ("Fix first: service. Must match: taste."), then the count. |
| Plan | Do three things first: answer reviews, brew small batches, train a routine. | Gets it. |
| This week | Three moves this week, the first one ready to post. | Gets it. |
| Where to open | Capitol Hill is the best fit; South Lake Union scores higher on 5 shops. | Gets it. |
| How it works | Code counts, Claude reads and writes, every number is checked. | Gets it. |

## 2. Jargon and number trace

`tools/check_screen_text.py` reads every screen's visible text in a browser, with every drawer and "Show more"
opened, plus labels read out and placeholders.

Jargon found and fixed (all engine copy, so the sample was re-exported):
- "Python" (5 times, the pipeline and the method notes) is now "Code", the word the pipeline tags already used.
- "Star ranges come from 1,000 resamples of the reviews" is now "from drawing the reviews again 1,000 times".
- "no equal weighting" is now "a busy shop counts for more".
- "searched at each neighborhood's centroid" (a source name) is now "searched from the middle of each
  neighborhood"; a scan saved earlier is read in the new words.
- "Median age" stays: it is the City's own name for the figure. The table's notes now explain it ("half the
  residents are younger than this, half are older").

Kept on purpose, and allowed by name in the script:
- "API" and "tokens" on the cost receipt: "Estimated cost per run at API prices" is the owner's own label,
  and the receipt explains a token where it uses the word.
- SerpApi and Tavily: names of the services a live run needs keys for, not terms.

Numbers: every number on screen is in the sample JSON (as a value, or inside one of its sentences or dates) or
is computed by `money.py`, the twin of `money.ts`. The one exception found was the comparison table's column
head and cells ("Top 2, of 10", "7 of 10"): the view now carries both (`WhereView.stability_column`,
`Stability.short`). The script allows three structural numbers and prints them: 100 (the scale of a share), 10
(the steadiness marks, "9 times in 10") and 2 (step and rank numbers, and "Top 2" from the scan's setting).

## 3. Audit, harden, polish and the pre-delivery checklist

Two fresh reviewers, read-only, on the running build: the impeccable skill's audit, harden and polish
playbooks (one reviewer), and the ui-ux-pro-max pre-delivery checklist (the other). Both first ran on Fable,
whose weekly limit ran out mid-review, and were started again on Opus 5.5. The taste-skill gate was not run,
as asked.

### Audit, harden, polish: 15 of 20, 28 findings

Fixed:
- **P1, Home at larger browser text** (125% and 150%): the hero had a fixed height and centred its content,
  so the headline drew over the menu and the top could not be scrolled to. The hero now grows with its
  content (`min-h` of a screen, never a fixed height); checked at 100, 125 and 150% at 1440x900 and 1280x720.
- **P2, Plan showed one hunch card on a laptop**, not two: a hide rule outranked the show rule. The cards now
  hide by width correctly (one on a phone, two from 1024).
- **P2, no error page**: `app/error.tsx` and `app/global-error.tsx` now say what failed in the report's words,
  with "Try again" and the way home.
- **P2, the numbers table on a phone** gave no sign it scrolls once opened (its size was read while hidden).
  It now watches its own size.
- **P2, the cost table on a phone** cut off the Cost column. Below 640 it shows the step and the cost; the
  token columns and their note return from 640.
- **No script**: "Show more", "Show all" and "See all the numbers" hid their content for good. A line in the
  layout's head marks the page as scripted before the first paint, and only then is anything hidden; without
  script every card shows and the buttons that could not work are gone (checked: Plan 4 of 4 hunches,
  Competition 6 of 6 shops, This week 3 of 3 captions).
- Where to open: the map sits in the middle of its column; the slider sheet ends with its sliders; the
  "Not ranked" rows sit on the page's lines; neighborhood names are toggles that look like toggles (a pin,
  no underline, "outline on the map" read out) instead of links.
- The counter sign is balanced ("Open till 11 PM / all finals week"); the cost table no longer breaks "Claude
  Opus / 5.5"; every number ring is one size (32 px); the copy button keeps its name and says "Copied" beside it.
- The phone menu brings the current screen to the left edge (or, for the last items, starts at the last
  label that fits whole), so no label is cut mid-word, and fades whichever edge has more to scroll. Checked on
  all seven report and comparison screens at 390.
- Home's second section and closing are no longer forced to a full screen each.
- Plan's "What would Claude add?" lead shows only when there is an idea; Summary says so when no step is
  marked to do first; Competition counts in singular and plural, hides the "more shops" drawer at zero and
  the reviews section with no read shop.
- The plain map outline offers "Try the street map again".
- A report with no scan of its own no longer links to another idea's neighborhoods; the not-found page has a
  neutral title.
- The money headline is read out once typing pauses, not on every keystroke.
- The line beside a how-sure chip ("Based on ...") comes from the view (`HowSure.basis`), not from a regex
  in the UI.

Left, with the reason:
- **Summary pairs the verdict and the money check from 640** (the reviewer would pair them from 1024): that is
  R4b's item h, as the owner asked.
- **The empty space in Summary's money card and in the idea card** at 1440: the two Summary sheets are kept
  equal height on purpose; the idea card's left half holds only the title because its step's why is left
  out (R4b), and nothing else from the view belongs there.
- **The unused shadcn `components/ui` files and RecipeStep** (shown only on /design-system): kept; deleting
  scaffolding is a clean-up for its own commit, not a quality fix.
- **Hex colours in the map and the theme colour**: MapLibre's paint cannot read CSS variables; the values
  are the tokens' own and are listed beside them.
- **MapLibre loads on every Competition visit** (1.1 MB and a 0.5 MB worker, when the map nears the screen):
  Summary, the screen Lighthouse measures, loads no map; a "show streets" tap would hide the area the screen
  is about.
- How sure chips under no script are buttons whose detail cannot open; the chip's word and the "Based on"
  line beside it carry the claim.

### Pre-delivery checklist: 7 FAIL, all fixed

- **Favicon** was the Next.js default. It is now `app/icon.svg`: a ruled sheet in ink on paper, no cobalt.
- **The map's "use two fingers" notice** was white on a 40% black veil (about 3.2:1 over light tiles). It is
  now a sheet with ink text over a lighter veil.
- **The sticky money line covered a focused drawer** on Plan at 768 and 844 wide. Every drawer's summary now
  keeps a scroll margin below it.
- **How sure chips cut their word** at large text ("Strong evid..."). The word wraps now.
- **No press feedback on touch** for the menu and the wordmark: both now answer `:active`.
- **Lines ran to 93 characters** on Plan and about 80 elsewhere. Every reading column is now at most 60ch
  (about 74 characters of Funnel Sans).
- **The replay advanced under reduced motion.** It now shows every step done at once, with the way into the
  report. With motion it still takes about six seconds, as R4 asked; "Skip to the report" is there from the
  first second.

The checklist passed everything else: one icon family, no emoji, no layout shift on load (0 on all nine
screens), no sideways scroll from 320 wide to 1440 at 200% zoom, every field labelled with its error under
it, colour never the only signal, focus order without backward jumps, and contrast of 5.1:1 or more for all
text.

## 4. Accessibility and speed

`tools/check_a11y.py` (axe-core 4.14, tap targets, a Tab walk, alt text, sideways scroll), Chromium and WebKit.

Found and fixed:
- How it works, serious: the pipeline's `<ol>` held wrapper `<div>`s between its items. The wrappers are
  fragments now.
- Plan and This week, moderate: headings skipped a level (the plan board's columns and the first caption were
  h3 under the page's h1). They are h2 now; the board's steps stay h3.
- How sure chips (32 px tall) counted as small targets. Their hit area already extended to 44 px with an
  `::after`; the script now measures the hit area, not the visible chip.
- Busy hours: 120 cells of 24 by 28 px on a phone. Below a laptop, a Day list and an Hour list (44 px) beside
  the grid now pick the same hour, the WCAG "equivalent control" exception; the grid stays for reading.
- "See the hackathon version" was a 24 px inline-flex link; it is a link in a sentence now.
- The skip link is clipped until focused and is not a touch target.

Touch: each of the three sliders on Where to open was dragged by a finger (Chrome's touch events) from 1 to 0,
and moved. Moving People or Competition changed the ranking line. Moving Room to stand out to 0 leaves the
order as it was, so the line reads the same.

WebKit (Safari's engine, Playwright's WebKit 27.2 build): every screen at both sizes, no axe finding, no page
error, no sideways scroll, and page heights within a few pixels of Chromium's. Maps draw. Safari tabs only to
form controls by default, so its Tab walk reaches fewer stops; every stop it reaches shows a ring.

Speed: Lighthouse on Summary with mobile emulation, see Scores. No change was needed.

## 5. Motion

The animate playbook's thesis, as built (DESIGN.md, Motion):

- **Focal moment, the verdict ruled and signed** (Summary): each hairline of the full verdict draws from the
  left (480 ms, rows 80 ms apart), each stance mark inks in as its line lands, and the meter on the "How sure"
  row fills last. The words are on the sheet from the first paint; the preview on Home stays still.
- **The step under way** (the build replay): an ink line crosses the step's row for as long as the step takes,
  and a finished step's check is drawn.
- **Cards set down** ("Show more"): the opened cards arrive 50 ms apart, capped at 150 ms.
- **The re-rank glide** (Where to open): the cards that change places glide to their new places (320 ms).

Every animation is one-shot, transform and opacity (the check is a stroke draw), and under reduced motion every
duration and delay is cut and the glide is skipped in script.

The captures found three problems before review, all fixed:
- The replay's current step spun forever (`animate-spin`). With the ink line showing progress, the spinner is
  now kept only for a step of unknown length, which is a live run.
- The glide read `--duration-slow` as "0.32s" and parsed it as 0.32 ms, so cards jumped. The unit is parsed now.
- Every card slid 24 px on the first slider move, because a line appears above the list. Places are measured
  within the list now, so only the cards that change places move.

A fresh motion reviewer (the impeccable motion reviewer, given only the request, the thesis and the captures)
ran two passes.

- **First pass: recapture.** It could judge only part of each moment. The cards that cross on a re-rank and
  rows 3 and 4 of the verdict with its meter were outside the capture tool's fixed 1000x760 frame, and a
  250 ms sampling missed the 260 ms check draw. It also suggested two fixes, both applied: a quart curve for
  the rule draw (the expo drew 85% of each line in the first 130 ms, so it read as a snap) and lifting the card
  that moves up while two cards cross.
- **Second pass: ship.** Recaptured with every animation held and stepped at known times (verdict 0 to 800 ms
  with the whole card in frame, re-rank 0 to 320 ms with all five cards, replay 0 to 320 ms from a step
  boundary). All three items resolved, no regressions.
  - The rules now draw over about 250 ms, and the meter fills last (480 to 640 ms).
  - The rising card passes over the falling one, nothing is clipped, and no other card moves.
  - The check is drawn, not swapped in.
  - Under reduced motion every moment is at its settled state from the first frame after paint, and the
    re-rank records no animation.

Not captured: Home's compact verdict staying still (it has no `.ruled-in`, by code).

The capture tool refused three of the four moments: the replay starts a new step every second, the Show more
button sat outside its fixed frame, and the re-rank needs a taller window. Those three were captured with
Playwright scripts that pause the page's animations and step them, kept with the session's scratch files, not
in the repo.

## Not checked

- A screen reader (VoiceOver, NVDA): axe and the Tab walk are not a substitute.
- A physical phone and real Safari on iOS: WebKit on Windows is the engine, not the browser.
- Lighthouse on any screen other than Summary.
- 200% browser zoom, beyond the reviewers' notes below.
