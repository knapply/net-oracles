#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for cycle
bases, minimum cycle bases, simple and chordless cycles, girth, and
find_cycle.

Simple cycles, chordless cycles, and find_cycle run on NetworkX's
multigraph of the fixture (nodes 0..n - 1, then the edges in file order,
keyed by their position); cycle bases and girth, which NetworkX refuses
for multigraphs, run on its simple graph built the same way. Encodings
follow the area's definition oracle.

    python3 oracles/cycles_networkx_oracle.py
"""

from __future__ import annotations

import sys
from itertools import islice
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA, sets_digest  # noqa: E402
import unit  # noqa: E402
from runner import objects  # noqa: E402

ORACLE = "networkx"
AREA = "cycles"
MAX_CYCLES = 200_000       # as the definition


def canonical(cycle, directed):
    c = list(cycle)
    i = c.index(min(c))
    c = c[i:] + c[:i]
    if not directed and len(c) > 2 and c[1] > c[-1]:
        c = [c[0]] + c[1:][::-1]
    return tuple(float(v) for v in c)


def multigraph(fx):
    g = (nx.MultiDiGraph if fx.directed else nx.MultiGraph)()
    g.add_nodes_from(range(fx.n))
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        g.add_edge(a, b, key=e)
    return g


def simple(fx, weighted=False):
    g = nx.DiGraph() if fx.directed else nx.Graph()
    g.add_nodes_from(range(fx.n))
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if weighted:
            w = fx.weights[e]
            if g.has_edge(a, b):
                w = min(w, g[a][b]["weight"])
            g.add_edge(a, b, weight=w)
        else:
            g.add_edge(a, b)
    return g


def basis_valid(g, cycles):
    """Every list is a cycle of g (consecutive nodes adjacent, closing edge
    included, no node repeated) and the edge sets are independent modulo 2."""
    rows = []
    index = {}
    for c in cycles:
        pairs = [(c[0], c[0])] if len(c) == 1 else list(zip(c, c[1:] + c[:1]))
        if len(set(c)) != len(c) or not all(g.has_edge(a, b) for a, b in pairs):
            return False
        mask = 0
        for a, b in pairs:
            key = (min(a, b), max(a, b))
            mask ^= 1 << index.setdefault(key, len(index))
        rows.append(mask)
    pivots = {}
    for r in rows:
        while r:
            top = r.bit_length() - 1
            if top in pivots:
                r ^= pivots[top]
            else:
                pivots[top] = r
                break
        else:
            return False
    return True


def compute(spec, fx):
    e = spec["params"]
    fn = e["fn"]
    if fn == "cycle_basis":
        return [tuple(float(v) for v in c) for c in nx.cycle_basis(simple(fx))]
    if fn in ("basis_check", "min_basis_check"):
        g = simple(fx)
        basis = nx.cycle_basis(g) if fn == "basis_check" else nx.minimum_cycle_basis(g)
        return [float(len(basis)), 1.0 if basis_valid(g, basis) else 0.0]
    if fn == "min_basis_weights":
        weighted = e.get("weighted", False) and fx.weighted
        g = simple(fx, weighted)
        out = []
        for c in nx.minimum_cycle_basis(g, weight="weight" if weighted else None):
            if len(c) == 1:
                pairs = [(c[0], c[0])]
            else:
                pairs = list(zip(c, c[1:] + c[:1]))
            out.append(sum(g[a][b]["weight"] if weighted else 1.0 for a, b in pairs))
        return out
    if fn in ("simple_cycles", "chordless_cycles"):
        gen = nx.simple_cycles if fn == "simple_cycles" else nx.chordless_cycles
        cycles = gen(multigraph(fx), length_bound=e.get("length_bound"))
        if e.get("length_bound") is None and fn == "simple_cycles":
            cycles = list(islice(cycles, MAX_CYCLES + 1))
            if len(cycles) > MAX_CYCLES:
                raise unit.Declined(f"more than {MAX_CYCLES} cycles")
        if e.get("form") == "sets_digest":
            return sets_digest(cycles)
        return [canonical(c, fx.directed) for c in cycles]
    if fn == "girth":
        gi = nx.girth(simple(fx))
        return [-2.0 if gi == float("inf") else float(gi)]
    if fn == "find_cycle":
        orient = {"original": None, "reverse": "reverse", "ignore": "ignore"}[
            e.get("orientation", "original")]
        try:
            c = nx.find_cycle(multigraph(fx), orientation=orient)
        except nx.NetworkXNoCycle:
            return [NA]
        return [(float(x[2]), 1.0 if len(x) > 3 and x[3] == "reverse" else 0.0) for x in c]
    raise ValueError(fn)


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    ospec = spec["oracles"][ORACLE]
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    if fx.name in ospec.get("undefined_on", []) or tags & set(ospec.get("undefined_when", [])):
        return None
    values = compute(spec, fx)
    return objects.of_fixture(spec, fx, values) if spec.get("object") else values


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
