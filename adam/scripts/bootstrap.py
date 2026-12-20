#!/usr/bin/env python3
"""Bootstrap: Grokipedia/WordNet corpus -> BPE tokenizer -> tiny LM from scratch -> sphere memory seed."""
import argparse, json, sys, time
from pathlib import Path
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from adamsl import corpus
from adamsl.tokenizer import BPE
from adamsl.model import TinyLM, lm_loss_on_tokens, save
from adamsl.sphere import SphereRecall


def encode_to_array(tok, path, out):
    """Stream a text file through the tokenizer in chunks; keep memory flat."""
    import numpy as np
    parts = []
    buf = []
    size = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            buf.append(line); size += len(line)
            if size >= 4_000_000:
                parts.append(np.asarray(tok.encode("".join(buf)), dtype=np.uint16)); buf, size = [], 0
    if buf:
        parts.append(np.asarray(tok.encode("".join(buf)), dtype=np.uint16))
    arr = np.concatenate(parts)
    np.save(out, arr)
    return torch.from_numpy(arr.astype(np.int64))


def batches(data, ctx, bs, g):
    ix = torch.randint(0, len(data) - ctx - 1, (bs,), generator=g)
    x = torch.stack([data[i:i + ctx] for i in ix])
    y = torch.stack([data[i + 1:i + ctx + 1] for i in ix])
    return x, y


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "config.json"))
    ap.add_argument("--run", default="v0")
    ap.add_argument("--steps", type=int, default=None)
    ap.add_argument("--skip-corpus", action="store_true")
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text())
    run = ROOT / "runs" / a.run
    run.mkdir(parents=True, exist_ok=True)
    log = open(run / "bootstrap.log", "a")

    def say(*x):
        s = " ".join(str(v) for v in x)
        print(s, flush=True); log.write(s + "\n"); log.flush()

    t0 = time.time()
    if not a.skip_corpus or not (ROOT / "data/corpus/train.txt").exists():
        st = corpus.build(cfg["corpus"])
        say("corpus", json.dumps(st))
    train_txt = (ROOT / "data/corpus/train.txt").read_text(encoding="utf-8")
    held_txt = (ROOT / "data/corpus/heldout.txt").read_text(encoding="utf-8")

    tokp = ROOT / "data/corpus/tokenizer.json"
    if tokp.exists() and a.skip_corpus:
        tok = BPE.load(tokp)
    else:
        tok = BPE(cfg["tokenizer"]["vocab_size"])
        tok.train(train_txt, cfg["tokenizer"].get("max_chars", 20_000_000))
        tok.save(tokp)
    say("tokenizer vocab", tok.size)

    cache = ROOT / "data/corpus"
    if (cache / "train_tokens.npy").exists() and a.skip_corpus:
        import numpy as np
        train_tok = torch.from_numpy(np.load(cache / "train_tokens.npy").astype(np.int64))
        held_tok = np.load(cache / "held_tokens.npy").astype(np.int64).tolist()
    else:
        train_tok = encode_to_array(tok, ROOT / "data/corpus/train.txt", cache / "train_tokens.npy")
        held_tok = encode_to_array(tok, ROOT / "data/corpus/heldout.txt", cache / "held_tokens.npy")
    say("tokens train", len(train_tok), "heldout", len(held_tok))

    mc = cfg["model"]
    torch.manual_seed(cfg.get("seed", 17))
    model = TinyLM(tok.size, mc["d"], mc["layers"], mc["heads"], mc["ctx"], mc["drop"])
    say("model params", model.n_params(), json.dumps(model.cfg))

    tc = cfg["train"]
    steps = a.steps or tc["steps"]
    opt = torch.optim.AdamW(model.parameters(), lr=tc["lr"], weight_decay=0.1, betas=(0.9, 0.95))
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=tc["lr"], total_steps=steps, pct_start=0.05)
    g = torch.Generator().manual_seed(cfg.get("seed", 17))
    hist = []
    model.train()
    for step in range(1, steps + 1):
        x, y = batches(train_tok, mc["ctx"], tc["batch"], g)
        _, loss = model(x, y)
        opt.zero_grad(); loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step(); sched.step()
        if step % tc["eval_every"] == 0 or step == steps:
            hl = lm_loss_on_tokens(model, held_tok, mc["ctx"])
            hist.append({"step": step, "train_loss": round(loss.item(), 4), "heldout_loss": round(hl, 4), "sec": round(time.time() - t0, 1)})
            say("step", step, "train", round(loss.item(), 4), "heldout", round(hl, 4), "elapsed_s", round(time.time() - t0, 1))
            model.train()
    (run / "bootstrap_history.json").write_text(json.dumps(hist, indent=1))
    save(model, run / "model.pt", {"step": steps})
    tok.save(run / "tokenizer.json")

    # seed sphere memory with dictionary + encyclopedia lead sentences
    sphere = SphereRecall(run / "sphere_lessons.jsonl", mc["d"])
    model.eval()
    def emb(text):
        ids = tok.encode(text)[: mc["ctx"]] or [tok.eos]
        with torch.no_grad():
            return model.embed(torch.tensor([ids]))[0].numpy()
    from adamsl.loops import sentences
    nd = ne = 0
    for line in train_txt.split("\n\n"):
        if nd >= cfg["sphere"]["seed_dictionary"]:
            break
        if ") : " in line or ("(" in line[:40] and "):" in line[:60]):
            s = sentences(line) or [line[:300]]
            sphere.add(s[0], emb(s[0]), "definition", "dictionary", line.split(" (")[0][:60]); nd += 1
    for line in train_txt.split("\n\n"):
        if ne >= cfg["sphere"]["seed_encyclopedia"]:
            break
        if "(" in line[:40] and "):" in line[:60]:
            continue
        s = sentences(line)
        if s:
            sphere.add(s[0], emb(s[0]), "fact", "encyclopedia", line.split(".")[0][:60]); ne += 1
    sphere.save()
    say("sphere seeded", nd, "dictionary +", ne, "encyclopedia; cells occupied", int((sphere.cell_counts() > 0).sum()))

    # sample generations (greedy-ish) to eyeball English
    samples = []
    for prompt in ["water (noun):", "The Sun is", "A bird"]:
        ids = torch.tensor([tok.encode(prompt)])
        out = model.generate(ids, 40, 0.7, tok.eos)[0].tolist()
        samples.append(tok.decode(out))
    (run / "samples_bootstrap.json").write_text(json.dumps(samples, indent=1))
    for s in samples:
        say("sample:", repr(s))
    say("bootstrap done in", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
