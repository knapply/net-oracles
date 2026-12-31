"""HITS: whether the hub and authority vectors of a graph are unique, decided from the graph alone,
and the property that judges a vector where they are not.

Hubs and authorities are the leading left and right singular vectors of the adjacency matrix A
(Kleinberg 1999): authorities a with A^T A a = sigma_1^2 a, hubs h = A a / sigma_1. They are unique
(up to the scale a convention fixes) exactly when sigma_1 is a simple singular value of A. When it
is repeated, every nonnegative vector of the leading singular subspace is a valid answer, and the
one a tool returns is set by its start vector, its stopping rule and the rounding of the machine
it runs on: two runs of one tool may return different vectors, and comparing values says nothing.

Blocks. Join row u to column v whenever A[u, v] != 0. Each connected component of that bipartite
graph that holds an entry is a block (R, C), and A is, up to the order of rows and columns, the
direct sum of the blocks' matrices X = A[R, C] (and zero rows and columns). A block is connected
and nonnegative, so X^T X is irreducible and its largest eigenvalue is simple (Perron-Frobenius):
inside one block the leading singular value is always simple. The singular values of A are those of
its blocks together, so sigma_1 is repeated exactly when two or more blocks reach it. Every
symmetric fixture shows the mechanism: an undirected bipartite graph has the blocks (P, Q) and
(Q, P), whose matrices are transposes (path10, star8, davis_twomode); an undirected graph that is
not bipartite has one block per component, and two equal components tie (two_triangles_isolate);
the directed cycle has one block of one arc per node (A^T A = I).

Resolution. numpy's SVD (LAPACK gesdd) computes every singular value with an absolute error of at
most about p(n) eps sigma_1, p a modest function of the dimension; p(n) = n is taken (the usual
worst-case bound). Two blocks whose computed leading singular values differ by more than twice
that, 2 n eps sigma_1 (`resolution`), are certainly distinct; within it they tie. A tie is
certified exactly where it can be: the two blocks' matrices are equal, or one is the transpose
of the other, after permuting rows and columns (an isomorphism of the blocks as weighted bipartite
graphs), so their singular values are equal in exact arithmetic; or, for blocks of any shape whose
smaller Gram matrix has at most EXACT_DIM rows, the characteristic polynomials of the two Gram
matrices, formed in rational arithmetic from the exact double entries, share their largest root
(Sturm's theorem counts the roots above a rational point between sigma_1^2 and the next squared
singular value, for each polynomial and for their greatest common divisor). A tie without a certificate,
and a block whose second singular value lies within the resolution of its first (simple in exact
arithmetic, but not resolved in double precision: fuzz.md H14), are `unresolved`: no
double-precision tool can return a determined vector there either, and they are judged as ties.

Determinacy. A leading singular value that is resolved is still not enough: the vector of a
simple sigma_1 is determined in double precision only to the angle sqrt(2) n eps sigma_1 / g (Wedin,
g the gap to the next singular value), and a gap just above the resolution leaves that angle near 1.
Where it exceeds DETERMINED (1e-5, the cap of fuzz/compare.py's conditioned bounds of eigenvectors,
CONDITIONED_MAX_EIGEN), the next singular values, those within `near` = sqrt(2) n eps sigma_1 /
DETERMINED of the cluster, join the cluster, and the graph is `unresolved` as well: the value is
unique in exact arithmetic, but a double-precision tool returns a vector of the near-degenerate
subspace set by its start vector and stopping rule (fuzz.md H14: on a path with doubled edges, two
localized states of 2.5 and -2.5 put sigma_1^2 and sigma_2^2 1.6e-11 apart, relative, and the
definition oracle, NetworkX and rustworkx came out up to 1e-5 apart). The definition oracle declines
there, as on a tie, and every vector is judged by the subspace property.

Classes (classify): `no_edges` (A = 0: the vectors are 0/0, undefined), `unique` (one singular value
in the leading cluster), `not_unique` (a tie certified exactly) and `unresolved` (a tie within the
resolution, not certified, or a cluster widened to the near singular values: Determinacy).

Property (subspace_check). Where the class is not `unique`, a vector x of the convention (which:
hubs or authorities; scale: max, sum or unit) is valid exactly when it is a nonnegative vector of
the leading singular subspace with that scale. With Q an orthonormal basis of the subspace (the
blocks' singular vectors of the leading cluster) and y = Q Q^T x its projection, x is judged
element by element against y with the entry's own tolerance (abs + rel * max(|x_v|, |y_v|), the
rule of a value comparison: a vector within the entry's tolerance of a valid answer passes, and a
vector farther from every valid answer than that fails), widened only by the error of the computed
basis, never by a constant: Wedin's theorem bounds the angle between the computed and the exact
subspace by sqrt(2) n eps sigma_1 / g, g the distance in singular values from the cluster to the
next singular value of its block, so the computed projection of x is off by at most twice that
angle times ||x||_2, plus the rounding of the product, n eps ||x||_2. Then x must be nonnegative
within the tolerance and carry the scale: max 1, sum 1 or length 1, within the entry's tolerance
summed over the entries that make it.

Pair (pair_check). Hubs and authorities are two entries, and each vector is judged by the property
above; where both are answered they must also be one answer, the hubs a multiple of A a. Without that,
hubs of one block and authorities of another pass.

Where the class is `unique`, values are compared as everywhere else. `wedin_angle` gives the bound
a solver's stopping residual puts on the vector it returns (residual over the eigen-gap), for a
tolerance derived from the gap rather than chosen.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import os
import typing

if typing.TYPE_CHECKING:       # NumPy is imported where it computes: the jobs that only plan or check have none
    import numpy as np

EPS = 2.0 ** -52
KINDS = ("hits",)                 # the manifest's `uniqueness:` values this module decides
# The angle to which the leading vector must be determined in double precision for the class to be
# `unique` (module docstring, Determinacy); the cap of the eigenvector bounds of fuzz/compare.py.
DETERMINED = 1e-5
SCALES = ("max", "sum", "unit")


def hits_matrix(n: int, directed: bool, edges, loops: str = "twice", weights=None, parallel: str = "each") -> np.ndarray:
    """The adjacency matrix HITS reads: A[u, v] the number (or total weight) of edges u -> v; an
    undirected edge fills both cells, an undirected loop adds 2 (loops: twice), 1 (once) or 0
    (ignore), a directed loop 1 (0 with ignore). harness/oracles/tool_common.py adjacency, which the
    oracle scripts read, builds the same matrix. `parallel: once` is a tool that keeps one edge of
    each pair of nodes, with the weight of the last (the readings' step last_edge)."""
    import numpy as np
    if parallel not in ("each", "once"):
        raise ValueError(f"unknown parallel rule {parallel!r}")
    if parallel == "once":
        kept = {}
        for k, (u, v) in enumerate(edges):
            kept[(u, v) if directed or u <= v else (v, u)] = k
        edges, weights = [edges[k] for k in kept.values()], None if weights is None else [weights[k] for k in kept.values()]
    if loops not in ("twice", "once", "ignore"):
        raise ValueError(f"unknown loops rule {loops!r}")
    a = np.zeros((n, n))
    for k, (u, v) in enumerate(edges):
        x = 1.0 if weights is None else float(weights[k])
        if u == v:
            if loops != "ignore":
                a[u, u] += x * (2 if loops == "twice" and not directed else 1)
            continue
        a[u, v] += x
        if not directed:
            a[v, u] += x
    return a


@dataclasses.dataclass
class Block:
    rows: list            # R: the hubs of the block
    cols: list            # C: the authorities of the block
    s: np.ndarray         # singular values of X = A[R, C], largest first
    u: np.ndarray         # left singular vectors (columns), len(rows) x k
    vt: np.ndarray        # right singular vectors (rows), k x len(cols)


@dataclasses.dataclass
class Spectrum:
    n: int
    cls: str              # no_edges | unique | not_unique | unresolved
    sigma1: float
    next: float           # the largest singular value of A below the leading cluster (0 if none)
    multiplicity: int     # the dimension of the leading cluster
    resolution: float     # 2 n eps sigma_1
    certificate: str      # how the class was decided, in words
    blocks: list          # every Block
    cluster: list         # (block index, singular vector index) of the leading cluster
    angle: float          # Wedin bound of the computed cluster basis (radians, as a sine)

    @property
    def gap(self) -> float:
        """The relative eigen-gap of A^T A below the leading cluster: (sigma_1^2 - next^2) / sigma_1^2
        (0 where the leading value is repeated: the gap is then measured below the whole cluster,
        and `multiplicity` says how many it holds)."""
        if self.sigma1 == 0:
            return 0.0
        if self.multiplicity > 1:
            return 0.0
        return (self.sigma1 ** 2 - self.next ** 2) / self.sigma1 ** 2

    def summary(self) -> str:
        if self.cls == "no_edges":
            return "no edges: A = 0, hubs and authorities are 0/0"
        return (f"{self.cls}: sigma_1 = {self.sigma1:.12g}, multiplicity {self.multiplicity}, next singular value "
                f"{self.next:.12g}, relative eigen-gap of A^T A {self.gap:.3g}; {self.certificate}")


def blocks_of(a: np.ndarray) -> list[Block]:
    """The blocks (R, C) of A, ordered by their smallest row, with each block's full SVD."""
    import numpy as np
    n = a.shape[0]
    parent = list(range(2 * n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    rr, cc = np.nonzero(a)
    for r, c in zip(rr.tolist(), cc.tolist()):
        x, y = find(r), find(n + c)
        if x != y:
            parent[x] = y
    groups: dict = {}
    for r, c in zip(rr.tolist(), cc.tolist()):
        g = groups.setdefault(find(r), (set(), set()))
        g[0].add(r)
        g[1].add(c)
    out = []
    for rows, cols in sorted((sorted(r), sorted(c)) for r, c in groups.values()):
        x = a[np.ix_(rows, cols)]
        u, s, vt = np.linalg.svd(x, full_matrices=False)
        if u[:, 0].sum() < 0:        # the Perron pair, nonnegative
            u[:, 0], vt[0] = -u[:, 0], -vt[0]
        out.append(Block(rows, cols, s, u, vt))
    return out


def _refine(adj, colors):
    """Colour refinement of a weighted graph given as adjacency lists [(neighbour, weight)]: a node's
    new colour is its colour with the sorted multiset of (weight, neighbour colour), relabelled to
    0, 1, ... in sorted order, until the number of colours stops growing. The labels are a function
    of the signatures only, so two graphs refined together (as one disjoint union) get comparable
    colours."""
    while True:
        sig = [(colors[v], tuple(sorted((w, colors[u]) for u, w in adj[v]))) for v in range(len(adj))]
        rank = {k: i for i, k in enumerate(sorted(set(sig)))}
        new = [rank[k] for k in sig]
        if len(rank) == len(set(colors)):
            return new
        colors = new


def _isomorphic(z: np.ndarray, y: np.ndarray) -> bool:
    """Whether y = P z Q for permutation matrices P and Q, entries equal exactly: an isomorphism of
    the weighted bipartite graphs (rows to rows, columns to columns), decided by colour refinement of
    their disjoint union with individualization and backtracking, and checked entry by entry at
    every leaf (so a True is a certificate, whatever the refinement does)."""
    import numpy as np
    r, c = z.shape
    n = r + c                           # z: rows 0..r-1, columns r..n-1; y: the same plus n
    adj = [[] for _ in range(2 * n)]
    for off, m in ((0, z), (n, y)):
        for i, j in zip(*np.nonzero(m)):
            w = float(m[i, j])
            adj[off + i].append((off + r + j, w))
            adj[off + r + j].append((off + i, w))
    base = [0] * r + [1] * c
    start = base + base

    def node(colors):
        """One step of the search: True or False when decided here, else the branches to try."""
        colors = _refine(adj, colors)
        left, right = colors[:n], colors[n:]
        if sorted(left) != sorted(right):
            return False
        if len(set(left)) == n:          # discrete: the one candidate mapping, checked exactly
            where = {col: v for v, col in enumerate(right)}
            pr = [where[left[i]] for i in range(r)]
            pc = [where[left[r + j]] - r for j in range(c)]
            return bool(np.array_equal(y[np.ix_(pr, pc)], z))
        counts = {}
        for col in left:
            counts[col] = counts.get(col, 0) + 1
        cell = min((k for k, m in counts.items() if m > 1), key=lambda k: (counts[k], k))
        v = left.index(cell)
        fresh = max(colors) + 1
        return _branches(colors, v, [i for i, col in enumerate(right) if col == cell], fresh)

    def _branches(colors, v, us, fresh):
        for u in us:                     # one trial at a time: a list of them all costs n^2 per level
            trial = list(colors)
            trial[v], trial[n + u] = fresh, fresh
            yield trial

    # depth-first over an explicit stack, in the order the recursive search took: one level per
    # individualized node, so a recursion would pass Python's limit on graphs of a few thousand nodes
    stack = [iter([start])]
    while stack:
        trial = next(stack[-1], None)
        if trial is None:
            stack.pop()
            continue
        got = node(trial)
        if got is True:
            return True
        if got is not False:
            stack.append(got)
    return False


def same_spectrum_exactly(x: np.ndarray, y: np.ndarray) -> str:
    """Why the nonnegative matrices x and y have the same singular values in exact arithmetic, or
    "": y equals x, or x transposed, after permuting rows and columns (checked as an isomorphism of
    the weighted bipartite graphs, rows to rows and columns to columns, weights equal: _isomorphic,
    NumPy alone, so the fuzz jobs that install nothing else can call it)."""
    import numpy as np
    for name, z in (("equal", x), ("transposed", x.T)):
        if z.shape != y.shape or np.count_nonzero(z) != np.count_nonzero(y):
            continue
        if sorted(z[z != 0].tolist()) != sorted(y[y != 0].tolist()):
            continue
        if _isomorphic(z, y):
            return name
    return ""


# ------------------------------------------------------------------ exact arithmetic

EXACT_DIM = 40        # the largest Gram matrix whose characteristic polynomial is formed exactly


def _charpoly(m) -> list:
    """The characteristic polynomial det(x I - M) of a square matrix of Fractions, coefficients from
    the constant term up: reduction to upper Hessenberg form by similarity, then the recurrence of
    the leading principal minors of x I - H."""
    from fractions import Fraction
    n = len(m)
    h = [[Fraction(x) for x in row] for row in m]
    for k in range(n - 2):
        piv = next((i for i in range(k + 1, n) if h[i][k] != 0), None)
        if piv is None:
            continue
        if piv != k + 1:
            h[piv], h[k + 1] = h[k + 1], h[piv]
            for row in h:
                row[piv], row[k + 1] = row[k + 1], row[piv]
        for i in range(k + 2, n):
            if h[i][k] == 0:
                continue
            f = h[i][k] / h[k + 1][k]
            for j in range(k, n):
                h[i][j] -= f * h[k + 1][j]
            for row in h:
                row[k + 1] += f * row[i]
    polys = [[Fraction(1)]]
    for k in range(n):
        nxt = [Fraction(0)] + polys[k]                      # x p_k
        for i, c in enumerate(polys[k]):
            nxt[i] -= h[k][k] * c
        t = Fraction(1)
        for i in range(k - 1, -1, -1):
            t *= h[i + 1][i]
            if t == 0:
                break
            c = t * h[i][k]
            for j, v in enumerate(polys[i]):
                nxt[j] -= c * v
        polys.append(nxt)
    return polys[n]


def _trim(p):
    while len(p) > 1 and p[-1] == 0:
        p = p[:-1]
    return p


def _divmod(a, b):
    from fractions import Fraction
    a, b = _trim(list(a)), _trim(list(b))
    q = [Fraction(0)] * max(1, len(a) - len(b) + 1)
    while len(a) >= len(b) and any(a):
        c = a[-1] / b[-1]
        d = len(a) - len(b)
        q[d] = c
        for i, v in enumerate(b):
            a[i + d] -= c * v
        a = _trim(a[:-1]) if len(a) > 1 else [Fraction(0)]
    return q, a


def _gcd(a, b):
    a, b = _trim(list(a)), _trim(list(b))
    while any(b):
        _q, r = _divmod(a, b)
        a, b = b, r
    return [c / a[-1] for c in a]


def _sign_changes_above(p, x) -> int:
    """The number of distinct real roots of p greater than x (Sturm's theorem)."""
    from fractions import Fraction
    p = _trim(list(p))
    if len(p) <= 1:
        return 0
    seq = [p, _trim([i * c for i, c in enumerate(p)][1:])]
    while len(seq[-1]) > 1 or seq[-1][0] != 0:
        _q, r = _divmod(seq[-2], seq[-1])
        if not any(r):
            break
        seq.append([-c for c in r])

    def changes(vals):
        vals = [v for v in vals if v != 0]
        return sum(1 for u, v in zip(vals, vals[1:]) if (u > 0) != (v > 0))
    at_x = [sum(c * Fraction(x) ** i for i, c in enumerate(q)) for q in seq]
    at_inf = [q[-1] for q in seq]
    return changes(at_x) - changes(at_inf)


def same_leading_value_exactly(x: np.ndarray, y: np.ndarray, between: float) -> bool | None:
    """Whether the largest singular values of the nonnegative rational matrices x and y are equal in
    exact arithmetic: the largest eigenvalue r of the Gram matrix G of x (the smaller of x x^T and
    x^T x) is simple and its only root above the rational `between`, checked by Sturm's theorem on
    the characteristic polynomial of G; r is that of y exactly when the greatest common divisor of
    the two characteristic polynomials has a root above `between`. None when a Gram matrix is larger
    than EXACT_DIM or `between` does not separate r."""
    from fractions import Fraction

    if min(x.shape) > EXACT_DIM or min(y.shape) > EXACT_DIM:
        return None
    # the Gram matrices are formed from the exact entries: a floating-point product may round
    xr = [[Fraction(float(v)) for v in row] for row in x.tolist()]
    yr = [[Fraction(float(v)) for v in row] for row in y.tolist()]

    def exact_gram(z):
        r, c = len(z), len(z[0])
        if r <= c:
            return [[sum(z[i][k] * z[j][k] for k in range(c)) for j in range(r)] for i in range(r)]
        return [[sum(z[k][i] * z[k][j] for k in range(r)) for j in range(c)] for i in range(c)]
    px, py = _charpoly(exact_gram(xr)), _charpoly(exact_gram(yr))
    lo = Fraction(between)
    if _sign_changes_above(px, lo) != 1 or _sign_changes_above(py, lo) != 1:
        return None
    return _sign_changes_above(_gcd(px, py), lo) == 1


def classify(a: np.ndarray) -> Spectrum:
    """The Spectrum of the nonnegative matrix A (module docstring)."""
    import numpy as np
    a = np.asarray(a, dtype=float)
    n = a.shape[0]
    if (a < 0).any():
        raise ValueError("HITS uniqueness is decided for nonnegative matrices only")
    blocks = blocks_of(a)
    if not blocks:
        return Spectrum(n, "no_edges", 0.0, 0.0, 0, 0.0, "A = 0", [], [], 0.0)
    sigma1 = max(float(b.s[0]) for b in blocks)
    res = 2 * max(n, 1) * EPS * sigma1
    # Determinacy: widen the cluster while the next singular value lies within `near` of it.
    near = math.sqrt(2) * max(n, 1) * EPS * sigma1 / DETERMINED
    floor = sigma1 - res
    widened = []
    while True:
        inside = min(float(b.s[k]) for b in blocks for k in range(len(b.s)) if b.s[k] >= floor)
        outside = [float(b.s[k]) for b in blocks for k in range(len(b.s)) if b.s[k] < floor]
        if not outside or inside - max(outside) > near:
            break
        floor = max(outside)
        widened.append(floor)
    cluster = [(i, k) for i, b in enumerate(blocks) for k in range(len(b.s)) if b.s[k] >= floor]
    below = [float(b.s[k]) for i, b in enumerate(blocks) for k in range(len(b.s)) if b.s[k] < floor]
    nxt = max(below, default=0.0)
    # Wedin: each block's computed cluster basis is within sqrt(2) n eps sigma_1 / g of the exact one,
    # g the distance to the block's next singular value outside the cluster
    angle = 0.0
    for i in {i for i, _k in cluster}:
        b = blocks[i]
        inside = [float(b.s[k]) for j, k in cluster if j == i]
        rest = [float(x) for x in b.s if x < floor]
        g = min(inside) - max(rest, default=0.0)
        angle = max(angle, math.sqrt(2) * n * EPS * sigma1 / g if g > 0 else 1.0)
    angle = min(angle, 1.0)
    k = len(cluster)
    if widened:
        cert = (f"sigma_1 = {sigma1:.12g} is resolved, but {len(widened)} singular value(s) below it lie within "
                f"{near:.3g} of the cluster (the next {widened[0]:.12g}, {sigma1 - widened[0]:.3g} below), so "
                f"double precision determines the leading vector only to an angle above {DETERMINED:g}; the "
                f"cluster takes them ({k} values)")
        return Spectrum(n, "unresolved", sigma1, nxt, k, res, cert, blocks, cluster, angle)
    lead = [i for i, kk in cluster if kk == 0]
    within_block = [i for i, kk in cluster if kk > 0]
    if k == 1:
        cert = (f"one block reaches sigma_1 (of {len(blocks)}); the next singular value is {nxt:.12g}, "
                f"{(sigma1 - nxt) / res:.3g} times the resolution {res:.3g} below")
        return Spectrum(n, "unique", sigma1, nxt, 1, res, cert, blocks, cluster, angle)
    why = []
    first = blocks[lead[0]]
    x0 = a[np.ix_(first.rows, first.cols)]
    exact = not within_block
    for i in lead[1:]:
        b = blocks[i]
        xi = a[np.ix_(b.rows, b.cols)]
        how = same_spectrum_exactly(x0, xi)
        below = max([float(first.s[1]) if len(first.s) > 1 else 0.0,
                     float(b.s[1]) if len(b.s) > 1 else 0.0])
        between = (sigma1 ** 2 + below ** 2) / 2      # a rational strictly between, if the gaps allow
        same = None if how else same_leading_value_exactly(x0, xi, between)
        if how:
            why.append(f"block {i} {how} to block {lead[0]} up to permutation")
        elif same:
            why.append(f"block {i} has the leading value of block {lead[0]} in exact arithmetic "
                       "(characteristic polynomials of the Gram matrices, Sturm's theorem)")
        else:
            exact = False
            why.append(f"block {i} within the resolution of block {lead[0]}, not certified exactly "
                       f"({abs(float(b.s[0]) - sigma1):.3g} apart)")
    for i in sorted(set(within_block)):
        b = blocks[i]
        why.append(f"block {i} has {sum(1 for j, _ in cluster if j == i)} singular values within the resolution "
                   f"of sigma_1 (its leading value is simple in exact arithmetic, not in double precision)")
    cert = (f"{len(lead)} of {len(blocks)} blocks reach sigma_1 (resolution {res:.3g}): " + "; ".join(why))
    return Spectrum(n, "not_unique" if exact else "unresolved", sigma1, nxt, k, res, cert, blocks, cluster, angle)


def basis(sp: Spectrum, which: str) -> np.ndarray:
    """An orthonormal basis (n x k) of the leading singular subspace on the side `which` (hubs: left
    singular vectors, on the rows; authorities: right, on the columns)."""
    import numpy as np
    if which not in ("hubs", "authorities"):
        raise ValueError(f"unknown side {which!r}")
    q = np.zeros((sp.n, len(sp.cluster)))
    for j, (i, k) in enumerate(sp.cluster):
        b = sp.blocks[i]
        if which == "hubs":
            q[b.rows, j] = b.u[:, k]
        else:
            q[b.cols, j] = b.vt[k]
    return q


def subspace_check(sp: Spectrum, x, which: str, scale: str, rel: float, abs_: float,
                   residual: float = 0.0) -> tuple[bool, str]:
    """(True, "") when x is a valid hub or authority vector of the convention on a graph whose
    leading singular value is not unique (module docstring, Property), else (False, why). The
    tolerance (rel, abs_) is the entry's: x must lie within it, element by element, of its projection
    on the leading subspace, widened only by the computed basis's error bound.

    `residual`: for a side that stops an iteration short of the subspace (a power iteration, whose
    stopping rule bounds ||M y - mu y|| for its unit vector y; fuzz/compare.py subspace_valid), that
    bound. The part of y outside the leading eigenspace of M is then at most residual / (sigma_1^2 -
    next^2) (Davis-Kahan for the cluster against the rest of the spectrum), which widens the
    allowance by that share of ||x||."""
    import numpy as np
    if scale not in SCALES:
        raise ValueError(f"unknown scale {scale!r}")
    x = np.asarray([float(v) for v in x])
    if len(x) != sp.n:
        return False, f"length {len(x)}, the graph has {sp.n} nodes"
    if not np.isfinite(x).all():
        i = int(np.flatnonzero(~np.isfinite(x))[0])
        return False, f"index {i}: {x[i]!r} (the vector is defined: sigma_1 = {sp.sigma1:.6g})"
    q = basis(sp, which)
    y = q @ (q.T @ x)
    norm = float(np.linalg.norm(x))
    extra = (2 * sp.angle + sp.n * EPS) * norm
    if residual > 0:
        cut = sp.sigma1 ** 2 - sp.next ** 2
        extra += (residual / cut if cut > 0 else 1.0) * norm
    allow = abs_ + rel * np.maximum(np.abs(x), np.abs(y)) + extra
    off = np.abs(x - y) - allow
    if (off > 0).any():
        i = int(np.argmax(off))
        return False, (f"index {i}: {x[i]!r} lies off the leading singular subspace (its projection {y[i]!r}, "
                       f"allowed {allow[i]:.3g}); the vector is not a {which} vector")
    low = x + abs_ + rel * np.abs(x) + extra
    if (low < 0).any():
        i = int(np.argmin(low))
        return False, f"index {i}: {x[i]!r} is negative; the convention's vectors are nonnegative"
    tol_sum = float(np.sum(abs_ + rel * np.abs(x))) + extra
    if scale == "max":
        got, want_tol = float(x.max()), abs_ + rel + extra
    elif scale == "sum":
        got, want_tol = float(x.sum()), tol_sum
    else:
        got, want_tol = norm, math.sqrt(sp.n) * abs_ + rel + extra
    if abs(got - 1.0) > want_tol:
        return False, f"{scale} {got!r}, the convention scales to {scale} 1 (allowed {want_tol:.3g})"
    return True, ""


APART = "hubs and authorities of blocks apart"     # pair_check's reason where the two share no block


def pair_check(sp: Spectrum, hubs, authorities, rel: float, abs_: float, residual: float = 0.0) -> tuple[bool, str]:
    """(True, "") when a hub vector and an authority vector, each valid by subspace_check, are one
    answer: h = A a / sigma_1 (module docstring), so the hubs must be a multiple of A a. Where the
    leading singular value is repeated the two are otherwise free of each other, and hubs taken from
    one block with authorities from another would pass vector by vector: on the arcs 0 -> 1 and
    2 -> 3 the hubs (1, 0, 0, 0) go with the authorities (0, 1, 0, 0), not with (0, 0, 0, 1), whose
    hubs are (0, 0, 1, 0).

    A a is formed from the leading cluster's singular triples (a lies in their span), brought to the
    hubs' own scale by least squares, and compared element by element with twice the allowance of
    subspace_check: each of the two vectors may be off by its entry's tolerance. Where the hubs have no
    part in the hubs A a at all, the reason starts with APART: what a tool returns that takes the
    positive part of one singular vector and the negative part of the other (a manifest block's
    `pair: opposite_signs`)."""
    import numpy as np
    h = np.asarray([float(v) for v in hubs])
    a = np.asarray([float(v) for v in authorities])
    if len(h) != sp.n or len(a) != sp.n:
        return False, f"lengths {len(h)} and {len(a)}, the graph has {sp.n} nodes"
    e = np.zeros(sp.n)
    for i, k in sp.cluster:
        b = sp.blocks[i]
        e[b.rows] += float(b.s[k]) * b.u[:, k] * float(b.vt[k] @ a[b.cols])
    ee = float(e @ e)
    if not ee > 0:
        return False, "the authorities have no part in the leading singular subspace"
    share = float(h @ e)
    norm = float(np.linalg.norm(h))
    extra = (2 * sp.angle + sp.n * EPS) * norm
    if residual > 0:
        cut = sp.sigma1 ** 2 - sp.next ** 2
        extra += (residual / cut if cut > 0 else 1.0) * norm
    if share <= 2 * math.sqrt(ee) * (math.sqrt(sp.n) * abs_ + rel * norm + extra):
        return False, (f"{APART}: the authorities given have hubs A a that share nothing with "
                       "the hubs given: the two vectors are not one answer")
    e = e * (share / ee)
    allow = 2 * (abs_ + rel * np.maximum(np.abs(h), np.abs(e)) + extra)
    off = np.abs(h - e) - allow
    if (off > 0).any():
        i = int(np.argmax(off))
        return False, (f"index {i}: hub value {h[i]!r}, but the authorities given have the hubs A a with "
                       f"{e[i]!r} there (allowed {allow[i]:.3g}): the two vectors are not one answer")
    return True, ""


def wedin_angle(sigma1: float, gap: float, residual: float) -> float:
    """The sine of the angle between a computed leading singular vector and the exact one, for a
    solver stopped with residual ||A^T A v - lambda v|| <= residual, when the eigen-gap of A^T A below
    sigma_1^2 is `gap` (Davis-Kahan sin theta: residual / gap); 1 when the gap is 0."""
    if gap <= 0:
        return 1.0
    return min(1.0, residual / gap)


def spectrum_of(n: int, directed: bool, edges, params: dict, weights=None) -> Spectrum:
    """The Spectrum of the matrix a manifest entry's `params` read (loops, parallel; weighted reads `weights`)."""
    w = weights if params.get("weighted") else None
    return classify(hits_matrix(n, directed, list(edges), params.get("loops", "twice"), w, params.get("parallel", "each")))


# ------------------------------------------------------------------ fixtures and the evidence table

def read_edges_csv(path) -> tuple[list, list | None]:
    """(edges, weights) of a fixture's edges.csv (header from,to[,weight]); weights None without a
    weight column."""
    edges, weights = [], []
    with open(path) as f:
        head = f.readline().strip().split(",")
        weighted = len(head) > 2
        for line in f:
            p = line.strip().split(",")
            if len(p) < 2:
                continue
            edges.append((int(p[0]), int(p[1])))
            if weighted:
                weights.append(float(p[2]))
    return edges, (weights if weighted else None)


def contents(fixture_dir) -> str:
    """The digest of a fixture directory's meta.json and edges.csv. What is worked out from the two files is kept under it: a directory
    written again, or another one under the same name, is another network."""
    digest = hashlib.sha256()
    for name in ("meta.json", "edges.csv"):
        with open(os.path.join(fixture_dir, name), "rb") as f:
            digest.update(hashlib.sha256(f.read()).digest())
    return digest.hexdigest()


_CACHE: dict = {}


def fixture_spectrum(fixture_dir, params: dict) -> Spectrum:
    """The Spectrum of a fixture directory (edges.csv, meta.json) for an entry's params, cached by
    the contents of the directory, the rules for loops and parallel edges and whether weights are read."""
    key = (contents(fixture_dir), params.get("loops", "twice"), params.get("parallel", "each"),
           bool(params.get("weighted")))
    if key not in _CACHE:
        with open(os.path.join(fixture_dir, "meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
        edges, weights = read_edges_csv(os.path.join(fixture_dir, "edges.csv"))
        _CACHE[key] = spectrum_of(int(meta["n"]), bool(meta["directed"]), edges, params, weights)
    return _CACHE[key]


def not_unique(spec: dict, fixture_dir) -> Spectrum | None:
    """The fixture's Spectrum when manifest entry `spec` declares `uniqueness` and its leading
    singular value is not simple there (class not_unique or unresolved), else None."""
    kind = spec.get("uniqueness")
    if kind is None:
        return None
    if kind not in KINDS:
        raise ValueError(f"unknown uniqueness {kind!r}")
    sp = fixture_spectrum(fixture_dir, spec.get("params") or {})
    return sp if sp.cls in ("not_unique", "unresolved") else None


TABLE_HEADER = ("fixture", "loops", "class", "sigma_1", "multiplicity", "next", "eigen_gap", "certificate")


def table_rule(loops: str, parallel: str = "each") -> str:
    """How the table names a rule."""
    return loops if parallel == "each" else f"{loops}, parallel once"


def table_rows(fixtures_root, loops_rules=("twice", "once", "ignore")) -> list[tuple]:
    """One row per fixture of `fixtures_root` and loops rule, and on a network with parallel edges one more
    per rule with those once ("RULE, parallel once"): the evidence of harness/hits_uniqueness.tsv."""
    import json
    import os
    out = []
    for name in sorted(os.listdir(fixtures_root)):
        d = os.path.join(fixtures_root, name)
        if not os.path.exists(os.path.join(d, "meta.json")):
            continue
        with open(os.path.join(d, "meta.json")) as f:
            directed = json.load(f)["directed"]
        ends = [e if directed or e[0] <= e[1] else e[::-1] for e in read_edges_csv(os.path.join(d, "edges.csv"))[0]]
        rules = [(loops, "each") for loops in loops_rules]
        if len(set(ends)) < len(ends):
            rules += [(loops, "once") for loops in loops_rules]
        for loops, parallel in rules:
            sp = fixture_spectrum(d, {"loops": loops, "parallel": parallel})
            out.append((name, table_rule(loops, parallel), sp.cls, f"{sp.sigma1:.12g}", str(sp.multiplicity), f"{sp.next:.12g}",
                        f"{sp.gap:.6g}", sp.certificate))
    return out


def table_text(fixtures_root) -> str:
    lines = ["# HITS uniqueness of every fixture (runner/hits_spectrum.py; regenerate with",
             "# python3 -m runner.hits_spectrum table harness/fixtures > harness/hits_uniqueness.tsv).",
             "# class: unique, not_unique (sigma_1 of A repeated, certified exactly), unresolved (a tie",
             "# within 2 n eps sigma_1, not certified) or no_edges; eigen_gap: (sigma_1^2 - next^2) / sigma_1^2",
             "# of A^T A, 0 where sigma_1 is repeated; next: the largest singular value below the cluster.",
             "\t".join(TABLE_HEADER)]
    lines += ["\t".join(r) for r in table_rows(fixtures_root)]
    return "\n".join(lines) + "\n"


def _same_cell(a: str, b: str) -> bool:
    """Cells equal, or numbers within 1e-9 relative (the last digits of an SVD follow the BLAS
    kernel), word for word elsewhere: the class, the multiplicity and the certificate's words must
    match exactly."""
    if a == b:
        return True
    wa, wb = a.replace(";", " ; ").replace(",", " , ").split(), b.replace(";", " ; ").replace(",", " , ").split()
    if len(wa) != len(wb):
        return False
    for x, y in zip(wa, wb):
        if x == y:
            continue
        try:
            fx, fy = float(x.rstrip(")")), float(y.rstrip(")"))
        except ValueError:
            return False
        if not (math.isfinite(fx) and math.isfinite(fy)):          # an infinity is itself alone
            return False
        if abs(fx - fy) > 1e-9 * max(abs(fx), abs(fy), 1e-300) and not (abs(fx) < 1e-12 and abs(fy) < 1e-12):
            # ratios printed to 3 digits may round apart: allow one unit in the last printed digit
            if abs(fx - fy) > 1e-2 * max(abs(fx), abs(fy)):
                return False
    return True


def table_problems(fixtures_root, tsv) -> list[str]:
    """Why the committed table `tsv` is not the one table_text computes now, or []."""
    want = [ln.split("\t") for ln in table_text(fixtures_root).splitlines() if not ln.startswith("#")]
    try:
        with open(tsv, encoding="utf-8") as f:
            have = [ln.split("\t") for ln in f.read().splitlines() if not ln.startswith("#")]
    except FileNotFoundError:
        have = []
    fix = f"python3 -m runner.hits_spectrum table {fixtures_root} > {tsv}"
    if [r[:3] + r[4:5] for r in want] != [r[:3] + r[4:5] for r in have]:
        return [f"{tsv}: the fixtures, classes or multiplicities differ from the classifier's: {fix}"]
    out = []
    for w, h in zip(want, have):
        if len(w) != len(h) or not all(_same_cell(a, b) for a, b in zip(w, h)):
            out.append(f"{tsv}: row {w[0]} {w[1]} differs from the classifier's: {fix}")
    return out


def main(argv=None) -> int:
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) == 2 and argv[0] == "table":
        sys.stdout.write(table_text(argv[1]))
        return 0
    if len(argv) == 3 and argv[0] == "check":
        problems = table_problems(argv[1], argv[2])
        for x in problems:
            print(x)
        return 1 if problems else 0
    print("usage: python3 -m runner.hits_spectrum table FIXTURES | check FIXTURES TSV")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
