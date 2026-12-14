#!/usr/bin/env bash
# SkySynth (SkyDiscover's agent-team mode) on one TPC-H template, headless, on the Claude plan.
#   scripts/run_skysynth.sh q07 3            # template, iteration budget
#   BILLING=api RESUME=1 scripts/run_skysynth.sh q07 3
#     BILLING=api: bill the API key via the gateway (~/.config/db_evolve/anthropic_{api_key,base_url}),
#     never the plan. RESUME=1: continue the run directory already under work/skysynth/<t>/.skydiscover/.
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

${RESUME:+RESUME: a run for this task already exists under $proj/.skydiscover/ (an earlier lead was stopped by a usage limit during iteration 2). Do not start a new run: resume that run directory from its persisted state (decision log, plan.md, leaderboard, checkpoints), finish the interrupted iteration and continue to the budget.

}This run is unattended and headless: nobody will answer, so never ask the user anything; decide every open question yourself as the task's Decisions section says. Never end your turn until Phase 3 is done and run finish has exited 0 (or the run cannot continue): a headless run ends with your turn."
cd "$proj"
unset ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN ANTHROPIC_BASE_URL     # plan login, like our loop
if [ "${BILLING:-plan}" = api ]; then                                 # gateway expects a bearer token
  export ANTHROPIC_BASE_URL="$(cat ~/.config/db_evolve/anthropic_base_url)"
  export ANTHROPIC_AUTH_TOKEN="$(cat ~/.config/db_evolve/anthropic_api_key)"
fi
export CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0   # wait for background roles (default stops them after 10 min)
export PATH="$HOME/skydiscover/.venv/bin:$HOME/.local/bin:$PATH"
echo "$(date -u +%FT%TZ) start $t iters=$iters billing=${BILLING:-plan} resume=${RESUME:-0}" >> "$out/run.log"
claude -p "$prompt" --model claude-opus-5-5 --permission-mode bypassPermissions \
  --output-format stream-json --verbose --settings "$settings" > "$out/lead${RESUME:+-resume}.jsonl" 2> "$out/lead${RESUME:+-resume}.err" || echo "exit $?" >> "$out/run.log"
echo "$(date -u +%FT%TZ) end $t" >> "$out/run.log"
