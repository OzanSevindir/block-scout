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
- Deterministic pipelines, parallel I/O with ThreadPoolExecutor, structured JSON outputs (pattern: _json_call in receipts.py).
- Never invent businesses, ratings, prices or quotes. Null when unknown. Keep source URLs. Quotes verbatim.
- Cache every external call in cache/ for 24 h. Save every run to runs/. Demo mode renders saved runs with no API calls.
- Tag every stage with its source: Tavily List / Entity / Search / Monitor / Research, Google reviews (SerpApi), or Claude.
- Work in small steps. After each step: run it, show the output, commit, then STOP and wait for the next instruction.
- Never print API keys.
