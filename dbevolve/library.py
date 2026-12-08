"""Change library (plan A): every change accepted in any run, applied alone to v0 and timed on every item.

No agents. For each accepted experiment, the diff from its base to its candidate (one change,
possibly a few commits) is applied to v0 in a scratch slot and committed under the tag
dbe/library/<label>. Changes that do not apply alone (they build on an earlier change) are listed
as skipped. Identical changes found by several runs are timed once.

The variants are timed in batches, each batch interleaved with v0 and a second copy of v0 as its
noise control, on every split, so each batch report gives every change's speedup on every item.
Batches resume: a batch with a report is not timed again.

Output: results/<results_dir>/library/changes.json and batch-NN/ reports; `matrix()` joins them.
"""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

from . import report
from .bench import Harness
from .engine import GIT_ID, Engine
from .loop import Run
from .util import log, read_json, sh, write_json

SKIP_RUNS = ("dry", "pilot", "merge-")


def _runs(cfg) -> list[str]:
    return sorted(p.name for p in cfg.runs.glob("*")
                  if (p / "ledger.jsonl").exists() and not p.name.startswith(SKIP_RUNS))


def _diff(engine: Engine, base: str, cand: str) -> str:
    """The full patch, unstripped (Engine.git strips output, which corrupts a patch's last line)."""
    return sh(["git", "diff", "--binary", base, cand], cwd=engine.repo)[1]


def _patch_id(engine: Engine, base: str, cand: str) -> str:
    diff = _diff(engine, base, cand)
    p = subprocess.run(["git", "patch-id", "--stable"], input=diff, text=True, capture_output=True,
                       cwd=engine.repo)
    return (p.stdout.split() or [""])[0]


def collect(cfg, engine: Engine, runs: list[str] | None = None) -> list[dict]:
    """Every accepted change, oldest run first, with duplicates (same patch) marked."""
    out, seen = [], {}
    for rid in runs or _runs(cfg):
        run = Run(cfg, rid)
        for rec in run.ledger:
            if rec.get("outcome") != "accepted" or not rec.get("candidate"):
                continue
            pid = _patch_id(engine, rec["base"], rec["candidate"])
            label = f"{rid}.{rec['id']}"
            c = {"label": label, "run": rid, "id": rec["id"], "title": rec.get("title", ""),
                 "base": rec["base"], "candidate": rec["candidate"], "patch_id": pid}
            if pid and pid in seen:
                c["same_as"] = seen[pid]
            else:
                seen[pid] = label
            out.append(c)
    return out


def make_variants(cfg, engine: Engine, changes: list[dict]) -> list[dict]:
    """Apply each (non-duplicate) change alone to v0; record the variant sha or why it was skipped."""
    v0 = engine.base_sha()
    slot = engine.slot(1)
    for c in changes:
        if c.get("same_as") or c.get("sha"):
            continue
        c.pop("skipped", None)  # retried: an earlier version of this tool marked changes wrongly
        tag = f"dbe/library/{c['label']}"
        have = engine.git("rev-parse", "--verify", "--quiet", f"{tag}^{{commit}}", check=False)
        if have:
            c["sha"] = have
            continue
        engine.checkout(slot, v0)
        diff = _diff(engine, c["base"], c["candidate"])
        p = subprocess.run(["git", "apply", "--3way", "--index", "-"], input=diff, text=True,
                           capture_output=True, cwd=slot)
        if p.returncode != 0:
            sh(["git", "reset", "--hard", "-q"], cwd=slot, check=False)
            c["skipped"] = "does not apply to v0 alone (builds on an earlier change)"
            log(f"{c['label']}: skipped, {c['skipped']}")
            continue
        sh(["git", *GIT_ID, "commit", "-q", "-m", f"library {c['label']}: {c['title']}"], cwd=slot)
        c["sha"] = engine.git("rev-parse", "HEAD", cwd=slot)
        engine.git("tag", "-f", tag, c["sha"])
    return changes


def run(cfg, engine: Engine, h: Harness, batch_size: int = 8, runs: list[str] | None = None) -> Path:
    out = cfg.results / "library"
    out.mkdir(parents=True, exist_ok=True)
    path = out / "changes.json"
    changes = read_json(path) or collect(cfg, engine, runs)
    write_json(path, changes)
    changes = make_variants(cfg, engine, changes)
    write_json(path, changes)
    # build every variant first; one that compiles only with an earlier change is set aside
    for c in changes:
        if c.get("sha") and not c.get("skipped") and not engine.artifact(c["sha"]).exists():
            try:
                engine.binary(c["sha"], log_file=cfg.work / "logs" / f"library-{c['label']}.log")
            except RuntimeError:
                c["skipped"] = "does not build on v0 alone (uses code from an earlier change)"
                log(f"{c['label']}: skipped, {c['skipped']}")
            write_json(path, changes)
    # batch membership is fixed once assigned, so finished batches stay valid when the list changes
    for bdir in sorted(out.glob("batch-*/report.json")):
        n = int(bdir.parent.name.split("-")[1])
        for lab in json.loads(bdir.read_text())["versions"]:
            for c in changes:
                if c["label"] == lab:
                    c["batch"] = n
    todo = [c for c in changes if c.get("sha") and not c.get("skipped")]
    nxt = max([c.get("batch", -1) for c in changes] + [-1]) + 1
    free = [c for c in todo if "batch" not in c]
    for i, c in enumerate(free):
        c["batch"] = nxt + i // batch_size
    write_json(path, changes)
    dup = sum(1 for c in changes if c.get("same_as"))
    skip = sum(1 for c in changes if c.get("skipped"))
    log(f"library: {len(changes)} accepted changes; {len(todo)} to time, {dup} duplicates, {skip} do not apply or build alone")
    v0 = engine.base_sha()
    for n in sorted({c["batch"] for c in todo}):
        bdir = out / f"batch-{n:02d}"
        if (bdir / "report.json").exists():
            continue
        batch = [c for c in todo if c["batch"] == n]
        log(f"library batch {n}: {', '.join(c['label'] for c in batch)}")
        report.write(h, {"v0": v0, **{c["label"]: c["sha"] for c in batch}}, bdir)
    m = matrix(cfg)
    log(f"library: matrix of {len(m['changes'])} changes x {len(m['items'])} items written")
    return out


def matrix(cfg) -> dict:
    """Join the batch reports: speedup of every change on every item (v0 time / variant time),
    each against the v0 of its own batch, plus that batch's noise."""
    out = cfg.results / "library"
    changes = {c["label"]: c for c in read_json(out / "changes.json") or []}
    cells, noise, items = {}, {}, set()
    for rep_path in sorted(out.glob("batch-*/report.json")):
        rep = json.loads(rep_path.read_text())
        base = {k: t for s in rep["versions"]["v0"]["splits"].values() for k, t in s["templates"].items()}
        items |= set(base)
        for lab, v in rep["versions"].items():
            if lab == "v0":
                continue
            t = {k: x for s in v["splits"].values() for k, x in s["templates"].items()}
            cells[lab] = {k: round(base[k] / t[k], 4) for k in base if k in t}
            noise[lab] = rep["noise"]
            if v.get("failures"):
                cells[lab]["_failures"] = len(v["failures"])
    m = {"items": sorted(items), "changes": cells, "noise": noise,
         "meta": {k: {x: c.get(x) for x in ("run", "id", "title", "same_as", "skipped")} for k, c in changes.items()}}
    write_json(out / "matrix.json", m)
    return m


def reach(m: dict, threshold: float = 1.05) -> dict[str, dict]:
    """Per change: items it speeds up or slows down by more than `threshold`, and its geomean."""
    out = {}
    for lab, row in m["changes"].items():
        sp = {k: x for k, x in row.items() if not k.startswith("_")}
        if not sp:
            continue
        out[lab] = {"geomean": math.exp(sum(map(math.log, sp.values())) / len(sp)),
                    "faster": sorted(k for k, x in sp.items() if x >= threshold),
                    "slower": sorted(k for k, x in sp.items() if x <= 1 / threshold),
                    "queries_faster": sorted({k.split("@")[0] for k, x in sp.items() if x >= threshold})}
    return out
