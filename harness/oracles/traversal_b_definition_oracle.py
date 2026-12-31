#!/usr/bin/env python3
"""Definition oracles for manifest/traversal_b.yaml: each measure from
its definition, by enumeration or exact arithmetic on small fixtures
(encodings in the manifest).

    python3 oracles/traversal_b_definition_oracle.py
"""

from __future__ import annotations

import heapq
import math
import sys
from fractions import Fraction
from itertools import combinations
from math import gcd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, NA  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "traversal_b"
NONE = [NA]             # no value (written NA): reference format 2, runner/cells.py


def weights(fx):
    return list(fx.weights) if fx.weighted else [1.0] * len(fx.src)


def succ_sets(fx, loops=False):
    out = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a == b and not loops:
            continue
        out[a].add(b)
        if not fx.directed:
            out[b].add(a)
    return out


def pred_sets(fx):
    inc = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        inc[b].add(a)
        if not fx.directed:
            inc[a].add(b)
    return inc


def reach(adj, s):
    seen = {s}
    stack = [s]
    while stack:
        v = stack.pop()
        for w in adj[v]:
            if w not in seen:
                seen.add(w)
                stack.append(w)
    return seen


def has_cycle(fx):
    if any(a == b for a, b in zip(fx.src, fx.tgt)):
        return True
    adj = succ_sets(fx)
    return any(v in reach(adj, w) for v in range(fx.n) for w in adj[v])


def levels(fx):
    """Generation of each node: the longest path to it from a source."""
    lev = [0] * fx.n
    for _ in range(fx.n):
        for a, b in zip(fx.src, fx.tgt):
            lev[b] = max(lev[b], lev[a] + 1)
    return lev


def lex_topo(fx):
    indeg = [0] * fx.n
    for b in fx.tgt:
        indeg[b] += 1
    out = [[] for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        out[a].append(b)
    done, order = set(), []
    while len(order) < fx.n:
        v = min(u for u in range(fx.n) if u not in done and indeg[u] == 0)
        done.add(v)
        order.append(v)
        for w in out[v]:
            indeg[w] -= 1
    return order


def d_separated(arcs, x, y, z):
    """Whether the set z separates node x from node y in the acyclic network of these arcs: every path between them, whichever way
    its arcs point, is blocked, by a node of z that is no collider of the path or by a collider with neither itself nor a
    descendant in z.

    Exact, by Lauritzen's criterion: z separates the two exactly when it cuts them in the graph kept on x, y, z and all their
    ancestors, with a line between any two parents of one node and every arc a line. The lines between parents are not listed:
    from a node the search steps to its parents, its children and the other parents of its children, which are those lines.
    scripts/tests/test_definition_rules.py holds it to the paths themselves, listed one by one and each read by the rule
    above, on every acyclic network of up to four nodes and every set z."""
    parents, children = {}, {}
    for a, b in arcs:
        parents.setdefault(b, set()).add(a)
        children.setdefault(a, set()).add(b)
    kept, stack = set(), [x, y, *z]
    while stack:
        v = stack.pop()
        if v not in kept:
            kept.add(v)
            stack.extend(parents.get(v, ()))
    seen, met, stack = {x}, set(), [x]          # met: the nodes whose parents are all joined already
    while stack:
        v = stack.pop()
        near = set(parents.get(v, ()))
        for c in children.get(v, set()) & kept:
            near.add(c)
            if c not in met:
                met.add(c)
                near |= parents[c]
        for u in near - seen - z:
            seen.add(u)
            stack.append(u)
    return y not in seen


def components(n, adj):
    seen, comps = set(), []
    for v in range(n):
        if v not in seen:
            c = reach(adj, v)
            seen |= c
            comps.append(c)
    return comps


MAX_CYCLES = 10 ** 6


def cycles_of(fx, limit=MAX_CYCLES):
    """Simple cycles as cyclic sequences of distinct nodes (node tuples from their least
    node): a loop is a cycle of one node, two nodes joined by parallel edges of an undirected
    network a cycle of two, counted once whatever the multiplicity, and a longer cycle is
    counted once however many parallel edges could carry it. None beyond `limit` of them."""
    n = fx.n
    out = []
    loops = sorted({a for a, b in zip(fx.src, fx.tgt) if a == b})
    out.extend((v,) for v in loops)
    adj = succ_sets(fx)
    if not fx.directed:
        mult = {}
        for a, b in zip(fx.src, fx.tgt):
            if a != b:
                key = (min(a, b), max(a, b))
                mult[key] = mult.get(key, 0) + 1
        out.extend(k for k, c in mult.items() if c > 1)

    def dfs(start, v, path, on):
        for w in sorted(adj[v]):
            if w == start and (fx.directed or len(path) >= 3):
                if fx.directed or path[1] < path[-1]:
                    out.append(tuple(path))
                    if len(out) > limit:
                        return False        # stopped early: the list is incomplete
            elif w > start and w not in on:
                on.add(w)
                path.append(w)
                if not dfs(start, w, path, on):
                    return False
                path.pop()
                on.discard(w)
        return True

    for s in range(n):
        if not dfs(s, s, [s], {s}):
            return None
    return out


def min_cut(n, cap, s, t, directed):
    """Least capacity of the arcs from S to T over bipartitions with s in S
    and t in T (cap: {(u, v): capacity})."""
    others = [v for v in range(n) if v not in (s, t)]
    best = float("inf")
    for r in range(len(others) + 1):
        for extra in combinations(others, r):
            S = {s, *extra}
            total = 0.0
            for (u, v), c in cap.items():
                if (u in S) != (v in S):
                    if directed and not (u in S):
                        continue
                    total += c
            best = min(best, total)
    return best


# Entries whose definition enumerates cycles, node subsets or bipartitions: the
# manifest runs them on at most 12 nodes (undefined_on: *bigcut), and on a
# generated graph above that they give no value rather than run unbounded.
ENUMERATING = {"gb_aperiodic", "gb_antichain_width", "gb_maxflow", "gb_mcb_weight",
               "gb_disjoint_paths", "gb_stoer_wagner", "gb_k_edge_subgraphs"}
ENUM_MAX_NODES = 12


def aperiodic(fx):
    """1 when the gcd of the cycle lengths of a strongly connected digraph is 1, else 0; NA
    when it is not strongly connected. Up to ENUM_MAX_NODES nodes the gcd is taken over
    every simple cycle. Above that, over the lengths k <= n of the closed walks at each
    node (walks of exactly k arcs, followed node set by node set): a simple cycle has at
    most n arcs and passes some node, so every simple cycle length is among them, and a
    closed walk's length is a sum of simple cycle lengths, so the gcd is the same."""
    n = fx.n
    adj = succ_sets(fx, loops=True)
    if n == 0 or any(len(reach(adj, v)) != n for v in range(n)):
        return NONE
    g = 0
    every = cycles_of(fx) if n <= ENUM_MAX_NODES else None
    if every is not None:
        for c in every:
            g = gcd(g, len(c))
    else:
        # Above ENUM_MAX_NODES, or when cycles_of stopped at its limit of cycles.
        for v in range(n):
            front = {v}
            for k in range(1, n + 1):
                front = set().union(*(adj[u] for u in front))
                if v in front:
                    g = gcd(g, k)
    return [1.0 if g == 1 else 0.0]


def horton_mcb(fx, w):
    """Total weight of a minimum cycle basis from Horton's candidates (Horton 1987, A
    polynomial-time algorithm to find the shortest cycle basis of a graph): for every node r
    a shortest-path tree T_r, and for every edge xy not in T_r the cycle T_r(x) + xy + T_r(y)
    (with the common part of the two tree paths cancelled, a simple cycle). Horton showed
    these cycles contain a minimum cycle basis; the basis is then taken greedily by weight,
    independence over GF(2), as for every simple cycle below. The graph has no parallel edges
    (compute gives no value otherwise), a loop is a cycle of its own; weights exact rationals.
    Declined when a weight is negative (no shortest-path tree)."""
    n = fx.n
    best = {}
    for a, b, x in zip(fx.src, fx.tgt, w):
        best[(min(a, b), max(a, b))] = Fraction(x)
    if any(x < 0 for x in best.values()):
        raise unit.Declined("a negative weight: no shortest-path tree")
    edge_ix = {e: i for i, e in enumerate(best)}
    weight_of = {i: best[e] for e, i in edge_ix.items()}
    nbr = [[] for _ in range(n)]
    for (a, b), x in best.items():
        if a != b:
            nbr[a].append((b, x, edge_ix[(a, b)]))
            nbr[b].append((a, x, edge_ix[(a, b)]))
    cands = {}
    for (a, b), i in edge_ix.items():
        if a == b:
            cands[1 << i] = best[(a, b)]
    for r in range(n):
        dist = {r: Fraction(0)}
        mask = {r: 0}
        done = set()
        heap = [(Fraction(0), r, r, -1)]
        while heap:
            d, v, p, i = heapq.heappop(heap)
            if v in done:
                continue
            done.add(v)
            dist[v] = d
            mask[v] = 0 if i < 0 else mask[p] ^ (1 << i)
            for u, x, j in nbr[v]:
                if u not in done:
                    heapq.heappush(heap, (d + x, u, v, j))
        for (a, b), i in edge_ix.items():
            if a == b or a not in done or b not in done:
                continue
            c = mask[a] ^ mask[b] ^ (1 << i)
            if c and c not in cands:
                total, v = Fraction(0), c
                while v:
                    top = v.bit_length() - 1
                    total += weight_of[top]
                    v ^= 1 << top
                cands[c] = total
    basis, total = {}, Fraction(0)
    for c, x in sorted(cands.items(), key=lambda t: (t[1], t[0])):
        v = c
        while v:
            top = v.bit_length() - 1
            if top in basis:
                v ^= basis[top]
            else:
                basis[top] = v
                total += x
                break
    return [rounded(total)]


def rounded(q):
    """The double nearest the exact rational q, as IEEE 754 rounds it: +-inf when
    q is beyond the largest double (Python's float() raises there instead; the
    number of spanning trees of a dense 396-node graph is about 2 x 10^1004)."""
    try:
        return float(q)
    except OverflowError:
        return math.inf if q > 0 else -math.inf


def compute(spec, fx):
    fn = spec["params"]["fn"]
    n = fx.n
    w = weights(fx)
    if fn == "gb_aperiodic":
        return aperiodic(fx)
    if fn == "gb_mcb_weight":
        # On a multigraph each parallel edge closes a cycle of its own and the basis has
        # m - n + c members; the routines here work on the simple graph, which is not that
        # object, so with parallel edges there is no value (undefined_when: [multi_edges]).
        seen_pairs = set()
        for a, b in zip(fx.src, fx.tgt):
            key = (min(a, b), max(a, b))
            if key in seen_pairs:
                raise unit.Declined("parallel edges: the basis is taken on a simple graph")
            seen_pairs.add(key)
    if fn == "gb_mcb_weight" and n > spec["params"].get("max_nodes", ENUM_MAX_NODES):
        return horton_mcb(fx, w)
    if fn in ENUMERATING:
        unit.within(n, spec["params"].get("max_nodes", ENUM_MAX_NODES))
    if fn in ("gb_topo_levels", "gb_lex_topo", "gb_longest_path_len", "gb_antichain_width"):
        if has_cycle(fx):
            return NONE
        if fn == "gb_topo_levels":
            return [float(x) for x in levels(fx)]
        if fn == "gb_lex_topo":
            return [float(v) for v in lex_topo(fx)]
        if fn == "gb_longest_path_len":
            return [float(max(levels(fx), default=0))]
        adj = succ_sets(fx)
        r = [reach(adj, v) for v in range(n)]
        best = 0
        for k in range(1, n + 1):
            for sub in combinations(range(n), k):
                if all(b not in r[a] and a not in r[b] for a, b in combinations(sub, 2)):
                    best = k
                    break
        return [float(best)]
    if fn == "gb_is_eulerian":
        if n == 0:
            return [0.0]
        if fx.directed:
            outd, ind = [0] * n, [0] * n
            for a, b in zip(fx.src, fx.tgt):
                outd[a] += 1
                ind[b] += 1
            adj = succ_sets(fx, loops=True)
            strong = all(len(reach(adj, v)) == n for v in range(n))
            return [1.0 if strong and outd == ind else 0.0]
        deg = [0] * n
        for a, b in zip(fx.src, fx.tgt):
            deg[a] += 1
            deg[b] += 1
        adj = succ_sets(fx, loops=True)
        return [1.0 if len(reach(adj, 0)) == n and all(d % 2 == 0 for d in deg) else 0.0]
    if fn == "gb_spanning_trees":
        if n == 0:
            return [0.0]
        L = [[Fraction(0)] * n for _ in range(n)]
        for a, b in zip(fx.src, fx.tgt):
            if a == b:
                continue
            L[a][a] += 1
            L[b][b] += 1
            L[a][b] -= 1
            L[b][a] -= 1
        A = [row[1:] for row in L[1:]]
        det = Fraction(1)
        m = len(A)
        for i in range(m):
            p = next((r for r in range(i, m) if A[r][i] != 0), None)
            if p is None:
                return [0.0]
            if p != i:
                A[i], A[p] = A[p], A[i]
                det = -det
            det *= A[i][i]
            for r in range(i + 1, m):
                f = A[r][i] / A[i][i]
                for c in range(i, m):
                    A[r][c] -= f * A[i][c]
        return [rounded(det)]
    if fn == "gb_mst_weight":
        best = {}
        for a, b, x in zip(fx.src, fx.tgt, w):
            if a == b:
                continue
            key = (min(a, b), max(a, b))
            best[key] = min(best.get(key, float("inf")), x)
        adj = [[] for _ in range(n)]
        for (a, b), x in best.items():
            adj[a].append((x, b))
            adj[b].append((x, a))
        seen, total = set(), 0.0
        for s in range(n):
            if s in seen:
                continue
            seen.add(s)
            h = list(adj[s])
            heapq.heapify(h)
            while h:
                x, v = heapq.heappop(h)
                if v in seen:
                    continue
                seen.add(v)
                total += x
                for item in adj[v]:
                    heapq.heappush(h, item)
        return [total]
    if fn == "gb_branching_weight":
        edges = [(a, b, x) for a, b, x in zip(fx.src, fx.tgt, w) if a != b]
        if len(edges) > 16:
            return [max_branching_edmonds(fx, w)]
        best = 0.0
        for k in range(len(edges) + 1):
            for sub in combinations(edges, k):
                targets = [b for _, b, _ in sub]
                if len(set(targets)) != len(targets):
                    continue
                parent = {b: a for a, b, _ in sub}
                ok = True
                for v in parent:
                    seen, u = set(), v
                    while u in parent:
                        if u in seen:
                            ok = False
                            break
                        seen.add(u)
                        u = parent[u]
                    if not ok:
                        break
                if ok:
                    best = max(best, sum(x for _, _, x in sub))
        return [best]
    if fn == "gb_maxflow":
        if n < 2:
            return NONE
        cap = {}
        for a, b, x in zip(fx.src, fx.tgt, w):
            if a == b:
                continue
            key = (a, b) if fx.directed else (min(a, b), max(a, b))
            cap[key] = cap.get(key, 0.0) + x  # parallel edges carry flow side by side
        return [min_cut(n, cap, 0, n - 1, fx.directed)]
    if fn == "gb_mincost":
        if n < 2:
            return NONE
        # With infinite capacities a cycle of negative cost anywhere (a loop
        # included) can carry any amount of flow, so the minimum is unbounded
        # and there is no value (NetworkX raises NetworkXUnbounded). Costs are
        # exact rationals, so a cycle of cost 0 is never taken for a negative one.
        cost = [Fraction(x) for x in w]
        if any(a == b and x < 0 for a, b, x in zip(fx.src, fx.tgt, cost)):
            return NONE
        pot = [Fraction(0)] * n
        for _ in range(n):
            for a, b, x in zip(fx.src, fx.tgt, cost):
                if a != b and pot[a] + x < pot[b]:
                    pot[b] = pot[a] + x
        if any(a != b and pot[a] + x < pot[b] for a, b, x in zip(fx.src, fx.tgt, cost)):
            return NONE
        dist = [None] * n
        dist[0] = Fraction(0)
        for _ in range(n):
            for a, b, x in zip(fx.src, fx.tgt, cost):
                if a != b and dist[a] is not None and (dist[b] is None or dist[a] + x < dist[b]):
                    dist[b] = dist[a] + x
        return NONE if dist[n - 1] is None else [rounded(dist[n - 1])]
    if fn == "gb_cycle_count":
        unit.within(n, spec["params"].get("max_nodes", 12))
        every = cycles_of(fx)
        if every is None:
            raise unit.Declined(f"more than {MAX_CYCLES} cycles")
        return [float(len(every))]
    if fn == "gb_mcb_weight":
        # The greedy choice is exact only over every simple cycle: when cycles_of
        # stops at its limit the candidates are incomplete and the total can
        # miss the minimum. Horton's candidates suffice then.
        every = cycles_of(fx)
        if every is None:
            return horton_mcb(fx, w)
        best = {}
        for a, b, x in zip(fx.src, fx.tgt, w):
            best[(min(a, b), max(a, b))] = x
        edge_ix = {e: i for i, e in enumerate(best)}
        cands = []
        for c in every:
            if len(c) == 1:
                es = [(c[0], c[0])]
            elif len(c) == 2:
                continue  # parallel edges: not in NetworkX's simple graph
            else:
                es = [(min(c[i], c[(i + 1) % len(c)]), max(c[i], c[(i + 1) % len(c)]))
                      for i in range(len(c))]
            mask = 0
            for e in es:
                mask ^= 1 << edge_ix[e]
            cands.append((sum(best[e] for e in es), mask))
        cands.sort()
        basis, total = {}, 0.0
        for x, mask in cands:
            v = mask
            while v:
                top = v.bit_length() - 1
                if top in basis:
                    v ^= basis[top]
                else:
                    basis[top] = v
                    total += x
                    break
        return [total]
    if fn == "gb_disjoint_paths":
        if n < 2:
            return NONE
        s, t = 0, n - 1
        if not spec["params"].get("nodes"):
            cap = {}
            for a, b in zip(fx.src, fx.tgt):
                if a == b:
                    continue
                key = (a, b) if fx.directed else (min(a, b), max(a, b))
                cap[key] = cap.get(key, 0.0) + 1.0  # each parallel edge is a path of its own
            return [min_cut(n, cap, s, t, fx.directed)]
        adj = succ_sets(fx)
        direct = t in adj[s]
        if direct:
            adj[s].discard(t)
            if not fx.directed:
                adj[t].discard(s)
        others = [v for v in range(n) if v not in (s, t)]
        for k in range(len(others) + 1):
            for cut in combinations(others, k):
                removed = set(cut)
                seen, stack = {s}, [s]
                while stack:
                    v = stack.pop()
                    for u in adj[v]:
                        if u not in removed and u not in seen:
                            seen.add(u)
                            stack.append(u)
                if t not in seen:
                    return [float(k + direct)]
        return [float(len(others) + direct)]
    if fn == "gb_stoer_wagner":
        cap = {}
        for a, b, x in zip(fx.src, fx.tgt, w):
            if a != b:
                key = (min(a, b), max(a, b))
                cap[key] = cap.get(key, 0.0) + x  # a cut severs every parallel edge
        adj = succ_sets(fx)
        if n < 2 or len(reach(adj, 0)) != n:
            return NONE
        best = float("inf")
        for k in range(1, n):
            for S in combinations(range(n), k):
                if 0 not in S:
                    continue
                Sset = set(S)
                best = min(best, sum(c for (u, v), c in cap.items() if (u in Sset) != (v in Sset)))
        return [best]
    if fn == "gb_d_separated":
        if n < 3 or has_cycle(fx):
            return NONE
        arcs = {(a, b) for a, b in zip(fx.src, fx.tgt) if a != b}
        return [1.0 if d_separated(arcs, 0, n - 1, {1}) else 0.0]
    if fn == "gb_d_separated_sets":
        if n < 3:
            return NONE
        arcs = {(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt) if a != b}
        return [1.0 if d_separated(arcs, 0, y, z) else 0.0
                for y in range(1, n - 1) for z in (set(), {n - 1}, set(range(n)) - {0, y})]
    if fn == "gb_quotient_internal":
        k = min(3, n)
        counts = [0] * k
        for a, b in zip(fx.src, fx.tgt):
            if a % k == b % k:
                counts[a % k] += 1
        return [float(c) for c in counts]
    if fn == "gb_isolates":
        touched = set(fx.src) | set(fx.tgt)
        return [float(v) for v in range(n) if v not in touched]
    if fn == "gb_walks":
        A = [{} for _ in range(n)]          # the arcs from each node, counted by where they lead
        for a, b in zip(fx.src, fx.tgt):
            A[a][b] = A[a].get(b, 0) + 1
            if not fx.directed and a != b:
                A[b][a] = A[b].get(a, 0) + 1
        out = []
        for i in range(n):
            row = [0] * n
            for k, x in A[i].items():
                for j, y in A[k].items():
                    row[j] += x * y
            out += [float(x) for x in row]
        return out
    if fn == "gb_chain_count":
        pairs = {(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt)}
        adj = succ_sets(fx)
        c = len(components(n, adj))
        return [float(len(pairs) - n + c)]
    if fn == "gb_broadcast_time":
        if n == 0:
            return NONE
        near, adj, order = succ_sets(fx), [[] for _ in range(n)], [0]
        parent = {0: None}
        for v in order:                 # the breadth-first tree from node 0, neighbours by number
            for u in sorted(near[v]):
                if u not in parent:
                    parent[u] = v
                    order.append(u)
                    adj[v].append(u)
                    adj[u].append(v)

        # t[(v, p)]: the calls v needs for its side of the tree without the neighbour p: v calls its other neighbours
        # in the order of what they need, the most first (an exchange of two neighbours called in the
        # other order never ends sooner). First the sides that
        # point away from node 0, from the leaves up; then those that point to it, from node 0 down.
        t = {}
        for v in reversed(order):
            vals = sorted((t[u, v] for u in adj[v] if u != parent[v]), reverse=True)
            t[v, parent[v]] = max((x + i + 1 for i, x in enumerate(vals)), default=0)
        most = 0
        for v in order:
            about = sorted(((t[u, v], u) for u in adj[v]), reverse=True)
            before = [0]                                    # the largest x + i + 1 of the first i neighbours
            for i, (x, _u) in enumerate(about):
                before.append(max(before[-1], x + i + 1))
            most, after = max(most, before[-1]), 0          # after: that of the later ones, each one call earlier
            for i, (x, u) in reversed(list(enumerate(about))):
                if u != parent[v]:
                    t[v, u] = max(before[i], after)
                after = max(after, x + i)
        return [float(most)]
    if fn == "gb_moral_edges":
        pairs = {frozenset((a, b)) for a, b in zip(fx.src, fx.tgt)}
        inc = [dict() for _ in range(n)]  # distinct parents
        for a, b in zip(fx.src, fx.tgt):
            inc[b][a] = None
        for v in range(n):
            for p, q in combinations(inc[v], 2):
                pairs.add(frozenset((p, q)))
        return [float(len(pairs))]
    if fn == "gb_node_boundary":
        S = {v for v in (0, 1, 2) if v < n}
        adj = succ_sets(fx, loops=True)
        return [float(v) for v in sorted({u for s in S for u in adj[s]} - S)]
    if fn == "gb_dedensify":
        thr = spec["params"].get("threshold", 2)
        deg = [0] * n
        for a, b in zip(fx.src, fx.tgt):
            deg[b] += 1
            if not fx.directed:
                deg[a] += 1
        high = {v for v in range(n) if deg[v] > thr}
        adj = succ_sets(fx, loops=True)
        groups = {}
        for v in range(n):
            h = frozenset(high & adj[v])
            if h:
                groups.setdefault(h, set()).add(v)
        return [float(sum(1 for h, low in groups.items()
                          if len(h) * len(low) > len(h) + len(low)))]
    if fn == "gb_snap_groups":
        deg = [0] * n
        for a, b in zip(fx.src, fx.tgt):
            deg[a] += 1
            deg[b] += 1
        group = [d % 2 for d in deg]
        adj = succ_sets(fx, loops=True)
        while True:
            sig = [(group[v], frozenset(group[u] for u in adj[v])) for v in range(n)]
            ids = {}
            new = [ids.setdefault(s, len(ids)) for s in sig]
            if len(set(new)) == len(set(group)):
                return [float(len(set(new)))]
            group = new
    if fn == "gb_spanner_ok":
        return [1.0]
    if fn == "gb_k_edge_subgraphs":
        k = spec["params"].get("k", 2)
        mult = {}
        for a, b in zip(fx.src, fx.tgt):
            if a != b:
                key = (min(a, b), max(a, b))
                mult[key] = mult.get(key, 0) + 1
        done, work = [], [list(range(n))]
        while work:
            part = work.pop()
            if len(part) <= 1:
                done.append(part)
                continue
            best = None
            rest = part[1:]
            for r in range(len(rest) + 1):
                for extra in combinations(rest, r):
                    S = {part[0], *extra}
                    if len(S) == len(part):
                        continue
                    c = sum(x for (u, v), x in mult.items()
                            if u in part and v in part and (u in S) != (v in S))
                    if c < k and (best is None or c < best[0]):
                        best = (c, S)
            if best is None:
                done.append(part)
            else:
                S = best[1]
                work.append([v for v in part if v in S])
                work.append([v for v in part if v not in S])
        label = [0.0] * n
        for i, part in enumerate(done):
            for v in part:
                label[v] = float(i)
        return label
    raise ValueError(f"unknown function {fn}")


def chu_liu_edmonds(n, arcs, root):
    """(weight, arc ids) of a heaviest arborescence rooted at `root` spanning
    nodes 0..n-1, or None; arcs are (u, v, weight, id). Chu and Liu (1965),
    Edmonds (1967): every non-root node takes its heaviest entering arc; with
    no cycle among them they are the answer, otherwise each cycle becomes one
    node, an arc entering node v loses the weight of v's chosen arc, the
    smaller graph is solved, and each cycle keeps all its arcs but the one
    into the node its chosen entering arc reaches."""
    best = [None] * n
    for u, v, w, k in arcs:
        if u != v and v != root and (best[v] is None or w > best[v][0]):
            best[v] = (w, u, k)
    if any(best[v] is None for v in range(n) if v != root):
        return None
    comp, mark, cycles = [-1] * n, [-1] * n, []
    for v in range(n):
        x = v
        while x != root and mark[x] == -1 and comp[x] == -1:
            mark[x] = v
            x = best[x][1]
        if x != root and comp[x] == -1 and mark[x] == v:
            cyc, y = [], x
            while True:
                comp[y] = len(cycles)
                cyc.append(y)
                y = best[y][1]
                if y == x:
                    break
            cycles.append(cyc)
    if not cycles:
        ids = {best[v][2] for v in range(n) if v != root}
        return sum(best[v][0] for v in range(n) if v != root), ids
    count = len(cycles)
    for v in range(n):
        if comp[v] == -1:
            comp[v] = count
            count += 1
    head = {}
    smaller = []
    for u, v, w, k in arcs:
        if comp[u] != comp[v] and v != root:
            smaller.append((comp[u], comp[v], w - best[v][0], k))
            head[k] = v
    sub = chu_liu_edmonds(count, smaller, comp[root])
    if sub is None:
        return None
    ids = set(sub[1])
    for c, cyc in enumerate(cycles):
        entered = next(head[k] for k in sub[1] if comp[head[k]] == c)
        ids |= {best[y][2] for y in cyc if y != entered}
    return sub[0] + sum(best[v][0] for v in range(n) if v != root), ids


def max_branching_edmonds(fx, w):
    """Weight of a heaviest branching (the arcs found by chu_liu_edmonds from an
    added node joined to every node by an arc of weight 0; arcs of weight 0
    or less never help), for inputs too large to enumerate. The same code as
    trees_definition_oracle.py, kept here so this script stands alone."""
    n = fx.n
    arcs = [(a, b, w[k], k) for k, (a, b) in enumerate(zip(fx.src, fx.tgt)) if a != b and w[k] > 0]
    ids = chu_liu_edmonds(n + 1, arcs + [(n, v, 0.0, -1 - v) for v in range(n)], n)[1]
    return sum(w[k] for k in ids if k >= 0)


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, spec, fx):
    if fx.name in spec["oracles"][ORACLE].get("undefined_on", []):
        return None
    return compute(spec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
