#!/bin/sh
cd "$(dirname "$0")" || exit 1
hc=${HC:-hc}
out=$(mktemp -d)
rc=0
for t in *_test.amni; do "$hc" build "$t" -o "$out/${t%.amni}" && "$out/${t%.amni}" || rc=1; done
rm -rf "$out"
exit $rc
