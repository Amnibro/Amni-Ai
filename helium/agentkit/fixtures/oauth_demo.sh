#!/bin/sh
set -e
HC="${HC:-hc}"
D=$(mktemp -d)
export AMNI_OAUTH_DIR="$D/oauth"
node agentkit/fixtures/fake_oauth.js >"$D/srv.url" &
SRV=$!
trap 'kill $SRV 2>/dev/null; rm -rf "$D"' EXIT
for i in $(seq 1 50); do [ -s "$D/srv.url" ] && break; sleep 0.1; done
ORIGIN=$(cat "$D/srv.url")
SERVER="$ORIGIN/mcp"
echo "server: $SERVER"
( "$HC" agentkit.amni -- oauth login "$SERVER" >"$D/login.out" 2>&1 ) &
LOGIN=$!
for i in $(seq 1 100); do grep -q 'http://' "$D/login.out" 2>/dev/null && break; sleep 0.1; done
AUTH=$(grep -o 'http://127.0.0.1:[^ ]*' "$D/login.out" | tail -n1)
echo "following authorize URL via curl -L"
curl -sL "$AUTH" >/dev/null
wait $LOGIN
echo "--- login.out ---"; cat "$D/login.out"
echo "--- status ---"; "$HC" agentkit.amni -- oauth status "$SERVER"
echo "--- refresh ---"; "$HC" agentkit.amni -- oauth refresh "$SERVER"
echo "--- stored token file perms ---"; ls -l "$AMNI_OAUTH_DIR"/*.json | sed 's/  */ /g' | cut -d' ' -f1
echo "--- token file contains access_token key, value redacted ---"; grep -o '"access_token":"[a-z-]*' "$AMNI_OAUTH_DIR"/*.json | sed 's/:".*/: <redacted>/'
cat > "$D/mcp.json" <<JSON
{"mcpServers":{"oauthmcp":{"url":"$SERVER","oauth":true}}}
JSON
echo "--- mcp call with oauth bearer injection ---"
AMNI_MCP_CONFIG="$D/mcp.json" "$HC" agentkit.amni -- mcp tools oauthmcp
