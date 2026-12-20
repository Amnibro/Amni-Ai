"""Sphere recall for lessons learned, on S2 x T2.

Layout follows Anthony's sphere memory (Amni-Ai helium/amem/sphere.amni): each item is a unit
vector on S2, stored as xyz, and binned into cube-face cells. The torus T2 adds two context
phases, matching the S2 x T2 runtime in /workspace/sphere-runtime/DESIGN.md:
  phase a = lesson kind  (definition, fact, relation, hypothesis, failure)
  phase b = source class (dictionary, encyclopedia, anthony, web, self)
Recall = nearest lessons on the sphere, optionally filtered by context phase, plus lessons the
model rated as surprising when learned.
"""
import json, math, time
from pathlib import Path
import numpy as np

KINDS = ["definition", "fact", "relation", "hypothesis", "failure"]
SOURCES = ["dictionary", "encyclopedia", "anthony", "web", "self"]


def cube_cell(x, y, z, n=8):
    """Cube-face cell id, same construction as sphere.amni cell()."""
    ax, ay, az = abs(x), abs(y), abs(z)
    ci = lambda u: min(max(int(math.floor((u + 1.0) * n * 0.5)), 0), n - 1)
    if ax >= ay and ax >= az:
        face, u, v = (0 if x >= 0 else 1), y / ax, z / ax
    elif ay >= az:
        face, u, v = (2 if y >= 0 else 3), x / ay, z / ay
    else:
        face, u, v = (4 if z >= 0 else 5), x / az, y / az
    return face * n * n + ci(u) * n + ci(v)


class SphereRecall:
    def __init__(self, path, dim, n_cells=8, seed=17):
        self.path = Path(path)
        self.dim, self.n_cells = dim, n_cells
        rng = np.random.default_rng(seed)
        self.proj = rng.normal(size=(dim, 3)) / math.sqrt(dim)
        self.emb = np.zeros((0, dim), dtype=np.float32)
        self.lessons = []
        if self.path.exists():
            self.load()

    def place(self, e):
        e = np.asarray(e, dtype=np.float64)
        e = e - e.mean()
        p = e @ self.proj
        nrm = np.linalg.norm(p)
        return p / nrm if nrm > 0 else np.array([1.0, 0.0, 0.0])

    def add(self, text, emb, kind, source, topic, meta=None):
        xyz = self.place(emb)
        rec = {
            "id": len(self.lessons), "text": text[:1200], "topic": topic, "kind": kind, "source": source,
            "xyz": [round(float(v), 5) for v in xyz], "cell": cube_cell(*xyz, self.n_cells),
            "phase": [KINDS.index(kind) if kind in KINDS else 0, SOURCES.index(source) if source in SOURCES else 3],
            "t": time.time(), "uses": 0, **(meta or {}),
        }
        self.lessons.append(rec)
        self.emb = np.vstack([self.emb, np.asarray(emb, dtype=np.float32)[None]])
        return rec

    def recall(self, emb, k=5, kind=None, source=None):
        if not self.lessons:
            return []
        q = self.place(emb)
        xyz = np.array([l["xyz"] for l in self.lessons])
        sims = xyz @ q
        order = np.argsort(-sims)
        out = []
        for i in order:
            l = self.lessons[int(i)]
            if kind and l["kind"] != kind:
                continue
            if source and l["source"] != source:
                continue
            l["uses"] += 1
            out.append((float(sims[i]), l))
            if len(out) >= k:
                break
        return out

    def cell_counts(self):
        total = 6 * self.n_cells * self.n_cells
        c = np.zeros(total, dtype=np.int64)
        for l in self.lessons:
            c[l["cell"]] += 1
        return c

    def sparse_lessons(self, sample=200, rng=None):
        """Lessons whose sphere cell is under-populated relative to occupied cells (curiosity seeds)."""
        if not self.lessons:
            return []
        c = self.cell_counts()
        occ = c[c > 0]
        thr = np.median(occ) if len(occ) else 0
        cand = [l for l in self.lessons if c[l["cell"]] <= thr]
        rng = rng or np.random.default_rng()
        if len(cand) > sample:
            cand = [cand[i] for i in rng.choice(len(cand), sample, replace=False)]
        return cand

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(self.path.with_suffix(".npz"), xyz=np.array([l["xyz"] for l in self.lessons], dtype=np.float32).reshape(-1, 3),
                 cell=np.array([l["cell"] for l in self.lessons], dtype=np.int32),
                 phase=np.array([l["phase"] for l in self.lessons], dtype=np.int32).reshape(-1, 2),
                 emb=self.emb, proj=self.proj)
        self.path.write_text("\n".join(json.dumps(l) for l in self.lessons), encoding="utf-8")

    def load(self):
        self.lessons = [json.loads(s) for s in self.path.read_text(encoding="utf-8").splitlines() if s.strip()]
        npz = self.path.with_suffix(".npz")
        if npz.exists():
            d = np.load(npz)
            self.emb = d["emb"].astype(np.float32)
            self.proj = d["proj"]
