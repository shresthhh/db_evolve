#!/usr/bin/env bash
# Final fair re-timing of every best-so-far engine of both systems, visible and hidden bindings.
set -uo pipefail
cd "$(dirname "$0")/.."
echo "[$(date +%H:%M:%S)] ##### final re-timing"
.toolchain/env/bin/python skycompare/final.py q07 q18
echo "[$(date +%H:%M:%S)] ##### done"
