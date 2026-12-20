#!/usr/bin/env python3
"""Build a local Grokipedia title index from the public sitemap.

Grokipedia robots.txt disallows /api/, so topic -> article lookup is done locally against
sitemap titles, with HTML /search?q= as a fallback. Article text is fetched from
robots-allowed https://grokipedia.com/page/<Title> pages.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from adamsl.corpus import PROC
from adamsl.fetch import PoliteFetcher
from adamsl.grokipedia import GrokipediaClient, save_titles


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "config.json"))
    ap.add_argument("--max-sitemaps", type=int, default=None, help="limit child sitemaps (default: config or all)")
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text())
    cc = cfg.get("corpus", {})
    max_sitemaps = a.max_sitemaps if a.max_sitemaps is not None else cc.get("max_sitemaps")
    client = GrokipediaClient(
        fetcher=PoliteFetcher({"grokipedia.com", "assets.grokipedia.com"}, rate=cc.get("rate_limit_sec", 1)),
        cache_dir=ROOT / "data" / "raw" / "grokipedia",
    )
    titles = client.build_title_index(max_sitemaps=max_sitemaps, seed_titles=cc.get("seed_titles"))
    out = PROC / "grokipedia_titles.txt"
    save_titles(out, titles)
    print("titles", len(titles), "sitemaps", max_sitemaps if max_sitemaps is not None else "all", "->", out)


if __name__ == "__main__":
    main()
