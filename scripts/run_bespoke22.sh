#!/usr/bin/env bash
# Bespoke-style study: one specialist per TPC-H template, 16 experiments each, single-threaded pinned
# timing (config/bespoke1t.toml). Resumable: a finished template leaves results/bespoke22/done-<t>.
# Agents bill the Claude plan and switch to the API key as soon as the plan hits its usage limit.
# q07 and q18 (already studied at 8 threads) run last.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:$PATH"   # the claude CLI (a detached shell may not have it)
cfg=config/bespoke1t.toml
out=results/bespoke22; mkdir -p "$out"
templates=${TEMPLATES:-"q01 q02 q03 q04 q05 q06 q08 q09 q10 q11 q12 q13 q14 q15 q16 q17 q19 q20 q21 q22 q07 q18"}
export TMPDIR="$PWD/work/tmp"; mkdir -p "$TMPDIR"     # / is nearly full on this server
for t in $templates; do
  [ -f "$out/done-$t" ] && { echo "skip $t (done)"; continue; }
  echo "$(date -u +%FT%TZ) begin $t" >> "$out/progress.log"
  scfg=work/configs/b1t-$t.toml
  need=$(.toolchain/env/bin/python - "$cfg" "$t" <<'PY'
import sys
from dbevolve import bench, cli, config
c = cli.spec_config(config.load(sys.argv[1]), sys.argv[2], "b1t")   # writes work/configs/b1t-<t>.toml
cal = bench.calibration(c)
print("full" if not cal or "noise" not in cal else "ok" if sys.argv[2] in cal.get("template_noise", {}) else "template")
PY
)
  case "$need" in
    full) bin/dbe --config "$scfg" calibrate --repeats 3 ;;
    template) bin/dbe --config "$scfg" calibrate --templates "$t" --repeats 3 ;;
  esac
  bin/dbe --config $cfg specialize "$t" --prefix b1t --rounds 16
  date -u +%FT%TZ > "$out/done-$t"
  echo "$(date -u +%FT%TZ) end $t" >> "$out/progress.log"
done
