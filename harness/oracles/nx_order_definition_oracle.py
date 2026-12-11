#!/usr/bin/env python3
"""Definition oracle for group C's NetworkX-ordered results (see
the candidate's adapter): triangles by enumerating node triples of the
simple undirected graph, and flow hierarchy from strongly connected
components found by mutual reachability. The ordered results (Kosaraju,
biconnected component edges, label spreading) are compared with NetworkX
only, whose order they reproduce.

    python3 oracles/nx_order_definition_oracle.py
"""

from __future__ import annotations

import itertools
import math
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import (DEFINITION_VERSION, applies, fixture_names, load_area,  # noqa: E402
                    load_fixture, write_values, write_version)

ORACLE = "definition"


def prominent_undefined(fx, k):
    """Inputs on which NetworkX's prominent_group has no answer."""
    if fx.n < k + 2:
        return True
    if not fx.directed:
        return False
    fwd = [set() for _ in range(fx.n)]
    rev = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        fwd[a].add(b)
        rev[b].add(a)
    for adj in (fwd, rev):
        seen, stack = {0}, [0]
        while stack:
            for w in adj[stack.pop()]:
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        if len(seen) < fx.n:
            return True
    return False


def triangles(fx):
    adj = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    t = [0] * fx.n
    for a, b, c in itertools.combinations(range(fx.n), 3):
        if b in adj[a] and c in adj[a] and c in adj[b]:
            t[a] += 1
            t[b] += 1
            t[c] += 1
    return t


def flow_hierarchy(fx, weighted):
    if not fx.src:
        return [-999.0]
    n = fx.n
    reach = [[False] * n for _ in range(n)]
    for i in range(n):
        reach[i][i] = True
    for a, b in zip(fx.src, fx.tgt):
        reach[a][b] = True
    for k in range(n):
        for i in range(n):
            if reach[i][k]:
                for j in range(n):
                    if reach[k][j]:
                        reach[i][j] = True
    inner = total = Fraction(0)
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = Fraction(fx.weights[i]) if weighted else Fraction(1)
        total += w
        if reach[a][b] and reach[b][a]:
            inner += w
    return [float(1 - inner / total)]


def directed_clustering(fx, weighted):
    n = fx.n
    succ = [dict() for _ in range(n)]
    pred = [dict() for _ in range(n)]
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = fx.weights[i] if weighted else 1.0
        if a != b and b not in succ[a]:
            succ[a][b] = w
            pred[b][a] = w
    top = max(fx.weights) if weighted and fx.src else 1.0

    def wt(u, v):
        return succ[u][v] / top

    out = []
    for i in range(n):
        P, S = set(pred[i]), set(succ[i])
        t = 0.0
        # Every directed triangle i, j, k: each ordered choice of j (as a
        # predecessor and as a successor) and k (in P or S, and adjacent to
        # j either way).
        for j, jin in [(j, True) for j in P] + [(j, False) for j in S]:
            wij = wt(j, i) if jin else wt(i, j)
            for k, kin in [(k, True) for k in pred[j]] + [(k, False) for k in succ[j]]:
                wjk = wt(k, j) if kin else wt(j, k)
                for kk, ki in ((k in P, True), (k in S, False)):
                    if kk:
                        wik = wt(k, i) if ki else wt(i, k)
                        t += (wij * wik * wjk) ** (1 / 3) if weighted else 1.0
        dt, db = len(P) + len(S), len(P & S)
        out.append(0.0 if t == 0 else t / ((dt * (dt - 1) - 2 * db) * 2))
    return out


def successor_transitivity(fx):
    succ = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            succ[a].add(b)
    tri = sum(len(succ[v] & succ[w]) for v in range(fx.n) for w in succ[v])
    con = sum(len(s) * (len(s) - 1) for s in succ)
    return [0.0 if tri == 0 else tri / con]


def node_reciprocity(fx):
    succ = [set() for _ in range(fx.n)]
    pred = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        succ[a].add(b)
        pred[b].add(a)
    out = []
    for v in range(fx.n):
        tot = len(succ[v]) + len(pred[v])
        out.append(-999.0 if tot == 0 else float(Fraction(2 * len(succ[v] & pred[v]), tot)))
    return out


def prominent_value(fx, k):
    """Largest normalized group betweenness over all k-node groups, from
    shortest-path counts (breadth-first; parallel arcs and loops do not
    change them) with exact fractions."""
    if prominent_undefined(fx, k):
        return [-999.0]
    n = fx.n
    adj = [[] for _ in range(n)]
    for a, b in zip(fx.src, fx.tgt):
        if a == b:
            continue
        adj[a].append(b)
        if not fx.directed:
            adj[b].append(a)
    adj = [sorted(set(r)) for r in adj]
    searches = []
    for s in range(n):
        dist = {s: 0}
        order = [s]
        for v in order:
            for w in adj[v]:
                if w not in dist:
                    dist[w] = dist[v] + 1
                    order.append(w)
        sigma = dict.fromkeys(order, 0)
        sigma[s] = 1
        for v in order:
            for w in adj[v]:
                if dist[w] == dist[v] + 1:
                    sigma[w] += sigma[v]
        searches.append((dist, order, sigma))
    best = Fraction(0)
    for group in itertools.combinations(range(n), k):
        inside = set(group)
        total = Fraction(0)
        for s in range(n):
            if s in inside:
                continue
            dist, order, sigma = searches[s]
            avoid = dict.fromkeys(order, 0)
            avoid[s] = 1
            for v in order:
                if v in inside:
                    continue
                for w in adj[v]:
                    if dist[w] == dist[v] + 1:
                        avoid[w] += avoid[v]
            for t in order:
                if t != s and t not in inside:
                    total += Fraction(sigma[t] - avoid[t], sigma[t])
        best = max(best, total)
    value = best / ((n - k) * (n - k - 1))
    return [float(f"{float(value):.2f}")]


def first_seen_lists(n, arcs):
    """Neighbour lists in the order of each neighbour's first arc."""
    out = [[] for _ in range(n)]
    for a, b in arcs:
        if b not in out[a]:
            out[a].append(b)
    return out


def dfs_finish(n, nbrs):
    """Finish order of a depth-first search with roots 0..n-1 and neighbours
    in list order."""
    seen, order = set(), []
    for root in range(n):
        if root in seen:
            continue
        seen.add(root)
        stack = [(root, iter(nbrs[root]))]
        while stack:
            v, it = stack[-1]
            for w in it:
                if w not in seen:
                    seen.add(w)
                    stack.append((w, iter(nbrs[w])))
                    break
            else:
                stack.pop()
                order.append(v)
    return order


def kosaraju_order(fx):
    """Strong components (mutual reachability), ordered as NetworkX's
    kosaraju_strongly_connected_components yields them: by decreasing latest
    finish time, over the component's nodes, of a depth-first search of the
    reversed graph (predecessors in the order of their first arc)."""
    n = fx.n
    arcs = list(zip(fx.src, fx.tgt))
    succ = first_seen_lists(n, arcs)
    pred = first_seen_lists(n, [(b, a) for a, b in arcs])
    finish = {v: i for i, v in enumerate(dfs_finish(n, pred))}

    def reach(v):
        seen, stack = {v}, [v]
        while stack:
            for w in succ[stack.pop()]:
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        return seen
    r = [reach(v) for v in range(n)]
    comps = {frozenset(w for w in r[v] if v in r[w]) for v in range(n)}
    ranked = sorted(comps, key=lambda c: -max(finish[v] for v in c))
    return [tuple(sorted(c)) for c in ranked]


def biconnected_order(fx):
    """Biconnected components as edge lists, in the order NetworkX's
    biconnected_component_edges yields them: a depth-first search (roots
    0..n-1, neighbours in the order of their first edge) closes a component
    when it finishes a child c of p with low(c) >= disc(p), the component
    being the edges met since the tree edge (p, c). A tree edge is written
    (parent, child), any other edge (later-discovered end, earlier end), a
    self-loop (v, v) once, and loops at a search root are never closed into
    a component."""
    n = fx.n
    arcs = []
    for a, b in zip(fx.src, fx.tgt):
        arcs += [(a, b), (b, a)] if a != b else [(a, a)]
    nbrs = first_seen_lists(n, arcs)
    disc, low, out = {}, {}, []
    for root in range(n):
        if root in disc:
            continue
        disc[root] = low[root] = len(disc)
        edges, at = [], {}
        stack = [(root, root, iter(nbrs[root]))]
        while stack:
            gp, p, it = stack[-1]
            c = next(it, None)
            if c is not None:
                if c == gp:
                    continue
                if c in disc:
                    if disc[c] <= disc[p]:
                        low[p] = min(low[p], disc[c])
                        at[p, c] = len(edges)
                        edges.append((p, c))
                else:
                    disc[c] = low[c] = len(disc)
                    at[p, c] = len(edges)
                    edges.append((p, c))
                    stack.append((p, c, iter(nbrs[c])))
                continue
            stack.pop()
            if not stack:
                break
            if len(stack) == 1 or low[p] >= disc[gp]:
                i = at[gp, p]
                out.append(tuple(sorted(u * n + v for u, v in edges[i:])))
                del edges[i:]
            if len(stack) > 1:
                low[gp] = min(low[gp], low[p])
    return out


def label_spreading(fx, e, rel=1e-9):
    """The published label propagation F <- P F + B from F = 0, run max_iter
    times; seeds are the nodes v % 4 == 0 with class (v // 4) % 3. Harmonic:
    P = D^-1 A with the seed rows zeroed and B = 1 at each seed's class, in
    exact rational arithmetic. Local and global consistency: P = alpha
    D^-1/2 A D^-1/2 and B = 1 - alpha at each seed's class. A is the summed
    adjacency (a self-loop once on the diagonal), degrees are its column sums
    (0 read as 1). Each node takes the class of its largest score, the first
    class if all are zero, and -1 where another class is within rel of it."""
    from fractions import Fraction
    n = fx.n
    exact = e.get("method") != "consistency"
    zero = Fraction(0) if exact else 0.0
    A = [[zero] * n for _ in range(n)]
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = fx.weights[i] if e.get("weighted") and fx.weights else 1
        w = Fraction(w) if exact else float(w)
        A[a][b] += w
        if a != b:
            A[b][a] += w
    deg = [sum(A[i][j] for i in range(n)) or (Fraction(1) if exact else 1.0) for j in range(n)]
    seeds = {v: (v // 4) % 3 for v in range(0, n, 4)}
    classes = sorted(set(seeds.values()))
    k = len(classes)
    B = [[zero] * k for _ in range(n)]
    if exact:
        P = [[A[i][j] / deg[i] for j in range(n)] for i in range(n)]
        for v, c in seeds.items():
            P[v] = [zero] * n
            B[v][classes.index(c)] = Fraction(1)
    else:
        alpha = e.get("alpha", 0.99)
        P = [[alpha * A[i][j] / math.sqrt(deg[i]) / math.sqrt(deg[j]) for j in range(n)] for i in range(n)]
        for v, c in seeds.items():
            B[v][classes.index(c)] = 1 - alpha
    F = [[zero] * k for _ in range(n)]
    for _ in range(e.get("max_iter", 30)):
        F = [[sum(P[i][j] * F[j][c] for j in range(n) if P[i][j]) + B[i][c] for c in range(k)]
             for i in range(n)]
    out = []
    for v in range(n):
        top = max(F[v])
        best = F[v].index(top)
        tied = top > 0 and sum(1 for x in F[v] if abs(x - top) <= rel * top) > 1
        out.append(-1.0 if tied else float(classes[best]))
    return out


def main() -> None:
    spec = load_area("nx_order")
    count = 0
    for name in fixture_names():
        fx = load_fixture(name)
        for variant, v in spec.items():
            if ORACLE not in v["oracles"] or not applies(v, fx):
                continue
            e = v["params"]
            if e["fn"] == "nxo_triangles":
                vals = triangles(fx)
            elif e["fn"] == "nxo_flow_hierarchy":
                vals = flow_hierarchy(fx, bool(e.get("weighted")))
            elif e["fn"] == "nxo_directed_clustering":
                vals = directed_clustering(fx, bool(e.get("weighted")))
            elif e["fn"] == "nxo_successor_transitivity":
                vals = successor_transitivity(fx)
            elif e["fn"] == "nxo_node_reciprocity":
                vals = node_reciprocity(fx)
            elif e["fn"] in ("nxo_kosaraju", "nxo_biconnected"):
                if "multi_edges" in fx.tags:
                    continue  # undefined_when multi_edges, as for NetworkX
                vals = (kosaraju_order if e["fn"] == "nxo_kosaraju" else biconnected_order)(fx)
            elif e["fn"] == "nxo_label_spreading":
                vals = label_spreading(fx, e)
            elif e["fn"] == "nxo_prominent":
                vals = prominent_value(fx, e.get("k", 2))
            else:
                continue
            write_values(ORACLE, name, variant, vals)
            count += 1
    write_version(ORACLE, DEFINITION_VERSION)
    print(f"definition (nx_order): wrote {count} golden files")


if __name__ == "__main__":
    main()
