#!/usr/bin/env python3
"""ZXN Morning Briefs + Nightcaps archive (static page, no JS needed).

Source of truth: data/briefs.json (committed by hand; update.py and the 2-hour
refresh never read or write it).  Text is stored exactly as delivered.

  python3 briefs.py                 # rebuild briefs.html from data/briefs.json
  python3 briefs.py add --type morning --date 2026-12-06 --file text.txt
  python3 briefs.py add --type nightcap --date 2026-12-05 --file text.txt [--delivered 2026-12-05T22:50:00-06:00]
  python3 briefs.py home            # (re)write the Briefs block on index.html (between briefs:start/end markers)

Rendering only styles the text: [label](url) links become clickable links, bare
https:// URLs are linked, **bold** / *italic* are styled, and "- " / "• " lines become
bullet lists.  The words and links themselves are never changed.
"""
import argparse, datetime, glob, html, json, os, re, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data", "briefs.json")
OUT = os.path.join(ROOT, "briefs.html")
INDEX = os.path.join(ROOT, "index.html")
MORNING_DIR = os.path.join(ROOT, "morning")
e = html.escape
WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
KIND = {"morning": ("Morning Brief", "Morning Briefs"), "nightcap": ("Nightcap", "Nightcaps")}


def load():
    return json.load(open(DATA, encoding="utf-8"))


def save(d):
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
        f.write("\n")


def dlabel(date):
    d = datetime.date.fromisoformat(date)
    return "%s, %s %d, %d" % (WEEK[d.weekday()], MON[d.month - 1], d.day, d.year)


def tlabel(ts):
    dt = datetime.datetime.fromisoformat(ts)
    return dt.strftime("%-I:%M %p") + " CT"


LINK = re.compile(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)")
BARE = re.compile(r"\bhttps?://[^\s<>\"')\]\x00]+[^\s<>\"').,;:!?\]\x00]")
BOLD = re.compile(r"\*\*(.+?)\*\*")
ITAL = re.compile(r"(?<![*\w])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![*\w])")


def inline(s):
    """Link and style one line of delivered text (bold may span a link, so links are set aside first)."""
    held = []
    def hold(h):
        held.append(h)
        return "\x00%d\x00" % (len(held) - 1)
    # 1) markdown links -> placeholders (label is styled on its own)
    def mlink(m):
        return hold('<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(m.group(2)), style(e(m.group(1), quote=False))))
    s = LINK.sub(mlink, s)
    # 2) escape the rest (placeholders contain no special characters)
    s = e(s, quote=False)
    # 3) bare URLs -> placeholders
    s = BARE.sub(lambda m: hold('<a href="%s" target="_blank" rel="noopener">%s</a>' % (m.group(0), m.group(0))), s)
    # 4) bold / italic across everything else, then restore the links
    s = style(s)
    return re.sub("\x00(\\d+)\x00", lambda m: held[int(m.group(1))], s)


def style(t):
    return ITAL.sub(r"<em>\1</em>", BOLD.sub(r"<strong>\1</strong>", t))


HEADING = re.compile(r"^[A-Z][A-Za-z0-9 &/,’'\-]{2,48}$")


def render_text(text):
    lines = text.split("\n")
    out, ul, first = [], False, True
    def close():
        nonlocal ul
        if ul:
            out.append("</ul>")
            ul = False
    for i, raw in enumerate(lines):
        line = raw.rstrip()
        if not line.strip():
            close()
            continue
        m = re.match(r"^\s*(?:[-•]\s+)(.*)$", line)
        if m:
            if not ul:
                out.append('<ul class="brief-list">')
                ul = True
            out.append("<li>%s</li>" % inline(m.group(1)))
            continue
        close()
        prev_blank = i == 0 or not lines[i - 1].strip()
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        stripped = line.strip()
        full_bold = re.fullmatch(r"\*\*(.+)\*\*", stripped)
        if full_bold and "**" not in full_bold.group(1) and len(stripped) < 110:
            out.append('<h4 class="brief-h">%s</h4>' % inline(stripped))
        elif prev_blank and HEADING.match(stripped) and not stripped.endswith(".") and (stripped.lower() in KNOWN_HEADS or nxt.strip().startswith(("•", "- "))):
            out.append('<h4 class="brief-h">%s</h4>' % e(stripped, quote=False))
        else:
            out.append('<p class="%s">%s</p>' % ("brief-first" if first else "brief-p", inline(line)))
        first = False
    close()
    return "\n".join(out)


KNOWN_HEADS = {h.lower() for h in [
    "Watch overnight", "Politics", "Politics and elections", "Politics & elections", "Politics and courts", "Economy",
    "Economy & markets", "Economy and markets", "National security", "Culture", "Culture & free speech",
    "Culture / campus", "Domestic / culture", "Foreign policy", "Congress and spending", "Top stories", "Courts",
    "World", "Markets", "Courts and law", "Law and courts", "Immigration", "Energy", "Technology"]}


def card(b):
    kind1, _ = KIND[b["type"]]
    title = b.get("title") or ("%s — %s" % (kind1, dlabel(b["date"])))
    src = e(b.get("source", ""), quote=False)
    meta = ['Delivered %s %s' % (e(dlabel(b["date"]), quote=False), tlabel(b["delivered_at"]))] if b.get("delivered_at") else []
    if src:
        meta.append(src)
    if b.get("note"):
        meta.append(e(b["note"], quote=False))
    xl = ""
    if b.get("x_post_url"):
        xl = ' · <a href="%s" target="_blank" rel="noopener">Shortened copy on X</a>' % e(b["x_post_url"])
    if b["type"] == "morning" and os.path.exists(os.path.join(MORNING_DIR, b["date"] + ".html")):
        xl += ' · <a href="morning/%s.html">Open as its own page</a>' % e(b["date"])
    return (
        '<article class="brief-card" id="%s" data-type="%s" data-date="%s">\n'
        '<header class="brief-head"><span class="digest-kicker">%s</span>'
        '<h3><a href="#%s">%s</a></h3></header>\n'
        '<div class="brief-body">\n%s\n</div>\n'
        '<p class="brief-meta">%s%s</p>\n</article>'
        % (e(b["id"]), b["type"], b["date"], e(kind1), e(b["id"]), e(title, quote=False),
           render_text(b["text"]), " · ".join(meta), xl)
    )


HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Morning Briefs and Nightcaps · ZXN News</title>
<meta name="description" content="Every ZXN morning brief and nightcap, in full, newest first.">
<link rel="canonical" href="https://zxnnews.org/briefs.html">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;700&family=Source+Serif+4:opsz,wght@8..60,400;8..60,700&family=Inter:wght@400;600;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/styles.css">
<link rel="stylesheet" href="assets/digest.css">
<link rel="stylesheet" href="assets/briefs.css">
<link rel="stylesheet" href="assets/christmas.css">
</head>
<body>
<div class="flagbar"><span></span><span></span><span></span></div>
<header class="masthead">
  <div class="wrap mast-inner">
    <div class="mast-date">Briefs</div>
    <a class="brand" href="index.html" aria-label="ZXN home">
      <span class="brand-mark">Z<span class="x">X</span>N</span>
      <span class="brand-sub">“we are bluehand” <span class="star">★</span> Patriot One Network</span>
    </a>
    <a class="follow-btn" href="https://x.com/zxnbluehandus" target="_blank" rel="noopener">Follow on 𝕏</a>
  </div>
  <nav class="nav">
    <div class="wrap nav-inner">
      <a href="index.html">Home</a>
      <a href="digest.html">Daily Digest</a>
      <a href="briefs.html#morning">Morning Briefs</a>
      <a href="briefs.html#nightcap">Nightcaps</a>
      <a href="index.html#top-story">Top Story</a>
      <a href="index.html#latest">Latest</a>
      <a href="index.html#about">About</a>
      <a href="https://x.com/zxnbluehandus" target="_blank" rel="noopener">@zxnbluehandus</a>
    </div>
  </nav>
</header>
<main class="wrap digest-page-main briefs-main">
"""

FOOT = """</main>
<footer class="footer">
  <div class="flagbar thin"><span></span><span></span><span></span></div>
  <div class="wrap foot-inner">
    <div><strong>ZXN</strong> · “we are bluehand” · Patriot One Network</div>
    <div>Morning Briefs and Nightcaps. <a href="index.html">Back to ZXN News</a> · <a href="https://x.com/zxnbluehandus" target="_blank" rel="noopener">@zxnbluehandus</a></div>
  </div>
</footer>
<script src="assets/christmas.js"></script>
</body>
</html>
"""


def section(kind, items):
    items = sorted(items, key=lambda b: (b["date"], b.get("delivered_at", "")), reverse=True)
    one, many = KIND[kind]
    idx = "".join('<li><a href="#%s">%s</a></li>' % (e(b["id"]), e(dlabel(b["date"]), quote=False)) for b in items)
    rng = ""
    if items:
        rng = "%s to %s" % (dlabel(items[-1]["date"]), dlabel(items[0]["date"]))
    return (
        '<section class="brief-section" id="%s" aria-labelledby="h-%s">\n'
        '<h2 class="section-label big" id="h-%s">%s <span class="brief-count">(%d)</span></h2>\n'
        '<p class="brief-range">%d %s, newest first. %s. Every one is shown in full, exactly as it was delivered.</p>\n'
        '<details class="brief-index"><summary>Jump to a date</summary><ol class="brief-dates">%s</ol></details>\n'
        '%s\n</section>'
        % (kind, kind, kind, many, len(items), len(items), many.lower(), rng, idx,
           "\n".join(card(b) for b in items))
    )


def build():
    d = load()
    by = {"morning": [], "nightcap": []}
    for b in d["briefs"]:
        by[b["type"]].append(b)
    n_m, n_n = len(by["morning"]), len(by["nightcap"])
    page = [HEAD]
    page.append(
        '<article class="digest-article briefs-intro" style="max-width:none">\n'
        '<div class="digest-kicker-row"><span class="digest-kicker">ZXN News</span></div>\n'
        '<h1>Morning Briefs and Nightcaps</h1>\n'
        '<p class="digest-lede">Every morning brief and nightcap in full, with the links intact. '
        '<strong>%d morning briefs</strong> and <strong>%d nightcaps</strong>.</p>\n'
        '<div class="digest-links"><a href="#morning">Morning Briefs (%d)</a> <a href="#nightcap">Nightcaps (%d)</a> '
        '<a href="digest.html">Daily Digest</a> <a href="morning/index.html">Morning Brief posts</a> <a href="nightcap/index.html">Night Cap posts</a> <a href="index.html">← Back to ZXN News</a></div>\n'
        '<p class="digest-credit">Days with no brief here are days none was delivered (for example while the assistants\' billing was unpaid in October).</p>\n'
        '</article>\n' % (n_m, n_n, n_m, n_n))
    write_morning_pages(by)
    page.append(section("morning", by["morning"]))
    page.append(section("nightcap", by["nightcap"]))
    page.append(FOOT)
    open(OUT, "w", encoding="utf-8").write("\n".join(page))
    print("wrote briefs.html: %d morning briefs, %d nightcaps" % (n_m, n_n))
    return by


HOME_START, HOME_END = "<!-- briefs:start -->", "<!-- briefs:end -->"

def latest_published_href(folder):
    """Newest YYYY-MM-DD.html post in folder (morning/ or nightcap/), if any."""
    pages = sorted(glob.glob(os.path.join(ROOT, folder, "[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].html")))
    if pages:
        return folder + "/" + os.path.basename(pages[-1])
    return None


def latest_published_nightcap_href():
    return latest_published_href("nightcap")


def latest_published_morning_href():
    return latest_published_href("morning")


def morning_title(b):
    return b.get("title") or ("Morning Brief — %s" % dlabel(b["date"]))


def write_morning_page(b):
    """Write morning/YYYY-MM-DD.html for one morning brief (nightcap-style standalone page)."""
    os.makedirs(MORNING_DIR, exist_ok=True)
    title = morning_title(b)
    date = b["date"]
    label = dlabel(date)
    desc = e((b.get("title") or ("ZXN morning brief for %s" % label)), quote=True)
    body = render_text(b["text"])
    html = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s · ZXN News</title>
<meta name="description" content="%s">
<link rel="canonical" href="https://zxnnews.org/morning/%s.html">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;700&family=Source+Serif+4:opsz,wght@8..60,400;8..60,700&family=Inter:wght@400;600;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../assets/styles.css">
<link rel="stylesheet" href="../assets/digest.css">
<link rel="stylesheet" href="../assets/briefs.css">
<link rel="stylesheet" href="../assets/christmas.css">
</head>
<body>
<div class="flagbar"><span></span><span></span><span></span></div>
<header class="masthead">
  <div class="wrap mast-inner">
    <div class="mast-date">%s</div>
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
      <a href="../briefs.html#morning">Morning Briefs</a>
      <a href="index.html">Morning Brief posts</a>
      <a href="../nightcap/index.html">Night Cap</a>
      <a href="../index.html#top-story">Top Story</a>
      <a href="../index.html#about">About</a>
      <a href="https://x.com/zxnbluehandus" target="_blank" rel="noopener">@zxnbluehandus</a>
    </div>
  </nav>
</header>
<main class="wrap digest-page-main">
<article class="digest-article">
  <div class="digest-kicker-row"><span class="digest-kicker">ZXN Morning News Digest</span></div>
  <time class="digest-date" datetime="%s">%s</time>
  <h1>%s</h1>
  <div class="brief-body">
%s
  </div>
  <p class="digest-credit">ZXN Morning News Digest</p>
  <div class="digest-links"><a class="readon" href="index.html">All Morning Brief posts</a> <a class="readon" href="../briefs.html#morning">Full archive</a> <a class="readon" href="../index.html">← Back to ZXN News</a></div>
</article>
</main>
<footer class="footer">
  <div class="flagbar thin"><span></span><span></span><span></span></div>
  <div class="wrap foot-inner">
    <div><strong>ZXN</strong> · “we are bluehand” · Patriot One Network</div>
    <div>ZXN Morning News Digest. <a href="../index.html">Back to ZXN News</a> · <a href="https://x.com/zxnbluehandus" target="_blank" rel="noopener">@zxnbluehandus</a></div>
  </div>
</footer>
<script src="../assets/christmas.js"></script>
</body>
</html>
""" % (e(title, quote=True), desc, e(date), e(label), e(date), e(label), e(title), body)
    open(os.path.join(MORNING_DIR, date + ".html"), "w", encoding="utf-8").write(html)


def write_morning_index(items):
    items = sorted(items, key=lambda b: b["date"], reverse=True)
    lis = "\n".join(
        '    <li><a href="%s.html">%s</a></li>' % (e(b["date"]), e(morning_title(b)))
        for b in items
    )
    html = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ZXN Morning News Digest · ZXN News</title>
<meta name="description" content="Standalone ZXN morning news digest posts.">
<link rel="canonical" href="https://zxnnews.org/morning/">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;700&family=Source+Serif+4:opsz,wght@8..60,400;8..60,700&family=Inter:wght@400;600;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../assets/styles.css">
<link rel="stylesheet" href="../assets/digest.css">
<link rel="stylesheet" href="../assets/briefs.css">
<link rel="stylesheet" href="../assets/christmas.css">
</head>
<body>
<div class="flagbar"><span></span><span></span><span></span></div>
<header class="masthead">
  <div class="wrap mast-inner">
    <div class="mast-date">Morning Briefs</div>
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
      <a href="../briefs.html#morning">Morning Briefs</a>
      <a href="index.html">Morning Brief posts</a>
      <a href="../nightcap/index.html">Night Cap</a>
      <a href="../index.html#about">About</a>
      <a href="https://x.com/zxnbluehandus" target="_blank" rel="noopener">@zxnbluehandus</a>
    </div>
  </nav>
</header>
<main class="wrap digest-page-main">
<article class="digest-article">
  <div class="digest-kicker-row"><span class="digest-kicker">ZXN Morning News Digest</span></div>
  <h1>Morning News Digest</h1>
  <p class="digest-lede">Standalone morning digest posts from ZXN News.</p>
  <nav class="digest-more"><ul>
%s
  </ul></nav>
  <div class="digest-links"><a class="readon" href="../briefs.html#morning">Full morning brief archive</a> <a class="readon" href="../index.html">← Back to ZXN News</a></div>
</article>
</main>
<footer class="footer">
  <div class="flagbar thin"><span></span><span></span><span></span></div>
  <div class="wrap foot-inner">
    <div><strong>ZXN</strong> · “we are bluehand” · Patriot One Network</div>
    <div>ZXN Morning News Digest. <a href="../index.html">Back to ZXN News</a> · <a href="https://x.com/zxnbluehandus" target="_blank" rel="noopener">@zxnbluehandus</a></div>
  </div>
</footer>
<script src="../assets/christmas.js"></script>
</body>
</html>
""" % (lis,)
    open(os.path.join(MORNING_DIR, "index.html"), "w", encoding="utf-8").write(html)


def write_morning_pages(by):
    """Write standalone pages for the latest morning brief and any already in morning/."""
    items = list(by.get("morning") or [])
    if not items:
        return
    existing = set()
    if os.path.isdir(MORNING_DIR):
        existing = {
            fn[:10] for fn in os.listdir(MORNING_DIR)
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.html", fn)
        }
    latest = max(items, key=lambda x: (x["date"], x.get("delivered_at", "")))
    written = []
    for b in items:
        if b["date"] in existing or b["date"] == latest["date"]:
            write_morning_page(b)
            written.append(b)
    write_morning_index(written)


def home_block(by):
    def latest(k):
        b = max(by[k], key=lambda x: (x["date"], x.get("delivered_at", "")))
        return b
    lm, ln = latest("morning"), latest("nightcap")
    return (
        HOME_START + "\n"
        '  <section id="briefs" class="daily-digest" aria-label="Morning Briefs and Nightcaps">\n'
        '    <div class="digest-article" style="max-width:none">\n'
        '      <div class="digest-kicker-row"><span class="digest-kicker">Morning Briefs &amp; Nightcaps</span></div>\n'
        '      <h2 style="font-family:var(--serif);margin:10px 0">Every morning brief and nightcap, in full</h2>\n'
        '      <p class="digest-lede">%d morning briefs and %d nightcaps, newest first, with every link.</p>\n'
        '      <div class="digest-links"><a class="readon" href="briefs.html#morning">Morning Briefs (%d)</a> '
        '<a class="readon" href="briefs.html#nightcap">Nightcaps (%d)</a> '
        '<a class="readon" href="%s">Latest morning brief</a> '
        '<a class="readon" href="%s">Latest nightcap</a></div>\n'
        '    </div>\n  </section>\n  ' % (len(by["morning"]), len(by["nightcap"]), len(by["morning"]), len(by["nightcap"]), latest_published_morning_href() or ("briefs.html#%s" % lm["id"]), latest_published_nightcap_href() or ("briefs.html#%s" % ln["id"]))
        + HOME_END
    )


def write_home(by):
    if not os.path.exists(INDEX):
        return
    h = open(INDEX, encoding="utf-8").read()
    orig = h
    block = home_block(by)
    if HOME_START in h and HOME_END in h:
        h = re.sub(re.escape(HOME_START) + r"[\s\S]*?" + re.escape(HOME_END), lambda m: block, h, count=1)
    else:
        # right after the Daily Digest section: that is where the Night Cap card (if any) or the live-now section begins
        if "<!-- nightcap:start -->" in h:
            h = h.replace("<!-- nightcap:start -->", block + "\n  <!-- nightcap:start -->", 1)
        elif '<section id="live-now"' in h:
            h = h.replace('<section id="live-now"', block + "\n  " + '<section id="live-now"', 1)
        else:
            h = h.replace('<main id="top" class="wrap">', '<main id="top" class="wrap">\n  ' + block, 1)
    if 'href="briefs.html"' not in h:
        if '<a href="#daily-digest">Daily Digest</a>' in h:
            h = h.replace('<a href="#daily-digest">Daily Digest</a>',
                          '<a href="#daily-digest">Daily Digest</a>\n      <a href="briefs.html">Briefs</a>', 1)
        else:
            h = h.replace('<a href="#top-story">Top Story</a>', '<a href="briefs.html">Briefs</a>\n      <a href="#top-story">Top Story</a>', 1)
    if h != orig:
        open(INDEX, "w", encoding="utf-8").write(h)
        print("  index.html: Briefs block/nav link written")


def add(a):
    d = load()
    text = open(a.file, encoding="utf-8").read().strip("\n")
    bid = "%s-%s" % (a.type, a.date)
    if any(b["id"] == bid for b in d["briefs"]) and not a.replace:
        sys.exit("%s already exists (use --replace to overwrite)" % bid)
    d["briefs"] = [b for b in d["briefs"] if b["id"] != bid]
    delivered = a.delivered or ("%sT%s-06:00" % (a.date, "07:30:00" if a.type == "morning" else "23:00:00"))
    ag = {"morning": ("Zxn News Conservative", "1b94db4a-6654-4f1f-8208-366f9a01c690"),
          "nightcap": ("Zxn Conservative News Night Cap", "efcc932c-3821-4754-93e1-1a3d882fd6e6")}[a.type]
    rec = {"id": bid, "type": a.type, "date": a.date, "delivered_at": delivered,
           "source": 'Delivered to Zachary by the "%s" assistant' % ag[0],
           "source_agent_id": ag[1], "text": text}
    if getattr(a, "title", None):
        rec["title"] = a.title
    d["briefs"].append(rec)
    d["briefs"].sort(key=lambda b: (b["type"], b["date"]))
    save(d)
    print("added", bid)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("add")
    p.add_argument("--type", choices=["morning", "nightcap"], required=True)
    p.add_argument("--date", required=True)
    p.add_argument("--file", required=True)
    p.add_argument("--title")
    p.add_argument("--delivered")
    p.add_argument("--replace", action="store_true")
    sub.add_parser("home")
    a = ap.parse_args()
    if a.cmd == "add":
        add(a)
    by = build()
    write_home(by)
