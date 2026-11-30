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
