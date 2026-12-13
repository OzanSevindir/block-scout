# Block Scout (Claude x Tavily Build Day, Seattle, Main Street track)
Local market intelligence for Seattle small businesses. Two modes:
- Open: "open {concept} in {area}" gives competitors, rival profiles with pros/cons from real reviews (verbatim quotes with dates), customers, a pain-point matrix, gaps, and a verdict (go / go with a twist / no-go).
- Operate: weekly brief for a running shop: rival review pulse (new reviews since last check, rough-patch flags) and 3 moves with ready-to-post promo copy.
Demo input: "bubble tea" in "University District".
Judges score: local impact, does it work, real use of Claude AND Tavily, demo clarity. Feature freeze 12:15 PT.

## Stack
Python + Streamlit on Windows (PowerShell). llm.py = Claude client. tavily_tools.py = Tavily. Google reviews via SerpApi (requests, key SERPAPI_API_KEY). No new dependencies.
Models: claude-sonnet-5-5 (low effort) for extraction; claude-opus-5-5 for verdict and moves.

## Rules
- Deterministic pipelines, parallel I/O with ThreadPoolExecutor, structured JSON outputs (pattern: _json_call in llm.py).
- Never invent businesses, ratings, prices or quotes. Null when unknown. Keep source URLs. Quotes verbatim.
- Cache every external call in cache/ for 24 h. Save every run to runs/. Demo mode renders saved runs with no API calls.
- Tag every stage with its source: Tavily List / Entity / Search / Monitor / Research, Google reviews (SerpApi), or Claude.
- Work in small steps. After each step: run it, show the output, commit, then STOP and wait for the next instruction.
- Never print API keys.

## Portfolio rebuild (branch `redesign`)
The hackathon submission is tagged `hackathon-submission` (ffe8c09). The rebuild happens on `redesign`.
- Layout: the Python engine stays at the repo root. Planned folders: `web/` (Next.js front end), `api/` (FastAPI for live runs), `schema/`, `samples/` (public, committed), `legacy/` (the Streamlit app moves there at the end).
- Offline guard (`offline.py`): `BLOCKSCOUT_OFFLINE=1`, on by default when no keys are configured. Every engine call to SerpApi, Tavily or Anthropic must go through `offline.guard(...)` and raise `OfflineError`; never catch it and carry on.
- Collect and analyze: `block_scout.collect` is the only half that calls out. `analyze.analyze(run)` is pure (standard library, no network, no Claude) and returns the signals stage; keep it that way. `python block_scout.py --rescore <run.json>` recomputes signals and plays from a saved run, keeps Claude's stages as they are and flags them `stale`.
- Fair evidence (all in `analyze.py`): area edge `AREA_RADIUS_MI` (default 1.0) with `also_nearby`; market numbers from each shop's last 12 months (24 if under 15 text reviews), every read shop weighted equally, pooled totals kept under `raw`; every claim in `signals.claims` has n, shops_agreeing and a level (Strong / Fair / Thin) plus a 90% Wilson range for shares; rival status is fluke odds (Unusual dip / Possible dip / Steady / Quiet); groups use the shrunk rating.
- Stars at stake (`stakes.py`, pure): stars regressed on per-theme complained and praised flags from all tagged reviews, with shop fixed effects and a source term, ridge-regularized, 1,000 bootstrap resamples for a 90% range; a theme needs 10 mentions. Groups (Fix first / Must match / Low stakes) replace the opportunity score in signals and `plays.py`; the late-night gap is a separate supply gap from hours. Thresholds and every other tunable live in `settings.py`. The review-level table never goes into signals or samples. Wording says "goes with", never "causes".
- Places and licenses (`enrich.py` collects, `extras.py` is pure): `python block_scout.py --enrich <run.json>` adds the `places` stage (SerpApi: Google Search knowledge panel for popular times, Google Maps place details for the rating summary; 7-day cache; at most 22 shops per run) and the `licenses` stage (Seattle open data `wnbq-64tb`, no key, 7-day cache), then re-scores. Never keep user_reviews, photos or phone numbers from a place lookup; never request or output business_phone, ubi, city_account_number or business_legal_name, and drop license rows with no trade_name. Busy hours are always labeled "relative to each shop's own peak, not visitor counts". A feature Google does not list is unknown (null), never zero. Seattle open data calls go through `offline.guard` too. The raw stages stay out of public samples.
- Money check (`money.py`, pure; twin `web/lib/money.ts`): `money_check(inputs)` gives what a drink leaves, monthly staff and fixed costs, drinks a day to cover them, and the drinks that pay for one more late hour. Change both files together, same order of operations and same rounding (`cents`, `whole_up`); `tests/test_money.py` and `npm run test:money` compare them on `tests/fixtures/money_cases.json`. A researched default (`money.RESEARCHED`) needs two independent sources that agree, both cited with their range; rent and other fixed costs never get a default, and without rent the daily figure is the `add_rent` state, not a number. It is a bar to clear, never a forecast: no line may say how many drinks a shop will sell. `tools/money_sources.py` is the Tavily search log (at most 10 credits).
- Fluke odds compare like with like: recent Google ratings against the Google rating summary (else older fetched Google reviews), recent Yelp against older Yelp.
- Claims that count every shop in the area are Strong with no range and a "as listed on Google Maps" caveat. Only an Unusual dip raises a This-week alert.
- Public samples: `tools/make_sample.py` writes `samples/{name}.json`; `tools/export_report.py` writes `samples/{name}.report.json`; `samples/{name}.plain.json` is hand-written copy (words only, no quotes of its own, and no typed digits: every number is a `{slot}` that `viewmodel.slots()` fills from the run; `viewmodel.plain_digit_problems` fails the export otherwise). Fields are copied by allowlist; `tools/sample_safety.py` and `tests/test_sample_safety.py` must pass before a sample is committed. `runs/` and `cache/` stay ignored.
- Report contract: `viewmodel.build_report_view(run)` returns the pydantic `ReportView`; the UI renders only that. `schema/report.schema.json` is generated from it, never edited by hand. After changing `viewmodel.py` or the plain copy, run `python tools/export_report.py` and commit the outputs.
- Copy rules (enforced by `viewmodel.copy_problems`): no jargon outside `for_marketers` (4P, ERRC, KPI, quadrant, segment, wildcard, playbook, opportunity score, deep set, log scale); sentences under 20 words; every number has a reference point; neutral wording about real businesses; love before complaints; alerts never mention people, staff or hygiene; only excerpts already in the sample.
- Web (`web/`): Next.js 16 App Router, TypeScript, Tailwind 4, shadcn/ui, lucide-react. Read `web/AGENTS.md` first: this Next.js differs from older versions, and its guides are in `web/node_modules/next/dist/docs/`. `web/lib/report.ts` and `web/public/samples/` are generated by `npm run sync:report`; never edit them. Check with `npx tsc --noEmit`, `npm run lint` and `npm run build`.
- Design context: `PRODUCT.md` (users, voice, copy rules, screens) and `design-system/block-scout/` (Direction A in `MASTER.md`, Direction B in `direction-b.md`). `/design-directions` compares them; `docs/design/r2/COMPARISON.md` holds the write-up. No direction is chosen until the owner picks one.
- Tests: `python -m unittest discover -s tests` (standard library, no network).

## Product spec (locked)
Demo persona: someone opening a boba shop (Open), then the same owner watching rivals after opening (Operate). The engine works for any concept and neighborhood.
Open report sections, titled as questions:
1. Who am I up against? Rival table, rating x review-volume quadrant (Leaders, Hidden gems, Vulnerable incumbents, Strugglers), price ladder, map, rival profiles.
2. What do customers love and hate here? Pain matrix (themes x rivals) with counts and verbatim quotes; market-wide pain points vs table stakes.
3. Where's the gap? Opportunity cards: gap, evidence with counts, the play. Covers menu, hours, price and owner-reply gaps.
4. Who are the customers? Segments, what they want, when they come.
5. Should I open, and how? Verdict, positioning, price point, 3-5 win plays, risks.
Operate sections: What changed since last check? Who's slipping or rising? What should I do this week? (3 moves with promo copy and an in-store sign.)
Wording: real business names with neutral, evidence-based language ("customers mention long waits"). Never disparage. Customer-facing copy never names a rival.
Data sources: Google Maps + Google reviews (SerpApi), Yelp reviews if time (SerpApi), Tavily (menus/prices, press, openings, news, customers), King County food inspections (open data).
