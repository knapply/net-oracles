#!/usr/bin/env python3
"""Definition oracle for the graph theory and combinatorics measures:
brute force from the definitions (forbidden subgraphs, subset enumeration,
all permutations, Floyd-Warshall, direct-sum zeta functions). The sizes of the
smallest feedback sets beyond SUBSETS_TO nodes, where subsets are too many, come
from the exact search of runner/optima.py, which the object checks use too, and
where that one is stopped, for a set of arcs, from an integer program (HiGHS).
Inputs and encodings: manifest/graph_theory.yaml.

With the weights as lengths (Voronoi cells, the metric closure of the
travelling salesman entries), a cycle of negative length (a negative loop, or a
node whose distance to itself comes out negative; an undirected edge of negative
length is one, walked along and back) leaves no shortest distance between the
nodes whose walks can pass it, and Floyd-Warshall's numbers there depend on its
order of updates: lengths read through one are nan, and node assignments, tours
and the checks of tours have no value, as in distance_measures and paths.

    python3 oracles/graph_theory_definition_oracle.py
"""

from __future__ import annotations

import itertools
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[2]))
from common import DEFINITION_VERSION, NA  # noqa: E402
import unit  # noqa: E402
from runner import optima  # noqa: E402

ORACLE = "definition"
AREA = "graph_theory"
MEASURES = {}
NAN = float("nan")


def measure(*names):
    def wrap(f):
        for name in names:
            MEASURES[name] = f
        return f
    return wrap


def pairs_of(fx, directed):
    out = set()
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            out.add((a, b) if directed else (min(a, b), max(a, b)))
    return out


def candidate(rule, n):
    return {"all": list(range(n)), "even": [v for v in range(n) if v % 2 == 0],
            "first3": list(range(min(3, n)))}[rule]


# ---- completeness, cliques ------------------------------------------------------
@measure("gt_is_complete")
def _complete(fx, e):
    p = pairs_of(fx, fx.directed)
    need = fx.n * (fx.n - 1) // (1 if fx.directed else 2)
    return [int(len(p) == need)]


@measure("gt_is_clique_all", "gt_is_clique_even", "gt_is_clique_first3", "gt_is_clique_even_mutual")
def _clique(fx, e):
    members = candidate(e["candidate"], fx.n)
    arcs = bool(e.get("directed")) and fx.directed
    p = pairs_of(fx, arcs)
    ok = True
    for a, b in itertools.combinations(members, 2):
        if arcs:
            ok &= (a, b) in p and (b, a) in p
        else:
            ok &= (a, b) in p
    return [int(ok)]


# ---- threshold graphs ------------------------------------------------------------
def is_threshold_by_subgraphs(fx):
    p = pairs_of(fx, False)
    adj = [[False] * fx.n for _ in range(fx.n)]
    for a, b in p:
        adj[a][b] = adj[b][a] = True
    for quad in itertools.combinations(range(fx.n), 4):
        edges = [(a, b) for a, b in itertools.combinations(quad, 2) if adj[a][b]]
        degree = sorted(sum(1 for e in edges if v in e) for v in quad)
        if (len(edges) == 3 and degree == [1, 1, 2, 2] or
                len(edges) == 4 and degree == [2, 2, 2, 2] or
                len(edges) == 2 and degree == [1, 1, 1, 1]):
            return False
    return True


@measure("gt_threshold_is")
def _threshold_is(fx, e):
    return [int(is_threshold_by_subgraphs(fx))]


@measure("gt_threshold_types")
def _threshold_types(fx, e):
    p = pairs_of(fx, False)
    left = set(range(fx.n))
    peeled = []
    while left:
        degree = {v: sum(1 for u in left if u != v and (min(u, v), max(u, v)) in p) for v in left}
        iso = [v for v in sorted(left) if degree[v] == 0]
        dom = [v for v in sorted(left) if degree[v] == len(left) - 1]
        if iso:
            v, kind = iso[0], 0
        elif dom:
            v, kind = dom[0], 1
        else:
            return [NA]
        left.discard(v)
        peeled.append(kind)
    if peeled:
        peeled[-1] = 1
    return peeled[::-1]


@measure("gt_threshold_valid")
def _threshold_valid(fx, e):
    return [1] if is_threshold_by_subgraphs(fx) else [NA]


# ---- feedback sets ------------------------------------------------------------------
def acyclic(n, edges, directed):
    """No cycle among the edges (a loop is a cycle; undirected parallel edges
    are a cycle)."""
    if any(a == b for a, b in edges):
        return False
    if directed:
        indeg = [0] * n
        out = [[] for _ in range(n)]
        for a, b in edges:
            indeg[b] += 1
            out[a].append(b)
        stack = [v for v in range(n) if indeg[v] == 0]
        seen = 0
        while stack:
            v = stack.pop()
            seen += 1
            for w in out[v]:
                indeg[w] -= 1
                if indeg[w] == 0:
                    stack.append(w)
        return seen == n
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x

    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra == rb:
            return False
        parent[ra] = rb
    return True


def components(n, edges):
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x

    for a, b in edges:
        parent[find(a)] = find(b)
    return len({find(v) for v in range(n)})


def scc_groups(n, arcs):
    """Strongly connected components by mutual reachability (Floyd-Warshall)."""
    reach = [[i == j for j in range(n)] for i in range(n)]
    for a, b in arcs:
        reach[a][b] = True
    for k in range(n):
        for i in range(n):
            if reach[i][k]:
                for j in range(n):
                    if reach[k][j]:
                        reach[i][j] = True
    seen, groups = set(), []
    for v in range(n):
        if v not in seen:
            g = [u for u in range(n) if reach[v][u] and reach[u][v]]
            seen.update(g)
            groups.append(g)
    return groups


SUBSETS_TO = 22                 # 4,194,304 subsets
SEARCH_STEPS = 4_000_000
COVER_NODES, COVER_CYCLES = 10, 600


def searched(size):
    if size is None:
        raise unit.Refused("the search for a smallest feedback set was stopped before it had proved one")
    return size


def cycles_through(n, arcs, kept):
    """For every node a shortest cycle through it that uses the arcs `kept` alone, as sets of positions."""
    succ, found = [[] for _ in range(n)], []
    for i in kept:
        succ[arcs[i][0]].append((arcs[i][1], i))
    for s in range(n):
        came, line, last = {}, [s], None
        for v in line:
            for w, i in succ[v]:
                if w == s:
                    last = (v, i)
                    break
                if w not in came:
                    came[w] = (v, i)
                    line.append(w)
            if last:
                break
        if last:
            v, i = last
            cycle = {i}
            while v != s:
                v, i = came[v]
                cycle.add(i)
            if cycle not in found:
                found.append(cycle)
    return found


def cover_fas_size(n, inner):
    """The size of a smallest feedback arc set as a set cover, solved with no gap by HiGHS (scipy.optimize.milp):
    the fewest arcs that meet every cycle listed. The least cover of some of the cycles is a lower bound; when
    what it leaves has no cycle it is a feedback arc set too, and so a smallest one. Otherwise the cycles left are
    listed as well. None past COVER_CYCLES cycles, or
    when a program is not solved within COVER_NODES nodes of its search."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    count = {}
    for a in inner:
        count[a] = count.get(a, 0) + 1
    arcs = sorted(count)
    cost, cycles = np.array([float(count[a]) for a in arcs]), cycles_through(n, arcs, range(len(arcs)))
    if not cycles:
        return 0
    while len(cycles) <= COVER_CYCLES:
        rows = np.zeros((len(cycles), len(arcs)))
        for r, cycle in enumerate(cycles):
            rows[r, sorted(cycle)] = 1
        res = milp(cost, constraints=LinearConstraint(rows, lb=1), integrality=np.ones(len(arcs)), bounds=Bounds(0, 1),
                   options={"mip_rel_gap": 0, "node_limit": COVER_NODES})
        if res.status != 0:
            return None
        cut = {i for i, x in enumerate(res.x) if x > 0.5}
        size = sum(count[arcs[i]] for i in cut)
        if not all(cycle & cut for cycle in cycles) or math.ceil(res.mip_dual_bound - 1e-6) != size:
            return None
        kept, more = [i for i in range(len(arcs)) if i not in cut], []
        while left := cycles_through(n, arcs, kept):
            more += left
            gone = set()
            for cycle in left:
                if not cycle & gone:
                    gone |= cycle
            kept = [i for i in kept if i not in gone]
        if not more:
            return size
        cycles += [c for i, c in enumerate(more) if c not in more[:i]]
    return None


def directed_fas_size(fx):
    loops = sum(1 for a, b in zip(fx.src, fx.tgt) if a == b)
    arcs = [(a, b) for a, b in zip(fx.src, fx.tgt) if a != b]
    total = loops
    for group in scc_groups(fx.n, arcs):
        if len(group) < 2:
            continue
        index = {v: i for i, v in enumerate(group)}
        inner = [(index[a], index[b]) for a, b in arcs if a in index and b in index]
        k = len(group)
        if k > SUBSETS_TO:
            size = optima.smallest_feedback_arcs(k, inner, True, optima.short_order(k, inner), SEARCH_STEPS)
            total += searched(cover_fas_size(k, inner) if size is None else size)
        elif len(inner) <= 20:
            for size in range(len(inner) + 1):
                if any(acyclic(k, [x for i, x in enumerate(inner) if i not in cut], True)
                       for cut in itertools.combinations(range(len(inner)), size)):
                    total += size
                    break
        else:
            mult = [[0] * k for _ in range(k)]
            for a, b in inner:
                mult[a][b] += 1
            best = [0] * (1 << k)
            for subset in range(1, 1 << k):
                cost = None
                for v in range(k):
                    if subset >> v & 1:
                        before = subset & ~(1 << v)
                        extra = sum(mult[v][u] for u in range(k) if before >> u & 1)
                        c = best[before] + extra
                        cost = c if cost is None else min(cost, c)
                best[subset] = cost
            total += best[(1 << k) - 1]
    return total


@measure("gt_fas_size")
def _fas_size(fx, e):
    if fx.directed:
        return [directed_fas_size(fx)]
    edges = list(zip(fx.src, fx.tgt))
    return [len(edges) - (fx.n - components(fx.n, edges))]


@measure("gt_fas_valid", "gt_fas_eades_valid")
def _fas_one(fx, e):
    return [1]


@measure("gt_fas_eades_bound")
def _fas_bound(fx, e):
    return [1]


@measure("gt_fvs_size")
def _fvs_size(fx, e):
    edges = list(zip(fx.src, fx.tgt))
    if fx.n > SUBSETS_TO:
        return [searched(optima.smallest_feedback_nodes(fx.n, edges, fx.directed, fx.n, SEARCH_STEPS))]
    forced = {a for a, b in edges if a == b}
    free = [v for v in range(fx.n) if v not in forced]
    for size in range(len(free) + 1):
        for cut in itertools.combinations(free, size):
            gone = forced | set(cut)
            kept = [(a, b) for a, b in edges if a not in gone and b not in gone]
            if acyclic(fx.n, kept, fx.directed):
                return [len(forced) + size]
    raise AssertionError("removing every node leaves no cycle")


@measure("gt_fvs_valid")
def _fvs_one(fx, e):
    return [1]


# ---- approximate matchings -------------------------------------------------------------
def weight_of(fx, i):
    return fx.weights[i] if fx.weights else 1.0


@measure("gt_match_greedy")
def _greedy(fx, e):
    order = sorted((i for i in range(len(fx.src)) if fx.src[i] != fx.tgt[i] and weight_of(fx, i) > 0),
                   key=lambda i: (-weight_of(fx, i), i))
    used, chosen = set(), []
    for i in order:
        a, b = fx.src[i], fx.tgt[i]
        if a not in used and b not in used:
            used |= {a, b}
            chosen.append(i)
    return sorted(chosen)


@measure("gt_match_path_growing")
def _growing(fx, e):
    rows = [[] for _ in range(fx.n)]
    for i in range(len(fx.src)):
        a, b = fx.src[i], fx.tgt[i]
        if a != b and weight_of(fx, i) > 0:
            rows[a].append((b, weight_of(fx, i), i))
            rows[b].append((a, weight_of(fx, i), i))
    alive = [True] * fx.n
    halves = ([], [])
    for start in range(fx.n):
        if not alive[start]:
            continue
        node, side = start, 0
        while True:
            options = [(w, -i, u) for u, w, i in rows[node] if alive[u]]
            alive[node] = False
            if not options:
                break
            w, neg, u = max(options)
            halves[side].append((-neg, w))
            side ^= 1
            node = u
    total = [sum(w for _, w in h) for h in halves]
    pick = 1 if total[1] > total[0] else 0
    return sorted(i for i, _ in halves[pick])


@measure("gt_match_valid")
def _match_valid(fx, e):
    return [1, 1, 1]


# ---- diversity ---------------------------------------------------------------------------
@measure("gt_diversity", "gt_diversity_weighted")
def _diversity(fx, e):
    """Eagle, Macy and Claxton (2010): the Shannon entropy of the shares of a node's strength over
    its incident edges, divided by ln k, in [0, 1]. Shares are proportions, so a network with a
    negative weight has no value (a strength that partly cancels makes "shares" above 1)."""
    if e.get("weighted") and any(w < 0 for w in fx.weights or []):
        return None
    weighted = bool(e.get("weighted"))
    incident = [[] for _ in range(fx.n)]
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a != b:
            w = weight_of(fx, i) if weighted else 1.0
            incident[a].append(w)
            incident[b].append(w)
    out = []
    for row in incident:
        total = sum(row)
        if len(row) < 2 or total <= 0:
            out.append(NAN)
            continue
        entropy = -sum(w / total * math.log(w / total) for w in row if w > 0)
        out.append(entropy / math.log(len(row)))
    return out


# ---- Voronoi cells ------------------------------------------------------------------------
def distances(fx):
    inf = float("inf")
    d = [[inf] * fx.n for _ in range(fx.n)]
    for v in range(fx.n):
        d[v][v] = 0.0
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = weight_of(fx, i) if fx.weighted else 1.0
        d[a][b] = min(d[a][b], w)
        if not fx.directed:
            d[b][a] = min(d[b][a], w)
    for k in range(fx.n):
        for i in range(fx.n):
            for j in range(fx.n):
                if d[i][k] + d[k][j] < d[i][j]:
                    d[i][j] = d[i][k] + d[k][j]
    return d


def centers_of(n):
    return [0, n // 2] if n >= 2 else [0]


def undefined_from(d, sources):
    """The nodes whose distance from some node of `sources` is not defined: a walk to them
    from a source can pass a cycle of negative length (every node of one comes out at a
    negative distance from itself, a negative loop included, as `distances` keeps loops) and
    go round it without end. Reachability does not depend on the lengths."""
    n = len(d)
    bad = [c for c in range(n) if d[c][c] < 0]
    return {v for v in range(n) for s in sources for c in bad
            if not math.isinf(d[s][c]) and not math.isinf(d[c][v])}


@measure("gt_voronoi_distance")
def _voronoi_distance(fx, e):
    d = distances(fx)
    centers = centers_of(fx.n)
    lost = undefined_from(d, centers) if fx.n else set()
    out = []
    for v in range(fx.n):
        if v in lost:
            out.append(NAN)
            continue
        best = min(d[c][v] for c in centers)
        out.append(best)
    return out


@measure("gt_voronoi_cells")
def _voronoi_cells(fx, e):
    d = distances(fx)
    centers = centers_of(fx.n)
    if fx.n and undefined_from(d, centers):
        return unit.nothing("a cycle of negative length: no nearest center")  # a node's nearest center is not defined: no assignment
    out = []
    for v in range(fx.n):
        best = min((d[c][v], i) for i, c in enumerate(centers))
        out.append(NA if math.isinf(best[0]) else best[1])
    return out


# ---- travelling salesman ---------------------------------------------------------------------
NEGATIVE_CYCLE = "negative cycle"


def tsp_closure(fx):
    """The closure distances (the lightest of parallel edges between two nodes,
    as the length of a shortest path is), or None when the
    graph is directed, has fewer than three nodes, or is disconnected, or
    NEGATIVE_CYCLE when an edge has negative length (undirected, it is a cycle
    of negative length walked along and back, so no closure distance exists;
    loops are not part of the simple graph)."""
    if fx.directed or fx.n < 3:
        return None
    lightest = {}
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a != b:
            key, w = (min(a, b), max(a, b)), weight_of(fx, i)
            lightest[key] = min(lightest.get(key, w), w)
    inf = float("inf")
    d = [[inf] * fx.n for _ in range(fx.n)]
    for v in range(fx.n):
        d[v][v] = 0.0
    for (a, b), w in lightest.items():
        d[a][b] = d[b][a] = w
    for k in range(fx.n):
        for i in range(fx.n):
            for j in range(fx.n):
                if d[i][k] + d[k][j] < d[i][j]:
                    d[i][j] = d[i][k] + d[k][j]
    if any(math.isinf(x) for row in d for x in row):
        return None
    if any(w < 0 for w in lightest.values()):
        return NEGATIVE_CYCLE
    return d


def optimal_tour_length(d):
    n = len(d)
    if n <= 10:
        best = float("inf")
        for perm in itertools.permutations(range(1, n)):
            length = d[0][perm[0]] + sum(d[a][b] for a, b in zip(perm, perm[1:])) + d[perm[-1]][0]
            best = min(best, length)
        return best
    m = n - 1
    inf = float("inf")
    table = [[inf] * m for _ in range(1 << m)]
    for j in range(m):
        table[1 << j][j] = d[0][j + 1]
    for subset in range(1, 1 << m):
        for last in range(m):
            here = table[subset][last]
            if here == inf:
                continue
            for nxt in range(m):
                if not subset >> nxt & 1:
                    grown = subset | 1 << nxt
                    cost = here + d[last + 1][nxt + 1]
                    if cost < table[grown][nxt]:
                        table[grown][nxt] = cost
    full = (1 << m) - 1
    return min(table[full][j] + d[j + 1][0] for j in range(m))


@measure("gt_tsp_exact_length")
def _tsp_exact(fx, e):
    d = tsp_closure(fx)
    if d is NEGATIVE_CYCLE:
        return [NAN]
    return [NA] if d is None else [optimal_tour_length(d)]         # NA: no tour


@measure("gt_tsp_exact_valid")
def _tsp_exact_valid(fx, e):
    d = tsp_closure(fx)
    if d is NEGATIVE_CYCLE:
        return None
    return [NA] if d is None else [1]


@measure("gt_tsp_nn_tour")
def _tsp_nn_tour(fx, e):
    """NetworkX's greedy_tsp from node 0 restated: the nearest unvisited node
    of the closure next, equally near nodes to the smallest id (the order in
    which it scans its set of integer nodes)."""
    d = tsp_closure(fx)
    if d is NEGATIVE_CYCLE:
        return None
    if d is None:
        return [NA]         # no tour
    tour, left = [0], set(range(1, len(d)))
    while left:
        u = tour[-1]
        v = min(left, key=lambda x: (d[u][x], x))
        tour.append(v)
        left.remove(v)
    tour.append(0)
    return [sum(d[a][b] for a, b in zip(tour, tour[1:]))] + tour


@measure("gt_tsp_heuristics_valid")
def _tsp_heuristics_valid(fx, e):
    d = tsp_closure(fx)
    if d is NEGATIVE_CYCLE:
        return None
    if d is None:
        return [NA]         # no tour
    return [1] * 5


@measure("gt_tsp_heuristics_bound")
def _tsp_heuristics_bound(fx, e):
    d = tsp_closure(fx)
    if d is NEGATIVE_CYCLE:
        return [NAN] * 5
    return [NA] if d is None else [optimal_tour_length(d)] * 5


@measure("gt_tsp_christofides_ratio")
def _tsp_ratio(fx, e):
    d = tsp_closure(fx)
    if d is NEGATIVE_CYCLE:
        return [NAN]
    return [NA] if d is None else [1.5 * optimal_tour_length(d)]


# ---- power-law fits ----------------------------------------------------------------------------
def degrees(fx):
    d = [0] * fx.n
    for a, b in zip(fx.src, fx.tgt):
        d[a] += 1
        d[b] += 1
    return d


def scaled_zeta(s, q, direct=2000):
    """q^s times the Hurwitz zeta function, which is at least 1 (the zeta itself is below the smallest double at the
    exponents of a narrow tail of large degrees: 245^-174): direct sum plus the Euler-Maclaurin tail (B2, B4, B6)."""
    total = math.fsum((1 + k / q) ** -s for k in range(direct))
    a = direct + q
    tail = (a / (s - 1) + 0.5 + s / a / 12 - s * (s + 1) * (s + 2) / a ** 3 / 720
            + s * (s + 1) * (s + 2) * (s + 3) * (s + 4) / a ** 5 / 30240)
    return total + tail * (1 + direct / q) ** -s


def scaled_zeta_slope(s, q, direct=2000):
    """The derivative of scaled_zeta in s, term by term: the direct sum, and the tail as a polynomial over powers of a."""
    total = -math.fsum(math.log1p(k / q) * (1 + k / q) ** -s for k in range(1, direct))
    a = direct + q
    p3, p5 = s * (s + 1) * (s + 2), s * (s + 1) * (s + 2) * (s + 3) * (s + 4)
    tail = a / (s - 1) + 0.5 + s / a / 12 - p3 / a ** 3 / 720 + p5 / a ** 5 / 30240
    slope = (-a / (s - 1) ** 2 + 1 / a / 12 - (3 * s ** 2 + 6 * s + 2) / a ** 3 / 720
             + (5 * s ** 4 + 40 * s ** 3 + 105 * s ** 2 + 100 * s + 24) / a ** 5 / 30240)
    return total + (slope - math.log1p(direct / q) * tail) * (1 + direct / q) ** -s


def share_from(alpha, x, xmin):
    """The model's probability of a degree of at least x: zeta(alpha, x) / zeta(alpha, xmin)."""
    return (x / xmin) ** -alpha * scaled_zeta(alpha, x) / scaled_zeta(alpha, xmin)


def above_xmin(fx, xmin):
    return sorted(x for x in degrees(fx) if x >= max(xmin, 1))


def loglik_discrete(alpha, xs, xmin):
    return -alpha * math.fsum(math.log(x / xmin) for x in xs) - len(xs) * math.log(scaled_zeta(alpha, xmin))


def alpha_discrete(xs, xmin):
    """The exponent of largest likelihood, by bisection of the slope, which is worked out and not taken from differences of the
    likelihood: those leave the root uncertain by their rounding, 3e-7 on 5,000 degrees of 2 and one of 3. The maximum has no upper bound of its own: degrees
    of 242 to 251 have it at 110, so the end of the range is doubled until the likelihood falls there."""
    logs, n = math.fsum(math.log(x / xmin) for x in xs), len(xs)
    slope = lambda a: -logs - n * scaled_zeta_slope(a, xmin) / scaled_zeta(a, xmin)  # noqa: E731
    lo, hi = 1.0001, 50.0
    while slope(hi) > 0:
        lo, hi = hi, 2 * hi
    for _ in range(100):
        mid = (lo + hi) / 2
        if slope(mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def distance_discrete(alpha, xs, xmin):
    """The Kolmogorov-Smirnov statistic over every integer x >= xmin: at each
    observed value the empirical function after and before its step against the
    model at x and at x - 1."""
    n = len(xs)
    worst = 0.0
    for x in sorted(set(xs)):
        after = sum(1 for y in xs if y <= x) / n
        before = sum(1 for y in xs if y < x) / n
        at = 1 - share_from(alpha, x + 1, xmin)
        below = 1 - share_from(alpha, x, xmin)
        worst = max(worst, abs(after - at), abs(before - below))
    return worst


def fit_discrete(xs, xmin):
    alpha = alpha_discrete(xs, xmin)
    return alpha, loglik_discrete(alpha, xs, xmin), distance_discrete(alpha, xs, xmin)


def fitted_tail(fx, xmin):
    """The degrees at or above xmin, where the likelihood has a maximum: some degree is above xmin.
    With every one at xmin (or none at all) it grows without bound in the exponent, and no fit exists."""
    xs = above_xmin(fx, xmin)
    if not any(x > xmin for x in xs):
        raise unit.Refused("no degree above the cut-off: the likelihood has no maximum")
    return xs


def corrected(fx, e, alpha, n):
    """alpha (n - 1) / n + 1 / n when the entry asks for the small-sample
    correction when the fit sees fewer than `small_sample_below` data points
    (the nodes with a positive degree)."""
    below = e.get("small_sample_below")
    if below and sum(1 for x in degrees(fx) if x >= 1) < below:
        if n < 2:
            raise unit.Refused("one observation: the corrected exponent is 1, where no distribution exists")
        return alpha * (n - 1) / n + 1 / n
    return alpha


@measure("gt_plfit_alpha", "gt_plfit_alpha_small", "gt_plfit_alpha_continuous",
         "gt_plfit_alpha_continuous_small")
def _plfit_alpha(fx, e):
    xmin = float(e.get("xmin", 2.0))
    xs = fitted_tail(fx, xmin)
    if e.get("discrete", True):
        alpha = fit_discrete(xs, xmin)[0]
    else:
        alpha = 1 + len(xs) / sum(math.log(x / xmin) for x in xs)
    return [corrected(fx, e, alpha, len(xs))]


@measure("gt_plfit_loglik", "gt_plfit_loglik_small")
def _plfit_loglik(fx, e):
    xmin = float(e.get("xmin", 2.0))
    xs = fitted_tail(fx, xmin)
    alpha = corrected(fx, e, alpha_discrete(xs, xmin), len(xs))
    return [alpha if math.isnan(alpha) else loglik_discrete(alpha, xs, xmin)]


@measure("gt_plfit_distance")
def _plfit_distance(fx, e):
    xmin = float(e.get("xmin", 2.0))
    return [fit_discrete(fitted_tail(fx, xmin), xmin)[2]]


@measure("gt_plfit_xmin", "gt_plfit_xmin_bounded")
def _plfit_xmin(fx, e):
    bound = e.get("alpha_max") or 0.0
    best = None
    values = sorted({x for x in degrees(fx) if x >= 1})
    for xmin in values:
        xs = above_xmin(fx, xmin)
        if len(set(xs)) < 2:  # every degree at the cut-off: no maximum (plfit_defined)
            continue
        alpha, _, d = fit_discrete(xs, xmin)
        if bound and alpha > bound:
            continue
        if best is None or d < best[0] - 1e-15:
            best = (d, xmin)
    if best is None:
        raise unit.Refused("no cut-off with two distinct degrees in its tail" + (" and an exponent in the bound" if bound else ""))
    return [float(best[1])]


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    name = fx.name
    ospec = v["oracles"]["definition"]
    if name in ospec.get("undefined_on", []):
        return None
    f = MEASURES.get(variant)
    if f is None:
        return None
    return f(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
