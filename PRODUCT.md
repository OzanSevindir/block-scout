# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Next.js (App Router), TypeScript, Tailwind, shadcn/ui and lucide-react in `web/` (the owner's choice). The Python engine at the repo root produces the data; the web app only renders the report contract.

## Users

Independent shop owners and people thinking about opening a shop. They are not analysts and have no marketing training. They read the report on a phone and on a laptop about equally, so neither size leads.

Their jobs:

1. **Decide whether and how to open.** "Should I open a bubble tea shop in the University District, and what would make it work?"
2. **Choose where to open.** "Which Seattle neighborhood fits my idea best, and how much does that depend on what I care about?"
3. **Know what costs stars.** "Which complaints go with lower ratings here, so I fix the ones that matter first?"
4. **Check the money.** "What does one drink leave, and how many drinks a day cover my costs?"
5. **Keep up with rivals once open.** "What changed near me this week, and what should I do about it?"

## Product Purpose

Block Scout is local market intelligence for Seattle small businesses. Given a business idea and a neighborhood, it lists the competing shops, reads their public Google and Yelp reviews, checks menus and prices, and answers the owner's question first: go, go with a twist, or do not go, with the reasons and a short recipe for what to do. It shows what a complaint goes with in stars, tests the hunches the plan leans on, and gives a money check the owner can fill with their own numbers. A second page compares neighborhoods for the same idea. After opening, it gives a weekly brief: what is coming up, which rivals are slipping or rising, and ready-to-post copy.

Success is an owner who can explain the verdict in their own words, knows the three or four things to do first, and trusts the report because every claim shows where it came from.

## Positioning

Every claim carries its proof. Counts come from code, not from the model. Quotes are short excerpts from real public reviews, with the source and month. When the evidence is thin, the report says so ("a small sample", "we read 6 of the 19 shops") instead of sounding sure.

## Operating Context

- The owner arrives with one question and wants the answer before the analysis.
- The report is a snapshot of one week. It names the week it describes.
- The demo is a shipped sample: bubble tea in the University District, snapshot 2026-12-13, with a neighborhood scan for the same idea. Live runs (R6) go through the live API on the visitor's own Anthropic, Tavily and SerpApi keys; the site says what a run uses before it starts and keeps the keys in the browser tab only.
- Real businesses are named. The report is read by owners who may know those rivals personally.

## Capabilities and Constraints

**The contracts.** The web app renders two objects and nothing else. `ReportView` (defined in `viewmodel.py`, typed in `web/lib/report.ts`, sample at `web/public/samples/*.report.json`) holds one neighborhood's report: the verdict and its clauses, three reasons, the recipe, watch-outs, a price tip, the rivals, what customers say, what costs stars, busy hours, new arrivals, the money check, the tested hunches, this week, the proof, and a `for_marketers` block. `WhereView` (defined in `whereview.py`, typed in `web/lib/where.ts`, sample at `web/public/samples/*.where.json`) holds the neighborhood comparison: measures, scores, a default ranking, stability, a take per neighborhood and the best fit.

**The screens.**

The site header holds Home, How it works, Sample report and GitHub. The sample report's bar holds its tabs in this order: Summary, Competition, Customers, Plan, Where to open, This week.

Each report screen is headed by the owner's question. A screen holds at most five sheets and one filled button; the rest opens with "Show more" or a proof drawer.

1. **Home** (`/`). The promise, the idea and the neighborhood with examples, "See a sample report" (it opens Summary), "Run a live report" (it opens the keys dialog, or says live runs are off when the site has no live server), a link to compare neighborhoods, and a text link, "Watch how a report is built".
2. **Building your report** (`/report/[slug]/building`). The steps of a run, replayed in about six seconds for the sample, with the way past it from the first second. Reached from "Watch how a report is built" on Home and on How it works. A live run streams into the same story at `/report/live/building` ("Waking the server, about a minute" first when it was asleep), then its report opens at `/report/live` with the same five screens; a failure says what happened and offers "See the sample instead".
3. **Summary** (`/report/[slug]`). The verdict and its parts beside the money headline, the three reasons, the watch-outs, and the steps to do first.
4. **Competition** (`/report/[slug]/competition`). The map with the area's outline beside the shop list, full cards for the shops whose reviews we read, shops just outside the area, prices and new arrivals.
5. **Customers** (`/report/[slug]/customers`). What people love in three lines, then what costs stars in its three groups and what people wish for, then when people come and who they are.
6. **Plan** (`/report/[slug]/plan`). Do first, Next and Later; Claude's own idea with the hunch it rests on; what we checked; the money check (four numbers up front, the other assumptions one tap away); and the marketing terms for those who want them.
7. **This week** (`/report/[slug]/this-week`). The calendar, rival alerts with their odds, captions ready to post and the sign for the counter.
8. **Where to open** (`/where/[concept]`). A tab of the sample report, between Plan and This week, at its own address and with its own banner. Neighborhoods compared for the idea: the best fit, the sliders beside the map they recolor, the ranked cards (two to a row on a laptop), and every number behind "See all the numbers". The neighborhoods can be scanned again live (`/where/live`), and a neighborhood without a report offers "Run a full report here".
9. **How it works** (`/how-it-works`). The steps, how the evidence is graded and what a dip's odds mean, the method notes, the sources with their fetch dates, and the estimated cost of a run.

**The design system.** `DESIGN.md` at the repo root is the single source of truth for tokens, components, motion and voice. `/design-system` shows every token and every component in every state.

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
- The UI computes in two places only, each with a Python twin and a parity test. `web/lib/rank.ts` re-ranks the neighborhoods when the owner moves a weight (the twin of `rank.py`). `web/lib/money.ts` reruns the same arithmetic as `money.py` when an owner changes an input. Rent and other fixed costs are the owner's numbers and never get a default. Its results are a bar to clear, not a forecast: no line says how many drinks a shop will sell.

## Brand Commitments

- **Name:** Block Scout.
- **Voice:** a friendly, plain-spoken local advisor. Confident, and honest about uncertainty. It talks to the owner as "you", in everyday words.
- **Fairness:** the report is a snapshot of public reviews, not an endorsement or a criticism. That line appears wherever the report is shared.

## Evidence on Hand

- `samples/bubble-tea-university-district.report.json`: the full sample report (20 shops inside the area's edge and 1 nearby, 424 reviews read from 6 of them, 234 counted in the market numbers, 18 review excerpts on the rival cards).
- `samples/bubble-tea.where.json`: the neighborhood scan for the same idea (8 neighborhoods, 5 ranked).
- The sample's `plain` stage: the plain copy the engine wrote and checked. `prompts/plain_style_example.json` is the earlier hand-written copy, kept as the style example.
- `schema/report.schema.json` and `schema/where.schema.json`: the contracts.
- `legacy/screenshots/`: the hackathon Streamlit app, kept as history, not as a design reference. `docs/screenshots/` holds the README's shots of the rebuilt app.

Not on hand, and not to be invented: testimonials, customer logos, usage numbers, pricing for the product itself, photographs of the shops.

## Product Principles

1. **Answer first.** The verdict comes before any analysis.
2. **Proof beside every claim.** A number or a quote is one tap away from where it came from.
3. **Plain words.** If an owner would not say it across the counter, it does not go on the screen.
4. **Fair to every shop.** Love before complaints, small samples named as small, nothing about people.
5. **Honest about what we do not know.** Thin evidence is shown as thin.

## Accessibility & Inclusion

No formal standard has been set yet. Working assumption until one is: WCAG 2.2 AA contrast and target sizes, full keyboard use, and no meaning carried by color alone (the report uses up and down, love and complaint, which must also read in text or shape).
