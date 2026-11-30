# agentkit

Helium agent tools for Amni-AI. Build with `hc build helium/agentkit.amni -o agentkit`, test with `helium/agentkit/test.sh` (set `HC` to the compiler path if `hc` is not on PATH).

## MCP client

Reads `mcpServers` from `$AMNI_MCP_CONFIG` or `~/.config/amni/mcp.json`. A server is either `{"command", "args", "env"}` over stdio or `{"url", "headers"}` over Streamable HTTP. `${VAR}` expands from the environment, so secrets stay out of the file. Optional keys: `include`, `exclude`, `disabled`, `eager`, `timeout_ms`. Stdio servers get only a minimal environment plus their own `env`.

- `agentkit mcp servers`
- `agentkit mcp search <query>` ranks tools across servers, so a small model loads only the schemas it needs
- `agentkit mcp tools <server>`
- `agentkit mcp call <server> <tool> '<json args>'`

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

Listings show target types and hosts only. A goal job loops worker then judge: the judge answers JSON `{done, reason, next}` under a schema, and the worker gets the reason and next step until done or `max_rounds` (default 7).

- `agentkit cron add <schedule> <prompt> [deliver-json] [goal] [label]`
- `agentkit cron list | next <schedule> | remove|enable|disable <id> | run <id> | tick`
- `agentkit cron angel [secs]` ticks forever
- `agentkit goal <goal> [max_rounds]` exits 0 when the judge says done, 2 when not
