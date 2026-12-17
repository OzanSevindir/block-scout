"""Render the narrated Block Scout demo video from tools/demo_script.yaml, fully scripted (no human recording).

Dev-only (requirements-dev.txt: Playwright, imageio-ffmpeg, PyYAML, mutagen, Pillow, requests; edge-tts for the
fallback voice). With a production build of the site running on port 3210:

    python tools/make_demo.py --plan          # facts, differences from the script, characters and credits; spends nothing
    python tools/make_demo.py --tts none      # a silent rehearsal with estimated timings; spends nothing
    python tools/make_demo.py                 # voice (cached), record, assemble, .srt, contact sheets, timeline
    python tools/make_demo.py --no-record     # put the last recording together again (sound or size changes only)
    python tools/make_demo.py --tts edge      # the fallback voice (edge-tts, en-US-AndrewNeural)
    python tools/make_demo.py --script OTHER.yaml --name roomy --target-mb 0  # a variant beside the main cut, no size target

How it works:
- The script's scenes and actions are YAML. Every number and phrase that comes from the report is a {slot}, filled
  from samples/*.json by key (`facts:` in the YAML); what the script's author typed for it is kept as `said`, and
  every difference is printed.
- Voice: ElevenLabs text to speech, one request a scene (one natural take), with character timestamps. Captions and
  actions are timed per sentence, or on a phrase, from those timestamps. [tags] in square brackets go to the voice
  and never to a caption or the .srt. Every clip is cached in videos/tts/ under a hash of its text, voice, model
  and settings, so a re-render that changes no words spends nothing. Before generating, the characters to send
  and the account's remaining credits are printed, and a run that would send more than --max-chars stops.
  The key is read from ELEVENLABS_API_KEY (or ELEVEN_LABS_API_KEY) in the environment or .env, and never printed.
- Recording: Chromium's screencast of the real site, the page laid out at 1440x810 and drawn at 1280x720, with
  the overlays drawn in the page: a spotlight (the rest dimmed, a dark outline), question cards, a cursor that
  glides, eased scrolling, and captions on a white band. Requests to /api/ are blocked and counted: the count
  must be zero.
- Assembly: ffmpeg joins the frames by their own times at 30 frames a second, mixes the clips where each scene's
  voice began, normalises loudness, and encodes the picture in two passes at the bitrate that brings the whole
  file to about 9.7 MB, under GitHub's 10 MB for a README video.

Outputs in videos/ (gitignored): tts/, raw/, timeline.json, block-scout-demo.mp4, .srt, .m4a, frames/.
Review aids (committed): docs/design/r8/video-frames-*.png and docs/design/r8/timeline.md.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

import imageio_ffmpeg
import requests
import yaml
from mutagen.mp3 import MP3
from PIL import Image, ImageDraw, ImageFont
from playwright.async_api import async_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VID = os.path.join(ROOT, "videos")
TTS_DIR, RAW_DIR, FRAME_DIR = os.path.join(VID, "tts"), os.path.join(VID, "raw"), os.path.join(VID, "frames")
TIMELINE = os.path.join(VID, "timeline.json")
MP4, SRT, M4A = (os.path.join(VID, "block-scout-demo" + ext) for ext in (".mp4", ".srt", ".m4a"))
REVIEW_DIR = os.path.join(ROOT, "docs", "design", "r8")
VIEW_W, VIEW_H = 1440, 810            # the page's layout size (a desktop)
OUT_W, OUT_H = 1280, 720              # the size it is drawn and exported at
FPS = 30
TARGET_BYTES = 9_700_000            # the whole file, picture and sound: what the two-pass encode aims at
HARD_LIMIT = 10_000_000             # GitHub takes a README video up to 10 MB on a free account
FRAME_FORMAT = "jpeg"               # what the screencast hands over: "jpeg" (quality 93), or "png": lossless, but it slows the capture to about 20 frames a second
MAX_CHARS = 3000                      # one run never sends more characters than this to the voice
SPOT_MIN = 1.5                        # a spotlight is held at least this long
TARGET_S, OVER_S = 102, 105            # the roomier cut was chosen over the first 95 s target
FF = imageio_ffmpeg.get_ffmpeg_exe()
EL_API = "https://api.elevenlabs.io"
# Draw with the graphics card. Headless Chromium's software renderer leaves a WebGL canvas blank once its top edge
# is scrolled above the window, so the maps went grey as the page moved down to the sliders.
GPU_ARGS = ["--enable-gpu", "--ignore-gpu-blocklist"] + (["--use-angle=d3d11"] if sys.platform == "win32" else ["--use-angle=default"])
TAG = re.compile(r"\[[^\]\n]{1,40}\]\s*")


class Refused(Exception):
    """The voice service refused (no key, a bad key, no credits, a rate limit). The message never holds the key."""


# ---------- facts: every number and phrase from the samples, by key ----------

NUMBER_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]


def _step(value, part: str):
    """One step of a path: name, name[3] or name[key=value]."""
    m = re.fullmatch(r"([A-Za-z_0-9]+)(?:\[([^\]]+)\])?", part)
    if not m:
        raise KeyError(part)
    value = value[m.group(1)]
    pick = m.group(2)
    if pick is None:
        return value
    if "=" in pick:
        key, want = pick.split("=", 1)
        return next(x for x in value if str(x.get(key)) == want)
    return value[int(pick)]


def resolve(path: str, data: dict):
    value = data
    for part in path.split("."):
        value = _step(value, part)
    return value


def transform(value, how: list) -> str:
    for t in how or []:
        name, arg = (t, None) if isinstance(t, str) else next(iter(t.items()))
        if name == "count":
            value = len(value)
        elif name == "word":
            value = NUMBER_WORDS[int(value)]
        elif name == "int":
            value = str(int(round(float(value))))
        elif name == "money":
            value = f"${float(value):,.2f}"
        elif name == "lower_first":
            value = value[:1].lower() + value[1:]
        elif name == "upper_first":
            value = value[:1].upper() + value[1:]
        elif name == "strip_period":
            value = str(value).rstrip(".")
        elif name == "replace":
            value = str(value).replace(arg[0], arg[1], 1)
        elif name == "after":
            value = str(value).split(arg, 1)[1]
        elif name == "join":
            value = arg.join(str(x) for x in value)
        else:
            raise ValueError(f"unknown transform {name}")
    return str(value)


def build_facts(script: dict) -> tuple[dict, list[str]]:
    data = {}
    for name, rel in (script.get("samples") or {}).items():
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            data[name] = json.load(f)
    facts, notes = {}, []
    for key, spec in (script.get("facts") or {}).items():
        facts[key] = transform(resolve(spec["path"], data), spec.get("as"))
        said = spec.get("said")
        if said is not None and str(said) != facts[key]:
            notes.append(f'{key}: the script says "{said}", the sample says "{facts[key]}" ({spec["path"]})')
    for check in script.get("checks") or []:
        got = transform(resolve(check["path"], data), check.get("as"))
        if check["contains"].lower() not in got.lower():
            notes.append(f'check failed: {check["path"]} does not contain "{check["contains"]}" (it is "{got[:80]}")')
    return facts, notes


def fill(obj, facts: dict):
    if isinstance(obj, str):
        return obj.format_map(facts) if "{" in obj else obj
    if isinstance(obj, list):
        return [fill(x, facts) for x in obj]
    if isinstance(obj, dict):
        return {k: fill(v, facts) for k, v in obj.items()}
    return obj


# ---------- narration: sentences, captions, times ----------

def spoken(text: str) -> str:
    """The words without the [tags] meant for the voice."""
    return re.sub(r"\s+", " ", TAG.sub("", text)).strip()


def split_sentences(clean: str) -> list[tuple[int, int]]:
    """(start, end) of each sentence in the clean text."""
    out, start = [], 0
    for m in re.finditer(r"[.?!](?=\s+\S)", clean):
        out.append((start, m.end()))
        start = m.end() + len(re.match(r"\s*", clean[m.end():]).group(0))
    if start < len(clean):
        out.append((start, len(clean)))
    return out


def char_times(clean: str, alignment: dict | None, length: float) -> list[tuple[float, float]]:
    """A (start, end) time for every character of the clean text. From the voice's character timestamps when there
    are any (its [tags] are skipped), else spread evenly over the clip."""
    n = max(1, len(clean))
    if not alignment or not alignment.get("characters"):
        return [(length * i / n, length * (i + 1) / n) for i in range(len(clean))]
    chars, starts, ends = alignment["characters"], alignment["character_start_times_seconds"], alignment["character_end_times_seconds"]
    said, depth = [], 0
    for c, a, b in zip(chars, starts, ends):
        if c == "[":
            depth += 1
        elif c == "]" and depth:
            depth -= 1
        elif not depth and not c.isspace():
            said.append((c.lower(), float(a), float(b)))
    out, j, last = [], 0, (0.0, 0.0)
    for ch in clean:
        if ch.isspace():
            out.append((last[1], last[1]))
            continue
        k = j
        while k < len(said) and k < j + 12 and said[k][0] != ch.lower():
            k += 1
        if k < len(said) and said[k][0] == ch.lower():
            last, j = (said[k][1], said[k][2]), k + 1
        out.append(last)
    return out


def caption_cues(clean: str, times: list, length: float, limit: int) -> list[dict]:
    """One caption a sentence; a sentence too long for two lines is cut at the comma nearest its middle."""
    spans = []
    for a, b in split_sentences(clean):
        if b - a > limit:
            commas = [a + m.end() for m in re.finditer(r"[,:;]\s", clean[a:b])]
            if commas:
                cut = min(commas, key=lambda c: abs(c - (a + b) / 2))
                spans += [(a, cut - 1), (cut, b)]
                continue
        spans.append((a, b))
    cues = []
    for a, b in spans:
        cues.append({"text": clean[a:b].strip(), "start": round(times[a][0], 3), "end": round(times[b - 1][1], 3)})
    for i, c in enumerate(cues):
        c["until"] = round(cues[i + 1]["start"] if i + 1 < len(cues) else length + 0.15, 3)
    return cues


def anchor(at, clean: str, times: list, length: float) -> float:
    """When an action runs, in seconds from the start of the scene's voice: a number, "end", or a phrase the voice
    says (the moment it starts saying it)."""
    if at is None:
        return -1.0
    if isinstance(at, (int, float)):
        return float(at)
    if at == "end":
        return length
    i = clean.lower().find(str(at).lower())
    if i < 0:
        raise ValueError(f'the voice never says "{at}" in: {clean}')
    return times[i][0]


# ---------- voice ----------

def read_key() -> str | None:
    names = ("ELEVENLABS_API_KEY", "ELEVEN_LABS_API_KEY")
    for name in names:
        if os.environ.get(name):
            return os.environ[name].strip()
    env = os.path.join(ROOT, ".env")
    if os.path.exists(env):
        with open(env, encoding="utf-8") as f:
            for line in f:
                m = re.match(r"\s*(?:export\s+)?([A-Za-z_0-9]+)\s*=\s*(.*)$", line)
                if m and m.group(1) in names and m.group(2).strip():
                    return m.group(2).strip().strip("'\"")
    return None


def _scrub(text: str, key: str) -> str:
    return text.replace(key, "***") if key else text


def credits_left(key: str) -> int | None:
    """Characters left this month, or None when the key cannot read the subscription."""
    try:
        r = requests.get(f"{EL_API}/v1/user/subscription", headers={"xi-api-key": key}, timeout=30)
        if r.status_code != 200:
            return None
        body = r.json()
        return int(body["character_limit"]) - int(body["character_count"])
    except Exception:  # noqa: BLE001  (the guard then works from the character count alone)
        return None


def clip_paths(scene: dict, voice: dict, provider: str) -> tuple[str, str]:
    if provider == "elevenlabs":
        ident = {"text": scene["voice"], "voice": voice["voice_id"], "model": voice["model"], "settings": voice.get("settings") or {},
                 "format": voice.get("output_format", "mp3_44100_128")}
    else:
        ident = {"text": spoken(scene["voice"]), "voice": voice.get("edge_voice", "en-US-AndrewNeural"), "model": "edge-tts", "settings": {}}
    h = hashlib.sha256(json.dumps(ident, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]
    base = os.path.join(TTS_DIR, f"demo-{provider}-{scene['id']}-{h}")
    return base + ".mp3", base + ".json"


def tts_elevenlabs(scenes: list[dict], voice: dict, max_chars: int) -> dict:
    key = read_key()
    if not key:
        raise Refused("no ELEVENLABS_API_KEY in the environment or .env")
    todo = []
    for s in scenes:
        s["mp3"], s["align"] = clip_paths(s, voice, "elevenlabs")
        if not (os.path.exists(s["mp3"]) and os.path.exists(s["align"])):
            todo.append(s)
    to_send = sum(len(s["voice"]) for s in todo)
    before = credits_left(key)
    known = "unknown (the key cannot read the subscription; working from the character count)" if before is None else f"{before:,}"
    print(f"voice: {len(todo)} of {len(scenes)} scenes to generate, {to_send:,} characters to send; credits left: {known}")
    if to_send > max_chars:
        raise SystemExit(f"STOP: this run would send {to_send:,} characters, over the cap of {max_chars:,}. Nothing was sent.")
    if before is not None and to_send > before:
        raise Refused(f"the account has {before:,} credits left and this run needs {to_send:,}")
    url = f"{EL_API}/v1/text-to-speech/{voice['voice_id']}/with-timestamps"
    for s in todo:
        body = {"text": s["voice"], "model_id": voice["model"]}
        if voice.get("settings"):
            body["voice_settings"] = voice["settings"]
        r = requests.post(url, params={"output_format": voice.get("output_format", "mp3_44100_128")},
                          headers={"xi-api-key": key, "Content-Type": "application/json"}, json=body, timeout=180)
        if r.status_code != 200:
            try:
                detail = r.json().get("detail")
                why = detail.get("status") or detail.get("message") if isinstance(detail, dict) else str(detail)
            except Exception:  # noqa: BLE001
                why = r.text[:120]
            raise Refused(_scrub(f"ElevenLabs answered {r.status_code} for scene {s['id']}: {why}", key))
        data = r.json()
        with open(s["mp3"] + ".part", "wb") as f:
            f.write(base64.b64decode(data["audio_base64"]))
        os.replace(s["mp3"] + ".part", s["mp3"])
        with open(s["align"], "w", encoding="utf-8") as f:
            json.dump({"alignment": data.get("alignment"), "characters_sent": len(s["voice"])}, f)
        print(f"  {s['id']}: {len(s['voice'])} characters, {MP3(s['mp3']).info.length:.1f} s", flush=True)
    if todo:
        ledger = read_ledger()
        ledger.append({"at": time.strftime("%Y-%m-%d %H:%M"), "scenes": [s["id"] for s in todo], "sent": to_send, "left_before": before, "left_after": None})
        write_ledger(ledger)
    return {"provider": "elevenlabs", "label": f"ElevenLabs, {voice.get('name', voice['voice_id'])}, {voice['model']}", "sent": to_send,
            "left_before": before}


LEDGER = os.path.join(TTS_DIR, "usage.json")


def read_ledger() -> list[dict]:
    if not os.path.exists(LEDGER):
        return []
    with open(LEDGER, encoding="utf-8") as f:
        return json.load(f)


def write_ledger(ledger: list[dict]) -> None:
    with open(LEDGER, "w", encoding="utf-8") as f:
        json.dump(ledger, f, indent=1)


def settle_credits(info: dict) -> dict:
    """Read the account once more at the end of the run (ElevenLabs counts a request a little after it answers) and
    say what this render used, what the narration has used in all, and what is left."""
    if info["provider"] != "elevenlabs":
        return info
    key = read_key()
    left = credits_left(key) if key else None
    ledger = read_ledger()
    if ledger and ledger[-1]["left_after"] is None and info["sent"]:
        ledger[-1]["left_after"] = left
        write_ledger(ledger)
    before = info.get("left_before")
    info["used"] = (before - left) if (info["sent"] and before is not None and left is not None) else info["sent"]
    info["used_is_estimate"] = bool(info["sent"]) and (before is None or left is None)
    info["left"] = left
    info["sent_in_all"] = sum(e["sent"] for e in ledger)
    info["takes"] = len(ledger)
    return info


def tts_edge(scenes: list[dict], voice: dict) -> dict:
    import edge_tts

    name = voice.get("edge_voice", "en-US-AndrewNeural")

    async def one(s: dict) -> None:
        text, words, audio = spoken(s["voice"]), [], bytearray()
        async for chunk in edge_tts.Communicate(text, name, boundary="WordBoundary").stream():
            if chunk["type"] == "audio":
                audio.extend(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append((chunk["text"], chunk["offset"] / 1e7, (chunk["offset"] + chunk["duration"]) / 1e7))
        with open(s["mp3"], "wb") as f:
            f.write(bytes(audio))
        chars, starts, ends = [], [], []
        for word, a, b in words:      # a character timeline in the same shape as ElevenLabs': each word's letters share its time
            for i, c in enumerate(word):
                chars.append(c)
                starts.append(a + (b - a) * i / len(word))
                ends.append(a + (b - a) * (i + 1) / len(word))
        with open(s["align"], "w", encoding="utf-8") as f:
            json.dump({"alignment": {"characters": chars, "character_start_times_seconds": starts, "character_end_times_seconds": ends}}, f)

    async def run() -> None:
        for s in scenes:
            s["mp3"], s["align"] = clip_paths(s, voice, "edge")
            if not (os.path.exists(s["mp3"]) and os.path.exists(s["align"])):
                await one(s)
                await asyncio.sleep(0.3)

    asyncio.run(run())
    return {"provider": "edge", "label": f"edge-tts, {name}", "sent": 0}


def make_voice(scenes: list[dict], voice: dict, tts: str, max_chars: int) -> dict:
    """Give every spoken scene its clip, its length, its caption cues and a time for every character."""
    os.makedirs(TTS_DIR, exist_ok=True)
    talking = [s for s in scenes if s.get("voice")]
    if tts == "none":
        info = {"provider": "none", "label": "no voice (a rehearsal with estimated timings)", "sent": 0}
    elif tts == "edge":
        info = tts_edge(talking, voice)
    else:
        try:
            info = tts_elevenlabs(talking, voice, max_chars)
        except Refused as e:
            print(f"ElevenLabs is not available ({e}). Falling back to edge-tts ({voice.get('edge_voice', 'en-US-AndrewNeural')}).")
            info = tts_edge(talking, voice)
    for s in talking:
        s["clean"] = spoken(s["voice"])
        if info["provider"] == "none":
            s["mp3"], s["length"], alignment = None, round(len(s["clean"]) / 15.5, 3), None
        else:
            s["length"] = round(MP3(s["mp3"]).info.length, 3)
            with open(s["align"], encoding="utf-8") as f:
                alignment = json.load(f).get("alignment")
        s["times"] = char_times(s["clean"], alignment, s["length"])
        if s.get("pauses") and s.get("mp3"):
            cuts, s["times"], s["length"] = pause_cuts(s["clean"], s["times"], s["length"], s["pauses"])
            s["mp3"] = paused_clip(s["mp3"], cuts)
        elif s.get("pauses"):
            _, s["times"], s["length"] = pause_cuts(s["clean"], s["times"], s["length"], s["pauses"])
        s["cues"] = caption_cues(s["clean"], s["times"], s["length"], int(voice.get("caption_chars", 128)))
    return info


def pause_cuts(clean: str, times: list, length: float, pauses: list[dict]) -> tuple[list, list, float]:
    """A longer breath inside a take: `{before: "a phrase", s: 1.0}` adds silence in the gap before that phrase,
    where the picture needs more time than the voice gives it. Returns the cuts as (second in the original clip,
    seconds of silence), the shifted time of every character, and the new length."""
    cuts, added = [], 0.0
    for p in sorted(pauses, key=lambda q: clean.lower().find(str(q["before"]).lower())):
        i = clean.lower().find(str(p["before"]).lower())
        if i <= 0:
            raise ValueError(f'the voice never says "{p["before"]}" after its first word in: {clean}')
        gap_from, gap_to = max(e for _, e in times[:i]), times[i][0]
        cut = (gap_from + gap_to) / 2 if gap_to > gap_from else gap_to
        extra = float(p["s"])
        times = [(a + extra, b + extra) if a >= cut - 1e-6 else (a, b) for a, b in times]
        cuts.append((round(cut - added, 3), extra))
        added += extra
    return cuts, times, round(length + added, 3)


def paused_clip(mp3: str, cuts: list) -> str:
    """The same take with silence added at each cut, kept beside it under a hash of the cuts."""
    h = hashlib.sha256(json.dumps(cuts).encode()).hexdigest()[:8]
    out = os.path.splitext(mp3)[0] + f"-paused-{h}.wav"
    if os.path.exists(out):
        return out
    edges = [0.0] + [c for c, _ in cuts]
    parts = []
    for k, start in enumerate(edges):
        end = f":end={edges[k + 1]}" if k + 1 < len(edges) else ""
        delay = f",adelay=delays={int(round(cuts[k - 1][1] * 1000))}:all=1" if k else ""
        parts.append(f"[0:a]atrim=start={start}{end},asetpts=PTS-STARTPTS{delay}[p{k}]")
    graph = ";".join(parts) + ";" + "".join(f"[p{k}]" for k in range(len(edges))) + f"concat=n={len(edges)}:v=0:a=1[out]"
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", mp3, "-filter_complex", graph, "-map", "[out]", out], check=True)
    return out


# ---------- overlays, drawn in the page ----------

OVERLAY_JS = r"""() => {
if (window.bsv) return;
const INK = '#0F172A', HAIR = '#E4E7EC', BAND = __BAND__;
const css = `
#bsv, #bsv * { box-sizing: border-box; }
#bsv { position: fixed; inset: 0; z-index: 2147483000; pointer-events: none; font-family: var(--bsv-sans); color: ${INK};
  width: 100vw; height: 100vh; max-width: none; max-height: none; margin: 0; border: 0; padding: 0; background: transparent; overflow: visible; }
#bsv-spot { position: fixed; left: 0; top: 0; width: 0; height: 0; border-radius: 14px; opacity: 0; outline: 3px solid ${INK}; outline-offset: 0;
  box-shadow: 0 0 0 4000px rgba(15,23,42,.30); transition: opacity .25s ease; }
#bsv-spot.travel { transition: opacity .25s ease, left .45s cubic-bezier(.4,0,.2,1), top .45s cubic-bezier(.4,0,.2,1), width .45s cubic-bezier(.4,0,.2,1), height .45s cubic-bezier(.4,0,.2,1); }
#bsv-band { position: fixed; left: 0; right: 0; bottom: 0; height: ${BAND}px; background: #fff; border-top: 1px solid ${HAIR};
  box-shadow: 0 -10px 30px rgba(15,23,42,.10); display: flex; align-items: center; justify-content: center; padding: 0 96px;
  transform: translateY(${BAND + 40}px); transition: transform .35s cubic-bezier(.2,.8,.2,1); }
#bsv-band.on { transform: none; }
#bsv-cap { max-width: 1120px; font: 500 29px/1.3 var(--bsv-sans); letter-spacing: -.005em; text-align: center; text-wrap: balance;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; font-variant-numeric: tabular-nums; }
#bsv-card { position: fixed; padding: 22px 34px; background: #fff; border: 1px solid ${HAIR}; border-radius: 20px;
  box-shadow: 0 18px 48px rgba(15,23,42,.18), 0 2px 6px rgba(15,23,42,.08); font: 500 46px/1.12 var(--bsv-display); letter-spacing: -.02em;
  white-space: nowrap; opacity: 0; transform: translateY(10px) scale(.97); transition: opacity .22s ease, transform .3s cubic-bezier(.2,.8,.2,1); }
#bsv-card.on { opacity: 1; transform: none; }
#bsv-cur { position: fixed; left: 0; top: 0; width: 30px; height: 30px; opacity: 0; transform: translate(-3px,-2px);
  transition: left var(--bsv-glide,.55s) cubic-bezier(.3,0,.2,1), top var(--bsv-glide,.55s) cubic-bezier(.3,0,.2,1), opacity .3s ease; filter: drop-shadow(0 3px 5px rgba(15,23,42,.35)); }
#bsv-cur svg { display: block; transition: transform .12s ease; transform-origin: 4px 3px; }
#bsv-cur.down svg { transform: scale(.82); }
#bsv-ping { position: fixed; width: 44px; height: 44px; margin: -22px 0 0 -22px; border-radius: 50%; border: 3px solid ${INK}; opacity: 0; }
#bsv-ping.go { animation: bsv-ping .45s ease-out; }
@keyframes bsv-ping { from { opacity: .55; transform: scale(.3); } to { opacity: 0; transform: scale(1); } }
#bsv-title { position: fixed; inset: 0; background: #fff; display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 34px; opacity: 0; transition: opacity .45s ease; text-align: center; }
#bsv-title.on { opacity: 1; }
#bsv-title .logo svg { display: block; height: 96px; width: auto; }
#bsv-title h1 { margin: 0; font: 500 60px/1.08 var(--bsv-display); letter-spacing: -.025em; max-width: 24ch; text-wrap: balance; }
#bsv-title .lines { display: grid; gap: 10px; font: 500 30px/1.25 var(--bsv-sans); }
#bsv-title .lines .quiet { font-weight: 400; font-size: 23px; color: #475569; }
`;
let root, spot, band, cap, card, cur, ping, title, spotSpec = null, spotPad = 10, travelUntil = 0;
function ensure() {
  if (root && root.isConnected) return;
  if (!document.documentElement) return;
  const style = document.createElement('style'); style.textContent = css;
  root = document.createElement('div'); root.id = 'bsv'; root.setAttribute('aria-hidden', 'true');
  const mk = id => { const d = document.createElement('div'); d.id = id; root.appendChild(d); return d; };
  spot = mk('bsv-spot'); band = mk('bsv-band'); cap = document.createElement('div'); cap.id = 'bsv-cap'; band.appendChild(cap);
  card = mk('bsv-card'); title = mk('bsv-title'); ping = mk('bsv-ping'); cur = mk('bsv-cur');
  cur.innerHTML = '<svg width="30" height="30" viewBox="0 0 30 30"><path d="M4 3 L4 24 L9.6 19 L13.4 27.4 L17 25.8 L13.2 17.6 L20.6 17.4 Z" fill="#0F172A" stroke="#fff" stroke-width="1.8" stroke-linejoin="round"/></svg>';
  cur.style.left = '1010px'; cur.style.top = '610px';
  root.appendChild(style);
  document.documentElement.appendChild(root);
  // in the top layer, so a dialog the page opens (also in the top layer) never covers the captions or the cursor
  try { root.setAttribute('popover', 'manual'); root.showPopover(); } catch (e) {}
  const from = document.body || document.documentElement, cs = getComputedStyle(from);
  root.style.setProperty('--bsv-sans', (cs.getPropertyValue('--font-funnel-sans') || '').trim() ? cs.getPropertyValue('--font-funnel-sans') + ', system-ui, sans-serif' : 'system-ui, sans-serif');
  root.style.setProperty('--bsv-display', (cs.getPropertyValue('--font-funnel-display') || '').trim() ? cs.getPropertyValue('--font-funnel-display') + ', system-ui, sans-serif' : 'system-ui, sans-serif');
  document.documentElement.style.scrollBehavior = 'auto';
}
const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; };
function find(spec, scope) {
  if (!spec) return null;
  let base = scope || document;
  if (spec.within) { base = find(spec.within); if (!base) return null; }
  let els = [...base.querySelectorAll(spec.css)].filter(e => !e.closest('#bsv') && vis(e));
  if (spec.text) els = els.filter(e => (e.innerText || e.textContent || '').includes(spec.text));
  if (spec.exact) els = els.filter(e => (e.innerText || '').trim() === spec.exact);
  if (spec.deepest) els = els.filter(e => !els.some(o => o !== e && e.contains(o)));
  let el = els[spec.index || 0] || null;
  if (el && spec.closest) el = el.closest(spec.closest) || el;
  if (el && spec.parent) for (let i = 0; i < spec.parent; i++) el = el.parentElement || el;
  return el;
}
function rect(spec) {
  if (!spec) return null;
  const parts = (spec.union ? spec.union.map(s => find(s)) : [find(spec)]).filter(Boolean);
  if (!parts.length) return null;
  const rs = parts.map(e => e.getBoundingClientRect());
  const l = Math.min(...rs.map(r => r.left)), t = Math.min(...rs.map(r => r.top));
  const r = Math.max(...rs.map(r => r.right)), b = Math.max(...rs.map(r => r.bottom));
  return [l, t, r - l, b - t];
}
function place() {
  if (!root || !root.isConnected) return;
  if (!spotSpec) return;
  const r = rect(spotSpec);
  if (!r) return;
  if (performance.now() > travelUntil) spot.classList.remove('travel');
  const p = spotPad;
  spot.style.left = (r[0] - p) + 'px'; spot.style.top = (r[1] - p) + 'px';
  spot.style.width = (r[2] + 2 * p) + 'px'; spot.style.height = (r[3] + 2 * p) + 'px';
}
(function loop() { place(); requestAnimationFrame(loop); })();
const ease = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
window.bsv = {
  ensure, find, rect,
  ok(spec) { return !!rect(spec); },
  raise() { ensure(); try { if (document.querySelector('dialog[open]')) { root.hidePopover(); root.showPopover(); } } catch (e) {} },
  band(on) { ensure(); band.classList.toggle('on', !!on); },
  caption(t) { ensure(); cap.textContent = t || ''; },
  capLines() { const lh = parseFloat(getComputedStyle(cap).lineHeight); return Math.round(cap.scrollHeight / lh); },
  spot(spec, pad, radius) {
    ensure();
    if (!spec || !rect(spec)) { spotSpec = null; spot.style.opacity = 0; return !spec; }
    const was = spotSpec && spot.style.opacity === '1';
    spotPad = pad == null ? 10 : pad; spot.style.borderRadius = (radius == null ? 14 : radius) + 'px';
    if (was) { spot.classList.add('travel'); travelUntil = performance.now() + 500; } else { spot.classList.remove('travel'); travelUntil = 0; }
    spotSpec = spec; place(); spot.style.opacity = 1; return true;
  },
  card(text, where) {
    ensure();
    if (!text) { card.classList.remove('on'); return; }
    card.textContent = text;
    const w = where || 'top-right';
    card.style.left = card.style.right = card.style.top = card.style.bottom = 'auto'; card.style.marginLeft = '0';
    if (w.includes('right')) card.style.right = '112px'; else if (w.includes('left')) card.style.left = '112px'; else { card.style.left = '50%'; card.style.marginLeft = (-card.offsetWidth / 2) + 'px'; }
    if (w.startsWith('top')) card.style.top = '150px'; else if (w.startsWith('bottom')) card.style.bottom = (BAND + 48) + 'px'; else card.style.top = '330px';
    card.classList.add('on');
  },
  cursor(x, y, ms) { ensure(); cur.style.setProperty('--bsv-glide', ((ms == null ? 550 : ms) / 1000) + 's'); cur.style.left = x + 'px'; cur.style.top = y + 'px'; },
  cursorShow(on) { ensure(); cur.style.opacity = on ? 1 : 0; },
  press(on) { cur.classList.toggle('down', !!on); if (on) { ping.style.left = cur.style.left; ping.style.top = cur.style.top; ping.classList.remove('go'); void ping.offsetWidth; ping.classList.add('go'); } },
  title(html) { ensure(); if (html) title.innerHTML = html; title.classList.toggle('on', !!html); },
  // where a scroll should end so the target sits in the band between the sticky bar and the captions
  planScroll(spec, mode, offset) {
    const r = rect(spec); if (!r) return null;
    const top = 64 + (offset || 0), bottom = innerHeight - BAND - 22, room = bottom - top;
    const fits = r[1] >= top - 2 && r[1] + r[3] <= bottom + 2;
    if (mode === 'ifneeded' && fits) return null;
    let delta = (mode === 'top' || r[3] > room) ? r[1] - top : (r[1] + r[3] / 2) - (top + room / 2);
    const max = document.documentElement.scrollHeight - innerHeight;
    const to = Math.max(0, Math.min(max, scrollY + delta));
    return Math.abs(to - scrollY) < 3 ? null : to;
  },
  scrollTo(to, ms) {
    return new Promise(done => {
      const from = scrollY, t0 = performance.now();
      (function step(now) {
        const t = Math.min(1, (now - t0) / ms);
        scrollTo(0, from + (to - from) * ease(t));
        if (t < 1) requestAnimationFrame(step); else done(true);
      })(t0);
    });
  },
  slider(spec) {
    const e = find(spec); if (!e) return null;
    const r = e.getBoundingClientRect();
    return {left: r.left, top: r.top, width: r.width, height: r.height, min: +e.min, max: +e.max, value: +e.value};
  },
};
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ensure); else ensure();
}"""


def logo_svg() -> str:
    with open(os.path.join(ROOT, "docs", "brand", "logo-light.svg"), encoding="utf-8") as f:
        svg = f.read()
    return re.sub(r"<title>.*?</title>|<!--.*?-->", "", svg, flags=re.S)


def title_html(card: dict) -> str:
    esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;")  # noqa: E731
    html = f'<div class="logo">{logo_svg()}</div>'
    if card.get("headline"):
        html += f"<h1>{esc(card['headline'])}</h1>"
    if card.get("lines"):
        html += '<div class="lines">' + "".join(
            f'<div class="{"quiet" if ln.get("quiet") else ""}">{esc(ln["text"])}</div>' for ln in card["lines"]) + "</div>"
    return html


# ---------- the director: runs a scene's actions in the page ----------

class Director:
    def __init__(self, page, log: list[str]):
        self.page, self.log = page, log
        self.spot_at: float | None = None
        self.mouse = (1010.0, 610.0)
        self.warnings: list[str] = []

    async def js(self, expr: str, arg=None):
        return await self.page.evaluate(expr, arg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)
        print(f"    warning: {msg}", flush=True)

    async def rect(self, spec):
        r = await self.js("s => window.bsv.rect(s)", spec)
        if not r:
            self.warn(f"target not found: {json.dumps(spec)[:120]}")
        return r

    async def point(self, spec, at: str = "center"):
        r = await self.rect(spec)
        if not r:
            return None
        x, y, w, h = r
        if at == "left":
            return [x + min(40, w / 2), y + h / 2]
        if at == "corner":
            return [x + w - 26, y + 26]
        return [x + w / 2, y + h / 2]

    async def glide(self, xy, ms: int = 550) -> None:
        if not xy:
            return
        await self.js("a => window.bsv.cursor(a[0], a[1], a[2])", [xy[0], xy[1], ms])
        await asyncio.sleep(ms / 1000 + 0.03)
        await self.page.mouse.move(xy[0], xy[1], steps=2)
        self.mouse = (xy[0], xy[1])

    async def hold_spot(self) -> None:
        """A spotlight stays at least SPOT_MIN seconds before it moves or goes."""
        if self.spot_at is not None:
            left = SPOT_MIN - (time.time() - self.spot_at)
            if left > 0.02:
                self.warn(f"a spotlight was held {left:.2f} s longer to reach {SPOT_MIN} s")
                await asyncio.sleep(left)

    async def unspot(self) -> None:
        if self.spot_at is not None:
            await self.hold_spot()
            await self.js("() => window.bsv.spot(null)")
            self.spot_at = None

    async def scroll(self, spec, mode: str = "center", offset: float = 0, ms: int | None = None) -> bool:
        to = await self.js("a => window.bsv.planScroll(a[0], a[1], a[2])", [spec, mode, offset])
        if to is None:
            return False
        now = await self.js("() => scrollY")
        dur = ms or int(max(520, min(1250, 380 + abs(to - now) * 0.5)))
        await self.js("a => window.bsv.scrollTo(a[0], a[1])", [to, dur])
        await asyncio.sleep(0.08)
        return True

    async def click_xy(self, xy) -> None:
        await self.js("() => window.bsv.press(true)")
        await asyncio.sleep(0.09)
        await self.page.mouse.click(xy[0], xy[1])
        await asyncio.sleep(0.1)
        await self.js("() => { window.bsv.press(false); window.bsv.raise(); }")

    async def do(self, a: dict) -> None:
        kind, target = a["do"], a.get("target")
        if kind == "title":
            card = a.get("card")
            await self.js("h => window.bsv.title(h)", title_html(card) if card else None)
            await self.js("on => window.bsv.cursorShow(on)", not card)
            if not card:
                await self.js("() => window.bsv.band(true)")
        elif kind == "card":
            await self.js("a => window.bsv.card(a[0], a[1])", [a.get("text"), a.get("where")])
            if a.get("text") and a.get("for"):
                asyncio.get_running_loop().call_later(float(a["for"]), lambda: asyncio.ensure_future(self.js("() => window.bsv.card(null)")))
        elif kind == "spot":
            mode = a.get("scroll", "ifneeded")
            if not target:
                await self.unspot()
                return
            await self.hold_spot()
            if mode != "none":
                to = await self.js("a => window.bsv.planScroll(a[0], a[1], a[2])", [a.get("scroll_to") or target, mode, a.get("offset", 0)])
                if to is not None:          # the old spotlight goes, the page moves, the new one appears in place
                    await self.js("() => window.bsv.spot(null)")
                    await self.scroll(a.get("scroll_to") or target, mode, a.get("offset", 0))
            ok = await self.js("a => window.bsv.spot(a[0], a[1], a[2])", [target, a.get("pad"), a.get("radius")])
            if not ok:
                self.warn(f"spotlight target not found: {json.dumps(target)[:120]}")
                self.spot_at = None
                return
            self.spot_at = time.time()
            if a.get("cursor"):
                await self.glide(await self.point(a["cursor"] if isinstance(a["cursor"], dict) else target, a.get("cursor_at", "corner")))
        elif kind == "unspot":
            await self.unspot()
        elif kind == "scroll":
            if a.get("to") == "top":
                now = await self.js("() => scrollY")
                if now > 2:
                    await self.js("a => window.bsv.scrollTo(0, a)", a.get("ms") or int(max(450, min(1100, 350 + now * 0.5))))
            else:
                await self.scroll(target, a.get("mode", "center"), a.get("offset", 0), a.get("ms"))
        elif kind == "glide":
            xy = a.get("xy") or await self.point(target, a.get("point", "center"))
            await self.glide(xy, int(a.get("ms", 550)))
        elif kind == "click":
            if a.get("scroll", "ifneeded") != "none":
                await self.scroll(target, a.get("scroll", "ifneeded"))
            xy = await self.point(target, a.get("point", "center"))
            if not xy:
                return
            url = self.page.url
            await self.glide(xy, int(a.get("ms", 550)))
            if a.get("unspot", True):
                await self.unspot()
            await self.click_xy(xy)
            if a.get("goes"):          # a link to another page: wait for it, then for its heading
                try:
                    await self.page.wait_for_url(lambda u: u != url, timeout=8000)
                    await self.page.wait_for_load_state("domcontentloaded")
                except Exception:  # noqa: BLE001
                    self.warn(f"the click did not leave {url}")
                await self.js("() => { window.bsv.ensure(); }")
                await asyncio.sleep(float(a.get("settle", 0.25)))
        elif kind == "hover":
            await self.glide(await self.point(target, a.get("point", "center")), int(a.get("ms", 700)))
        elif kind == "drag_slider":
            s = await self.js("s => window.bsv.slider(s)", target)
            if not s:
                self.warn(f"slider not found: {json.dumps(target)}")
                return
            thumb = 20
            x_of = lambda v: s["left"] + thumb / 2 + (v - s["min"]) / (s["max"] - s["min"]) * (s["width"] - thumb)  # noqa: E731
            y = s["top"] + s["height"] / 2
            await self.glide([x_of(s["value"]), y], int(a.get("ms", 550)))
            await self.js("() => window.bsv.press(true)")
            await self.page.mouse.down()
            x0, x1, steps = x_of(s["value"]), x_of(float(a["to"])), 14
            dur = float(a.get("drag", 0.7))
            for i in range(1, steps + 1):
                t = i / steps
                t = t * t * (3 - 2 * t)
                x = x0 + (x1 - x0) * t
                await self.js("a => window.bsv.cursor(a[0], a[1], 40)", [x, y])
                await self.page.mouse.move(x, y)
                await asyncio.sleep(dur / steps)
            await self.page.mouse.up()
            await self.js("() => window.bsv.press(false)")
            self.mouse = (x1, y)
        elif kind == "key":
            await self.page.keyboard.press(a["key"])
        elif kind == "stage":             # Home's stage: wait unseen under the title card, then arrive as it lifts
            await self.js("""on => { const el = document.querySelector('.stage'); if (!el || el.classList.contains('chat-seen')) return;
                             if (on) { el.classList.add('stage-in'); } else { el.classList.add('stage-watch'); el.classList.remove('stage-in'); void el.offsetWidth; } }""",
                          bool(a.get("arrive")))
        elif kind == "wait":
            await asyncio.sleep(float(a.get("s", 0.4)))
        else:
            raise ValueError(f"unknown action {kind}")


# ---------- record ----------

def on_battery() -> bool:
    """True when a Windows laptop runs on its battery: the capture then stalls for seconds at a time."""
    if sys.platform != "win32":
        return False
    import ctypes

    class Power(ctypes.Structure):
        _fields_ = [("ac", ctypes.c_byte), ("flag", ctypes.c_byte), ("percent", ctypes.c_byte), ("saver", ctypes.c_byte),
                    ("life", ctypes.c_ulong), ("full", ctypes.c_ulong)]

    status = Power()
    return bool(ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status))) and status.ac == 0


async def record(script: dict, scenes: list[dict], trace: bool = False) -> dict:
    shutil.rmtree(RAW_DIR, ignore_errors=True)
    os.makedirs(RAW_DIR, exist_ok=True)
    frames: list[tuple[float, str]] = []
    blocked: list[str] = []
    log: list[str] = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=GPU_ARGS)
        ctx = await browser.new_context(viewport={"width": VIEW_W, "height": VIEW_H}, device_scale_factor=OUT_W / VIEW_W)
        await ctx.add_init_script(f"({OVERLAY_JS.replace('__BAND__', str(int(script.get('caption_band', 108))))})()")
        page = await ctx.new_page()
        page.set_default_timeout(20000)

        async def no_api(route):
            blocked.append(route.request.url)
            await route.abort()

        await page.route("**/api/**", no_api)
        for path in script.get("warm") or []:      # open the pages with maps once, so their tiles come from the cache later
            await page.goto(script["site"].rstrip("/") + path, wait_until="networkidle")
            try:
                await page.wait_for_selector(".maplibregl-canvas", timeout=10000)
                await page.wait_for_load_state("networkidle")
            except Exception:  # noqa: BLE001
                print(f"  note: no map appeared on {path} while warming up")
        await page.goto(script["site"].rstrip("/") + "/", wait_until="networkidle")
        await page.evaluate("() => document.fonts.ready")
        d = Director(page, log)
        cdp = await ctx.new_cdp_session(page)

        def on_frame(ev: dict) -> None:
            path = os.path.join(RAW_DIR, f"f{len(frames):06d}.{'png' if FRAME_FORMAT == 'png' else 'jpg'}")
            with open(path, "wb") as f:
                f.write(base64.b64decode(ev["data"]))
            frames.append((float(ev["metadata"]["timestamp"]), path))
            asyncio.ensure_future(cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]}))

        cdp.on("Page.screencastFrame", on_frame)
        t0 = None
        for sc in scenes:
            start = time.time()
            if t0 is None:                      # the title card is up before the first frame is taken
                for a in sc.get("pre") or []:
                    await d.do(a)
                await asyncio.sleep(0.6)
                await cdp.send("Page.startScreencast", {"format": FRAME_FORMAT, "quality": 93, "maxWidth": OUT_W, "maxHeight": OUT_H, "everyNthFrame": 1})
                await page.evaluate("() => { const e = document.getElementById('bsv-title'); e.style.opacity = '.999'; requestAnimationFrame(() => e.style.opacity = ''); }")
                for _ in range(60):
                    if frames:
                        break
                    await asyncio.sleep(0.05)
                t0 = start = time.time()
            else:
                for a in sc.get("pre") or []:
                    await d.do(a)
            sc["start"] = round(start - t0, 3)
            voice_at = time.time()
            sc["voice_at"] = round(voice_at - t0, 3) if sc.get("voice") else None
            length = sc.get("length") or float(sc.get("hold", 0))
            print(f"  {sc['start']:6.2f} s  {sc['id']:<12} {(sc.get('clean') or sc.get('label') or '')[:74]}", flush=True)

            async def captions(cues=sc.get("cues") or [], at=voice_at):
                for c in cues:
                    await asyncio.sleep(max(0, at + c["start"] - 0.06 - time.time()))
                    await page.evaluate("t => window.bsv.caption(t)", c["text"])
                    lines = await page.evaluate("() => window.bsv.capLines()")
                    if lines > 2:
                        d.warn(f"a caption takes {lines} lines: {c['text'][:60]}")
                if cues:
                    await asyncio.sleep(max(0, at + cues[-1]["until"] - time.time()))
                    await page.evaluate("() => window.bsv.caption('')")

            cap_task = asyncio.ensure_future(captions())
            for a in sc.get("actions") or []:
                when = anchor(a.get("at"), sc.get("clean") or "", sc.get("times") or [], length) if a.get("at") is not None else -1
                if when >= 0:
                    wait = voice_at + when + float(a.get("shift", 0)) - time.time()
                    if wait > 0:
                        await asyncio.sleep(wait)
                    elif wait < -0.35:
                        d.warn(f"{sc['id']}: {a['do']} ran {-wait:.2f} s late")
                began = time.time() - voice_at
                await d.do(a)
                if trace:
                    plan = f"{when + float(a.get('shift', 0)):5.2f}" if when >= 0 else "  -  "
                    print(f"             {a['do']:<11} planned {plan}  began {began:5.2f}  done {time.time() - voice_at:5.2f}", flush=True)
            rest = voice_at + length + float(sc.get("tail", 0.3)) - time.time()
            if rest > 0:
                await asyncio.sleep(rest)
            await cap_task
            for a in sc.get("post") or []:
                await d.do(a)
            sc["end"] = round(time.time() - t0, 3)
        await asyncio.sleep(0.25)
        end = round(time.time() - t0, 3)
        await cdp.send("Page.stopScreencast")
        await browser.close()
    if blocked:
        raise SystemExit(f"STOP: the page tried {len(blocked)} request(s) to /api/ during the recording: {blocked[:3]}")
    tl = {"t0": t0, "end": end, "frames": [[round(ts - t0, 4), os.path.basename(path)] for ts, path in frames],
          "warnings": d.warnings, "api_requests": len(blocked),
          "scenes": [{k: sc.get(k) for k in ("id", "label", "start", "end", "voice_at", "length", "mp3", "clean", "cues")} for sc in scenes]}
    with open(TIMELINE, "w", encoding="utf-8") as f:
        json.dump(tl, f, indent=1)
    return tl


# ---------- assemble ----------

def _ts(t: float) -> str:
    ms = int(round(max(0, t) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def concat_list(tl: dict) -> str:
    """Every frame for as long as it was on screen, from the first frame at or after the start."""
    fr = [(t, name) for t, name in tl["frames"]]
    first = max(0, next((i for i, (t, _) in enumerate(fr) if t >= 0), 0) - 1)
    fr = fr[first:]
    lines = []
    for i, (t, name) in enumerate(fr):
        nxt = fr[i + 1][0] if i + 1 < len(fr) else tl["end"]
        lines += [f"file '{name}'", f"duration {max(0.001, nxt - max(t, 0)):.4f}"]
    lines.append(f"file '{fr[-1][1]}'")
    path = os.path.join(RAW_DIR, "frames.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return path


def assemble(tl: dict) -> dict:
    length = tl["end"]
    talking = [s for s in tl["scenes"] if s.get("mp3")]
    audio = None
    if talking:
        cmd, filters = [FF, "-y", "-loglevel", "error"], []
        for i, s in enumerate(talking):
            cmd += ["-i", s["mp3"]]
            filters.append(f"[{i}:a]aresample=48000,adelay=delays={int(round(s['voice_at'] * 1000))}:all=1[a{i}]")
        filters.append("".join(f"[a{i}]" for i in range(len(talking)))
                       + f"amix=inputs={len(talking)}:normalize=0:dropout_transition=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,apad[out]")
        cmd += ["-filter_complex", ";".join(filters), "-map", "[out]", "-t", f"{length:.3f}", "-c:a", "aac", "-b:a", "128k", "-ac", "2", M4A]
        subprocess.run(cmd, check=True)
        audio = M4A
    listing = concat_list(tl)
    # the frames are full range: convert to the limited range and BT.709 a player expects, and say so
    graph = (f"fps={FPS},scale={OUT_W}:{OUT_H}:flags=lanczos:in_range=full:out_range=limited:"
             "in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p")
    source = [FF, "-y", "-loglevel", "info", "-f", "concat", "-safe", "0", "-i", listing]
    picture = ["-vf", graph, "-t", f"{length:.3f}", "-c:v", "libx264", "-preset", "slow", "-profile:v", "high", "-g", str(FPS * 4),
               "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
    sound = (["-i", audio], ["-map", "0:v", "-map", "1:a", "-c:a", "copy"]) if audio else ([], ["-an"])

    def run(cmd: list) -> str:
        done = subprocess.run(cmd, cwd=RAW_DIR, capture_output=True, text=True, errors="replace")
        if done.returncode:
            raise SystemExit("ffmpeg failed:\n" + done.stderr[-1500:])
        return done.stderr

    if TARGET_BYTES == float("inf"):       # a variant with no size target: one pass at a fixed quality
        log = run(source + sound[0] + picture + ["-crf", "18"] + sound[1] + ["-movflags", "+faststart", MP4])
        how = "one pass at quality 18"
    else:
        # two passes at the bitrate that brings the whole file (picture, sound and the container) to the target
        other = (os.path.getsize(audio) if audio else 0) + 45_000
        kbps = (TARGET_BYTES - other) * 8 / length / 1000
        stats = os.path.join(RAW_DIR, "x264-2pass")
        for attempt in range(3):
            rate = ["-b:v", f"{kbps:.0f}k", "-passlogfile", stats]
            run(source + picture + rate + ["-pass", "1", "-an", "-f", "null", os.devnull])
            log = run(source + sound[0] + picture + rate + ["-pass", "2"] + sound[1] + ["-movflags", "+faststart", MP4])
            size = os.path.getsize(MP4)
            if size <= HARD_LIMIT and abs(size - TARGET_BYTES) <= TARGET_BYTES * 0.012:
                break
            print(f"  {size / 1e6:.2f} MB at {kbps:.0f} kbps: adjusting the bitrate")
            kbps *= (TARGET_BYTES - other) / max(1, size - other)
        if size > HARD_LIMIT:
            raise SystemExit(f"STOP: the file is {size / 1e6:.2f} MB, over the limit of {HARD_LIMIT / 1e6:.0f} MB")
        how = f"two passes at {kbps:.0f} kbps for the picture"
    size = os.path.getsize(MP4)
    qp = re.findall(r"frame ([IPB]):\s*\d+\s+Avg QP:\s*([\d.]+)", log)
    with open(SRT, "w", encoding="utf-8") as f:
        n = 0
        for s in talking or [s for s in tl["scenes"] if s.get("cues")]:
            for c in s["cues"]:
                n += 1
                f.write(f"{n}\n{_ts(s['voice_at'] + c['start'])} --> {_ts(s['voice_at'] + c['until'] - 0.05)}\n{c['text']}\n\n")
    return {"length": length, "size": size, "how": how, "qp": {k: float(v) for k, v in qp}}


def sheets(tl: dict) -> list[str]:
    """Contact sheets for review: the title, one frame per caption (at its middle), and each scene's last moment."""
    shutil.rmtree(FRAME_DIR, ignore_errors=True)
    os.makedirs(FRAME_DIR, exist_ok=True)
    os.makedirs(REVIEW_DIR, exist_ok=True)
    marks: list[tuple[float, str]] = [(0.2, "title")]
    for s in tl["scenes"]:
        for i, c in enumerate(s.get("cues") or []):
            marks.append((s["voice_at"] + (c["start"] + min(c["until"], c["end"] + 0.3)) / 2, f"{s['id']} {i + 1}: {c['text'][:44]}"))
        if s.get("cues"):
            marks.append((s["end"] - 0.12, f"{s['id']} end"))
    marks.append((tl["end"] - 0.5, "end card"))
    shots = []
    for k, (t, label) in enumerate(marks):
        path = os.path.join(FRAME_DIR, f"{k:02d}.png")
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", f"{max(0, t):.3f}", "-i", MP4, "-frames:v", "1", path], check=True)
        if os.path.exists(path):
            shots.append((path, f"{t:5.1f} s  {label}"))
    font = ImageFont.load_default(size=17)
    tile_w, tile_h, bar, gap, cols, rows = 640, 360, 28, 8, 3, 3
    for old in os.listdir(REVIEW_DIR):
        if re.fullmatch(r"video-frames-\d+\.png", old):
            os.remove(os.path.join(REVIEW_DIR, old))
    out = []
    for n in range(0, len(shots), cols * rows):
        part = shots[n:n + cols * rows]
        used_rows = (len(part) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * tile_w + (cols + 1) * gap, used_rows * (tile_h + bar) + (used_rows + 1) * gap), "#0F172A")
        draw = ImageDraw.Draw(sheet)
        for j, (path, label) in enumerate(part):
            x, y = gap + (j % cols) * (tile_w + gap), gap + (j // cols) * (tile_h + bar + gap)
            sheet.paste(Image.open(path).convert("RGB").resize((tile_w, tile_h), Image.LANCZOS), (x, y + bar))
            draw.text((x + 4, y + 4), label, fill="#FFFFFF", font=font)
        dest = os.path.join(REVIEW_DIR, f"video-frames-{n // (cols * rows) + 1:02d}.png")
        sheet.save(dest, optimize=True)
        out.append(dest)
    return out


def write_timeline(tl: dict, made: dict, voice: dict, notes: list[str]) -> None:
    os.makedirs(REVIEW_DIR, exist_ok=True)
    mmss = lambda t: f"{int(round(t, 1) // 60)}:{round(t, 1) % 60:04.1f}"  # noqa: E731
    lines = ["# Demo video timeline", "",
             "Made by `python tools/make_demo.py` from `tools/demo_script.yaml`. The video, its sound and its captions are in",
             "`videos/` (not committed); the frames beside this file are taken from the finished video.", "",
             "| Scene | Starts | Length | Voice |", "|---|---|---|---|"]
    for s in tl["scenes"]:
        spoke = f"{s['length']:.1f} s" if s.get("clean") else "none"
        lines.append(f"| {s.get('label') or s['id']} | {mmss(s['start'])} | {s['end'] - s['start']:.1f} s | {spoke} |")
    over = "" if made["length"] <= OVER_S else f" **Over {OVER_S} s.**"
    lines += ["", f"- Total length: {made['length']:.1f} s ({mmss(made['length'])}); the target is about {TARGET_S} s.{over}",
              f"- File: {made['size'] / 1e6:.2f} MB, {OUT_W}x{OUT_H}, {FPS} frames a second, H.264 ({made['how']}, preset slow) with AAC at 128 kbps, fast start.",
              f"- Voice: {voice['label']}."]
    if voice["provider"] == "elevenlabs":
        est = " (estimated from the characters sent)" if voice["used_is_estimate"] else ""
        left = "unknown" if voice["left"] is None else f"{voice['left']:,}"
        lines.append(f"- Credits: this render used {voice['used']:,}{est}; the narration has taken {voice['sent_in_all']:,} characters in all "
                     f"({voice['takes']} {'request batch' if voice['takes'] == 1 else 'request batches'}, [tags] included); {left} left this month. "
                     "A render that changes no words uses none: every clip is cached.")
    lines.append(f"- Requests to the live API during the recording: {tl['api_requests']}.")
    if notes:
        lines += ["", "## Where the script and the sample differ", "", "The sample's words and numbers were used."] + [f"- {n}" for n in notes]
    if tl.get("warnings"):
        lines += ["", "## Recorder notes", ""] + [f"- {w}" for w in tl["warnings"]]
    with open(os.path.join(REVIEW_DIR, "timeline.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description="Render the narrated Block Scout demo video")
    ap.add_argument("--script", default=os.path.join(ROOT, "tools", "demo_script.yaml"))
    ap.add_argument("--tts", choices=("elevenlabs", "edge", "none"), default="elevenlabs")
    ap.add_argument("--plan", action="store_true", help="print the facts, the differences, the characters and the credits; spend nothing")
    ap.add_argument("--no-record", action="store_true", help="put the last recording together again")
    ap.add_argument("--max-chars", type=int, default=MAX_CHARS, help="stop when one run would send more characters than this")
    ap.add_argument("--trace", action="store_true", help="print when each action was planned, began and was done")
    ap.add_argument("--name", default=None, help="a variant: its files are videos/block-scout-demo-NAME.*, its review aids videos/review-NAME/")
    ap.add_argument("--frames", choices=("jpeg", "png"), default=FRAME_FORMAT, help="the screencast's frame format")
    ap.add_argument("--target-mb", type=float, default=TARGET_BYTES / 1e6, help="the size the two-pass encode aims at, sound included; 0 for no target")
    args = ap.parse_args()
    if args.name:          # a variant keeps its own recording, files and review aids, and leaves the main cut alone
        tag = "-" + args.name
        globals().update(
            RAW_DIR=os.path.join(VID, "raw" + tag), FRAME_DIR=os.path.join(VID, "frames" + tag), TIMELINE=os.path.join(VID, f"timeline{tag}.json"),
            MP4=os.path.join(VID, f"block-scout-demo{tag}.mp4"), SRT=os.path.join(VID, f"block-scout-demo{tag}.srt"),
            M4A=os.path.join(VID, f"block-scout-demo{tag}.m4a"), REVIEW_DIR=os.path.join(VID, "review" + tag))
    globals().update(FRAME_FORMAT=args.frames)
    globals().update(TARGET_BYTES=args.target_mb * 1e6 if args.target_mb > 0 else float("inf"))

    with open(args.script, encoding="utf-8") as f:
        script = yaml.safe_load(f)
    facts, notes = build_facts(script)
    scenes = fill(script["scenes"], facts)
    voice = script["voice"]
    print("facts:", json.dumps(facts, ensure_ascii=False))
    for n in notes:
        print("differs:", n)
    total = sum(len(s["voice"]) for s in scenes if s.get("voice"))
    print(f"narration: {total:,} characters in {sum(1 for s in scenes if s.get('voice'))} scenes ({sum(len(spoken(s['voice']).split()) for s in scenes if s.get('voice'))} words)")
    if args.plan:
        key = read_key()
        new = sum(len(s["voice"]) for s in scenes if s.get("voice") and not os.path.exists(clip_paths(s, voice, "elevenlabs")[0]))
        left = credits_left(key) if key else None
        print(f"characters to send: {new:,} (cap {args.max_chars:,}); credits left: {'no key' if not key else 'unknown' if left is None else format(left, ',')}")
        return 0
    if args.no_record:
        with open(TIMELINE, encoding="utf-8") as f:
            tl = json.load(f)
        info = dict(tl["voice"], sent=0)      # a re-assembly sends nothing
    else:
        info = make_voice(scenes, voice, args.tts, args.max_chars)
        if info["provider"] != "elevenlabs":      # the end card credits the voice that was used
            credit = "Voice by Microsoft Edge text to speech" if info["provider"] == "edge" else "No voice: a rehearsal"
            for s in scenes:
                for a in (s.get("pre") or []) + (s.get("actions") or []) + (s.get("post") or []):
                    for ln in ((a.get("card") or {}).get("lines") or []) if a["do"] == "title" else []:
                        if "ElevenLabs" in ln["text"]:
                            ln["text"] = credit
        print(f"speech: {sum(s.get('length') or 0 for s in scenes if s.get('voice')):.1f} s")
        battery = on_battery()
        if battery:
            print("WARNING: the laptop is on battery. A recording made on battery stalls and drifts from the voice: plug in and record again.")
        tl = asyncio.run(record(script, scenes, args.trace))
        if battery:
            tl["warnings"].append("recorded on battery: check the picture against the voice before using this render")
        tl["voice"], tl["notes"] = info, notes
        with open(TIMELINE, "w", encoding="utf-8") as f:
            json.dump(tl, f, indent=1)
    info = settle_credits(info)
    made = assemble(tl)
    out = sheets(tl)
    write_timeline(tl, made, info, tl.get("notes") or notes)
    gaps = [b[0] - a[0] for a, b in zip(tl["frames"], tl["frames"][1:])]
    print(f"video: {os.path.relpath(MP4, ROOT)}  {made['length']:.1f} s  {made['size'] / 1e6:.2f} MB  {made['how']}, average QP {made['qp']}  "
          f"({len(tl['frames'])} frames taken, {len(tl['frames']) / tl['end']:.0f} a second on average, longest gap {max(gaps):.2f} s)")
    print(f"review: {len(out)} contact sheets and timeline.md in {os.path.relpath(REVIEW_DIR, ROOT)}")
    if info["provider"] == "elevenlabs":
        left = "unknown" if info["left"] is None else f"{info['left']:,}"
        print(f"credits: this render used {info['used']:,}{' (estimated)' if info['used_is_estimate'] else ''}; "
              f"{info['sent_in_all']:,} characters sent for the narration in all; {left} left")
    if made["length"] > OVER_S:
        print(f"OVER {OVER_S} s: {made['length']:.1f} s. The voice was not sped up.")
    for w in tl.get("warnings") or []:
        print("note:", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
