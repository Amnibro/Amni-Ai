"""Bootstrap corpus: WordNet dictionary + Grokipedia encyclopedia + Anthony's directories.

Ground-up idea: minimal top-down training. The bootstrap only teaches English spelling/grammar
from definitions and plain encyclopedia text. Everything after that is learned by the loops.

Grokipedia has no bulk dump, so encyclopedia articles are fetched politely from public
/page/<Title> HTML, with titles discovered from the robots-allowed sitemap.
"""
import hashlib
import json
import os
import re
from pathlib import Path

from .grokipedia import GrokipediaClient, load_titles, save_titles
from .fetch import PoliteFetcher

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "corpus"

TEXT_EXT = {".md", ".txt", ".rst", ".py", ".rs", ".amni", ".he", ".js", ".ts", ".toml", ".yaml", ".yml", ".json", ".csv", ".html"}
SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "target", "__pycache__", "dist", "build", ".cache"}
SECRET_NAME = re.compile(r"(\.env|secret|credential|token|password|passwd|private|id_rsa|\.pem$|\.key$)", re.I)
SECRET_BODY = re.compile(r"(-----BEGIN [A-Z ]*PRIVATE KEY-----|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{30,}|xox[baprs]-)")

WORDNET_URL = "https://wordnetcode.princeton.edu/wn3.1.dict.tar.gz"


def wordnet_entries():
    """Yield (lemma, pos, definition, examples) from WordNet data files."""
    pos_name = {"n": "noun", "v": "verb", "a": "adjective", "s": "adjective", "r": "adverb"}
    for pos in ("noun", "verb", "adj", "adv"):
        p = RAW / "wordnet" / f"data.{pos}"
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("  ") or "|" not in line:
                continue
            head, gloss = line.split("|", 1)
            parts = head.split()
            try:
                wcnt = int(parts[3], 16)
            except (ValueError, IndexError):
                continue
            lemmas = [parts[4 + 2 * i].replace("_", " ") for i in range(wcnt)]
            gloss = gloss.strip()
            quotes = re.findall(r'"([^"]+)"', gloss)
            definition = re.sub(r';?\s*"[^"]+"', "", gloss).strip(" ;")
            yield lemmas, pos_name.get(parts[2], parts[2]), definition, quotes


def build_dictionary():
    lines, words = [], set()
    for lemmas, pos, definition, quotes in wordnet_entries():
        if not definition:
            continue
        words.update(l.lower() for l in lemmas)
        s = f"{lemmas[0]} ({pos}): {definition}."
        if quotes:
            s += f' Example: "{quotes[0]}"'
        if len(lemmas) > 1:
            s += " Also called: " + ", ".join(lemmas[1:4]) + "."
        lines.append(s)
    return lines, words


def ensure_wordnet(fetcher=None):
    dest = RAW / "wordnet"
    needed = [dest / f"data.{p}" for p in ("noun", "verb", "adj", "adv")]
    if all(p.exists() for p in needed):
        return True
    dest.mkdir(parents=True, exist_ok=True)
    import tarfile
    import io

    client = fetcher or PoliteFetcher({"wordnetcode.princeton.edu"}, rate=1.0, max_bytes=20_000_000)
    blob = client.get(WORDNET_URL)
    if not blob:
        return False
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        for member in tar.getmembers():
            name = Path(member.name).name
            if name in {"data.noun", "data.verb", "data.adj", "data.adv"}:
                src = tar.extractfile(member)
                if src:
                    (dest / name).write_bytes(src.read())
    return all(p.exists() for p in needed)


def choose_bootstrap_titles(cfg, client: GrokipediaClient):
    seed = list(cfg.get("seed_titles") or [])
    max_articles = cfg.get("max_articles")
    titles_path = PROC / "grokipedia_titles.txt"
    indexed = load_titles(titles_path)
    if not indexed:
        indexed = client.build_title_index(max_sitemaps=cfg.get("max_sitemaps"), seed_titles=seed)
        save_titles(titles_path, indexed)
    chosen, seen = [], set()
    for t in seed + indexed:
        key = t.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        chosen.append(t)
        if max_articles and len(chosen) >= int(max_articles):
            break
    return chosen


def iter_grokipedia(cfg, client=None):
    """Yield (title, body) from cached or freshly fetched Grokipedia pages."""
    rate = cfg.get("rate_limit_sec", 1)
    client = client or GrokipediaClient(
        fetcher=PoliteFetcher({"grokipedia.com", "assets.grokipedia.com"}, rate=rate),
        cache_dir=RAW / "grokipedia",
        rate=rate,
    )
    titles = choose_bootstrap_titles(cfg, client)
    n = 0
    max_articles = cfg.get("max_articles")
    for title in titles:
        doc = client.fetch_page(title)
        if not doc:
            continue
        body = doc["text"]
        if len(body) < 200:
            continue
        yield title, body
        n += 1
        if max_articles and n >= int(max_articles):
            return


def read_anthony_dirs(dirs, max_file_bytes=400_000):
    docs, skipped = [], []
    for d in dirs:
        d = Path(os.path.expanduser(d))
        if not d.exists():
            skipped.append({"path": str(d), "reason": "missing"})
            continue
        for p in d.rglob("*"):
            if any(part in SKIP_DIRS for part in p.parts) or not p.is_file():
                continue
            if p.suffix.lower() not in TEXT_EXT:
                continue
            if SECRET_NAME.search(p.name):
                skipped.append({"path": str(p), "reason": "secret-like name"})
                continue
            try:
                if p.stat().st_size > max_file_bytes:
                    continue
                t = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if SECRET_BODY.search(t):
                skipped.append({"path": str(p), "reason": "secret-like content"})
                continue
            docs.append((str(p), t))
    return docs, skipped


def split_holdout(key: str, frac=0.05) -> bool:
    h = int(hashlib.sha1(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return h < frac


def build(cfg):
    PROC.mkdir(parents=True, exist_ok=True)
    stats = {}
    ensure_wordnet()
    dict_lines, words = build_dictionary()
    enc = list(iter_grokipedia(cfg))
    anthony, skipped = read_anthony_dirs(cfg.get("anthony_dirs", []))
    train, held = [], []
    for s in dict_lines:
        (held if split_holdout(s) else train).append(s)
    stats["dictionary_entries"] = len(dict_lines)
    stats["dictionary_words"] = len(words)
    n_enc_chars = 0
    for title, body in enc:
        n_enc_chars += len(body)
        doc = f"{title}. {body}"
        (held if split_holdout(title) else train).append(doc)
    stats["encyclopedia_source"] = "grokipedia"
    stats["encyclopedia_articles"] = len(enc)
    stats["encyclopedia_chars"] = n_enc_chars
    for path, t in anthony:
        (held if split_holdout(path) else train).append(t)
    stats["anthony_docs"] = len(anthony)
    stats["anthony_skipped"] = len(skipped)
    (PROC / "train.txt").write_text("\n\n".join(train), encoding="utf-8")
    (PROC / "heldout.txt").write_text("\n\n".join(held), encoding="utf-8")
    (PROC / "dictionary_words.json").write_text(json.dumps(sorted(words)), encoding="utf-8")
    (PROC / "anthony_skipped.json").write_text(json.dumps(skipped, indent=1), encoding="utf-8")
    stats["train_chars"] = (PROC / "train.txt").stat().st_size
    stats["heldout_chars"] = (PROC / "heldout.txt").stat().st_size
    (PROC / "stats.json").write_text(json.dumps(stats, indent=1))
    return stats
