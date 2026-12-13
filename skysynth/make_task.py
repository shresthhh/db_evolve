"""Write a SkySynth task for one TPC-H template: specialise DuckDB v1.5.6 for it, starting from its
source tree. The benchmark and the shipped test are db_evolve's evaluator (dbevolve.skyeval in tree
mode): the same gates and timing our loop and SkyDiscover's Optimize mode were scored with.

Run with db_evolve's Python from the project root:
    .toolchain/env/bin/python skysynth/make_task.py q07 --iterations 16
It writes work/skysynth/<t>/ (the Claude Code project SkySynth runs in, with task/ inside).
"""
from __future__ import annotations

import argparse
import os
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dbevolve import cli, config, loop  # noqa: E402
from dbevolve.bench import Harness  # noqa: E402
from dbevolve.engine import Engine  # noqa: E402
from dbevolve.workload import Workload  # noqa: E402

TASK = """---
domain: analytical sql engine
---
# Task: specialise DuckDB v1.5.6 for TPC-H query template {template}

Make one family of analytical queries run faster by changing the C++ source of DuckDB v1.5.6, an
existing analytical SQL engine. **Do not build a system from scratch: the candidate is the whole
DuckDB source tree, changed.** The engine must stay a correct general-purpose SQL engine.

Paths below are absolute. This run is unattended: nobody will answer questions (see "Decisions").

## Starting point
- `{v0tree}`: the DuckDB v1.5.6 source tree, unmodified (no .git). Seed the candidate with
  `cp -a {v0tree} <run>/synthesis/impl` (this replaces bootstrap mode: there is no interface to
  write; the interface is SQL). `synthesis/impl/` must always be a complete DuckDB source tree.
- Never build inside `synthesis/impl/` (checkpoints copy it). Build with `evaluator/build.sh`.
- The reference system is DuckDB v1.5.6 itself: a git clone pinned at the tag `v1.5.6` is at
  `{refclone}`. Use it (symlink it into `specification/sources/duckdb`) instead of cloning
  anything; do not fetch other systems from the network.
- The trusted reference implementation is the unmodified tree above; its built binary is
  `{v0bin}`.

## Workload and score
- TPC-H at scale factor {sf:g} (about {sf:g} GB), {threads} threads, data in DuckDB's own format.
- Score: speedup of the candidate over unmodified DuckDB on template {template}, geomean over {n}
  parameter bindings (below), interleaved A/B timing. 1.0 = no change; higher is better
  (`direction: max`).
- `SKYDISCOVER_IMPL=<tree> bash {evaluator}/score.sh` builds the candidate, runs every correctness
  check, then times it; it prints one JSON line last: `combined_score` is the score,
  `artifacts.feedback` explains it (per-binding speedups, or why it scored 0). A first build takes
  about 15 minutes, later ones are incremental; checks and timing take several more minutes.
- Held-out draw: hidden extra bindings of the same template are timed after the run, by the
  organisers, to check that the speedup holds for parameter values the run has not seen.

## Correctness (pass/fail, never part of the score)
A candidate scores 0 if it: edits files outside {editable} (or under {forbidden}); changes more
than {max_lines} lines in total against v1.5.6; mentions the benchmark (table, column or literal
values) in engine code; fails to build; returns any different result on the visible or hidden
bindings, on other data, or on the other 21 TPC-H templates; or breaks a generic SQL test suite.

{scope}

## Tools ({evaluator})
- `SKYDISCOVER_IMPL=<tree> bash build.sh [out]`: build only (incremental); copies the `duckdb`
  shell binary to `out` (default `<tree>/../duckdb-candidate`). Prints JSON; errors in `feedback`.
- `bash run_sql.sh <duckdb binary> <file.sql | -c "SQL">`: run SQL on the SF {sf:g} database,
  read-only, holding the machine lock so it never overlaps a timing run. Use it for profiling
  (`EXPLAIN ANALYZE`) and for tests.
- `tests/test.sh`: the suite. It ships one test, `dbevolve_gates.sh` (every correctness check
  above, through the organisers' evaluator; admit it with `validate_test.py --seed`). Tests you
  add are `.sh` files beside it that exit 0 on pass, run against `$SKYDISCOVER_IMPL`.
- Builds, checks and timing share one machine lock and one build slot, so they run one at a
  time: never run two of these scripts in parallel, and expect to wait for the lock.
- Do not read `{forbidden_read}`: they hold the organisers' framework, including the hidden
  bindings.

## The template ({template}): visible bindings

{queries}

## Profile of unmodified DuckDB on binding 0 (EXPLAIN ANALYZE)

```
{profile}
```

## Decisions
- Budget: **{iterations} iterations** (already chosen; do not ask). Run iterations until the count
  is reached, then Phase 3.
- Answer every property question yourself from this task and the reference source, or with its
  declared default, recording it with `--by ai`. Never ask the user anything.
- Skip the knowledge-base builder (no network) and record `skip (reason: unattended, no network)`.
"""

SCORE = """#!/usr/bin/env bash
# Score $SKYDISCOVER_IMPL (a DuckDB source tree) with db_evolve's evaluator: build, correctness, timing.
set -euo pipefail
: "${{SKYDISCOVER_IMPL:?set SKYDISCOVER_IMPL to the candidate source tree}}"
impl="$(realpath "$SKYDISCOVER_IMPL")"
{pre}cd {root}
export DBE_CONFIG={cfg} DBE_SLOT=2 DBE_SKY_LOG={log}
exec flock {slotlock} {py} -m dbevolve.skyeval {mode} "$impl" {extra}
"""

RUN_SQL = """#!/usr/bin/env bash
# Run SQL on the SF {sf:g} TPC-H database, read-only, under the machine lock.
#   run_sql.sh <duckdb binary> file.sql      or      run_sql.sh <duckdb binary> -c "SELECT ..."
set -euo pipefail
bin="$1"; shift
exec flock {machlock} "$bin" -readonly {db} -c "SET threads={threads}" "$@"
"""

TEST_SH = """#!/usr/bin/env bash
# Run the tests in this directory against $SKYDISCOVER_IMPL. bash test.sh [file...]; exit 0 iff all pass.
set -uo pipefail
cd "$(dirname "$0")"
: "${SKYDISCOVER_IMPL:?set SKYDISCOVER_IMPL to the candidate source tree}"
tests=("$@"); [ ${#tests[@]} -eq 0 ] && tests=($(ls *.sh | grep -v '^test.sh$'))
rc=0
for t in "${tests[@]}"; do
  if bash "$t"; then echo "PASS $t"; else echo "FAIL $t"; rc=1; fi
done
exit $rc
"""

GATES = """#!/usr/bin/env bash
# Every correctness check of the organisers' evaluator (build, path policy, audit, results on visible
# and hidden bindings, other data, the other 21 templates, generic SQL suite). Exit 0 iff all pass.
set -uo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
out="$(bash "$here/check.sh")" || {{ echo "$out"; exit 1; }}
echo "$out" | tail -1 | {py} -c 'import json,sys; r=json.loads(sys.stdin.read()); print(r["artifacts"]["stage"], "-", r["artifacts"]["feedback"]); sys.exit(0 if r["combined_score"] > 0 else 1)'
"""


def write(p: Path, text: str, exe: bool = False):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    if exe:
        p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("template")
    ap.add_argument("--iterations", type=int, default=16)
    ap.add_argument("--config", default="config/bespoke.toml")
    a = ap.parse_args()
    t = a.template
    base = ROOT / "work" / "skysynth"
    proj = base / t
    ev = proj / "task" / "evaluator"
    cfg = cli.spec_config(config.load(ROOT / a.config), t, "syn")
    engine, wl = Engine(cfg), Workload(cfg)
    h = Harness(cfg, engine, wl)
    v0 = engine.base_sha()

    # The pinned reference clone and the plain source tree the candidate starts from (shared).
    ref, tree = base / "duckdb-ref", base / "duckdb-v1.5.6"
    if not ref.exists():
        subprocess.run(["git", "clone", "-q", "--no-checkout", str(cfg.work / "duckdb"), str(ref)], check=True)
        subprocess.run(["git", "-C", str(ref), "checkout", "-q", v0], check=True)
        subprocess.run(["git", "-C", str(ref), "tag", "-f", "v1.5.6", v0], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(ref), "remote", "remove", "origin"], check=True)
    if not tree.exists():
        tree.mkdir(parents=True)
        subprocess.run(f"git -C {ref} archive {v0} | tar -x -C {tree}", shell=True, check=True)
        subprocess.run(["find", str(tree), "-type", "l", "-delete"], check=True)   # checkpoints refuse symlinks
    v0bin = engine.binary(v0, slot_n=2)

    train = h.instances("train")
    with h.session(v0, "main") as s:
        profile = loop.explain_analyze(s, train[0].sql, limit=12000)
    from dbevolve import data
    dbfile = data.db_path(cfg, wl, v0, "main")
    e = cfg["engine"]
    queries = "\n\n".join(f"Binding {i.index}:\n```sql\n{i.sql.strip()}\n```" for i in train)
    py = ROOT / ".toolchain" / "env" / "bin" / "python"
    log = ROOT / "results" / "skysynth" / t / "evals.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    slotlock = base / "slot2.lock"
    forbidden_read = ", ".join(str(ROOT / d) for d in ("dbevolve", "config", "runs", "results", "tests", "work/configs", "work/refs"))
    write(proj / "task" / "task.md", TASK.format(
        template=t, v0tree=tree, refclone=ref, v0bin=v0bin, sf=cfg["datasets"]["main"]["scale_factor"],
        threads=cfg["bench"]["threads"], n=len(train), evaluator=ev, editable=", ".join(e["editable_paths"]),
        forbidden=", ".join(e["forbidden_paths"]), max_lines=e["max_diff_lines"], scope=loop.scope_text(cfg),
        forbidden_read=forbidden_read, queries=queries, profile=profile, iterations=a.iterations))
    common = dict(root=ROOT, cfg=cfg.path, log=log, slotlock=slotlock, py=py)
    write(ev / "score.sh", SCORE.format(mode="--tree", extra="", pre="", **common), True)
    write(ev / "check.sh", SCORE.format(mode="--tree-tests", extra="", pre="", **common), True)
    write(ev / "build.sh", SCORE.format(mode="--tree-build", extra='"$out"',
                                        pre='out="$(realpath -m "${1:-$impl/../duckdb-candidate}")"\n', **common), True)
    write(ev / "run_sql.sh", RUN_SQL.format(sf=cfg["datasets"]["main"]["scale_factor"], machlock=cfg.work / ".machine.lock",
                                            db=dbfile, threads=cfg["bench"]["threads"]), True)
    write(ev / "tests" / "test.sh", TEST_SH, True)
    write(ev / "tests" / "dbevolve_gates.sh", GATES.format(py=py), True)
    print(proj)


if __name__ == "__main__":
    main()
