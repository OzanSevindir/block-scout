"""A plain static copy of the web app, for a static host (the Hugging Face showcase Space).

The app runs with Next's cache components, which `output: 'export'` does not support yet, so this copies the
production build as it is served: every page reachable from Home, saved as <path>/index.html, with the
build's static files and web/public/. Between pages the browser asks Next for page data a static host does
not have; Next then loads the page itself, so every link still works, as a plain page load.

Dev-only. Build the samples-only site and serve it, then copy it:
    cd web && NEXT_PUBLIC_LIVE=off npm run build && npm run start -- --port 3211
    python tools/export_static.py --url http://localhost:3211 --out <folder>

No API calls: it reads only the local server. It refuses a page that holds a live run's route (none is linked
in a samples-only build) and prints every page it saved.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
ATTR = re.compile(r'''(?:href|src)=["']([^"'#]+)["']''')
SKIP = ("/report/live", "/where/live", "/_next/", "/vendor/", "/samples/")


def fetch(url: str) -> tuple[bytes, str]:
    with urllib.request.urlopen(url, timeout=60) as r:       # noqa: S310 - our own local server
        return r.read(), r.headers.get("content-type", "")


def page_file(out: str, path: str) -> str:
    path = path.rstrip("/")
    return os.path.join(out, *path.split("/")[1:], "index.html") if path else os.path.join(out, "index.html")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:3211")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    base = args.url.rstrip("/")
    if os.path.exists(args.out):
        shutil.rmtree(args.out)
    os.makedirs(args.out)
    shutil.copytree(os.path.join(WEB, "public"), args.out, dirs_exist_ok=True)
    shutil.copytree(os.path.join(WEB, ".next", "static"), os.path.join(args.out, "_next", "static"))
    todo, seen, files = ["/"], set(), set()
    while todo:
        path = todo.pop(0)
        if path in seen:
            continue
        seen.add(path)
        body, kind = fetch(base + path)
        if "text/html" not in kind:
            continue
        html = body.decode("utf-8")
        dest = page_file(args.out, path)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w", encoding="utf-8", newline="\n") as f:
            f.write(html)
        print(f"page  {path or '/'}")
        for link in ATTR.findall(html):
            u = urllib.parse.urlsplit(link)
            if u.scheme or u.netloc or not u.path.startswith("/"):
                continue
            if u.path.startswith("/_next/static/"):
                if not os.path.exists(os.path.join(args.out, *u.path.split("/")[1:])):
                    print(f"missing static file {u.path}", file=sys.stderr)
                    return 1
            elif u.path.startswith(SKIP[:2]):
                continue
            elif os.path.splitext(u.path)[1] and not u.path.startswith(SKIP):
                if u.path not in files:                           # a file the app serves itself (the icon)
                    files.add(u.path)
                    data, _ = fetch(base + link)
                    target = os.path.join(args.out, *u.path.split("/")[1:])
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with open(target, "wb") as f:
                        f.write(data)
                    print(f"file  {u.path}")
            elif not u.path.startswith(SKIP):
                todo.append(u.path)
    try:                                                          # the not-found page, for hosts that serve 404.html
        fetch(base + "/no-such-page-for-the-copy")
    except urllib.error.HTTPError as e:
        with open(os.path.join(args.out, "404.html"), "w", encoding="utf-8", newline="\n") as f:
            f.write(e.read().decode("utf-8"))
        print("page  404.html")
    pages = sum(1 for p in seen)
    print(f"{pages} pages and {len(files)} files saved to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
