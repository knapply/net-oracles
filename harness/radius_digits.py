"""The spectral radius of a matrix with elements below 0 (spectral_radius.py takes the others): the eigenvalues of the largest
modulus, with a proof that nothing lies above them.

A solver's eigenvalue may be far off where the eigenvalue is nearly defective, and it does not say so: a group of them can
truly lie above a well determined one that the solver puts on top. So the values are taken from the solver, and what they
are good for is shown for the whole matrix M at once:

Let the columns of X be k vectors, L a diagonal matrix of k numbers l_j, R = M X - X L what they lack of being eigenvectors and
eigenvalues, and Y a k x n matrix with Y X = 1. With Q = 1 - X Y and M' = M - R Y: M' X = X L, so the span of X is
invariant under M', and beside L its eigenvalues are those of T = Q M' Q = Q M Q (as Y Q = 0). For a number z that is no
eigenvalue of M', det(z - M) = det(z - M') det(1 - Y (z - M')^-1 R), and with C = Y M Q, by the block triangular form of M',
    Y (z - M')^-1 R = (z - L)^-1 (Y R + C (z - T)^-1 Q R).
Let g bound (z - T)^-1 on the range of Q for every |z| >= p. Where |z| >= p and |z - l_j| >= d for every j, and
    |Y R| + |C| g |Q R| < d        (the largest row sum of each),                                                (1)
the last matrix is smaller than 1 and z is no eigenvalue of M. So every eigenvalue of M of modulus p or more lies within d of
an l_j. And one lies near the l_1 of largest modulus: (1) holds for M' + s R Y, 0 <= s <= 1, alike, so on the way from M' to
M no eigenvalue crosses the edge of the union of the discs that hang together with that of l_1, all of it within 2 k d of l_1
and, with p <= |l_1| - 2 k d, outside the circle of p. M' has l_1 in it. So the radius of M is |l_1| to 2 k d.
g: (z - T)^-1 = sum T^i / z^(i+1), and with G = T / p and a power 2^m at which |G^(2^m)| < 1, the sum is at most
(1/p) (1 + |G|) (1 + |G^2|) ... (1 + |G^(2^(m-1))|) / (1 - |G^(2^m)|).
It does not matter for this whether an eigenvalue is repeated or how badly the others are determined. The bound of each rounding is
carried along, element by element; u = 2^-53, and a product of n x n complex matrices is off by less than 4 (n + 4) u |A| |B|,
which leaves room for the rounding of the bounds themselves.

First X and L are the solver's, with R in twice the digits (`_lacking`); r_lib/radius.R does the same. Where (1) fails with them, they
are improved by Newton's method on M x - l x = 0, x_k = 1, in whole numbers of 200 binary digits, which needs no proof of
its own: (1) is asked again of what came out. What stays without an answer is a largest modulus whose own eigenvalue is defective or nearly so."""
from __future__ import annotations

from fractions import Fraction
from math import isqrt

import numpy as np

MEET = 1e-12            # the largest relative error of a radius
BELOW = 0.999           # the eigenvalues that are not taken lie below this share of the largest modulus
BITS = 200
U = 2.0 ** -53
WHOLE = 40              # the largest component whose powers are formed in whole numbers
SPLIT = 2.0 ** 27 + 1


def _norm(a) -> float:
    return float(np.abs(a).sum(axis=1).max(initial=0.0))


def powers(t: np.ndarray, room, p: float) -> float:
    """g of the text for t, its elements known to `room`, and |z| >= p; inf where no power up to 2^26 shows one."""
    if not p > 0:
        return np.inf
    g, room, out = t / p, room / p + np.zeros(t.shape), 1.0 / p
    for _ in range(27):
        size = np.abs(g) + room
        s = _norm(size) * (1 + 1e-9)
        if s < 1:
            return out / (1 - s)
        out *= 1 + s
        with np.errstate(all="ignore"):
            room = room @ size + np.abs(g) @ room + 4 * (len(t) + 4) * U * (np.abs(g) @ np.abs(g))
            g = g @ g
        if not np.isfinite(out) or not np.isfinite(g).all() or not np.isfinite(room).all():
            break
    return np.inf


def _lacking(m: np.ndarray, x: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """m x - x diag(v) for a real m, and what it can be off by: each product as a sum of two numbers without an error, and so each
    addition, the errors added up beside."""
    def cut(a):
        c = SPLIT * a
        high = c - (c - a)
        return high, a - high

    def add(total, a, b):
        p = a * b
        (a1, a2), (b1, b2) = cut(a), cut(b)
        s = total[0] + p
        t = s - total[0]
        total[1] += ((a1 * b1 - p) + a1 * b2 + a2 * b1) + a2 * b2 + ((total[0] - (s - t)) + (p - t))
        total[0] = s
    n, parts = len(m), []
    for one, other, sign in ((x.real, x.imag, 1.0), (x.imag, x.real, -1.0)):
        total = [np.zeros(x.shape), np.zeros(x.shape)]
        for t in range(n):
            add(total, m[:, t][:, None], one[t][None, :])
        add(total, -one, v.real[None, :])
        add(total, sign * other, v.imag[None, :])
        parts.append(total[0] + total[1])
    out = parts[0] + 1j * parts[1]
    size = np.abs(m) @ np.abs(x) + np.abs(x) * np.abs(v)[None, :]
    return out, 4 * U * np.abs(out) + (4 * (n + 4) * U) ** 2 * size


def proved(m, x, v, y0, lacking, room, p: float, d: float, near: float = 0.0) -> bool:
    """Whether (1) holds for the vectors in the columns of x and the numbers v, y0 any matrix whose rows span about the same as the left
    ones, `lacking` = R to `room`. x and v are known to `near`, a share of each element."""
    n, k = x.shape
    e = 4 * (n + 4) * U
    try:
        y = np.linalg.solve(y0 @ x, y0)
    except np.linalg.LinAlgError:
        return False
    if not np.isfinite(y).all():
        return False
    ax, ay, am, av = np.abs(x) * (1 + near), np.abs(y), np.abs(m), np.abs(v) * (1 + near)
    with np.errstate(all="ignore"):
        off = np.abs(y @ x - np.eye(k)) + (e + near) * (ay @ ax)               # the exact Y is (1 + F)^-1 y, |F| <= off
        f = _norm(off)
        if not f < 0.5:
            return False
        dy = off @ ay + 2 * f * f * _norm(y)
        ay = ay + dy
        size = np.abs(lacking) + room
        yr = np.abs(y @ lacking) + e * (ay @ size) + ay @ room + dy @ size
        qr = size + ax @ yr
        left = np.abs(y @ m - v[:, None] * y) + (e + near) * (ay @ am + av[:, None] * ay) + dy @ am + av[:, None] * dy     # |Y M - L Y|
        c = left + yr @ ay                                                      # Y M Q = (Y M - L Y) - Y R Y
        t = m - (x * v[None, :]) @ y                                            # Q M Q = M - X L Y - X (Y M - L Y) - Q R Y
        room_t = (e + 4 * near) * (am + (ax * av[None, :]) @ ay) + (ax * av[None, :]) @ dy + ax @ left + qr @ ay
        g = powers(t, room_t, p)
        return bool((_norm(yr) + _norm(c) * g * _norm(qr)) * (1 + 1e-9) < d) if np.isfinite(g) else False


def _refined(rows, m: np.ndarray, value: complex, vec: np.ndarray):
    """(l, x, M x - l x) after Newton's steps from (value, vec): l and x whole numbers over 2^BITS, x_k = 1; None where they do not
    settle. `rows` holds the elements of m as whole numbers over 2^BITS."""
    n, one = len(m), 1 << BITS
    whole = lambda x: int(Fraction(float(x)) * one)                             # noqa: E731
    k = int(np.argmax(np.abs(vec)))
    z = vec / vec[k]
    y = [[whole(x) for x in part] for part in (z.real, z.imag)]
    y[0][k], y[1][k], t = one, 0, [whole(value.real), whole(value.imag)]
    for _ in range(40):
        f = [[sum(x * part[i] for i, x in row) >> BITS for row in rows] for part in y]
        f = ([f[0][i] - ((t[0] * y[0][i] - t[1] * y[1][i]) >> BITS) for i in range(n)],
             [f[1][i] - ((t[0] * y[1][i] + t[1] * y[0][i]) >> BITS) for i in range(n)])
        big = max(max(map(abs, f[0])), max(map(abs, f[1])))
        if big <= 1 << (BITS // 4):
            return t, y, f
        z = np.array([complex(a / one, b / one) for a, b in zip(*y)])
        j = np.zeros((n + 1, n + 1), dtype=complex)
        j[:n, :n] = m - complex(t[0] / one, t[1] / one) * np.eye(n)
        j[:n, n], j[n, k] = -z, 1.0
        try:
            step = np.linalg.solve(j, np.array([complex(a / big, b / big) for a, b in zip(*f)] + [0]))
        except np.linalg.LinAlgError:
            return None
        if not np.isfinite(step).all():
            return None
        for part, s in zip(y, (step.real, step.imag)):
            part[:] = [a - int(Fraction(float(x)) * big) for a, x in zip(part, s)]
        t = [t[0] - int(Fraction(float(step[n].real)) * big), t[1] - int(Fraction(float(step[n].imag)) * big)]
        y[0][k], y[1][k] = one, 0
        if max(max(map(abs, part)) for part in y) > 4 * one or max(map(abs, t)) > 8 * n * one:
            return None
    return None


def _nilpotent(rows) -> bool:
    """Whether every eigenvalue is 0: whether M^n is, in whole numbers."""
    n = len(rows)
    p = np.zeros((n, n), dtype=object)
    for i, row in enumerate(rows):
        for j, x in row:
            p[i, j] = x
    k = 1
    while k < n:
        p, k = p.dot(p), 2 * k
    return not any(p.ravel())


def leading(b: np.ndarray, digits: bool = True) -> float | None:
    """The radius of an irreducible block, balanced; None where it is not known to MEET."""
    n = len(b)
    size = 2.0 ** int(np.ceil(np.log2(np.abs(b).max())))                        # a power of two: no rounding
    m = b / size
    vals, right = np.linalg.eig(m)
    order = np.argsort(-np.abs(vals), kind="stable")
    v, right = vals[order].astype(complex), right[:, order].astype(complex)
    other, left = np.linalg.eig(m.T)
    left = left[:, np.argsort(-np.abs(other), kind="stable")].T.astype(complex)
    top = float(np.abs(v[0]))
    cuts = [k for k in range(1, n + 1) if top > 0 and (k == n or abs(v[k]) < BELOW * abs(v[k - 1]))][:8]
    p = top * (1 - 1e-6)
    for k in cuts:
        x = right[:, :k]
        if proved(m, x, v[:k], left[:k], *_lacking(m, x, v[:k]), p, MEET * top / (2 * k)):
            return top * size
    if not digits:
        return None
    one = 1 << BITS
    rows = [[(int(j), int(Fraction(float(m[i, j])) * one)) for j in np.flatnonzero(m[i])] for i in range(n)]
    if n <= WHOLE and top < 0.01 and _nilpotent(rows):
        return 0.0
    known: list = []
    for k in cuts:
        while len(known) < k:
            known.append(_refined(rows, m, complex(v[len(known)]), right[:, len(known)]))
        if None in known[:k]:
            return None
        most = max(t[0] * t[0] + t[1] * t[1] for t, _y, _f in known[:k])
        r = Fraction(isqrt(most), one)
        x = np.array([[complex(a / one, c / one) for a, c in zip(*y)] for _t, y, _f in known[:k]]).T
        lam = np.array([complex(t[0] / one, t[1] / one) for t, _y, _f in known[:k]])
        lacking = np.array([[complex(a / one, c / one) for a, c in zip(*f)] for _t, _y, f in known[:k]]).T
        room = np.full(x.shape, (n + 4) * 4.0 / one) + 4 * U * np.abs(lacking)
        if proved(m, x, lam, left[:k], lacking, room, float(r) * (1 - 1e-6), float(r) * U / (2 * k), 4 * U):
            return float(r * Fraction(size))
    return None
