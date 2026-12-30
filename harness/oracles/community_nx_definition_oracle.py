#!/usr/bin/env python3
"""Definition oracle for NetworkX's community measures: edge betweenness in
exact rational arithmetic from shortest-path counts (Girvan-Newman and the
edge betweenness partition, removing a most central edge, the first in
edge order on exact ties), clique percolation from the cliques of k nodes joined when they
share k - 1, and modularity, overlapping modularity, and the partition counts
from their formulas, and the current-flow divisive partition followed
through every choice among exactly tied edges (written where every choice
ends at one partition). Kernighan-Lin, label propagation, and greedy
modularity are heuristics without a closed form and have no definition
oracle. Inputs and encodings: manifest/community_nx.yaml.

    python3 oracles/community_nx_definition_oracle.py
"""

from __future__ import annotations

import itertools
import math
import sys
from collections import deque
from fractions import Fraction
from pathlib import Path

import numpy as np  # loaded first: an entry before it can fill the memory the library needs

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, NA  # noqa: E402
import forced  # noqa: E402
import unit  # noqa: E402
from runner import objects  # noqa: E402

ORACLE = "definition"
AREA = "community_nx"
MEASURES = {}


def measure(name):
    def wrap(f):
        MEASURES[name] = f
        return f
    return wrap


def copy_rows(fx):
    """Undirected rows as NetworkX's to_undirected orders them, from the edges in G.edges() order of the simple graph
    (directed fixtures: arcs in successor order)."""
    adj = {v: {} for v in range(fx.n)}
    for a, b in zip(fx.src, fx.tgt):
        if a == b:
            continue
        adj[a][b] = True
        if not fx.directed:
            adj[b][a] = True
    edges, seen = [], set()
    for u in range(fx.n):
        for v in adj[u]:
            if fx.directed or v not in seen:
                edges.append((u, v))
        seen.add(u)
    rows = {v: [] for v in range(fx.n)}
    for u, v in edges:
        if v not in rows[u]:
            rows[u].append(v)
        if u not in rows[v]:
            rows[v].append(u)
    return rows


def edge_order(rows):
    out, seen = [], set()
    for u in sorted(rows):
        for v in rows[u]:
            if v not in seen:
                out.append((u, v))
        seen.add(u)
    return out


def betweenness(rows):
    """Exact edge betweenness: for every ordered pair (s, t), the share of
    shortest s-t paths through each edge (each unordered pair counted in
    both directions, as Brandes' sum over all sources gives)."""
    n = len(rows)
    bet = {}
    for s in range(n):
        dist = {s: 0}
        sigma = {s: 1}
        order = [s]
        q = deque([s])
        while q:
            v = q.popleft()
            for w in rows[v]:
                if w not in dist:
                    dist[w] = dist[v] + 1
                    sigma[w] = 0
                    q.append(w)
                    order.append(w)
                if dist[w] == dist[v] + 1:
                    sigma[w] += sigma[v]
        # Paths from s through edge (v, w): sigma_s(v) * (paths w -> t
        # continuing downward), accumulated by dependency.
        delta = {v: Fraction(0) for v in order}
        for w in reversed(order):
            for v in rows[w]:
                if dist.get(v) == dist[w] - 1:
                    c = Fraction(sigma[v], sigma[w]) * (1 + delta[w])
                    key = frozenset((v, w))
                    bet[key] = bet.get(key, Fraction(0)) + c
                    delta[v] += c
    return bet


def components(rows):
    n = len(rows)
    label = [-1] * n
    k = 0
    for s in range(n):
        if label[s] >= 0:
            continue
        label[s] = k
        stack = [s]
        while stack:
            v = stack.pop()
            for w in rows[v]:
                if label[w] < 0:
                    label[w] = k
                    stack.append(w)
        k += 1
    return label, k


def remove_central(rows):
    bet = betweenness(rows)
    best = None
    for u, v in edge_order(rows):
        b = bet.get(frozenset((u, v)), Fraction(0))
        if best is None or b > best[0]:
            best = (b, u, v)
    _, u, v = best
    rows[u].remove(v)
    rows[v].remove(u)


@measure("cnx_girvan_newman")
def _gn(fx, e):
    rows = copy_rows(fx)
    if not edge_order(rows):
        return [()] * fx.n
    levels = []
    while len(levels) < e["level"] and edge_order(rows):
        _, before = components(rows)
        while True:
            remove_central(rows)
            label, k = components(rows)
            if k > before:
                break
        levels.append(label)
    return [tuple(lv[v] for lv in levels) for v in range(fx.n)]


@measure("cnx_edge_betweenness")
def _ebp(fx, e):
    if e["k"] > fx.n:
        raise unit.Refused("fewer nodes than the sets asked for")
    rows = copy_rows(fx)
    while True:
        label, k = components(rows)
        if k >= e["k"]:
            return label
        remove_central(rows)


def k_cliques(n, adj, k):
    """Every clique of exactly k nodes, each as its increasing nodes."""
    out = []

    def grow(c):
        if len(c) == k:
            out.append(tuple(c))
            return
        for w in range(c[-1] + 1, n):
            if all(w in adj[u] for u in c):
                grow(c + [w])

    for v in range(n):
        grow([v])
    return out


@measure("cnx_k_clique")
def _kc(fx, e):
    """Clique percolation (Palla, Derenyi, Farkas and Vicsek 2005): two k-cliques are adjacent
    when they share k - 1 nodes, and a community is the union of the k-cliques of one connected
    class of that adjacency. (The same sets as the unions of the maximal cliques of at least k
    nodes chained by sharing k - 1 nodes, which this script formed until the dense real networks
    made the list of every clique too long: a maximal clique's k-cliques are all adjacent through
    one another, and two maximal cliques share k - 1 nodes exactly when a k-clique of one is
    adjacent to, or is, a k-clique of the other.)"""
    k = e["k"]
    adj = {v: set() for v in range(fx.n)}
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    cliques = k_cliques(fx.n, adj, k)
    parent = list(range(len(cliques)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    first = {}          # a set of k - 1 nodes -> the first k-clique seen that holds it
    for i, c in enumerate(cliques):
        for face in itertools.combinations(c, k - 1):
            j = first.setdefault(face, i)
            if j != i:
                parent[find(i)] = find(j)
    groups = {}
    for i, c in enumerate(cliques):
        groups.setdefault(find(i), set()).update(c)
    return sorted(tuple(sorted(g)) for g in groups.values())


def blocks(fx):
    return [3 * v // fx.n for v in range(fx.n)]


@measure("cnx_modularity_nx")
def _mod(fx, e):
    w = [Fraction(x) for x in fx.weights] if fx.weighted else [Fraction(1)] * len(fx.src)
    lab = blocks(fx)
    outd = [Fraction(0)] * fx.n
    ind = [Fraction(0)] * fx.n
    inside = {}
    for (a, b), x in zip(zip(fx.src, fx.tgt), w):
        outd[a] += x
        ind[b] += x
        if lab[a] == lab[b]:
            inside[lab[a]] = inside.get(lab[a], Fraction(0)) + x
    total = sum(outd)
    if total == 0:
        return [math.nan]       # shares of no edges: 0/0
    q = Fraction(0)
    for c in set(lab):
        members = [v for v in range(fx.n) if lab[v] == c]
        if fx.directed:
            so = sum(outd[v] for v in members)
            si = sum(ind[v] for v in members)
            q += inside.get(c, 0) / total - so * si / total ** 2
        else:
            d = sum(outd[v] + ind[v] for v in members)
            q += inside.get(c, 0) / (total) - d * d / (2 * total) ** 2
    return [float(q)]


@measure("cnx_overlapping")
def _om(fx, e):
    lab = blocks(fx)
    cover = [{v for v in range(fx.n) if lab[v] == k} for k in range(3)]
    cover = [c for c in cover if c] + [set(range(min(3, fx.n)))]
    s = [sum(1 for c in cover if v in c) for v in range(fx.n)]
    edges = {frozenset((a, b)) for a, b in zip(fx.src, fx.tgt) if a != b}
    deg = [0] * fx.n
    for edge in edges:
        for v in edge:
            deg[v] += 1
    dsum = sum(deg)
    if dsum == 0:
        return [math.nan]
    total = Fraction(0)
    for c in cover:
        lt = sum(Fraction(1, s[a] * s[b]) for a, b in (tuple(x) for x in edges)
                 if a in c and b in c)
        kt = sum(Fraction(deg[v], s[v]) for v in c)
        total += 2 * lt / dsum - (kt / dsum) ** 2
    return [float(total)]


@measure("cnx_partition_counts")
def _pc(fx, e):
    lab = blocks(fx)
    pairs = list(zip(fx.src, fx.tgt))
    intra = sum(1 for a, b in pairs if lab[a] == lab[b])
    cross = {(a, b) if fx.directed else frozenset((a, b)) for a, b in pairs if lab[a] != lab[b]}
    non = 0
    for a in range(fx.n):
        for b in range(fx.n):
            if a == b or lab[a] == lab[b] or (not fx.directed and b < a):
                continue
            key = (a, b) if fx.directed else frozenset((a, b))
            if key not in cross:
                non += 1
    return [(intra, len(cross), non)]


def lukes_by_sizes(n, edges, cap):
    """The same optimum by the subtree-size recursion: best[v][s] is the largest number of edges
    kept in v's subtree when v's own component there has s nodes (1 <= s <= cap); a child's edge is
    either cut (its subtree's best at any size) or kept (sizes added, one more edge). Exact, in
    O(n cap^2); scripts/tests/test_lukes_sizes.py checks it against the enumeration on random
    trees."""
    adj = [[] for _ in range(n)]
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)
    order, parent, seen = [], [-1] * n, [False] * n
    stack, seen[0] = [0], True
    while stack:
        v = stack.pop()
        order.append(v)
        for u in adj[v]:
            if not seen[u]:
                seen[u], parent[u] = True, v
                stack.append(u)
    neg = -1
    best = [None] * n
    for v in reversed(order):
        cur = [neg] * (cap + 1)
        cur[1] = 0
        for c in adj[v]:
            if c == parent[v]:
                continue
            bc = best[c]
            cut = max(bc[1:])
            nxt = [neg] * (cap + 1)
            for s in range(1, cap + 1):
                if cur[s] < 0:
                    continue
                nxt[s] = max(nxt[s], cur[s] + cut)
                for t in range(1, cap + 1 - s):
                    if bc[t] >= 0:
                        nxt[s + t] = max(nxt[s + t], cur[s] + bc[t] + 1)
            cur = nxt
        best[v] = cur
    return max(best[0][1:])


@measure("cnx_lukes")
def _lukes(fx, e):
    edges = sorted({(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt) if a != b})
    n = fx.n
    if n == 0 or len(edges) != n - 1:
        return [NA]
    # Connected? (a forest with n - 1 edges is a tree)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in edges:
        parent[find(a)] = find(b)
    if len({find(v) for v in range(n)}) != 1:
        return [NA]
    # Optimum: keep a set of edges whose components have at most max_size
    # nodes, as many as possible (unit weights), by enumeration for small
    # trees, else by the subtree-size recursion on the edge count.
    if len(edges) > 20:
        return [(lukes_by_sizes(n, edges, e["max_size"]), 1)]
    best = 0
    for mask in range(1 << len(edges)):
        kept = [edges[i] for i in range(len(edges)) if mask >> i & 1]
        if len(kept) <= best:
            continue
        parent = list(range(n))
        for a, b in kept:
            parent[find(a)] = find(b)
        sizes = {}
        for v in range(n):
            r = find(v)
            sizes[r] = sizes.get(r, 0) + 1
        if max(sizes.values()) <= e["max_size"]:
            best = len(kept)
    return [(best, 1)]



@measure("cnx_seeded_labels_valid")
def _seeded_valid(fx, e):
    # Asynchronous label propagation stops only when every node holds a most
    # frequent label among its neighbours (Raghavan et al. 2007); fast label
    # propagation keeps that invariant for every node out of its queue
    # (Traag and Subelj 2023); fluid communities keep k non-empty
    # communities on a connected graph (Pares et al. 2018).
    # The answer itself is checked by the runner (runner/objects.py
    # seeded_labels_valid): these are the values a correct answer gets.
    rows = copy_rows(fx)
    seen, stack = {0}, [0]
    while stack and fx.n:
        for y in rows[stack.pop()]:
            if y not in seen:
                seen.add(y)
                stack.append(y)
    return [1, 1, 1 if fx.n and len(seen) == fx.n else NA]



@measure("cnx_louvain_seeded_valid")
def _louvain_seeded_valid(fx, e):
    # The Louvain method moves a node only for a positive modularity gain and
    # merges whole communities (Blondel et al. 2008), so it returns a
    # partition whose modularity is at least that of the singletons; without
    # edges it returns the singletons themselves, and modularity is 0 / 0.
    # The runner checks the answer (runner/objects.py louvain_partition).
    return [1, 1 if any(a != b for a, b in zip(fx.src, fx.tgt)) else NA]



@measure("cnx_leiden_seeded_valid")
def _leiden_seeded_valid(fx, e):
    # Leiden's refinement merges a node only into a refined community it is
    # joined to, so every community it returns is a connected partition
    # class (Traag, Waltman and van Eck 2019), for either quality function;
    # without edges, the singletons.
    # The runner checks the answer (runner/objects.py two_connected_partitions).
    return [1, 1, 1, 1]

# ---- Current-flow divisive partition ---------------------------------------------------------

CF_NEAR = 1e-7        # floating scores within this share of the largest are compared exactly
CF_STATES = 5000      # edge sets followed before the search over tied choices gives up
CF_EXACT_WORK = 2e10  # exact comparisons allowed: the sum of n^3 (n + tied edges) over the components solved exactly
CF_FLOAT_WORK = 1e9   # floating-point scoring allowed: the sum of n^3 + m n over the components scored
CF_NODES = 200        # no search above this many nodes


def cf_components(n, edges):
    adj = {v: [] for v in range(n)}
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    seen, out = set(), []
    for s in range(n):
        if s in seen:
            continue
        seen.add(s)
        comp, stack = [s], [s]
        while stack:
            for y in adj[stack.pop()]:
                if y not in seen:
                    seen.add(y)
                    comp.append(y)
                    stack.append(y)
        out.append(sorted(comp))
    return out


def cf_float_scores(nodes, edges):
    """Current-flow betweenness of each edge of one connected component, in floating point: with
    C a generalized inverse of the Laplacian (here the inverse of the Laplacian without the
    first node's row and column, bordered with zeros), the unit current from s to t puts
    (C[u, s] - C[v, s]) - (C[u, t] - C[v, t]) through the edge u-v, and the score is half the sum
    of its absolute value over the pairs s < t (Brandes and Fleischer 2005, not normalized).
    With the row r = C[u, .] - C[v, .] sorted decreasing, that sum is
    sum_i r_(i) (n + 1 - 2 i)."""
    idx = {v: i for i, v in enumerate(nodes)}
    n = len(nodes)
    lap = np.zeros((n, n))
    us = np.array([idx[u] for u, _ in edges])
    vs = np.array([idx[v] for _, v in edges])
    np.add.at(lap, (us, us), 1.0)
    np.add.at(lap, (vs, vs), 1.0)
    np.add.at(lap, (us, vs), -1.0)
    np.add.at(lap, (vs, us), -1.0)
    c = np.zeros((n, n))
    c[1:, 1:] = np.linalg.inv(lap[1:, 1:])
    rows = -np.sort(-(c[us] - c[vs]), axis=1)
    weights = (n + 1 - 2.0 * np.arange(1, n + 1)) / 2.0
    return dict(zip(edges, (rows @ weights).tolist()))


def cf_exact_scores(nodes, edges, wanted):
    """The exact scores (rationals) of the edges `wanted` of one connected component. For the
    edge u-v the row r = C[u, .] - C[v, .] solves L r = e_u - e_v with the first node's entry
    fixed at 0 (C is symmetric), so the Laplacian without that node's row and column, bordered
    with one right-hand side per wanted edge, is brought to triangular form by fraction-free
    elimination in integers (Bareiss 1968: every division below is exact; the matrix is positive
    definite, so the pivots, its leading minors, are positive and no row exchange is needed),
    and each solution, times the determinant, follows by back substitution in integers."""
    idx = {v: i for i, v in enumerate(nodes)}
    n = len(nodes) - 1
    a = [[0] * (n + len(wanted)) for _ in range(n)]
    for u, v in edges:
        i, j = idx[u] - 1, idx[v] - 1
        if i >= 0:
            a[i][i] += 1
        if j >= 0:
            a[j][j] += 1
        if i >= 0 and j >= 0:
            a[i][j] -= 1
            a[j][i] -= 1
    for c, (u, v) in enumerate(wanted):
        if idx[u] > 0:
            a[idx[u] - 1][n + c] += 1
        if idx[v] > 0:
            a[idx[v] - 1][n + c] -= 1
    prev = 1
    for col in range(n):
        pivot, prow = a[col][col], a[col]
        for r in range(col + 1, n):
            f = a[r][col]
            row = a[r]
            a[r] = [0] * (col + 1) + [(pivot * row[t] - f * prow[t]) // prev
                                      for t in range(col + 1, n + len(wanted))]
        prev = pivot
    # Back substitution in integers: prev is now the determinant D of the matrix, and by Cramer's
    # rule D times each solution is an integer, so every division is exact again and no value ever
    # leaves the integers.
    det, out, m = prev, {}, n + 1
    for c, e in enumerate(wanted):
        x = [0] * n
        for i in range(n - 1, -1, -1):
            row = a[i]
            x[i] = (det * row[n + c] - sum(row[t] * x[t] for t in range(i + 1, n) if row[t])) // row[i]
        r = sorted([0] + x, reverse=True)                 # the first node's 0 with the rest
        out[e] = Fraction(sum(y * (m + 1 - 2 * (i + 1)) for i, y in enumerate(r)), 2 * det)
    return out


def cf_outcomes(n, edges, k):
    """The partitions the divisive scheme can end at: from the connected components, remove an
    edge of largest current-flow betweenness (each component scored on its own) while there are
    fewer than k components. Where several edges have the largest score exactly, every choice is
    followed (an edge set reached twice is followed once), so the result covers every way to
    break the ties: one partition means the answer does not depend on the tie rule. The search
    stops at the second partition found (the answer is then not unique). Scores are compared in
    floating point unless they are within CF_NEAR (relative) of the largest, and then exactly;
    the floating-point error of a score on these sizes (below 1e-10 relative) is far inside
    that margin. None when the search is cut short: more than CF_STATES edge sets, or exact
    comparisons beyond CF_EXACT_WORK (the sum of n^3 (n + tied edges) over the components
    solved exactly: n^2 (n + tied edges) integer operations on numbers whose length grows
    with n), or scoring beyond CF_FLOAT_WORK: the answer is then not decided here. The limits
    count operations, not seconds, so the same graph is cut short on every machine or on none;
    on one thread they keep every graph the entry answers (up to CF_NODES nodes) under a minute
    (exact work costs 1 to 2 ns a unit, the most on 200 nodes with nearly every pair tied:
    36 s; scoring adds about 3 s)."""
    start = frozenset(edges)
    seen, stack, finals, cache = {start}, [start], set(), {}
    exact_work = float_work = 0
    while stack:
        cur = stack.pop()
        comps = cf_components(n, cur)
        if len(comps) >= k:
            finals.add(frozenset(frozenset(c) for c in comps))
            if len(finals) > 1:
                return finals
            continue
        where = {v: i for i, c in enumerate(comps) for v in c}
        by = [[] for _ in comps]
        for e in sorted(cur):
            by[where[e[0]]].append(e)
        score = {}
        for comp, es in zip(comps, by):
            if es:
                key = frozenset(es)
                if key not in cache:
                    if len(cache) >= 64:
                        cache.clear()
                    float_work += len(comp) ** 3 + len(es) * len(comp)
                    if float_work > CF_FLOAT_WORK:
                        return unit.nothing("the outcomes of tied removals are too many to list")
                    cache[key] = cf_float_scores(comp, es)
                score.update(cache[key])
        top = max(score.values())
        tied = sorted(e for e, x in score.items() if x >= top * (1 - CF_NEAR))
        if len(tied) > 1:
            exact = {}
            for i in sorted({where[e[0]] for e in tied}):
                wanted = [e for e in tied if where[e[0]] == i]
                exact_work += len(comps[i]) ** 3 * (len(comps[i]) + len(wanted))
                if exact_work > CF_EXACT_WORK:
                    return unit.nothing("the outcomes of tied removals are too many to list")
                exact.update(cf_exact_scores(comps[i], by[i], wanted))
            best = max(exact.values())
            tied = [e for e in tied if exact[e] == best]
        for e in tied:
            nxt = cur - {e}
            if nxt not in seen:
                if len(seen) >= CF_STATES:
                    return unit.nothing("the outcomes of tied removals are too many to list")
                seen.add(nxt)
                stack.append(nxt)
    return finals


@measure("cnx_current_flow")
def _cf(fx, e):
    if e["k"] > fx.n:
        raise unit.Refused("fewer nodes than the sets asked for")
    unit.within(fx.n, CF_NODES)
    edges = sorted({(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt) if a != b})
    if fx.n > e["k"] > 1 and 2 * len(edges) == fx.n * (fx.n - 1):
        # every pair joined: any renumbering of the nodes keeps the graph and moves a partition into k sets to another one
        raise unit.Declined("tied edges: several partitions fit the scheme, or the search was cut short")
    finals = cf_outcomes(fx.n, edges, e["k"])
    if finals is None or len(finals) != 1:
        raise unit.Declined("tied edges: several partitions fit the scheme, or the search was cut short")
    lab = [0] * fx.n
    for i, group in enumerate(sorted(sorted(g) for g in next(iter(finals)))):
        for v in group:
            lab[v] = i
    return lab


def _rows(values):
    return values


def simple_adj(fx):
    return objects.Graph(fx.n, fx.directed, [(a, b, 1) for a, b in zip(fx.src, fx.tgt)]).simple_adj()


def version() -> str:
    return DEFINITION_VERSION


# The answers of procedures with ties or draws, where these cannot change the partition (forced.py). The
# communities are numbered by their first node; the entries compare partitions.

def neighbours(fx):
    return forced.simple(fx.n, fx.src, fx.tgt)


@measure("cnx_greedy_modularity")
def _greedy_forced(fx, e):
    return forced.merges(neighbours(fx), e["resolution"])


@measure("cnx_naive_greedy_nx")
def _naive_forced(fx, e):
    return forced.merges(neighbours(fx), zero_is_open=False)


@measure("cnx_label_propagation")
def _propagation_forced(fx, e):
    return forced.label_propagation(neighbours(fx))


@measure("cnx_louvain_seeded")
def _louvain_forced(fx, e):
    return forced.one_quality(fx.n, fx.src, fx.tgt, fx.directed)


@measure("cnx_kernighan_lin")
def _kernighan_lin_forced(fx, e):
    """From the first floor(n / 2) nodes and the rest; a pair joined twice has the weight of its last line."""
    if fx.n < 2:
        raise unit.Declined("fewer than two nodes have no bisection")
    weights = forced.whole(fx.weights) if fx.weighted else [1] * len(fx.src)
    w = {(min(a, b), max(a, b)): x for a, b, x in zip(fx.src, fx.tgt, weights) if a != b}
    return forced.kernighan_lin(fx.n, w, set(range(fx.n // 2)))


@measure("cnx_kernighan_lin_valid")
def _kernighan_lin_valid(fx, e):
    """What every end of the method has (runner/objects.py kernighan_lin_valid)."""
    if fx.n < 2:
        raise unit.Declined("fewer than two nodes have no bisection")
    return [1, 1, 1]


@measure("cnx_leiden_seeded")
@measure("cnx_seeded_labels")
def _one_node(fx, e):
    """One node is one community, number 0; with more, the numbers themselves are the procedure's."""
    if fx.n != 1:
        raise forced.Open("the numbering of the communities is open")
    return [(0,) * (2 if e["fn"] == "cnx_leiden_seeded" else 3)]



def cell(variant, spec, fx):
    f, e = MEASURES.get(spec["params"]["fn"]), spec["params"]
    if (spec.get("object") or {}).get("check") == "girvan_newman":
        # a division some choice among tied edges gives (object check): true of every run of the method
        if fx.n < e.get("k", 0):
            raise unit.Refused("fewer nodes than the sets asked for")
        return [1]
    if e["fn"] in ("cnx_girvan_newman", "cnx_edge_betweenness") and fx.n >= e.get("k", 0) and \
            objects.only_division(simple_adj(fx), e.get("level"), e.get("k")) is None:
        return unit.nothing("tied edges, and the choice among them changes the partition")
    return f(fx, e) if f else None


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
