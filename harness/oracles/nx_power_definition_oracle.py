#!/usr/bin/env python3
"""Definition oracle for eigenvector centrality, Katz centrality, PageRank,
hubs and authorities, and the Google matrix, in the conventions of the
functions the area's tool sides call: each value is the exact fixed point
the measure is defined by, solved on the dense adjacency matrix, and not
an iterate stopped at a tolerance.

    eigenvector  the left Perron vector of A (x A = rho x, x >= 0, unit
                 length), where rho is positive and the nonnegative
                 eigenvector is unique up to scale: of the strongly
                 connected classes that reach rho, exactly one reaches
                 no other (perron.py; one class alone reaching rho is the
                 usual case). No value where rho = 0 (no cycle: A is
                 nilpotent) or two such classes exist.
    Katz         x = alpha A' x + 1, the sum of the series alpha^k A'^k 1,
                 where alpha rho < 1; NA (no value) where the series
                 diverges.
    PageRank     x = alpha (x P + dangling mass p) + (1 - alpha) p, P the
                 row-normalized A; the unique solution of the linear
                 system (alpha < 1).
    HITS         the leading left and right singular vectors of A, where
                 sigma_1 is simple (runner/hits_spectrum.py decides, from
                 the graph alone); NA without edges. Where the largest
                 singular values lie too close for double precision
                 (`unresolved`), the pair comes from integer arithmetic of
                 120 digits (perron_exact.py), or no value is written.

Every solve is checked before its value is written (`certified`): the
residual of the computed solution, carried through the inverse of the
system, bounds its distance from the exact one, and a value whose bound
exceeds SOLVED is not written. A is the summed adjacency (parallel edges
add up, an undirected edge both ways, a self-loop once). Weights must not
be negative: a negative weight is no walk count or transition probability,
and Perron-Frobenius theory does not hold.

    python3 oracles/nx_power_definition_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402  (no value: written NA)
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402
from eigen_check import leading_pair  # noqa: E402
from runner import hits_spectrum  # noqa: E402
import perron  # noqa: E402
import perron_exact  # noqa: E402

ORACLE = "definition"
AREA = "nx_power"
# Dense solves and eigendecompositions: seconds at this size, minutes beyond it.
MAX_NODES = 400
# A value is written only when its certified distance from the exact fixed point is below this,
# relative to the largest element.
SOLVED = 1e-13
# Two strongly connected classes whose Perron roots lie within this (relative) are a tie, or not
# told apart in double precision: no value.
TIE = 1e-8
SAME = 1e-13     # two class roots this close (relative) are taken for equal
EPS = 2.0 ** -52
NEGATIVE = "a negative weight: no nonnegative matrix"
NEAR = "two largest eigenvalues within 1e-8: which is the larger is not decided"
UNSETTLED = "the solution is not certified in double precision"


def matrix(fx, weighted):
    """Dense adjacency: A[u, v] for arcs u -> v (both ways when undirected,
    a self-loop once); parallel edges add up."""
    n = fx.n
    a = np.zeros((n, n))
    for i, (u, v) in enumerate(zip(fx.src, fx.tgt)):
        w = fx.weights[i] if weighted and fx.weighted else 1.0
        a[u, v] += w
        if not fx.directed and u != v:
            a[v, u] += w
    if weighted and fx.weighted and min(fx.weights, default=0) < 0:     # weights that cancel as written leave no tie, and no negative one
        from fractions import Fraction
        cells = {}
        for u, v, w in zip(fx.src, fx.tgt, fx.weights):
            for p in {(u, v)} if fx.directed else {(u, v), (v, u)}:
                cells[p] = cells.get(p, 0) + Fraction(repr(float(w)))
        for p, w in cells.items():
            if not w:
                a[p] = 0.0
    return a


def exact_residual(m, x, b, signed=False):
    """b - m x (or its absolute value, rounded up), the products and the sums in exact rational
    arithmetic (every double is a rational), rounded once at the end."""
    from fractions import Fraction
    n = m.shape[0]
    xs = [Fraction(float(t)) for t in x]
    out = np.zeros(n)
    for i in range(n):
        acc = Fraction(float(b[i]))
        for j in np.flatnonzero(m[i]):
            acc -= Fraction(float(m[i, j])) * xs[j]
        out[i] = float(acc) if signed else abs(float(acc)) * (1 + 2 * EPS) + 5e-324
    return out


def certified(m, b, shift=0.0):
    """(x, err, |m^-1|): the solution x of m x = b with a bound on its error, or None. x is LU's
    solution after two steps of iterative refinement. Its residual r = b - m x is formed exactly
    (exact_residual). With `inv` the computed inverse and d = ||I - inv m|| < 1/2 (largest row
    sum), m^-1 = (inv m)^-1 inv, so x* - x = m^-1 r is at most ||inv r|| / (1 - d) in the largest
    element: the bound is the size of the next correction, not |inv| |r|, and keeps the
    cancellation an accurate solution has (the rounding of the product inv r, (n + 1) eps |inv|
    |r|, is added). The system's own entries are doubles formed by one or two rounded operations
    (a weight over a row sum times alpha; a diagonal entry less `shift`), so the system solved is
    within eps (|m| + shift I) of the one meant, elementwise, and b within eps |b|: |inv| times
    that is added too. err is the one bound for every element."""
    n = m.shape[0]
    try:
        inv = np.linalg.inv(m)
        x = np.linalg.solve(m, b)
    except np.linalg.LinAlgError:
        return None
    for _ in range(2):
        x = x + np.linalg.solve(m, b - m @ x)
    if not np.all(np.isfinite(x)) or not np.all(np.isfinite(inv)):
        return None
    defect = float(np.abs(np.eye(n) - inv @ m).sum(axis=1).max())
    if not defect < 0.5:
        return None
    r = exact_residual(m, x, b, signed=True)
    data = EPS * (np.abs(m) @ np.abs(x) + abs(shift) * np.abs(x) + np.abs(b))
    absinv = np.abs(inv)
    worst = float(np.abs(inv @ r).max(initial=0.0)) + float(
        (absinv @ ((n + 1) * EPS * np.abs(r) + data)).max(initial=0.0))
    return x, np.full(n, worst / (1 - defect)), absinv / (1 - defect)


def solved(x, err):
    return float(err.max(initial=0.0)) <= SOLVED * max(float(np.abs(x).max(initial=0.0)), 1e-300)


def classes(a):
    """The strongly connected classes of the graph of a's nonzero entries (lists of nodes)."""
    n = a.shape[0]
    out_ = [np.flatnonzero(a[v]).tolist() for v in range(n)]
    index, low, on, stack, comps = {}, {}, set(), [], []
    for root in range(n):
        if root in index:
            continue
        work = [(root, iter(out_[root]))]
        index[root] = low[root] = len(index)
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in index:
                    index[w] = low[w] = len(index)
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(out_[w])))
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == index[v]:
                    comp = []
                    while True:
                        w = stack.pop()
                        on.discard(w)
                        comp.append(w)
                        if w == v:
                            break
                    comps.append(sorted(comp))
    return comps


def perron_roots(a):
    """The Perron root of every strongly connected class of the nonnegative matrix a, largest
    first: [(root, class)]. A class is irreducible, so its root is a simple eigenvalue of its
    block (Perron-Frobenius), and the eigenvalues of a are those of its classes' blocks together
    (Frobenius normal form): the spectral radius of a is a simple eigenvalue of a exactly when one
    class alone reaches it. A class of one node without a loop has root 0."""
    out = []
    for comp in classes(a):
        block = a[np.ix_(comp, comp)]
        if len(comp) == 1:
            root = float(block[0, 0])
        elif np.array_equal(block, block.T):
            root = float(np.linalg.eigvalsh(block)[-1])
        else:
            root = float(np.linalg.eigvals(block).real.max())
        out.append((root, comp))
    out.sort(key=lambda t: -t[0])
    return out


def _bordered(a, rho, k, x0=None):
    """The solution x of (a - rho I + e_k e_k') x = e_k, rho an exact rational, with a bound on
    its error: (x, err, |inverse|, s) or None, s the exact (a - rho I) x as fractions. The matrix
    is factorized in double precision at float(rho); x is then refined with residuals formed
    exactly, at the exact rho, until the correction stops shrinking (the residual itself can stop at the
    rounding of the rows of heavy weights while light rows are still wrong, by the processor's kernels), so the error left is that of
    the last correction and not of the factorization: every element of x - x* is at most
    ||inv r|| / (1 - defect) (as in `certified`), with defect bounding ||I - inv m|| for the exact
    m (the rounding of the diagonal, eps rho, is added to it)."""
    from fractions import Fraction
    n = a.shape[0]
    m = a - float(rho) * np.eye(n)
    m[k, k] += 1.0
    try:
        inv = np.linalg.inv(m)
    except np.linalg.LinAlgError:
        return None
    if not np.all(np.isfinite(inv)):
        return None
    absinv = np.abs(inv)
    defect = float(np.abs(np.eye(n) - inv @ m).sum(axis=1).max()) + 2 * EPS * float(rho) * float(absinv.sum(axis=1).max())
    if not defect < 0.5:
        return None
    rows = [[(int(j), Fraction(float(a[i, j]))) for j in np.flatnonzero(a[i])] for i in range(n)]

    def shifted(x):
        """(a - rho I) x exactly."""
        xs = [Fraction(float(t)) for t in x]
        return [sum((w * xs[j] for j, w in rows[i]), Fraction(0)) - rho * xs[i] for i in range(n)]

    x = inv[:, k].copy() if x0 is None else x0
    best = None
    for _ in range(8):
        s = shifted(x)
        r = np.array([float((1 if i == k else 0) - s[i] - (Fraction(float(x[k])) if i == k else 0))
                      for i in range(n)])
        step = inv @ r
        size = float(np.abs(step).max())
        if best is not None and size >= best[0]:
            break
        best = (size, x.copy(), r, s)
        x = x + step
    _size, x, r, s = best
    worst = float(np.abs(inv @ r).max()) + float((absinv @ ((n + 1) * EPS * np.abs(r))).max())
    return x, np.full(n, worst / (1 - defect)), absinv / (1 - defect), s


def _pivot(a, cls):
    """The node of the leading class at which the systems are bordered: where the product of the
    class's own left and right Perron vectors (both positive on it) is largest, by a rough power
    iteration. The choice bears on the conditioning of the systems only, never on their solution."""
    b = a[np.ix_(cls, cls)] + np.eye(len(cls))
    left = right = np.ones(len(cls))
    for _ in range(300):
        left = b.T @ left
        left = left / left.max()
        right = b @ right
        right = right / right.max()
    return cls[int(np.argmax(left * right))]


def eigenvector(fx, e):
    """The left Perron vector of A, unit length. `max_iter` is the tool's cap on its own
    iteration and no part of the value.

    With k a node of the leading class, on which the vector is positive, the vector v scaled to
    v_k = 1 is the one solution of (A' - rho I + e_k e_k') v = e_k: v solves it, and a null
    vector z of the matrix has u'(A' - rho I) z = 0 = -u_k z_k for the right Perron vector u
    (A u = rho u, positive on the leading class), so z_k = 0, z is a multiple of v and that
    multiple is z_k = 0. The same holds for u with A in place of A'.

    Certificate. The system is solved at a rational t, not at rho. Its solution x then has (A' -
    t I) x = s, and u's = (rho - t) u'x exactly for the exact u, so t + u's / u'x is rho; with
    the computed u it is rho to second order, and |rho - t| = |u's| / u'x to first (the sum
    formed exactly). The solutions at t and at rho differ by |rho - t| |M^-1| |x| at most, to
    first order (M the matrix at t; twice that is taken, for the higher orders). That and the
    error of the solve itself (_bordered) are the bound;
    t is corrected, in exact arithmetic, and the systems solved again until the bound is below
    SOLVED."""
    from fractions import Fraction
    n = fx.n
    a = matrix(fx, e.get("weighted"))
    if (a < 0).any():
        raise unit.Declined(NEGATIVE)
    roots = perron_roots(a)
    top = roots[0][0]
    if not top > 0:
        raise unit.Declined("no cycle: every eigenvalue is 0, no leading eigenvector")
    tied = [cls for root, cls in roots if root >= top * (1 - TIE)]
    if len(tied) > 1:
        # Several classes reach rho. The nonnegative eigenvector is still unique when all but
        # one of them feed another tied class (perron.py); it is then the Perron vector of the
        # block of the nodes the last class reaches, 0 elsewhere. That is decided only where
        # the roots are equal to rounding: roots apart by more than SAME but less than TIE are
        # not told from equal ones in double precision, and the vector depends on which holds.
        if any(root < top * (1 - SAME) for root, cls in roots[:len(tied)]):
            raise unit.Declined(NEAR)
        final = perron.final_classes(a, tied)
        if len(final) > 1:
            raise unit.Declined("the largest eigenvalue is repeated: not unique")
        support = final[0][1]
        if len(support) < n:
            sub = _perron_vector(a[np.ix_(support, support)])
            x = np.zeros(n)
            x[support] = sub
            return list(x)
        raise RuntimeError("every node is reached from the last class, so it is the only one: a contradiction")
    return _perron_vector(a)


def _perron_vector(a):
    """eigenvector's solve, for a nonnegative matrix in which one class alone reaches rho > 0."""
    from fractions import Fraction
    n = a.shape[0]
    roots = perron_roots(a)
    top = roots[0][0]
    if len(roots) > 1 and roots[1][0] >= top * (1 - TIE):
        raise unit.Declined(NEAR)
    k = _pivot(a, roots[0][1])
    rho = Fraction(top)
    x = u = None
    for _ in range(6):
        left = _bordered(a.T, rho, k, x)
        right = _bordered(a, rho, k, u)
        if left is None or right is None:
            raise unit.Declined(UNSETTLED)
        x, err, inv, s = left
        u = right[0]
        ux = float(u @ x)
        if not ux > 0:
            raise unit.Declined(UNSETTLED)
        us = sum((Fraction(float(ui)) * t for t, ui in zip(s, u)), Fraction(0))
        drho = abs(float(us)) / ux
        total = err + 2 * drho * (inv @ np.abs(x))
        if solved(x, total):
            x = np.where(np.abs(x) < 1e-15 * np.abs(x).max(), 0.0, x)
            if (x < 0).any():
                raise unit.Declined(UNSETTLED)
            return list(x / np.linalg.norm(x))
        rho += us / Fraction(ux)
    raise unit.Declined(UNSETTLED)


def katz(fx, e):
    """sum_k alpha^k A'^k 1 = (I - alpha A')^-1 1 where alpha rho(A) < 1; [NA] where the series
    diverges; None where alpha rho is within TIE of 1 (not decided in double precision)."""
    n = fx.n
    a = matrix(fx, e.get("weighted"))
    if (a < 0).any():
        raise unit.Declined(NEGATIVE)
    alpha = e.get("alpha", 0.1)
    rho = perron_roots(a)[0][0]
    if alpha * rho >= 1 + TIE:
        return [NA]
    if alpha * rho > 1 - TIE:
        raise unit.Declined("alpha times the largest eigenvalue is 1 within rounding: whether the sum converges is not decided")
    got = certified(np.eye(n) - alpha * a.T, np.ones(n))
    if got is None or not solved(got[0], got[1]):
        raise unit.Declined(UNSETTLED)
    x = got[0]
    if e.get("normalized", True):
        x = x / np.linalg.norm(x)
    return list(x)


def pagerank(fx, e):
    n = fx.n
    a = matrix(fx, e.get("weighted"))
    if (a < 0).any():
        raise unit.Declined(NEGATIVE)
    alpha = e.get("alpha", 0.85)
    s = a.sum(axis=1)
    if e.get("personalization") == "mod3":
        p = np.array([v % 3 for v in range(n)], dtype=float)
        if not p.sum() > 0:
            raise unit.Declined("one node: the weights of the restart add up to 0")
        p = p / p.sum()
    else:
        p = np.full(n, 1.0 / n)
    # x = alpha (x P + (x . dangling) p) + (1 - alpha) p, as a column system in T' = alpha (P +
    # dangling p')'.
    t = np.zeros((n, n))
    for u in range(n):
        t[u] = a[u] / s[u] if s[u] > 0 else p
    got = certified(np.eye(n) - alpha * t.T, (1 - alpha) * p)
    if got is None or not solved(got[0], got[1]):
        raise unit.Declined(UNSETTLED)
    return list(got[0])


def hits(fx, e):
    """Hubs then authorities: the leading singular vectors of A where sigma_1 is simple, each
    summing to 1, or (not normalized) each with largest element 1."""
    a = matrix(fx, e.get("weighted"))
    if (a < 0).any():
        raise unit.Declined(NEGATIVE)
    if not a.any():
        return [NA]
    sp = hits_spectrum.classify(a)
    if sp.cls == "unresolved":
        near = sorted({b for b, _k in sp.cluster})
        pair = perron_exact.leading([(sp.blocks[b].rows, sp.blocks[b].cols) for b in near], a)
    else:
        pair = leading_pair(fx, sp, "once", fx.weights if e.get("weighted") and fx.weighted else None) if sp.cls == "unique" else None
        if sp.cls == "unique" and pair is None:
            raise unit.Declined(UNSETTLED)
        pair = pair and list(pair.values())
    if sp.cls == "not_unique" or pair is None:
        raise unit.Declined("the largest singular value is repeated: hubs and authorities are not unique")
    out = []
    for x in pair:
        out += list(x / (x.sum() if e.get("normalized", True) else x.max()))
    return out


def google(fx, e):
    n = fx.n
    a = matrix(fx, e.get("weighted"))
    alpha = e.get("alpha", 0.85)
    p = [1.0 / n] * n
    out = []
    for u in range(n):
        row = [float(t) for t in a[u]] if sum(a[u]) else p[:]
        s = sum(row)
        out += [alpha * (row[v] / s) + (1 - alpha) * p[v] for v in range(n)]
    return out


FUNCS = {"nxp_eigenvector": eigenvector, "nxp_katz": katz, "nxp_pagerank": pagerank,
         "nxp_hits": hits, "nxp_google": google}


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    if fx.n == 0:
        raise unit.Declined("no nodes")
    fn = v["params"]["fn"]
    if fn != "nxp_google":
        unit.within(fx.n, MAX_NODES)
    return FUNCS[fn](fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
