#!/bin/sh
cd "$(dirname "$0")/.."
BASE=$(mktemp -d "${TMPDIR:-/tmp}/agentkit-test.XXXXXX")
PF="$BASE/llm.port"
AMNI_FAKE_LLM_PORTFILE="$PF" node agentkit/fixtures/fake_llm.js >/dev/null 2>&1 &
LLMPID=$!
trap 'kill $LLMPID 2>/dev/null; rm -rf "$BASE"' EXIT
i=0; while [ ! -s "$PF" ] && [ "$i" -lt 50 ]; do sleep 0.1; i=$((i + 1)); done
LLM=""; [ -s "$PF" ] && LLM="http://127.0.0.1:$(cat "$PF")/v1/chat/completions"
AMNI_LLM_URL="$LLM" AMNI_PLAN_URL="$LLM" AMNI_PLAN_FILE="$BASE/plan.tsv" AMNI_KNOW_FILE="$BASE/know.tsv" AMNI_TEST_BASE="$BASE" AMNI_SKILL_DIRS="$BASE/skills" AMNI_SKILL_AUTO_APPROVE=0 AMNI_MCP_CONFIG="$BASE/mcp.json" AMNI_CRON_DIR="$BASE/cron" AMNI_CTX_DIR="$BASE/ctx" AMNI_TERM_DIR="$BASE/term" AMNI_TERM_NOTIFY="sh -c 'echo \$JOB_ID >> $BASE/term/notified'" AMNI_SUB_DIR="$BASE/sub" AMNI_OAUTH_DIR="$BASE/oauth" AMNI_HOOKS_DIR="$BASE/hooks" AMNI_CKPT_DIR="$BASE/ckpt" AMNI_CKPT_WORKDIR="$BASE/work" AMNI_CONFIG="$BASE/agent.toml" AMNI_QUARANTINE_DIR="$BASE/quarantine" AMNI_SECRET_FILE="$BASE/secrets.tsv" AMNI_PROVIDERS_FILE="$BASE/providers.tsv" AMNI_SKILL_STATS="$BASE/skill-stats.tsv" AMNI_RECIPE_DIR="$BASE/recipes" AMNI_IMPORT_NOTES="$BASE/imported-notes.md" AMNI_FLEET_FILE="$BASE/fleet.tsv" AMNI_MACHINE="home" AMNI_GW_STATE="$BASE/gateway.tsv" AMNI_GW_ALLOW="$BASE/gateway-allow.txt" AMNI_PAIR_CODE="letmein7" AMNI_HW_FILE="$BASE/peripherals.tsv" AMNI_COWORK_FILE="$BASE/cowork" AMNI_FIX_ROUNDS=2 AMNI_WAKE_FILE="$BASE/wake-word" AMNI_NODE="home" AMNI_STT_CMD="cat {in}" AMNI_TTS_CMD="cat > {out}" AMNI_AGENTKIT="$PWD/agentkit/fixtures/fake_agent.sh" AMNI_SUB_PARALLEL=5 AMNI_SUB_MAX=3 AMNI_SESSION_DB="$BASE/sessions/i.db" AMNI_SESSION_DIRS="$BASE/sessions/conv" AGENTKIT_FIXTURES="$PWD/agentkit/fixtures" "${HC:-hc}" agentkit_test.amni
