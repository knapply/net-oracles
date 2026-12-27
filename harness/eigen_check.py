"""A check of a symmetric eigendecomposition that does not rely on the solver that made it.

The definition oracles of the spectrum and eigenvector entries take their eigenvalues from
numpy's symmetric eigensolver (LAPACK), and so, in the end, does every tool they are compared
with. Two sides that agree then show that they built the same matrix, not that the eigenvalues
are right. `certified_eigh` closes that: it returns the solver's eigenpairs only after bounding
their distance from the exact ones by matrix products alone.

The bound. Let M be symmetric, V the computed vectors (columns), L the computed values, and

    R = M V - V diag(L)        (the residuals)
    G = V'V - I                (the departure from orthonormality), g = ||G|| < 1.

Write V = Q P, Q orthogonal and P = (V'V)^(1/2) (polar decomposition), so ||P - I|| <= g and
||P^-1|| <= 1 / (1 - g). Then M Q = (V diag(L) + R) P^-1 gives

    Q'M Q = P diag(L) P^-1 + Q'R P^-1 = diag(L) + F,
    ||F|| <= (||R|| + 2 max|L| g) / (1 - g).

Q'M Q has the eigenvalues of M, so by Weyl's theorem the k-th smallest eigenvalue of M is within
||F|| of the k-th smallest of L: every eigenvalue, with its multiplicity, is certified to that
bound. The norms are taken as Frobenius norms (upper bounds of the spectral norms), and the
rounding of forming R and G in double precision, at most (n + 2) u (||M|| ||V|| + max|L| ||V||)
and (n + 2) u ||V||^2 in the same norms, is added. A solver that returned wrong values, or
vectors that are not eigenvectors, fails the bound whatever its own error estimate says.

That last term grows with n and with the Frobenius norms, and from about 250 nodes on it alone can
exceed what is asked, however exact the solver was. The bound asked for is not widened for it: R and G are
then formed again by the error-free splitting of Ozaki, Ogita, Oishi and Rump (2012, "Error-free
transformations of matrix multiplication by using fast routines of matrix multiplication and its
applications"). `split` writes X = X1 + X2 exactly, X1 holding so few leading bits of each vector that the
products X1'Y1 are formed without any rounding; then

    X'Y = X1'Y1 + X1'Y2 + X2'Y,

and only the last two, whose factors X2 and Y2 are about 2^-21 times smaller, round: by at most
(n + 2) u (||X1|| ||Y2|| + ||X2|| ||Y||). `split_bound` adds u times the terms of the additions and of
V diag(L).

For a simple eigenvalue whose distance to the rest of the spectrum is d, the angle between its
computed and exact vector is at most ||F|| / (d - ||F||) (Davis and Kahan).
"""
from __future__ import annotations

import numpy as np

U = 2.0 ** -53
# The certified bound must be below this multiple of the matrix's scale (its largest absolute
# row sum, at least 1) for the values to be written: a hundred times tighter than the entries'
# tolerances of 1e-9.
CERTIFIED = 1e-11


def eigen_bound(m: np.ndarray, vals: np.ndarray, vecs: np.ndarray) -> float:
    """The bound ||F|| above on every eigenvalue of the symmetric m, from its computed pairs;
    inf where the vectors are too far from orthonormal to bound anything."""
    n = m.shape[0]
    if n == 0:
        return 0.0
    r = m @ vecs - vecs * vals
    g = vecs.T @ vecs - np.eye(n)
    top = float(np.abs(vals).max())
    nv = float(np.linalg.norm(vecs))
    nr = float(np.linalg.norm(r)) + (n + 2) * U * (float(np.linalg.norm(m)) + top) * nv
    ng = float(np.linalg.norm(g)) + (n + 2) * U * nv * nv
    if not ng < 0.5:
        return float("inf")
    return (nr + 2 * top * ng) / (1 - ng)


def split(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(x1, x2), x = x1 + x2 exactly, column by column: x1'y1 is exact in double precision for the x1, y1 of
    any two matrices split here with as many rows (each term is a multiple of one power of two and their sum
    keeps within 53 bits of it, in any order)."""
    bits = int(np.ceil((53 + np.log2(max(1, x.shape[0]))) / 2))
    top = np.abs(x).max(axis=0, initial=0.0)
    _m, e = np.frexp(top)                       # top <= 2^e
    sigma = np.where(top > 0, np.ldexp(1.0, e + bits), 0.0)
    x1 = (x + sigma) - sigma
    return x1, x - x1


def split_bound(m: np.ndarray, vals: np.ndarray, vecs: np.ndarray) -> float:
    """eigen_bound with R and G formed by error-free splitting (see above)."""
    n = m.shape[0]
    if n == 0:
        return 0.0
    norm = lambda x: float(np.linalg.norm(x))   # noqa: E731
    m1, m2 = split(m)                           # by columns, which are its rows: m is symmetric
    v1, v2 = split(vecs)
    nv, top = norm(vecs), float(np.abs(vals).max())
    tiny = 4 * n * n * 2.0 ** -1074             # underflow of single products

    def formed(exact, x1, x2, y2, y, minus, off):
        """(norm of x'y - minus, bounded): exact = x1'y1; `off` bounds the rounding of `minus`."""
        a, b, c = exact - minus, x1.T @ y2, x2.T @ y
        rounding = (n + 2) * U * (norm(x1) * norm(y2) + norm(x2) * norm(y)) + 4 * U * (norm(a) + norm(b) + norm(c))
        return norm(a + b + c) + rounding + off + tiny
    nr = formed(m1.T @ v1, m1, m2, v2, vecs, vecs * vals, U * top * nv)
    ng = formed(v1.T @ v1, v1, v2, v2, vecs, np.eye(n), 0.0)
    if not ng < 0.5:
        return float("inf")
    return (nr + 2 * top * ng) / (1 - ng)


def rises(exact, vals: np.ndarray, vecs: np.ndarray) -> bool:
    """Whether the symmetric matrix `exact` (rows of fractions, each adding up to 0) has an eigenvalue above 0, however
    small beside its elements; `vals`, `vecs`: its eigenpairs by an eigensolver. The constant vector is an eigenvector of
    eigenvalue 0, and so is that of each row of zeros. Where the solver's next is below 0 by more than its error, 0 is the largest. Else -M
    is eliminated by its largest diagonal element in 80 digits: M has no eigenvalue above 0 just where no
    diagonal element of -M turns negative on the way and the row of one that is 0 is 0."""
    from decimal import Decimal, localcontext
    n, zeros = len(exact), sum(not any(row) for row in exact)
    if n - zeros < 2:
        return False
    floats = np.array([[float(x) for x in row] for row in exact])
    if vals[-2 - zeros] < -eigen_bound(floats, vals, vecs) - 2 * n * U * float(np.abs(floats).max()):
        return False
    with localcontext() as c:
        c.prec, c.Emin = 80, -10 ** 9
        m = [[-Decimal(x.numerator) / Decimal(x.denominator) for x in row] for row in exact]
        none = max(abs(x) for row in m for x in row) * Decimal("1e-60")       # what the elimination leaves of a 0
        left = [i for i in range(n) if any(exact[i])]
        while left:
            p = max(left, key=lambda i: m[i][i])
            if any(m[i][i] < -none for i in left):
                return True
            if m[p][p] <= none:
                return any(abs(m[i][j]) > none for i in left for j in left)
            left.remove(p)
            for i in left:
                f = m[i][p] / m[p][p]
                if f:
                    for j in left:
                        m[i][j] -= f * m[p][j]
    return False


def certified_eigh(m: np.ndarray):
    """(values ascending, vectors, bound) of the symmetric matrix m from numpy.linalg.eigh, or a
    RuntimeError when the bound exceeds CERTIFIED times the matrix's scale: an eigenvalue that is
    not certified is not written."""
    vals, vecs = np.linalg.eigh(m)
    bound = eigen_bound(m, vals, vecs)
    scale = (float(np.abs(m).sum(axis=1).max(initial=0.0)) or 1.0)
    if not bound <= CERTIFIED * scale:
        bound = split_bound(m, vals, vecs)
    if not bound <= CERTIFIED * scale:
        raise RuntimeError(f"eigenvalues of a {m.shape[0]} x {m.shape[0]} matrix certified only to {bound:.3g} "
                           f"(scale {scale:.3g}): not written")
    return vals, vecs, bound


def certified_eigvalsh(m: np.ndarray) -> np.ndarray:
    """numpy.linalg.eigvalsh(m), returned once certified_eigh's bound covers it: the values-only
    driver may differ from the certified values in the last bits, and that difference is added."""
    vals = np.linalg.eigvalsh(m)
    cert, _vecs, bound = certified_eigh(m)
    scale = (float(np.abs(m).sum(axis=1).max(initial=0.0)) or 1.0)
    total = bound + float(np.abs(vals - cert).max(initial=0.0))
    if not total <= CERTIFIED * scale:
        raise RuntimeError(f"eigenvalues certified only to {total:.3g} (scale {scale:.3g}): not written")
    return vals


# The second check: how many eigenvalues lie above a number, counted without an eigensolver.
#
# For symmetric M and a number s let M - s I = P L D L' P' + E, L unit lower triangular and D block
# diagonal (Bunch and Kaufman's factorization, LAPACK's sytrf). Sylvester's law of inertia gives
# P L D L' P' as many positive eigenvalues as D has, and by Weyl's theorem each eigenvalue of M - s I
# is within e = ||E|| of the same one of P L D L' P'. If D has p positive eigenvalues, then at most p
# eigenvalues of M are above s + e and at least p are above s - e. E is formed from the factors
# by a matrix product and its norm bounded, so nothing is taken from the factorization on trust.
STURM = 1e-10  # half the width of the interval each eigenvalue is held in, times the scale


def _positive(d: np.ndarray) -> int:
    """The positive eigenvalues of a symmetric block diagonal matrix with blocks of order 1 and 2, the
    signs of a block's determinant and trace taken in exact arithmetic."""
    from fractions import Fraction
    n, i, count = d.shape[0], 0, 0
    while i < n:
        if i + 1 < n and d[i + 1, i] != 0:
            a, b, c = Fraction(float(d[i, i])), Fraction(float(d[i + 1, i])), Fraction(float(d[i + 1, i + 1]))
            det, trace = a * c - b * b, a + c
            count += 1 if det < 0 else (2 if det > 0 and trace > 0 else (1 if det == 0 and trace > 0 else 0))
            i += 2
        else:
            count += d[i, i] > 0
            i += 1
    return int(count)


def count_above(m: np.ndarray, s: float) -> tuple[int, float]:
    """(p, e): at most p eigenvalues of the symmetric m are above s + e, at least p are above s - e."""
    from scipy.linalg import ldl
    n = m.shape[0]
    shifted = m - s * np.eye(n)
    lu, d, _perm = ldl(shifted, lower=True)
    ld = lu @ d
    err = float(np.linalg.norm(shifted - ld @ lu.T))
    # rounding: of the shift, of the two products (|L| |D| |L'|) and of the difference
    err += (2 * n + 4) * U * float(np.linalg.norm(np.abs(lu) @ np.abs(d) @ np.abs(lu.T)))
    err += 4 * U * (float(np.linalg.norm(m)) + abs(s) * np.sqrt(n))
    return _positive(d), err


def certify_position(m: np.ndarray, value: float, rank: int) -> None:
    """Raises unless the rank-th largest eigenvalue of m (1 the largest) is `value` to within STURM
    times the scale of m, by two counts: fewer than `rank` eigenvalues above the interval, and at
    least `rank` above its lower end. For rank 1 the first count is 0: no eigenvalue is larger."""
    width = STURM * (float(np.abs(m).sum(axis=1).max(initial=0.0)) or 1.0)
    above, e1 = count_above(m, value + width / 2)
    below, e2 = count_above(m, value - width / 2)
    if not max(e1, e2) <= width / 2:
        raise RuntimeError(f"the factorization leaves {max(e1, e2):.3g}, more than half the interval {width:.3g}")
    if above >= rank:
        raise RuntimeError(f"{above} eigenvalues above {value!r}: it is not number {rank} from the top")
    if below < rank:
        raise RuntimeError(f"{below} eigenvalues above {value!r} less {width:.3g}: it is not number {rank} from the top")


# The leading eigenvector beyond double precision, for a definition that asks whether an element of it is zero.
#
# An eigensolver leaves about 1e-16 / gap in an element that is zero, and how much depends on the processor its kernels
# are written for: 3e-13 or 1.2e-12 in the middle of a path of 427 nodes, on either side of a threshold of 1e-12.
# `sharp_leading` corrects the vector until its residual, formed in whole numbers from the exact matrix, proves it: for
# the vector y, a number t and r = M y - t y, the sine of the angle between y and the leading eigenvector is at most
# |r| / (t - c) when every other eigenvalue lies below c < t (Davis and Kahan 1970).
SHARP_BITS = 200                # after the binary point, some 60 decimal digits
SHARP = 1e-20                   # the largest bound accepted


def sharp_leading(exact, vals: np.ndarray, vecs: np.ndarray) -> np.ndarray:
    """The eigenvector of the largest eigenvalue of the symmetric matrix `exact` (rows of fractions), its largest
    element 1, each element right to 1e-19: from the eigenpairs `vals`, `vecs` of an eigensolver on the same matrix.
    RuntimeError where that is not proved."""
    from fractions import Fraction
    n, one = len(exact), 1 << SHARP_BITS
    if n == 1:
        return np.ones(1)
    m = np.empty((n, n), dtype=object)
    for i, row in enumerate(exact):
        m[i] = [x.numerator * one // x.denominator for x in row]                   # each off by less than one unit
    floats = np.array([[float(x) for x in row] for row in exact])
    # from the certified places of both; the last term is for the rounding of the elements to doubles
    apart = float(vals[-1] - vals[-2]) - 2 * eigen_bound(floats, vals, vecs) - 2 * n * U * float(np.abs(floats).max())
    if not apart > 0:
        raise RuntimeError("the leading eigenvalue is not told from the next")
    top = int(np.argmax(np.abs(vecs[:, -1])))
    y = np.array([int(Fraction(float(x)) * one) for x in vecs[:, -1] / vecs[top, -1]], dtype=object)
    for _ in range(12):
        my = np.array([int(x) >> SHARP_BITS for x in m @ y], dtype=object)
        t = int(my @ y) * one // int(y @ y)                                        # Rayleigh's quotient
        r = np.array([int(a) - (t * int(b) >> SHARP_BITS) for a, b in zip(my, y)], dtype=object)
        # rounding: of the elements of M and of the two products, less than 2 n + 2 units an element (|y| <= 1 or a little more)
        length = (float(Fraction(int(r @ r), one * one)) ** 0.5 + n ** 0.5 * (2 * n + 2) / one) / float(Fraction(int(y @ y), one * one)) ** 0.5
        # t lies above every other eigenvalue by `apart` less its own distance from the leading one, which `length` bounds
        if length < apart / 4 and 2 * length / apart * n ** 0.5 <= SHARP:
            return np.array([float(Fraction(int(x), int(y[top]))) for x in y])
        size = max(abs(int(x)) for x in r) or 1
        step = vecs[:, :-1].T @ np.array([float(Fraction(int(x), size)) for x in r])
        step = vecs[:, :-1] @ (step / (vals[-1] - vals[:-1]))
        y += np.array([int(Fraction(float(x)) * size) for x in step], dtype=object)
    raise RuntimeError(f"the leading eigenvector of a {n} x {n} matrix is not proved to {SHARP:g}")
