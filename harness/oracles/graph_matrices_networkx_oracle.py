#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for graph
matrices and the Fiedler vector (see the area's definition oracle for the
encodings). Each fixture is read as a Graph or DiGraph, or a multigraph
when it has parallel edges; weighted variants pass weight="weight" and the
others weight=None (the Bethe Hessian always reads "weight", so the
unweighted variant builds the graph without weights).

    python3 oracles/graph_matrices_networkx_oracle.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import networkx as nx
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402  (no value: written NA)
from common import applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "graph_matrices"
# The start vector of NetworkX's TraceMIN iteration (algebraic_connectivity, fiedler_vector) is
# random; with a seed a rerun on the same machine gives the same digits. The values are checked
# against the definition oracle's dense eigendecomposition, not against a replay of this seed.
SEED = 1
GAP = 1e-6
# Entries at most this fraction of the largest |entry| count as zero when
# the Fiedler vector's sign is chosen (the entry's SIGN_TIE).
SIGN_TIE = 1e-9


def signed(v):
    """Unit vector whose first entry above SIGN_TIE times the largest
    |entry| is negative."""
    x = v / np.linalg.norm(v)
    top = np.abs(x).max()
    first = next((e for e in x if abs(e) > SIGN_TIE * top), 0.0)
    return -x if first > 0 else x
# The Fiedler vector is solved with TraceMIN's direct (LU) inner solve to a residual of 1e-12.
# The default tracemin_pcg stops at 1e-8, which leaves entries up to residual / eigengap from the
# eigenvector, and its iterates follow the BLAS kernel, so two runner CPUs wrote vectors 3e-4 apart
# (relative) from the same seed; its normalized iteration also never returned on four fixtures.
# With the LU solve every fixture converges, within 1e-11 of the dense eigenvector.
FIEDLER_METHOD, FIEDLER_TOL = "tracemin_lu", 1e-12


def build(fx, weighted=True, edge_out=None):
    pairs = list(zip(fx.src, fx.tgt))
    keys = {p if fx.directed else frozenset(p) for p in pairs}
    multi = len(keys) < len(pairs)
    cls = {(True, True): nx.MultiDiGraph, (True, False): nx.DiGraph,
           (False, True): nx.MultiGraph, (False, False): nx.Graph}[(fx.directed, multi)]
    g = cls()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(pairs):
        if weighted and fx.weighted:
            k = g.add_edge(a, b, weight=fx.weights[i])
        else:
            k = g.add_edge(a, b)
        if edge_out is not None:
            edge_out.append((a, b, k) if multi else (a, b))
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


def enc(M):
    return [float(x) for x in np.asarray(M, dtype=float).ravel()]      # NaN written nan


def compute(fx, e):
    fn = e["fn"]
    w = "weight" if e.get("weighted") else None
    edges = []
    G = build(fx, bool(e.get("weighted")), edges)
    if fn == "gm_adjacency":
        return enc(nx.adjacency_matrix(G, weight=w).toarray())
    if fn == "gm_laplacian":
        f = nx.normalized_laplacian_matrix if e.get("normalized") else nx.laplacian_matrix
        return enc(f(G, weight=w).toarray())
    if fn == "gm_incidence":
        # Columns in the fixture's edge order (the entry's).
        return enc(nx.incidence_matrix(G, edgelist=edges, oriented=bool(e.get("oriented")),
                                       weight=w).toarray())
    if fn == "gm_bethe_hessian":
        if G.number_of_edges() == 0:
            raise unit.Refused("without edges the r passed to NetworkX is 0 / 0")
        # r is passed: the papers' regularizer sqrt(sum d^2 / sum d - 1) (Le and Levina 2015). The
        # function's default leaves the square root out (finding F136), so its default matrix is
        # the Bethe Hessian at another r, and what NetworkX contributes here is the matrix at the r
        # the entry names.
        deg = [d for _v, d in G.degree()]
        r = math.sqrt(sum(d * d for d in deg) / sum(deg) - 1)
        return enc(nx.bethe_hessian_matrix(summed(G) if G.is_multigraph() else G, r=r).toarray())
    if fn == "gm_modularity":
        with np.errstate(divide="ignore", invalid="ignore"):
            f = nx.directed_modularity_matrix if fx.directed else nx.modularity_matrix
            return enc(f(summed(G), weight="weight") if G.is_multigraph() else f(G, weight=w))
    if fn == "gm_fiedler":
        if fx.n < 2:
            return [NA]
        norm = bool(e.get("normalized"))
        # algebraic_connectivity and fiedler_vector are not implemented for
        # directed graphs; NetworkX's own preprocessing (which
        # spectral_ordering applies to them) gives the undirected graph
        # whose Laplacian NetworkX reads (spectral_ordering reads the
        # attribute "weight" that the preprocessing writes).
        prep = nx.linalg.algebraicconnectivity._preprocess_graph
        if fx.directed:
            G, w = prep(G, w), "weight"
        if e.get("output", "value") == "value":
            return [nx.algebraic_connectivity(G, weight=w, normalized=norm, tol=1e-10,
                                              method="tracemin_lu", seed=SEED)]
        P = prep(G, w)
        if not nx.is_connected(P):
            return [NA]
        L = nx.laplacian_matrix(P).toarray()
        if norm:
            h = 1 / np.sqrt(np.diag(L))
            L = h[:, None] * L * h[None, :]
        vals, vecs = np.linalg.eigh(L)
        if fx.n > 2 and not vals[2] - vals[1] > GAP * max(1.0, abs(vals[2])):
            return [NA]
        x = np.asarray(nx.fiedler_vector(G, weight=w, normalized=norm, tol=FIEDLER_TOL,
                                         method=FIEDLER_METHOD, seed=SEED))
        # The vector is defined up to sign. NetworkX makes its first entry
        # negative, which leaves the sign to rounding when that entry is
        # zero; the entry's rule (first entry above 1e-9 of the largest
        # negative) is applied to the exact eigenvector, and NetworkX's
        # vector (accurate to about 1e-11) takes the sign that agrees with it.
        if float(np.dot(x, signed(vecs[:, 1]))) < 0:
            x = -x
        return list(x)
    if fn == "gm_class_matrix":
        return enc(nx.attr_matrix(G, edge_attr="weight" if e.get("weighted") else None,
                                  node_attr=lambda v: v % 3, rc_order=[0, 1, 2]))
    if fn == "gm_aperiodic":
        try:
            return [1.0 if nx.is_aperiodic(G) else 0.0]
        except nx.NetworkXException:
            return [NA]      # NetworkX's own answer: "Graph is not strongly connected.", "Graph has no nodes."
    raise ValueError(fn)


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    e = spec["params"]
    return compute(fx, e)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
