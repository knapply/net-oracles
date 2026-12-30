#!/usr/bin/env python3
"""The new calls of the graph-tool scripts on every committed network, beside the committed outputs of the definition or
another tool; and what graph-tool documents of a few more functions. Public documentation and answers only.

    python probe/graphtool_cells.py > graphtool_cells.txt
"""

from __future__ import annotations

import inspect
import math
import os
import pickle
import signal
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "harness" / "oracles"), str(ROOT / "harness")]

import graph_tool.all as gt  # noqa: E402
import numpy as np  # noqa: E402

import common  # noqa: E402
import unit  # noqa: E402
import graphtool_core_oracle as core  # noqa: E402
import graphtool_everyday_oracle as everyday  # noqa: E402
import graphtool_centrality_oracle as centrality  # noqa: E402

START = time.time()
DEADLINE = 11 * 60
CELL = 60
EVERYDAY = """lp_jaccard_all lp_jaccard_non_edges lp_adamic_adar_all lp_adamic_adar_non_edges
lp_resource_allocation_all lp_resource_allocation_non_edges construct_hypercube compactness compare_nmi compare_rand
compare_adjusted_rand rst_valid rst_valid_weighted""".split()
CORE = """centralization_betweenness hits_authorities_networkx hits_hubs_networkx""".split()
CENTRALITY = ["cx_percolation"]
DOCUMENTED = """seed_rng""".split()


def forked(call, seconds):
    """The answer of a call made in a process of its own, or the words of what ended it."""
    r, w = os.pipe()
    child = os.fork()
    if child == 0:
        os.close(r)
        signal.alarm(seconds)
        try:
            out = ("value", call())
        except unit.Declined as exc:
            out = ("declined", str(exc))
        except unit.Refused as exc:
            out = ("REFUSED", str(exc))
        except BaseException as exc:
            out = ("RAISED", f"{type(exc).__name__}: {exc}"[:300])
        with os.fdopen(w, "wb") as f:
            pickle.dump(out, f)
        os._exit(0)
    os.close(w)
    with os.fdopen(r, "rb") as f:
        data = f.read()
    _pid, status = os.waitpid(child, 0)
    return pickle.loads(data) if data and not status else ("ENDED", f"signal {os.WTERMSIG(status)}")


def rows_of(values, compare):
    rows = [tuple(float(x) for x in r) if isinstance(r, (list, tuple)) else (float(r),) for r in values]
    return sorted(tuple(sorted(r)) for r in rows) if compare == "sets" else rows


def beside(got, want, compare, rel, most):
    """The largest relative difference within the tolerance, or the words of the largest one outside it."""
    a, b = rows_of(got, compare), rows_of(want, compare)
    if [len(r) for r in a] != [len(r) for r in b]:
        only_a, only_b = sorted(set(a) - set(b)), sorted(set(b) - set(a))
        return 0.0, f"{len(a)} lines, not {len(b)}; here alone {only_a[:4]}; there alone {only_b[:4]}"
    worst, where, count, inside = 0.0, None, 0, 0.0
    for i, (r, s) in enumerate(zip(a, b)):
        for x, y in zip(r, s):
            if x == y or (math.isnan(x) and math.isnan(y)):
                continue
            finite = math.isfinite(x) and math.isfinite(y)
            d = abs(x - y) / max(abs(x), abs(y)) if finite else math.inf
            if finite and abs(x - y) <= most + rel * max(abs(x), abs(y)):
                inside = max(inside, d if abs(x - y) > most else 0.0)
                continue
            count += 1
            if where is None or d > worst:
                worst, where = d, (i, r, s)
    return inside, where and f"{count} numbers differ, most (relative {worst:.3g}) line {where[0]}: {where[1]} not {where[2]}"


def try_entry(module, name, spec, networks):
    seconds, same, off, far = 0.0, [], [], 0.0
    tolerance = spec["tolerance"]
    slow = (0.0, "")
    for fx in networks:
        if not common.applies(spec, fx) or fx.name in spec["oracles"].get("definition", {}).get("undefined_on", ()) and name.startswith("hits") or time.time() - START > DEADLINE:
            continue
        want = None
        for side in ["definition"] + [o for o in spec["oracles"] if o not in ("definition", "graphtool")]:
            try:
                want = common.read_values(side, fx.name, name)
            except Exception:
                want = None
            if want is not None:
                break
        t = time.time()
        kind, got = forked(lambda: module.compute(name, spec, fx), CELL)
        t = time.time() - t
        seconds += t
        slow = max(slow, (t, fx.name))
        if kind != "value":
            off.append(f"{fx.name}: {kind} {got}")
        elif got is None:
            off.append(f"{fx.name}: NONE")
        elif want is None:
            off.append(f"{fx.name}: no committed output beside it")
        else:
            inside, words = beside(got, want, spec.get("compare"), float(tolerance["rel"]), float(tolerance["abs"]))
            if not words:
                same.append(fx.name)
                far = max(far, inside)
            else:
                off.append(f"{fx.name}: DIFFERS {words[:400]}")
    print(f"\n{name}: {len(same)} equal within {tolerance} (at most {far:.2g}, relative), {seconds:.1f} s, slowest {slow[1]} {slow[0]:.1f} s", flush=True)
    for line in off:
        print("   ", line, flush=True)


def small_answers():
    def run(title, call):
        print(f"  > {title}: {forked(lambda: repr(call())[:600], 20)}", flush=True)

    none = everyday.graph_of(4, [], False)
    ring = everyday.graph_of(6, [(a, b) for a in range(6) for b in range(a)], False)

    def twice(numpy, **more):
        trees = []
        for _ in range(2):
            gt.seed_rng(3)
            if numpy:
                np.random.seed(3)
            trees.append(gt.random_spanning_tree(ring, **more).a.tolist())
        return trees[0] == trees[1], trees
    run("one seed twice, graph-tool's generator alone", lambda: twice(False))
    run("one seed twice, graph-tool's generator alone, a root given", lambda: twice(False, root=ring.vertex(0)))
    run("one seed twice, both generators", lambda: twice(True))
    for x, title in ((everyday.graph_of(3, [(0, 1), (1, 2)], False), "path"), (none, "no edges")):
        run(f"percolation_centrality, all states 0, {title}",
            lambda: gt.percolation_centrality(x, states=x.new_vp("double")).a.tolist())


def main():
    print("graph-tool", gt.__version__)
    for name in DOCUMENTED:
        f = getattr(gt, name, None)
        print("=" * 100 + f"\n{name}: " + ("does not exist" if f is None else f"{inspect.signature(f)}\n{inspect.getdoc(f)}"))
    print("=" * 100, flush=True)
    small_answers()
    manifest = common.load_manifest()
    networks = [common.load_fixture(p.name) for p in sorted(common.FIXTURES.iterdir()) if p.is_dir()]
    for module, names in ((everyday, EVERYDAY), (core, CORE), (centrality, CENTRALITY)):
        for name in names:
            try_entry(module, name, manifest[name], networks)
    print(f"\n{time.time() - START:.0f} s", "STOPPED AT THE DEADLINE" if time.time() - START > DEADLINE else "")


if __name__ == "__main__":
    main()
