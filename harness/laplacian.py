"""The Laplacian of a connected weighted network inverted in decimal arithmetic, for the definition oracles of the
current-flow measures (resistance distances, current-flow closeness and betweenness, Kemeny's constant, information
centrality, spanning-tree probabilities).

In double precision the inverse loses the digits the Laplacian's condition number takes, and with weights over many
orders of magnitude that is most of them: 1.8e9 on an 8-node cycle with weights from 6.5e-5 to 7.4e5 left current-flow
closeness to 7e-9 relative, 300 times NetworkX's own error (fuzz seed 20261230020, s021_cycle). An answer the tools
are judged by may not be the worse of two, so it is computed with digits to spare and rounded once.
"""
from __future__ import annotations

import decimal
import functools
import math

import numpy as np

as_decimals = np.vectorize(decimal.Decimal, otypes=[object])


def digits(c) -> int:
    """The decimal digits a computation on conductances c (a symmetric matrix) carries: 40 and twice those of
    kappa, the Laplacian's condition number, at most n^3 c_max / c_min (lambda_max <= 2 n c_max and lambda_2 >= 4
    c_min / n^2: of the connected graphs the path has the least algebraic connectivity, Fiedler 1973). Elimination
    loses one kappa and the difference of two elements of the inverse at most another, so more than 30 are left."""
    if not c.size:
        return 40
    held = c[c > 0]
    spread = float(held.max()) / float(held.min()) if held.size else 1.0
    return 40 + 2 * math.ceil(math.log10(c.shape[0] ** 3 * spread))


def precision(c):
    """A decimal context of digits(c) digits, to compute with the inverse in."""
    ctx = decimal.Context(prec=digits(c))
    return decimal.localcontext(ctx)


def pinv(c):
    """The pseudo-inverse of the Laplacian of conductances c on a connected network, a matrix of decimals:
    (L + J/n)^-1 - J/n with J all ones, exact in exact arithmetic. L + J/n is symmetric positive definite, so
    elimination needs no pivoting (Higham 2002, Accuracy and Stability of Numerical Algorithms, chapter 10)."""
    c = np.asarray(c, dtype=float)
    return _pinv(c.shape[0], c.tobytes()).copy()


@functools.lru_cache(maxsize=4)          # the entries of one network read few matrices
def _pinv(n: int, data: bytes):
    c = np.frombuffer(data).reshape(n, n)
    if n == 0:
        return np.zeros((0, 0), dtype=object)
    with precision(c):
        lap = -as_decimals(c)
        for i in range(n):
            lap[i, i] = -sum(np.delete(lap[i], i), decimal.Decimal(0))
        j = decimal.Decimal(1) / n
        a = np.concatenate([lap + j, as_decimals(np.eye(n))], axis=1)
        for i in range(n):
            row = a[i, i:n + i + 1] = a[i, i:n + i + 1] / a[i, i]
            for r in range(n):
                if r != i:
                    a[r, i:n + i + 1] = a[r, i:n + i + 1] - a[r, i] * row
        return a[:, n:] - j


def resistances(c):
    """The resistance distances Y_ii + Y_jj - 2 Y_ij of a connected network, decimals."""
    y = pinv(c)
    d = np.diag(y)
    with precision(c):
        return d[:, None] + d[None, :] - 2 * y
