# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Next.js (App Router), TypeScript, Tailwind, shadcn/ui and lucide-react in `web/` (the owner's choice). The Python engine at the repo root produces the data; the web app only renders the report contract.

## Users

Independent shop owners and people thinking about opening a shop. They are not analysts and have no marketing training. They read the report on a phone and on a laptop about equally, so neither size leads.

Their job has two parts:

1. **Decide whether and how to open.** "Should I open a bubble tea shop in the University District, and what would make it work?"
2. **Keep up with rivals once open.** "What changed near me this week, and what should I do about it?"

## Product Purpose

Block Scout is local market intelligence for Seattle small businesses. Given a business idea and a neighborhood, it lists the competing shops, reads their public Google and Yelp reviews, checks menus and prices, and answers the owner's question first: go, go with a twist, or do not go, with the reasons and a short recipe for what to do. After opening, it gives a weekly brief: what is coming up, which rivals are slipping or rising, and ready-to-post copy.

Success is an owner who can explain the verdict in their own words, knows the three or four things to do first, and trusts the report because every claim shows where it came from.

## Positioning

Every claim carries its proof. Counts come from code, not from the model. Quotes are short excerpts from real public reviews, with the source and month. When the evidence is thin, the report says so ("a small sample", "we read 6 of the 19 shops") instead of sounding sure.

## Operating Context

- The owner arrives with one question and wants the answer before the analysis.
- The report is a snapshot of one week. It names the week it describes.
- The demo is a shipped sample: bubble tea in the University District, snapshot 2026-12-12. Live runs come later through an API.
- Real businesses are named. The report is read by owners who may know those rivals personally.

## Capabilities and Constraints

**The contract.** The web app renders one object and nothing else: `ReportView` (defined in `viewmodel.py`, typed in `web/lib/report.ts`, sample at `web/public/samples/*.report.json`). It holds the verdict, three reasons, the recipe, watch-outs, a price tip, the rivals, what customers say, this week, the proof, and a `for_marketers` block.

**The screens (provisional).** The plan file `build/portfolio/UX-REDESIGN-PLAN.md` was not in the repo when this was written, so this list is derived from the contract and still needs the owner's confirmation:

1. Verdict: the question, the answer, and how sure we are.
2. Why: the three reasons, each with a number and its proof.
3. The recipe: three to five steps, what to do first, and how to measure each.
4. Watch-outs and price: what could go wrong, and what to charge.
5. Rivals: the map and a card per shop, grouped by how popular and how well rated.
6. Customers: what people love, what they complain about, what they wish for, and who comes.
7. This week: the calendar, rival alerts, and captions ready to post.
8. Proof and for marketers: sources, how we did it, and the marketing terms for those who want them.

**Copy rules (from R1, enforced by `viewmodel.copy_problems`).**

- No jargon outside `for_marketers`: 4P, ERRC, KPI, quadrant, segment, wildcard, playbook, opportunity score, deep set, log scale.
- Sentences under 20 words.
- Every number has a reference point ("only 3 of 19 shops").
- Neutral wording about real businesses. Never disparage.
- Every shop shows what people love before what they complain about.
- A shop's complaints line names the topic of any complaint excerpt shown beside it.
- Alerts never mention people, staff or hygiene. An alert built on fewer than 10 reviews ends with "a small sample".
- Only excerpts already in the sample: at most 3 per shop, 25 words each, with source and month. An item with no excerpt shows counts and source links instead.
- Anything resting on trend articles says they are national or global, not Seattle data.
- Customer-facing copy (captions, signs) never names a rival.

**Constraints.**

- The UI never invents or rewrites numbers, prices, names or quotes. Unknown values are null and shown as unknown.
- `web/lib/report.ts` and the sample JSON are generated (`npm run sync:report`); they are never edited by hand.
- No API calls from the web app in the sample build.
- The money check is the one place the UI computes: `web/lib/money.ts` reruns the same arithmetic as `money.py` when an owner changes an input. Rent and other fixed costs are the owner's numbers and never get a default. Its results are a bar to clear, not a forecast: no line says how many drinks a shop will sell.

## Brand Commitments

- **Name:** Block Scout.
- **Voice:** a friendly, plain-spoken local advisor. Confident, and honest about uncertainty. It talks to the owner as "you", in everyday words.
- **Fairness:** the report is a snapshot of public reviews, not an endorsement or a criticism. That line appears wherever the report is shared.

## Evidence on Hand

- `samples/bubble-tea-university-district.report.json`: the full sample report (19 shops inside the area's edge and 1 nearby, 303 reviews read from 6 of them, 136 counted in the market numbers, 18 review excerpts).
- The sample's `plain` stage: the plain copy the engine wrote and checked. `prompts/plain_style_example.json` is the earlier hand-written copy, kept as the style example.
- `schema/report.schema.json`: the contract.
- `docs/screenshots/`: the hackathon Streamlit app, kept as history, not as a design reference.

Not on hand, and not to be invented: testimonials, customer logos, usage numbers, pricing for the product itself, photographs of the shops.

## Product Principles

1. **Answer first.** The verdict comes before any analysis.
2. **Proof beside every claim.** A number or a quote is one tap away from where it came from.
3. **Plain words.** If an owner would not say it across the counter, it does not go on the screen.
4. **Fair to every shop.** Love before complaints, small samples named as small, nothing about people.
5. **Honest about what we do not know.** Thin evidence is shown as thin.

## Accessibility & Inclusion

No formal standard has been set yet. Working assumption until one is: WCAG 2.2 AA contrast and target sizes, full keyboard use, and no meaning carried by color alone (the report uses up and down, love and complaint, which must also read in text or shape).
