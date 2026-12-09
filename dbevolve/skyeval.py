"""SkyDiscover comparison: score one SkyDiscover candidate with the db_evolve gates and timing.

SkyDiscover evolves a single text file. Here that file is an *edit script* for the DuckDB source tree
(any editable file, option A of the comparison plan). The script is applied to v0 in its own slot,
committed, and then goes through exactly what a db_evolve candidate goes through, minus the review
agent (which is part of db_evolve, not of the shared evaluator): path policy, static audit, build,
correctness on every visible and hidden binding plus the shadow data and other templates, the
generic SQL suite, then interleaved timing against v0 on the visible bindings.

Environment: DBE_CONFIG (the per-template config), DBE_SKY_LOG (jsonl of every evaluation),
DBE_SLOT (slot number, default 2; db_evolve's loop uses slot 0).
"""
from __future__ import annotations

import json
import math
import os
import re
import time
from pathlib import Path

from . import bench, config, gates
from .bench import Harness
from .engine import GIT_ID, Engine
from .session import EngineError
from .util import median, sh
from .workload import Workload

FORMAT = """Edit script format. Each edit names one file (path relative to the DuckDB source root) and an
exact block of its current text to replace:

@@@ FILE src/execution/operator/join/physical_hash_join.cpp
@@@ FIND
<exact lines copied from the file at v1.5.6; must occur exactly once>
@@@ REPLACE
<the new lines>
@@@ END

Repeat the block for more edits, in any files. To create a new file, leave FIND empty. Edits to the
same file apply in order. A script with no edits is the unmodified engine (speedup 1.0)."""

_BLOCK = re.compile(r"^@@@ FILE (?P<path>\S+)\s*\n@@@ FIND\n(?P<find>.*?)^@@@ REPLACE\n(?P<repl>.*?)^@@@ END\s*$",
                    re.S | re.M)


def parse(text: str) -> list[tuple[str, str, str]]:
    return [(m["path"], m["find"], m["repl"]) for m in _BLOCK.finditer(text)]


def apply(slot: Path, edits: list[tuple[str, str, str]]) -> str | None:
    """Apply the edits; return an error message, or None."""
    root = slot.resolve()
    for n, (path, find, repl) in enumerate(edits, 1):
        f = (slot / path).resolve()
        if root not in f.parents:
            return f"edit {n}: path {path} is outside the source tree"
        if not find.strip():
            if f.exists():
                return f"edit {n}: FIND is empty but {path} already exists (empty FIND creates a new file)"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(repl)
            continue
        if not f.exists():
            return f"edit {n}: {path} does not exist"
        text = f.read_text()
        k = text.count(find)
        if k != 1:
            return f"edit {n}: the FIND block occurs {k} times in {path} (it must occur exactly once)"
        f.write_text(text.replace(find, repl, 1))
    return None


def _log(rec: dict) -> None:
    p = os.environ.get("DBE_SKY_LOG")
    if p:
        with open(p, "a") as f:
            f.write(json.dumps(rec) + "\n")


def evaluate(program_path: str) -> dict:
    t0 = time.time()
    text = Path(program_path).read_text()
    rec: dict = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "program_chars": len(text)}

    def done(score: float, stage: str, feedback: str, **extra) -> dict:
        rec.update(score=score, stage=stage, seconds=round(time.time() - t0, 1), **extra)
        _log(rec)
        return {"combined_score": score, "speedup": score, "artifacts": {"stage": stage, "feedback": feedback[:6000]}}

    edits = parse(text)
    rec["edits"] = len(edits)
    if not edits:
        if "@@@ FILE" in text:
            return done(0.0, "parse", "The script mentions @@@ FILE but no block parsed.\n\n" + FORMAT)
        return done(1.0, "unchanged", "No edits: this is the unmodified engine (speedup 1.0).")

    cfg = config.load(os.environ["DBE_CONFIG"])
    engine, wl = Engine(cfg), Workload(cfg)
    h = Harness(cfg, engine, wl)
    v0 = engine.base_sha()
    slot = engine.slot(int(os.environ.get("DBE_SLOT", "2")))
    engine.checkout(slot, v0)
    err = apply(slot, edits)
    if err:
        return done(0.0, "apply", err + "\n\n" + FORMAT)
    engine.git("add", "-A", cwd=slot)
    if not engine.git("diff", "--cached", "--name-only", cwd=slot):
        return done(1.0, "unchanged", "The edits change nothing: this is the unmodified engine (speedup 1.0).")
    sh(["git", *GIT_ID, "commit", "-q", "-m", "skydiscover candidate"], cwd=slot)
    cand = engine.git("rev-parse", "HEAD", cwd=slot)
    rec["sha"] = cand
    diff = engine.diff(v0, cand)
    rec["diff_lines"] = diff.count("\n")

    pp = gates.path_policy(engine, v0, cand)
    if pp:
        return done(0.0, "path policy", "\n".join(f"- {p}" for p in pp))
    sa = gates.static_audit(diff, wl.audit_patterns())
    if sa:
        return done(0.0, "static audit", "Engine code must not mention the workload.\n"
                    + "\n".join(f"- {p}" for p in sa[:20]))
    ok, out, binary = engine.build(slot, slot.name, cfg.work / "logs" / f"sky-build-{cand[:12]}.log")
    if not ok:
        return done(0.0, "build", out)
    engine.store(cand, binary)
    try:
        c = gates.correctness(h, cand)
    except EngineError as e:
        return done(0.0, "correctness", f"The engine could not load the benchmark data: {e}")
    if not c["ok"]:
        lines = [f"- {f['instance']} on dataset `{f['dataset']}`: {f['reason']}" for f in c["visible"][:15]]
        lines += [f"- {n} failure(s) on {what} (hidden; no details are given)" for what, n in c["hidden"].items()]
        return done(0.0, "correctness", "Results differ from the original engine.\n" + "\n".join(lines))
    sm = gates.smoke(h, cand)
    if sm:
        return done(0.0, "generic SQL suite", "Queries on an unrelated schema no longer match:\n"
                    + "\n".join(f"- {s}" for s in sm[:10]))

    train = h.instances("train")
    r = h.interleaved({"A": v0, "B": cand}, h.b["ab_order"], train)
    if r["failures"]["B"]:
        return done(0.0, "timing", f"{len(r['failures']['B'])} wrong or failed result(s) during timing runs")
    ta, tb = bench.template_times(r["times"]["A"], train), bench.template_times(r["times"]["B"], train)
    sp = {t: ta[t] / tb[t] for t in ta if tb.get(t)}
    score = math.exp(sum(map(math.log, sp.values())) / len(sp))
    per = {i.id: round(median(r["times"]["A"][i.id]) / median(r["times"]["B"][i.id]), 3)
           for i in train if r["times"]["A"].get(i.id) and r["times"]["B"].get(i.id)}
    fb = (f"Speedup over unmodified DuckDB: {score:.3f}x (mean time over {len(train)} parameter bindings, "
          f"v0 {1000 * sum(ta.values()):.0f} ms, candidate {1000 * sum(tb.values()):.0f} ms).\n"
          + "Per binding: " + ", ".join(f"{k} {v:.2f}x" for k, v in per.items()))
    return done(round(score, 4), "timed", fb, per_binding=per)


if __name__ == "__main__":   # SkyDiscover runs in its own Python; it calls this and reads one JSON line
    import sys
    print(json.dumps(evaluate(sys.argv[1])))
