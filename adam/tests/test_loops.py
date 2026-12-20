import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adamsl.loops import Learner
from adamsl.model import TinyLM, lm_loss_on_tokens
from adamsl.sphere import SphereRecall
from adamsl.tokenizer import BPE


class FakeScourer:
    def __init__(self):
        self.requests = 0
        self.seen = []

    def scour(self, topic, want_papers=False):
        self.seen.append(topic)
        self.requests += 1
        text = (
            f"{topic} is a public reference topic with enough words to form a lesson sentence. "
            f"The article explains how {topic} relates to nearby ideas in ordinary English prose."
        )
        return [{"title": topic, "text": text, "url": "https://example.test/" + topic, "source": "web"}]


def _tiny_learner(tmp_path):
    run = tmp_path / "runs" / "t"
    run.mkdir(parents=True)
    corpus = tmp_path / "data" / "corpus"
    corpus.mkdir(parents=True)
    boot = (
        "Water is an inorganic compound with the chemical formula H2O. "
        "The Sun is the star at the center of the Solar System. "
        "A bird is a warm-blooded vertebrate with feathers and wings. "
    ) * 40
    (corpus / "train.txt").write_text(boot, encoding="utf-8")
    tok = BPE(vocab_size=300)
    tok.train(boot, max_chars=20_000)
    tok.save(run / "tokenizer.json")
    model = TinyLM(tok.size, d=32, layers=1, heads=2, ctx=32, drop=0.0)
    held = tok.encode(boot[:800])
    sphere = SphereRecall(run / "sphere_lessons.jsonl", 32)
    cfg = {
        "seed": 17,
        "max_attempts": 3,
        "springboard_per_cycle": 2,
        "optimize_steps": 8,
        "optimize_lr": 3e-5,
        "lesson_repeat": 1,
        "replay_chars": 100000,
        "regress_tol": 0.0,
    }
    learner = Learner(run, model, tok, sphere, FakeScourer(), held, cfg)
    return learner, boot, held, model, tok


def test_springboard_budget_is_reserved(tmp_path):
    learner, *_ = _tiny_learner(tmp_path)
    for i in range(6):
        learner.enqueue(f"curiosity topic {i}", "curiosity", priority=9.0)
    learner.enqueue("water sun", "springboard", priority=0.4)
    learner.enqueue("bird fish", "springboard", priority=0.3)
    results = learner.persistence(budget=4, springboard_budget=2)
    origins = [r["origin"] for r in results]
    assert origins.count("springboard") == 2
    assert origins.count("curiosity") == 2
    remaining_sb = [q for q in learner.queue if q["origin"] == "springboard"]
    assert remaining_sb == []


def test_self_optimize_holds_or_reverts_heldout(tmp_path):
    learner, boot, held, model, tok = _tiny_learner(tmp_path)
    lesson = (
        "Verified lesson: water expands when it freezes and plants use water during photosynthesis. "
        "Verified lesson: the Sun provides light and warmth that weather systems redistribute. "
    ) * 8
    learner.lessons_path.write_text(lesson, encoding="utf-8")
    before = lm_loss_on_tokens(model, held, model.cfg["ctx"])
    rec = learner.self_optimize()
    after = lm_loss_on_tokens(model, held, model.cfg["ctx"])
    assert rec is not None
    if rec["kept"]:
        assert after <= before + 1e-6
    else:
        assert abs(after - before) < 1e-5
    assert rec["lr"] == 3e-5
