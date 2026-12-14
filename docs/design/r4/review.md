# R4 review: the nine screens

What was reviewed, what was found, what was fixed and what was left, with the reason. The screens are Home,
Building your report, Summary, Competition, Customers, Plan, This week, Where to open and How it works. The brief
is in `shape.md`; the screenshots in this folder are the final state.

## Summary

| Review | By | Result |
|---|---|---|
| Design critique (impeccable `critique`) | an independent subagent, from screenshots and source | 28 of 40 on the ten heuristics; 35 findings |
| Copy (impeccable `clarify`) | an independent subagent | see "Copy" below |
| First run (impeccable `onboard`, Home and Building) | the same subagent | see "First run" below |
| Phone and tablet (impeccable `adapt`) | the same subagent, at 390, 768 and 1024 wide | see "Phone and tablet" below |
| Taste-skill finish gate | the skill's own checker, on Home, Summary and Where to open | see "Finish gate" below |

Both reviewers were read-only. Every fix was made afterwards, in one pass per review.

## Design critique

Score: 28 of 40. Status 3, real-world match 3, control 3, consistency 2, error prevention 3, recognition 3,
flexibility 2, minimalism 3, error recovery 3, help 3.

The reviewer's verdict: the visual system holds on all nine screens (one accent, flat ruled sheets, 14-pixel
text, one filled button and at most five sheets a screen), and the weak points were about meaning, not styling.

| # | P | Screen | Finding | Outcome |
|---|---|---|---|---|
| 1 | P1 | Summary, Plan | A "Strong" chip sat beside "Late demand is not proven", and beside the late-hours step whose belief is ruled Mixed. The chip grades the count behind a claim, not the advice. | Fixed. The chip is followed by what it grades ("Based on a count of all 20 shops"), and a step whose belief did not simply hold says so ("The belief behind it is mixed. So treat this step as a trial."). |
| 2 | P1 | Where to open | The table scrolled sideways at 1440. | Fixed. The map column is narrower, the table's columns are tighter, and the rated count sits under the shop count. A hint and a fade appear only while columns are still off to the right. |
| 3 | P1 | Where to open | The best fit (Capitol Hill) and rank 1 (South Lake Union, Thin) disagreed on sight, and the default row read "Your pick". | Fixed. The best fit is marked "Best fit" in the table and the ranked rows; the selected one reads "Outlined on the map"; a Thin rank has a dashed ring. |
| 4 | P1 | Where to open | The sliders sat below what they re-rank. | Fixed. They are above the map and the table, and a status line says the new order ("First: … Second: … Third: …"). |
| 5 | P1 | Where to open, phone | Every neighborhood was listed twice. | Fixed. Under 640 pixels the takes list is hidden and the ranked rows carry the stability marks. |
| 6 | P1 | Competition | "14 more shops" was a hidden scroller. | Fixed. It is a disclosure, like every other "more". |
| 7 | P1 | Competition | No answer first: the lead defined the area, and the first list was the shops we did not read. | Fixed. The lead says how many shops there are and how many are popular and well rated; the six shops we read are compact rows beside the map. |
| 8 | P1 | Home | The form reads as the hero, and "See a sample report" ignores what is typed. | Partly. See "First run". The fields and both buttons are the owner's brief, so they stay; the line under them now says what the sample is whenever the fields differ. |
| 9 | P1 | This week | The heading asks what to do; the first screen showed a calendar. | Fixed. The week's moves come first, one line each, then the caption and its sign; the calendar and alerts follow as "Why these moves". |
| 10 | P1 | Plan | Rent, the number the check waits for, was ninth of eleven fields. | Fixed. Your numbers come first. |
| 11 | P2 | Where to open, phone | The selected row was told by colour alone. | Fixed: it says "Outlined on the map". |
| 12 | P2 | Where to open, phone | "0.76 score" had no reference point. | Fixed: the number is gone; the three bars and the rank carry it. |
| 13 | P2 | several | Hatching meant three things. | Fixed for the group bars (below average is an outline). Hatching now means doubt only. |
| 14 | P2 | Where to open | "Slider mixes" is jargon; the table led with method. | Partly. The method line moved into "How the neighborhoods were compared". "Top 2 in 7 of 10 slider mixes" is the owner's wording from the R3 review, and its tooltip explains it. |
| 15 | P2 | Where to open | "A full report here needs a live run" seven times; the reason twice; "Keep in mind" twice. | Fixed: said once under the list. |
| 16 | P2 | Customers | "Where to spend your effort" was unbalanced, with five near-identical rows under Low stakes. | Fixed: Low stakes is one line naming its topics; the bars beside it hold the detail. |
| 17 | P2 | Customers | "No clear link to stars: waiting." reads as a stray row. | Left. The owner asked for this one muted line in the R3 review. |
| 18 | P2 | Customers | The groups sheet and the bars state each topic twice. | Left. The brief asks for both components; finding 16 removed most of the repeat. |
| 19 | P2 | Customers | "Likely between -0.4 and 1.6 stars" is a negative of a negative. | Left: the engine's sentence. Worth a pass in the engine. |
| 20 | P2 | Customers | "Who comes" bars were scaled to the largest value. | Fixed: the track is 100 reviews and one tone. |
| 21 | P2 | Customers, phone | The busy-hours strip was cut at 7 PM with no hint. | Fixed: it opens on the busiest hour and says it scrolls. |
| 22 | P2 | Customers, Plan | Tool names outside How it works. | Partly. The Plan's leads are plain now and say who Claude is. "(SerpApi)" is part of a source's name in the report data. |
| 23 | P2 | Plan | Step 2 was printed twice. | Fixed: the idea card points at its step and shows only the belief and its ruling. |
| 24 | P2 | Plan, Summary | A step's "why" line does not explain the step. | Left: the engine's sentence. Worth a pass in the plain-report writer. |
| 25 | P2 | Plan | Two columns and a line for "Later", not three columns. | Left on purpose: an empty third column wasted a third of the sheet. The line says the plan puts no step there. |
| 26 | P2 | Plan | "What it comes to" was eight rows of equal weight. | Fixed: the answer row is first and larger; the late-hour rows sit together under a label. |
| 27 | P2 | Plan | "If it fails" followed by "If this fails, the plan changes by…". | Fixed in the label ("What is at stake"). The sentence is the engine's. |
| 28 | P2 | Building | The narrow column was not applied (a class that made no CSS). | Fixed. |
| 29 | P2 | Summary | A verdict fact says "3 shops" without "of 20"; fact lines wrapped unevenly on a phone. | Wrapping fixed: the level takes its own line on a phone. The fact's text is the engine's. |
| 30 | P2 | How it works | The pipeline was boxes inside a sheet. | Fixed: the steps are sheets on the paper. Building's six steps are the owner's words for the same four. |
| 31 | P2 | How it works | "Words in / out" for tokens; fetch dates in two places; forty method rows in one sheet. | Fixed: "Text in, in tokens"; the date always under the name; two subjects shown and four behind "Show more". |
| 32 | P2 | report screens | No way on at the end of a screen; outside links mixed into the report's tabs. | Fixed: "Next: …" at the foot of each screen; a rule sets "Where to open" and "How it works" apart. |
| 33 | P2 | This week | "Likely helps sales" reads as a forecast; an alert on 3 reviews. | Fixed in the UI words ("Tends to help sales") and the count sits beside the badge. |
| 34 | P3 | Home | The rows of "What a report answers" did not line up. | Fixed with the Home rebuild. |
| 35 | P3 | polish | Map credit over the map on a phone; mono swallowing commas; empty space in the money card; a three-line banner on a phone; kickers above headings. | Fixed: the credit starts folded; figures no longer take the punctuation after them; the money card lists its figures; the phone banner drops the fairness line (the footer has it); "The verdict" and "The best fit" labels are gone. |

## Copy (clarify)

25 findings. The biggest: short labels that read as a verdict on the shop instead of on the evidence, and
developer words on Home.

| # | P | Where | Finding | Outcome |
|---|---|---|---|---|
| 1 | P1 | every report screen | A bare "Fair" or "Strong" under a claim reads as a verdict on the thing. | Fixed: the chip and the small mark say "Fair evidence", "Strong evidence". Thin keeps "Thin: only 2 shops". |
| 2 | P1 | Home | "Run a live report" could not run and said so only after the press, in developer words. | Partly. The line "Live reports open in the next release." now sits beside the button before it is pressed, and the key icon is gone. The explanation still says a live report needs your own keys and names the three services: that is the owner's brief, and it is true. |
| 3 | P1 | Where to open | "0.76 score" with no reference point. | Fixed: removed (critique 12). |
| 4 | P1 | Summary, Customers | The chip's panel showed a range that belonged to another number, and said "Likely" twice. | Fixed: a range shows only when it belongs to the headline figure; the rows read "Range" and "Shops that agree". |
| 5 | P1 | Building | "Your report" for a canned sample. | Fixed: "How the sample report was made", "the area", "Open the sample report". |
| 6 | P1 | Summary | Two names for one destination; a typed rent was lost on the way to Plan. | Fixed: "See the full plan" in both places, "Open the full money check", and the rent is kept for the visit (in the browser tab only) and filled in on Plan. |
| 7 | P2 | several | Section headings that are not questions. | Fixed: "Why this answer?", "What could go wrong?", "What should I do first?", "What do people say at each shop?", "What do they charge, and who is new?", "When do people come, and who are they?", "Which complaints cost stars?", "What would Claude add?", "Do the plan's hunches hold up?", "Does the money work?", "Why these moves?", "What is coming up?", "Who is slipping?". |
| 8 | P2 | Plan, Home | "Checks" meant two things; "beliefs" on Home, "hunches" elsewhere. | Fixed: one noun, "hunch", the report's own word. |
| 9 | P2 | Plan | Engine argument names in a check ("theme: staff/service", "from hour: 21"). | Fixed: the line is gone; the check's own sentence says what was asked. |
| 10 | P2 | Plan, Home | Claude never introduced; "the usual list" never explained. | Fixed: "Claude, an AI model"; "not a standard move for a new shop". |
| 11 | P2 | Where to open | "Slider mixes" is an invented term. | Left: the owner's wording from the R3 review. The tooltip says what a mix is. |
| 12 | P2 | Where to open | "Your pick" before anything was picked. | Fixed (critique 3). |
| 13 | P2 | Customers | The chart's footnote described the drawing, not the meaning. | Fixed. |
| 14 | P2 | Summary, Plan | A big figure plus "drinks a day" reads as a sales estimate. | Fixed: "You need 92 drinks a day to pay the staff alone". The figure is one size smaller. |
| 15 | P2 | Competition | "The shops we read"; the lead did not answer the question. | Fixed: "Reviews read", "Listed only", and the lead gives the counts. |
| 16 | P2 | This week | The lead said the dates twice. | Fixed. |
| 17 | P2 | Where to open | "Enough shops to rank" when the reason is rated shops; "greyed" describes styling. | Fixed. |
| 18 | P2 | Home | The lead was 22 words and never said Seattle. | Fixed. |
| 19 | P2 | How it works | The UI says "Code", the report's step text says "Python". | Left: the step text is the engine's. Both are true; one word would be better. |
| 20 | P2 | This week | A named shop flagged on three reviews. | Partly: "From 3 recent reviews" sits beside the badge. A floor on reviews before an alert is an engine rule (today it needs 3). |
| 21 | P3 | Customers | "No clear link to stars: waiting." reads as a status. | Left: the owner's line. |
| 22 | P3 | This week | "Likely helps sales" is a forecast; "margins" is jargon. | Fixed: "Tends to help sales", "Tends to hurt sales or raise costs". |
| 23 | P3 | Competition | A bare date for a license; "Past the edge" under "Just outside the area". | Date fixed ("Licensed Jul 2026"). The inner title stays. |
| 24 | P3 | How it works | The fairness line three times on one page. | Fixed: twice now (banner and footer). |
| 25 | P3 | small ones | "Equal weights"; "Fill in the numbers on the left" (above, on a phone); cut-offs typed in UI copy. | First two fixed. "Last 30 days" is still typed in two UI labels; the view should carry it. |

## First run (onboard)

12 findings on Home and Building.

| # | P | Finding | Outcome |
|---|---|---|---|
| 1 | P1 | The main button leads to a six-second replay, and on a phone "Skip to the report" was under the fold. | Partly. The skip is a button in the replay's title row now, seen at once, and the replay's lead is one line. The main button still opens the replay: the brief lists Building as a screen in the flow. Nothing opens by itself when it ends. |
| 2 | P1 | "Run a live report" says it cannot run only after the press. | Fixed: the line beside it says so first. |
| 3 | P1 | The fields sat above the main button, filled with the sample's values, so they read as its inputs. | Fixed: the promise, then "See a sample report" and what the sample is, then a rule and "Your own idea" with empty fields, the sample's words as placeholders, and the second button. |
| 4 | P2 | The hero never said Seattle. | Fixed: in the lead, and "Seattle neighborhoods only, for now." |
| 5 | P2 | On a phone the sample's verdict was a thousand pixels down. | Fixed: it comes straight after the lead and the main button; the fields follow it. |
| 6 | P2 | Building's lead ran three sentences. | Fixed. |
| 7 | P2 | Summary on a phone: 186 pixels of menu and banner, then bare "Fair" marks. | Fixed: the phone banner is its bold part only; the marks say "evidence". |
| 8 | P2 | The money card asks a sample reader for rent with no cue that it is a try-out. | Fixed: "Your rent (try any figure)", and it carries to Plan. |
| 9 | P2 | No "next" at the foot of a screen. | Fixed. |
| 10 | P2 | First meeting with "Claude" assumes the reader knows the name. | Fixed. |
| 11 | P3 | "Sample report" in the menu and "See a sample report" go to different places. | Left: the menu opens Summary, the button opens the replay first. |
| 12 | P3 | The not-found page said "shipped samples". | Fixed. |

## Phone and tablet (adapt)

Measured at 360, 390, 640, 768 and 1024 wide. No page scrolls sideways at any of them and no text is under
14 pixels. 25 findings.

| # | P | Where | Finding | Outcome |
|---|---|---|---|---|
| 1 | P1 | Building, phone | The way past the replay was under the fold. | Fixed. |
| 2 | P1 | Competition, 1024 | New arrivals: one word a line in a half-width sheet. | Fixed: two columns, the status and the date together. |
| 3 | P1 | Where to open, 1024 | The map was 250 pixels wide beside a table showing 3 of 10 measures. | Fixed: they pair from 1280 up and stack below it; under 1024 ranked rows stand in for the table. |
| 4 | P1 | Where to open, phone | Sliders below the list they re-rank. | Fixed. |
| 5 | P2 | Where to open, phone | Each neighborhood told twice. | Fixed. |
| 6 | P2 | Where to open, phone | The picked row marked by tint alone; 32-pixel name buttons. | Fixed. |
| 7 | P2 | Where to open, 640 to 1023 | The wide table replaced the rows too early. | Fixed: the switch is at 1024. |
| 8 | P2 | menu, 768 | Seven items cut with no fade. | Fixed: the menu keeps its own row and its fade until 1024. |
| 9 | P2 | menu, phone | The fade is on the right only, so a scrolled menu cuts hard on the left. | Left. The current item is scrolled into view; a two-sided fade needs scroll state in the shell. |
| 10 | P2 | Customers, phone | The busy-hours strip cut with no cue. | Fixed. |
| 11 | P2 | How it works, phone | The cost total was off screen. | Fixed: the total is said in the head; Model and Calls hide on a phone. |
| 12 | P2 | Competition, phone | An inner vertical scroller. | Fixed: a disclosure. |
| 13 | P2 | Competition, phone | The shops not read came before the shops read. | Fixed. |
| 14 | P2 | maps, phone | The credit lay across the map; 29-pixel zoom buttons. | Fixed: the credit starts folded; the buttons are 44 pixels. |
| 15 | P2 | Customers, phone | "What people love" came after two complaint sheets. | Left: the brief puts what costs stars first ("Fix first leads"). Low stakes is one line now, which shortens the wait. |
| 16 | P2 | This week, phone | The thing to do was 1,750 pixels down. | Fixed: the moves come first. |
| 17 | P2 | Plan, phone | 8,800 pixels: the idea card repeated a step; eleven money fields before the results. | Partly. The idea card no longer repeats the step and your numbers lead the form. The researched defaults are still open rows, not folded: each shows its sources, which the brief asks for. |
| 18 | P2 | How it works, phone | Forty method rows in one sheet. | Fixed: two subjects shown, four behind "Show more". |
| 19 | P2 | Summary, 640 to 1023 | Everything stacks until 1024, with the right third of each sheet empty. | Left: three reason cards at 768 would have 160 pixels of text each. |
| 20 | P3 | Competition, 1024 | Love and complaints in two 190-pixel columns. | Fixed: one column between 1024 and 1280. |
| 21 | P3 | Home, 1024 | Example chips wrapped. | Fixed with the Home rebuild (fields stack between 1024 and 1280). |
| 22 | P3 | phone header | A three-line banner. | Fixed. |
| 23 | P3 | Customers, Summary, phone | Axis labels nearly touching; the evidence mark alone on a line in one row only. | Fixed: whole stars only on a phone; the mark always takes its own line. |
| 24 | P3 | Plan, 360 | The what-if table scrolled by 10 pixels. | Fixed. |
| 25 | P3 | Where to open, How it works | The legend wrapped; the cost table scrolled by 52 pixels at 1024. | Fixed. |

## Finish gate (taste-skill)

Run fresh on Home, Summary and Where to open, three rounds each, with a rebuild before every round. The gate's
change check reads source only from the folder it is armed in, and the app lives in `web/`, so each round was
pointed at the same page with a new query string; no round was spent on an unchanged build.

| Page | Round 1 | Round 2 | Round 3 | Last line |
|---|---|---|---|---|
| Home | 25 | 23 | 15 | `GATE: OPEN 15 (rounds used up)` |
| Summary | 48 | 39 | 35 | `GATE: OPEN 35 (rounds used up)` |
| Where to open | 30 | 44 | 42 | `GATE: OPEN 42 (rounds used up)` |

Where to open went up in round 2 because the page was split into sections to fix a skipped heading level, and
the checker applies its per-section rules to each.

**What the rounds fixed, on every screen:** one page column for the menu, every section and the footer
(`.wrap`, a margin box); body text at 7:1 or better (the muted ink went from #57514a to #504a43); no h2 as large
as the h1; card titles in one face; sections with air on both sides; splits on the twelve-column lines where a
split can be 5/7, 6/6 or 7/5; a button in the closing section of Home; the verdict's button under the answer on
a phone; a skipped heading level on Where to open; the comparison table fitting beside the map at 1440.

**One waiver** (Where to open): `copy-contrast`, "X, not Y" used five times against a budget of two. The five
are the fairness line ("A snapshot, not an endorsement or criticism", in the banner and the footer) and the
scan's own limit ("not workers or visitors"). They are required honest copy.

**Open FAILs, and why they stay.**

| Rule | Home | Summary | Where | Why it is open |
|---|---|---|---|---|
| `moment-none` | 1 | 1 | 1 | The skill wants a scroll moment on every page. DESIGN.md says nothing moves on scroll. |
| `section-height`, `screen-short`, `screen-height`, `one-section`, `neighbour`, `section-tile`, `sparse`, `section-air`, `one-heading` | 6 | 17 | 15 | Every section exactly one or two screens tall, one heading a screen. A report section is as tall as its content. Home's two lower sections are one screen each; its hero is 843 pixels under a 57-pixel menu, and the rule wants sections to start on whole screens. |
| `hero-screen`, `hero-fold`, `hero-fill` | 2 | 2 | 5 | The first section must end at the fold. On a report screen the first section holds the answer and runs past it. |
| `no-visual`, `text-only`, `cta` | 0 | 4 | 4 | A picture and a button in every section. Report sections are text and figures by design. |
| `container-edges`, `split-pair`, `row-lines`, `edge-left`, `edge-right`, `top-stagger` | 5 | 7 | 15 | The kit's own markup (`.hero-text`, a two-part closing footer), full-width menu and banner bands, and rows inside a sheet's padding. The map beside the table is 13/35, not one of the three splits the rule allows, because the table needs the width. |
| `postcode`, `map-link` | 1 | 1 | 1 | A source link to a shop's public Google Maps listing carries its ZIP in the address; the map's credit links to OpenStreetMap. Both are the report's own sources. |
| `copy-headings` | 0 | 1 | 1 | "Why this answer?" names no product. The headings are the owner's questions, as the spec asks. |
| `nav` | 0 | 1 | 0 | On a phone the menu scrolls sideways past the column. It is a scrolling menu. |
| `heading-scale` | 0 | 1 | 0 | The money figure was larger than the section headings. It was made one size smaller after Summary's last round and was not re-checked. |

The gate did not time out this time: its consistency checks ran on all nine runs.

## Not checked

- A screen reader, a physical phone, Safari, dragging a slider by touch, and map gestures.
- The two reviewers worked from a build that was a few minutes old for part of their run. Their findings were
  checked against the current source before each fix.
- `/design-system` was not re-reviewed. It gained specimens for the 18 new pieces and builds clean.
- After the last gate round only the screenshot tool changed. Summary's last round predates two small changes
  (the money figure's size, and Where to open's section heading), which only Where's later rounds covered.
