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
- Public samples: `tools/make_sample.py` writes `samples/{name}.json`; `tools/export_report.py` writes `samples/{name}.report.json`; `samples/{name}.plain.json` is hand-written copy (words only, no numbers or quotes of its own). Fields are copied by allowlist; `tools/sample_safety.py` and `tests/test_sample_safety.py` must pass before a sample is committed. `runs/` and `cache/` stay ignored.
- Report contract: `viewmodel.build_report_view(run)` returns the pydantic `ReportView`; the UI renders only that. `schema/report.schema.json` is generated from it, never edited by hand. After changing `viewmodel.py` or the plain copy, run `python tools/export_report.py` and commit the outputs.
- Copy rules (enforced by `viewmodel.copy_problems`): no jargon outside `for_marketers` (4P, ERRC, KPI, quadrant, segment, wildcard, playbook, opportunity score, deep set, log scale); sentences under 20 words; every number has a reference point; neutral wording about real businesses; love before complaints; alerts never mention people, staff or hygiene; only excerpts already in the sample.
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
