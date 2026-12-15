# Block Scout

**Know your block before you open your shop.** Block Scout reads the public listings and reviews of every shop
like yours in a Seattle neighborhood and tells you, with the proof behind each claim, whether to open there and how.

![A walkthrough: Home, Where to open with one slider moved, then the report's Summary, Competition, Customers and Plan](docs/demo.gif)

**[Try it live](https://block-scout-seattle.vercel.app)**: the sample report and the neighborhood comparison need no
account. A live report of your own runs on your own API keys (Beta). The samples also run as a
[Hugging Face Space](https://huggingface.co/spaces/OzanSevindir/block-scout).

## The questions it answers

- **Where should I open?** Eight Seattle neighborhoods compared on people, competition and room to stand out, with sliders for what matters to you.
- **Should I open here?** A verdict in one sentence, three reasons, and what could go wrong.
- **Who am I up against?** Every shop in the neighborhood on a map, the reviews of the six best-known read closely, and who is having an unusual dip.
- **What costs stars?** Which complaints go with lower ratings here, and which ones the shops nearby keep drawing.
- **What does it take to break even?** Drinks a day to cover staff and your rent, at the suggested price: the bar to clear, not a forecast.
- **What do I do first, and this week?** A plan in order, a test with a keep-or-stop rule, and posts and a sign for this week.

The sample is bubble tea in the University District: 424 reviews read at 6 of 20 shops, a snapshot from Dec 13, 2026.

## Screenshots

| | |
|---|---|
| ![Summary: the verdict beside the money check](docs/screenshots/summary.png) | ![Where to open: the eight neighborhoods compared](docs/screenshots/where-to-open.png) |
| **Summary.** The verdict, its reasons and the money check. | **Where to open.** The best fit, how steady the ranking is, and the sliders. |
| ![Competition: the map beside the shops we read](docs/screenshots/competition.png) | ![Customers: which complaints cost stars](docs/screenshots/customers.png) |
| **Competition.** The neighborhood's shops, and each read shop's recent ratings. | **Customers.** Win here, must match, low stakes. |
| ![Plan: the money check](docs/screenshots/plan.png) | ![Summary on a phone](docs/screenshots/phone-summary.png) |
| **Plan.** The money check with your own rent, price and staff. | **On a phone.** Every screen works at 390 pixels. |

## How it works

```
 Collect                 Understand            Count and test          Contract           Front end
 SerpApi: Google Maps,   Claude Sonnet 5.5     Python: every number,   ReportView and     Next.js renders the
 Google and Yelp         tags each review by   how sure it is, stars   WhereView, JSON    contract and nothing
 reviews, busy hours     topic and reads       at stake, fluke odds.   Schema in          else; it computes
 Tavily: menus, prices,  menu pages.           Claude Opus 5.5         schema/            only the money check
 news. Seattle open      Claude Opus 5.5       proposes hunches,                          and the ranking.
 data: neighborhoods,    writes the plan and   Python tests them,
 business licenses       the words.            Claude rules.
```

- **The engine** (Python, repo root). `collect` is the only half that calls out; `analyze(run)` is pure and turns a saved run into signals, so a run can be re-scored with no API calls. Claude reads and writes; Python does every count. Claude's words never hold a typed number: each number is a fact id that Python fills in, and a validator rejects copy that breaks the rules (no jargon, no rival named in customer-facing copy, nothing about staff or hygiene, a test where the evidence is mixed).
- **The contract.** `viewmodel.build_report_view(run)` returns a `ReportView`, and `whereview.py` a `WhereView`. Their JSON Schemas are generated into `schema/`, and the front end's types are generated from those.
- **The front end** (`web/`, Next.js). It renders the contract and nothing else. It computes in two places only, `lib/money.ts` and `lib/rank.ts`, which are tested against their Python twins on shared cases.
- **Live runs** (`api/`, FastAPI in Docker). Each run is its own worker process that streams its steps to the browser, holds to a search plan sized to the visitor's account, and keeps no key.

More in [docs/engine.md](docs/engine.md): every stage, every rule the numbers follow, and every command.

## Method, in plain words

- **Balanced reviews.** Market numbers use each shop's last 12 months of reviews, and every shop counts equally, so one busy shop cannot speak for the street.
- **How sure.** Every claim says how much is behind it: Strong (100 or more reviews and 4 or more shops agreeing), Fair (30 or more reviews, or 3 shops), or Thin. A Thin claim is never the reason for the verdict.
- **Fluke odds.** A shop's recent ratings are compared with 10,000 random draws from its own history. "A dip this deep happens about 1 time in 25 by chance" is a dip worth watching; only an unusual one raises an alert.
- **Stars at stake.** For each topic, how many stars a complaint goes with, comparing each shop with itself, with a likely range. It shows what goes together, not what causes what.
- **Hunches, tested.** Claude proposes the beliefs the plan leans on. Python checks each against the data, and Claude rules on the results. A hunch holds only on Fair or Strong evidence.
- **The money check.** Drinks a day to cover your costs, from sourced defaults and your own rent. It is the bar to clear, not a forecast.

## Data and ethics

- **Public data only.** Google and Yelp listings and reviews (through SerpApi), menu pages (through Tavily), and City of Seattle open data.
- **A snapshot.** Every report carries the date its data was fetched. It is a snapshot, not an endorsement or criticism.
- **Neutral wording.** Real shops are named with neutral, evidence-based language. Customer-facing copy never names a rival, and nothing is said about a shop's staff, named people or hygiene.
- **Short excerpts only.** At most three short review excerpts per shop, each checked word for word against the review, with no reviewer names. Raw reviews never leave the machine that fetched them.
- **Business licenses by trade name only.** From the City's license data, only the trade name, start date, street and ZIP code. Never a phone number, legal name or account number.

## Tech stack

- **Front end:** Next.js 16 (App Router), TypeScript, Tailwind CSS 4, Base UI, lucide icons, MapLibre GL on OpenFreeMap tiles.
- **Live API:** FastAPI and uvicorn in Docker, one worker process per run, Server-Sent Events.
- **Engine:** Python 3.12, standard library and pydantic.
- **AI and data:** Claude Opus 5.5 and Claude Sonnet 5.5, Tavily, SerpApi, City of Seattle open data.
- **Hosting:** Vercel for the site, Render for the live API (Docker, free plan), and a static Hugging Face Space for the samples.

## Run it locally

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

The live API runs locally too: `pip install -r api/requirements.txt`, then
`uvicorn --factory api.app:create_app --no-access-log --port 8000`, and build the site with
`NEXT_PUBLIC_API_URL=http://localhost:8000`.

## Bring your own keys

A live report reads today's listings and reviews, so it spends on three services. Block Scout holds no keys of its
own: you paste yours into the keys dialog, they stay in your browser tab, and they go only to the live server with
each run, which keeps none of them.

| Service | What it does | A report uses |
|---|---|---|
| [Anthropic](https://console.anthropic.com/settings/keys) | Claude reads the reviews and writes the plan | about $1 to $2 at API prices |
| [Tavily](https://app.tavily.com/home) | menus, prices and news | up to 23 credits |
| [SerpApi](https://serpapi.com/manage-api-key) | Google Maps and reviews | up to 65 searches, or 45 when your account has less room this hour |

"Test keys" checks all three for free. On the command line, put the same three keys in a `.env` file at the repo
root (`ANTHROPIC_API_KEY`, `TAVILY_API_KEY`, `SERPAPI_API_KEY`) and run `python block_scout.py "bubble tea" "University District"`.

## Built at

Built at [Claude Community x Tavily Build Day, Seattle](https://github.com/OzanSevindir/block-scout/tree/hackathon-submission)
on Dec 12, 2026, then rebuilt. The hackathon version is the `hackathon-submission` tag; its Streamlit app is kept in
[`legacy/`](legacy/README.md).

## License

[MIT](LICENSE)
