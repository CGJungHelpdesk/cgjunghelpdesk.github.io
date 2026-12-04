#!/usr/bin/env python3
"""Writes sitemap.xml and robots.txt from the HTML files in this repository.

Run from the repo root after pages change (build_episodes.py runs it for you):
    python3 tools/build_sitemap.py
Pages marked noindex and Google's verification file are left out. A page's date is its last commit, or now
when it is new or changed and not committed yet.
"""
import re, subprocess
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://cgjunghelpdesk.github.io"
NOINDEX = re.compile(r'<meta\s+name="robots"\s+content="[^"]*noindex', re.I)

VERIFICATION = re.compile(r"google[0-9a-f]{16}\.html")  # Search Console's file, not a page

def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout

def address(path):
    """The page's public address: episodes without .html, folders without index.html."""
    if re.fullmatch(r"e/\d{3}\.html", path):
        path = path[:-5]
    elif path == "index.html" or path.endswith("/index.html"):
        path = path[: -len("index.html")]
    return f"{SITE}/{path}"

def changed(path):
    stamp = "" if git("status", "--porcelain", "--", path) else git("log", "-1", "--format=%cI", "--", path).strip()
    return stamp or datetime.now(timezone.utc).replace(microsecond=0).isoformat()

def main():
    files = sorted(set(git("ls-files", "--cached", "--others", "--exclude-standard", "*.html").split("\n")) - {""})
    pages = [f for f in files if (ROOT / f).is_file() and not VERIFICATION.fullmatch(f)
             and not NOINDEX.search((ROOT / f).read_text(encoding="utf-8"))]
    rows = "".join(
        f"  <url><loc>{escape(address(f))}</loc><lastmod>{changed(f)}</lastmod></url>\n" for f in pages)
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + rows + "</urlset>\n", encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    print(f"wrote sitemap.xml with {len(pages)} pages, and robots.txt")

if __name__ == "__main__":
    main()
