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
are sources. The graph is the fixture's, its edges in their order, an undirected edge as such. graph-tool enters
an undirected self-loop twice (Newman's convention, documented), where the entries enter it once: on an undirected
network with self-loops its adjacency, modularity, transition, normalized Laplacian and PageRank matrices are those
of its own reading, which the manifest names (harness/manifest/readings.yaml, *_as_graphtool). The normalized
Laplacian has 1 on the diagonal at a loop: graph-tool writes D and not D - A there. It puts a 2 in the loop's
column of the incidence matrix, as the manifest declares; the signless Laplacian, whose diagonal leaves the loop
out, is not asked for on graphs with loops. The counts between classes are corr_hist's, which meets an undirected
edge from both ends: it gets each edge as one arc, because the entry counts an edge within a class once.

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


def as_it_is(fx, directed: bool | None = None):
    return network(fx, list(zip(fx.src, fx.tgt, weights(fx))), fx.directed if directed is None else directed)


def rows(m) -> list[float]:
    """The tool's matrix transposed (rows are sources), row by row. The modularity matrix comes as
    a linear operator: its columns are its products with the unit vectors."""
    a = np.asarray(m.toarray() if hasattr(m, "toarray") else m @ np.eye(m.shape[1]), dtype=float)
    return [float(x) for x in a.T.ravel()]


def arc_graph_operator(fx):
    """The cells (row, column, value) of hashimoto(), numbered as the entry numbers the arcs. An undirected edge e has
    the rows 2e and 2e + 1, the first of them the direction from its smaller node to its larger one (measured; the
    documentation gives no order), where the entry's first is the edge as given."""
    m = gt.hashimoto(as_it_is(fx)[0], csr=False)

    def arc(i):
        i = int(i)
        return i if fx.directed or fx.src[i // 2] <= fx.tgt[i // 2] else i ^ 1
    return m.shape, [(arc(i), arc(j), float(x)) for i, j, x in zip(m.row, m.col, m.data)]


def compute(variant: str, spec: dict, fx):
    e = spec["params"]
    fn, kind = e["fn"], e.get("kind")
    weighted = bool(e.get("weighted"))
    if fx.n == 0:
        raise unit.Declined("no nodes")
    if fn == "gm_adjacency" or kind == "adjacency":
        g, w = as_it_is(fx)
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
        g, w = as_it_is(fx)
        if not fx.src or (weighted and math.fsum(w.a) == 0):
            raise unit.Declined("the weights add up to 0: 0/0, which graph-tool fills with zeros")
        return rows(gt.modularity_matrix(g, weight=w if weighted else None))
    if kind == "transition":
        g, w = as_it_is(fx)
        return rows(gt.transition(g, weight=w if weighted else None))
    if (fn == "gm_laplacian" and e.get("normalized")) or kind == "normalized_laplacian":
        g, w = as_it_is(fx)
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
        return sorted((float(i), float(j)) for i, j, _x in arc_graph_operator(fx)[1])
    if kind == "non_backtracking" and not e.get("stat"):
        shape, ones = arc_graph_operator(fx)
        cells = {(i, j): x for i, j, x in ones}
        size = range(shape[0])
        return [cells.get((i, j), 0.0) for i in size for j in size]     # one zero, not one per cell: a quarter of the memory
    if fn == "nxp_google":
        g, w = as_it_is(fx)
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
