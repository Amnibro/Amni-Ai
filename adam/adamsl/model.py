"""Tiny decoder-only transformer trained from scratch (random init, no pretrained weights)."""
import math
import torch
import torch.nn as nn
import torch.nn.functional as F


class Block(nn.Module):
    def __init__(self, d, h, drop):
        super().__init__()
        self.ln1, self.ln2 = nn.LayerNorm(d), nn.LayerNorm(d)
        self.attn = nn.MultiheadAttention(d, h, dropout=drop, batch_first=True)
        self.mlp = nn.Sequential(nn.Linear(d, 4 * d), nn.GELU(), nn.Linear(4 * d, d), nn.Dropout(drop))

    def forward(self, x, mask):
        h = self.ln1(x)
        a, _ = self.attn(h, h, h, attn_mask=mask, need_weights=False)
        x = x + a
        return x + self.mlp(self.ln2(x))


class TinyLM(nn.Module):
    def __init__(self, vocab, d=256, layers=4, heads=4, ctx=256, drop=0.1):
        super().__init__()
        self.cfg = dict(vocab=vocab, d=d, layers=layers, heads=heads, ctx=ctx, drop=drop)
        self.tok = nn.Embedding(vocab, d)
        self.pos = nn.Embedding(ctx, d)
        self.blocks = nn.ModuleList([Block(d, heads, drop) for _ in range(layers)])
        self.ln = nn.LayerNorm(d)
        self.head = nn.Linear(d, vocab, bias=False)
        self.head.weight = self.tok.weight
        self.apply(self._init)

    @staticmethod
    def _init(m):
        if isinstance(m, (nn.Linear, nn.Embedding)):
            nn.init.normal_(m.weight, std=0.02)
            if isinstance(m, nn.Linear) and m.bias is not None:
                nn.init.zeros_(m.bias)

    def n_params(self):
        return sum(p.numel() for p in self.parameters())

    def hidden(self, idx):
        T = idx.size(1)
        x = self.tok(idx) + self.pos(torch.arange(T, device=idx.device))
        mask = torch.triu(torch.full((T, T), float("-inf"), device=idx.device), diagonal=1)
        for b in self.blocks:
            x = b(x, mask)
        return self.ln(x)

    def forward(self, idx, targets=None):
        logits = self.head(self.hidden(idx))
        loss = None
        if targets is not None:
            loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), targets.reshape(-1))
        return logits, loss

    @torch.no_grad()
    def embed(self, idx):
        """Mean last-layer hidden state, used to place text on the sphere."""
        return self.hidden(idx).mean(dim=1)

    @torch.no_grad()
    def generate(self, idx, n, temperature=0.8, eos=None):
        self.eval()
        for _ in range(n):
            logits, _ = self(idx[:, -self.cfg["ctx"]:])
            probs = F.softmax(logits[:, -1] / temperature, dim=-1)
            nxt = torch.multinomial(probs, 1)
            idx = torch.cat([idx, nxt], dim=1)
            if eos is not None and int(nxt[0, 0]) == eos:
                break
        return idx


def lm_loss_on_tokens(model, tokens, ctx, batch=16, max_windows=400, seed=0):
    model.eval()
    n = (len(tokens) - 1) // ctx
    if n == 0:
        return float("nan")
    starts = list(range(n))
    g = torch.Generator().manual_seed(seed)
    if n > max_windows:
        starts = [starts[i] for i in torch.randperm(n, generator=g)[:max_windows].tolist()]
    tot, cnt = 0.0, 0
    with torch.no_grad():
        for i in range(0, len(starts), batch):
            bs = starts[i:i + batch]
            x = torch.stack([torch.as_tensor(tokens[s * ctx:(s + 1) * ctx]).long() for s in bs])
            y = torch.stack([torch.as_tensor(tokens[s * ctx + 1:(s + 1) * ctx + 1]).long() for s in bs])
            _, l = model(x, y)
            tot += l.item() * len(bs); cnt += len(bs)
    return tot / cnt


def save(model, path, extra=None):
    torch.save({"cfg": model.cfg, "state": model.state_dict(), "extra": extra or {}}, path)


def load(path):
    ck = torch.load(path, map_location="cpu", weights_only=False)
    m = TinyLM(**ck["cfg"])
    m.load_state_dict(ck["state"])
    return m, ck.get("extra", {})
