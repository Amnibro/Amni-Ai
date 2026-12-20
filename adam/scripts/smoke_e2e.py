#!/usr/bin/env python3
"""Fast end-to-end smoke: live Grokipedia fetch/parse, tiny bootstrap, one loop cycle."""
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adamsl.corpus import PROC, RAW, build, ensure_wordnet
from adamsl.fetch import PoliteFetcher
from adamsl.grokipedia import GrokipediaClient, html_to_text, page_url
from adamsl.loops import Learner
from adamsl.model import TinyLM, lm_loss_on_tokens, save
from adamsl.scour import Scourer
from adamsl.sphere import SphereRecall
from adamsl.tokenizer import BPE


def main():
    t0 = time.time()
    report = {"ok": False}
    fetcher = PoliteFetcher({"grokipedia.com", "assets.grokipedia.com", "en.wiktionary.org"}, rate=1.0)
    assert fetcher.robots_ok("https://grokipedia.com/page/Water")
    assert not fetcher.robots_ok("https://grokipedia.com/api/full-text-search")
    client = GrokipediaClient(fetcher=fetcher, cache_dir=RAW / "grokipedia")
    water = client.fetch_page("Water")
    assert water and len(water["text"]) > 400, "live Grokipedia Water page failed"
    parsed = html_to_text(fetcher.get_text(page_url("Earth")) or "")
    assert len(parsed) > 400, "live Grokipedia Earth parse failed"
    assert "Fact-checked by Grok" not in parsed
    report["live_water_chars"] = len(water["text"])
    report["live_earth_chars"] = len(parsed)

    assert ensure_wordnet(), "WordNet dictionary download failed"
    cfg = {
        "max_articles": 6,
        "max_sitemaps": 1,
        "anthony_dirs": [],
        "rate_limit_sec": 1,
        "seed_titles": ["Water", "Earth", "Sun", "Photosynthesis", "Bird", "Tree"],
    }
    stats = build(cfg)
    report["corpus"] = stats
    assert stats["encyclopedia_articles"] >= 3, stats
    assert stats["dictionary_entries"] > 1000, stats
    train_txt = (PROC / "train.txt").read_text(encoding="utf-8")
    held_txt = (PROC / "heldout.txt").read_text(encoding="utf-8") or train_txt[:2000]
    tok = BPE(512)
    tok.train(train_txt, max_chars=200_000)
    PROC.mkdir(parents=True, exist_ok=True)
    tok.save(PROC / "tokenizer.json")
    train_ids = tok.encode(train_txt)
    held_ids = tok.encode(held_txt)
    np.save(PROC / "train_tokens.npy", np.asarray(train_ids, dtype=np.uint16))
    np.save(PROC / "held_tokens.npy", np.asarray(held_ids, dtype=np.uint16))

    run = ROOT / "runs" / "smoke"
    run.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(17)
    model = TinyLM(tok.size, d=64, layers=2, heads=4, ctx=64, drop=0.0)
    opt = torch.optim.AdamW(model.parameters(), lr=6e-4)
    data = torch.tensor(train_ids)
    ctx = 64
    model.train()
    for _ in range(12):
        ix = torch.randint(0, max(1, len(data) - ctx - 1), (8,))
        x = torch.stack([data[i:i + ctx] for i in ix])
        y = torch.stack([data[i + 1:i + ctx + 1] for i in ix])
        _, loss = model(x, y)
        opt.zero_grad(); loss.backward(); opt.step()
    held_loss = lm_loss_on_tokens(model, held_ids, ctx)
    save(model, run / "model.pt", {"smoke": True})
    tok.save(run / "tokenizer.json")
    sphere = SphereRecall(run / "sphere_lessons.jsonl", 64)
    model.eval()

    def emb(text):
        ids = tok.encode(text)[:ctx] or [tok.eos]
        with torch.no_grad():
            return model.embed(torch.tensor([ids]))[0].numpy()

    sphere.add(water["text"].split("\n")[0][:300], emb(water["text"][:300]), "fact", "encyclopedia", "Water")
    sphere.save()

    scourer = Scourer(rate=1.0, log_path=run / "web_log.jsonl", titles=["Water", "Earth", "Sun", "Photosynthesis"])
    lookup = scourer.lookup("water", limit=2)
    assert lookup and lookup[0] == "Water", lookup
    docs = scourer.scour("photosynthesis")
    assert docs, "scourer returned no docs for photosynthesis"
    report["scour_docs"] = [{"title": d["title"], "chars": len(d["text"]), "url": d["url"]} for d in docs]

    lc = {
        "seed": 17,
        "max_attempts": 2,
        "springboard_per_cycle": 1,
        "optimize_steps": 6,
        "optimize_lr": 3e-5,
        "lesson_repeat": 1,
        "replay_chars": 200000,
        "regress_tol": 0.0,
    }
    learner = Learner(run, model, tok, sphere, scourer, held_ids, lc)
    learner.enqueue("curiosity leftover topic", "curiosity", 9.0)
    learner.enqueue("water earth", "springboard", 0.4)
    results = learner.persistence(budget=2, springboard_budget=1)
    report["persistence"] = results
    assert any(r["origin"] == "springboard" for r in results), results
    report["heldout_loss"] = round(float(held_loss), 4)
    report["seconds"] = round(time.time() - t0, 1)
    report["ok"] = True
    (run / "smoke_e2e.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
