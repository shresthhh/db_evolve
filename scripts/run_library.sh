#!/usr/bin/env bash
# Plan A: the change library. Every accepted change from every run, applied alone to v0 and timed on
# all 110 (query, size) items. No agents. Resumes: finished batches are skipped.
set -uo pipefail
cd "$(dirname "$0")/.."
step() { echo "[$(date +%H:%M:%S)] ##### $*"; }
step "1. collect changes, make variants, time them in batches"
bin/dbe --config config/tpch-sf.toml library || exit 1
step "done"
