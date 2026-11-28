# Amni-AI vs Hermes Agent (Nous Research)

Research date: 2026-11-27. Sources: hermes-agent.nousresearch.com/docs (overview, Messaging Gateway, Skills, Persistent Memory, Cron) and the Amni-AI tree on branch rikku/amni-ai-connections. Hermes claims come from its public docs, not from running it.

## Gap table

| Area | Hermes Agent | Amni-AI today | Gap / next step |
| --- | --- | --- | --- |
| Install | One-line installer (Linux/macOS/WSL2/native Windows/Android) plus Hermes Desktop installer; `hermes setup --portal` | install.sh/.bat, installer.py, model_installer web page | Make a single "Amni Desktop" launcher that opens Chat + Connections + model picker; document Windows path |
| Chat platforms | Gateway: Telegram, Discord, Slack, WhatsApp (+Cloud API), Signal, Matrix, Mattermost, Email, SMS, Teams, Google Chat, DingTalk, Feishu, WeCom, Weixin, QQ, BlueBubbles, Home Assistant, LINE, ntfy (20+); `hermes gateway setup` | Haven (full), Discord + Telegram (new, bot-token, basic persona chat), Slack/WhatsApp/Signal/Matrix/Email/SMS/Teams/Mattermost registered as roadmap | Implement Slack (Socket Mode), Matrix, Email next; then WhatsApp/Signal. Route Discord/Telegram through the tool loop |
| Gateway setup UX | Interactive CLI wizard | Connections GUI: token links, Test button, channel pick, start/stop, plain errors, practice mode | At parity or better for non-technical users; add QR/phone flows for WhatsApp/Signal later |
| Per-chat sessions | Persistent per-chat session store, survives restarts | Haven angel keeps short in-memory history; Discord/Telegram keep 7 turns in memory | Persist per-channel sessions (ATEX or sqlite) |
| Skills | SKILL.md skills in ~/.hermes/skills, slash commands, Skills Hub, agentskills.io standard, agent creates and improves skills | skills.py SkillRegistry (gated Python skills), ATEX KBs | Load SKILL.md (agentskills.io) as slash commands; let the agent propose skills |
| Memory | Bounded MEMORY.md and USER.md injected at session start, memory tool, FTS5 session_search, Honcho user model | ami_memory, remember_fact/forget_fact, ATEX learn store with validation (permanent vs transient) | Add cross-session search over past chats; USER profile file |
| Scheduling | Cron (natural language or cron expr), skills attached, delivery to any platform, event-triggered, no-agent mode | scheduler.py, reminders.py, agent_timers (RABC-53, in progress) | Add delivery targets (a connection + channel) to timers |
| Tools | 60+ built-in tools, per-platform toolsets (`hermes tools`), execute_code, browser, vision, image gen, TTS, delegation/subagents | Tool loop with web search/fetch, calc, GitHub, stock, image read/gen, Helium run, Haven read; SSRF fence; sandboxed code in RABC-53 | Per-connection tool allowlist in the GUI; subagents |
| MCP | Client: connect any MCP server, filter tools | MCP-style server (mcp.py) exposing Amni tools; no client found in this pass | MCP client + GUI to add servers |
| Model backends | Nous Portal, OpenRouter, OpenAI, any OpenAI-compatible endpoint | Local llama.cpp (Vulkan) GGUF, Ollama-compatible, own bakes; model URL + model picker now per connection | Hosted endpoints (OpenAI-compatible key) as an option; auto-pick model by VRAM |
| Runs anywhere | Local, Docker, SSH, Daytona, Modal, Vercel Sandbox terminal backends | Local only | Docker packaging; remote model server URL already supported |
| Voice | Voice mode in CLI, Telegram, Discord (incl. voice channels) | voice_endpoints, TTS/STT pieces | Voice notes on Telegram first |
| Multi-bot | Bot Mode: named Bots with own model, memory, skills, chats | Multiple connections, each with own persona and model URL (new) | Per-bot memory and skills |
| Safety | Command approval, authorization, container isolation | code_safety, SSRF guard, guardian, link policy, practice (dry-run) mode, secrets never shown | Per-connection allowlist of who may talk to the bot |
| Privacy / offline | Cloud-first, optional local | Local-first, nothing leaves the machine except chat | Marketing edge: works offline on a 2060 Super 8 GB |

## Where Amni-AI already wins
- Fully local by default (Vulkan GGUF, no vendor account).
- Native Haven plus Havoc game play, fairness checks, ATEX knowledge store with permanence validation.
- Practice mode: the bot drafts replies without posting, so a new user can test safely.

## Connections screen (this branch)
- Launch: `python -m amni.serve.connections` then open http://127.0.0.1:7878/connections (also at /connections inside Ami desktop chat on port 7877 after its next restart; sidebar link "Connections").
- Each connection = one service + its own persona, model server URL, channels, reply rule, practice flag.
- Secrets: OS keyring if the `keyring` package is installed, else a 0600 file under ~/.config/amni/connections/. Never returned by the API, never logged (redacted).
- Haven runs the existing `haven_ami` client and `angel` loop in its own process per connection; Discord and Telegram run the adapter loop with a plain persona reply from the local model server.

## Portability: llama.cpp Vulkan
- Bundled llama.cpp build b12818 ships `libggml-vulkan.so`; `llama-server --list-devices` lists `Vulkan0`. Vulkan runs on NVIDIA (incl. GTX 16/RTX 20 series), AMD and Intel GPUs, and Windows/Linux.
- RTX 2060 Super (8 GB, Turing): install a current NVIDIA driver (it ships the Vulkan driver), download the llama.cpp `*-vulkan-*` release for the OS, run `llama-server -m <model>.gguf -ngl 99 -c 4096 --port 8797`. CUDA is not required; Llamapere's RTX 30-series limit does not apply.
- 8 GB budget: Granite 3B Q8 (~3.5 GB) fits with a large context. Bonsai 27B Q1_0 needs ~7 GB at 16K context on AMD; on 8 GB use `-c 4096` (or `-ngl` lower) and close other GPU apps. Not yet tested on NVIDIA hardware here.
