# R4 shape brief: the nine screens

Written with the impeccable `shape` command from PRODUCT.md, DESIGN.md and the R4 plan. The plan was precise, so
no interview round was run; the points marked **assumed** are my reading, not the owner's words.

## Job and audience

A shop owner, or someone about to become one, arrives with one question and no marketing training. They read on a
phone and on a laptop about equally. They are deciding with their own money, so they want the answer first and the
proof one tap away. The report names real shops that the reader may know.

## Outcome and proof

- **Primary task:** read the verdict, understand its three reasons, and leave knowing what to do first.
- **Success:** the owner can say the verdict in their own words and can find where any number came from.
- **Evidence the screens carry:** only the two shipped samples, through one loader. The UI computes nothing but
  the money check (`money.ts`) and the neighborhood ranking (`rank.ts`).
- **What only this product can say:** every claim shows how sure it is (Strong, Fair, Thin) and what it rests on.

## Selected direction

The Survey Sheet, as locked in DESIGN.md: warm paper, flat white sheets ruled into rows, cobalt for your shop and
the one main action. Operate mode on every report screen; Home is the one Persuade surface.

- **Structure:** a top bar with the seven report screens, a sample banner under it, then one question per screen
  as its heading. Sheets are for claims; ruled rows on the paper carry lists that would otherwise become cards.
- **Desktop is a full layout.** At 1440 the page column is 1280 wide and pairs what belongs together. A phone is
  one column in the same reading order.
- **Focal moment:** the verdict sentence on Summary, set in the display face, with the money headline beside it.
- **Budget:** at most five sheets and one filled button a screen. The rest opens with "Show more" or a proof
  drawer.

## The screens

| Screen | Route | Heading | At 1440 | Main action |
|---|---|---|---|---|
| Home | `/` | Know your block before you open your shop | The promise and actions beside a real piece of the sample report | See a sample report |
| Building your report | `/report/[slug]/building` | Building your report | One narrow column: the steps, replayed in about six seconds | Open your report (when done) |
| Summary | `/report/[slug]` | The owner's question | Verdict beside the money headline; three reasons in a row; watch-outs and "Do first" as ruled rows | See the full plan |
| Competition | `/report/[slug]/competition` | Who am I up against? | Map beside the shop list; two shop cards, four more behind "Show more"; prices beside new arrivals | none (a reading screen) |
| Customers | `/report/[slug]/customers` | What do customers love and complain about? | The three groups; stars at stake beside what people love and wish for; "When people come" beside who comes | none |
| Plan | `/report/[slug]/plan` | What should I do, and in what order? | Do first, Next, Later in three columns; Claude's idea beside its hunch; what we checked; the money check | none (the money check is the task) |
| This week | `/report/[slug]/this-week` | What should I do this week? | Calendar beside rival alerts; a caption beside its counter sign | Copy the caption |
| Where to open | `/where/[concept]` | The owner's question | Best fit; map beside the table; sliders; one line per neighborhood | none (the sliders are the task) |
| How it works | `/how-it-works` | How Block Scout works | The pipeline; sources beside how sure we are; method notes; the cost estimate | none |

## Flow

Home's main button opens the building screen, which replays the sample's steps and then offers the report. A
"Skip to the report" link is there from the first second (**assumed**: nobody should be made to wait six seconds).
Home's fields belong to "Run a live report", which for now says a live run needs your own keys (R6 adds them).

## States and ranges

- A report has 3 reasons, 3 to 5 recipe steps, 2 or 3 watch-outs, up to 22 shops, 6 read shops, 0 to 4 hunches.
- A scan has 2 to 12 neighborhoods, some not ranked. An unranked one stays visible, greyed, with its reason.
- Rent starts empty. Until it is filled the money headline shows the staff-only figure and asks for rent.
- A slug that is not a shipped sample gets a plain "no such report" page that links home.
- Each component already has loading, empty and error states; the screens are static, so they render ready.

## Interaction and layout

- Proof opens in place (a native disclosure), never in a modal.
- "Show more" reveals the rest of a list in place and moves focus to the first new item.
- Under 640 pixels the comparison table becomes ranked cards: rank, name, total, three group bars, how sure, take.
- The neighborhood map takes the shape of the scanned neighborhoods and sits beside the table from 1024 up.
- Motion only for a change of state: a step finishing, a drawer opening, a re-rank. Home's sheet enters once.

## Constraints and open decisions

- No styles outside DESIGN.md's tokens; no business logic in components.
- Rent typed on Summary is not carried to Plan (**assumed** acceptable for the sample; a live report should keep it).
- Which hackathon link How it works shows: the repository's `hackathon-submission` tag (**assumed**).
- Section headings are questions, as the locked product spec asks.
