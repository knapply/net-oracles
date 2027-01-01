"""The largest eigenvalue of a matrix without an element below 0, and its vector, with bounds that are proven and do not hang on how
the matrix is scaled. An eigenvalue solver is exact for a matrix a rounding away from the one it was given, and the eigenvalues of
an unsymmetric matrix can move by far more than that: a cycle of 181 arcs with weights from 1e-6 to 9e5 has 0.864, the geometric mean
of its weights, and numpy gives 1.26 or 1.67. A judge that trusts them calls a right vector wrong.

For a strongly connected matrix A and any positive x the largest eigenvalue lies between the least and the largest of (A x)_i / x_i
(Collatz and Wielandt). x is looked for on the matrix D^-1 A D, where D is taken from the largest geometric mean of a cycle, so
that no element is above that mean: the bounds start within a factor of the number of nodes."""
import math

import numpy as np

CLOSE = 1e-9                    # the bounds have met: relative


def _cycle_scale(a):
    """d > 0 with a_ij d_j / d_i at most the largest geometric mean of a cycle of a, but for rounding (Karp's mean, and the
    longest paths from there)."""
    n = len(a)
    with np.errstate(divide="ignore"):
        w = np.log(a)
    walks = [np.zeros(n)]
    for _ in range(n):
        walks.append((w + walks[-1][None, :]).max(axis=1))
    f = np.array(walks)
    ks = np.arange(n)[:, None]
    with np.errstate(invalid="ignore"):
        means = ((f[n][None, :] - f[:n]) / (n - ks)).min(axis=0)
    mean = float(means[np.isfinite(means)].max())
    p = np.zeros(n)
    for _ in range(n):
        q = np.maximum(p, (w - mean + p[None, :]).max(axis=1))
        if np.abs(q - p).max() <= 1e-13 * max(1.0, np.abs(q).max()):
            break
        p = q
    return p


def enclosure(a) -> tuple[float, float, np.ndarray, np.ndarray]:
    """(low, high, log d, b) of a strongly connected matrix without an element below 0: the largest eigenvalue lies in [low, high], b
    is D^-1 A D, whose rows sum to between the two, so d is the vector but for what vector() bounds."""
    a = np.asarray(a, dtype=float)
    n = len(a)
    if n == 1:
        return float(a[0, 0]), float(a[0, 0]), np.zeros(1), a
    d = _cycle_scale(a)
    with np.errstate(divide="ignore"):
        w = np.log(a)
    low, high, best, still = 0.0, math.inf, None, 0
    sizes = np.abs(w[np.isfinite(w)]).max(initial=0.0)
    for _ in range(100):
        # what rounding can have moved a sum: of its n terms, and of the exponents that stand for the elements
        room = 4 * (n + 4 + sizes + 2 * np.abs(d).max()) * np.finfo(float).eps
        b = np.exp(w + d[None, :] - d[:, None])
        s = b.sum(axis=1)
        lo, hi = float(s.min()) * (1 - room), float(s.max()) * (1 + room)
        if best is None or hi - lo < best[1] - best[0]:
            best, still = (lo, hi, d, b), 0
        else:
            still += 1
        low, high = max(low, lo), min(high, hi)
        if still > 3 or hi - lo <= 3 * room * hi:
            break
        try:                    # b is diagonally dominant below hi: the solve loses nothing to the scale
            y = np.linalg.solve(hi * (1 + 1e-13) * np.eye(n) - b, np.ones(n))
        except np.linalg.LinAlgError:
            break
        if not (np.isfinite(y).all() and y.min() > 0):
            y = s / s.max() + 0.5
        d = d + np.log(y)
        d = d - d.max()
    return low, high, best[2], best[3]


def met(low, high) -> bool:
    return high - low <= CLOSE * high


def vector(a) -> tuple[np.ndarray, float] | None:
    """(x, err): the vector of the largest eigenvalue of a strongly connected matrix, its largest number 1, each number of it right to
    the share err. With b's rows summing to s, the vector is d (1 + e) where (r I - b) e = s - r, so e is the group inverse of
    I - b / r on (s - r) / r. None where the bounds do not meet."""
    low, high, d, b = enclosure(a)
    if not met(low, high):
        return None
    n, r = len(b), (low + high) / 2
    x = np.exp(d - d.max())
    if n == 1:
        return x, 0.0
    m = np.eye(n) - b / b.sum(axis=1)[:, None]
    try:
        inv = np.linalg.inv(m + 1.0 / n)         # its rows on vectors: the group inverse but for a multiple of ones
    except np.linalg.LinAlgError:
        return None
    err = 2 * float(np.abs(inv).sum(axis=1).max()) * (high - low + float(np.abs(b.sum(axis=1) - r).max())) / r
    return x, err


def radius(a) -> tuple[float, float, list]:
    """(low, high, [(part, low, high)]) of any matrix without an element below 0: its largest eigenvalue is that of one of its
    strongly connected parts, listed in the order of runner/in_words.py _parts."""
    from runner.in_words import _parts
    a = np.asarray(a, dtype=float)
    out = [(p, *enclosure(a[np.ix_(p, p)])[:2]) for p in _parts(a)]
    return max((x[1] for x in out), default=0.0), max((x[2] for x in out), default=0.0), out


def values(a) -> tuple[np.ndarray, float] | None:
    """(eigenvalues, how far any of them can be off) of a matrix of any signs, by Bauer and Fike's bound: the condition of the matrix of
    vectors times what they leave over. The eigenvalues are those of the strong parts, so each part is taken by itself. None where the
    vectors of one are too close to one another to say anything, as they are where an eigenvalue has too few of them."""
    from runner.in_words import _parts
    a = np.asarray(a, dtype=float)
    found, off = [np.zeros(0)], 0.0
    for p in _parts(a) if len(a) else ():
        b = a[np.ix_(p, p)]
        vals, vecs = np.linalg.eig(b)
        cond = np.linalg.cond(vecs)
        if not cond < 1e12:
            return None
        left = np.linalg.norm(b @ vecs - vecs * vals, 2) + 4 * len(b) * np.finfo(float).eps * np.linalg.norm(b, 2)
        found.append(vals)
        off = max(off, float(np.linalg.norm(np.linalg.inv(vecs), 2) * left) * 1.01)
    return np.concatenate(found), off


def root(a) -> float | None:
    """The largest eigenvalue of a matrix without an element below 0, or None where its bounds do not meet."""
    low, high, _parts = radius(a)
    return (low + high) / 2 if met(low, high) or not high else None


def top_of(a) -> float | None:
    """The largest real part of an eigenvalue of any square matrix: root(a), or with an element below 0 what the solver gives where
    values() holds it to CLOSE; None where nothing is proven."""
    a = np.asarray(a, dtype=float)
    if not len(a):
        return None
    if (a >= 0).all():
        return root(a)
    got = values(a)
    if got is None or got[1] > CLOSE * max(abs(got[0])):
        return None
    return float(max(got[0].real))


def near_the_line(a, value, left, room=1e-7) -> bool:
    """Whether a vector that leaves `left` of a - value lies within `room` of the eigenvectors of `value`, where they are one line.
    What is left over does not say so by itself: beside an eigenvalue 2e-5 below, a thousandth of that one's vector leaves 2e-8 of an
    eigenvalue of 1 (two ties of weights 1 and 0.99998: 1, 1, 0.001, 0.001 where 1, 1, 0, 0 is due). The least singular value of
    a - value is 0, on that line, and the vector is no further from it than what it leaves over the second least."""
    n = len(a)
    return n == 1 or left <= room * float(np.linalg.svd(np.asarray(a, dtype=float) - value * np.eye(n), compute_uv=False)[-2])


def judged(a, x) -> str | None:
    """What is wrong with x as an eigenvector of the largest eigenvalue of a, a matrix without an element below 0; empty: nothing;
    None: not decided. Right is what a x leaves within 1e-7 of that eigenvalue and of the second least singular value of a less
    that eigenvalue (near_the_line), or what lies within 1e-7 of the vector that is
    proven; what leaves as little beside another eigenvalue that near is not decided. Wrong is only what leaves more than an error of 1e-9 in each of its numbers can: a right answer with that error leaves up to
    |a| times it, which on weights that lie far apart is much."""
    low, high, parts = radius(a)
    if not met(low, high) or not high:
        return None
    a, x = np.asarray(a, dtype=float), np.asarray(x, dtype=float)
    length = float(np.linalg.norm(x))
    if not length or not math.isfinite(length):
        return None
    ax = a @ x
    value = min(max(float(x @ ax) / length ** 2, low), high)
    # what is left over is taken in the scale the answer has, its largest number 1 or its length 1
    left = float(np.linalg.norm(ax - value * x))
    small = left <= 1e-7 * high
    if small and near_the_line(a, value, left):
        return ""
    if len(parts) == 1 and (due := vector(a)) is not None and due[1] < 1e-8:
        scale = 1 / np.linalg.norm(due[0]) if abs(length - 1) <= 1e-9 else 1.0         # length 1, or largest number 1
        if np.abs(due[0] * scale - x).max() <= 1e-7:
            return ""
    if small:
        return None
    if left > 1e-9 * math.sqrt(len(a)) * float(np.linalg.norm(a, 2)) + (high - low):
        return f"no eigenvector of the largest eigenvalue {float(value)!r}"
    return None


def solver_is_off(a) -> bool | None:
    """Whether numpy's largest eigenvalue, taken part by part, lies further than 1e-9 of itself outside the proven bounds, for a matrix
    without an element below 0: then a rule that rests on it says nothing. None where there are no such bounds."""
    from runner.in_words import _parts
    a = np.asarray(a, dtype=float)
    if not len(a) or (a < 0).any():
        return None
    low, high, _of_parts = radius(a)
    if not met(low, high):
        return None
    got = max(float(np.linalg.eigvals(a[np.ix_(p, p)]).real.max()) for p in _parts(a))
    return not low * (1 - CLOSE) <= got <= high * (1 + CLOSE)
