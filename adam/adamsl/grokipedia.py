"""Grokipedia ingest helpers.

Grokipedia publishes no bulk encyclopedia dump. Public, robots-allowed surfaces:

- robots.txt: https://grokipedia.com/robots.txt
  User-agent: * / Allow: /api/og / Disallow: /api/
- article pages: https://grokipedia.com/page/<Title>
- HTML search (not the disallowed JSON API): https://grokipedia.com/search?q=<query>
- sitemap index: https://assets.grokipedia.com/sitemap/sitemap-index.xml
  child sitemaps: https://assets.grokipedia.com/sitemap/sitemap-NNNNN.xml
  assets robots.txt allows /sitemap/

JSON endpoints under /api/ (including /api/full-text-search) are robots-disallowed
and are never requested.
"""
from __future__ import annotations

import html
import json
import re
import urllib.parse
from pathlib import Path

from .fetch import PoliteFetcher

HOST = "grokipedia.com"
ASSETS_HOST = "assets.grokipedia.com"
PAGE_BASE = f"https://{HOST}/page/"
SEARCH_BASE = f"https://{HOST}/search"
SITEMAP_INDEX = f"https://{ASSETS_HOST}/sitemap/sitemap-index.xml"
ALLOW_HOSTS = {HOST, ASSETS_HOST, "en.wiktionary.org"}

_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"[ \t]+")
_CITE = re.compile(r"\[\d+\]")
_PAGE_HREF = re.compile(r'href="(/page/[^"#?]+)"', re.I)
_LOC = re.compile(r"<loc>\s*(.*?)\s*</loc>", re.I | re.S)
_SKIP_TITLE = re.compile(r"^(list of|index of|grokipedia:)", re.I)


def page_url(title: str) -> str:
    slug = title.strip().replace(" ", "_")
    return PAGE_BASE + urllib.parse.quote(slug, safe="()_,!'*-.~")


def search_url(query: str) -> str:
    return SEARCH_BASE + "?" + urllib.parse.urlencode({"q": query})


def title_from_loc(loc: str) -> str | None:
    path = urllib.parse.urlparse(html.unescape(loc.strip())).path
    if not path.startswith("/page/"):
        return None
    slug = urllib.parse.unquote(path[len("/page/"):])
    title = slug.replace("_", " ").strip()
    return title or None


def normalize_title(title: str) -> str:
    t = html.unescape(title or "").replace("_", " ").strip().lower()
    return re.sub(r"\s+", " ", t)


def rank_titles(query: str, titles, limit=2):
    """Exact title matches first, then all query words, then partial matches."""
    q = normalize_title(query)
    words = [w for w in re.findall(r"[a-z0-9\-]+", q) if len(w) > 2]
    scored = []
    seen = set()
    for title in titles:
        key = normalize_title(title)
        if not key or key in seen:
            continue
        seen.add(key)
        if key == q:
            scored.append((0, len(key), title))
            continue
        if not words:
            continue
        if all(re.search(r"\b" + re.escape(w) + r"\b", key) for w in words):
            scored.append((1, len(key), title))
        elif any(re.search(r"\b" + re.escape(w) + r"\b", key) for w in words):
            scored.append((2, len(key), title))
        elif q in key or key in q:
            scored.append((3, len(key), title))
    scored.sort()
    return [t for _, _, t in scored[:limit]]


def parse_sitemap_locs(xml_text: str):
    return [html.unescape(m.group(1).strip()) for m in _LOC.finditer(xml_text or "")]


def titles_from_sitemap_xml(xml_text: str):
    out = []
    for loc in parse_sitemap_locs(xml_text):
        title = title_from_loc(loc)
        if title and not _SKIP_TITLE.search(title):
            out.append(title)
    return out


def parse_search_titles(page_html: str):
    titles = []
    seen = set()
    for href in _PAGE_HREF.findall(page_html or ""):
        title = title_from_loc("https://grokipedia.com" + href)
        if not title:
            continue
        key = normalize_title(title)
        if key in seen or key == "grokipedia":
            continue
        seen.add(key)
        titles.append(title)
    return titles


def _strip_boilerplate_html(fragment: str) -> str:
    fragment = re.sub(r"<(script|style|noscript|svg|button|nav|footer|aside)[^>]*>.*?</\1>", " ", fragment, flags=re.S | re.I)
    fragment = re.sub(r"<sup\b[^>]*>.*?</sup>", "", fragment, flags=re.S | re.I)
    fragment = re.sub(r'<div[^>]+class="[^"]*(navbox|metadata|thumb|hatnote|toc|menu)[^"]*".*?</div>', " ", fragment, flags=re.S | re.I)
    fragment = re.sub(r"</p>|<br\s*/?>|</h\d>|</li>|</div>|</span>|</section>", "\n", fragment, flags=re.I)
    text = html.unescape(_TAG.sub("", fragment))
    text = _CITE.sub("", text)
    text = text.replace("Fact-checked by Grok", " ")
    lines = []
    skip_heads = {
        "references", "notes", "citations", "external links", "further reading",
        "see also", "contents", "navigation", "bibliography",
    }
    for raw in text.splitlines():
        line = _WS.sub(" ", raw).strip()
        if not line:
            continue
        low = line.lower().rstrip(":")
        if low in skip_heads:
            break
        if low.startswith("fact-checked by grok"):
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def html_to_text(page: str) -> str:
    """Extract article prose; drop nav, TOC, listen chrome, citations, references, footer."""
    if not page:
        return ""
    m = re.search(r'<div[^>]*class="[^"]*article-body[^"]*"[^>]*>(.*)', page, re.S | re.I)
    if m:
        body = m.group(1)
    else:
        art = re.search(r"<article\b[^>]*>(.*)</article>", page, re.S | re.I)
        body = art.group(1) if art else page
        body = re.sub(r"<header\b[^>]*>.*?</header>", " ", body, flags=re.S | re.I)
    body = re.split(
        r'<section[^>]*\bid="references"|<!-- Citations -->|<footer\b|id="references"',
        body,
        maxsplit=1,
        flags=re.I,
    )[0]
    return _strip_boilerplate_html(body)


def wiki_html_to_text(page: str) -> str:
    """MediaWiki HTML (Wiktionary) to text, dropping nav/footer/reference chrome."""
    m = re.search(r'<div[^>]+class="[^"]*mw-parser-output[^"]*"[^>]*>(.*)', page, re.S)
    body = m.group(1) if m else page
    body = re.split(r'<div[^>]+class="printfooter"|<div id="catlinks"|<div id="footer"', body)[0]
    body = re.sub(r"<(script|style|table|sup|figure|nav)[^>]*>.*?</\1>", " ", body, flags=re.S | re.I)
    body = re.sub(
        r'<div[^>]+class="[^"]*(navbox|metadata|thumb|hatnote|toc|reflist|references|mw-references)[^"]*".*?</div>',
        " ",
        body,
        flags=re.S | re.I,
    )
    body = re.sub(r'<ol[^>]+class="[^"]*references[^"]*".*?</ol>', " ", body, flags=re.S | re.I)
    body = re.split(r'<h2[^>]*>\s*(?:<span[^>]*>)?\s*(?:References|Notes|External links|Further reading|See also)', body, maxsplit=1, flags=re.I)[0]
    body = re.sub(r"</p>|<br\s*/?>|</h\d>|</li>", "\n", body)
    text = html.unescape(_TAG.sub("", body))
    text = re.sub(r"\[\d+\]|\[edit\]|\[change \| change source\]", "", text)
    text = _WS.sub(" ", text)
    return "\n".join(l.strip() for l in text.splitlines() if l.strip())


class GrokipediaClient:
    def __init__(self, fetcher: PoliteFetcher | None = None, cache_dir: Path | None = None, rate=1.0):
        self.fetcher = fetcher or PoliteFetcher(ALLOW_HOSTS, rate=rate)
        self.cache_dir = Path(cache_dir) if cache_dir else None
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_path(self, kind: str, key: str) -> Path | None:
        if not self.cache_dir:
            return None
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", key)[:180]
        d = self.cache_dir / kind
        d.mkdir(parents=True, exist_ok=True)
        return d / safe

    def fetch_sitemap_index(self) -> list[str]:
        xml = self.fetcher.get_text(SITEMAP_INDEX, accept="application/xml,text/xml")
        if not xml:
            return []
        return [u for u in parse_sitemap_locs(xml) if "/sitemap/sitemap-" in u]

    def fetch_sitemap_titles(self, sitemap_url: str) -> list[str]:
        cache = self._cache_path("sitemaps", Path(urllib.parse.urlparse(sitemap_url).path).name)
        xml = None
        if cache and cache.exists():
            xml = cache.read_text(encoding="utf-8", errors="replace")
        if xml is None:
            xml = self.fetcher.get_text(sitemap_url, accept="application/xml,text/xml")
            if xml and cache:
                cache.write_text(xml, encoding="utf-8")
        return titles_from_sitemap_xml(xml or "")

    def build_title_index(self, max_sitemaps=None, seed_titles=None) -> list[str]:
        titles = []
        seen = set()
        for t in seed_titles or []:
            key = normalize_title(t)
            if key and key not in seen:
                seen.add(key)
                titles.append(t)
        maps = self.fetch_sitemap_index()
        if max_sitemaps is not None:
            maps = maps[: max(0, int(max_sitemaps))]
        for url in maps:
            for t in self.fetch_sitemap_titles(url):
                key = normalize_title(t)
                if key not in seen:
                    seen.add(key)
                    titles.append(t)
        return titles

    def search_titles(self, query: str, limit=5) -> list[str]:
        page = self.fetcher.get_text(search_url(query))
        titles = parse_search_titles(page or "")
        return rank_titles(query, titles, limit=limit) or titles[:limit]

    def fetch_page(self, title: str) -> dict | None:
        cache = self._cache_path("pages", normalize_title(title).replace(" ", "_") + ".txt")
        url = page_url(title)
        if cache and cache.exists():
            text = cache.read_text(encoding="utf-8", errors="replace")
            if len(text) >= 40:
                return {"title": title, "text": text, "url": url, "source": "encyclopedia"}
        html_page = self.fetcher.get_text(url)
        if not html_page:
            return None
        text = html_to_text(html_page)
        if len(text) < 40:
            return None
        if cache:
            cache.write_text(text, encoding="utf-8")
        return {"title": title, "text": text, "url": url, "source": "encyclopedia"}


def save_titles(path: Path, titles) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(titles) + ("\n" if titles else ""), encoding="utf-8")
    meta = path.with_suffix(".json")
    meta.write_text(json.dumps({"count": len(titles), "source": "grokipedia-sitemap"}, indent=1), encoding="utf-8")


def load_titles(path: Path) -> list[str]:
    path = Path(path)
    txt = path if path.suffix == ".txt" else path.with_suffix(".txt")
    js = path if path.suffix == ".json" else path.with_suffix(".json")
    if txt.exists():
        return [ln.strip() for ln in txt.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if js.exists():
        data = json.loads(js.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("titles"), list):
            return data["titles"]
    return []
