#!/usr/bin/env python3
"""Definition oracle for NetworkX's structural tests: domination by
checking every node, regularity and the s-metric from degrees,
tournaments by every pair and reachability by search, distance
regularity from all distances, perfection by searching every node subset
for an induced odd cycle of length at least 5 in the graph or its
complement (n <= 16), AT-freeness from the definition of an asteroidal
triple, and chordality by repeatedly removing simplicial nodes (Fulkerson
and Gross 1965), the treewidth from the largest clique by enumeration,
planarity by the path-addition algorithm of Demoucron, Malgrange and
Pertuiset (1964) on each biconnected block, the Kuratowski subgraph left by
NetworkX's edge-deletion order, the MCS-M chordal completion (Berry, Blair,
Heggernes and Peyton 2004), Guha and Khuller's greedy connected dominating
set, perfection above 16 nodes from bipartiteness or an odd hole found among
the induced paths, and the maximum locally
(2, l)-connected subgraph from Chung and Lu's definition by removing
failing edges until none fails.
Inputs and encodings: manifest/structure_nx.yaml.

    python3 oracles/structure_nx_definition_oracle.py
"""

from __future__ import annotations

import itertools
import math
import sys
from collections import deque
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, NA  # noqa: E402
import forced  # noqa: E402
import unit  # noqa: E402
from runner import optima  # noqa: E402

ORACLE = "definition"
AREA = "structure_nx"
MEASURES = {}
MAX_PERFECT = 16


def measure(name):
    def wrap(f):
        MEASURES[name] = f
        return f
    return wrap


def arcs(fx, directed):
    succ = {v: set() for v in range(fx.n)}
    pred = {v: set() for v in range(fx.n)}
    for a, b in zip(fx.src, fx.tgt):
        if a == b:
            continue
        succ[a].add(b)
        pred[b].add(a)
        if not directed:
            succ[b].add(a)
            pred[a].add(b)
    return succ, pred


@measure("st_dominating")
def _dom(fx, e):
    succ, _ = arcs(fx, fx.directed)

    def dominates(s):
        return all(v in s or any(v in succ[u] for u in s) for v in range(fx.n))

    return [int(dominates({v for v in range(fx.n) if v % 2 == 0})), int(dominates({0}))]


@measure("st_kl")
def _kl(fx, e):
    """Per edge of the simple graph (sorted), [kept with l = 2, kept with l = 3]
    in the maximum locally (2, l)-connected subgraph (Chung and Lu 2004): the
    largest edge set in which every edge's ends are joined by at least l
    edge-disjoint paths of length at most 2. Those paths are the edge itself
    and one path u - w - v per common neighbour w (two such paths share no
    edge), so an edge needs l - 1 common neighbours within the set; edges are
    removed until none fails (the subgraph is unique: the union of two
    locally (2, l)-connected edge sets is one)."""
    d = fx.directed
    edges = sorted({(a, b) if d else (min(a, b), max(a, b))
                    for a, b in zip(fx.src, fx.tgt) if a != b})

    def keep(need):
        h = set(edges)
        while True:
            succ = {v: set() for v in range(fx.n)}
            pred = {v: set() for v in range(fx.n)}
            for a, b in h:
                succ[a].add(b)
                pred[b].add(a)
                if not d:
                    succ[b].add(a)
                    pred[a].add(b)
            drop = {(a, b) for a, b in h if len((succ[a] & pred[b]) - {a, b}) < need - 1}
            if not drop:
                return h
            h -= drop

    two, three = keep(2), keep(3)
    return [(int(x in two), int(x in three)) for x in edges]


@measure("st_regular")
def _reg(fx, e):
    succ, pred = arcs(fx, fx.directed)
    if fx.directed:
        outs = [len(succ[v]) for v in range(fx.n)]
        ins = [len(pred[v]) for v in range(fx.n)]
        regular = len(set(outs)) <= 1 and len(set(ins)) <= 1
        deg = [outs[v] + ins[v] for v in range(fx.n)]
        edges = [(a, b) for a in range(fx.n) for b in succ[a]]
    else:
        deg = [len(succ[v]) for v in range(fx.n)]
        regular = len(set(deg)) <= 1
        edges = [(a, b) for a in range(fx.n) for b in succ[a] if a < b]
    return [int(regular), float(sum(deg[a] * deg[b] for a, b in edges))]


@measure("st_tournament")
def _tour(fx, e):
    succ, _ = arcs(fx, True)
    t = all((b in succ[a]) != (a in succ[b]) for a, b in itertools.combinations(range(fx.n), 2))
    if not t:
        return [0, NA]

    def reach(s):
        seen, stack = {s}, [s]
        while stack:
            for w in succ[stack.pop()]:
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        return seen

    return [1, int(all(len(reach(v)) == fx.n for v in range(fx.n)))]


def distances(fx):
    succ, _ = arcs(fx, False)
    d = []
    for s in range(fx.n):
        dist = {s: 0}
        q = deque([s])
        while q:
            v = q.popleft()
            for w in succ[v]:
                if w not in dist:
                    dist[w] = dist[v] + 1
                    q.append(w)
        d.append(dist)
    return succ, d


@measure("st_intersection")
def _ia(fx, e):
    succ, d = distances(fx)
    if fx.n == 0 or any(len(x) < fx.n for x in d) or len({len(succ[v]) for v in succ}) > 1:
        return [NA]         # not distance-regular: no intersection array
    diam = max(max(x.values()) for x in d)
    b, c = {}, {}
    for u in range(fx.n):
        for v in range(fx.n):
            i = d[u][v]
            bb = sum(1 for x in succ[v] if d[u][x] == i + 1)
            cc = sum(1 for x in succ[v] if d[u][x] == i - 1)
            if b.setdefault(i, bb) != bb or c.setdefault(i, cc) != cc:
                return [NA]
    return [b.get(j, 0) for j in range(diam)] + [c.get(j + 1, 0) for j in range(diam)]


def induced_odd_cycle(n, adj):
    for size in range(5, n + 1, 2):
        for sub in itertools.combinations(range(n), size):
            s = set(sub)
            if all(len(adj[v] & s) == 2 for v in sub):
                # 2-regular induced subgraph: a cycle if connected.
                seen, stack = {sub[0]}, [sub[0]]
                while stack:
                    for w in adj[stack.pop()] & s:
                        if w not in seen:
                            seen.add(w)
                            stack.append(w)
                if len(seen) == size:
                    return True
    return False


def two_colourable(adj):
    side = {}
    for r in sorted(adj):
        if r in side:
            continue
        side[r] = 0
        stack = [r]
        while stack:
            x = stack.pop()
            for y in adj[x]:
                if y not in side:
                    side[y] = 1 - side[x]
                    stack.append(y)
                elif side[y] == side[x]:
                    return False
    return True


def odd_hole_witness(adj, longest=7):
    """An induced cycle of odd length 5 .. longest, or None: induced paths
    grown from their least node through larger nodes, each new node adjacent
    to the path's last node only (and to its first when it closes the cycle)."""
    def grow(path):
        last = path[-1]
        for w in sorted(adj[last]):
            if w <= path[0] or w in path or any(w in adj[p] for p in path[1:-1]):
                continue
            size = len(path) + 1
            if len(path) >= 2 and path[0] in adj[w]:
                if size >= 5 and size % 2 == 1:
                    return path + [w]
                continue
            if size < longest:
                found = grow(path + [w])
                if found:
                    return found
        return None

    for s in sorted(adj):
        found = grow([s])
        if found:
            return found
    return None


@measure("st_perfect")
def _perf(fx, e):
    """Perfect exactly when neither the graph nor its complement has an
    induced odd cycle of length at least 5 (the strong perfect graph theorem,
    Chudnovsky, Robertson, Seymour and Thomas 2006): every node subset is
    searched up to 16 nodes; above that a bipartite graph is perfect (Konig
    1916) and a graph or complement with such a cycle among its induced
    paths of up to 7 nodes is not; otherwise no value."""
    succ, _ = arcs(fx, False)
    comp = {v: set(range(fx.n)) - succ[v] - {v} for v in range(fx.n)}
    if fx.n <= MAX_PERFECT:
        return [int(not induced_odd_cycle(fx.n, succ) and not induced_odd_cycle(fx.n, comp))]
    if two_colourable(succ):
        return [1]
    if odd_hole_witness(succ) or odd_hole_witness(comp):
        return [0]
    raise unit.Declined(f"more than {MAX_PERFECT} nodes, not bipartite and no short odd hole found")


@measure("st_at_free")
def _at(fx, e):
    succ, _ = arcs(fx, False)

    def connected_avoiding(x, y, z):
        blocked = succ[z] | {z}
        if x in blocked or y in blocked:
            return False
        seen, stack = {x}, [x]
        while stack:
            for w in succ[stack.pop()]:
                if w not in seen and w not in blocked:
                    seen.add(w)
                    stack.append(w)
        return y in seen

    for a, b, c in itertools.combinations(range(fx.n), 3):
        if b in succ[a] or c in succ[a] or c in succ[b]:
            continue
        if connected_avoiding(a, b, c) and connected_avoiding(a, c, b) and connected_avoiding(b, c, a):
            return [0]
    return [1]


def is_chordal(succ):
    """Chordal exactly when simplicial nodes can be removed until none is left."""
    alive = set(succ)
    while alive:
        simplicial = next((v for v in sorted(alive)
                           if all(b in succ[a] for a, b in itertools.combinations(succ[v] & alive, 2))), None)
        if simplicial is None:
            return False
        alive.remove(simplicial)
    return True


@measure("st_chordal")
def _ch(fx, e):
    succ, _ = arcs(fx, False)
    if not is_chordal(succ):
        return [0, NA]
    best = 0

    def grow(c, cand):
        nonlocal best
        best = max(best, len(c))
        for w in sorted(cand):
            if not c or w > c[-1]:
                grow(c + [w], cand & succ[w])

    grow([], set(range(fx.n)))
    return [1, best - 1]


def blocks(n, adj):
    """Edge sets of the biconnected blocks (Hopcroft and Tarjan 1973)."""
    sys.setrecursionlimit(max(10000, 4 * n))
    disc, low, stack, out = {}, {}, [], []
    t = [0]

    def dfs(v, parent):
        disc[v] = low[v] = t[0]
        t[0] += 1
        for w in sorted(adj[v]):
            if w == parent:
                continue
            if w not in disc:
                stack.append((v, w))
                dfs(w, v)
                low[v] = min(low[v], low[w])
                if low[w] >= disc[v]:
                    block = []
                    while True:
                        e = stack.pop()
                        block.append(e)
                        if e == (v, w):
                            break
                    out.append(block)
            elif disc[w] < disc[v]:
                stack.append((v, w))
                low[v] = min(low[v], disc[w])

    for v in range(n):
        if v not in disc:
            dfs(v, None)
    return out


def block_planar(edges):
    adj = {}
    for u, v in edges:
        adj.setdefault(u, set()).add(v)
        adj.setdefault(v, set()).add(u)
    nv, ne = len(adj), len(edges)
    if ne <= 3:
        return True
    if ne > 3 * nv - 6:
        return False
    # A cycle: a path back to the start found by search from any edge.
    u0 = min(adj)
    v0 = min(adj[u0])
    prev = {v0: None}
    queue = deque([v0])
    while u0 not in prev:
        x = queue.popleft()
        for y in sorted(adj[x]):
            if y not in prev and not (x == v0 and y == u0):
                prev[y] = x
                queue.append(y)
    cycle = []
    x = u0
    while x is not None:
        cycle.append(x)
        x = prev[x]
    faces = [list(cycle), list(cycle)]
    hv = set(cycle)
    he = {frozenset(e) for e in zip(cycle, cycle[1:] + cycle[:1])}
    while len(he) < ne:
        frags = []
        for u, v in edges:
            if frozenset((u, v)) not in he and u in hv and v in hv:
                frags.append(({u, v}, [u, v]))
        seen = set()
        for s in sorted(adj):
            if s in hv or s in seen:
                continue
            comp, att, q = {s}, set(), [s]
            while q:
                x = q.pop()
                for y in adj[x]:
                    if y in hv:
                        att.add(y)
                    elif y not in comp:
                        comp.add(y)
                        q.append(y)
            seen |= comp
            frags.append((att, comp))
        choice = None
        for att, body in frags:
            ok = [i for i, f in enumerate(faces) if att <= set(f)]
            if not ok:
                return False
            if choice is None or len(ok) == 1:
                choice = (att, body, ok[0])
                if len(ok) == 1:
                    break
        att, body, fi = choice
        if isinstance(body, list):
            path = body
        else:
            a = min(att)
            prev = {a: None}
            q = deque([a])
            end = None
            while end is None:
                x = q.popleft()
                for y in sorted(adj[x]):
                    if x != a and y in att and y != a:
                        prev.setdefault(y, x)
                        end = y
                        break
                    if y in body and y not in prev:
                        prev[y] = x
                        q.append(y)
            path = []
            x = end
            while x is not None:
                path.append(x)
                x = prev[x]
            path.reverse()
        f = faces.pop(fi)
        a, b = path[0], path[-1]
        i = f.index(a)
        rot = f[i:] + f[:i]
        k = rot.index(b)
        arc1, arc2 = rot[:k + 1], rot[k:] + [a]
        inner = path[1:-1]
        faces.append(arc1 + inner[::-1])
        faces.append(arc2 + inner)
        hv |= set(path)
        he |= {frozenset(e) for e in zip(path, path[1:])}
    return True


@measure("st_planar")
def _planar(fx, e):
    succ, _ = arcs(fx, False)
    return [int(all(block_planar(b) for b in blocks(fx.n, succ)))]


@measure("st_kuratowski")
def _kur(fx, e):
    return [NA if _planar(fx, e)[0] else 1]


def planar_pairs(n, pairs):
    adj = {v: set() for v in range(n)}
    for a, b in pairs:
        adj[a].add(b)
        adj[b].add(a)
    return all(block_planar(b) for b in blocks(n, adj))


def kuratowski_by_deletion(n, order):
    """The edges left by deleting, in the given order, every edge whose
    deletion leaves the graph nonplanar; None when the graph is planar.
    What is left is nonplanar and every edge of it is needed, so it is a
    subdivision of K5 or K3,3 (Kuratowski 1930); which one depends only on
    the order, not on the planarity test. A simple graph with n >= 3 nodes and
    more than 3n - 6 edges is nonplanar (Euler), so no test runs there."""
    pairs = sorted(set(order))
    if planar_pairs(n, pairs):
        return None
    left = set(pairs)
    for p in order:
        left.discard(p)
        if (n < 3 or len(left) <= 3 * n - 6) and planar_pairs(n, sorted(left)):
            left.add(p)
    return sorted(left)


@measure("st_counterexample")
def _counterexample(fx, e):
    """NetworkX's deletion order on the graph built from its sorted edges:
    the edges (u, v), u < v, in lexicographic order."""
    k = kuratowski_by_deletion(fx.n, sorted({(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt) if a != b}))
    return [NA] if k is None else [x for p in k for x in p]


@measure("st_fill")
def _fill(fx, e):
    """MCS-M (Berry, Blair, Heggernes and Peyton 2004): number the nodes from n
    down to 1, each time the unnumbered node z of largest weight (the first in
    node order on ties); every unnumbered y adjacent to z, or joined to z by a
    path whose inner nodes are unnumbered with weight below y's, gains one
    (after the step) and, when not adjacent, the fill edge zy. A chordal graph
    is returned as it is, every node numbered 0 (NetworkX's convention).
    Rows: the number of fill edges, then each node's number."""
    succ, _ = arcs(fx, False)
    if is_chordal(succ):
        return [0] + [0] * fx.n
    weight = {v: 0 for v in range(fx.n)}
    alpha, unnumbered, fill = {}, list(range(fx.n)), set()
    for i in range(fx.n, 0, -1):
        z = max(unnumbered, key=lambda v: weight[v])
        unnumbered.remove(z)
        alpha[z] = i
        gain = []
        for y in unnumbered:
            if z in succ[y]:
                gain.append(y)
                continue
            inner = {x for x in unnumbered if weight[x] < weight[y]}
            seen, stack, joined = {y}, [y], False
            while stack and not joined:
                for t in succ[stack.pop()]:
                    if t == z:
                        joined = True
                        break
                    if t in inner and t not in seen:
                        seen.add(t)
                        stack.append(t)
            if joined:
                gain.append(y)
                fill.add(frozenset((y, z)))
        for y in gain:
            weight[y] += 1
    return [len(fill)] + [alpha[v] for v in range(fx.n)]


@measure("st_cds")
def _cds(fx, e):
    """Guha and Khuller's (1998) greedy connected dominating set: start from
    a node of largest degree (the first in node order), which sees its
    neighbours; repeatedly add the seen node, not yet added, with the most
    unseen neighbours (the first seen on ties), which sees them (in node
    order). -1 when the graph is disconnected."""
    succ, _ = arcs(fx, False)
    if fx.n == 0:
        return []
    seen, stack = {0}, [0]
    while stack:
        for y in succ[stack.pop()]:
            if y not in seen:
                seen.add(y)
                stack.append(y)
    if len(seen) < fx.n:
        return [NA]
    if fx.n == 1:
        return [0]
    root = max(range(fx.n), key=lambda v: len(succ[v]))
    unseen = set(range(fx.n)) - {root}
    first_seen = {root: 0}
    pool, chosen = [root], set()
    while unseen:
        u = max(pool, key=lambda v: (len(succ[v] & unseen), -first_seen[v]))
        pool.remove(u)
        for v in sorted(succ[u] & unseen):
            unseen.remove(v)
            first_seen[v] = len(first_seen)
            pool.append(v)
        chosen.add(u)
    return sorted(chosen)


@measure("st_embedding_euler")
def _euler(fx, e):
    return [1 if _planar(fx, e)[0] else NA]


def simple_weighted(fx, keep=min):
    """The pairs joined by an edge, and of each pair the least weight of its parallel edges, or what `keep` says."""
    kept = {}
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a != b:
            p, w = (min(a, b), max(a, b)), fx.weights[i] if fx.weights else 1.0
            kept[p] = keep(kept[p], w) if p in kept else w
    pairs = sorted(kept)
    return pairs, [kept[p] for p in pairs]


def edge_program(n, pairs, cost, node_lb, node_ub, total=None):
    """Integer program over edge indicators: minimize cost . x with each
    node's chosen degree in [node_lb, node_ub] (and the edge count fixed
    when total is given). None if infeasible."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint
    from milp_proved import milp

    if not pairs:
        ok = node_lb <= 0 and (total is None or total == 0)
        return (0.0, 0) if ok else None
    a = np.zeros((n, len(pairs)))
    for j, (u, v) in enumerate(pairs):
        a[u, j] = a[v, j] = 1
    cons = [LinearConstraint(a, lb=node_lb, ub=node_ub)]
    if total is not None:
        cons.append(LinearConstraint(np.ones((1, len(pairs))), lb=total, ub=total))
    # HiGHS stops 1e-6 from the best total, and by itself also at 1e-4 of it: no relative gap, and costs of up to 1e6
    # (the longest total is a number of edges where every cost is 1)
    most = max(map(abs, cost))
    res = milp(np.array(cost, dtype=float) * (1e6 / most if most else 1), constraints=cons, integrality=np.ones(len(pairs)),
               bounds=Bounds(0, 1), options={"mip_rel_gap": 0})
    if res.status not in (0, 2):
        raise RuntimeError(f"HiGHS: {res.message}")
    if res.status == 2:
        return None
    x = [round(v) for v in res.x]
    return sum(c * xi for c, xi in zip(cost, x)), sum(x)


SEEN = Fraction(1, 10**10)      # of a total: what the integer program may leave of it open


def least_of_size(n, pairs, weights, size):
    """The least total weight of a matching of `size` edges. A constant added to every weight adds the same to each such
    matching, so the weights are counted from the least one, and an edge that alone weighs more than the best matching found
    is in no better one: it is left out and the rest solved again, until the total stays. Without that, weights over many
    orders of magnitude leave a total that the solver's tolerance does not see.

    What the solver leaves open is still a share of the largest cost, and the total can be small beside it: with the ties
    0-1 and 2-3 of weight 5, 1-2 and 0-3 of weight 1 and 0-2 of weight 1e16, the heaviest matching of two ties weighs 10, no
    such matching holds 0-2, every other tie lacks 1e16 to it, and the program gave 2. So the total counts where what is
    left open (2e-6 of the costs with the largest at 1e6, and 1e-12 of the total: milp_proved.closed) is at most SEEN of
    it, or less than the least by which two totals can differ. Else the ties of the least and of the largest weight that are in no matching of this size are left out, and the
    rest is solved again; where none is, there is no value."""
    kept = list(zip(pairs, (Fraction(w) for w in weights)))
    while True:
        found = least_once(n, kept, size)
        if found is None:
            return None
        total, left_open = found
        # the weights are multiples of one number, the largest of which each is a multiple, and so are the totals: two that
        # differ, differ by that much. It is the network's own unit: with a power of two in its place (the denominator of
        # the doubles), ties of 0.1, -0.1, 0.2, -0.2, 0.3 and -0.3 on four nodes were declined, and of 1 to -3 answered.
        below = math.lcm(*(w.denominator for _p, w in kept))
        if left_open <= SEEN * abs(total) or left_open * below < math.gcd(*(int(w * below) for _p, w in kept)) \
                or not any(w for _p, w in kept):
            return float(total)
        ends = {min(w for _p, w in kept), max(w for _p, w in kept)}
        gone = [(p, w) for p, w in kept if w in ends and edge_program(
            n, rest := [q for q, _w in kept if not set(q) & set(p)], [0.0] * len(rest), 0, 1, total=size - 1) is None]
        if not gone:
            raise unit.Declined("the integer program leaves more of the weight of a matching of the most pairs open than 1e-10 of it")
        kept = [x for x in kept if x not in gone]


def least_once(n, kept, size):
    """(the least total weight of a matching of `size` of the edges `kept`, what the solver may have left open of it), None
    without such a matching."""
    base = min((w for _p, w in kept), default=Fraction(0))
    left, best, left_open = [(p, w - base) for p, w in kept], None, None
    while True:
        cost = [w for _p, w in left]
        found = edge_program(n, [p for p, _w in left], cost, 0, 1, total=size)
        if found is None:
            return None if best is None else (best + size * base, left_open)
        # the best total is no further below the one found, and so below an earlier one that is no larger
        left_open = (2 * max(cost, default=Fraction(0)) + found[0]) / 10**12
        if best is not None and found[0] >= best:
            return best + size * base, left_open
        best = found[0]
        fewer = [(p, w) for p, w in left if w <= best]
        if len(fewer) == len(left):
            return best + size * base, left_open
        left = fewer


@measure("st_mwm")
def _mwm(fx, e):
    # Of parallel edges a matching of largest weight takes the heaviest, one of least weight the lightest.
    pairs, w = simple_weighted(fx, max)
    least = simple_weighted(fx, min)[1]
    # Maximum weight: edges of non-positive weight never help.
    best, size = edge_program(fx.n, pairs, [-x for x in w], 0, 1)
    best = -best
    # The size of a maximum-weight matching is not unique when zero-weight
    # edges or ties exist (edges 6-0 of weight 7 against 3-0 and 11-6 of
    # weights 2 and 5): report it only when every maximum-weight matching
    # has the same size, else NaN (not published; the entry is `partial`).
    card = edge_program(fx.n, pairs, [-1.0] * len(pairs), 0, 1)[1]
    sizes = []
    for k in range(card + 1):
        r = edge_program(fx.n, pairs, [-x for x in w], 0, 1, total=k)
        if r is not None and abs(-r[0] - best) <= 1e-9 * abs(best):
            sizes.append(k)
    if len(sizes) > 1:
        size = float("nan")
    hi, lo = -least_of_size(fx.n, pairs, [-x for x in w], card), least_of_size(fx.n, pairs, least, card)
    return [best, size, hi, card, lo, card]


@measure("st_kfactor")
def _kfactor(fx, e):
    if fx.n == 0:
        return [0, 0, 0]                # the graph itself: no node lacks an edge
    pairs, _ = simple_weighted(fx)
    # a k-factor has k / 2 edges for each node of a connected part, so with k odd no part has an odd number of nodes: there
    # the program is not asked, which would search long for what the count of ends rules out
    odd = any(len(c) % 2 for c in forced.components(neighbours(fx)))
    out = []
    for k in (1, 2, 3):
        r = None if k % 2 and odd else edge_program(fx.n, pairs, [0.0] * len(pairs), k, k)
        out.append(NA if r is None else k * fx.n // 2)
    return out


@measure("st_mwm_pairs_valid")
def _matchings_valid(fx, e):
    return [1, 1, 1]        # every network has such matchings, the empty one at least


@measure("st_kfactor_edges_valid")
def _factors_valid(fx, e):
    pairs, _ = simple_weighted(fx)
    # a part with an odd number of nodes has no 1-factor: every edge has two ends (the program would search for long)
    odd = any(len(c) % 2 for c in forced.components(neighbours(fx)))
    return [NA if k == 1 and odd or fx.n and edge_program(fx.n, pairs, [0.0] * len(pairs), k, k) is None else 1
            for k in (1, 2)]


@measure("st_edge_cover")
def _cover(fx, e):
    pairs, _ = simple_weighted(fx)
    if len({x for p in pairs for x in p}) < fx.n:
        return [NA]
    return [int(edge_program(fx.n, pairs, [1.0] * len(pairs), 1, len(pairs))[0])]


@measure("st_coloring_valid")
def _colouring_valid(fx, e):
    # Every colouring is proper by construction, and the equitable ones
    # equitable (Hajnal and Szemerédi 1970, `hajnal1970proof`): all checks
    # hold.
    return [1, 1, 1, 1, 1]


TRIADS = ("003", "012", "102", "021D", "021U", "021C", "111D", "111U", "030T",
          "030C", "201", "120D", "120U", "120C", "210", "300")


def triad_type(arc, a, b, c):
    """Holland and Leinhardt's type of the triad {a, b, c} from its dyads:
    M mutual, A asymmetric, N null, then the orientation of the asymmetric
    arcs (D: out of one node, U: into one node, C: a path or cycle, T:
    transitive)."""
    pairs = [(a, b), (a, c), (b, c)]
    mutual = [p for p in pairs if arc(*p) and arc(p[1], p[0])]
    asym = [(x, y) if arc(x, y) else (y, x) for x, y in pairs
            if arc(x, y) != arc(y, x)]
    m, s = len(mutual), len(asym)
    name = f"{m}{s}{3 - m - s}"
    if name in ("003", "012", "102", "201", "210", "300"):
        return name
    if name == "021":
        (x1, y1), (x2, y2) = asym
        if x1 == x2:
            return "021D"
        if y1 == y2:
            return "021U"
        return "021C"
    if name == "111":
        (x, y), = asym
        shared = set(mutual[0])
        return "111D" if y in shared else "111U"
    if name == "030":
        outs = [x for x, _ in asym]
        return "030C" if len(set(outs)) == 3 else "030T"
    # 120: one mutual dyad {p, q}, the third node r joined to both.
    (p, q), = mutual
    r = ({a, b, c} - {p, q}).pop()
    to_r = sum(1 for x, y in asym if y == r)
    if to_r == 0:
        return "120D"
    if to_r == 2:
        return "120U"
    return "120C"


@measure("st_triads")
def _triads(fx, e):
    """The triads with a node in the subset, by type. Those with two tied pairs or three are met at each node with two
    neighbours (three tied pairs at three nodes: counted at the least) and typed one by one. With one tied pair, the third node is any that
    neither end is tied to; the type is that of the pair. The rest of all triads have no tie."""
    arcs = {(a, b) for a, b in zip(fx.src, fx.tgt) if a != b}
    near = [set() for _ in range(fx.n)]
    for a, b in arcs:
        near[a].add(b)
        near[b].add(a)

    def arc(x, y):
        return (x, y) in arcs

    subsets = [set(range(fx.n)), {v for v in range(fx.n) if v % 2 == 0}, {0} & set(range(fx.n))]
    out = [dict.fromkeys(TRIADS, 0) for _ in subsets]
    for v in range(fx.n):
        for x, y in itertools.combinations(sorted(near[v]), 2):
            if v < x or y not in near[x]:
                kind = triad_type(arc, v, x, y)
                for subset, counts in zip(subsets, out):
                    counts[kind] += not subset.isdisjoint((v, x, y))
        for x in near[v]:
            if v < x:
                kind, either = "102" if arc(v, x) and arc(x, v) else "012", near[v] | near[x]
                for subset, counts in zip(subsets, out):
                    counts[kind] += (fx.n if v in subset or x in subset else len(subset)) \
                        - (len(either) if v in subset or x in subset else len(either & subset))
    for subset, counts in zip(subsets, out):
        counts["003"] = math.comb(fx.n, 3) - math.comb(fx.n - len(subset), 3) - sum(counts.values())
    return [counts[t] for counts in out for t in TRIADS]


def _rank(n, edges):
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    r = 0
    for u, v in edges:
        a, b = find(u), find(v)
        if a != b:
            parent[a] = b
            r += 1
    return r


@measure("st_polynomials")
def _polys(fx, e):
    from math import comb

    edges, _ = simple_weighted(fx)
    if len(edges) > 20:
        raise unit.Refused("a limit of this script: the sum over edge subsets is not run above 20 edges")
    n = fx.n
    # Chromatic: Whitney's expansion, the sum over edge subsets A of
    # (-1)^|A| x^c(A) with c(A) = n - r(A) components
    # (`whitney1932logical`).
    chrom = [0] * (n + 1)
    full = _rank(n, edges)
    ranks = []
    for mask in range(1 << len(edges)):
        sub = [edges[i] for i in range(len(edges)) if mask >> i & 1]
        ra = _rank(n, sub)
        ranks.append((len(sub), ra))
        chrom[n - ra] += (-1) ** len(sub)
    while len(chrom) > 1 and chrom[-1] == 0:
        chrom.pop()
    # Tutte: sum over edge subsets of (x - 1)^(r(E) - r(A)) (y - 1)^(|A| - r(A)).
    poly = {}
    for size, ra in ranks:
        p_, q_ = full - ra, size - ra
        for i in range(p_ + 1):
            for j in range(q_ + 1):
                poly[(i, j)] = poly.get((i, j), 0) + comb(p_, i) * comb(q_, j) * (-1) ** (p_ - i + q_ - j)
    terms = sorted((i, j, c) for (i, j), c in poly.items() if c)
    return [len(chrom)] + chrom + [len(terms)] + [v for t in terms for v in t]


@measure("st_tsp_valid")
def _tsp_valid(fx, e):
    if fx.n == 0:
        return None                     # no walk
    edges, _ = simple_weighted(fx)
    seen, stack = {0}, [0]
    adj = {v: set() for v in range(fx.n)}
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
    while stack:
        v = stack.pop()
        for w in adj[v] - seen:
            seen.add(w)
            stack.append(w)
    if fx.n < 2 or len(seen) < fx.n:
        return [NA]         # no walk
    # A connected graph always has such walks; every check holds.
    return [1, 1, 1]


@measure("st_asteroidal_valid")
def _asteroidal_valid(fx, e):
    # Whether an asteroidal triple exists, by brute force (the entry's value is 1 when the
    # triple a tool returns is asteroidal, NA when it returns none).
    return [NA if _at(fx, e)[0] else 1]



@measure("st_fill_valid")
def _fill_valid(fx, e):
    # Every network has a minimal triangulation (take the edges between all pairs and leave out, one by one,
    # each whose loss keeps it chordal), and one that is chordal has itself alone: both checks hold for each.
    return [1, 1]


@measure("st_junction_valid")
def _junction_valid(fx, e):
    # A junction tree of a chordal completion is a clique tree: its cliques
    # are the completion's maximal cliques (covering every edge, none inside
    # another), each separator is the intersection of its two cliques, and
    # the cliques holding a node form a subtree (Lauritzen and Spiegelhalter
    # 1988; a maximum-weight spanning tree of the clique graph is one). The
    # completion asked for adds no tie that can be left out; every network
    # has such a one (st_fill_valid above), and a chordal network is its own.
    return [1, 1, 1, 1]


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


# The entries below carry NetworkX's own choices; here only where there is none to make (forced.py).

def neighbours(fx):
    return forced.simple(fx.n, fx.src, fx.tgt)


@measure("st_embedding")
def _embedding_forced(fx, e):
    rings = forced.rings(neighbours(fx), bool(_planar(fx, e)[0]), False)
    return [NA] if rings is None else [x for r in rings for x in [len(r)] + r]


@measure("st_asteroidal")
def _triple_forced(fx, e):
    t = forced.only_asteroidal_triple(neighbours(fx))
    return [NA] if t is None else list(t)


@measure("st_chordal_order")
def _chordal_forced(fx, e):
    """A chordal graph is its own smallest chordal completion: its maximal cliques, in any order."""
    if not forced.chordal(neighbours(fx)):
        raise forced.Open("not chordal: which ties complete it is open")
    return forced.maximal_cliques(neighbours(fx))


@measure("st_junction")
def _junction_forced(fx, e):
    if not forced.complete(neighbours(fx)):
        raise forced.Open("the order of the cliques, and the tree on them, is open")
    return [(0, *range(fx.n))]


@measure("st_coloring")
def _colouring_forced(fx, e):
    if fx.n != 1:
        raise forced.Open("which node takes which colour is open")
    return [0] * 5


@measure("st_kfactor_edges")
def _factor_forced(fx, e):
    out = []
    for k in (1, 2):
        f = forced.only_factor(neighbours(fx), k)
        out += [NA] if f is None else [len(f)] + [x for p in f for x in p]
    return out


@measure("st_mwm_pairs")
def _matchings_forced(fx, e):
    out = []
    # of most weight; of most pairs, then either way: of parallel edges the heaviest counts, and for the least weight the lightest
    for key, keep in ((lambda x: (x,), max), (lambda x: (1, x), max), (lambda x: (1, -x), min)):
        pairs, weights = simple_weighted(fx, keep)
        w = dict(zip(pairs, forced.whole(weights)))
        m = forced.only_best_matching(neighbours(fx), w, key)
        out += [len(m)] + [x for p in m for x in p]
    return out


@measure("st_tsp")
def _walks_forced(fx, e):
    if fx.n > 1 and len(forced.components(neighbours(fx))) == 1:
        raise forced.Open("where a walk starts, and which way round it goes, is open")
    return [NA]


@measure("st_hampath_valid")
def _path_valid(fx, e):
    return [1]          # a path that meets every node once, or none where there is none: true of every right answer


@measure("st_hampath")
def _tournament_path(fx, e):
    """The one Hamiltonian path of a tournament that has one (Redei 1934: their number is odd)."""
    succ, _ = arcs(fx, True)
    if any((b in succ[a]) == (a in succ[b]) for a in range(fx.n) for b in range(a)):
        raise forced.Open("not a tournament: the procedure promises no path")
    paths = optima.hamiltonian_paths([succ[v] for v in range(fx.n)])
    if paths is None or len(paths) != 1:
        raise forced.Open("the tournament has several Hamiltonian paths" if paths else "not decided: the search was cut short")
    return list(paths[0])



def cell(variant, v, fx):
    f = MEASURES.get(v["params"]["fn"])
    return f(fx, v["params"]) if f else None


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
