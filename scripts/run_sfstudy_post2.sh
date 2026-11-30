#!/usr/bin/env bash
# TPC-DS transfer and audit of the SF100 specialist, the best engine in the SF x SF comparison.
set -uo pipefail
cd "$(dirname "$0")/.."
step() { echo "[$(date +%H:%M:%S)] ##### $*"; }
step "1. TPC-DS transfer of sfspec-sf100"
RUNS=sfspec-sf100 scripts/run_tpcds_transfer.sh || exit 1
step "2. audit of sfspec-sf100's accepted changes"
bin/dbe --config config/tpch-sf.toml audit --run sfspec-sf100 || exit 1
step "done"
