"""Render the narrated Block Scout demo video, fully scripted (no human recording).

Dev-only tools (requirements-dev.txt): playwright, edge-tts, imageio-ffmpeg, mutagen, pyyaml.
Needs the app running in another terminal (in legacy/):  streamlit run app.py
Then:
    python tools/make_video.py                       # TTS + record + assemble + frame check
    python tools/make_video.py --voice en-US-AvaNeural --rate +5%
    python tools/make_video.py --music path/to/bed.mp3
    python tools/make_video.py --no-record           # re-assemble the last recording (audio/music changes only)

Demo mode only: the app replays the latest saved run, so the only network calls are edge-tts (and the map
tiles the browser loads). "Check rivals now" is never clicked.
Outputs in videos/ (gitignored): tts/, voices/, raw/recording.webm, timeline.json,
block-scout-demo.mp4, block-scout-demo.srt, frames/.
"""
from __future__ import annotations

import argparse
import asyncio
import faulthandler
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

import edge_tts
import imageio_ffmpeg
import yaml
from mutagen.mp3 import MP3
from PIL import Image
from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the repo root
sys.path.insert(0, ROOT)
import block_scout as bs  # noqa: E402  (read-only: latest_run)

VID = os.path.join(ROOT, "videos")
TTS_DIR, VOICE_DIR = os.path.join(VID, "tts"), os.path.join(VID, "voices")
RAW_DIR, FRAME_DIR = os.path.join(VID, "raw"), os.path.join(VID, "frames")
RAW, TIMELINE = os.path.join(RAW_DIR, "recording.webm"), os.path.join(VID, "timeline.json")
MP4, SRT = os.path.join(VID, "block-scout-demo.mp4"), os.path.join(VID, "block-scout-demo.srt")
W, H = 1920, 1080
HOLD_PAD = 0.4
SAMPLE_VOICES = ["en-US-AndrewNeural", "en-US-AvaNeural", "en-US-BrianNeural"]
SAMPLE_TEXT = ("Opening a small business means betting your savings on a block you don't really know. "
               "Block Scout reads that block for you, and tells you where the gap is.")
FF = imageio_ffmpeg.get_ffmpeg_exe()


# ---------- facts from the saved run ----------

def run_facts(run: dict) -> dict:
    S = {k: v["data"] for k, v in run["stages"].items()}
    comp, profs, sig, an, strat = S["competitors"], S["profiles"], S["signals"], S["analysis"], S["strategy"]
    reviews_read = sum(v.get("fetched", 0) for p in profs for v in ((p.get("stats") or {}).get("by_source") or {}).values())
    theme_gaps = [g["opportunity_id"].split(":", 1)[1] for g in an.get("gaps") or []
                  if str(g.get("opportunity_id", "")).startswith("theme:")]
    top = theme_gaps[0] if theme_gaps else sig["complaint_share"][0]["theme"]
    second = theme_gaps[1] if len(theme_gaps) > 1 else sig["complaint_share"][1]["theme"]
    cands = [(r["theme"], c) for r in sig["pain_matrix"] if r["theme"] != top for c in r["cells"]]
    cell_theme, cell = max(cands, key=lambda tc: (tc[1].get("value") == "complained", tc[1].get("neg", 0)))
    wish = max(an.get("wishes") or [{"wish": "better options", "count": 0}], key=lambda w: w.get("count") or 0)["wish"]
    idea = next((w["play"] for w in strat.get("win_plays") or [] if w.get("play_id") is None), "a fresh idea")
    lower = lambda s: s[:1].lower() + s[1:] if len(s) > 1 and not s[1:2].isupper() else s
    idea = lower(idea)
    if not re.match(r"(a|an|the)\s", idea):
        idea = ("an " if idea[:1] in "aeiou" else "a ") + idea
    return {
        "concept": run["concept"], "area": run["area"], "verdict": strat.get("verdict", "go"),
        "n_rivals": len(comp.get("universe") or []), "n_reviews": f"{reviews_read:,}",
        "our_price": f"${strat['recommended_price']['price']:.2f}", "median_price": f"${sig['price_ladder']['median']:.2f}",
        "late_weekday": sig["hours_gap"]["per_day"]["monday"]["past_10pm"],
        "top_theme": top.capitalize(), "second_theme": second, "top_wish": lower(wish),
        "claude_idea": idea, "cell_theme": cell_theme, "cell_rival": cell["competitor"],
    }


def fill(obj, facts: dict):
    if isinstance(obj, str):
        return obj.format_map(facts)
    if isinstance(obj, list):
        return [fill(x, facts) for x in obj]
    if isinstance(obj, dict):
        return {k: fill(v, facts) for k, v in obj.items()}
    return obj


def load_sentences(script: dict, facts: dict) -> list[dict]:
    out = []
    for sc in script["scenes"]:
        for i, s in enumerate(sc["sentences"]):
            out.append({"scene": sc["id"], "chip": sc.get("chip"), "idx": i, "text": fill(s["text"], facts),
                        "pre": fill(s.get("pre") or [], facts), "actions": fill(s.get("actions") or [], facts)})
    return out


# ---------- voice ----------

async def _tts(jobs: list[tuple[str, str, str, str]]) -> None:
    """edge-tts rate-limits bursts: 2 at a time, up to 6 tries with backoff, atomic writes."""
    sem = asyncio.Semaphore(2)

    async def one(text, voice, rate, path):
        async with sem:
            for attempt in range(6):
                try:
                    await edge_tts.Communicate(text, voice, rate=rate).save(path + ".part")
                    os.replace(path + ".part", path)
                    await asyncio.sleep(0.3)
                    return
                except Exception as e:  # noqa: BLE001
                    if attempt == 5:
                        raise
                    print(f"  tts retry {attempt + 1} ({type(e).__name__})", flush=True)
                    await asyncio.sleep(2.0 * (attempt + 1))

    await asyncio.gather(*(one(*j) for j in jobs))


def make_tts(sentences: list[dict], voice: str, rate: str) -> None:
    os.makedirs(TTS_DIR, exist_ok=True)
    jobs = []
    for s in sentences:
        h = hashlib.sha1(f"{voice}|{rate}|{s['text']}".encode()).hexdigest()[:10]
        s["mp3"] = os.path.join(TTS_DIR, f"{s['scene']}-{s['idx']}-{h}.mp3")
        if not os.path.exists(s["mp3"]):
            jobs.append((s["text"], voice, rate, s["mp3"]))
    if jobs:
        print(f"tts: {len(jobs)} new clips with {voice} ({rate})")
        asyncio.run(_tts(jobs))
    for s in sentences:
        s["duration"] = round(MP3(s["mp3"]).info.length, 3)


def make_voice_samples() -> None:
    os.makedirs(VOICE_DIR, exist_ok=True)
    jobs = [(SAMPLE_TEXT, v, "+0%", os.path.join(VOICE_DIR, f"_{v}.mp3")) for v in SAMPLE_VOICES
            if not os.path.exists(os.path.join(VOICE_DIR, f"{v}.mp3"))]
    if not jobs:
        return
    asyncio.run(_tts(jobs))
    for _, v, _, tmp in jobs:
        subprocess.run([FF, "-y", "-loglevel", "error", "-i", tmp, "-t", "8", "-c:a", "copy",
                        os.path.join(VOICE_DIR, f"{v}.mp3")], check=True)
        os.remove(tmp)
    print("voice samples:", ", ".join(f"videos/voices/{v}.mp3" for v in SAMPLE_VOICES))


# ---------- overlays (injected into the page) ----------

OVERLAY_JS = r"""() => {
if (window.bsv) return;
const css = `
[data-testid="stToastContainer"]{display:none!important}
#bsv-chip{position:fixed;top:22px;left:26px;z-index:2147483646;padding:9px 18px;border-radius:999px;
  background:rgba(20,184,166,.95);color:#0B0D12;font:700 20px "Segoe UI",system-ui,sans-serif;letter-spacing:.01em;
  box-shadow:0 8px 22px rgba(0,0,0,.45);transition:opacity .35s ease;opacity:0;pointer-events:none}
#bsv-cap{position:fixed;left:0;right:0;margin:0 auto;width:fit-content;bottom:44px;z-index:2147483646;max-width:1500px;
  padding:14px 30px;border-radius:24px;background:rgba(9,11,16,.84);color:#fff;font:500 28px/1.38 "Segoe UI",system-ui,sans-serif;
  text-align:center;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;
  box-shadow:0 10px 34px rgba(0,0,0,.5);border:1px solid rgba(255,255,255,.08);transition:opacity .25s ease;opacity:0;pointer-events:none}
#bsv-ring{position:fixed;z-index:2147483644;border:3px solid #14B8A6;border-radius:14px;pointer-events:none;
  box-shadow:0 0 0 6px rgba(20,184,166,.22),0 0 36px rgba(20,184,166,.45);transition:all .45s ease;opacity:0}
#bsv-cursor{position:fixed;z-index:2147483647;width:26px;height:26px;border-radius:50%;pointer-events:none;opacity:0;
  background:rgba(255,255,255,.10);border:2.5px solid rgba(255,255,255,.95);box-sizing:border-box;
  box-shadow:0 0 0 3px rgba(20,184,166,.45),0 6px 16px rgba(0,0,0,.5);
  transform:translate(-50%,-50%);transition:left .4s cubic-bezier(.4,0,.2,1),top .4s cubic-bezier(.4,0,.2,1),transform .15s,opacity .3s}
#bsv-cursor.down{transform:translate(-50%,-50%) scale(.75)}
#bsv-title{position:fixed;inset:0;z-index:2147483640;display:flex;flex-direction:column;align-items:center;justify-content:center;
  background:radial-gradient(1100px 620px at 28% 22%,rgba(20,184,166,.30),transparent 62%),
             radial-gradient(900px 520px at 82% 88%,rgba(56,189,248,.14),transparent 62%),#0B0D12;
  transition:opacity .7s ease;opacity:0;pointer-events:none;color:#E6E8EE;font-family:"Segoe UI",system-ui,sans-serif}
#bsv-title .logo{width:112px;height:112px;border-radius:30px;background:linear-gradient(135deg,#2DD4BF,#0E7490);
  display:flex;align-items:center;justify-content:center;box-shadow:0 18px 50px rgba(20,184,166,.35)}
#bsv-title h1{font-size:104px;font-weight:800;letter-spacing:-.025em;margin:34px 0 10px 0;color:#F1F3F7}
#bsv-title p{font-size:36px;color:#AEB4C0;margin:0;font-weight:400}
`;
const style = document.createElement('style'); style.textContent = css; document.head.appendChild(style);
const mk = id => { const d = document.createElement('div'); d.id = id; document.body.appendChild(d); return d; };
const chip = mk('bsv-chip'), cap = mk('bsv-cap'), ring = mk('bsv-ring'), title = mk('bsv-title'), cur = mk('bsv-cursor');
cur.style.left = '1560px'; cur.style.top = '700px';
const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
const scroller = () => document.querySelector('[data-testid="stMain"]');
function find(spec) {
  if (!spec) return null;
  let els = [];
  if (spec.after_text) {
    const h = [...document.querySelectorAll('.bs-h3, .bs-section, h1, h2, h3')].find(e => vis(e) && e.innerText.includes(spec.after_text));
    if (!h) return null;
    els = [...document.querySelectorAll(spec.css)].filter(e => vis(e) && (h.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING));
  } else if (spec.heading) {
    const h = [...document.querySelectorAll('.bs-h3, .bs-section')].find(e => vis(e) && e.innerText.includes(spec.heading));
    els = h ? [h] : [];
  } else {
    els = [...document.querySelectorAll(spec.css)].filter(e => spec.any || vis(e));
    if (spec.text) els = els.filter(e => (e.innerText || '').includes(spec.text));
  }
  let el = els[spec.index || 0] || null;
  if (el && spec.closest) el = el.closest(spec.closest) || el;
  return el;
}
function rect(spec) {
  if (!spec) return null;
  const parts = spec.union ? spec.union.map(find).filter(Boolean) : [find(spec)].filter(Boolean);
  if (!parts.length) return null;
  const rs = parts.map(e => e.getBoundingClientRect());
  const l = Math.min(...rs.map(r => r.left)), t = Math.min(...rs.map(r => r.top));
  const r = Math.max(...rs.map(r => r.right)), b = Math.max(...rs.map(r => r.bottom));
  return {left: l, top: t, width: r - l, height: b - t, inSidebar: !!parts[0].closest('[data-testid="stSidebar"]')};
}
let ringSpec = null;
function place() {
  const r = rect(ringSpec);
  if (!r) { ring.style.opacity = 0; return; }
  const p = 10;
  ring.style.left = (r.left - p) + 'px'; ring.style.top = (r.top - p) + 'px';
  ring.style.width = (r.width + 2 * p) + 'px'; ring.style.height = (r.height + 2 * p) + 'px'; ring.style.opacity = 1;
}
setInterval(place, 50);
window.bsv = {
  find,
  chip(t) { if (t) chip.textContent = t; chip.style.opacity = t ? 1 : 0; },
  caption(t) { if (t) cap.textContent = t; cap.style.opacity = t ? 1 : 0; },
  ring(spec) { ringSpec = spec; place(); },
  cursor(x, y) { cur.style.left = x + 'px'; cur.style.top = y + 'px'; },
  press(on) { cur.classList.toggle('down', !!on); },
  center(spec) { const r = rect(spec); return r ? [r.left + r.width / 2, r.top + r.height / 2] : null; },
  box(spec) { const r = rect(spec); return r ? [r.left, r.top, r.width, r.height] : null; },
  title(show, t, sub) {
    if (show) title.innerHTML = '<div class="logo"><svg width="60" height="60" viewBox="0 0 24 24" fill="none" stroke="#0B0D12" ' +
      'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-6.5-5.6-6.5-10.5a6.5 6.5 0 0 1 13 0C18.5 15.4 12 21 12 21z"/>' +
      '<circle cx="12" cy="10.5" r="2.4"/></svg></div><h1>' + t + '</h1><p>' + (sub || '') + '</p>';
    title.style.opacity = show ? 1 : 0;
    cur.style.opacity = show ? 0 : 1;
  },
  // Smooth-scroll the main pane so the element sits in the band between the header and the caption.
  scrollTo(spec, mode) {
    const r = rect(spec), s = scroller();
    if (!r || !s || r.inSidebar) return false;
    const top = 84, bottom = window.innerHeight - 170, band = bottom - top;
    const inView = r.top >= top && r.top + r.height <= bottom;
    if (mode === 'ifneeded' && inView) return false;
    let delta = (r.height > band * 0.92 || mode === 'top' || mode === 'ifneeded') ? r.top - top - 6
                                                                                     : (r.top + r.height / 2) - (top + band / 2);
    if (Math.abs(delta) < 4) return false;
    s.scrollTo({top: s.scrollTop + delta, behavior: 'smooth'});
    return true;
  },
  cell(spec, idx) {  // center of the idx-th rect of a Vega SVG chart (data order)
    const c = find(spec); if (!c) return null;
    const g = c.querySelector('g.mark-rect'); if (!g) return null;
    const paths = g.querySelectorAll('path'); const p = paths[idx]; if (!p) return null;
    const r = p.getBoundingClientRect(); return [r.left + r.width * 0.2, r.top + r.height / 2, paths.length];
  },
};
}"""


class Director:
    def __init__(self, page, run: dict):
        self.page, self.run = page, run

    def js(self, expr: str, arg=None):
        return self.page.evaluate(expr, arg)

    def center(self, spec):
        return self.js("s => window.bsv.center(s)", spec)

    def point(self, spec, where: str = "corner"):
        b = self.js("s => window.bsv.box(s)", spec)
        if not b or where == "none":
            return None
        x, y, w, h = b
        if where == "center":
            return [x + w / 2, y + h / 2]
        if where == "right":
            return [min(x + w + 28, W - 40), y + h / 2]
        return [min(x + w - 30, W - 40), max(y + 30, 96)]  # top-right corner, inside the element

    def glide(self, xy) -> None:
        if xy:
            self.js("p => window.bsv.cursor(p[0], p[1])", xy)
            time.sleep(0.42)

    def settle(self, first: float = 0.25, limit: float = 2.0) -> None:
        """Wait until the main pane's scroll position stops changing."""
        get = "() => { const s = document.querySelector('[data-testid=\"stMain\"]'); return s ? s.scrollTop : 0; }"
        time.sleep(first)
        prev, still, t_end = self.js(get), 0, time.monotonic() + limit
        while time.monotonic() < t_end and still < 2:
            time.sleep(0.08)
            cur = self.js(get)
            still = still + 1 if abs(cur - prev) < 0.5 else 0
            prev = cur

    def scroll(self, spec, mode="center") -> None:
        """Smooth scroll, then wait until it settles (long scrolls take longer)."""
        if self.js("a => window.bsv.scrollTo(a[0], a[1])", [spec, mode]):
            self.settle()

    def click_at(self, xy) -> None:
        self.js("() => window.bsv.press(true)")
        self.page.mouse.click(xy[0], xy[1])
        time.sleep(0.12)
        self.js("() => window.bsv.press(false)")

    def do(self, a: dict) -> None:
        t0 = time.monotonic()
        faulthandler.dump_traceback_later(60, exit=True)  # watchdog: a stuck action dumps its stack and exits
        try:
            self._do(a)
        finally:
            faulthandler.cancel_dump_traceback_later()
            took = time.monotonic() - t0
            if took > 0.5 and a["do"] not in ("pause", "title"):
                print(f"           {a['do']} took {took:.2f}s", flush=True)

    def _do(self, a: dict) -> None:
        kind, target = a["do"], a.get("target")
        if kind == "title":
            self.js("a => window.bsv.title(a[0], a[1], a[2])", [a.get("show", True), a.get("title", ""), a.get("subtitle", "")])
        elif kind == "ring":
            self.js("s => window.bsv.ring(s)", target)
        elif kind == "focus":
            self.scroll(target, a.get("mode", "center"))
            self.js("s => window.bsv.ring(s)", a["ring"] if "ring" in a else target)
            self.glide(self.point(target, a.get("cursor", "corner")))
        elif kind == "click":
            self.scroll(target, "ifneeded")
            xy = self.center(target)
            if xy:
                self.glide(xy)
                self.click_at(xy)
                time.sleep(0.3)
        elif kind == "click_tab":
            spec = {"css": '[role="tab"]', "text": a["name"]}
            self.scroll(spec, "ifneeded")
            xy = self.center(spec)
            self.js("s => window.bsv.ring(s)", spec)
            self.glide(xy)
            if xy:
                self.click_at(xy)
            time.sleep(0.25)
        elif kind == "type":
            xy = self.center(target)
            self.glide(xy)
            if xy:
                self.click_at(xy)
                self.page.keyboard.press("Control+A")
                self.page.keyboard.type(a["text"], delay=22)
        elif kind == "hover_cell":
            pm = self.run["stages"]["signals"]["data"]["pain_matrix"]
            ti = [r["theme"] for r in pm].index(a["theme"])
            cells = pm[ti]["cells"]
            idx = ti * len(cells) + [c["competitor"] for c in cells].index(a["rival"])
            xy = self.js("a => window.bsv.cell(a[0], a[1])", [a["chart"], idx])
            if xy:
                self.glide(xy[:2])
                self.page.mouse.move(xy[0] - 30, xy[1] - 8)
                self.page.mouse.move(xy[0], xy[1], steps=12)
                time.sleep(0.25)
                self.page.mouse.move(xy[0] + 2, xy[1] + 1, steps=3)
        elif kind == "wait_text":
            try:
                self.page.get_by_text(a["text"], exact=False).first.wait_for(timeout=int(a.get("timeout", 30) * 1000))
            except PWTimeout:
                print(f"  warning: '{a['text']}' not seen")
        elif kind == "js_click":
            ok = self.js("s => { const e = window.bsv.find(s); if (e) e.click(); return !!e; }", target)
            if not ok:
                print(f"  warning: js_click target not found {target}")
        elif kind == "close_toasts":
            try:
                self.page.locator('[data-testid="stToast"]').first.wait_for(timeout=int(a.get("wait", 0) * 1000) or 1)
            except PWTimeout:
                pass
            for btn in self.page.locator('[data-testid="stToast"] button').all():
                try:
                    btn.click(timeout=500, force=True)
                except Exception:  # noqa: BLE001  (toast already gone)
                    pass
        elif kind == "scroll_top":
            self.js("() => { const s = document.querySelector('[data-testid=\"stMain\"]'); s && s.scrollTo({top: 0, behavior: 'smooth'}); }")
            self.settle(0.2)
        elif kind == "pause":
            time.sleep(float(a.get("s", 0.4)))
        else:
            raise ValueError(f"unknown action {kind}")


# ---------- record ----------

def record(url: str, sentences: list[dict], run: dict) -> dict:
    shutil.rmtree(RAW_DIR, ignore_errors=True)
    os.makedirs(RAW_DIR, exist_ok=True)
    with sync_playwright() as p:
        # Default headless GL only: forcing ANGLE/SwiftShader froze the screencast on the top-level tab switch.
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1,
                                  record_video_dir=RAW_DIR, record_video_size={"width": W, "height": H})
        page = ctx.new_page()
        page.set_default_timeout(20000)
        rec0 = time.monotonic()
        page.goto(url, wait_until="networkidle")
        page.get_by_role("button", name=re.compile(r"(^|\s)Run$")).wait_for(timeout=60000)
        page.wait_for_timeout(1500)
        page.evaluate(OVERLAY_JS)
        d = Director(page, run)
        first = sentences[0]["actions"]
        if first and first[0].get("do") == "title":  # title card fully visible at t=0 of the final video
            d.do(first[0])
            sentences[0]["actions"] = first[1:]
            time.sleep(0.9)
        scene = None
        for s in sentences:
            if s["scene"] != scene:
                scene = s["scene"]
                page.evaluate("t => window.bsv.chip(t)", s.get("chip"))
            for a in s.get("pre") or []:  # silent transition before the line is spoken
                d.do(a)
            start = time.monotonic()
            s["start"] = round(start - rec0, 3)
            page.evaluate("t => window.bsv.caption(t)", s["text"])
            print(f"  {s['start']:7.2f}s  {s['scene']}.{s['idx']}  {s['text'][:70]}", flush=True)
            for a in s["actions"]:
                wait = start + float(a.get("at", 0)) - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                d.do(a)
            rest = start + s["duration"] + HOLD_PAD - time.monotonic()
            if rest > 0:
                time.sleep(rest)
            s["end"] = round(time.monotonic() - rec0, 3)
        page.evaluate("() => window.bsv.caption(null)")
        time.sleep(0.6)
        end = round(time.monotonic() - rec0, 3)
        video = page.video
        ctx.close()
        browser.close()
        shutil.move(video.path(), RAW)
    tl = {"sentences": [{k: s[k] for k in ("scene", "idx", "text", "mp3", "duration", "start", "end")} for s in sentences],
          "end": end}
    with open(TIMELINE, "w", encoding="utf-8") as f:
        json.dump(tl, f, indent=1)
    return tl


# ---------- assemble ----------

def _ts(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def assemble(tl: dict, music: str | None) -> float:
    ss = tl["sentences"]
    t0 = ss[0]["start"]
    length = tl["end"] - t0
    cmd = [FF, "-y", "-loglevel", "error", "-ss", f"{t0:.3f}", "-i", RAW]
    filters = []
    for i, s in enumerate(ss, 1):
        cmd += ["-i", s["mp3"]]
        delay = max(0, int(round((s["start"] - t0) * 1000)))
        filters.append(f"[{i}:a]aresample=48000,adelay=delays={delay}:all=1[a{i}]")
    n = len(ss)
    filters.append("".join(f"[a{i}]" for i in range(1, n + 1))
                   + f"amix=inputs={n}:normalize=0:dropout_transition=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,apad[voice]")
    out = "[voice]"
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]
        filters.append(f"[{n + 1}:a]loudnorm=I=-36:TP=-2:LRA=11,aresample=48000[bed]")  # ~20 dB under the voice
        filters.append("[voice][bed]amix=inputs=2:normalize=0:duration=first[aout]")
        out = "[aout]"
    cmd += ["-filter_complex", ";".join(filters), "-map", "0:v", "-map", out, "-t", f"{length:.3f}", "-r", "30",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", MP4]
    subprocess.run(cmd, check=True)
    with open(SRT, "w", encoding="utf-8") as f:
        for i, s in enumerate(ss, 1):
            a, b = s["start"] - t0, s["start"] - t0 + s["duration"] + 0.2
            f.write(f"{i}\n{_ts(a)} --> {_ts(b)}\n{s['text']}\n\n")
    return length


def frames(tl: dict) -> list[str]:
    shutil.rmtree(FRAME_DIR, ignore_errors=True)
    os.makedirs(FRAME_DIR, exist_ok=True)
    t0, paths = tl["sentences"][0]["start"], []
    for k, s in enumerate(tl["sentences"]):
        mid = s["start"] - t0 + (s["duration"] + HOLD_PAD) / 2
        path = os.path.join(FRAME_DIR, f"{k:02d}-{s['scene']}-{s['idx']}.png")
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", f"{mid:.3f}", "-i", MP4, "-frames:v", "1", path], check=True)
        if os.path.exists(path):
            paths.append(path)
        else:
            print(f"  warning: no frame at {mid:.1f}s for {s['scene']}.{s['idx']} (recording shorter than the timeline?)")
    for n in range(0, len(paths), 4):  # 2x2 contact sheets for review
        sheet = Image.new("RGB", (1920, 1080), "#000")
        for j, pth in enumerate(paths[n:n + 4]):
            sheet.paste(Image.open(pth).resize((956, 538)), ((j % 2) * 964, (j // 2) * 542))
        sheet.save(os.path.join(FRAME_DIR, f"_sheet-{n // 4 + 1}.png"))
    return paths


def main() -> int:
    ap = argparse.ArgumentParser(description="Render the Block Scout demo video")
    ap.add_argument("--script", default=os.path.join(ROOT, "legacy", "tools", "video_script.yaml"))
    ap.add_argument("--voice", default=None, help="edge-tts voice (default from the script)")
    ap.add_argument("--rate", default=None, help='speech rate, e.g. "+5%%"')
    ap.add_argument("--url", default=None)
    ap.add_argument("--music", default=None, help="optional music bed, mixed ~20 dB under the voice")
    ap.add_argument("--no-record", action="store_true", help="re-assemble the last recording")
    args = ap.parse_args()

    with open(args.script, encoding="utf-8") as f:
        script = yaml.safe_load(f)
    run = bs.latest_run()
    if not run:
        print("No saved run in runs/block_scout/. Run the engine once first.")
        return 1
    facts = run_facts(run)
    print("facts:", json.dumps(facts, ensure_ascii=False))
    voice, rate = args.voice or script.get("voice", "en-US-AndrewNeural"), args.rate or script.get("rate", "+0%")
    make_voice_samples()
    if args.no_record:
        with open(TIMELINE, encoding="utf-8") as f:
            tl = json.load(f)
    else:
        sentences = load_sentences(script, facts)
        make_tts(sentences, voice, rate)
        print(f"narration: {sum(s['duration'] for s in sentences):.1f} s of speech in {len(sentences)} sentences")
        tl = record(args.url or script.get("url", "http://localhost:8501"), sentences, run)
    length = assemble(tl, args.music)
    paths = frames(tl)
    print(f"video: {os.path.relpath(MP4, ROOT)}  length {int(length // 60)}:{length % 60:04.1f}")
    print(f"subtitles: {os.path.relpath(SRT, ROOT)}  raw: {os.path.relpath(RAW, ROOT)}  frames: {len(paths)} in videos/frames/")
    if length > 120:
        longest = sorted(tl["sentences"], key=lambda s: -s["duration"])[:4]
        print("OVER 2:00. Longest lines:", "; ".join(f"{s['scene']}.{s['idx']} ({s['duration']:.1f}s)" for s in longest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
