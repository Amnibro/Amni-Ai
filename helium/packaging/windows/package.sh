#!/bin/sh
set -e
cd "$(dirname "$0")/../.."
o=${1:-/tmp/amni-ai-win}
rm -rf "$o"; mkdir -p "$o/Amni-Ai"
for p in agentkit:amni-ai amem/amem:amni-amem; do
	"${HC:-hc}" build "${p%%:*}.amni" -o "$o/${p#*:}.c" >/dev/null
	x86_64-w64-mingw32-gcc -O2 -fwrapv -w -I"${HRT:?set HRT to the dir holding hrt.h}" "$o/${p#*:}.c" -o "$o/Amni-Ai/${p#*:}.exe" -lm -static -Wl,--stack,67108864
done
if curl -sfL "https://www.sqlite.org/${SQLITE_ZIP:-2026/sqlite-dll-win-x64-3540100}.zip" -o "$o/sqlite.zip"; then
	unzip -q -o "$o/sqlite.zip" sqlite3.dll -d "$o/Amni-Ai"
else
	gh release download agentkit-2026.12.10 -R Amnibro/Amni-Ai -p Amni-Ai-windows-x64.zip -D "$o" --clobber
	unzip -q -j -o "$o/Amni-Ai-windows-x64.zip" Amni-Ai/sqlite3.dll -d "$o/Amni-Ai"
	rm -f "$o/Amni-Ai-windows-x64.zip"
fi
cp packaging/windows/install.ps1 packaging/windows/README.txt "$o/Amni-Ai/"
(cd "$o" && zip -qr Amni-Ai-windows-x64.zip Amni-Ai)
echo "$o/Amni-Ai-windows-x64.zip"
