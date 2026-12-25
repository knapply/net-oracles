#!/usr/bin/env python3
"""Definition oracle for connectivity.

Everything is evaluated from the definitions on the simple graph, by brute
force (one exception below): a local node connectivity is the size of the
smallest node set (other than s and t) whose removal leaves no path from s
to t, plus one if s -> t is an arc (Menger's theorem); a local or global
edge connectivity is the least capacity of a cut over every node subset;
the global node connectivity is the size of the smallest node set whose
removal leaves a network that is not strongly connected (n - 1 for a
complete graph); k-components are the maximal node sets whose induced
subgraph has node connectivity at least k, found among all subsets up to
10 nodes and beyond that by splitting at small node cuts (small_cut: the
one place where paths are counted, as Menger's theorem allows);
k-edge-components group nodes with pairwise edge connectivity at least k
(both ways); local bridges and semiconnectedness come from breadth-first
search. Encodings: manifest/connectivity.yaml.

    python3 oracles/connectivity_definition_oracle.py
"""

from __future__ import annotations

import itertools
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cell_limit  # noqa: E402
import common  # noqa: E402
from common import DEFINITION_VERSION, NA, applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "connectivity"
MAX_NODES = 20
PAIRS_MAX_NODES = 12
KCOMP_MAX_NODES = 10     # every subset of the nodes up to here, splitting at cuts beyond
KCOMP_MAX_EDGES = 5000
GENERATED_LIMIT = 20       # seconds for the k-components of a graph of a fuzz run
MISSING = NA             # a result that does not exist: no value (written NA)


def adjacency(n, directed, edges):
    out = [set() for _ in range(n)]
    for a, b in edges:
        if a == b:
            continue
        out[a].add(b)
        if not directed:
            out[b].add(a)
    return out


def reach(adj, s, removed=frozenset(), skip_arc=None):
    seen = {s}
    stack = [s]
    while stack:
        v = stack.pop()
        for w in adj[v]:
            if w in removed or w in seen or (v, w) == skip_arc:
                continue
            seen.add(w)
            stack.append(w)
    return seen


def local_kappa(adj, n, s, t, directed):
    adjacent = t in adj[s]
    skip = (s, t)
    others = [v for v in range(n) if v not in (s, t)]
    for k in range(len(others) + 1):
        for comb in itertools.combinations(others, k):
            removed = frozenset(comb)
            # A path from s that uses the edge s-t uses it as its first arc,
            # so skipping the arc s -> t removes the edge from every path.
            seen = reach(adj, s, removed, skip)
            if t not in seen:
                return k + (1 if adjacent else 0)
    raise AssertionError("unreachable")


def strongly_connected(adj, nodes, removed):
    nodes = [v for v in nodes if v not in removed]
    if len(nodes) <= 1:
        return True
    r = nodes[0]
    fwd = reach(adj, r, removed)
    if any(v not in fwd for v in nodes):
        return False
    return all(r in reach(adj, v, removed) for v in nodes)


def global_kappa(adj, nodes, directed):
    nodes = list(nodes)
    k = len(nodes)
    sub = set(nodes)
    complete = all(w in adj[v] for v in nodes for w in nodes if v != w)
    if complete:
        return k - 1
    for size in range(k - 1):
        for comb in itertools.combinations(nodes, size):
            removed = frozenset(comb) | frozenset(set(range(len(adj))) - sub)
            if not strongly_connected(adj, nodes, removed):
                return size
    return k - 1


def cut_vector(n, directed, adj):
    idx = np.arange(1 << n, dtype=np.int64)
    bits = [((idx >> v) & 1).astype(bool) for v in range(n)]
    total = np.zeros(1 << n)
    for a in range(n):
        for b in adj[a]:
            if directed:
                total += bits[a] & ~bits[b]
            elif a < b:
                total += bits[a] ^ bits[b]
    return idx, bits, total


def lam(bits, total, s, t):
    return float(total[bits[s] & ~bits[t]].min())


def k_components(adj, n):
    kappa = {}
    for size in range(2, n + 1):
        for comb in itertools.combinations(range(n), size):
            kappa[comb] = global_kappa(adj, comb, False)
    out = []
    kmax = max(kappa.values(), default=0)
    for k in range(1, kmax + 1):
        sets = [set(c) for c, kk in kappa.items() if kk >= k and len(c) > k]
        maximal = [s for s in sets if not any(s < o for o in sets)]
        for s in maximal:
            out.append(tuple(float(k * 1000 + v) for v in sorted(s)))
    return out


def small_cut(adj, nodes, k):
    """A set of fewer than k nodes whose removal disconnects the subgraph induced on `nodes`, or None: Menger's
    theorem, a cut of fewer than k nodes between s and t exists where s and t have no k paths that share no inner
    node. A cut of fewer than k nodes misses one of any k nodes, and separates it from some node, so the paths
    from k nodes to every other are enough."""
    order = sorted(nodes, key=lambda v: len(adj[v] & nodes))
    for s in order[:k]:
        for t in order:
            if t != s and t not in adj[s]:
                cut = cut_between(adj, nodes, s, t, k)
                if cut is not None:
                    return cut
    return None


def cut_between(adj, nodes, s, t, k):
    """Fewer than k nodes whose removal leaves no path from s to t (not adjacent), or None. `after` and `before` hold
    the paths found, which share no inner node; each search lengthens them by one path, walking an old one
    backwards where that frees a node."""
    after, before = {}, {}
    firsts = set()                         # the first inner node of each path
    while len(firsts) < k:
        # states: (v, 0) arrived at v from outside, (v, 1) free to leave v
        seen, stack, found = {(s, 1): None}, [(s, 1)], None
        while stack and found is None:
            v, leaving = here = stack.pop()
            if v != s and v in before and not leaving:
                steps = [(before[v], 1)] if before[v] != s else []      # v is taken: only back along its path
            else:
                steps = [(w, 0) for w in adj[v] & nodes if w != s]
                if v != s and v in before and before[v] != s:
                    steps.append((before[v], 1))
            for step in steps:
                if step not in seen:
                    seen[step] = here
                    if step[0] == t:
                        found = step
                        break
                    stack.append(step)
        if found is None:
            # the nodes reached but not left: each lies on a path of its own
            return {v for v, leaving in seen if not leaving and (v, 1) not in seen and v in before}
        walk = [found]
        while seen[walk[-1]] is not None:
            walk.append(seen[walk[-1]])
        walk.reverse()
        gone = {(b[0], a[0]) for a, b in itertools.pairwise(walk) if b[1] == 1 and a[0] != b[0]}
        new = {(a[0], b[0]) for a, b in itertools.pairwise(walk) if b[1] == 0}
        arcs = ({(a, b) for a, b in after.items()} | {(s, f) for f in firsts}) - gone | new
        firsts = {b for a, b in arcs if a == s}
        after = {a: b for a, b in arcs if a != s}
        before = {b: a for a, b in arcs if b != t}
    return None


def k_components_by_cuts(adj, n):
    """The k-components for every k. A set that is k-connected and has more than k nodes is not split by a cut of fewer than k
    nodes, so it lies in one part and the cut together: split until no such cut is left, and keep the largest sets. Those
    for k + 1 lie in those for k."""
    out, whole, k = [], [set(range(n))], 1
    while whole:
        found, todo = [], [set(s) for s in whole]
        while todo:
            nodes = todo.pop()
            while low := {v for v in nodes if len(adj[v] & nodes) < k}:
                nodes -= low
            if len(nodes) <= k:
                continue
            start = next(iter(nodes))
            part = reach(adj, start, set(range(n)) - nodes)
            cut = set() if part != nodes else small_cut(adj, nodes, k)
            if cut is None:
                found.append(nodes)
                continue
            rest = nodes - cut
            while rest:
                part = reach(adj, next(iter(rest)), set(range(n)) - rest)
                todo.append(part | cut)
                rest = rest - part
        whole = [s for i, s in enumerate(found) if not any(s < o for o in found) and s not in found[:i]]
        out += [tuple(float(k * 1000 + v) for v in sorted(s)) for s in sorted(whole, key=sorted)]
        k += 1
    return out


def stored_successors(fx, order):
    """Successor lists as NetworkX stores them: a neighbour appears where its
    first arc appears (input order), or in increasing order (sorted)."""
    arcs = list(zip(fx.src, fx.tgt))
    if order == "sorted":
        arcs = sorted(arcs)
    succ = [[] for _ in range(fx.n)]
    for a, b in arcs:
        if b not in succ[a]:
            succ[a].append(b)
    return succ


def condensation_labels(fx, order):
    """Strong components numbered as NetworkX's condensation numbers them: a
    component's number is the rank, among all components, of the time at which
    a depth-first search (roots 0..n-1, successors in stored order) finishes
    the component's first-discovered node. Components come from mutual
    reachability, not from the search."""
    n = fx.n
    succ = stored_successors(fx, order)
    found, finish, t = {}, {}, 0
    for root in range(n):
        if root in found:
            continue
        found[root] = len(found)
        stack = [(root, iter(succ[root]))]
        while stack:
            v, it = stack[-1]
            for w in it:
                if w not in found:
                    found[w] = len(found)
                    stack.append((w, iter(succ[w])))
                    break
            else:
                stack.pop()
                finish[v] = t
                t += 1
    adj = [set(r) for r in succ]
    r = [reach(adj, v) for v in range(n)]
    comps = {}
    for v in range(n):
        comps.setdefault(frozenset(w for w in r[v] if v in r[w]), []).append(v)
    ranked = sorted(comps.values(), key=lambda c: finish[min(c, key=found.get)])
    label = [0] * n
    for i, c in enumerate(ranked):
        for v in c:
            label[v] = i
    return label, r


def compute(spec, fx):
    e = spec["params"]
    fn = e["fn"]
    n = fx.n
    adj = adjacency(n, fx.directed, zip(fx.src, fx.tgt))
    if fn == "local_bridges":
        und = adjacency(n, False, zip(fx.src, fx.tgt))
        out = []
        for a, b in zip(fx.src, fx.tgt):
            if a == b or und[a] & und[b]:
                out.append(MISSING)          # not a local bridge: no span
                continue
            # Distance from a to b without the edge a-b.
            dist = {a: 0}
            frontier = [a]
            found = -2.0
            while frontier and found == -2.0:
                nxt = []
                for v in frontier:
                    for w in und[v]:
                        if {v, w} == {a, b} or w in dist:
                            continue
                        dist[w] = dist[v] + 1
                        if w == b:
                            found = float(dist[w])
                        nxt.append(w)
                frontier = nxt
            out.append(math.inf if found == -2.0 else found)     # no other path: infinite span
        return out
    if fn == "semiconnected":
        if n == 0:
            raise unit.Declined("no nodes")
        r = [reach(adj, v) for v in range(n)]
        ok = all(v in r[u] or u in r[v] for u in range(n) for v in range(n))
        return [1.0 if ok else 0.0]
    if fn == "condensation":
        return condensation_labels(fx, e["order"])[0]
    if fn == "attracting":
        label, r = condensation_labels(fx, e["order"])
        return [float(label[v]) if all(v in r[w] for w in r[v]) else MISSING for v in range(n)]
    if fn == "attracting_flags":
        r = [reach(adj, v) for v in range(n)]
        return [1.0 if all(v in r[w] for w in r[v]) else 0.0 for v in range(n)]
    if fn == "strong_partition":
        r = [reach(adj, v) for v in range(n)]
        label, out = {}, []
        for v in range(n):
            key = frozenset(w for w in r[v] if v in r[w])
            out.append(label.setdefault(key, len(label)))
        return out
    if fn == "k_components":
        if n <= KCOMP_MAX_NODES:
            return k_components(adj, n)
        if sum(map(len, adj)) > 2 * KCOMP_MAX_EDGES:
            raise unit.Declined(f"more than {KCOMP_MAX_EDGES} edges")
        if common.FIXTURES == common.HERE / "fixtures":
            return k_components_by_cuts(adj, n)
        try:
            with cell_limit.limit(GENERATED_LIMIT):
                return k_components_by_cuts(adj, n)
        except cell_limit.TimeLimit:
            raise unit.Declined("the search for cuts did not end in its time") from None
    unit.within(n, MAX_NODES)
    if fn in ("local_connectivity", "disjoint_paths_check"):
        if n < 2:
            return [MISSING] if fn == "local_connectivity" else [MISSING, MISSING]
        if e["kind"] == "node":
            v = local_kappa(adj, n, 0, n - 1, fx.directed)
        else:
            _, bits, total = cut_vector(n, fx.directed, adj)
            v = lam(bits, total, 0, n - 1)
        return [v] if fn == "local_connectivity" else [v, 1.0]
    if fn in ("connectivity", "node_cut_check", "edge_cut_check"):
        kind = e.get("kind", "node" if fn == "node_cut_check" else "edge")
        if kind == "node":
            v = global_kappa(adj, range(n), fx.directed)
        else:
            if n <= 1:
                v = 0.0
            else:
                _, _, total = cut_vector(n, fx.directed, adj)
                v = float(total[1:-1].min())
        return [v] if fn == "connectivity" else [v, 1.0]
    if fn == "st_node_cut_check":
        if n < 2:
            return [MISSING, MISSING]
        if n - 1 in adj[0]:
            return [MISSING, MISSING]
        return [local_kappa(adj, n, 0, n - 1, fx.directed), 1.0]
    if fn in ("all_pairs_node", "average_node"):
        unit.within(n, PAIRS_MAX_NODES)
        m = [[0.0] * n for _ in range(n)]
        for u in range(n):
            for v in range(n):
                if u != v:
                    m[u][v] = local_kappa(adj, n, u, v, fx.directed)
        if fn == "all_pairs_node":
            return [x for row in m for x in row]
        pairs = [(u, v) for u in range(n) for v in range(n)
                 if u != v and (fx.directed or u < v)]
        return [sum(m[u][v] for u, v in pairs) / len(pairs) if pairs else math.nan]
    if fn == "k_edge_components":
        k = e["k"]
        if n == 0:
            return []
        _, bits, total = cut_vector(n, fx.directed, adj) if n > 1 else (None, None, None)
        label = [-1] * n
        nxt = 0
        for u in range(n):
            if label[u] >= 0:
                continue
            label[u] = nxt
            for v in range(u + 1, n):
                if label[v] < 0 and lam(bits, total, u, v) >= k and lam(bits, total, v, u) >= k:
                    label[v] = nxt
            nxt += 1
        return label
    raise ValueError(fn)


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, spec, fx):
    name = fx.name
    ospec = spec["oracles"].get(ORACLE)
    if ospec is None or not applies(spec, fx) or name in ospec.get("undefined_on", []):
        return None
    return compute(spec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
