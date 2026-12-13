# Block Scout

Block Scout is a local market analyst for Seattle small businesses. Enter a business idea and a neighborhood: it maps the competitors nearby, reads hundreds of their Google and Yelp reviews, pulls their menus and prices with Tavily, and weighs local signals like UW's calendar and Seattle's January wage change. Then it shows where the market is failing and the plays to win, with a quote or source behind every claim. After you open, it watches your rivals and hands you three ready-to-post moves each week.

## Screenshots

**Open a business: the answer first.** Verdict, positioning, KPIs, headline insights and the rival map.

![Overview: verdict, KPIs, headline insights and map](docs/screenshots/overview.png)

**Competition.** Rating x review-volume quadrant, price ladder, opening hours and rival profiles.

![Competition: quadrant, price ladder, hours and rival profiles](docs/screenshots/competition.png)

**Run your business.** The coming-up calendar, rival watch, this week's 3 moves with ready-to-post copy, and the latest rival check.

![Run your business: calendar, rival watch, weekly moves](docs/screenshots/run-your-business.png)

Screenshots are taken in demo mode by `tools/shoot.py` (Playwright, headless Chromium; dev-only: `pip install playwright && python -m playwright install chromium`).

## How it works

```
+-----------+     +--------------+     +-----------+     +-----------+     +-----------+
|  Collect  | --> |  Understand  | --> |  Compute  | --> |  Decide   | --> |   Show    |
+-----------+     +--------------+     +-----------+     +-----------+     +-----------+
  SerpApi           Claude              Python            Claude            Streamlit
  Tavily            Sonnet 5.5                            Opus 5.5
```

1. **Collect**
   - SerpApi: Google Maps (the market universe), Google reviews and Yelp reviews.
   - Tavily **List**: best-of searches, keeping only pages that name a rival.
   - Tavily **Entity**: each rival's menu and prices, via Search and then Extract.
   - Tavily **Search**: openings news and trends.
   - Tavily **Monitor**: the "Check rivals now" button, which pulls the past week's news per rival.
2. **Understand** (Claude Sonnet 5.5): tags every review with themes, sentiment, wishes and customer segments, and reads menu pages for benchmark prices and signature items.
3. **Compute** (Python): every count, the rating x review-volume quadrant, the price ladder, the late-hours gap, opportunity scores, rival status, and which plays' conditions are met.
4. **Decide** (Claude Opus 5.5): verdict, positioning, 4Ps, ERRC (eliminate / reduce / raise / create), win plays adapted from a 14-play catalog plus one original idea, and 3 weekly moves with an Instagram caption and an in-store sign.
5. **Show** (Streamlit): two tabs, **Open a business** (the market report) and **Run your business** (rival watch, coming-up calendar, this week's moves).

## Trust

- Every quote is checked word for word against the fetched reviews. Quotes that don't match are dropped.
- Counts, ratings, shares and scores come from Python, not from the model.
- Prices are kept only if they appear on the menu page; delivery-app prices are flagged as likely marked up.
- Every web claim links to its source page, and each report section has a Sources panel.
- SerpApi calls are cached for 24 h and credit-guarded: the free Account API is checked once per run, and live calls stop at 40 searches this hour, fewer than 20 plan searches left, or 20 calls in one run.

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Create `.env` in the project folder:

```
ANTHROPIC_API_KEY=...
TAVILY_API_KEY=...
SERPAPI_API_KEY=...
# SERPAPI_MODE=cache_only   # for demos: never call SerpApi, serve cached responses
```

Run the app:

```powershell
streamlit run app.py
```

Turn **Demo mode** off for the first run. Demo mode replays the latest saved run from `runs/` with no API calls, and a fresh clone has none yet. You can also run the engine from the command line:

```powershell
python block_scout.py "bubble tea" "University District"
```

## Files

| File | Role |
|---|---|
| `app.py` | Streamlit UI |
| `block_scout.py` | Open engine: competitors, profiles, signals, analysis, strategy, moves, rival check |
| `reviews.py` | Google + Yelp universe, reviews, stats, Claude review tagging, rough-patch flag |
| `plays.py` | Local calendar, play catalog, play conditions |
| `serp.py` | SerpApi client with cache and credit guard |
| `tavily_tools.py` | Tavily client with cached search and extract |
| `llm.py` | Claude client and structured JSON helper |
| `cache.py` | 24 h JSON file cache |
| `probe.py`, `smoke.py` | Data probe and API smoke test |
| `offline.py` | Offline guard: no call to SerpApi, Tavily or Anthropic while it is on |
| `tools/make_sample.py` | Turns the latest saved run into a public sample in `samples/` |
| `tools/sample_safety.py` | The checks a sample must pass before it is written or committed |
| `viewmodel.py` | The report contract: `build_report_view(run)` returns a `ReportView`, everything the screens show |
| `tools/export_report.py` | Exports a sample's report and `schema/report.schema.json` |
| `tests/` | Offline-guard, sample-safety and report-contract tests (standard library `unittest`) |
| `web/` | Next.js front end: renders the `ReportView`; see `web/README.md` |
| `PRODUCT.md` | Who the product is for, its voice, the copy rules and the screens |
| `design-system/block-scout/` | The two candidate design directions and their tokens |

`cache/` and `runs/` stay out of git because they hold copied review text. `samples/` is public.

## Offline mode

`BLOCKSCOUT_OFFLINE=1` stops every engine call to SerpApi, Tavily and Anthropic: the call raises `OfflineError` instead of leaving the machine. Cached responses and saved runs still load. With no API key configured the guard is on by default, so a fresh clone cannot call out; `BLOCKSCOUT_OFFLINE=0` turns it off.

## Public sample

`samples/bubble-tea-university-district.json` is a snapshot of one real run, made safe to publish:

```powershell
python tools/make_sample.py            # newest run in runs/block_scout/ -> samples/
python -m unittest discover -s tests   # offline guard + sample safety
```

- **Kept:** aggregates, scores, prices, hours, coordinates, themes, counts, source links (title and URL), and Claude's analysis, strategy and moves.
- **Review text:** at most 3 excerpts per rival and 1 per insight, each at most 25 words, with its source (Google or Yelp) and month. No reviewer names, no review IDs. Excerpts about a person, staff conduct or hygiene are never picked.
- **Dropped:** raw reviews, per-review tags, raw Tavily page text, rival-check news, internal IDs and API metadata.

## The report contract

`viewmodel.build_report_view(run)` turns a run into a `ReportView`: the verdict, three reasons, the recipe, what to watch out for, a price tip, the rivals, what customers say, this week, and the proof behind each claim. The front end renders this object and nothing else; `schema/report.schema.json` is its JSON Schema.

```powershell
python tools/export_report.py          # samples/*.report.json + schema/report.schema.json, and prints the report
```

- **Plain words.** Marketing terms (4P, ERRC, KPI and the like) appear only under `for_marketers`. Sentences stay under 20 words, and headline numbers come with a comparison ("only 3 of 20 shops").
- **Proof.** Every claim carries its counts and source links, and an excerpt when the sample holds one. The report never contains an excerpt that is not in the sample.
- **Fairness.** Each shop shows what people love before what they complain about. Alerts and complaint lists never mention people, staff or hygiene.
- **Words and facts are separate.** Counts, prices and excerpts always come from the run. The wording comes from Python templates, or from a `plain` block when there is one: `samples/bubble-tea-university-district.plain.json` is the hand-written copy for the sample.

Every sample carries a `snapshot_date` and the note "Based on public reviews. A snapshot, not an endorsement or criticism." The tool refuses to write a file that fails the safety checks, and the tests fail on raw review arrays, reviewer names, emails, or anything that looks like an API key or token.

Built at Claude Community x Tavily Build Day, Seattle, Dec 12 2026.
