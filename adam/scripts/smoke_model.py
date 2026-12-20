#!/usr/bin/env python3
"""Quick smoke checkpoint: short training on cached tokens, then seed sphere memory."""
import json, sys, time, shutil
from pathlib import Path
import numpy as np, torch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from adamsl.tokenizer import BPE
from adamsl.model import TinyLM, lm_loss_on_tokens, save
from adamsl.sphere import SphereRecall
from adamsl.loops import sentences

steps = int(sys.argv[1]) if len(sys.argv) > 1 else 100
run = ROOT / "runs" / "smoke"; run.mkdir(parents=True, exist_ok=True)
cfg = json.loads((ROOT / "config.json").read_text())
torch.set_num_threads(2)
tok = BPE.load(ROOT / "data/corpus/tokenizer.json"); tok.save(run / "tokenizer.json")
train = torch.from_numpy(np.load(ROOT / "data/corpus/train_tokens.npy").astype(np.int64))
held = np.load(ROOT / "data/corpus/held_tokens.npy").astype(np.int64)
mc = cfg["model"]
torch.manual_seed(17)
m = TinyLM(tok.size, mc["d"], mc["layers"], mc["heads"], mc["ctx"], mc["drop"])
print("params", m.n_params(), "heldout before", round(lm_loss_on_tokens(m, held, mc["ctx"]), 4), flush=True)
opt = torch.optim.AdamW(m.parameters(), lr=6e-4)
g = torch.Generator().manual_seed(17)
t0 = time.time()
ctx = mc["ctx"]
for s in range(1, steps + 1):
    ix = torch.randint(0, len(train) - ctx - 1, (16,), generator=g)
    x = torch.stack([train[i:i + ctx] for i in ix]); y = torch.stack([train[i + 1:i + ctx + 1] for i in ix])
    _, loss = m(x, y); opt.zero_grad(); loss.backward(); opt.step()
hl = lm_loss_on_tokens(m, held, ctx)
print("steps", steps, "train", round(loss.item(), 4), "heldout after", round(hl, 4), "sec", round(time.time() - t0, 1), flush=True)
save(m, run / "model.pt", {"step": steps, "smoke": True})
sp = SphereRecall(run / "sphere_lessons.jsonl", mc["d"])
m.eval()
def emb(t):
    ids = tok.encode(t)[:ctx] or [tok.eos]
    with torch.no_grad():
        return m.embed(torch.tensor([ids]))[0].numpy()
nd = ne = 0
with open(ROOT / "data/corpus/train.txt", encoding="utf-8") as f:
    text = f.read(3_000_000)
for line in text.split("\n\n"):
    is_dict = "(" in line[:40] and "):" in line[:60]
    ss = sentences(line)
    if not ss:
        continue
    if is_dict and nd < 300:
        sp.add(ss[0], emb(ss[0]), "definition", "dictionary", line.split(" (")[0][:60]); nd += 1
    elif not is_dict and ne < 300:
        sp.add(ss[0], emb(ss[0]), "fact", "encyclopedia", line.split(".")[0][:60]); ne += 1
    if nd >= 300 and ne >= 300:
        break
sp.save()
print("sphere seeded", nd, "dictionary +", ne, "encyclopedia; cells occupied", int((sp.cell_counts() > 0).sum()), "of", len(sp.cell_counts()), flush=True)
for p in ["water (noun):", "The Sun is"]:
    ids = torch.tensor([tok.encode(p)])
    print("sample:", repr(tok.decode(m.generate(ids, 30, 0.7, tok.eos)[0].tolist())), flush=True)
