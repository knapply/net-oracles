#!/usr/bin/env python3
"""Golden values for `graph_eigenvectors` from the definitions: the dense
matrix written down entry by entry from the fixture's edges, every
eigenpair from numpy's LAPACK solver (`eigh`), the requested end kept, each
eigenvector scaled to length 1 and signed by its largest entry. The pairs
are used only once their residuals and orthonormality bound every
eigenvalue's error (eigen_check.py: matrix products alone, so the check does
not rely on the solver), and once two inertia counts of the matrix (Sylvester's
law, no eigensolver) hold every written eigenvalue at its place from the
top: for the largest, no eigenvalue is above it. Encoding: see manifest/eigenvectors.yaml.

    python3 oracles/eigenvectors_definition_oracle.py
"""

from __future__ import annotations

import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402  (no value: written NA)
from common import DEFINITION_VERSION  # noqa: E402
from eigen_check import certified_eigh, certify_position, exact_root, exact_vector  # noqa: E402
from eigen_terms import of_fixture  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "eigenvectors"
MAX_NODES = 400
GAP = 1e-8
SIGN_TIE = 1e-6


def matrix(fx, kind: str, weighted: bool) -> np.ndarray | None:
    n = fx.n
    a = np.zeros((n, n))
    ws = fx.weights if (weighted and fx.weights is not None) else [1.0] * len(fx.src)
    for u, v, w in zip(fx.src, fx.tgt, ws):
        if u == v:
            a[u, u] += w  # an undirected loop is one diagonal entry
        else:
            a[u, v] += w
            a[v, u] += w
    d = a.sum(axis=1)
    if kind == "adjacency":
        return a
    if kind == "laplacian":
        return np.diag(d) - a
    if kind == "signless_laplacian":
        return np.diag(d) + a
    if kind == "normalized_laplacian":
        if (d < 0).any():
            return unit.nothing("a strength below 0 has no root")
        h = np.array([1 / np.sqrt(x) if x > 0 else 0.0 for x in d])
        m = np.diag((d > 0).astype(float)) - h[:, None] * a * h[None, :]
        for i in np.flatnonzero((d > 0) & (np.diag(a) != 0)):
            m[i, i] = 1 - a[i, i] / d[i]        # exactly 0 for a node with nothing but self-loops
        return m
    if kind == "modularity":
        total = d.sum()
        if total == 0:
            return unit.nothing("the weights add up to 0: no modularity matrix")
        return a - np.outer(d, d) / total
    raise ValueError(kind)


def exact_matrix(fx, kind: str, weighted: bool) -> list:
    """`matrix` in fractions, the roots of the normalized Laplacian right to 2^-230."""
    n = fx.n
    a = [[Fraction(0)] * n for _ in range(n)]
    ws = fx.weights if (weighted and fx.weights is not None) else [1] * len(fx.src)
    for u, v, w in zip(fx.src, fx.tgt, ws):
        for i, j in {(u, v), (v, u)}:
            a[i][j] += Fraction(w)
    d = [sum(row) for row in a]
    if kind == "adjacency":
        return a
    if kind == "laplacian":
        return [[(d[i] if i == j else 0) - x for j, x in enumerate(row)] for i, row in enumerate(a)]
    if kind == "signless_laplacian":
        return [[(d[i] if i == j else 0) + x for j, x in enumerate(row)] for i, row in enumerate(a)]
    if kind == "normalized_laplacian":
        def cell_(i, j, x):
            if i == j:
                return 1 - x / d[i] if d[i] > 0 else Fraction(0)
            return (-1 if x > 0 else 1) * exact_root(x * x / (d[i] * d[j])) if x and d[i] > 0 and d[j] > 0 else Fraction(0)
        return [[cell_(i, j, x) for j, x in enumerate(row)] for i, row in enumerate(a)]
    total = sum(d)                                      # modularity
    return [[x - d[i] * d[j] / total for j, x in enumerate(row)] for i, row in enumerate(a)]


def signed(v: np.ndarray) -> np.ndarray:
    v = v / np.linalg.norm(v)
    largest = np.abs(v).max()
    first = int(np.nonzero(np.abs(v) >= largest * (1 - SIGN_TIE))[0][0])
    return -v if v[first] < 0 else v


def eigenpairs(fx, e) -> list[float] | None:
    m = matrix(fx, e["kind"], bool(e.get("weighted")))
    if m is None:
        return []
    n = fx.n
    if n == 0:
        return []
    count = min(int(e.get("count", 2)), n)
    vals, vecs, _bound = certified_eigh(m)
    order = list(range(n)) if e.get("end", "smallest") == "smallest" else list(range(n - 1, -1, -1))
    tol = GAP * of_fixture(fx, e)
    chosen = order[:count]
    values = [float(vals[i]) for i in chosen]
    simple = []
    for i in chosen:
        certify_position(m, float(vals[i]), n - i)
        others = [vals[j] for j in range(n) if j != i]
        simple.append(0 if any(abs(vals[i] - o) <= tol for o in others) else 1)
    skip = int(e.get("skip", 0))
    # That an eigenvalue is told from the others does not bound the error of its vector, which is the rounding of the
    # matrix over the distance to them: up to 1e-8 at GAP. Each vector is worked out from the exact matrix and proved.
    exact = exact_matrix(fx, e["kind"], bool(e.get("weighted"))) if any(simple[skip:]) else None
    out = values[skip:] + [float(s) for s in simple[skip:]]
    for slot in range(skip, count):
        if simple[slot]:
            x = exact_vector(exact, vals[chosen[slot]], vecs[:, chosen[slot]])
            if x is None:
                return unit.nothing("an eigenvector is not determined in double precision")
            out += [float(t) for t in signed(x)]
        else:
            out += [NA] * n
    return out


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    unit.within(fx.n, MAX_NODES)
    return eigenpairs(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
