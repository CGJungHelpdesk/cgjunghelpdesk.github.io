#!/usr/bin/env python3
"""Regenerates /e/NNN.html and the list /e/ from the podcast feed — one page per numbered episode.

Run from the repo root whenever a new episode is out:
    python3 tools/build_episodes.py
Each page keeps the episode as the headline (so shared links preview with the
episode's own title and artwork) and pitches the app underneath.
"""
import datetime, html, json, re, subprocess, sys, tempfile, urllib.request
from pathlib import Path

import build_sitemap

FEED = "https://feeds.redcircle.com/c1a3de7b-1b92-4c7f-8e36-8484721d29f4"
ROOT = Path(__file__).resolve().parent.parent
SITE = "https://cgjunghelpdesk.github.io"
APP_ID = "6806770673"
# Apple's campaign tag: downloads from episode pages count as web-episode; the home page's links say web-home.
CAMPAIGN = "pt=129382084&amp;ct=web-episode&amp;mt=8"
STORE = f"https://apps.apple.com/app/apple-store/id{APP_ID}?{CAMPAIGN}"

NEWSLETTER = "https://cgjunghelpdesk.substack.com"

def answers(number, today=None):
    """The block with Marcus's Substack answers from this episode's evening: tools/answers.json, only posts already out."""
    today = today or datetime.date.today().isoformat()
    posts = json.loads((ROOT / "tools" / "answers.json").read_text(encoding="utf-8"))
    rows = [f'      <li><a href="{NEWSLETTER}/p/{p["slug"]}">{html.escape(p["title"])}</a></li>'
            for p in posts if p["episode"] == number and p["published"] <= today]
    if not rows: return ""
    return ('  <section class="ep-answers">\n    <p class="eyebrow">From the discussion</p>\n'
            '    <h2>Questions from this evening</h2>\n    <ul>\n' + "\n".join(rows) + '\n    </ul>\n'
            f'    <p class="fine">My answers, free on <a href="{NEWSLETTER}">Substack</a>, a new one every Thursday.</p>\n'
            '  </section>\n\n')

def fetch():
    if len(sys.argv) > 1:
        return Path(sys.argv[1]).read_text(encoding="utf-8", errors="ignore")
    request = urllib.request.Request(FEED, headers={"User-Agent": "JungHelpdesk-site/1.0"})
    return urllib.request.urlopen(request, timeout=40).read().decode("utf-8", "ignore")

CATALOG = "https://raw.githubusercontent.com/CGJungHelpdesk/guided-listening-catalog/main/catalog.json"

def catalog():
    request = urllib.request.Request(CATALOG, headers={"User-Agent": "JungHelpdesk-site/1.0"})
    return json.loads(urllib.request.urlopen(request, timeout=40).read())

def rolls(number, data):
    """The episode's mid-roll points and the lengths of every message, for the page's script; null while none was
    ever put in. Run this builder again whenever `midrollLengths` in the catalog changes."""
    entry, lengths = data.get("episodes", {}).get(number, {}), data.get("midrollLengths") or []
    if not any(lengths) or not entry.get("midrolls") or not entry.get("audioLength"): return "null"
    return json.dumps({"length": entry["audioLength"], "points": entry["midrolls"], "lengths": lengths})

def tag(item, name):
    match = re.search(rf"<{name}[^>]*>(.*?)</{name}>", item, re.S)
    if not match: return ""
    text = match.group(1).strip()
    cdata = re.match(r"<!\[CDATA\[(.*)\]\]>$", text, re.S)
    return (cdata.group(1) if cdata else html.unescape(text)).strip()

def plain(text, limit=420):
    text = re.sub(r"<br\s*/?>|</p>", " ", text)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit: return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:—-") + "…"

QUOTED = re.compile(r"C\.\s?G\.\s?Jung\W*$")

def description(raw, limit=200):
    """For search results and link previews: Marcus's own sentences, without the opening Jung quotation."""
    paragraphs = [plain(p, 10000) for p in re.split(r"</p>|<br\s*/?>", raw)]
    paragraphs = [p for p in paragraphs if p]
    # A quotation is a first paragraph signed by Jung, or one that opens and closes with quotation marks.
    if paragraphs and (QUOTED.search(paragraphs[0]) or
                       (paragraphs[0][0] in '"“„' and paragraphs[0][-1] in '"“”')):
        paragraphs.pop(0)
    text = " ".join(paragraphs).split("The Helpdesk-App:")[0].strip()
    return plain(text, limit)

def minutes(raw):
    parts = [int(float(p)) for p in raw.split(":")] if raw else []
    seconds = sum(p * 60 ** i for i, p in enumerate(reversed(parts)))
    return f"{round(seconds / 60)} min" if seconds else ""

COVERS = ROOT / "e" / "img"

def cover(number, source):
    """A small copy of the episode's cover on this site, so opening a page asks no other server (LEGAL-2).
    Fetched again only when the feed names another picture; needs a Mac's `sips`."""
    COVERS.mkdir(exist_ok=True)
    record = COVERS / "sources.json"
    sources = json.loads(record.read_text(encoding="utf-8")) if record.exists() else {}
    target = COVERS / f"{number}.jpg"
    if sources.get(number) != source or not target.exists():
        request = urllib.request.Request(source, headers={"User-Agent": "JungHelpdesk-site/1.0"})
        with tempfile.TemporaryDirectory() as folder:
            raw = Path(folder) / "cover"
            raw.write_bytes(urllib.request.urlopen(request, timeout=40).read())
            subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "80", "-Z", "396", str(raw),
                            "--out", str(target)], check=True, capture_output=True)
        sources[number] = source
        record.write_text(json.dumps(sources, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return f"/e/img/{number}.jpg"

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — C.G. Jung Helpdesk</title>
<meta name="description" content="{summary_attr}">
<link rel="canonical" href="{site}/e/{number}">
<meta property="og:title" content="{title} — C.G. Jung Helpdesk">
<meta property="og:description" content="{summary_attr}">
<meta property="og:image" content="{image}">
<meta property="og:image:alt" content="Cover picture of episode {number}, {title}">
<meta property="og:type" content="music.song">
<meta property="og:url" content="{site}/e/{number}">
<meta name="twitter:card" content="summary">
<meta name="theme-color" content="#131110">
<meta name="apple-itunes-app" content="app-id={app_id}, affiliate-data={campaign}, app-argument={site}/e/{number}">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/fonts/fonts.css">
<link rel="stylesheet" href="/site.css">
</head>
<body>
<header class="top">
  <a class="brand" href="/"><img src="/img/icon.png" alt="" width="34" height="34"><span>Jung Helpdesk</span></a>
  <nav><a href="/e/">All episodes</a><a class="nav-cta" href="{store}">Download on the App Store</a></nav>
</header>
<main class="ep">
  <div class="ep-card">
    <img src="{cover}" alt="" width="132" height="132">
    <div>
      <p class="eyebrow">Episode {number}</p>
      <h1>{title}</h1>
      <p class="meta">{meta}<span id="moment"></span></p>
    </div>
  </div>
  <div class="ep-player">
    <button class="btn" type="button" id="play-from" hidden></button>
    <audio id="player" controls preload="none" src="{audio}">Your browser cannot play audio here. Use one of the podcast apps below.</audio>
    <p class="fine">The audio comes from RedCircle, which hosts the podcast, once you press play. <a href="/privacy.html#listening">Privacy</a></p>
  </div>
  <p class="ep-sum">{summary}</p>
  <div class="cta-row">
    <a class="btn ghost" href="https://podcasts.apple.com/podcast/id1649020592">Apple Podcasts</a>
    <a class="btn ghost" href="https://open.spotify.com/show/1J6ttKWPlVkyOfUCtwyQo2">Spotify</a>
    <a class="btn ghost" href="{listen}">All podcast apps</a>
  </div>

{answers}  <section class="ep-pitch">
    <div>
      <p class="eyebrow">Shared from the Jung Helpdesk app</p>
      <h2>This episode is one star on a map of sixty.</h2>
      <p>The app turns the C.G. Jung Helpdesk podcast into curated journeys, a star map of every episode, and transcripts you can search. With the app installed, this link opens right at the shared moment.</p>
      <div class="cta-row">
        <a class="btn" href="{store}">Download on the App Store</a>
        <a class="btn ghost" href="/">See the app</a>
      </div>
    </div>
    <div class="phone"><img src="/img/08-map-selected.jpg" alt="The app's star map with one episode selected" width="660" height="1434" loading="lazy"></div>
  </section>
</main>
<footer class="foot">
  <span>© 2026 C.G. Jung Helpdesk</span>
  <a href="/e/">All episodes</a>
  <a href="/support.html">Support</a>
  <a href="/privacy.html">Privacy</a>
  <a href="/impressum.html">Impressum</a>
</footer>
<script src="/site.js"></script>
<script>
  const t = parseInt(new URLSearchParams(location.search).get("t"), 10);
  if (t > 0) {{
    const h = Math.floor(t / 3600), m = Math.floor(t % 3600 / 60), s = t % 60;
    const clock = (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(s).padStart(2, "0");
    document.getElementById("moment").textContent = " · starts at " + clock;
    // Times count the audio without messages in the middle, the same as in the app. The file's length
    // says which messages are in it (the app's AudioInserts.swift); without a match none is assumed.
    const rolls = {rolls};
    const inFile = length => {{
      if (!rolls || !isFinite(length)) return t;
      let mixes = [[]];
      rolls.points.forEach((at, i) => (rolls.lengths[i] || []).forEach((seconds, k, all) => {{
        if (k === 0) mixes = mixes.concat(...mixes.map(mix => all.map(s => [...mix, [at, s]])));
      }}));
      const off = mix => Math.abs(mix.reduce((sum, roll) => sum + roll[1], 0) - (length - rolls.length));
      const best = mixes.reduce((a, b) => off(b) < off(a) ? b : a);
      return off(best) > 1 ? t : best.reduce((sum, [at, s]) => at <= t ? sum + s : sum, t);
    }};
    const player = document.getElementById("player"), button = document.getElementById("play-from");
    player.currentTime = t;  // before loading, this is where playback will start
    let placed = false;      // some browsers drop that, so set it again once the length is known
    player.addEventListener("loadedmetadata", () => {{
      const start = inFile(player.duration);
      if (!placed && Math.abs(player.currentTime - start) > 1) player.currentTime = start;
      placed = true;
    }}, {{ once: true }});
    button.textContent = "Play from " + clock;
    button.hidden = false;
    button.addEventListener("click", () => {{
      player.currentTime = inFile(player.duration);  // not known yet: set again above
      player.play().catch(() => {{}});  // the controls below stay usable if the browser refuses
    }});
  }}
</script>
</body>
</html>
"""

LIST = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>All episodes — C.G. Jung Helpdesk</title>
<meta name="description" content="{lede}">
<link rel="canonical" href="{site}/e/">
<meta property="og:title" content="All episodes — C.G. Jung Helpdesk">
<meta property="og:description" content="{lede}">
<meta property="og:image" content="{site}/img/og.jpg">
<meta property="og:image:alt" content="Jung Helpdesk, a new way through a podcast">
<meta property="og:type" content="website">
<meta property="og:url" content="{site}/e/">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#131110">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/fonts/fonts.css">
<link rel="stylesheet" href="/site.css">
</head>
<body>
<header class="top">
  <a class="brand" href="/"><img src="/img/icon.png" alt="" width="34" height="34"><span>Jung Helpdesk</span></a>
  <nav><a href="/">About the app</a><a class="nav-cta" href="{store}">Download on the App Store</a></nav>
</header>
<main class="ep">
  <p class="eyebrow">The podcast</p>
  <h1 class="list-title">All episodes</h1>
  <p>{lede}</p>
  <ol class="ep-list">
{rows}
  </ol>
</main>
<footer class="foot">
  <span>© 2026 C.G. Jung Helpdesk</span>
  <a href="/books/">Books</a>
  <a href="/support.html">Support</a>
  <a href="/privacy.html">Privacy</a>
  <a href="/impressum.html">Impressum</a>
</footer>
<script src="/site.js"></script>
</body>
</html>
"""

ROW = """    <li><a href="/e/{number}"><span class="num">{number}</span><span><span class="name">{title}</span><span class="meta">{meta}</span></span></a></li>"""

def write_list(episodes):
    """/e/: every episode, newest number first."""
    rows = "\n".join(ROW.format(number=n, title=html.escape(t), meta=html.escape(m))
                     for n, t, m in sorted(episodes, reverse=True))
    lede = f"All {len(episodes)} episodes of the C.G. Jung Helpdesk podcast, newest first."
    (ROOT / "e" / "index.html").write_text(
        LIST.format(site=SITE, store=STORE, lede=lede, rows=rows), encoding="utf-8")

def main():
    feed, data = fetch(), catalog()
    show_image = re.search(r'<itunes:image href="([^"]+)"', feed)
    episodes = []
    for item in re.findall(r"<item>(.*?)</item>", feed, re.S):
        raw_title = tag(item, "title")
        match = re.match(r"\s*(\d{1,3})\s*-\s*(.+)", raw_title)
        if not match: continue
        number = f"{int(match.group(1)):03d}"
        enclosure = re.search(r'<enclosure[^>]*?\surl="([^"]+)"', item, re.S)
        if not enclosure: sys.exit(f"no audio address for episode {number}")
        title = re.sub(r"\s*\(remastered\)\s*$", "", match.group(2), flags=re.I)
        image = re.search(r'<itunes:image href="([^"]+)"', item) or show_image
        summary = plain(tag(item, "description") or tag(item, "itunes:summary"))
        date = re.search(r"\d{1,2} \w{3} \d{4}", tag(item, "pubDate"))
        meta = " · ".join(p for p in [date.group(0) if date else "", minutes(tag(item, "itunes:duration"))] if p)
        about = description(tag(item, "description") or tag(item, "itunes:summary"))
        picture = html.unescape(image.group(1)) if image else f"{SITE}/img/og.jpg"
        page = PAGE.format(
            title=html.escape(title), number=number, site=SITE, app_id=APP_ID, campaign=CAMPAIGN, store=STORE,
            summary=html.escape(summary), summary_attr=html.escape(about, quote=True),
            image=html.escape(picture, quote=True), cover=cover(number, picture),
            meta=html.escape(meta), answers=answers(number), rolls=rolls(number, data),
            audio=html.escape(html.unescape(enclosure.group(1)), quote=True),
            listen="https://redcircle.com/shows/c-g-jung-helpdesk",
        )
        (ROOT / "e" / f"{number}.html").write_text(page, encoding="utf-8")
        episodes.append((number, title, meta))
    write_list(episodes)
    print(f"wrote {len(episodes)} episode pages and the list e/index.html")
    build_sitemap.main()

if __name__ == "__main__":
    main()
