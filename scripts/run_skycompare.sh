#!/usr/bin/env bash
# SkyDiscover vs db_evolve: q07 and q18 at SF 20, 16 candidates each, Opus 5.5 for both, same evaluator.
# Two lanes at once (builds and timing still take turns through the machine lock). Resumable: a finished
# lane step is skipped; SkyDiscover resumes from its last checkpoint.
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD; S=$ROOT/work/skycompare; mkdir -p $S
step() { echo "[$(date +%H:%M:%S)] ##### $*"; }
export PATH=$HOME/.local/bin:$PATH

step "0. noise calibration (waits for one in progress)"
while pgrep -f "[c]onfig/bespoke.toml calibrate" >/dev/null; do sleep 60; done
bin/dbe --config config/bespoke.toml status >/dev/null 2>&1 || true

step "0b. LiteLLM proxy (token log: $S/sky-usage.jsonl)"
pkill -f "[l]itellm-proxy/bin/litellm"; sleep 2
SKY_USAGE_LOG=$S/sky-usage.jsonl setsid nohup skycompare/proxy.sh > work/logs/skyproxy.log 2>&1 < /dev/null &
for i in $(seq 30); do curl -s -o /dev/null http://127.0.0.1:4000/health/liveliness && break; sleep 5; done

ours() {
  for t in q07 q18; do
    if [ -f $S/ours-$t.done ]; then continue; fi
    step "ours: $t"
    bin/dbe --config config/bespoke.toml specialize $t --prefix bes --rounds 16 && touch $S/ours-$t.done
  done
}
sky() {
  for t in q07 q18; do
    if [ -f $S/sky-$t.done ]; then continue; fi
    step "skydiscover: $t"
    out=$S/sky-$t; mkdir -p $out
    ck=$(ls -d $out/out/checkpoints/checkpoint_* 2>/dev/null | sort -t_ -k2 -n | tail -1)
    # every SkyDiscover model call (including guide/paradigm calls) goes through the local proxy
    ( cd ~/skydiscover && export OPENAI_API_BASE=http://127.0.0.1:4000/v1 OPENAI_API_KEY=sk-local-skycompare \
        ANTHROPIC_API_KEY=sk-local-skycompare && DBE_CONFIG=$ROOT/work/configs/sky-$t.toml DBE_SLOT=2 DBE_SKY_LOG=$out/evals.jsonl \
      uv run skydiscover optimize $ROOT/skycompare/initial_program.txt $ROOT/skycompare/evaluator.py \
        -c $S/$t/config.yaml -o $out/out -i 16 ${ck:+--checkpoint $ck} ) && touch $S/sky-$t.done
  done
}
ours > work/logs/skycompare-ours.log 2>&1 &
A=$!
sky > work/logs/skycompare-sky.log 2>&1 &
B=$!
wait $A; echo "ours exit=$?"; wait $B; echo "sky exit=$?"
pkill -f "[l]itellm-proxy/bin/litellm"
step "done"
