# oracle-entries: definition
"""Golden values for the routines of manifest/nx_shims.yaml from their
definitions (encodings in the manifest, derived inputs in
derived/nx_shims.py): union-find and brute force on the derived graphs.

    python3 oracles/nx_shims_definition_oracle.py
"""

from __future__ import annotations

import itertools
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, NA  # noqa: E402
import unit  # noqa: E402
from runner import objects  # noqa: E402
from derived import nx_shims as D  # noqa: E402

ORACLE = "definition"
AREA = "nx_shims"


class UnionFind:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b:
            return False
        self.p[a] = b
        return True


def components(fx):
    uf = UnionFind(fx.n)
    acyclic = True
    for a, b in zip(fx.src, fx.tgt):
        if not uf.union(a, b):
            acyclic = False  # a loop or a second path joins the pair
    return len({uf.find(v) for v in range(fx.n)}), acyclic


def max_in_degree(fx):
    if not fx.directed:
        return 0
    indeg = [0] * fx.n
    for b in fx.tgt:
        indeg[b] += 1
    return max(indeg, default=0)


def forest_counts(fx):
    comps, _ = components(fx)
    return [fx.n, len(fx.src), comps, max_in_degree(fx)]


def forest_flags(fx):
    comps, acyclic = components(fx)
    tree = acyclic and comps == 1
    if not fx.directed:
        return [int(tree), int(acyclic), NA, NA]
    one_parent = max_in_degree(fx) <= 1
    return [int(tree), int(acyclic), int(tree and one_parent), int(acyclic and one_parent)]


def adjacency(t):
    adj = [set() for _ in range(t.n)]
    for a, b in zip(t.src, t.tgt):
        adj[a].add(b)
        adj[b].add(a)
    return adj


def tree_centroid(fx):
    t = D.tree_fixture(fx)
    adj = adjacency(t)
    best, nodes = None, []
    for v in range(t.n):
        seen, worst = {v}, 0
        for w in adj[v]:
            if w in seen:
                continue
            size, stack = 0, [w]
            seen.add(w)
            while stack:
                x = stack.pop()
                size += 1
                for y in adj[x]:
                    if y not in seen:
                        seen.add(y)
                        stack.append(y)
            worst = max(worst, size)
        if best is None or worst < best:
            best, nodes = worst, [v]
        elif worst == best:
            nodes.append(v)
    return sorted(nodes)


def prufer(fx):
    t = D.tree_fixture(fx)
    if t.n < 2:
        return [NA]    # a sequence encodes a tree of two nodes or more
    adj = adjacency(t)
    seq = []
    for _ in range(t.n - 2):
        leaf = min(v for v in range(t.n) if len(adj[v]) == 1)
        (parent,) = adj[leaf]
        seq.append(parent)
        adj[parent].discard(leaf)
        adj[leaf].clear()
    return seq


def from_prufer(fx):
    k, _ = D.bfs_tree(fx)
    if k < 2:
        return [NA]    # a sequence encodes a tree of two nodes or more
    seq = D.prufer_sequence(k)
    degree = [1] * k
    for v in seq:
        degree[v] += 1
    edges = []
    for v in seq:
        leaf = min(u for u in range(k) if degree[u] == 1)
        edges.append((min(leaf, v), max(leaf, v)))
        degree[leaf] -= 1
        degree[v] -= 1
    last = [u for u in range(k) if degree[u] == 1]
    edges.append((last[0], last[1]))
    return sorted(edges)


def tree_lca(fx):
    t = D.tree_fixture(fx, directed=True)
    parent = {b: a for a, b in zip(t.src, t.tgt)}

    def ancestors(v):
        out = [v]
        while out[-1] in parent:
            out.append(parent[out[-1]])
        return out
    out = []
    for u, v in itertools.combinations_with_replacement(range(t.n), 2):
        au = ancestors(u)
        av = set(ancestors(v))
        out.append((u, v, next(x for x in au if x in av)))
    return sorted(out)


def greedy_branching(fx, kind):
    """A branching is a forest of directed trees: every node has at most one
    in-arc and the underlying undirected graph has no cycle. The greedy rule
    takes the arcs by weight, then source, then target, keeping each arc that
    keeps both conditions."""
    s = D.simple_digraph(fx, min if kind == "min" else max)
    order = sorted(zip(s.src, s.tgt, s.weights), key=lambda e: (e[2], e[0], e[1]),
                   reverse=(kind == "max"))
    uf = UnionFind(s.n)
    has_parent = set()
    kept = []
    for a, b, _ in order:
        if b in has_parent or uf.find(a) == uf.find(b):
            continue
        uf.union(a, b)
        has_parent.add(b)
        kept.append((a, b))
    return sorted(kept)


def is_simple_path(fx):
    arcs = set()
    for a, b in zip(fx.src, fx.tgt):
        arcs.add((a, b))
        if not fx.directed:
            arcs.add((b, a))
    out = []
    for seq in D.path_sequences(fx):
        ok = (len(seq) > 0 and len(set(seq)) == len(seq)
              and all(0 <= v < fx.n for v in seq)
              and all((a, b) in arcs for a, b in zip(seq, seq[1:])))
        out.append(int(ok))
    return out


def cd_index(fx, delta, weighted):
    """Funk and Owen-Smith's consolidation-destabilization index of every
    node of the simple digraph (an arc j -> i is a citation of i by j):
    the mean over the papers j published after the focal paper and at most
    `delta` after it (citations in years T + 1 to T + t) that cite it or one
    of its references of -1 (j cites the focal paper and a reference), +1
    (j cites the focal paper only) or 0 (a reference only), each divided by
    the paper's weight; n counts those papers. NaN (0 / 0) where n = 0."""
    s = D.simple_graph(fx)
    times, wts = D.node_times(s.n), D.node_weights(s.n)
    refs = [set() for _ in range(s.n)]
    cites = [set() for _ in range(s.n)]
    for a, b in zip(s.src, s.tgt):
        refs[a].add(b)
        cites[b].add(a)
    out = []
    for i in range(s.n):
        within = lambda j: times[i] < times[j] <= times[i] + delta  # noqa: E731
        citers = {j for j in cites[i] if within(j)}
        pool = set(citers)
        for r in refs[i]:
            pool |= {j for j in cites[r] if within(j)}
        if not pool:
            out.append(math.nan)
            continue
        total = 0.0
        for j in citers:
            f = -1.0 if refs[j] & refs[i] else 1.0
            total += f / (wts[j] if weighted else 1.0)
        out.append(total / len(pool))
    return out


def recursive_cycles(fx, ordered):
    """Every simple directed cycle (a self-loop is a cycle of one node) of
    the derived digraph, each rotated to start at its smallest node: a
    search from each start over larger nodes only. Fixtures above twelve
    nodes are left out (dense ones have exponentially many cycles)."""
    if not D.small(fx):
        raise unit.Refused("not enumerated above twelve nodes")
    s = D.simple_graph(fx, loops=True)
    adj = D.rows(s)
    if D.more_cycles(adj, D.MOST_CYCLES):
        raise unit.Declined("more than 100000 cycles")
    found = []

    def extend(start, path, on_path):
        for w in adj[path[-1]]:
            if w == start:
                found.append(tuple(path))
            elif w > start and w not in on_path:
                on_path.add(w)
                path.append(w)
                extend(start, path, on_path)
                path.pop()
                on_path.discard(w)

    for start in range(s.n):
        extend(start, [start], {start})
    return sorted(found)


def cycle_basis_check(fx):
    """[cyclomatic number m - n + c, 1, same]: the number of cycles of a
    basis, whether each is a simple cycle of the graph (checked by the
    runner), and the GF(2) rank of the cycles' edge vectors, which must
    equal the cyclomatic number."""
    s = D.simple_graph(fx)
    comps, _ = components(s)
    cyc = len(s.src) - s.n + comps
    return [cyc, 1, cyc]


def has_cycle_in(nodes, arcs, directed):
    """Whether the edges (arcs) among `nodes` contain a cycle: directed, by
    repeatedly removing nodes without in-arcs; undirected, by union-find
    (a loop or a repeated pair is a cycle)."""
    arcs = [(a, b) for a, b in arcs if a in nodes and b in nodes]
    if not directed:
        uf = UnionFind(max(nodes, default=-1) + 1)
        return any(not uf.union(a, b) for a, b in arcs)
    indeg = {v: 0 for v in nodes}
    for _, b in arcs:
        indeg[b] += 1
    live = set(nodes)
    queue = [v for v in nodes if indeg[v] == 0]
    while queue:
        v = queue.pop()
        live.discard(v)
        for a, b in arcs:
            if a == v:
                indeg[b] -= 1
                if indeg[b] == 0:
                    queue.append(b)
    return bool(live)


def reachable(start, arcs, mode):
    seen, stack = {start}, [start]
    while stack:
        v = stack.pop()
        for a, b in arcs:
            nxt = []
            if mode in ("forward", "both") and a == v:
                nxt.append(b)
            if mode in ("backward", "both") and b == v:
                nxt.append(a)
            for w in nxt:
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
    return seen


def find_cycle_check(fx, orientation, source):
    """[a cycle exists in the part of the graph the search covers, 1, 1, 1]
    (the runner checks that the cycle returned is closed, has distinct
    edges and follows the orientation): from `source` (node n // 2) the part
    reached by following arcs (forward for none and original, backward for
    reverse, either way for ignore and for an undirected graph), otherwise
    the whole graph."""
    s = D.simple_graph(fx, loops=True)
    arcs = list(zip(s.src, s.tgt))
    nodes = set(range(s.n))
    directed = s.directed and orientation in ("none", "original", "reverse")
    if source >= 0:
        mode = ({"none": "forward", "original": "forward", "reverse": "backward"}.get(
            orientation, "both") if s.directed else "both")
        nodes = reachable(s.n // 2, arcs, mode)
    return [int(has_cycle_in(nodes, arcs, directed)), 1, 1, 1]


def contracted(fx, self_loops, ordered=True):
    """Edges of the simple graph with node n - 1 merged into node 0: every
    edge is rewritten with the merged node's name, the edges between the two
    nodes vanish (or become a loop at 0 with `self_loops`), and repeated
    pairs keep one edge. Sorted (an undirected pair is (smaller, larger));
    with `ordered`, in the documented input order instead: the edges not
    touching n - 1 in file order, then its edges (in-edges before out-edges
    when directed) in file order, renamed, each pair once, as written."""
    s = D.simple_graph(fx, loops=True)
    if s.n < 2:
        raise unit.Refused("one node: there is no second node to contract into it")
    u, v = 0, s.n - 1
    edges = list(zip(s.src, s.tgt))
    if ordered:
        if s.directed:
            touching = [e for e in edges if e[1] == v] + [e for e in edges if e[0] == v]
        else:
            touching = [e for e in edges if v in e]
        sequence = [e for e in edges if v not in e] + touching
    else:
        sequence = edges
    seen, out = set(), []
    for a, b in sequence:
        if {a, b} == {u, v} and not self_loops:
            continue
        a, b = (u if a == v else a), (u if b == v else b)
        key = (a, b) if s.directed else (min(a, b), max(a, b))
        if key not in seen:
            seen.add(key)
            out.append((a, b))
    if ordered:
        return out
    return sorted({(a, b) if s.directed else (min(a, b), max(a, b)) for a, b in out})


def triangle_list(fx):
    s = D.simple_graph(fx)
    adj = [set() for _ in range(s.n)]
    for a, b in zip(s.src, s.tgt):
        adj[a].add(b)
        adj[b].add(a)
    return sorted((a, b, c) for a in range(s.n) for b in adj[a] if b > a
                  for c in adj[a] & adj[b] if c > b)


def erdos_gallai(seq):
    """Erdos and Gallai: an even sum and, sorted non-increasingly, for every
    k: the k largest sum to at most k (k - 1) + the sum over the rest of
    min(d, k)."""
    d = sorted(seq, reverse=True)
    if any(x < 0 for x in d) or sum(d) % 2:
        return False
    return all(sum(d[:k]) <= k * (k - 1) + sum(min(x, k) for x in d[k:])
               for k in range(1, len(d) + 1))


def havel_hakimi(seq):
    """Repeatedly join the largest degree to the next largest ones."""
    d = sorted(seq, reverse=True)
    if any(x < 0 for x in d) or sum(d) % 2:
        return False
    while d:
        top = d.pop(0)
        if top > len(d):
            return False
        for i in range(top):
            d[i] -= 1
            if d[i] < 0:
                return False
        d.sort(reverse=True)
    return True


def multigraphical(seq):
    """Hakimi: an even sum and the largest degree at most the sum of the rest."""
    return (all(x >= 0 for x in seq) and sum(seq) % 2 == 0
            and (not seq or max(seq) <= sum(seq) - max(seq)))


def pseudographical(seq):
    return all(x >= 0 for x in seq) and sum(seq) % 2 == 0


def digraphical(ins, outs):
    """Fulkerson, Chen and Anstee: equal sums, and with the pairs sorted
    non-increasingly by (out, in), for every k the first k outs sum to at
    most the sum over the first k of min(in, k - 1) plus over the rest of
    min(in, k)."""
    if len(ins) != len(outs) or sum(ins) != sum(outs) or min(ins + outs, default=0) < 0:
        return False
    pairs = sorted(zip(outs, ins), reverse=True)
    return all(sum(a for a, _ in pairs[:k])
               <= sum(min(b, k - 1) for _, b in pairs[:k]) + sum(min(b, k) for _, b in pairs[k:])
               for k in range(1, len(pairs) + 1))


def graphical(fx, test):
    und, dirs = D.sequence_cases(fx)
    if test == 4:
        return [int(digraphical(i, o)) for i, o in dirs]
    check = {0: erdos_gallai, 1: havel_hakimi, 2: multigraphical, 3: pseudographical}[test]
    return [int(check(q)) for q in und]


def floyd_warshall(s):
    n = s.n
    inf = float("inf")
    dist = [[inf] * n for _ in range(n)]
    for a, b, w in zip(s.src, s.tgt, s.weights):
        dist[a][b] = min(dist[a][b], w)
    for v in range(n):
        dist[v][v] = min(dist[v][v], 0.0)
    for k in range(n):
        for i in range(n):
            for j in range(n):
                if dist[i][k] + dist[k][j] < dist[i][j]:
                    dist[i][j] = dist[i][k] + dist[k][j]
    return dist


def negative_cycle(dist):
    """Whether a cycle of negative length exists: every node of one comes out at a negative
    distance from itself after Floyd-Warshall (a negative loop included, as `floyd_warshall`
    keeps it on the diagonal). No shortest distance or predecessor then exists between the
    nodes whose walks can pass it, and Floyd-Warshall's numbers depend on its order of
    updates; NetworkX's floyd_warshall_tree raises NetworkXUnbounded."""
    return any(dist[v][v] < 0 for v in range(len(dist)))


def fw_tree(fx, negative, part):
    """Sorted (u, v, distance) of the reachable pairs, or one flag per reachable pair of
    distinct nodes; no value on a negative cycle (`negative_cycle`)."""
    s = D.fw_graph(fx, negative)
    dist = floyd_warshall(s)
    if negative_cycle(dist):
        return unit.nothing("a cycle of negative length: no shortest paths")
    inf = float("inf")
    if part == "dist":
        return sorted((u, v, dist[u][v]) for u in range(s.n) for v in range(s.n)
                      if dist[u][v] != inf)
    return [1] * sum(1 for u in range(s.n) for v in range(s.n)
                     if u != v and dist[u][v] != inf)


def johnson_lengths(fx):
    """Reweighted lengths l(u, v) + h(u) - h(v) in the order of the rows,
    h(v) the shortest distance to v from any node (0 from v itself)."""
    s = D.weighted_dag(fx)
    dist = floyd_warshall(s)
    pot = [min(dist[u][v] for u in range(s.n)) for v in range(s.n)]
    adj = [dict() for _ in range(s.n)]
    for a, b, w in zip(s.src, s.tgt, s.weights):
        adj[a][b] = w
    return [w + pot[u] - pot[v] for u in range(s.n) for v, w in adj[u].items()]


def dag_reachability(fx):
    s = D.dag(fx)
    reach = [set() for _ in range(s.n)]
    for v in reversed(range(s.n)):  # arcs go from smaller to larger nodes
        for a, b in zip(s.src, s.tgt):
            if a == v:
                reach[v].add(b)
                reach[v] |= reach[b]
    return sorted((u, v) for u in range(s.n) for v in reach[u])


TOPO_LIMIT = 5000


def topological_sorts(fx):
    """Every topological order of the derived DAG (up to twelve nodes), by
    taking any node whose predecessors are all placed at each step; declined
    when there are more than TOPO_LIMIT orders."""
    s = D.sort_graph(fx)
    if s is None:
        raise unit.Refused("not enumerated above twelve nodes")
    pred = [set() for _ in range(s.n)]
    for a, b in zip(s.src, s.tgt):
        pred[b].add(a)
    out = []

    def extend(order, placed):
        if len(out) > TOPO_LIMIT:
            return
        if len(order) == s.n:
            out.append(tuple(order))
            return
        for v in range(s.n):
            if v not in placed and pred[v] <= placed:
                extend(order + [v], placed | {v})

    extend([], frozenset())
    if len(out) > TOPO_LIMIT:
        raise unit.Declined(f"more than {TOPO_LIMIT} topological orders")
    return sorted(out)


def colliders(fx, v_structures):
    s = D.simple_graph(fx)
    pred = [set() for _ in range(s.n)]
    arcs = set(zip(s.src, s.tgt))
    for a, b in arcs:
        pred[b].add(a)
    out = []
    for c in range(s.n):
        for a, b in itertools.combinations(sorted(pred[c]), 2):
            if v_structures and ((a, b) in arcs or (b, a) in arcs):
                continue
            out.append((a, c, b))
    return sorted(out)



# ------------------------------------------------- NetworkX's documented search order
#
# The entries below report the cycle NetworkX's find_cycle finds, in its order. The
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



def colliders_order(fx, v_structures):
    """nx.dag.colliders (v_structures: nx.dag.v_structures) in NetworkX's order: nodes in
    order, then every pair of the node's parents in the order their arcs were added."""
    s = D.simple_graph(fx)
    parents = D.rows(s, 2)
    arcs = set(zip(s.src, s.tgt))
    out = []
    for c in range(s.n):
        for a, b in itertools.combinations(parents[c], 2):
            if v_structures and ((a, b) in arcs or (b, a) in arcs):
                continue
            out.append((a, c, b))
    return out


def tree_lca_order(fx):
    """Tarjan's offline lowest common ancestors in nx.tree_all_pairs_lowest_common_ancestor's
    order: nodes in depth-first postorder from the root 0 (children in the order their arcs were
    added); at each node, every node already finished, in node order, paired with it (that node
    first), with their lowest common ancestor."""
    t = D.tree_fixture(fx, directed=True)
    children = D.rows(t)
    parent = {b: a for a, b in zip(t.src, t.tgt)}

    def chain(v):
        out = [v]
        while out[-1] in parent:
            out.append(parent[out[-1]])
        return out
    post, stack = [], [(0, iter(children[0]))] if t.n else []
    while stack:
        v, it = stack[-1]
        w = next(it, None)
        if w is None:
            stack.pop()
            post.append(v)
        else:
            stack.append((w, iter(children[w])))
    done, out = set(), []
    for node in post:
        done.add(node)
        anc = set(chain(node))
        for v in range(t.n):
            if v in done:
                out.append((v, node, next(x for x in chain(v) if x in anc)))
    return out


def from_prufer_order(fx):
    """Each node's neighbours in the tree decoded from the Pruefer sequence, in the order
    the decoding adds the edges: the smallest leaf joined to each label in turn, then the last
    two nodes joined."""
    k, _ = D.bfs_tree(fx)
    if k < 2:
        return [NA]    # a sequence encodes a tree of two nodes or more
    seq = D.prufer_sequence(k)
    degree = [1] * k
    for v in seq:
        degree[v] += 1
    nbrs = [[] for _ in range(k)]
    for v in seq:
        leaf = min(u for u in range(k) if degree[u] == 1)
        nbrs[leaf].append(v)
        nbrs[v].append(leaf)
        degree[leaf] -= 1
        degree[v] -= 1
    a, b = [u for u in range(k) if degree[u] == 1]
    nbrs[a].append(b)
    nbrs[b].append(a)
    return [tuple(r) for r in nbrs]


def contracted_order(fx, self_loops):
    """The edges of nx.contracted_nodes(G, 0, n - 1) in NetworkX's order: the graph without
    node n - 1 keeps its insertion order; the edges of n - 1 (in-arcs before out-arcs when
    directed, each in insertion order) are renamed to 0 and added when the pair is new (the
    edge between 0 and n - 1 becomes a loop at 0 only with self_loops); edges are then listed
    node by node, each node's neighbours in insertion order, an undirected edge once."""
    s = D.simple_graph(fx, loops=True)
    if s.n < 2:
        raise unit.Refused("one node: there is no second node to contract into it")
    u, v = 0, s.n - 1
    succ = [dict.fromkeys(r) for r in D.rows(s)]
    pred = [dict.fromkeys(r) for r in D.rows(s, 2)] if s.directed else succ
    if s.directed:
        remap = [(p, v) for p in pred[v]] + [(v, c) for c in succ[v]]
    else:
        remap = [(v, c) for c in succ[v]]
    hs = [dict(r) for r in succ[:v]]
    for r in hs:
        r.pop(v, None)
    for w0, x0 in remap:
        w, x = (u if w0 == v else w0), (u if x0 == v else x0)
        if {w0, x0} == {u, v} and not self_loops:
            continue
        if x not in hs[w]:
            hs[w][x] = None
            if not s.directed:
                hs[x][w] = None
    out, seen = [], set()
    for a in range(v):
        for b in hs[a]:
            if s.directed or b not in seen:
                out.append((a, b))
        seen.add(a)
    return out


def fw_tree_pred(fx, negative):
    """The predecessor entries of nx.floyd_warshall_tree, sorted: Floyd-Warshall in the
    tree form of Brodnik, Grgurovic and Pozar (2018), restated from NetworkX's documentation:
    for each intermediate node w in node order, the shortest-path tree out of w is walked in
    depth-first order (children in the order they entered w's table, last first) and a subtree
    is skipped when going through w does not shorten the path to its root; a strictly shorter
    path through w takes w's predecessor. No value on a negative cycle (`negative_cycle`)."""
    s = D.fw_graph(fx, negative)
    if negative_cycle(floyd_warshall(s)):
        return unit.nothing("a cycle of negative length: no shortest paths")
    n = s.n
    inf = float("inf")
    w_of = {}
    for a, b, w in zip(s.src, s.tgt, s.weights):
        w_of[(a, b)] = w
    succ = D.rows(s)
    dist = [dict() for _ in range(n)]
    pred = [dict() for _ in range(n)]
    for a in range(n):
        for b in succ[a]:
            dist[a][b] = w_of[(a, b)]
            pred[a][b] = a
        dist[a][a] = 0.0
    for w in range(n):
        out_w = {p: [] for p in range(n)}
        for x, p in pred[w].items():
            if x != w:
                out_w[p].append(x)
        stack, nxt, skip, node = [w], {}, {}, None
        while stack:
            cur = stack.pop()
            nxt[node] = cur
            if stack:
                skip[cur] = stack[-1]
            stack.extend(out_w[cur])
            node = cur
        for a in range(n):
            if a == w or dist[a].get(w, inf) == inf:
                continue
            daw = dist[a][w]
            x = nxt.get(w)
            while x is not None:
                via = daw + dist[w].get(x, inf)
                if dist[a].get(x, inf) > via:
                    dist[a][x] = via
                    pred[a][x] = pred[w][x]
                    x = nxt.get(x)
                else:
                    x = skip.get(x)
    return sorted((a, b, p) for a in range(n) for b, p in pred[a].items())



def recursive_cycles_order(fx):
    """nx.recursive_simple_cycles in its order and rotation: self-loops first, in node
    order; then Johnson's (1975) search: for each start s in node order, the strongly
    connected component holding the smallest node among the nodes from s on; when it has more
    than one node, its smallest node is the start of a blocked depth-first search over
    successors in insertion order, each closed path recorded from that start."""
    if not D.small(fx):
        raise unit.Refused("not enumerated above twelve nodes")
    s = D.simple_graph(fx, loops=True)
    succ = D.rows(s)
    if D.more_cycles(succ, D.MOST_CYCLES):
        raise unit.Declined("more than 100000 cycles")
    result = [[v] for v in range(s.n) if v in succ[v]]
    succ = [[w for w in r if w != v] for v, r in enumerate(succ)]

    def scc_of_least(nodes):
        """The strongly connected component of the least node within `nodes`."""
        least = min(nodes)
        fwd, stack = {least}, [least]
        while stack:
            for w in succ[stack.pop()]:
                if w in nodes and w not in fwd:
                    fwd.add(w)
                    stack.append(w)
        back, stack = {least}, [least]
        while stack:
            x = stack.pop()
            for y in nodes:
                if x in succ[y] and y not in back:
                    back.add(y)
                    stack.append(y)
        return fwd & back
    path, blocked, B = [], {}, {}

    def unblock(v):
        if blocked.get(v):
            blocked[v] = False
            while B[v]:
                unblock(B[v].pop())

    def circuit(v, start, comp):
        closed = False
        path.append(v)
        blocked[v] = True
        for w in (w for w in succ[v] if w in comp):
            if w == start:
                result.append(path[:])
                closed = True
            elif not blocked.get(w) and circuit(w, start, comp):
                closed = True
        if closed:
            unblock(v)
        else:
            for w in (w for w in succ[v] if w in comp):
                if v not in B.setdefault(w, []):
                    B[w].append(v)
        path.pop()
        return closed
    for start in range(s.n):
        comp = scc_of_least(set(range(start, s.n)))
        if len(comp) > 1:
            first = min(comp)
            for v in comp:
                blocked[v] = False
                B[v] = []
            circuit(first, first, comp)
    return [tuple(c) for c in result]


def topological_sorts_order(fx, limit):
    """The first `limit` orders of nx.all_topological_sorts, in its sequence: the
    algorithm of Knuth and Szwarcfiter (1974) as NetworkX documents it, with the nodes free at
    the start in node order and the nodes freed by a choice appended in arc order."""
    from collections import deque
    s = D.sort_graph(fx)
    if s is None:
        raise unit.Refused("not enumerated above twelve nodes")
    succ = D.rows(s)
    count = [0] * s.n
    for b in s.tgt:
        count[b] += 1
    free = deque(v for v in range(s.n) if count[v] == 0)
    bases, current, out = [], [], []
    while True:
        if len(current) == s.n:
            out.append(tuple(current))
            if len(out) == limit:
                return out
            while current:
                q = current.pop()
                for j in succ[q]:
                    count[j] += 1
                while free and count[free[-1]] > 0:
                    free.pop()
                free.appendleft(q)
                if free[-1] == bases[-1]:
                    bases.pop()
                else:
                    break
        else:
            q = free.pop()
            for j in succ[q]:
                count[j] -= 1
                if count[j] == 0:
                    free.append(j)
            current.append(q)
            if len(bases) < len(current):
                bases.append(q)
        if not bases:
            return out


def euler_circuit_order(fx):
    """nx.eulerian_circuit(M, source = 0, keys = True) in its order, restated: Hierholzer's
    walk on the multigraph of every edge doubled (undirected) or given its reverse (directed),
    each parallel copy keyed 0, 1, ... in insertion order; the walk runs on G.copy() (edges
    re-added in G.edges(keys = True) order), or for a directed graph on G.reverse() (arcs
    re-added in out-edge order); at each node the first remaining edge (first neighbour,
    lowest key) is taken and removed, and a step is reported when the walk backs out of a
    node with no edge left. An undirected graph is walked on its copy (G.copy()), whose
    neighbours follow the order in which the copy re-adds the edges. None when the graph has
    no node or is not connected, every node counted (an isolated node too): the walk from
    node 0 would then cover only node 0's component, and NetworkX refuses such a graph."""
    e = D.eulerian(fx)
    if e.n == 0:
        raise unit.Declined("no nodes")
    root = list(range(e.n))

    def find(x):
        while root[x] != x:
            root[x] = root[root[x]]
            x = root[x]
        return x

    for a, b in zip(e.src, e.tgt):
        root[find(a)] = find(b)
    if len({find(x) for x in range(e.n)}) > 1:
        raise unit.Declined("more than one component: no walk covers every node")
    adj = [dict() for _ in range(e.n)]
    for a, b in zip(e.src, e.tgt):
        k = 0
        while k in adj[a].get(b, []):
            k += 1
        adj[a].setdefault(b, []).append(k)
        if not e.directed and a != b:
            adj[b].setdefault(a, []).append(k)
    if not e.directed:
        # G.copy() re-adds the edges in G.edges(keys = True) order: nodes in order, each
        # node's neighbours in insertion order, an edge reported from its first-seen end
        cp, seen = [dict() for _ in range(e.n)], set()
        for a in range(e.n):
            for b, ks in adj[a].items():
                if b in seen:
                    continue
                for k in ks:
                    cp[a].setdefault(b, []).append(k)
                    if a != b:
                        cp[b].setdefault(a, []).append(k)
            seen.add(a)
        adj = cp
    if e.directed:
        rev = [dict() for _ in range(e.n)]
        for a in range(e.n):
            for b, ks in adj[a].items():
                for k in ks:
                    rev[b].setdefault(a, []).append(k)
        adj = rev
    else:
        # an undirected graph is walked on its copy, whose edges are re-added node by node
        # (each edge from the first of its ends in node order), which reorders the neighbours
        # when the edges are not listed in that order
        cp = [dict() for _ in range(e.n)]
        seen = set()
        for a in range(e.n):
            for b, ks in adj[a].items():
                if b in seen:
                    continue
                for k in ks:
                    cp[a].setdefault(b, []).append(k)
                    if a != b:
                        cp[b].setdefault(a, []).append(k)
            seen.add(a)
        adj = cp
    stack, last_v, last_k, out = [(0, None)], None, None, []
    while stack:
        v, k = stack[-1]
        if not adj[v]:
            if last_v is not None:
                out.append((last_v, v, last_k))
            last_v, last_k = v, k
            stack.pop()
        else:
            w = next(iter(adj[v]))
            kw = adj[v][w][0]
            stack.append((w, kw))
            adj[v][w].remove(kw)
            if not adj[v][w]:
                del adj[v][w]
            if not e.directed and w != v:
                adj[w][v].remove(kw)
                if not adj[w][v]:
                    del adj[w][v]
    return out


ORIENT = {"none": None, "original": "original", "reverse": "reverse", "ignore": "ignore"}


def find_cycle(fx, orientation, source):
    """The cycle nx.find_cycle reports on the simple graph with loops, in its order: (u, v) per
    edge, with a third value 1 for an arc travelled against its direction when directed with
    orientation reverse or ignore; [NA] when there is none."""
    s = D.simple_graph(fx, loops=True)
    g = InsertionGraph(s.n, list(zip(s.src, s.tgt)), s.directed)
    found = find_cycle_edges(g, None if source < 0 else s.n // 2, ORIENT[orientation])
    if found is None:
        return [NA]
    if s.directed and orientation in ("reverse", "ignore"):
        return [(e[0], e[1], int(e[-1] == REVERSE)) for e in found]
    return [(e[0], e[1]) for e in found]


def compute(spec, fx):
    fn = spec["fn"]
    if fn == "nxs_forest_counts":
        return forest_counts(fx)
    if fn == "nxs_forest_flags":
        return forest_flags(fx)
    if fn == "nxs_tree_centroid":
        return tree_centroid(fx)
    if fn == "nxs_prufer":
        return prufer(fx)
    if fn == "nxs_from_prufer":
        return from_prufer_order(fx) if spec.get("ordered", True) else from_prufer(fx)
    if fn == "nxs_tree_lca":
        return tree_lca_order(fx) if spec.get("ordered", True) else tree_lca(fx)
    if fn == "nxs_greedy_branching":
        return greedy_branching(fx, spec["kind"])
    if fn == "nxs_is_simple_path":
        return is_simple_path(fx)
    if fn == "nxs_cd_index":
        return cd_index(fx, spec["delta"], spec.get("weighted", False))
    if fn == "nxs_recursive_cycles":
        if spec.get("ordered", True):
            return recursive_cycles_order(fx)
        return recursive_cycles(fx, False)
    if fn == "nxs_cycle_basis_check":
        return cycle_basis_check(fx)
    if fn == "nxs_cycle_basis":
        s = D.simple_graph(fx)
        return [tuple(c) for c in nx_cycle_basis(InsertionGraph(s.n, list(zip(s.src, s.tgt)), False))]
    if fn == "nxs_find_cycle":
        return find_cycle(fx, spec.get("orientation_name", "none"), spec.get("source", -1))
    if fn == "nxs_find_cycle_check":
        return find_cycle_check(fx, spec.get("orientation_name", "none"), spec.get("source", -1))
    if fn == "nxs_contracted_nodes":
        if spec.get("order") == "networkx":
            return contracted_order(fx, spec["self_loops"])
        return contracted(fx, spec["self_loops"], spec.get("ordered", True))
    if fn == "nxs_cd_index":
        return cd_index(fx, spec["delta"], spec.get("weighted", False))
    if fn == "nxs_triangle_list":
        return triangle_list(fx)
    if fn == "nxs_degree_sequence_test":
        return graphical(fx, spec["test"])
    if fn == "nxs_fw_tree":
        if spec["part"] == "pred":
            return fw_tree_pred(fx, spec.get("negative", False))
        return fw_tree(fx, spec.get("negative", False), spec["part"])
    if fn == "nxs_fw_tree_valid":
        return fw_tree(fx, spec.get("negative", False), "valid")
    if fn == "nxs_johnson_lengths":
        return johnson_lengths(fx)
    if fn == "nxs_dag_reachability":
        return dag_reachability(fx)
    if fn == "nxs_topological_sorts":
        if spec.get("ordered", True):
            return topological_sorts_order(fx, spec.get("limit", 2000))
        return topological_sorts(fx)
    if fn == "nxs_colliders":
        if spec.get("ordered", True):
            return colliders_order(fx, spec.get("v_structures", False))
        return colliders(fx, spec.get("v_structures", False))
    if fn == "nxs_euler_circuit":
        return euler_circuit_order(fx)
    if fn == "nxs_euler_valid":
        e = D.eulerian(fx)
        uf = UnionFind(e.n)
        for a, b in zip(e.src, e.tgt):
            uf.union(a, b)
        if any(uf.find(a) != uf.find(0) for a in e.src):
            raise unit.Declined("ties outside the component of node 0, which no walk from it reaches")
        return [1, 1, 1]
    raise ValueError(fn)


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    values = compute(v["params"], fx)
    if v.get("object") and values is not None and variant != "nxs_euler_valid":
        return objects.of_fixture(v, fx, values)
    return values


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
