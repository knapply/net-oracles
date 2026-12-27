#!/usr/bin/env python3
"""Definition oracle for cycle bases, minimum cycle bases, simple and
chordless cycles, and girth.

From the definitions: the size of a cycle basis is m - n + c
(Kirchhoff); the weights of a minimum cycle basis come from Horton's
(1987) method (every cycle made of an edge and the two shortest paths from
some node to its ends, sorted by weight, kept greedily while independent
modulo 2), with every edge of the multigraph counted; simple cycles are
enumerated by depth-first search over paths whose first node is the
cycle's lowest (unbounded: small fixtures only; bounded in length: every
fixture), and chordless cycles are those among
them whose nodes induce exactly as many edges as the cycle is long (found by
the same search extending only induced paths, which lists the same cycles
without enumerating the others, and so ends on every fixture, unbounded too); the
girth is the least, over all edges u-v, of one plus the distance from v
back to u without that edge. Encodings:
manifest/cycles.yaml.

    python3 oracles/cycles_definition_oracle.py
"""

from __future__ import annotations

import heapq
import sys
from fractions import Fraction
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, NA, applies, sets_digest  # noqa: E402
import unit  # noqa: E402
from runner import objects  # noqa: E402

ORACLE = "definition"
AREA = "cycles"
ENUM_MAX_NODES = 15
MAX_CYCLES = 200_000       # of a collection without a bound on the length: a clique of 12 nodes has 60 million


def components(fx):
    parent = list(range(fx.n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in zip(fx.src, fx.tgt):
        parent[find(a)] = find(b)
    return len({find(v) for v in range(fx.n)})


def horton_weights(fx, weighted):
    n, m = fx.n, len(fx.src)
    w = list(fx.weights) if weighted and fx.weighted else [1.0] * m
    if any(x < 0 for x in w):
        # Horton's candidates are made of shortest paths, and an edge of negative weight, walked
        # there and back, is a negative cycle: no path is shortest, and the walk back along the
        # predecessors would go round it for ever.
        return unit.nothing("a negative weight: no shortest path, and the candidate cycles are made of them")
    # Each edge weighs the pair (w exactly, 2^e), added pairwise and compared
    # lexicographically: every strict comparison of the original totals is
    # kept, and the second part makes every path weight distinct (so shortest
    # paths are unique, as Horton's theorem assumes). A single number w * K +
    # 2^e kept the comparisons only for weights whose totals differ by 1 or
    # more, so near-equal fractional totals could be put in the wrong order.
    wp = [(Fraction(x), 1 << e) for e, x in enumerate(w)]
    zero = (Fraction(0), 0)
    adj = [[] for _ in range(n)]
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        adj[a].append((b, e))
        if a != b:
            adj[b].append((a, e))
    candidates = {}         # by the cycle's edges: the same cycle comes from many nodes
    for v in range(n):
        # Shortest path tree from v (Dijkstra, ties by node index).
        dist = {v: zero}
        via = {v: None}
        heap = [(zero, v)]
        done = set()
        while heap:
            d, x = heapq.heappop(heap)
            if x in done:
                continue
            done.add(x)
            for y, e in sorted(adj[x]):
                nd = (d[0] + wp[e][0], d[1] + wp[e][1])
                if y not in dist or nd < dist[y]:
                    dist[y] = nd
                    via[y] = (x, e)
                    heapq.heappush(heap, (nd, y))

        on_path = {v: 0}        # the edges of the path from v, as bits (a node's predecessor is settled first)
        for x in sorted(done, key=dist.__getitem__):
            if via[x] is not None:
                p, e = via[x]
                on_path[x] = on_path[p] | 1 << e
        for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
            if a not in dist or b not in dist:
                continue
            if (on_path[a] | on_path[b]) >> e & 1:
                continue
            bits = 1 << e ^ on_path[a] ^ on_path[b]
            if bits not in candidates:
                on = [x for x, bit in enumerate(reversed(bin(bits))) if bit == "1"]
                # the second part of the total, the sum of 2^x over the edges, is `bits` itself
                candidates[bits] = (sum((wp[x][0] for x in on), Fraction(0)), sum(w[x] for x in on))
    ranked = sorted((total, bits, weight) for bits, (total, weight) in candidates.items())
    need = m - n + components(fx)
    basis, chosen = {}, []
    for _, bits, weight in ranked:
        if len(chosen) == need:
            break
        v = bits
        while v:
            top = v.bit_length() - 1
            if top not in basis:
                basis[top] = v
                chosen.append(weight)
                break
            v ^= basis[top]
    return chosen


def all_cycles(fx, bound=None):
    """Node-sequence cycles of the multigraph, as NetworkX lists them."""
    n = fx.n
    succ = [set() for _ in range(n)]
    loops = set()
    mult = {}
    for a, b in zip(fx.src, fx.tgt):
        if a == b:
            loops.add(a)
            continue
        succ[a].add(b)
        if not fx.directed:
            succ[b].add(a)
        key = (a, b) if fx.directed else (min(a, b), max(a, b))
        mult[key] = mult.get(key, 0) + 1
    out = [(v,) for v in sorted(loops)]
    if bound == 1:
        return out
    if not fx.directed:
        out += [k for k, c in mult.items() if c > 1]
    for s in range(n):
        stack = [(s, [s])]
        while stack:
            v, path = stack.pop()
            for w in succ[v]:
                if w == s:
                    if fx.directed or len(path) >= 3:
                        if fx.directed or path[1] < path[-1]:
                            out.append(tuple(path))
                            if bound is None and len(out) > MAX_CYCLES:
                                raise unit.Declined(f"more than {MAX_CYCLES} cycles")
                elif w > s and w not in path and (bound is None or len(path) < bound):
                    stack.append((w, path + [w]))
    return out


def chordless_cycles(fx, bound=None):
    """The cycles of all_cycles(fx, bound) that are chordless, found without listing the others:
    every proper prefix of a chordless cycle, read from its first node, is an induced path (its
    nodes carry exactly its own edges; the closing edge has an end outside it), so the same
    depth-first search is cut wherever the nodes of the path carry an edge more than the path's.
    Edges are counted as `chordless` counts them: every edge of the fixture with both ends in the
    node set, parallel edges, loops and both directions included. The equality with filtering
    all_cycles is held by scripts/tests/test_compact_goldens.py on every fixture it can enumerate."""
    n = fx.n
    succ = [set() for _ in range(n)]
    loops = [0] * n
    between = {}
    mult = {}
    for a, b in zip(fx.src, fx.tgt):
        if a == b:
            loops[a] += 1
            continue
        succ[a].add(b)
        if not fx.directed:
            succ[b].add(a)
        key = (min(a, b), max(a, b))
        between[key] = between.get(key, 0) + 1
        mkey = (a, b) if fx.directed else key
        mult[mkey] = mult.get(mkey, 0) + 1
    out = [(v,) for v in range(n) if loops[v] == 1]
    if bound == 1:
        return out
    if not fx.directed:
        out += [k for k, c in mult.items() if c == 2 and loops[k[0]] == 0 and loops[k[1]] == 0]
    for s in range(n):
        if loops[s]:
            continue  # a loop at s is a chord of every longer cycle through s
        stack = [(s, [s], 0)]
        while stack:
            v, path, count = stack.pop()
            if bound is not None and len(path) >= bound:
                continue
            for w in succ[v]:
                if w <= s or w in path:
                    continue
                add = loops[w] + sum(between.get((min(w, u), max(w, u)), 0) for u in path)
                k = len(path)
                if count + add == k:
                    stack.append((w, path + [w], count + add))
                elif count + add == k + 1 and s in succ[w]:
                    # the one edge more is the closing edge: path + [w] is a chordless cycle
                    if fx.directed or (k + 1 >= 3 and path[1] < w):
                        out.append(tuple(path + [w]))
    return out


def chordless(fx, cycle):
    nodes = set(cycle)
    induced = sum(1 for a, b in zip(fx.src, fx.tgt) if a in nodes and b in nodes)
    return induced == len(cycle)


def canonical(cycle, directed):
    c = list(cycle)
    i = c.index(min(c))
    c = c[i:] + c[:i]
    if not directed and len(c) > 2 and c[1] > c[-1]:
        c = [c[0]] + c[1:][::-1]
    return tuple(float(v) for v in c)


def girth(fx):
    best = float("inf")
    adj = [[] for _ in range(fx.n)]
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        adj[a].append((b, e))
        if not fx.directed and a != b:
            adj[b].append((a, e))
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            return 1.0
        # Distance from b to a without edge e, as far as it can give a shorter cycle than the best so far.
        dist = {b: 0}
        q = deque([b])
        while q and a not in dist and dist[q[0]] + 2 < best:
            x = q.popleft()
            for y, f in adj[x]:
                if f != e and y not in dist:
                    dist[y] = dist[x] + 1
                    q.append(y)
        if a in dist:
            best = min(best, dist[a] + 1)
    return -2.0 if best == float("inf") else float(best)



# ------------------------------------------------- NetworkX's documented search order
#
# cyc_find_cycle* report the cycle NetworkX's find_cycle finds, in its order. The
# procedure is restated here from its documentation, without calling NetworkX: a graph
# built by adding nodes 0..n - 1 and then the edges in file order keeps each node's
# neighbours in first-insertion order (parallel edges of a multigraph keyed in file
# order under that neighbour); edge_dfs walks edges depth first from each start node in
# node order, taking each edge once (an undirected edge is one edge whichever end it is
# seen from), the out-edges of a node before its in-edges when orientation is ignored;
# find_cycle keeps the path of the current walk, drops edges on backtracking, stops at
# the first edge whose head is on the path, and returns the edges from that head on.

FORWARD, REVERSE = "forward", "reverse"


class InsertionGraph:
    """Adjacency of a graph built by adding nodes 0..n - 1, then edges in order."""

    def __init__(self, n, edges, directed, keys=None):
        self.n, self.directed, self.multi = n, directed, keys is not None
        self.succ = [dict() for _ in range(n)]
        self.pred = [dict() for _ in range(n)] if directed else self.succ
        for i, (a, b) in enumerate(edges):
            k = keys[i] if keys is not None else None
            self.succ[a].setdefault(b, []).append(k)
            if directed:
                self.pred[b].setdefault(a, []).append(k)
            elif a != b:
                self.succ[b].setdefault(a, []).append(k)

    def _out(self, node, table, rev):
        for nbr, ks in table[node].items():
            for k in (ks if self.multi else ks[:1]):
                a, b = (nbr, node) if rev else (node, nbr)
                yield (a, b, k) if self.multi else (a, b)

    def out_edges(self, node):
        return self._out(node, self.succ, False)

    def in_edges(self, node):
        return self._out(node, self.pred, True)


def edge_dfs_order(g, sources, orientation):
    """Edges in edge_dfs order; orientation None or 'original', 'reverse', 'ignore'."""
    def edges_from(node):
        if orientation is None:
            yield from g.out_edges(node)
        elif not g.directed or orientation == "original":
            for e in g.out_edges(node):
                yield e + (FORWARD,)
        elif orientation == "reverse":
            for e in g.in_edges(node):
                yield e + (REVERSE,)
        else:
            for e in g.out_edges(node):
                yield e + (FORWARD,)
            for e in g.in_edges(node):
                yield e + (REVERSE,)

    def ident(e):
        if g.directed:
            return e[:-1] if orientation is not None else e
        return (frozenset(e[:2]),) + e[2:]
    check_reverse = g.directed and orientation in ("reverse", "ignore")
    seen_edges, seen_nodes, iters = set(), set(), {}
    for start in sources:
        stack = [start]
        while stack:
            cur = stack[-1]
            if cur not in seen_nodes:
                iters[cur] = edges_from(cur)
                seen_nodes.add(cur)
            e = next(iters[cur], None)
            if e is None:
                stack.pop()
                continue
            if ident(e) in seen_edges:
                continue
            seen_edges.add(ident(e))
            stack.append(e[0] if check_reverse and e[-1] == REVERSE else e[1])
            yield e


def find_cycle_edges(g, source, orientation):
    """The edges find_cycle returns, or None when it finds no cycle."""
    def tail_head(e):
        if g.directed and orientation == "reverse":
            return e[1], e[0]
        if g.directed and orientation == "ignore" and e[-1] == REVERSE:
            return e[1], e[0]
        return e[0], e[1]
    explored = set()
    starts = range(g.n) if source is None else [source]
    for start in starts:
        if start in explored:
            continue
        path, seen, active, prev = [], {start}, {start}, None
        for e in edge_dfs_order(g, [start], orientation):
            tail, head = tail_head(e)
            if head in explored:
                continue
            if prev is not None and tail != prev:
                # backtracking: drop edges until the path ends at this tail
                while True:
                    if not path:
                        active = {tail}
                        break
                    active.remove(tail_head(path.pop())[1])
                    if path and tail_head(path[-1])[1] == tail:
                        break
            path.append(e)
            if head in active:
                i = next((i for i, x in enumerate(path) if tail_head(x)[0] == head), len(path) - 1)
                return path[i:]
            seen.add(head)
            active.add(head)
            prev = head
        explored |= seen
    return None


def nx_cycle_basis(g):
    """The cycles nx.cycle_basis reports, restated from its documentation (Paton 1969):
    components are rooted at the last node not yet reached (the node set is consumed from
    its end); a depth-first walk over the spanning tree takes the latest node first and its
    neighbours in insertion order; a neighbour already in the tree closes the cycle through
    the tree path, a self-loop is a cycle of one node."""
    remaining = list(range(g.n))
    cycles = []
    while remaining:
        root = remaining[-1]
        stack, pred, used = [root], {root: root}, {root: set()}
        while stack:
            z = stack.pop()
            for nbr in g.succ[z]:
                if nbr not in used:
                    pred[nbr] = z
                    stack.append(nbr)
                    used[nbr] = {z}
                elif nbr == z:
                    cycles.append([z])
                elif nbr not in used[z]:
                    pn = used[nbr]
                    cycle = [nbr, z]
                    p = pred[z]
                    while p not in pn:
                        cycle.append(p)
                        p = pred[p]
                    cycle.append(p)
                    cycles.append(cycle)
                    used[nbr].add(z)
        reached = set(pred)
        remaining = [v for v in remaining if v not in reached]
    return cycles


def find_cycle(fx, orientation):
    """The cycle nx.find_cycle reports on the multigraph keyed by edge position: (key, 1 if
    travelled against its direction) per edge; [NA] when there is none."""
    g = InsertionGraph(fx.n, list(zip(fx.src, fx.tgt)), fx.directed, keys=list(range(len(fx.src))))
    found = find_cycle_edges(g, None, {"original": None, "reverse": "reverse", "ignore": "ignore"}[orientation])
    if found is None:
        return [NA]
    return [(float(e[2]), 1.0 if len(e) > 3 and e[3] == REVERSE else 0.0) for e in found]


def cycle_basis(fx):
    """nx.cycle_basis on the simple graph with loops (parallel edges once), in its order."""
    seen, edges = set(), []
    for a, b in zip(fx.src, fx.tgt):
        if (min(a, b), max(a, b)) not in seen:
            seen.add((min(a, b), max(a, b)))
            edges.append((a, b))
    return [tuple(float(v) for v in c) for c in nx_cycle_basis(InsertionGraph(fx.n, edges, False))]


def compute(spec, fx):
    e = spec["params"]
    fn = e["fn"]
    if fn == "find_cycle":
        return find_cycle(fx, e.get("orientation", "original"))
    if fn == "cycle_basis":
        return cycle_basis(fx)
    if fn in ("basis_check", "min_basis_check"):
        return [float(len(fx.src) - fx.n + components(fx)), 1.0]
    if fn == "min_basis_weights":
        return horton_weights(fx, e.get("weighted", False))
    if fn == "girth":
        return [girth(fx)]
    bound = e.get("length_bound")
    if fx.n > ENUM_MAX_NODES and bound is None and fn != "chordless_cycles":
        unit.within(fx.n, ENUM_MAX_NODES)  # unbounded enumeration of every cycle on small fixtures only; the induced-path
        # search for chordless cycles ends on every fixture (1,831,654 cycles of senate_month in 5 s)
    if fn == "chordless_cycles":
        cycles = chordless_cycles(fx, bound)
    else:
        cycles = all_cycles(fx, bound)
    if e.get("form") == "sets_digest":
        return sets_digest(cycles)
    return [canonical(c, fx.directed) for c in cycles]


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, spec, fx):
    name = fx.name
    ospec = spec["oracles"].get(ORACLE)
    if ospec is None or not applies(spec, fx) or name in ospec.get("undefined_on", []):
        return None
    values = compute(spec, fx)
    if spec.get("object"):
        # Paton's cycles pass their own checks, and a basis has m - n + c cycles
        edges = {(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt)}
        due = float(len(edges) - fx.n + components(fx))
        found = objects.of_fixture(spec, fx, values)
        if found != [due, 1.0, due]:
            raise SystemExit(f"{variant} on {fx.name}: {found}, due {due}")
        return [due, 1.0, due]
    return values


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
