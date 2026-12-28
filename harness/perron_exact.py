"""The leading singular pair of a nonnegative matrix whose largest singular values lie too close
together for double precision (runner/hits_spectrum.py: `unresolved`), in integer arithmetic.

The entries of A are doubles, so K = X X^T of a block X of A (hits_spectrum.blocks_of) is an exact
matrix of integers over a power of two. A block is connected, so K is irreducible and its largest
eigenvalue rho is simple with a positive eigenvector (Perron-Frobenius). Two steps in
turn find both: with s >= rho the matrix s I - K is an M-matrix,
y = (s I - K)^-1 x is positive for a positive x, and max_i (K y)_i / y_i is a new and smaller s that
is still >= rho (z'K = rho z' with z > 0: K y <= s y gives rho z'y <= s z'y). It converges quadratically and, unlike the power method and
a general shifted inverse iteration, cannot settle on a neighbour's vector however close the
neighbour is. Elimination on an M-matrix needs no pivoting.

What is checked before a value is given (`leading` returns None otherwise):
- the block: its rho lies above the rho of every other block that double precision puts level with
  it. min_i and max_i of (K y)_i / y_i enclose rho for any positive y;
- the vector: for the unit vector y with K y - t y = r, and every other eigenvalue of K below c < t,
  the sine of the angle between y and the Perron vector is at most |r| / (t - c), as the
  part of y outside is stretched by at least t - c in r.
  That the others lie below c is read off the elimination of K - c I, whose pivots carry the
  signs of its eigenvalues (Sylvester's law of inertia): one positive, the others negative.

Numbers are fixed point with BITS binary digits after the point, some 120 decimal digits. Each
rounding is one unit there, so a residual or a pivot above 2^-100 has lost none that matter; a
pivot below that is refused.
"""
from __future__ import annotations

from fractions import Fraction

import numpy as np

BITS = 400
ONE = 1 << BITS
MAX_SIDE = 250            # the largest Gram matrix eliminated: 200 rows take about 7 s, and time grows as n^3
SINE = 2.0 ** -60         # the largest accepted bound on the angle: below a double's last digit


def _fixed(a):
    """The doubles of `a` as integers over 2^BITS, exactly, or None where one has more digits than
    its products could keep."""
    out = np.empty(a.shape, dtype=object)
    for i, x in np.ndenumerate(a):
        q = Fraction(float(x)) * (1 << BITS // 2)
        if q.denominator != 1:
            return None
        out[i] = int(q) << (BITS // 2)
    return out


def _eliminate(m, b=None):
    """(pivots, solution x of m x = b or None) by elimination without pivoting; overwrites m and b.
    None where a pivot is below 2^-100."""
    n = m.shape[0]
    pivots = []
    for k in range(n):
        p = m[k, k]
        if abs(p) < ONE >> 100:
            return None
        pivots.append(p)
        for i in range(k + 1, n):
            if m[i, k]:
                f = (m[i, k] << BITS) // p
                m[i, k + 1:] -= (f * m[k, k + 1:]) >> BITS
                if b is not None:
                    b[i] -= (f * b[k]) >> BITS
    if b is None:
        return pivots, None
    x = np.array([0] * n, dtype=object)
    for k in reversed(range(n)):
        rest = int(m[k, k + 1:] @ x[k + 1:]) >> BITS if k + 1 < n else 0
        x[k] = ((int(b[k]) - rest) << BITS) // pivots[k]
    return pivots, x


def _shifted(k, c, sign):
    """sign * (K - c I)"""
    m = k * sign
    d = np.arange(k.shape[0])
    m[d, d] -= sign * c
    return m


def perron(k):
    """(low, high, y) for the irreducible nonnegative symmetric fixed-point matrix k: bounds of its
    largest eigenvalue and its positive eigenvector, largest element ONE; None if not reached."""
    x = np.array([ONE] * k.shape[0], dtype=object)
    best = None
    for _ in range(100):
        ratio = [(int(u) // int(v)) for u, v in zip(k @ x, x)]      # (K x)_i / x_i
        low, high = min(ratio) - 1, max(ratio) + 1
        if best is not None and high - low >= best[1] - best[0]:
            return best                                             # no digit gained: at the end
        best = (low, high, x)
        got = _eliminate(_shifted(k, high + (ONE >> 90), -1), x.copy())
        if got is None or min(got[1]) <= 0:
            return best
        y = got[1]
        x = np.array([(int(t) << BITS) // int(max(y)) for t in y], dtype=object)
        if min(x) <= 0:
            return None
    return best


def sine_bound(k, low, high, y):
    """The bound |r| / (t - c) of the module docstring, or None where no c is found that separates
    the largest eigenvalue from the rest."""
    t = (low + high) // 2
    r = np.array([(int(u) >> BITS) - ((t * int(v)) >> BITS) for u, v in zip(k @ y, y)], dtype=object)
    size = float(Fraction(int(r @ r) + r.shape[0], int(y @ y))) ** 0.5
    if k.shape[0] == 1:
        return 0.0
    for digits in range(4, 90, 6):                    # c = t (1 - 2^-digits)
        gap = t >> digits
        got = _eliminate(_shifted(k, t - gap, 1))
        if got is not None and sum(p > 0 for p in got[0]) == 1:
            return size / float(Fraction(gap, ONE))
    return None


def leading(blocks, a):
    """(hubs, authorities) of the nonnegative matrix a, each with largest element 1: its leading left
    and right singular vectors, correct to the last digits of a double. `blocks` lists (rows, cols) of
    the blocks whose largest singular values double precision does not tell apart. None where the
    value is repeated, a block is larger than MAX_SIDE or a check of the module docstring fails."""
    found = []
    for rows, cols in blocks:
        x = a[np.ix_(rows, cols)]
        turned = len(rows) > len(cols)                # the smaller of X X^T and X^T X
        f = _fixed(x.T if turned else x)
        if f is None or f.shape[0] > MAX_SIDE:
            return None
        k = (f @ f.T) >> BITS
        got = perron(k)
        if got is None:
            return None
        found.append((got, k, f, turned, rows, cols))
    found.sort(key=lambda b: -b[0][0])
    if len(found) > 1 and found[0][0][0] <= max(b[0][1] for b in found[1:]):
        return None                                   # level, or not told apart: no single answer
    (low, high, y), k, f, turned, rows, cols = found[0]
    sine = sine_bound(k, low, high, y)
    if sine is None or sine > SINE:
        return None
    other = f.T @ y
    top = max(int(v) for v in other)
    one = [float(Fraction(int(v), ONE)) for v in y]
    two = [float(Fraction(int(v), top)) for v in other]
    hubs, authorities = np.zeros(a.shape[0]), np.zeros(a.shape[1])
    hubs[rows], authorities[cols] = (two, one) if turned else (one, two)
    return hubs, authorities
