import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adamsl.grokipedia import (
    html_to_text,
    page_url,
    parse_search_titles,
    parse_sitemap_locs,
    rank_titles,
    search_url,
    title_from_loc,
    titles_from_sitemap_xml,
    wiki_html_to_text,
)
from adamsl.fetch import PoliteFetcher
from adamsl.scour import Scourer

FIX = Path(__file__).resolve().parent / "fixtures"


def test_page_and_search_urls():
    assert page_url("Water") == "https://grokipedia.com/page/Water"
    assert page_url("Water cycle") == "https://grokipedia.com/page/Water_cycle"
    assert "search?q=water" in search_url("water")
    assert "/api/" not in page_url("Water")
    assert "/api/" not in search_url("water")


def test_sitemap_title_parse():
    xml = """
    <urlset>
      <url><loc>https://grokipedia.com/page/Water</loc></url>
      <url><loc>https://grokipedia.com/page/Water_cycle</loc></url>
      <url><loc>https://grokipedia.com/page/List_of_rivers</loc></url>
    </urlset>
    """
    assert parse_sitemap_locs(xml)[0].endswith("/page/Water")
    titles = titles_from_sitemap_xml(xml)
    assert "Water" in titles
    assert "Water cycle" in titles
    assert all(not t.lower().startswith("list of") for t in titles)
    assert title_from_loc("https://grokipedia.com/page/J._Robert_Oppenheimer") == "J. Robert Oppenheimer"


def test_exact_title_ranks_above_partial():
    titles = ["Water cycle", "Water", "Water polo", "Hydrologic cycle", "Watercolor painting"]
    ranked = rank_titles("water", titles, limit=3)
    assert ranked[0] == "Water"
    ranked2 = rank_titles("water cycle", titles, limit=3)
    assert ranked2[0] == "Water cycle"


def test_search_html_titles_and_rank():
    html = (FIX / "grokipedia_search.html").read_text(encoding="utf-8")
    titles = parse_search_titles(html)
    assert "Water cycle" in titles
    assert "Grokipedia" not in titles
    ranked = rank_titles("water cycle", titles, limit=2)
    assert ranked[0] == "Water cycle"


def test_grokipedia_html_strips_nav_footer_references():
    html = (FIX / "grokipedia_water.html").read_text(encoding="utf-8")
    text = html_to_text(html)
    assert "inorganic compound" in text
    assert "melting point" in text
    for banned in (
        "Fact-checked by Grok",
        "Most read",
        "Suggest an article",
        "PubChem Water",
        "CRC Handbook",
        "Home Search Live",
        "[1]",
        "[2]",
        "Listen",
    ):
        assert banned not in text, banned
    assert "References" not in text


def test_wiktionary_html_strips_nav_and_references():
    html = (FIX / "wiktionary_water.html").read_text(encoding="utf-8")
    text = wiki_html_to_text(html)
    assert "chemical compound" in text.lower() or "hydrogen and oxygen" in text.lower()
    assert "Navigation menu" not in text
    assert "Privacy policy" not in text
    assert "Some citation" not in text
    assert "Dictionary templates" not in text


def test_lookup_uses_local_titles_and_ranks_exact():
    sc = Scourer(titles=["Water cycle", "Water", "Water polo"], fetcher=PoliteFetcher({"grokipedia.com"}))
    assert sc.lookup("water", limit=2)[0] == "Water"
    assert sc.lookup("water cycle", limit=1) == ["Water cycle"]


def test_api_paths_are_not_allowlisted_for_fetch_logic():
    fetcher = PoliteFetcher({"grokipedia.com"}, rate=0)
    # robots parser is consulted live only when get() is called; URL construction stays off /api/.
    assert fetcher.allow == {"grokipedia.com"}


def test_missing_robots_txt_is_treated_as_allow(monkeypatch):
    import urllib.error
    import urllib.request

    def boom(*_a, **_k):
        raise urllib.error.HTTPError("https://example.test/robots.txt", 404, "missing", hdrs=None, fp=None)

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    fetcher = PoliteFetcher({"example.test"}, rate=0)
    assert fetcher.robots_ok("https://example.test/dict.tar.gz")
