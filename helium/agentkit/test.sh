#!/bin/sh
cd "$(dirname "$0")/.."
BASE=$(mktemp -d "${TMPDIR:-/tmp}/agentkit-test.XXXXXX")
PF="$BASE/llm.port"
AMNI_FAKE_LLM_PORTFILE="$PF" node agentkit/fixtures/fake_llm.js >/dev/null 2>&1 &
LLMPID=$!
trap 'kill $LLMPID 2>/dev/null; rm -rf "$BASE"' EXIT
i=0; while [ ! -s "$PF" ] && [ "$i" -lt 300 ]; do sleep 0.1; i=$((i + 1)); done
LLM=""; [ -s "$PF" ] && LLM="http://127.0.0.1:$(cat "$PF")/v1/chat/completions"
"${HC:-hc}" build agentkit/fixtures/fake_video.amni -o "$BASE/fake_video" >/dev/null 2>&1
AMNI_VIDEO_BIN="$BASE/fake_video" AMNI_VIDEO_DIR="$BASE/video" AMNI_VIDEO_MIN_FREE_MB=0 AMNI_LLM_URL="$LLM" AMNI_TEST_BASE="$BASE" AMNI_SKILL_DIRS="$BASE/skills" AMNI_SKILL_AUTO_APPROVE=0 AMNI_MCP_CONFIG="$BASE/mcp.json" AMNI_CRON_DIR="$BASE/cron" AMNI_CTX_DIR="$BASE/ctx" AMNI_TERM_DIR="$BASE/term" AMNI_TERM_NOTIFY="sh -c 'echo \$JOB_ID >> $BASE/term/notified'" AMNI_SUB_DIR="$BASE/sub" AMNI_OAUTH_DIR="$BASE/oauth" AMNI_HOOKS_DIR="$BASE/hooks" AMNI_CKPT_DIR="$BASE/ckpt" AMNI_CKPT_WORKDIR="$BASE/work" AMNI_CONFIG="$BASE/agent.toml" AMNI_QUARANTINE_DIR="$BASE/quarantine" AMNI_SECRET_FILE="$BASE/secrets.tsv" AMNI_PROVIDERS_FILE="$BASE/providers.tsv" AMNI_SKILL_STATS="$BASE/skill-stats.tsv" AMNI_RECIPE_DIR="$BASE/recipes" AMNI_IMPORT_NOTES="$BASE/imported-notes.md" AMNI_FLEET_FILE="$BASE/fleet.tsv" AMNI_MACHINE="home" AMNI_GW_STATE="$BASE/gateway.tsv" AMNI_GW_ALLOW="$BASE/gateway-allow.txt" AMNI_PAIR_CODE="letmein7" AMNI_HW_FILE="$BASE/peripherals.tsv" AMNI_COWORK_FILE="$BASE/cowork" AMNI_WAKE_FILE="$BASE/wake-word" AMNI_NODE="home" AMNI_STT_CMD="cat {in}" AMNI_TTS_CMD="cat > {out}" AMNI_AGENTKIT="$PWD/agentkit/fixtures/fake_agent.sh" AMNI_SUB_PARALLEL=5 AMNI_SUB_MAX=3 AMNI_SESSION_DB="$BASE/sessions/i.db" AMNI_SESSION_DIRS="$BASE/sessions/conv" AGENTKIT_FIXTURES="$PWD/agentkit/fixtures" "${HC:-hc}" agentkit_test.amni
RC=$?
for sc in drive revise compaction rebase correction; do
D="$BASE/spine-$sc"; mkdir -p "$D"; SP="$D/port"
SPINE_LLM_LOG="$D/llm.log" AMNI_FAKE_LLM_PORTFILE="$SP" SPINE_SCENARIO=$sc node agentkit/fixtures/spine_llm.js >/dev/null 2>&1 &
SPID=$!; i=0; while [ ! -s "$SP" ] && [ "$i" -lt 300 ]; do sleep 0.1; i=$((i + 1)); done
U="http://127.0.0.1:$(cat "$SP")/v1/chat/completions"
case $sc in drive|revise) M=drive;; *) M=pin;; esac
AMNI_SPINE_MODE=$M AMNI_REBASE_TOKENS=$([ $sc = rebase ] && echo 2000) AMNI_CONTEXT_FILES=0 SPINE_TEST_URL="$U" SPINE_LLM_LOG="$D/llm.log" SPINE_SCENARIO=$sc AMNI_LLM_URL="$U" AMNI_TEST_BASE="$D" AMNI_CTX_DIR="$D/ctx" AMNI_SPINE_ATEX_DIR="$D/atex" "${HC:-hc}" spine_test.amni || RC=1
kill $SPID 2>/dev/null
done
exit $RC
