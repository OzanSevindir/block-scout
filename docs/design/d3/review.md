# D3: navigation and the band

Hilal's last notes, on the `clear` branch. Words and numbers are unchanged except the new "Home" link.

## 1. "Try your own idea"

- Back to the layout before D2b: the heading and its line left-aligned, the question as one sentence on one
  line ("Should I open a [field] shop in [field] ?"), the button with its note beside it under the sentence.
- D2b's sizes are kept: the heading at h1, the sentence at 40 px, fields 56 px high.
- At 40 px the sentence fits on one line from 1280 px, so it was not scaled down to the h1 size.
- **One change to the spec.** As wide as its content, the block came to 1,186 px in a column of 1,216: centred,
  its left edge stood 15 px inside the page's left line at 1280, 1440 and 1920, which read as a misaligned
  heading under the hero. From 1280 the two fields take those 30 px (335 and 399 px wide), so the block is the
  page column: the same space on both sides, and its left edge on the page's line.
- Under 1280 the sentence wraps after the first field, left-aligned. On a phone it stacks as in D2: "Should I
  open a", field, "shop in", field and "?", with full-width fields; the button keeps its own width.

Measured by `tools/check_optics.py`: the block's centre is 0.00 px from the page's centre at 1440 and 1920; the
heading, its line, the sentence and the button start 0.00 px from the block's left edge; the sentence is one
line from 1280 and ends on the column's right line; words, field text and "?" share one baseline.

## 2. Navigation

- The site header: Home, How it works, Sample report, GitHub. Home opens the page the logo opens.
- Where to open is a tab of the sample report: Summary, Competition, Customers, Plan, Where to open, This week.
  Its page keeps its address (`/where/bubble-tea`) and its own banner, and now has the report's bar and a Next card.
- "Sample report" in the header is the current link on every tab, Where to open included.
- Next cards: Plan leads to Where to open, Where to open to This week, This week to How it works.
- The phone menu lists the same four links.
- A live report's bar follows the sample's order (D3b): Summary, Competition, Customers, Plan, Where to open (its
  own scan), This week, then its own How it works, with the Next cards in the same order.

## 3. Tabs and header links

| State | Text | Behind it | Contrast |
|---|---|---|---|
| At rest | text (#334155), regular | the page | 10.35:1 |
| Under the pointer or a press | text-strong (#0F172A) | a surface-subtle pill, control radius | 16.65:1 |
| Current | cobalt (#1F2DE6), medium, over a cobalt line | the page | 8.15:1 |
| Current, under the pointer | cobalt, medium | the pill | 7.60:1 |

- The pill is always there and clear at rest, so the label does not move (measured: 0.00 px).
- The current item's second and third cues are its weight and its line: the bar's sliding line under a tab, a
  2 px line under the label in the header and in the phone menu.
- Report tabs carry a 16 px mark in the label's colour: Summary MessageSquareText, Competition Store, Customers
  Users, Plan ListChecks, Where to open Map, This week CalendarDays. Header links carry none but GitHub's.

## What else moved

- The tab marks sit 1 px lower than the centre of the line: centred, Store and CalendarDays stood 0.8 px above
  the middle of the capitals (`check_optics.py`).
- The header's last link ends on the page's right line (it stood 12 px inside it).
- The phone menu's rows are pills inside the menu, like the header's links. Its current row lost its grey fill:
  selected is never a fill.
- A live report's How it works tab got a mark too (Workflow), so no tab in a bar is without one.

## Checks

| Check | Result |
|---|---|
| Python tests | 522 pass |
| Typecheck, lint, money and rank parity, build | clean |
| axe, every screen and the live pages, 1440 and 390 | 0 issues |
| Tap targets at 390, focus ring on every Tab stop | 0 small, 0 without a ring |
| Landmark walk (Home, Sample report, Competition, Where to open, How it works) | 0 problems |
| Contrast, every screen at 1440 and 390 | 0 findings |
| Optics (`check_optics.py`, Home also at 1920) | 0 findings |
| `check_d2.py` (no sideways scroll at 320 to 1440, tabs and their order, each Next card, focus under the bar) | 0 findings |
| Screen text and number trace | 0 findings |
| Keyboard | Tab order: skip link, logo, Home, How it works, Sample report, GitHub, then the six tabs; Enter opens a tab; the phone menu opens with Enter, lists the four links and closes with Escape |

Not run: Lighthouse (not asked for in this step), a screen reader, a physical phone, real Safari.

## Shots

- `band-1920.png`, `band-1440.png`, `band-1024.png`, `band-768.png`, `band-390.png`
- `header-1440.png`: Home at rest, How it works current, Sample report under the pointer
- `bar-1440.png`: Where to open current, Plan under the pointer, the others at rest
- `header-390.png`: the phone menu with How it works pressed and Sample report current
- `bar-390.png`: Plan pressed, Where to open current
- `menu-390.png`: the phone menu open, at rest
- `where-1440x900-first.png`, `where-390x844-first.png`

The strips are shot at twice the pixels. `python tools/shoot_d3.py` takes them all again.

## Where to open speed (D3d)

Production Lighthouse read 96 after D2c and 90 after D3, on a laptop that ran about 15% slower the second time.
Built both commits locally and measured Where to open back to back (phone, mains power, three runs each, alternating):

| Build | Performance | Median | LCP | Blocking time | Main-thread work |
|---|---|---|---|---|---|
| D2c (`3220ca6`) | 93, 93, 93 | 93 | 2.9 to 3.1 s | 126 to 149 ms | 1.0 to 1.1 s |
| main (`0bc623d`) | 94, 94, 89 | 94 | 2.9 to 3.6 s | 121 to 133 ms | 1.2 to 1.3 s |

The gap is gone on the same machine, so nothing was changed. The report bar and the Next card add about 0.15 s of main-thread work, which does not move the score.
