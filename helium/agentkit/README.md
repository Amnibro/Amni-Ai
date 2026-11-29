# agentkit

Helium agent tools for Amni-AI. Build with `hc build helium/agentkit.amni -o agentkit`, test with `AGENTKIT_FIXTURES=helium/agentkit/fixtures hc helium/agentkit_test.amni`.

## MCP client

Reads `mcpServers` from `$AMNI_MCP_CONFIG` or `~/.config/amni/mcp.json`. A server is either `{"command", "args", "env"}` over stdio or `{"url", "headers"}` over Streamable HTTP. `${VAR}` expands from the environment, so secrets stay out of the file. Optional keys: `include`, `exclude`, `disabled`, `eager`, `timeout_ms`. Stdio servers get only a minimal environment plus their own `env`.

- `agentkit mcp servers`
- `agentkit mcp search <query>` ranks tools across servers, so a small model loads only the schemas it needs
- `agentkit mcp tools <server>`
- `agentkit mcp call <server> <tool> '<json args>'`
