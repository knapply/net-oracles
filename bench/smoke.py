#!/usr/bin/env python3
"""Per-tool smoke test: the tool installs, answers every measure documented for it in measures.yaml,
and produces valid rows, through both paths (one-shot run.py and the session protocol of rounds.py).
Exit 1, with a GitHub error annotation per problem, when anything documented does not come out `ok`,
comes out other than the graph says (`unequal-work`),
or comes out without the digest that proves equal work (verdict.py `work-unproven`), except where
measures.yaml says why the tool cannot give one (`no_proof`).

    python3 bench/smoke.py --tool networkx [--out DIR]
"""
import argparse
import csv
import json
import os
import subprocess
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
GRAPHS = "kron8,road8,urand8,dgnm8,dkron8"  # two directed graphs: direction handling and the triad census
# statistical-model tools: the graphs whose model lists their tasks (graphs.yaml, measures.yaml models)
MODEL_GRAPHS = {"network": "florentine,gnm50", "ergm": "florentine,gnm50", "latentnet": "florentine",
                "tergm": "sampson", "rsiena": "s50"}


def documented(meas, tool):
    ids = {i for i, m in meas["measures"].items() if tool in m.get("calls", {}) or tool.replace("_", "-") in m.get("calls", {})}
    model = {i for i in ids if meas["measures"][i].get("model")}
    return ids, bool(model)  # `load` counts only where measures.yaml documents the tool's load call


def error(tool, msg):
    print(f"::error title=bench smoke {tool}::{msg}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", required=True, help="adapter name (bench/adapters)")
    ap.add_argument("--out", default="smoke-out")
    ap.add_argument("--cache", default=os.environ.get("BENCH_CACHE", os.path.expanduser("~/.cache/net-oracles-bench")))
    a = ap.parse_args()
    meas = yaml.safe_load(open(os.path.join(HERE, "measures.yaml")))
    want, model = documented(meas, a.tool)
    os.makedirs(a.out, exist_ok=True)
    rows_csv = os.path.join(a.out, f"smoke-{a.tool}.csv")
    cells = os.path.join(a.out, f"smoke-{a.tool}.jsonl")
    for f in (rows_csv, cells, os.path.splitext(rows_csv)[0] + ".jsonl"):
        if os.path.exists(f):
            os.remove(f)
    bad = 0
    graphs = MODEL_GRAPHS.get(a.tool, GRAPHS)
    cmd = [sys.executable, os.path.join(HERE, "run.py"), "--graphs", graphs, "--tools", a.tool, "--cache", a.cache, "--out", rows_csv,
           "--budget", "240" if model else "60", "--allow-busy"]  # a smoke test asks whether the tool answers, not how fast
    if model:
        cmd += ["--suite", "statnet-small"]
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=False)
    got = {}
    if os.path.exists(rows_csv):
        for r in csv.DictReader(open(rows_csv)):
            got.setdefault(r["measure"], []).append(r)
    raw = os.path.splitext(rows_csv)[0] + ".jsonl"
    notes = {}
    if os.path.exists(raw):
        for ln in open(raw):
            d = json.loads(ln)
            if "runner" in d and d["runner"]["status"] != "ok":
                notes.setdefault(d["runner"]["measure_id"], (d.get("note") or d["runner"].get("stderr") or "")[-200:])
    for mid in sorted(want):
        label = meas["measures"][mid]["label"]
        rs = got.get(label, [])
        ok = [r for r in rs if r["status"] == "ok" and r["seconds"] and float(r["seconds"]) >= 0]
        if not ok:
            error(a.tool, f"one-shot {mid}: no ok row ({', '.join(sorted({r['status'] for r in rs})) or 'no row'}) {notes.get(mid, '')}")
            bad += 1
        elif len(ok) < len(rs):
            print(f"::warning title=bench smoke {a.tool}::one-shot {mid}: {len(rs) - len(ok)} of {len(rs)} rows not ok {notes.get(mid, '')}")
    if not model:
        cmd = [sys.executable, os.path.join(HERE, "rounds.py"), "--graphs", graphs, "--tools", a.tool, "--aa", "", "--rounds", "7",
               "--budget", "60", "--cache", a.cache, "--out", cells, "--job", "smoke", "--allow-busy"]
        print("+", " ".join(cmd), flush=True)
        subprocess.run(cmd, check=False)
        sys.path.insert(0, HERE)
        import verdict as V
        jobs, cs = V.read([cells]) if os.path.exists(cells) else ({}, [])
        V.analyse(jobs, cs, meas)
        for mid in sorted(want):
            mine = [c for c in cs if c["entry"] == mid]
            ok = [c for c in mine if c["status"] == "ok" and (mid == "load" or len(c["samples"]) >= 7)]
            if not ok:
                error(a.tool, f"session {mid}: no ok cell ({', '.join(sorted({c['status'] for c in mine})) or 'no cell'}) "
                              f"{' '.join(c.get('note', '') for c in mine)[-200:]}")
                bad += 1
            # a right answer of 0 throughout (the triangles of road8) proves nothing and is no fault of the tool
            unproven = [c["graph"]["name"] for c in mine
                        if any(f.startswith("work-unproven") and "the right answer is 0" not in f for f in c["flags"])]
            unequal = [c["graph"]["name"] for c in mine if any(f.startswith("unequal-work") for f in c["flags"])]
            if unequal:
                error(a.tool, f"session {mid}: not what the graph says on {', '.join(unequal)}")
                bad += 1
            why = ((meas["measures"][mid].get("work") or {}).get("no_proof") or {}).get(a.tool)
            if unproven and not why:
                error(a.tool, f"session {mid}: no proof of equal work on {', '.join(unproven)} (measures.yaml, `work: reference`)")
                bad += 1
            for c in mine:
                if c["flags"]:
                    print(f"::warning title=bench smoke {a.tool}::session {mid} {c['graph']['name']}: {'; '.join(c['flags'])}")
    print(f"smoke {a.tool}: {len(want)} measures documented, {bad} broken")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
