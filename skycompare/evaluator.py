"""SkyDiscover evaluator shim: runs db_evolve's evaluator (dbevolve/skyeval.py) in db_evolve's own Python."""
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def evaluate(program_path):
    p = subprocess.run([str(ROOT / ".toolchain/env/bin/python"), "-m", "dbevolve.skyeval", str(program_path)],
                       cwd=ROOT, capture_output=True, text=True, env=os.environ)
    lines = [l for l in p.stdout.splitlines() if l.startswith("{")]
    if p.returncode != 0 or not lines:
        return {"combined_score": 0.0, "artifacts": {"stage": "evaluator error",
                                                     "feedback": (p.stderr or p.stdout)[-3000:]}}
    return json.loads(lines[-1])
