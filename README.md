# Adam

Run Adam on your own GPU and connect it to an Ollama or OpenAI client. The local setup uses 4 GB of VRAM.

<p align="center">
  <img src="docs/architecture.svg" alt="Adam vs Traditional LLM architecture comparison" width="100%">
</p>

Adam stores model weights in a `.ptex` atlas and streams them from NVMe. It keeps a local record of corrections and tested solutions.

## Quick start

```bash
git clone https://github.com/Amnibro/Amni-Ai
cd Amni-Ai
python -m venv .venv && .venv/Scripts/activate   # (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python install.py                 # one-shot: fetches the GF(17) bake, launches server, opens browser
```

Windows users: double-click `install.bat` instead of running `python install.py`.

Browser → **http://127.0.0.1:7700/** — a loading screen shows while Adam warms the GF(17) weights, then the unified UI appears (chat in the Rikku persona).

**[Full install guide →](docs/INSTALL.md)** · **[Tutorial: first 30 min →](docs/TUTORIAL.md)** · **[Landing page →](https://example.com/amni-ai)**

### Faster + RAM-light (v6.12.0): palette-GF(17) bakes & acceleration

Adam now loads the **palette-GF(17) bake** format (bit-exact, cossim = 1.0, ~1.6 B/wt) with a **GPU-native palette decode** that keeps weights VRAM-resident, so system RAM stays free. Tuning knobs (env):

- `AMNI_BUDGET_MB=<MB>` — VRAM LRU budget; size it to hold the model so weights decode **once** (no re-decode thrash). e.g. `11000` for a 3B.
- `AMNI_BLOCK_SPEC=1` — block-spec speculative decoding (**default on** for Granite): up to **10–11× single-stream** on repeated/learned queries, **~4–5×** on summarize/extract — lossless (target verifies every token); the block bank self-improves as Adam runs.
- Batched requests are **compute-bound** → ~52× aggregate throughput on a 3B (great for the crawler / multi-user).
- `AMNI_ATTN=eager|sdpa`, `AMNI_PREFETCH=1` (keep on — overlaps weight movement with compute).

```bash
AMNI_BUDGET_MB=11000 python scripts/amni_serve.py --bake <palette_bake_dir> --port 7700
```

---

## Railgun · Test a GGUF that exceeds VRAM

[![Railgun maps pages from one weight buffer into VRAM and GPU-visible host RAM](railgun/figures/placement.svg)](railgun/)

[**Get the Linux kit**](https://github.com/Amnibro/Amni-Ai/releases/download/railgun-v0.2.0/railgun-0.2.0-linux-x86_64.tar.gz) · [Run the CLI or MCP](railgun/#quick-start) · [Compare the measurements](railgun/#measurements)

Railgun can trade GPU memory for host traffic. Its local benchmark compares native llama.cpp with split placement on the same GGUF. It keeps native placement if the output changes or the split fails to win on repeat.

<details>
<summary>Model files and distillation tests</summary>

## What's in this repo

The complete source for a working Adam install (CC BY-NC 4.0).

- **`amni/serve/`** — FastAPI server, persona system, conversation store, the skill registry, the unified web UI (`unified_web.py`) + Jarvis UI (`jarvis_web.py`), Ollama-compatible `/api/*` and OpenAI-compatible `/v1/*` endpoints, MCP surface, and the **MemoryBus** closed-loop memory substrate (`memory_bus.py`)
- **`amni/inference/`** — Streaming chat wrapper, semantic LUT (lesson-bank lookup), AnswerLUT (ATEX exact recall), KB retriever, web crawler, debugger harness, tiered streaming loader, block-spec decoder. **Lane A FPA bootstrap** (`gf17_fpa.py`, `fpa_linear.py`): `y = U@(Vᵀx)+pq+sparse` without dense W. Distill v0 trains `U, V, U_scale, V_scale, pq_scale` (`trainable_parameters` / `apply_recipe_v0`); codebooks + `pq_idx` + sparse stay frozen. **Not Done. Not near-1.** Lane B freeze-quantize **REFUTED**. Not Gf17Atex `.codes/.scale`. Smoke: `python -m amni.inference.gf17_fpa`. Spec: [`docs/FACTOR_PRODUCT_ATLAS.md`](docs/FACTOR_PRODUCT_ATLAS.md).
- **`amni/compute/`, `amni/core/`** — GF(17) 4-tier Reffelt decomposition, TMU dispatch, PrismTex codec
- **`amni/a1/`** — AsimovLayer (5 immutable laws), LawKeeper (file-integrity sealing), semantic intent screening, delta writer
- **`amni/training/`, `amni/model/`, `amni/learning/`** — training pipeline + model orchestration + GF(17) writer + integrity manifests
- **`amni/storage/`** — PTEX page reader/writer + texture catalog
- **`amni_kernels/`** — Rust kernels (prebuilt Windows `.pyd` included; Mac/Linux build via `maturin develop --release`)
- **`amni/seeds/`** — corpus modules — Adam ships smart out of the box (`--seed`)
- **`tests/`** — public-API probe tests, the memory-spine suites, the CoT-routing + self-consistency suites, and `run_security_suite.py` (46 hardening steps, 259 checks)
- **`scripts/amni_serve.py`** — server entry point with `--seed --cors --port` flags
- **`scripts/lane_a_fpa_distill_v0.py`** — Lane A one-Linear distill proof (Qwen3.5-4B L15 `up_proj`)
- **`adam/`** — ground-up self-learning pipeline (tiny LM from scratch, Grokipedia bootstrap and scour loops). See [`adam/README.md`](adam/README.md).

### Lane A distillation test

One-Linear proof only. Teacher stays dense (GDN / `linear_attn` untouched). Student replaces **only** `model.language_model.layers.15.mlp.up_proj` with `FpaLinear` from the one-tensor probe bake. Forward is `U@(Vᵀx)+pq+sparse` — never a dense `W`. After 5k steps, KL must beat freeze-init by more than ±5% noise or the run is **FAIL**.

```bash
# Antman HIP (torch.cuda is ROCm)
python scripts/lane_a_fpa_distill_v0.py \
  --teacher downloaded_models/Qwen3.5-4B \
  --bake bakes/qwen35_4b_hc_fpa_onetensor_probe \
  --steps 5000 --lr 1e-4 --eval-every 500 \
  --out logs/lane_a_fpa_distill_v0/qwen35_l15_up

# no 4B weights (CI / smoke)
python scripts/lane_a_fpa_distill_v0.py --synthetic --steps 8 --eval-every 4 --out /tmp/fpa_v0
```

Writes `kl_curve.jsonl`, `kl_curve.csv`, `summary.json` under `--out`. Trainables: U, V, U_scale, V_scale, pq_scale (float scales; U/V are unpacked int4 codes). Frozen: codebooks, pq_idx, sparse.

- **`install.py`, `install.bat`, `install.sh`** — one-shot installers

---

</details>

## Use it as an Ollama / OpenAI drop-in

If you already use **Open WebUI**, **Continue.dev**, **Cursor**, **Cline**, **Aider**, or any client that speaks Ollama's or OpenAI's API, Adam slots in unchanged:

```bash
python scripts/amni_serve.py --seed --cors --port 11434
```

Point your client at `http://127.0.0.1:11434`. Adam exposes Ollama-shape `/api/*`, OpenAI-shape `/v1/*` (with tool-calling), and MCP `/mcp` — all on one port. It shows up as `adam:granite-gf17` plus aliases (`llama3.1`, `qwen2.5`, `gpt-4`, …) so clients with hardcoded model strings still resolve. CoT scaffolds, self-tests, lesson promotion, and persona switching all work — see [`docs/INSTALL.md § Path B`](docs/INSTALL.md#path-b--ollama-drop-in).

---

## How Adam handles a request

- **Corrections.** MemoryBus checks each write and stores the corrected answer for future searches.
- **Code.** Adam runs your tests in a separate process and retries failed cases. Passing solutions go into the lesson bank.
- **Math.** Adam samples several answers and compares them.
- **Storage.** Conversations live in `experiences/conversations/`. You can delete them there.
- **Checks.** Adam screens requests and reviews imported lesson banks. See [security controls](docs/SECURITY.md).

---

## License

Adam is a two-license product. See [`NOTICE`](NOTICE) for the canonical statement.

**Original work by Amnibro** (serve layer, persona system, MemoryBus, semantic intent layer, runtime fetcher, seed corpora, docs, tests) — licensed under **CC BY-NC 4.0**. Free for personal, research, educational, and non-profit use. Commercial license: **the maintainer (via GitHub)**.

**Underlying base model weights** are derived from IBM's **Granite 4.1 3B**, licensed under **Apache License 2.0** ([`LICENSES/apache-2.0.txt`](LICENSES/apache-2.0.txt)). The Granite weights are losslessly re-encoded from fp16 to the Reffelt GF(17) RGBA pixel atlas representation (cosine-similarity 1.0 round-trip; no fine-tuning or lossy compression). The encoded weights are downloaded from HuggingFace (`amnibro/granite41-3b-gf17`) on first run and inherit Apache 2.0. *Granite* is a trademark of IBM; this product is not endorsed by or affiliated with IBM.

See [`LICENSE`](LICENSE) for the CC BY-NC 4.0 terms and [`LICENSES/apache-2.0.txt`](LICENSES/apache-2.0.txt) for the Apache 2.0 terms.

---

## Status

| | |
|---|---|
| Latest version | v6.11.16 (2026-05-30) |
| Base model | IBM Granite 4.1 3B → `amnibro/granite41-3b-gf17` (GF(17) lossless) |
| Memory spine | Closed-loop MemoryBus (S0–S5) complete + adversarially hardened |
| Security | 46 hardening steps, 259 checks (`tests/run_security_suite.py`) |
| UI | Unified UI at `/` with loading screen; Jarvis UI at `/jarvis`; HUD at `/hud` |
| APIs | Ollama `/api/*` + OpenAI `/v1/*` + MCP `/mcp`, one port |

Changelog: [`changelog.md`](changelog.md) tracks every version.
