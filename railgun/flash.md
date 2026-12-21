# Original DeepSeek Flash experiment

[Return to the current kit](README.md) · [Run the paired Flash preset](GUIDE.md#deepseek-flash)

**1.66 tokens/s with Railgun vs 1.03 tokens/s with ordinary CPU offload.** All five runs returned the same UTF-8 text and the same 68 token IDs across four prompts. This result covers one machine, a 217 GiB quantized model and short greedy continuations. [Read the experiment](https://amni-scient.com/research/amnitex-railgun#flash) or [inspect the token IDs and timing data](proof_9_deepseek_flash.json).

## What changes

This profile uses the existing DeepSeek V4.1 Flash 1214 UD-IQ1_S backbone and IQ4_NL Engram file. The Radeon runs the last three expert layers with nine packed buffers split across local and host memory. The native module alternates 64 KiB pages using [Vulkan sparse binding](https://docs.vulkan.org/guide/latest/sparse_resources.html). The CPU still handles 37 expert layers. The existing GGUF files remain the only model files.

The original release defaulted to the split. After a paired retest, the fixed-card launcher defaults to tuned native placement with at least 13,300 MiB free and ordinary CPU expert offload with at least 9,500 MiB. The explicit `split` option needs 14,500 MiB free and the module. The [new kit](README.md) checks performance locally. This launcher is separate from the earlier one-bit codec. Its placement policy applies to the child process only.

## Local use

This page documents the original fixed-card launcher. The new [Linux kit](https://github.com/Amnibro/Amni-Ai/releases/download/railgun-v0.2.0/railgun-0.2.0-linux-x86_64.tar.gz) supplies a compatible Vulkan placement module under `layer/`. Keep both files together beside the executable. The current harness probes the driver and compares repeated launches.

This profile is for Linux x86-64, llama.cpp b13001 and the RX 7800 XT using Mesa RADV on card0. Confirm that `GGML_VK_VISIBLE_DEVICES=1` selects this card with `llama-server --list-devices`. A different device order or memory layout requires a separate test. The launcher checks the card and file sizes. Preserve the original shard names.

Build locally with the Gold and Helium compilers.

```
gold build railgun.gold
hc build railgun.amni -o railgun --offline
gold build score.gold
hc build score.amni -o score --offline
```

Pass absolute paths for the server, first backbone shard and Engram file. Run the preflight before loading the model.

```
./railgun "$SERVER" "$FIRST" "$ENGRAM" --check
./railgun "$SERVER" "$FIRST" "$ENGRAM" --host 127.0.0.1 --port 18877 --no-webui --no-warmup -cram 0
```

The split requires the `rail bind` log entries for all nine buffers with result zero. The preflight reports the selected profile. It does not allocate the model. The optional first argument `cpu`, `tuned` or `split` forces a profile. Stop each server before starting the next.

| Configuration | Expert placement | Decode tokens/s | Observed VRAM | Observed GPU-accessible host memory |
| --- | --- | ---: | ---: | ---: |
| CPU | All experts on CPU | 0.91, 1.18 | 8.5 GiB | 0.08 GiB |
| Tuned | One expert layer on GPU | 1.34 | 11.8 GiB | 0.08 GiB |
| Split | Three expert layers on GPU with mixed memory | 1.61, 1.70 | 12.8 GiB | 5.65 GiB |

The RX 7800 XT driver counters are device-wide snapshots after requests. They exclude ordinary CPU memory and file cache. The split uses more GPU and host memory than either control. The runs compare complete configurations, including different expert placement. They cannot isolate the effect of striping alone.

A [separate post-install check](installed-check.json) matched the five warmup tokens and the first 21-token continuation. That continuation ran at 1.00 token/s. It used one scored prompt instead of three and has no paired control. The five complete launches above remain the comparison set.

## Reproduce the comparison

Run one server at a time. Submit `prompt-0.json` through `prompt-3.json` in order to the local `/completion` endpoint. Save each response as `<run>-<case>.json`. The first request warms the server. Follow the recorded sequence of run names and profiles.

| Run | Profile |
| --- | --- |
| ds-base | cpu |
| ds-rail | split |
| ds-control | tuned |
| ds-rail2 | split |
| ds-retest | cpu |

For example, the first request for the CPU baseline is

```
curl -fsS -H 'Content-Type: application/json' --data-binary @prompt-0.json http://127.0.0.1:18877/completion -o ds-base-0.json
```

Run the scorer in a scratch folder with the fresh responses. It writes a new `proof_9_deepseek_flash.json` in the current directory.

```
./score ds-base ds-rail ds-control ds-rail2 ds-retest
```

Each launch scored three 21-token completions. Throughput divides the total reported predicted tokens by their decode time, excluding prompt processing and startup. The 61% increase compares pooled rates for two runs per profile. Against the single tuned run it was 23%. Two interrupted attempts that shared the GPU with other applications were excluded. The machine was in use and the filesystem cache was left intact. Token parity on these four prompts does not establish identical logits or broader output quality.
