"""The report contract: build_report_view(run) -> ReportView, everything the screens show, in plain words.

Input is a saved run or a public sample. A raw run is first passed through tools/make_sample.build, so a
ReportView only ever carries the excerpts the sample policy allows (3 per rival, 25 words, source and month).
No network, no model calls: counts and proofs come from the run, words come from Python templates, and a
"plain" block (run["plain"], or the plain= argument) replaces the template words when there is one.

Copy rules (copy_problems checks them): no marketing jargon outside for_marketers, sentences under 20 words,
every headline number has a reference point, alerts never mention people, staff or hygiene, customer-facing
copy never names a rival, and every shop shows what people love before what they complain about.

Schema: ReportView.model_json_schema() -> schema/report.schema.json (tools/export_report.py).
"""
from __future__ import annotations

import math
import os
import re
import statistics
import sys
from datetime import date, timedelta
from typing import Literal, Optional
from urllib.parse import quote_plus

from pydantic import BaseModel, ConfigDict, Field

ROOT = os.path.dirname(os.path.abspath(__file__))
DISCLAIMER = "Based on public reviews. A snapshot, not an endorsement or criticism."
MAX_SENTENCE_WORDS = 19
LATE_HOUR = "10 PM"
SMALL_SAMPLE = 10          # a rating built on fewer reviews than this is always called a small sample
TREND_NOTE = "Trend articles are national or global, not Seattle data."
PRICE_TO_DO = "Check the menu boards at 2 or 3 nearby shops before you set your price."

Verdict = Literal["go", "go_with_twist", "no_go"]
Group = Literal["strong_popular", "loved_small", "busy_slipping", "struggling"]
Timing = Literal["do_first", "next", "later"]
Direction = Literal["up", "down"]


# ---------- the contract ----------

class Model(BaseModel):
    # every key is always present in the JSON (null when unknown), so the generated types have no optional keys
    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)


class SourceLink(Model):
    title: str
    url: str


class Excerpt(Model):
    """A short quote from a public review. Only excerpts already in the sample appear here."""
    rival: str
    text: str
    source: Literal["Google", "Yelp"]
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    sentiment: Optional[Literal["pro", "con", "wish"]] = None


class Count(Model):
    """One number with its reference point, as a plain sentence and as values for a chart."""
    text: str
    value: float
    out_of: Optional[float] = None


class Proof(Model):
    """What a claim rests on. With no excerpt, the counts and source links carry it."""
    summary: str = Field(description='Where the claim comes from, e.g. "From 303 reviews of 6 shops."')
    counts: list[Count]
    excerpts: list[Excerpt] = Field(max_length=1)
    sources: list[SourceLink]


class Reason(Model):
    headline: str
    number_phrase: str = Field(description='A number with a comparison, e.g. "only 3 of 20 shops".')
    meaning: str
    proof: Proof


class RecipeStep(Model):
    title: str
    why: str = Field(description="One sentence with one number.")
    how_to_measure: str
    timing: Timing
    kind: Literal["playbook", "claude_idea"]
    proof: Proof


class WatchOut(Model):
    headline: str
    sentence: str = Field(description="Plain words, with a number.")
    proof: Proof


class LatLon(Model):
    lat: float
    lon: float


class RivalPrice(Model):
    name: str
    price: float
    item: str
    from_delivery_app: bool
    note: Optional[str] = None
    source: SourceLink


class PriceTip(Model):
    sentence: str
    item: str
    our_price: float
    typical_price: float
    caveat: Optional[str] = None
    to_do: str
    rival_prices: list[RivalPrice]


class RivalGroup(Model):
    group: Group
    label: str
    meaning: str
    count: int


class Rival(Model):
    id: str
    group: Optional[Group]
    name: str
    stars: Optional[float]
    reviews: Optional[int] = Field(description="Number of Google reviews.")
    price: Optional[str] = Field(description="Null when no price was found.")
    open_late: Optional[bool] = Field(description="Open past 10 PM at least one night a week.")
    lat: Optional[float]
    lon: Optional[float]
    distance_miles: Optional[float] = Field(description="Straight-line miles from the area's center.")
    distance_text: Optional[str] = Field(description='Ready to show, e.g. "0.3 mi away".')
    depth: Literal["read", "map_only"] = Field(description="read: we read its reviews. map_only: listed, not read.")
    reviews_read: int = Field(description="Reviews we read for this shop. 0 when depth is map_only.")
    loves: list[str] = Field(description="Shown before complaints, always.")
    complaints: list[str]
    status_plain: str
    excerpts: list[Excerpt] = Field(max_length=3)
    links: list[SourceLink]


class TopicLine(Model):
    sentence: str
    shops_with_it: int
    shops_total: int
    proof: Proof


class Wish(Model):
    wish: str
    count: int = Field(description="How many reviews ask for it.")
    excerpt: Optional[Excerpt]


class WhoComes(Model):
    who: str
    mentions: int
    reviews_read: int
    sentence: str


class Customers(Model):
    reviews_read: int
    shops_read: int
    shops_total: int
    complaints: list[TopicLine]
    loves: list[TopicLine]
    wishes: list[Wish]
    who_comes: list[WhoComes]


class CalendarItem(Model):
    date: str
    what: str
    effect: Direction = Field(description="up: likely helps sales. down: likely hurts sales or margins.")
    source: SourceLink


class Alert(Model):
    rival: str
    trend: Direction
    recent_reviews: int = Field(description="Reviews behind this alert. Under 10, the sentence ends with 'a small sample'.")
    sentence: str


class Caption(Model):
    title: str
    caption: str = Field(description="Ready-to-post copy. Never names a rival.")
    sign: str
    when: str


class ThisWeek(Model):
    label: str = Field(description='Names the week the data is from, e.g. "Week of Dec 12, 2026, from the sample".')
    date_range: str
    calendar: list[CalendarItem]
    alerts: list[Alert]
    captions: list[Caption]


class PageProof(Model):
    sources_by_section: dict[str, list[SourceLink]]
    method_notes: list[str]
    snapshot_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    disclaimer: str


class FourP(Model):
    product: str
    price: str
    place: str
    promotion: str


class ErrcItem(Model):
    item: str
    evidence: Optional[str]
    excerpt: Optional[Excerpt]


class PlaybookRef(Model):
    play_id: int
    name: str
    lane: str
    fires_when: str
    condition_met: Optional[bool]
    evidence: Optional[str]
    kpi: Optional[str]
    used_in: list[Literal["recipe", "this_week"]]


class ForMarketers(Model):
    """The only place marketing terms are allowed."""
    trend_note: Optional[str] = Field(description="Shown wherever this block cites trend articles.")
    four_p: FourP
    errc: dict[Literal["eliminate", "reduce", "raise", "create"], list[ErrcItem]]
    playbook_refs: list[PlaybookRef]


class ReportView(Model):
    concept: str
    area: str
    question: str
    verdict: Verdict
    verdict_sentence: str
    confidence_words: str
    confidence_reason: str
    reasons: list[Reason] = Field(min_length=3, max_length=3)
    recipe: list[RecipeStep] = Field(min_length=3, max_length=5)
    watch_outs: list[WatchOut] = Field(min_length=2, max_length=3)
    price_tip: Optional[PriceTip]
    area_center: Optional[LatLon] = Field(description="Middle of all listed shops; distances are measured from here.")
    rival_groups: list[RivalGroup]
    rivals: list[Rival]
    customers: Customers
    this_week: ThisWeek
    proof: PageProof
    for_marketers: ForMarketers


# ---------- plain words for the engine's labels ----------

SHORT = {"taste": "taste", "sweetness control": "sweetness", "toppings/texture": "toppings", "price/value": "price",
         "wait time": "waiting", "hours": "opening hours", "seating/space": "seating",
         "cups/straws/packaging": "cups and packaging", "music/vibe": "atmosphere", "staff/service": "service",
         "cleanliness": "cleanliness", "ordering/app": "ordering"}
COMPLAINT = {"taste": "how the drinks taste", "sweetness control": "drinks that are too sweet",
             "toppings/texture": "toppings and texture", "price/value": "prices", "wait time": "long waits",
             "hours": "opening hours", "seating/space": "too little seating",
             "cups/straws/packaging": "cups and packaging", "music/vibe": "noise or atmosphere",
             "ordering/app": "ordering"}
LOVE = {"taste": "the taste of the drinks", "sweetness control": "choosing their own sweetness",
        "toppings/texture": "the toppings", "price/value": "good value", "wait time": "quick service",
        "hours": "the opening hours", "seating/space": "room to sit", "cups/straws/packaging": "the cups and packaging",
        "music/vibe": "the atmosphere", "staff/service": "friendly service", "cleanliness": "a clean shop",
        "ordering/app": "easy ordering"}
TWIST = {"theme:taste": "taste", "theme:sweetness control": "sweetness", "theme:seating/space": "seating",
         "theme:price/value": "price", "theme:wait time": "speed", "theme:toppings/texture": "fresh toppings",
         "theme:music/vibe": "atmosphere", "hours:late_night": "late hours", "menu:diet": "dairy-free options",
         "reply:owner_replies": "replying to reviews"}
WHO = {"regulars": "Regulars", "friends/groups": "Groups of friends", "studiers/remote workers": "People studying or working",
       "first-timers": "First-time visitors", "tourists/visitors": "Visitors from out of town", "students": "Students",
       "couples": "Couples", "families": "Families", "dairy-free/vegan": "People avoiding dairy",
       "health-conscious": "People watching sugar"}
GROUPS = {"Leaders": "strong_popular", "Hidden gems": "loved_small", "Vulnerable incumbents": "busy_slipping",
          "Strugglers": "struggling"}
GROUP_ORDER = ["strong_popular", "loved_small", "busy_slipping", "struggling"]
EFFECT = {"finals": "up", "quarter_start": "up", "holiday": "up", "event": "up", "break": "down", "rain": "down",
          "wage": "down", "tax": "down"}
# Named shops are never shown through complaints about people or hygiene.
SENSITIVE_THEMES = {"staff/service", "cleanliness"}
PLAY_ABOUT = {1: "hours:late_night", 6: "menu", 7: "theme:price/value", 8: "menu", 9: "reply:owner_replies",
              10: "theme:wait time"}
JARGON_SWAPS = [(r"\bKPIs?\b", "measure"), (r"\bquadrants?\b", "group"), (r"\bsegments\b", "customer groups"),
                (r"\bsegment\b", "customer group"), (r"\bwildcards?\b", "long shot"), (r"\bplaybooks?\b", "list of plays"),
                (r"\bopportunity scores?\b", "gap size"), (r"\bdeep sets?\b", "shops we read"), (r"\blog[- ]scale\b", "scale"),
                (r"\b4\s?Ps\b|\b4P\b", "marketing mix"), (r"\bERRC\b", "keep-or-cut list"),
                (r"\(n=(\d+)[^)]*\)", r"(\1 reviews)")]

BANNED = [("4P", r"\b4\s?p'?s?\b"), ("ERRC", r"\berrc\b"), ("KPI", r"\bkpis?\b"), ("quadrant", r"\bquadrants?\b"),
          ("segment", r"\bsegment\w*\b"), ("wildcard", r"\bwild[- ]?cards?\b"), ("playbook", r"\bplaybooks?\b"),
          ("opportunity score", r"\bopportunity scores?\b"), ("deep set", r"\bdeep[- ]sets?\b"),
          ("log scale", r"\blog[- ]scales?\b")]
REFERENCE_POINT = re.compile(r"\b(of|than|vs|versus|out of|typical|usual|every|in \d+|against|compared|under|over|below|above)\b", re.I)
PEOPLE_STAFF_HYGIENE = re.compile(
    r"\b(staff|employees?|workers?|cashiers?|baristas?|owners?|managers?|servers?|guys?|girls?|lady|ladies|man|men|woman|"
    r"women|he|she|him|his|her|rude|hygiene|clean\w*|dirty|filthy|sanitary|unsanitary|sick|hair|bugs?|roach\w*|mou?ld\w*|"
    r"rats?|pests?|health)\b", re.I)


def plain_words(text: str | None) -> str:
    """Engine or model text with marketing terms swapped for everyday ones (template path only)."""
    out = text or ""
    for rx, repl in JARGON_SWAPS:
        out = re.sub(rx, repl, out, flags=re.I)
    return out


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if s]


def shorten(text: str, limit: int = MAX_SENTENCE_WORDS) -> str:
    """First sentence, cut at a clause break if it runs long (template path only)."""
    first = (sentences(text) or [""])[0].split(";")[0].strip()
    words = first.split()
    if len(words) <= limit:
        return first
    cut = " ".join(words[:limit])
    comma = cut.rfind(",")
    return (cut[:comma] if comma > 20 else cut).rstrip(",:") + "."


def money(x: float) -> str:
    return f"${x:.2f}"


def half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def as_date(iso: str | None) -> date | None:
    try:
        return date.fromisoformat((iso or "")[:10])
    except ValueError:
        return None


def md(d: date) -> str:
    return f"{d:%b} {d.day}"


def date_span(start: date, end: date | None) -> str:
    if not end or end == start:
        return md(start)
    return f"{md(start)} to {end.day}" if (start.year, start.month) == (end.year, end.month) else f"{md(start)} to {md(end)}"


def miles_between(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Straight-line (great-circle) distance in miles."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def pretty_dates(text: str) -> str:
    return re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", lambda m: md(date(int(m[1]), int(m[2]), int(m[3]))), text or "")


# ---------- facts from the run ----------

def as_sample(run: dict) -> dict:
    """A run in sample form. Raw runs are sanitized first, so no review text beyond the allowed excerpts gets in."""
    profs = ((run.get("stages") or {}).get("profiles") or {}).get("data") or []
    raw = any(isinstance(p, dict) and ("reviews" in p or "review_tags" in (p.get("analysis") or {})) for p in profs)
    if run.get("snapshot_date") and not raw:
        return run
    tools = os.path.join(ROOT, "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import make_sample
    return make_sample.build(run, run.get("as_of") or date.today().isoformat())


class Facts:
    def __init__(self, doc: dict, from_sample: bool = True):
        self.from_sample = from_sample
        st = {k: (v or {}).get("data") for k, v in (doc.get("stages") or {}).items()}
        self.doc = doc
        self.concept, self.area = doc.get("concept") or "", doc.get("area") or ""
        self.comp, self.profs = st.get("competitors") or {}, st.get("profiles") or []
        self.sig, self.an = st.get("signals") or {}, st.get("analysis") or {}
        self.plays = {p["id"]: p for p in st.get("plays") or [] if isinstance(p, dict) and "id" in p}
        self.moves = (st.get("moves") or {}).get("moves") or []
        self.strat = st.get("strategy") or {}
        self.universe = self.comp.get("universe") or []
        self.place = {p["name"]: p for p in self.universe}
        self.prof = {p["place"]["name"]: p for p in self.profs}
        self.reviews_read = sum((p.get("analysis") or {}).get("reviews_analyzed") or 0 for p in self.profs)
        self.shops_read, self.shops_total = len(self.profs), len(self.universe)
        self.themes = self.sig.get("theme_totals") or {}
        self.share = {c["theme"]: c for c in self.sig.get("complaint_share") or []}
        self.matrix = {r["theme"]: r.get("cells") or [] for r in self.sig.get("pain_matrix") or []}
        self.opps = self.sig.get("opportunities") or []
        self.watch = {r["name"]: r for r in self.sig.get("rival_watch") or []}
        self.today = as_date(doc.get("as_of")) or date.today()
        self.sentiment: dict = {}
        self.tagged = [(e.get("theme"), self.excerpt(e, p["place"]["name"]))
                       for p in self.profs for e in p.get("excerpts") or []]
        self.sentiment = {(e.rival, e.text): e.sentiment for _, e in self.tagged}

    # excerpts: only ever the ones the sample already holds
    def excerpt(self, e: dict | None, rival: str | None = None) -> Excerpt | None:
        if not e:
            return None
        name = e.get("rival") or rival
        return Excerpt(rival=name, text=e["text"], source=e["source"], month=e["month"],
                       sentiment=e.get("sentiment") or self.sentiment.get((name, e["text"])))

    def excerpt_for(self, theme: str, sentiment: str) -> Excerpt | None:
        """An excerpt that fits the topic. A complaint is never illustrated with a shop where that topic is
        mostly praised (and the reverse); shops where it is typical come first."""
        avoid, prefer = ("praised", "complained") if sentiment == "con" else ("complained", "praised")
        value = {c["competitor"]: c.get("value") for c in self.matrix.get(theme) or []}
        fits = [e for t, e in self.tagged if t == theme and e.sentiment == sentiment and value.get(e.rival) != avoid]
        fits.sort(key=lambda e: value.get(e.rival) != prefer)
        return fits[0] if fits else None

    # links
    def maps_link(self, name: str) -> SourceLink:
        p = self.place.get(name) or {}
        return SourceLink(title=f"{name} on Google Maps", url="https://www.google.com/maps/search/?api=1&query="
                          + quote_plus(f"{name} {p.get('address') or self.area}"))

    def review_links(self, name: str) -> list[SourceLink]:
        p = self.place.get(name) or {}
        out = [self.maps_link(name)]
        if p.get("yelp_link"):
            out.append(SourceLink(title=f"{name} on Yelp", url=p["yelp_link"]))
        return out

    def links_for(self, names: list[str], limit: int = 3) -> list[SourceLink]:
        return [l for n in names[:limit] for l in self.review_links(n)]

    def weeknights_late(self) -> tuple[int, int, list[str]]:
        per = (self.sig.get("hours_gap") or {}).get("per_day") or {}
        days = [per[d] for d in ("monday", "tuesday", "wednesday", "thursday") if d in per]
        if not days:
            return 0, 0, []
        typical = sorted(days, key=lambda d: d.get("past_10pm") or 0)[len(days) // 2]
        return typical.get("past_10pm") or 0, typical.get("shops_reporting") or 0, typical.get("past_10pm_names") or []

    def open_late_names(self) -> set[str]:
        per = (self.sig.get("hours_gap") or {}).get("per_day") or {}
        return {n for d in per.values() for n in d.get("past_10pm_names") or []}

    def center(self) -> tuple[float, float] | None:
        """Middle of the area: the median latitude and longitude of every listed shop."""
        pts = [(p["lat"], p["lng"]) for p in self.universe if p.get("lat") is not None and p.get("lng") is not None]
        if not pts:
            return None
        return statistics.median(a for a, _ in pts), statistics.median(b for _, b in pts)

    def event(self, event_id: str) -> dict | None:
        return next((e for e in self.sig.get("calendar_next_30d") or []
                     if e.get("id") == event_id and e.get("source_url") and as_date(e.get("start"))), None)

    def valid_about(self, about) -> bool:
        """Is this something the run can prove? (a topic, the hours gap, menus, replies, prices, who comes,
        how crowded the area is, a calendar event, or how much we read)"""
        if isinstance(about, list):
            return bool(about) and all(isinstance(a, str) and self.valid_about(a) for a in about)
        kind, _, key = about.partition(":")
        if kind in ("theme", "love"):
            return key in self.themes
        if kind == "calendar":
            return self.event(key) is not None
        return kind in ("hours", "menu", "reply", "price", "who", "crowd", "reading")

    def top_about(self) -> str:
        return self.opps[0]["id"] if self.opps else "reviews"

    def review_summary(self) -> str:
        return f"From {self.reviews_read} reviews of {self.shops_read} shops."

    def evidence(self, about: str | list[str], excerpt: Excerpt | None = None) -> Proof:
        """Counts, source links and (when the sample has one) an excerpt for a topic, or for several topics
        that make one point together."""
        if isinstance(about, list):
            parts = [self.evidence(a) for a in about]
            counts, seen = [], set()
            for a, p in zip(about, parts):
                for c in p.counts[:1 if a.startswith("love:") else 2]:
                    if c.text not in seen:
                        seen.add(c.text)
                        counts.append(c)
            chosen = excerpt or next((p.excerpts[0] for p in parts if p.excerpts), None)
            return Proof(summary=parts[0].summary, counts=counts, excerpts=[chosen] if chosen else [],
                         sources=unique([s for p in parts for s in p.sources])[:6])
        kind, _, key = about.partition(":")
        counts: list[Count] = []
        sources: list[SourceLink] = []
        summary, default = self.review_summary(), None
        if kind in ("theme", "love") and key in self.themes:
            tt, sh, cells = self.themes[key], self.share.get(key) or {}, self.matrix.get(key) or []
            short = SHORT.get(key, key)
            if kind == "theme":
                counts.append(Count(text=f"{tt['neg']} of {tt['mentions']} comments about {short} are complaints",
                                    value=tt["neg"], out_of=tt["mentions"]))
                if sh.get("shops_with_data"):
                    counts.append(Count(text=f"A frequent complaint about {short} at {sh['shops_complaining']} of {sh['shops_with_data']} shops",
                                        value=sh["shops_complaining"], out_of=sh["shops_with_data"]))
                ranked = sorted(cells, key=lambda c: -(c.get("neg") or 0))
                default = self.excerpt_for(key, "con")
            else:
                with_data = [c for c in cells if c.get("value") != "no data"]
                praised = [c for c in with_data if c.get("value") == "praised"]
                counts.append(Count(text=f"{tt['pos']} of {tt['mentions']} comments about {short} are positive",
                                    value=tt["pos"], out_of=tt["mentions"]))
                if with_data:
                    counts.append(Count(text=f"Mostly praise for {short} at {len(praised)} of {len(with_data)} shops",
                                        value=len(praised), out_of=len(with_data)))
                ranked = sorted(cells, key=lambda c: -(c.get("pos") or 0))
                default = self.excerpt_for(key, "pro")
            sources = self.links_for([c["competitor"] for c in ranked if (c.get("count") or 0) > 0])
        elif kind == "hours":
            k, n, names = self.weeknights_late()
            per = (self.sig.get("hours_gap") or {}).get("per_day") or {}
            weekend = max((per.get(d) or {}).get("past_10pm") or 0 for d in ("friday", "saturday"))
            counts.append(Count(text=f"{k} of {n} shops are open past {LATE_HOUR} on weeknights", value=k, out_of=n))
            counts.append(Count(text=f"{weekend} of {n} shops are open past {LATE_HOUR} on Fridays or Saturdays",
                                value=weekend, out_of=n))
            demand = next((o.get("demand") for o in self.opps if o["id"] == about), None)
            if demand:
                counts.append(Count(text=f"{demand} comments mention opening hours or studying", value=demand))
            sources = [self.maps_link(n) for n in names[:3]]
            summary = f"From the opening hours of {n} shops on Google Maps."
        elif kind == "menu":
            menus = sum(1 for p in self.profs if p.get("menu"))
            for g in (self.an.get("menu_gaps") or [])[:3]:
                item = re.sub(r"\s*/\s*", " or ", (g.get("item_or_option") or "").strip()).lower()
                n = g.get("offered_by_count") or 0
                counts.append(Count(text=f"{n} of {menus} menus we checked {'offers' if n == 1 else 'offer'} {item}",
                                    value=n, out_of=menus))
            trends = self.comp.get("trends") or []
            sources = [SourceLink(**t) for t in trends[:3]]
            summary = f"From {menus} menus and {len(trends)} trend articles. {TREND_NOTE}"
        elif kind == "reply":
            rate = self.sig.get("median_owner_reply_rate")
            if rate is not None:
                counts.append(Count(text=f"The typical shop replies to {half_up(rate * 100)} of every 100 reviews",
                                    value=half_up(rate * 100), out_of=100))
            rates = [(p.get("stats") or {}).get("owner_response_rate") for p in self.profs]
            rates = [r for r in rates if r is not None]
            if rates:
                most = sum(r >= 0.5 for r in rates)
                counts.append(Count(text=f"{most} of {len(rates)} shops reply to most of their reviews", value=most, out_of=len(rates)))
            sources = self.links_for([p["place"]["name"] for p in self.profs])
        elif kind == "price":
            tip = price_tip(self, {})
            if tip:
                counts.append(Count(text=f"{money(tip.our_price)} against a typical {money(tip.typical_price)}",
                                    value=tip.our_price, out_of=tip.typical_price))
                sources = [r.source for r in tip.rival_prices[:3]]
                summary = f"From {len(tip.rival_prices)} menus with a posted price."
        elif kind == "who":
            totals = self.sig.get("segment_totals") or {}
            for g, m in sorted(totals.items(), key=lambda kv: -kv[1])[:3]:
                counts.append(Count(text=f"{WHO.get(g, cap(g))} are named in {m} of {self.reviews_read} reviews",
                                    value=m, out_of=self.reviews_read))
            sources = self.links_for([p["place"]["name"] for p in self.profs])
            card = next((c for c in self.an.get("insight_cards") or []
                         if "who are the customers" in (c.get("question") or "").lower()), None)
            default = self.excerpt((card or {}).get("excerpt"))
        elif kind == "crowd":
            leaders = sorted((p for p in self.universe if p.get("quadrant") == "Leaders"),
                             key=lambda p: -(p.get("review_count") or 0))
            counts.append(Count(text=f"{len(leaders)} of {self.shops_total} shops are popular and well rated",
                                value=len(leaders), out_of=self.shops_total))
            stars, typical = self.sig.get("median_rating"), self.sig.get("median_review_count")
            if stars is not None and typical is not None:
                counts.append(Count(text=f"The typical shop has {stars} stars from {half_up(typical)} reviews", value=stars))
            sources = [self.maps_link(p["name"]) for p in leaders[:3]]
            summary = f"From {self.shops_total} shops on Google Maps and Yelp."
        elif kind == "calendar" and (ev := self.event(key)):
            start, end = as_date(ev["start"]), as_date(ev.get("end"))
            if end and end > start:
                days = (end - start).days + 1
                counts.append(Count(text=f"{ev['name']} runs {days} days, {date_span(start, end)}", value=days))
            ahead = (start - self.today).days
            if ahead > 0:
                counts.append(Count(text=f"{ev['name']}: {md(start)}, {ahead} days after this snapshot", value=ahead))
            sources = [SourceLink(title=ev["name"], url=ev["source_url"])]
            summary = "From the public source linked here."
        elif kind == "reading":
            counts.append(Count(text=f"We read reviews from {self.shops_read} of {self.shops_total} shops",
                                value=self.shops_read, out_of=self.shops_total))
            sources = self.links_for([p["place"]["name"] for p in self.profs])
        if not counts and about != self.top_about() and self.opps:
            return self.evidence(self.top_about(), excerpt)
        if not counts:
            counts.append(Count(text=f"{self.reviews_read} reviews read, from {self.shops_read} of {self.shops_total} shops",
                                value=self.reviews_read))
            sources = self.links_for([p["place"]["name"] for p in self.profs])
        chosen = excerpt or default
        return Proof(summary=summary, counts=counts, excerpts=[chosen] if chosen else [], sources=sources)


PLAIN_KEYS = {"about", "question", "verdict_sentence", "confidence_words", "confidence_reason", "reasons", "recipe",
              "watch_outs", "price_tip", "rivals", "customers", "this_week", "method_notes"}


class Words:
    """The plain block. Template words are used wherever it is silent."""

    def __init__(self, plain: dict | None):
        self.d = plain or {}
        unknown = set(self.d) - PLAIN_KEYS
        if unknown:
            raise ValueError(f"plain block: unknown keys {sorted(unknown)}")

    def check_refs(self, f: "Facts", week: "ThisWeek") -> None:
        """A plain block may only speak about things this run holds: stale or mistyped keys are an error."""
        ids = {p["name"]: p.get("id") for p in f.universe}
        allowed = {
            ("rivals",): {ids[n] for n in f.prof},
            ("this_week", "calendar"): {e.get("id") for e in f.sig.get("calendar_next_30d") or [] if e.get("source_url")},
            ("this_week", "alerts"): {ids.get(a.rival) for a in week.alerts},
            ("this_week", "captions"): {str(m.get("play_id")) for m in f.moves},
        }
        for path, valid in allowed.items():
            extra = set(self.get(*path, default={})) - valid
            if extra:
                raise ValueError(f"plain block: {'.'.join(path)} has entries this run does not: {sorted(extra)}")

    def get(self, *path, default=None):
        cur = self.d
        for k in path:
            if isinstance(cur, dict) and k in cur:
                cur = cur[k]
            else:
                return default
        return default if cur in (None, "") else cur


# ---------- sections ----------

def verdict_block(f: Facts, w: Words) -> dict:
    raw = re.sub(r"[^a-z]+", " ", (f.strat.get("verdict") or "").lower()).strip()
    verdict = {"go": "go", "go with a twist": "go_with_twist", "no go": "no_go"}.get(raw)
    if verdict is None:
        raise ValueError(f"run has no usable verdict ({f.strat.get('verdict')!r}); a report needs a strategy stage")
    twists = [TWIST.get(o["id"]) or SHORT.get(o.get("label"), o.get("label")) for o in f.opps[:2]]
    sentence = {"go": "Yes. The gaps here are clear and still open.",
                "go_with_twist": "Yes, if you compete on " + " and ".join(t for t in twists if t) + "."
                                 if any(twists) else "Yes, with a clear specialty.",
                "no_go": "Not yet. The shops here already cover what customers ask for."}[verdict]
    conf = (f.strat.get("confidence") or "").lower()
    return {
        "question": w.get("question", default=f"Should I open a {f.concept} shop in {f.area}?"),
        "verdict": verdict,
        "verdict_sentence": w.get("verdict_sentence", default=sentence),
        "confidence_words": w.get("confidence_words", default={"high": "Confident", "medium": "Fairly confident",
                                                               "low": "Not very confident"}.get(conf, "Fairly confident")),
        "confidence_reason": w.get("confidence_reason", default=f"We read {f.reviews_read} reviews, from {f.shops_read} "
                                                                f"of the {f.shops_total} shops here."),
    }


def reason_words(f: Facts, about: str | list[str], proof: Proof) -> dict:
    kind, _, key = (about[0] if isinstance(about, list) else about).partition(":")
    first = proof.counts[0].text
    if kind == "who":
        top = max((f.sig.get("segment_totals") or {"": 0}).items(), key=lambda kv: kv[1])[0]
        loyal = top == "regulars"
        return {"headline": "Customers here come back" if loyal else f"{WHO.get(top, cap(top))} are the biggest group here",
                "number_phrase": first[:1].lower() + first[1:],
                "meaning": "A shop that earns loyalty has a steady base." if loyal else "Build the shop around them."}
    if kind == "theme":
        return {"headline": f"People complain about {COMPLAINT.get(key, key)}", "number_phrase": first,
                "meaning": f"A shop that gets {SHORT.get(key, key)} right gives people a reason to switch."}
    if kind == "hours":
        return {"headline": "Few shops stay open late", "number_phrase": "only " + first,
                "meaning": "Late evenings are open ground for a new shop."}
    if kind == "menu":
        return {"headline": "Menus here miss what people ask for", "number_phrase": first,
                "meaning": "A menu that covers it has little competition."}
    if kind == "reply":
        return {"headline": "Owners rarely reply to reviews", "number_phrase": first,
                "meaning": "Replying to every review is an easy way to stand out."}
    opp = next((o for o in f.opps if o["id"] == about), {})
    return {"headline": cap(plain_words(opp.get("label") or "A gap in this market")), "number_phrase": first,
            "meaning": "This is a gap a new shop can fill."}


def reasons(f: Facts, w: Words) -> list[Reason]:
    gaps = {g.get("opportunity_id"): g for g in f.an.get("gaps") or []}
    written = w.get("reasons")
    # the yes (people here come back) and the twist (the two biggest gaps)
    ranked = [a for a in ([*gaps] + [o["id"] for o in f.opps if o["id"] not in gaps]) if f.valid_about(a)]
    picks = written or [{"about": a} for a in (["who"] if f.sig.get("segment_totals") else []) + ranked][:3]
    out = []
    for item in picks:
        about = item["about"]
        if not f.valid_about(about):
            raise ValueError(f"plain block: reason about {about!r} is not something this run can prove")
        cited = next((gaps[a]["excerpt"] for a in (about if isinstance(about, list) else [about])
                      if (gaps.get(a) or {}).get("excerpt")), None)
        proof = f.evidence(about, f.excerpt(cited))
        words = {**reason_words(f, about, proof), **{k: v for k, v in item.items() if k != "about" and v}}
        out.append(Reason(proof=proof, **words))
    return out


def recipe(f: Facts, w: Words) -> tuple[list[RecipeStep], list]:
    """The steps, and the play ids they came from (for the marketers' references)."""
    plays = f.strat.get("win_plays") or []
    is_idea = lambda p: bool(p.get("original")) or p.get("play_id") is None  # noqa: E731
    written = w.get("recipe")
    if written:
        picks = []
        for item in written:
            ref = item.get("play")
            play = next((p for p in plays if (is_idea(p) if ref == "idea" else p.get("play_id") == ref)), None)
            if play is None:
                raise ValueError(f"plain block: recipe play {ref!r} is not in this run's plays")
            picks.append((play, item))
    else:
        chosen = plays[:5]
        idea = next((p for p in plays if is_idea(p)), None)
        if idea is not None and idea not in chosen:
            chosen = plays[:4] + [idea]
        picks = [(p, {}) for p in chosen]
    top_complaint = next((c["theme"] for c in f.sig.get("complaint_share") or []), None)
    out = []
    for i, (play, item) in enumerate(picks):
        pid = play.get("play_id")
        about = item.get("about") or PLAY_ABOUT.get(pid) or (
            f"theme:{top_complaint}" if pid == 4 and top_complaint else f.top_about())
        if item.get("about") and not f.valid_about(about):
            raise ValueError(f"plain block: recipe about {about!r} is not something this run can prove")
        proof = f.evidence(about, f.excerpt(play.get("excerpt")))
        out.append(RecipeStep(
            title=item.get("title") or plain_words(play.get("play")),
            why=item.get("why") or proof.counts[0].text + ".",
            how_to_measure=item.get("how_to_measure") or cap(shorten(plain_words(play.get("kpi") or "Track weekly sales"))),
            timing=item.get("timing") or ("do_first" if i < 2 else "next" if i < 4 else "later"),
            kind="claude_idea" if is_idea(play) else "playbook",
            proof=proof))
    return out, [play.get("play_id") for play, _ in picks]


def watch_words(f: Facts, about: str) -> dict:
    kind, _, key = about.partition(":")
    if kind == "crowd":
        popular = sum(1 for p in f.universe if p.get("quadrant") == "Leaders")
        return {"headline": "A crowded block",
                "sentence": f"{f.shops_total} shops sell {f.concept} here, and {popular} are popular and well rated."}
    if kind == "calendar" and (ev := f.event(key)):
        effect = cap(shorten(plain_words((ev.get("demand_effect") or "").replace(":", ",", 1)))).rstrip(".")
        return {"headline": plain_words(ev["name"]),
                "sentence": f"{date_span(as_date(ev['start']), as_date(ev.get('end')))}. {effect}."}
    return {"headline": "We read only part of the market",
            "sentence": f"Reviews come from {f.shops_read} of the {f.shops_total} shops."}


def watch_outs(f: Facts, w: Words) -> list[WatchOut]:
    """What could go wrong: how crowded the area is, then the calendar events that cut sales or raise costs."""
    written = w.get("watch_outs")
    if written:
        picks = written
    else:
        downs = sorted((e for e in f.sig.get("calendar_next_30d") or []
                        if f.event(e.get("id")) and EFFECT.get(e.get("kind")) == "down"), key=lambda e: e["start"])
        picks = [{"about": "crowd"}] + [{"about": f"calendar:{e['id']}"} for e in downs[:2]]
        if len(picks) < 2:
            picks.append({"about": "reading"})
    out = []
    for item in picks:
        about = item.get("about")
        if not isinstance(about, str) or not f.valid_about(about):
            raise ValueError(f"plain block: watch-out about {about!r} is not something this run can prove")
        words = {**watch_words(f, about), **{k: item[k] for k in ("headline", "sentence") if item.get(k)}}
        out.append(WatchOut(proof=f.evidence(about), **words))
    return out


def price_tip(f: Facts, w: Words | dict) -> PriceTip | None:
    rec, ladder = f.strat.get("recommended_price") or {}, f.sig.get("price_ladder") or {}
    ours, typical = rec.get("price"), ladder.get("median")
    entries = [e for e in ladder.get("entries") or [] if e.get("price") is not None and e.get("url")]
    if ours is None or typical is None or not entries:
        return None
    item = re.sub(r"^regular\s+", "", rec.get("item") or ladder.get("benchmark_item") or "drink")
    where = "just under" if ours < typical else "at" if ours == typical else "above"
    apps = sum(bool(e.get("likely_marked_up")) for e in entries)
    sentence = f"Charge {money(ours)} for a {item}, {where} the typical {money(typical)} here."
    return PriceTip(
        sentence=(w.get("price_tip") if isinstance(w, Words) else None) or sentence,
        item=item, our_price=ours, typical_price=typical,
        caveat=f"{apps} of the {len(entries)} prices come from delivery apps, which often charge more." if apps else None,
        to_do=PRICE_TO_DO,
        rival_prices=[RivalPrice(name=e["name"], price=e["price"], item=e.get("item") or item,
                                 from_delivery_app=bool(e.get("likely_marked_up")),
                                 note="Delivery-app price, often higher than in the shop." if e.get("likely_marked_up") else None,
                                 source=SourceLink(title=f"{e['name']} menu ({e.get('price_source') or 'menu page'})", url=e["url"]))
                      for e in entries])


def rival_groups(f: Facts) -> list[RivalGroup]:
    stars, n = f.sig.get("median_rating"), f.sig.get("median_review_count")
    if stars is None or n is None:
        return []
    n = half_up(n)
    text = {
        "strong_popular": ("Popular and well rated", f"At least {stars} stars and more reviews than the typical {n}."),
        "loved_small": ("Well rated, less known", f"At least {stars} stars, with fewer reviews than the typical {n}."),
        "busy_slipping": ("Well known, rated below typical", f"More reviews than the typical {n}, rated below the typical {stars} stars."),
        "struggling": ("Less known, rated below typical", f"Fewer reviews than the typical {n} and rated below the typical {stars} stars."),
    }
    counts = {g: sum(1 for p in f.universe if GROUPS.get(p.get("quadrant")) == g) for g in GROUP_ORDER}
    return [RivalGroup(group=g, label=text[g][0], meaning=text[g][1], count=counts[g]) for g in GROUP_ORDER]


def status_plain(row: dict | None) -> str:
    if not row:
        return "On the map only. We did not read its reviews."
    n, recent, overall = row.get("last_30d_count") or 0, row.get("last_30d_rating"), row.get("rating")
    if n == 0 or recent is None:
        return "No new reviews in the last 30 days."
    if n < 3 or overall is None:
        return f"Only {n} reviews in the last 30 days, too few to show a change."
    side = "below" if recent < overall - 0.05 else "above" if recent > overall + 0.05 else "in line with"
    tail = f"That is only {n} reviews, a small sample." if n < SMALL_SAMPLE else f"That is from {n} reviews."
    return f"Reviews from the last 30 days average {recent:.1f} stars, {side} its {overall} overall. {tail}"


def rivals(f: Facts, w: Words) -> list[Rival]:
    late, ladder = f.open_late_names(), {e["name"]: e for e in (f.sig.get("price_ladder") or {}).get("entries") or []}
    center = f.center()
    out = []
    for p in f.universe:
        name, prof = p["name"], f.prof.get(p["name"])
        an = (prof or {}).get("analysis") or {}
        loves = [LOVE.get(x["theme"], x["theme"]) for x in sorted(an.get("pros") or [], key=lambda x: -(x.get("count") or 0))[:3]]
        cons = [x for x in an.get("cons") or [] if (x.get("count") or 0) >= 2 and x["theme"] not in SENSITIVE_THEMES]
        # a shop's complaints line always names the topic of any complaint excerpt shown next to it
        shown = [e["theme"] for e in (prof or {}).get("excerpts") or [] if e.get("sentiment") == "con" and e.get("theme")]
        topics = [x["theme"] for x in sorted(cons, key=lambda x: -x["count"])[:2]]
        topics += [t for t in shown if t not in topics and t not in SENSITIVE_THEMES]
        complaints = [COMPLAINT.get(t, t) for t in topics]
        written = w.get("rivals", p.get("id"), "complaints")
        if written is not None and prof:
            known = {x["theme"] for x in an.get("cons") or []} - SENSITIVE_THEMES
            for item in written:
                if not isinstance(item, dict) or item.get("theme") not in known or not item.get("line"):
                    raise ValueError(f"plain block: {name}: each complaint needs a line and a theme this shop's reviews "
                                     f"complain about, never staff or cleanliness (got {item!r})")
            missing = set(shown) - {item["theme"] for item in written}
            if missing:
                raise ValueError(f"plain block: {name} shows a complaint excerpt about {sorted(missing)}; "
                                 "its complaints must name that topic")
            complaints = [item["line"] for item in written]
        here = (p["lat"], p["lng"]) if p.get("lat") is not None and p.get("lng") is not None else None
        miles = round(miles_between(center, here), 1) if center and here else None
        entry = ladder.get(name)
        price = (f"{money(entry['price'])} ({'delivery app' if entry.get('likely_marked_up') else 'own menu'})" if entry
                 else f"{p['yelp_price']} on Yelp" if p.get("yelp_price") else None)
        excerpts = [f.excerpt(e, name) for e in (prof or {}).get("excerpts") or []]
        excerpts.sort(key=lambda e: e.sentiment != "pro")            # what people love comes first
        links = f.review_links(name) + ([SourceLink(title=f"{name} website", url=p["website"])] if p.get("website") else [])
        out.append(Rival(
            id=p.get("id") or name, group=GROUPS.get(p.get("quadrant")), name=name, stars=p.get("rating"),
            reviews=p.get("review_count"), price=price,
            open_late=(name in late) if p.get("hours_week") else None,
            lat=round(here[0], 6) if here else None, lon=round(here[1], 6) if here else None,
            distance_miles=miles,
            distance_text=None if miles is None else "under 0.1 mi away" if miles < 0.1 else f"{miles:.1f} mi away",
            depth="read" if prof else "map_only", reviews_read=an.get("reviews_analyzed") or 0,
            loves=w.get("rivals", p.get("id"), "loves", default=loves),
            complaints=complaints if prof else [],
            status_plain=w.get("rivals", p.get("id"), "status_plain", default=status_plain(f.watch.get(name) if prof else None)),
            excerpts=excerpts, links=links))
    out.sort(key=lambda r: (GROUP_ORDER.index(r.group) if r.group else 9, -(r.reviews or 0)))
    return out


def customers(f: Facts, w: Words) -> Customers:
    def topic(kind: str, theme: str, sentence: str | None) -> TopicLine:
        proof = f.evidence(f"{kind}:{theme}")
        if kind == "theme":
            sh = f.share.get(theme) or {}
            k, n = sh.get("shops_complaining") or 0, sh.get("shops_with_data") or 0
            default = f"People complain about {COMPLAINT.get(theme, theme)} at {k} of {n} shops."
        else:
            cells = [c for c in f.matrix.get(theme) or [] if c.get("value") != "no data"]
            k, n = sum(c.get("value") == "praised" for c in cells), len(cells)
            default = f"People praise {LOVE.get(theme, theme)} at {k} of {n} shops."
        return TopicLine(sentence=sentence or default, shops_with_it=k, shops_total=n, proof=proof)

    def listed(key: str, fallback: list[str]) -> list[tuple[str, str | None]]:
        written = w.get("customers", key)
        if not written:
            return [(t, None) for t in fallback]
        for item in written:
            if item["theme"] not in f.themes:
                raise ValueError(f"plain block: customers.{key} theme {item['theme']!r} is not in this run")
        return [(item["theme"], item.get("sentence")) for item in written]

    top_complaints = [c["theme"] for c in f.sig.get("complaint_share") or []
                      if (c.get("shops_complaining") or 0) >= 1 and c["theme"] not in SENSITIVE_THEMES][:5]
    top_loves = [t for t, v in sorted(f.themes.items(), key=lambda kv: -(kv[1].get("pos") or 0)) if v.get("pos")][:4]
    wishes_in = f.an.get("wishes") or []
    wishes = []
    for item in w.get("customers", "wishes", default=[{"index": i} for i in range(len(wishes_in))]):
        if "index" in item:           # a wish the run grouped across shops, with its count and excerpt
            if not isinstance(item["index"], int) or not 0 <= item["index"] < len(wishes_in):
                raise ValueError(f"plain block: customers.wishes index {item['index']!r} is not in this run")
            x = wishes_in[item["index"]]
            wishes.append(Wish(wish=item.get("wish") or plain_words(x.get("wish")), count=x.get("count") or 0,
                               excerpt=f.excerpt(x.get("excerpt"))))
        else:                         # single shops' wishes, counted one review each, shown without an excerpt
            ids = {p.get("id"): p["name"] for p in f.universe}
            n = 0
            for shop, asked in (item.get("shops") or {}).items():
                have = {x.get("wish") for x in ((f.prof.get(ids.get(shop)) or {}).get("analysis") or {}).get("wishes") or []}
                if not asked or set(asked) - have:
                    raise ValueError(f"plain block: customers.wishes: {shop} has no such wish in this run: {asked!r}")
                n += len(asked)
            if not n or not item.get("wish"):
                raise ValueError("plain block: customers.wishes entries need an index, or shops and a wish")
            wishes.append(Wish(wish=item["wish"], count=n, excerpt=None))
    who_written = {x["group"]: x for x in w.get("customers", "who_comes", default=[])}
    totals = f.sig.get("segment_totals") or {}
    unknown = set(who_written) - set(totals)
    if unknown:
        raise ValueError(f"plain block: customers.who_comes groups not in this run: {sorted(unknown)}")
    groups = list(who_written) or [g for g, _ in sorted(totals.items(), key=lambda kv: -kv[1])[:5]]
    who = []
    for g in groups:
        label = who_written.get(g, {}).get("who") or WHO.get(g, cap(g))
        who.append(WhoComes(who=label, mentions=totals[g], reviews_read=f.reviews_read,
                            sentence=who_written.get(g, {}).get("sentence")
                            or f"{label} appear in {totals[g]} of {f.reviews_read} reviews."))
    return Customers(
        reviews_read=f.reviews_read, shops_read=f.shops_read, shops_total=f.shops_total,
        complaints=[topic("theme", t, s) for t, s in listed("complaints", top_complaints)],
        loves=[topic("love", t, s) for t, s in listed("loves", top_loves)],
        wishes=wishes, who_comes=who)


def this_week(f: Facts, w: Words) -> ThisWeek:
    calendar = []
    for ev in sorted((e for e in f.sig.get("calendar_next_30d") or [] if e.get("source_url") and as_date(e.get("start"))),
                     key=lambda e: e["start"]):
        default = f"{ev['name']}. {cap(shorten(plain_words((ev.get('demand_effect') or '').replace(':', ',', 1))))}."
        calendar.append(CalendarItem(
            date=date_span(as_date(ev["start"]), as_date(ev.get("end"))),
            what=w.get("this_week", "calendar", ev.get("id"), default=re.sub(r"\.\.$", ".", default)),
            effect=EFFECT.get(ev.get("kind"), "up"),
            source=SourceLink(title=ev["name"], url=ev["source_url"])))
    alerts = []
    for name, row in f.watch.items():
        n, recent, overall = row.get("last_30d_count") or 0, row.get("last_30d_rating"), row.get("rating")
        if n < 3 or recent is None or overall is None or round(abs(recent - overall), 2) < 0.3:
            continue   # too few recent reviews, or no real change
        down = recent < overall
        default = (f"{name} averaged {recent:.1f} stars in the last 30 days, {'below' if down else 'above'} its "
                   f"{overall} overall. That is from {n} reviews{', a small sample' if n < SMALL_SAMPLE else ''}.")
        alerts.append(Alert(rival=name, trend="down" if down else "up", recent_reviews=n,
                            sentence=w.get("this_week", "alerts", (f.place.get(name) or {}).get("id"), default=default)))
    captions = []
    for m in f.moves:
        if not m.get("promo_copy"):
            continue
        key = str(m.get("play_id"))
        play = f.plays.get(m.get("play_id")) or {}
        captions.append(Caption(
            title=w.get("this_week", "captions", key, "title", default=plain_words(play.get("play") or shorten(m.get("move") or "This week", 8))),
            caption=m["promo_copy"], sign=m.get("in_store_sign") or "",
            when=w.get("this_week", "captions", key, "when", default=shorten(pretty_dates(m.get("when") or "This week")).rstrip("."))))
    label = f"Week of {md(f.today)}, {f.today.year}" + (", from the sample" if f.from_sample else "")
    return ThisWeek(label=label, date_range=f"{md(f.today)} to {md(f.today + timedelta(days=6))}, {(f.today + timedelta(days=6)).year}",
                    calendar=calendar, alerts=alerts, captions=captions)


def unique(links: list[SourceLink]) -> list[SourceLink]:
    seen, out = set(), []
    for l in links:
        if l.url and l.url not in seen:
            seen.add(l.url)
            out.append(l)
    return out


def page_proof(f: Facts, w: Words, view_week: ThisWeek, tip: PriceTip | None) -> PageProof:
    press = [SourceLink(title=x["title"], url=x["url"]) for p in f.universe for x in p.get("press") or [] if x.get("title")]
    oldest = min((v.get("oldest") or "9999" for p in f.profs
                  for v in ((p.get("stats") or {}).get("by_source") or {}).values()), default="9999")[:4]
    notes = [
        f"We listed {f.shops_total} {f.concept} shops from Google Maps and Yelp.",
        f"We read the {f.reviews_read} newest reviews from {f.shops_read} of them, the ones with the most reviews.",
        *([f"Some of those reviews go back to {oldest}."] if oldest.isdigit() and int(oldest) < f.today.year else []),
        "Claude sorted each review by topic. Python did all the counting.",
        "A frequent complaint means at least 3 in 10 comments on that topic are negative.",
        "Typical means the middle value: half the shops are above it and half below.",
        f"Open late means open past {LATE_HOUR} at least one night a week.",
        "Prices come from a shop's own menu when we found one. Delivery-app prices are marked.",
        "Excerpts are short quotes from public reviews, at most 3 per shop.",
        "We never show excerpts or alerts about staff, named people or hygiene.",
        f"Recent ratings cover the 30 days before {md(f.today)}, {f.today.year}.",
        f"Distance is a straight line from the middle of the {f.shops_total} shops.",
        *([TREND_NOTE] if f.comp.get("trends") else []),
    ]
    return PageProof(
        sources_by_section={
            "rivals": unique(press)[:12],
            "customers": unique(f.links_for([p["place"]["name"] for p in f.profs], limit=99)),
            "price_tip": unique([r.source for r in tip.rival_prices]) if tip else [],
            "trends": unique([SourceLink(**t) for t in f.comp.get("trends") or []]),
            "this_week": unique([c.source for c in view_week.calendar]),
        },
        method_notes=w.get("method_notes", default=notes),
        snapshot_date=f.doc.get("snapshot_date") or f.today.isoformat(), disclaimer=DISCLAIMER)


def for_marketers(f: Facts, recipe_ids: list) -> ForMarketers:
    mix = f.strat.get("marketing_mix") or {}
    used: dict[int, list[str]] = {}
    for pid in recipe_ids:
        if isinstance(pid, int):
            used.setdefault(pid, []).append("recipe")
    for m in f.moves:
        if isinstance(m.get("play_id"), int) and "this_week" not in used.setdefault(m["play_id"], []):
            used[m["play_id"]].append("this_week")
    refs = [PlaybookRef(play_id=pid, name=p.get("play") or "", lane=p.get("lane") or "", fires_when=p.get("fires_when") or "",
                        condition_met=p.get("fires"), evidence=p.get("evidence"), kpi=p.get("kpi"), used_in=where)
            for pid, where in sorted(used.items()) if (p := f.plays.get(pid))]
    errc = {k: [ErrcItem(item=i.get("item") or "", evidence=i.get("evidence"), excerpt=f.excerpt(i.get("excerpt")))
                for i in (f.an.get("errc") or {}).get(k) or []] for k in ("eliminate", "reduce", "raise", "create")}
    return ForMarketers(trend_note=TREND_NOTE if f.comp.get("trends") else None, four_p=FourP(**{k: mix.get(k) or "" for k in ("product", "price", "place", "promotion")}),
                        errc=errc, playbook_refs=refs)


def build_report_view(run: dict, plain: dict | None = None) -> ReportView:
    """Everything the screens show. plain (or run["plain"]) replaces template words; facts always come from the run."""
    doc = as_sample(run)
    w = Words(plain if plain is not None else run.get("plain"))
    f = Facts(doc, from_sample=doc is run)
    week, tip = this_week(f, w), price_tip(f, w)
    w.check_refs(f, week)
    steps, play_ids = recipe(f, w)
    center = f.center()
    return ReportView(
        concept=f.concept, area=f.area, **verdict_block(f, w),
        reasons=reasons(f, w), recipe=steps, watch_outs=watch_outs(f, w), price_tip=tip,
        area_center=LatLon(lat=round(center[0], 6), lon=round(center[1], 6)) if center else None,
        rival_groups=rival_groups(f), rivals=rivals(f, w),
        customers=customers(f, w), this_week=week, proof=page_proof(f, w, week, tip),
        for_marketers=for_marketers(f, play_ids))


# ---------- checks ----------

SKIP_KEYS = {"url", "id", "group", "verdict", "timing", "kind", "effect", "trend", "source", "month", "sentiment",
             "snapshot_date", "concept", "area", "name", "rival", "item", "depth"}


def copy_strings(view: ReportView | dict):
    """(path, text) for every line of copy we wrote: no codes, links, names, review excerpts or for_marketers."""
    def walk(x, path):
        if isinstance(x, dict):
            if "text" in x and "month" in x:          # a review excerpt: verbatim, not our copy
                return
            if set(x) == {"title", "url"}:            # a source link: someone else's page title
                return
            for k, v in x.items():
                if k == "for_marketers" or k in SKIP_KEYS:
                    continue
                yield from walk(v, f"{path}.{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                yield from walk(v, f"{path}[{i}]")
        elif isinstance(x, str):
            yield path, x

    data = view.model_dump(mode="json") if isinstance(view, BaseModel) else view
    yield from walk(data, "$")


def copy_problems(view: ReportView | dict) -> list[str]:
    """Every way the copy breaks the rules. Empty list = fit to show."""
    data = view.model_dump(mode="json") if isinstance(view, BaseModel) else view
    out = []
    for path, text in copy_strings(data):
        for word, rx in BANNED:
            if re.search(rx, text, re.I):
                out.append(f"{path}: jargon '{word}' outside for_marketers")
        for s in sentences(text):
            if len(s.split()) > MAX_SENTENCE_WORDS:
                out.append(f"{path}: sentence has {len(s.split())} words (max {MAX_SENTENCE_WORDS}): {s[:60]}...")
    for i, r in enumerate(data.get("reasons") or []):
        phrase = r.get("number_phrase") or ""
        if not re.search(r"\d", phrase) or not REFERENCE_POINT.search(phrase):
            out.append(f"$.reasons[{i}].number_phrase: needs a number with a comparison")
        if not (r.get("proof") or {}).get("counts") or not (r.get("proof") or {}).get("sources"):
            out.append(f"$.reasons[{i}].proof: needs counts and source links")
    for i, s in enumerate(data.get("recipe") or []):
        if len(sentences(s.get("why") or "")) != 1 or not re.search(r"\d", s.get("why") or ""):
            out.append(f"$.recipe[{i}].why: must be one sentence with one number")
        if not (s.get("proof") or {}).get("counts") or not (s.get("proof") or {}).get("sources"):
            out.append(f"$.recipe[{i}].proof: needs counts and source links")
    for i, x in enumerate(data.get("watch_outs") or []):
        if not re.search(r"\d", x.get("sentence") or ""):
            out.append(f"$.watch_outs[{i}].sentence: needs a number")
        if not (x.get("proof") or {}).get("counts") or not (x.get("proof") or {}).get("sources"):
            out.append(f"$.watch_outs[{i}].proof: needs counts and source links")
    trend_urls = {s.get("url") for s in ((data.get("proof") or {}).get("sources_by_section") or {}).get("trends") or []}

    def proofs(x, path):
        if isinstance(x, dict):
            if {"summary", "counts", "sources"} <= set(x):
                yield path, x
            for k, v in x.items():
                yield from proofs(v, f"{path}.{k}")
        elif isinstance(x, list):
            for j, v in enumerate(x):
                yield from proofs(v, f"{path}[{j}]")

    for path, p in proofs(data, "$"):
        if trend_urls & {s.get("url") for s in p["sources"]} and TREND_NOTE.lower() not in (p["summary"] or "").lower():
            out.append(f"{path}: relies on trend articles without saying they are not Seattle data")
    names = [r["name"] for r in data.get("rivals") or []]
    for i, r in enumerate(data.get("rivals") or []):
        if r.get("complaints") and not r.get("loves"):
            out.append(f"$.rivals[{i}]: complaints shown without what people love")
        ex = r.get("excerpts") or []
        if any(e.get("sentiment") == "con" for e in ex) and not r.get("complaints"):
            out.append(f"$.rivals[{i}]: a complaint excerpt is shown but the complaints line is empty")
        if any(e.get("sentiment") == "pro" for e in ex) and ex[0].get("sentiment") != "pro":
            out.append(f"$.rivals[{i}].excerpts: praise must come first")
        for field in ("complaints", "status_plain"):
            for line in ([r.get(field)] if isinstance(r.get(field), str) else r.get(field) or []):
                if PEOPLE_STAFF_HYGIENE.search(line):
                    out.append(f"$.rivals[{i}].{field}: mentions people, staff or hygiene")
    week = data.get("this_week") or {}
    for i, a in enumerate(week.get("alerts") or []):
        if PEOPLE_STAFF_HYGIENE.search(a.get("sentence") or ""):
            out.append(f"$.this_week.alerts[{i}]: mentions people, staff or hygiene")
        small = (a.get("recent_reviews") or 0) < SMALL_SAMPLE
        if small and not (a.get("sentence") or "").rstrip(" .").endswith("a small sample"):
            out.append(f"$.this_week.alerts[{i}]: built on under {SMALL_SAMPLE} reviews, so it must end with 'a small sample'")
    for i, c in enumerate(week.get("captions") or []):
        for name in names:
            if any(re.search(rf"\b{re.escape(name)}\b", c.get(k) or "", re.I) for k in ("caption", "sign")):
                out.append(f"$.this_week.captions[{i}]: customer-facing copy names a rival ({name})")
    return out


def all_excerpts(x) -> list[tuple[str, str]]:
    """(rival, text) for every review excerpt anywhere in a report or a sample."""
    out = []
    if isinstance(x, dict):
        if "text" in x and "month" in x:
            out.append((x.get("rival"), x["text"]))
        for v in x.values():
            out += all_excerpts(v)
    elif isinstance(x, list):
        for v in x:
            out += all_excerpts(v)
    return out


def sample_excerpts(sample: dict) -> set[tuple[str, str]]:
    found = set()
    for p in ((sample.get("stages") or {}).get("profiles") or {}).get("data") or []:
        for e in p.get("excerpts") or []:
            found.add((p["place"]["name"], e["text"]))
    return found | {(r, t) for r, t in all_excerpts(sample) if r}


def foreign_excerpts(view: ReportView | dict, sample: dict) -> list[str]:
    """Excerpts in the report that the sample does not hold. Must be empty."""
    data = view.model_dump(mode="json") if isinstance(view, BaseModel) else view
    known = sample_excerpts(sample)
    return [f"{rival}: {text}" for rival, text in all_excerpts(data) if (rival, text) not in known]


def _numbers(x, found: set[float]) -> None:
    if isinstance(x, bool):
        return
    if isinstance(x, (int, float)):
        found.update({float(x), float(half_up(x)), round(float(x), 1), round(float(x) * 100, 2), float(half_up(x * 100))})
    elif isinstance(x, str):
        for m in re.findall(r"\d+(?:\.\d+)?", x.replace(",", "")):
            found.add(float(m))
    elif isinstance(x, dict):
        for v in x.values():
            _numbers(v, found)
    elif isinstance(x, list):
        for v in x:
            _numbers(v, found)


def ungrounded_numbers(view: ReportView | dict, sample: dict) -> list[str]:
    """Numbers in the copy that appear neither in the sample nor in the report's own counted fields."""
    data = view.model_dump(mode="json") if isinstance(view, BaseModel) else view
    known: set[float] = set()
    _numbers(sample, known)
    structured: set[float] = set()

    def fields(x):
        if isinstance(x, dict):
            for v in x.values():
                fields(v)
        elif isinstance(x, list):
            for v in x:
                fields(v)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            _numbers(x, structured)

    fields(data)
    out = []
    for path, text in copy_strings(data):
        for m in re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")):
            if float(m) not in known and float(m) not in structured:
                out.append(f"{path}: {m} is not a number from the run")
    return out


# ---------- readable text ----------

def render_text(view: ReportView) -> str:
    L: list[str] = []
    add = L.append

    def proof(p: Proof, pad: str = "      ") -> None:
        add(f"{pad}Proof: {p.summary}")
        for c in p.counts:
            add(f"{pad}  - {c.text}")
        for e in p.excerpts:
            add(f'{pad}  "{e.text}" ({e.rival}, {e.source} review, {e.month})')
        if p.sources:
            add(f"{pad}  Sources: " + "; ".join(s.title for s in p.sources))

    add(view.question.upper())
    add(f"Verdict: {view.verdict}  |  {view.verdict_sentence}")
    add(f"Confidence: {view.confidence_words}. {view.confidence_reason}")
    add("\nWHY (3 reasons)")
    for i, r in enumerate(view.reasons, 1):
        add(f"  {i}. {r.headline}")
        add(f"      {r.number_phrase}")
        add(f"      {r.meaning}")
        proof(r.proof)
    add("\nTHE RECIPE")
    for i, s in enumerate(view.recipe, 1):
        add(f"  {i}. {s.title}  [{s.timing}, {s.kind}]")
        add(f"      Why: {s.why}")
        add(f"      Measure: {s.how_to_measure}")
        proof(s.proof)
    add("\nWATCH OUT")
    for i, x in enumerate(view.watch_outs, 1):
        add(f"  {i}. {x.headline}")
        add(f"      {x.sentence}")
        proof(x.proof)
    if view.price_tip:
        t = view.price_tip
        add("\nPRICE TIP")
        add(f"  {t.sentence}")
        add(f"  Ours {money(t.our_price)} | typical {money(t.typical_price)} | item: {t.item}")
        if t.caveat:
            add(f"  {t.caveat}")
        add(f"  To do: {t.to_do}")
        for r in t.rival_prices:
            add(f"    {money(r.price)}  {r.name} ({r.item})" + (f"  {r.note}" if r.note else ""))
    add("\nRIVALS")
    by_group = {g.group: g for g in view.rival_groups}
    for g in GROUP_ORDER:
        members = [r for r in view.rivals if r.group == g]
        if g in by_group:
            add(f"  {by_group[g].label} ({by_group[g].count}): {by_group[g].meaning}")
        for r in members:
            late = {True: "open late", False: "closes by 10 PM", None: "hours unknown"}[r.open_late]
            add(f"    {r.name} [{r.depth}]: {r.stars} stars, {r.reviews} reviews, {r.price or 'no price found'}, {late}, "
                f"{r.distance_text}, ({r.lat}, {r.lon})")
            if r.loves:
                add(f"      Loves: {'; '.join(r.loves)}")
            if r.complaints:
                add(f"      Complaints: {'; '.join(r.complaints)}")
            add(f"      Status: {r.status_plain}")
            for e in r.excerpts:
                add(f'      "{e.text}" ({e.source}, {e.month})')
    c = view.customers
    add(f"\nCUSTOMERS ({c.reviews_read} reviews read, from {c.shops_read} of {c.shops_total} shops)")
    add("  What they love")
    for x in c.loves:
        add(f"    {x.sentence}  [{x.shops_with_it} of {x.shops_total} shops]")
        proof(x.proof)
    add("  What they complain about")
    for x in c.complaints:
        add(f"    {x.sentence}  [{x.shops_with_it} of {x.shops_total} shops]")
        proof(x.proof)
    add("  What they wish for")
    for x in c.wishes:
        add(f"    {x.wish} ({x.count} {'review' if x.count == 1 else 'reviews'})")
        if x.excerpt:
            add(f'      "{x.excerpt.text}" ({x.excerpt.rival}, {x.excerpt.source}, {x.excerpt.month})')
    add("  Who comes")
    for x in c.who_comes:
        add(f"    {x.who}: {x.sentence}")
    wk = view.this_week
    add(f"\nTHIS WEEK: {wk.label} ({wk.date_range})")
    add("  Calendar")
    for x in wk.calendar:
        add(f"    {x.date} [{x.effect}] {x.what}  (source: {x.source.title})")
    add("  Alerts")
    for x in wk.alerts:
        add(f"    [{x.trend}, {x.recent_reviews} reviews] {x.sentence}")
    add("  Captions")
    for x in wk.captions:
        add(f"    {x.title} ({x.when})")
        add(f"      Post: {x.caption}")
        add(f"      Sign: {x.sign}")
    p = view.proof
    add(f"\nPROOF (snapshot {p.snapshot_date})")
    add(f"  {p.disclaimer}")
    add("  How we did it")
    for n in p.method_notes:
        add(f"    - {n}")
    add("  Sources by section")
    for section, links in p.sources_by_section.items():
        add(f"    {section} ({len(links)}): " + "; ".join(s.title for s in links))
    m = view.for_marketers
    add("\nFOR MARKETERS")
    if m.trend_note:
        add(f"  Note: {m.trend_note}")
    for k, v in m.four_p.model_dump().items():
        add(f"  4P {k}: {v}")
    for k, items in m.errc.items():
        for it in items:
            add(f"  ERRC {k}: {it.item}" + (f" | {it.evidence}" if it.evidence else "")
                + (f' | "{it.excerpt.text}" ({it.excerpt.rival})' if it.excerpt else ""))
    for r in m.playbook_refs:
        add(f"  Playbook #{r.play_id} {r.name} ({r.lane}; used in {', '.join(r.used_in)}): {r.evidence} | KPI: {r.kpi}")
    return "\n".join(L)
