"""Write SkyDiscover's task for one template: the system message (what db_evolve's agents are told, plus the
edit-script format, the query bindings and a v0 profile) and the SkyDiscover config.

Run with db_evolve's Python from the project root:
    .toolchain/env/bin/python skycompare/make_task.py q07 --iterations 16 --out work/skycompare/q07
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dbevolve import cli, config, loop, skyeval  # noqa: E402
from dbevolve.bench import Harness  # noqa: E402
from dbevolve.engine import Engine  # noqa: E402
from dbevolve.workload import Workload  # noqa: E402

SYSTEM = """You are improving the C++ source of DuckDB v1.5.6 (an analytical SQL engine) so that one family
of queries runs faster. You do not write a program from scratch: your "program" is an EDIT SCRIPT that
is applied to the DuckDB source tree, built (release build), checked and timed.

The codebase you can read with your tools IS the DuckDB v1.5.6 source tree the script is applied to.
Ignore any instruction to make the program self-contained or not to use the codebase: the edits are
applied inside that codebase, so use and change its code freely. Copy FIND blocks exactly from it.

{format}

## Goal and score

Workload: TPC-H at scale factor {sf:g} (about {sf:g} GB), {threads} threads, data loaded into DuckDB's own
format. The score is the speedup of the edited engine over unmodified DuckDB on the query template
below, over {n} parameter bindings (geomean; interleaved A/B timing; 1.0 = no change, higher is better).
Hidden extra bindings of the same template are used afterwards to check that the speedup holds for
parameter values you have not seen.

A candidate scores 0 if it: edits files outside {editable} (or under {forbidden}); changes more
than {max_lines} lines; mentions the benchmark (table, column or literal values) in engine code; fails to
build; returns any different result on the visible or hidden bindings, on other data, or on the other
21 TPC-H templates; or breaks a generic SQL test suite.

{scope}

## The template ({template}): visible bindings

{queries}

## Profile of unmodified DuckDB on binding 0 (EXPLAIN ANALYZE)

```
{profile}
```
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("template")
    ap.add_argument("--iterations", type=int, default=16)
    ap.add_argument("--out", required=True)
    ap.add_argument("--config", default="config/bespoke.toml")
    ap.add_argument("--search", default="adaevolve")
    a = ap.parse_args()
    out = (ROOT / a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    cfg = cli.spec_config(config.load(ROOT / a.config), a.template, "sky")
    engine, wl = Engine(cfg), Workload(cfg)
    h = Harness(cfg, engine, wl)
    train = h.instances("train")
    v0 = engine.base_sha()
    with h.session(v0, "main") as s:
        profile = loop.explain_analyze(s, train[0].sql, limit=12000)
    queries = "\n\n".join(f"Binding {i.index}:\n```sql\n{i.sql.strip()}\n```" for i in train)
    e = cfg["engine"]
    system = SYSTEM.format(format=skyeval.FORMAT, sf=cfg["datasets"]["main"]["scale_factor"],
                           threads=cfg["bench"]["threads"], n=len(train), editable=", ".join(e["editable_paths"]),
                           forbidden=", ".join(e["forbidden_paths"]), max_lines=e["max_diff_lines"],
                           scope=loop.scope_text(cfg), template=a.template, queries=queries, profile=profile)
    (out / "system_message.txt").write_text(system)

    ref = engine.slot(3)            # a clean v0 tree for SkyDiscover's read_file/search tools
    engine.checkout(ref, v0)
    import json   # noqa: PLC0415  (JSON is valid YAML; no yaml package needed)
    conf = {
        "max_iterations": a.iterations,
        "checkpoint_interval": 1,
        "log_level": "INFO",
        "llm": {"models": [{"name": "claude-opus-5-5", "weight": 1.0,   # per model, or SkyDiscover sends claude-* to Anthropic
                            "api_base": "http://127.0.0.1:4000/v1", "api_key": "sk-local-skycompare"}],
                "api_base": "http://127.0.0.1:4000/v1", "api_key": "sk-local-skycompare",
                "temperature": 0.7, "max_tokens": 32000, "timeout": 1800, "retries": 3, "retry_delay": 30},
        "search": {"type": a.search, "num_context_programs": 4, "database": {"random_seed": 42}},
        "prompt": {"system_message": system},
        "evaluator": {"timeout": 4 * 3600, "max_retries": 1, "cascade_evaluation": False, "file_suffix": ".txt"},
        "diff_based_generation": False,
        "max_solution_length": 200000,
        "max_parallel_iterations": 1,
        "agentic": {"enabled": True, "codebase_root": str(ref), "max_steps": 40, "per_step_timeout": 600,
                    "overall_timeout": 3600, "max_context_chars": 800000, "max_file_chars": 80000,
                    "max_search_results": 50, "max_files_read": 40, "repo_map_max_depth": 3,
                    "allowed_extensions": [".cpp", ".hpp", ".h", ".c", ".txt", ".md", ".py", ".json", ".cmake"]},
    }
    (out / "config.yaml").write_text(json.dumps(conf, indent=2) + "\n")
    print(f"wrote {out}/system_message.txt ({len(system)} chars) and config.yaml; {len(train)} bindings")


if __name__ == "__main__":
    main()
