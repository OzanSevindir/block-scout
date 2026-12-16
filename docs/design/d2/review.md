# D2: Clear on every screen

What changed on each screen, what was checked, the numbers, and what is still open. D1b (the touch-ups from the
D1 review) is recorded in `docs/design/d1b/` as before-and-after shots of each panel.

No word or number of the report changed. The UI's own words that changed are listed under "Words".

## What changed on each screen

**Every screen**
- The logo is "Your block" (option A): the lockup in the site header, the mark as the favicon and as Block
  Scout's avatar in the chat answer. Files in `docs/brand/`.
- The earlier look's token names are gone from the stylesheet and from every component. A test keeps it so.
- Padding comes from six responsive tokens (page margin, card, row, cell, section gap) at three sizes.
- Every figure is Funnel Sans with tabular figures. There is no mono face.
- Black is for text only: every bar, meter, mark and icon takes the colour of what it means.
- Every report screen ends with a full-width Next card: the next screen's name and the question it answers.
- The report bar's cobalt line slides from the screen you left to the one you opened.

**Home**
- The promise breaks between phrases: two lines on a laptop, three even ones on a phone.
- The hero is trimmed so "Try your own idea" shows at 1440x900.
- Sections use the section-gap token.

**Summary**
- The answer is the same chat answer as Home: each condition and its stance. The numbers, the evidence and the
  proof are in the reason cards only.
- The money headline sits beside the answer from 640 px up (it was below the reasons in D1).
- Each reason leads with an icon tile and "Do this" or "Test this first". Its counted marks are Info.
- Watch-outs lead with a Careful tile. Steps carry their number in a cobalt tile (violet for Claude's idea).
- The drinks-a-day number counts up once when it scrolls into view.

**Competition**
- The map is OpenFreeMap Liberty with its own pins, shop names and 3D buildings hidden.
- Each group of shops has a hue and a shape; filled means reviews read, a ring means listed only; a shop just
  outside the area is a neutral dashed ring. Each mark has a white halo.
- The area's edge is a dashed cobalt line on a white casing with a faint cobalt fill.
- The legend shows all eight forms. The same mark sits beside each shop in the lists and on each shop's card.
- Lists use the shared list row. Price bars are Info, your price is cobalt.

**Customers**
- The three groups each lead with their role's tile (Win here Good, Must match Careful, Low stakes Neutral).
- Stars-at-stake bars take their group's role; a range that reaches zero is hatched and dashed.
- Busy hours use six heat steps, with all six in the legend. The picked cell has a white ring inside a strong one.
- Who-comes bars are Info on an outlined track.

**Plan**
- Step tiles as on Summary. Claude's idea carries its violet tile and chip.
- Money fields and results use the tokens; nothing else changed there.

**This week**
- The moves are numbered in cobalt tiles.
- The calendar takes the status set: "Tends to help sales" is Good, "Tends to hurt sales or raise costs" is
  Careful, each with its arrow and its words.
- Alerts use the shared list row with the dip's tile.

**Where to open**
- The map shows the five teal steps at 70% over the street map, white lines between areas, a rank badge on each
  ranked area, hatching for not ranked and a cobalt outline for the selected one. The legend sits under the map.
- Group bars: Good to the right of the line when above average, Careful to the left when below.
- The selected card has a two-pixel cobalt border and a solid cobalt badge; no fill.
- The table has column groups ("The shops", "The people"), striped rows, a whole-row target, right-aligned
  figures and the rank badge. From 1280 px its head row stays at the top while the page scrolls. Under 640 px
  each neighborhood's figures are rows in a card.

**How it works**
- Pipeline tiles: code Info, Claude violet, sources teal, the report cobalt.
- Three spot illustrations at the head of three sections.

**Live and error pages**
- Same tokens. The key fields no longer set `autocomplete="off"` and each has a name.
- An empty state that stands on its own shows the storefront drawing.

## Words

- New, as asked: "The shops" and "The people" (the table's two column groups).
- Changed because the drawing changed: the ranking's note read "A filled bar to the right of the line is better
  than the average of the ranked neighborhoods. An outline to the left is below it." Both bars are filled now,
  so it reads "A bar to the right of the line ... A bar to the left is below it."
- The map legend uses "Rank" beside the badge, the table's own column name.
- The Next card uses each screen's own heading, or for Where to open and How it works the line Home and the page
  already used.

## Checks, all on the final build

| Check | Result |
|---|---|
| Python tests | 513 pass |
| Money and rank parity | 5 of 5 and 7 of 7 |
| Typecheck, lint, build | clean |
| axe (`tools/check_a11y.py`) | 0 issues on all 14 pages at 1440 and 390: the nine screens, the design system and the four live pages |
| Tap targets at 390 | 0 under 44 px |
| Focus ring on every Tab stop | 0 missing |
| One main landmark after moving between pages | 0 problems |
| Screen text (`tools/check_screen_text.py`) | 0 untraced numbers, 0 jargon |
| Contrast on the real background (`tools/check_contrast.py`) | 0 findings on 10 pages at 1440 and 390, drawers open |
| Reflow at 320, 390, 768, 1024, 1440 (`tools/check_d2.py`) | no page scrolls sideways |
| Reflow at 640 (a 1280 window at 200%) on Home, Summary, Where to open | no sideways scroll |
| Tap targets at 320 and 768 | 0 under 44 px |
| Paddings the browser applies (page margin / card / section gap) | 16 / 16 / 48 at 390; 24 / 20 / 64 at 768; card 24 and section gap 80 at 1440, where the page column is centred |
| Tab never lands under the sticky bar | 0 on 9 screens at both sizes |
| Sliders | each moves by arrow key and by a tap on its track; the ranking follows |
| Next card and the bar's line | present on all five report screens |
| Reduced motion | a hovered card does not move; longest transition 0.01 ms; the number is shown at once |
| Count-up | 0, 30, 59, 77, 87, 91, 92 over about 400 ms |
| Live progress | one status line that names the step |
| Key fields | a paste goes in; each has a name; none sets autocomplete off |

The contrast check measured every piece of text (from a dozen on the smallest page to several thousand on the
design-system page), the icons, the edges of fields, buttons, chips and badges, and the small filled marks. Before the fix it flagged three swatches on the design-system page.
It caught all four failures planted to test it.

### Lighthouse, phone, on mains power, three runs each, local build

| Page | Performance | Accessibility | Best practices | Layout shift |
|---|---|---|---|---|
| Home | 94, 91, 93 | 100 | 100 | 0 |
| Summary | 86, 89, 80 | 100 | 100 | 0 |
| Competition | 90, 83, 84 | 100 | 100 | 0 |
| Where to open | 92, 91, 93 | 100 | 100 | 0 |

These are local numbers. The R7 figures (95, 91 and 95 for Summary, Competition and Where to open) were measured
on the deployed site, which always scores higher than this laptop: the D1 commit, rebuilt and measured here on
the same day, scored 89, 85 and 86 on Summary. The branch preview is behind Vercel's login, so it was not measured.

Summary first came out at 67 to 77. Three real costs were found and fixed:
- One second after load the page removed a class from the root element to stop the chat arrival replaying, which
  restyled the whole document. A later answer is now marked on its own element.
- The header's lockup and the chat avatar were SVG image files. A browser paints those on the main thread in a
  document of their own. The logo is now drawn inline.
- The count-up re-rendered through React on every frame. It now writes into its own box.

What is left is not script. In Lighthouse's headless Chrome the first frame is painted by a software GPU, and
when that paint overlaps a housekeeping task the browser runs one second after navigation, the wait is counted as
blocking time. Turning off all shadows or all rounded corners moves first paint by about 150 ms each in that
setup; neither was changed.

## Left open

- **Lighthouse on the deployed preview** was not run (login). Competition's local median is 84.
- **The table's head row** stays at the top only from 1280 px, where the table no longer scrolls sideways. A
  tablet scrolls the table inside its card, and a head row cannot stick to the window from there.
- **The live step's spinner and the loading placeholder still loop** while something is loading. Everything else
  plays once.
- **A drawer grows open** only where the browser can size it (Chrome and Edge today). Elsewhere it opens at
  once with a short fade.
- **The count-up plays once per page view**, the first time the number comes into view.
- **`VerdictCard`** is on no screen; it stays in the gallery, and its fact chip lists a hunch's checks.
- **The design-system page** got the new tokens, marks, heat steps, padding table, list row, logo, Next card,
  illustrations and count-up, but its older specimens were not re-reviewed one by one.
- **Not tested:** a screen reader, a physical phone, real Safari. WebKit was not re-run in this step.
  (D2b re-ran WebKit on four screens: `docs/design/d2b/review.md`.)
- **The Hugging Face Space** still shows the earlier look; it was not republished from this branch.

## Files

- Every screen at 1440x900 and 390x844, first screen and full page: `<screen>-<size>-first.png`, `-full.png`
  (the live pages included).
- The maps with their legends: `map-competition-1440.png`, `map-competition-390.png`, `map-where-1440.png`,
  `map-where-390.png`. Reshot in D2b in full colour: the first files were cut to 256 colours, which
  shifted the teal steps.
- Clips: `chat-arrival.webm`, `re-rank.webm` (the sliders moved from the keyboard so the cards stay in view),
  `count-up.webm`.
- The README's images were refreshed: `docs/screenshots/` and `docs/demo.gif`.
