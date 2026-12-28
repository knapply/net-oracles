"""How many different real eigenvalues a matrix of fractions has above a point, without rounding.

`integers` clears the denominators, `charpoly` gives the characteristic polynomial of the integer matrix, and `above`
counts its real roots by Sturm's theorem. The polynomial is computed modulo enough primes to fix its coefficients (they
are at most (1 + R)^n in size, R the largest absolute row sum, which bounds every eigenvalue) and put together by the
Chinese remainder theorem, so the result is exact. runner/hits_spectrum.py has the same in fractions throughout, which
takes most of a minute at 60 nodes; runner/tests/test_eigen_space.py holds the two to each other.
"""
from __future__ import annotations

import math
from fractions import Fraction

MAX_BITS = 60_000                 # nodes^2 times the bits of a row sum: some seconds


def integers(a) -> tuple[list[list[int]], int]:
    """(d a, d) with d the least common denominator of the fractions of a."""
    d = 1
    for row in a:
        for x in row:
            d = math.lcm(d, x.denominator)
    return [[x.numerator * (d // x.denominator) for x in row] for row in a], d


def too_large(m) -> bool:
    """Whether the count would take too long."""
    return len(m) ** 2 * max(1, _size(m).bit_length()) > MAX_BITS


def _size(m) -> int:
    return max((sum(map(abs, row)) for row in m), default=0)


def _primes():
    """Primes below 2^31, downwards."""
    x = 2 ** 31 - 1
    while True:
        if all(pow(b, x - 1, x) == 1 for b in (2, 3, 5, 7)) and all(x % q for q in range(3, 46342, 2)):
            yield x
        x -= 2


def _charpoly_mod(m, p: int) -> list[int]:
    """The characteristic polynomial modulo the prime p, constant term first: Hessenberg form, then the recurrence of
    the leading minors."""
    import numpy as np
    n = len(m)
    h = np.array([[x % p for x in row] for row in m], dtype=np.int64)
    for k in range(n - 2):
        rows = np.flatnonzero(h[k + 1:, k])
        if not len(rows):
            continue
        piv = k + 1 + int(rows[0])
        if piv != k + 1:
            h[[piv, k + 1]] = h[[k + 1, piv]]
            h[:, [piv, k + 1]] = h[:, [k + 1, piv]]
        f = h[k + 2:, k] * pow(int(h[k + 1, k]), -1, p) % p
        h[k + 2:] = (h[k + 2:] - f[:, None] * h[k + 1][None, :] % p) % p
        for i in np.flatnonzero(f):
            h[:, k + 1] = (h[:, k + 1] + int(f[i]) * h[:, k + 2 + i] % p) % p
    polys = [np.array([1], dtype=np.int64)]
    for k in range(n):
        nxt = np.zeros(k + 2, dtype=np.int64)
        nxt[1:] = polys[k]
        nxt[:-1] = (nxt[:-1] - int(h[k, k]) * polys[k] % p) % p
        t = 1
        for i in range(k - 1, -1, -1):
            t = t * int(h[i + 1, i]) % p
            if not t:
                break
            c = t * int(h[i, k]) % p
            nxt[:i + 1] = (nxt[:i + 1] - c * polys[i] % p) % p
        polys.append(nxt)
    return [int(x) for x in polys[n]]


def charpoly(m) -> list[int]:
    """det(x I - m) of an integer matrix, constant term first."""
    n = len(m)
    bound = 2 * (1 + _size(m)) ** n + 1
    out, whole = [0] * (n + 1), 1
    for p in _primes():
        got, inv = _charpoly_mod(m, p), pow(whole, -1, p)
        out = [c + whole * ((g - c) * inv % p) for c, g in zip(out, got)]
        whole *= p
        if whole > bound:
            return [c - whole if 2 * c > whole else c for c in out]
    raise AssertionError


def _primitive(p) -> list[int]:
    p = list(p)
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    g = math.gcd(*p)
    return [c // g for c in p] if g > 1 else p


def _rest(a, b) -> list[int]:
    """A positive multiple of the remainder of a by b."""
    a, lead, sign = list(a), abs(b[-1]), 1 if b[-1] > 0 else -1
    while len(a) >= len(b):
        top, d = a.pop() * sign, len(a) - len(b) + 1
        a = [lead * c for c in a]
        if top:
            for i, v in enumerate(b[:-1]):
                a[i + d] -= top * v
    return _primitive(a or [0])


def common(a, b) -> list[int]:
    """The greatest common divisor of two integer polynomials, up to a factor."""
    a, b = _primitive(a), _primitive(b)
    if len(a) < len(b):
        a, b = b, a
    while any(b):
        if len(b) == 1:
            return [1]
        a, b = b, _rest(a, b)
    return a


def above(p, x: Fraction) -> int:
    """The number of different real roots of p that are greater than x (Sturm)."""
    p = _primitive(p)
    if len(p) < 2:
        return 0
    seq = [p, _primitive([i * c for i, c in enumerate(p)][1:])]
    while len(seq[-1]) > 1:
        r = _rest(seq[-2], seq[-1])
        if not any(r):
            break
        seq.append([-c for c in r])

    def at(q) -> int:
        num, den, value, power = x.numerator, x.denominator, 0, 1
        for c in reversed(q):
            value = value * num + c * power
            power *= den
        return value

    def changes(values) -> int:
        signs = [v > 0 for v in values if v]
        return sum(a != b for a, b in zip(signs, signs[1:]))
    return changes([at(q) for q in seq]) - changes([q[-1] for q in seq])
