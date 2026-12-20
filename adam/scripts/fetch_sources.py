#!/usr/bin/env python3
"""Download WordNet dictionary files and a bounded Grokipedia bootstrap cache."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from adamsl import corpus
from adamsl.fetch import PoliteFetcher
from adamsl.grokipedia import GrokipediaClient, save_titles


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "config.json"))
    ap.add_argument("--max-articles", type=int, default=None)
    ap.add_argument("--max-sitemaps", type=int, default=None)
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text())["corpus"]
    if a.max_articles is not None:
        cfg["max_articles"] = a.max_articles
    if a.max_sitemaps is not None:
        cfg["max_sitemaps"] = a.max_sitemaps
    ok = corpus.ensure_wordnet()
    print("wordnet", "ok" if ok else "missing")
    client = GrokipediaClient(
        fetcher=PoliteFetcher({"grokipedia.com", "assets.grokipedia.com"}, rate=cfg.get("rate_limit_sec", 1)),
        cache_dir=corpus.RAW / "grokipedia",
    )
    titles = client.build_title_index(max_sitemaps=cfg.get("max_sitemaps"), seed_titles=cfg.get("seed_titles"))
    save_titles(corpus.PROC / "grokipedia_titles.txt", titles)
    n = 0
    for title, body in corpus.iter_grokipedia(cfg, client=client):
        n += 1
        print("article", n, title, "chars", len(body), flush=True)
    print("fetched", n, "grokipedia articles")


if __name__ == "__main__":
    main()
