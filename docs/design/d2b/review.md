# D2b: sign-off touch-ups

Hilal signed off D2 with two touch-ups (the hero's answer, the "Try your own idea" band) and a note on optical
balance. This file lists what changed, what was moved, and what the checks read. The look is still "Clear"
(`DESIGN.md`); no word or number of the report changed.

## Home's hero: the stage

- **The frame is the stage.** The grey panel is 436 px wide at 1440 (it was 486, so about 10% smaller) and flat:
  a hairline drawn inside it, no shadow.
- **Break-outs, from 1024 px up:** the question leaves the top right corner by 24 px up and 32 px right; the
  answer leaves the bottom left corner by 40 px left and 32 px down. Both carry the md shadow. Under 1024 px both
  leave by 12 px.
- **Nothing enters the page's margin.** The frame stands back from its column by the same amounts, so the
  answer's left edge and the question's right edge are the column's own (measured: 0 px past the page's lines at
  1440, 1024, 768, 390 and 320). The hero section clips what leaves it sideways (`overflow-x: clip`); the page
  does not, so the header still sticks. No sideways scroll at 320.
- **Two proof chips**, real text from the report, read after the answer, hidden under 640 px:
  - top left: the four groups of shops as their marks, and "20 shops" (`customers.shops_total`);
  - bottom right: the six heat steps, and "Busiest Friday, 9 PM".
- **Motion, once, with a mouse:** the bubble slides in from the right and settles with a slight overshoot
  (320 ms); the answer rises 16 px and fades in 120 ms later; its pill pops from 0.96; its rows start at 280, 340
  and 400 ms; both chips start at 400 ms. The last piece ends at 800 ms. The headline is not part of it.
- **The pointer:** the pieces shift against it in whole pixels: the bubble up to 6, the shop chip 5, the answer
  4, the hour chip 3, the frame 1. They settle back over 200 ms when the pointer leaves the hero. Nothing loops.
- **On touch and under reduced motion** nothing moves: measured, no stage animation ran in either, and the end
  state was there at the first frame.

## "Try your own idea"

- One centred column, 880 px at most, with the section gap above and below (80, 64 or 48 px by screen).
- The heading at h1 size (34 px), the subline, then the sentence at 40 px (28 px on a phone).
- Fields 56 px tall, 320 and 384 px wide from 640 px up; their text at 26 px (20 px on a phone).
- The sentence breaks after the first field, and each line is centred.
- The button and its two notes are centred under it.
- On a phone the sentence stacks ("Should I open a", field, "shop in", field and "?"), with the fields and the
  button at full width. The two words are centred, like the heading.

## Optical balance: what was moved

`python tools/check_optics.py` measures all of this in the browser (251 measurements, 0 findings on the final
build).

| What | Before | After |
|---|---|---|
| The verdict pill ("Yes, with 3 conditions") | 12 px left of its icon, 16 px right of its words | 14 and 16 |
| A filled button that ends in an arrow | 20 px left of its words, 22.7 px right of the arrow's strokes | 20 and 18.7 |
| An outlined button that ends in a chevron or an arrow | 16 px left, 19.3 px right | 16 and 17.3 |
| The stage's frame | its border made every break-out 1 px short (23, 31, 39) | the hairline is drawn inside: 24, 32, 40 |
| The shop chip | new | 10 px beside the marks (they carry a 2 px halo), 12 px beside the words |
| The stance word in the answer ("Do this") | at the row's end from 640 px of window, whatever the card's width | at the row's end only where the card is 384 px wide inside; under the condition where it is narrower |
| "tell us" and its mark, under the band | at 320 px the mark and the full stop fell to a line of their own | the link and its mark stay on one line |
| The band's sentence on a phone | left-aligned under a centred heading | centred |

Measured and left as they were:

- **The band:** the column, the heading, each line of the sentence and the button are within 0.01 px of the
  band's centre at every width.
- **One baseline:** "Should I open a" and the first field's text; "shop in", the second field's text and "?".
  Each group reads the same baseline to 0.1 px at 1440, 1024 and 768; on a phone the second field and "?".
- **Icons alone in a tile:** every drawing is on its tile's centre; the check mark sits 0.33 px high.
- **Icons beside words:** every one sits on the middle of the capitals, within 0.5 px.
- **The hero's two columns:** the stage, with every piece that breaks out of it, is centred on the centre line
  of the headline block (0.0 px off at 1440, 0.1 at 1024).
- **Left edges:** no section head, card or list starts off the page's left line at 1440, 768 or 390.

One thing balance could not fix: on a phone the "?" stands beside the second field, so that field is 20 px
narrower than the first. The brief asks for the "?" there.

## Review shots in full colour

- `tools/shoot_d1.py` and `tools/shoot_d2.py` no longer cut a PNG to 256 colours. They save it again with
  lossless compression only; a test fails if a shoot tool quantizes.
- Reshot: `docs/design/d2/map-*.png` and `docs/design/d1b/map-*-after.png`. On `map-where-1440.png` the five
  legend swatches now hold the exact token colours (#CCEBE6, #8FD3C8, #3FAE9F, #0F7F73, #0B4F49).
- The other D2 and D1b shots are still the 256-colour files; they were not reshot.

## Checks on the final build

| Check | Result |
|---|---|
| Python tests | 517 pass |
| Typecheck, lint, money and rank parity, build | clean |
| axe, Chromium: Home, Summary, Competition, Where to open, design system, at 1440 and 390 | 0 issues |
| axe, WebKit: Home, Summary, Competition, Where to open, at 1440 and 390 | 0 issues |
| WebKit screenshots of the same four screens | no sideways scroll, the stage and the band draw as in Chromium |
| Touch drag, Chromium with touch emulation | all three sliders move |
| Tap targets at 390, the four screens | 0 under 44 px |
| Contrast on Home, on the real background | 0 findings (text, icons, edges, marks) |
| `check_d2.py` (every screen) | 0 findings |
| Jargon and number trace (`check_screen_text.py`) | 0 findings |

Two findings on the way, both fixed:

- The chips' hairline edge was 1.24:1 on the frame, and the three lightest heat steps were under 3:1 on white.
  The chips now have the strong border and each heat step keeps its own edge, as on the strip.
- Wrapping "tell us" in a span to hold its line made it a 53 by 18 px tap target outside running text. The link
  itself now holds its line.

## Left open

- **Lighthouse was not usable in this step.** The laptop was on battery at 17%, and Lighthouse's own speed
  reading was 360 to 935 against 2,150 on mains. Every page read about 60 for performance, pages this step did
  not touch included. On Home, layout shift was 0 and accessibility and best practices were 100.
- **Once per browser session.** The stage arrives on the first page load of a session, like the chat answer in
  D1, not on every load of Home.
- **On a phone the stage was still** in D2b; D2c (below) plays its arrival when it is first in view.
- **The busiest hour** is the highest of the days' own busiest hours as the report names them (hours when at
  least half the shops with data are open): Friday, 9 PM, from 12 shops. The single hottest cell of the strip is
  Friday, 10 PM, from 5 shops.
- **WebKit on Windows** is Safari's engine, not Safari. A screen reader and a physical phone were not tested.
- **The pointer's shift** needs CSS `round()` (Chrome 125, Safari 15.4, Firefox 118). An older browser shows the
  stage still.

## Files

- `home-1440x900-first.png`, `home-1024x768-first.png`, `home-768x1024-first.png`, `home-390x844-first.png`,
  `home-320x640-first.png`: Home's first screen, the stage in its end state.
- `band-1440.png`, `band-1024.png`, `band-768.png`, `band-390.png`, `band-320.png`: the band, whole.
- `hero-arrival.webm`: a first visit with a mouse at 1440x900. The stage arrives, then the pointer crosses the
  hero and leaves.
- `docs/demo.gif` and `docs/screenshots/` were made again (Home opens the GIF).

## D2c: stage polish

Two fixes after the sign-off, on the same branch.

- **The hour chip no longer sits on the answer.** It hangs under the answer's bottom edge, 16 px below it, with
  its right edge on the stage's right line (32 px outside the frame from 1024 px up, 12 px under that). Beside the
  condition rows the answer leaves only 24 px of frame, so a chip half outside the frame's right edge there
  could not stand 16 px clear of the answer; this is the fallback the brief names. The stage is 48 px taller for
  it, and "Try your own idea" still shows at 1440x900.
- **Clearances, measured** (`tools/check_optics.py`, which now fails under 16 px):

  | Chip | From | 1440 | 1024 | 768 |
  |---|---|---|---|---|
  | 20 shops | the question | 61.3 px | 17.5 px | 273.5 px |
  | 20 shops | the answer | 84 px | 84 px | 96 px |
  | Busiest Friday, 9 PM | the answer | 16 px | 16 px | 16 px |
  | Busiest Friday, 9 PM | the question | 450.5 px | 522.5 px | 426.5 px |

- **On a phone the stage arrives once, when it is first in view** (a quarter of it on screen). Measured:
  - 320x640 and 375x667: at load the stage is 10% and 18% in view and waits; scrolled to, it plays (about
    630 ms, since the chips are hidden there);
  - 390x844: half of it is in view at load, so it plays at load;
  - a laptop: in view at load, plays as before (795 ms measured).
- **Unchanged:** once per browser session; the pointer's shift for a mouse only; under reduced motion, on a second
  load and without script nothing is hidden and nothing plays. A Home reached by moving between pages plays too.
- **How it holds back nothing by accident:** the pieces are hidden only by the script that will show them. It is
  printed into the page right after the stage, so it runs before the first paint.
- **Reshot in full colour:** every PNG of this folder and `hero-arrival.webm`, so the 768 px shots match too.
  `docs/demo.gif` was made again.
- **Checks on this build:** 518 tests pass; typecheck, lint and build clean; axe 0 issues on Home (Chromium and
  WebKit) and the design system; contrast on Home, `check_d2.py`, `check_optics.py` and the number trace 0
  findings.

This replaces two lines above: the hour chip is no longer on the bottom right corner, and the stage is no longer
still on a phone.
