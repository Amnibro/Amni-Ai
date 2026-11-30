#!/bin/sh
set -e
HC="${HC:-hc}"
D=$(mktemp -d)
trap 'kill $NODE 2>/dev/null; rm -rf "$D"' EXIT
cp "$(dirname "$0")/browser_page.html" "$D/index.html"
node -e 'const h=require("http"),f=require("fs");const s=h.createServer((q,r)=>{r.setHeader("content-type","text/html");r.end(f.readFileSync(process.argv[1]))});s.listen(0,"127.0.0.1",()=>{f.writeFileSync(process.argv[2],"http://127.0.0.1:"+s.address().port+"/")});setTimeout(()=>{},120000)' "$D/index.html" "$D/url" &
NODE=$!
for i in $(seq 1 50); do [ -s "$D/url" ] && break; sleep 0.1; done
URL=$(cat "$D/url")
echo "serving $URL"
AMNI_BROWSER_DIR="$D/br" "$HC" agentkit.amni -- browser "$URL" "eval:document.title" "type:#box=fishing" "click:#btn" "eval:document.getElementById('out').textContent" "snapshot" "shot:$D/page.png"
file "$D/page.png"
