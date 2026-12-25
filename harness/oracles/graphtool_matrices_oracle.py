#!/usr/bin/env python3
# oracle-env: graph-tool
# oracle-entries: graphtool in graph_matrices spectral_matrices nx_power
"""Golden values from graph-tool's spectral module (Peixoto 2014, `peixoto2014graphtool`): the
adjacency, modularity, transition, normalized and signless Laplacian and incidence matrices, and the
edge counts between classes of vertices (corr_hist), a
second tool for the matrices NetworkX and the definition write with the same conventions.
graph-tool is run as a black box (LGPL: only its public documentation is read), with the calls
written in each entry's `graphtool` block.

    $NETORACLES_ORACLE_ENVS/graph-tool/bin/python oracles/graphtool_matrices_oracle.py

graph-tool writes the arc j -> i at row i, column j; every matrix is transposed here, so that rows
are sources. Two readings of a fixture:

  arcs       a directed graph with an arc for every arc, two arcs (one each way) for every
             undirected edge and one arc for an undirected self-loop. The adjacency, modularity,
             transition and normalized Laplacian matrices are taken from it: an undirected graph is then its symmetric
             digraph, whose matrices are the undirected ones, and a self-loop is entered once.
             graph-tool's own undirected graph enters a loop twice (Newman's convention), which
             differs from the entries on graphs with loops and nowhere else. The normalized Laplacian
             still has 1 on the diagonal at a loop: graph-tool writes D and not D - A there.
  as it is   the fixture's edges in its order, undirected edges as such: the signless
             Laplacian and the incidence matrix. graph-tool puts a 2 in the loop's column of the incidence
             matrix, so its answer differs on graphs with loops, as the manifest declares; the
             signless Laplacian, whose diagonal leaves the loop out, is not asked for on them.

The incidence matrix of the entry is unsigned: the edges are read without direction. The signless
Laplacian D + A is graph-tool's documented (r^2 - 1) I - r A + D at r = -1.
"""

from __future__ import annotations

import math
import sys

import graph_tool.all as gt
import numpy as np

from tool_common import cell_of, has_loops, weights  # noqa: I001  (puts the harness on the path)
import unit  # noqa: E402

ORACLE = "graphtool"
AREA = ("graph_matrices", "spectral_matrices", "nx_power")
gt.openmp_set_num_threads(1)


def network(fx, arcs: list[tuple[int, int, float]], directed: bool):
    g = gt.Graph(directed=directed)
    g.add_vertex(fx.n)
    w = g.new_ep("double")
    if arcs:
        g.add_edge_list(arcs, eprops=[w])
    return g, w


def as_arcs(fx):
    out = []
    for a, b, w in zip(fx.src, fx.tgt, weights(fx)):
        out.append((a, b, w))
        if not fx.directed and a != b:
            out.append((b, a, w))
    return network(fx, out, True)


def as_it_is(fx, directed: bool):
    return network(fx, list(zip(fx.src, fx.tgt, weights(fx))), directed)


def rows(m) -> list[float]:
    """The tool's matrix transposed (rows are sources), row by row. The modularity matrix comes as
    a linear operator: its columns are its products with the unit vectors."""
    a = np.asarray(m.toarray() if hasattr(m, "toarray") else m @ np.eye(m.shape[1]), dtype=float)
    return [float(x) for x in a.T.ravel()]


def arc_graph_operator(fx):
    """hashimoto() of the digraph whose arc 2e is edge e as given and 2e + 1 its reverse (directed: arc e is
    edge e), a self-loop of an undirected graph two arcs: the operator is indexed by the arcs' own numbers."""
    arcs = []
    for a, b in zip(fx.src, fx.tgt):
        arcs.append((a, b, 1.0))
        if not fx.directed:
            arcs.append((b, a, 1.0))
    g, _w = network(fx, arcs, True)
    return gt.hashimoto(g, csr=False)


def compute(variant: str, spec: dict, fx):
    e = spec["params"]
    fn, kind = e["fn"], e.get("kind")
    weighted = bool(e.get("weighted"))
    if fx.n == 0:
        raise unit.Declined("no nodes")
    if fn == "gm_adjacency" or kind == "adjacency":
        g, w = as_arcs(fx)
        return rows(gt.adjacency(g, weight=w if weighted else None))
    if fn == "gm_class_matrix":
        g, w = as_it_is(fx, True)           # each edge one arc: counted once within a class
        t = g.new_vp("int", vals=[v % 3 for v in range(fx.n)])
        bins = [np.arange(4)] * 2
        m = np.asarray(gt.corr_hist(g, t, t, bins=bins, weight=w if weighted else None)[0], dtype=float)
        if not fx.directed:
            m = m + m.T - np.diag(np.diag(m))       # an edge between classes in both cells
        return [float(x) for x in m.ravel()]
    if fn == "gm_modularity" or kind == "modularity":
        g, w = as_arcs(fx)
        if not fx.src or (weighted and math.fsum(w.a) == 0):
            raise unit.Declined("the weights add up to 0: 0/0, which graph-tool fills with zeros")
        return rows(gt.modularity_matrix(g, weight=w if weighted else None))
    if kind == "transition":
        g, w = as_arcs(fx)
        return rows(gt.transition(g, weight=w if weighted else None))
    if (fn == "gm_laplacian" and e.get("normalized")) or kind == "normalized_laplacian":
        g, w = as_arcs(fx)
        return rows(gt.laplacian(g, deg="out", norm=True, weight=w if weighted else None))
    if kind == "signless_laplacian" and not has_loops(fx):
        g, w = as_it_is(fx, fx.directed)
        return rows(gt.laplacian(g, deg="out", weight=w if weighted else None, r=-1))
    if fn == "gm_bethe_hessian":
        if not fx.src or has_loops(fx):
            return None
        g, w = as_it_is(fx, False)
        d = [0] * fx.n
        for a, b in zip(fx.src, fx.tgt):
            d[a] += 1
            d[b] += 1
        r = math.sqrt(sum(x * x for x in d) / sum(d) - 1)       # given: the default is never below 1 (F408)
        return rows(gt.bethe_hessian(g, r=r, weight=w if weighted else None))
    if kind == "non_backtracking" and e.get("form") == "ones":
        m = arc_graph_operator(fx)
        return sorted((float(i), float(j)) for i, j in zip(m.row, m.col))
    if kind == "non_backtracking" and not e.get("stat"):
        m = arc_graph_operator(fx)
        cells = {(int(i), int(j)): float(x) for i, j, x in zip(m.row, m.col, m.data)}
        size = range(m.shape[0])
        return [cells.get((i, j), 0.0) for i in size for j in size]     # one zero, not one per cell: a quarter of the memory
    if fn == "nxp_google":
        g, w = as_arcs(fx)
        return rows(gt.pagerank_matrix(g, damping=0.85))
    if (fn == "gm_incidence" or kind == "incidence") and not e.get("oriented") and not weighted:
        g, _w = as_it_is(fx, False)
        m = gt.incidence(g).toarray()
        return [float(x) for x in np.asarray(m, dtype=float).ravel()]
    return None


def version() -> str:
    return f"graph-tool {gt.__version__}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
