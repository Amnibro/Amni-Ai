# Railgun

[![One GGUF weight buffer with alternating pages in VRAM and GPU-visible host RAM](figures/placement.svg)](GUIDE.md)

**[Download the Linux x86-64 kit](https://github.com/Amnibro/Amni-Ai/releases/download/railgun-v0.2.0/railgun-0.2.0-linux-x86_64.tar.gz)** · [Checksums](https://github.com/Amnibro/Amni-Ai/releases/tag/railgun-v0.2.0) · [MCP setup](#use-with-an-assistant) · [Experiments](#measurements)

Railgun runs a local A/B test for a GGUF that strains your GPU. It compares native `llama.cpp` placement with a Vulkan layer that splits selected weight buffers across VRAM and system RAM. The GPU can read both. Host reads cost bandwidth. **Keep the split only when your machine benefits.**

## Quick start

Use Linux x86-64, a working Vulkan driver, `/usr/bin/curl`, your own GGUF and [llama.cpp b13001 with Vulkan](https://github.com/ggml-org/llama.cpp/releases/download/b13001/llama-b13001-bin-ubuntu-vulkan-x64.tar.gz). Keep each archive's libraries beside its executable. In the extracted Railgun directory, run

```console
./railkit selftest
./railkit devices
./railkit plan --server /absolute/path/llama-server --model /absolute/path/model.gguf
./railkit compare --server /absolute/path/llama-server --model /absolute/path/model.gguf > result.json
```

`devices` and `plan` load no weights. The harness selects a qualifying GPU by free memory. Use `--gpu 0` to choose an index from **its** inventory. Pause other inference work on that card before starting `compare`. A full test loads the model four times.

```mermaid
flowchart LR
  A["Probe GPU + RAM"] --> B{"Split supported?"}
  B -- Yes --> C["Native → Split\nSplit → Native"]
  C --> D{"Exact tokens + text?\nRepeatable speed win?"}
  D -- Yes --> E["Use split"]
  B -- No --> F["Keep native"]
  D -- No --> F
  style E fill:#123a38,stroke:#71f3d6,color:#e5fffb
  style F fill:#252243,stroke:#b8a5ff,color:#f5efff
```

Use `auto` to compare and then generate one answer with the selected placement. Use `run` for a native request without calibration. Selection stays local to that command or MCP session.

```console
./railkit auto --server /absolute/path/llama-server --model /absolute/path/model.gguf --prompt "Explain cache locality."
```

[Hardware checks and flags](GUIDE.md) · [DeepSeek Flash preset](GUIDE.md#deepseek-flash) · [Same-placement test](GUIDE.md#match-the-control)

## Measurements

![Qwen3.6 35B, RX 9060 XT. Additional VRAM fell from 8.21 to 4.37 GiB while decode fell from 33.20 to 18.84 tokens per second. Native won.](figures/qwen.svg)

The 20.61 GiB Qwen GGUF exceeded the card's 16 GB of VRAM. Holding expert placement constant reduced the observed increase in VRAM use by **47%**. Railgun mapped 3.86 GiB of weight pages into host RAM. Every launch returned the same 68 token IDs and text, including warmup.

| Workload | Native tokens/s | Split tokens/s | What happened |
| --- | ---: | ---: | --- |
| [DeepSeek Flash · paired retest](results/flash-paired.json) | 1.35 | 1.24 | No repeatable win · kept native |
| [35B · same layer counts](results/qwen-matched.json) | 33.20 | 18.84 | Native won on speed |
| [35B · more GPU experts](results/qwen-expanded.json) | 31.80 | 17.62 | One continuation changed on both split runs |
| [0.8B · fits in VRAM](results/qwen-small.json) | 205.87 | 77.58 | Native won on speed |

**Why did DeepSeek look faster in the first test?** The [original comparison](flash.md) measured 1.66 tokens/s against 1.03 when the CPU ran every expert layer. A tuned native launch reached 1.34. The new four-launch test used tuned native in both control runs on the RX 7800 XT. All 68 tokens matched on every launch. The split scored 1.09 and 1.44 tokens/s. It failed the repeatability check. Hardware load and disk cache can change timings. The data do not isolate the cause of the slowdown.

The Qwen tests used an RX 9060 XT. The graph averages the drop in free VRAM between launch and the lowest sampled value in each run. These are device-wide samples. Other applications and unsampled peaks can affect them. Rates pool predicted tokens over decode time. The logs separate load, prefill and decode. [Reproduce the runs](GUIDE.md#reproduce-the-qwen-tests).

## Use with an assistant

Add the entry below to a client that supports stdio MCP. Use absolute paths. `--allow-run` lets the assistant start a benchmark or one-shot generation. Omit it to inspect the device and plan without loading weights.

```json
{
  "mcpServers": {
    "railgun": {
      "command": "/absolute/path/railkit",
      "args": ["mcp", "--server", "/absolute/path/llama-server", "--model", "/absolute/path/model.gguf", "--allow-run"]
    }
  }
}
```

> List my GPUs and explain the Railgun plan. If the split is supported, start the comparison and check its status. Report the token match, both speeds and which placement won.

The MCP exposes `railgun_devices`, `railgun_plan`, `railgun_compare`, `railgun_generate`, `railgun_status` and `railgun_cancel`. It accepts one job at a time. Generation accepts a prompt. Paths and engine options stay in the operator's configuration. [Tool behavior and privacy](GUIDE.md#assistant-controls).

## Compatibility

| Hardware | Support |
| --- | --- |
| RX 7800 XT and RX 9060 XT on Mesa RADV | Tested with real split bindings |
| Other AMD, NVIDIA and Intel discrete Vulkan GPUs | Feature probe available. Split support and speed need a local test |
| Integrated or shared-memory graphics | Native path. The split needs distinct memory pools |
| No eligible Vulkan device | CPU mode with `--gpu cpu` |
| Windows, macOS and ARM | No binary in this release |

This kit includes the [Gold harness](railkit.gold), [generated Helium](railkit.amni) and a compiled proprietary placement layer in the release archive. The earlier [DeepSeek launcher](flash.md) documents the fixed-card experiment. Railgun placement uses existing weights without conversion. The proprietary compression codec and model files are separate.
