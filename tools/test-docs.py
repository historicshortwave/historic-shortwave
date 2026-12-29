#!/usr/bin/env python3
"""Check the project documentation pages at release/heritage-hr64-face/docs/ (stdlib only).

  python3 tools/test-docs.py

- every internal link and #anchor resolves to a file and id in the published folder;
- no scripts, inline styles, event-handler attributes, javascript: links or email addresses;
- nothing is loaded from outside the site (stylesheets, images, icons are all local);
- every page links to the official web page and the GitHub repository and back to the receiver;
- the About window links to the documentation.
"""
import re, sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "release" / "heritage-hr64-face"
DOCS = APP / "docs"
SITE, REPO = "https://historicshortwave.org/", "https://github.com/historicshortwave/historic-shortwave"
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
LOAD_ATTRS = {("link", "href"), ("img", "src"), ("script", "src"), ("iframe", "src"), ("source", "src"), ("audio", "src"), ("video", "src")}

class Page(HTMLParser):
    def __init__(self):
        super().__init__(); self.ids, self.links, self.loads, self.bad = set(), [], [], []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a: self.ids.add(a["id"])
        if tag in ("script", "style", "iframe", "object", "embed", "form"): self.bad.append(f"<{tag}> element")
        for k, v in attrs:
            if k == "style": self.bad.append(f"inline style on <{tag}>")
            if k.startswith("on"): self.bad.append(f"event handler {k} on <{tag}>")
            if v and v.strip().lower().startswith(("javascript:", "data:")): self.bad.append(f"{k}={v[:30]} on <{tag}>")
            if (tag, k) in LOAD_ATTRS: self.loads.append(v)
        if tag == "a" and "href" in a: self.links.append(a["href"])

problems, parsed = [], {}
pages = sorted(DOCS.glob("*.html"))
if len(pages) < 10: problems.append(f"expected the documentation pages in {DOCS.relative_to(ROOT)}, found {len(pages)}")
def parse(path):
    if path not in parsed:
        p = Page(); p.feed(path.read_text(encoding="utf-8")); parsed[path] = p
    return parsed[path]
for path in pages:
    name, text, p = path.name, path.read_text(encoding="utf-8"), parse(path)
    problems += [f"{name}: {b}" for b in p.bad]
    if EMAIL.search(text): problems.append(f"{name}: email address {EMAIL.search(text).group(0)}")
    for v in p.loads:
        if urlsplit(v).scheme or v.startswith("//"): problems.append(f"{name}: loads from outside the site: {v}")
        elif not (path.parent / urlsplit(v).path).resolve().is_file(): problems.append(f"{name}: missing file {v}")
    for need in (SITE, REPO, "../"):
        if f'href="{need}"' not in text: problems.append(f"{name}: no link to {need}")
    for href in p.links:
        u = urlsplit(href)
        if u.scheme in ("http", "https"):
            if u.scheme != "https": problems.append(f"{name}: non-HTTPS link {href}")
            continue
        if u.scheme: problems.append(f"{name}: unexpected link scheme {href}"); continue
        target = (path.parent / unquote(u.path)).resolve() if u.path else path
        if target.is_dir(): target = target / "index.html"
        if not target.is_file(): problems.append(f"{name}: broken link {href}"); continue
        if APP.resolve() not in target.parents and target != APP.resolve(): problems.append(f"{name}: link leaves the site {href}"); continue
        if u.fragment and target.suffix == ".html" and u.fragment not in parse(target).ids:
            problems.append(f"{name}: missing anchor {href}")
for css in DOCS.glob("*.css"):
    t = css.read_text(encoding="utf-8")
    if "@import" in t or "data:" in t: problems.append(f"{css.name}: @import or data: URL")
    for u in re.findall(r"url\(\s*['\"]?([^'\")]+)", t):
        if urlsplit(u).scheme or not (css.parent / u).is_file(): problems.append(f"{css.name}: bad url({u})")
if 'href="./docs/"' not in (APP / "index.html").read_text(encoding="utf-8"): problems.append("index.html: About window has no link to ./docs/")
if "/docs/*" not in (APP / "_headers").read_text(encoding="utf-8"): problems.append("_headers: no /docs/* rule")

for p in problems: print("FAIL", p)
print(f"{len(pages)} documentation pages checked, {len(problems)} problem(s)")
sys.exit(1 if problems else 0)
