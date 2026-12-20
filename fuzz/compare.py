"""Comparison of two value files under the manifest's rules, shared by the
tool-against-tool triage (fuzz/triage.py) and the replay of a candidate
against a fuzz pack (scripts/fuzzpack.py replay).

Modes (manifest `compare`):

    values     as given (node-aligned vectors, scalars as one-element lists)
    sorted     order does not matter
    partition  group labels are arbitrary: relabelled by first appearance
    sets       a collection of groups: order within and between groups does not matter
    ge, le     a bound: the subject must be at least (ge) or at most (le) the
               oracle's value, within tolerance (heuristic optimizers)
    distribution  a seed sample, one line per seed (`quality groups`): two correct tools draw
               different seeds, so two samples are judged by the law of each column, never value
               by value: the two tests of the randomized lane's layer (c) per column
               (runner.layers.two_sample, on values rounded to layers.STAT_DIGITS), Holm at
               alpha 0.001, the rule scripts/agreement.py compare_distribution applies
               (harness/randomized.md)

NaN matches NaN only, NA (no value) NA only; an infinity matches only the same infinity. A tolerance admits
|a - b| <= abs + rel * max(|a|, |b|).

Entries between components (manifest `between_components: exp`, an undirected entry compared by
values whose row i, element j is the value of the pair i, j: communicability). exp(A) of a
graph's adjacency is block diagonal over its connected components, so the entry of two nodes in
different components is exactly 0. In double precision the tools' values there are not 0 but
rounding of the whole matrix: an eigendecomposition A = V diag(w) V^T (NetworkX; netrankr's
values carry the same noise) computes exp(A)_ij = sum_k V_ik V_jk exp(w_k), and the backward
error of the symmetric eigensolver, a perturbation of A of norm c(n) eps ||A||_2, moves every
entry of the result by up to about (c(n) + lambda) eps exp(lambda), lambda = lambda_max(A) =
||A||_2 and exp(lambda) = ||exp(A)||_2: the first term from the rotation of the eigenvectors, the
second from exp(w + dw) = exp(w)(1 + dw), dw <= eps lambda. The absolute error of an entry that
is exactly 0 is therefore bounded by the rounding scale of the whole matrix, not by any absolute
tolerance fixed in advance (exp(A) grows as exp(lambda_max)). Such an entry is judged
against its exact value 0 on each side: |x| <= (n + lambda_ub) eps exp(lambda_ub), with c(n)
taken as n (the worst case of Householder tridiagonalization) and lambda_ub an upper bound of
lambda_max from the graph alone (Collatz-Wielandt, components_and_scale), never from the values
judged. Measured: at most 0.23 eps exp(lambda) in NetworkX over 60 random graphs of 20 to 700
nodes with several components, 0.08 eps exp(lambda) in NetworkX and netrankr on m000_isolates of
fuzz seed 20261218303 (108 nodes): the bound is two to three orders above the noise and, there,
1e-12 of the largest entry. scipy's expm of the whole matrix leaves those entries exactly 0 (its
products keep the blocks). Every other entry, the diagonal of 1 at an isolated node included, is
compared elementwise under the tolerance as before.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parents[1]))
from runner import cells  # noqa: E402

BOUNDS = ("ge", "le")
LAW_ALPHA = 0.001     # every compare: distribution entry's randomized.alpha (harness/randomized.md)
EPS = 2.0 ** -52
BETWEEN_COMPONENTS = ("exp",)


def read_values(path: Path | str):
    """Numbers, or tuples of numbers for lines holding several values; None when
    the file does not exist; () for an empty line. Read by runner/cells.py (the
    one parser) in the current reference format: nan, inf, -inf and NA (no value)."""
    if not os.path.exists(path):
        return None
    with open(path) as fh:
        return cells.parse_text(fh.read())


def components_and_scale(n: int, edges, iterations: int = 300) -> tuple[list[int], float] | None:
    """(component label of each node, bound) for a graph of n nodes and undirected edges (pairs
    of node indices; parallel edges count once, a loop as 1 on the diagonal, the largest reading
    of the entry's sides), or None when it has fewer than two components. bound = (n + lam)
    eps exp(lam), lam an upper bound of the largest eigenvalue of the 0/1 adjacency A: power
    iteration on A + I (aperiodic), whose Collatz-Wielandt ratios max_i ((A + I)x)_i / x_i bound
    lambda_max + 1 from above for every positive x, so lam is an upper bound at every step and
    only its tightness depends on the number of steps (it stops once within 1e-3 of the lower
    bound, the largest over components of the least ratio in the component). inf when exp(lam)
    overflows (the entries overflow too)."""
    if n < 2:
        return None
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    nbrs: list[set[int]] = [set() for _ in range(n)]
    for a, b in edges:
        a, b = int(a), int(b)
        nbrs[a].add(b)
        nbrs[b].add(a)
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    roots: dict[int, int] = {}
    labels = [roots.setdefault(find(v), len(roots)) for v in range(n)]
    if len(roots) < 2:
        return None
    adj = [sorted(s) for s in nbrs]
    x = [1.0] * n
    ub, lb = math.inf, 0.0
    for _ in range(iterations):
        y = [x[i] + sum(x[j] for j in adj[i]) for i in range(n)]
        r = [y[i] / x[i] for i in range(n)]
        ub = min(ub, max(r) - 1.0)
        least: dict[int, float] = {}
        for i in range(n):
            least[labels[i]] = min(least.get(labels[i], math.inf), r[i])
        lb = max(lb, max(least.values()) - 1.0)
        if ub - lb <= 1e-3:
            break
        top = max(y)
        x = [v / top if v / top > 1e-300 else 1e-300 for v in y]
    try:
        scale = math.exp(ub)
    except OverflowError:
        scale = math.inf
    return labels, (n + ub) * EPS * scale


# Conditioned tolerances (manifest `conditioned`; fuzz.md, "Conditioned tolerances"). An entry whose
# value is the solution of a linear system of the graph (Bonacich power, resistance distances,
# the Kirchhoff index) is exact only up to the rounding a double-precision method leaves, and that
# rounding grows with the conditioning of the system: on an ill-conditioned graph two correct
# tools differ by more than any flat tolerance set from the fixtures. conditioned_bound gives, per
# element and from the graph alone (never from the values judged), how far one correct side may
# lie from the exact value; two sides agree on an element within the flat tolerance or within the
# sum of their two bounds.
#
# The model. A correct double-precision method returns the exact value of a nearby problem: the
# matrix it inverts or factors (I - beta A, or the Laplacian L) carries a perturbation E with
# ||E||_2 <= TAU ||matrix||_2 (and the right-hand side one of relative size TAU), TAU = n u, u the
# unit roundoff 2^-53: the normwise backward error of LU with partial pivoting, of an explicit
# inverse and of the symmetric eigensolver are all bounded by a modest multiple of n u in their
# normwise forms (golub2013matrix: the error analyses of Gaussian elimination, of inversion and of
# the symmetric QR algorithm), and the multiple n is the one between_components above takes. The
# bound of an element is the exact effect of such a perturbation on that element, from the
# element's own sensitivity (a row norm of the inverse, a column of the pseudo-inverse), not
# from the condition number of the whole matrix; plus the rounding of the few operations that
# form the element from the solution. Measured over the fuzz graphs, the tools leave at most
# 0.3 n u (definition oracle), 1.9 n u (igraph) and 14 n u (sna, which solves through an explicit
# inverse) of the backward error this model allows at TAU = u (fuzz.md). A system that is
# singular to working precision (its smallest singular value or Laplacian eigenvalue below its
# own rounding) gets no bound, nor does one whose bound exceeds CONDITIONED_MAX of the values'
# scale: no digits are left to judge.
CONDITIONED = ("bonacich", "resistance", "kirchhoff", "closeness")
CONDITIONED_MAX = 1e-6
U = EPS / 2


def tau(n: int) -> float:
    """The normwise backward error allowed a correct double-precision method on n unknowns."""
    return max(n, 1) * U


def weighted_edges(text: str) -> list[tuple[int, int, float]]:
    """(from, to, weight) of an edges.csv; weight 1 where the file has none."""
    lines = text.splitlines()
    head = lines[0].split(",") if lines else []
    wi = head.index("weight") if "weight" in head else None
    out = []
    for ln in lines[1:]:
        if not ln.strip():
            continue
        f = ln.split(",")
        w = float(f[wi]) if wi is not None and wi < len(f) and f[wi] not in ("", "NA") else 1.0
        out.append((int(f[0]), int(f[1]), w))
    return out


def conditioned_bound(kind: str, n: int, edges, directed: bool, params: dict | None = None):
    """Per-element bounds, shaped as the entry's values (a list of numbers, or of tuples for a
    node-by-node matrix), on how far one correct double-precision side may lie from the exact
    value; None where the graph leaves no such bound. edges: (from, to, weight) triples."""
    if kind not in CONDITIONED:
        raise ValueError(f"unknown conditioned kind {kind!r}")
    params = params or {}
    try:
        if kind == "bonacich":
            return _bonacich_bound(n, edges, directed, params)
        return _laplacian_bound(kind, n, edges, directed, params)
    except (ArithmeticError, ValueError):
        return None


def _bonacich_bound(n, edges, directed, params):
    """Bonacich power c = s x, (I - beta A) x = A 1, scaled to ||c||_2 = sqrt(n) with s > 0
    (igraph's power_centrality, sna's bonpow and the definition oracle). A = the arcs i -> j
    as given (mode out), loops left out; parallel arcs counted, and where there are any the 0/1
    reading as well (the bounds of the two readings, element by element the larger).

    Derivation. Let M = I - beta A, b = A 1, and let a side be the exact solution x' of
    (M + E) x' = b + f, ||E|| <= t ||M||, ||f|| <= t ||b|| (t = TAU). Then x' - x = (M + E)^-1
    (f - E x), so |x'_i - x_i| <= ||row i of (M + E)^-1||_2 t (||M|| ||x|| + ||b||) exactly, and
    ||row i of (M + E)^-1|| <= ||row i of M^-1|| + ||M^-1||^2 t ||M|| / (1 - t kappa). The scale
    s = sqrt(n) / ||x|| moves c_i by at most s (|dx_i| + |c_i| ||dx|| / sqrt(n)) to first order
    (the projection of dx off c), and the last division and multiplication round c_i by 2u.
    A method that applies an explicit inverse X to b (sna) also rounds the product, by
    gamma_n (|X| |b|)_i on element i. Every quantity is computed from the graph in double precision; the inverse and the SVD carry
    a relative error of about n u kappa, so the bound is taken (1 + 4 n u kappa) larger and only
    where n u kappa < 0.01, sigma_min lowered by n eps sigma_max (the SVD's own error)."""
    if params.get("weighted") or "exponent" not in params or n < 1:
        return None
    import numpy as np
    beta = float(params["exponent"])
    counted = np.zeros((n, n))
    for a, b, _w in edges:
        a, b = int(a), int(b)
        if a == b:
            continue
        counted[a, b] += 1.0
        if not directed:
            counted[b, a] += 1.0
    readings = [counted] + ([np.minimum(counted, 1.0)] if counted.max(initial=0.0) > 1.0 else [])
    t = tau(n)
    out = np.zeros(n)
    for adj in readings:
        m = np.eye(n) - beta * adj
        b = adj.sum(axis=1)
        sv = np.linalg.svd(m, compute_uv=False)
        low = sv[-1] - n * EPS * sv[0]
        if not low > 0 or not b.any():
            return None
        kappa = sv[0] / low
        if n * U * kappa >= 0.01 or t * kappa >= 0.5:
            return None
        inv = np.linalg.inv(m)
        x = np.linalg.solve(m, b)
        nx_ = float(np.linalg.norm(x))
        if not nx_ > 0:
            return None
        s = math.sqrt(n) / nx_
        c = x * s
        rows = np.linalg.norm(inv, axis=1) + t * sv[0] / (low * low * (1 - t * kappa))
        pert = t * (sv[0] * nx_ + float(np.linalg.norm(b)))
        # an explicit inverse X applied to b rounds element i by gamma_n (|X| |b|)_i besides
        prod = n * U / (1 - n * U) * (np.abs(inv) @ np.abs(b)) * (1 + t * kappa / (1 - t * kappa))
        dx = rows * pert + prod
        dxn = pert / (low * (1 - t * kappa)) + float(np.linalg.norm(prod))   # ||dx||_2
        bound = s * (dx + np.abs(c) * dxn / nx_) + 2 * U * np.abs(c)
        out = np.maximum(out, bound * (1 + 4 * n * U * kappa))
    if not out.max() <= CONDITIONED_MAX * math.sqrt(n):
        return None
    return [float(v) for v in out]


def _conductances(n, edges, params, as_resistance):
    """Laplacian conductance matrix of an undirected graph: parallel edges summed, loops left out;
    weights read as resistances (conductance 1 / w) or as conductances. None when a weight is not
    positive and finite (the measures are undefined there: the manifest's negative_weights)."""
    import numpy as np
    c = np.zeros((n, n))
    weighted = bool(params.get("weighted"))
    for a, b, w in edges:
        a, b = int(a), int(b)
        if a == b:
            continue
        if weighted and not (math.isfinite(w) and w > 0):
            return None
        g = (1.0 / w if as_resistance else w) if weighted else 1.0
        c[a, b] += g
        c[b, a] += g
    return c


def _laplacian_bound(kind, n, edges, directed, params):
    """Resistance distances R_ij = (e_i - e_j)^T L^+ (e_i - e_j) per connected component (kind
    resistance, row i element j; infinite between components, judged exactly), and the
    Kirchhoff index (effective graph resistance) sum_{i<j} R_ij (kind kirchhoff, one number,
    connected graphs only), and current-flow closeness 1 / S_i or information centrality m / S_i,
    S_i = sum_j R_ij over the m nodes with ties (kind closeness: one component; an isolate's
    information centrality is 0, judged exactly). Weights are resistances (conductance 1 / w), the entries' default;
    unweighted, parallel edges are counted, and the 0/1 reading is bounded as well.

    Derivation. Let Y = L^+ of a component of m nodes, lam_2 and lam_max its smallest nonzero and
    largest Laplacian eigenvalues, kappa = lam_max / lam_2, and let a side be computed from
    Y' = (L + E)^+ (or (L + E + J/m)^-1 - J/m, the same to first order on the component), ||E||
    <= t lam_max. Then Y' - Y = -Y' E Y, so |Y'_kl - Y_kl| <= t lam_max ||Y' e_k|| ||Y e_l||, and
    ||Y' e_k|| <= z_k + t kappa / (lam_2 (1 - t kappa)), z_k = ||Y e_k||_2. R_ij = Y_ii + Y_jj -
    2 Y_ij then moves by at most t lam_max (z'_i + z'_j)^2 (each of the four terms, whatever
    the cancellation between them), and forming it rounds by gamma_3 (|Y_ii| + |Y_jj| + 2 |Y_ij|),
    padded by 4u max R for a method that grounds a node instead (whose entries reach max R), and
    by gamma_m (sqrt(Y_ii) + sqrt(Y_jj))^2 for one that sums the m terms of an eigendecomposition
    (sum_k (v_ik - v_jk)^2 / lam_k; Y_kl from its terms, |Y_kl| <= sqrt(Y_kk Y_ll) term by term).
    The Kirchhoff index is n tr(Y) on a connected graph: a perturbation E moves it by at most n
    t lam_max (||Y'||_F ||Y||_F + 1) (the trace of Y' E Y, and the J/n of a method that inverts L
    + J/n), and a sum of the n (n - 1) / 2 resistances rounds by gamma_N times the sum, plus the
    rounding of forming each term. S_i moves by at most sum_j of the bounds of R_ij plus
    2 gamma_m S_i (its sum, and the trace and row sums of information centrality's formula
    1 / (C_ii + (T - 2 R) / m), C = (L + J)^-1, the same value), and v = scale / S by v dS / (S -
    dS) plus the division's 2u; a method that inverts L + J is perturbed relative to its norm,
    max(lam_max, m), which replaces lam_max there."""
    import numpy as np
    weighted = bool(params.get("weighted"))
    if kind == "closeness":
        c = _closeness_conductances(n, edges, directed, params)
    elif directed:
        return None
    else:
        c = _conductances(n, edges, params, params.get("weights_as", "distance") == "distance")
    if c is None:
        return None
    readings = [c] + ([np.minimum(c, 1.0)] if not weighted and c.max(initial=0.0) > 1.0 else [])
    t = tau(n)
    out = np.zeros((n, n))
    labels = _labels(c)
    k = max(labels, default=-1) + 1
    if kind == "kirchhoff" and (n < 2 or k != 1):
        return None
    if kind == "closeness":
        # one component of the nodes with ties; information centrality gives an isolate 0 (bound 0)
        sizes = [labels.count(q) for q in range(k)]
        if sum(1 for x in sizes if x > 1) != 1 or (params.get("fn") != "information_centrality" and k != 1):
            return None
        close = np.zeros(n)
    total = 0.0
    for cr in readings:
        kf_bound = 0.0
        for q in range(k):
            nodes = [v for v in range(n) if labels[v] == q]
            m = len(nodes)
            if m < 2:
                continue
            sub = cr[np.ix_(nodes, nodes)]
            lap = np.diag(sub.sum(axis=1)) - sub
            lam = np.linalg.eigvalsh(lap)
            lmax = lam[-1] * (1 + m * EPS)
            lam2 = lam[1] - m * EPS * lam[-1]
            if not lam2 > 0:
                return None
            kappa = lmax / lam2
            if m * U * kappa >= 0.01 or t * kappa >= 0.5:
                return None
            j = np.full((m, m), 1.0 / m)
            y = np.linalg.inv(lap + j) - j
            y = (y + y.T) / 2
            pad = 1 + 4 * m * U * kappa
            # a method that inverts L + J (information centrality's formula) is perturbed relative
            # to ||L + J|| = max(lam_max, m)
            lscale = max(lmax, float(m)) if kind == "closeness" else lmax
            z = np.linalg.norm(y, axis=0)
            zp = z + t * kappa / (lam2 * (1 - t * kappa))
            dy = np.abs(np.diag(y))
            r = dy[:, None] + dy[None, :] - 2 * y
            rmax = float(np.abs(r).max())
            sq = np.sqrt(dy)
            form = (3 * U / (1 - 3 * U) * (dy[:, None] + dy[None, :] + 2 * np.abs(y)) + 4 * U * rmax
                    + m * U / (1 - m * U) * (sq[:, None] + sq[None, :]) ** 2)
            b = (t * lscale * (zp[:, None] + zp[None, :]) ** 2 + form) * pad
            np.fill_diagonal(b, 0.0)
            if kind == "closeness":
                ssum = r.sum(axis=1)
                gm = m * U / (1 - m * U)
                ds = (b.sum(axis=1) + 2 * gm * ssum) * pad
                if not np.all(ds <= CONDITIONED_MAX * ssum):
                    return None
                scale = float(m) if params.get("fn") == "information_centrality" else 1.0
                val = scale / ssum
                bc = val * ds / (ssum - ds) + 2 * U * val
                close[nodes] = np.maximum(close[nodes], bc)
                continue
            if kind == "resistance":
                if not (b.max() <= CONDITIONED_MAX * max(rmax, 1e-300)):
                    return None
                idx = np.ix_(nodes, nodes)
                out[idx] = np.maximum(out[idx], b)
            else:
                fy = float(np.linalg.norm(y))
                fyp = fy + t * kappa * math.sqrt(m) / (lam2 * (1 - t * kappa))
                kf = float(np.sum(np.triu(r, 1)))
                npairs = m * (m - 1) // 2
                gam = npairs * U / (1 - npairs * U)
                kf_bound = (m * t * lmax * (fyp * fy + 1) + gam * kf + float(np.sum(np.triu(form, 1)))) * pad
                if not kf_bound <= CONDITIONED_MAX * kf:
                    return None
        total = max(total, kf_bound)
    if kind == "kirchhoff":
        return [total]
    if kind == "closeness":
        return [float(v) for v in close]
    return [tuple(float(v) for v in row) for row in out]


def _closeness_conductances(n, edges, directed, params):
    """Conductances of current-flow closeness and information centrality: weights are
    conductances, parallel edges summed (unweighted: counted; the 0/1 reading is bounded too),
    loops left out, ties of weight 0 dropped; on a directed graph (information centrality) the
    larger of the two directions' totals, as the definition oracle reads it. None for a weight
    that is negative or not finite."""
    import numpy as np
    weighted = bool(params.get("weighted"))
    if params.get("weights_as", "strength") != "strength":
        return None
    tot = np.zeros((n, n))
    for a, b, w in edges:
        a, b = int(a), int(b)
        if a == b:
            continue
        if weighted and not (math.isfinite(w) and w >= 0):
            return None
        g = w if weighted else 1.0
        tot[a, b] += g
        if not directed:
            tot[b, a] += g
    return np.maximum(tot, tot.T) if directed else tot


def _labels(c) -> list[int]:
    """Connected component of every node of a conductance matrix (a nonzero entry joins)."""
    n = c.shape[0]
    lab = [-1] * n
    k = 0
    for s in range(n):
        if lab[s] >= 0:
            continue
        lab[s] = k
        stack = [s]
        while stack:
            v = stack.pop()
            for w in c[v].nonzero()[0]:
                if lab[w] < 0:
                    lab[w] = k
                    stack.append(int(w))
        k += 1
    return lab


def near_zero(x, bound: float) -> bool:
    """x is a number within bound of the exact value 0 (not NaN, NA or an infinity)."""
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and abs(x) <= bound


def close(a: float, b: float, rel: float, abs_: float, bound: float = 0.0) -> bool:
    """a and b agree within abs_ + rel * max(|a|, |b|), or, both finite, within `bound` (the
    sum of the two sides' conditioned bounds of the element; 0 without one)."""
    if a != a or b != b:                  # NaN matches NaN only, NA (no value) NA only
        return a != a and b != b and cells.is_na(a) == cells.is_na(b)
    if a == b:                            # also inf == inf
        return True
    if math.isinf(a) or math.isinf(b):    # an infinity matches only itself (a relative
        return False                      # tolerance of an infinity is infinite)
    return abs(a - b) <= abs_ + rel * max(abs(a), abs(b)) or abs(a - b) <= bound


def _key(x):
    """Numbers in order, then NaN, then NA (sorted() is not a total order with NaN in it)."""
    return ((2, 0.0) if cells.is_na(x) else (1, 0.0)) if x != x else (0, x)


def _gkey(g):
    return tuple(_key(x) for x in g) if isinstance(g, tuple) else (_key(g),)


def canonical(values, mode: str):
    if mode in ("values", "ge", "le"):
        return list(values)
    if mode == "sorted":
        return sorted(values, key=_key)
    if mode == "distribution":
        return sorted((v if isinstance(v, tuple) else (v,) for v in values), key=_gkey)
    if mode == "partition":
        seen: dict = {}
        # a NaN or NA label is no label: kept as it is (it matches only the same non-number)
        return [v if v != v else float(seen.setdefault(v, len(seen))) for v in values]
    if mode == "sets":
        groups = [v if isinstance(v, tuple) else (v,) for v in values]
        return sorted((tuple(sorted(g, key=_key)) for g in groups), key=_gkey)
    raise ValueError(f"unknown comparison mode {mode!r}")


def agree(ours, theirs, rel: float, abs_: float, mode: str = "values", between=None, cond=None) -> bool:
    """`between`: (labels, bound) of components_and_scale, for an entry of mode values whose row
    i, element j is the pair i, j: an element of two nodes in different components agrees when
    both sides are within bound of 0, every other element as without it. `cond`: per-element
    bounds shaped as the values (mode values), the sum of the two sides' conditioned bounds."""
    if len(ours) != len(theirs):
        return False
    if cond is not None and mode == "values":
        if len(cond) != len(ours):
            return False
        return all(_cond_close(a, b, rel, abs_, k) for a, b, k in zip(ours, theirs, cond))
    if between is not None and mode == "values":
        return all(row_agrees(i, a, b, rel, abs_, between) for i, (a, b) in enumerate(zip(ours, theirs)))
    if mode in BOUNDS:
        for a, b in zip(ours, theirs):
            if a != a or b != b:
                if not close(a, b, rel, abs_):
                    return False
                continue
            slack = abs_ if math.isinf(a) or math.isinf(b) else abs_ + rel * max(abs(a), abs(b))
            if (mode == "ge" and a < b - slack) or (mode == "le" and a > b + slack):
                return False
        return True
    for a, b in zip(ours, theirs):
        if isinstance(a, tuple) or isinstance(b, tuple):
            a = a if isinstance(a, tuple) else (a,)
            b = b if isinstance(b, tuple) else (b,)
            if len(a) != len(b) or not all(close(x, y, rel, abs_) for x, y in zip(a, b)):
                return False
        elif not close(a, b, rel, abs_):
            return False
    return True


def _cond_close(a, b, rel, abs_, k) -> bool:
    if isinstance(a, tuple) or isinstance(b, tuple) or isinstance(k, tuple):
        a, b, k = (v if isinstance(v, tuple) else (v,) for v in (a, b, k))
        return len(a) == len(b) == len(k) and all(close(x, y, rel, abs_, z) for x, y, z in zip(a, b, k))
    return close(a, b, rel, abs_, k)


def row_agrees(i: int, a, b, rel: float, abs_: float, between) -> bool:
    labels, bound = between
    a = a if isinstance(a, tuple) else (a,)
    b = b if isinstance(b, tuple) else (b,)
    if len(a) != len(b) or len(a) != len(labels) or i >= len(labels):
        return False
    return all((near_zero(x, bound) and near_zero(y, bound)) if labels[i] != labels[j] else close(x, y, rel, abs_)
               for j, (x, y) in enumerate(zip(a, b)))


def uniform(values, mode: str):
    """A value file cannot tell a one-element group from a number: in the
    order-free modes a list that mixes tuples and numbers takes the numbers
    as one-element groups."""
    if mode in ("sorted", "sets") and any(isinstance(v, tuple) for v in values):
        return [v if isinstance(v, tuple) else (v,) for v in values]
    return values


def tolerance(spec: dict, ospec: dict) -> tuple[float, float]:
    """(rel, abs) of an oracle: its own tolerance, else the entry's."""
    t = ospec.get("tolerance") if "tolerance" in ospec else spec.get("tolerance") or {}
    t = t or {}
    return float(t.get("rel", 0)), float(t.get("abs", 0))


def conditioned_of(spec: dict, n: int, edges_text: str, directed: bool):
    """The per-element pair bounds (twice conditioned_bound: each side within it of the exact
    value) when the entry declares `conditioned`, else None."""
    kind = spec.get("conditioned")
    if kind is None:
        return None
    if kind not in CONDITIONED:
        raise ValueError(f"unknown conditioned kind {kind!r}")
    b = conditioned_bound(kind, n, weighted_edges(edges_text), directed, spec.get("params") or {})
    if b is None:
        return None
    return [tuple(2 * v for v in x) if isinstance(x, tuple) else 2 * x for x in b]


def between_of(spec: dict, n: int, edges, directed: bool):
    """components_and_scale of the graph when the entry declares `between_components` (an
    undirected graph), else None."""
    kind = spec.get("between_components")
    if kind is None or directed:
        return None
    if kind not in BETWEEN_COMPONENTS:
        raise ValueError(f"unknown between_components {kind!r}")
    return components_and_scale(n, edges)


def read_edges(text: str) -> list[tuple[int, int]]:
    """(from, to) of an edges.csv (header from,to[,weight])."""
    lines = text.splitlines()[1:]
    return [(int(f[0]), int(f[1])) for f in (ln.split(",") for ln in lines if ln.strip())]


def undefined(ospec: dict, graph: str, tags: set[str]) -> bool:
    return (graph in ospec.get("undefined_on", []) or bool(tags & set(ospec.get("undefined_when", [])))
            or ("only_on" in ospec and graph not in ospec["only_on"]))


def documented(ospec: dict, graph: str, tags: set[str]) -> bool:
    return (graph in ospec.get("differs_on", []) or graph in ospec.get("pending_on", [])
            or bool(tags & set(ospec.get("differs_when", []))))


def first_difference(o, t, rel, abs_, a_name: str, b_name: str, between=None, cond=None) -> str:
    if len(o) != len(t):
        return f"length {len(o)} vs {len(t)}"
    if cond is not None:
        if len(cond) != len(o):
            return f"length {len(o)} vs a conditioned bound of {len(cond)}"
        for i, (x, y, k) in enumerate(zip(o, t, cond)):
            if not _cond_close(x, y, rel, abs_, k):
                xs, ys, ks = (v if isinstance(v, tuple) else (v,) for v in (x, y, k))
                for j, (p, q, z) in enumerate(zip(xs, ys, ks)):
                    if not close(p, q, rel, abs_, z):
                        at = f"index {i}, {j}" if isinstance(x, tuple) else f"index {i}"
                        return f"{at} (conditioned bound {z:.3g}): {a_name} {p!r}, {b_name} {q!r}"[:300]
        return ""
    for i, (x, y) in enumerate(zip(o, t)):
        if between is not None:
            if not row_agrees(i, x, y, rel, abs_, between):
                xs, ys = (v if isinstance(v, tuple) else (v,) for v in (x, y))
                labels, bound = between
                for j, (p, q) in enumerate(zip(xs, ys)):
                    cross = j < len(labels) and i < len(labels) and labels[i] != labels[j]
                    if cross and not (near_zero(p, bound) and near_zero(q, bound)):
                        return (f"index {i}, {j} (between components, exactly 0; bound {bound:.3g}): "
                                f"{a_name} {p!r}, {b_name} {q!r}")[:300]
                    if not cross and not close(p, q, rel, abs_):
                        return f"index {i}, {j}: {a_name} {p!r}, {b_name} {q!r}"[:300]
                return f"index {i}: {a_name} {x!r}, {b_name} {y!r}"[:300]
            continue
        if not agree([x], [y], rel, abs_):
            return f"index {i}: {a_name} {x!r}, {b_name} {y!r}"[:300]
    return ""


def same_law(a, b, alpha: float = LAW_ALPHA) -> tuple[bool, str]:
    """(agree, detail) of two seed samples: per column, the two tests of layer (c)
    (runner.layers.two_sample) on values rounded as the randomized lane rounds them, Holm over all
    tests at alpha. Equal values are no requirement."""
    from runner import layers
    rows_a = [v if isinstance(v, tuple) else (v,) for v in (a or [])]
    rows_b = [v if isinstance(v, tuple) else (v,) for v in (b or [])]
    if not rows_a or not rows_b:
        return (not rows_a and not rows_b), "" if not rows_a and not rows_b else \
            f"seed sample of {len(rows_a)} lines against {len(rows_b)}"
    tests = []
    for j in range(max(len(r) for r in rows_a + rows_b)):
        xa = [round(r[j], layers.STAT_DIGITS) for r in rows_a if len(r) > j]
        xb = [round(r[j], layers.STAT_DIGITS) for r in rows_b if len(r) > j]
        tests += [(j, t, x, p) for t, x, p in layers.two_sample(xa, xb)]
    rej = layers.holm([p for *_r, p in tests], alpha)
    bad = [f"column {j} {t} {x:.3g} (p {p:.2g})" for (j, t, x, p), r in zip(tests, rej) if r]
    return (False, "distribution: " + "; ".join(bad)) if bad else (True, "")


def compare(a, b, mode: str, rel: float, abs_: float, partial_a: bool = False, partial_b: bool = False,
            names: tuple[str, str] = ("a", "b"), between=None, cond=None) -> tuple[bool, str]:
    """(agree, detail) of the values a and b under mode and tolerance; a side
    marked partial is compared only where it has a value (not NaN). `between`: see agree (mode
    values, no partial side). `cond`: per-element conditioned bounds (mode values), see agree. A
    seed sample (mode distribution) is judged by its law (same_law), never value by value."""
    if mode == "distribution":
        return same_law(a, b)
    base = "values" if mode in BOUNDS else mode
    a, b = uniform(a, base), uniform(b, base)
    try:
        o, t = canonical(a, base), canonical(b, base)
    except TypeError as e:
        return False, f"uncomparable: {e}"[:300]
    if mode != "values" or partial_a or partial_b:
        between = None
    if mode != "values":
        cond = None
    if (partial_a or partial_b) and base == "values" and len(o) == len(t):
        keep = [i for i in range(len(o))
                if (not partial_a or o[i] == o[i]) and (not partial_b or t[i] == t[i])]
        o, t = [o[i] for i in keep], [t[i] for i in keep]
        if cond is not None and len(cond) == len(a):
            cond = [cond[i] for i in keep]
    try:
        ok = agree(o, t, rel, abs_, mode, between, cond)
    except TypeError as e:
        return False, f"uncomparable: {e}"[:300]
    return ok, "" if ok else first_difference(o, t, rel, abs_, *names, between=between, cond=cond)
