#!/usr/bin/env python3
"""Golden values for cohesive subsets, community partitions, and
topography, computed from the definitions.

How each is computed:

- n-cliques and n-clans (Luce 1950; Alba 1973; Mokken 1979): every set of
  nodes whose pairwise distances (breadth-first search in the whole
  network) are at most n is grown in increasing node order, and kept when
  no node outside is within n of every member; n-clans additionally need
  every pair within n inside the set.
- k-plexes (Seidman and Foster 1978): every k-plex is grown in increasing
  node order and kept when maximal and large enough.
- Edge connectivity: Menger's theorem, counting edge-disjoint paths with
  depth-first augmenting paths for every pair separately; lambda sets
  (Borgatti, Everett, and Shirey 1990) from those values.
- Factions: exhaustive search over every partition into exactly k
  non-empty groups (small networks only), with errors and the correlation
  counted directly.
- Girvan-Newman: edge betweenness from its definition,
  sum over pairs s, t of sigma_st(e) / sigma_st, with sigma counted from
  distance tables, removing the largest (ties within a relative 1e-9 go to
  the lexicographically first edge: the method's authors pick one of the
  tied edges at random, so the result is not unique there and this rule,
  the script's own, is one possible draw; agreement/lineage.toml, restated) and
  keeping the component partition of highest exact modularity.
- Louvain modularity: the Louvain method as Blondel et al. (2008) state it
  (random node order from Python's random.Random(1), exact gains, aggregation
  until a level moves nothing), and the exact modularity of its partition:
  layer (a) of the randomized lane on this oracle's own partition.
- Leading eigenvector (Newman 2006): numpy's symmetric eigensolver on each
  generalized modularity matrix, split by the sign of its leading vector. When
  an eigenvalue used for a decision is degenerate, or a component of the
  eigenvector is too close to zero for its sign to be meaningful, the
  partition is not unique and no golden file is written.
- Greedy modularity (Clauset, Newman, and Moore 2004): every connected pair
  of groups is scored in exact rational arithmetic at every step; ties go to
  the first pair, a rule of the script's own (the paper leaves them open;
  agreement/lineage.toml, restated).
- Core-periphery (Borgatti and Everett 1999): exhaustive search over every
  core (small networks only) for the discrete model; for the continuous
  model, scipy's BFGS from many random starts maximizing the correlation
  with c_i c_j over c = t^2 (each end point scored again without
  cancellation where c is nearly constant), together with the limit of a
  constant c (the multiple correlation of a_ij with the node indicators by
  least squares), which is the supremum where the correlation grows
  towards a constant c and is never attained; and scipy's bounded L-BFGS-B from many starts
  minimizing the MINRES residual sum_{i != j} (a_ij - c_i c_j)^2 over
  c >= 0.
- Compactness (Borgatti 2006): all-pairs distances by Floyd-Warshall in
  exact arithmetic (exact_lengths.py), and the reciprocals added up exactly
  and rounded once (reciprocal_sum).
- Small-world inputs: transitivity by counting triangles and connected
  triples directly, mean local clustering from the same counts, and mean
  distance over connected pairs.

Results that are undefined are written as nan.

    python3 oracles/groups_definition_oracle.py
"""

from __future__ import annotations

import itertools
import math
import sys
from collections import deque
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.optimize import minimize, nnls

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
import exact_lengths  # noqa: E402
import unit  # noqa: E402
from eigen_check import rises, sharp_leading  # noqa: E402

ORACLE = "definition"
AREA = None
MEASURES = {"n_cliques", "n_clans", "k_plexes", "lambda_connectivity", "lambda_sets",
            "factions_errors", "factions_correlation", "girvan_newman", "leading_eigen",
            "fast_greedy", "core_periphery", "core_periphery_continuous", "compactness",
            "small_world_observed", "louvain_modularity"}
# Enumerations stop beyond this many steps; the entry then has no value.
MAX_SETS = 30_000_000           # k_plexes: ties looked at while sets are grown, about ten seconds
MAX_MUTUAL_STEPS = 10_000_000   # maximal_mutual: nodes tried as the chosen one, about ten seconds
# Exhaustive searches are limited to this many partitions or cores.
MAX_PARTITIONS = 200_000
# Girvan-Newman from the definition costs about m^2 n^2 steps.
GN_MAX_WORK = 30_000_000


class TooMany(Exception):
    pass


def simple_adjacency(fx) -> list[set[int]]:
    adj = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    return adj


def bfs(adj, s, allowed=None):
    dist = {s: 0}
    q = deque([s])
    while q:
        v = q.popleft()
        for w in adj[v]:
            if w not in dist and (allowed is None or w in allowed):
                dist[w] = dist[v] + 1
                q.append(w)
    return dist


# ---- n-cliques, n-clans, k-plexes ------------------------------------------

def maximal_mutual(n, near, min_size):
    """The maximal sets of nodes near each other in pairs, sorted: the
    recursion of Bron and Kerbosch (1973), which grows a set only from the nodes that are not near a
    chosen one, and so visits few sets that are not maximal. (S: the set; free: nodes near all of S
    that may join; done: those already tried.)"""
    nbrs = [{u for u in range(n) if u != v and near(u, v)} for v in range(n)]
    out = []
    steps = 0

    def grow(s, free, done):
        nonlocal steps
        if not free and not done:
            if len(s) >= min_size:
                out.append(tuple(sorted(s)))
            return
        pivot, best = None, -1
        for u in sorted(free) + sorted(done):
            steps += 1
            if (common := len(free & nbrs[u])) > best:
                pivot, best = u, common
            if best >= len(free) - (pivot in free):       # near all the others: no better one
                break
        if steps > MAX_MUTUAL_STEPS:
            raise TooMany
        for v in sorted(free - nbrs[pivot]):
            grow(s + [v], free & nbrs[v], done & nbrs[v])
            free = free - {v}
            done = done | {v}

    if n:                   # without a node there is no set but the empty one, which is none
        grow([], set(range(n)), set())
    return sorted(out)


def n_cliques(fx, order, min_size, clans):
    adj = simple_adjacency(fx)
    dist = [bfs(adj, v) for v in range(fx.n)]

    def near(a, b):
        return dist[a].get(b, order + 1) <= order

    found = maximal_mutual(fx.n, near, min_size)
    if clans:
        def clan(s):
            members = set(s)
            return all(len([u for u, d in bfs(adj, v, members).items() if d <= order]) == len(s)
                       for v in s)
        found = [s for s in found if clan(s)]
    return found


def k_plexes(fx, k, min_size):
    """The maximal sets in which every node lacks a tie to at most k - 1 of the others, sorted. Every k-plex is grown in
    increasing order. A part of a k-plex is one too, so a node that may not join a set may join none that holds it: `may`
    keeps the nodes outside s that may, and s is maximal when it is empty."""
    adj = simple_adjacency(fx)
    out = []
    steps = 0

    def grow(s, may):
        nonlocal steps
        steps += len(may) * (len(s) + 1) + len(s) ** 2 + 1
        if steps > MAX_SETS:
            raise TooMany
        if len(s) >= min_size and not may:
            out.append(tuple(s))
        for v in may:
            if s and v < s[-1]:
                continue
            t = s + [v]
            lacks = {u: sum(1 for w in t if w != u and w not in adj[u]) for u in t}
            full = [u for u in t if lacks[u] == k - 1]          # who joins must be tied to these
            free = [w for w in sorted(set.intersection(*(adj[u] for u in full))) if w in may] if full else may
            grow(t, {w: None for w in free if w != v and sum(1 for u in t if u not in adj[w]) <= k - 1})

    if fx.n:
        grow([], dict.fromkeys(range(fx.n)))
    return out


# ---- Edge connectivity -----------------------------------------------------

def edge_disjoint_paths(adj, s, t):
    """Largest number of edge-disjoint s-t paths, by augmenting paths on the
    network with unit capacity in each direction of every edge, and the nodes
    that a further path from s could still reach: a smallest cut leaves them."""
    cap = {}
    for v in range(len(adj)):
        for w in adj[v]:
            cap[(v, w)] = 1
    flow = 0
    while True:
        parent = {s: None}
        stack = [s]
        while stack and t not in parent:
            v = stack.pop()
            for w in adj[v]:
                if w not in parent and cap[(v, w)] > 0:
                    parent[w] = v
                    stack.append(w)
        if t not in parent:
            return flow, set(parent)
        w = t
        while parent[w] is not None:
            v = parent[w]
            cap[(v, w)] -= 1
            cap[(w, v)] += 1
            w = v
        flow += 1


def connectivity(fx):
    """The edge connectivity of every pair. n - 1 of them, each with a smallest cut, give all the
    others (a Gomory-Hu tree, made without shrinking the network): in the tree they make,
    that of a pair is the least on the path between the two."""
    adj = simple_adjacency(fx)
    m = [[0] * fx.n for _ in range(fx.n)]
    up = [0] * fx.n
    for a in range(1, fx.n):
        paths, side = edge_disjoint_paths(adj, a, up[a])
        for b in range(a + 1, fx.n):
            if b in side and up[b] == up[a]:
                up[b] = a
        for b in range(a):                              # the path from a leads over up[a], an earlier node
            m[a][b] = m[b][a] = paths if b == up[a] else min(paths, m[up[a]][b])
    return m


def lambda_sets(m, n):
    top = max((max(r) for r in m), default=0)
    out, tried = set(), set()
    for k in range(1, top + 1):
        for v in range(n):
            cls = tuple(u for u in range(n) if u == v or m[v][u] >= k)
            if len(cls) < 2 or cls in tried:
                continue
            tried.add(cls)
            # Check the class is a lambda set directly.
            among = set(cls)
            inside = min(m[a][b] for a in cls for b in cls if a < b)
            outside = max((m[a][c] for a in cls for c in range(n) if c not in among), default=-1)
            if inside > outside:
                out.add(cls)
    return sorted(out)


# ---- Factions --------------------------------------------------------------

def tie_matrix(fx):
    a = [[0] * fx.n for _ in range(fx.n)]
    for s, t in zip(fx.src, fx.tgt):
        if s != t:
            a[s][t] = 1
            if not fx.directed:
                a[t][s] = 1
    return a


def pairs_of(fx):
    return [(i, j) for i in range(fx.n) for j in range(fx.n)
            if i != j and (fx.directed or i < j)]


def partitions(n, k):
    """Every partition of 0..n-1 into exactly k non-empty unlabelled groups,
    as label lists with labels in order of first appearance."""
    def rec(i, labels, used):
        if i == n:
            if used == k:
                yield list(labels)
            return
        if k - used > n - i:
            return
        for c in range(min(used + 1, k)):
            labels.append(c)
            yield from rec(i + 1, labels, max(used, c + 1))
            labels.pop()
    yield from rec(0, [], 0)


def correlation(x, y):
    n = len(x)
    mx, my = Fraction(sum(x), n), Fraction(sum(y), n)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sxx == 0 or syy == 0:
        return unit.nothing("ties between all or none of the pairs: no correlation")
    return float(sxy) / (float(sxx) * float(syy)) ** 0.5


def stirling2(n, k):
    row = [1] + [0] * k
    for i in range(1, n + 1):
        row = [0] + [row[j - 1] + j * row[j] for j in range(1, k + 1)]
    return row[k]


def factions_best(fx, k, fit):
    if k > fx.n or stirling2(fx.n, k) > MAX_PARTITIONS:
        return unit.nothing(f"fewer nodes than groups, or more than {MAX_PARTITIONS} partitions")
    a = tie_matrix(fx)
    pairs = pairs_of(fx)
    x = [a[i][j] for i, j in pairs]
    best = None
    for labels in partitions(fx.n, k):
        y = [int(labels[i] == labels[j]) for i, j in pairs]
        if fit == "errors":
            v = -sum(1 for p, q in zip(x, y) if p != q)
        else:
            v = correlation(x, y)
            if v is None:
                continue
        if best is None or v > best:
            best = v
    if best is None:
        return math.nan
    return -best if fit == "errors" else best


# ---- Modularity and partitions ---------------------------------------------

def modularity_matrix(fx, weighted, simple):
    """Symmetric weighted adjacency with the modularity conventions (a loop
    of weight w adds 2w to the diagonal); `simple` collapses parallel edges
    and drops loops first."""
    n = fx.n
    a = [[Fraction(0)] * n for _ in range(n)]
    seen = set()
    for i, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        if simple:
            key = (min(s, t), max(s, t))
            if s == t or key in seen:
                continue
            seen.add(key)
        w = Fraction(repr(float(fx.weights[i]))) if weighted else Fraction(1)       # as written: 0.3 - 0.1 - 0.2 is no tie
        if s == t:
            a[s][s] += 2 * w
        else:
            a[s][t] += w
            a[t][s] += w
    return a


def modularity(a, labels, gamma=Fraction(1)):
    n = len(a)
    k = [sum(r) for r in a]
    two_m = sum(k)
    if two_m == 0:
        return unit.nothing("no weight between nodes: the modularity divides by it")
    q = Fraction(0)
    for i in range(n):
        for j in range(n):
            if labels[i] == labels[j]:
                q += a[i][j] - gamma * k[i] * k[j] / two_m
    return q / two_m


def louvain_partition(a, gamma, rng):
    """The Louvain method as Blondel, Guillaume, Lambiotte and Lefebvre (2008) state it, in exact
    arithmetic on the modularity matrix's adjacency `a` (a loop counted 2w on the diagonal): phase
    one visits the nodes in a random order (`rng`, drawn afresh each sweep) and moves each to the
    neighbouring group of largest positive gain a_iC - gamma k_i K_C / 2m over staying (ties: the
    first such group in node order), sweeping until no node moves; phase two makes each group a
    node (the summed adjacency) and repeats; the method ends when a level moves nothing."""
    n = len(a)
    labels = list(range(n))
    while True:
        m = len(a)
        k = [sum(r) for r in a]
        two_m = sum(k)
        comm = list(range(m))
        tot = list(k)
        moved_any = False
        moved = True
        while moved:
            moved = False
            order = list(range(m))
            rng.shuffle(order)
            for i in order:
                ci = comm[i]
                tot[ci] -= k[i]
                link = {}
                for j in range(m):
                    if j != i and a[i][j]:
                        link[comm[j]] = link.get(comm[j], 0) + a[i][j]
                best, best_gain = ci, link.get(ci, 0) - gamma * k[i] * tot[ci] / two_m
                for c in sorted(link):
                    g = link[c] - gamma * k[i] * tot[c] / two_m
                    if g > best_gain:
                        best, best_gain = c, g
                tot[best] += k[i]
                if best != ci:
                    comm[i] = best
                    moved = moved_any = True
        if not moved_any:
            return labels
        ids = {c: x for x, c in enumerate(sorted(set(comm)))}
        labels = [ids[comm[c]] for c in labels]
        size = len(ids)
        b = [[Fraction(0)] * size for _ in range(size)]
        for i in range(m):
            for j in range(m):
                if a[i][j]:
                    b[ids[comm[i]]][ids[comm[j]]] += a[i][j]
        a = b


def louvain_modularity(fx, e):
    """The exact modularity, at the entry's resolution, of the definition's own Louvain partition
    (louvain_partition with random.Random(1)) of the fixture's network (loops and parallel edges
    kept, a loop adding 2w to its node's degree): layer (a) of the randomized lane on this
    oracle's own partition. A draw of the method's random outcome: it is a reference only where
    every outcome has one modularity, and the manifest declares the other fixtures. NaN without
    edges (0 / 0)."""
    import random
    weighted = bool(e.get("weighted", False))
    a = modularity_matrix(fx, weighted, False)
    if not any(any(r) for r in a):
        return [math.nan]
    gamma = Fraction(e.get("resolution", 1.0))
    labels = louvain_partition(a, gamma, random.Random(1))
    return [float(modularity(a, labels, gamma))]


def component_labels(n, edges):
    adj = [set() for _ in range(n)]
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
    label = [-1] * n
    c = 0
    for v in range(n):
        if label[v] < 0:
            for u in bfs(adj, v):
                label[u] = c
            c += 1
    return label


def first(ties):
    """The tie rule of this script: the first of the equally good edges (pairs of groups) in
    lexicographic order. Girvan and Newman (cond-mat/0210146) choose at random among edges of equal
    betweenness, so the first is one possible draw; Clauset, Newman and Moore (2004) leave the choice
    open. Where another choice changes the value the manifest declares the row not uniquely
    defined (scripts/tests/test_tie_choices.py tries others)."""
    return ties[0]


def girvan_newman(fx, output, pick=first):
    a = modularity_matrix(fx, False, True)
    n = fx.n
    edges = sorted({(min(s, t), max(s, t)) for s, t in zip(fx.src, fx.tgt) if s != t})
    if len(edges) ** 2 * n * n > GN_MAX_WORK:
        return None
    labels = component_labels(n, edges)
    best_q, best = modularity(a, labels), labels
    remaining = list(edges)
    while remaining:
        adj = [set() for _ in range(n)]
        for u, v in remaining:
            adj[u].add(v)
            adj[v].add(u)
        dist = [bfs(adj, s) for s in range(n)]
        sigma = [[0] * n for _ in range(n)]
        for s in range(n):
            order = sorted(dist[s], key=dist[s].get)
            sigma[s][s] = 1
            for v in order:
                for w in adj[v]:
                    if dist[s].get(w) == dist[s][v] + 1:
                        sigma[s][w] += sigma[s][v]
        eb = []
        for u, v in remaining:
            total = 0.0
            for s in range(n):
                for t in range(n):
                    if s == t or t not in dist[s]:
                        continue
                    d = dist[s][t]
                    through = 0
                    for x, y in ((u, v), (v, u)):
                        if x in dist[s] and y in dist[t] and dist[s][x] + 1 + dist[t][y] == d:
                            through += sigma[s][x] * sigma[y][t]
                    total += through / sigma[s][t]
            eb.append(total / 2)
        top = max(eb)
        remaining.pop(pick([i for i, x in enumerate(eb) if x >= top - 1e-9 * abs(top)]))
        labels = component_labels(n, remaining)
        q = modularity(a, labels)
        if q is not None and (best_q is None or q > best_q):
            best_q, best = q, labels
    if output == "membership":
        return best
    return [math.nan if best_q is None else float(best_q)]


class Degenerate(Exception):
    pass


def group_matrix(exact, g):
    """B(g) in fractions: A - k k' / 2m of the group g, its own row sums taken from the diagonal."""
    k = [sum(row) for row in exact]
    two_m = sum(k)
    b = [[exact[i][j] - k[i] * k[j] / two_m for j in g] for i in g]
    for i, row in enumerate(b):
        row[i] -= sum(row)
    return b


def leading_eigen(fx, weighted, output, smallest=2):
    """Newman (2006). `smallest`: a group of fewer nodes is not divided (2: every group is tried; the
    readings give 3, igraph's)."""
    exact = modularity_matrix(fx, weighted, False)
    a = np.array([[float(x) for x in row] for row in exact])
    n = fx.n
    k = a.sum(axis=1)
    two_m = k.sum()
    # whether there is weight at all is asked of the exact sum: ties of 0.1, 0.2, 0.3, -0.1, -0.2 and -0.3 add up to 0
    # and, in doubles, to 1.1e-16 or to 0 by their order
    if not sum(x for row in exact for x in row):
        labels = list(range(n))
    else:
        labels = [0] * n
        nxt = 1
        queue = deque([list(range(n))])
        while queue:
            g = queue.popleft()
            if len(g) < smallest:
                continue
            b, by_chance = a[np.ix_(g, g)], np.outer(k[g], k[g]) / two_m
            terms = (np.abs(b) + np.abs(by_chance)).sum() / len(g)
            b = b - by_chance
            b -= np.diag(b.sum(axis=1))
            scale = np.abs(b).sum() / len(g)
            vals, vecs = np.linalg.eigh(b)
            lam = vals[-1]
            gap = vals[-1] - vals[-2]
            # B(g) always has the eigenvalue 0 (its rows sum to 0), which the solver returns as roundoff of about
            # 1e-15 * scale. Whether another lies above 0 is decided on the exact matrix: with strengths far
            # apart one can, too small for the solver to tell its vector. Where B(g) itself cancels to nothing (ties in
            # proportion to the strengths) its rounding, of the size of its terms, is all that `scale` would measure.
            if lam <= max(1e-10 * scale, 1e-13 * terms):
                if rises(group_matrix(exact, g), vals, vecs):
                    raise Degenerate
                continue
            # The solver's vector is off by about the rounding of the terms over the gap: 1e-7 at the most here.
            if gap < max(1e-7 * scale, 1e-9 * terms):
                raise Degenerate
            u = vecs[:, -1]
            top = np.abs(u).max()
            if np.abs(u).min() < 1e-7 * top:
                # How far a component that is zero comes out from it depends on the processor: worked out beyond double
                # precision from the exact matrix, zero is zero on every machine (harness/eigen_check.py).
                u = sharp_leading(group_matrix(exact, g), vals, vecs)
                top = np.abs(u).max()
            # The first of the largest components is positive, so that the rounding does not choose the
            # sign where several have the same size.
            big = int(np.flatnonzero(np.abs(u) > (1 - 1e-9) * top)[0])
            u = u if u[big] > 0 else -u
            # A component below 1e-17 of the largest is zero, for the vector is then right to 1e-19; one between that and
            # 1e-7 has no sign that double precision vouches for.
            if np.any((np.abs(u) >= 1e-17 * top) & (np.abs(u) < 1e-7 * top)):
                raise Degenerate
            # A node with a zero component may go to either side (runner/leading_eigen.py,
            # the entry's `uniqueness`); here to the non-positive one.
            s = np.where(u > 1e-17 * top, 1.0, -1.0)
            gain = s @ b @ s
            if gain <= max(1e-10 * scale, 1e-13 * terms) * len(g):          # near 0: its sign in fractions
                sides = [int(x) for x in s]
                if sum(x * y * z for x, row in zip(sides, group_matrix(exact, g)) for y, z in zip(sides, row)) <= 0:
                    continue
            plus = [g[i] for i in range(len(g)) if s[i] > 0]
            minus = [g[i] for i in range(len(g)) if s[i] < 0]
            if not plus or not minus:
                continue
            for v in minus:
                labels[v] = nxt
            nxt += 1
            queue.append(plus)
            queue.append(minus)
    if output == "membership":
        return labels
    q = modularity(modularity_matrix(fx, weighted, False), labels)
    return [math.nan if q is None else float(q)]


def fast_greedy(fx, weighted, gamma, output, pick=first):
    a = modularity_matrix(fx, weighted, False)
    n = fx.n
    k = [sum(r) for r in a]
    two_m = sum(k)
    if two_m == 0:
        return list(range(n)) if output == "membership" else [math.nan]
    # Candidates are the pairs of groups joined by at least one edge (Clauset, Newman and
    # Moore 2004), whatever the edges' weights sum to: with negative weights the edges
    # between two groups can cancel (w = 0) while the merger still raises Q.
    edge = {(s, t) for s, t in zip(fx.src, fx.tgt) if s != t}
    edge |= {(t, s) for s, t in edge}
    groups = {v: {v} for v in range(n)}
    merges = []
    total, best_total, best_step = Fraction(0), Fraction(0), 0
    while True:
        best, ties = None, []
        names = sorted(groups)
        for i, x in enumerate(names):
            for y in names[i + 1:]:
                if not any((u, v) in edge for u in groups[x] for v in groups[y]):
                    continue
                w = sum(a[u][v] for u in groups[x] for v in groups[y])
                kx = sum(k[u] for u in groups[x])
                ky = sum(k[v] for v in groups[y])
                score = two_m * w - gamma * kx * ky
                if best is None or score > best:
                    best, ties = score, []
                if score == best:
                    ties.append((x, y))
        if best is None:
            break
        score, (x, y) = best, pick(ties)
        total += score
        groups[x] |= groups.pop(y)
        merges.append((x, y))
        if total > best_total:
            best_total, best_step = total, len(merges)
    labels = list(range(n))
    for x, y in merges[:best_step]:
        old = labels[y]
        new = labels[x]
        labels = [new if c == old else c for c in labels]
    if output == "membership":
        return labels
    return [float(modularity(a, labels, gamma))]


# ---- Core-periphery --------------------------------------------------------

def value_matrix(fx, weighted):
    a = np.zeros((fx.n, fx.n))
    for i, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        if s == t:
            continue
        w = fx.weights[i] if weighted else 1.0
        if weighted:
            a[s, t] += w
            if not fx.directed:
                a[t, s] += w
        else:
            a[s, t] = 1.0
            if not fx.directed:
                a[t, s] = 1.0
    if fx.directed:
        mask = ~np.eye(fx.n, dtype=bool)
    else:
        mask = np.triu(np.ones((fx.n, fx.n), dtype=bool), 1)
    return a, mask


def same_throughout(x) -> bool:
    """Whether the values are one number, but for the rounding of the sums they are. Not by their variance: that of three times 0.1 is
    1.9e-34 in doubles and not 0, and a correlation with it is made of rounding (up to 1.0 on a triangle of equal ties)."""
    return len(x) == 0 or float(np.ptp(x)) <= 1e-12 * float(np.abs(x).max())


def discrete_cp(fx, links, weighted):
    a, mask = value_matrix(fx, weighted)
    x_all = a[mask]
    if fx.n < 2 or same_throughout(x_all):
        return [math.nan]
    if 2 ** fx.n > MAX_PARTITIONS:
        return unit.nothing(f"more than {MAX_PARTITIONS} cores to try")
    best = -np.inf
    for bits in itertools.product([False, True], repeat=fx.n):
        c = np.array(bits)
        both = np.outer(c, c)
        neither = np.outer(~c, ~c)
        if links == "missing":
            keep = mask & (both | neither)
            d = both[keep].astype(float)
        elif links == "ones":
            keep = mask
            d = (~neither)[keep].astype(float)
        else:
            keep = mask
            d = both[keep].astype(float)
        x = a[keep]
        if len(x) < 2 or same_throughout(x) or same_throughout(d):
            continue
        r = np.corrcoef(x, d)[0, 1]
        best = max(best, r)
    # No core gives a pattern with both tied and untied pairs: undefined.
    return [math.nan if best == -np.inf else float(best)]


SETTLED = 1e-12     # the last round of steps, relative to the largest c
APART = 1e-4        # two unit-length corenesses this far apart at an element are two


def minres_cp(fx, weighted, output):
    """MINRES by bounded quasi-Newton from several starts; the residual, or
    the unit-norm coreness."""
    from scipy.optimize import Bounds
    a, mask = value_matrix(fx, weighted)
    x = a[mask]
    if fx.n < 2 or same_throughout(x):
        # Every pair has one value v (or there is no pair): the least residual is known exactly.
        # v >= 0: c_i = sqrt(v) for every i fits every pair, residual 0 (no pair: the empty sum).
        # v < 0: every product c_i c_j is at least 0, so c = 0 is best, v^2 for each pair.
        v = float(x[0]) if x.size else 0.0
        if output == "residual":
            return [0.0 if v >= 0 else float(x.size) * v * v]
        # The coreness is unique only for v > 0 on three or more nodes: c_i c_j = v = c_i c_k gives
        # c_j = c_k, so every c_i is sqrt(v), and the unit-norm vector is 1 / sqrt(n). With v <= 0
        # every c with at most one positive entry is a minimizer; on two nodes only the product is
        # fixed; with one node any c is: nan (not unique).
        if v > 0 and fx.n >= 3:
            return [1.0 / math.sqrt(fx.n)] * fx.n
        return [math.nan] * fx.n

    def objective(c):
        y = np.outer(c, c)[mask]
        r = x - y
        gm = np.zeros((fx.n, fx.n))
        gm[mask] = -2.0 * r
        return float(r @ r), (gm + gm.T) @ c

    rng = np.random.default_rng(2024)
    deg = (a.sum(axis=0) + a.sum(axis=1)) / 2.0
    starts = [deg / max(deg.max(), 1e-12)] + [rng.uniform(0.0, 1.0, fx.n) for _ in range(20)]
    ends = [minimize(objective, c0, jac=True, method="L-BFGS-B", bounds=Bounds(0.0, np.inf),
                     options={"ftol": 1e-15, "gtol": 1e-12, "maxiter": 20000}) for c0 in starts]
    best = min(ends, key=lambda res: res.fun)
    # Polish the best point with exact coordinate minimization, c_i =
    # max(0, sum_j (a_ij + a_ji) c_j / (k sum_j c_j^2)) over j != i, with k = 2
    # for directed and 1 for undirected networks, which makes the result independent of where the
    # quasi-Newton iterations stopped (they differ across platforms on flat
    # objectives such as path10's).
    full = np.zeros((fx.n, fx.n))
    full[mask] = x

    def polished(c):
        c = c.copy()
        for _ in range(200000):
            change = 0.0
            for i in range(fx.n):
                others = np.arange(fx.n) != i
                num = float(full[i, others] @ c[others] + full[others, i] @ c[others])
                # Each ordered pair is a term when directed, each unordered
                # pair when undirected.
                den = (2.0 if fx.directed else 1.0) * float(c[others] @ c[others])
                new = max(0.0, num / den) if den > 0 else 0.0
                change = max(change, abs(new - c[i]))
                c[i] = new
            if change < 1e-15:
                break
        return c, change <= SETTLED * float(c.max(initial=0.0))

    def unit_length(c):
        norm = np.linalg.norm(c)
        return c / norm if norm > 0 else np.full(fx.n, math.nan)
    c, settled = polished(best.x)
    least, out = float(objective(c)[0]), unit_length(c)
    if not settled:
        # A star has no minimizer (the hub's c grows without end, the residual falls to 0): where the steps stop is no value,
        # and neither is the residual there (4.2e-9 on the path of three nodes, where it has no least value and falls to 0).
        raise unit.Declined("the search for the coreness does not settle: there may be no minimizer")
    if output == "residual":
        return [least]
    # Another start may end at another point of the same residual (a mirror image, where the minimizer has not the
    # network's symmetry). Which of the two came first was decided by the rounding of the search: there is no one
    # coreness, and the value is nan, as for the networks above.
    room = 1e-12 * float(x @ x)
    for res in ends:
        if res.fun <= least + 1e-7 * float(x @ x) and np.abs(unit_length(res.x) - out).max() > APART:
            other, _ = polished(res.x)
            if abs(float(objective(other)[0]) - least) <= room and np.abs(unit_length(other) - out).max() > APART:
                return [math.nan] * fx.n
    return list(out)


def limit_correlation(x, mask, n):
    """The correlation of a_ij with c_i c_j in the limit of a constant c. With c = 1 + e v and e
    going to 0, c_i c_j = 1 + e (v_i + v_j) + e^2 v_i v_j, so the correlation tends to the
    correlation of a_ij with v_i + v_j, and the largest over v is the multiple correlation of a_ij
    with the node indicators (each pair has a 1 at both its ends): the least-squares fit, from the
    normal equations over the n nodes (D'D and D'x without forming the pairs-by-nodes D)."""
    m = mask.astype(float)
    xc = np.zeros((n, n))
    xc[mask] = x - x.mean()
    count = m.sum(axis=0) + m.sum(axis=1)
    mu = count / len(x)
    gram = np.diag(count) + m + m.T - len(x) * np.outer(mu, mu)
    rhs = xc.sum(axis=0) + xc.sum(axis=1)
    if not np.any(gram):
        # every pair has both ends' indicators alike (the directed pair: c_0 c_1 on both of its
        # pairs), so c_i c_j is the same on every pair and has no correlation
        return -1.0
    beta = np.linalg.lstsq(gram, rhs, rcond=None)[0]
    explained = float(rhs @ beta)
    total = float(xc[mask] @ xc[mask])
    return math.sqrt(min(1.0, max(0.0, explained / total)))


def star_limit_correlation(x, mask, n, directed):
    """The largest correlation of a_ij with c_i c_j in the limits where one node h dominates:
    c_h = 1 / e and c_j = v_j for the others, e going to 0. Scaled by e, c_i c_j tends to v_j on
    the pairs at h ((h, j) and (j, h) in a digraph, both c_h c_j) and to 0 on the pairs without
    h, so the correlation tends to that of a_ij with z = D v, D the pairs-by-others indicator of
    the pairs at h. The largest over v >= 0 (v = 0 excepted) is attained (the set of directions
    is compact and z is not constant, other pairs being 0, once n >= 3): it is |proj(xc)| / |xc|,
    the projection of the centred a_ij onto the cone of the centred D v, v >= 0, by nonnegative
    least squares. Each column of D marks s pairs (2 when directed, 1 when not), the columns
    disjoint, so the Gram matrix of the centred columns is s I - (s^2 / N) J over N pairs, with
    eigenvalues s and s (1 - s (n - 1) / N) = s (1 - 2 / n) > 0 (N = n (n - 1) / 2 s), and the
    least squares run on its Cholesky factor. The other limits, where a set of two or more nodes
    dominates, are points with c = 0 outside the set, which the search reaches (t = 0); the limit
    of a constant c is limit_correlation's. -1.0 when no star has a correlation (n < 3)."""
    if n < 3:
        return -1.0
    xc_full = np.zeros((n, n))
    xc_full[mask] = x - x.mean()
    total = float(xc_full[mask] @ xc_full[mask])
    sym = xc_full + xc_full.T  # sym[h, j]: the centred values of the pairs at h and j
    s = 2.0 if directed else 1.0
    pairs = len(x)
    gram = s * np.eye(n - 1) - (s * s / pairs) * np.ones((n - 1, n - 1))
    low = np.linalg.cholesky(gram)
    best = -1.0
    for h in range(n):
        rhs = np.delete(sym[h], h)
        v, _ = nnls(low.T, np.linalg.solve(low, rhs))
        explained = float(v @ gram @ v)
        if explained > 0:
            best = max(best, math.sqrt(min(1.0, explained / total)))
    return best


def continuous_cp(fx, weighted):
    a, mask = value_matrix(fx, weighted)
    x = a[mask]
    if fx.n < 2 or same_throughout(x):
        return [math.nan]
    xc = x - x.mean()
    varies = []

    def neg_r(t):
        c = t * t
        y = np.outer(c, c)[mask]
        yc = y - y.mean()
        den = np.sqrt((xc @ xc) * (yc @ yc))
        if den == 0:
            return 1.0, np.zeros_like(t)
        varies.append(True)
        r = (xc @ yc) / den
        # dr/dy over the pairs, then dr/dc = (G + G') c and dr/dt = 2 t dr/dc.
        gy = xc / den - r * yc / (yc @ yc)
        gm = np.zeros((fx.n, fx.n))
        gm[mask] = gy
        dc = (gm + gm.T) @ c
        return -r, -2.0 * t * dc

    def rescored(t):
        """The correlation at the point t where c = t^2 is nearly constant, without the
        cancellation of neg_r there. neg_r centres the products c_i c_j, which for a nearly
        constant c agree in their leading digits, so its correlation holds only the digits left
        (about 8 on real_small_senate_month, where BFGS climbed that rounding noise and reported
        0.6979981200 at a point whose correlation, in exact arithmetic, is 0.6979981171). With c
        scaled to mean 1, c = 1 + d and c_i c_j - 1 = d_i + d_j + d_i d_j, which loses nothing
        while every |d_i| is small; elsewhere (c far from constant: d_i near -1 would cancel
        instead) neg_r is the accurate one. Checked against exact rational arithmetic at the
        search's end points on karate, florentine, path10 and real_small_senate_month: within
        1e-15 either way."""
        c = t * t
        d = c / c.mean() - 1.0
        if np.abs(d).max() >= 0.5:
            return float(-neg_r(t)[0])
        y = (np.add.outer(d, d) + np.outer(d, d))[mask]
        yc = y - y.mean()
        den = np.sqrt((xc @ xc) * (yc @ yc))
        return -1.0 if den == 0 else float((xc @ yc) / den)

    rng = np.random.default_rng(12345)
    deg = a.sum(axis=0) + a.sum(axis=1) + 1.0
    starts = [np.sqrt(deg / np.linalg.norm(deg))]
    starts += [rng.uniform(0.05, 1.0, fx.n) for _ in range(30)]
    best = -np.inf
    for t0 in starts:
        # BFGS stops when its line search can make no progress, which a
        # stale Hessian approximation can cause well before the maximum;
        # restarting from the stopping point (a fresh approximation) until
        # nothing changes finds the maximum to full precision.
        value = np.inf
        while True:
            res = minimize(neg_r, t0, jac=True, method="BFGS",
                           options={"gtol": 1e-11, "maxiter": 5000})
            if res.fun >= value - 1e-13:
                break
            value, t0 = res.fun, res.x
        best = max(best, rescored(t0))
    if not varies:
        return [math.nan]  # no c makes c_i c_j vary over the pairs: undefined
    # Where the correlation grows towards a constant c, the supremum is not attained (a constant
    # c has no correlation) and every search only approaches it from below: the supremum is then
    # the limit (real_small_senate_month: 0.69799811895514; karate, gnp_dir_dense). Where it grows
    # as one node's c outgrows the rest, the supremum is the star limit (m005_gnp_sparse of fuzz
    # seed 20261217000: 0.1632190750699, against 0.1548292750405 at the search's best point).
    return [float(max(best, limit_correlation(x, mask, fx.n),
                      star_limit_correlation(x, mask, fx.n, fx.directed)))]


# ---- Compactness and small worlds ------------------------------------------

def reciprocal_sum(counts: dict):
    """(p, q) with p / q = sum of c / d over {d: c}, d whole and not 0, exactly and not in lowest terms. The fractions are added
    in pairs, and the sums in pairs again, so that the long products are few and of numbers of equal length; added one
    after another, each step reduced to lowest terms, the 71,556 unlike distances of a ring of 268 nodes with
    weights of six decimals (a denominator of some 3 million bits) take minutes."""
    terms = [(c, d) for d, c in counts.items()] or [(0, 1)]
    while len(terms) > 1:
        pairs = [(a * d + c * b, b * d) for (a, b), (c, d) in zip(terms[::2], terms[1::2])]
        terms = pairs + terms[2 * len(pairs):]
    return terms[0]


def compactness(fx, weighted):
    """The mean of 1 / d over the ordered pairs, d infinite without a path. The distances are whole numbers D = d * scale (a double is
    a whole number over a power of 2, so there is such a scale), and the mean is scale * sum(1 / D) / (n (n - 1)). Python divides two
    whole numbers of any length with one rounding, to the nearest double, whether or not they are in lowest terms."""
    n = fx.n
    if n < 2:
        return [math.nan]
    arcs = []
    for s, t, w in zip(fx.src, fx.tgt, fx.weights if weighted else [1] * len(fx.src)):
        arcs += [(s, t, Fraction(w))] if fx.directed else [(s, t, Fraction(w)), (t, s, Fraction(w))]
    scale, d = exact_lengths.whole_distances(n, arcs)
    # A cycle of negative length (a negative loop, or a node whose distance to itself comes
    # out negative) leaves shortest distances undefined: Floyd-Warshall's numbers then depend
    # on its order of updates, so the value is nan. Two distinct nodes at distance 0 (zero
    # weights) have no 1 / d: the oracle gives no value there, as before (the manifest
    # declares the real networks with zero weights).
    if any(s == t and w < 0 for s, t, w in arcs) or any(d[v][v] < 0 for v in range(n)):
        return [math.nan]
    counts: dict = {}
    for i, row in enumerate(d):
        for j, x in enumerate(row):
            if i != j and x is not None:
                counts[x] = counts.get(x, 0) + 1
    if 0 in counts:
        return unit.nothing("two nodes at distance 0: no reciprocal")
    p, q = reciprocal_sum(counts)
    return [scale * p / (q * n * (n - 1)) + 0.0]        # distances below 0 can cancel, and 0 over a q below 0 is -0.0


def small_world_observed(fx, local):
    adj = simple_adjacency(fx)
    n = fx.n
    tri = [sum(1 for u, v in itertools.combinations(sorted(adj[x]), 2) if v in adj[u])
           for x in range(n)]
    triples = [len(adj[x]) * (len(adj[x]) - 1) // 2 for x in range(n)]
    if local:
        c = sum(Fraction(t, p) if p else Fraction(0) for t, p in zip(tri, triples)) / n \
            if n else None
    else:
        c = Fraction(sum(tri), sum(triples)) if sum(triples) else None
    total, pairs = 0, 0
    for v in range(n):
        for u, dd in bfs(adj, v).items():
            if u != v:
                total += dd
                pairs += 1
    return [math.nan if c is None else float(c), total / pairs if pairs else math.nan]


def compute(spec: dict, fx):
    e = spec["params"]
    fn = e["fn"]
    if fn in ("n_cliques", "n_clans"):
        return n_cliques(fx, e["n"], e.get("min_size", 0), fn == "n_clans")
    if fn == "k_plexes":
        return k_plexes(fx, e["k"], e["min_size"])
    if fn == "lambda_connectivity":
        m = connectivity(fx)
        return [m[i][j] for i in range(fx.n) for j in range(i + 1, fx.n)]
    if fn == "lambda_sets":
        return lambda_sets(connectivity(fx), fx.n)
    if fn in ("factions_errors", "factions_correlation"):
        v = factions_best(fx, e["k"], fn.split("_")[1])
        if v is None:
            raise unit.Declined("fewer nodes than groups" if e["k"] > fx.n else
                                f"more than {MAX_PARTITIONS} partitions into the groups asked for"
                                if stirling2(fx.n, e["k"]) > MAX_PARTITIONS else "a constant matrix: no correlation")
        return [v]
    if fn == "girvan_newman":
        v = girvan_newman(fx, e.get("output", "modularity"))
        if v is None:
            raise unit.Declined(f"edges^2 nodes^2 more than {GN_MAX_WORK}: the edge betweenness of every step in fractions")
        return v
    if fn == "leading_eigen":
        try:
            return leading_eigen(fx, e.get("weighted", False), e.get("output", "modularity"))
        except Degenerate:
            raise unit.Declined("a leading eigenvector that is not unique splits the network")
    if fn == "fast_greedy":
        return fast_greedy(fx, e.get("weighted", False), Fraction(e.get("resolution", 1.0)),
                           e.get("output", "modularity"))
    if fn == "core_periphery":
        v = discrete_cp(fx, e.get("links", "missing"), e.get("weighted", False))
        if v is None:
            raise unit.Declined(f"more than {MAX_PARTITIONS} splits into core and periphery")
        return v
    if fn == "core_periphery_continuous":
        if e.get("fit", "minres") == "minres":
            return minres_cp(fx, e.get("weighted", False), e.get("output", "residual"))
        return continuous_cp(fx, e.get("weighted", False))
    if fn == "louvain_modularity" and "output" not in e:
        return louvain_modularity(fx, e)
    if fn == "compactness":
        v = compactness(fx, e.get("weighted", False))
        if v is None:
            raise unit.Declined("two nodes at distance 0: 1 / d has no value")
        return v
    if fn == "small_world_observed":
        return small_world_observed(fx, e.get("local", False))
    return None


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, spec, fx):
    name = fx.name
    if spec["params"]["fn"] not in MEASURES:
        return None
    # where the value is not unique (`uniqueness`) this is one of the valid answers, judged by the
    # entry's own check and never compared
    if name in spec["oracles"][ORACLE].get("undefined_on", []) and not spec.get("uniqueness"):
        return None
    try:
        return compute(spec, fx)
    except TooMany:
        raise unit.Declined("more candidate sets than are listed (MAX_SETS, MAX_MUTUAL_STEPS)") from None


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
