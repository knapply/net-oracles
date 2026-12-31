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
from runner import cancels, cells, declared, references  # noqa: E402

BOUNDS = ("ge", "le")
LAW_ALPHA = 0.001     # every compare: distribution entry's randomized.alpha (harness/randomized.md)
EPS = 2.0 ** -52
BETWEEN_COMPONENTS = ("exp",)


class _Known(dict):
    """{the text of a cell: its value}, read by cells.parse_cell when first asked for."""

    def __missing__(self, tok):
        x = self[tok] = cells.parse_cell(tok)
        return x


def parse_values(text: str) -> list:
    """cells.parse_text(text), a third of its time: most files repeat their numbers (a table of distances, of 0 and 1),
    and each is read once. It stands here and not in runner/cells.py because every oracle script reads that file, so that
    a change of it asks for all references to be made anew."""
    known, out = _Known(), []
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    for line in lines[1:]:
        parts = line.split()
        out.append(known[parts[0]] if len(parts) == 1 else tuple(map(known.__getitem__, parts)))
    return out


def read_values(path: Path | str):
    """Numbers, or tuples of numbers for lines holding several values; None when
    the file does not exist; () for an empty line. Read by runner/cells.py (the
    one parser) in the current reference format: nan, inf, -inf and NA (no value)."""
    if not os.path.exists(path):
        return None
    with open(path) as fh:
        return parse_values(fh.read())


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
# the Kirchhoff index, current-flow closeness) or an eigenvector of a symmetric matrix of it
# (eigenvector centrality, graph_eigenvectors; _eigen_bound) is exact only up to the rounding a
# double-precision method leaves (or, for a power iteration, the residual its stopping rule
# leaves), and that rounding grows with the conditioning of the system: on an ill-conditioned
# graph two correct tools differ by more than any flat tolerance set from the fixtures.
# conditioned_bound gives, per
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
CONDITIONED = ("bonacich", "resistance", "kirchhoff", "closeness", "current_flow", "second_order", "kemeny", "eigenvector", "eigenpairs", "pagerank", "hits",
               "group_endpoints", "assortativity", "reciprocal_mean", "pair_correlation", "nx_power",
               "path_sums", "modularity_matrix", "classical_scaling", "eigenvector_centralization", "spectrum", "change_sums", "vitality")
# The kinds whose bound depends on how each side computes it: an oracle that declares
# `power_tol: t` stops a power iteration when the 1-norm of its step falls below n t, one that
# declares `power_step: t` when it falls below t (see _eigen_bound, _hits_bound); every other side
# is a dense (or Krylov to machine precision) eigensolver or SVD. On kind nx_power (the fixed
# points NetworkX iterates to at its default tolerances; _nx_power_bound) a side with either key
# is held to what its stopping rule leaves of the exact fixed point, and the definition, which
# solves for the fixed point, to nothing beyond the flat tolerance.
SIDED = ("eigenvector", "eigenpairs", "eigenvector_centralization", "pagerank", "hits", "nx_power")
NX_POWER_MAX_NODES = 400
NX_POWER_TOL = {"nxp_pagerank": 1e-6, "nxp_katz": 1e-6, "nxp_eigenvector": 1e-6, "nxp_hits": 1e-8}
# The kind whose bound depends on the number a side adds to every distance (its `distance_offset`).
PATH_SUMS = "path_sums"
CONDITIONED_MAX = 1e-6
# The most nodes for which a bound without a cap (a known key's, fuzz/causes.py) inverts the Laplacian in decimal arithmetic.
EXACT_INVERSE = 200
# The eigen kinds' cap. The definition oracles call an eigenvalue simple once its gap exceeds 1e-8
# of the matrix's scale, and at that gap the rotation r / delta a dense solver may leave (r = n u
# ||A||_2) is n 1.1e-8, up to 4.4e-6 at their 400 nodes: a cap of 1e-6 would leave a band of
# vectors the definition calls unique but no bound could judge, and 1e-5 closes it: the next power of
# ten above 4.4e-6. A cap decides which graphs get a bound, never how wide a bound is.
CONDITIONED_MAX_EIGEN = 1e-5
EIGEN_MAX_NODES = 3000          # what a dense eigh is worth its time for: the mid-size networks (scripts/sized_agreement.py) too
U = EPS / 2


# The multiple of u allowed below 32 unknowns. This constant is calibrated, not derived: on graphs of 3
# and 4 nodes LAPACK's dsyevr (SciPy's eigh, driver evr) left eigenvectors 14 u from the exact ones,
# beyond n u, and 32 was chosen after seeing that (fuzz.md). What is proved is looser: the backward
# error of a dense symmetric eigensolver is bounded by c n^2 u with a small c that no reference
# fixes (Higham 2002, section 19.3, for the Householder reductions it is made of), so n u, and 32 u
# below 32 nodes, are what the methods are held to in practice, not a guarantee.
TAU_FLOOR = 32


def tau(n: int) -> float:
    """The normwise backward error allowed a correct double-precision method on n unknowns."""
    return max(n, TAU_FLOOR) * U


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


def conditioned_bound(kind: str, n: int, edges, directed: bool, params: dict | None = None,
                      power_tol: float | None = None, candidate: bool = False, power_step: float | None = None,
                      offset: float = 0.0, cap: float = CONDITIONED_MAX):
    """Per-element bounds, shaped as the entry's values (a list of numbers, or of tuples for a
    node-by-node matrix), on how far one correct double-precision side may lie from the exact
    value; None where the graph leaves no such bound. edges: (from, to, weight) triples.
    power_tol: for the eigen kinds, the stopping tolerance of a side that runs a power iteration
    (None: a dense eigensolver). candidate: the side is the candidate of a replay, held to the
    method the entry's parameters name (kind pagerank; kind nx_power: the iteration at the entry's
    `tol`, or the function's default). power_step: for kinds hits, pagerank and nx_power (HITS), the
    threshold on the 1-norm of the step itself (NetworkX's and rustworkx's rule; power_tol is n t). offset:
    for kind path_sums, the number the side adds to every distance. cap: for the kinds of the Laplacian, the
    largest bound relative to the measure's scale that is given (infinite: whatever the size, for a known key that
    names the lost digits: fuzz/causes.py)."""
    if kind not in CONDITIONED:
        raise ValueError(f"unknown conditioned kind {kind!r}")
    params = params or {}
    try:
        if kind == "pagerank":
            step = power_step if power_step is not None else (
                None if power_tol is None else n * float(power_tol))
            return _pagerank_bound(n, edges, directed, params, step, candidate)
        if kind == "nx_power":
            return _nx_power_bound(n, edges, directed, params, power_tol, power_step, candidate)
        if kind == "hits":
            step = power_step if power_step is not None else (
                None if power_tol is None else n * float(power_tol))
            return _hits_bound(n, edges, directed, params, step)
        if kind == "eigenvector_centralization":
            return _centralization_bound(n, edges, directed, power_tol)
        if kind == "spectrum":
            return _spectrum_bound(n, edges, directed, params)
        if kind in SIDED:
            return _eigen_bound(kind, n, edges, directed, params, power_tol)
        if kind == "bonacich":
            return _bonacich_bound(n, edges, directed, params)
        if kind == "group_endpoints":
            return _group_endpoints_bound(n, edges, directed, params)
        if kind == "assortativity":
            return _assortativity_bound(n, edges, directed, params)
        if kind == "reciprocal_mean":
            return _reciprocal_mean_bound(n, edges, directed, params)
        if kind == "pair_correlation":
            return _pair_correlation_bound(n, edges, directed, params)
        if kind == "modularity_matrix":
            return _modularity_matrix_bound(n, edges, directed, params, cap)
        if kind == "classical_scaling":
            return _classical_scaling_bound(n, edges, params)
        if kind == PATH_SUMS:
            return _path_sums_bound(n, edges, directed, params, offset)
        if kind in cancels.KINDS:
            return cancels.bound(kind, n, edges, directed, params)
        if kind in ("current_flow", "second_order", "kemeny"):
            return _walk_bound(kind, n, edges, directed, params, cap)
        return _laplacian_bound(kind, n, edges, directed, params, cap)
    except (ArithmeticError, ValueError):
        return None


def _spectrum_bound(n, edges, directed, params):
    """All eigenvalues of the weighted Laplacian L = D - A of an undirected network (graph_spectrum, kind laplacian), in order.

    Derivation. A dense symmetric eigensolver returns the exact eigenvalues of L + E, ||E||_2 <= t ||L||_2 (t = TAU), and
    each eigenvalue of L + E lies within ||E||_2 of the one of L at the same place (Weyl). Each sum that forms L, of the ties at
    a node or of one pair, rounds by at most t times the sum of its terms' sizes, so what it moves has 2-norm at most t
    times the largest row sum of |D| + |A|, s, which is also no less than ||L||_2. So a side lies within 2 t s of every
    eigenvalue, whatever its size: on weights up to 1e6 the eigenvalue 0 comes back as 1e-8, and the rest keep their digits."""
    if directed or params.get("fn") != "graph_spectrum" or params.get("kind") != "laplacian" or not params.get("weighted") or n < 1:
        return None
    ties = [0.0] * n                # a loop of weight w is on the diagonal of A once, and in the degree once
    for a, b, w in edges:
        ties[int(a)] += abs(float(w))
        if a != b:
            ties[int(b)] += abs(float(w))
    return [2 * tau(n) * 2 * max(ties)] * n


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


def _pair_correlation_bound(n, edges, directed, params):
    """Reciprocity as a correlation (fn reciprocity, mode correlation), one number: the Pearson correlation r = C / V of x_ij and
    x_ji over the N = n (n - 1) ordered pairs i != j, x the 0 or 1 of an arc. Both lists hold the same numbers, so they share the
    mean p = m / N, m the arcs, and the variance V = p (1 - p); with M the ordered pairs that have the arc both ways,
    C = M / N - p^2 (Garlaschelli and Loffredo's (rho - p) / (1 - p) is the same number). All of it is computed here in fractions.

    Model. A side in double precision forms C and V in one of two ways. From the centred terms: each (x - p)(y - p) carries three
    roundings (two differences, a product), and their N terms, added one after another in any order, leave at most
    gamma_(N - 1) of the sum of their sizes (recursive summation: Higham 2002, section 4.2), so the sum is within gamma_(N + 2) T of
    N C, T the sum of |x - p| |y - p| over the pairs: M (1 - p)^2 + 2 (m - M) p (1 - p) + (N - 2 m + M) p^2. A mean that is itself
    rounded, by e p, moves that sum by N e^2 p^2 and no more, because the centred terms of either list add to 0; e is taken as
    gamma_N, a mean summed term by term. Or from the counts, which are integers and exact below 2^53: M / N - (m / N)^2 is within
    gamma_4 (M / N + p^2), as for the degrees (_assortativity_bound). The bound takes the sum of the two, so it holds either way,
    and likewise for V, whose terms all have one sign: gamma_(N + 2) V and gamma_4 (p + p^2). The division rounds once more, and a root of
    the product of two variances twice: gamma_3. Where arcs are dense or sparse C is far smaller than T / N: on 204 nodes with 33,185
    arcs C = 1.35e-4 and T / N = 0.101, 749 times as much, and gamma_(N + 2) = 4.6e-12, so the bound is 2.9e-12 on r = 8.5033e-4;
    sna 2.7.2 is 6.1e-14 from it there (2% of the bound), and within the bound on every one of the random networks of
    fuzz/tests/test_conditioned.py. The bound is the largest distance from r of the interval (C +- dC) / (V -+ dV) (1 +- gamma_3),
    an absolute bound; none where V is not larger than its error (no arc or every arc: 0 / 0), nor above CONDITIONED_MAX of the
    coefficient's scale, its range [-1, 1]."""
    from fractions import Fraction
    if not directed or params.get("fn") != "reciprocity" or params.get("mode") != "correlation" or n < 2:
        return None
    arcs = {(int(a), int(b)) for a, b, _w in edges if int(a) != int(b)}
    m, pairs = len(arcs), n * (n - 1)
    both = sum((b, a) in arcs for a, b in arcs)
    if not 0 < m < pairs or pairs >= 2 ** 53:
        return None
    p = Fraction(m, pairs)
    num, var = Fraction(both, pairs) - p * p, p * (1 - p)
    sizes = (both * (1 - p) ** 2 + 2 * (m - both) * p * (1 - p) + (pairs - 2 * m + both) * p * p) / pairs
    gs, gn, g4, g3 = _gamma(pairs + 2), _gamma(pairs), _gamma(4), _gamma(3)
    dn = gs * float(sizes) + gn * gn * float(p * p) + g4 * float(Fraction(both, pairs) + p * p)
    dv = gs * float(var) + gn * gn * float(p * p) + g4 * float(p + p * p)
    num, var = float(num), float(var)
    if not var > dv:
        return None
    r = num / var
    hi = (abs(num) + dn) / (var - dv) * (1 + g3)
    lo = max(abs(num) - dn, 0.0) / (var + dv) * (1 - g3)
    bound = max(hi - abs(r), abs(r) - lo) * (1 + 1e-6) + 4 * U * abs(r)
    if not bound <= CONDITIONED_MAX:
        return None
    return [bound]


def _reciprocal_mean_bound(n, edges, directed, params):
    """Compactness (fn compactness, unweighted) and global efficiency (fn dm_index, index
    global_efficiency), one number: the mean of 1 / d(i, j) over the N = n (n - 1)
    ordered pairs, d the hop distance (mode out; 1 / d = 0 for a pair not reached). Every term is
    positive and at most 1, so no cancellation: a side that rounds each 1 / d (u), adds the terms
    one after another in double precision in any order (recursive summation, relative error at
    most (N - 1) u / (1 - (N - 1) u) of the sum of positive terms: Higham 2002, Accuracy and
    Stability of Numerical Algorithms, section 4.2)
    and divides by N (u) is within (N + 1) u / (1 - (N + 1) u) of the exact mean, relative. The
    exact mean is computed here from the graph (breadth-first search, terms summed with math.fsum);
    the bound is that mean times the factor. A side in exact arithmetic (the definition oracle)
    is within u, which the factor covers. Weighted compactness gets no bound: its distances are
    sums of weights, rounded before the reciprocal."""
    if params.get("weighted") or n < 2 or params.get("index", "global_efficiency") != "global_efficiency":
        return None
    mode = params.get("mode", "out")
    adj = [set() for _ in range(n)]
    for a, b, _w in edges:
        a, b = int(a), int(b)
        if a == b:
            continue
        if not directed or mode == "all":
            adj[a].add(b)
            adj[b].add(a)
        elif mode == "in":
            adj[b].add(a)
        else:
            adj[a].add(b)
    terms = []
    for s in range(n):
        dist = {s: 0}
        frontier = [s]
        while frontier:
            nxt = []
            for v in frontier:
                for w in adj[v]:
                    if w not in dist:
                        dist[w] = dist[v] + 1
                        nxt.append(w)
            frontier = nxt
        terms.extend(1.0 / d for d in dist.values() if d > 0)
    pairs = n * (n - 1)
    mean = math.fsum(terms) / pairs
    k = (pairs + 1) * U
    if not k < 0.01:
        return None
    return [mean * k / (1 - k) + U * mean]


PATH_SUMS_STEPS = 50_000_000      # sources times arcs a bound may relax


def _path_sums_bound(n, edges, directed, params, offset, totals=None):
    """Harmonic centrality sum_v 1 / d(i, v) and closeness r / sum_v d(i, v) on positive lengths
    (weights as lengths, or 1 / weight), the sums over the r nodes i reaches.

    Derivation. A search in double precision adds the h lengths of a shortest path one after the
    other, each sum rounded by u of itself. A side that keeps offset + d for every distance d (so
    that 0 can mean `not reached`) rounds offset + (part of d) instead, by u (offset + d) each time:
    its distance comes out within e = (h + 1) u (offset + d) of d, an error absolute in the offset,
    which a distance far below the offset does not survive: 1 / d moves by e / (d (d - e)). To first
    order: h is the hops of the shortest path (the most of equally short ones). A length 1 / w is
    itself rounded, by u of it. The sum of r positive terms adds (r + 3) u of itself (its rounding, and
    the operations that scale it), and closeness moves by dS / (S - dS) of itself.

    The largest finite distance (diameter) moves by no more than the largest e, and the mean of the finite ones between two
    nodes (mean_distance) by the mean e and the rounding of its sum; a length may be 0 there.

    Borgatti's distance fragmentation without node v (kpp_single) is 1 - the mean over the others of their
    normalized harmonic centrality x in the network without v: it moves by the mean of their bounds, 2 u of
    the mean x (the mean of the x) and u (1 + the mean x) (the 1 - ). totals: a list that takes each x.
    The compactness (the mean of 1 / d over all ordered pairs, 0 without a path) is the mean of the x of the whole
    network and moves by the mean of their bounds and the rounding of its n terms."""
    import heapq
    if params["fn"] == "compactness":
        x = []
        b = _path_sums_bound(n, edges, directed, {**params, "fn": "harmonic", "normalized": True}, offset, x) if n > 1 else None
        return b and [(sum(b) + (n + 3) * U * sum(x)) / n]
    if params["fn"] == "kpp_single":
        if n * n * len(edges) > PATH_SUMS_STEPS:
            return None
        moved = []
        for v in range(n):
            x = []
            b = _path_sums_bound(n - 1, [(a - (a > v), t - (t > v), w) for a, t, w in edges if v not in (a, t)], directed,
                                 {**params, "fn": "harmonic", "normalized": True}, offset, x)
            if b is None:
                return None
            moved.append((sum(b) + 3 * U * sum(x)) / max(n - 1, 1) + U)
        return moved
    if n * len(edges) > PATH_SUMS_STEPS:
        return None
    strength = params.get("weights_as") == "strength"
    mode = params.get("mode", "out") if directed else "all"
    whole = params["fn"] in ("diameter", "mean_distance")
    if whole and (strength or not params.get("unconnected", True)):
        return None
    out_arcs = [[] for _ in range(n)]
    for a, b, w in edges:
        if not w > 0 and not (whole and w == 0):
            return None
        if a == b:
            continue
        length = 1.0 / w if strength else w
        if mode != "in":
            out_arcs[int(a)].append((int(b), length))
        if mode != "out":
            out_arcs[int(b)].append((int(a), length))
    bounds, far, most, sums, errors, pairs = [], 0.0, 0.0, 0.0, 0.0, 0
    for s in range(n):
        dist, heap, total, moved, reached = {}, [(0.0, 0, s)], 0.0, 0.0, 0
        while heap:
            d, hops, v = heapq.heappop(heap)      # hops negated: the longest of equally short paths first
            if v in dist:
                continue
            dist[v] = d
            if v != s:
                e = (1 - hops) * U * (offset + d) + (U * d if strength else 0.0)
                far, most, sums, errors, pairs = max(far, d), max(most, e), sums + d, errors + e, pairs + 1
                if not whole and not e < d / 2:
                    return None
                reached += 1
                harmonic = params["fn"] == "harmonic"
                total += 1.0 / d if harmonic else d
                moved += e / (d * (d - e)) if harmonic else e
            for t, x in out_arcs[v]:
                if t not in dist:
                    heapq.heappush(heap, (d + x, hops - 1, t))
        if whole:
            continue
        if not reached:
            bounds.append(0.0)
            continue
        moved += (reached + 3) * U * total
        if not moved <= CONDITIONED_MAX * total:
            return None
        if params["fn"] == "harmonic":
            bounds.append(moved / (n - 1) if params.get("normalized") else moved)
            if totals is not None:
                totals.append(total / (n - 1) if params.get("normalized") else total)
        else:
            bounds.append((reached if params.get("normalized") else 1.0) / total * (moved / (total - moved) + 3 * U))
    if whole:
        value, moved = (far, most) if params["fn"] == "diameter" else (sums / max(pairs, 1), errors / max(pairs, 1) + (pairs + 3) * U * sums / max(pairs, 1))
        return [moved] if moved <= CONDITIONED_MAX * value else None
    return bounds


def _pagerank_bound(n, edges, directed, params, step, candidate):
    """Personalized PageRank (walks_ppr: damping d = 1 - alpha, a restart distribution p; the
    values sum to 1), an absolute bound on every element.

    A power iteration x_k = d M x_{k-1} + (1 - d) p, M column-stochastic (dangling nodes sent to
    p), from any start that sums to 1, that stops when ||x_k - x_{k-1}||_1 < n tol (NetworkX's
    pagerank, its documented rule): the error e_k = x_k - x obeys e_k = d M e_{k-1}, so ||e_k||_1
    <= d ||e_{k-1}||_1, and ||e_{k-1}||_1 <= ||x_k - x_{k-1}||_1 + ||e_k||_1 gives ||e_{k-1}||_1 <=
    n tol / (1 - d); the returned x_k is within d n tol / (1 - d) in the 1-norm, so on every
    element. step is that threshold n tol (`power_tol` times n, or a side's `power_step`: tol divided by n). The local push of Andersen, Chung and Lang (the candidate's method push, parameter
    eps) keeps x = q + PPR(r) exactly, q its estimate and r >= 0 its residual, and stops when r(u) <
    eps d(u) at every node (d(u) the out-degree, or out-strength weighted; a node without one is
    taken as 1); PPR maps a nonnegative r to a vector of 1-norm at most ||r||_1, so the error is at
    most eps sum_u max(d(u), 1). Each side is also allowed the rounding of a solve of (I - d M) x
    = (1 - d) p, whose 1-norm condition number is at most (1 + d) / (1 - d): TAU (1 + d) / (1 - d).
    An oracle with no documented stopping rule (PRPACK, a black box) is allowed nothing beyond the
    flat tolerance. Negative weights give no bound. PageRank (fn pagerank: the damping d itself,
    jumps and dangling nodes following the uniform or a personalized p) is the same iteration and
    takes the same bounds."""
    if n < 1 or ("alpha" not in params and "damping" not in params):
        return None
    d = 1.0 - float(params["alpha"]) if "alpha" in params else float(params["damping"])
    if not 0 <= d < 1:
        return None
    weighted = bool(params.get("weighted"))
    if weighted and any(w < 0 for _a, _b, w in edges):
        return None
    rounding = tau(n) * (1 + d) / (1 - d)
    if step is not None:
        return [d * float(step) / (1 - d) + rounding] * n
    if not candidate:
        return [0.0] * n
    if params.get("method") != "push":
        return [rounding] * n
    out = [0.0] * n
    for a, b, w in edges:
        x = float(w) if weighted else 1.0
        out[a] += x
        if not directed:
            out[b] += x
    return [float(params["eps"]) * sum(max(v, 1.0) for v in out) + rounding] * n


def _nx_power_bound(n, edges, directed, params, power_tol, power_step, candidate):
    """The fixed points NetworkX's power iterations converge to (PageRank, Katz centrality,
    eigenvector centrality, HITS; the nx_power entries), an absolute bound on every element of
    what a side that iterates and stops by NetworkX's rule returns, measured from the exact fixed
    point. A is the adjacency matrix (parallel edges summed, an undirected loop once), T the
    threshold on the 1-norm of the last step d = x_k - x_(k-1): n t for PageRank, Katz and
    eigenvector centrality (t = `power_tol`), t itself for HITS (`power_step`). A side with
    neither key that is not the candidate solves for the fixed point (the definition) and is
    allowed nothing here; the candidate is held to the rule at the entry's `tol` (default: the
    function's own). Every bound follows from the rule and the graph alone, never from the values.

    PageRank (x <- alpha (x P + dangling mass p) + (1 - alpha) p). The map contracts the 1-norm
    by alpha, so ||x_k - x*||_1 <= alpha ||x_(k-1) - x*||_1 <= alpha (T + ||x_k - x*||_1): every
    element of the returned x_k is within alpha T / (1 - alpha), as in _pagerank_bound.

    Katz centrality (x <- alpha A'x + 1 from zeros, where alpha rho(A) < 1). x* - x_k = sum_(j >=
    1) (alpha A')^j d = G d, G = (I - alpha A')^-1 alpha A', exactly: |x* - x_k|_i <= T max_j
    |G_ij|, and ||x* - x_k||_2 <= T max_j ||column j of G||_2 = E. Normalized to unit length, z =
    x* / ||x*||: (e_i + z_i E) / (||x*|| - E).

    Eigenvector centrality (x <- (I + A') x / ||(I + A') x||_2, where the left Perron vector v of
    A is unique: one class reaches rho > 0). M = I + A', lambda = 1 + rho, u the right Perron
    vector (A u = rho u), Q = I - v u' / u'v the projector onto the invariant complement of v, S
    the inverse of M - lambda I on that complement (the reduced resolvent). Write the last iterate
    but one as w = c v + g, Q g = g, and mu = ||M w||_2 <= ||M||_2. The step d = M w / mu - w has
    Q d = (M - mu I) g / mu, and the returned x_k = M w / mu has complement part g' = (M - mu I)^-1
    M Q d on the complement, = S (I - (mu - lambda) S)^-1 M Q d. u'M w = lambda u'w and u'w = c u'v
    give |mu - lambda| <= mu |u'd| / (c u'v). Under the guard 4 ||M||_2 ||S||_2 ||Q||_2 T <= 1
    (||Q||_2 = ||u||_2 / u'v with v of unit length), and c >= 1/2 (which the guard gives through
    ||g||_2 <= 1/2, to first order: this step is a continuity argument, not a proof, for a matrix
    that is not symmetric), ||(I - (mu - lambda) S)^-1||_2 <= 2. S commutes with that inverse, so with R = S M Q, h = R d
    and D = 2 ||M||_2 max_j u_j / u'v T >= |mu - lambda|, g' = h + (mu - lambda) S (I - (mu - lambda) S)^-1 h: |g'_i| <=
    |h_i| + 2 D ||row i of S||_2 ||h||_2 and ||g'||_2 <= 2 ||h||_2 = E, where |h_i| <= T max_j |R_ij| and ||h||_2 <= T
    max_j ||column j of R||_2, for ||d||_1 < T. (A node that the leading class does not reach has v_i = 0 and a row of R
    from the nodes that reach it only.) x_k and v have unit length, so x_k = c'v + g' with |c' - 1| <= |v'g'| + ||g'||_2^2 = N,
    |v'g'| <= T max_j |(v'R)_j| + 2 D ||v'S||_2 ||h||_2: the bound is |g'_i| + N v_i. The step as computed is d + e,
    e the rounding of a product and a normalization, ||e||_2 <= 2 TAU ||M||_2 / lambda: it enters through R like d, by its
    2-norm, and once more in the vector returned. Where the guard fails the rule alone leaves too much
    (a step in the worst direction), and the start is used as well: _nx_eigenvector_from_uniform. No
    bound where the Perron vector is not unique, or with a negative weight.

    HITS (h <- A A'h / max, stopped when ||d||_1 < T; hubs then authorities, each summing to 1 or
    with largest element 1): _hits_bound for each vector, a dense SVD's for a side that does not
    iterate.

    The rounding of the iterations themselves (n u per product) is added as TAU times the same
    sensitivities. Graphs above NX_POWER_MAX_NODES have no bound (the definition answers up to
    there)."""
    import numpy as np
    fn = params.get("fn")
    if n < 1 or n > NX_POWER_MAX_NODES or fn not in NX_POWER_TOL:
        return None
    weighted = bool(params.get("weighted"))
    if weighted and any(w < 0 for _a, _b, w in edges):
        return None
    iterates = candidate or power_tol is not None or power_step is not None
    if fn == "nxp_hits":
        step = None
        if iterates:
            step = float(power_step) if power_step is not None else (
                n * float(power_tol) if power_tol is not None else float(params.get("tol", NX_POWER_TOL[fn])))
        scale = "sum" if params.get("normalized", True) else "max"
        out = []
        for which in ("hubs", "authorities"):
            b = _hits_bound(n, edges, directed, {"fn": "hits", "which": which, "scale": scale, "loops": "once",
                                                 "weighted": weighted}, step)
            if b is None:
                return None
            out += b
        return out
    if not iterates:
        return [0.0] * n
    t = float(power_tol) if power_tol is not None else float(params.get("tol", NX_POWER_TOL[fn]))
    big = n * t
    if fn == "nxp_pagerank":
        alpha = float(params.get("alpha", 0.85))
        if not 0 <= alpha < 1:
            return None
        return [alpha * big / (1 - alpha) + tau(n) * (1 + alpha) / (1 - alpha)] * n
    a = np.zeros((n, n))
    for f, g, w in edges:
        x = float(w) if weighted else 1.0
        a[f, g] += x
        if not directed and f != g:
            a[g, f] += x
    eye = np.eye(n)
    if fn == "nxp_katz":
        alpha = float(params.get("alpha", 0.1))
        from runner import perron
        top = perron.root(a) if (a >= 0).all() else float(np.abs(np.linalg.eigvals(a)).max(initial=0.0))
        if top is None or not alpha * top < 1 - 1e-8:
            return None
        inv = np.linalg.inv(eye - alpha * a.T)
        gain = inv @ (alpha * a.T)
        exact = inv @ np.ones(n)
        rounding = tau(n) * np.abs(inv).sum(axis=1) * float(np.abs(exact).max())
        e = big * np.abs(gain).max(axis=1) + rounding
        if not params.get("normalized", True):
            return [float(v) for v in e]
        size = float(np.linalg.norm(exact))
        total = big * float(np.sqrt((gain ** 2).sum(axis=0)).max()) + float(np.linalg.norm(rounding))
        if not size > 2 * total:
            return None
        z = np.abs(exact) / size
        return [float(v) for v in (e + z * total) / (size - total) + (n + 2) * U * z]
    vals, vecs = np.linalg.eig(a.T)
    k = int(np.argmax(vals.real))
    rho = float(vals[k].real)
    if directed and (a >= 0).all():
        from runner import perron
        if perron.solver_is_off(a.T) is not False:
            return None
    others = np.delete(vals, k)
    if not rho > 0 or abs(vals[k].imag) > 1e-9 * rho or (len(others) and float(np.abs(others - rho).min()) <= 1e-8 * rho):
        return None
    v = np.abs(vecs[:, k].real)
    v = v / np.linalg.norm(v)
    rvals, rvecs = np.linalg.eig(a)
    u = np.abs(rvecs[:, int(np.argmax(rvals.real))].real)
    uv = float(u @ v)
    if not uv > 0:
        return None
    m = eye + a.T
    proj = eye - np.outer(v, u) / uv
    try:
        s = np.linalg.inv(m - (1 + rho) * eye + np.outer(v, u) / uv) @ proj
    except np.linalg.LinAlgError:
        return None
    m2 = float(np.linalg.norm(m, 2))
    q = float(np.linalg.norm(u)) / uv
    s2 = float(np.linalg.norm(s, 2))
    step = big + tau(n)
    if not np.isfinite(s2):
        return None
    if not 4 * m2 * s2 * q * step <= 1:
        return _nx_eigenvector_from_uniform(m, v, s2 * m2, big, int(params.get("max_iter", 100)))
    r = s @ m @ proj
    off = 2 * tau(n) * m2 / (1 + rho)
    h = big * np.abs(r).max(axis=1) + off * np.sqrt((r ** 2).sum(axis=1))
    size = big * float(np.sqrt((r ** 2).sum(axis=0)).max()) + off * float(np.linalg.norm(r, 2))
    moved = 2 * m2 * (big * float(u.max()) + off * float(np.linalg.norm(u))) / uv
    along, side = v @ r, float(np.linalg.norm(v @ s))
    scale = big * float(np.abs(along).max()) + off * float(np.linalg.norm(along)) + 2 * moved * side * size + (2 * size) ** 2
    return [float(x) for x in h + 2 * moved * np.sqrt((s ** 2).sum(axis=1)) * size + scale * v + off]


def _nx_eigenvector_from_uniform(m, v, spread, big, steps):
    """NetworkX's eigenvector centrality where the norms of _nx_power_bound's guard are too large: M = I + A' far from
    symmetric. The case it is for is a leading eigenvalue that is simple and well apart, and smaller ones that repeat with
    Jordan blocks (every class of one node without a loop gives M the eigenvalue 1): the part off v then falls
    like k^(b-1) (1 / lambda)^k, b the longest block, so the error does end, but a step of 1-norm T in the worst direction
    could hide one many times larger.

    The iteration has no such freedom. It starts from the uniform vector (documented, as the step and the rule are), so its
    k-th iterate is x_k = M^k 1 / ||M^k 1||_2 and its part off v is (M Q)^k 1 / ||M^k 1||_2, both fixed by the matrix. The
    vector returned is the first x_k with ||x_k - x_(k-1)||_1 < T, k <= `steps`. The bound on element i is the largest
    |x_j - v|_i over that k and the later steps up to `steps` (for a side that goes on after the rule is met). None
    where no step meets the rule: the function then raises and returns no vector.

    Rounding: M and the iterates are nonnegative, so each product keeps every element to n + 3 units of its last place, and
    v as computed is within TAU ||S||_2 ||M||_2 (`spread` = ||S||_2 ||M||_2). No bound where that is not below T."""
    import numpy as np
    n = len(v)
    off = tau(n) * (1 + spread)
    if not off < big:
        return None
    x, worst = np.full(n, 1 / math.sqrt(n)), None
    for _ in range(steps):
        y = m @ x
        y /= np.linalg.norm(y)
        if worst is not None:
            worst = np.maximum(worst, np.abs(y - v))
        elif float(np.abs(y - x).sum()) < big + tau(n):
            worst = np.abs(y - v)
        x = y
    return None if worst is None else [float(e) + off + steps * (n + 3) * U for e in worst]


def _eigen_matrix(kind, n, edges, directed, params):
    """The symmetric matrix whose eigenvectors the entry reports, built as the definition oracles
    build it, and the eigenpairs the entry reports: [(index into eigh's ascending order, form)],
    form "max" (scaled to largest element 1), "unit" (unit 2-norm) or "pairs" (graph_eigenvectors:
    the eigenvalues, their simple flags, then each unit vector). None where not symmetric."""
    import numpy as np
    if directed and not (kind == "eigenvector" and params.get("mode") == "all") or n < 1:
        return None                     # mode "all" reads the arcs without direction: A + A', symmetric
    weighted = bool(params.get("weighted"))
    a = np.zeros((n, n))
    if kind == "eigenvector":
        if params.get("fn") != "eigenvector" or params.get("simple") or params.get("symmetrize"):
            return None
        loop = {"twice": 2.0, "once": 1.0, "ignore": 0.0}[params.get("loops", "twice")]
    else:
        if params.get("fn") != "graph_eigenvectors" or params.get("kind") not in (
                "adjacency", "laplacian", "signless_laplacian"):
            return None
        loop = 1.0
    for f, t, w in edges:
        x = float(w) if weighted else 1.0
        if f == t:
            a[f, f] += loop * x
        else:
            a[f, t] += x
            a[t, f] += x
    if kind == "eigenvector":
        return a, params.get("scale", "max")
    d = a.sum(axis=1)
    m = {"adjacency": a, "laplacian": np.diag(d) - a, "signless_laplacian": np.diag(d) + a}[params["kind"]]
    return m, "pairs"


def _eigen_bound(kind, n, edges, directed, params, power_tol):
    """Eigenvectors of a symmetric matrix A (eigenvector centrality, kind eigenvector; the
    eigenpairs of graph_eigenvectors, kind eigenpairs).

    Derivation. Let a side return a unit vector y with residual r = ||A y - theta y||_2 for some
    theta, and let (lambda, x) be the exact eigenpair nearest, at distance delta from the rest of
    the spectrum. Write y = c x + s z, z a unit vector orthogonal to x, c >= 0 (the sides sign their
    vectors by one rule). Projecting A y - theta y = r off x gives s z = R(theta) P r exactly, R(theta)
    = sum_{j != k} u_j u_j' / (lambda_j - theta), P the projector off x; and |theta - lambda| <= r
    (Weyl), so |lambda_j - theta| >= |lambda_j - lambda| - r. Hence, element by element,
    |y_i - c x_i| <= r ||row i of R(lambda)||_2 delta / (delta - r), and 1 - c <= s^2 <= (r /
    (delta - r))^2 (Davis-Kahan), so |y_i - x_i| <= r ||row i of R|| delta / (delta - r) + (r /
    (delta - r))^2 |x_i|. The row norm is sqrt(sum_{j != k} u_j(i)^2 / (lambda_j - lambda)^2), the
    element's own sensitivity: a node whose near-degenerate partner eigenvectors vanish on it is
    bounded far below the normwise r / delta.

    The residual of a side. A dense or Krylov eigensolver to machine precision returns the exact
    eigenvector of A + E with ||E||_2 <= TAU ||A||_2 (TAU = n u, as for the linear solves), so r =
    TAU ||A||_2. A power iteration x_k = (A + I) x_{k-1} / mu_k (NetworkX's eigenvector_centrality
    and rustworkx's, which add x_{k-1} before normalizing) that stops when ||x_k - x_{k-1}||_1 < n t
    (their documented rule, t = tol) returns x_k with (A + I) x_k - mu_k x_k = (A + I) (x_k -
    x_{k-1}), so r <= (||A||_2 + 1) n t, plus the rounding of the products, TAU (|| |A| ||_2 + 1).
    Scaled to the largest element 1 (eigenvector centrality, scale max) the bound becomes (e_i +
    |y_i| e) / (x_max - e), e = max_j e_j; the last division, the normalization and a side's own
    zeroing of elements below 1e-13 (the definition oracle) are added (n + 2) u |y_i| + 1e-13.
    An eigenvalue is bounded by r. The spectrum and the row norms are computed from the graph with
    numpy's eigh, whose error relative to delta is about n u ||A|| / delta: the bound is taken (1 +
    4 n u ||A|| / delta) larger and only where that ratio is below 0.01. A pair whose gap delta is
    not larger than 2 r has no bound: the side's vector is not determined at its precision (a gap
    at the rounding level of A is a tie, which the definition oracles report as not unique).

    On a directed graph (mode in, unit length, a loop once) A is not symmetric and only the iteration has a bound: x_k =
    (I + A') x_{k-1} / mu_k with the same stop is the map of nxp_eigenvector, whose bound (_nx_power_bound) holds the side.
    A side that declares no `power_tol` is allowed nothing beyond the flat tolerance there, nor is an element whose bound
    exceeds CONDITIONED_MAX_EIGEN."""
    import numpy as np
    if n > EIGEN_MAX_NODES:
        return None
    if kind == "eigenvector" and directed and params.get("fn") == "eigenvector" and params.get("scale") == "unit" \
            and params.get("mode", "in") == "in" and params.get("loops") == "once" \
            and not params.get("simple") and not params.get("symmetrize"):
        b = _nx_power_bound(n, edges, True, {"fn": "nxp_eigenvector", "weighted": bool(params.get("weighted"))}, power_tol, None, False)
        return None if b is None else [x if x <= CONDITIONED_MAX_EIGEN else 0.0 for x in b]
    built = _eigen_matrix(kind, n, edges, directed, params)
    if built is None:
        return None
    m, form = built
    vals, vecs = np.linalg.eigh(m)
    norm = float(np.abs(vals).max())
    absnorm = float(np.abs(m).sum(axis=1).max())          # >= || |A| ||_2 (symmetric)
    t = tau(n)
    if power_tol is None:
        r = t * norm
    else:
        r = (norm + 1.0) * n * float(power_tol) + t * (absnorm + 1.0)

    def unit_bound(k):
        return _unit_vector_bound(vals, vecs, k, r, norm)

    if form in ("max", "unit"):
        k = int(np.argmax(vals))
        if vals[k] <= 1e-12:
            return None
        got = unit_bound(k)
        if got is None:
            return None
        e, x = got
        x = np.abs(x)                                       # the Perron vector, signed positive
        if form == "unit":
            out = e + 1e-13
            top = float(x.max())
        else:
            em = float(e.max())
            xm = float(x.max())
            if not xm > 2 * em:
                return None
            y = x / xm
            out = (e + y * em) / (xm - em) + 2 * U * y + 1e-13 / (xm - em)
            top = 1.0
        if not out.max() <= CONDITIONED_MAX_EIGEN * top:
            return None
        return [float(v) for v in out]
    count = min(int(params.get("count", 2)), n)
    skip = int(params.get("skip", 0))
    order = list(range(n)) if params.get("end", "smallest") == "smallest" else list(range(n - 1, -1, -1))
    chosen = order[:count][skip:]
    values, flags, vectors = [], [], []
    for k in chosen:
        values.append(r + 2 * U * abs(float(vals[k])))
        flags.append(0.0)
        got = unit_bound(k)
        if got is None or not got[0].max() <= CONDITIONED_MAX_EIGEN * float(np.abs(got[1]).max()):
            vectors += [0.0] * n                            # the flat tolerance alone
        else:
            vectors += [float(v) for v in got[0]]
    return values + flags + vectors


def _centralization_bound(n, edges, directed, power_tol):
    """Eigenvector centralization, C = sum_i (1 - x_i / M) / (n - 2), x the leading unit eigenvector read without direction (a
    loop twice) and M its largest element: n - S / M over n - 2, S the sum of x.

    With the notation of _eigen_bound a side has y = c x + s z, s z = R(theta) P r, and a common factor of y leaves S / M as
    it is. The largest element of y is at some node m, whose x_m is at most M and at least M less twice the largest |s z_i|.
    So S / M moves by at most the largest, over those m, of |1's z - (S / M) z_m| s / (c M - e), and by the form of s z that is
    r delta / (delta - r) ||1'R - (S / M) R_m|| / (c M - e): on a cycle, where every node may be m, about sqrt(2 n) times
    less than the errors of all elements added up. An element that the definition oracle sets to 0 (y below 1e-13) adds 1e-13;
    the division, the n differences and their additions (n + 3) u n."""
    import numpy as np
    if not 3 <= n <= EIGEN_MAX_NODES:
        return None
    built = _eigen_matrix("eigenvector", n, edges, directed, {"fn": "eigenvector", "mode": "all", "scale": "max", "loops": "twice"})
    vals, vecs = np.linalg.eigh(built[0])
    norm, k = float(np.abs(vals).max()), n - 1
    if vals[k] <= 1e-12:
        return None
    r = tau(n) * norm if power_tol is None else (norm + 1.0) * n * float(power_tol) + tau(n) * (float(np.abs(built[0]).sum(axis=1).max()) + 1.0)
    got = _unit_vector_bound(vals, vecs, k, r, norm)
    if got is None:
        return None
    e, x = got[0], np.abs(got[1])
    em, top, total = float(e.max()), float(x.max()), float(x.sum())
    if not top > 2 * em or not em <= CONDITIONED_MAX_EIGEN * top:
        return None
    gaps = np.delete(vals, k) - vals[k]
    others, delta = np.delete(vecs, k, axis=1), float(np.abs(gaps).min())
    rows = others.sum(axis=0) - total / top * others[x >= top - 2 * em]     # a row for each m, in the basis of the other eigenvectors
    size = float(np.sqrt(((rows / gaps) ** 2).sum(axis=1)).max())
    first = r * size * delta / (delta - r) * (1 + 4 * n * U * norm / delta)
    small = int((x <= 1e-13 * top + 2 * e).sum())
    return [(first / (top * (1 - (r / (delta - r)) ** 2) - em) + 1e-13 * small + (n + 3) * U * n) / (n - 2)]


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


def group_members(n: int) -> list[int]:
    """The group of the group-centrality entries: nodes 0, 1, 2 (fewer on graphs of up to four nodes),
    as harness/oracles/resilience_definition_oracle.py and resilience_networkx_oracle.py take it."""
    return list(range(min(3, max(1, n - 2))))


def _group_endpoints_bound(n, edges, directed, params):
    """Group betweenness of the group nodes 0, 1, 2 (unweighted; group_betweenness and
    group_betweenness_raw), for a method that counts the group's endpoints and subtracts them:
    NetworkX's group_betweenness_centrality, the published algorithm of Puzis, Elovici and Dolev,
    sums the path betweenness of the members with endpoints, PB[v][v], over v in C and subtracts the
    endpoint count X (the source read: X = |C| (N - 1 + N - |C|) on a connected graph; else, directed,
    the ordered reachable pairs (u, v), u != v, with u or v in C, and undirected, the sum over u in C
    and v reachable from u, v != u, of 1 if v is in C and 2 otherwise), then halves an undirected
    result or divides by N_out (N_out - 1) when normalized.

    The result is thus the difference of two numbers of size X + 2 v (undirected; X + v directed),
    and its rounding is relative to that, not to v: a correct double-precision run of the method
    sums nonnegative path shares into X + 2 v with a relative error of at most TAU = n u (the
    allowance of every conditioned bound here; the error bound of a sum of n nonnegative terms is
    gamma_n), so it lies within TAU (X + 2 v) of X + 2 v, and after the subtraction and the halving
    within TAU X / 2 + TAU v (directed: TAU X + TAU v). The part TAU v is relative to the value, and
    the entry's relative tolerance covers it where TAU is below it (n below 9000 at 1e-12; else no
    bound); the part TAU X depends on the graph alone and is the bound, divided as the value is. On m011_bipartite of seed 20261223303 (163 nodes, connected,
    X = 966) the exact value 0.05625 is 7e-12 (relative) from NetworkX's 0.05625000000037517, past
    the pair tolerance of 2e-12: 3.75e-13 absolute, 6.6 units in the last place of 966 halved, where
    the bound is 8.7e-12 per side. An exact side (the definition oracle's rationals) is far inside it.
    Weighted group betweenness is not bounded here: NetworkX compares floating-point path lengths
    exactly, so a path can be counted or dropped: a defect (finding F001; declared by differs_when:
    fractional_weights), whose size is a whole path share, not rounding a bound could cover."""
    if params.get("fn") != "group" or params.get("measure") != "betweenness" or params.get("weighted"):
        return None
    c = group_members(n)
    if n < 2 or tau(n) > 1e-12:
        return None
    out: list[list[int]] = [[] for _ in range(n)]
    back: list[list[int]] = [[] for _ in range(n)]
    for f, t, _w in edges:
        if f == t:
            continue
        out[f].append(t)
        back[t].append(f)
        if not directed:
            out[t].append(f)
            back[f].append(t)

    def reach(start, nbr):
        seen = {start}
        stack = [start]
        while stack:
            u = stack.pop()
            for w in nbr[u]:
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        return seen

    members = set(c)
    if directed:
        pairs = set()
        for u in c:
            pairs |= {(u, v) for v in reach(u, out) if v != u}
            pairs |= {(v, u) for v in reach(u, back) if v != u}
        x = len(pairs)
    else:
        x = sum(1 if v in members else 2 for u in c for v in reach(u, out) if v != u)
    n_out = n - len(c)
    if params.get("normalized", True):
        if n_out < 2:
            return None
        div = n_out * (n_out - 1)
    else:
        div = 1 if directed else 2
    return [tau(n) * x / div]


def _gamma(k: int) -> float:
    """gamma_k = k u / (1 - k u), the bound on k roundings in a row (higham2002accuracy)."""
    return k * U / (1 - k * U)


def _assortativity_bound(n, edges, directed, params):
    """Degree assortativity (assortativity_degree, assortativity_degree_undirected): the Pearson
    correlation r = N / sqrt(Vx Vy) of the degrees x, y at the two ends of every arc, the arcs and
    degrees built as the definition oracle builds them (harness/oracles/spectral_definition_oracle.py
    arcs and degrees: undirected edges both ways, loops per the entry's rule; out-degree at the
    source and in-degree at the target, or total degree at both ends with directions ignored).

    Model. Over m arcs the five sums Sx, Sy, Sxy, Sxx, Syy are of integers, exact in double
    precision while below 2^53 (else no bound). A double-precision side then forms the means and
    N = Sxy / m - (Sx / m)(Sy / m), Vx = Sxx / m - (Sx / m)^2, Vy likewise: each of the four terms
    carries at most three roundings (a division, a product of two rounded means) and the difference
    one more, so N is within gamma_4 (|Exy| + |Ex Ey|) of its exact value and Vx within gamma_4 (Exx +
    Ex^2), and the product, root and division round r by gamma_3 more. Where the degrees are nearly
    equal N is far smaller than the terms it is the difference of (fuzz.md H1: 1.6e10 times on its
    127-node graph, 1.3e12 times on l003_clique of seed 20261221, a 400-node clique with parallel
    edges), so a correct evaluation of the formula leaves an error of that many units of roundoff:
    igraph's value on l003_clique, -2.5064747592053278e-05 against the exact -2.506265664160401e-05
    (8.3e-5 relative), is the formula evaluated so, bit for bit (fuzz/tests/test_conditioned.py);
    the bound there is 5.7e-4 relative (1.4e-8). The bound is the largest distance from r of the
    interval (N +- dN) / sqrt((Vx -+ dVx)(Vy -+ dVy)) (1 +- gamma_3), an absolute bound; none where
    a variance is not larger than its error (the coefficient undefined or not determined). The cap
    is CONDITIONED_MAX of the coefficient's scale, its range [-1, 1]: as for the eigenvectors, scaled
    to their largest element, the cap is relative to the values' scale, not to each value, and a
    coefficient near 0 is judged to an absolute precision."""
    from fractions import Fraction
    if params.get("fn") != "assortativity_degree" or params.get("weighted") or not params.get("normalized", True):
        return None
    dir_param = params.get("directed", True)
    loops = params.get("loops", "twice")
    out, inc = [0] * n, [0] * n
    for f, t, _w in edges:
        out[f] += 1
        inc[t] += 1
        if not directed:
            out[t] += 1
            inc[f] += 1
    total = [o + i for o, i in zip(out, inc)] if directed else out
    sym = not (directed and dir_param)
    pairs = []
    for f, t, _w in edges:
        x, y = (out[f], inc[t]) if not sym else (total[f], total[t])
        if f == t:
            copies = {"twice": 2, "once": 1, "ignore": 0}[loops] if sym else 1
            pairs += [(x, y)] * copies
        elif sym:
            pairs += [(x, y), (total[t], total[f])]
        else:
            pairs.append((x, y))
    m = len(pairs)
    if m == 0:
        return None
    sx, sy = sum(x for x, _ in pairs), sum(y for _, y in pairs)
    sxy = sum(x * y for x, y in pairs)
    sxx, syy = sum(x * x for x, _ in pairs), sum(y * y for _, y in pairs)
    if max(sx, sy, sxy, sxx, syy, m) >= 2 ** 53:
        return None
    ex, ey, exy, exx, eyy = (Fraction(v, m) for v in (sx, sy, sxy, sxx, syy))
    num, vx, vy = exy - ex * ey, exx - ex * ex, eyy - ey * ey
    g4, g3 = _gamma(4), _gamma(3)
    dn = g4 * float(abs(exy) + abs(ex * ey))
    dvx, dvy = g4 * float(exx + ex * ex), g4 * float(eyy + ey * ey)
    vx, vy, num = float(vx), float(vy), float(num)
    if not (vx > dvx and vy > dvy):
        return None
    r = num / math.sqrt(vx * vy)
    hi = (abs(num) + dn) / math.sqrt((vx - dvx) * (vy - dvy)) * (1 + g3)
    lo = max(abs(num) - dn, 0.0) / math.sqrt((vx + dvx) * (vy + dvy)) * (1 - g3)
    bound = max(hi - abs(r), abs(r) - lo) * (1 + 1e-6) + 4 * U * abs(r)
    if not bound <= CONDITIONED_MAX:
        return None
    return [bound]


def _classical_scaling_bound(n, edges, params):
    """The two largest eigenvalues of B = -1/2 J D^2 J, D the hop distances (runner/objects.py classical_scaling), then the
    line (1, 0), which is given no room.

    The squared distances are integers. A side forms each entry of B from one of them, its row mean, its
    column mean and the grand mean, all at most q = max D^2, by divisions and three additions, so within 6 u q of B; as a
    matrix that is at most 6 n u q in the 2-norm. The eigenvalues it finds are those of a symmetric matrix within
    tau(n) ||B||_2 of what it formed, and by Weyl's theorem an eigenvalue moves by no more than the 2-norm of the change of
    the matrix, whatever its own size. The axes have the lengths of the square roots of the eigenvalues, so an eigenvalue 0 comes
    back as a second axis of that length, not as none. Reading the eigenvalues of Y'Y off its trace and discriminant
    rounds by 4 u of the largest."""
    if params.get("output") not in ("points", "stress") or params.get("weighted") or n <= params.get("k", 2):
        return None
    import numpy as np
    from runner import objects
    sq = np.array(objects.scaling_distances(objects.Graph(n, False, edges).simple_adj()), dtype=float) ** 2
    b = -(sq - sq.mean(0) - sq.mean(1)[:, None] + sq.mean()) / 2
    e = (tau(n) + 4 * U) * float(np.linalg.norm(b, 2)) + 6 * n * U * float(sq.max())
    if params["output"] == "stress":
        return _stress_bound(b, e, params.get("k", 2))
    return [(e, e), (0.0, 0.0)]


def _stress_bound(b, e, k):
    """Kruskal's stress-1 of the first k axes of B, ||sq. dist - D|| / ||dist|| over the pairs, for a side whose B lies
    within e in the 2-norm.

    The squared distance of two points is C_ii + C_jj - 2 C_ij, C the part of B on the r of the first k axes that have a
    positive eigenvalue (above 2 e). With the gap g to the next eigenvalue the projector on them turns by at most e / (g - e)
    (E moves a vector of one side by at least the gap times its part on the other),
    so C moves by at most f = 2 l_1 e / (g - e) + e, and an axis at most 2 e long, up to 3 e as computed,
    adds 3 e. The squared distance moves by at most 4 (f + 3 e) = h, a distance d by min(h / d, sqrt(h)); a coordinate, a unit vector's
    times the root of l_1, is rounded by tau sqrt(l_1). The numerator is a norm, so it moves by no more than the norm of
    these, and the denominator by that part of itself. None where the axes are not settled."""
    import numpy as np
    w, v = np.linalg.eigh(b)
    w, v = w[::-1], v[:, ::-1]
    r = int((w[:k] > 2 * e).sum())
    if not r or not w[r - 1] - w[r] > 4 * e:
        return None
    x = v[:, :r] * np.sqrt(w[:r])
    at = np.triu_indices(len(b), 1)
    d = np.sqrt(((x[at[0]] - x[at[1]]) ** 2).sum(axis=1))
    h = 4 * (2 * w[0] * e / (w[r - 1] - w[r] - e) + 4 * e)
    off = np.minimum(h / np.maximum(d, 1e-300), math.sqrt(h)) + 2 * tau(len(b)) * math.sqrt(w[0])
    part = float(np.linalg.norm(off) / np.linalg.norm(d))
    true = np.sqrt(np.maximum(b[at[0], at[0]] + b[at[1], at[1]] - 2 * b[at], 0))        # the hop distances again
    return None if part >= 0.5 else [part * (1 + float(np.linalg.norm(d - true) / np.linalg.norm(d))) / (1 - part)]


def _modularity_matrix_bound(n, edges, directed, params, cap=CONDITIONED_MAX):
    """The modularity matrix with weights, B_uv = A_uv - k_u k_v / m (k the out- and in-strengths, m
    their total; undirected: k the row sums of A, m their total), row by row.

    Model. A side adds up the d_u weights at u, the d_v at v, all q of them for m, and the p of the
    cell, in some order, so each sum is within gamma_(terms) of its sum of absolute values (higham2002accuracy);
    then it multiplies, divides and subtracts, with gamma_3. With K and M the sums of absolute weights
    the term P = k_u k_v / m is off by at most K_u K_v / |m| (gamma_(d_u) + gamma_(d_v) + gamma_q M / |m| + gamma_3)
    to first order, the cell by gamma_p |A|_uv, and the difference rounds by u |B_uv|. Where one edge holds nearly
    the whole weight, A_uv and P are nearly equal and B_uv is far smaller than either: the bound is
    relative to them, not to B_uv. None where m is not larger than its own error (0/0 or undetermined), and
    none above `cap` of the largest element."""
    if not params.get("weighted") or not edges:
        return None
    from fractions import Fraction
    cell, mass, terms = {}, {}, {}
    for a, b, w in edges:
        for i, j in ((a, b),) if directed or a == b else ((a, b), (b, a)):
            cell[i, j] = cell.get((i, j), Fraction(0)) + Fraction(w)
            mass[i, j] = mass.get((i, j), 0.0) + abs(w)
            terms[i, j] = terms.get((i, j), 0) + 1
    row, col = ([[Fraction(0), 0.0, 0] for _ in range(n)] for _ in range(2))
    for (i, j), w in cell.items():
        for s in (row[i], col[j]):
            s[0] += w
            s[1] += mass[i, j]
            s[2] += terms[i, j]
    total, whole, q = sum(s[0] for s in row), math.fsum(s[1] for s in row), sum(s[2] for s in row)
    if not abs(float(total)) > 2 * _gamma(q) * whole:
        return None
    ratio = whole / abs(float(total))
    out, peak = [], 0.0
    for i in range(n):
        for j in range(n):
            b = float(cell.get((i, j), 0) - row[i][0] * col[j][0] / total)
            p = row[i][1] * col[j][1] / abs(float(total))
            out.append((1 + 1e-6) * (p * (_gamma(row[i][2]) + _gamma(col[j][2]) + _gamma(q) * ratio + _gamma(3))
                                     + _gamma(terms.get((i, j), 0) + 1) * mass.get((i, j), 0.0) + U * abs(b)))
            peak = max(peak, abs(b))
    if max(out) > cap * peak if math.isfinite(cap) else not math.isfinite(max(out)):      # inf * 0 is no number
        return None
    return out


def _laplacian_bound(kind, n, edges, directed, params, cap):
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
            if t * kappa >= 0.5 or m * U * kappa >= 0.01 and not (cap == math.inf and m <= EXACT_INVERSE):
                return None
            j = np.full((m, m), 1.0 / m)
            if m * U * kappa >= 0.01:           # too badly conditioned for an inverse in double precision
                y, pad = _exact_pseudo_inverse(sub), 1.0
                lam2 = float(1 / np.linalg.norm(y, 2))
                kappa = lmax / lam2
                if t * kappa >= 0.5:
                    return None
            else:
                y = np.linalg.inv(lap + j) - j
                pad = 1 + 4 * m * U * kappa
            y = (y + y.T) / 2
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
                if not np.all(ds <= cap * ssum) or not np.all(ds < ssum):       # an error as large as S bounds nothing
                    return None
                scale = float(m) if params.get("fn") == "information_centrality" else 1.0
                val = scale / ssum
                bc = val * ds / (ssum - ds) + 2 * U * val
                close[nodes] = np.maximum(close[nodes], bc)
                continue
            if kind == "resistance":
                if not (b.max() <= cap * max(rmax, 1e-300)):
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
                if not kf_bound <= cap * kf:
                    return None
        total = max(total, kf_bound)
    if kind == "kirchhoff":
        return [total]
    if kind == "closeness":
        return [float(v) for v in close]
    return [tuple(float(v) for v in row) for row in out]


def _exact_pseudo_inverse(c):
    """L^+ of the Laplacian of the conductances c of a connected network, inverted in decimal arithmetic."""
    from harness import laplacian
    return laplacian.pinv(c).astype(float)


def _walk_bound(kind, n, edges, directed, params, cap):
    """Current-flow betweenness, normalized (kind current_flow), the standard deviation of the return time (kind
    second_order) and Kemeny's constant (kind kemeny) of a connected undirected network of m = n nodes with weights as
    conductances, computed in double precision by the methods of NetworkX 3.7 (BSD, read) or a better one. L is the
    Laplacian, lam_max its largest eigenvalue, d its diagonal, R the resistance distances, g_k = k u / (1 - k u).

    Current flow. One node is grounded and L_1, the rest, inverted. The factors of L_1 satisfy L_1 + E, ||E|| <= t
    lam_max. For a source s the potentials are at most max R, so ||x_s|| <= sqrt(m) max R, and E moves the current
    through an edge e by c_e |b_e' G E x_s| <= sqrt(m) t lam_max ||x_s||, since every c_e |b_e' G e_k| is the current
    a unit from k to the ground sends through e, at most 1. L_1 is a diagonally dominant M-matrix: its factors have
    no positive element off the diagonal, so the solves with a unit vector add numbers of one sign and are exact to
    g_4m of each element, which c_e (x_u - x_v) carries as 2 c_e max R g_4m. The error of one source is then eps = m
    t lam_max max R + 2 c_max max R g_(4m + 4), of a pair of sources 2 eps, of the current through v (half the sum over its
    q_v edges) q_v eps, and of the measure, the mean over the pairs without v times m / (m - 2) at most, q_v eps m /
    (m - 2). Its sums, q_v m terms of at most m, round by 2 q_v g_(q_v m + 4) m^2 / ((m - 1) (m - 2)).

    Second order. The walk is on weights raised to d_max at every node by self-loops, P its matrix; for each i the
    times h_i solve (I - P_i) h_i = 1, P_i being P with column i zero, and the variance is 2 sum_s h_i(s) - m (m +
    1). The forming and the solve leave (I - P_i + E) h = 1 with |E| <= 2 t as a norm (||I - P_i|| <= 2). The
    transpose maps 1 to the row of column sums, sum_s (I - P_i)^-1_sk, and the inverse of a reversible walk with
    equal node weights has those equal to h_i(k) + 1 for k != i (one visit to k before the walk from i returns), and
    1 for k = i, less than h_i(i) = m. So the sum moves by at most 2 t ||h_i + 1|| ||h_i||, over 1 - 2 t ||(I - P_i)^-1|| for the higher orders, that norm being at most sqrt(m) max h
    (its row sums are h_i). h_i(s) = d_max / 2 (m R_si + S_i - S_s), S the row sums of R. A square root moves by the
    variance's error over the root, and by no more than the root of that error: on two nodes, whose variance is 0, that is
    all there is, and only a key (no cap) takes it.

    Kemeny's constant is the sum of 1 / mu over the nonzero eigenvalues mu of I - H, H = D^-1/2 A D^-1/2 of norm 1
    (loops in A once): a symmetric eigensolver moves each by t, forming H and 1 - lambda by 5 u. The mu used here
    have that error themselves, so mu - 2 (t + 5 u) stands for them, and the constant moves by at most the sum of (t
    + 5 u) / (mu (mu - t - 5 u)), and g_m of itself."""
    import numpy as np
    if directed or n < 2:
        return None
    c = _closeness_conductances(n, edges, directed, params)
    if c is None or max(_labels(c)) != 0:
        return None
    t = tau(n)
    a = c.copy()
    for u, v, w in edges:
        if u == v:
            a[u, u] += w if params.get("weighted") else 1.0
    if kind == "kemeny":
        s = 1 / np.sqrt(a.sum(axis=1))
        e = t + 5 * U
        mu = 1 - np.linalg.eigvalsh(s[:, None] * a * s[None, :])[:-1] - 2 * e
        if not mu.min() > 2 * e:
            return None
        k = float((1 / mu).sum())
        b = float((e / (mu * (mu - e))).sum()) + n * U / (1 - n * U) * k
        return [b] if b <= cap * k else None
    d = c.sum(axis=1)
    lap = np.diag(d) - c
    lam = np.linalg.eigvalsh(lap)
    lmax = lam[-1] * (1 + n * EPS)
    lam2 = lam[1] - n * EPS * lam[-1]
    if not lam2 > 0 or t * lmax / lam2 >= 0.5:
        return None
    pad = 1 / (1 - t * lmax / lam2)
    exact = cap == math.inf and n <= EXACT_INVERSE and n * U * lmax / lam2 >= 0.01
    y = _exact_pseudo_inverse(c) if exact else np.linalg.inv(lap + 1.0 / n) - 1.0 / n
    dy = np.abs(np.diag(y))
    r = np.maximum(dy[:, None] + dy[None, :] - y - y.T, 0.0)
    rmax = float(r.max())

    def g(k):
        return k * U / (1 - k * U)
    if kind == "current_flow":
        if n < 3:
            return [0.0] * n
        q = (c > 0).sum(axis=1)
        eps = (n * t * lmax * rmax + 2 * float(c.max()) * rmax * g(4 * n + 4)) * pad
        b = [float(k) * (eps * n / (n - 2) + 2 * g(int(k) * n + 4) * n * n / ((n - 1) * (n - 2))) for k in q]
        return b if max(b) <= cap else None
    sums = r.sum(axis=1)
    dmax = float(a.sum(axis=1).max())
    out = []
    for i in range(n):
        h = np.maximum(dmax / 2 * (n * r[:, i] + sums[i] - sums), 0.0)
        h[i] = n
        var = 2 * float(h.sum()) - n * (n + 1)
        big = 2 * t * math.sqrt(n) * float(h.max())
        if big >= 0.5 or not var > 0 and cap < math.inf:
            return None
        root = math.sqrt(max(var, 0.0))
        dv = (4 * t * float((h + 1) @ (h + 1)) / (1 - big) + 2 * g(n + 4) * float(h.sum())) * pad
        b = (min(dv / root, math.sqrt(dv)) if root else math.sqrt(dv)) + 2 * U * root
        if not b <= cap * root and cap < math.inf:
            return None
        out.append(b)
    return out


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
    if mode in references.LISTS:        # sets, edges, cycles: one function for every lane
        return references.canonical(values, mode)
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
    if (mode == "sorted" or mode in references.LISTS) and any(isinstance(v, tuple) for v in values):
        return [v if isinstance(v, tuple) else (v,) for v in values]
    return values


def _unit_vector_bound(vals, vecs, k, r, norm):
    """(bound on each element of the unit eigenvector k of a symmetric matrix (eigenvalues vals
    ascending, eigenvectors vecs, from eigh) signed as the sides sign it, the signed vector), or
    None, for a side whose returned vector has residual r; norm = ||matrix||_2 (_eigen_bound)."""
    import numpy as np
    n = len(vals)
    others = np.delete(np.arange(n), k)
    if len(others) == 0:
        return np.full(n, (n + 2) * U), vecs[:, k]
    diff = vals[others] - vals[k]
    delta = float(np.abs(diff).min())
    if not delta > 2 * r or n * U * norm / delta >= 0.01:
        return None
    rows = np.sqrt(((vecs[:, others] / diff) ** 2).sum(axis=1))
    x = np.abs(vecs[:, k])
    e = r * rows * delta / (delta - r) + (r / (delta - r)) ** 2 * x
    return e * (1 + 4 * n * U * norm / delta) + (n + 2) * U * x, vecs[:, k]


def _hits_bound(n, edges, directed, params, step):
    """Hubs or authorities (manifest `conditioned: hits`, with `uniqueness: hits`): the leading
    eigenvector of M = A A^T (hubs) or A^T A (authorities), A the adjacency matrix HITS reads
    (runner/hits_spectrum.py hits_matrix), on a graph whose leading singular value is simple and
    determined (class unique; elsewhere the triage judges the subspace property instead).

    M is symmetric, so the element bound of _eigen_bound applies to it once the residual
    r = ||M y - theta y||_2 of each side's unit vector y is known; its gap delta = sigma_1^2 -
    sigma_2^2 is the gap between the top two singular values of A, through their squares.

    A dense SVD (the definition oracle's numpy SVD of A's blocks; scikit-network's Lanczos SVD, scipy's
    svds at tol 0) returns the exact singular vectors of A + E, ||E||_2 <= TAU ||A||_2, hence the exact
    eigenvectors of (A + E)^T (A + E), within (2 TAU + TAU^2) sigma_1^2 of M: r = that.

    A power iteration on the vectors scaled to largest element 1 (NetworkX's hits, rustworkx's hits,
    graphblas-algorithms' hits; each source read) runs w_k = M w_{k-1} / mu_k, mu_k = max(M w_{k-1}),
    and stops when ||w_k - w_{k-1}||_1 < T (T = tol for NetworkX and rustworkx: `power_step`; n tol
    for graphblas-algorithms: `power_tol`). Write w = w_{k-1}, d = w_k - w, so M w - mu w = mu d with
    ||d||_2 <= ||d||_1 < T, mu <= ||M w||_2 <= sigma_1^2 ||w||_2 and ||w||_2 >= 1. A side returns
    one of three vectors: w itself (rustworkx's authorities), residual mu ||d|| / ||w|| <= sigma_1^2 T;
    w_k = M w / mu (NetworkX's and graphblas-algorithms' hubs), whose residual M w_k - mu w_k = M d
    gives the same; or the other side's vector B w, B = A^T for hubs iterated (NetworkX's and
    graphblas-algorithms' authorities) and B = A for authorities iterated (rustworkx's hubs), whose
    residual in B B^T is mu B d, of norm <= mu sigma_1 T, over ||B w||_2 = sqrt(w^T M w) >= sqrt(mu)
    ||w|| sqrt(1 - T) (since w^T M w = mu ||w||^2 + mu w.d): at most sigma_1^2 T / sqrt(1 - T). So
    r = sigma_1^2 T / sqrt(1 - T), plus the rounding of the products, 2 TAU ||A||_1 ||A||_inf
    (>= the rounding of A^T (A w) relative to ||w||).

    Scaled to sum 1 (scale sum: x / S, S the sum of the unit vector) the bound becomes (e_i + z_i
    E) / (S - E), z = x / S, E the sum of the element bounds; to largest 1 (scale max) as in
    _eigen_bound. The last division and the scaling add (n + 2) u z_i.

    The cap. The graph has a bound only where a dense SVD's (the vector determined to
    CONDITIONED_MAX_EIGEN of its scale; runner/hits_spectrum.py calls the graph unresolved, and the
    triage judges the subspace property, where its rotation exceeds that). A power side is then
    allowed what its stopping rule leaves in full, whatever its size, as long as the gap exceeds
    twice its residual: the cap asks whether the graph determines the value, and the rule says
    exactly how far the side stopped from it (a stopping tolerance of 1e-13 leaves about 450 / n
    times a dense SVD's residual)."""
    import numpy as np
    if n > EIGEN_MAX_NODES or n < 1 or params.get("fn") != "hits":
        return None
    from runner import hits_spectrum
    weights = [w for _f, _t, w in edges] if params.get("weighted") else None
    a = hits_spectrum.hits_matrix(n, directed, [(f, t) for f, t, _w in edges], params.get("loops", "twice"),
                                  weights)
    if (a < 0).any():
        return None
    m = a @ a.T if params.get("which") == "hubs" else a.T @ a
    vals, vecs = np.linalg.eigh(m)
    norm = float(vals[-1])                              # sigma_1^2
    if not norm > 0:
        return None
    t = tau(n)
    scale = params.get("scale", "max")

    def scaled(r):
        """The element bounds of a side with residual r, in the entry's scale, and that scale's
        largest value; None where the gap is not above 2 r."""
        got = _unit_vector_bound(vals, vecs, n - 1, r, norm)
        if got is None:
            return None
        e, x = got
        x = np.abs(x)
        if scale == "sum":
            total, err = float(x.sum()), float(e.sum())
            if not total > 2 * err:
                return None
            z = x / total
            return (e + z * err) / (total - err) + (n + 2) * U * z, float(z.max())
        if scale == "max":
            em, xm = float(e.max()), float(x.max())
            if not xm > 2 * em:
                return None
            z = x / xm
            return (e + z * em) / (xm - em) + (n + 2) * U * z, 1.0
        return e + (n + 2) * U * x, float(x.max())

    dense = scaled((2 * t + t * t) * norm)
    if dense is None or not dense[0].max() <= CONDITIONED_MAX_EIGEN * dense[1]:
        return None
    if step is None:
        return [float(v) for v in dense[0]]
    if not 0 < step < 1:
        return None
    absnorm = float(np.abs(a).sum(axis=0).max() * np.abs(a).sum(axis=1).max())
    side = scaled(norm * step / math.sqrt(1 - step) + 2 * t * absnorm)
    return None if side is None else [float(v) for v in side[0]]


def tolerance(spec: dict, ospec: dict) -> tuple[float, float]:
    """(rel, abs) of an oracle: its own tolerance, else the entry's. A power-iteration side
    (`power_step`, `power_tol`) of a `conditioned` entry takes the entry's: its own tolerance is the
    largest that its stopping rule leaves on the committed fixtures (harness/check_manifest.py
    power_tolerance_problems), which the reference outputs need and a fuzz graph does not, since
    the bound of the graph itself is computed here (conditioned_bound) for a pair that differs."""
    own = "tolerance" in ospec and not (spec.get("conditioned") and ("power_step" in ospec or "power_tol" in ospec))
    t = ospec.get("tolerance") if own else spec.get("tolerance") or {}
    t = t or {}
    return float(t.get("rel", 0)), float(t.get("abs", 0))


def conditioned_of(spec: dict, n: int, edges_text: str, directed: bool, sides=(None, None)):
    """The per-element pair bounds (the sum of the two sides' conditioned_bound: each side within
    its own of the exact value) when the entry declares `conditioned`, else None. sides: the two
    oracles' specs (None for the candidate of a replay), which matter to the sided kinds only (an
    oracle's `power_tol`; the candidate's method)."""
    kind = spec.get("conditioned")
    if kind is None:
        return None
    if kind not in CONDITIONED:
        raise ValueError(f"unknown conditioned kind {kind!r}")
    edges = weighted_edges(edges_text)
    params = spec.get("params") or {}
    if kind == PATH_SUMS:
        bs = [conditioned_bound(kind, n, edges, directed, params, offset=offset_of(o)) for o in sides]
        return None if None in bs else [x + y for x, y in zip(*bs)]
    if kind in SIDED:
        tols = [power_tol_of(o) for o in sides]
        steps = [power_step_of(o) for o in sides]
        cand = [o is None for o in sides]
        ba = conditioned_bound(kind, n, edges, directed, params, tols[0], cand[0], steps[0])
        bb = ba if (tols[1], cand[1], steps[1]) == (tols[0], cand[0], steps[0]) else \
            conditioned_bound(kind, n, edges, directed, params, tols[1], cand[1], steps[1])
        if ba is None or bb is None:
            return None
        return [x + y for x, y in zip(ba, bb)]
    b = conditioned_bound(kind, n, edges, directed, params)
    if b is None:
        return None
    return [tuple(2 * v for v in x) if isinstance(x, tuple) else 2 * x for x in b]


def power_tol_of(ospec) -> float | None:
    """An oracle's `power_tol` (the stopping tolerance of its power iteration), else None."""
    t = (ospec or {}).get("power_tol")
    return None if t is None else float(t)


def offset_of(ospec) -> float:
    """An oracle's `distance_offset` (the number it adds to every distance it keeps), else 0."""
    return float((ospec or {}).get("distance_offset", 0))


def power_step_of(ospec) -> float | None:
    """An oracle's `power_step` (its power iteration stops when the 1-norm of the step falls below
    it, not below n times it), else None."""
    t = (ospec or {}).get("power_step")
    return None if t is None else float(t)


def between_of(spec: dict, n: int, edges, directed: bool):
    """components_and_scale of the graph when the entry declares `between_components` (an
    undirected graph), else None."""
    kind = spec.get("between_components")
    if kind is None or directed:
        return None
    if kind not in BETWEEN_COMPONENTS:
        raise ValueError(f"unknown between_components {kind!r}")
    return components_and_scale(n, edges)


def subspace_of(spec: dict, n: int, edges, directed: bool, params: dict | None = None, weights=None):
    """The freedom of the entry's value on this graph when the entry declares `uniqueness` and the value
    is not unique there, else None: a runner.hits_spectrum Spectrum (its leading singular value is
    repeated, or tied within double precision), or runner.leading_eigen Divisions (a node of component
    zero; `weights` are the edges', read by a weighted entry), or runner.equal_divisions Runs (tied
    edges or partitions of equal modularity in Girvan and Newman's division), or a runner.eigen_space Space (a leading eigenvalue with
    several eigenvectors) or Slots (repeated eigenvalues among the pairs asked for). `params` overrides the entry's (an
    oracle's own `convention`)."""
    kind = spec.get("uniqueness")
    if kind is None:
        return None
    from runner import eigen_space, equal_divisions, hits_spectrum, leading_eigen
    if kind in (eigen_space.KIND, eigen_space.PAIRS):
        find = eigen_space.of_graph if kind == eigen_space.KIND else eigen_space.slots_of
        return find(spec["params"], n, list(edges), weights, directed)
    if kind == "hits_pair":
        return None                     # one tool beside the definition, which gives nothing where they are not unique
    if kind == equal_divisions.KIND:
        return equal_divisions.of_graph(spec.get("params") or {}, n, list(edges), directed)
    if kind == leading_eigen.KIND:
        return leading_eigen.of_graph(dict(spec.get("params") or {}, **(params or {})), n, list(edges), weights,
                                      directed)
    if kind not in hits_spectrum.KINDS:
        raise ValueError(f"unknown uniqueness {kind!r}")
    sp = hits_spectrum.spectrum_of(n, directed, list(edges), dict(spec.get("params") or {}, **(params or {})))
    return sp if sp.cls in ("not_unique", "unresolved") else None


def subspace_valid(spec: dict, ospec: dict, sp, values, other=None) -> tuple[bool, str]:
    """(True, "") when an oracle's values on a graph whose value is not unique (subspace_of) are a
    valid answer: a vector of the oracle's convention in the leading singular subspace, nonnegative,
    with its scale, within the oracle's tolerance (runner.hits_spectrum.subspace_check), or a division
    the nodes of zero component allow (runner.leading_eigen.check), or the answer of a run of Girvan and
    Newman's division (runner.equal_divisions.check), or a vector of the leading eigenspace, a power iteration's
    within what its `power_tol` leaves (runner.eigen_space.check).

    `other`: (entry, oracle block, values) of the same tool's other HITS vector on the graph. Hubs and
    authorities that are each valid must also be one answer (runner.hits_spectrum.pair_check), else
    neither passes; a tool that has no call for the pair (`pair: separate`) is judged vector by vector,
    and an `other` that is no valid vector is its own entry's finding."""
    from runner import eigen_space, equal_divisions, hits_spectrum, leading_eigen, not_unique
    if spec["uniqueness"] == eigen_space.KIND:
        return eigen_space.check(sp, spec["params"], values, *tolerance(spec, ospec),
                                 eigen_space.left_by(sp, power_tol_of(ospec)))
    if spec["uniqueness"] == equal_divisions.KIND:
        return equal_divisions.check(sp, values)
    params = dict(spec.get("params") or {}, **(ospec.get("convention") or {}))
    rel, abs_ = tolerance(spec, ospec)
    if spec["uniqueness"] == leading_eigen.KIND:
        return leading_eigen.check(sp, params, values, rel, abs_)
    flat = [v[0] if isinstance(v, tuple) and len(v) == 1 else v for v in values]
    if any(isinstance(v, tuple) for v in flat):
        return False, "not a vector"
    residual = power_residual(ospec, sp)
    ok, why = hits_spectrum.subspace_check(sp, flat, params["which"], params["scale"], rel, abs_, residual)
    if not ok or other is None or not not_unique.joint(ospec, other[1]):
        return ok, why
    if not subspace_valid(other[0], other[1], sp, other[2])[0]:
        return True, ""
    second = [v[0] if isinstance(v, tuple) else v for v in other[2]]
    hubs, authorities = (flat, second) if params["which"] == "hubs" else (second, flat)
    rel2, abs2 = tolerance(other[0], other[1])
    return hits_spectrum.pair_check(sp, hubs, authorities, max(rel, rel2), max(abs_, abs2),
                                    max(residual, power_residual(other[1], sp)))


def power_residual(ospec: dict, sp) -> float:
    """The residual ||M y - mu y|| a power-iteration side's stopping rule leaves on its unit vector
    (_hits_bound: sigma_1^2 T / sqrt(1 - T), T = `power_step`, or n `power_tol`), plus the rounding
    of the products, 2 TAU ||A||_1 ||A||_inf <= 2 TAU n sigma_1^2; 0 for a side without either key
    (a dense solve, whose error the basis's own bound covers)."""
    step, ptol = power_step_of(ospec), power_tol_of(ospec)
    if step is None and ptol is None:
        return 0.0
    t = step if step is not None else sp.n * ptol
    if not 0 <= t < 1:
        return 0.0
    s2 = sp.sigma1 ** 2
    return s2 * t / math.sqrt(1 - t) + 2 * tau(sp.n) * sp.n * s2


def read_edges(text: str) -> list[tuple[int, int]]:
    """(from, to) of an edges.csv (header from,to[,weight])."""
    lines = text.splitlines()[1:]
    return [(int(f[0]), int(f[1])) for f in (ln.split(",") for ln in lines if ln.strip())]


def undefined(ospec: dict, graph: str, tags: set[str]) -> bool:
    """Whether the side is declared without a value on a graph of the fuzz lane. `only_on` names committed
    networks; `random_graphs` beside it the tags of the random graphs the side answers too (harness/common.py
    elsewhere)."""
    return (graph in ospec.get("undefined_on", []) or bool(tags & set(ospec.get("undefined_when", [])))
            or ("only_on" in ospec and graph not in ospec["only_on"]
                and not (ospec.get("random_graphs") and set(ospec["random_graphs"]) <= tags)))


def documented(ospec: dict, graph: str, tags: set[str]) -> bool:
    return (graph in ospec.get("differs_on", []) or graph in ospec.get("pending_on", [])
            or bool(tags & declared.difference_tags(ospec, graph)))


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
            names: tuple[str, str] = ("a", "b"), between=None, cond=None,
            law_alpha: float = LAW_ALPHA) -> tuple[bool, str]:
    """(agree, detail) of the values a and b under mode and tolerance; a side
    marked partial is compared only where it has a value (not NaN). `between`: see agree (mode
    values, no partial side). `cond`: per-element conditioned bounds (mode values), see agree. A
    seed sample (mode distribution) is judged by its law (same_law at law_alpha), never value by
    value."""
    if mode == "distribution":
        return same_law(a, b, law_alpha)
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



def difference(a, b, mode: str, partial_a: bool = False, partial_b: bool = False, between=None,
               rel: float = 0.0, leaves=None) -> dict:
    """How far apart the values a and b are, for the bounds of a known key (fuzz/triage.py, `within`):

    excess     the largest |a_i - b_i| - rel * max(|a_i|, |b_i|) over the elements finite on both sides; with `leaves`
               (the pair's conditioned bound of each element), less that bound where it is the larger
    columns    the same by column of the rows, empty where the rows are of more than one length
    peak       the largest finite magnitude of each side, a then b
    nonfinite  per side, whether it has a NaN, NA or infinity where the other side has not the same
    shape      whether the two are no lists of numbers in the same places: another length, or labels
               and groups (mode partition, sets, edges or cycles), whose difference has no size

    Elements between components (`between`) count as `compare` counts them: two values within the bound of
    0 do not differ. A partial side is read only where it has a value."""
    base = "values" if mode in BOUNDS or mode == "distribution" else mode
    a, b = canonical(uniform(a, base), base), canonical(uniform(b, base), base)
    ta, tb = [v if isinstance(v, tuple) else (v,) for v in a], [v if isinstance(v, tuple) else (v,) for v in b]
    out = {"excess": 0.0, "peak": (_peak(ta), _peak(tb)), "nonfinite": (False, False), "shape": False, "columns": []}
    if mode == "partition" or mode in references.LISTS or len(ta) != len(tb) or any(len(x) != len(y) for x, y in zip(ta, tb)):
        return dict(out, shape=True)
    if mode != "values" or partial_a or partial_b:
        between = None
    if leaves is not None and (mode != "values" or partial_a or partial_b or len(leaves) != len(ta)
                               or any(len(x) != 1 for x in ta)):
        leaves = None
    odd_a = odd_b = False
    if len({len(x) for x in ta}) == 1:
        out["columns"] = [0.0] * len(ta[0])
    for i, (x, y) in enumerate(zip(ta, tb)):
        for j, (p, q) in enumerate(zip(x, y)):
            if partial_a and p != p or partial_b and q != q:
                continue
            if between is not None and i < len(between[0]) and j < len(between[0]) \
                    and between[0][i] != between[0][j] and near_zero(p, between[1]) and near_zero(q, between[1]):
                continue
            if math.isfinite(p) and math.isfinite(q):
                free = rel * max(abs(p), abs(q))
                gap = abs(p - q) - (free if leaves is None else max(free, leaves[i]))
                out["excess"] = max(out["excess"], gap)
                if out["columns"]:
                    out["columns"][j] = max(out["columns"][j], gap)
            elif not close(p, q, 0.0, 0.0):
                odd_a, odd_b = odd_a or not math.isfinite(p), odd_b or not math.isfinite(q)
    return dict(out, nonfinite=(odd_a, odd_b))


def _peak(rows) -> float:
    return max((abs(x) for r in rows for x in r if math.isfinite(x)), default=0.0)
