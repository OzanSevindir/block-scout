"""A plain static copy of the web app, for a static host (the Hugging Face showcase Space).

The app runs with Next's cache components, which `output: 'export'` does not support yet, so this copies the
production build as it is served: every page reachable from Home, saved as <path>/index.html, with the
build's static files and web/public/.

A static host may serve only exact file paths (Hugging Face does: /report/x/ and /report/x are not found, while
/report/x/index.html is). So every link to a page points at its index.html, and a small script at the top of
each page (NAV_SCRIPT) turns Next's in-app navigation into a plain load of that file: a click on a page link,
and any request for Next's page data (which the copy does not have; a prefetch just waits). Same-page links
(#reasons) are left to the browser.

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
HREF = re.compile(r'''href="(/[^"#?]*)([?#][^"]*)?"''')
NAV_SCRIPT = """<script>(function(){
var own=/^\\/(_next|vendor|samples)\\//,file=/\\.[a-z0-9]+$/i;
function idx(p){if(p==="/"||p==="")return"/";return /\\/index\\.html$/.test(p)?p:p.replace(/\\/?$/,"/")+"index.html";}
function page(u){return u.origin===location.origin&&!own.test(u.pathname)&&(!file.test(u.pathname)||/\\/index\\.html$/.test(u.pathname));}
addEventListener("click",function(e){
if(e.defaultPrevented||e.button!==0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;
var a=e.target&&e.target.closest&&e.target.closest("a[href]");if(!a||a.target==="_blank"||a.hasAttribute("download"))return;
var u=new URL(a.getAttribute("href"),location.href);if(!page(u))return;
if(idx(u.pathname)===idx(location.pathname)&&u.hash)return;
e.preventDefault();e.stopImmediatePropagation();location.assign(idx(u.pathname)+u.search+u.hash);},true);
var f=window.fetch;window.fetch=function(i,o){try{
var u=new URL(typeof i==="string"?i:(i&&i.url)||String(i),location.href),h=(o&&o.headers)||(i&&i.headers)||{};
var g=function(k){return h.get?h.get(k):(h[k]||h[k.toLowerCase()]);};
if(u.origin===location.origin&&(u.searchParams.has("_rsc")||g("RSC"))){
if(!g("Next-Router-Prefetch"))location.assign(idx(u.pathname)+u.hash);
return new Promise(function(){});}}catch(_){}
return f.apply(this,arguments);};})();</script>"""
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
    todo, seen, files, pages = ["/"], set(), set(), []
    while todo:
        path = todo.pop(0)
        if path in seen:
            continue
        seen.add(path)
        body, kind = fetch(base + path)
        if "text/html" not in kind:
            continue
        html = body.decode("utf-8")
        pages.append((path, html))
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
    saved = {p.rstrip("/") or "/" for p, _ in pages}
    def to_index(m: re.Match) -> str:
        path = m.group(1).rstrip("/") or "/"
        if path not in saved or path == "/":
            return m.group(0)
        return f'href="{path}/index.html{m.group(2) or ""}"'
    for path, html in pages:
        html = HREF.sub(to_index, html)
        html = html.replace("<head>", "<head>" + NAV_SCRIPT, 1)
        dest = page_file(args.out, path)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w", encoding="utf-8", newline="\n") as f:
            f.write(html)
    try:                                                          # the not-found page, for hosts that serve 404.html
        fetch(base + "/no-such-page-for-the-copy")
    except urllib.error.HTTPError as e:
        with open(os.path.join(args.out, "404.html"), "w", encoding="utf-8", newline="\n") as f:
            f.write(HREF.sub(to_index, e.read().decode("utf-8")).replace("<head>", "<head>" + NAV_SCRIPT, 1))
        print("page  404.html")
    pages = sum(1 for p in seen)
    print(f"{pages} pages and {len(files)} files saved to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
