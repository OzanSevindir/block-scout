# Direction B: "Survey sheet"

> Superseded. The owner picked this direction after R2, warmed and with direction A's small icons. `DESIGN.md` at the
> repo root is now the single source of truth; this file stays as the record of what was dealt for the comparison.

Proposed with the taste-skill (design-taste-frontend 2.5.1). Palette and type were dealt by the skill's
`start.mjs deal --page software --trade saas --light` (first palette, first pairing, as the skill requires),
not picked by taste. This is a proposal for the R2 comparison only: no page has been built with the skill's
kit, and its finish gate was closed without a run (`GATE: DONE`).

Direction A's files were removed when the direction was locked (R3). Tokens as dealt for B: `direction-b.tokens.css`.

## The idea

A cool, paper-grey sheet with near-black ink and exactly one colour: cobalt. It reads like a surveyor's
report on the block. The interface stays neutral, so the one blue mark always means "this is the number
to look at" or "this is the thing to press". Warmth comes from the words and the type, not from colour.

## Palette (dealt: `cool-grey-cobalt`, mono-accent)

| Role | Value | Use |
|---|---|---|
| Ground | `#eef0f3` | the page |
| Surface (cards) | `#e2e5ea` | cards sit one step off the page, with a hairline |
| Ink | `#0b0c0e` | all text people read, interface glyphs |
| Muted | `#5d6470` | labels, dates and meta only |
| Accent and action | `#1f2de6` | the main button, links, focus ring, the highlighted number or bar |
| On accent | `#ffffff` | labels on the accent |
| Hairline | ink at 11% | card borders, row rules |
| Strong line | ink at 20% | secondary buttons, the "typical" marker |

Rules that come with it: the interface stays 90 to 95% neutral; one accent at most, under 3% of a screen
outside the main button; highlight by contrast, never by coloured bars behind words; no violet.

## Type (dealt: `funnel`)

| Role | Face | Setting |
|---|---|---|
| Display | Funnel Display | weight 400, tracking -0.03em (-0.04em at the largest size), sentence case |
| Text | Funnel Sans | 400 for reading, 500 for card titles, labels and buttons |
| Figures and measurements | DM Mono | 400 and 500, for prices, counts and distances only |

Sizes: h1 38 to 72, h2 30 to 48, h3 24, lead and card title 18 to 20, body 16 with 24 line height,
small 14, label 13 at 500. Nothing under 13. Text people read is 16 or more, in ink. Never tracked
capitals or small caps. Italic only for quotes and attributions, with curly quotes.

## Shape and surface

- Radius "soft": controls 8, panels 12, cards 20.
- Cards: fill one step off the ground, 1px hairline, padding 32 (24 on a phone), no shadow at rest.
  A linked card lifts 2px on hover. Never a box in a box for text.
- Buttons: 44px high, 16px label, one filled button per view; every secondary shares one style.
- Flat grounds. No gradients, glass, or blurred shadows.

## How it should feel next to A

| | A: "Corner advisor" (ui-ux-pro-max) | B: "Survey sheet" (taste-skill) |
|---|---|---|
| Temperature | warm: cream, orange, a blue accent | cool: grey sheet, black ink, one cobalt |
| Depth | white cards with soft shadows | flat cards, hairlines |
| Type | Outfit and Work Sans, geometric and round | Funnel Display and Sans, with mono figures |
| Colour budget | two brand colours plus status colour | one accent, everything else neutral |

## Open points if B is chosen

- The skill's full system (its `system.css`, layout and motion files, and the finish gate) is built for
  whole pages. R2 renders B from its dealt tokens and written rules inside a scoped wrapper, so it can sit
  beside A on one page. Adopting B for real means building screens on the kit and running its gate.
- Status (up, down, love, complaint) cannot lean on colour here. It is carried by words, icons and shape.
