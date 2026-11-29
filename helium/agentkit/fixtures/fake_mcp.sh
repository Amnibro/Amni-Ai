#!/bin/sh
while IFS= read -r l; do
id=$(printf '%s' "$l" | sed -n 's/.*"id":\([0-9]*\).*/\1/p')
case "$l" in
*'"initialize"'*) printf '{"jsonrpc":"2.0","id":%s,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"fake","version":"1"}}}\n' "$id";;
*'"tools/list"'*) case "$l" in *cursor*) printf '{"jsonrpc":"2.0","id":%s,"result":{"tools":[{"name":"shout","description":"Upper-case a word","inputSchema":{"type":"object","properties":{"word":{"type":"string"}}}}]}}\n' "$id";; *) printf '{"jsonrpc":"2.0","method":"notifications/message","params":{}}\n{"jsonrpc":"2.0","id":%s,"result":{"tools":[{"name":"add","description":"Add two numbers","inputSchema":{"type":"object"}},{"name":"secret","description":"hidden tool","inputSchema":{}}],"nextCursor":"p2"}}\n' "$id";; esac;;
*'"tools/call"'*) case "$l" in *'"boom"'*) printf '{"jsonrpc":"2.0","id":%s,"error":{"code":-32601,"message":"no such tool"}}\n' "$id";; *) printf '{"jsonrpc":"2.0","id":%s,"result":{"content":[{"type":"text","text":"called ok"}]}}\n' "$id";; esac;;
esac
done
