# R2: two design directions, compared

The same six pieces of the sample report (verdict, one reason, one rival, a review excerpt, the price
bars, a caption) rendered twice at `/design-directions`. Judged from the Playwright screenshots in this
folder, at 1440x900 and 390x844.

| | A. Corner advisor | B. Survey sheet |
|---|---|---|
| Source | ui-ux-pro-max, `design-system/block-scout/MASTER.md` | taste-skill, `design-system/block-scout/direction-b.md` |
| Palette | cream ground, white cards, orange primary, blue actions | cool grey sheet, grey cards, black ink, one cobalt accent |
| Type | Outfit headings, Work Sans text | Funnel Display headings, Funnel Sans text, DM Mono prices |
| Surfaces | rounded 12, soft shadows, tinted panels, pill badges | rounded 20, hairlines, no shadow, rows with rules |

## Legibility

**A.** Headings are strong: Outfit at 600 carries the verdict well on a phone. The weaker part is the
supporting text. Much of it is slate grey rather than ink (7.6:1, so it passes, but it reads a step
quieter than it should for "we read 303 reviews, but from only 6 of the 20 shops"). Work Sans runs wide,
so lines break sooner at 390 and the rival's facts wrap unevenly. The generated orange is 3.6:1 on white,
too low for small text, so I added a darker orange (5.2:1) for small labels and icons.

**B.** Everything people read is near-black at 16px (15.5:1); hierarchy comes from size and weight only.
The verdict in Funnel Display at 400 is large and calm. The rows with rules scan quickly. Its weak spot is
the 13px grey labels ("How sure we are", "Rating"): they pass (4.7:1) but they are small, and on a phone
they are the first thing I would enlarge.

**Edge: B**, by a little. A is easier to enter, B is easier to read through.

## Warmth

**A** is plainly the warmer one: cream paper, orange, round corners, a heart beside "what people love".
It looks like something a neighbor would hand you. **B** is cool. Grey on grey with black type feels like
an office document, and nothing in it says "local" or "shop". Its only warmth is the wording.

**Edge: A**, clearly.

## Trust

**A** earns trust by being familiar and friendly. The risk is that orange emphasis, blue buttons and tinted
panels all ask for attention, so the careful parts ("a small sample", "2 of the 4 prices come from delivery
apps") sit in the same soft pink boxes as everything else and lose weight.

**B** looks like a report someone checked. Proof lines sit in ruled rows, like a ledger, which suits a
product whose claim is "every claim carries its proof". The caveats read as part of the record, not as
footnotes. The risk is the opposite one: it can feel like a tool made for analysts, which our users are not.

**Edge: B.**

## How well the data reads

**Price bars.** In B the one cobalt bar is "your shop" and nothing else on the card is blue, so the eye
lands on it at once; the mono price column lines up. In A your bar is a deeper orange among lighter orange
bars with a blue marker through them: three colours for one idea, and it takes a second longer.

**The 3 of 20 dots.** Both work. B's cobalt on grey is crisper; A's orange on pale peach is softer and the
empty dots nearly vanish on white.

**The rival's facts.** B's label and value rows are quicker to scan. A's icon row is friendlier but wraps
into a ragged block on a phone.

**Edge: B.**

## Risk of looking generic

**A: high.** Cream, orange, white rounded cards with soft shadows, pill badges and an icon in a circle is
the look of many friendly small-business apps. It is well made, but a visitor has seen it before.

**B: medium.** Cool grey with a single blue and a grotesk is also a known modern-software look. The flat
ruled rows and the light display weight set it apart from the usual card grid, but in this grey it could
still pass for another business tool.

**Edge: B**, with the caveat above.

## Recommendation: B

B fits what Block Scout has to prove: that the answer comes first and the proof is right there. Its
structure (ink for reading, rules instead of boxes, one accent that always means "look here") makes the
numbers and the caveats easier to trust, and it is the less generic of the two.

Its real weakness is temperature. It is too cold for a friendly local advisor. If you pick B, I would
keep its structure and type exactly as they are and change one thing in R3: warm the paper and the ink
(the taste-skill takes a client's own colours through its `brand` command, so this stays inside the
skill's rules), and raise the 13px labels to 14. That is a recommendation for B, not a blend: A's
shadows, tinted panels, badges and second colour would not come along.

If warmth matters more to you than the data reading, pick A. It would need: ink instead of grey for
supporting text, one accent colour instead of two in the price bars, and a tighter text face than
Work Sans for phones.

## What was and was not checked

- Checked: both directions build, type-check and lint; no sideways scroll at 1440 or 390; contrast
  ratios above were computed from the tokens; the screenshots were read at both sizes.
- Not checked: keyboard walk, reduced motion, dark mode, real devices. Neither direction has been
  through its skill's full process (B's finish gate was closed without a run, since no page was built
  on the kit).
