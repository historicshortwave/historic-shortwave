#!/usr/bin/env python3
"""Build the project documentation pages at release/heritage-hr64-face/docs/.

  python3 tools/build-docs.py      # also run at the end of tools/build-face.py

Reads tools/docs-overlay (page fragments, docs.css, icons, the receiver-face image) and the built face release
(band catalogs, credits.json, the About text) and writes plain static HTML: no scripts, no inline styles, no
outside requests, so the pages pass the site's Content-Security-Policy and tools/check-publish-ready.py.
Counts in the text are filled from the release data, so they follow the release. Output is deterministic.
"""
import html, json, re, shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FACE = ROOT / "release" / "heritage-hr64-face"
OUT, OV = FACE / "docs", ROOT / "tools" / "docs-overlay"
SITE = "https://historicshortwave.org/"
REPO = "https://github.com/historicshortwave/historic-shortwave"
BANDS = ("90m", "60m", "49m")

def ext(href, text, cls="ext"):
    return f'<a class="{cls}" href="{href}" target="_blank" rel="noopener">{text}</a>'

# ---------- facts from the release ----------
def facts():
    f, years, freqs = {}, Counter(), set()
    total = 0
    for b in BANDS:
        d = json.loads((FACE / f"band-{b}.json").read_text(encoding="utf-8"))
        B = b.upper()
        f[f"{B}_MIN"], f[f"{B}_MAX"], f[f"{B}_DEF"] = (str(d[k] // 1000) for k in ("dialMinHz", "dialMaxHz", "defaultHz"))
        recs = d["recordings"]
        f[f"N_{B}"] = str(len(recs)); total += len(recs)
        f[f"F_{B}"] = str(len({r["frequencyHz"] for r in recs}))
        freqs |= {r["frequencyHz"] for r in recs}
        for r in recs:
            m = re.search(r"(19\d\d)", r.get("date") or "")
            assert m, f"no year in {r['id']}"
            y = int(m.group(1))
            years["1969" if y < 1970 else "1970S" if y < 1980 else "1980S" if y < 1990 else "1990S"] += 1
    f["TOTAL"], f["FREQS"] = str(total), str(len(freqs))
    for k in ("1969", "1970S", "1980S", "1990S"): f[f"D_{k}"] = str(years[k])
    credits = json.loads((FACE / "credits.json").read_text(encoding="utf-8"))
    if len(credits) == 1 and isinstance(next(iter(credits.values())), dict) and "credit" not in next(iter(credits.values())):
        credits = next(iter(credits.values()))
    assert len(credits) == total, f"credits.json has {len(credits)} entries, catalogs have {total}"
    sraa = sum("Shortwave Radio Audio Archive" in c.get("via", "") for c in credits.values())
    f["VIA_SRAA"], f["VIA_IA"] = str(sraa), str(total - sraa)
    basis = Counter()
    for c in credits.values():
        if "license" in c:
            label = c["license"]["label"]
            basis[label + (" (Shortwave Radio Audio Archive)" if "Shortwave Radio Audio Archive" in c.get("via", "") else "")] += 1
        else:
            basis["Permission from the recordist (" + re.sub(r"^(Recorded|Shared) by ", "", c["credit"]) + ")"] += 1
    f["LICENSE_ROWS"] = "\n  ".join(f'<tr><td>{html.escape(k)}</td><td class="n">{n}</td></tr>'
                                    for k, n in sorted(basis.items(), key=lambda x: (-x[1], x[0])))
    about = (ROOT / "tools" / "face-overlay" / "about.html").read_text(encoding="utf-8")
    body = re.search(r'data-testid="table-recordists".*?<tbody>(.*?)</tbody>', about, re.S)
    assert body, "recordist table not found in about.html"
    rows = re.findall(r'<tr><td>(.*?)</td><td class="n">(\d+)</td></tr>', body.group(1))
    assert rows and sum(int(n) for _, n in rows) == total, "recordist table does not add up to the release total"
    f["RECORDIST_ROWS"] = "".join(f'<tr><td>{name}</td><td class="n">{n}</td></tr>' for name, n in rows)
    valko = dict(rows)["Dave J. Valko"]
    f["VALKO"], f["OTHERS"] = valko, str(total - int(valko))
    f["RECORDISTS"], f["OTHER_RECORDISTS"] = str(len(rows)), str(len(rows) - 1)
    return f

# ---------- layout ----------
SOURCES = {
    "overview": "README.md", "architecture": "README.md", "audio-archive": "CONTRIBUTING.md",
    "bands": "release/heritage-hr64-face/app.js", "receiver-face": "release/heritage-hr64-face/face.js",
    "tuning-engine": "release/heritage-hr64-face/app.js", "catalogs": "release/heritage-hr64-face/catalog.js",
    "reveal-map": "release/heritage-hr64-face/reveal-map.js", "seasonal-noise": "release/heritage-hr64-face/seasonal-noise.js",
    "credits": "release/heritage-hr64-face/credits.json", "build": "tools/build-face.py", "testing": ".github/workflows/checks.yml",
    "security": "SECURITY.md", "workflow": "CONTRIBUTING.md", "licensing": "LICENSING.md", "contributing": "CONTRIBUTING.md",
}
NAV = [
    ("Navigation", [("index", "Main page"), ("overview", "About the project"), ("components", "System components"), ("glossary", "Glossary")]),
    ("Architecture", [("architecture", "Architecture"), ("build", "Build and release"), ("testing", "Testing and CI"), ("security", "Security and privacy")]),
    ("Components", [("receiver-face", "Receiver face"), ("tuning-engine", "Tuning engine"), ("catalogs", "Band catalogs"), ("reveal-map", "Reveal map"), ("seasonal-noise", "Seasonal noise"), ("credits", "Recording credits")]),
    ("Archive", [("audio-archive", "Audio archive scope"), ("bands", "Band plan"), ("contributing", "Contributing"), ("history", "Project history"), ("licensing", "Licensing")]),
]
NAVBOX_ROWS = [
    ("Project", [("overview", "Overview"), ("history", "History"), ("workflow", "Workflow"), ("contributing", "Contributing"), ("licensing", "Licensing")]),
    ("Architecture", [("architecture", "Architecture"), ("components", "Components"), ("build", "Build and release"), ("testing", "Testing and CI"), ("security", "Security")]),
    ("Components", [("receiver-face", "Receiver face"), ("tuning-engine", "Tuning engine"), ("catalogs", "Band catalogs"), ("reveal-map", "Reveal map"), ("seasonal-noise", "Seasonal noise"), ("credits", "Credits")]),
    ("Archive", [("audio-archive", "Audio archive scope"), ("bands", "Band plan"), ("glossary", "Glossary")]),
]

def sidebar(cur):
    out = []
    for head, items in NAV:
        lis = "".join(f'<li><a href="{i}.html"{" class=\"cur\" aria-current=\"page\"" if i == cur else ""}>{t}</a></li>' for i, t in items)
        out.append(f"<h2>{head}</h2><ul>{lis}</ul>")
    out.append("<h2>Project links</h2><ul>"
               '<li><a href="../">Back to the receiver</a></li>'
               f"<li>{ext(SITE, 'Official web page')}</li><li>{ext(REPO, 'GitHub repository')}</li>"
               f"<li>{ext(REPO + '/issues', 'Issues')}</li><li>{ext(REPO + '/pulls', 'Pull requests')}</li>"
               f"<li>{ext(REPO + '/actions', 'Checks runs')}</li></ul>")
    return "\n".join(out)

def navbox():
    rows = "".join(f'<div class="row"><div>{h}</div><div>{"".join(f"<a href=\"{i}.html\">{t}</a>" for i, t in items)}</div></div>' for h, items in NAVBOX_ROWS)
    rows += f'<div class="row"><div>External</div><div>{ext(SITE, "historicshortwave.org")}{ext(REPO, "GitHub repository")}</div></div>'
    return f'<nav class="navbox" aria-label="Historic Shortwave topics"><div class="nh">Historic Shortwave</div>{rows}</nav>'

def toc(body):
    hs = re.findall(r'<h2 id="([a-z0-9-]+)">(.*?)</h2>', body)
    if len(hs) < 3: return ""
    lis = "".join(f'<li><a href="#{i}">{t}</a></li>' for i, t in hs)
    return f'<details class="toc" open><summary>Contents</summary><ol>{lis}</ol></details>'

def page(pid, meta, body):
    main = pid == "index"
    title = "Historic Shortwave documentation" if main else f"{meta['title']} — Historic Shortwave documentation"
    src = SOURCES.get(pid)
    tabs = (f'<nav class="tabs" aria-label="Page tabs"><div><span class="on">{"Main Page" if main else "Article"}</span>'
            f'{ext(REPO + "/issues", "Discussion", "ext opt")}</div><div><span class="on">Read</span>'
            f'{ext(REPO + "/blob/main/" + src if src else REPO, "View source")}{ext(REPO + "/commits/main", "History", "ext opt")}</div></nav>')
    if main:
        content = tabs + body
    else:
        ext_links = (f'<h2 id="external-links">External links</h2><ul><li>{ext(SITE, "Historic Shortwave")}, the official web page</li>'
                     f'<li>{ext(REPO, "historicshortwave/historic-shortwave")} on GitHub</li></ul>')
        full = body + "\n" + ext_links
        full = full.replace("{{TOC}}", toc(full))
        cats = [c.strip() for c in meta.get("categories", "").split(",") if c.strip()]
        catline = f'<div class="catlinks">Categories: {"".join(f"<span>{html.escape(c)}</span>" for c in cats)}</div>' if cats else ""
        content = (tabs + f'<h1 class="page-title">{meta["title"]}</h1><div class="from">From the Historic Shortwave documentation</div>'
                   f'<article>{full}{navbox()}{catline}<div class="lastmod">Generated from the repository by tools/build-docs.py.</div></article>')
    content = content.replace("{{TOC}}", "")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(meta['summary'])}">
<link rel="icon" href="../favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="../vendor/fonts/fonts.css">
<link rel="stylesheet" href="docs.css">
</head>
<body>
<a class="skip" href="#content">Skip to content</a>
<header class="header">
  <a class="brand" href="index.html"><img src="../favicon.svg" width="34" height="34" alt=""><span class="brand-text"><span class="brand-name">Historic Shortwave</span><span class="brand-tag">Project documentation</span></span></a>
  <nav class="header-links" aria-label="Project links"><a class="back" href="../">Back to the receiver</a>{ext(SITE, "Official site")}{ext(REPO, "GitHub")}</nav>
</header>
<div class="shell">
<nav class="sidebar" aria-label="Documentation">
{sidebar(pid)}
</nav>
<main id="content">
{content}
</main>
</div>
<footer class="site">
  <p>Historic Shortwave documentation, generated from the {ext(REPO, "historicshortwave/historic-shortwave")} repository. Code is MIT licensed; see {ext(REPO + "/blob/main/LICENSING.md", "LICENSING.md")} for everything else.</p>
  <p>Receiver face design by William J. Martin, from Historic Shortwave, licensed under {ext("https://creativecommons.org/licenses/by/4.0/", "CC BY 4.0")}. Recordings remain the property of their recordists and sources. Station names and trademarks belong to their owners.</p>
  <ul><li><a href="../">Receiver</a></li><li>{ext(SITE, "historicshortwave.org")}</li><li>{ext(REPO, "GitHub repository")}</li></ul>
</footer>
</body>
</html>
"""

def main():
    f = facts()
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    for name in ("docs.css", "external.svg", "external-dark.svg", "receiver-face.jpg"): shutil.copy(OV / name, OUT / name)
    for src in sorted((OV / "pages").glob("*.html")):
        text = src.read_text(encoding="utf-8")
        m = re.match(r"<!--(.*?)-->\s*", text, re.S); assert m, f"{src.name}: missing header comment"
        meta = dict(re.findall(r"(\w+):[ \t]*(.*)", m.group(1)))
        body = re.sub(r"<!--.*?-->", "", text[m.end():], flags=re.S).strip()
        def fill(mm):
            k = mm.group(1)
            if k == "TOC": return mm.group(0)
            assert k in f, f"{src.name}: unknown placeholder {k}"
            return f[k]
        body = re.sub(r"\{\{([A-Z0-9_]+)\}\}", fill, body)
        out = page(src.stem, meta, body)
        assert "{{" not in out, f"{src.name}: unfilled placeholder"
        (OUT / src.name).write_text(out, encoding="utf-8")
    print(f"built {OUT.relative_to(ROOT)} ({len(list(OUT.glob('*.html')))} pages)")

if __name__ == "__main__":
    main()
