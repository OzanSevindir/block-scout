<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo-dark.svg">
    <img src="docs/brand/logo-light.svg" alt="Block Scout" width="313" height="70">
  </picture>
</h1>

**Know your block before you open your shop.**

[![Live site: block-scout-seattle.vercel.app](https://img.shields.io/badge/live%20site-block--scout--seattle.vercel.app-1F2DE6)](https://block-scout-seattle.vercel.app)
[![Hugging Face Space](https://img.shields.io/badge/Hugging%20Face-Space-FFD21E)](https://huggingface.co/spaces/OzanSevindir/block-scout)
[![License: MIT](https://img.shields.io/badge/license-MIT-0F172A)](LICENSE)

[![Should you open here? Block Scout reads your rivals' reviews and answers first, with proof. Beside it, the sample report's Summary: the question, the answer and the money check.](docs/brand/hero.png)](https://block-scout-seattle.vercel.app)

Block Scout reads the public listings and reviews of every shop like yours in a Seattle neighborhood and tells you,
with the proof behind each claim, whether to open there and how. The sample is bubble tea in the University
District: 424 reviews read at 6 of 20 shops, a snapshot from Dec 13, 2026.

## Watch the tour (1:42)

<!-- demo video: drag videos/block-scout-demo.mp4 here on github.com -->


https://github.com/user-attachments/assets/50c1b9b3-6b52-4596-9655-15299224c182



<details>
<summary>No sound? The 30-second loop</summary>

![A silent walkthrough: Home, Where to open with one slider moved, then the report's Summary, Competition, Customers and Plan](docs/demo.gif)

</details>

## How to use

1. **Open the sample.** [The sample report](https://block-scout-seattle.vercel.app/report/bubble-tea-university-district) needs no sign-up and no keys. It also runs as a [Hugging Face Space](https://huggingface.co/spaces/OzanSevindir/block-scout).
2. **Compare neighborhoods.** [Where to open](https://block-scout-seattle.vercel.app/where/bubble-tea) is a tab of the sample report: eight Seattle neighborhoods, with sliders for what matters to you.
3. **Run your own, with your keys (Beta).** A live report reads today's listings and reviews, so it spends on three services. Block Scout holds no keys of its own. You paste yours into the keys dialog; they stay in your browser tab, go only to the live server with each run, and are never stored or logged. "Test keys" checks all three for free.

   | Key | What it is for | A report uses |
   |---|---|---|
   | [Anthropic](https://console.anthropic.com/settings/keys) | Claude reads the reviews and writes the plan | about $1 to $2 at API prices |
   | [Tavily](https://app.tavily.com/home) | menus, prices and news | up to 23 credits |
   | [SerpApi](https://serpapi.com/manage-api-key) | Google Maps and reviews | up to 65 searches, or 45 when your account has less room this hour |

4. **Run it locally.**

   ```bash
   git clone https://github.com/OzanSevindir/block-scout && cd block-scout

   # the site, with the samples (Node 22.6 or later)
   cd web && npm ci && npm run dev            # http://localhost:3000

   # the engine and its tests (no network, no keys)
   python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\Activate.ps1
   pip install -r requirements.txt -r api/requirements.txt
   python -m unittest discover -s tests
   python tools/export_report.py --check     # rebuild the sample's report from its saved run and check it, offline
   ```

   For live runs on your machine, start the API with `uvicorn --factory api.app:create_app --no-access-log --port 8000`
   and build the site with `NEXT_PUBLIC_API_URL=http://localhost:8000`. On the command line, put the three keys in
   a `.env` file at the repo root (`ANTHROPIC_API_KEY`, `TAVILY_API_KEY`, `SERPAPI_API_KEY`) and run
   `python block_scout.py "bubble tea" "University District"`.

## Features

| | |
|---|---|
| ![Summary: your question, the answer "Yes, with 3 conditions", and the money check beside it](docs/screenshots/summary.png) | ![Three reason cards, the first with its proof open: where the number comes from, how sure, and its likely range](docs/screenshots/proof.png) |
| **The answer first.** Your question, a verdict in one sentence, and each condition marked "Do this" or "Test this first". | **The proof and how sure.** Every claim opens to its counts, its likely range, and a grade: Strong, Fair or Thin. |
| ![Competition: a map of the neighborhood's 20 shops beside the six whose reviews were read](docs/screenshots/competition.png) | ![Customers: complaints sorted into Win here, Must match and Low stakes](docs/screenshots/customers.png) |
| **The competition map.** Every shop in the neighborhood, and what people praise and complain about at the six best known, quoted and linked. | **What costs stars.** Which complaints go with lower ratings here, and which ones the shops nearby keep drawing. |
| ![Plan: the money check, with your rent, price, staff and hours, and drinks a day to cover them](docs/screenshots/plan.png) | ![Where to open: Capitol Hill as the best fit, how it was picked and how steady the ranking is](docs/screenshots/where-to-open.png) |
| **The money check and first steps.** Drinks a day to cover staff and your rent, the bar to clear and not a forecast, then a plan in order. | **Where to open.** Eight neighborhoods ranked on people, competition and room to stand out; move a slider and the ranking follows. |

## How it works

Claude reads and writes; Python does every count and checks every word.

```mermaid
flowchart TD
    Q["Your question"]

    subgraph collect ["1. Collect"]
        direction LR
        S["Market scan<br/>SerpApi"]
        R["Reviews<br/>SerpApi"]
        W["Web facts<br/>Tavily, open data"]
        S --> R
        S --> W
    end

    subgraph read ["2. Read and count"]
        direction LR
        T["Claude Sonnet 5.5<br/>reads the reviews"]
        P["Python<br/>counts and grades"]
        T --> P
    end

    subgraph test ["3. Test"]
        direction LR
        H["Claude Opus 5.5<br/>proposes hunches"]
        C["Python<br/>tests each hunch"]
        J["Claude Opus 5.5<br/>rules on them"]
        H --> C --> J
    end

    subgraph write ["4. Write"]
        direction LR
        V["Claude Opus 5.5<br/>writes the plan"]
        K["Python<br/>checks the words"]
        V --> K
        K -. "back" .-> V
    end

    D["report.json"]
    F["The site<br/>Next.js"]

    Q --> collect --> read --> test --> write --> D --> F
```

1. **Collect.** From your question (a kind of shop and a Seattle neighborhood), SerpApi lists every shop like yours on Google Maps inside the City's neighborhood outline, then fetches Google and Yelp reviews and busy hours for the six best known. Tavily finds menus, prices and news; City of Seattle open data gives the outline and new business licenses.
2. **Read and count.** Claude Sonnet 5.5 tags every review by topic and reads the menu pages. Python counts: balanced shares, how sure each claim is, fluke odds, stars at stake and the money check.
3. **Test.** Claude Opus 5.5 proposes the hunches a plan would lean on, Python tests each against the counts, and Claude Opus 5.5 rules: holds, mixed or does not hold.
4. **Write.** Claude Opus 5.5 writes the verdict, the plan and this week's moves. Python fills in every number and checks the words; words that break a rule go back. The result is `report.json`, the `ReportView` contract, and the site renders that and nothing else.

- **The engine** (Python, repo root). `collect` is the only half that calls out; `analyze(run)` is pure, so a saved run can be re-scored with no API calls. Claude's words never hold a typed number: each number is a fact id that Python fills in, and a validator rejects copy that breaks the rules.
- **The contract.** `viewmodel.build_report_view(run)` returns a `ReportView`, and `whereview.py` a `WhereView`. Their JSON Schemas are generated into `schema/`, and the front end's types are generated from those.
- **The front end** (`web/`, Next.js). It computes in two places only, `lib/money.ts` and `lib/rank.ts`, which are tested against their Python twins on shared cases.
- **Live runs** (`api/`, FastAPI in Docker). Each run is its own worker process that streams its steps to the browser, holds to a search plan sized to the visitor's account, and keeps no key.

More in [docs/engine.md](docs/engine.md): every stage, every rule the numbers follow, and every command.

## Method

- **Balanced reviews.** Market numbers use each shop's last 12 months of reviews, and every shop counts equally, so one busy shop cannot speak for the street.
- **How sure.** Every claim is graded Strong (100 or more reviews and 4 or more shops agreeing), Fair (30 or more reviews, or 3 shops) or Thin. A Thin claim is never the reason for the verdict.
- **Fluke odds.** A shop's recent ratings are compared with 10,000 random draws from its own history: "a dip this deep happens about 1 time in 25 by chance". Only an unusual dip raises an alert.
- **Stars at stake.** For each topic, how many stars a complaint goes with, comparing each shop with itself, with a likely range. It shows what goes together, not what causes what.
- **Hunches, tested.** Claude proposes the beliefs the plan leans on, Python checks each against the data, and Claude rules. A hunch holds only on Fair or Strong evidence.
- **The money check.** Drinks a day to cover your costs, from sourced defaults and your own rent. It is the bar to clear, not a forecast.

## Data and ethics

- **Public data only.** Google and Yelp listings and reviews (through SerpApi), menu pages (through Tavily), and City of Seattle open data.
- **A snapshot.** Every report carries the date its data was fetched. It is not an endorsement or criticism.
- **Neutral wording.** Real shops are named with neutral, evidence-based language. Customer-facing copy never names a rival, and nothing is said about a shop's staff, named people or hygiene.
- **Short excerpts only.** At most three short review excerpts per shop, each checked word for word against the review, with no reviewer names. Raw reviews never leave the machine that fetched them.
- **Business licenses by trade name only.** Only the trade name, start date, street and ZIP code. Never a phone number, legal name or account number.

## Tech stack

- **Front end:** Next.js 16 (App Router), TypeScript, Tailwind CSS 4, Base UI, lucide icons, MapLibre GL JS.
- **Live API:** FastAPI and uvicorn in Docker, one worker process per run, Server-Sent Events.
- **Engine:** Python 3.12, standard library and pydantic.
- **AI and data:** Claude Opus 5.5 and Claude Sonnet 5.5, Tavily, SerpApi, City of Seattle open data.
- **Hosting:** Vercel for the site, Render for the live API, and a static Hugging Face Space for the samples.

## Built for

Built for Claude Community x Tavily Build Day, Seattle, December 2026. The challenge: a daily local problem, solved
with Claude and Tavily.

## Credits

- Voice in the tour by [ElevenLabs](https://elevenlabs.io).
- Map tiles by [OpenFreeMap](https://openfreemap.org), © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, drawn with [MapLibre GL JS](https://maplibre.org).
- Neighborhood outlines and business licenses from [City of Seattle Open Data](https://data.seattle.gov).
- Type: [Funnel Display](https://fonts.google.com/specimen/Funnel+Display) and [Funnel Sans](https://fonts.google.com/specimen/Funnel+Sans), under the SIL Open Font License.

## License

[MIT](LICENSE)
