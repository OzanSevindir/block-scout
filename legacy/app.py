"""Block Scout: Streamlit UI, the hackathon version (legacy/README.md).  Run from legacy/: streamlit run app.py

"Open a business" renders the Open report from block_scout.scout() (live) or a saved run (demo mode):
a hero card with the answer, then sub-tabs Overview / Competition / Customers / Gaps / Plan.
"Run your business" renders the Operate view from the same run.
"""
from __future__ import annotations

import os
import sys

# the engine lives at the repo root, one folder up
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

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
.bs-rank{{display:inline-flex;align-items:center;justify-content:center;min-width:30px;height:24px;padding:0 8px;
  border-radius:999px;background:rgba(20,184,166,.16);color:var(--bs-teal);font-weight:800;font-size:.8rem;margin-right:8px}}
.bs-card-title{{font-size:1.1rem;font-weight:700;line-height:1.35;margin:8px 0 6px 0;color:var(--bs-text)}}
.bs-num{{font-size:.9rem;color:#C9CDD6;margin-bottom:10px}}
.bs-bar{{height:8px;border-radius:999px;background:#262A36;overflow:hidden;margin:6px 0 4px 0;cursor:help}}
.bs-bar > div{{height:100%;background:linear-gradient(90deg,#0F766E,var(--bs-teal));border-radius:999px}}
.bs-play{{font-weight:700;margin-top:10px;line-height:1.45}}
.bs-kpichip{{display:inline-block;padding:4px 10px;border-radius:8px;background:rgba(20,184,166,.10);
  border:1px solid rgba(20,184,166,.35);color:#B7F0E8;font-size:.8rem;margin-top:10px;line-height:1.4}}
.bs-clamp{{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}}
.bs-errc-h{{padding:7px 14px;border-radius:11px 11px 0 0;font-weight:800;color:#0B0D12;margin:-20px -20px 12px -20px}}
.bs-ul{{margin:4px 0 0 0;padding-left:18px}} .bs-ul li{{margin-bottom:4px}}
.bs-icon{{font-family:'Material Symbols Rounded';font-size:20px;vertical-align:-4px;margin-right:6px;color:var(--bs-teal);
  font-weight:normal;font-style:normal;line-height:1;letter-spacing:normal;text-transform:none;white-space:nowrap;
  -webkit-font-feature-settings:'liga';font-feature-settings:'liga'}}
.bs-src-group{{margin:8px 0 4px 0;font-size:.82rem;color:var(--bs-muted)}}
.bs-eq-profile{{min-height:236px}} .bs-eq-gap{{min-height:258px}}
@media (max-width:1400px){{.bs-eq-profile{{min-height:336px}} .bs-eq-gap{{min-height:372px}}}}
.bs-header{{display:flex;align-items:center;gap:14px;margin:0}}
.bs-logo{{width:46px;height:46px;border-radius:13px;background:linear-gradient(135deg,#2DD4BF,#0E7490);display:flex;
  align-items:center;justify-content:center;box-shadow:0 6px 20px rgba(20,184,166,.28)}}
.bs-title{{font-size:2.35rem;font-weight:800;letter-spacing:-.02em;line-height:1.05;color:var(--bs-text)}}
.bs-subtitle{{color:var(--bs-muted);font-size:.95rem;margin:8px 0 14px 0}}
.bs-tl{{display:flex;gap:14px;border-top:2px solid #262A36;padding-top:18px;margin:16px 0 8px 0;overflow-x:auto}}
.bs-tl-item{{flex:1 1 0;min-width:128px;position:relative;background:var(--bs-card);border:1px solid var(--bs-border);
  border-radius:12px;padding:14px 16px;transition:transform .15s ease,border-color .15s ease}}
.bs-tl-item:hover{{transform:translateY(-2px);border-color:#353B4B}}
.bs-tl-item:before{{content:'';position:absolute;top:-26px;left:18px;width:12px;height:12px;border-radius:50%;
  background:var(--bs-teal);box-shadow:0 0 0 4px #0F1117}}
.bs-date{{display:inline-block;padding:2px 10px;border-radius:999px;background:rgba(20,184,166,.14);color:var(--bs-teal);
  font-weight:700;font-size:.8rem;margin:2px 6px 2px 0}}
.bs-sign{{border:3px solid #0B0D12;outline:3px solid #E6E8EE;border-radius:8px;padding:14px 12px;text-align:center;
  font-weight:900;font-size:1.02rem;letter-spacing:.03em;text-transform:uppercase;background:#F8FAFC;color:#0B0D12;margin:8px 3px 12px 3px}}
.bs-num-circle{{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:50%;
  background:var(--bs-teal);color:#0B0D12;font-weight:800;margin-right:8px;vertical-align:middle}}
.bs-delta-down{{color:var(--bs-red);font-weight:700}} .bs-delta-up{{color:var(--bs-green);font-weight:700}}
.bs-eq-watch{{min-height:238px}}
@media (max-width:1400px){{.bs-eq-watch{{min-height:300px}}}}
.bs-legend div{{margin:4px 0;font-size:.82rem;color:#C9CDD6}}
@keyframes bsFade{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:none}}}}
button[kind="primary"]{{font-weight:700}}
</style>""", unsafe_allow_html=True)

QUADS = ["Leaders", "Hidden gems", "Vulnerable incumbents", "Strugglers"]
QHEX = {"Leaders": GREEN, "Hidden gems": SKY, "Vulnerable incumbents": AMBER, "Strugglers": RED}
QRGB = {"Leaders": [34, 197, 94], "Hidden gems": [56, 189, 248], "Vulnerable incumbents": [245, 158, 11],
        "Strugglers": [239, 68, 68], None: [107, 114, 128]}
LANE_COLOR = {"Product": "violet", "Price": "green", "Place": "sky", "Promotion": "amber"}
STATUS_COLOR = {"Unusual dip": "red", "Possible dip": "amber", "Quiet": "gray", "Steady": "green"}
VERDICT = {"go": ("Go", GREEN), "go with a twist": ("Go with a twist", AMBER), "no-go": ("No-go", RED)}
GLOSSARY = {
    "Opportunity score": "Demand mentions x share of shops failing it. Higher = a bigger, less-served gap.",
    "Leaders": "Above-median rating and above-median review count.",
    "Hidden gems": "Above-median rating but fewer reviews than the median: loved, not yet widely known.",
    "Vulnerable incumbents": "Many reviews but a below-median rating: well known, not well loved.",
    "Strugglers": "Below-median rating and below-median review count.",
    "Unusual dip": "Fewer than 1 in 20 random draws from the shop's older ratings average as low as its last 30 days.",
    "Possible dip": "Fewer than 1 in 5 random draws from the shop's older ratings average as low as its last 30 days.",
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


def sources_box(groups: list[tuple[str, list[dict], str | None]], counts: str | None = None) -> None:
    """Clickable domain chips grouped by where they were used; review counts as chips."""
    seen, blocks, total = set(), [], 0
    for label, pages, note in groups:
        chips = []
        for p in pages or []:
            u = p.get("url")
            if not u or u in seen:
                continue
            seen.add(u)
            chips.append(f'<a class="bs-chip" href="{esc(u)}" target="_blank" title="{esc(p.get("title") or u)}">'
                         f'{esc(p.get("domain") or bs._domain(u))}</a>')
        if chips:
            total += len(chips)
            blocks.append(f'<div class="bs-src-group">{esc(label)}{f" · <i>{esc(note)}</i>" if note else ""}</div>{"".join(chips)}')
    with st.expander(f"Sources ({total} web pages)" if total else "Sources (reviews)", expanded=False):
        if counts:
            html_block(counts)
        if blocks:
            html_block("".join(blocks))
        elif not counts:
            st.caption("No web pages behind this section.")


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
    chips = []
    for p in D(run, "profiles") or []:
        bsrc = (p.get("stats") or {}).get("by_source") or {}
        parts = " · ".join(f"{src.title()} {v.get('fetched', 0)}" for src, v in bsrc.items())
        chips.append(f'<span class="bs-chip" title="reviews fetched per source">{esc(short_name(p["place"]["name"], p["place"].get("yelp_name")))}'
                     f' · {esc(parts)}</span>')
    return (f'<div class="bs-src-group">Reviews read · Google and Yelp (SerpApi)</div>{"".join(chips)}') if chips else ""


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

def hero_kpis(run) -> list[tuple[str, float | None, str, str]]:
    comp, sig, strat = D(run, "competitors") or {}, D(run, "signals") or {}, D(run, "strategy") or {}
    return [("Rivals mapped", len(comp.get("universe") or []) if comp else None, "int", ""),
            ("Reviews read", reviews_read(run) if D(run, "profiles") else None, "int", ""),
            ("Median price", (sig.get("price_ladder") or {}).get("median"), "money", ""),
            ("Our price", (strat.get("recommended_price") or {}).get("price"), "money", "teal")]


def fmt_kpi(v, kind: str, frac: float | None) -> str:
    if v is None or frac is None:
        return "…"
    x = v * frac
    return f"{int(round(x)):,}" if kind == "int" else money(x)


def render_hero(run, frac: float | None = 1.0) -> None:
    """frac=None hides KPI values (replay in progress); 0..1 animates the count-up."""
    if not run:
        html_block('<div class="bs-hero"><span class="bs-pill" style="background:#2A2F3D;color:#C9CDD6">Ready</span>'
                   '<div class="bs-hero-pos">Set a concept and a neighborhood in the sidebar, then press <b>Run</b>. '
                   'Demo mode replays the latest saved run with no API calls.</div></div>')
        return
    strat = D(run, "strategy") or {}
    label, color = VERDICT.get(strat.get("verdict"), ("Scouting…", "#2A2F3D"))
    text_color = "#0B0D12" if strat.get("verdict") in VERDICT else "#C9CDD6"
    pos = first_sentence(strat.get("positioning")) or f"Scouting {esc(run.get('concept'))} in {esc(run.get('area'))}…"
    conf = f'<span class="bs-muted" style="margin-left:10px">confidence: {esc(strat.get("confidence"))}</span>' if strat.get("confidence") else ""
    chips = "".join(f'<div class="bs-kpi {c}"><b>{esc(fmt_kpi(v, kind, frac))}</b><span>{esc(k)}</span></div>'
                    for k, v, kind, c in hero_kpis(run))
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


def short_name(name: str | None, yelp_name: str | None = None, n: int = 16) -> str:
    """Short ASCII label for charts: 'OH! Bear Cafe & TeaHouse' -> 'OH! Bear', Yelp 'Timeless Tea' over the Google name."""
    best = None
    for c in (yelp_name, name):
        if not c:
            continue
        s = re.split(r"\s+[-–|]\s+|\(", c)[0]
        s = re.sub(r"[^\x00-\x7F]+", "", s).strip()
        s = re.sub(r"\s+(cafe & teahouse|dessert cafe|cafe|seattle|uw)$", "", s, flags=re.I).strip()
        if s and (best is None or len(s) < len(best)):
            best = s
    best = best or (name or "")
    return best if len(best) <= n else best[: n - 1] + "…"


def short_names(run) -> dict[str, str]:
    return {p["name"]: short_name(p["name"], p.get("yelp_name")) for p in (D(run, "competitors") or {}).get("universe") or []}


def quadrant_chart(uni: list[dict], sig: dict, shorts: dict[str, str]) -> None:
    qmap = {n: q for q, names in (sig.get("quadrants") or {}).items() for n in names}
    deep = {p["name"] for p in uni if p.get("deep")}
    rows = [{"name": p["name"], "short": shorts.get(p["name"], p["name"]), "rating": p["rating"],
             "reviews": p["review_count"], "quadrant": qmap.get(p["name"], "n/a"), "deep": p["name"] in deep,
             "rating_txt": stars(p["rating"]), "reviews_txt": n_reviews(p["review_count"])}
            for p in uni if p.get("rating") is not None and p.get("review_count")]
    df = pd.DataFrame(rows)
    mr, mc = sig["median_rating"], sig["median_review_count"]
    rmin, rmax, cmin, cmax = df.rating.min(), df.rating.max(), df.reviews.min(), df.reviews.max()
    x_dom, y_dom = (cmin * 0.7, cmax * 1.6), (rmin - 0.2, rmax + 0.15)
    xs, ys = alt.Scale(type="log", domain=list(x_dom)), alt.Scale(domain=list(y_dom))
    x = alt.X("reviews:Q", scale=xs, title="Google reviews (log scale)", axis=alt.Axis(format="~s", grid=False))
    y = alt.Y("rating:Q", scale=ys, title="Google rating", axis=alt.Axis(format=".1f", grid=False))
    qcolor = alt.Color("quadrant:N", scale=alt.Scale(domain=QUADS, range=[QHEX[q] for q in QUADS]),
                       legend=alt.Legend(orient="bottom", title=None))
    tint = pd.DataFrame([
        {"q": "Leaders", "x": mc, "x2": x_dom[1], "y": mr, "y2": y_dom[1]},
        {"q": "Hidden gems", "x": x_dom[0], "x2": mc, "y": mr, "y2": y_dom[1]},
        {"q": "Vulnerable incumbents", "x": mc, "x2": x_dom[1], "y": y_dom[0], "y2": mr},
        {"q": "Strugglers", "x": x_dom[0], "x2": mc, "y": y_dom[0], "y2": mr}])
    layers = alt.Chart(tint).mark_rect(opacity=0.07).encode(
        x=alt.X("x:Q", scale=xs), x2="x2:Q", y=alt.Y("y:Q", scale=ys), y2="y2:Q",
        color=alt.Color("q:N", scale=alt.Scale(domain=QUADS, range=[QHEX[q] for q in QUADS]), legend=None))
    corners = [("Hidden gems", x_dom[0], y_dom[1], "left", "top", 6, 6), ("Leaders", x_dom[1], y_dom[1], "right", "top", -6, 6),
               ("Strugglers", x_dom[0], y_dom[0], "left", "bottom", 6, -6),
               ("Vulnerable incumbents", x_dom[1], y_dom[0], "right", "bottom", -6, -6)]
    for q, cx, cy, al, bl, dx, dy in corners:
        layers += alt.Chart(pd.DataFrame([{"x": cx, "y": cy, "t": q}])).mark_text(
            align=al, baseline=bl, dx=dx, dy=dy, fontSize=12, fontWeight="bold", color=QHEX[q], opacity=0.75).encode(
            x=alt.X("x:Q", scale=xs), y=alt.Y("y:Q", scale=ys), text="t:N")
    med = pd.DataFrame([{"x": mc, "y": mr}])
    layers += alt.Chart(med).mark_rule(strokeDash=[4, 4], color=MUTED, opacity=0.8).encode(x=alt.X("x:Q", scale=xs))
    layers += alt.Chart(med).mark_rule(strokeDash=[4, 4], color=MUTED, opacity=0.8).encode(y=alt.Y("y:Q", scale=ys))
    layers += alt.Chart(pd.DataFrame([{"x": mc, "y": y_dom[1], "t": f"median {mc:,.0f} reviews"}])).mark_text(
        align="left", baseline="top", dx=5, dy=24, fontSize=11, color=MUTED).encode(
        x=alt.X("x:Q", scale=xs), y=alt.Y("y:Q", scale=ys), text="t:N")
    layers += alt.Chart(pd.DataFrame([{"x": x_dom[0], "y": mr, "t": f"median {mr:.1f}★"}])).mark_text(
        align="left", baseline="bottom", dx=6, dy=-4, fontSize=11, color=MUTED).encode(
        x=alt.X("x:Q", scale=xs), y=alt.Y("y:Q", scale=ys), text="t:N")
    tooltip = [alt.Tooltip("name:N", title="Shop"), alt.Tooltip("rating_txt:N", title="Rating"),
               alt.Tooltip("reviews_txt:N", title="Reviews"), alt.Tooltip("quadrant:N", title="Quadrant")]
    layers += alt.Chart(df[~df.deep]).mark_circle(size=60, opacity=0.75).encode(x=x, y=y, color=qcolor, tooltip=tooltip)
    layers += alt.Chart(df[df.deep]).mark_circle(size=190, opacity=0.95, stroke=BG, strokeWidth=1.5).encode(
        x=x, y=y, color=qcolor, tooltip=tooltip)
    for lab in place_labels([(r.short, r.reviews, r.rating) for r in df[df.deep].itertuples()], x_dom, y_dom,
                            char_w=7.2, obstacles=list(zip(df.reviews, df.rating))):
        layers += alt.Chart(pd.DataFrame([lab])).mark_text(align=lab["align"], dx=lab["dx"], dy=lab["dy"], fontSize=13,
                                                           color="#D6DAE2").encode(
            x=alt.X("x:Q", scale=xs), y=alt.Y("y:Q", scale=ys), text="name:N")
    show_chart(layers.properties(height=400), key=ckey("quadrant"))


def map_label_offsets(df: pd.DataFrame, zoom: float) -> pd.DataFrame:
    """Place deep-set map labels in Web Mercator pixel space so they avoid every bubble and each other."""
    scale = 512 * 2 ** zoom  # deck.gl world size at zoom 0 is 512 px

    def merc(lat, lng):
        siny = math.sin(math.radians(lat))
        return (lng + 180) / 360 * scale, (0.5 - math.log((1 + siny) / (1 - siny)) / (4 * math.pi)) * scale

    def hit(a, b):
        return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])

    mpp = 78271.52 * math.cos(math.radians(float(df.lat.mean()))) / 2 ** zoom
    pts = [(merc(r.lat, r.lng), r.radius / mpp) for r in df.itertuples()]
    boxes = [(x - rad, y - rad, x + rad, y + rad) for (x, y), rad in pts]
    cands = [(0, -1, "middle", "bottom"), (1, 0, "start", "center"), (-1, 0, "end", "center"), (0, 1, "middle", "top"),
             (1, -1, "start", "bottom"), (-1, -1, "end", "bottom"), (1, 1, "start", "top"), (-1, 1, "end", "top")]
    out = []
    for r, ((x, y), rad) in zip(df.itertuples(), pts):
        if not r.label:
            out.append([0, 0])
            continue
        w, h, gap = 7.6 * len(r.label), 16, rad + 5
        choice = None
        for ux, uy, anchor, base in cands:
            dx, dy = ux * gap, uy * gap
            x0 = x + dx - (w / 2 if anchor == "middle" else w if anchor == "end" else 0)
            y0 = y + dy - (h / 2 if base == "center" else h if base == "bottom" else 0)
            rect = (x0, y0, x0 + w, y0 + h)
            if not any(hit(rect, b) for b in boxes):
                choice = (dx, dy, anchor, base, rect)
                break
        if choice is None:
            choice = (0, -gap, "middle", "bottom", (x - w / 2, y - gap - h, x + w / 2, y - gap))
        boxes.append(choice[4])
        rx0, ry0, rx1, ry1 = choice[4]
        out.append([round((rx0 + rx1) / 2 - x, 1), round((ry0 + ry1) / 2 - y, 1)])  # offset of the label center
    df = df.copy()
    df["offset"] = out
    return df


def market_map(uni: list[dict], sig: dict, profs: list[dict], shorts: dict[str, str]) -> None:
    qmap = {n: q for q, names in (sig.get("quadrants") or {}).items() for n in names}
    price = {p["place"]["name"]: (p.get("menu") or {}).get("benchmark_price") for p in profs}
    rows = []
    for p in uni:
        if p.get("lat") is None or p.get("lng") is None:
            continue
        bp = price.get(p["name"])
        q = qmap.get(p["name"])
        rows.append({"name": p["name"], "label": shorts.get(p["name"], p["name"]) if p.get("deep") else "",
                     "lat": p["lat"], "lng": p["lng"],
                     "rating": stars(p.get("rating") or p.get("yelp_rating")),
                     "reviews": n_reviews(p.get("review_count") or p.get("yelp_review_count")),
                     "price": money(bp) if bp else (f"{p['yelp_price']} on Yelp" if p.get("yelp_price") else "n/a"),
                     "quadrant": q or "n/a", "color": QRGB.get(q), "rc": p.get("review_count") or 0})
    df = pd.DataFrame(rows)
    lo, hi = math.sqrt(df.rc.min()), math.sqrt(max(df.rc.max(), 1))
    df["radius"] = [25 + 45 * ((math.sqrt(c) - lo) / (hi - lo) if hi > lo else 0.5) for c in df.rc]
    view = pdk.data_utils.compute_view(df[["lng", "lat"]].values.tolist(), view_proportion=1)
    view.zoom = min(view.zoom + 0.3, 16)
    dots = pdk.Layer("ScatterplotLayer", data=df, get_position="[lng, lat]", get_fill_color="color",
                     get_radius="radius", pickable=True, opacity=0.75, stroked=True,
                     get_line_color=[255, 255, 255], line_width_min_pixels=1)
    placed = map_label_offsets(df, view.zoom)
    lab = placed[placed.label != ""][["lng", "lat", "label", "offset"]].copy()
    labels = pdk.Layer("TextLayer", data=lab, get_position=["lng", "lat"], get_text="label", get_size=13,
                       get_color=[240, 242, 246, 255], get_text_anchor='"middle"', get_alignment_baseline='"center"',
                       get_pixel_offset="offset", billboard=True, font_weight=700)
    tooltip = {"html": "<b>{name}</b><br/>{rating} · {reviews}<br/>Price: {price}<br/>{quadrant}",
               "style": {"backgroundColor": CARD, "color": TEXT, "border": f"1px solid {BORDER}",
                         "borderRadius": "8px", "padding": "8px 10px", "fontSize": "12px"}}
    st.pydeck_chart(pdk.Deck(layers=[dots, labels], initial_view_state=view, tooltip=tooltip,
                             map_provider="carto", map_style=pdk.map_styles.CARTO_DARK), key=ckey("map"))


def price_ladder(sig: dict, strat: dict, profs: list[dict], shorts: dict[str, str]) -> None:
    pl = sig.get("price_ladder") or {}
    entries = pl.get("entries") or []
    yelp = {p["place"]["name"]: p["place"].get("yelp_price") for p in profs}
    chips = "".join(f'<span class="bs-chip">{esc(shorts.get(n["name"], n["name"]))}: '
                    + (f"{esc(yelp[n['name']])} on Yelp" if yelp.get(n["name"]) else "no price found") + "</span>"
                    for n in pl.get("no_price") or [])
    if not entries:
        empty_state("No verified menu prices found.")
        if chips:
            html_block(chips)
        return
    src_label = {"own site": "own site", "ordering page": "ordering page", "listing page": "listing page",
                 "delivery app": "delivery app"}
    df = pd.DataFrame([{"name": shorts.get(e["name"], e["name"]), "full": e["name"], "price": e["price"], "base": 4.0,
                        "item": e.get("item"), "delivery": bool(e.get("likely_marked_up")),
                        "label": f"{money(e['price'])} · {src_label.get(e.get('price_source'), e.get('price_source') or 'n/a')}"}
                       for e in entries]).sort_values("price")
    hi = max(df.price.max(), (strat.get("recommended_price") or {}).get("price") or 0)
    xs = alt.Scale(domain=[4, math.ceil(hi + 2.4)])
    rule_xs = [x for x in (pl.get("median"), ((strat or {}).get("recommended_price") or {}).get("price")) if x]
    if rule_xs:
        lo_r, hi_r = min(rule_xs), max(rule_xs)
        per_dollar = 820 / (xs.domain[1] - 4)  # approx. px per $ at typical widths
        df["text_x"] = [p if (p + (len(t) * 6.6 + 8) / per_dollar < lo_r - 0.03 or p > hi_r + 0.03) else hi_r + 0.06
                        for p, t in zip(df.price, df.label)]
    else:
        df["text_x"] = df.price
    y = alt.Y("name:N", sort=list(df.name), title=None, axis=alt.Axis(labelLimit=160, labelFontSize=12.5))
    bars = alt.Chart(df).mark_bar(cornerRadiusEnd=4, height=20).encode(
        y=y, x=alt.X("base:Q", scale=xs, title=None, axis=alt.Axis(format="$.0f", tickMinStep=1, grid=True)),
        x2="price:Q", color=alt.value(SLATE),
        opacity=alt.condition("datum.delivery", alt.value(0.4), alt.value(0.95)),
        tooltip=[alt.Tooltip("full:N", title="Shop"), alt.Tooltip("item:N", title="Menu item"),
                 alt.Tooltip("price:Q", title="Price", format="$.2f"), alt.Tooltip("label:N", title="Source")])
    text = alt.Chart(df).mark_text(align="left", dx=6, fontSize=12, color=TEXT).encode(
        y=y, x=alt.X("text_x:Q", scale=xs), text="label:N")
    layers = bars + text
    lines = [{"x": pl.get("median"), "label": f"median {money(pl.get('median'))}", "c": MUTED, "dash": [5, 3]}]
    rec = (strat or {}).get("recommended_price") or {}
    if rec.get("price"):
        lines.append({"x": rec["price"], "label": f"our price {money(rec['price'])}", "c": TEAL, "dash": [1, 0]})
    lines = sorted((ln for ln in lines if ln["x"] is not None), key=lambda ln: ln["x"])
    for i, ln in enumerate(lines):
        d = pd.DataFrame([ln])
        left = len(lines) > 1 and i == 0
        layers += alt.Chart(d).mark_rule(strokeDash=ln["dash"], color=ln["c"], size=2).encode(x=alt.X("x:Q", scale=xs))
        layers += alt.Chart(d).mark_text(dy=-12, align="right" if left else "left", dx=-6 if left else 6,
                                         color=ln["c"], fontWeight="bold", fontSize=12).encode(
            x=alt.X("x:Q", scale=xs), y=alt.value(0), text="label:N")
    show_chart(layers.properties(height=34 * len(df) + 30, padding={"top": 26, "left": 4, "right": 8, "bottom": 4}),
               key=ckey("ladder"))
    if chips:
        html_block(f'<div class="bs-muted" style="margin:2px 0 6px 0">No menu price found, Yelp price level instead:</div>{chips}')


DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def busiest_day(sig: dict) -> str | None:
    per = (sig.get("hours_gap") or {}).get("per_day") or {}
    if not per:
        return None
    pref = ["friday", "saturday", "thursday", "sunday", "wednesday", "tuesday", "monday"]
    return max(pref, key=lambda d: (per.get(d, {}).get("past_10pm", 0), -pref.index(d)))


def hours_day(sig: dict) -> str | None:
    """The busiest late night by default; a day selector on the final render pass only (widgets need stable keys)."""
    day = busiest_day(sig)
    if day and st.session_state.get("final_pass"):
        pick = st.segmented_control("Day", DAYS, default=day, format_func=lambda d: d[:3].title(),
                                    key="hours_day", label_visibility="collapsed")
        day = pick or day
    return day


def hours_timeline(uni: list[dict], day: str | None, shorts: dict[str, str]) -> None:
    if not day:
        empty_state("No opening hours reported.")
        return
    rows = []
    for p in uni:
        oc = open_close((p.get("hours_week") or {}).get(day))
        if oc:
            rows.append({"name": shorts.get(p["name"], p["name"]), "full": p["name"], "open": max(oc[0], 6.0),
                         "close": min(oc[1], 25.0), "sort": oc[1], "hours": f"{_clock(oc[0])} to {_clock(oc[1])}",
                         "late": "open past 10 PM" if oc[1] > 22 else "closes by 10 PM"})
    if not rows:
        empty_state(f"No shop reports hours for {day.title()}.")
        return
    df = pd.DataFrame(rows).sort_values("sort", ascending=False)
    xs = alt.Scale(domain=[6, 25])
    axis = alt.Axis(values=list(range(6, 26)), grid=True, labelFontSize=11,
                    labelExpr="(datum.value % 12 == 0 ? 12 : datum.value % 12) + (datum.value % 24 < 12 ? 'a' : 'p')")
    y = alt.Y("name:N", sort=list(df.name), title=None, axis=alt.Axis(labelLimit=160))
    bars = alt.Chart(df).mark_bar(cornerRadius=3, height=14).encode(
        y=y, x=alt.X("open:Q", scale=xs, axis=axis, title=None), x2="close:Q",
        color=alt.Color("late:N", scale=alt.Scale(domain=["open past 10 PM", "closes by 10 PM"], range=[TEAL, GRAY]),
                        legend=alt.Legend(orient="bottom", title=None)),
        tooltip=[alt.Tooltip("full:N", title="Shop"), alt.Tooltip("hours:N", title=day.title())])
    ten = pd.DataFrame([{"x": 22, "t": "10 PM"}])
    layers = (bars + alt.Chart(ten).mark_rule(color=RED, strokeDash=[4, 3], size=2).encode(x=alt.X("x:Q", scale=xs))
              + alt.Chart(ten).mark_text(color=RED, dy=-10, fontWeight="bold", fontSize=12).encode(
                  x=alt.X("x:Q", scale=xs), y=alt.value(0), text="t:N"))
    show_chart(layers.properties(height=22 * len(df) + 30, padding={"top": 22, "left": 4, "right": 8, "bottom": 4}),
               key=ckey("hours"))


def pain_heatmap(sig: dict, top_theme: str | None, shorts: dict[str, str]) -> None:
    tt = sig.get("theme_totals") or {}
    rows = []
    for row in sig.get("pain_matrix") or []:
        for c in row["cells"]:
            q = c.get("quote") or {}
            rows.append({"theme": row["theme"], "rival": shorts.get(c["competitor"], c["competitor"][:16]),
                         "full": c["competitor"], "value": c["value"], "count": c["count"],
                         "praise": c.get("pos", 0), "complaints": c.get("neg", 0),
                         "quote": (q.get("quote") or "")[:180], "date": (q.get("iso_date") or "")[:10],
                         "source": q.get("source") or ""})
    if not rows:
        empty_state("No theme data yet.")
        return
    df = pd.DataFrame(rows)
    order = sorted(df.theme.unique(), key=lambda t: -(tt.get(t, {}).get("neg", 0)))
    rivals = list(dict.fromkeys(df.rival))
    enc = {"x": alt.X("rival:N", sort=rivals, title=None,
                      axis=alt.Axis(orient="top", labelAngle=0, labelLimit=120, labelFontSize=12, ticks=False, domain=False)),
           "y": alt.Y("theme:N", sort=order, title=None, axis=alt.Axis(labelLimit=170, ticks=False, domain=False))}
    rect = alt.Chart(df).mark_rect(stroke=BG, strokeWidth=3, cornerRadius=3).encode(
        **enc, color=alt.Color("value:N", scale=alt.Scale(domain=["praised", "mixed", "complained", "no data"],
                                                          range=[GREEN, AMBER, RED, GRAY]),
                               legend=alt.Legend(orient="bottom", title="Color = sentiment · number = mentions",
                                                 titleFontWeight="normal", titleColor=MUTED, titleLimit=420,
                                                 direction="horizontal", titleOrient="left")),
        tooltip=[alt.Tooltip("full:N", title="Rival"), "theme", alt.Tooltip("value:N", title="Customers say"),
                 alt.Tooltip("count:Q", title="Mentions"), alt.Tooltip("praise:Q", title="Praise"),
                 alt.Tooltip("complaints:Q", title="Complaints"), alt.Tooltip("quote:N", title="Quote"),
                 "date", "source"])
    txt = alt.Chart(df).transform_filter("datum.count > 0").mark_text(fontSize=12, fontWeight=600, color="#0B0D12").encode(
        **enc, text="count:Q")
    layers = rect + txt
    if top_theme in order:
        layers += alt.Chart(pd.DataFrame([{"theme": top_theme}])).mark_rect(
            fillOpacity=0, stroke=TEAL, strokeWidth=3, cornerRadius=4).encode(y=alt.Y("theme:N", sort=order))
    show_chart(layers.properties(height=34 * len(order) + 40), key=ckey("pain"))


def segments_chart(sig: dict) -> None:
    seg = sig.get("segment_totals") or {}
    if not seg:
        empty_state("No customer segments found in the reviews.")
        return
    sdf = pd.DataFrame([{"segment": k, "mentions": v} for k, v in seg.items()]).sort_values("mentions", ascending=False)
    y = alt.Y("segment:N", sort=list(sdf.segment), title=None, axis=alt.Axis(labelLimit=170, ticks=False, domain=False))
    xs = alt.Scale(domain=[0, sdf.mentions.max() * 1.2])
    bars = alt.Chart(sdf).mark_bar(color=TEAL, cornerRadiusEnd=3, height=16).encode(
        y=y, x=alt.X("mentions:Q", scale=xs, axis=None), tooltip=["segment", "mentions"])
    text = alt.Chart(sdf).mark_text(align="left", dx=5, fontSize=12, color=TEXT).encode(
        y=y, x=alt.X("mentions:Q", scale=xs), text="mentions:Q")
    show_chart((bars + text).properties(height=28 * len(sdf) + 10), key=ckey("segments"))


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
        safe("Map", market_map, comp["universe"], sig, profs, short_names(run))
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

Q_BADGE = {"Leaders": "green", "Hidden gems": "sky", "Vulnerable incumbents": "amber", "Strugglers": "red"}


def price_text(p: dict) -> str:
    m, pl = p.get("menu") or {}, p["place"]
    if m.get("benchmark_price"):
        return f"{money(m['benchmark_price'])} · {m.get('price_source') or 'menu'}"
    return f"{pl['yelp_price']} on Yelp" if pl.get("yelp_price") else "no price found"


def rival_profile_card(p: dict, rw: dict) -> None:
    pl, a, s, m = p["place"], p.get("analysis") or {}, p.get("stats") or {}, p.get("menu") or {}
    q, status = pl.get("quadrant") or rw.get("quadrant"), rw.get("status")
    n = rw.get("last_30d_count")
    chips = (badge(q, Q_BADGE.get(q, "gray"), GLOSSARY.get(q)) if q else "") + (
        badge(f"{status} · n={n or 0}", STATUS_COLOR.get(status, "gray"), GLOSSARY.get(status)) if status else "")
    ratings = f"Google <b>{stars(pl.get('rating'))}</b> ({(pl.get('review_count') or 0):,})"
    if pl.get("yelp_rating") is not None:
        ratings += f" · Yelp <b>{stars(pl['yelp_rating'])}</b> ({(pl.get('yelp_review_count') or 0):,})"
    known = "".join(f'<span class="bs-chip">{esc(t["keyword"])} · {t["mentions"]}</span>' for t in a.get("known_for") or [])
    html_block(f'<div class="bs-card bs-eq-profile" style="margin-bottom:6px"><div class="bs-card-title" style="margin-top:0">{esc(pl["name"])}</div>'
               f'{chips}<div style="margin:8px 0 4px 0">{ratings}</div>'
               f'<div class="bs-muted" style="margin-bottom:8px">Price: <b style="color:{TEXT}">{esc(price_text(p))}</b></div>'
               f'{known or "<span class=bs-muted>No Google topics</span>"}</div>')
    with st.expander("Details"):
        if a.get("summary"):
            st.markdown(f"**Positioning (from reviews):** {a['summary']}")
        last = s.get("last30_avg")
        st.markdown(f"**Last 30 days:** {'n/a' if last is None else stars(last)} (n={s.get('last30_count', 0)}) · "
                    f"**Owner reply rate:** {'n/a' if s.get('owner_response_rate') is None else format(s['owner_response_rate'], '.0%')}")
        if m.get("signature_items"):
            st.markdown("**Signature items:** " + ", ".join(
                f"{esc(i['name'])}" + (f" ({money(i['price'])})" if i.get("price") else "") for i in m["signature_items"]))
        hw = pl.get("hours_week") or {}
        if hw:
            st.markdown("**Hours:** " + " · ".join(f"{d[:3].title()} {esc(h)}" for d, h in hw.items()))
        pc, cc = st.columns(2)
        for col, title, items in ((pc, "Pros", a.get("pros") or []), (cc, "Cons", a.get("cons") or [])):
            col.markdown(f"**{title}**")
            if not items:
                col.caption(f"No {title.lower()} found.")
            for it in items[:4]:
                q_html = (f'<span class="bs-quote">"{esc(it["quote"])}"</span><br><span class="bs-muted">'
                          f'{esc((it.get("iso_date") or "")[:10])} · {esc(it.get("source"))}</span>') if it.get("quote") else ""
                col.markdown(f"{badge(it['theme'], 'green' if title == 'Pros' else 'red')} ×{it['count']}<br>{q_html}",
                             unsafe_allow_html=True)


def rival_grid(profs: list[dict], sig: dict) -> None:
    rw = {r["name"]: r for r in sig.get("rival_watch") or []}
    cols = st.columns(3)
    for i, p in enumerate(profs):
        with cols[i % 3]:
            safe(p["place"]["name"], rival_profile_card, p, rw.get(p["place"]["name"], {}))


def render_competition(run) -> None:
    comp = D(run, "competitors")
    if not comp:
        empty_state("Competitors appear here once the market is mapped.")
        return
    profs, sig, strat = D(run, "profiles") or [], D(run, "signals") or {}, D(run, "strategy") or {}
    uni = comp.get("universe") or []
    shorts = short_names(run)
    section("Who am I up against?", "Google Maps + Yelp (SerpApi) · Tavily List / Entity · Python")
    if sig:
        qmap = {n: q for q, names in (sig.get("quadrants") or {}).items() for n in names}
        html_block('<div class="bs-h3">Rating x review volume</div>')
        how("each dot is a shop: further right = more Google reviews, higher = better rating. Dashed lines are the "
            "market medians. " + " ".join(f'<span class="bs-chip" title="{esc(GLOSSARY[q])}"><span style="color:{QHEX[q]}">'
                                           f'●</span>{q}{tip(q)}</span>' for q in QUADS))
        safe("Quadrant", quadrant_chart, uni, sig, shorts)
        leaders = (sig.get("quadrants") or {}).get("Leaders") or []
        vul = [p["name"] for p in uni if p.get("deep") and qmap.get(p["name"]) == "Vulnerable incumbents"]
        so_what(f"<b>{len(leaders)} Leaders</b> hold the top right. "
                + (f"<b>{esc(', '.join(vul))}</b> {'has' if len(vul) == 1 else 'have'} many reviews but a below-median "
                   "rating: those customers are the easiest to win." if vul else "No big shop is clearly under-rated."))
        pl = sig.get("price_ladder") or {}
        html_block(f'<div class="bs-h3">Price ladder · {esc(pl.get("benchmark_item") or "benchmark item")}</div>')
        how("each bar is the menu price of the same drink at one rival. The gray dashed line is the market median, "
            "the teal line is our price; lighter bars come from delivery apps.")
        safe("Price ladder", price_ladder, sig, strat, profs, shorts)
        so_what(ladder_so_what(pl, strat))
        html_block('<div class="bs-h3">Opening hours</div>')
        day = hours_day(sig)
        how(f"each bar is a shop's opening hours on {esc((day or '').title())}, latest closing first; teal = open past "
            "10 PM. Pick another day above.")
        safe("Hours", hours_timeline, uni, day, shorts)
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
        rival_grid(profs, sig)
    trend_urls = {t.get("url") for t in comp.get("trends") or []}
    menu_pages = [x for p in profs for x in (p.get("menu") or {}).get("sources") or []]
    sources_box([("Best-of lists and openings news · Tavily List / Search",
                  [x for x in comp.get("sources") or [] if x.get("url") not in trend_urls], None),
                 ("Menus and prices · Tavily Entity (search + extract)", menu_pages, None)], review_counts(run))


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


def top_gap_theme(run) -> str | None:
    """Theme of the #1 gap (analysis order), else the top theme opportunity from the signals."""
    for g in (D(run, "analysis") or {}).get("gaps") or []:
        if str(g.get("opportunity_id", "")).startswith("theme:"):
            return g["opportunity_id"].split(":", 1)[1]
    opp = [o for o in (D(run, "signals") or {}).get("opportunities") or [] if o.get("kind") == "theme"]
    return opp[0]["label"] if opp else None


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
        top_theme = top_gap_theme(run)
        how("rows are review themes (most complaints first), columns are rivals. Color = what customers say (green "
            "praised, amber mixed, red complained, gray no data); the number = mentions. "
            + (f"The outlined row is the #1 gap ({esc(top_theme)}). " if top_theme else "") + "Hover a cell for a verbatim quote.")
        safe("Pain matrix", pain_heatmap, sig, top_theme, short_names(run))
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

GAP_TITLES = {"hours": "Few shops are open late", "reply": "Owners rarely reply to reviews",
              "menu": "Few dairy-free or low-sugar options"}


def gap_title(g: dict, theme_rank: int) -> str:
    kind, _, label = str(g.get("opportunity_id", "")).partition(":")
    if kind == "theme" and label:
        return f"{label.capitalize()} is the #{theme_rank} complaint"
    return GAP_TITLES.get(kind) or first_sentence(g.get("gap"))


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
    how(f"cards are ranked by opportunity score{tip('Opportunity score')}: demand mentions x share of shops failing it.")
    top = max((g.get("score") or 0 for g in gaps), default=1) or 1
    cols, theme_rank = st.columns(3), 0
    for i, g in enumerate(gaps):
        if str(g.get("opportunity_id", "")).startswith("theme:"):
            theme_rank += 1
        score = g.get("score") or 0
        with cols[i % 3]:
            html_block(f'<div class="bs-card bs-eq-gap" style="margin-bottom:6px"><span class="bs-rank">#{i + 1}</span>'
                       f'<span class="bs-muted">score {score:g}</span>{tip("Opportunity score")}'
                       f'<div class="bs-card-title">{esc(gap_title(g, theme_rank))}</div>'
                       f'<div class="bs-num">{esc(g.get("number"))}</div>'
                       f'<div class="bs-bar" title="Opportunity score {score:g} (top gap {top:g}). {esc(GLOSSARY["Opportunity score"])}">'
                       f'<div style="width:{max(4, round(100 * score / top))}%"></div></div>'
                       f'<div class="bs-play"><span style="color:{TEAL}">The play:</span> {esc(first_sentence(g.get("how_to_win")))}</div></div>')
            with st.expander("Evidence"):
                st.markdown(g.get("evidence") or "")
                rest = (g.get("how_to_win") or "")[len(first_sentence(g.get("how_to_win"))):].strip()
                if rest:
                    st.caption(rest)
    if not gaps:
        empty_state("No gap stood out in this market.")
    gap_card = {c["question"]: c for c in an.get("insight_cards") or []}.get("Where's the gap?") or {}
    so_what(esc(gap_card.get("so_what")) if gap_card.get("so_what") else None)
    l, r = st.columns(2)
    with l:
        html_block('<div class="bs-h3">Customers are asking for</div>')
        for w in an.get("wishes") or []:
            n = w.get("count") or 1
            html_block(f'<div style="margin-bottom:12px">{badge(f"{n}x", "sky")} <b>{esc(w["wish"])}</b><br>'
                       f'<span class="bs-quote">"{esc(w["quote"])}"</span></div>')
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
    sources_box([("Trends · Tavily Search", trend_pages(run), TREND_NOTE)], review_counts(run))


# ---------- tab: Plan ----------

NUM_RE = re.compile(r"(\d{4}-\d{2}-\d{2}|\$?\d[\d,]*(?:\.\d+)?%?★?)")
TYPE_BADGE = {"Claude's idea": ("Claude's idea", "violet"), "Wildcard": ("Wildcard", "amber")}


def bold_numbers(text: str | None) -> str:
    parts = NUM_RE.split(text or "")
    return "".join(f"<b>{esc(p)}</b>" if i % 2 else esc(p) for i, p in enumerate(parts))


def sentences(text: str | None) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9'\"(])", (text or "").strip()) if x.strip()]


def play_card(wp: dict, run) -> None:
    lane = wp.get("lane") or "n/a"
    if wp.get("play_id") is None or wp.get("label") == "Claude's idea":
        t_label, t_color = TYPE_BADGE["Claude's idea"]
    elif wp.get("label") == "Wildcard" or wp.get("wildcard"):
        t_label, t_color = TYPE_BADGE["Wildcard"]
    else:
        t_label, t_color = f"Playbook #{wp.get('play_id')}", "teal"
    why = " ".join(sentences(wp.get("why_now"))[:2])
    todo = sentences(wp.get("what_to_do"))[:3] or [wp.get("what_to_do") or ""]
    note = f"<div style='margin-top:4px'>{trend_caption(run)}</div>" if wp.get("play_id") == 8 or cites_trend(wp.get("why_now"), run) else ""
    html_block(f'<div class="bs-card">{badge(lane, LANE_COLOR.get(lane, "gray"))}{badge(t_label, t_color)}'
               f'<div class="bs-card-title">{esc(wp.get("play"))}</div>'
               f'<div><span class="bs-muted">Why now</span><br>{bold_numbers(why)}</div>{note}'
               f'<div style="margin-top:10px"><span class="bs-muted">What to do</span>'
               f'<ul class="bs-ul">{"".join(f"<li>{esc(x)}</li>" for x in todo)}</ul></div>'
               f'<span class="bs-kpichip">KPI · {esc(wp.get("kpi"))}</span></div>')


MIX_ICON = {"product": "local_cafe", "price": "sell", "place": "storefront", "promotion": "campaign"}
ERRC_COLOR = {"eliminate": RED, "reduce": AMBER, "raise": TEAL, "create": GREEN}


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
    c2.markdown(f'<div class="bs-card"><span class="bs-muted">Target segment</span>'
                f'<div class="bs-card-title" style="margin-top:2px">{esc(ts.get("segment"))}</div>{esc(ts.get("why"))}'
                f'<div class="bs-muted" style="margin-top:8px">Evidence: {esc(ts.get("evidence"))}</div></div>',
                unsafe_allow_html=True)
    html_block('<div class="bs-h3">Marketing mix</div>')
    mix = strat.get("marketing_mix") or {}
    for col, k in zip(st.columns(4), ("product", "price", "place", "promotion")):
        with col:
            html_block(f'<div class="bs-card" style="margin-bottom:6px"><div class="bs-h3" style="margin-top:0">'
                       f'<span class="bs-icon">{MIX_ICON[k]}</span>{k.title()}</div>'
                       f'<div class="bs-clamp">{esc(mix.get(k) or "n/a")}</div></div>')
            if mix.get(k):
                with st.expander("More"):
                    st.write(mix[k])
    errc = (D(run, "analysis") or {}).get("errc") or {}
    html_block(f'<div class="bs-h3">Eliminate · Reduce · Raise · Create {tip("ERRC")}</div>')
    if errc:
        how("hover an item for its evidence.")
        for row in (("eliminate", "reduce"), ("raise", "create")):
            for col, k in zip(st.columns(2), row):
                items = "".join(f'<li><span title="{esc(i.get("evidence"))}" style="border-bottom:1px dotted #6B7280;cursor:help">'
                                f'{esc(i.get("item"))}</span></li>' for i in errc.get(k) or []) or "<li class='bs-muted'>Nothing here</li>"
                col.markdown(f'<div class="bs-card"><div class="bs-errc-h" style="background:{ERRC_COLOR[k]}">{k.title()}</div>'
                             f'<ul class="bs-ul">{items}</ul></div>', unsafe_allow_html=True)
    else:
        empty_state("No ERRC grid in this run.")
    html_block('<div class="bs-h3">Win plays</div>')
    wps = strat.get("win_plays") or []
    if not wps:
        empty_state("No plays returned.")
    cols = st.columns(2)
    for i, wp in enumerate(wps):
        with cols[i % 2]:
            safe("Play", play_card, wp, run)
    l, r = st.columns(2)
    with l:
        html_block('<div class="bs-h3">Why</div>')
        for x in strat.get("reasons") or []:
            html_block(f"<div style='margin-bottom:8px'>• {bold_numbers(x)}</div>")
            if cites_trend(x, run):
                html_block(trend_caption(run))
    with r:
        html_block('<div class="bs-h3">Risks</div>')
        for x in strat.get("risks") or []:
            html_block(f"<div style='margin-bottom:8px'>• {bold_numbers(x)}</div>")
        if not strat.get("risks"):
            empty_state("No risks listed.")
    cal = [{"title": c["name"], "url": c["source_url"], "domain": bs._domain(c["source_url"])}
           for c in plays.LOCAL_CALENDAR if c.get("source_url")]
    sources_box([("Local calendar", cal, None), ("Trends · Tavily Search", trend_pages(run), TREND_NOTE)])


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

CAL_EFFECT = {"finals": ("▲", "late-night demand", GREEN), "break": ("▼", "walk-in traffic", AMBER),
              "quarter_start": ("▲", "new customers", GREEN), "wage": ("▲", "labor cost", RED),
              "rain": ("▼", "foot traffic", AMBER)}


def _md(d: date) -> str:
    return f"{d:%b} {d.day}"


def cal_dates(c: dict) -> str:
    if c.get("recurring_months"):
        return "Oct to Apr"
    s, e = date.fromisoformat(c["start"]), date.fromisoformat(c["end"])
    if s == e:
        return _md(s)
    return f"{_md(s)} to {e.day}" if s.month == e.month else f"{_md(s)} to {_md(e)}"


def coming_up(as_of: date) -> None:
    items = sorted(plays.calendar_within(as_of, 30), key=lambda c: c["days_until"])
    html_block('<div class="bs-h3">Coming up · next 30 days</div>')
    if not items:
        empty_state("Nothing in the local calendar for the next 30 days.")
        return
    cards = []
    for c in items:
        arrow, what, color = CAL_EFFECT.get(c.get("kind"), ("•", "", GRAY))
        when = "now" if c["status"] == "ongoing" else f"in {c['days_until']} days"
        link = (f"<a class='bs-chip' href='{esc(c['source_url'])}' target='_blank'>{esc(bs._domain(c['source_url']))}</a>"
                if c.get("source_url") else "<span class='bs-muted'>seasonal pattern</span>")
        effect = next((x.get("demand_effect") for x in plays.LOCAL_CALENDAR if x["id"] == c.get("id")), None) or c.get("demand_effect") or ""
        cards.append(f'<div class="bs-tl-item"><span class="bs-date">{esc(cal_dates(c))}</span> '
                     f'<span class="bs-muted" style="white-space:nowrap">{esc(when)}</span><div class="bs-card-title" style="font-size:1rem">{esc(c["name"])}</div>'
                     f'<div style="color:{color};font-weight:700;margin-bottom:4px">{arrow} {esc(what)}</div>'
                     f'<div class="bs-muted" style="margin-bottom:8px">{esc(effect)}</div>{link}</div>')
    html_block(f'<div class="bs-tl">{"".join(cards)}</div>')


def rival_card(r: dict) -> None:
    status = r.get("status") or "n/a"
    n = r.get("last_30d_count")
    last, overall = r.get("last_30d_rating"), r.get("rating")
    if last is not None and overall is not None:
        d = last - overall
        delta = (f'<span class="{"bs-delta-down" if d < 0 else "bs-delta-up"}">{"▼" if d < 0 else "▲"} {abs(d):.1f}</span>'
                 f' <span class="bs-muted">vs {stars(overall)} overall</span>')
    else:
        delta = f'<span class="bs-muted">no reviews in 30 days · {stars(overall)} overall</span>'
    reply = "n/a" if r.get("reply_rate") is None else format(r["reply_rate"], ".0%")
    html_block(f'<div class="bs-card bs-eq-watch" style="margin-bottom:6px"><div class="bs-card-title" style="margin-top:0">{esc(r["name"])}</div>'
               f'{badge(f"{status} · n={n or 0}", STATUS_COLOR.get(status, "gray"), GLOSSARY.get(status))}'
               f'<div style="margin-top:10px"><span class="bs-muted">Last 30 days</span><br>'
               f'<span class="bs-big">{stars(last) if last is not None else "n/a"}</span> {delta}</div>'
               f'<div style="margin-top:8px">New reviews in 7 days: <b>{r.get("new_last_7d", 0)}</b> · Owner replies: <b>{reply}</b></div>'
               f'<div class="bs-muted" style="margin-top:6px">{esc(r.get("status_reason") or "")}</div></div>')
    low = r.get("newest_low_review")
    with st.expander("Newest 1-2 star review"):
        if low:
            html_block(f'<span class="bs-quote">"{esc(low["quote"])}"</span><br><span class="bs-muted">'
                       f'{esc((low.get("iso_date") or "")[:10])} · {int(low.get("rating") or 0)} star · {esc(low.get("source"))}</span>')
        else:
            st.caption("None in the fetched reviews.")


def move_card(i: int, m: dict) -> None:
    lane = m.get("lane") or (plays.PLAY_BY_ID.get(m.get("play_id")) or {}).get("lane") or "n/a"
    t_label, t_color = (("Claude's idea", "violet") if m.get("play_id") is None else (f"Playbook #{m['play_id']}", "teal"))
    ss = sentences(m.get("move")) or [m.get("move") or ""]
    when = m.get("when") or ""
    days = [date.fromisoformat(d) for d in re.findall(r"\d{4}-\d{2}-\d{2}", when)]
    if len(days) >= 2:
        when_short = f"{_md(min(days))} to {_md(max(days))}"
    elif days:
        when_short = f"from {_md(days[0])}"
    else:
        when_short = re.split(r"[;(,]", when)[0].strip()
        when_short = when_short if len(when_short) <= 32 else when_short[:31] + "…"
    html_block(f'<div><span class="bs-num-circle">{i}</span>{badge(lane, LANE_COLOR.get(lane, "gray"))}{badge(t_label, t_color)}</div>'
               f'<div class="bs-card-title">{esc(ss[0])}</div>'
               + (f'<div class="bs-muted" style="margin-bottom:8px">{esc(" ".join(ss[1:]))}</div>' if len(ss) > 1 else "")
               + f'<span class="bs-date" title="{esc(when)}">When · {esc(when_short)}</span>'
               f'<div style="margin-top:10px"><span class="bs-muted">Why now</span><br>{bold_numbers(" ".join(sentences(m.get("why_now"))[:3]))}</div>')
    html_block('<div class="bs-muted" style="margin:10px 0 2px 0">Instagram caption (copy button on hover)</div>')
    st.code(m.get("promo_copy") or "", language=None, wrap_lines=True)
    html_block(f'<div class="bs-muted" style="margin-top:6px">In-store sign</div><div class="bs-sign">{esc(m.get("in_store_sign"))}</div>'
               f'<span class="bs-kpichip">KPI · {esc(m.get("kpi"))}</span>')


SENSITIVE = re.compile(r"hospital|passed away|died|illness|injur|accident|funeral|gofundme", re.I)


def render_check(res: dict, label: str) -> None:
    html_block(f'<div class="bs-muted" style="margin:6px 0">{esc(label)}: {esc(res.get("checked_at"))} · '
               f'Tavily Monitor (news, past week) + Google reviews (SerpApi)</div>')
    for n in res.get("notes") or []:
        st.caption(n)
    news = res.get("news") or []
    personal = [x for x in news if SENSITIVE.search(f"{x.get('title')} {x.get('snippet')}")]
    public = [x for x in news if x not in personal]
    new_news = [x for x in public if x.get("new")]
    new_revs = [r for r in res.get("reviews") or [] if r.get("new")]
    html_block('<div class="bs-h3">New since last check</div>')
    rows = [f'<div style="margin-bottom:8px">{badge("NEW", "teal")}<b>{esc(x["rival"])}</b>: '
            f'<a href="{esc(x["url"])}" target="_blank">{esc(x.get("title"))}</a> '
            f'<span class="bs-chip">{esc(x.get("domain"))}</span><span class="bs-muted">{esc(re.sub(r"\s+\d{2}:\d{2}:\d{2}.*$", "", x.get("published_date") or ""))}</span></div>'
            for x in new_news]
    rows += [f'<div style="margin-bottom:8px">{badge("NEW", "teal")}<b>{esc(r["rival"])}</b> · {int(r.get("rating") or 0)} star · '
             f'{esc((r.get("iso_date") or "")[:10])} <span class="bs-chip">Google review</span><br>'
             f'<span class="bs-quote">{esc((r.get("snippet") or "(rating only, no text)")[:280])}</span></div>' for r in new_revs]
    if rows:
        html_block("".join(rows))
    else:
        empty_state("Nothing new since the last check.")
    seen = [x for x in public if not x.get("new")]
    if seen:
        with st.expander(f"Already seen ({len(seen)})"):
            html_block("".join(f'<div>{esc(x["rival"])}: <a href="{esc(x["url"])}" target="_blank">{esc(x.get("title"))}</a> '
                               f'<span class="bs-chip">{esc(x.get("domain"))}</span></div>' for x in seen))
    if personal:
        with st.expander(f"Personal news about a rival (hidden by default) · {len(personal)}"):
            st.caption("Items about a person's health, death, accidents or fundraisers. Never used for moves.")
            html_block("".join(f'<div>{esc(x["rival"])}: <a href="{esc(x["url"])}" target="_blank">{esc(x.get("title"))}</a> '
                               f'<span class="bs-chip">{esc(x.get("domain"))}</span></div>' for x in personal))


def render_operate(run) -> None:
    sig = D(run, "signals")
    if not sig:
        empty_state("Run a scout first (sidebar). This tab is built from the same run.")
        return
    as_of = date.fromisoformat(run.get("as_of") or date.today().isoformat())
    end = as_of + timedelta(days=6)
    html_block(f'<div class="bs-section">This week for your shop</div>'
               f'<div class="bs-muted" style="margin-bottom:6px">{_md(as_of)} to {_md(end)}, {end.year} · '
               f'You\'ve opened. Here\'s your rivals\' week.</div>')
    src_badge("Rival watch: Google + Yelp reviews (SerpApi) · moves: Claude (Opus) · calendar: UW, KIRO 7")
    safe("Coming up", coming_up, as_of)
    rws = sorted(sig.get("rival_watch") or [], key=lambda r: bs.STATUS_ORDER.get(r.get("status"), 9))
    key = f"{run.get('concept')}|{run.get('area')}|{run.get('as_of')}|{len(rws)}"
    if st.session_state.get("toasted") != key:
        for r in rws:
            if r.get("status") == "Unusual dip":      # several shops are tested, so a possible dip is expected by chance
                st.toast(f"{r['name']}: {r['status']} · {r.get('status_reason')}", icon="⚠️")
        st.session_state.toasted = key
    html_block(f'<div class="bs-h3">Rival watch {tip("Unusual dip")}</div>')
    how("Unusual dip and Possible dip first. n = recent reviews behind the status.")
    cols = st.columns(3)
    for i, r in enumerate(rws):
        with cols[i % 3]:
            safe(r["name"], rival_card, r)
    if not rws:
        empty_state("No rivals to watch in this run.")
    mv = D(run, "moves") or {}
    html_block('<div class="bs-h3">3 moves this week</div>')
    if mv.get("error"):
        st.warning(f"Moves failed: {mv['error']}")
    moves = mv.get("moves") or []
    if not moves and not mv.get("error"):
        empty_state("No moves in this run.")
    for i, (col, m) in enumerate(zip(st.columns(3), moves), 1):
        with col:
            with st.container(border=True):
                safe("Move", move_card, i, m)
    html_block('<div class="bs-h3">Check rivals now</div>')
    st.caption("Live check (also in demo mode): a Tavily news search per rival (past week), plus the newest Google "
               "reviews for Unusual dip / Possible dip rivals unless SERPAPI_MODE=cache_only (max 6 SerpApi calls, "
               "credit guard on). Personal news about a rival is hidden and never used for moves.")
    if st.button("Check rivals now", key="check_rivals", icon=":material/radar:"):
        with st.spinner("Checking rivals (Tavily news + Google reviews)..."):
            try:
                st.session_state.check = bs.check_rivals(run)
            except Exception as e:  # noqa: BLE001
                st.session_state.check = {"notes": [f"Check failed: {type(e).__name__}: {e}"]}
    if st.session_state.get("check"):
        safe("Check rivals", render_check, st.session_state.check, "This check")
    else:
        try:
            snap = bs.load_run(bs.watch_path(run["concept"], run["area"]))
        except (OSError, ValueError, KeyError):
            snap = None
        if snap and snap.get("last_result"):
            safe("Last check", render_check, snap["last_result"], "Last check")
        else:
            empty_state("No check yet. Press Check rivals now to pull this week's news and reviews.")


# ---------- page ----------

def render_open(run, hero_slot, slots, final: bool = True, replaying: bool = False) -> None:
    st.session_state.render_pass = st.session_state.get("render_pass", 0) + 1
    st.session_state.final_pass = final
    with hero_slot.container():
        safe("Hero", render_hero, run, None if replaying else 1.0)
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


LOGO = ('<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#0B0D12" stroke-width="2.3" '
        'stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-6.5-5.6-6.5-10.5a6.5 6.5 0 0 1 13 0C18.5 15.4 12 21 12 21z"/>'
        '<circle cx="12" cy="10.5" r="2.4"/></svg>')
FADE_CSS = "<style>.bs-card,.bs-insight,.bs-hero,.bs-tl-item{animation:bsFade .5s ease both}</style>"
LEGEND = [("map", "Google Maps + Google reviews · SerpApi"), ("reviews", "Yelp + Yelp reviews · SerpApi"),
          ("travel_explore", "Tavily List · Entity · Search · Monitor"), ("menu_book", "Claude Sonnet 5.5 reads reviews and menus"),
          ("psychology", "Claude Opus 5.5 decides verdict, plays, moves"), ("calculate", "Python computes every count and score")]

style_slot = st.empty()
with st.sidebar:
    html_block('<div class="bs-h3" style="font-size:1.15rem">Scout a block</div>'
               '<div class="bs-muted" style="margin-bottom:8px">A business idea and a Seattle neighborhood.</div>')
    concept = st.text_input("Concept", "bubble tea")
    area = st.text_input("Neighborhood", "University District")
    demo = st.toggle("Demo mode", value=True, help="Replays the latest saved run stage by stage. No API calls.")
    run_btn = st.button("Run", type="primary", width="stretch", icon=":material/play_arrow:")
    st.divider()
    html_block('<div class="bs-muted" style="margin-bottom:4px">Sources</div><div class="bs-legend">'
               + "".join(f'<div><span class="bs-icon" style="font-size:16px">{i}</span>{esc(t)}</div>' for i, t in LEGEND)
               + "</div>")
    st.divider()
    if demo:
        _saved = bs.latest_run(concept, area) or bs.latest_run() or {}
        fu = ((_saved.get("usage") or {}).get("serpapi") or {})
        left_note = " (as of the saved run)"
    else:
        fu, left_note = serp_footer(), ""
    left = fu.get("plan_searches_left")
    st.caption(f"SerpApi searches left: {'n/a' if left is None else f'{left:,}'}{left_note} · SERPAPI_MODE: {serp.mode()}")

html_block(f'<div class="bs-header"><div class="bs-logo">{LOGO}</div><div class="bs-title">Block Scout</div></div>'
           '<div class="bs-subtitle">Local market intelligence for Seattle small businesses · Claude + Tavily</div>')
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
        if demo:
            style_slot.markdown(FADE_CSS, unsafe_allow_html=True)
        try:
            for ev in events:
                if ev["type"] == "stage":
                    run["stages"][ev["name"]] = {"source": ev["source"], "data": ev["data"]}
                    label, src = STAGES.get(ev["name"], (ev["name"], ev["source"]))
                    err = ev["data"].get("error") if isinstance(ev["data"], dict) else None
                    status.write(f"{'⚠️' if err else '✅'} **{label}** · {src}" + (f" · {err}" if err else ""))
                    render_open(run, hero_slot, slots, final=False, replaying=demo)
                else:
                    final = saved if demo else bs.load_run(ev["run_path"])
                    run.update(usage=final.get("usage"), timings=final.get("timings"), path=ev.get("run_path"))
            if demo:  # KPI chips count up (~0.6 s), replay only
                for i in range(1, 13):
                    with hero_slot.container():
                        safe("Hero", render_hero, run, i / 12)
                    time.sleep(0.05)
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
