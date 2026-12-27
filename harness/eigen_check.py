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
computed and exact vector is at most ||F|| / (d - ||F||).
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
# |r| / (t - c) when every other eigenvalue lies below c < t: the part of y outside is stretched
# by at least t - c in r.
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


# Any eigenvector of a definition that writes it. That an eigenvalue is told from the others does not bound the error of
# its vector: that is about the rounding of the matrix over the distance to the next eigenvalue, 5e-9 for the Fiedler
# vector of a spider of 67 nodes whose second and third eigenvalues lie 4e-6 apart, relatively, where the entry allows
# 1e-9. `exact_vector` solves F(x, l) = (M x - l x, x_k - 1) = 0 by Newton's method from an eigensolver's pair, the
# residual formed in whole numbers from the exact matrix. Its last step proves the vector (Newton and Kantorovich): with
# C the computed inverse of the derivative J of F at a point z0, largest row sums and elements throughout,
#
#     q = |C F(z)|,   e = |I - C J| + |C| * (what J changes by between z0 and any point within 2 q of z)  < 1/2
#
# make z - C F(z) a contraction of the ball of radius 2 q around z into itself: there is one eigenpair in it, and each element
# of x is within 2 q of that eigenvector's. M need not be symmetric.
EXACT = 1e-18                   # the largest 2 q accepted, the largest element of x being about 1


def exact_root(q):
    """The square root of the fraction q >= 0, right to 2^-230."""
    from fractions import Fraction
    from math import isqrt
    return Fraction(isqrt((q.numerator << 460) // q.denominator), 1 << 230)


def exact_vector(exact, value: float, vec: np.ndarray) -> np.ndarray | None:
    """The eigenvector of the square matrix `exact` (rows of fractions or whole numbers) next to the eigenpair (value,
    vec) of an eigensolver, its largest element 1 and each element right to EXACT; None where that is not proved."""
    from fractions import Fraction
    n, one = len(exact), 1 << SHARP_BITS
    top = max((abs(Fraction(x)) for row in exact for x in row), default=Fraction(0))
    if n < 2 or not top or not np.isfinite(vec).all():
        return np.ones(n) if n == 1 else None
    size = Fraction(2) ** (top.numerator.bit_length() - top.denominator.bit_length())    # a power of 2 near the largest element
    rows = [[(j, int(Fraction(x) / size * one)) for j, x in enumerate(row) if x] for row in exact]  # each off by less than a unit
    m = np.zeros((n, n))
    for i, row in enumerate(rows):
        for j, x in row:
            m[i, j] = float(Fraction(x, one))
    k = int(np.argmax(np.abs(vec)))
    y = [int(Fraction(float(x)) * one) for x in vec / vec[k]]
    y[k] = one
    t = int(Fraction(float(value)) / size * one)
    units = (n + 3) * 4.0 / one                             # the rounding of an element of F, |x| and |l| being below 2 n
    for _ in range(12):
        z0, l0 = np.array([float(Fraction(x, one)) for x in y]), float(Fraction(t, one))
        j = np.zeros((n + 1, n + 1))
        j[:n, :n] = m - l0 * np.eye(n)
        j[:n, n], j[n, k] = -z0, 1.0
        try:
            c = np.linalg.inv(j)
        except np.linalg.LinAlgError:
            return None
        if not np.isfinite(c).all():
            return None
        most = float(np.abs(c).sum(axis=1).max())
        # the second term: the rounding of the product and of the elements of J
        rest = float(np.abs(np.eye(n + 1) - c @ j).sum(axis=1).max()) + (n + 4) * 2 * U * most * float(np.abs(j).sum(axis=1).max())
        for again in range(3):
            f = [(sum(x * y[i] for i, x in row) >> SHARP_BITS) - (t * y[r] >> SHARP_BITS) for r, row in enumerate(rows)] + [0]
            big = max(abs(x) for x in f) or 1
            step = c @ np.array([float(Fraction(x, big)) for x in f])
            scale = float(Fraction(big, one))
            q = float(np.abs(step).max()) * scale * (1 + 1e-9) + most * ((n + 4) * U * scale + units)
            moved = max(max(abs(float(Fraction(a, one)) - b) for a, b in zip(y, z0)), abs(float(Fraction(t, one)) - l0)) + 2 * q + 2 * U
            if rest + 2 * most * moved < 0.5 and 2 * q <= EXACT:
                return np.array([float(Fraction(x, one)) for x in y])
            y = [a - int(Fraction(float(s)) * big) for a, s in zip(y, step)]
            t -= int(Fraction(float(step[n])) * big)
            y[k] = one
            if max(abs(x) for x in y) > 2 * one or abs(t) > 4 * n * one:
                return None
    return None


def exact_pair(exact, value: float, left: np.ndarray, right: np.ndarray):
    """(left, right) singular vectors, of length 1, of the matrix `exact` (rows of fractions) next to the singular triple of
    an eigensolver, as `exact_vector` of [[0, X], [X', 0]] gives them; None where that does not prove them."""
    r, c = len(exact), len(exact[0])
    whole = [[0] * r + list(row) for row in exact] + [[row[j] for row in exact] + [0] * c for j in range(c)]
    x = exact_vector(whole, value, np.concatenate([left, right]))
    return None if x is None else (x[:r] / np.linalg.norm(x[:r]), x[r:] / np.linalg.norm(x[r:]))


def leading_pair(fx, sp, loops, w):
    """{"hubs", "authorities"}: the leading singular vectors where sp (hits_spectrum.classify) finds one alone, worked out
    from the exact matrix: the solver's are off by its rounding over the distance to the next singular value, which may be
    up to 1e-5 (hits_spectrum.DETERMINED). None where they are not proved."""
    block = sp.blocks[sp.cluster[0][0]]
    from fractions import Fraction
    ties = {}
    for i, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        x = Fraction(1) if w is None else Fraction(w[i])
        if s == t:
            ties[s, s] = ties.get((s, s), 0) + x * ({"twice": 2, "once": 1, "ignore": 0}[loops] if not fx.directed or loops == "ignore" else 1)
            continue
        for a, b in [(s, t)] + [(t, s)] * (not fx.directed):
            ties[a, b] = ties.get((a, b), 0) + x
    pair = exact_pair([[ties.get((i, j), 0) for j in block.cols] for i in block.rows], block.s[0], block.u[:, 0], block.vt[0])
    if pair is None:
        return None
    out = {}
    for which, nodes, x in (("hubs", block.rows, pair[0]), ("authorities", block.cols, pair[1])):
        out[which] = np.zeros(fx.n)
        out[which][nodes] = np.abs(x)        # the Perron vector of a block: nonnegative
    return out
