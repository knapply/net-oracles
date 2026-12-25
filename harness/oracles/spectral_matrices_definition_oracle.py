#!/usr/bin/env python3
"""Definition oracle for graph matrices and spectra (manifest/
spectral_matrices.yaml, which gives the encodings).

Matrices common with the capi entries (adjacency, Laplacians, incidence,
modularity) come from graph_matrices_definition_oracle.py (exact fractions).
New here, from the definitions:

  signless        Q = D + A, D the row sums of A (a loop once)
  transition      D^-1 A, a row without weight stays 0
  non_backtracking  the Hashimoto operator: arcs numbered by edge (an
                  undirected edge e gives arc 2e: source -> target and
                  2e + 1: target -> source), 1 from u -> v to v -> w, w != u;
                  with form: ones, the positions (row, column) of its ones
  ihara           the Ihara-Bass side: [1, log] of (1 - u^2)^(m - n)
                  det(I - u A + u^2 (D - I)) at u = 0.1, 0.2 (sign, log of
                  the absolute value; 0 and -inf where the determinant is 0,
                  decided in whole numbers), for simple undirected networks
  spectra         numpy's symmetric eigensolver (LAPACK) on the matrices
                  above, increasing; written only once the residuals and
                  the orthonormality of the computed eigenpairs bound every
                  eigenvalue's error (eigen_check.py), a check by matrix
                  products that does not rely on the solver

    python3 oracles/spectral_matrices_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import graph_matrices_definition_oracle as gmd  # noqa: E402
from common import DEFINITION_VERSION, applies  # noqa: E402
from eigen_check import certified_eigvalsh  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "spectral_matrices"
U_VALUES = (0.1, 0.2)
U_INVERSE = (10, 5)     # 1 / u, whole
CAPI = {"adjacency": ("gm_adjacency", {}), "laplacian": ("gm_laplacian", {}),
        "normalized_laplacian": ("gm_laplacian", {"normalized": True}),
        "incidence": ("gm_incidence", {}),
        "oriented_incidence": ("gm_incidence", {"oriented": True}),
        "modularity": ("gm_modularity", {})}


def simple_undirected(fx):
    """Undirected, without loops or parallel edges; the null graph is simple (its
    Ihara-Bass determinants are the empty product 1)."""
    if fx.directed:
        return False
    pairs = [frozenset((a, b)) for a, b in zip(fx.src, fx.tgt)]
    return all(len(p) == 2 for p in pairs) and len(set(pairs)) == len(pairs)


def dense(fx, kind, weighted):
    """The matrix as a numpy array, from the fraction-based builders."""
    n = fx.n
    A = gmd.adjacency(fx, weighted)
    d = [sum(row) for row in A]
    if kind in ("signless", "signless_laplacian"):
        return gmd.flat([[(d[i] if i == j else 0) + A[i][j] for j in range(n)] for i in range(n)])
    if kind == "transition":
        return gmd.flat([[(A[i][j] / d[i] if d[i] != 0 else 0) for j in range(n)]
                         for i in range(n)])
    fn, extra = CAPI[kind]
    return gmd.compute(fx, dict({"fn": fn, "weighted": weighted}, **extra))


def non_backtracking(fx):
    tail, head = [], []
    for a, b in zip(fx.src, fx.tgt):
        tail.append(a)
        head.append(b)
        if not fx.directed:
            tail.append(b)
            head.append(a)
    k = len(tail)
    out = [0.0] * (k * k)
    for i in range(k):
        for j in range(k):
            if tail[j] == head[i] and head[j] != tail[i]:
                out[i * k + j] = 1.0
    return out


def arcs(fx):
    tail, head = [], []
    for a, b in zip(fx.src, fx.tgt):
        tail.append(a)
        head.append(b)
        if not fx.directed:
            tail.append(b)
            head.append(a)
    return tail, head


def non_backtracking_ones(tail, head):
    """(i, j) for every 1 of the operator, rows increasing, columns increasing within a row:
    arc j leaves the node arc i enters (tail[j] == head[i]) and does not go back (head[j] !=
    tail[i])."""
    leaving = {}
    for j, t in enumerate(tail):
        leaving.setdefault(t, []).append(j)
    return [(i, j) for i in range(len(tail)) for j in leaving.get(head[i], ())
            if head[j] != tail[i]]


def primes_below(top):
    """Primes from `top` down."""
    for p in range(top - 1, 1, -1):
        if all(p % d for d in range(2, math.isqrt(p) + 1)):
            yield p


def singular_mod(m, p) -> bool:
    """Whether a matrix of whole numbers is singular modulo the prime p < 2^31, by elimination."""
    m = m % p
    for k in range(len(m)):
        below = np.flatnonzero(m[k:, k])
        if not len(below):
            return True
        if below[0]:
            m[[k, k + below[0]]] = m[[k + below[0], k]]
        lead = m[k, k:] * pow(int(m[k, k]), -1, p) % p
        m[k + 1:, k:] = (m[k + 1:, k:] - m[k + 1:, k, None] * lead % p) % p
    return False


def determinant_is_zero(m) -> bool:
    """Exact, for a matrix of whole numbers: a determinant that is not 0 modulo some prime is not 0; one that is
    0 modulo primes whose product passes Hadamard's bound of its size (the product of the rows' norms) is 0."""
    bound = 1
    for row in m.tolist():
        bound *= math.isqrt(sum(x * x for x in row)) + 1
    seen = 1
    for p in primes_below(2 ** 31):
        if not singular_mod(m, p):
            return False
        seen *= p
        if seen > bound:
            return True


def ihara(fx):
    if not simple_undirected(fx):
        raise unit.Refused("the Ihara-Bass formula with the simple adjacency matrix holds on simple graphs only")
    n, m = fx.n, len(fx.src)
    A = np.zeros((n, n))
    for a, b in zip(fx.src, fx.tgt):
        A[a][b] = A[b][a] = 1.0
    D = np.diag(A.sum(axis=1))
    out = []
    for u, q in zip(U_VALUES, U_INVERSE):
        # q^2 (I - u A + u^2 (D - I)) is whole: where its determinant is 0 (on a k-regular component at
        # u = 1 / (k - 1), among others) floating point would give the sign and the log of a rounding residue
        if determinant_is_zero(((q * q - 1) * np.eye(n) - q * A + D).astype(np.int64)):
            out += [0.0, -math.inf]
            continue
        sign, logabs = np.linalg.slogdet(np.eye(n) - u * A + u * u * (D - np.eye(n)))
        factor = 1.0 - u * u
        out += [float(sign * (1 if factor > 0 or (m - n) % 2 == 0 else -1)),
                float(logabs + (m - n) * math.log(abs(factor)))]
    return out


def spectrum(fx, kind, weighted):
    if fx.n == 0:
        return []
    if kind == "modularity" and not fx.src:
        raise unit.Refused("the modularity matrix A - k k' / 2m divides by zero without edges")
    if kind == "normalized_laplacian" and weighted and fx.weighted and any(w < 0 for w in fx.weights):
        raise unit.Refused("a negative weight can make a degree negative, whose square root is not real")
    flat = np.array(dense(fx, kind, weighted), dtype=float).reshape(fx.n, fx.n)
    flat = (flat + flat.T) / 2
    return [float(x) for x in certified_eigvalsh(flat)]


def compute(fx, spec):
    weighted = bool(spec.get("weighted"))
    if spec["fn"] == "graph_spectrum":
        return spectrum(fx, spec["kind"], weighted)
    if spec.get("stat") == "ihara":
        return ihara(fx)
    if spec["kind"] == "non_backtracking":
        if spec.get("form") == "ones":
            return non_backtracking_ones(*arcs(fx))
        return non_backtracking(fx)
    if spec["kind"] == "modularity" and fx.n == 0:
        return []
    return dense(fx, spec["kind"], weighted)


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    o = v["oracles"].get(ORACLE)
    if o is None or not applies(v, fx):
        return None
    if set(fx.tags) & set(o.get("undefined_when", [])):
        return None
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
