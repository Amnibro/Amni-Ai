# Running Railgun locally

[Overview and download](README.md) · [Public releases](https://github.com/Amnibro/Amni-Ai/releases/tag/railgun-v0.2.0)

## Install

Download `railgun-0.2.0-linux-x86_64.tar.gz` and `SHA256SUMS` from the same [release](https://github.com/Amnibro/Amni-Ai/releases/tag/railgun-v0.2.0). In a directory containing those two files, run

```console
sha256sum -c SHA256SUMS
tar -xzf railgun-0.2.0-linux-x86_64.tar.gz
cd railgun-0.2.0
./railkit selftest
./railkit devices
```

Keep `layer/railvk.json` and `layer/librailvk.so` in the extracted directory. Use a trusted installation path. The launcher enables the layer only for its own split worker. It does not change the system Vulkan installation.

Use the [b13001 Vulkan release of llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13001), a local GGUF, Linux x86-64 with glibc, a Vulkan loader and driver, and curl at `/usr/bin/curl`. Set `SERVER` to the absolute path of the extracted `llama-server` and `MODEL` to the absolute path of your GGUF in the examples below. The server needs its accompanying shared libraries. A CPU-only host can use a compatible CPU build for `run --gpu cpu`.

## What the probe checks

```mermaid
flowchart TD
  P["Vulkan device enumeration"] --> H{"Discrete GPU with two heaps?"}
  H -- Yes --> S{"Sparse binding + sparse queue?"}
  S -- Yes --> R{"Free VRAM + system RAM?"}
  R -- Yes --> L["Start isolated server"]
  L --> B{"Verified page bindings?"}
  B -- Yes --> T["Warm up, then score"]
  H -- No --> F["Skip the split"]
  S -- No --> F
  R -- No --> F
  B -- No --> F
```

- The index is the Vulkan physical device index. It can differ from a Linux DRM card number. The launcher restricts llama.cpp to that Vulkan device. The layer checks its name, requested queue and allowed memory types for each allocation.
- The split needs a non-mappable device-local type and host-visible coherent memory on a separate nonlocal heap. Eligible buffers use the alignment reported by the device. The native layer uses [Vulkan sparse binding](https://docs.vulkan.org/refpages/latest/refpages/source/vkQueueBindSparse.html). A device can advertise sparse binding without the backend enabling it.
- Free space comes from DRM counters where available or the driver's [Vulkan heap budget](https://docs.vulkan.org/refpages/latest/refpages/source/VkPhysicalDeviceMemoryBudgetPropertiesEXT.html). A negative reading means unknown. The split requires telemetry. Queue support, driver allocations and staging buffers can still cause a load to fail.
- The model plan estimates weight pressure from file size and block count. It cannot predict every tensor layout, cache allocation, model shard or auxiliary file. Monitor free RAM, swap and other workloads. These checks cannot reserve the GPU.

## Match the control

```console
./railkit plan --server "$SERVER" --model "$MODEL" --gpu 0
./railkit compare --server "$SERVER" --model "$MODEL" --gpu 0 --native 17 --split 17 > matched.json
```

Match the GPU layer count and CPU expert count to isolate placement. Choose counts that fit the native control. For a deployment comparison, keep the default native fitter or set your best known native profile. Let the split try more GPU layers. Different placements change the math executed on each processor and can change greedy output. The report marks the requested layer counts with `control_ngl_matched`.

| Option | Meaning |
| --- | --- |
| `--gpu N` or `--gpu cpu` | Choose a probe index or force native CPU mode |
| `--native N`, `--split N` | GPU layers for the two arms. Native defaults to llama.cpp auto-fit. Split tries all or a size-based reduced count |
| `--native-moe N`, `--split-moe N` | First N layers whose experts stay on the CPU in each arm |
| `--min-mib N` | Eligible buffer floor, initially 177 MiB |
| `--local-mib N` | Keep whole eligible buffers local until their cumulative size reaches this threshold. Initially zero |
| `--reserve-mib N` | Stop below this much available GPU memory, initially 1024 MiB |
| `--threads N`, `--context N` | CPU worker count and context. Defaults use the engine thread count and 2048 tokens |
| `--pairs N`, `--tokens N` | One to seven pairs, two by default. Up to 49 generated tokens per scored prompt by default |
| `--timeout N` | Readiness deadline and per-completion timeout in seconds, initially 900 |
| `--ple PATH` | Absolute path to the auxiliary model file |
| `--flash` | Preset for the specific DeepSeek files below |

For a generic sharded model, supply the first shard and explicit native and split counts. The generic estimate sees only the first file. Begin conservatively. A launch that lacks verified successful bindings cannot win. A small model with all buffers below the threshold can run natively.

## How a winner is chosen

Each pair starts two fresh servers in alternating order. The first two pairs are native, split, split, native. Each launch has a five-token warmup followed by three timed prompts. Every request uses seed 77, temperature zero, disabled prompt reuse and returned token IDs. Startup and prompt processing have separate timing fields.

1. All launches must finish. The harness checks the prompt, prompt length, cache count, truncation, sampling settings, stop reason, token IDs and UTF-8 output. It requires the same split binding count and bound host byte total across repeats.
2. Every launch must generate at least 63 timed tokens. One pair is diagnostic. Selection requires at least two pairs.
3. The slowest split launch must exceed the fastest native launch by more than 5% in decode tokens/s. The slowest split total for prefill plus decode must also beat the fastest native total. Loading time is reported separately and excluded.
4. The harness checks available memory throughout the run. A change over 377 MiB at launch or over 777 MiB after warmup invalidates the comparison. It samples GPU utilization where the driver exposes it and skips sustained high utilization before a benchmark launch.

`ok` means the comparison completed. Read `exact`, `decision` and `selected` to see the outcome. An incomplete comparison exits nonzero. A slower or mismatched split completes with native selected. `auto` applies this choice to one new generation and tries native if the selected split fails. Native can also fail when the model does not fit. Calibrating a few short prompts cannot guarantee parity for future text, contexts or drivers.

## DeepSeek Flash

```console
./railkit plan --server "$SERVER" --model "$FIRST" --ple "$ENGRAM" --flash
./railkit compare --server "$SERVER" --model "$FIRST" --ple "$ENGRAM" --flash > flash.json
```

Use DeepSeek V4.1 Flash 1214 UD-IQ1_S with its original backbone shard names and the 110,595,290,592-byte IQ4_NL Engram companion. `FIRST` is the first backbone shard and `ENGRAM` is the companion path. Both are absolute. The preset checks sizes, uses the lazy mmap path and requires 14,500 MiB free on the GPU and 12,288 MiB available system RAM before the split. These are preflight floors. The original workstation had 60 GiB of usable system memory.

| Profile | GPU layers | First CPU expert layers | Local prefix | Buffer floor |
| --- | ---: | ---: | ---: | ---: |
| Tuned native | 99 | 39 | — | — |
| Split | 99 | 37 | 5900 MiB | 700 MiB |

Both use 16 threads, an 8192-token context and 21 tokens per timed prompt. The split requires nine bindings. The [first experiment](flash.md) also tested an all-CPU expert control and reported an unpaired 1.00 token/s spot check. The paired preset uses the stronger tuned control.

## Reproduce the Qwen tests

Use the original GGUFs, b13001 and the index for your target card. The published tests used Vulkan index 0, an RX 9060 XT on Mesa RADV, and a Ryzen 9 9950X3D. The first two used Qwen3.6-35B-A3B-UD-Q4_K_M. The last used Qwen3.5-0.8B-Q8_0. `SMALL` is the absolute path to the smaller file.

```console
./railkit compare --server "$SERVER" --model "$MODEL" --gpu 0 --threads 16 --native 99 --split 99 --native-moe 27 --split-moe 27 --tokens 21 > matched.json
./railkit compare --server "$SERVER" --model "$MODEL" --gpu 0 --threads 16 --native 99 --split 99 --native-moe 27 --split-moe 21 --tokens 21 > expanded.json
./railkit compare --server "$SERVER" --model "$SMALL" --gpu 0 --native 999 --split 999 --tokens 21 > small.json
```

The timing files come from development builds of the same harness. The release adds model and reserve metadata. Disk cache was left intact. Loading times vary with filesystem cache and other work. The 35B matched test bound eight buffers. The expanded test bound eleven. The continuation beginning “Water freezes” diverged in both expanded runs. The earlier interrupted 35B attempt on a different card never qualified and contributes no rates.

## Assistant controls

Use the [stdio configuration](README.md#use-with-an-assistant). The server handles [MCP discovery](https://modelcontextprotocol.io/specification/2026-07-28/server/discover) and legacy initialization. It writes newline-delimited JSON-RPC to stdout and diagnostics to stderr.

| Tool | Arguments | Effect |
| --- | --- | --- |
| `railgun_devices` | None | Read adapter inventory |
| `railgun_plan` | None | Check configured paths and budgets |
| `railgun_compare` | None | Start the paired benchmark |
| `railgun_generate` | `prompt` | Start one generation with the session choice |
| `railgun_status` | Optional `detail` boolean | Read progress or the latest result. Full comparison traces require `true` |
| `railgun_cancel` | None | Stop this session's active worker |

Generation and comparison need `--allow-run`. Poll status until the job finishes. A second job cannot start while one is active. Closing stdin ends the session. A fresh session starts native. The operator supplies executable and model paths at startup. Tool calls cannot pass shell commands, paths or server flags.

The benchmark uses a private local Unix socket. It writes temporary server logs and responses inside a private temporary directory. Reports contain prompts, text and token IDs. Review reports before sharing them. The assistant client receives tool results. Model weights stay local.

## Build the harness

```console
gold build railkit.gold
hc build railkit.amni -o railkit --offline
./railkit selftest
```

The repository includes generated Helium so the second command can run on its own with a compatible Helium compiler. Use the [release](https://github.com/Amnibro/Amni-Ai/releases/tag/railgun-v0.2.0) for the compiled Vulkan layer. Its implementation stays private.
