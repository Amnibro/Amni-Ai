#!/bin/sh
cd "$(dirname "$0")/.." && AMNI_SKILL_DIRS=/tmp/agentkit-test-skills AMNI_SKILL_AUTO_APPROVE=0 AMNI_MCP_CONFIG=/tmp/agentkit-test-mcp.json AMNI_CRON_DIR=/tmp/agentkit-test-cron AMNI_CTX_DIR=/tmp/agentkit-test-ctx AMNI_SESSION_DB=/tmp/agentkit-test-sessions/i.db AMNI_SESSION_DIRS=/tmp/agentkit-test-sessions/conv AGENTKIT_FIXTURES="$PWD/agentkit/fixtures" "${HC:-hc}" agentkit_test.amni
