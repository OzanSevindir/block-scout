# How the engine works

The README says what Block Scout does. This page is the engine room: every stage, every rule the numbers follow, and every command. Words such as Strong, Fair and Thin, fluke odds and stars at stake are defined here.

## The stages

```
+-----------+     +--------------+     +-----------+     +-----------+     +-----------+
|  Collect  | --> |  Understand  | --> |  Compute  | --> |  Decide   | --> |   Show    |
+-----------+     +--------------+     +-----------+     +-----------+     +-----------+
  SerpApi           Claude              Python            Claude            Next.js
  Tavily            Sonnet 5.5                            Opus 5.5          (web/)
```

1. **Collect**
   - SerpApi: Google Maps (the market universe), Google reviews and Yelp reviews; Google's popular times and listing details per shop (`enrich.py`).
   - Seattle open data: new business licenses for drink shops in the area's ZIP codes (no key).
   - Tavily **List**: best-of searches, keeping only pages that name a rival.
   - Tavily **Entity**: each rival's menu and prices, via Search and then Extract.
   - Tavily **Search**: openings news and trends.
   - Tavily **Monitor**: the "Check rivals now" button, which pulls the past week's news per rival.
2. **Understand** (Claude Sonnet 5.5): tags every review with themes, sentiment, wishes and customer segments, and reads menu pages for benchmark prices and signature items.
3. **Compute** (Python, `analyze.py` and `stakes.py`): every count, the area's edge, the rating x review-volume quadrant, the price ladder, the late-hours gap, balanced complaint and praise shares, how sure each claim is, rival status with fluke odds, stars at stake (what a complaint costs), and which plays' conditions are met. This step is pure: it reads a saved run and calls nothing.
4. **Test and decide** (Claude Opus 5.5, with Python in between):
   - **Facts table** (`facts.py`): every number the report can state becomes a fact with an id, its value, how much is behind it and how sure we are (Strong, Fair or Thin).
   - **Hunches.** Claude proposes 3 or 4 beliefs the plan would lean on, each with 1 to 3 checks from a fixed menu (`checks.py`: busy hours, the late check, mentions, stars at stake, price position, new arrivals, the calendar) and a line on what changes if it fails. Python runs the checks. Claude then rules each hunch holds, mixed or doesn't hold in one sentence that cites fact ids; Python rejects any id that does not exist. A hunch can hold only when every evidence fact it cites is Strong or Fair; when it claims an effect, the effect's range must stay clear of zero; and when it claims no effect, the upper end of the range must be under half a star. Python sends a ruling that breaks this back with the reason. No web access in either call.
   - **Strategy.** Verdict, positioning, 4Ps, ERRC (eliminate / reduce / raise / create) and win plays adapted from a 14-play catalog, which is a starting point, not a limit. An original "Claude's idea" play is kept only when it cites a hunch that holds.
   - **Moves.** 3 weekly moves with an Instagram caption and an in-store sign.
   - **Plain report.** Claude writes the verdict sentence, three reasons, recipe, watch-outs, price tip, rival lines and caption titles, naming a fact id wherever a number goes. Python fills the numbers in and checks the copy; a rejection goes back with the problems listed.
5. **Show** (`viewmodel.py`, then `web/`): `build_report_view(run)` turns a run into the `ReportView` contract (`schema/report.schema.json`), and the Next.js app renders only that: Summary, Competition, Customers, Plan, This week, Where to open and How it works. The hackathon's Streamlit app is kept in `legacy/`.

## Trust

- Every quote is checked word for word against the fetched reviews. Quotes that don't match are dropped.
- Counts, ratings, shares and scores come from Python, not from the model.
- Market numbers are balanced, and every market-level claim says how sure it is (see Fair evidence below).
- Prices are kept only if they appear on the menu page; delivery-app prices are flagged as likely marked up.
- Every web claim links to its source page, and each report section has a Sources panel.
- SerpApi calls are cached for 24 h (7 days for place lookups) and credit-guarded: the free Account API is checked once per run, and live calls stop at the account's hourly limit (50 on the free plan), fewer than 20 plan searches left, or 60 calls in one command-line run, of which at most 22 shops get a place lookup. A live run from the API holds to its own search plan instead (see Live API).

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

Run the engine from the command line:

```powershell
python block_scout.py "bubble tea" "University District"
```

The command line reads its keys from `.env` once, at start (`keys.Keys.from_env()`); the engine itself never reads a key from the environment. Every run is handed a `keys.Keys` object, and `keys.activate()` gives it to `serp`, `tavily_tools` and `llm` for the length of the run.

## Live API

`api/` runs a live report or a live neighborhood scan with the visitor's own keys. The web app on Vercel serves the samples as prerendered pages; the API is its own Docker container on Render's free plan (`render.yaml`), because a full live report can run longer than Vercel's 5-minute limit.

| Route | What it does |
| --- | --- |
| `GET /api/health` | Is it up and live, and what a run uses. Also wakes a sleeping server. |
| `POST /api/keys/check` | The cheapest check of each key: Anthropic lists one model, Tavily reads its usage, SerpApi reads its account. All free. |
| `POST /api/report` | `{concept, area}`: a live report, streamed as Server-Sent Events. |
| `POST /api/where` | `{concept, neighborhoods}`: a live neighborhood scan, streamed the same way. |

- **Keys** travel in the `X-Anthropic-Key`, `X-Tavily-Key` and `X-SerpApi-Key` headers. They are never stored, logged, cached or echoed: each run is its own worker process (`api/worker.py`) that gets them on stdin, its files live in a temporary folder deleted when the run ends however it ends, and every cache write, run file, log line and streamed line is scrubbed of them. The access log is the server's own line (method, path, status, time).
- **The stream** sends `plan` (the search plan, before any paid call), `step` (a step has started), then one `result` (the `ReportView` or `WhereView`) or one `error` (`{code, message, service}`: invalid key, out of credits, rate limited, no shops found, timeout, busy). A heartbeat comment goes out every 15 seconds.
- **Search budget** (`budget.py`, pure): the plan counts each stage at its most (65 searches). When the visitor's SerpApi account has room for all of it this month and this hour, the report runs the full plan; otherwise it fits in 45, because the free plan allows 50 an hour: it drops busy hours for the shops we do not read (51), then the third page of Google reviews (45). `python budget.py` prints both. The run's cap is the plan's total, and the report's method notes say which plan ran. Before any paid call the API reads the visitor's SerpApi account and stops with the numbers when the month or the hour cannot cover it: "This report needs about 45 searches; your SerpApi account has 31 left this hour." A scan of 8 neighborhoods plans 8 to 16 searches and one Claude call.
- **Safety:** CORS allows only `BLOCKSCOUT_SITE_ORIGINS` (comma-separated) and localhost, and any other origin is refused before anything runs. One run at a time per client, one in all by default (`BLOCKSCOUT_MAX_RUNS`), for the free machine's 512 MB; a run's worker peaks near 110 MB. A report is stopped after 20 minutes, a scan after 8. A live run always calls Claude with the visitor's key: the server refuses to start in any other mode.
- **Fakes:** `BLOCKSCOUT_FAKE_CLIENTS=1` answers every run and key check from `api/fakes.py` (made-up shops and reviews), for checking a built server. `/api/health` says so.

```powershell
pip install -r api/requirements.txt
uvicorn --factory api.app:create_app --no-access-log --port 8000
docker build -f api/Dockerfile -t block-scout-api .
docker run --rm -p 10000:10000 -e BLOCKSCOUT_SITE_ORIGINS=https://your-site.example block-scout-api
```

The web app reads the API's address from `NEXT_PUBLIC_API_URL` at build time. With none set, or with `NEXT_PUBLIC_LIVE=off`, "Run a live report" and the other live buttons say live runs are off and point to the samples. A live report's own How it works shows what its calls to Claude cost, from the token counts the API reported, thinking included.

## Fair evidence

The engine has two halves. `collect` is everything that needs the network (shops, reviews, menus, Claude's review tags). `analyze.analyze(run)` turns those saved stages into signals in plain Python, so a saved run can be re-scored with no API calls:

```powershell
python block_scout.py --rescore runs/block_scout/<run>.json         # recompute the Python stages; flag Claude's as stale
python block_scout.py --reread runs/block_scout/<run>.json          # draw the area again, re-pick and read the shops, then re-score
python block_scout.py --replan runs/block_scout/<run>.json          # redo the hunches and the strategy (and a stale analysis or moves)
python block_scout.py --rewrite-plain runs/block_scout/<run>.json   # write the plain report again; keep every other stage
```

It recomputes the Python stages (signals, plays), keeps Claude's saved stages (analysis, strategy, moves) exactly as they are, flags each one `stale` when the numbers it was written from have changed, and writes a new run next to the old one.

- **Area.** The area is the neighborhood, not a circle: the City of Seattle's polygon for it (`area.py`, from the trimmed copy of the City layer in `data/`; `tools/fetch_neighborhoods.py` downloads the full layer again), plus a 0.1 mile buffer so shops on its boundary streets stay in. Distances are measured from the polygon's centroid. Shops outside are listed as just outside the area and left out of every market number, and the shops whose reviews are read are picked inside it. A place with no polygon falls back to a radius: every listed shop within `AREA_RADIUS_MI` (default 1.0) of the shops' middle.
- **Where to open.** `python scan.py "bubble tea"` scans the neighborhoods in `data/scan_neighborhoods.json` (editable; each is matched to the City layer, a reporting area wherever one exists, and named as the layer names it). It searches Google Maps at each polygon's centroid, at the zoom that fits the polygon, and fetches the next page while 5 or more of the last 20 results count, up to 3 pages. A result counts when it is this kind of shop and sits inside the polygon or within 0.1 mile of it, the same rule a report uses. This kind of shop: Google's main type is a tea, bubble tea, juice or dessert shop, or the name holds tea, boba or matcha; a secondary type does not count, so a restaurant that also sells bubble tea is out. The map search lists the searched type first, so `--verify-types` looks up a place kept on its listed type alone and reads its true main type. A shop listed without a rating is looked up by place id; `--rate-by-name "<shop>"` searches one the lookup cannot rate once by name and takes the rating only from the same place id. Shops count by their main Google listing, so cafes, restaurants and donut shops that sell bubble tea on the side are not counted. `python where.py "bubble tea"` then ranks the scan: People (residents, median age), Competition (shops per 10,000 residents, strong leaders) and Room to stand out (shops not open late, well-known shops rated below typical), as z-scores averaged within each group, equal weights by default (`rank.py`, with `web/lib/rank.ts` as its twin so the browser can rank again). Every share is shrunk before it is scored: pulled toward the share across all scanned shops with the weight of 5 shops, (count + 5 x overall) / (shops + 5). The table shows the raw share. A neighborhood with fewer than 8 shops is marked Thin. Stability says how often a neighborhood lands in the top 2 across 1,000 random weightings. The best fit is picked in code: the highest-ranked neighborhood with Fair or better evidence, never a Thin one. One Claude call writes a take per neighborhood, words why the best fit fits (naming any Thin neighborhood that ranks above it) and gives one honest limit, with every number a fact Python fills. A neighborhood with an incomplete count or fewer than three rated shops is shown and not ranked. `python tools/export_where.py` writes `samples/bubble-tea.where.json` and `schema/where.schema.json`. Income and licenses are context, never scored; no reviews are fetched.
- **One list per neighborhood.** `python block_scout.py --use-scan <scan.json> <run.json>` makes a report's area list the scan's list for that neighborhood, so both pages count the same shops; a shop the scan ruled out as another kind of place leaves the report's list. `python scan.py "bubble tea" --with-run <run.json>` adds any shop the report's own search listed to the scan.
- **Evidence and context.** Every fact is tagged evidence or context. Context is a total or a denominator (shops with posted hours, reviews counted): it frames a number and proves nothing by itself, so doubt about a hunch spreads only through the evidence it cites. A count of new business licenses is thin evidence about rivals: it is ZIP-level, includes coffee and juice bars, and a chain's new location may not get a license.
- **Like-for-like prices.** The typical price compares the same drink at a regular size. A small or large size, or a different drink, is still shown with a note and left out of the typical price. The suggested price is the typical one rounded to the nearest 25 cents (unless a price hunch holds); the typical price stays exact in the proof.
- **Rates that do not depend on the source mix.** A rate per 100 reviews counts reviews of 20 words or more, the ones that describe a visit. Google reviews are often a few words long, so the share of Google in a run would otherwise move every rate. The signals keep each rate by source and overall, before and after.
- **Balanced reviews.** Market numbers use each read shop's reviews from the last 12 months (24 when a shop has fewer than 15 text reviews in 12), and every read shop counts equally: a market share is the average of the per-shop shares, not the pooled count. The window and source mix are recorded per shop. Pooled totals are kept and labeled raw.
- **How sure.** Every market-level claim carries n, the number of shops agreeing, and a level: Strong (n >= 100 and 4+ shops agree), Fair (n >= 30 or 3 shops), Thin (less). Shares of a sample also carry a 90% Wilson range. A claim that counts every shop in the area (hours, ratings) is a count, not a sample: Strong, no range, with the caveat that hours and ratings are as listed on Google Maps.
- **Fluke odds.** For a read shop with reviews in the last 30 days, n ratings are drawn 10,000 times from its own rating history (fixed seed), like with like: a recent Google rating from the listing's rating summary (every Google rating the shop has) when we have it, a recent Yelp rating from its older Yelp reviews; p is the share of draws averaging at or below the recent average. Unusual dip (p < 0.05), Possible dip (p < 0.2), Steady otherwise; Quiet when nothing is recent. Shown as "a dip this deep happens about 1 time in N by chance (n reviews)", or "less than 1 time in 100" below p = 0.01. Several shops are tested at once, so a Possible dip somewhere is expected by chance: it stays on the rival's card, and only an Unusual dip raises an alert.
- **Groups.** The rating axis uses a shrunk rating: each shop's stars pulled toward the area average with the weight of 20 reviews.

## What costs stars

`stakes.py` estimates how many stars a complaint on each theme goes with, and `analyze.py` sets that against how many read shops draw repeat complaints. Together they replace the old opportunity score.

- **Review table.** One row per tagged review in the run (all of them, not only the recent window): stars, shop, source, date, and per theme a complained flag and a praised flag. What a complaint costs moves slowly, so older reviews help here. The table is never written to a run's signals or to a public sample.
- **Fit.** Stars regressed on the theme flags with shop fixed effects (each shop compared with itself) and a source term (Google and Yelp rate differently), ridge-regularized. A bootstrap of 1,000 resamples within shops (fixed seed) gives a 90% range. An effect is reported only with 10 or more reviews behind it; other themes say "not enough data".
- **Gap.** The share of read shops with repeat complaints on the theme, from the balanced window.
- **Groups.** Win here (a complaint goes with 0.5 stars or more, and the gap is 0.33 or more, which is 2 of 6 read shops), Must match (0.5 stars or more, smaller gap), Low stakes (the rest). The thresholds live in `settings.py`; the signals record how each theme's group would change if a threshold moved by 0.1.
- **Supply gap.** The late-night gap stays on its own: it is counted from posted hours, not from reviews.

These numbers show what goes together in reviews. They do not prove that fixing a theme adds stars.

## Busy hours, features and new arrivals

`python block_scout.py --enrich runs/block_scout/<run>.json` adds two collected stages to a saved run and re-scores it. This is the one command besides a full run that goes live; both stages are cached for 7 days and honor the offline guard.

- **Busy hours.** Google's popular times per shop, as hourly busyness by weekday, scaled to that shop's own weekly peak (0 to 100). The market strip is the average of the shops' curves, every shop weighted equally, with the number of shops behind each hour. The late check takes shops open past 10 PM and reads their busyness from 9 PM to close. All of it is relative to each shop's own peak, not visitor counts. As of Dec 2026 the Google Maps engine returns no popular times for these shops, so they come from the Google Search knowledge panel, used only when its place id is the shop's.
- **Features.** How many shops list Wi-Fi, dine-in, good for working on a laptop, college students in the crowd, late-night and delivery; study-friendly is Wi-Fi + dine-in + open past 10 PM. A feature Google does not list is unknown, not absent: when no listing carries these details (the case in Dec 2026), the counts are null and the report says so.
- **New arrivals.** Seattle's Active Business License dataset (`wnbq-64tb`), NAICS 722515 plus tea, boba or drink trade names under 722513, in the ZIP codes of the area's shops, started in the last 18 months. Each row is matched to the map by name and street number. Only the trade name, start date, street address and ZIP are requested and kept; phone, UBI, city account number and legal name are never requested, and rows with no trade name are dropped. A chain's new location may not get a new license.
- **Kept from a place lookup:** popular times (hour and score), hours, price, the rating summary, and the service, amenity, crowd, highlight and offering groups. Reviews, photos and phone numbers are dropped before anything is cached.

## Money check

`money.py` answers one question: how many drinks cover the costs? `money_check(inputs)` is pure, and `web/lib/money.ts` is its twin, so the screens can recompute when an owner changes a number. Both give the same results to the cent on the five input sets in `tests/fixtures/money_cases.json` (`python -m unittest tests.test_money`, or `npm run test:money` in `web/`).

- **Inputs.** Eleven numbers, each `{id, label, value, unit, source_url, editable, note}` and each saying where its default comes from: the drink price from the price tip; opening hours and days from the typical shop's posted hours; the hourly wage from Seattle's minimum wage (the calendar entry in `plays.py`); staff on a shift and extra late hours as labeled assumptions.
- **Researched defaults.** Ingredient-and-cup cost, card fees and payroll taxes get a default only when two independent sources agree: two different sites whose figures overlap. The default sits in the middle of the overlap, both sources are cited, and the range they give is shown. `tools/money_sources.py` is the search log (Tavily, capped at 10 credits).
- **Your numbers.** Rent and other fixed costs have no default. Without rent, the drinks-a-day figure is an "add your rent" state, never a guess.
- **Outputs.** What a drink leaves, staff cost a month, fixed costs a month, drinks a day to cover the costs, drinks that pay for one more late hour (staff x wage x (1 + payroll taxes) / what a drink leaves), and the same check at 50 cents less and 50 cents more. Money is rounded to the cent; drinks are rounded up to the next whole drink.
- **Evidence, not a forecast.** The late-hour figure sits next to the busy-hours late check and the count of reviews that mention opening hours or studying, under the line "This is the bar to clear, not a forecast." It never says how many drinks a shop will sell.

## Files

| File | Role |
|---|---|
| `legacy/` | The hackathon's Streamlit app, its screenshot and video tools (not maintained) |
| `api/` | The live API: FastAPI app, one worker process per run, key checks, fakes for tests |
| `web/` | The Next.js front end: renders `ReportView` and `WhereView`, computes only in `lib/money.ts` and `lib/rank.ts` |
| `budget.py`, `keys.py` | The live search plan and the run's keys (never read from the environment by the engine) |
| `block_scout.py` | Open engine: collect (competitors, profiles), Claude's analysis, hunches, strategy, moves and plain report, rival check, `--rescore`, `--reread`, `--replan`, `--rewrite-plain` |
| `analyze.py` | Pure Python: a saved run in, signals out (area edge, balanced shares, how sure, fluke odds). No network |
| `enrich.py` | Live lookups with the offline guard: place details and popular times (SerpApi), new business licenses (Seattle open data) |
| `extras.py` | Pure Python: busy hours, feature counts and new arrivals from those two stages |
| `stakes.py` | Pure Python: stars at stake per theme (review table, ridge fit with shop fixed effects, bootstrap range, groups) |
| `money.py` | Pure Python: the money check (inputs with their sources, break-even drinks, the late-hour bar). Twin: `web/lib/money.ts` |
| `area.py` | Pure Python: the neighborhood polygon, its buffer and centroid, from the City layer saved in `data/` |
| `scan.py` | Where to open, the data: map searches per neighborhood and rating lookups (SerpApi), licenses for their ZIP codes, with the offline guard. `python scan.py "bubble tea"` |
| `neighborhoods.py` | Pure Python: the scan list, matching it to the City layer, which shops count, one row of measures per neighborhood |
| `rank.py` | Pure Python: measures to z-scores, group scores, a ranking and its stability. Twin: `web/lib/rank.ts` |
| `where.py` | Where to open, the ranking: the where facts, Claude's takes and their validator. `python where.py "bubble tea"` |
| `whereview.py` | The where page's contract (`WhereView`) and its export checks; `tools/export_where.py` writes the sample and `schema/where.schema.json` |
| `facts.py` | Pure Python: the facts table, every number the report can state, by id, with how sure we are |
| `checks.py` | Pure Python: the check menu that tests a hunch against a saved run |
| `settings.py` | Every tunable number of the analysis: radius, review window, dip thresholds, stars-at-stake thresholds |
| `reviews.py` | Google + Yelp universe, reviews, stats, Claude review tagging |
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
| `tools/export_static.py` | A plain static copy of the built site, for the Hugging Face showcase |
| `tools/make_demo_gif.py` | The README's GIF and screenshots, from the samples |
| `tools/make_hero.py` | The hero image (`docs/brand/hero.png`), also the site's Open Graph image |
| `tools/make_demo.py` | The narrated demo video, from `tools/demo_script.yaml` and the samples (`videos/`, not committed) |
| `tests/` | Offline-guard, sample-safety, report-contract, analyze, stakes, extras and scan tests (standard library `unittest`), with saved fixtures in `tests/fixtures/` |
| `web/` | Next.js front end: renders the `ReportView`; see `web/README.md` |
| `PRODUCT.md` | Who the product is for, its voice, the copy rules and the screens |
| `design-system/block-scout/` | The two candidate design directions and their tokens |

`cache/` and `runs/` stay out of git because they hold copied review text. `samples/` is public.

## Offline mode

`BLOCKSCOUT_OFFLINE=1` stops every engine call to SerpApi, Tavily and Anthropic: the call raises `OfflineError` instead of leaving the machine. Cached responses and saved runs still load. When the run under way has no key at all the guard is on by default, so a fresh clone cannot call out; `BLOCKSCOUT_OFFLINE=0` turns it off. Even then, a service whose key the run was not given is never called.

## Public sample

`samples/bubble-tea-university-district.json` is a snapshot of one real run, made safe to publish:

```powershell
python tools/make_sample.py            # newest run in runs/block_scout/ -> samples/
python -m unittest discover -s tests   # offline guard + sample safety
```

- **Kept:** aggregates, scores, prices, hours, coordinates, themes, counts, source links (title and URL), the facts table, the tested hunches, Claude's analysis, strategy, moves and plain report, and the estimated cost per run.
- **Review text:** at most 3 excerpts per rival and 1 per insight, each at most 25 words, with its source (Google or Yelp) and month. No reviewer names, no review IDs. Excerpts about a person, staff conduct or hygiene are never picked.
- **Dropped:** raw reviews, per-review tags, raw Tavily page text, rival-check news, internal IDs and API metadata.

## The report contract

`viewmodel.build_report_view(run)` turns a run into a `ReportView`: the verdict, three reasons, the recipe, what to watch out for, a price tip, the rivals, what customers say, this week, and the proof behind each claim. The front end renders this object and nothing else; `schema/report.schema.json` is its JSON Schema.

```powershell
python tools/export_report.py          # samples/*.report.json + schema/report.schema.json, and prints the report
```

- **Plain words.** Marketing terms (4P, ERRC, KPI and the like) appear only under `for_marketers`. Sentences stay under 20 words, and headline numbers come with a comparison ("only 3 of 19 shops").
- **Proof.** Every claim carries its counts and source links, how sure we are (Strong, Fair or Thin), a 90% range on shares, and an excerpt when the sample holds one. The report never contains an excerpt that is not in the sample.
- **Fairness.** Each shop shows what people love before what they complain about. Alerts and complaint lists never mention people, staff or hygiene.
- **Words and facts are separate.** Counts, prices and excerpts always come from the run. The wording comes from the run's `plain` stage, which Claude writes and Python checks, or from Python templates when a run has none. Plain copy never types a number: it names a fact ("only {late_weeknight} of {hours_shops} shops") and `viewmodel.slots()` fills it from the facts table. The export fails on any typed digit, on anything about people, staff or hygiene in a rival's lines (advice about the new shop's own staffing is fine), on a rival named in customer-facing copy, on a Thin fact outside a hedged watch-out, and on a group label for a theme whose group hinges on a threshold. `prompts/plain_style_example.json` is the hand-written copy from an earlier sample, kept as the style example the writer is shown.
- **A verdict in clauses.** The verdict is a list of at most three clauses, each with the facts it rests on and a stance: commit or test. A clause that leans on a hunch that did not hold, on a stars-at-stake range that reaches zero, or on a group that hinges on its threshold must be a test and read as a trial. Each reason makes one claim (its number and its proof share a topic) and supports a clause, and no watch-out may doubt what the verdict commits to. At least one clause is specific to this area (it rests on a local fact, such as how few shops open late). A habit that would work anywhere, such as answering every review, is never a clause: it leads the recipe. Claude's own idea names a fact from the hunch it rests on.
- **Price and Claude's idea.** The price follows the price hunch: unless it holds, the price is the typical one for the same size, and the money check uses it. When no hunch holds, Claude's own play is a time-boxed test of the most promising mixed hunch, with a keep-or-stop rule measured against the money check.
- **Hunches and cost.** The report lists each tested hunch with its ruling and the facts behind it, and "Estimated cost per run at API prices, not counting thinking": tokens per step priced at list prices (Opus 5.5 $4 and $20, Sonnet 5.5 $2 and $10 per million input and output tokens). It is an estimate of what one clean run costs (each step asked once, for the shops that were read), not money spent. Thinking is billed as output and is not counted, so a real run costs more; where token counts were not reported they are estimated from the length of the text.

Every sample carries a `snapshot_date` and the note "Based on public reviews. A snapshot, not an endorsement or criticism." The tool refuses to write a file that fails the safety checks, and the tests fail on raw review arrays, reviewer names, emails, or anything that looks like an API key or token.

