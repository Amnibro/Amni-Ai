#!/bin/bash
export AMNI_HOME=${AMNI_HOME:-/home/anmire/ai/Amni-Ai}
BIN=$AMNI_HOME/crates/target/release/adam-train;EX=$AMNI_HOME/exports/gf17_continuum;BASE=${BASE:-$EX/rayhash_clean2_base_v18_L22_s200k_sid.npy}
while systemctl --user is-active -q adam-base-rebuild;do sleep 60;done
[ -f "$BASE" ] || { echo "base pack missing: $BASE";exit 1; }
export ARCH=vulkan VER=19 COPY=16 MR=2 MASKV=1 LATEST=1 GEN=1 GEN2=1 QT=1 LEVELS=21 HOPS=4 TERN=1 TERN_SCOPE=cell QLEV=5 CTX=256 BS=128 LOG2_ENTRIES=22 EVAL_EVERY=2000 CKPT_EVERY=10000 SYNSETS=$AMNI_HOME/data/clean2/synsets.txt WORDCOUNTS=$AMNI_HOME/data/clean2/wordcounts.txt THROTTLE_FILE=${THROTTLE_FILE:-$HOME/.local/share/amni-ascend/throttle.txt}
TAG=v19k_clean2_mix_s60k PAGES_V18=$BASE MULTI=chat6c,chat9h,chat10j STEPS=60000 LR=3e-3 LR_END=3e-4 "$BIN" > $EX/rayhash_v19k_clean2_mix_s60k.log 2>&1 || exit 2
TAG=v19k2_clean2_chat10j_s75k PAGES=$EX/rayhash_v19k_clean2_mix_s60k_sid.npy CORPUS=chat10j STEPS=15000 LR=1e-3 LR_END=1e-4 "$BIN" > $EX/rayhash_v19k2_clean2_chat10j_s75k.log 2>&1 || exit 3
echo done
