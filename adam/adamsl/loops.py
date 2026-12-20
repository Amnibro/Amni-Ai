"""Autonomous learning loops for ground-up Adam.

curiosity loop    : pick topics where the model is weakest (high loss on saved text) or where
                    sphere cells are sparse; scour the public web for them.
persistence loop  : keep a queue of open questions; retry failures with a different source or
                    phrasing; drop only after max_attempts; never repeat a finished topic soon.
springboard loop  : combine two lessons from neighbouring but distinct sphere regions into a new
                    question ("how does A relate to B"), scour it, and store the answer as a
                    relation lesson; hypotheses the sources do not support are kept as hypotheses.
self-optimization : fold verified lessons into the training set, continue training the model on
                    its own saved data, keep the new weights only if held-out loss does not get worse.
"""
import json, random, re, time
from pathlib import Path
import numpy as np
import torch

from .model import lm_loss_on_tokens
from .sphere import cube_cell

STOP = set("""a an the of and or to in on at by for with from as is are was were be been being it its this that these those
which who whom whose what when where why how not no nor but if then than so such into over under about between also
can could may might must shall should will would do does did done has have had having he she they them their his her
we our you your i me my one two first other more most some any all each every there here very much many used use
using often usually known called name named form forms type types kind part parts example examples also called""".split())


def keywords(text, n=6):
    ws = re.findall(r"[A-Za-z][A-Za-z\-]{3,}", text.lower())
    freq = {}
    for w in ws:
        if w in STOP:
            continue
        freq[w] = freq.get(w, 0) + 1
    return [w for w, _ in sorted(freq.items(), key=lambda kv: -kv[1])[:n]]


def sentences(text):
    text = re.sub(r"\s+", " ", text)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if 40 <= len(s.strip()) <= 400]


class Learner:
    def __init__(self, run_dir, model, tok, sphere, scourer, heldout_tokens, cfg):
        self.run = Path(run_dir)
        self.model, self.tok, self.sphere, self.scourer = model, tok, sphere, scourer
        self.heldout = heldout_tokens
        self.cfg = cfg
        self.rng = random.Random(cfg.get("seed", 17))
        self.queue_path = self.run / "open_questions.json"
        self.lessons_path = self.run / "lessons_corpus.txt"
        self.metrics_path = self.run / "metrics.jsonl"
        self.events_path = self.run / "events.jsonl"
        self.queue = json.loads(self.queue_path.read_text()) if self.queue_path.exists() else []
        self.done = {}
        st = self.run / "state.json"
        if st.exists():
            self.done = json.loads(st.read_text()).get("done", {})
        self.cycle = 0

    # ---------- helpers ----------
    def event(self, **rec):
        rec["t"] = time.time(); rec["cycle"] = self.cycle
        with open(self.events_path, "a") as f:
            f.write(json.dumps(rec) + "\n")

    def embed(self, text):
        ids = self.tok.encode(text)[: self.model.cfg["ctx"]] or [self.tok.eos]
        self.model.eval()
        return self.model.embed(torch.tensor([ids]))[0].numpy()

    def text_loss(self, text):
        ids = self.tok.encode(text)[: self.model.cfg["ctx"] + 1]
        if len(ids) < 8:
            return 0.0
        x = torch.tensor([ids[:-1]]); y = torch.tensor([ids[1:]])
        self.model.eval()
        with torch.no_grad():
            _, l = self.model(x, y)
        return float(l)

    def enqueue(self, topic, origin, priority):
        topic = topic.strip().lower()
        if not topic or len(topic) < 3:
            return False
        if topic in self.done and time.time() - self.done[topic] < self.cfg.get("redo_after_sec", 7 * 86400):
            return False
        if any(q["topic"] == topic for q in self.queue):
            return False
        self.queue.append({"topic": topic, "origin": origin, "priority": float(priority), "attempts": 0, "added": time.time()})
        return True

    # ---------- loops ----------
    def curiosity(self, n):
        added = []
        seeds = self.sphere.sparse_lessons(rng=np.random.default_rng(self.rng.randrange(1 << 30)))
        scored = []
        for l in seeds:
            scored.append((self.text_loss(l["text"]), l))
        scored.sort(key=lambda t: -t[0])
        for loss, l in scored:
            for kw in keywords(l["topic"] + " " + l["text"], 3):
                if self.enqueue(kw, "curiosity", loss):
                    added.append(kw)
                    break
            if len(added) >= n:
                break
        if len(added) < n and self.lessons_path.exists():
            pass
        self.event(loop="curiosity", added=added)
        return added

    def springboard(self, n):
        added = []
        L = self.sphere.lessons
        if len(L) < 4:
            return added
        tries = 0
        while len(added) < n and tries < 50:
            tries += 1
            a = self.rng.choice(L)
            xyz = np.array([l["xyz"] for l in L])
            sims = xyz @ np.array(a["xyz"])
            # neighbour but distinct: similarity between 0.3 and 0.9
            idx = [i for i in range(len(L)) if 0.3 <= sims[i] <= 0.9 and L[i]["topic"] != a["topic"]]
            if not idx:
                continue
            b = L[self.rng.choice(idx)]
            ka = keywords(a["topic"], 1) or [a["topic"]]
            kb = keywords(b["topic"], 1) or [b["topic"]]
            if ka[0] == kb[0]:
                continue
            q = f"{ka[0]} {kb[0]}"
            if self.enqueue(q, "springboard", 0.5 * (sims[L.index(b)] + 1)):
                added.append({"question": f"How does {ka[0]} relate to {kb[0]}?", "query": q})
        self.event(loop="springboard", added=added)
        return added

    def _work_question(self, q):
        q["attempts"] += 1
        docs = self.scourer.scour(q["topic"], want_papers=q["attempts"] >= 2)
        new = self.learn_from_docs(q, docs)
        if new > 0:
            self.done[q["topic"]] = time.time()
            return None, {"topic": q["topic"], "origin": q["origin"], "attempts": q["attempts"], "lessons": new, "status": "learned"}
        if q["attempts"] >= self.cfg.get("max_attempts", 3):
            self.done[q["topic"]] = time.time()
            self.sphere.add(f"Could not find reliable public sources for: {q['topic']}", self.embed(q["topic"]),
                            "failure", "self", q["topic"], {"attempts": q["attempts"]})
            return None, {"topic": q["topic"], "origin": q["origin"], "attempts": q["attempts"], "lessons": 0, "status": "gave-up"}
        q["priority"] *= 0.8
        return q, {"topic": q["topic"], "origin": q["origin"], "attempts": q["attempts"], "lessons": 0, "status": "retry-later"}

    def persistence(self, budget, springboard_budget=None):
        """Work the queue with a reserved springboard budget so curiosity cannot starve relation questions."""
        results = []
        if springboard_budget is None:
            springboard_budget = int(self.cfg.get("springboard_per_cycle", 0) or 0)
        springboard_budget = max(0, min(int(springboard_budget), int(budget)))
        spring = [q for q in self.queue if q.get("origin") == "springboard"]
        other = [q for q in self.queue if q.get("origin") != "springboard"]
        spring.sort(key=lambda q: (-q["priority"], q["attempts"]))
        other.sort(key=lambda q: (-q["priority"], q["attempts"]))
        keep = []
        worked_sb = 0
        for q in spring:
            if worked_sb >= springboard_budget:
                keep.append(q)
                continue
            worked_sb += 1
            kept, rec = self._work_question(q)
            results.append(rec)
            if kept:
                keep.append(kept)
        remain = max(0, int(budget) - worked_sb)
        worked_other = 0
        leftover_other = []
        for q in other:
            if worked_other >= remain:
                leftover_other.append(q)
                continue
            worked_other += 1
            kept, rec = self._work_question(q)
            results.append(rec)
            if kept:
                keep.append(kept)
        # unused springboard slots can be filled by remaining curiosity/other questions
        spare = remain - worked_other
        for q in leftover_other:
            if spare <= 0:
                keep.append(q)
                continue
            spare -= 1
            kept, rec = self._work_question(q)
            results.append(rec)
            if kept:
                keep.append(kept)
        self.queue = keep
        self.event(loop="persistence", results=results, springboard_budget=springboard_budget, worked_springboard=worked_sb)
        return results

    def learn_from_docs(self, q, docs, max_lessons=6):
        new = 0
        existing = {l["text"] for l in self.sphere.lessons}
        for d in docs:
            sents = sentences(d["text"])
            if not sents:
                continue
            # prefer the sentences the model finds most surprising: they carry new information
            scored = sorted(((self.text_loss(s), s) for s in sents[:40]), key=lambda t: -t[0])
            for loss, s in scored[:max_lessons]:
                if s in existing:
                    continue
                kind = "definition" if sents.index(s) == 0 else ("relation" if q["origin"] == "springboard" else "fact")
                if q["origin"] == "springboard":
                    parts = q["topic"].split()
                    if len(parts) == 2 and not all(p in s.lower() for p in parts):
                        kind = "hypothesis"
                self.sphere.add(s, self.embed(s), kind, d.get("source", "web"), q["topic"],
                                {"url": d.get("url", ""), "title": d.get("title", ""), "surprise": round(loss, 4), "origin": q["origin"]})
                with open(self.lessons_path, "a") as f:
                    f.write(s + "\n")
                existing.add(s)
                new += 1
        return new

    def seed_memory(self, texts, source, limit):
        n = 0
        for t in texts[:limit]:
            first = sentences(t)
            if not first:
                continue
            s = first[0]
            topic = t.split(" (")[0].split(".")[0][:60]
            self.sphere.add(s, self.embed(s), "definition" if source == "dictionary" else "fact", source, topic)
            n += 1
        return n

    # ---------- self-optimization ----------
    def self_optimize(self, steps=None, lr=None, batch=16):
        if not self.lessons_path.exists():
            return None
        lesson_text = self.lessons_path.read_text()
        if len(lesson_text) < 500:
            return None
        steps = int(steps if steps is not None else self.cfg.get("optimize_steps", 40))
        lr = float(lr if lr is not None else self.cfg.get("optimize_lr", 3e-5))
        base = (self.run.parent.parent / "data" / "corpus" / "train.txt")
        boot = base.read_text(encoding="utf-8") if base.exists() else ""
        # mix: bootstrap replay stays dominant so English does not drift; lessons appear once or twice
        replay = boot[: self.cfg.get("replay_chars", 4_000_000)]
        lessons = (lesson_text + "\n") * int(self.cfg.get("lesson_repeat", 1))
        mix = replay + "\n" + lessons
        toks = self.tok.encode(mix)
        ctx = self.model.cfg["ctx"]
        if len(toks) < ctx + 2:
            return None
        before = lm_loss_on_tokens(self.model, self.heldout, ctx)
        snapshot = {k: v.clone() for k, v in self.model.state_dict().items()}
        opt = torch.optim.AdamW(self.model.parameters(), lr=lr, weight_decay=0.01)
        data = torch.tensor(toks)
        g = torch.Generator().manual_seed(self.rng.randrange(1 << 30))
        self.model.train()
        for step in range(steps):
            ix = torch.randint(0, len(data) - ctx - 1, (batch,), generator=g)
            x = torch.stack([data[i:i + ctx] for i in ix])
            y = torch.stack([data[i + 1:i + ctx + 1] for i in ix])
            _, loss = self.model(x, y)
            opt.zero_grad(); loss.backward()
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
            opt.step()
        after = lm_loss_on_tokens(self.model, self.heldout, ctx)
        kept = after <= before + float(self.cfg.get("regress_tol", 0.0))
        if not kept:
            self.model.load_state_dict(snapshot)
        rec = {"loop": "self-optimize", "steps": steps, "lr": lr, "heldout_before": round(before, 4), "heldout_after": round(after, 4), "kept": kept}
        self.event(**rec)
        return rec

    def metrics(self, extra=None):
        ctx = self.model.cfg["ctx"]
        c = self.sphere.cell_counts()
        m = {
            "t": time.time(), "cycle": self.cycle,
            "heldout_loss": round(lm_loss_on_tokens(self.model, self.heldout, ctx), 4),
            "lessons": len(self.sphere.lessons),
            "sphere_cells_occupied": int((c > 0).sum()), "sphere_cells_total": int(len(c)),
            "open_questions": len(self.queue), "finished_topics": len(self.done),
            "web_requests": self.scourer.requests,
            "lesson_kinds": {k: sum(1 for l in self.sphere.lessons if l["kind"] == k) for k in sorted({l["kind"] for l in self.sphere.lessons})},
        }
        if self.lessons_path.exists():
            lt = self.lessons_path.read_text()
            m["mean_surprise_on_lessons"] = round(self.text_loss(lt[-4000:]), 4)
        m.update(extra or {})
        with open(self.metrics_path, "a") as f:
            f.write(json.dumps(m) + "\n")
        return m

    def save_state(self):
        self.queue_path.write_text(json.dumps(self.queue, indent=1))
        (self.run / "state.json").write_text(json.dumps({"done": self.done, "cycle": self.cycle}))
        self.sphere.save()
