"""How large the terms are that the matrices of graph_eigenvectors are made of, before any of them cancel.

Two eigenvalues are called equal where they differ by no more than a share of the matrix's size, for rounding moves them
by such a share. The size of the matrix is not the measure of that rounding where its terms cancel: with nothing but
self-loops the normalized Laplacian I - D^-1/2 A D^-1/2 is 0, and formed in double precision it held 2.2e-16, beside
which the other eigenvalue, 0, lay far away. So the size is taken here from the network, each term by its absolute value.
Where nothing cancels it is the largest row sum of the matrix's absolute elements, as before. The definition and the
scripts around a tool's own matrix take the one size, so that they call the same eigenvalues equal.
"""
from __future__ import annotations

import numpy as np


def size_of_terms(n: int, ties, kind: str) -> float:
    """`ties`: (u, v, weight) of the undirected network. The largest row sum of |D| + |A| (Laplacians), |A|, I + D^-1/2 |A| D^-1/2 or |A| + d d' / sum d (modularity), D and
    d from the absolute weights, an undirected self-loop one diagonal element; 1 where that is 0."""
    a = np.zeros((n, n))
    for u, v, w in ties:
        a[u, v] += abs(w)
        if u != v:
            a[v, u] += abs(w)
    d = a.sum(axis=1)
    if kind == "adjacency" or not d.any():
        rows = d
    elif kind in ("laplacian", "signless_laplacian"):
        rows = 2 * d
    elif kind == "normalized_laplacian":
        h = np.array([1 / np.sqrt(x) if x > 0 else 0.0 for x in d])
        rows = (d > 0) + h * (a @ h)
    elif kind == "modularity":
        rows = 2 * d                # d_i sum_j d_j / sum d is d_i
    else:
        raise ValueError(kind)
    return float(rows.max(initial=0.0)) or 1.0


def of_fixture(fx, e: dict) -> float:
    """size_of_terms of the matrix that an entry with these parameters asks for on the network fx."""
    weights = fx.weights if e.get("weighted") and fx.weights is not None else [1.0] * len(fx.src)
    return size_of_terms(fx.n, zip(fx.src, fx.tgt, weights), e["kind"])
