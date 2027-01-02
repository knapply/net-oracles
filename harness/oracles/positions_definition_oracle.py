#!/usr/bin/env python3
"""Golden values for brokerage and positions, computed from the definitions.

Each measure is evaluated the slow, obvious
way on a dense matrix:

- Constraint and effective size (Burt 1992) follow Burt's formulas term by
  term in exact rational arithmetic, over each node's contacts.
- Efficiency is effective size divided by the number of contacts.
- Gould-Fernandez brokerage (Gould and Fernandez 1989) enumerates every
  ordered triple (i, j, k) of distinct nodes with i -> j -> k and no
  i -> k, and classifies it by the groups of i, j, and k.
- Structural equivalence compares the stacked row and column of each pair
  of nodes over k != i, j (Burt 1976; Wasserman and Faust 1994), with exact
  sums; correlation is evaluated from exact central moments.
- CONCOR (Breiger, Boorman, and Arabie 1975) iterates numpy correlation
  matrices. The paper leaves these choices open, and the ones made here are
  part of the entry: profiles are a node's row stacked on its column with
  the two nodes' own entries left out; a correlation that does not exist
  (a constant profile) counts 0 and a node whose whole profile is constant
  is set apart; a block is split into its first node with the nodes
  correlated positively with it, against the rest.
  Where a correlation with the reference node comes within 1e-6 of zero
  after the first iteration, rounding decides the partition, so no golden
  file is written for that fixture (it is reported as skipped).
- CONCOR with missing correlations (`undefined: missing`): a correlation
  that does not exist (0/0) stays missing and is left out of the later
  correlations, and only isolates are set apart. The rule of the concorR
  package as its outputs show it (the package was run as a black box; none
  of its code was read), written here so that the two can be compared on
  every graph.

Undefined values (NaN) are written as nan (reference format 2, runner/cells.py).

    python3 oracles/positions_definition_oracle.py
"""

from __future__ import annotations

import itertools
import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402
from contacts import invested, tie_cells  # noqa: E402

ORACLE = "definition"
AREA = None
MAX_NODES = 200                 # structural equivalence and CONCOR, which compare the profiles of every pair of nodes
MAX_PAIRS_OF_TIES = 9_000_000   # brokerage beyond that many nodes: two ties of one node, 1 s
MAX_PAIRS_OF_CONTACTS = 2_000_000       # structural holes there: the same pairs in whole numbers, 2 s
NEAR_ZERO = 1e-6
STALL = 1e-12
FUNCTIONS = {"constraint", "effective_size", "efficiency", "brokerage",
             "structural_equivalence", "concor"}
SPARSE = {"constraint", "effective_size", "efficiency", "brokerage"}        # their cost goes with the ties of each node


def groups_for(rule: str, n: int) -> list[int]:
    if rule == "mod3":
        return [v % 3 for v in range(n)]
    raise ValueError(rule)


def tie_matrix(fx, weighted: bool):
    """a[i][k]: total weight (or count, or 0/1) of edges i -> k, no loops.
    Undirected edges are entered in both directions. Weights are added as the decimals they are written as: 0.1 + 0.2 - 0.3 is no
    tie and no strength, and 2.8e-17 of one in the doubles nearest them, which a share of it divides by."""
    n = fx.n
    a = [[Fraction(0)] * n for _ in range(n)]
    for e, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        if s == t:
            continue
        w = Fraction(repr(float(fx.weights[e]))) if weighted else Fraction(1)
        a[s][t] += w
        if not fx.directed:
            a[t][s] += w
    return a


def binary(a):
    return [[Fraction(1) if x != 0 else Fraction(0) for x in row] for row in a]


# ---- Structural holes --------------------------------------------------------

def holes(fx, weighted: bool, which: str) -> list:
    """Burt (1992): p_ij = z_ij / sum_k z_ik with z_ij = a_ij + a_ji, where
    parallel edges add up (weights as given, or 1 per edge)."""
    n, z = fx.n, tie_cells(fx, weighted)
    contacts = [sorted(j for j, x in row.items() if x != 0) for row in z]
    if n > MAX_NODES:
        unit.within(sum(len(c) ** 2 for c in contacts), MAX_PAIRS_OF_CONTACTS, "pairs of contacts of one node")
    total = [sum(row.values()) for row in z]
    # the largest cell of each row off the diagonal: one of the 0 cells where a node is no contact
    largest = [max([*row.values(), *([0] if len(row) < n - 1 else [])], default=0) for row in z]
    out = []
    for i in range(n):
        c = contacts[i]
        if not c:
            out.append(math.nan)  # undefined: written nan
        elif which == "constraint":
            m, d = invested(z, total, i, c)
            out.append(sum(x * x for x in m) / d ** 2)          # of whole numbers: rounded once
        else:
            if len(c) > 1 and not all(largest[j] for j in c):       # only where every other tie of the contact is below 0
                raise unit.Declined("a negative weight: the largest tie value of a contact is 0, and nothing is a share of it")
            es, others = Fraction(len(c)), set(c)
            for j in c if total[i] else []:         # 1 less the sum over the other contacts q of p_iq z_jq / largest_j
                shared = [z[i][q] * x for q, x in z[j].items() if q in others]
                if shared:
                    es -= Fraction(sum(shared), total[i] * largest[j])
            out.append(float(es) if which == "effective_size" else float(es / len(c)))
    return out


# ---- Brokerage ---------------------------------------------------------------

def brokerage(fx, rule: str) -> list:
    n = fx.n
    arc = set()
    for s, t in zip(fx.src, fx.tgt):
        if s != t:
            arc.add((s, t))
            if not fx.directed:
                arc.add((t, s))
    grp = groups_for(rule, n)
    counts = [[0] * 5 for _ in range(n)]
    into, outof = [[] for _ in range(n)], [[] for _ in range(n)]
    for i, j in arc:
        into[j].append(i)
        outof[i].append(j)
    if n > MAX_NODES:
        unit.within(sum(len(x) * len(y) for x, y in zip(into, outof)), MAX_PAIRS_OF_TIES, "pairs of ties at one node")
    for j in range(n):          # every broker j between every i -> j and j -> k that no arc i -> k closes
        for i in into[j]:
            for k in outof[j]:
                if i == k or (i, k) in arc:
                    continue
                gi, gj, gk = grp[i], grp[j], grp[k]
                if gi == gj == gk:
                    role = 0  # coordinator: A A A
                elif gi == gk:
                    role = 1  # itinerant: A B A
                elif gi == gj:
                    role = 2  # representative: A A B
                elif gj == gk:
                    role = 3  # gatekeeper: A B B
                else:
                    role = 4  # liaison: A B C
                counts[j][role] += 1
    return [tuple(c + [sum(c)]) for c in counts]


# ---- Structural equivalence --------------------------------------------------

def profile_pairs(a, i, j):
    n = len(a)
    ks = [k for k in range(n) if k != i and k != j]
    x = [v for k in ks for v in (a[i][k], a[k][i])]
    y = [v for k in ks for v in (a[j][k], a[k][j])]
    return x, y


def exact_correlation(x, y, constant=math.nan) -> float:
    """Pearson's correlation of two profiles; `constant` where one of them does not vary (0/0)."""
    m = len(x)
    if m < 2:
        return constant
    # the moments about the means, exactly: sum (x - mx)(y - my) = (m sum xy - sum x sum y) / m
    sx, sy = sum(x), sum(y)
    sxy = Fraction(m * sum(u * v for u, v in zip(x, y)) - sx * sy, m)
    sxx = Fraction(m * sum(u * u for u in x) - sx * sx, m)
    syy = Fraction(m * sum(v * v for v in y) - sy * sy, m)
    if sxx == 0 or syy == 0:
        return constant
    # sxy / sqrt(sxx * syy), with a single rounding of the square root.
    return float(sxy) / math.sqrt(float(sxx * syy)) if sxy else 0.0


def structural_equivalence(fx, method: str, weighted: bool, constant: float = math.nan) -> list:
    """`constant`: what the correlation of a profile that does not vary is given as. It is 0/0, so nan;
    0 is sna's rule, an entry of its own (structural_equivalence_correlation_as_sna)."""
    a = tie_matrix(fx, weighted)
    if not weighted:
        a = [[int(x != 0) for x in row] for row in a]
    n = fx.n
    rows = []
    for i in range(n):
        row = []
        for j in range(n):
            if i == j:
                if method != "correlation":
                    row.append(0.0)
                    continue
                # the profile against itself: the cells left out are those of i alone
                ks = [k for k in range(n) if k != i]
                x = [v for k in ks for v in (a[i][k], a[k][i])]
                row.append(1.0 if len(x) >= 2 and len(set(x)) > 1 else constant)
                continue
            x, y = profile_pairs(a, i, j)
            if method == "euclidean":
                row.append(math.sqrt(sum((u - v) ** 2 for u, v in zip(x, y))))
            elif method == "hamming":
                row.append(float(sum(abs(u - v) for u, v in zip(x, y))))
            else:
                row.append(exact_correlation(x, y, constant))
        rows.append(tuple(row))
    return rows


# ---- CONCOR ------------------------------------------------------------------

RENAMINGS = 24          # of the nodes under which a CONCOR partition has to be the same: every one of 4 nodes


def renamings(n: int) -> list[list[int]]:
    """All orders of up to 4 nodes; beyond, RENAMINGS orders, as many nodes as there are in the first place by turns and
    the others drawn (seeded)."""
    if n <= 4:
        return [list(q) for q in itertools.permutations(range(n))]
    rng = np.random.default_rng(12345)
    out = [list(range(n - 1, -1, -1))]
    for k in range(1, RENAMINGS):
        q = [int(v) for v in rng.permutation(n)]
        q.remove(k * n // RENAMINGS)
        out.append([k * n // RENAMINGS, *q])
    return out


def standing(blocks, n: int) -> list | None:
    """The partition `blocks(order, rng)` finds on the n nodes named in that order, or None where it finds none, where relative perturbations of
    1e-12 in the iterates (four seeded runs, rng) change it, or where another order of the nodes does: what CONCOR's rule
    says of a network cannot hang on the names of the nodes. Rounding differs from one order to another, and the iteration amplifies it:
    on 192 of the 4,096 directed networks of 4 nodes the rule with missing correlations gave two partitions or more under
    the 24 orders, the one with 0 in their place on 16, and the four runs saw none of it."""
    named = list(range(n))
    base = blocks(named, None)
    if base is None:
        return None
    rng = np.random.default_rng(12345)
    if any(blocks(named, rng) != base for _ in range(4)):
        return None
    parts = lambda label: {frozenset(v for v, x in enumerate(label) if x == k) for k in set(label)}          # noqa: E731
    want = parts(base)
    for q in renamings(n):
        got = blocks(q, None)
        if got is None:
            return None
        back = [0.0] * n
        for place, v in enumerate(q):
            back[v] = got[place]
        if parts(back) != want:
            return None
    return base


def concor(fx, depth: int, weighted: bool, tol: float, max_iter: int) -> list | None:
    """CONCOR blocks, or None when the partition is numerically fragile: a node's correlation with the reference node passes
    near zero (NEAR_ZERO), or the partition does not stand (`standing`). CONCOR's iteration amplifies small
    differences, so such a partition is decided by rounding, here and in any other implementation."""
    a = tie_matrix(fx, weighted)
    start = _first_correlations(a if weighted else binary(a))
    return standing(lambda q, rng: _concor(start, q, depth, tol, max_iter, rng), fx.n)


def varies(x):
    """Whether the values of x, or of each of its columns, are more than one number: their spread is above the rounding of sums and of
    correlations, and above the perturbations of `standing`. The standard deviation of three times 0.1 is not 0 in doubles."""
    return np.ptp(x, axis=0) > 1e-11 * np.abs(x).max(axis=0, initial=0.0)


def _first_correlations(a) -> tuple:
    """(the correlations of the profiles, 0 where one does not exist; {node: value} of the constant profiles)."""
    n = len(a)
    A = np.array([[float(x) for x in row] for row in a]) if n else np.zeros((0, 0))
    # Profiles with the diagonal missing: row then column of each node.
    np.fill_diagonal(A, np.nan) if n else None
    P = np.vstack([A, A.T])  # column v is node v's profile
    flat = {}
    for v in range(n):
        vals = P[:, v][~np.isnan(P[:, v])]
        if vals.size == 0 or np.all(vals == vals[0]):
            flat[v] = float(vals[0]) if vals.size else 0.0
    C = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            mask = ~np.isnan(P[:, i]) & ~np.isnan(P[:, j])
            x, y = P[mask, i], P[mask, j]
            if x.size >= 2 and varies(x) and varies(y):
                C[i, j] = np.corrcoef(x, y)[0, 1]
    return C, flat


def _concor(start, q: list[int], depth: int, tol: float, max_iter: int, rng) -> list | None:
    """The blocks of the nodes in the order q (the k-th of the result is that of node q[k])."""
    C, flat = start
    n, C = len(q), C[np.ix_(q, q)]
    constant = {}
    active = []
    for k, v in enumerate(q):
        if v in flat:
            constant.setdefault(flat[v], []).append(k)
        else:
            active.append(k)
    fragile = False

    def converge(M):
        nonlocal fragile
        for _ in range(max_iter):
            if np.all(np.abs(M) >= 1 - tol):
                break
            with np.errstate(invalid="ignore", divide="ignore"):
                N = np.nan_to_num(np.corrcoef(M, rowvar=False), nan=0.0)
            same = ~varies(M)               # no correlation with a column of one number: rounding would make one up
            N[same, :] = N[:, same] = 0.0
            if rng is not None:
                N = N * (1 + rng.uniform(-1e-12, 1e-12, N.shape))
            step = np.abs(N - M).max()
            M = N
            fragile |= bool(np.any(np.abs(M[0]) < NEAR_ZERO))
            if step <= STALL:
                break  # a fixed point that is not +1 or -1
        return M

    blocks = [active]
    for _ in range(depth):
        nxt = []
        for b in blocks:
            if len(b) < 2:
                if b:
                    nxt.append(b)
                continue
            M = converge(C[np.ix_(b, b)])
            first = [v for c, v in enumerate(b) if M[0, c] > 0]
            second = [v for c, v in enumerate(b) if not M[0, c] > 0]
            nxt += [part for part in (first, second) if part]
        blocks = nxt
    if fragile:
        return None
    blocks += [constant[k] for k in constant]
    member = [0] * n
    for label, b in enumerate(blocks, start=1):
        for v in b:
            member[v] = label
    return [float(m) for m in member]


# ---- CONCOR with correlations that do not exist kept missing -------------------------------
# cutoff and rounds: the documented defaults of concorR::concor (cutoff = .9999999, max_iter = 50).
MISSING_CUTOFF = 0.9999999
MISSING_ROUNDS = 50


def pairwise_correlations(X):
    """Correlations of the columns of X over the rows where both columns have a value
    (pairwise complete); nan where fewer than two such rows remain or either column is
    constant on them (the correlation is 0/0)."""
    ok = ~np.isnan(X)
    Z = np.where(ok, X, 0.0)
    o = ok.astype(float)
    cnt = o.T @ o
    sx = Z.T @ o          # sx[i, j]: sum of column i over the rows shared with column j
    sy = sx.T
    sxx = (Z * Z).T @ o
    syy = sxx.T
    with np.errstate(all="ignore"):
        cov = Z.T @ Z - sx * sy / cnt
        vx = sxx - sx * sx / cnt
        vy = syy - sy * sy / cnt
        C = cov / np.sqrt(vx * vy)
    constant = (vx <= 1e-12 * sxx) | (vy <= 1e-12 * syy)
    C[(cnt < 2) | constant] = np.nan
    return np.clip(C, -1.0, 1.0)


def concor_missing(fx, depth: int) -> list | None:
    """CONCOR blocks under the missing-correlation rule, or None where the rule gives no
    partition (see _concor_missing) or the partition does not stand (`standing`)."""
    a = binary(tie_matrix(fx, False))
    return standing(lambda q, rng: _concor_missing([[a[u][v] for v in q] for u in q], depth, rng), fx.n)


def _concor_missing(a, depth: int, rng) -> list | None:
    """Isolates form a block of their own and are left out of the network. A block of the others is split by the columns
    of the stacked matrix [A; A'] (diagonal missing) that belong to its nodes: their pairwise
    complete correlations, correlated again (pairwise complete) until every entry that
    exists is within MISSING_CUTOFF of +1 or -1, at most MISSING_ROUNDS times; the block's
    first node and the nodes correlated positively with it against the rest. A block whose
    correlations are all missing is not split. None (no partition) when the iteration does
    not reach the cutoff, when a node's correlation with the block's first node is missing
    while others exist, when one comes within NEAR_ZERO of zero on the way, or when the
    limit's signs do not part the block in two (positive within each part, negative between
    them): the split would hang on which node is called the first."""
    n = len(a)
    A = np.array([[float(x) for x in row] for row in a]).reshape(n, n)
    isolates = [v for v in range(n) if not A[v].any() and not A[:, v].any()]
    others = [v for v in range(n) if v not in set(isolates)]
    if n:
        np.fill_diagonal(A, np.nan)
    P = np.vstack([A[others], A.T[others]])

    def split(b):
        M = pairwise_correlations(P[:, b])
        if np.all(np.isnan(M)):
            return [b]
        for _ in range(MISSING_ROUNDS):
            if np.nanmin(np.abs(M)) >= MISSING_CUTOFF:
                break
            M = pairwise_correlations(M)
            if rng is not None:
                M = M * (1 + rng.uniform(-1e-12, 1e-12, M.shape))
            if np.all(np.isnan(M)) or np.nanmin(np.abs(M[0])) < NEAR_ZERO:
                return None
        if np.any(np.isnan(M[0])) or np.nanmin(np.abs(M)) < MISSING_CUTOFF:
            return None
        side = np.sign(M[0])
        if np.nanmin(M * side[:, None] * side[None, :]) < 0:
            return None
        first = [v for c, v in enumerate(b) if M[0, c] > 0]
        second = [v for c, v in enumerate(b) if not M[0, c] > 0]
        return [part for part in (first, second) if part]

    blocks = [others] if others else []
    for _ in range(depth):
        nxt = []
        for b in blocks:
            if len(b) < 2:
                nxt.append(b)
                continue
            parts = split(b)
            if parts is None:
                return None
            nxt += parts
        blocks = nxt
    if isolates:
        blocks.append(isolates)
    member = [0] * n
    for label, b in enumerate(blocks, start=1):
        for v in b:
            member[v] = label
    return [float(m) for m in member]


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, spec, fx):
    e = spec["params"]
    fn = e.get("kind") if e["fn"] == "oracle_only" else e["fn"]
    if fn not in FUNCTIONS:
        return None
    if fn not in SPARSE:
        unit.within(fx.n, MAX_NODES)
    if fn in ("constraint", "effective_size", "efficiency"):
        values = holes(fx, e["weighted"], fn)
    elif fn == "brokerage":
        values = brokerage(fx, e["groups"])
    elif fn == "structural_equivalence":
        values = structural_equivalence(fx, e["method"], e.get("weighted", False),
                                        0.0 if e.get("undefined") == "zero" else math.nan)
    elif e.get("undefined") == "missing":
        values = concor_missing(fx, e["depth"])
        if values is None:
            raise unit.Declined("no partition: a missing correlation, or one that rounding decides")
    else:
        values = concor(fx, e["depth"], e.get("weighted", False),
                        e.get("tolerance", 1e-7), e.get("max_iter", 100))
        if values is None:
            raise unit.Declined("a correlation near 0, or rounding alone, decides the blocks of CONCOR")
    return values


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
