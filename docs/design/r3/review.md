# R3 review: `/design-system`

What the critique, the audit and the taste-skill gate found on the component library page, what was fixed, and
what was left and why. Written on 2026-12-14 for commit `2c11034` (R3). The page was checked as built
(`next build`, served on port 3210) at 1440x900 and 390x844.

## Summary

| Check | Result |
|---|---|
| Design review (impeccable critique, Assessment A) | 27 of 40 on the ten heuristics. 32 findings: 24 fixed, 2 partly fixed, 6 left. |
| Detector (impeccable `detect`) | Source: 0 findings. Page: 11 at 1440 and 12 at 390 before fixes. At the last run, 7 at 1440 and 5 at 390: 4 line-length findings since fixed but not re-run, the rest left on purpose. |
| Technical audit (impeccable audit, code-level scan) | **Not run.** The subagent stopped at the usage limit after the detector step. See "Not checked". |
| Taste-skill finish gate | `GATE: DONE`, closed at the owner's word after round 1 of 3 with **82 FAILs open**. |

## Taste-skill finish gate

Closed with the owner's words:

> Ship /design-system as it is. It is a component library, not a page; run the gate fresh on the real screens in R4.

- Armed as: kind `software`, category "local market reports for independent shop owners", main action "See the
  three reasons", page `http://localhost:3210/design-system`.
- Runs: one stop-hook run before the first run by hand (3 FAILs, `consistency.mjs` timed out), then one run by
  hand: `GATE: FAIL 82 (round 1 of 3)`. No waivers were used. Rounds 2 and 3 were not spent.
- Not checked by the gate: `consistency.mjs` timed out on both runs (the page is about 60,000 pixels tall at
  1440 and 92,000 at 390), so its checks (section heights, heading scale, contrast, the Tab walk, links) did
  not report.

### Open FAILs

| Rule | Count | What it says | Why it was left |
|---|---|---|---|
| `edge-left` | 65 | A block starts off the content's left line. | The rule wants every block on the full content width. The page shows states in a two-column specimen grid, so every right-hand specimen fails. |
| `edge-right` | 13 | A block ends before the content's right line. | The same grid: every left-hand specimen fails. |
| `hero-fold` | 1 | The first section starts at y 362, not under the menu; "the hero fills the first screen alone". | A library page has a title and a lead, not a hero. |
| `bleed-one-side` | 1 | At 390 the menu list runs out to the right edge while the left stays at 16. | The phone menu scrolls sideways by design, with a fade at the edge that has more. |
| `copy-contrast` | 1 (13 hits) | "X, not Y" used 13 times, budget 2: ", not a", ", not v", ", not w". | These are lines the brief requires word for word: "This is the bar to clear, not a forecast.", "A snapshot, not an endorsement or criticism.", "relative to each shop's own peak, not visitor counts", "not workers or visitors". Each repeats because every component is shown in several states. |
| `copy-virtue` | 1 (11 hits) | "steady", "quiet", "calm", "actually" used 11 times, budget 2. | "Steady" and "Quiet" are the names of two rival statuses, and the busy-hours scale runs from quiet to busy. The others are in the engine's copy and in review excerpts. |

Two WARNs, not blocking: `copy-exclaim` (10 hits, from the shop name "OH! Bear Cafe & TeaHouse" and review
excerpts) and `copy-stat-strip` (17 hits, the number rows in the token tables).

The full list of the 78 edge findings is at the end of this file.

## Design review

Method: one isolated subagent (Assessment A) read `PRODUCT.md`, `DESIGN.md`, the tokens and the component
source, and looked at 26 desktop and 16 phone screenshot tiles. It did not see detector output. A second
subagent (Assessment B) ran the detector; its code-level audit did not finish.

**Design specificity:** grounded in this product. The ink-only three-bar "how sure" meter, the fluke-odds lines,
the dashed "Yours" rent field and the "goes with" sentences could not move to another product unchanged.

**Heuristic scores (0 to 4):** visibility of status 3; match with the real world 2; user control 3; consistency
2; error prevention 3; recognition 3; flexibility 2; minimalist design 3; error recovery 3; help 3. Total 27 of 40.

**Cognitive load:** moderate. The money check is one list of ten fields and the comparison table has ten
columns.

**Strengths the review named:** doubt has a shape everywhere (dashed, hatched, dotted, each with words); the
states are complete and teach; real accessibility work in source (live regions, `aria-sort`, hidden cell text,
status roles on skeletons, the reduced-motion rule).

### Findings

Status: **Fixed**, **Partly**, or **Left** (with the reason).

| # | Sev. | Component | Finding | Status |
|---|---|---|---|---|
| F1 | P1 | TopNav | On a phone 2 of 7 screens show, with no scroll cue; the current item can sit off-screen. | Fixed: the menu takes its own row under 640, fades at the edge that has more, and scrolls the current screen into view. |
| F2 | P1 | CompareTable | The pinned column left about 85 px for ten columns on a phone. | Partly: the pinned column is 144 px under 640 (was 224). Ranked cards per neighborhood on a phone were not built: a larger change, raised as a decision. |
| F3 | P1 | MoneyCheck | Results sat far below the fields on a phone and scrolled away on desktop. | Fixed: results stay in view on wide screens; on a phone a pinned line gives what a drink leaves and the drinks a day. |
| F4 | P1 | ProgressStory | Steps read "Python lists...", "Claude sorts...". | Fixed: `BUILD_STEPS` in the owner's words. Tool names stay on "How it works". |
| F5 | P1 | CompareTable | "Regional Center: the layer has no reporting area of this name" is engine talk. | Fixed in the engine: `whereview.CENTER_NOTE`, "Drawn from the City's center outline, a rougher boundary." |
| F6 | P2 | CompareTable | "Thin: only 1 shops". | Fixed. |
| F7 | P2 | CompareTable | "0 of 0" showed unknown as zero. | Fixed: "No well-known shops". |
| F8 | P2 | CompareTable | The picked row was told by colour alone. | Fixed: a check mark and "Your pick". |
| F9 | P2 | NeighborhoodMap | Unranked shapes drew as faint white on the live map; the legend shows hatching. | Fixed: a hatch pattern layer. |
| F10 | P2 | MapPanel | "Just outside" drew as a faded ring; the legend shows a dashed ring. | Fixed: a dashed-ring symbol. |
| F11 | P2 | PriceBars | Empty and error drew a framed box inside a sheet. | Fixed: bare inside a sheet. |
| F12 | P2 | FactChip | On a phone each fact became a filled block inside the verdict sheet. | Fixed: a bare line (figure, meaning, how sure). |
| F13 | P2 | Several | Mono carried words ("14 of every 100", "$6.77 (own menu)", "0 of 5", "Yours"). | Fixed: `Figures` puts only the digits in mono for facts, stat chips, prices and table cells; the field's placeholder is in the text face. |
| F14 | P2 | BusyHoursStrip | Cells answered to mouse and tap only, and were about 17 px wide on a phone. | Fixed: each cell is a button, the grid is one tab stop, arrow keys walk it, cells are at least 24 px wide (the grid scrolls sideways on a phone). Not tested with a screen reader. |
| F15 | P2 | HowSureChip | A pressed control 32 px high. | Fixed: 32 to the eye, 44 to the finger. `DESIGN.md` now states both. |
| F16 | P2 | MoneyCheck | Labels wrapped to three lines beside the field on a phone. | Fixed: label over field under 640. |
| F17 | P2 | VerdictCard | "Do this" centred against a tall row. | Fixed: it sits at the top of its row. |
| F18 | P2 | StarsAtStake | Waiting is tagged "Must match" beside "shows no clear link to stars". | Left: the group comes from the engine's rule (E2: stars at stake of 0.5 or more), whatever the range. The row prints the close call. Changing it is the owner's decision. |
| F19 | P2 | VerdictCard | "Fairly confident" is a third certainty vocabulary beside Strong, Fair, Thin. | Left: `confidence_words` is engine copy. |
| F20 | P2 | RankStability | "Top 2 in 7 of 10 weightings" is hard for an owner. | Left: the owner specified this wording in E7. The table's column notes explain it. |
| F21 | P2 | RivalGroup | "An adjusted rating of 4.4 or more" has no plain meaning. | Left: engine copy. |
| F22 | P3 | CostReceipt | "API prices, before thinking tokens" and raw model ids. | Left: the label is the owner's wording (E5b), and the receipt belongs on "How it works". |
| F23 | P2 | All states | Every error said the same sentence. | Partly: `errorBody` lets a component say what still works. Set for the verdict, rival card, money check, comparison table, busy hours, stars at stake, price bars and the map. The others use the default line. |
| F24 | P2 | Gallery | Long-text specimens sat in a half column, a layout no screen has. | Fixed: they take the full width. |
| F25 | P3 | Gallery | Five anchors for about 35 specimens. | Fixed: a component index per family. No current-section mark. |
| F26 | P2 | ProgressStory | No "step 3 of 4"; the ready state had nothing to press. | Fixed: a count line, and "Open your report" as the main action. |
| F27 | P3 | QuoteCard, RecipeStep | A wrapped line started with an orphan "·". | Fixed: no dot separators. |
| F28 | P3 | StarsAtStake | The bracket was clipped at zero while the text said "between -0.4 and 1.6". | Fixed: an open left end, and the note says so. |
| F29 | P3 | NewArrivals | Names and addresses in raw capitals. | Left: they are shown exactly as the license writes them. The UI does not re-case names; the engine could. |
| F30 | P3 | MapPanel | Twenty dots piled into about 80 px. | Fixed: the view fits the area outline. A shop just outside may sit off the edge until the map is moved. |
| F31 | P3 | MoneyCheck | Units were hidden from screen readers. | Fixed: the unit is in the field's label. |
| F32 | P3 | CalendarStrip | The header said "Dec 13 to Dec 19" above events running to January. | Fixed in the gallery (the label is gone). The component still takes a range label, so a screen must pass the true span. |

**Persona red flags the review raised:** a keyboard and screen-reader user could not pick a busy-hours cell
(F14, fixed), saw the picked row by colour only (F8, fixed) and heard no units (F31, fixed). A one-handed phone
user saw 2 of 7 screens (F1, fixed), could not use the comparison table (F2, partly) and had the money results
a long scroll away (F3, fixed). A first-time owner met "Python" (F4, fixed), "Regional Center: the layer..."
(F5, fixed), and "weightings" and "adjusted rating" (F20, F21, left).

**Questions the review left open:**

1. If half the readers are on phones, should the comparison be ranked cards and not a ten-column table?
2. Would an owner sort Taste and Waiting the way Fix first, Must match and Low stakes do?
3. Three cobalt sliders, a cobalt outline and a cobalt button share the "Where to open" view. Which is the thing
   to press?

## Detector

`impeccable detect` on `web/app` and `web/components` found nothing. On the rendered page:

| Rule | Before | After | Status |
|---|---|---|---|
| `nested-cards` | 5 | 1 at 1440, 3 at 390 | Fixed: the price bars' states (bare), the counter sign (it is the card now), the depth sample's inner sheet. Left: the popover sample in the tokens (it shows the one overlay shadow, so it is a floating box by purpose) and the money check's pinned phone line (it floats over the fields). |
| `heading-rhythm` | 3 | 0 | Fixed: the verdict and the best fit now have more space above than below. |
| `cramped-padding` | 1 at 1440, 2 at 390 | 0 | Fixed: 28-pixel labels have 4 px above and below the text. |
| `line-length` | 0 | 4 at 1440 at the last run | Four appeared when long specimens went full width (88 to 163 characters). A measure of 42 to 75 characters was added afterwards; the detector was not run again to confirm. |
| `cream-palette` | 1 | 1 | Left: the warm off-white paper is the owner's brief. |
| `repeating-stripes-gradient` (advisory) | 1 | 1 | Left: the hatch marks a delivery-app price and an estimate whose range reaches zero. It carries meaning. |

## Not checked

- **The audit's code-level scan** (not run in R3; run in R3b, see the section below). In R3 its five scores (accessibility, performance, theming, responsive design,
  implementation integrity) were never produced. Not audited: ARIA on the popover chip, the drawers, the
  sortable table, the sliders and the map; a full Tab walk; touch-target sizes across the page; re-renders and
  bundle size; hard-coded colours outside the tokens.
- **Reduced motion.** `globals.css` cuts every animation and transition to nothing under
  `prefers-reduced-motion`. The audit playbook flags a global cut of this kind as something to check, because
  it can remove useful feedback. It was not checked.
- **Screen readers and real touch.** Nothing was tested with a screen reader or on a physical phone. Phone
  results come from an emulated 390x844 viewport.
- **The taste-skill consistency checks**, which timed out (see above).
- **The critique snapshot** was not saved with the skill's own storage command. This file is the record.

What was measured by hand in R3: contrast for every text token on paper, sheet and sunk (5.1:1 or better; cobalt
7.2:1 on paper, white on cobalt 8.2:1; semantic text on its tint 6.3:1 or better), and no sideways page scroll at
1440 or 390.

## R3b: the code-level audit (run on Dec 14, 2026)

The audit's code-level scan that never ran in R3 was run on `web/components` in R3b, from source only (no
browser). Scores out of 4: accessibility 3, performance 3, theming 3, responsive 3, anti-patterns 3.
It found 33 things: 2 P1, 16 P2, 15 P3. No text pairing was under 4.5:1.

| # | P | Where | Finding | Outcome |
|---|---|---|---|---|
| 1 | P1 | MapPanel | `role="img"` wrapped the live map, hiding its zoom buttons and links from a screen reader. | Fixed: the frame is a named group; only the plain fallback drawing is an image. |
| 2 | P1 | MoneyCheck | The number field's edge was 1.9:1 against the sheet. | Fixed: new token `--rule-control` (ink at 50%, 3.3:1), used on every field. |
| 3 | P2 | Dots, RankStability, PriceBars, BusyHoursStrip, NeighborhoodMap | Empty marks drawn at 1.9:1 or less. | Fixed with the same token. |
| 4 | P2 | PriceBars, StarsAtStake | Resting bars were 1.8:1 and the hatching on them close to invisible. | Fixed: `--chart-rest` is ink at 50%; hatching is drawn in the sheet's colour. |
| 5 | P2 | BusyHoursStrip | A quiet hour read as a gap. | Fixed: every cell has an inner edge. |
| 6 | P2 | MapPanel | The cobalt outline of the picked shape vanished on dark fills. | Fixed: a light casing under it, live and in the fallback. |
| 7 | P2 | TopNav, MapPanel, CompareTable | Focus rings clipped by a scroller. | Fixed (inner offset on nav links and the map canvas, padding on the pinned column). |
| 8 | P2 | MapPanel | Invisible tab stops while the map was starting. | Fixed: the hidden layer is inert. |
| 9 | P2 | MoneyCheck | A live region on the whole results column. | Fixed: one status line says the result. |
| 10 | P2 | ProgressStory | A live region on the whole list. | Fixed: the "Step 3 of 6" line is the status and names the step. |
| 11 | P2 | BusyHoursStrip | `aria-pressed` on cells that are not toggles; a live readout on every hover. | Fixed: a grid with selected cells, Home and End, no live readout. |
| 12 | P2 | CaptionCard | A live region inside the button changed its name. | Fixed: the name is fixed; a status beside it says "copied". |
| 13 | P2 | CostReceipt, MoneyCheck | Sideways scrollers the keyboard could not scroll. | Fixed: focusable, named regions. |
| 14 | P2 | SourceList, CalendarStrip, CompareTable | Standalone links under 44 px. | Fixed. |
| 15 | P2 | MapPanel | Zoom buttons 29 px; shop dots 14 px. | Fixed: 44 px buttons, a 44 px tap area round each dot. Left: MapLibre's 24 px attribution toggle, whose compact layout breaks when resized. |
| 16 | P2 | BusyHoursStrip | Cells under 24 px wide on a phone. | Fixed: the strip keeps 26 px a cell and scrolls under a pinned day column. |
| 17 | P2 | CompareTable, CostReceipt, MoneyCheck | Tables on a phone without a pinned first column. | Fixed for the receipt and the what-if table. CompareTable gets ranked cards under 640 px in R4. |
| 18 | P2 | several | Numbers typed in the UI ("10 PM", "After 9 PM", "9 times in 10", the three-shop cut, tenths). | Fixed: `Rival.hours_text`, `BusyHours.late_label` and `thin_under_shops`, `StarsAtStake.range_note`, `Stability.tenths` carry them. Left: "Thin: only N shops" is built from the view's own count and unit. |
| 19 | P3 | several | Words set in mono. | Fixed. |
| 20 | P3 | RivalGroup, StakesGroups, HowSureChip | Heading levels and unnamed sections. | Fixed. |
| 21 | P3 | chips | Static chips shipped as client code. | Fixed: HowSureChip and the shared popover have their own files. Left for R4: BestFit sits in a client file. |
| 22 | P3 | MapPanel | The map library loaded with the page. | Fixed: it loads when the panel nears the screen; shapes are memoized. Left: a pick resends the eight shapes. |
| 23 | P3 | MapPanel | MapLibre's default popup, focus glow and 12 px attribution. | Fixed in the stylesheet. |
| 24 | P3 | MapPanel | The fallback hatch was fainter than the live one. | Fixed. |
| 25 | P3 | several | Literal durations and a literal page width. | Fixed: duration tokens, `max-w-page`. |
| 26 | P3 | `components/ui` | The shadcn scaffolding and three packages are unused. | Left: removing packages is the owner's call, and R6's keys dialog may use them. |
| 27 | P3 | stylesheet | A tapped button stayed lifted on touch. | Fixed. Left: the build spinner stops under reduced motion (the step line still says the state). |
| 28 | P3 | QuoteCard, MapPanel | A framed state inside a sheet. | Fixed. |
| 29 | P3 | PriceTip, HunchCard, MoneyCheck | Three hand-copied disclosures with no open mark. | Fixed: one `Disclosure`. Left: the ruled label row is still written out in each file. |
| 30 | P3 | three tables | No caption. | Fixed. |
| 31 | P3 | several | Small naming items (a bare step number, "dollars a hour", a disabled field, the same link text in every row). | Fixed. |
| 32 | P3 | PriceBars | A delivery-app price that is also not compared showed no mark. | Fixed: it says so in words. |
| 33 | P3 | MoneyCheck | The pinned phone summary could cover the focused field. | Fixed with a scroll margin. |

Still not checked: a screen reader, a physical phone, and the browser half of the audit.

## The 78 edge findings

As the gate printed them at the run by hand (round 1). The text in quotes is the start of the block's own text;
specimens labeled "Long text" hold made-up words.

| Rule | Widths | Block | Measured |
|---|---|---|---|
| `edge-left` | 1440 | `header.border-b.border-rule ul.flex.w-max "SummaryCompetitionCustomersPlanT"` | starts at x 348.8; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyBlock ScoutStart a report t"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 p.label.mb-2 "Empty"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440, 390 | `header.border-b.border-rule p.flex.min-h-14 "Start a report to see its screen"` | starts at x 894.8; the lines are 184 and the column starts |
| `edge-left` | 1440, 390 | `header.border-b.border-rule p.flex.min-h-14 "The menu did not load. Reload th"` | starts at x 348.8; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "Long text (made-up words, a layo"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 p.label.mb-2 "Long text (made-up words, a layo"` | starts at x 730; the lines are 184 and the column starts |
| `edge-right` | 1440 | `div.mt-20 div.min-w-0 "Loading"` | ends at x 710; the right line is 1256 |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo verdict yetThe verdict a"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 article.sheet.min-w-0 "Few shops stay open lateOnly 3 o"` | starts at x 912; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo reason here yetA reason "` | starts at x 730; the lines are 184 and the column starts |
| `edge-right` | 1440 | `div.mt-20 article.sheet.min-w-0 "1Do firstAnswer every review fro"` | ends at x 710; the right line is 1256 |
| `edge-left` | 1440 | `div.mt-20 article.sheet.min-w-0 "2Do firstClaude’s idea, tested a"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo step here yetSteps appea"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo price tip for this areaW"` | starts at x 730; the lines are 184 and the column starts |
| `edge-right` | 1440 | `div.mt-20 article.sheet.min-w-0 "Boba UpPopular and well rated4.5"` | ends at x 710; the right line is 1256 |
| `edge-left` | 1440 | `div.mt-20 div.grid.gap-5 "Dont Yell At MePopular and well "` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 article.sheet.min-w-0 "Dont Yell At MePopular and well "` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 article.sheet.min-w-0 "Sunright Tea StudioPopular and w"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo shop to showShops appear"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440, 390 | `div.mt-20 p.text-ink-muted "6 shops"` | starts at x 1199.9; the lines are 184 and the column starts |
| `edge-right` | 1440 | `div.mt-20 article.sheet.min-w-0 "Boba Up4.5 stars from 1,201 Goog"` | ends at x 710; the right line is 1256 |
| `edge-left` | 1440 | `div.mt-20 article.sheet.min-w-0 "Tea Republik4.7 stars from 581 G"` | starts at x 730; the lines are 184 and the column starts |
| `edge-right` | 1440, 390 | `div.mt-20 span.skeleton.block` | ends at x 394.4; the right line is 1256 |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyPopular and well rated0 sho"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 h3.text-h2 "Popular and well rated"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440, 390 | `div.mt-20 p.text-ink-muted "0 shops"` | starts at x 1199.9; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 p.mt-1.max-w-[65ch] "An adjusted rating of 4.4 or mor"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440, 390 | `div.mt-20 p.font-medium "No shops in this group"` | starts at x 783; the lines are 184 and the column starts |
| `edge-right` | 1440 | `div.mt-20 section.sheet.min-w-0 "On the map onlyWe listed these s"` | ends at x 710; the right line is 1256 |
| `edge-left` | 1440 | `div.mt-20 section.sheet.min-w-0 "Just outside the areaListed by t"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo other shops listedThe ma"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.sheet.min-w-0 "“Toppings can get stale (particu"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo excerpt for thisThe coun"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.sheet.min-w-0 "SourceList, with fetched datesGo"` | starts at x 730; the lines are 184 and the column starts |
| `edge-right` | 1440 | `div.mt-20 div.sheet.min-w-0 "LoadingWhy we say this"` | ends at x 710; the right line is 1256 |
| `edge-left` | 1440 | `div.mt-20 div.sheet.min-w-0 "EmptyWhy we say thisNo proof rec"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.sheet.min-w-0 "Long text (made-up words, a layo"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 section.sheet.min-w-0 "Your report is readyAll 6 steps "` | starts at x 730; the lines are 184 and the column starts |
| `edge-right` | 1440 | `div.mt-20 div.min-w-0 "LoadingBuilding your report"` | ends at x 710; the right line is 1256 |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyBuilding your reportNothing"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440, 390 | `div.mt-20 p.font-medium "No report yet"` | starts at x 237; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.flex.items-start "We could not reach Google Maps.N"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440, 390 | `div.mt-20 p.font-medium "The Extraordinarily Long-Named T"` | starts at x 237; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.flex.items-start "The Extraordinarily Long-Named T"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNothing to put on the map y"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440, 390 | `div.mt-20 p.font-medium "Nothing to put on the map yet"` | starts at x 783; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo posted prices foundWe fo"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo busy-hours data for thes"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo new drink-shop licenses "` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNot enough reviews to estim"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo groups yetThe groups app"` | starts at x 730; the lines are 184 and the column starts |
| `edge-right` | 1440 | `div.mt-20 article.sheet.min-w-0 "HoldsA complaint about taste goe"` | ends at x 710; the right line is 1256 |
| `edge-left` | 1440 | `div.mt-20 article.sheet.min-w-0 "MixedFew shops stay open past 10"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo hunches were testedA hun"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyThe money check needs a pri"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNothing on the calendarNo d"` | starts at x 730; the lines are 184 and the column starts |
| `edge-right` | 1440 | `div.mt-20 article.sheet.min-w-0 "Finals-week speed laneFinals wee"` | ends at x 710; the right line is 1256 |
| `edge-left` | 1440 | `div.mt-20 article.min-w-0 "Sign for the counterOpen till 11"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 p.label "Sign for the counter"` | starts at x 730; the lines are 184 and the column starts |
| `edge-right` | 1440 | `div.mt-20 div.grid.gap-3 "Loading"` | ends at x 710; the right line is 1256 |
| `edge-right` | 1440 | `div.mt-20 div.sheet.min-w-0` | ends at x 710; the right line is 1256 |
| `edge-left` | 1440 | `div.mt-20 div.grid.gap-3 "EmptyNo caption this weekCaption"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 p.label "Empty"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.sheet.min-w-0 "No caption this weekCaptions are"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.sheet.min-w-0 "No sign for this moveThis move w"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.grid.gap-3 "Long text (made-up words, a layo"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 p.label "Long text (made-up words, a layo"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 article.sheet.min-w-0 "The Extraordinarily Long-Named T"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 article.min-w-0 "Sign for the counterSupercalifra"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo cost estimate for this r"` | starts at x 730; the lines are 184 and the column starts |
| `edge-right` | 1440 | `div.mt-20 section.sheet.min-w-0 "Where in Seattle should I open a"` | ends at x 710; the right line is 1256 |
| `edge-left` | 1440 | `div.mt-20 div "When no ranked neighborhood has "` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 p.label.mb-2 "When no ranked neighborhood has "` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo best fit yetRun a scan t"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNothing to weigh yetThe sli"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo neighborhoods to map yet"` | starts at x 730; the lines are 184 and the column starts |
| `edge-left` | 1440 | `div.mt-20 div.min-w-0 "EmptyNo neighborhoods scanned ye"` | starts at x 730; the lines are 184 and the column starts |
