"""Live Grokipedia checks. Skipped automatically if the public site is unreachable."""
import sys
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adamsl.fetch import UA, PoliteFetcher
from adamsl.grokipedia import GrokipediaClient, html_to_text, page_url
from adamsl.scour import Scourer


def _reachable():
    try:
        req = urllib.request.Request("https://grokipedia.com/robots.txt", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=15) as r:
            body = r.read().decode("utf-8", "replace")
        return "Disallow: /api/" in body
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _reachable(), reason="live Grokipedia is unreachable from this VM")


def test_live_robots_disallow_api_and_allow_pages():
    fetcher = PoliteFetcher({"grokipedia.com", "assets.grokipedia.com"}, rate=1.0)
    assert fetcher.robots_ok("https://grokipedia.com/page/Water")
    assert fetcher.robots_ok("https://grokipedia.com/search?q=water")
    assert not fetcher.robots_ok("https://grokipedia.com/api/full-text-search?query=water")
    assert fetcher.robots_ok("https://assets.grokipedia.com/sitemap/sitemap-index.xml")


def test_live_fetch_and_parse_water():
    client = GrokipediaClient(
        fetcher=PoliteFetcher({"grokipedia.com", "assets.grokipedia.com"}, rate=1.0),
        cache_dir=None,
    )
    doc = client.fetch_page("Water")
    assert doc is not None
    assert doc["url"] == page_url("Water")
    text = doc["text"]
    assert len(text) > 400
    assert "Water" in text or "water" in text.lower()
    assert "Fact-checked by Grok" not in text
    assert "Suggest an article" not in text
    assert "Most read" not in text
    # references heading should have been cut
    assert "\nReferences\n" not in text


def test_live_search_ranks_exact_title():
    sc = Scourer(rate=1.0, titles=[])
    titles = sc.lookup("photosynthesis", limit=3)
    assert titles
    assert titles[0].lower() == "photosynthesis"


def test_live_html_parser_matches_fixture_rules():
    fetcher = PoliteFetcher({"grokipedia.com"}, rate=1.0)
    page = fetcher.get_text(page_url("Sun"))
    assert page
    text = html_to_text(page)
    assert len(text) > 400
    assert "Fact-checked by Grok" not in text
    assert "site-footer" not in text
