"""Final, fair measurement for the SkyDiscover comparison.

For each template: every engine that was a new best-so-far in either system (db_evolve: each accepted
experiment; SkyDiscover: each candidate whose score beat all earlier ones) is re-timed against v0 in one
interleaved session, on the 8 visible bindings and on the 4 hidden bindings no system ever saw. Also
collects tokens per experiment / iteration. Writes results/skycompare/final-<t>.json.

    .toolchain/env/bin/python skycompare/final.py q07 q18
"""
from __future__ import annotations

import datetime as dt
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dbevolve import bench, config  # noqa: E402
from dbevolve.bench import Harness  # noqa: E402
from dbevolve.engine import Engine  # noqa: E402
from dbevolve.util import log, median, write_json  # noqa: E402
from dbevolve.workload import Workload  # noqa: E402

S = ROOT / "work" / "skycompare"


def _tok(u: dict) -> dict:
    """Normalise a usage record (Anthropic CLI or OpenAI/LiteLLM) to input/cached/output tokens."""
    if "prompt_tokens" in u:   # OpenAI style: prompt includes cached
        cached = (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
        return {"input": u["prompt_tokens"] - cached, "cache_read": cached, "cache_write": 0,
                "output": u.get("completion_tokens", 0)}
    return {"input": u.get("input_tokens", 0), "cache_read": u.get("cache_read_input_tokens", 0),
            "cache_write": u.get("cache_creation_input_tokens", 0), "output": u.get("output_tokens", 0)}


def _add(a: dict, b: dict) -> dict:
    return {k: a.get(k, 0) + b.get(k, 0) for k in set(a) | set(b)}


def _usage_of(raw: Path) -> dict:
    try:
        doc = json.loads(raw.read_text())
    except Exception:
        return {}
    return _tok(doc.get("usage") or {}) if isinstance(doc, dict) else {}


def ours(t: str) -> dict:
    run = ROOT / "runs" / f"bes-{t}"
    led = [json.loads(line) for line in open(run / "ledger.jsonl")]
    rows, best = [], []
    for n, rec in enumerate(led, 1):
        u: dict = {}
        for raw in sorted((run / "experiments" / rec["id"]).rglob("*.raw.json")):
            u = _add(u, _usage_of(raw))
        for raw in sorted((run / "rounds" / f"g1r{n:02d}").rglob("*.raw.json")):
            u = _add(u, _usage_of(raw))
        rows.append({"n": n, "id": rec["id"], "outcome": rec["outcome"], "title": rec.get("title", ""),
                     "cost_usd": rec.get("cost_usd", 0), "tokens": u, "candidate": rec.get("candidate")})
        if rec["outcome"] == "accepted":
            best.append({"n": n, "label": f"ours-{rec['id']}", "sha": rec["candidate"]})
    state = json.loads((run / "state.json").read_text())
    return {"rows": rows, "best": best, "cost_usd": state["cost_usd"], "api_cost_usd": state.get("api_cost_usd", 0)}


def sky(t: str) -> dict:
    ev = [json.loads(line) for line in open(S / f"sky-{t}" / "evals.jsonl")]
    calls = [json.loads(line) for line in open(S / "sky-usage.jsonl")]
    start = dt.datetime.fromisoformat(ev[0]["t"])
    end = dt.datetime.fromisoformat(ev[-1]["t"])
    calls = [c for c in calls if start <= dt.datetime.fromisoformat(c["t"]) <= end + dt.timedelta(seconds=5)]
    rows, best, top, ci = [], [], 1.0, 0
    for n, e in enumerate(ev):
        te = dt.datetime.fromisoformat(e["t"]) - dt.timedelta(seconds=e.get("seconds") or 0)
        u: dict = {}
        k = 0
        while ci < len(calls) and dt.datetime.fromisoformat(calls[ci]["t"]) <= te + dt.timedelta(seconds=2):
            u = _add(u, _tok(calls[ci]["usage"] or {}))
            ci += 1
            k += 1
        rows.append({"n": n, "stage": e["stage"], "score": e["score"], "calls": k, "tokens": u, "sha": e.get("sha")})
        if e["stage"] == "timed" and e["score"] > top:
            top = e["score"]
            best.append({"n": n, "label": f"sky-{n:02d}", "sha": e["sha"]})
    return {"rows": rows, "best": best, "calls_unassigned": len(calls) - ci}


def retime(t: str, engines: list[dict], passes: int = 4) -> dict:
    cfg = config.load(ROOT / "work" / "configs" / f"bes-{t}.toml")
    engine, wl = Engine(cfg), Workload(cfg)
    h = Harness(cfg, engine, wl)
    train, hidden = h.instances("train"), h.instances("train", heldout=True)
    shas = {"v0": engine.base_sha(), **{e["label"]: e["sha"] for e in engines}}
    labels = list(shas)
    order = [x for k in range(passes) for x in (labels if k % 2 == 0 else labels[::-1])]
    log(f"{t}: re-timing {len(labels)} engines, {passes} passes, {len(train)} visible + {len(hidden)} hidden bindings")
    r = h.interleaved(shas, order, train + hidden)
    out = {"failures": {k: len(v) for k, v in r["failures"].items() if v}, "engines": {}}
    for lab in labels:
        res = {}
        for name, insts in (("visible", train), ("hidden", hidden)):
            a = bench.template_times(r["times"]["v0"], insts)
            b = bench.template_times(r["times"][lab], insts)
            res[name] = round(math.exp(sum(math.log(a[k] / b[k]) for k in a) / len(a)), 4)
            res[name + "_ms"] = round(1000 * sum(b.values()), 1)
        res["per_binding"] = {i.id: round(median(r["times"]["v0"][i.id]) / median(r["times"][lab][i.id]), 3)
                              for i in train + hidden if r["times"][lab].get(i.id)}
        out["engines"][lab] = res
    return out


def main():
    for t in sys.argv[1:]:
        o, s = ours(t), sky(t)
        fin = retime(t, o["best"] + s["best"])
        doc = {"template": t, "ours": o, "sky": s, "final": fin}
        out = ROOT / "results" / "skycompare"
        out.mkdir(parents=True, exist_ok=True)
        write_json(out / f"final-{t}.json", doc)
        for lab, v in fin["engines"].items():
            log(f"{t} {lab:<12} visible {v['visible']:.3f}x  hidden {v['hidden']:.3f}x")


if __name__ == "__main__":
    main()
