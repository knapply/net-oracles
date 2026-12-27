"""The spectral radius of a matrix with elements below 0 where double precision does not settle it (spectral_radius.py
declines it): the eigenvalues of largest modulus worked out in more digits, each with a proof.

The values of an eigensolver near the largest modulus are taken, and the pair (t, x), x_k = 1, of each is solved for by
Newton's method on B x - t x = 0 with the residual formed in whole numbers of 200 binary digits. With C the inverse of the
Jacobian as computed, a step C F, and |I - C J| <= q in a neighbourhood that holds twice the step over 1 - q, there is
one solution there and no other (Newton and Kantorovich): that is the proof. The eigenvalues must come out apart from each
other, and what is left of the matrix without them must have a smaller radius, which the norm of its powers shows
(_others_below); there it does not matter whether an eigenvalue is repeated. What stays without an answer is a largest
modulus whose own eigenvalue is repeated, or so nearly that an inverse in double precision does not tell the two apart."""
from __future__ import annotations

from fractions import Fraction
from math import isqrt

import numpy as np

import spectral_radius as sr
import unit

BITS = 200
U = 2.0 ** -53
WHOLE = 40              # the largest component whose powers are formed in whole numbers
NEAR = 1e-15            # the largest error of an eigenvalue accepted, as a share of the size of the block


def _float(x: int) -> float:
    return float(Fraction(x, 1 << BITS))


def _root(rows, m: np.ndarray, value: complex, vec: np.ndarray):
    """The eigenvalue next to (value, vec) as two whole numbers over 2^BITS; None where that is not proved. `rows` holds the
    elements of the block, below 2 in size, as whole numbers over 2^BITS, m the same in double precision."""
    n, one = len(m), 1 << BITS
    k = int(np.argmax(np.abs(vec)))
    z = vec / vec[k]
    y = [[int(Fraction(float(x)) * one) for x in part] for part in (z.real, z.imag)]
    y[0][k], y[1][k] = one, 0
    t = [int(Fraction(float(x)) * one) for x in (value.real, value.imag)]
    for _ in range(12):
        z0 = np.array([complex(_float(a), _float(b)) for a, b in zip(*y)])
        l0 = complex(_float(t[0]), _float(t[1]))
        j = np.zeros((n + 1, n + 1), dtype=complex)
        j[:n, :n] = m - l0 * np.eye(n)
        j[:n, n], j[n, k] = -z0, 1.0
        try:
            c = np.linalg.inv(j)
        except np.linalg.LinAlgError:
            return None
        if not np.isfinite(c).all():
            return None
        most = float(np.abs(c).sum(axis=1).max())
        rest = float(np.abs(np.eye(n + 1) - c @ j).sum(axis=1).max()) + (n + 4) * 4 * U * most * float(np.abs(j).sum(axis=1).max())
        for _again in range(3):
            f = [[sum(x * part[i] for i, x in row) >> BITS for row in rows] for part in y]
            f = ([f[0][i] - ((t[0] * y[0][i] - t[1] * y[1][i]) >> BITS) for i in range(n)] + [0],
                 [f[1][i] - ((t[0] * y[1][i] + t[1] * y[0][i]) >> BITS) for i in range(n)] + [0])
            big = max(max(map(abs, f[0])), max(map(abs, f[1]))) or 1
            step = c @ np.array([complex(float(Fraction(a, big)), float(Fraction(b, big))) for a, b in zip(*f)])
            scale = _float(big)
            q = float(np.abs(step).max()) * scale * (1 + 1e-9) + most * ((n + 4) * 4 * U * scale + (n + 3) * 8.0 / one)
            now = np.array([complex(_float(a), _float(b)) for a, b in zip(*y)])
            moved = max(float(np.abs(now - z0).max()), abs(complex(_float(t[0]), _float(t[1])) - l0)) + 2 * q + 4 * U
            if rest + 2 * most * moved < 0.5 and 2 * q <= NEAR * float(np.abs(m).max()):
                return t[0], t[1]
            for part, s in zip(y, (step.real, step.imag)):
                part[:] = [a - int(Fraction(float(x)) * big) for a, x in zip(part, s)]
            t = [t[0] - int(Fraction(float(step[n].real)) * big), t[1] - int(Fraction(float(step[n].imag)) * big)]
            y[0][k], y[1][k] = one, 0
            if max(max(map(abs, part)) for part in y) > 4 * one or max(map(abs, t)) > 8 * n * one:
                return None
    return None


def _no_larger(b: np.ndarray, r: float, off=0.0) -> bool:
    """Whether the radius of b, its elements known to `off`, is at most r, as the norm of a power shows: radius^k <= |b^k|. The rounding of each square is
    added to it."""
    if r <= 0:
        return False
    p, room = b / r, off / r + np.zeros(b.shape)
    for _ in range(26):
        size = np.abs(p) + room
        if float(size.sum(axis=1).max()) < 1:
            return True
        with np.errstate(all="ignore"):
            room = room @ size + np.abs(p) @ room + (len(b) + 2) * 2 * U * (np.abs(p) @ np.abs(p))
            p = p @ p
        if not np.isfinite(p).all() or not np.isfinite(room).all():
            return False
    return False


def _nilpotent(rows) -> bool:
    """Whether every eigenvalue is 0: whether B^n is, in whole numbers."""
    n = len(rows)
    p = np.zeros((n, n), dtype=object)
    for i, row in enumerate(rows):
        for j, x in row:
            p[i, j] = x
    k = 1
    while k < n:
        p, k = p.dot(p), 2 * k
    return not any(p.ravel())


def _of_block(b: np.ndarray) -> float:
    """The radius of an irreducible block."""
    n = len(b)
    a, to = np.nonzero(b)
    b, _d = sr._balanced(b, sr._enclosed(n, a, to, np.abs(b[a, to]), 0.0)[1])
    size = Fraction(2) ** int(np.ceil(np.log2(np.abs(b).max())))            # a power of two: no rounding
    m = np.array(b / float(size))
    rows = [[(int(j), int(Fraction(float(m[i, j])) * (1 << BITS))) for j in np.flatnonzero(m[i])] for i in range(n)]
    vals, right = np.linalg.eig(m)
    top = float(np.abs(vals).max())
    if n <= WHOLE and top < 0.01 and _nilpotent(rows):
        return 0.0
    other, left = np.linalg.eig(m.T)
    known: dict = {}
    for near in (0.98, 0.999, 0.9999, 1 - 1e-6):                            # what is left must lie below by some room
        taken = [int(i) for i in np.flatnonzero(np.abs(vals) >= near * top)]
        for i in taken:
            if i not in known:
                known[i] = _root(rows, m, complex(vals[i]), right[:, i])
        roots = [known[i] for i in taken]
        if None in roots or any(max(abs(r[0] - s[0]), abs(r[1] - s[1])) <= 8 * NEAR * (1 << BITS)
                                for k, r in enumerate(roots) for s in roots[:k]):
            continue
        r = Fraction(isqrt(max(x * x + y * y for x, y in roots)), 1 << BITS)
        x, y = right[:, taken], np.stack([left[:, int(np.argmin(np.abs(other - vals[i])))] for i in taken])
        try:
            g = np.linalg.inv(y @ x)
        except np.linalg.LinAlgError:
            continue
        if np.isfinite(g).all() and _others_below(m, x, g @ y, float(r)):
            return float(r * size)
    raise unit.Declined("the eigenvalue of the largest modulus is not determined in double precision, nor by its digits")


def _others_below(m: np.ndarray, x: np.ndarray, y: np.ndarray, r: float) -> bool:
    """Whether every eigenvalue of m but those of the eigenvectors in the columns of x has a modulus of at most r. For any y with
    y x = 1 and P = x y, the others are those of (1 - P) M (1 - P), as M x lies in the span of x."""
    q = np.eye(len(m)) - x @ y
    size = np.eye(len(m)) + np.abs(x) @ np.abs(y)
    # the rounding of the products, of y x and of x itself
    room = (len(m) + 4) * 16 * U * (size @ (np.abs(m) + np.eye(len(m))) @ size)
    return _no_larger(q @ m @ q, r, room)


def spectral_radius(a) -> float:
    """spectral_radius.spectral_radius(a), or where that declines the same from the digits of the eigenvalues."""
    a = np.asarray(a, dtype=float)
    try:
        return sr.spectral_radius(a)
    except unit.Declined:
        pass
    comp, best, open_ = sr.components(len(a), *np.nonzero(a)), 0.0, []
    for c in range(int(comp.max()) + 1):
        at = np.flatnonzero(comp == c)
        b = a[np.ix_(at, at)]
        if b.any():
            try:
                best = max(best, sr.spectral_radius(b))
            except unit.Declined:
                open_.append(b)
    for b in open_:
        if not _no_larger(b, best):         # a component far below another need not be known
            best = max(best, _of_block(b))
    return best
