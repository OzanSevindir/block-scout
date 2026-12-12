"""Block Scout: Streamlit UI.  Run: streamlit run app.py

"Open a business" renders the Open report from block_scout.scout() (live) or a saved run (demo mode):
a hero card with the answer, then sub-tabs Overview / Competition / Customers / Gaps / Plan.
"Run your business" renders the Operate view from the same run.
"""
from __future__ import annotations

import html
import math
import re
import statistics
import time
from datetime import date, timedelta

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

import block_scout as bs
import plays
import serp

st.set_page_config(page_title="Block Scout", page_icon="🧋", layout="wide")

# ---------- design tokens ----------
# Color meaning everywhere: green = praised/good, amber = mixed/watch, red = complaint/risk,
# teal = Block Scout's recommendations, gray = no data.
GREEN, AMBER, RED, TEAL, GRAY = "#22C55E", "#F59E0B", "#EF4444", "#14B8A6", "#6B7280"
SKY, VIOLET, SLATE = "#38BDF8", "#A78BFA", "#94A3B8"
TEXT, MUTED, BORDER, CARD, BG = "#E6E8EE", "#9AA1AE", "#262A36", "#171A23", "#0F1117"

st.markdown(f"""<style>
:root{{--bs-teal:{TEAL};--bs-green:{GREEN};--bs-amber:{AMBER};--bs-red:{RED};--bs-gray:{GRAY};
  --bs-border:{BORDER};--bs-card:{CARD};--bs-text:{TEXT};--bs-muted:{MUTED}}}
.block-container{{max-width:1300px;padding-top:2.2rem}}
.bs-card{{background:var(--bs-card);border:1px solid var(--bs-border);border-radius:12px;padding:20px;
  margin-bottom:14px;transition:transform .15s ease,box-shadow .15s ease,border-color .15s ease}}
.bs-card:hover{{transform:translateY(-2px);box-shadow:0 8px 22px rgba(0,0,0,.35);border-color:#353B4B}}
.bs-badge{{display:inline-flex;align-items:center;gap:4px;padding:2px 10px;border-radius:999px;font-size:.74rem;
  font-weight:650;margin:0 6px 4px 0;white-space:nowrap;color:#0B0D12;line-height:1.5}}
.bs-chip{{display:inline-flex;align-items:center;gap:4px;padding:2px 10px;border-radius:999px;font-size:.78rem;
  border:1px solid var(--bs-border);background:#1E2230;color:var(--bs-text)!important;margin:0 6px 6px 0;
  text-decoration:none!important;white-space:nowrap;line-height:1.55}}
a.bs-chip:hover{{border-color:var(--bs-teal);color:var(--bs-teal)!important}}
.bs-section{{font-size:1.4rem;font-weight:700;margin:8px 0 2px 0;letter-spacing:-.01em}}
.bs-src{{display:inline-block;padding:1px 9px;border-radius:6px;font-size:.72rem;background:rgba(20,184,166,.12);
  color:var(--bs-teal);margin-bottom:10px}}
.bs-green{{background:{GREEN}}}.bs-amber{{background:{AMBER}}}.bs-red{{background:{RED}}}.bs-teal{{background:{TEAL}}}
.bs-gray{{background:{GRAY};color:#fff}}.bs-blue{{background:{SKY}}}.bs-sky{{background:{SKY}}}
.bs-purple{{background:{VIOLET}}}.bs-violet{{background:{VIOLET}}}.bs-slate{{background:{SLATE}}}
.bs-insight{{border-left:4px solid var(--bs-teal);padding:14px 18px;background:var(--bs-card);border-radius:10px;
  height:100%;font-size:1.02rem;line-height:1.5}}
.bs-big{{font-size:1.5rem;font-weight:700}}
.bs-quote{{font-style:italic;color:#C9CDD6}}
.bs-muted{{color:var(--bs-muted);font-size:.85rem}}
.bs-trend{{font-size:.78rem;color:var(--bs-muted)}}
.bs-hero{{background:linear-gradient(120deg,rgba(20,184,166,.22) 0%,rgba(20,184,166,.06) 38%,{CARD} 75%);
  border:1px solid var(--bs-border);border-radius:16px;padding:24px 28px;margin:6px 0 18px 0}}
.bs-pill{{display:inline-block;padding:6px 20px;border-radius:999px;font-weight:800;font-size:1.3rem;color:#0B0D12}}
.bs-hero-pos{{font-size:1.1rem;line-height:1.5;margin:12px 0 6px 0;max-width:980px}}
.bs-kpis{{display:flex;flex-wrap:wrap;gap:10px;margin-top:12px}}
.bs-kpi{{display:flex;flex-direction:column;padding:10px 18px;border-radius:12px;background:rgba(15,17,23,.55);
  border:1px solid var(--bs-border);min-width:150px}}
.bs-kpi b{{font-size:1.45rem;color:var(--bs-text);font-variant-numeric:tabular-nums}}
.bs-kpi span{{font-size:.78rem;color:var(--bs-muted)}}
.bs-kpi.teal b{{color:var(--bs-teal)}}
.bs-how{{font-size:.84rem;color:var(--bs-muted);margin:0 0 6px 0}}
.bs-sowhat{{font-size:.92rem;border-left:3px solid var(--bs-teal);padding:7px 12px;background:rgba(20,184,166,.07);
  border-radius:6px;margin:4px 0 18px 0}}
.bs-tip{{display:inline-flex;align-items:center;justify-content:center;width:16px;height:16px;border-radius:50%;
  border:1px solid var(--bs-muted);color:var(--bs-muted);font-size:.66rem;margin-left:4px;cursor:help;
  vertical-align:middle;font-weight:700}}
.bs-h3{{font-size:1.05rem;font-weight:700;margin:6px 0 2px 0}}
</style>""", unsafe_allow_html=True)

QUADS = ["Leaders", "Hidden gems", "Vulnerable incumbents", "Strugglers"]
QHEX = {"Leaders": GREEN, "Hidden gems": SKY, "Vulnerable incumbents": AMBER, "Strugglers": RED}
QRGB = {"Leaders": [34, 197, 94], "Hidden gems": [56, 189, 248], "Vulnerable incumbents": [245, 158, 11],
        "Strugglers": [239, 68, 68], None: [107, 114, 128]}
LANE_COLOR = {"Product": "violet", "Price": "green", "Place": "sky", "Promotion": "amber"}
STATUS_COLOR = {"Rough patch": "red", "Early warning": "amber", "Quiet": "gray", "Steady": "green"}
VERDICT = {"go": ("Go", GREEN), "go with a twist": ("Go with a twist", AMBER), "no-go": ("No-go", RED)}
GLOSSARY = {
    "Opportunity score": "Demand mentions x share of shops failing it. Higher = a bigger, less-served gap.",
    "Leaders": "Above-median rating and above-median review count.",
    "Hidden gems": "Above-median rating but fewer reviews than the median: loved, not yet widely known.",
    "Vulnerable incumbents": "Many reviews but a below-median rating: well known, not well loved.",
    "Strugglers": "Below-median rating and below-median review count.",
    "Early warning": "Last-30-day average at least 1.0 below the overall rating, with 3+ recent text reviews.",
    "Rough patch": "8+ recent text reviews and either a 0.5+ rating drop or 2+ low ratings sharing a complaint.",
    "ERRC": "Eliminate, Reduce, Raise, Create: what to drop, cut back, do better than rivals, and offer that no one does.",
}
STAGES = {
    "competitors": ("Finding competitors", "Google Maps + Yelp (SerpApi) · Tavily List + Search"),
    "profiles": ("Profiling rivals", "Google + Yelp reviews (SerpApi) · Tavily Entity (menus) · Claude"),
    "signals": ("Computing signals", "Python"),
    "analysis": ("Analyzing the market", "Claude Sonnet"),
    "plays": ("Checking the play catalog", "Python"),
    "strategy": ("Building the strategy", "Claude Opus"),
    "moves": ("Planning this week's moves", "Claude Opus"),
}
SUBTABS = [("overview", ":material/dashboard: Overview"), ("competition", ":material/storefront: Competition"),
           ("customers", ":material/groups: Customers"), ("gaps", ":material/lightbulb: Gaps"),
           ("plan", ":material/flag: Plan")]
TREND_NOTE = "global trend data, not Seattle"


def _bs_altair_theme() -> dict:
    axis = {"labelColor": "#C9CDD6", "titleColor": MUTED, "labelFontSize": 12, "titleFontSize": 12,
            "titleFontWeight": "normal", "gridColor": BORDER, "gridOpacity": 0.7, "domainColor": "#3A3F4D",
            "tickColor": "#3A3F4D", "labelPadding": 6}
    return {"config": {"background": "transparent", "view": {"stroke": None},
                       "font": "Inter, Segoe UI, system-ui, sans-serif",
                       "axis": axis, "axisX": axis, "axisY": axis,
                       "legend": {"labelColor": "#C9CDD6", "titleColor": MUTED, "labelFontSize": 12,
                                  "titleFontSize": 12, "symbolSize": 90},
                       "title": {"color": TEXT, "fontSize": 13, "fontWeight": 600},
                       "text": {"color": TEXT, "fontSize": 12},
                       "range": {"category": [TEAL, SKY, VIOLET, AMBER, GREEN, RED]}}}


try:  # Altair 5.5+ API
    alt.theme.register("blockscout", enable=True)(_bs_altair_theme)
except AttributeError:  # older Altair
    alt.themes.register("blockscout", _bs_altair_theme)
    alt.themes.enable("blockscout")


# ---------- small helpers ----------

def esc(x) -> str:
    return html.escape(str(x if x is not None else ""))


def html_block(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)


def badge(text: str, color: str = "gray", title: str | None = None) -> str:
    t = f' title="{esc(title)}"' if title else ""
    return f'<span class="bs-badge bs-{color}"{t}>{esc(text)}</span>'


def tip(term: str) -> str:
    return f'<span class="bs-tip" title="{esc(GLOSSARY.get(term, term))}">?</span>'


def src_badge(text: str) -> None:
    html_block(f'<span class="bs-src">Source: {esc(text)}</span>')


def section(title: str, src: str | None = None) -> None:
    html_block(f'<div class="bs-section">{title}</div>')
    if src:
        src_badge(src)


def how(text: str) -> None:
    html_block(f'<div class="bs-how">How to read it: {text}</div>')


def so_what(text: str | None) -> None:
    if text:
        html_block(f'<div class="bs-sowhat"><b>So what:</b> {text}</div>')


def D(run: dict | None, name: str):
    return ((run or {}).get("stages", {}).get(name) or {}).get("data")


def money(x) -> str:
    return "n/a" if x is None else f"${x:.2f}"


def stars(x) -> str:
    return "n/a" if x is None else f"{x:.1f}★"


def n_reviews(n) -> str:
    return "n/a" if n is None else f"{int(n):,} review" + ("" if int(n) == 1 else "s")


def first_sentence(text: str | None) -> str:
    t = (text or "").strip()
    m = re.match(r"(.+?[.!?])(\s|$)", t)
    return m.group(1) if m else t


def ckey(name: str) -> str:
    """Unique element key per render pass (sections re-render as stages land)."""
    return f"{name}-{st.session_state.get('render_pass', 0)}"


def show_chart(chart, key: str | None = None) -> None:
    """All charts use the Block Scout theme, not Streamlit's."""
    st.altair_chart(chart, theme=None, key=key)


def safe(title: str, fn, *args) -> None:
    """One failing section never breaks the page."""
    try:
        fn(*args)
    except Exception as e:  # noqa: BLE001
        st.warning(f"{title}: this section could not render ({type(e).__name__}: {e})")


def empty_state(text: str) -> None:
    html_block(f'<div class="bs-card bs-muted" style="text-align:center">{esc(text)}</div>')


def sources_box(pages: list[dict], counts: str | None = None) -> None:
    seen, rows = set(), []
    for p in pages or []:
        u = p.get("url")
        if not u or u in seen:
            continue
        seen.add(u)
        rows.append(f"- [{esc(p.get('title') or u)}]({u}) · {esc(p.get('domain') or bs._domain(u))}")
    label = f"Sources ({len(rows)} web pages)" if rows else "Sources (reviews)"
    with st.expander(label, expanded=False):
        if counts:
            st.markdown(counts)
        st.markdown("\n".join(rows) if rows else "_No web pages for this section._")


def trend_pages(run) -> list[dict]:
    return [{k: t.get(k) for k in ("title", "url", "domain")} for t in (D(run, "competitors") or {}).get("trends") or []]


def trend_caption(run) -> str:
    links = ", ".join(f"<a href='{esc(p['url'])}'>{esc(p['domain'])}</a>" for p in trend_pages(run)[:4])
    return f'<span class="bs-trend">📈 Trend figures: {TREND_NOTE} · sources: {links or "Tavily Search"}</span>'


def cites_trend(text: str, run) -> bool:
    t = (text or "").lower()
    stems = {p["domain"].split(".")[0] for p in trend_pages(run) if p.get("domain")}
    return any(s and s in t for s in stems) or ("trend" in t and "%" in t)


def review_counts(run) -> str:
    profs = D(run, "profiles") or []
    lines = []
    for p in profs:
        bsrc = (p.get("stats") or {}).get("by_source") or {}
        parts = [f"{src.title()} {v.get('fetched', 0)} fetched / {v.get('with_text', 0)} with text" for src, v in bsrc.items()]
        lines.append(f"- **{esc(p['place']['name'])}**: " + "; ".join(parts))
    return "**Reviews behind this section**\n" + "\n".join(lines) if lines else ""


def reviews_read(run) -> int:
    return sum(v.get("fetched", 0) for p in D(run, "profiles") or []
               for v in ((p.get("stats") or {}).get("by_source") or {}).values())


def _clock(h: float) -> str:
    h24 = int(h) % 24
    return f"{12 if h24 % 12 == 0 else h24 % 12}{':%02d' % int(round((h % 1) * 60)) if h % 1 else ''} {'AM' if h24 < 12 else 'PM'}"


def open_close(s: str | None) -> tuple[float, float] | None:
    """(open, close) in hours from midnight; close may exceed 24 (after midnight)."""
    if not s or "closed" in s.lower():
        return None
    if "24 hours" in s.lower():
        return 0.0, 24.0
    close = bs._close_hour(s)
    first = re.split(r"\s*[–—-]\s*", s.split(",")[0].replace(" ", " ").strip())[0]
    m = re.match(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", first.strip().lower())
    if not m or close is None:
        return None
    h = int(m.group(1)) % 12 + int(m.group(2) or 0) / 60
    ap = m.group(3)
    if ap == "pm" or (ap is None and int(m.group(1)) == 12):
        h += 12 if h < 12 else 0
    elif ap is None and h + 12 < close and close <= 24:
        h += 12
    return h, close


def _km(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


# ---------- text generated from the data ----------

def headline_sentences(run) -> list[str]:
    """3 plain-sentence takeaways from the numbers (Python template, no model)."""
    sig, strat = D(run, "signals") or {}, D(run, "strategy") or {}
    out = []
    tt, cs = sig.get("theme_totals") or {}, sig.get("complaint_share") or []
    theme_opps = [o for o in sig.get("opportunities") or [] if o.get("kind") == "theme"]
    if theme_opps:
        th = theme_opps[0]["label"]
        c = next((x for x in cs if x["theme"] == th), {})
        out.append(f"<b>{esc(th.capitalize())}</b> is the #1 complaint: <b>{tt.get(th, {}).get('neg', 0):,} reviews</b> "
                   f"across <b>{c.get('shops_with_any_complaint', 0)} of {c.get('shops_with_data', 0)}</b> rivals.")
    per = (sig.get("hours_gap") or {}).get("per_day") or {}
    if per:
        wk = per.get("monday") or {}
        we = max(per.get("friday", {}).get("past_10pm", 0), per.get("saturday", {}).get("past_10pm", 0))
        late = tt.get("hours", {}).get("mentions", 0) + (sig.get("segment_totals") or {}).get("studiers/remote workers", 0)
        out.append(f"Only <b>{wk.get('past_10pm', 0)} of {wk.get('shops_reporting', 0)}</b> shops stay open past 10 PM on "
                   f"weeknights ({we} on Fri/Sat), yet reviews mention hours or studying <b>{late} times</b>.")
    pl = sig.get("price_ladder") or {}
    ent = pl.get("entries") or []
    rec = (strat.get("recommended_price") or {}).get("price")
    if len(ent) >= 2:
        s = (f"A {esc(pl.get('benchmark_item') or 'benchmark item')} costs <b>{money(ent[0]['price'])} to "
             f"{money(ent[-1]['price'])}</b> here (median {money(pl.get('median'))})")
        out.append(s + (f"; Block Scout suggests <b>{money(rec)}</b>." if rec else "."))
    elif sig.get("median_owner_reply_rate") is not None:
        out.append(f"Owners reply to a median <b>{sig['median_owner_reply_rate']:.0%}</b> of their reviews.")
    return out[:3]


# ---------- hero ----------

def render_hero(run) -> None:
    if not run:
        html_block('<div class="bs-hero"><span class="bs-pill" style="background:#2A2F3D;color:#C9CDD6">Ready</span>'
                   '<div class="bs-hero-pos">Set a concept and a neighborhood in the sidebar, then press <b>Run</b>. '
                   'Demo mode replays the latest saved run with no API calls.</div></div>')
        return
    strat, comp, sig = D(run, "strategy") or {}, D(run, "competitors") or {}, D(run, "signals") or {}
    label, color = VERDICT.get(strat.get("verdict"), ("Scouting…", "#2A2F3D"))
    text_color = "#0B0D12" if strat.get("verdict") in VERDICT else "#C9CDD6"
    pos = first_sentence(strat.get("positioning")) or f"Scouting {esc(run.get('concept'))} in {esc(run.get('area'))}…"
    conf = f'<span class="bs-muted" style="margin-left:10px">confidence: {esc(strat.get("confidence"))}</span>' if strat.get("confidence") else ""
    rec = (strat.get("recommended_price") or {}).get("price")
    kpis = [("Rivals mapped", f"{len(comp.get('universe') or []):,}" if comp else "…", ""),
            ("Reviews read", f"{reviews_read(run):,}" if D(run, "profiles") else "…", ""),
            ("Median price", money((sig.get("price_ladder") or {}).get("median")) if sig else "…", ""),
            ("Our price", money(rec) if rec else "…", "teal")]
    chips = "".join(f'<div class="bs-kpi {c}"><b>{esc(v)}</b><span>{esc(k)}</span></div>' for k, v, c in kpis)
    html_block(f'<div class="bs-hero"><span class="bs-muted">{esc(run.get("concept"))} · {esc(run.get("area"))}, Seattle'
               f' · {esc(run.get("as_of"))}</span><br><span class="bs-pill" style="background:{color};color:{text_color}">'
               f'{esc(label)}</span>{conf}<div class="bs-hero-pos">{esc(pos)}</div><div class="bs-kpis">{chips}</div></div>')


# ---------- charts ----------

def place_labels(points: list[tuple[str, float, float]], x_dom, y_dom, width: float = 600, height: float = 380,
                 log_x: bool = True, char_w: float = 6.8, obstacles: list[tuple[float, float]] | None = None) -> list[dict]:
    """Greedy label placement: try 8 offsets around each point, keep the first that hits no other label or dot."""
    def px(x, y):
        fx = ((math.log10(x) - math.log10(x_dom[0])) / (math.log10(x_dom[1]) - math.log10(x_dom[0]))) if log_x \
            else (x - x_dom[0]) / (x_dom[1] - x_dom[0])
        return fx * width, (y_dom[1] - y) / (y_dom[1] - y_dom[0]) * height

    def hit(a, b):
        return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])

    every = obstacles if obstacles is not None else [(x, y) for _, x, y in points]
    dots = [(cx - 7, cy - 7, cx + 7, cy + 7) for cx, cy in (px(x, y) for x, y in every)]
    cands = [(9, 0, "left"), (-9, 0, "right"), (9, -14, "left"), (9, 14, "left"), (-9, -14, "right"),
             (-9, 14, "right"), (9, -28, "left"), (9, 28, "left")]
    placed, out = [], []
    for name, x, y in sorted(points, key=lambda t: -t[2]):
        cx, cy = px(x, y)
        w, h = char_w * len(name), 15
        choice = None
        for dx, dy, al in cands:
            x0 = cx + dx if al == "left" else cx + dx - w
            rect = (x0, cy + dy - h / 2, x0 + w, cy + dy + h / 2)
            if x0 < -4 or rect[2] > width + 4:
                continue
            if any(hit(rect, b) for b in placed) or any(hit(rect, d) for d in dots):
                continue
            choice = (dx, dy, al, rect)
            break
        if choice is None:
            dx, dy, al = cands[0]
            choice = (dx, dy, al, (cx + dx, cy - h / 2, cx + dx + w, cy + h / 2))
        placed.append(choice[3])
        out.append({"name": name, "x": x, "y": y, "dx": choice[0], "dy": choice[1], "align": choice[2]})
    return out


def quadrant_chart(uni: list[dict], sig: dict) -> None:
    qmap = {n: q for q, names in (sig.get("quadrants") or {}).items() for n in names}
    rows = [{"name": p["name"], "label": p["name"][:20], "rating": p["rating"], "reviews": p["review_count"],
             "quadrant": qmap.get(p["name"], "n/a")}
            for p in uni if p.get("rating") is not None and p.get("review_count")]
    df = pd.DataFrame(rows)
    mr, mc = sig["median_rating"], sig["median_review_count"]
    rmin, rmax, cmin, cmax = df.rating.min(), df.rating.max(), df.reviews.min(), df.reviews.max()
    x = alt.X("reviews:Q", scale=alt.Scale(type="log", domain=[cmin * 0.8, cmax * 1.25]), title="Google reviews (log scale)")
    y = alt.Y("rating:Q", scale=alt.Scale(domain=[rmin - 0.15, rmax + 0.1]), title="Google rating")
    base = alt.Chart(df).encode(x=x, y=y)
    pts = base.mark_circle(size=140, opacity=.9).encode(
        color=alt.Color("quadrant:N", scale=alt.Scale(domain=QUADS, range=[QHEX[q] for q in QUADS]),
                        legend=alt.Legend(orient="bottom", title=None)),
        tooltip=["name", "rating", "reviews", "quadrant"])
    deep = {p["name"] for p in uni if p.get("deep")}
    med = pd.DataFrame({"x": [mc], "y": [mr]})
    rules = (alt.Chart(med).mark_rule(strokeDash=[4, 4], color=MUTED).encode(x="x:Q")
             + alt.Chart(med).mark_rule(strokeDash=[4, 4], color=MUTED).encode(y="y:Q"))
    lo_x, hi_x = math.sqrt(cmin * mc), math.sqrt(mc * cmax)
    lo_y, hi_y = rmin - 0.1, rmax + 0.05
    ql = pd.DataFrame([{"x": hi_x, "y": hi_y, "q": "Leaders"}, {"x": lo_x, "y": hi_y, "q": "Hidden gems"},
                       {"x": hi_x, "y": lo_y, "q": "Vulnerable incumbents"}, {"x": lo_x, "y": lo_y, "q": "Strugglers"}])
    qtext = alt.Chart(ql).mark_text(fontWeight="bold", opacity=.45, fontSize=12).encode(
        x="x:Q", y="y:Q", text="q:N", color=alt.Color("q:N", scale=alt.Scale(domain=QUADS, range=[QHEX[q] for q in QUADS]), legend=None))
    x_dom, y_dom = (cmin * 0.8, cmax * 1.25), (rmin - 0.15, rmax + 0.1)
    labels = None
    for lab in place_labels([(r.label, r.reviews, r.rating) for r in df[df.name.isin(deep)].itertuples()], x_dom, y_dom,
                            obstacles=list(zip(df.reviews, df.rating))):
        layer = alt.Chart(pd.DataFrame([lab])).mark_text(align=lab["align"], dx=lab["dx"], dy=lab["dy"], fontSize=13,
                                                          color="#D6DAE2").encode(x=alt.X("x:Q", scale=alt.Scale(type="log")),
                                                                                  y="y:Q", text="name:N")
        labels = layer if labels is None else labels + layer
    chart = pts + rules + qtext + (labels if labels is not None else pts)
    show_chart(chart.properties(height=380), key=ckey("quadrant"))


def market_map(uni: list[dict], sig: dict, profs: list[dict]) -> None:
    qmap = {n: q for q, names in (sig.get("quadrants") or {}).items() for n in names}
    price = {p["place"]["name"]: (p.get("menu") or {}).get("benchmark_price") for p in profs}
    rows = []
    for p in uni:
        if p.get("lat") is None or p.get("lng") is None:
            continue
        bp = price.get(p["name"])
        rows.append({"name": p["name"], "lat": p["lat"], "lng": p["lng"], "rating": stars(p.get("rating") or p.get("yelp_rating")),
                     "price": money(bp) if bp else (p.get("yelp_price") or "n/a"),
                     "color": QRGB.get(qmap.get(p["name"])), "rc": p.get("review_count") or 0})
    df = pd.DataFrame(rows)
    lo, hi = math.sqrt(df.rc.min()), math.sqrt(max(df.rc.max(), 1))
    df["radius"] = [25 + 45 * ((math.sqrt(c) - lo) / (hi - lo) if hi > lo else 0.5) for c in df.rc]
    layer = pdk.Layer("ScatterplotLayer", data=df, get_position="[lng, lat]", get_fill_color="color",
                      get_radius="radius", pickable=True, opacity=0.8, stroked=True,
                      get_line_color=[255, 255, 255], line_width_min_pixels=1)
    view = pdk.ViewState(latitude=float(df.lat.mean()), longitude=float(df.lng.mean()), zoom=14)
    st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view,
                             tooltip={"text": "{name}\n{rating}\nPrice {price}"}), key=ckey("map"))


def price_ladder(sig: dict, strat: dict) -> None:
    pl = sig.get("price_ladder") or {}
    entries = pl.get("entries") or []
    if not entries:
        empty_state("No verified menu prices found.")
        return
    df = pd.DataFrame([{"name": e["name"][:26], "price": e["price"], "item": e.get("item"),
                        "source": "delivery app (likely marked up)" if e.get("likely_marked_up") else (e.get("price_source") or "n/a")}
                       for e in entries])
    bars = alt.Chart(df).mark_bar(cornerRadiusEnd=4).encode(
        y=alt.Y("name:N", sort="x", title=None), x=alt.X("price:Q", title="Price ($)"),
        color=alt.Color("source:N", legend=alt.Legend(orient="bottom", title=None)),
        tooltip=["name", "item", alt.Tooltip("price:Q", format="$.2f"), "source"])
    txt = bars.mark_text(align="left", dx=3).encode(text=alt.Text("price:Q", format="$.2f"), color=alt.value(TEXT))
    layers = bars + txt
    lines = [{"x": pl.get("median"), "label": f"median {money(pl.get('median'))}", "c": MUTED}]
    rec = (strat or {}).get("recommended_price") or {}
    if rec.get("price"):
        lines.append({"x": rec["price"], "label": f"ours {money(rec['price'])}", "c": TEAL})
    lines = sorted((ln for ln in lines if ln["x"] is not None), key=lambda ln: ln["x"])
    for i, ln in enumerate(lines):
        d = pd.DataFrame([ln])
        left = len(lines) > 1 and i == 0
        layers += alt.Chart(d).mark_rule(strokeDash=[5, 3], color=ln["c"], size=2).encode(x="x:Q")
        layers += alt.Chart(d).mark_text(dy=-10, align="right" if left else "left", dx=-5 if left else 5,
                                         color=ln["c"], fontWeight="bold").encode(x="x:Q", y=alt.value(0), text="label:N")
    show_chart(layers.properties(height=40 + 32 * len(df)), key=ckey("ladder"))
    for n in pl.get("no_price") or []:
        st.caption(f"{n['name']}: {n.get('note')}")


def busiest_day(sig: dict) -> str | None:
    per = (sig.get("hours_gap") or {}).get("per_day") or {}
    if not per:
        return None
    pref = ["friday", "saturday", "thursday", "sunday", "wednesday", "tuesday", "monday"]
    return max(pref, key=lambda d: (per.get(d, {}).get("past_10pm", 0), -pref.index(d)))


def hours_timeline(uni: list[dict], sig: dict) -> None:
    day = busiest_day(sig)
    if not day:
        empty_state("No opening hours reported.")
        return
    rows = []
    for p in uni:
        oc = open_close((p.get("hours_week") or {}).get(day))
        if oc:
            rows.append({"name": p["name"][:24], "open": oc[0], "close": oc[1],
                         "hours": f"{_clock(oc[0])} - {_clock(oc[1])}", "late": "open past 10 PM" if oc[1] > 22 else "closes by 10 PM"})
    if not rows:
        empty_state(f"No shop reports hours for {day.title()}.")
        return
    df = pd.DataFrame(rows)
    axis = alt.Axis(values=list(range(6, 27, 2)), labelExpr="(datum.value % 12 == 0 ? 12 : datum.value % 12) + (datum.value % 24 < 12 ? ' AM' : ' PM')")
    bars = alt.Chart(df).mark_bar(cornerRadius=3).encode(
        y=alt.Y("name:N", sort=alt.EncodingSortField("close", order="descending"), title=None),
        x=alt.X("open:Q", scale=alt.Scale(domain=[6, 26]), axis=axis, title=None), x2="close:Q",
        color=alt.Color("late:N", scale=alt.Scale(domain=["open past 10 PM", "closes by 10 PM"], range=[TEAL, GRAY]),
                        legend=alt.Legend(orient="bottom", title=None)),
        tooltip=["name", "hours"])
    ten = alt.Chart(pd.DataFrame({"x": [22]})).mark_rule(color=RED, strokeDash=[4, 3], size=2).encode(x="x:Q")
    show_chart((bars + ten).properties(height=24 * len(df) + 40), key=ckey("hours"))


def pain_heatmap(sig: dict) -> None:
    rows, order = [], []
    for row in sig.get("pain_matrix") or []:
        order.append(row["theme"])
        for c in row["cells"]:
            q = c.get("quote") or {}
            rows.append({"theme": row["theme"], "rival": c["competitor"][:22], "value": c["value"], "count": c["count"],
                         "praise": c.get("pos", 0), "complaints": c.get("neg", 0),
                         "quote": (q.get("quote") or "")[:160], "date": (q.get("iso_date") or "")[:10], "source": q.get("source") or ""})
    if not rows:
        empty_state("No theme data yet.")
        return
    df = pd.DataFrame(rows)
    enc = {"x": alt.X("rival:N", title=None, axis=alt.Axis(labelAngle=-25, labelLimit=160)),
           "y": alt.Y("theme:N", sort=order, title=None)}
    rect = alt.Chart(df).mark_rect(stroke=BG, strokeWidth=2).encode(
        **enc, color=alt.Color("value:N", scale=alt.Scale(domain=["praised", "mixed", "complained", "no data"],
                                                          range=[GREEN, AMBER, RED, GRAY]),
                               legend=alt.Legend(orient="bottom", title=None)),
        tooltip=["rival", "theme", "value", "count", "praise", "complaints", "quote", "date", "source"])
    txt = alt.Chart(df).transform_filter("datum.count > 0").mark_text(fontSize=11, color="#0B0D12").encode(**enc, text="count:Q")
    show_chart((rect + txt).properties(height=34 * len(order) + 60), key=ckey("pain"))


def segments_chart(sig: dict) -> None:
    seg = sig.get("segment_totals") or {}
    if not seg:
        empty_state("No customer segments found in the reviews.")
        return
    sdf = pd.DataFrame([{"segment": k, "mentions": v} for k, v in seg.items()])
    show_chart(alt.Chart(sdf).mark_bar(color=TEAL, cornerRadiusEnd=3).encode(
        y=alt.Y("segment:N", sort="-x", title=None), x=alt.X("mentions:Q", title=None),
        tooltip=["segment", "mentions"]).properties(height=30 * len(sdf) + 40), key=ckey("segments"))


# ---------- tab: Overview ----------

def render_overview(run) -> None:
    sig, comp, profs = D(run, "signals") or {}, D(run, "competitors") or {}, D(run, "profiles") or []
    sentences = headline_sentences(run)
    if sentences:
        section("Headline insights")
        for col, s in zip(st.columns(len(sentences)), sentences):
            col.markdown(f'<div class="bs-insight">{s}</div>', unsafe_allow_html=True)
    elif not comp:
        empty_state("The overview fills in as the run lands.")
        return
    if sig and comp.get("universe"):
        section("Where the rivals are", "Google Maps (SerpApi) · Python quadrants")
        how("each bubble is a shop; size = Google review count, color = quadrant (same colors as the Competition chart).")
        safe("Map", market_map, comp["universe"], sig, profs)
        so_what(map_so_what(comp["universe"]))
    with st.expander("How to read this report"):
        st.markdown("- **Overview** gives the answer; **Competition, Customers, Gaps and Plan** show the evidence.\n"
                    "- Color means the same everywhere: green = praised or good, amber = mixed or watch, red = complaint "
                    "or risk, teal = what Block Scout recommends, gray = no data.\n"
                    "- Every quote is verbatim from a Google or Yelp review, and every web claim links to its page "
                    "under **Sources**.")
    safe("How this report was built", render_built, run)


def map_so_what(uni: list[dict]) -> str | None:
    pts = [(p["lat"], p["lng"]) for p in uni if p.get("lat") is not None and p.get("lng") is not None]
    if len(pts) < 2:
        return None
    c = (statistics.mean(p[0] for p in pts), statistics.mean(p[1] for p in pts))
    far = max(_km(c, p) for p in pts)
    ave = sum(1 for p in uni if re.search(r"university w(a)?y", (p.get("address") or "").lower()))
    s = f"All <b>{len(pts)}</b> shops sit within <b>{far:.1f} km</b> of the center of the cluster"
    return s + (f"; <b>{ave}</b> are on University Way NE (the Ave)." if ave else ".")


# ---------- tab: Competition ----------

def rival_expander(p: dict, rw: dict) -> None:
    pl, a, s, m = p["place"], p.get("analysis") or {}, p.get("stats") or {}, p.get("menu") or {}
    status = rw.get("status", "n/a")
    with st.expander(f"{pl['name']} · {status} · Google {stars(pl.get('rating'))} · {n_reviews(pl.get('review_count'))}"):
        html_block(badge(status, STATUS_COLOR.get(status, "gray"), GLOSSARY.get(status))
                   + badge(pl.get("quadrant") or rw.get("quadrant") or "n/a", "sky", GLOSSARY.get(pl.get("quadrant") or rw.get("quadrant") or ""))
                   + "".join(badge(f"{t['keyword']} ({t['mentions']})", "teal") for t in a.get("known_for") or []))
        if a.get("summary"):
            st.markdown(f"**Positioning (from reviews):** {a['summary']}")
        c1, c2, c3, c4 = st.columns(4)
        last = s.get("last30_avg")
        c1.metric("Google rating", stars(pl.get("rating")), help=n_reviews(pl.get("review_count")))
        c2.metric(f"Last 30 days (n={s.get('last30_count', 0)})", "n/a" if last is None else f"{last:.1f}",
                  delta=None if last is None or pl.get("rating") is None else round(last - pl["rating"], 1))
        c3.metric("Owner reply rate", "n/a" if s.get("owner_response_rate") is None else f"{s['owner_response_rate']:.0%}")
        c4.metric("Benchmark price", money(m.get("benchmark_price")), help=m.get("price_note") or (m.get("price_source") or ""))
        if m.get("signature_items"):
            st.markdown("**Signature items:** " + ", ".join(
                f"{esc(i['name'])}" + (f" ({money(i['price'])})" if i.get("price") else "") for i in m["signature_items"]))
        hw = pl.get("hours_week") or {}
        if hw:
            st.markdown("**Hours:** " + " · ".join(f"{d[:3].title()} {esc(h)}" for d, h in hw.items()))
        pc, cc = st.columns(2)
        for col, title, items in ((pc, "Pros", a.get("pros") or []), (cc, "Cons", a.get("cons") or [])):
            col.markdown(f"**{title}**")
            for it in items[:4]:
                q = (f'<span class="bs-quote">"{esc(it["quote"])}"</span> <span class="bs-muted">'
                     f'{esc((it.get("iso_date") or "")[:10])} · {esc(it.get("source"))}</span>') if it.get("quote") else ""
                col.markdown(f"{badge(it['theme'], 'green' if title == 'Pros' else 'red')} ×{it['count']}<br>{q}",
                             unsafe_allow_html=True)


def render_competition(run) -> None:
    comp = D(run, "competitors")
    if not comp:
        empty_state("Competitors appear here once the market is mapped.")
        return
    profs, sig, strat = D(run, "profiles") or [], D(run, "signals") or {}, D(run, "strategy") or {}
    uni = comp.get("universe") or []
    section("Who am I up against?", "Google Maps + Yelp (SerpApi) · Tavily List / Entity · Python")
    if sig:
        qmap = {n: q for q, names in (sig.get("quadrants") or {}).items() for n in names}
        html_block('<div class="bs-h3">Rating x review volume</div>')
        how("each dot is a shop: further right = more Google reviews, higher = better rating. Dashed lines are the "
            "market medians. " + " ".join(f'<span class="bs-chip" title="{esc(GLOSSARY[q])}"><span style="color:{QHEX[q]}">'
                                           f'●</span>{q}{tip(q)}</span>' for q in QUADS))
        safe("Quadrant", quadrant_chart, uni, sig)
        leaders = (sig.get("quadrants") or {}).get("Leaders") or []
        vul = [p["name"] for p in uni if p.get("deep") and qmap.get(p["name"]) == "Vulnerable incumbents"]
        so_what(f"<b>{len(leaders)} Leaders</b> hold the top right. "
                + (f"<b>{esc(', '.join(vul))}</b> {'has' if len(vul) == 1 else 'have'} many reviews but a below-median "
                   "rating: those customers are the easiest to win." if vul else "No big shop is clearly under-rated."))
        l, r = st.columns(2)
        with l:
            pl = sig.get("price_ladder") or {}
            html_block(f'<div class="bs-h3">Price ladder · {esc(pl.get("benchmark_item") or "benchmark item")}</div>')
            how("each bar is the menu price of the same drink at one rival; dashed lines mark the market median and our price.")
            safe("Price ladder", price_ladder, sig, strat)
            so_what(ladder_so_what(pl, strat))
        with r:
            day = busiest_day(sig)
            html_block(f'<div class="bs-h3">Hours on {esc((day or "").title())}</div>')
            how(f"each bar is a shop's opening hours on {esc((day or '').title())}, the busiest late night; the red line is 10 PM.")
            safe("Hours", hours_timeline, uni, sig)
            so_what(hours_so_what(sig, day))
    coming = comp.get("coming_soon") or []
    html_block('<div class="bs-h3">Coming soon</div>')
    if coming:
        html_block('<div class="bs-card">' + "".join(
            f"<b>{esc(c['name'])}</b>: {esc(c.get('what'))} · {esc(c.get('date'))} · "
            f"<a href='{esc(c.get('source_url'))}'>source</a><br>" for c in coming) + "</div>")
    else:
        empty_state("No new openings found in the past year (Tavily news)")
    if profs:
        html_block('<div class="bs-h3">Rival profiles</div>')
        rw = {r["name"]: r for r in sig.get("rival_watch") or []}
        for p in profs:
            safe(p["place"]["name"], rival_expander, p, rw.get(p["place"]["name"], {}))
    menu_pages = [x for p in profs for x in (p.get("menu") or {}).get("sources") or []]
    sources_box((comp.get("sources") or []) + menu_pages, review_counts(run))


def ladder_so_what(pl: dict, strat: dict) -> str | None:
    ent, med = pl.get("entries") or [], pl.get("median")
    rec = (strat.get("recommended_price") or {}).get("price")
    if not ent or med is None:
        return None
    s = ""
    if rec:
        d = rec - med
        s = f"Our <b>{money(rec)}</b> sits <b>{money(abs(d))} {'below' if d < 0 else 'above'}</b> the {money(med)} median. "
    dl = sum(1 for e in ent if e.get("likely_marked_up"))
    if dl:
        s += f"{dl} of the {len(ent)} prices come from delivery apps and likely run high."
    return s or None


def hours_so_what(sig: dict, day: str | None) -> str | None:
    per = (sig.get("hours_gap") or {}).get("per_day") or {}
    if not day or day not in per:
        return None
    wk = per.get("monday") or {}
    return (f"Only <b>{per[day]['past_10pm']} of {per[day]['shops_reporting']}</b> shops are open past 10 PM on "
            f"{day.title()}, and <b>{wk.get('past_10pm', 0)}</b> on weeknights.")


# ---------- tab: Customers ----------

def render_customers(run) -> None:
    sig = D(run, "signals")
    if not sig:
        empty_state("Customer themes appear once the reviews are read.")
        return
    section("What do customers love and hate here?", "Google + Yelp reviews (SerpApi) · Claude theme tagging · Python counts")
    l, r = st.columns([3, 1])
    cs = sig.get("complaint_share") or []
    with l:
        html_block('<div class="bs-h3">Pain matrix</div>')
        how("rows are review themes, columns are rivals. Color = what customers say (green praised, amber mixed, "
            "red complained, gray no data); the number = mentions. Hover a cell for a verbatim quote.")
        safe("Pain matrix", pain_heatmap, sig)
        wide = [c for c in cs if c["share"] >= 0.5]
        stakes = [t for t, v in (sig.get("theme_totals") or {}).items() if v["mentions"] and v["neg"] / v["mentions"] <= 0.2]
        top = cs[0] if cs else None
        so_what((f"<b>{esc(top['theme'].capitalize())}</b> draws repeat complaints at <b>{top['shops_complaining']} of "
                 f"{top['shops_with_data']}</b> rivals. " if top and top["share"] else "")
                + (f"Table stakes (praised almost everywhere): {esc(', '.join(stakes))}." if stakes else ""))
        if not wide:
            st.caption("No theme draws repeat complaints at half the shops or more.")
    with r:
        html_block('<div class="bs-h3">Who comes here</div>')
        how("how often each customer group shows up in reviews.")
        safe("Segments", segments_chart, sig)
        seg = sig.get("segment_totals") or {}
        if len(seg) >= 2:
            (a, na), (b, nb) = list(seg.items())[:2]
            so_what(f"<b>{esc(a)}</b> and <b>{esc(b)}</b> make up <b>{(na + nb) / sum(seg.values()):.0%}</b> of segment mentions.")
    sources_box([], review_counts(run))


# ---------- tab: Gaps ----------

def render_gaps(run) -> None:
    an = D(run, "analysis")
    if not an:
        empty_state("Gaps appear once the analysis lands.")
        return
    section("Where's the gap?", "Python opportunity scores · Claude (Sonnet) · Tavily Search (trends)")
    if an.get("error"):
        st.warning(f"Analysis failed: {an['error']}")
        return
    gaps = an.get("gaps") or []
    how(f"cards are ranked by opportunity score{tip('Opportunity score')} = demand mentions x share of shops failing it.")
    top = max((g.get("score") or 0 for g in gaps), default=1) or 1
    cols = st.columns(min(3, max(len(gaps), 1)))
    for i, g in enumerate(gaps):
        with cols[i % len(cols)]:
            html_block(f'<div class="bs-card"><span class="bs-muted">#{i + 1} · score {g.get("score")}</span>'
                       f'<div class="bs-big">{esc(g.get("number"))}</div><b>{esc(g.get("gap"))}</b></div>')
            st.progress(min(1.0, (g.get("score") or 0) / top))
            st.markdown(f"**The play:** {g.get('how_to_win')}")
            with st.expander("Evidence"):
                st.write(g.get("evidence"))
    if not gaps:
        empty_state("No gap stood out in this market.")
    gap_card = {c["question"]: c for c in an.get("insight_cards") or []}.get("Where's the gap?") or {}
    so_what(esc(gap_card.get("so_what")) if gap_card.get("so_what") else None)
    l, r = st.columns(2)
    with l:
        html_block('<div class="bs-h3">Customers are asking for</div>')
        for w in an.get("wishes") or []:
            n = w.get("count") or 1
            html_block(f"{badge(f'{n}x', 'sky')} <b>{esc(w['wish'])}</b><br>"
                       f'<span class="bs-quote">"{esc(w["quote"])}"</span>')
        if not an.get("wishes"):
            empty_state("No explicit wishes found in the reviews.")
    with r:
        html_block('<div class="bs-h3">Menu gaps and trends</div>')
        mg = an.get("menu_gaps") or []
        if mg:
            n_deep = len(D(run, "profiles") or []) or 6
            for m in mg:
                k = m.get("offered_by_count") or 0
                html_block(f'<div style="margin-bottom:10px">{badge(f"{k} of {n_deep} rivals", "red" if k == 0 else "amber" if k <= 1 else "gray")}'
                           f'<b>{esc(m["item_or_option"])}</b><br><span class="bs-muted">{esc(m.get("demand_evidence"))}</span></div>')
        else:
            empty_state("No menu gaps found.")
        html_block(trend_caption(run))
    sources_box(trend_pages(run), review_counts(run))


# ---------- tab: Plan ----------

def play_card(wp: dict, run) -> None:
    lane = wp.get("lane") or "n/a"
    tags = badge(lane, LANE_COLOR.get(lane, "gray"))
    if wp.get("label") == "Claude's idea" or wp.get("play_id") is None:
        tags += badge("Claude's idea", "violet")
    elif wp.get("label") == "Wildcard" or wp.get("wildcard"):
        tags += badge("Wildcard", "amber")
    else:
        tags += badge(f"Playbook #{wp.get('play_id')}", "teal")
    note = f"<br>{trend_caption(run)}" if wp.get("play_id") == 8 or cites_trend(wp.get("why_now"), run) else ""
    html_block(f'<div class="bs-card">{tags}<h4 style="margin:4px 0">{esc(wp.get("play"))}</h4>'
               f'<b>Why now:</b> {esc(wp.get("why_now"))}{note}<br><b>What to do:</b> {esc(wp.get("what_to_do"))}<br>'
               f'<span class="bs-muted">KPI: {esc(wp.get("kpi"))}</span></div>')


def render_plan(run) -> None:
    strat = D(run, "strategy")
    if not strat:
        empty_state("The plan appears once the strategy lands.")
        return
    section("Should I open, and how?", "Claude (Opus) on the analysis, signals and play catalog")
    if strat.get("error"):
        st.warning(f"Strategy failed: {strat['error']}")
        return
    rp, ts = strat.get("recommended_price") or {}, strat.get("target_segment") or {}
    c1, c2 = st.columns([1, 2])
    c1.markdown(f'<div class="bs-card"><span class="bs-muted">Recommended price · {esc(rp.get("item", ""))}</span>'
                f'<div class="bs-big" style="color:{TEAL};font-size:2rem">{money(rp.get("price"))}</div>'
                f'<span class="bs-muted">{esc(rp.get("rationale"))}</span></div>', unsafe_allow_html=True)
    c2.markdown(f"**Target segment: {esc(ts.get('segment'))}**  \n{esc(ts.get('why'))}  \n"
                f"<span class='bs-muted'>Evidence: {esc(ts.get('evidence'))}</span>", unsafe_allow_html=True)
    html_block('<div class="bs-h3">Marketing mix</div>')
    mix = strat.get("marketing_mix") or {}
    for col, k in zip(st.columns(4), ("product", "price", "place", "promotion")):
        col.markdown(f'<div class="bs-card"><b>{k.title()}</b><br>{esc(mix.get(k))}</div>', unsafe_allow_html=True)
    errc = (D(run, "analysis") or {}).get("errc") or {}
    if errc:
        html_block(f'<div class="bs-h3">Eliminate · Reduce · Raise · Create {tip("ERRC")}</div>')
        how("hover an item for its evidence.")
        for row in (("eliminate", "reduce"), ("raise", "create")):
            for col, k in zip(st.columns(2), row):
                items = "".join(f'<li><span title="{esc(i.get("evidence"))}" style="border-bottom:1px dotted #777">'
                                f'{esc(i.get("item"))}</span></li>' for i in errc.get(k) or [])
                col.markdown(f'<div class="bs-card"><b>{k.title()}</b><ul style="margin:4px 0 0 0">{items}</ul></div>',
                             unsafe_allow_html=True)
    html_block('<div class="bs-h3">Win plays</div>')
    wps = strat.get("win_plays") or []
    if not wps:
        empty_state("No plays returned.")
    cols = st.columns(2)
    for i, wp in enumerate(wps):
        with cols[i % 2]:
            play_card(wp, run)
    l, r = st.columns(2)
    with l:
        html_block('<div class="bs-h3">Why</div>')
        for x in strat.get("reasons") or []:
            st.markdown(f"- {x}")
            if cites_trend(x, run):
                html_block(trend_caption(run))
    with r:
        html_block('<div class="bs-h3">Risks</div>')
        for x in strat.get("risks") or []:
            st.markdown(f"- {x}")
    cal = [{"title": c["name"], "url": c["source_url"], "domain": bs._domain(c["source_url"])}
           for c in plays.LOCAL_CALENDAR if c.get("source_url")]
    sources_box(cal + trend_pages(run), "Calendar and trend sources behind the plays.")


# ---------- how it was built ----------

def render_built(run) -> None:
    u = run.get("usage")
    if not u:
        return
    comp, profs = D(run, "competitors") or {}, D(run, "profiles") or []
    uni = comp.get("universe") or []
    section("How this report was built")
    by = {}
    for p in profs:
        for src, v in ((p.get("stats") or {}).get("by_source") or {}).items():
            by.setdefault(src, [0, 0])
            by[src][0] += v.get("fetched", 0)
            by[src][1] += v.get("with_text", 0)
    urls = {x.get("url") for x in comp.get("sources") or []} | {x.get("url") for p in profs for x in (p.get("menu") or {}).get("sources") or []}
    s, t = u.get("serpapi") or {}, u.get("tavily") or {}
    presence = {k: sum(1 for p in uni if p.get("presence") == k) for k in ("Google + Yelp", "Google only", "Yelp only")}
    c1, c2, c3 = st.columns(3)
    c1.markdown(f"**Rivals found:** {len(uni)} ({presence['Google + Yelp']} on Google and Yelp, {presence['Google only']} Google only, "
                f"{presence['Yelp only']} Yelp only); deep set of {len(profs)}")
    c1.markdown("**Reviews read:** " + "; ".join(f"{k.title()} {v[0]:,} ({v[1]:,} with text)" for k, v in by.items()))
    c2.markdown(f"**Web pages read by Tavily:** {len(urls - {None})}")
    c2.markdown(f"**Calls:** SerpApi {s.get('calls_this_run')} live / {s.get('cached_this_run')} cached · "
                f"Tavily {t.get('live')} live / {t.get('cached')} cached ({t.get('credits')} credits)  \n"
                + "  \n".join(f"Claude {m}: {v['calls']} calls, {v['input_tokens']:,} in / {v['output_tokens']:,} out tokens"
                              for m, v in (u.get("claude") or {}).items())
                + "  \n_Cached calls cost nothing and are not counted as live._")
    c3.markdown("**Tavily skills used:** List (best-of search, kept only pages naming a rival) · Entity (menu search + "
                "extract per rival) · Search (openings news, trends) · Monitor (Check rivals now, in Run your business)")
    c3.markdown(f"**Time:** {u.get('seconds')} s · " + ", ".join(f"{k} {v}s" for k, v in (run.get("timings") or {}).items()))


# ---------- run your business ----------

def coming_up(as_of: date) -> None:
    items = plays.calendar_within(as_of, 30)
    html_block('<div class="bs-h3">Coming up (next 30 days)</div>')
    if not items:
        empty_state("Nothing in the local calendar for the next 30 days.")
        return
    for col, c in zip(st.columns(len(items)), items):
        when = (f"ongoing until {c['end']}" if c.get("end") and c["status"] == "ongoing"
                else "in season" if c.get("recurring_months") else f"{c['start']} · in {c['days_until']} days")
        link = f"<a href='{esc(c['source_url'])}'>source</a>" if c.get("source_url") else "<span class='bs-muted'>seasonal pattern</span>"
        col.markdown(f'<div class="bs-card"><span class="bs-muted">{esc(when)}</span><br><b>{esc(c["name"])}</b><br>'
                     f'{esc(c.get("demand_effect"))}<br>{link}</div>', unsafe_allow_html=True)


def rival_card(r: dict) -> None:
    status = r.get("status") or "n/a"
    n = r.get("last_30d_text_count") if status in ("Rough patch", "Early warning") else r.get("last_30d_count")
    html_block(f"<b>{esc(r['name'])}</b><br>{badge(f'{status} · n={n or 0}', STATUS_COLOR.get(status, 'gray'), GLOSSARY.get(status))}")
    last, overall = r.get("last_30d_rating"), r.get("rating")
    c1, c2 = st.columns(2)
    c1.metric("Last 30 days", "n/a" if last is None else f"{last:.1f}",
              delta=None if last is None or overall is None else f"{last - overall:+.1f} vs {overall}")
    c2.metric("New in 7 days", r.get("new_last_7d", 0))
    st.caption(f"Owner reply rate: {'n/a' if r.get('reply_rate') is None else format(r['reply_rate'], '.0%')} · "
               f"{r.get('status_reason') or ''}")
    low = r.get("newest_low_review")
    if low:
        html_block(f'<span class="bs-quote">"{esc(low["quote"])}"</span><br><span class="bs-muted">'
                   f'{esc((low.get("iso_date") or "")[:10])} · {int(low.get("rating") or 0)} star · {esc(low.get("source"))}</span>')
    else:
        st.caption("No recent 1-2 star quote.")


def move_card(m: dict) -> None:
    lane = m.get("lane") or (plays.PLAY_BY_ID.get(m.get("play_id")) or {}).get("lane") or "n/a"
    tags = badge(lane, LANE_COLOR.get(lane, "gray")) + (
        badge("Claude's idea", "violet") if m.get("play_id") is None else badge(f"Playbook #{m['play_id']}", "teal"))
    html_block(f'{tags}<h4 style="margin:4px 0">{esc(m.get("move"))}</h4><b>Why now:</b> {esc(m.get("why_now"))}<br>'
               f'<b>When:</b> {esc(m.get("when"))}')
    st.markdown("**Instagram caption**")
    st.code(m.get("promo_copy") or "", language=None, wrap_lines=True)
    html_block(f'<div class="bs-card" style="text-align:center;font-size:1.15rem;font-weight:700">'
               f'{esc(m.get("in_store_sign"))}</div><span class="bs-muted">KPI: {esc(m.get("kpi"))}</span>')


def render_check(res: dict) -> None:
    st.markdown(f"**Checked at {esc(res.get('checked_at'))}**")
    for n in res.get("notes") or []:
        st.caption(n)
    news = res.get("news") or []
    new_news = [x for x in news if x.get("new")]
    st.markdown(f"**News this week** ({len(news)} found, {len(new_news)} new) · Tavily Monitor")
    for x in sorted(news, key=lambda x: not x.get("new")):
        html_block((badge("NEW", "red") if x.get("new") else badge("seen", "gray"))
                   + f"<b>{esc(x['rival'])}</b>: <a href='{esc(x['url'])}'>{esc(x.get('title'))}</a> "
                   f"<span class='bs-muted'>{esc(x.get('domain'))} · {esc(x.get('published_date') or 'date n/a')}</span>")
    if not news:
        st.caption("No news naming these rivals in the past week.")


def render_operate(run) -> None:
    sig = D(run, "signals")
    if not sig:
        empty_state("Run a scout first (sidebar). This tab is built from the same run.")
        return
    st.subheader("You've opened. Here's your rivals' week.")
    src_badge("Rival watch: Google + Yelp reviews (SerpApi) · moves: Claude (Opus) · calendar: UW, KIRO 7")
    as_of = date.fromisoformat(run.get("as_of") or date.today().isoformat())
    safe("Coming up", coming_up, as_of)
    rws = sorted(sig.get("rival_watch") or [], key=lambda r: bs.STATUS_ORDER.get(r.get("status"), 9))
    key = f"{run.get('concept')}|{run.get('area')}|{run.get('as_of')}|{len(rws)}"
    if st.session_state.get("toasted") != key:
        for r in rws:
            if r.get("status") in ("Rough patch", "Early warning"):
                st.toast(f"{r['name']}: {r['status']} · {r.get('status_reason')}", icon="⚠️")
        st.session_state.toasted = key
    html_block('<div class="bs-h3">Rival watch</div>')
    cols = st.columns(3)
    for i, r in enumerate(rws):
        with cols[i % 3]:
            with st.container(border=True):
                safe(r["name"], rival_card, r)
    mv = D(run, "moves") or {}
    html_block('<div class="bs-h3">3 moves this week</div>')
    if mv.get("error"):
        st.warning(f"Moves failed: {mv['error']}")
    for col, m in zip(st.columns(3), mv.get("moves") or []):
        with col:
            with st.container(border=True):
                safe("Move", move_card, m)
    html_block('<div class="bs-h3">Check rivals now</div>')
    st.caption("Live check (also in demo mode): a Tavily news search per rival (past week), plus the newest Google "
               "reviews for Rough patch / Early warning rivals unless SERPAPI_MODE=cache_only (max 6 SerpApi calls, "
               "credit guard on).")
    if st.button("Check rivals now", key="check_rivals"):
        with st.spinner("Checking rivals (Tavily news + Google reviews)..."):
            try:
                st.session_state.check = bs.check_rivals(run)
            except Exception as e:  # noqa: BLE001
                st.session_state.check = {"notes": [f"Check failed: {type(e).__name__}: {e}"]}
    if st.session_state.get("check"):
        safe("Check rivals", render_check, st.session_state.check)


# ---------- page ----------

def render_open(run, hero_slot, slots) -> None:
    st.session_state.render_pass = st.session_state.get("render_pass", 0) + 1
    with hero_slot.container():
        safe("Hero", render_hero, run)
    for name, fn in (("overview", render_overview), ("competition", render_competition), ("customers", render_customers),
                     ("gaps", render_gaps), ("plan", render_plan)):
        with slots[name].container():
            safe(name.title(), fn, run)


@st.cache_data(ttl=300, show_spinner=False)
def serp_footer() -> dict:
    try:
        return serp.serpapi_usage()
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def replay(saved: dict, delay: float = 0.4):
    for name, stg in (saved.get("stages") or {}).items():
        time.sleep(delay)
        yield {"type": "stage", "name": name, "source": stg.get("source"), "data": stg.get("data")}
    yield {"type": "done", "run_path": None}


with st.sidebar:
    st.header("Scout a block")
    concept = st.text_input("Concept", "bubble tea")
    area = st.text_input("Neighborhood", "University District")
    demo = st.toggle("Demo mode", value=True, help="Replays the latest saved run stage by stage. No API calls.")
    run_btn = st.button("Run", type="primary")
    st.divider()
    if demo:
        _saved = bs.latest_run(concept, area) or bs.latest_run() or {}
        fu = ((_saved.get("usage") or {}).get("serpapi") or {})
        left_note = " (as of the saved run)"
    else:
        fu, left_note = serp_footer(), ""
    left = fu.get("plan_searches_left")
    st.caption(f"SerpApi searches left: {'n/a' if left is None else f'{left:,}'}{left_note} · SERPAPI_MODE: {serp.mode()}")

st.title("Block Scout")
st.caption("Local market intelligence for Seattle small businesses · Claude + Tavily")
tab_open, tab_run = st.tabs([":material/storefront: Open a business", ":material/trending_up: Run your business"])
with tab_open:
    status_slot = st.empty()
    hero_slot = st.empty()
    subtabs = st.tabs([label for _, label in SUBTABS])
    slots = {}
    for (name, _), t in zip(SUBTABS, subtabs):
        with t:
            slots[name] = st.empty()
with tab_run:
    operate_slot = st.empty()

if run_btn:
    run = {"concept": concept, "area": area, "as_of": date.today().isoformat(), "stages": {}, "demo": demo}
    events, saved = None, None
    if demo:
        saved = bs.latest_run(concept, area) or bs.latest_run()
        if not saved:
            status_slot.error("No saved run to replay. Turn off Demo mode to run live.")
        else:
            run.update(concept=saved["concept"], area=saved["area"], as_of=saved.get("as_of"))
            events = replay(saved)
    else:
        events = bs.scout(concept, area)
    if events is not None:
        with status_slot.container():
            status = st.status(f"Scouting {run['concept']} in {run['area']}"
                               + (" (demo replay of a saved run, no API calls)" if demo else ""), expanded=True)
        try:
            for ev in events:
                if ev["type"] == "stage":
                    run["stages"][ev["name"]] = {"source": ev["source"], "data": ev["data"]}
                    label, src = STAGES.get(ev["name"], (ev["name"], ev["source"]))
                    err = ev["data"].get("error") if isinstance(ev["data"], dict) else None
                    status.write(f"{'⚠️' if err else '✅'} **{label}** · {src}" + (f" · {err}" if err else ""))
                    render_open(run, hero_slot, slots)
                else:
                    final = saved if demo else bs.load_run(ev["run_path"])
                    run.update(usage=final.get("usage"), timings=final.get("timings"), path=ev.get("run_path"))
            status.update(label=f"Done: {run['concept']} in {run['area']}", state="complete", expanded=False)
        except Exception as e:  # noqa: BLE001
            status.update(label=f"Stopped: {type(e).__name__}: {e}", state="error")
        st.session_state.run = run
        render_open(run, hero_slot, slots)
elif st.session_state.get("run"):
    render_open(st.session_state.run, hero_slot, slots)
else:
    render_open(None, hero_slot, slots)

with operate_slot.container():
    safe("Run your business", render_operate, st.session_state.get("run"))
