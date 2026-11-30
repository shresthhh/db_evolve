#!/usr/bin/env bash
# After run_sfstudy.sh: the SF x SF matrix (sfjoint and the five sfspec engines on all 110 items),
# sfjoint's TPC-DS transfer, and the audit of sfjoint's changes. Finished steps are skipped.
set -uo pipefail
cd "$(dirname "$0")/.."
C=config/tpch-sf.toml
step() { echo "[$(date +%H:%M:%S)] ##### $*"; }
if [ -f results/sfstudy/sfcross/report.json ]; then step "1. skip cross-evaluation (done)"; else
  step "1. cross-evaluate v0, sf1..sf100 engines and sfjoint on all 110 items"
  bin/dbe --config $C crosseval --prefix sfspec --also sfjoint --out sfcross || exit 1
fi
step "2. TPC-DS transfer of sfjoint"
RUNS=sfjoint scripts/run_tpcds_transfer.sh || exit 1
step "3. audit of sfjoint's accepted changes"
bin/dbe --config $C audit --run sfjoint || exit 1
step "done"
