"""Turn the latest saved run into a public sample: samples/{concept}-{area}.json.

Reads runs/block_scout/ (ignored by git), writes samples/ (committed). Standard library only: it never
imports the engine, so it cannot call SerpApi, Tavily or Anthropic.

Kept: aggregates, scores, prices, hours, coordinates, themes, counts, source links (title, url) and
Claude's analysis, strategy and moves.
Review text: at most 3 excerpts per rival and 1 per insight, trimmed to 25 words, each with its source
(Google or Yelp) and month. Excerpts about a person, staff conduct or hygiene are never picked, and neither
are wishes for a shop somewhere else (they say nothing about this area).
Sentences in Claude's text that repeat a review are removed; the insight keeps one structured excerpt.
Dropped: raw reviews, per-review tags, raw Tavily page text, rival-check news (runs/watch/), internal
IDs and API metadata. The places and licenses stages stay out too; the sample carries what the signals made of
them (busy hours, feature counts, new arrivals by trade name, start date and address). Fields are copied by allowlist, so a new engine field stays out until it is added here.

Usage: python tools/make_sample.py [--run PATH] [--snapshot-date YYYY-MM-DD] [--check]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
import unicodedata
from collections import Counter
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sample_safety as safety  # noqa: E402
from sample_safety import norm  # noqa: E402

ROOT = safety.ROOT
RUNS_DIR = os.path.join(ROOT, "runs", "block_scout")
SAMPLES_DIR = os.path.join(ROOT, "samples")
MIN_QUOTE_WORDS = 3          # a quoted run of 3+ words found in a review is review text; 2 words is a phrase
MIN_EXCERPT_WORDS = 6        # an untagged fragment shorter than this is removed but never shown as an excerpt
FUZZY_WORDS = 6              # a quoted span sharing 6 consecutive words with a review is review text
MAX_CONS = 2                 # of a rival's 3 excerpts, at most 2 complaints
TRACKING_PARAMS = re.compile(
    r"^(utm_.*|fbclid|gclid|gbraid|wbraid|msclkid|igsh|igshid|src|ref|referrer|pickup|srsltid|hrid|osq|"
    r"mc_cid|mc_eid|si|share|share_id|campaign.*)$", re.I)
# Excerpts that single out a person, or allege a health problem, are not published.
ABOUT_A_PERSON = re.compile(
    r"\b(guys?|girls?|lady|ladies|man|men|woman|women|boys?|gentleman|he|she|him|his|her|hers|himself|herself|"
    r"employees?|workers?|cashiers?|baristas?|owners?|managers?|servers?|rude|racist)\b", re.I)
HEALTH_CLAIM = re.compile(
    r"\b(sick|ill|poison\w*|vomit\w*|diarrh\w*|hair|bugs?|roach\w*|mou?ld\w*|rats?|fly|flies|dirty|filthy|"
    r"unsanitary|sanitary|health department|allerg\w*)\b", re.I)
CONTACT = re.compile(r"@\w|https?://|www\.|\d{3}[\s.-]\d{3}[\s.-]\d{4}")
# A wish for a shop somewhere else is about another neighborhood, not about this market.
ASKS_FOR_A_LOCATION = re.compile(r"\b(locations?|branch(?:es)?|franchises?|another (?:shop|store|one)|closer to)\b", re.I)
SENSITIVE_THEMES = {"staff/service", "cleanliness"}      # never shown as an excerpt, praise or complaint: market-level only
ABOUT_SERVICE = re.compile(r"\b(service|served?|servers?)\b", re.I)
MASK = ""
OPENERS, CLOSERS = "'\"‘“", "'\"’”"

report = Counter()
dropped_fields = Counter()


# ---------- small helpers ----------

def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def clean_url(u):
    """Drop tracking parameters and fragments; keep parameters the page needs (e.g. a search query)."""
    if not isinstance(u, str) or not u.startswith(("http://", "https://")):
        return u
    p = urlsplit(u)
    keep = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not TRACKING_PARAMS.match(k)]
    if p.query and len(keep) != len(parse_qsl(p.query, keep_blank_values=True)):
        report["tracking parameters stripped from URLs"] += 1
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(keep), ""))


def trim(text: str) -> str:
    words = text.split()
    if len(words) <= safety.MAX_EXCERPT_WORDS:
        return text.strip()
    report["excerpts trimmed to 25 words"] += 1
    return " ".join(words[:safety.MAX_EXCERPT_WORDS]).rstrip(",;:") + safety.ELLIPSIS


def month(iso: str | None) -> str | None:
    return iso[:7] if isinstance(iso, str) and re.match(r"\d{4}-\d{2}", iso) else None


def source_label(s: str | None) -> str | None:
    return {"google": "Google", "yelp": "Yelp"}.get((s or "").lower())


def pick(d: dict, keys: list[str], where: str) -> dict:
    """Allowlist copy of plain values; anything else in d is counted as dropped."""
    for k in d:
        if k not in keys:
            dropped_fields[f"{where}.{k}"] += 1
    return {k: plain(d[k], f"{where}.{k}") for k in keys if k in d}


def link(x: dict) -> dict:
    return {"title": x.get("title"), "url": clean_url(x.get("url"))}


def links(xs, extra: tuple[str, ...] = ()) -> list[dict]:
    """Source links as (title, url), de-duplicated by URL."""
    out, seen = [], set()
    for x in xs or []:
        item = link(x)
        if not item["url"] or item["url"] in seen:
            continue
        if safety.url_problems(item["url"]):          # a link that still carries a token after cleaning is left out
            report["source links left out (the URL carries an opaque token or id)"] += 1
            continue
        seen.add(item["url"])
        for k in extra:
            if k in x:
                item[k] = plain(x[k], k)
        out.append(item)
    report["source links kept (title, url)"] += len(out)
    return out


# ---------- review text: find it, attribute it, ration it ----------

class Rival:
    def __init__(self, profile: dict):
        self.name = profile["place"]["name"]
        self.words = norm(self.name).split()
        self.reviews = [{"norm": norm(r["snippet"]), "source": r.get("source"), "iso_date": r.get("iso_date")}
                        for r in profile.get("reviews") or [] if r.get("snippet")]
        self.shingles = set()
        for r in profile.get("reviews") or []:
            self.shingles |= safety.shingles(r.get("snippet") or "", FUZZY_WORDS)
        self.tagged: dict[str, dict] = {}   # norm text -> candidate excerpt
        self.weight = Counter()
        self.chosen: dict[str, dict] = {}
        an = profile.get("analysis") or {}
        for tag in an.get("review_tags") or []:
            for key, q in (tag.get("quotes") or {}).items():
                kind, _, theme = key.partition(":")
                self.add(q, {"pos": "pro", "neg": "con"}.get(kind, "wish"), theme or None,
                         tag.get("source"), tag.get("iso_date"))
        for sentiment, rows in (("pro", an.get("pros")), ("con", an.get("cons")), ("wish", an.get("wishes"))):
            for rank, row in enumerate(sorted(rows or [], key=lambda r: -(r.get("count") or 0))):
                c = self.add(row.get("quote"), sentiment, row.get("theme"), row.get("source"), row.get("iso_date"))
                if c and sentiment != "wish":
                    self.weight[c["key"]] += max(30 - 5 * rank, 1)   # a shop's most-mentioned themes first

    def add(self, text, sentiment, theme, source, iso_date) -> dict | None:
        key = norm(text)
        if not key or not source_label(source) or not month(iso_date):
            return None
        return self.tagged.setdefault(key, {"key": key, "text": text.strip(), "sentiment": sentiment,
                                            "theme": theme, "source": source, "iso_date": iso_date})

    def has_verbatim(self, key: str) -> bool:
        return any(key in r["norm"] for r in self.reviews)

    def candidate(self, text: str) -> dict | None:
        """The tagged quote this text is (part of), else the text itself if it is verbatim review text."""
        key = norm(text)
        if key in self.tagged:
            return self.tagged[key]
        near = [c for k, c in self.tagged.items() if key in k or k in key]
        if near:
            return max(near, key=lambda c: len(c["key"]))
        rev = next((r for r in self.reviews if key in r["norm"]), None)
        if rev and len(key.split()) >= MIN_EXCERPT_WORDS:
            return self.add(text.strip(" .,;:"), "con", None, rev["source"], rev["iso_date"])  # unknown tone: ration as a complaint
        return None

    def named_at(self, before: str) -> int:
        """Position of this rival's latest mention in the text before a quote, or -1."""
        b = norm(before)
        for n in (len(self.words), 2):
            if n <= len(self.words) and (n >= 2 or len(self.words) == 1):
                i = b.rfind(" ".join(self.words[:n]))
                if i >= 0:
                    return i
        return -1


def publishable(c: dict) -> bool:
    t = c["text"]
    if ABOUT_A_PERSON.search(t) or HEALTH_CLAIM.search(t) or CONTACT.search(t) or safety.EMAIL.search(t):
        return False
    if c["sentiment"] == "wish" and ASKS_FOR_A_LOCATION.search(t):
        return False
    if ABOUT_SERVICE.search(t):                # service is never tied to a shop, in praise or in complaint
        return False
    return c["theme"] not in SENSITIVE_THEMES


class Excerpts:
    """Finds review text, credits it to a rival, and hands out at most 3 excerpts per rival."""

    def __init__(self, profiles: list[dict]):
        self.rivals = [Rival(p) for p in profiles if p.get("place")]
        self.by_name = {r.name: r for r in self.rivals}
        self.withheld = 0   # quotes an insight cited that are not publishable

    def resolve(self, text: str, before: str = "", hint: str | None = None, verbatim_only: bool = False):
        """(rival, candidate or None) if text is review text, else None.
        Word-for-word matches come with a candidate excerpt; near matches (a paraphrased quote) do not."""
        key = norm(text)
        if len(key.split()) < MIN_QUOTE_WORDS:
            return None
        hits = [r for r in self.rivals if r.has_verbatim(key)]
        verbatim = bool(hits)
        if not hits and verbatim_only:
            return None
        if not hits:
            hits = [r for r in self.rivals if safety.shingles(text, FUZZY_WORDS) & r.shingles]
        if not hits:
            return None
        rival = self.by_name.get(hint) if hint in self.by_name and self.by_name[hint] in hits else None
        if rival is None:
            rival = max(hits, key=lambda r: r.named_at(before))
        return rival, (rival.candidate(text) if verbatim else None)

    def spans(self, text: str) -> list[tuple[int, int, object, object]]:
        """Quoted spans of review text inside prose: (start, end, rival, candidate)."""
        found, i = [], 0
        while i < len(text):
            ch = text[i]
            opens = ch in OPENERS and (i == 0 or not text[i - 1].isalnum()) and i + 1 < len(text) and not text[i + 1].isspace()
            exact = near = None
            if opens:
                for j in range(i + 2, min(len(text), i + 600)):
                    closes = text[j] in CLOSERS and not text[j - 1].isspace() and (j + 1 == len(text) or not text[j + 1].isalnum())
                    if not closes:
                        continue
                    inner = text[i + 1:j]
                    if (hit := self.resolve(inner, text[:i], verbatim_only=True)):
                        exact = (i, j + 1, *hit)      # keep going: the longest word-for-word span wins
                    elif exact is None and near is None and (hit := self.resolve(inner, text[:i])):
                        near = (i, j + 1, *hit)       # a paraphrased quote ends at its first closing mark, so
                                                      # two quotes in a row are never merged into one span
            best = exact or near
            if best:
                found.append(best)
                i = best[1]
            else:
                i += 1
        return found

    def note_use(self, rival: Rival, cand: dict | None, weight: int) -> None:
        if cand:
            rival.weight[cand["key"]] += weight

    def choose(self) -> None:
        for r in self.rivals:
            ranked = sorted((c for c in r.tagged.values() if r.weight[c["key"]] > 0 and publishable(c)),
                            key=lambda c: c["key"])
            ranked.sort(key=lambda c: c["iso_date"], reverse=True)      # newer first among equals
            ranked.sort(key=lambda c: -r.weight[c["key"]])              # stable: most relied-on first
            self.withheld += sum(1 for c in r.tagged.values() if r.weight[c["key"]] >= 100 and not publishable(c))
            picked: list[dict] = []
            best_pro = next((c for c in ranked if c["sentiment"] == "pro"), None)
            for c in ranked:
                if len(picked) == safety.MAX_EXCERPTS_PER_RIVAL:
                    break
                cons = sum(p["sentiment"] != "pro" for p in picked)
                last_slot = len(picked) == safety.MAX_EXCERPTS_PER_RIVAL - 1
                if c["sentiment"] != "pro" and cons >= MAX_CONS:
                    continue
                if last_slot and best_pro and c["sentiment"] != "pro" and not any(p["sentiment"] == "pro" for p in picked):
                    continue   # keep the last slot for praise so no shop is shown through complaints only
                picked.append(c)
            r.chosen = {c["key"]: c for c in picked}

    def excerpt(self, rival: Rival | None, cand: dict | None, with_rival: bool = True) -> dict | None:
        if not rival or not cand or cand["key"] not in rival.chosen:
            return None
        out = {"rival": rival.name} if with_rival else {}
        out["text"] = trim(cand["text"])
        if not with_rival:
            out.update(sentiment=cand["sentiment"], theme=cand["theme"])
        out.update(source=source_label(cand["source"]), month=month(cand["iso_date"]))
        return out

    def for_quote(self, rival_name: str | None, quote: dict | str | None) -> dict | None:
        """Excerpt for a structured quote from the run, if it is one of that rival's chosen three."""
        text = quote.get("quote") if isinstance(quote, dict) else quote
        rival = self.by_name.get(rival_name)
        if not rival or not text:
            return None
        return self.excerpt(rival, rival.tagged.get(norm(text)))


EX: Excerpts  # set in build()


def scrub(text: str):
    """Claude's prose with any sentence (or ;-clause) that repeats review text removed.
    Returns (clean text or None, [(rival, candidate)] for the removed quotes)."""
    spans = EX.spans(text)
    if not spans:
        return text, []
    report["review quotes removed from Claude's prose"] += len(spans)
    parts, pos = [], 0
    for start, end, _, _ in spans:
        inner_ends = text[start:end].rstrip(CLOSERS).rstrip()[-1:] in ".!?"
        parts += [text[pos:start], MASK + ("." if inner_ends and text[end:end + 1] not in ".!?" else "")]
        pos = end
    masked = "".join(parts) + text[pos:]
    kept = []
    for sentence in re.split(r"(?<=[.!?])\s+", masked):
        if MASK not in sentence:
            kept.append(sentence)
            continue
        body = sentence.rstrip(".!?")
        clauses = [c.strip() for c in re.split(r";\s*", body) if MASK not in c and c.strip()]
        if clauses:
            s = "; ".join(clauses) + (sentence[len(body):] or ".")
            kept.append(s[0].upper() + s[1:])
    return (" ".join(kept).strip() or None), [(r, c) for _, _, r, c in spans]


def plain(x, where: str = ""):
    """Deep copy of plain data: URLs cleaned, prose scrubbed, raw or internal fields refused."""
    if isinstance(x, dict):
        out = {}
        for k, v in x.items():
            kl = str(k).lower()
            if (kl in safety.RAW_KEYS or kl in safety.NAME_KEYS or kl in safety.META_KEYS
                    or (re.search(r"_ids?$", kl) and kl not in safety.ALLOWED_ID_KEYS)):
                dropped_fields[f"{where}.{k}"] += 1
                continue
            out[k] = plain(v, f"{where}.{k}")
        return out
    if isinstance(x, list):
        return [plain(v, where) for v in x]
    if isinstance(x, str):
        return clean_url(x) if x.startswith(("http://", "https://")) else scrub(x)[0]
    return x


def insight(obj: dict, keys: list[str], where: str, quotes: list[tuple[str, str | None]] = (), final: bool = True):
    """One insight: allowlisted fields with scrubbed prose, plus at most one excerpt.
    quotes: structured (text, rival hint) quotes the insight cites. On the first pass (final=False) this
    only records which review quotes the insight leans on, so choose() can favor them."""
    refs = []
    for text, hint in quotes:
        hit = EX.resolve(text, hint=hint)
        if hit:
            refs.append(hit)
    texts = []

    def collect(v):
        if isinstance(v, dict):
            for vv in v.values():
                collect(vv)
        elif isinstance(v, list):
            for vv in v:
                collect(vv)
        elif isinstance(v, str) and not v.startswith(("http://", "https://")):
            texts.append(v)

    for k in keys:
        collect(obj.get(k))
    for t in texts:
        refs += [(r, c) for _, _, r, c in EX.spans(t)]
    if not final:
        for n, (rival, cand) in enumerate(refs):
            EX.note_use(rival, cand, 100 if n == 0 else 40)
        return None
    out = pick(obj, keys, where)
    out["excerpt"] = next((e for e in (EX.excerpt(r, c) for r, c in refs) if e), None)
    report["insights with an excerpt" if out["excerpt"] else "insights without an excerpt"] += 1
    return out


# ---------- sections ----------

PLACE_KEYS = ["name", "rating", "review_count", "rating_source", "area_where", "type", "address", "lat", "lng", "hours_week", "website",
              "google_position", "source", "deep", "yelp_rating", "yelp_review_count", "yelp_price", "yelp_link",
              "presence", "quadrant", "distance_miles", "in_area", "shrunk_rating"]


def place(p: dict, ids: dict) -> dict:
    out = {"id": ids[p["name"]], **pick(p, PLACE_KEYS, "place")}
    dropped_fields.pop("place.press", None)
    out["press"] = links(p.get("press"), extra=("kind",))
    return out


def competitors(d: dict, ids: dict) -> dict:
    for k in d:
        if k not in ("universe", "deep_set", "press_results", "coming_soon", "trends", "queries", "sources"):
            dropped_fields[f"competitors.{k}"] += 1
    report["Tavily page-text characters dropped"] += sum(len(t.get("content") or "") for t in d.get("trends") or [])
    return {
        "universe": [place(p, ids) for p in d.get("universe") or []],
        "deep_set": plain(d.get("deep_set") or []),
        "press_results": {k: links(v, extra=("businesses",)) for k, v in (d.get("press_results") or {}).items()},
        "coming_soon": [pick(c, ["name", "what", "date", "source_url", "published_date"], "coming_soon")
                        for c in d.get("coming_soon") or []],
        "trends": links(d.get("trends")),
        "queries": plain(d.get("queries") or {}),
        "sources": links(d.get("sources")),
    }


def profile(p: dict, ids: dict) -> dict:
    name = p["place"]["name"]
    rival = EX.by_name[name]
    for k in p:
        if k not in ("place", "sources", "stats", "analysis", "menu"):
            dropped_fields[f"profile.{k}"] += 1          # rough_patch too: fluke odds in the signals replaced it
    an, menu = p.get("analysis") or {}, p.get("menu") or {}
    report["raw reviews dropped"] += len(p.get("reviews") or [])
    report["per-review tag records dropped"] += len(an.get("review_tags") or [])
    analysis_out = pick(an, ["name", "source", "reviews_analyzed", "reviews_analyzed_by_source", "rating_only",
                             "known_for", "reviews_tagged", "segments", "summary", "quotes_dropped"], "profile.analysis")
    for k in ("pros", "cons", "wishes", "review_tags"):
        dropped_fields.pop(f"profile.analysis.{k}", None)
    analysis_out["pros"] = [{"theme": r.get("theme"), "count": r.get("count")} for r in an.get("pros") or []]
    analysis_out["cons"] = [{"theme": r.get("theme"), "count": r.get("count")} for r in an.get("cons") or []]
    analysis_out["wishes"] = [{"wish": scrub(r["wish"])[0]} for r in an.get("wishes") or [] if r.get("wish")]
    excerpts = [EX.excerpt(rival, c, with_rival=False) for c in rival.chosen.values()]
    report["review excerpts kept"] += len(excerpts)
    menu_out = pick(menu, ["name", "benchmark_item", "benchmark_price", "price_range", "signature_items",
                           "notable_options", "price_source", "likely_marked_up", "source_urls", "yelp_price",
                           "price_note", "benchmark_url"], "profile.menu")
    dropped_fields.pop("profile.menu.sources", None)
    menu_out["sources"] = links(menu.get("sources"))
    return {
        "place": place(p["place"], ids),
        "sources": {k: pick(v, ["label", "fetched", "complete", "total_available"], "profile.sources.*")
                    for k, v in (p.get("sources") or {}).items()},
        "stats": plain(p.get("stats") or {}, "profile.stats"),
        "analysis": analysis_out,
        "excerpts": excerpts,
        "menu": menu_out,
    }


def pain_matrix(rows) -> list[dict]:
    out = []
    for row in rows or []:
        cells = []
        for c in row.get("cells") or []:
            cell = pick(c, ["competitor", "value", "count", "pos", "neg", "text_reviews", "raw"], "pain_matrix.cell")
            dropped_fields.pop("pain_matrix.cell.quote", None)
            cell["excerpt"] = EX.for_quote(c.get("competitor"), c.get("quote"))
            cells.append(cell)
        out.append({"theme": row.get("theme"), "cells": cells})
    return out


def coming_soon(items) -> list[dict]:
    return [pick(c, ["name", "what", "date", "source_url", "published_date"], "coming_soon") for c in items or []]


SIGNAL_KEYS = ["universe_size", "universe_listed", "area", "shops", "median_rating", "median_review_count",
               "area_average_rating", "median_shrunk_rating", "shrink_weight_reviews", "quadrants", "hours_gap",
               "price_ladder", "rates_by_source", "review_basis", "complaint_share", "theme_totals", "segments", "segment_totals",
               "labeling_complaints", "median_owner_reply_rate", "median_owner_reply_rate_raw", "claims",
               "stars_at_stake", "supply_gaps", "dip_test", "busy_hours", "features", "new_arrivals",
               "vulnerable", "today", "calendar_next_30d"]


def signals(d: dict) -> dict:
    out = pick(d, SIGNAL_KEYS, "signals")
    for k in ("pain_matrix", "rival_watch", "coming_soon"):
        dropped_fields.pop(f"signals.{k}", None)
    out["pain_matrix"] = pain_matrix(d.get("pain_matrix"))
    watch = []
    for r in d.get("rival_watch") or []:
        row = plain({k: v for k, v in r.items() if k != "newest_low_review"}, "signals.rival_watch")
        low = r.get("newest_low_review")
        row["newest_low_review"] = None if not low else {
            "rating": low.get("rating"), "source": source_label(low.get("source")),
            "review_month": month(low.get("iso_date")), "excerpt": EX.for_quote(r.get("name"), low)}
        watch.append(row)
    out["rival_watch"] = watch
    out["coming_soon"] = coming_soon(d.get("coming_soon"))
    rates = d.get("rates_by_source")
    if rates:           # counts of reviews per source, by name: "reviews" alone is a key the sample keeps for raw material
        out["rates_by_source"] = {**out.get("rates_by_source", {}), "review_counts": rates.get("review_counts") or rates.get("reviews")}
        dropped_fields.pop("signals.rates_by_source.reviews", None)
    return out


def analysis(d: dict, final: bool):
    known = ("gaps", "insight_cards", "wishes", "menu_gaps", "errc", "coming_soon_threats", "pain_matrix",
             "segments", "quotes_dropped")
    if final:
        for k in d:
            if k not in known:
                dropped_fields[f"analysis.{k}"] += 1
    gaps = [insight(g, ["opportunity_id", "gap", "number", "evidence", "how_to_win", "score", "group", "stars_at_stake"], "analysis.gaps",
                    final=final) for g in d.get("gaps") or []]
    cards = []
    for c in d.get("insight_cards") or []:
        ev = c.get("evidence") or []
        quotes = [(e.get("text"), e.get("source")) for e in ev if e.get("kind") == "quote" and e.get("text")]
        stats = {**c, "evidence": [e for e in ev if e.get("kind") != "quote"]}
        cards.append(insight(stats, ["question", "headline", "number", "so_what", "play", "evidence"],
                             "analysis.insight_cards", quotes, final))
    wishes = [insight(w, ["wish", "count"], "analysis.wishes", [(w.get("quote"), None)] if w.get("quote") else [],
                      final) for w in d.get("wishes") or []]
    if final:
        dropped_fields.pop("analysis.wishes.quote", None)
    errc = {k: [insight(i, ["item", "evidence"], "analysis.errc", final=final) for i in v or []]
            for k, v in (d.get("errc") or {}).items()}
    if not final:
        return None
    return {
        "gaps": gaps, "insight_cards": cards, "wishes": wishes,
        "menu_gaps": plain(d.get("menu_gaps") or [], "analysis.menu_gaps"),
        "errc": errc,
        "coming_soon_threats": plain(d.get("coming_soon_threats") or [], "analysis.coming_soon_threats"),
        "pain_matrix": pain_matrix(d.get("pain_matrix")),
        "segments": plain(d.get("segments") or [], "analysis.segments"),
        "quotes_dropped": d.get("quotes_dropped"),
    }


MOVE_KEYS = ["play_id", "lane", "move", "why_now", "when", "promo_copy", "in_store_sign", "kpi", "label"]
WIN_PLAY_KEYS = ["play_id", "play", "lane", "why_now", "what_to_do", "kpi", "wildcard", "label", "original", "hunch_id", "test"]
FACT_KEYS = ["id", "value", "unit", "n", "how_sure", "source", "as_of", "text", "label", "about", "role", "range", "mentions"]
RECEIPT_KEYS = ["stage", "model", "calls", "input_tokens", "output_tokens", "estimated", "cost_usd"]


def moves(d: dict, final: bool):
    items = [insight(m, MOVE_KEYS, "moves.moves", final=final) for m in d.get("moves") or []]
    if not final:
        return None
    for k in d:
        if k not in ("moves", "problems"):
            dropped_fields[f"moves.{k}"] += 1
    return {"moves": items, "problems": plain(d.get("problems") or [], "moves.problems")}


def strategy(d: dict, final: bool):
    plays = [insight(w, WIN_PLAY_KEYS, "strategy.win_plays", final=final) for w in d.get("win_plays") or []]
    if not final:
        return None
    out = pick(d, ["verdict", "confidence", "positioning", "target_segment", "marketing_mix", "recommended_price",
                   "reasons", "risks", "notes", "price_rule"], "strategy")
    dropped_fields.pop("strategy.win_plays", None)
    out["win_plays"] = plays
    return out


def fact(x: dict) -> dict:
    return {k: (clean_url(x.get(k)) if isinstance(x.get(k), str) and x[k].startswith("http") else x.get(k)) for k in FACT_KEYS}


def hunches(d: dict) -> dict:
    """The tested hunches: Claude's sentences (scrubbed like all of Claude's prose), the checks Python ran, the facts."""
    out = []
    for h in d.get("hunches") or []:
        row = {k: scrub(h[k])[0] if isinstance(h.get(k), str) else h.get(k)
               for k in ("id", "hunch", "why_it_matters", "claim", "if_fails", "verdict", "sentence")}
        row["fact_ids"] = list(h.get("fact_ids") or [])
        row["checks"] = [{"check": c.get("check"), "args": plain(c.get("args") or {}, "hunches.args"), "note": c.get("note"),
                          "error": c.get("error"), "facts": [fact(x) for x in c.get("facts") or []]} for c in h.get("checks") or []]
        out.append(row)
    return {"hunches": out, "counts": d.get("counts") or {}}


def cost_receipt(d: dict | None) -> dict | None:
    """Estimated cost per run at API prices: tokens and dollars per stage. Never which backend made the calls."""
    if not d:
        return None
    return {"label": d.get("label"), "covers": d.get("covers"), "tokens_estimated": bool(d.get("tokens_estimated")),
            "token_rule": d.get("token_rule"),
            "stages": [{k: r.get(k) for k in RECEIPT_KEYS} for r in d.get("stages") or []],
            "input_tokens": d.get("input_tokens"), "output_tokens": d.get("output_tokens"), "total_usd": d.get("total_usd")}


# ---------- build ----------

def build(run: dict, snapshot_date: str) -> dict:
    global EX
    report.clear()
    dropped_fields.clear()
    st = run.get("stages") or {}

    def data(name, default):
        d = (st.get(name) or {}).get("data")
        return default if d is None or (isinstance(d, dict) and d.get("error")) else d

    comp, profs, sig = data("competitors", {}), data("profiles", []), data("signals", {})
    an, mv, strat = data("analysis", {}), data("moves", {}), data("strategy", {})
    profs = [p for p in profs if p.get("place") and not p.get("error")]
    EX = Excerpts(profs)

    # pass 1: which review quotes do the insights lean on? Then ration 3 per rival.
    for fn, d in ((analysis, an), (moves, mv), (strategy, strat)):
        fn(d, False)
    for row in sig.get("pain_matrix") or []:
        for c in row.get("cells") or []:
            r = EX.by_name.get(c.get("competitor"))
            q = (c.get("quote") or {}).get("quote")
            if r and q and norm(q) in r.tagged:
                r.weight[norm(q)] += 3
    EX.choose()
    report.clear()
    dropped_fields.clear()

    ids, used = {}, Counter()
    for p in comp.get("universe") or []:
        s = slug(p["name"]) or "rival"
        used[s] += 1
        ids[p["name"]] = s if used[s] == 1 else f"{s}-{used[s]}"
    for p in profs:
        ids.setdefault(p["place"]["name"], slug(p["place"]["name"]))

    def stage(name, built):
        out = {"source": plain((st.get(name) or {}).get("source")), "data": built}
        if "stale" in (st.get(name) or {}):      # a Claude stage kept from before the numbers were re-scored
            out["stale"] = bool(st[name]["stale"])
            out["stale_inputs"] = plain(st[name].get("stale_inputs") or [], f"{name}.stale_inputs")
        return out

    for k in run:
        if k not in ("concept", "area", "as_of", "stages", "cost_receipt", "area_list"):
            dropped_fields[k] += 1               # the run's metadata (which backend made the calls) stays in the run
    for name in st:
        if name not in ("competitors", "profiles", "signals", "analysis", "plays", "moves", "strategy", "facts", "hunches", "plain"):
            dropped_fields[f"stages.{name}"] += 1
    more = {}
    if data("hunches", None):
        more["hunches"] = stage("hunches", hunches(data("hunches", {})))
    if data("facts", None):
        more["facts"] = stage("facts", [fact(x) for x in data("facts", [])])
    block = data("plain", {}).get("block")
    if block:
        more["plain"] = stage("plain", {"block": plain(block, "plain"), "attempts": data("plain", {}).get("attempts")})
    receipt = cost_receipt(run.get("cost_receipt"))
    report["review quotes in the run"] = sum(len(r.tagged) for r in EX.rivals)
    report["cited quotes withheld (about a person, staff conduct or hygiene, or asking for a new location)"] = EX.withheld
    return {
        "concept": run.get("concept"), "area": run.get("area"), "as_of": run.get("as_of"),
        "snapshot_date": snapshot_date, "note": safety.NOTE,
        "stages": {
            "competitors": stage("competitors", competitors(comp, ids)),
            "profiles": stage("profiles", [profile(p, ids) for p in profs]),
            "signals": stage("signals", signals(sig)),
            "analysis": stage("analysis", analysis(an, True)),
            "plays": stage("plays", plain(data("plays", []), "plays")),
            "moves": stage("moves", moves(mv, True)),
            "strategy": stage("strategy", strategy(strat, True)),
            **more,
        },
        **({"cost_receipt": receipt} if receipt else {}),
        # the area's shops are the neighborhood scan's list (its kind-of-shop rule applies): only that this is so, and when
        **({"area_list": {"neighborhood": plain((run["area_list"] or {}).get("neighborhood"), "area_list.neighborhood"),
                          "scan_as_of": (run["area_list"] or {}).get("scan_as_of")}} if run.get("area_list") else {}),
    }


def latest_run() -> str | None:
    files = sorted(glob.glob(os.path.join(RUNS_DIR, "*.json")), key=os.path.getmtime)
    return files[-1] if files else None


def sample_path(run: dict) -> str:
    return os.path.join(SAMPLES_DIR, f"{slug(run.get('concept'))}-{slug(run.get('area'))}.json")


def render(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", help="saved run to convert (default: newest file in runs/block_scout/)")
    ap.add_argument("--snapshot-date", help="YYYY-MM-DD (default: the run's as_of date)")
    ap.add_argument("--check", action="store_true", help="build and verify, but do not write")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    path = args.run or latest_run()
    if not path or not os.path.exists(path):
        print("No saved run found in runs/block_scout/. Run the engine once, then try again.")
        return 1
    with open(path, encoding="utf-8") as f:
        run = json.load(f)
    doc = build(run, args.snapshot_date or run.get("as_of"))
    text = render(doc)
    bad = safety.problems(doc) + safety.review_leaks(doc, run)
    out = sample_path(run)

    src_kb, out_kb = os.path.getsize(path) / 1024, len(text.encode("utf-8")) / 1024
    print(f"Source run : runs/block_scout/{os.path.basename(path)} ({src_kb:,.0f} KB)")
    print(f"Sample     : samples/{os.path.basename(out)} ({out_kb:,.0f} KB, {out_kb / src_kb:.0%} of the run)")
    print(f"Snapshot   : {doc['snapshot_date']}  |  {doc['note']}")
    print("\nKept")
    uni = doc["stages"]["competitors"]["data"]["universe"]
    profs = doc["stages"]["profiles"]["data"]
    print(f"  {len(uni)} rivals with rating, review count, hours, coordinates, quadrant; {len(profs)} deep profiles")
    print("  aggregates, scores, prices, themes and counts; Claude's analysis, strategy and moves")
    for k in ("source links kept (title, url)", "review excerpts kept", "insights with an excerpt",
              "insights without an excerpt", "excerpts trimmed to 25 words"):
        print(f"  {report[k]:>5}  {k}")
    print("\nExcerpts (max 3 per rival, 25 words, source and month; no names, no IDs)")
    for p in profs:
        print(f"  {p['place']['name']}")
        for e in p["excerpts"]:
            print(f"    [{e['sentiment']}, {e['theme']}, {e['source']} {e['month']}] {e['text']}")
    print("\nDropped")
    for k in ("raw reviews dropped", "per-review tag records dropped", "Tavily page-text characters dropped",
              "review quotes removed from Claude's prose",
              "cited quotes withheld (about a person, staff conduct or hygiene, or asking for a new location)",
              "tracking parameters stripped from URLs"):
        print(f"  {report[k]:>5}  {k}")
    print(f"  {report['review quotes in the run'] - report['review excerpts kept']:>5}  "
          f"review quotes not published (of {report['review quotes in the run']} in the run)")
    print("  rival-check news and personal-news matches (runs/watch/ is never read)")
    groups = Counter()
    for k, n in dropped_fields.items():
        groups[k] += n
    print("  fields left out: " + ", ".join(f"{k} x{n}" if n > 1 else k for k, n in sorted(groups.items())))

    if bad:
        print(f"\nNOT WRITTEN: {len(bad)} safety problem(s)")
        for b in bad[:40]:
            print("  -", b)
        return 2
    print("\nSafety check: passed (no raw review arrays, reviewer names, emails, IDs, keys or tokens; "
          "no review text outside excerpts)")
    if args.check:
        print("Check only: nothing written.")
        return 0
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"Wrote samples/{os.path.basename(out)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
