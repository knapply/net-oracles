#!/usr/bin/env python3
"""Whether the known silences (fuzz/known/silent.tsv) are no wider than they must be: every tool that is at hand is asked every
entry on small networks of its own, and a line under whose condition the tool does answer excuses a value that could be lost.

    python3 scripts/silences.py networks OUT            # the networks, as a fixture directory
    python3 scripts/silences.py ask OUT [SCRIPT ...]    # every script of the fuzz whose tool is installed, once on all of them
    python3 scripts/silences.py check OUT               # the lines against the answers; status 1 with a problem

The networks are all the small ones that the tags tell apart: no node to seven, each structure with no weights, whole, broken,
all 0, one 0, one below 0, all below 0, and weights that cancel. The nightly run asks the same of its random networks and of
every tool (fuzz/triage.py, wide_lines): this script finds the condition, that one keeps it.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "harness"), str(ROOT / "scripts"), str(ROOT)]
import common  # noqa: E402
import run  # noqa: E402
import triage  # noqa: E402
from generators import FuzzGraph  # noqa: E402

LIMIT, ALONE = 90, 40           # seconds for a script on many networks, on one


def path(n):
    return [(i, i + 1) for i in range(n - 1)]


def ring(n):
    return [*path(n), (n - 1, 0)]


def full(n):
    return [(i, j) for i in range(n) for j in range(i + 1, n)]


# name: (nodes, edges, the kinds of graph, the modes of the nodes)
BOTH, ONE, TWO = (False, True), (False,), (True,)
STRUCTURES = {
    "null": (0, [], BOTH, None), "node": (1, [], BOTH, None), "node-loop": (1, [(0, 0)], BOTH, None),
    "two": (2, [], BOTH, None), "two-loops": (2, [(0, 0), (1, 1)], BOTH, None), "pair": (2, [(0, 1)], BOTH, [0, 1]),
    "pair-loop": (2, [(0, 1), (1, 1)], BOTH, None), "pair-twice": (2, [(0, 1), (0, 1)], BOTH, None), "pair-back": (2, [(0, 1), (1, 0)], TWO, None),
    "three": (3, [], BOTH, None), "three-loops": (3, [(0, 0), (1, 1)], BOTH, None), "pair-and-node": (3, [(0, 1)], BOTH, None),
    "path3": (3, path(3), BOTH, [0, 1, 0]), "triangle": (3, full(3), BOTH, None), "ring3": (3, ring(3), TWO, None),
    "triangle-twice": (3, [*ring(3), (0, 1), (2, 2)], BOTH, None), "four": (4, [], BOTH, None), "matching": (4, [(0, 1), (2, 3)], BOTH, [0, 1, 0, 1]),
    "path4": (4, path(4), BOTH, [0, 1, 0, 1]), "star4": (4, [(0, 1), (0, 2), (0, 3)], BOTH, [0, 1, 1, 1]),
    "in-star4": (4, [(1, 0), (2, 0), (3, 0)], TWO, None), "ring4": (4, ring(4), BOTH, None), "k4": (4, full(4), BOTH, None),
    "pairs-back": (4, [(0, 1), (1, 0), (2, 3), (3, 2)], TWO, None), "path5": (5, path(5), BOTH, None), "path5-isolate": (6, path(5), BOTH, None),
    "ring5-chord": (5, [*ring(5), (0, 2)], BOTH, None), "k5": (5, full(5), BOTH, None), "k23": (5, [(i, j) for i in (0, 1) for j in (2, 3, 4)], BOTH, [0, 0, 1, 1, 1]),
    "bow": (5, [(0, 1), (1, 2), (2, 0), (2, 3), (3, 4), (4, 2)], BOTH, None), "bow-loops": (5, [(0, 1), (1, 2), (2, 0), (2, 3), (3, 4), (4, 2), (3, 4), (1, 1)], BOTH, None),
    "two-triangles": (6, [*ring(3), (3, 4), (4, 5), (5, 3)], BOTH, None), "tailed": (7, [*ring(4), (3, 4), (4, 5), (2, 0), (5, 6)], BOTH, None),
    "tree7": (7, [(0, 1), (0, 2), (1, 3), (1, 4), (2, 5), (2, 6)], BOTH, None), "barbell": (7, [(0, 1), (1, 2), (2, 0), (2, 3), (3, 4), (4, 5), (5, 6), (6, 4)], ONE, None),
    "mixed7": (7, [(0, 1), (1, 2), (2, 0), (2, 3), (3, 4), (4, 3), (4, 5), (0, 6), (5, 6), (1, 5)], TWO, None),
    "strong6": (6, [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0), (2, 0), (4, 1), (1, 4)], TWO, None),
}
WEIGHTS = {
    "": None, "whole": [1, 3, 2, 5, 4, 7, 6, 9, 8, 10], "broken": [0.5, 1.25, 2.7, 0.3, 1.1, 0.9, 3.3, 0.7, 2.2, 1.9], "zero": [0], "one-zero": [2, 0, 1, 3, 2, 1, 4],
    "one-below": [2, -1, 3, 1, 4, 2, 5], "below": [-1, -2.5, -3], "cancel": [1, -1],
}


def networks() -> dict[str, FuzzGraph]:
    out = {}
    for name, (n, edges, kinds, types) in STRUCTURES.items():
        for directed in kinds:
            for w, cycle in WEIGHTS.items():
                if cycle and not edges:
                    continue
                ws = [float(cycle[i % len(cycle)]) for i in range(len(edges))] if cycle else None
                out[f"{name}{'-dir' if directed else ''}{'--' + w if w else ''}"] = FuzzGraph(n, edges, directed, ws, types)
    return out


def write(out: Path) -> None:
    for name, g in networks().items():
        run.write_fixture(out / "graphs", name, g, "scripts/silences.py")


def ask(out: Path, names: list[str]) -> None:
    """Runs the scripts; OUT/ran/SCRIPT.json holds which cells it answers, why the others have no value and where it ended in an error; the values are deleted. A script that breaks
    or does not end on a set of networks is asked its parts, down to the one network that stops it."""
    from run_oracles import CPU_KERNEL, interpreter
    (out / "ran").mkdir(parents=True, exist_ok=True)
    every = sorted(p.name for p in (out / "graphs").iterdir())
    for script in sorted((s for g in run.groups().values() for s in g), key=lambda s: names.index(s.name) if s.name in names else -1):
        book = out / "ran" / f"{script.name}.json"
        if names and script.name not in names or not names and (book.exists() or "definition" in script.name):
            continue
        cmd, _why = interpreter(script)
        if cmd is None:
            continue
        own = run.ORACLE_RE.search(script.read_text(encoding="utf-8")) if script.suffix == ".py" else None
        values = tempfile.TemporaryDirectory()        # only which cells it answers is kept
        env = dict(os.environ, NETORACLES_GOLDEN_DIR=values.name, NETORACLES_SKIP_DECLARED="1", PYTHONHASHSEED="0",
                   OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", NETORACLES_BUILD_DIR=values.name + "/build", **CPU_KERNEL)
        env.pop("NETORACLES_MANIFEST_ONLY", None)
        said, errors, stopped, todo, away = [], [], [], [every[i::8] for i in range(8)], ""
        wrote = defaultdict(lambda: defaultdict(list))
        while todo and not away:
            part = todo.pop()
            with tempfile.TemporaryDirectory() as d:
                for g in part:
                    os.symlink(out / "graphs" / g, Path(d) / g)
                code, text = run.run_bounded([*cmd, str(script)], {**env, "NETORACLES_FIXTURES_DIR": d}, LIMIT if len(part) > 1 else ALONE)
            for tool in filter(Path.is_dir, Path(values.name).iterdir()):
                for f in tool.glob("*/*.csv"):
                    wrote[tool.name][f.stem].append(f.parent.name)
                shutil.rmtree(tool)
            lines = text.splitlines()
            errors += [[m.group(1), m.group(2), m.group(3)] for m in map(run.CELL_ERROR.match, lines) if m]
            said += [[m.group(3), m.group(2) or (own.group(1) if own else ""), m.group(4), f"{m.group(1)}: {m.group(5)}"]
                     for m in map(run.CELL_DECLINED.match, lines) if m]
            if code == 3:
                away = run.tail_of(text)
            elif code != 0 and not run.cell_errors(text)[1]:
                if len(part) == 1:
                    stopped.append([part[0], "time limit" if code is None else run.tail_of(text)[-200:]])
                else:
                    todo += [x for x in (part[i::6] for i in range(6)) if x]
        book.write_text(json.dumps({"away": away, "said": said, "errors": errors, "stopped": stopped, "wrote": wrote}))
        values.cleanup()
        print(script.name, away or f"{len(said)} reasons, {len(errors)} errors, {len(stopped)} stops", flush=True)


def record(out: Path) -> dict:
    """What the scripts said and where they ended, as the triage reads it of a night (fuzz/run.py status.json)."""
    ran = {}
    for p in sorted((out / "ran").glob("*.json")):
        r = json.loads(p.read_text())
        if not r["away"]:
            ran[p.name.removesuffix(".json")] = {
                "declined": [{"entry": e, "oracle": o, "graph": g, "tail": x} for e, o, g, x in r["said"]],
                "errors": [{"entry": e, "graph": g, "tail": x} for e, g, x in r["errors"]]
                + [{"graph": g, "tail": x} for g, x in r["stopped"] if x != "time limit"],
                "timeouts": [g for g, x in r["stopped"] if x == "time limit"]}
    return ran


def held(out: Path) -> tuple[dict, dict]:
    """The lines against the answers: triage.silence of the networks, and {(tool, entry): its silent networks}."""
    silences, ran = triage.load_silences(), record(out)
    areas = {e: a for a, entries in common.load_manifest_by_area().items() for e in entries}
    metas = {p.name: json.loads((p / "meta.json").read_text()) for p in sorted((out / "graphs").iterdir())}
    words = triage.words_of(ran)
    for g, meta in metas.items():
        meta["untrue"] = triage.untrue(words.get(g, set()), out / "graphs" / g, meta)
        meta["met"] = triage.conditions_met(silences, out / "graphs" / g, meta)
        meta["ties"] = len((out / "graphs" / g / "edges.csv").read_text().split()) - 1
    answers = defaultdict(set)
    for p in (out / "ran").glob("*.json"):
        for o, by in json.loads(p.read_text())["wrote"].items():
            for e, on in by.items():
                answers[o, e] |= set(on)
    here, wrote, quiet = {o for o, _e in answers}, defaultdict(set), []
    for e, spec in common.load_manifest().items():
        for o, block in spec["oracles"].items():
            if o in ("definition", "published") or "/" in o or not triage.scripts_of(o, areas[e], ran, here):
                continue
            for g, meta in metas.items():
                if g in answers[o, e]:
                    wrote[o, e].add(g)
                elif triage.applies(spec, meta) and not triage.undefined(block or {}, g, triage.tags_of(meta)):
                    quiet.append((g, e, o))
    res = triage.silence(quiet, wrote, metas, silences, ran, areas, set(), here)
    silent = defaultdict(set)
    for r in res["silent_rows"]:
        if r["how"] in ("silent", "never"):
            silent[r["tool"], r["entry"]].add(r["graph"])
    return res, {"silent": silent, "wrote": wrote, "metas": metas, "lines": silences[1]}


def check(out: Path) -> int:
    """The lines against the answers of `ask`: one that is too wide, a silence and an error on no line fail; a line for a silence that no
    network here shows is printed, since the networks that show it may be others."""
    res, saw = held(out)
    bad = [f"{w['list']}: {w['tool']} {w['entry']} when {','.join(w['when'])}: the tool answers on {w['count']} networks, e.g. {w['graphs'][0]}"
           for w in res["wide"]]
    bad += [f"{s['tool']} {s['entry']}: {s['how']} on {s['count']} networks and on no line, e.g. {s['graphs'][0]} {' '.join(s.get('why', []))}"
            for s in res["silences"] if s["status"] != "known" and s["how"] != "never"]
    for s in res["silences"]:       # a tool that is here in part, or in another version than the lock's: no fault of a line
        if s["status"] != "known" and s["how"] == "never":
            print(f"nothing at all here: {s['tool']} {s['entry']}")
    bad += sorted({f"{r['script']} {r['entry']}: an error on no line, e.g. on {r['graph']}: {r['output']}" for r in res["stops"] if r["status"] != "known"})
    for (o, e), rows in sorted(saw["lines"].items()):
        for r in rows if (o, e) in saw["wrote"] else ():
            on = {g for g in saw["silent"].get((o, e), ()) if triage.meets(r, triage.shown(saw["metas"][g]), saw["metas"][g]["n"])}
            if not on:
                print(f"no silence here: {o} {e} when {','.join(sorted(r['when']))} from {r['min_n']} nodes")
    print("\n".join(bad))
    print(f"{len(saw['metas'])} networks, {sum(map(len, saw['wrote'].values()))} values of {len(saw['wrote'])} (tool, entry), {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    what, where = sys.argv[1:2], Path(sys.argv[2]) if len(sys.argv) > 2 else None
    if where is None or what not in (["networks"], ["ask"], ["check"]):
        raise SystemExit(__doc__)
    raise SystemExit(write(where) if what == ["networks"] else ask(where, sys.argv[3:]) if what == ["ask"] else check(where))
