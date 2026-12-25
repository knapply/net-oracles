#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for graph
matrices and spectra (manifest/spectral_matrices.yaml).

Matrices: the functions of graph_matrices_networkx_oracle.py (adjacency,
Laplacian, normalized Laplacian, incidence, modularity). Spectra:
nx.adjacency_spectrum (real parts), nx.laplacian_spectrum,
nx.normalized_laplacian_spectrum and nx.modularity_spectrum, sorted
increasing. Fixtures with parallel edges are read as multigraphs.

Second sources for the matrices NetworkX has no function for, each through
NetworkX's own builders:

  signless      L + 2A from nx.laplacian_matrix and nx.adjacency_matrix
                (L = D - A, so L + 2A = D + A, a loop once as in A)
  transition    nx.stochastic_graph of the directed reading (each arc
                divided by its tail's total weight; a row without weight
                stays 0), as nx.to_numpy_array
  non_backtracking  the line graph of the arcs (nx.line_graph of the
                MultiDiGraph with arc 2e = source -> target and 2e + 1 the
                reverse of an undirected edge e) less its backtracking
                pairs u -> v -> u; with form: ones, the positions (row,
                column) of its ones, sorted, from the line graph's edges
                (no dense matrix, so it runs on the largest fixtures too)
  ihara         [sign, log |det|] of det(I - uB) at u = 0.1, 0.2 (0 and -inf
                where it is 0, decided in whole numbers) with B the
                non-backtracking matrix above: the left side of the
                Ihara-Bass formula, whose right side the definition oracle
                computes from A and D
  signless spectrum  through the line graph: for a simple network the
                unoriented incidence matrix M has M M^T = D + A and
                M^T M = 2I + A(L(G)), which share their nonzero
                eigenvalues; D + A has one zero eigenvalue per bipartite
                component (nx.is_bipartite), the rest are the largest
                eigenvalues of 2 + nx.adjacency_spectrum(nx.line_graph(G))

    python3 oracles/spectral_matrices_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import graph_matrices_networkx_oracle as gmn  # noqa: E402
from spectral_matrices_definition_oracle import determinant_is_zero  # noqa: E402 (arithmetic on any matrix)
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "spectral_matrices"
CAPI = {"adjacency": ("gm_adjacency", {}), "laplacian": ("gm_laplacian", {}),
        "normalized_laplacian": ("gm_laplacian", {"normalized": True}),
        "incidence": ("gm_incidence", {}),
        "oriented_incidence": ("gm_incidence", {"oriented": True}),
        "modularity": ("gm_modularity", {})}


U_VALUES = (0.1, 0.2)
U_INVERSE = (10, 5)     # 1 / u, whole


def arcs(fx):
    """(tail, head) of the arcs in the entry's numbering."""
    out = []
    for a, b in zip(fx.src, fx.tgt):
        out.append((a, b))
        if not fx.directed:
            out.append((b, a))
    return out


def non_backtracking_pairs(fx):
    """(i, j) for every edge x -> y of nx.line_graph of the arcs with y not going back to x's
    tail, in the line graph's own edge order; the number of arcs."""
    arc = arcs(fx)
    d = nx.MultiDiGraph()
    d.add_nodes_from(range(fx.n))
    index = {}
    for i, (a, b) in enumerate(arc):
        index[(a, b, d.add_edge(a, b))] = i
    pairs = [(index[x], index[y]) for x, y in nx.line_graph(d).edges() if y[1] != x[0]]
    return pairs, len(arc)


def non_backtracking(fx):
    pairs, k = non_backtracking_pairs(fx)
    B = np.zeros((k, k))
    for i, j in pairs:
        B[i, j] = 1.0
    return B


def non_backtracking_ones(fx):
    """The positions of the ones of non_backtracking (row, then column, increasing), without the
    dense matrix: the line graph's pairs sorted. Not deduplicated, so a pair the line graph gave
    twice would show as a repeated line."""
    return sorted(non_backtracking_pairs(fx)[0])


def surely_regular(M):
    """Whether no change of M by a relative 8 k eps in each row makes it singular: such a change is at most 8 k eps
    |M| (Frobenius), and one that makes M singular is at least 1 / |M^-1|. Then the sign that floating point gives
    is right and the determinant is not 0. A factor of 2 covers the rounding of the inverse, which on a singular
    M is of the size 1 / eps or does not exist. The elimination in whole numbers takes over 20 minutes on the 5,584
    arcs of real_small_senate_month, this 20 seconds."""
    try:
        inverse = np.linalg.norm(np.linalg.inv(M))
    except np.linalg.LinAlgError:
        return False
    return bool(2 * inverse * 8 * len(M) * 2.0 ** -52 * np.linalg.norm(M) < 1)


def ihara_left(fx):
    """Sign and log |det(I - uB)|, 0 and -inf where the determinant is 0. In floating point such a
    determinant has the sign and the log of a rounding residue, so one that small is decided in whole
    numbers, on I / u - B."""
    B = non_backtracking(fx)
    k, out = len(B), []
    for u, q in zip(U_VALUES, U_INVERSE):
        M = np.eye(k) - u * B
        sign, logabs = np.linalg.slogdet(M) if k else (1.0, 0.0)
        # a relative error of 8 k eps in each of the k rows moves the determinant by about 8 k^2 eps
        # times the product of the rows' norms (Hadamard)
        if k and logabs <= np.log(np.linalg.norm(M, axis=1)).sum() + np.log(8 * k * k * 2.0 ** -52) \
                and not surely_regular(M) and determinant_is_zero((q * np.eye(k) - B).astype(np.int64)):
            sign, logabs = 0.0, -np.inf
        out += [float(sign), float(logabs)]
    return out


def signless_spectrum(fx):
    g = nx.Graph()
    g.add_nodes_from(range(fx.n))
    g.add_edges_from(zip(fx.src, fx.tgt))
    zeros = sum(1 for c in nx.connected_components(g) if nx.is_bipartite(g.subgraph(c)))
    line = nx.line_graph(g)
    big = sorted(2.0 + float(np.real(x)) for x in nx.adjacency_spectrum(line)) if len(line) else []
    keep = fx.n - zeros
    return [0.0] * zeros + (big[len(big) - keep:] if keep else [])


def compute(fx, spec):
    weighted = bool(spec.get("weighted"))
    w = "weight" if weighted else None
    if spec["fn"] == "graph_spectrum" and spec["kind"] == "signless_laplacian":
        return signless_spectrum(fx)
    if spec["fn"] == "matrix_operators" and spec["kind"] == "signless_laplacian":
        g = gmn.build(fx, weighted)
        if fx.n == 0:
            return []
        L = nx.laplacian_matrix(g, nodelist=range(fx.n), weight=w).toarray()
        A = nx.adjacency_matrix(g, nodelist=range(fx.n), weight=w).toarray()
        return [float(x) for x in (L + 2 * A).ravel()]
    if spec["fn"] == "matrix_operators" and spec["kind"] == "transition":
        if fx.n == 0:
            return []
        g = gmn.build(fx, weighted)
        d = g.to_directed() if not fx.directed else g.copy()
        for *_e, data in d.edges(data=True):
            data.setdefault("weight", 1.0)
        T = nx.to_numpy_array(nx.stochastic_graph(d, weight="weight"), nodelist=range(fx.n),
                              weight="weight")
        return [float(x) for x in T.ravel()]
    if spec["fn"] == "matrix_operators" and spec["kind"] == "non_backtracking":
        if spec.get("stat") == "ihara":
            return ihara_left(fx)
        if spec.get("form") == "ones":
            return non_backtracking_ones(fx)
        return [float(x) for x in non_backtracking(fx).ravel()]
    if spec["fn"] == "matrix_operators":
        fn, extra = CAPI[spec["kind"]]
        return gmn.compute(fx, dict({"fn": fn, "weighted": weighted}, **extra))
    kind = spec["kind"]
    if kind == "modularity" and not fx.src:
        raise unit.Refused("the modularity matrix A - k k' / 2m divides by zero without edges")
    if fx.n == 0:
        return []
    g = gmn.build(fx, weighted)
    w = "weight" if weighted else None
    if kind == "adjacency":
        values = np.real(nx.adjacency_spectrum(g, weight=w))
    elif kind == "laplacian":
        values = nx.laplacian_spectrum(g, weight=w)
    elif kind == "normalized_laplacian":
        values = nx.normalized_laplacian_spectrum(g, weight=w)
    else:
        values = np.real(nx.modularity_spectrum(g))
    return [float(x) for x in np.sort(values)]


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    o = spec["oracles"][ORACLE]
    if ("only_on" in o and fx.name not in o["only_on"]) or \
            set(fx.tags) & set(o.get("undefined_when", [])):
        return None
    try:
        return compute(fx, spec["params"])
    except Exception as exc:  # NetworkX fails where the answer is undefined
        raise unit.Refused(type(exc).__name__)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
