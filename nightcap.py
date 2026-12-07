#!/usr/bin/env python3
"""ZXN Conservative News Night Cap publisher (static pages, no JS needed).

Usage (from repo root):
  1. Save the night's brief text as nightcap/src/YYYY-MM-DD.txt  (date = the day the brief covers).
  2. python3 nightcap.py            # rebuilds every nightcap/*.html, nightcap/index.html and the homepage block
  3. git add -A && git commit && git push   (GitHub Pages deploys zxnnews.org in ~1 min)

Brief format: line 1 "Night Cap — <Weekday Mon D, YYYY> (CT)"; "Watch overnight" + paragraph;
then section headings, each followed by "• " bullets. A bullet's trailing "(Name: url ; Name: url)" becomes source links.
Never touches data/*.json, update.py, or the Daily Digest. Edits index.html between the
<!-- nightcap:start --> / <!-- nightcap:end --> markers (and adds nav link once). Also sets the
archive card's "Latest nightcap" href to the newest nightcap/YYYY-MM-DD.html.
"""
import glob, html, os, re, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "nightcap", "src")
OUT = os.path.join(ROOT, "nightcap")
e = html.escape

def parse(path):
    lines = [l.rstrip() for l in open(path, encoding="utf-8").read().splitlines()]
    title = lines[0].strip()
    date = os.path.basename(path)[:-4]
    m = re.match(r"Night Cap\s*[—-]\s*(.+?)\s*\(CT\)", title)
    date_label = m.group(1) if m else date
    blocks, cur, watch = [], None, None
    i = 1
    while i < len(lines):
        l = lines[i].strip(); i += 1
        if not l: continue
        if l.startswith("•"):
            body = l.lstrip("• ").strip()
            srcs = []
            mm = re.search(r"\s*\((?P<s>[^()]*https?://[^()]*)\)\s*$", body)
            if mm:
                body = body[:mm.start()].rstrip()
                for part in mm.group("s").split(" ; "):
                    n, _, u = part.partition(": ")
                    srcs.append((n.strip(), u.strip()))
            cur["items"].append((body, srcs))
        elif l == "Watch overnight":
            while i < len(lines) and not lines[i].strip(): i += 1
            watch = lines[i].strip(); i += 1
        else:
            cur = {"heading": l, "items": []}; blocks.append(cur)
    return {"date": date, "title": title, "date_label": date_label, "watch": watch, "sections": blocks}

HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · ZXN News</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="https://zxnnews.org/nightcap/{page}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;700&family=Source+Serif+4:opsz,wght@8..60,400;8..60,700&family=Inter:wght@400;600;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../assets/styles.css">
<link rel="stylesheet" href="../assets/digest.css">
<link rel="stylesheet" href="../assets/nightcap.css">
<link rel="stylesheet" href="../assets/christmas.css">
</head>
<body>
<div class="flagbar"><span></span><span></span><span></span></div>
<header class="masthead">
  <div class="wrap mast-inner">
    <div class="mast-date">{mast}</div>
    <a class="brand" href="../index.html" aria-label="ZXN home">
      <span class="brand-mark">Z<span class="x">X</span>N</span>
      <span class="brand-sub">“we are bluehand” <span class="star">★</span> Patriot One Network</span>
    </a>
    <a class="follow-btn" href="https://x.com/zxnbluehandus" target="_blank" rel="noopener">Follow on 𝕏</a>
  </div>
  <nav class="nav">
    <div class="wrap nav-inner">
      <a href="../index.html">Home</a>
      <a href="../digest.html">Daily Digest</a>
      <a href="index.html">Night Cap</a>
      <a href="../index.html#top-story">Top Story</a>
      <a href="../index.html#latest">Latest</a>
      <a href="../index.html#about">About</a>
      <a href="https://x.com/zxnbluehandus" target="_blank" rel="noopener">@zxnbluehandus</a>
    </div>
  </nav>
</header>
<main class="wrap digest-page-main">
"""
FOOT = """</main>
<footer class="footer">
  <div class="flagbar thin"><span></span><span></span><span></span></div>
  <div class="wrap foot-inner">
    <div><strong>ZXN</strong> · “we are bluehand” · Patriot One Network</div>
    <div>ZXN Conservative News Night Cap. <a href="../index.html">Back to ZXN News</a> · <a href="https://x.com/zxnbluehandus" target="_blank" rel="noopener">@zxnbluehandus</a></div>
  </div>
</footer>
<script src="../assets/christmas.js"></script>
</body>
</html>
"""

def article(b, listing_link=True):
    h = ['<article class="digest-article nightcap-article">',
         '  <div class="digest-kicker-row"><span class="digest-kicker">ZXN Conservative News Night Cap</span></div>',
         f'  <time class="digest-date" datetime="{b["date"]}">{e(b["date_label"])}</time>',
         f'  <h1>{e(b["title"])}</h1>']
    if b["watch"]:
        h.append(f'  <section class="digest-section"><h2>Watch overnight</h2><p class="digest-lede">{e(b["watch"])}</p></section>')
    for s in b["sections"]:
        h.append('  <section class="digest-section">')
        h.append(f'    <h2>{e(s["heading"])}</h2>')
        for body, srcs in s["items"]:
            h.append('    <div class="digest-item">')
            h.append(f'      <p>{e(body)}</p>')
            if srcs:
                links = " · ".join(f'<a href="{e(u)}" target="_blank" rel="noopener nofollow">{e(n)}</a>' for n, u in srcs)
                h.append(f'      <p class="nightcap-sources">Source{"s" if len(srcs)>1 else ""}: {links}</p>')
            h.append('    </div>')
        h.append('  </section>')
    h.append('  <p class="digest-credit">ZXN Conservative News Night Cap</p>')
    h.append('  <div class="digest-links"><a class="readon" href="index.html">All Night Caps</a> <a class="readon" href="../index.html">← Back to ZXN News</a></div>')
    h.append('</article>')
    return "\n".join(h) + "\n"

def main():
    briefs = [parse(p) for p in sorted(glob.glob(os.path.join(SRC, "*.txt")), reverse=True)]
    for b in briefs:
        page = b["date"] + ".html"
        desc = (b["watch"] or b["title"])
        out = HEAD.format(title=e(b["title"]), desc=e(desc, quote=True), page=page, mast=e(b["date_label"])) + article(b) + FOOT
        open(os.path.join(OUT, page), "w", encoding="utf-8").write(out)
    lst = ['<article class="digest-article nightcap-article">',
           '  <div class="digest-kicker-row"><span class="digest-kicker">ZXN Conservative News Night Cap</span></div>',
           '  <h1>Night Cap</h1>', '  <p class="digest-lede">A nightly conservative news brief from ZXN News.</p>',
           '  <nav class="digest-more"><ul>']
    for b in briefs:
        lst.append(f'    <li><a href="{b["date"]}.html">{e(b["title"])}</a></li>')
    lst += ['  </ul></nav>', '  <div class="digest-links"><a class="readon" href="../index.html">← Back to ZXN News</a></div>', '</article>']
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(
        HEAD.format(title="ZXN Conservative News Night Cap", desc="Nightly conservative news brief from ZXN News.", page="", mast="Night Cap") + "\n".join(lst) + "\n" + FOOT)
    # homepage block (idempotent)
    ix = os.path.join(ROOT, "index.html")
    h = open(ix, encoding="utf-8").read()
    latest = briefs[0]
    block = ('<!-- nightcap:start -->\n  <section id="nightcap" class="daily-digest" aria-label="ZXN Conservative News Night Cap">\n'
             '    <div class="digest-article nightcap-article" style="max-width:none">\n'
             '      <div class="digest-kicker-row"><span class="digest-kicker">ZXN Conservative News Night Cap</span></div>\n'
             f'      <time class="digest-date" datetime="{latest["date"]}">{e(latest["date_label"])}</time>\n'
             f'      <h2 style="font-family:var(--serif);margin:10px 0">{e(latest["title"])}</h2>\n'
             f'      <p class="digest-lede">{e(latest["watch"] or "")}</p>\n'
             f'      <div class="digest-links"><a class="readon" href="nightcap/{latest["date"]}.html">Read the Night Cap</a> <a class="readon" href="nightcap/index.html">All Night Caps</a></div>\n'
             '    </div>\n  </section>\n  <!-- nightcap:end -->')
    if "<!-- nightcap:start -->" in h:
        h = re.sub(r"<!-- nightcap:start -->[\s\S]*?<!-- nightcap:end -->", lambda m: block, h, 1)
    else:
        anchor = '<section id="live-now"'
        assert anchor in h, "homepage anchor missing"
        h = h.replace(anchor, block + "\n  " + anchor, 1)
    if 'href="nightcap/index.html">Night Cap</a>' not in h:
        h = h.replace('<a href="#top-story">Top Story</a>', '<a href="nightcap/index.html">Night Cap</a>\n      <a href="#top-story">Top Story</a>', 1)
    # Keep the archive card's "Latest nightcap" on the newest nightcap/ post.
    # briefs.py home_block() does the same when update.py runs ensure_briefs().
    h = re.sub(
        r'(href=")(?:briefs\.html#nightcap-[0-9]{4}-[0-9]{2}-[0-9]{2}|nightcap/[0-9]{4}-[0-9]{2}-[0-9]{2}\.html)(">[^<]*Latest nightcap</a>)',
        r'\1nightcap/' + latest["date"] + r'.html\2',
        h,
        count=1,
    )
    open(ix, "w", encoding="utf-8").write(h)
    print("built", len(briefs), "night cap(s); latest", latest["date"])

if __name__ == "__main__":
    main()
