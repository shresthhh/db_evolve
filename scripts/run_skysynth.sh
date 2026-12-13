#!/usr/bin/env bash
# SkySynth (SkyDiscover's agent-team mode) on one TPC-H template, headless, on the Claude plan.
#   scripts/run_skysynth.sh q07 3        # template, iteration budget
# Writes the lead's stream to results/skysynth/<t>/lead.jsonl; the evaluator logs every build/check/score
# to results/skysynth/<t>/evals.jsonl. Token use is read later from ~/.claude/projects/ (every role).
set -euo pipefail
cd "$(dirname "$0")/.."
t="$1"; iters="${2:-16}"
.toolchain/env/bin/python skysynth/make_task.py "$t" --iterations "$iters" >/dev/null
proj="$PWD/work/skysynth/$t"
[ -d "$proj/.claude/skills" ] || (cd "$proj" && bash ~/skydiscover/skydiscover/synthesize/scripts/install.sh --agent claude . >/dev/null)
out="$PWD/results/skysynth/$t"; mkdir -p "$out"
root="$PWD"
deny=$(printf '"Read(/%s/**)",' "$root/dbevolve" "$root/config" "$root/runs" "$root/results" "$root/tests" "$root/work/configs" "$root/work/refs")
settings="{\"permissions\":{\"deny\":[${deny}\"WebFetch\",\"WebSearch\"]},\"env\":{\"BASH_DEFAULT_TIMEOUT_MS\":\"3600000\",\"BASH_MAX_TIMEOUT_MS\":\"7200000\"}}"
prompt="/skysynth build the system specified in $proj/task/task.md

This run is unattended and headless: nobody will answer, so never ask the user anything; decide every open question yourself as the task's Decisions section says. Never end your turn until Phase 3 is done and run finish has exited 0 (or the run cannot continue): a headless run ends with your turn."
cd "$proj"
unset ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN ANTHROPIC_BASE_URL     # plan login, like our loop
export CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0   # wait for background roles (default stops them after 10 min)
export PATH="$HOME/skydiscover/.venv/bin:$HOME/.local/bin:$PATH"
echo "$(date -u +%FT%TZ) start $t iters=$iters" >> "$out/run.log"
claude -p "$prompt" --model claude-opus-5-5 --permission-mode bypassPermissions \
  --output-format stream-json --verbose --settings "$settings" > "$out/lead.jsonl" 2> "$out/lead.err" || echo "exit $?" >> "$out/run.log"
echo "$(date -u +%FT%TZ) end $t" >> "$out/run.log"
