"""Safety checks for public sample files (samples/*.json). Standard library only, no network.

problems(doc) returns a list of human-readable problems; an empty list means the file is safe to publish.
It looks for raw review arrays, reviewer names, emails, internal IDs, API metadata and anything that
looks like an API key or token, and it enforces the excerpt policy: at most 3 review excerpts per rival,
at most 1 per insight, at most 25 words each, each with a source (Google or Yelp) and a month.

review_leaks(doc, run) is the stronger check for when the original run is on disk: no 8-word run of raw
review text may appear anywhere in the sample outside an excerpt.

Used by tools/make_sample.py (which refuses to write an unsafe file) and tests/test_sample_safety.py.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from urllib.parse import parse_qsl, urlsplit

NOTE = "Based on public reviews. A snapshot, not an endorsement or criticism."
WHERE_NOTE = "Based on public listings and ratings. A snapshot, not an endorsement or criticism."      # a "where to open" view
MAX_EXCERPT_WORDS = 25
MAX_EXCERPTS_PER_RIVAL = 3
MAX_STRING_CHARS = 800
ELLIPSIS = "…"
EXCERPT_SOURCES = {"Google", "Yelp"}
EXCERPT_KEYS = {"rival", "text", "source", "month", "sentiment", "theme"}
SHINGLE_WORDS = 8

# Keys that only exist on raw material: review bodies, scraped page text, rival-check news.
RAW_KEYS = {"reviews", "review_tags", "review_ids", "snippet", "content", "raw_content", "quote", "quotes",
            "evidence_quotes", "news", "news_urls", "personal", "personal_news", "last_result", "body", "comment"}
# Keys that carry a reviewer's identity.
NAME_KEYS = {"user", "username", "user_name", "user_id", "user_link", "author", "author_name", "author_url",
             "reviewer", "reviewer_name", "contributor", "contributor_id", "profile", "profile_url", "avatar",
             "thumbnail", "display_name"}
# Keys that are API or run bookkeeping.
META_KEYS = {"usage", "timings", "started_at", "api_key", "search_metadata", "search_parameters", "request_id",
             "credits", "plan_searches_left", "this_hour_searches", "input_tokens", "output_tokens",
             "response_time", "errors", "search_error", "serpapi", "tavily"}
ALLOWED_ID_KEYS = {"id", "play_id", "opportunity_id", "hunch_id", "fact_ids"}
# The cost receipt is public on purpose: "estimated cost per run at API prices". Its token counts are estimates of
# what a run would use, not an account's usage, and are allowed only inside the receipt.
RECEIPT_PATH = re.compile(r"\.(cost_receipt|cost)(\.|\[|$)")
RECEIPT_FIELDS = {"input_tokens", "output_tokens"}
SENSITIVE_PARAMS = re.compile(r"key|token|secret|passw|auth|signature|session|credential|^sig$", re.I)

# Public dataset pages whose address holds a long hex item id. Listed one by one, whole URL: nothing else with a
# 32-character hex run may pass.
PUBLIC_DATASET_PAGES = {
    "https://data-seattlecitygis.opendata.arcgis.com/datasets/67cfe2dd8f0b475891b8feba89037303",   # Seattle neighborhoods layer
}
HEX_TOKEN = "hex token (32+)"
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
SECRET_PATTERNS = [(name, re.compile(rx)) for name, rx in [
    ("Anthropic-style key", r"sk-ant-[A-Za-z0-9_-]{8,}"),
    ("sk- key", r"\bsk-[A-Za-z0-9_-]{20,}"),
    ("Tavily-style key", r"\btvly-[A-Za-z0-9_-]{8,}"),
    ("Google API key", r"\bAIza[A-Za-z0-9_-]{30,}"),
    ("GitHub token", r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    ("Slack token", r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    ("AWS access key", r"\bAKIA[A-Z0-9]{16}\b"),
    ("JWT", r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}"),
    ("private key block", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("bearer token", r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{20,}"),
    ("key assignment", r"(?i)\b(?:api[_-]?key|access[_-]?token|secret|password|authorization)\s*[=:]\s*\S{6,}"),
    ("hex token (32+)", r"(?<![0-9A-Za-z])[0-9a-fA-F]{32,}(?![0-9A-Za-z])"),
    ("UUID", r"(?i)\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"),
    ("Google place ID", r"\bChIJ[A-Za-z0-9_-]{16,}"),
    ("Google data ID", r"\b0x[0-9a-f]{10,}:0x[0-9a-f]{10,}"),
]]
ALNUM_RUN = re.compile(r"[A-Za-z0-9]{24,}")
KEY_ENV_VARS = ("ANTHROPIC_API_KEY", "CLAUDE_API", "TAVILY_API_KEY", "Tavily_API", "SERPAPI_API_KEY")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def norm(text: str | None) -> str:
    """Lowercase words only: the form used to compare review text."""
    t = unicodedata.normalize("NFKC", text or "").lower()
    return " ".join(re.sub(r"[^\w]+", " ", t.replace("_", " ")).split())


def word_count(text: str) -> int:
    return len(text.replace(ELLIPSIS, " ").split())


def is_excerpt(x) -> bool:
    return isinstance(x, dict) and "text" in x and "month" in x


def _opaque(s: str) -> str | None:
    """A long unbroken letter+digit run reads as a token or an ID, not as words."""
    for m in ALNUM_RUN.finditer(s):
        run = m.group()
        if len(run) >= 32 or (re.search(r"\d", run) and re.search(r"[A-Za-z]", run)):
            return f"{run[:6]}... ({len(run)} chars)"
    return None


def _configured_keys() -> list[str]:
    """Key values from the environment and .env, used only for an exact-match check. Never printed."""
    vals = {(os.getenv(v) or "").strip() for v in KEY_ENV_VARS}
    try:
        with open(os.path.join(ROOT, ".env"), encoding="utf-8") as f:
            for line in f:
                name, sep, val = line.partition("=")
                if sep and name.strip() in KEY_ENV_VARS:
                    vals.add(val.strip().strip("'\""))
    except OSError:
        pass
    return [v for v in vals if len(v) >= 8]


def _check_string(s: str, where: str, out: list[str]) -> None:
    if len(s) > MAX_STRING_CHARS:
        out.append(f"{where}: {len(s)}-character string (raw page or review text?)")
    if EMAIL.search(s):
        out.append(f"{where}: email address")
    for name, rx in SECRET_PATTERNS:
        if name == HEX_TOKEN and s in PUBLIC_DATASET_PAGES:
            continue             # a named public dataset page: its id is an address, not a secret
        if rx.search(s):
            out.append(f"{where}: looks like a key or token ({name})")
    is_url = s.startswith(("http://", "https://"))
    if is_url:
        parts = urlsplit(s)
        for k, v in parse_qsl(parts.query, keep_blank_values=True):
            if SENSITIVE_PARAMS.search(k):
                out.append(f"{where}: URL parameter '{k}' may carry a credential")
            if _opaque(v):
                out.append(f"{where}: URL parameter '{k}' holds an opaque token")
        if parts.username or parts.password:
            out.append(f"{where}: URL with embedded credentials")
    elif (hit := _opaque(s)):
        out.append(f"{where}: looks like a key, token or internal ID ({hit})")


def url_problems(url: str) -> list[str]:
    """Why a link may not be published as it is (an opaque token, a credential, a key-like id). Empty = fine."""
    out: list[str] = []
    _check_string(url, "url", out)
    return out


def _check_excerpt(x: dict, where: str, out: list[str]) -> None:
    extra = set(x) - EXCERPT_KEYS
    if extra:
        out.append(f"{where}: excerpt has extra fields {sorted(extra)}")
    text = x.get("text")
    if not isinstance(text, str) or not text.strip():
        out.append(f"{where}: excerpt without text")
    elif word_count(text) > MAX_EXCERPT_WORDS:
        out.append(f"{where}: excerpt has {word_count(text)} words (max {MAX_EXCERPT_WORDS})")
    if x.get("source") not in EXCERPT_SOURCES:
        out.append(f"{where}: excerpt source must be Google or Yelp")
    if not re.fullmatch(r"\d{4}-\d{2}", str(x.get("month") or "")):
        out.append(f"{where}: excerpt month must be YYYY-MM")


def _looks_like_review(x) -> bool:
    return isinstance(x, dict) and "rating" in x and any(
        k in x for k in ("text", "snippet", "body", "comment", "review", "content"))


def problems(doc) -> list[str]:
    """Every reason this document is not safe to publish. Empty list = safe."""
    out: list[str] = []
    if not isinstance(doc, dict):
        return ["top level is not an object"]
    # three kinds of file live in samples/: the sample (has stages), the report built from it (has proof),
    # and hand-written plain copy (neither: words only, so no header and no excerpts)
    note = NOTE
    if "neighborhoods" in doc and "weights_default" in doc:          # a "where to open" view: listings and ratings, no reviews
        header, note = doc, WHERE_NOTE
        date_key, note_key = "as_of", "note"
    elif "stages" in doc or "proof" not in doc and "about" not in doc:
        header = doc
        date_key, note_key = "snapshot_date", "note"
    elif "proof" in doc:
        header = doc["proof"] if isinstance(doc["proof"], dict) else {}
        date_key, note_key = "snapshot_date", "disclaimer"
    else:
        header = None
    if header is not None:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(header.get(date_key) or "")):
            out.append(f"{date_key} missing or not YYYY-MM-DD")
        if header.get(note_key) != note:
            out.append("note missing or changed")

    per_rival: dict[str, set[str]] = {}

    def walk(x, where: str, rival: str | None) -> None:
        if isinstance(x, dict):
            if header is None and is_excerpt(x):
                out.append(f"{where}: plain copy must not carry review excerpts")
            if is_excerpt(x):
                _check_excerpt(x, where, out)
                owner = x.get("rival") or rival
                if not owner:
                    out.append(f"{where}: excerpt is not tied to a rival")
                else:
                    per_rival.setdefault(owner, set()).add(norm(x.get("text")))
            elif x.get("kind") == "quote":
                out.append(f"{where}: quote outside an excerpt")
            for k, v in x.items():
                kl, here = str(k).lower(), f"{where}.{k}"
                if kl in RAW_KEYS and v is not None and not (isinstance(v, (int, float)) and not isinstance(v, bool)):
                    out.append(f"{here}: raw-material field")     # a plain count ("reviews": 1201) or an unknown one (null) is not raw material
                if kl in NAME_KEYS:
                    out.append(f"{here}: reviewer identity field")
                if kl in META_KEYS and not (kl in RECEIPT_FIELDS and RECEIPT_PATH.search(where)):
                    out.append(f"{here}: API or run metadata field")
                if re.search(r"_ids?$", kl) and kl not in ALLOWED_ID_KEYS:
                    out.append(f"{here}: internal ID field")
                _check_string(str(k), f"{here} (key)", out)
                if kl == "excerpt" and v is not None and not is_excerpt(v):
                    out.append(f"{here}: must be one excerpt or null")
                if kl == "excerpts" and (not isinstance(v, list) or len(v) > MAX_EXCERPTS_PER_RIVAL):
                    out.append(f"{here}: more than {MAX_EXCERPTS_PER_RIVAL} excerpts")
                walk(v, here, rival)
        elif isinstance(x, list):
            if sum(_looks_like_review(i) for i in x):
                out.append(f"{where}: raw review array")
            if sum(is_excerpt(i) for i in x) > MAX_EXCERPTS_PER_RIVAL:
                out.append(f"{where}: array of more than {MAX_EXCERPTS_PER_RIVAL} review excerpts")
            for i, v in enumerate(x):
                walk(v, f"{where}[{i}]", rival)
        elif isinstance(x, str):
            _check_string(x, where, out)

    stages = doc.get("stages") if isinstance(doc.get("stages"), dict) else {}
    profiles = (stages.get("profiles") or {}).get("data") if isinstance(stages.get("profiles"), dict) else None
    for k, v in doc.items():
        if k != "stages":
            walk({k: v}, "$", None)
    for name, stage in stages.items():
        if name == "profiles" and isinstance(profiles, list):
            walk({k: v for k, v in stage.items() if k != "data"}, "$.stages.profiles", None)
            for i, p in enumerate(profiles):
                owner = ((p or {}).get("place") or {}).get("name") if isinstance(p, dict) else None
                walk(p, f"$.stages.profiles.data[{i}]", owner)
        else:
            walk(stage, f"$.stages.{name}", None)

    for owner, texts in per_rival.items():
        if len(texts) > MAX_EXCERPTS_PER_RIVAL:
            out.append(f"{owner}: {len(texts)} distinct review excerpts (max {MAX_EXCERPTS_PER_RIVAL})")

    blob = json.dumps(doc, ensure_ascii=False)
    if any(k in blob for k in _configured_keys()):
        out.append("contains the value of a configured API key")
    return out


def _strings(x):
    """Every string outside excerpt text."""
    if isinstance(x, dict):
        ex = is_excerpt(x)
        for k, v in x.items():
            if not (ex and k == "text"):
                yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)
    elif isinstance(x, str):
        yield x


def raw_reviews(run: dict) -> list[str]:
    profs = ((run.get("stages") or {}).get("profiles") or {}).get("data") or []
    return [r["snippet"] for p in profs for r in p.get("reviews") or [] if r.get("snippet")]


def shingles(text: str, n: int = SHINGLE_WORDS) -> set[str]:
    w = norm(text).split()
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def review_leaks(doc, run: dict) -> list[str]:
    """Strings in the sample (outside excerpts) that repeat 8+ consecutive words of a raw review."""
    corpus: set[str] = set()
    for snippet in raw_reviews(run):
        corpus |= shingles(snippet)
    leaks = []
    for s in _strings(doc):
        hit = next(iter(shingles(s) & corpus), None)
        if hit:
            leaks.append(f"review text outside an excerpt: '...{hit}...'")
    return leaks
