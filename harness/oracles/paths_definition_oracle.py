#!/usr/bin/env python3
"""Golden values for shortest paths computed directly from the definitions.

How each is computed:
- distances come from rounds of relaxing every arc (the Bellman-Ford
  recurrence) in exact rational arithmetic, from every source separately;
  a change in round n means a negative cycle reachable from the source
  (no breadth-first search, Dijkstra's algorithm, label-correcting queue,
  Goldberg-Radzik scans, Johnson reweighting or Floyd-Warshall in floating
  point);
- u precedes v when some shortest path to v ends with the arc u -> v: the
  arcs with d(u) + len(u, v) = d(v) exactly whose tail has a shortest path
  that avoids v (every such arc when lengths are positive);
- numbers of shortest paths come from the recurrence
  sigma(v) = sum of sigma(u) over predecessors u in a topological order of
  the predecessor arcs, or, where those arcs hold a cycle (a zero-length
  edge), from listing the paths themselves (count_paths), and lists of
  shortest paths from following predecessor arcs without revisiting a node;
- k shortest simple paths come from enumerating every simple path
  (networks with at most 10 nodes), and beyond from listing the simple paths
  in the order of a lower bound on what each can still become: its length
  so far plus the exact distance from its end to the target (shortest_first).
  Up to 10 nodes both are done and must give the same lengths.

The edge lengths are those manifest/paths.yaml names. Non-numbers (reference
format 2): an unreachable node is inf, a negative cycle NA (no value).

    python3 oracles/paths_definition_oracle.py
"""

from __future__ import annotations

import heapq
import math
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402  (no value: written NA)
from common import DEFINITION_VERSION  # noqa: E402
import exact_lengths  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "paths"
MAX_NODES = 200         # a search from every node; up to here every other entry runs, and beyond by its work:
FROM_ONE = {"paths_multi_source", "paths_predecessors", "paths_negative", "paths_negative_cycle", "paths_count", "paths_all_shortest"}
MAX_RELAXED = 8_000_000                 # nodes times arcs: every arc in as many rounds as there are nodes, 3 to 14 s
MAX_NODES_ENUMERATION = 10
ENUM_MAX_PATHS = 100_000    # shortest paths listed for one pair of nodes
ENUM_MAX_STEPS = 2_000_000  # paths listed one by one (count_paths) before giving up
ENUM_MAX_LISTED = 3_000_000 # nodes on the shortest paths listed for one pair, all paths together: 200 MB as they are written
MAX_KEPT = 12
INFINITE = math.inf      # unreachable: written inf (reference format 2)
NEGATIVE_CYCLE = NA      # a negative cycle: shortest paths do not exist, no value (written NA)


def edge_lengths(fx, kind):
    m = len(fx.src)
    w = fx.weights if fx.weights is not None else [1.0] * m
    if kind == "unit":
        return [Fraction(1)] * m
    if kind == "weights":
        return [Fraction(x) for x in w]
    if kind == "strength":
        # a zero strength has length 1/0 = +infinity: no path uses the edge (None)
        return [1 / Fraction(x) if x != 0 else None for x in w]
    if kind == "potential":
        return [Fraction(w[e]) + fx.src[e] % 5 - fx.tgt[e] % 5 for e in range(m)]
    if kind == "shift":
        return [Fraction(w[e]) - (Fraction(3, 2) if e % 3 == 0 else 0) for e in range(m)]
    raise ValueError(kind)


def arcs(fx, e):
    """(u, v, length) for every arc the paths may follow."""
    lens = edge_lengths(fx, e.get("lengths", "unit"))
    mode = e.get("mode", "out")
    out = []
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if lens[i] is None:
            continue
        if not fx.directed or mode == "all":
            out.append((a, b, lens[i]))
            if a != b:
                out.append((b, a, lens[i]))
        elif mode == "out":
            out.append((a, b, lens[i]))
        else:
            out.append((b, a, lens[i]))
    return out


_kept: list = []        # the last results of relax, newest first: a dozen entries ask for the distances of one network


def relax(n, arc_list, sources):
    """Exact distances from the sources (all at 0), or None when a
    negative cycle is reachable."""
    for asked, d in _kept:
        if asked == (n, sources, arc_list):
            return None if d is None else list(d)
    # in whole numbers of one unit: the same comparisons, sooner
    scale = exact_lengths.scale_of(length for *_, length in arc_list)
    d = _relaxed(n, [(u, v, exact_lengths.whole(length, scale)) for u, v, length in arc_list], sources)
    d = None if d is None else [None if x is None else Fraction(x) / scale for x in d]
    _kept.insert(0, ((n, list(sources), list(arc_list)), d))
    del _kept[MAX_KEPT:]
    return None if d is None else list(d)


def _relaxed(n, arc_list, sources):
    d = [None] * n
    for s in sources:
        d[s] = 0
    for _ in range(n + 1):
        changed = False
        for u, v, length in arc_list:
            if d[u] is None:
                continue
            alt = d[u] + length
            if d[v] is None or alt < d[v]:
                d[v] = alt
                changed = True
        if not changed:
            return d
    return unit.nothing("a cycle of negative length: no shortest paths")


def mark(x):
    return INFINITE if x is None else float(x)


def predecessors(n, arc_list, d):
    preds = [set() for _ in range(n)]
    for u, v, length in arc_list:
        if u != v and d[u] is not None and d[v] is not None and d[u] + length == d[v]:
            preds[v].add(u)
    return preds


def on_path_predecessors(n, preds, source):
    """u precedes v when some shortest path from `source` to v ends with the arc u -> v. A path
    visits no node twice, so the tight arc u -> v (d(u) + len = d(v)) counts only when a shortest
    path to u avoids v: u is reached from the source along tight arcs with v taken out. With
    positive lengths every tight arc qualifies (a shortest path to u cannot pass the farther v);
    with a zero-length edge a tight arc can lie on no shortest path (an undirected edge u - v of
    length 0 is tight both ways, but only the end nearer the source precedes the other; an arc
    of length 0 into the source, or a loop, precedes nothing)."""
    succ = [[] for _ in range(n)]
    for v in range(n):
        for u in preds[v]:
            succ[u].append(v)
    out = [set() for _ in range(n)]
    for v in range(n):
        if v == source or not preds[v]:
            continue
        seen, stack = {source}, [source]
        while stack:
            x = stack.pop()
            for y in succ[x]:
                if y != v and y not in seen:
                    seen.add(y)
                    stack.append(y)
        out[v] = {u for u in preds[v] if u in seen}
    return out


def count_paths(n, preds, source):
    """sigma[t]: the number of shortest paths from `source` to t, each a path (no node twice)
    whose every arc is a predecessor arc. When the predecessor arcs hold no cycle, the
    recurrence sigma(v) = sum of sigma(u) over predecessors u, taken in a topological order
    of those arcs (an order by distance is not one where an arc has length 0 or below: both
    ends of a zero-length arc are at the same distance). Where they hold a cycle (a zero-length
    edge of an undirected network is one: each end precedes the other), the recurrence would
    count walks, of which there are infinitely many; the paths are then listed one by one, by
    a depth-first search along predecessor arcs that never revisits a node, and None is
    returned when that takes more than ENUM_MAX_STEPS steps."""
    succ = [[] for _ in range(n)]
    indeg = [0] * n
    for v in range(n):
        for u in sorted(preds[v]):
            succ[u].append(v)
            indeg[v] += 1
    order, queue = [], [v for v in range(n) if indeg[v] == 0]
    while queue:
        u = queue.pop()
        order.append(u)
        for v in succ[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)
    sigma = [0] * n
    if len(order) == n:
        for v in order:
            sigma[v] = 1 if v == source else sum(sigma[u] for u in preds[v])
        return sigma
    on_path = [False] * n
    steps = 0
    stack = [(source, iter(succ[source]))]
    on_path[source] = True
    sigma[source] = 1
    while stack:
        v, it = stack[-1]
        w = next(it, None)
        if w is None:
            stack.pop()
            on_path[v] = False
            continue
        if on_path[w]:
            continue
        steps += 1
        if steps > ENUM_MAX_STEPS:
            return unit.nothing(f"more than {ENUM_MAX_STEPS} steps along edges of length 0 to list the shortest paths")
        sigma[w] += 1
        on_path[w] = True
        stack.append((w, iter(succ[w])))
    return sigma


def simple_paths(n, arc_list, s, t):
    best = {}
    for u, v, length in arc_list:
        if u != v and ((u, v) not in best or length < best[(u, v)]):
            best[(u, v)] = length
    nbrs = [[] for _ in range(n)]
    for (u, v) in sorted(best):
        nbrs[u].append(v)
    out = []
    path = [s]

    def go():
        v = path[-1]
        if v == t:
            out.append(sum((best[(a, b)] for a, b in zip(path, path[1:])), Fraction(0)))
            return
        for w in nbrs[v]:
            if w not in path:
                path.append(w)
                go()
                path.pop()

    go()
    return sorted(out)


def shortest_first(n, arc_list, s, t, k):
    """The lengths of the k shortest simple paths from s to t, shortest first, without listing all paths. h(v) is the
    exact distance from v to t (relax on the arcs turned round). A simple path that begins with p and ends at t is
    no shorter than f(p) = the length of p plus h of p's last node, and f does not fall when p grows by an arc, since
    h(v) <= len(v, w) + h(w). So the beginnings are taken in the order of f, each replaced by its extensions to the
    nodes it has not visited, and a path that arrives at t when it is taken is no longer than anything still to come:
    the first k that arrive are the k shortest. None where a cycle of negative length reaches t: h does not exist
    there."""
    best = {}
    for u, v, length in arc_list:
        if u != v and ((u, v) not in best or length < best[(u, v)]):
            best[(u, v)] = length
    h = relax(n, [(v, u, length) for (u, v), length in sorted(best.items())], [t])
    if h is None:
        return unit.nothing("a cycle of negative length reaches the target: no bound to list the simple paths by")
    if h[s] is None:
        return []
    nbrs = [[] for _ in range(n)]
    for (u, v) in sorted(best):
        if h[v] is not None:
            nbrs[u].append(v)
    out, steps, pushed = [], 0, 1
    heap = [(h[s], 0, Fraction(0), (s,))]         # of equal bounds the newest first: towards the target, not across
    while heap and len(out) < k:
        _f, _, g, path = heapq.heappop(heap)
        v = path[-1]
        if v == t:
            out.append(g)
            continue
        for w in nbrs[v]:
            if w not in path:
                steps += 1
                unit.within(steps, ENUM_MAX_STEPS, "simple paths begun to find the shortest")
                heapq.heappush(heap, (g + best[(v, w)] + h[w], -pushed, g + best[(v, w)], path + (w,)))
                pushed += 1
    return out


NEGATIVE = "a cycle of negative length: no shortest distances"
MANY = "edges of length 0 tie more shortest paths than are listed"


def compute(spec, fx):
    e = spec["params"]
    fn = e["fn"]
    n = fx.n
    a = arcs(fx, e)
    cutoff = e.get("cutoff")

    def cut(x):
        return None if x is None or (cutoff is not None and x > Fraction(cutoff)) else x

    if n == 0 and fn == "paths_k_shortest":
        raise unit.Declined("no nodes")
    # relax gives None where a source reaches a cycle of negative length: no shortest distances
    if n and fn in ("paths_predecessors", "paths_count", "paths_all_shortest") and relax(n, a, [0]) is None:
        raise unit.Declined(NEGATIVE)
    if fn == "paths_sssp":
        rows = [relax(n, a, [s]) for s in range(n)]
        if None in rows:
            raise unit.Declined(NEGATIVE)
        return [tuple(mark(cut(x)) for x in d) for d in rows]
    if fn == "paths_multi_source":
        d0, d1 = relax(n, a, [0]), relax(n, a, [n - 1])
        if d0 is None or d1 is None:
            raise unit.Declined(NEGATIVE)
        return [mark(min((x for x in (p, q) if x is not None), default=None))
                for p, q in zip(d0, d1)]
    if fn == "paths_predecessors":
        d = relax(n, a, [0])
        tight = predecessors(n, a, d)
        if e.get("relation") != "tight":
            preds = on_path_predecessors(n, tight, 0)
        else:
            # the bare relation d(u) + len(u, v) = d(v), two tools' reading: a loop of length 0 at a
            # reached node v gives d(v) + 0 = d(v), so v precedes itself
            preds = tight
            for u, v, length in a:
                if u == v and d[u] is not None and length == 0:
                    preds[v].add(u)
            if n and e.get("source_predecessors", True) is False:
                preds[0] = set()          # the shortest path to the source is the one of no edge
        return [tuple(v * (n + 1) + u for u in sorted(preds[v])) or (v * (n + 1) + n,)
                for v in range(n)]
    if fn == "paths_negative":
        d = relax(n, a, [0])
        return [NEGATIVE_CYCLE] if d is None else [mark(x) for x in d]
    if fn == "paths_negative_cycle":
        return [1.0 if relax(n, a, list(range(n))) is None else 0.0]
    if fn in ("paths_johnson", "paths_floyd_warshall"):
        if relax(n, a, list(range(n))) is None:
            return [NEGATIVE_CYCLE]
        return [tuple(mark(x) for x in relax(n, a, [s])) for s in range(n)]
    if fn == "paths_count":
        d = relax(n, a, [0])
        sigma = count_paths(n, predecessors(n, a, d), 0)
        if sigma is None:
            raise unit.Declined(MANY)
        return [float(x) for x in sigma]
    if fn == "paths_all_shortest":
        d = relax(n, a, [0])
        if d[n - 1] is None:
            return []
        preds = predecessors(n, a, d)
        paths, steps, listed = [], 0, 0
        path, before, on_path = [n - 1], [iter(sorted(preds[n - 1]))], {n - 1}      # from the end, a search that visits no node twice
        while path:
            if path[-1] == 0:
                paths.append(path[::-1])
                listed += len(path)
                unit.within(len(paths), ENUM_MAX_PATHS, "shortest paths between two nodes")
                unit.within(listed, ENUM_MAX_LISTED, "nodes on the shortest paths between two nodes")
            u = None if path[-1] == 0 else next((x for x in before[-1] if x not in on_path), None)
            if u is None:
                before.pop()
                on_path.discard(path.pop())
                continue
            steps += 1
            unit.within(steps, ENUM_MAX_STEPS, "steps to list the shortest paths between two nodes")
            path.append(u)
            before.append(iter(sorted(preds[u])))
            on_path.add(u)
        return [tuple(i * n + v for i, v in enumerate(p)) for p in paths]
    if fn == "paths_k_shortest":
        k = int(e.get("k", 10))
        ordered = shortest_first(n, a, 0, n - 1, k)
        if n > MAX_NODES_ENUMERATION:
            return None if ordered is None else [float(x) for x in ordered]
        listed = simple_paths(n, a, 0, n - 1)[:k]
        if ordered is not None and ordered != listed:
            raise AssertionError(f"the simple paths in the order of their bound give {ordered}, all of them listed {listed}")
        return [float(x) for x in listed]
    raise ValueError(f"no definition oracle for {fn}")


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, spec, fx):
    fn = spec["params"]["fn"]
    if fn == "paths_k_shortest":
        pass                    # by its steps (shortest_first), whatever the number of nodes
    elif fn not in FROM_ONE:
        unit.within(fx.n, MAX_NODES)
    elif fx.n > MAX_NODES:
        unit.within(fx.n * len(fx.src) * (1 if fx.directed else 2), MAX_RELAXED, "steps along an arc from one node")
    return compute(spec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
