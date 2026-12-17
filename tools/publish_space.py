"""Publish the samples-only showcase to a Hugging Face static Space.

Dev-only (requirements-dev.txt: huggingface_hub). Make the static copy first (tools/export_static.py, from a
build with NEXT_PUBLIC_LIVE=off), sign in once with a token that can write (`hf auth login`), then:
    python tools/publish_space.py --site <folder> --live-url https://block-scout-seattle.vercel.app [--space user/block-scout]

It creates the Space if it is not there (sdk: static, free), writes its card (README.md: title, the one-line
promise, the hero image (also its thumbnail for shared links), the GIF, tags, and links to the live site and the repo), and replaces the Space's files with the copy.
The copy holds only what the public samples hold: the rendered pages, the build's files and web/public/
(the two public samples and the cost note). No key goes up: the token is read by huggingface_hub from its own
sign-in, and the site needs none.
"""
from __future__ import annotations

import argparse
import os
import shutil
import tempfile

from huggingface_hub import HfApi

REPO_URL = "https://github.com/OzanSevindir/block-scout"
GIF_URL = "https://raw.githubusercontent.com/OzanSevindir/block-scout/main/docs/demo.gif"
HERO_URL = "https://raw.githubusercontent.com/OzanSevindir/block-scout/main/docs/brand/hero.png"
HERO_ALT = ("Should you open here? Block Scout reads your rivals' reviews and answers first, with proof. "
            "Beside it, the sample report's Summary")
PROMISE = "Know your block before you open your shop"

CARD = """---
title: Block Scout
emoji: 🧋
colorFrom: blue
colorTo: gray
sdk: static
app_file: index.html
pinned: false
license: mit
short_description: {promise}
thumbnail: {hero}
tags:
  - agents
  - claude
  - local-business
  - tavily
  - market-research
  - seattle
---

# Block Scout

**{promise}.**

![{hero_alt}]({hero})

Block Scout reads the public listings and reviews of every shop like yours in a Seattle neighborhood and tells
you, with the proof behind each claim, whether to open there and how.

![A silent walkthrough of the sample report and the neighborhood comparison]({gif})

This Space shows the samples: bubble tea in the University District (a snapshot from {snapshot}) and where in
Seattle to open a bubble tea shop. Live reports of your own, on your own API keys, run on the main site.

- **Live site:** [{live}]({live})
- **Code:** [{repo}]({repo}) (MIT)

Built with Claude Opus 5.5 and Claude Sonnet 5.5, Tavily, SerpApi and City of Seattle open data.
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", required=True, help="the static copy from tools/export_static.py")
    ap.add_argument("--live-url", required=True, help="the live site, e.g. https://block-scout-seattle.vercel.app")
    ap.add_argument("--space", default="", help="user/name; default: <your user>/block-scout")
    ap.add_argument("--snapshot", default="Dec 13, 2026")
    args = ap.parse_args()
    if not os.path.exists(os.path.join(args.site, "index.html")):
        raise SystemExit(f"{args.site} has no index.html: run tools/export_static.py first")
    api = HfApi()
    space = args.space or f"{api.whoami()['name']}/block-scout"
    api.create_repo(space, repo_type="space", space_sdk="static", exist_ok=True)
    stage = tempfile.mkdtemp(prefix="space-")
    try:
        shutil.copytree(args.site, stage, dirs_exist_ok=True)
        with open(os.path.join(stage, "README.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(CARD.format(promise=PROMISE, gif=GIF_URL, hero=HERO_URL, hero_alt=HERO_ALT, snapshot=args.snapshot, live=args.live_url.rstrip("/"), repo=REPO_URL))
        api.upload_folder(repo_id=space, repo_type="space", folder_path=stage, delete_patterns="*",
                          commit_message="Publish the samples-only showcase")
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    print(f"https://huggingface.co/spaces/{space}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
