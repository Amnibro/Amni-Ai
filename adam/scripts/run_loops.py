#!/usr/bin/env python3
"""Run the autonomous loops for N cycles (or forever with --cycles 0), checkpointing state."""
import argparse, json, signal, sys, time
from pathlib import Path
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from adamsl.tokenizer import BPE
from adamsl.model import load
from adamsl.model import save as save_model
from adamsl.sphere import SphereRecall
from adamsl.scour import Scourer
from adamsl.loops import Learner

STOP = False


def _stop(*_):
    global STOP
    STOP = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="v0")
    ap.add_argument("--config", default=str(ROOT / "config.json"))
    ap.add_argument("--cycles", type=int, default=3)
    ap.add_argument("--offline", action="store_true", help="use cached docs instead of the web (tests only)")
    a = ap.parse_args()
    signal.signal(signal.SIGTERM, _stop); signal.signal(signal.SIGINT, _stop)
    cfg = json.loads(Path(a.config).read_text())
    lc = cfg["loops"]
    run = ROOT / "runs" / a.run
    tok = BPE.load(run / "tokenizer.json")
    model, _ = load(run / "model.pt")
    sphere = SphereRecall(run / "sphere_lessons.jsonl", model.cfg["d"])
    scourer = Scourer(rate=lc.get("rate_limit_sec", 1.0), log_path=run / "web_log.jsonl")
    import numpy as np; held = np.load(ROOT / "data/corpus/held_tokens.npy").astype(np.int64)
    L = Learner(run, model, tok, sphere, scourer, held, lc)
    if (run / "state.json").exists():
        L.cycle = json.loads((run / "state.json").read_text()).get("cycle", 0)
    print(json.dumps(L.metrics({"event": "start"})), flush=True)
    n = 0
    while not STOP and (a.cycles == 0 or n < a.cycles):
        L.cycle += 1; n += 1
        L.curiosity(lc["curiosity_per_cycle"])
        sb_budget = lc.get("springboard_per_cycle", 2)
        if L.cycle % lc.get("springboard_every", 2) == 0:
            L.springboard(sb_budget)
        res = L.persistence(lc["topics_per_cycle"], springboard_budget=sb_budget)
        opt = None
        if L.cycle % lc.get("optimize_every", 3) == 0:
            opt = L.self_optimize(lc["optimize_steps"], lr=lc.get("optimize_lr", 3e-5))
            if opt and opt["kept"]:
                save_model(model, run / "model.pt", {"cycle": L.cycle})
        m = L.metrics({"persistence": res, "self_optimize": opt})
        print(json.dumps(m), flush=True)
        L.save_state()
        if lc.get("sleep_sec", 0) and not STOP:
            time.sleep(lc["sleep_sec"])
    L.save_state()
    print("stopped at cycle", L.cycle, flush=True)


if __name__ == "__main__":
    main()
