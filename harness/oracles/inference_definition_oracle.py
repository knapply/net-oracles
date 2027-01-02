#!/usr/bin/env python3
"""Golden values for the inference area computed directly from the
definitions (manifest/inference.yaml has the inputs and
conventions).

- LR-QAP: logistic regression of the 0/1 dyads on an intercept and two
  dyadic covariates by Newton's method on the log-likelihood (dense solves);
  exact permutation p-values by enumerating every one of the n! relabelings
  (Y-permutation, Krackhardt 1988; double semi-partialling, Dekker,
  Krackhardt and Snijders 2007, with the residuals of each column on the
  others from ordinary least squares); Monte Carlo p-values over relabelings
  drawn by numpy's generator, compared with sna's within the manifest's
  binomial band.
- Network autocorrelation: covariance, correlation, Moran's I and Geary's C
  at lags 0 to 3 in exact rational arithmetic, from breadth-first geodesic
  distances; exact p-values over all n! relabelings of y.

This oracle is deliberately slow and simple. Each fit has a hard time limit of 300 seconds
(cell_limit.py, on every platform) and Newton's method at most 100 iterations.

    python3 oracles/inference_definition_oracle.py
"""

from __future__ import annotations

import itertools
import math
import sys
from collections import deque
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
from spectral_radius import spectral_radius  # noqa: E402
import unit  # noqa: E402
import cell_limit  # noqa: E402

ORACLE = "definition"
AREA = "inference"
MAX_NODES = 200
MAX_EXACT = 8
CELL_TIME_LIMIT = 300
TIE_EPS = 1e-10
NAN = float("nan")


# ---- inputs ---------------------------------------------------------------

def num7(n):
    return [(7 * v) % 11 for v in range(n)]


def simple_adjacency(fx):
    n = fx.n
    a = [[0] * n for _ in range(n)]
    for u, v in zip(fx.src, fx.tgt):
        if u == v:
            continue
        a[u][v] = 1
        if not fx.directed:
            a[v][u] = 1
    return a


def dyad_rule(rule, n):
    y = num7(n)
    m = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if rule == "dmat":
                m[i][j] = (i + 2 * j) % 5
            elif rule == "smat":
                m[i][j] = (i + j) % 4
            else:
                m[i][j] = abs(y[i] - y[j])
    return m


# ---- LR-QAP ---------------------------------------------------------------

def cells(n, directed):
    """Dyads column by column: every ordered pair off the diagonal, or the
    lower triangle (row > column)."""
    return [(r, c) for c in range(n) for r in range(n) if (r != c if directed else r > c)]


def read(m, r, c, directed):
    if not directed and r < c:
        return m[c][r]
    return m[r][c]


def logistic_fit(x, y):
    """(coefficients, standard errors, log-likelihood) or None when Newton's
    method does not converge in 100 iterations (no finite estimate)."""
    beta = np.zeros(x.shape[1])
    for _ in range(100):
        eta = x @ beta
        p = 1.0 / (1.0 + np.exp(-eta))
        w = p * (1.0 - p)
        info = x.T @ (x * w[:, None])
        grad = x.T @ (y - p)
        try:
            step = np.linalg.solve(info, grad)
        except np.linalg.LinAlgError:
            return unit.nothing("the likelihood of the logistic model has no maximum")
        beta = beta + step
        if np.max(np.abs(beta)) > 50:
            return unit.nothing("the likelihood of the logistic model has no maximum")
        if np.all(np.abs(step) <= 1e-12 * (1.0 + np.abs(beta))):
            eta = x @ beta
            p = 1.0 / (1.0 + np.exp(-eta))
            info = x.T @ (x * (p * (1.0 - p))[:, None])
            try:
                cov = np.linalg.inv(info)
            except np.linalg.LinAlgError:
                return unit.nothing("the likelihood of the logistic model has no maximum")
            ll = float(np.sum(y * eta - np.logaddexp(0.0, eta)))
            return beta, np.sqrt(np.diag(cov)), ll
    return unit.nothing("the likelihood of the logistic model has no maximum")


def no_maximum(x, y):
    """Whether the logistic likelihood of y on x (three columns of whole numbers) has no maximum at a finite point: the
    columns are collinear, or some b other than 0 has x b >= 0 wherever y is 1 and x b <= 0 wherever it is 0, so that the
    likelihood never falls along b. Newton's steps can come to rest there all the same, at a point where every weight is
    0 but for rounding. The b form a cone, and one with any b in it has an edge, to which two of the rows are orthogonal:
    the cross products of the distinct rows are all there is to try, in whole numbers. The permuted fits of the exact
    entries are asked too (lr_qap_permuted, `exact`), those of the drawn ones are not: on 1,000 relabelings of 23 networks
    of up to 40 nodes, y permuted, Newton's end was right."""
    if np.linalg.matrix_rank(x) < x.shape[1]:
        return True
    s = np.unique((x * (2 * y - 1)[:, None]).astype(np.int64), axis=0)
    if 6 * int(np.abs(s).max()) ** 3 >= 2 ** 62:
        raise ArithmeticError("the cross products of the rows do not fit 64 bits")
    i, j = np.triu_indices(len(s), 1)
    v = np.cross(s[i], s[j]) @ s.T
    return bool((((v >= 0).all(axis=1) | (v <= 0).all(axis=1)) & (v != 0).any(axis=1)).any())


def ols_residuals(x, y):
    coef, *_ = np.linalg.lstsq(x, y, rcond=None)
    return y - x @ coef


def whole_residuals(others, col):
    """The residuals of `col` on the two columns `others`, all of whole numbers, times a positive number that makes them
    whole: det(G) col - others adj(G) others' col with G = others' others, divided by the greatest common divisor.
    Whether the likelihood has a maximum does not change when a column is multiplied by a positive number."""
    o = [[int(v) for v in row] for row in others.tolist()]
    c = [int(v) for v in col.tolist()]
    g = [[sum(row[i] * row[j] for row in o) for j in range(2)] for i in range(2)]
    det = g[0][0] * g[1][1] - g[0][1] * g[1][0]
    if det <= 0:
        raise ArithmeticError("the other two columns are collinear")
    b = [sum(row[i] * v for row, v in zip(o, c)) for i in range(2)]
    coef = [g[1][1] * b[0] - g[0][1] * b[1], g[0][0] * b[1] - g[1][0] * b[0]]
    res = [det * v - row[0] * coef[0] - row[1] * coef[1] for row, v in zip(o, c)]
    k = math.gcd(*res) or 1
    return [v // k for v in res]


def lrqap_design(fx):
    n = fx.n
    a = simple_adjacency(fx)
    cs = cells(n, fx.directed)
    x1 = dyad_rule("dmat" if fx.directed else "smat", n)
    x2 = dyad_rule("adiff", n)
    y = np.array([read(a, r, c, fx.directed) for r, c in cs], dtype=float)
    x = np.column_stack([np.ones(len(cs)),
                         [read(x1, r, c, fx.directed) for r, c in cs],
                         [read(x2, r, c, fx.directed) for r, c in cs]])
    return a, cs, x, y


def lr_qap_fit(fx):
    a, cs, x, y = lrqap_design(fx)
    fit = None if no_maximum(x, y) else logistic_fit(x, y)
    if fit is None:
        return None
    beta, se, ll = fit
    z = beta / se
    p = x.shape[1]
    dev = -2.0 * ll
    ybar = y.mean()
    null_dev = -2.0 * float(np.sum(y * np.log(ybar) + (1 - y) * np.log(1 - ybar)))
    return [tuple(beta), tuple(se), tuple(z),
            (dev, dev + 2 * p, dev + p * np.log(len(y))), (null_dev,)]


def tail_counts(stats, observed):
    le = ge = ab = valid = 0
    tol = TIE_EPS * max(1.0, abs(observed))
    for s in stats:
        if s != s:
            continue
        valid += 1
        le += s <= observed + tol
        ge += s >= observed - tol
        ab += abs(s) >= abs(observed) - tol
    return le, ge, ab, valid


def lr_qap_exact(fx, method):
    return lr_qap_permuted(fx, method, lambda: itertools.permutations(range(fx.n)), exact=True)


def settled_fit(x, y, whole):
    """logistic_fit(x, y), None where the likelihood has no maximum, which is decided in whole numbers on `whole`, the
    same columns up to positive factors (no_maximum), and not by where Newton's steps end. The two must say the same:
    steps that end where there is no maximum, or none where there is one, stop the cell."""
    gone = no_maximum(whole, y)
    fit = logistic_fit(x, y)
    if gone != (fit is None):
        raise AssertionError("the likelihood has " + ("no maximum, and Newton's steps came to rest" if gone
                             else "a maximum that Newton's steps did not reach"))
    return fit


def lr_qap_monte_carlo(fx, method, reps, seed):
    """The permutation p-values over `reps` uniform relabelings drawn by
    numpy's PCG64 (numpy.random.default_rng(seed).permutation), the
    permutation draws only (sna's convention)."""
    def draws():
        rng = np.random.default_rng(seed)
        return [tuple(int(v) for v in rng.permutation(fx.n)) for _ in range(reps)]
    return lr_qap_permuted(fx, method, draws)


def lr_qap_permuted(fx, method, relabelings, exact=False):
    """`exact`: whether each permuted model has a maximum is decided in whole numbers (settled_fit); otherwise Newton's
    end says it, as logistic_fit states."""
    a, cs, x, y = lrqap_design(fx)
    n = fx.n
    fit = None if no_maximum(x, y) else logistic_fit(x, y)
    if fit is None:
        return None
    observed = fit[0] / fit[1]
    k = x.shape[1]
    draws = [[] for _ in range(k)]
    if method == "y":
        for perm in relabelings():
            yp = np.array([read(a, perm[r], perm[c], fx.directed) for r, c in cs], dtype=float)
            f = settled_fit(x, yp, x) if exact else logistic_fit(x, yp)
            for col in range(k):
                draws[col].append(NAN if f is None else f[0][col] / f[1][col])
    else:
        for col in range(k):
            others = np.delete(x, col, axis=1)
            res = ols_residuals(others, x[:, col])
            rm = [[NAN] * n for _ in range(n)]
            for (r, c), v in zip(cs, res):
                rm[r][c] = v
            if exact:
                wm = [[0] * n for _ in range(n)]
                for (r, c), v in zip(cs, whole_residuals(others, x[:, col])):
                    wm[r][c] = v
            for perm in relabelings():
                xp = np.array([read(rm, perm[r], perm[c], fx.directed) for r, c in cs])
                if exact:
                    wp = np.array([read(wm, perm[r], perm[c], fx.directed) for r, c in cs], dtype=float)
                    f = settled_fit(np.column_stack([others, xp]), y, np.column_stack([others, wp]))
                else:
                    f = logistic_fit(np.column_stack([others, xp]), y)
                draws[col].append(NAN if f is None else f[0][-1] / f[1][-1])
    out = []
    counts = [tail_counts(draws[col], observed[col]) for col in range(k)]
    for idx in range(3):
        out.append(tuple(c[idx] / c[3] if c[3] else NAN for c in counts))
    return out


# ---- network autocorrelation ----------------------------------------------

def distances(fx, neighborhood):
    """dist[i][j]: geodesic distance from i to j along the ties the
    neighbourhood type reads (None when unreachable)."""
    n = fx.n
    a = simple_adjacency(fx)
    adj = [[] for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if neighborhood == "out":
                t = a[i][j]
            elif neighborhood == "in":
                t = a[j][i]
            else:
                t = a[i][j] or a[j][i]
            if t:
                adj[i].append(j)
    dist = []
    for s in range(n):
        d = [None] * n
        d[s] = 0
        q = deque([s])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if d[v] is None:
                    d[v] = d[u] + 1
                    q.append(v)
        dist.append(d)
    return dist


def autocorrelation(dist, y, kind, lag):
    n = len(y)
    mean = Fraction(sum(y), n)
    z = [Fraction(v) - mean for v in y]
    zz = sum(v * v for v in z)
    pairs = [(i, j) for i in range(n) for j in range(n) if dist[i][j] == lag]
    s0 = len(pairs)
    if kind == "correlation_as_sna":
        # What sna's nacf(type = "correlation") writes, seen from its output: 1 at lag 0, 0 at a lag
        # without pairs, else the autocovariance over the variance of y with divisor n - 1.
        if lag == 0:
            return Fraction(1)
        return Fraction(n - 1, s0) * sum(z[i] * z[j] for i, j in pairs) / zz if s0 else Fraction(0)
    if s0 == 0:
        return unit.nothing("no tie to weigh the pairs by")
    if kind == "geary":
        if zz == 0:
            return unit.nothing("every value alike: the autocorrelation divides by their variance")
        num = sum((Fraction(y[i]) - y[j]) ** 2 for i, j in pairs)
        return Fraction(n - 1, 2 * s0) * num / zz
    cross = sum(z[i] * z[j] for i, j in pairs)
    if kind == "covariance":
        return cross / s0
    if zz == 0:
        return unit.nothing("every value alike: the autocorrelation divides by their variance")
    # Moran's I. The network autocorrelation rho = sigma_lag / sigma_0 (the autocovariance at the
    # lag over the one at lag 0, zz / n) is the same number, (cross / s0) / (zz / n), so it is a second
    # name of this one (kind "correlation"); what sna's function returns under that name is another
    # number, its reading ("correlation_as_sna", manifest/inference.yaml).
    return Fraction(n, s0) * cross / zz


def nacf(fx, e):
    if fx.n == 0:
        return None
    kind = e["kind"] + ("_as_sna" if e.get("convention") == "sna" else "")
    if kind == "correlation_as_sna" and fx.n == 1:
        raise unit.Refused("one node: nacf's divisor n - 1 is 0")
    dist = distances(fx, e.get("neighborhood", "out"))
    y = num7(fx.n)
    out = []
    for lag in range(e.get("lag_max", 3) + 1):
        v = autocorrelation(dist, y, kind, lag)
        out.append(NAN if v is None else float(v))
    return out


def nacf_exact(fx, e):
    dist = distances(fx, e.get("neighborhood", "out"))
    y = num7(fx.n)
    out = []
    for lag in range(e.get("lag_max", 3) + 1):
        observed = autocorrelation(dist, y, e["kind"], lag)
        le = ge = valid = 0
        for perm in itertools.permutations(range(fx.n)):
            v = autocorrelation(dist, [y[p] for p in perm], e["kind"], lag)
            if v is None or observed is None:
                continue
            valid += 1
            le += v <= observed
            ge += v >= observed
        out.append((le / valid, ge / valid) if valid else (NAN, NAN))
    return out


# ---- network autocorrelation models ---------------------------------------

def weight_matrix(fx, weighted):
    """W of the models: each row of the ties (their weights added, loops left out) divided by its sum, and a row whose sum is 0 as it
    is. Whether it is 0 is asked of the decimals the weights are written as, as rho_in_no_term asks it, and not of their sum in
    doubles: ties of 0.1, 0.2, 0.3, -0.1, -0.2 and -0.3 add up to 1.1e-16 there, and the row divided by it was 9e14 times itself."""
    n = fx.n
    w = np.zeros((n, n))
    rows = [{} for _ in range(n)]
    for u, v, x in zip(fx.src, fx.tgt, fx.weights or [1.0] * len(fx.src)):
        if u != v:
            for p, q in ((u, v),) if fx.directed else ((u, v), (v, u)):
                w[p, q] = w[p, q] + x if weighted else 1.0
                rows[p][q] = rows[p].get(q, 0) + Fraction(repr(float(x))) if weighted else Fraction(1)
    sums = w.sum(axis=1)
    for p, row in enumerate(rows):
        if not sum(row.values()):
            sums[p] = 0.0
            for q, x in row.items():
                w[p, q] = float(x)
    nz = sums != 0
    w[nz] = w[nz] / sums[nz, None]
    return w


def lnam_profile(w, y, x, model, rho):
    """(log-likelihood, beta, sigma) maximized over beta and sigma at rho."""
    n = len(y)
    a = np.eye(n) - rho * w
    sign, logdet = np.linalg.slogdet(a)
    if sign <= 0:
        return -np.inf, None, None
    ty = a @ y
    tx = x if model == "lag" else a @ x
    beta, *_ = np.linalg.lstsq(tx, ty, rcond=None)
    r = ty - tx @ beta
    var = float(r @ r) / n
    if var <= 0:
        return -np.inf, None, None
    return -0.5 * n * (np.log(2 * np.pi * var) + 1) + logdet, beta, np.sqrt(var)


def lnam_score(w, y, x, model, rho):
    """d/drho of lnam_profile: (r . W e) / var - tr((I - rho W)^-1 W), with r the residual of the
    transformed model, e = y (lag) or y - x beta (error) and var = |r|^2 / n. By the envelope
    theorem beta's own dependence on rho drops out (beta minimizes |r|), so
    d var / d rho = -2 r . W e / n."""
    n = len(y)
    a = np.eye(n) - rho * w
    ty = a @ y
    tx = x if model == "lag" else a @ x
    beta, *_ = np.linalg.lstsq(tx, ty, rcond=None)
    r = ty - tx @ beta
    var = float(r @ r) / n
    e = y if model == "lag" else y - x @ beta
    return float(r @ (w @ e)) / var - float(np.trace(np.linalg.solve(a, w)))


def exact_fit(w, y, x, model, lo, hi) -> bool:
    """Whether some rho of [lo, hi] and some beta leave no residual. There the variance is 0 and the
    likelihood, which grows as -n log(sigma), has no maximum: the model has no estimate, and what a
    double-precision fit writes for sigma and the log-likelihood is its own rounding.

    The residual (I - rho W) y - X beta (lag) or (I - rho W)(y - X beta) (error) vanishes inside the
    interval, where I - rho W is non-singular, only if y - X beta does (error, at any rho), or at the
    one rho that minimizes the quadratic |M y - rho M W y|^2, M the projection off X (lag). At an end
    of the interval I - rho W can be singular, so both ends are asked too. No residual: at most the
    backward error of a least-squares solve on these data, 16 n u (|t y| + |t X| |beta|)."""
    n = len(y)
    u = np.finfo(float).eps / 2

    def none_left(rho):
        a = np.eye(n) - rho * w
        ty, tx = a @ y, (x if model == "lag" else a @ x)
        beta = np.linalg.lstsq(tx, ty, rcond=None)[0]
        size = (1 + abs(rho) * np.linalg.norm(w)) * (np.linalg.norm(y) + np.linalg.norm(x) * np.linalg.norm(beta))
        return np.linalg.norm(ty - tx @ beta) <= 16 * n * u * size
    ask = [0.0, lo, hi]
    if model == "lag":
        def off(v):
            return v - x @ np.linalg.lstsq(x, v, rcond=None)[0]
        my, mwy = off(y), off(w @ y)
        if mwy @ mwy > 0:
            ask.append(min(max(float(my @ mwy / (mwy @ mwy)), lo), hi))
    return any(none_left(rho) for rho in ask)


def rho_in_no_term(fx, weighted, model) -> bool:
    """Whether the likelihood is the same at every rho, so that no rho is the estimate. Asked in fractions, where the arcs hold
    no cycle but loops, which the model leaves out: then I - rho W has determinant 1 at every rho, and the likelihood follows the
    least sum of squared residuals alone. That is a ratio of two Gram determinants, polynomials in rho of degree 6 and 4 at
    most (two covariates and y, each of degree 1), so it is one number everywhere if it is at eight values of rho. With
    a cycle and weights above 0 the determinant falls to 0 at one over the largest eigenvalue, and the likelihood moves."""
    n = fx.n
    w = [{} for _ in range(n)]
    for u, v, x in zip(fx.src, fx.tgt, fx.weights or [1.0] * len(fx.src)):
        if u != v:
            for p, q in ((u, v),) if fx.directed else ((u, v), (v, u)):
                w[p][q] = w[p].get(q, 0) + Fraction(repr(float(x))) if weighted else Fraction(1)
    left = set(range(n))
    while (sinks := {v for v in left if not left & w[v].keys()}):
        left -= sinks
    if left:
        return False
    rows = [(s, {v: x / s for v, x in r.items()}) if (s := sum(r.values())) else (0, r) for r in w]
    y, x = num7(n), [[1] * n, [(3 * v) % 5 for v in range(n)]]

    def moved(z, rho):
        return [z[v] - rho * sum(c * z[u] for u, c in rows[v][1].items()) for v in range(n)]

    def least(rho):
        ty = moved(y, rho)
        a, b = x if model == "lag" else [moved(c, rho) for c in x]
        dot = lambda p, q: sum(i * j for i, j in zip(p, q))  # noqa: E731
        aa, ab, bb = dot(a, a), dot(a, b), dot(b, b)
        det = aa * bb - ab * ab
        if det == 0:
            return None         # the covariates are one column at this rho: another value is asked in its place
        ay, by = dot(a, ty), dot(b, ty)
        return dot(ty, ty) - (bb * ay * ay - 2 * ab * ay * by + aa * by * by) / det
    got = [v for k in range(16) if (v := least(Fraction(k, 17))) is not None][:8]
    return len(got) == 8 and len(set(got)) == 1


def lnam(fx, e):
    from scipy.optimize import brentq, minimize_scalar
    n = fx.n
    w = weight_matrix(fx, bool(e.get("weighted", False)))
    if not w.any():
        return unit.nothing("no tie: rho is in no term of the model")  # without ties rho is in no term of the model
    y = np.array(num7(n), dtype=float)
    x = np.column_stack([np.ones(n), [(3 * v) % 5 for v in range(n)]])
    model = e.get("model", "lag")
    # rho in (-1 / r, 1 / r), r the largest absolute row sum of W (it bounds
    # the spectral radius, so I - rho W is non-singular there).
    r = float(np.abs(w).sum(axis=1).max()) if n else 0.0
    if n and (w < 0).any():
        # Signed weights: the absolute row sums overstate the spectral radius (100 against 2.30
        # on real_small_senate_month, where the maximum would sit on the bound), so the
        # spectral radius itself bounds the interval.
        try:
            r = spectral_radius(w)
        except unit.Declined:
            return unit.nothing("the spectral radius of the weights is a repeated eigenvalue, and not determined")
    hi = 1.0 / r if r > 0 else 1.0
    lo = -hi
    if exact_fit(w, y, x, model, lo, hi):
        return unit.nothing("the model fits the response exactly: the likelihood has no maximum")
    if rho_in_no_term(fx, bool(e.get("weighted", False)), model):
        return unit.nothing("the likelihood is the same at every rho: rho is not identified")
    grid = np.linspace(lo, hi, 2001)[1:-1]
    vals = [lnam_profile(w, y, x, model, r)[0] for r in grid]
    k = int(np.argmax(vals))
    a = grid[k - 1] if k > 0 else lo
    b = grid[k + 1] if k + 1 < len(grid) else hi
    # The maximum is the root of the score in the bracket around the best grid point. The
    # likelihood is flat at its maximum, so minimizing it locates rho only to about the square root
    # of its rounding (1e-7 relative, and two machines' BLAS gave two such answers); the score
    # crosses zero with a nonzero slope, so its root is fixed to rounding. Where the likelihood
    # still rises at an end of the interval, the end is the estimate. Where I - rho W is singular
    # there, the likelihood falls to minus infinity (a residual of 0 was asked above), so the score
    # points inwards, whatever its rounding says. Only where the score keeps one sign across an
    # inner bracket (a flat likelihood) is the bounded minimizer kept.
    def score(rho):
        if rho in (lo, hi) and np.linalg.cond(np.eye(n) - rho * w) > 1e12:
            return np.inf if rho == lo else -np.inf
        return lnam_score(w, y, x, model, rho)
    sa, sb = score(a), score(b)
    if a == lo and sa <= 0:
        rho = lo
    elif b == hi and sb >= 0:
        rho = hi
    elif sa > 0 > sb:
        inner = [r if np.isfinite(s) else r * (1 - 1e-12) for r, s in ((a, sa), (b, sb))]
        rho = float(brentq(lambda r: lnam_score(w, y, x, model, r), *inner, xtol=1e-15, rtol=8.9e-16,
                           maxiter=500))
    else:
        res = minimize_scalar(lambda r: -lnam_profile(w, y, x, model, r)[0], bounds=(a, b),
                              method="bounded", options={"xatol": 1e-12, "maxiter": 500})
        rho = float(res.x)
    ll, beta, sigma = lnam_profile(w, y, x, model, rho)
    return [tuple(float(b) for b in beta), (rho, sigma, ll)]


NO_FIT = "the logistic likelihood has no maximum: separated or collinear covariates"


def compute(fx, e: dict):
    fn = e["fn"]
    if fn == "lr_qap":
        if fx.n < 2:
            raise unit.Declined("fewer than two nodes: no dyads")
        if e.get("exhaustive"):
            unit.within(fx.n, MAX_EXACT)
            return lr_qap_exact(fx, e.get("method", "dsp"))
        if e.get("part") in ("p", "p_reported"):
            v = lr_qap_monte_carlo(fx, e.get("method", "dsp"), int(e["reps"]), int(e["seed"]))
            if v is None:
                raise unit.Declined(NO_FIT)
            return v
        fit = lr_qap_fit(fx)
        if fit is None:
            raise unit.Declined(NO_FIT)
        return fit[4:] if e.get("part") == "null_deviance" else fit[:4]
    if fn == "network_autocorrelation_model":
        v = lnam(fx, e)
        if v is None:
            raise unit.Declined("no ties, a model that fits the data exactly, or a likelihood that is the same at every rho: no estimate")
        return v
    if fn == "network_autocorrelation":
        if e.get("exhaustive"):
            unit.within(fx.n, MAX_EXACT)
            return nacf_exact(fx, e)
        if fx.n == 0:
            raise unit.Declined("no nodes")
        return nacf(fx, e)
    return None


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    fixture = fx.name
    unit.within(fx.n, MAX_NODES)
    o = v["oracles"][ORACLE]
    if fixture in o.get("undefined_on", []) or ("only_on" in o and fixture not in o["only_on"]):
        return None
    try:
        with cell_limit.limit(CELL_TIME_LIMIT):
            with np.errstate(all="ignore"):
                values = compute(fx, v["params"])
    except cell_limit.TimeLimit:
        print(f"  {variant} on {fixture}: over {CELL_TIME_LIMIT} s, skipped", file=sys.stderr)
        values = None
    return values


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
