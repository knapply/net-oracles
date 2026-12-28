#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for
`graph_eigenvectors` (manifest/eigenvectors.yaml): a second source for the
matrices whose eigenpairs only the definition oracle computed. The matrix
comes from NetworkX's own builders, the eigenpairs from SciPy's MRRR solver
(scipy.linalg.eigh, driver "evr"), which is not the divide-and-conquer
routine numpy.linalg.eigh calls for the definition oracle:

  modularity            nx.modularity_matrix (A - k k' / 2m)
  normalized_laplacian  nx.normalized_laplacian_matrix (a zero row for a node
                        of zero degree)
  signless_laplacian    nx.laplacian_matrix + 2 nx.adjacency_matrix (L + 2A =
                        D + A)

Each fixture is read as a Graph, or a MultiGraph when it has parallel edges
(they add up; for the modularity matrix, which takes no multigraph, they are
one edge with the sum of their weights; an undirected loop is one diagonal entry of A, as in the
entry). Encoding as in the manifest: eigenvalues, a 1 or 0 per
eigenpair for a simple eigenvalue (judged on the full spectrum of the same
matrix), then each eigenvector, unit length and signed by its largest entry,
or NA entries (no value) for a repeated eigenvalue.

    python3 oracles/eigenvectors_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx
import numpy as np
import scipy
import scipy.linalg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402  (no value: written NA)
import unit  # noqa: E402
from eigen_terms import of_fixture  # noqa: E402

ORACLE = "networkx"
AREA = "eigenvectors"
GAP = 1e-8
SIGN_TIE = 1e-6


def build(fx, weighted):
    pairs = list(zip(fx.src, fx.tgt))
    multi = len({frozenset(p) for p in pairs}) < len(pairs)
    g = nx.MultiGraph() if multi else nx.Graph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(pairs):
        g.add_edge(a, b, weight=fx.weights[i] if weighted and fx.weighted else 1.0)
    return g


def summed(multi):
    """The multigraph with one edge per pair, its weight the sum of the parallel edges' (1 each without
    weights): the same matrix, for the functions that take no multigraph."""
    g = nx.DiGraph() if multi.is_directed() else nx.Graph()
    g.add_nodes_from(multi)
    for a, b, w in multi.edges(data="weight", default=1.0):
        if g.has_edge(a, b):
            g[a][b]["weight"] += w
        else:
            g.add_edge(a, b, weight=w)
    return g


def matrix(fx, kind, weighted):
    g = build(fx, weighted)
    nodes = list(range(fx.n))
    if kind == "modularity":
        if g.number_of_edges() == 0:
            return unit.nothing("no edge: the modularity matrix is 0 / 0")
        if g.is_multigraph():
            g = summed(g)
        return np.asarray(nx.modularity_matrix(g, nodelist=nodes, weight="weight"), dtype=float)
    if kind == "normalized_laplacian":
        return nx.normalized_laplacian_matrix(g, nodelist=nodes, weight="weight").toarray()
    if kind == "signless_laplacian":
        lap = nx.laplacian_matrix(g, nodelist=nodes, weight="weight").toarray()
        adj = nx.adjacency_matrix(g, nodelist=nodes, weight="weight").toarray()
        return lap + 2 * adj
    return None


def signed(v):
    v = v / np.linalg.norm(v)
    largest = np.abs(v).max()
    first = int(np.nonzero(np.abs(v) >= largest * (1 - SIGN_TIE))[0][0])
    return -v if v[first] < 0 else v


def eigenpairs(fx, e):
    if fx.n == 0:
        return []
    m = matrix(fx, e["kind"], bool(e.get("weighted")))
    if m is None:
        return []
    n = fx.n
    count = min(int(e.get("count", 2)), n)
    vals, vecs = scipy.linalg.eigh(m, driver="evr")
    order = list(range(n)) if e.get("end", "smallest") == "smallest" else list(range(n - 1, -1, -1))
    tol = GAP * of_fixture(fx, e)      # NetworkX's matrix may hold rounding for 0
    chosen = order[:count]
    values = [float(vals[i]) for i in chosen]
    simple = [0 if any(abs(vals[i] - vals[j]) <= tol for j in range(n) if j != i) else 1
              for i in chosen]
    out = values + [float(s) for s in simple]
    for i, flag in zip(chosen, simple):
        out += [float(x) for x in signed(vecs[:, i])] if flag else [NA] * n
    return out


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    if unit.declared_undefined(spec["oracles"][ORACLE], fx):
        return None
    return eigenpairs(fx, spec["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
