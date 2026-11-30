# agentkit

Helium agent tools for Amni-AI. Build with `hc build helium/agentkit.amni -o agentkit`, test with `helium/agentkit/test.sh` (set `HC` to the compiler path if `hc` is not on PATH).

## MCP client

Reads `mcpServers` from `$AMNI_MCP_CONFIG` or `~/.config/amni/mcp.json`. A server is either `{"command", "args", "env"}` over stdio or `{"url", "headers"}` over Streamable HTTP. `${VAR}` expands from the environment, so secrets stay out of the file. Optional keys: `include`, `exclude`, `disabled`, `eager`, `timeout_ms`. Stdio servers get only a minimal environment plus their own `env`.

- `agentkit mcp servers`
- `agentkit mcp search <query>` ranks tools across servers, so a small model loads only the schemas it needs
- `agentkit mcp tools <server>`
- `agentkit mcp call <server> <tool> '<json args>'`

HTTPS servers verify against the system CA bundle (`SSL_CERT_FILE`, `SSL_CERT_DIR`, then the usual distro paths) with Helium `8e4ab220` or later on branch `rikku/tls-system-roots`; until that lands in your Helium, build with `HC_LIB` pointing at that checkout's `hc/lib`. Verified against `https://mcp.deepwiki.com/mcp`.

## Skills

SKILL.md skills on the agentskills.io layout, read from `$AMNI_SKILL_DIRS` (colon separated) or `~/.config/amni/skills`, one level of category folders allowed. The index is one line per skill, so the model loads a skill's full text only when it needs it.

The agent proposes skills; a person approves them. `create`, `patch` (exact unique `old_string` replace, or a full rewrite) and `delete` pass a checker (frontmatter, name, description, body, size, secret patterns) and land in `.pending/`. `approve` applies them; `delete` archives to `SKILL.md.archived`. `AMNI_SKILL_AUTO_APPROVE=1` skips the gate.

- `agentkit skills list | view <name> | create <name> <file|-> | patch <name> [<old-file>] <new-file|-> | delete <name> | pending | approve <name> | reject <name> | lint <file|->`

## Session search

SQLite FTS5 (porter stemming) over every JSONL conversation under `$AMNI_SESSION_DIRS` (colon separated, default `experiences/conversations`), index at `$AMNI_SESSION_DB` or `~/.local/share/amni/sessions.db`. The index is contentless: it keeps only the full-text index plus a pointer (file, byte offset, length) to each turn, and reads the turn back from disk for the result. Session files stay the source of truth on disk, so this works unchanged when context moves to amnitex files, and RAM holds only the current query. Indexing is incremental by byte offset; a file that shrinks (rotation) is reindexed. Text and role keys are configurable with `AMNI_SESSION_TEXT_KEYS` and `AMNI_SESSION_ROLE_KEYS`.

- `agentkit sessions index`
- `agentkit sessions search <query> [k] [summary]` ranks with bm25, all words first and any word as fallback, and with `summary` asks the model at `$AMNI_LLM_URL` to sum up the hits

## Cron and goals

Jobs live in `$AMNI_CRON_DIR` (default `~/.local/share/amni/cron`): `jobs.json` and an `outcomes.jsonl` log of every run. Schedules are 5-field cron in local time (`*`, `a-b`, `*/n`, `a-b/n`, lists, Sunday as 0 or 7, day-of-month OR day-of-week when both are set), `@hourly`, `@daily`, `@weekly` or `every <n>s|m|h|d`.

Delivery is a JSON array of targets, so any channel with an MCP server works without new code:

- `{"type":"file","path":"..."}` appends a dated section
- `{"type":"webhook","url":"...","token_env":"VAR"}` POSTs `{"job","text"}`; the token comes from the environment, never the job file
- `{"type":"mcp","server":"...","tool":"...","args":{...},"text_arg":"text"}` calls an MCP tool with the result
- `{"type":"stdout"}`

Listings show target types and hosts only. Cron jobs and goals run through the tool loop below, so they can use MCP, skills and session search. A goal job loops worker then judge, and the judge sees the tool calls and results as evidence: the judge answers JSON `{done, reason, next}` under a schema, and the worker gets the reason and next step until done or `max_rounds` (default 7).

- `agentkit cron add <schedule> <prompt> [deliver-json] [goal] [label]`
- `agentkit cron list | next <schedule> | remove|enable|disable <id> | run <id> | tick`
- `agentkit cron angel [secs]` ticks forever
- `agentkit goal <goal> [max_rounds]` exits 0 when the judge says done, 2 when not

## Tool calling

`agentkit chat <prompt> [trace]` runs a tool loop against the OpenAI-compatible server at `$AMNI_LLM_URL` (default the llama-server on 8807, started with `--jinja`). It sends `tools` with `tool_choice: auto` and reads `message.tool_calls`; results go back as `tool` messages. When the model answers in text with fenced blocks instead, or the server rejects `tools` with an HTTP error, it switches to the existing fenced format (```` ```tool_call ```` blocks, then JSON code blocks, then bare JSON with a `name`) and returns results as `OBSERVATION (tool_call_id=... tool=...)` messages, matching `amni/serve/tool_protocol.py`. `AMNI_TOOL_MODE=fenced` forces the fenced format and `AMNI_TOOL_STEPS` caps the loop (default 7).

Tools: `session_search`, `skills_list`, `skill_view`, `skill_propose` (always waits for approval; the model cannot approve), `mcp_search` and `mcp_call`, plus every tool of a server marked `"eager": true` as `mcp__<server>__<tool>`.

## Context on disk

Every message of a tool-loop run is appended to `$AMNI_CTX_DIR/<id>.jsonl` (default `~/.local/share/ami-atex/ctx`, beside the amnitex KV saves) and RAM keeps only byte offsets. Each request reads back just the system prompt, the running summary, the task and the recent window. `AMNI_CTX_ID` resumes a conversation from disk.

- Compression: when the estimated tokens pass `AMNI_CTX_TOKENS` (default 70% of the server's `n_ctx` minus the reply budget, read from `/props`), older messages fold into a running summary in `<id>.sum`; the task stays pinned and tool calls are never split from their results
- Spill: a tool result over `AMNI_SPILL_BYTES` (default 2777) goes to `spill/<id>-<n>.txt`; the model sees the head and a ref, and reads more with `context_read` by line range, query, or exclude
- Dedupe: a repeat call with an identical result is sent as a short pointer to the earlier one while that one is still in the window
- Project notes: `AGENTS.md` from the working directory and every parent, outermost first, joins the system prompt (`AMNI_CONTEXT_FILES` to change the names, `AMNI_CONTEXT_FILES_BYTES` to cap)

## Interrupt, redirect and budgets

`agentkit chat` prints its context id on stderr. From any shell, `agentkit ctl <id> stop` ends the run and `agentkit ctl <id> redirect <text>` hands the model new instructions. Both are checked before every model call and between tool calls; the remaining calls of a cut turn are answered as skipped so the transcript stays valid.

Budgets: `AMNI_TOOL_STEPS` (default 7), `AMNI_TOOL_TOKENS` (completion tokens) and `AMNI_TOOL_SECONDS`. At 70% of any of them the model is told to wrap up; at the limit it gets one last turn with tools off and must answer with what it has and what is left.

## Terminal with risk tiers and backends

The `terminal` tool and `agentkit term` run shell commands behind a propose-then-confirm gate. Each command is classified: clearly destructive patterns (`rm -rf /`, `mkfs`, `dd of=/dev/...`, fork bombs) are refused even with confirmation; read-only commands (`AMNI_TERM_SAFE`) run at once; everything that writes, installs or pushes waits for the owner.

Approval carries a tier: `once` runs just this command, `session` allows that program for the session (`AMNI_TERM_SESSION`), `always` persists it in `grants.jsonl` so the model never asks again for it. Grants are keyed by program and backend, so approving `git` on `local` never covers `rm` or another host.

Backends share one interface, selectable per call: `local` (default), `docker:<container>` / `podman:<container>` (runs `<engine> exec -i <container> sh -lc ...`), and `ssh:<host>` (`ssh -o BatchMode=yes <host> sh -lc ...`). Commands are single-quote escaped before wrapping. State lives in `$AMNI_TERM_DIR` (default `~/.local/share/ami-atex/term`).

- `agentkit term run <backend> <command>`
- `agentkit term confirm <token> once|session|always | cancel <token> | pending | grants`

## Parallel subagents

`spawn_subagents` and `agentkit subagents` run independent subtasks concurrently, each as its own `agentkit chat` process with a fresh disk-backed context id, the same tools, and a small budget (`AMNI_SUB_TOKENS` default 1777, `AMNI_SUB_STEPS` default 7), so RAM holds only one small window per worker. Each returns only its final answer as `{id, task, ok, answer}`.

Concurrency defaults to the model server's `total_slots` (one in-flight request per slot keeps RAM flat), overridable with `AMNI_SUB_PARALLEL` and capped by `AMNI_SUB_MAX` (default 7); the fan-out uses `xargs -P`. Nested parallelism is disabled in each child. State lives in `$AMNI_SUB_DIR` (default `<context dir>/sub`) and task files are removed after each run.

- `agentkit subagents <task> [<task> ...]` (or one task per line on stdin)
