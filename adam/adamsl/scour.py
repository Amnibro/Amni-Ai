"""Web scourer: clean, safe ingest from the public web.

Rules: public reference sources only (allow-list), robots.txt respected, 1 request/second per
domain, descriptive User-Agent, size caps, no logins, no paywalled or private content.

Grokipedia:
- robots.txt disallows /api/, so topic lookup uses a local sitemap title index and, if needed,
  the robots-allowed HTML search page https://grokipedia.com/search?q=...
- article text is read from robots-allowed https://grokipedia.com/page/<Title> pages.

Wiktionary remains the live English dictionary source (robots-allowed /wiki/<word> pages).
WordNet is used offline for the bootstrap dictionary. Anthony's local directories are loaded
by corpus.read_anthony_dirs, not by this scourer.
"""
import json
import urllib.parse
from pathlib import Path

from .fetch import PoliteFetcher
from .grokipedia import (
    ALLOW_HOSTS,
    GrokipediaClient,
    html_to_text,
    load_titles,
    page_url,
    rank_titles,
    wiki_html_to_text,
)

ROOT = Path(__file__).resolve().parents[1]
ALLOW = set(ALLOW_HOSTS)


class Scourer:
    def __init__(self, rate=1.0, timeout=15, max_chars=6000, log_path=None, fetcher=None, titles=None):
        self.rate, self.timeout, self.max_chars = rate, timeout, max_chars
        self.fetcher = fetcher or PoliteFetcher(ALLOW, rate=rate, timeout=timeout, log_path=log_path)
        self.log_path = log_path
        self.titles = titles
        self._title_lc = None
        self.grok = GrokipediaClient(fetcher=self.fetcher, cache_dir=ROOT / "data" / "raw" / "grokipedia", rate=rate)

    @property
    def requests(self):
        return self.fetcher.requests

    def _log(self, rec):
        if self.log_path:
            rec = dict(rec)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")

    def _get(self, url):
        return self.fetcher.get_text(url)

    def _load_titles(self):
        if self.titles is None:
            self.titles = load_titles(ROOT / "data" / "corpus" / "grokipedia_titles.txt")
        if self._title_lc is None:
            self._title_lc = [t.lower() for t in self.titles]

    def lookup(self, topic, limit=2):
        """Rank titles for a topic: exact match first, then all query words, then partial matches."""
        self._load_titles()
        ranked = rank_titles(topic, self.titles, limit=limit)
        if ranked:
            return ranked
        live = self.grok.search_titles(topic, limit=limit)
        return live[:limit]

    @staticmethod
    def _wiktionary_english(text):
        """Keep the English section's definitions/glosses; drop etymology trees and translations."""
        lines = text.splitlines()
        out, in_en, skip = [], False, False
        for l in lines:
            if l == "English":
                in_en = True
                continue
            if in_en and l in ("Etymology", "Etymology 1"):
                skip = True
                continue
            if in_en and l in ("Noun", "Verb", "Adjective", "Adverb", "Proper noun", "Pronoun", "Preposition", "Conjunction", "Interjection"):
                skip = False
                continue
            if in_en and l in ("Translations", "See also", "Further reading", "References", "Anagrams", "Derived terms", "Related terms"):
                skip = True
                continue
            if in_en and not skip and l not in ("English",):
                out.append(l)
        return chr(10).join(out)[:2000]

    @staticmethod
    def _html_to_text(page):
        return html_to_text(page)

    def grokipedia_page(self, title):
        doc = self.grok.fetch_page(title)
        if not doc:
            return None
        doc = dict(doc)
        doc["text"] = doc["text"][: self.max_chars]
        doc["source"] = "web"
        return doc

    def wiki_page(self, title, host="en.wiktionary.org"):
        url = f"https://{host}/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
        page = self._get(url)
        if not page:
            return None
        text = wiki_html_to_text(page)
        if len(text) < 40:
            return None
        return {"title": title, "text": text[: self.max_chars], "url": url, "source": "web"}

    def scour(self, topic, want_papers=False):
        """Find public reference text about a topic. Returns a list of documents."""
        docs = []
        titles = self.lookup(topic, limit=2)
        if not titles:
            guess = topic[:1].upper() + topic[1:] if topic else topic
            titles = [guess]
        for t in titles:
            d = self.grokipedia_page(t)
            if d and len(d["text"]) > 200:
                docs.append(d)
        if not docs or len(topic.split()) == 1:
            w = self.wiki_page(topic.lower(), "en.wiktionary.org")
            if w:
                w["text"] = self._wiktionary_english(w["text"])
                if len(w["text"]) > 40:
                    docs.append(w)
        self._log({"topic": topic, "lookup_titles": titles, "docs": len(docs), "page_url": page_url(titles[0]) if titles else ""})
        return docs
