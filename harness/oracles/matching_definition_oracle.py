#!/usr/bin/env python3
"""Definition oracle for matchings (exhaustive search over vertex subsets
on networks of at most 16 nodes), the matching tests, the documented
colouring orders, maximal independent sets, square clustering (the
published pairwise formula), and generalized degree.

    python3 oracles/matching_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, applies  # noqa: E402
import unit  # noqa: E402
from runner import objects  # noqa: E402

ORACLE = "definition"
AREA = "matching"
MAX_NODES = 16


def pair_weights(fx, best):
    w = {}
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            continue
        k = (min(a, b), max(a, b))
        x = fx.weights[i] if fx.weighted else 1.0
        w[k] = x if k not in w else best(w[k], x)
    return w


def optimum(fx, w, key):
    n = fx.n
    nbrs = {v: [] for v in range(n)}
    for (a, b), x in w.items():
        nbrs[a].append((b, x))
        nbrs[b].append((a, x))

    @lru_cache(maxsize=None)
    def best(mask):
        v = next((v for v in range(n) if not mask >> v & 1), None)
        if v is None:
            return (0, 0.0)
        m2 = mask | 1 << v
        top = best(m2)
        for u, x in nbrs[v]:
            if not m2 >> u & 1:
                c, s = best(m2 | 1 << u)
                cand = (c + 1, s + x)
                if key(cand) > key(top):
                    top = cand
        return top
    return best(0)


def nx_degree(fx, v):
    return sum((a == v) + (b == v) for a, b in zip(fx.src, fx.tgt))


def colour(fx, order, avoid="neighbours"):
    """Greedy colouring in the given order: each node takes the smallest colour none of its
    neighbours has. A colouring is one of the underlying undirected graph: two nodes joined by
    an arc are neighbours whichever way it points, so on a directed network a node avoids the
    colours of its predecessors as of its successors (loops left out, parallel edges once).
    With `avoid` "successors" a node avoids the colours of the nodes it points to only: what
    NetworkX's greedy_color does on a DiGraph, an entry of its own; the result can give both
    ends of an arc one colour and is then no colouring (finding F220)."""
    if avoid == "successors" and fx.directed:
        nb = {v: set() for v in range(fx.n)}
        for a, b in zip(fx.src, fx.tgt):
            if a != b:
                nb[a].add(b)
    else:
        nb = simple_adj(fx)
    c = {}
    for u in order:
        used = {c[v] for v in nb[u] if v in c}
        c[u] = next(k for k in range(fx.n + 1) if k not in used)
    return [c[v] for v in range(fx.n)]


def simple_adj(fx):
    adj = {v: set() for v in range(fx.n)}
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    return adj


def dsatur(fx, tie=lambda v: v, among="uncoloured", avoid="neighbours"):
    """Brelaz (1979): colour the uncoloured node whose neighbours show the most distinct colours; among
    equals, the one with the most neighbours still uncoloured (its degree in the uncoloured subgraph, on
    the simple graph); among those any one, here the one of least `tie`, the lowest node number unless told
    otherwise. The paper is on undirected graphs, and a colouring of a directed network is one of its
    underlying undirected graph: neighbours are the nodes joined by an arc of either direction, for
    the colours a node avoids, for its saturation and for its degree.
    With `among` "all" the degree is the one in the whole multigraph (parallel edges, and a loop twice),
    and with `avoid` "successors" a node of a directed network avoids the colours of the nodes it
    points to only, while its saturation counts the colours of the nodes that point to it: the
    rules NetworkX follows, an entry of their own (the second can give both ends of an arc one
    colour, finding F220)."""
    adj = simple_adj(fx)
    whole = [nx_degree(fx, v) for v in range(fx.n)]
    if avoid == "successors" and fx.directed:
        nb = {v: set() for v in range(fx.n)}
        for a, b in zip(fx.src, fx.tgt):
            if a != b:
                nb[a].add(b)
    else:
        nb = adj
    # seen[v]: the colours counted in v's saturation
    seen = {v: set() for v in range(fx.n)}
    c = {}
    while len(c) < fx.n:
        u = max((v for v in range(fx.n) if v not in c),
                key=lambda v: (len(seen[v]), whole[v] if among == "all" else sum(w not in c for w in adj[v]),
                               -tie(v)))
        used = {c[v] for v in nb[u] if v in c}
        c[u] = next(k for k in range(fx.n + 1) if k not in used)
        for v in nb[u]:
            seen[v].add(c[u])
    return [c[v] for v in range(fx.n)]


def order_for(fx, strategy, tie=lambda v: v):
    """The node order of a greedy colouring. Smallest-last (Matula and Beck 1983) and the independent-set
    strategy take a node of least degree and leave open which; largest-first (Welsh and Powell 1967)
    leaves open the order of nodes of equal degree, and the connected-sequential orders the start of
    each component and the order of a node's neighbours. This script takes the one of least `tie`,
    the lowest node number unless told otherwise. Where another choice changes the colours the
    manifest declares the row not uniquely defined (scripts/tests/test_tie_choices.py tries others)."""
    n = fx.n
    if strategy == "largest_first":
        return sorted(range(n), key=lambda v: (-nx_degree(fx, v), tie(v)))
    adj = simple_adj(fx)
    if strategy == "smallest_last":
        alive = set(range(n))
        out = []
        while alive:
            v = min(alive, key=lambda x: (len(adj[x] & alive), tie(x)))
            out.append(v)
            alive.remove(v)
        return out[::-1]
    if strategy == "independent_set":
        left = set(range(n))
        out = []
        while left:
            alive = set(left)
            while alive:
                v = min(alive, key=lambda x: (len(adj[x] & alive), tie(x)))
                out.append(v)
                left.discard(v)
                alive -= adj[v] | {v}
        return out
    seen, out = set(), []
    for root in sorted(range(n), key=tie):
        if root in seen:
            continue
        seen.add(root)
        out.append(root)
        if strategy == "connected_sequential_bfs":
            queue = [root]
            for v in queue:
                for w in sorted(adj[v], key=tie):
                    if w not in seen:
                        seen.add(w)
                        out.append(w)
                        queue.append(w)
        else:
            # an iterator per open node, not recursion: a path as long as the network goes deeper than
            # Python's recursion limit
            stack = [iter(sorted(adj[root], key=tie))]
            while stack:
                w = next((w for w in stack[-1] if w not in seen), None)
                if w is None:
                    stack.pop()
                    continue
                seen.add(w)
                out.append(w)
                stack.append(iter(sorted(adj[w], key=tie)))
    return out


def square(fx):
    adj = simple_adj(fx)
    out = []
    for v in range(fx.n):
        nb = sorted(adj[v])
        num = den = 0
        for i, u in enumerate(nb):
            for w in nb[i + 1:]:
                q = len(adj[u] & adj[w] - {v})
                theta = 1 if w in adj[u] else 0
                a = (len(adj[u]) - (1 + q + theta)) + (len(adj[w]) - (1 + q + theta))
                num += q
                den += a + q
        out.append(num / den if den > 0 else math.nan)
    return out


def compute(fx, e):
    fn = e["fn"]
    weighted = bool(e.get("weighted"))
    if fn in ("max_weight_matching", "min_weight_matching"):
        if fx.n > MAX_NODES:
            return None
        low = fn == "min_weight_matching"
        w = pair_weights(fx, min if low else max)
        if not weighted:
            w = {k: 1.0 for k in w}
        if low:
            c, s = optimum(fx, w, lambda t: (t[0], -t[1]))
        elif e.get("max_cardinality"):
            c, s = optimum(fx, w, lambda t: t)
        elif weighted:
            c, s = optimum(fx, w, lambda t: t[1])
            c = -1  # heaviest matchings may differ in size
        else:
            c, s = optimum(fx, w, lambda t: t)
        return [(c, s, 1)]
    edges = {(a, b) for a, b in zip(fx.src, fx.tgt)}
    if not fx.directed:
        edges |= {(b, a) for a, b in edges}

    def checks(pairs):
        used = set()
        ok = True
        for a, b in pairs:
            if a == b or (a, b) not in edges or a in used or b in used:
                ok = False
            used |= {a, b}
        maximal = ok and not any(a != b and a not in used and b not in used for a, b in edges)
        return [int(ok), int(maximal), int(ok and len(used) == fx.n)]

    def greedy():
        adj = {v: {} for v in range(fx.n)}
        for a, b in zip(fx.src, fx.tgt):
            adj[a][b] = True
            adj[b][a] = True
        seen, used, out = set(), set(), []
        for u in range(fx.n):
            for v in adj[u]:
                if v not in seen and u != v and u not in used and v not in used:
                    out.append((u, v))
                    used |= {u, v}
            seen.add(u)
        return out
    if fn == "maximal_matching":
        return [(min(p), max(p)) for p in greedy()]
    if fn == "check_matching":
        if e["pairs"] == "candidate":
            pairs = [(fx.src[i], fx.tgt[i]) for i in range(0, len(fx.src), 2)]
            # NetworkX receives a set: a pair listed twice counts once.
            pairs = list(dict.fromkeys(pairs))
        else:
            pairs = greedy()
        return checks(pairs)
    if fn == "greedy_color":
        if e["strategy"] == "saturation_largest_first":
            return dsatur(fx, among=e.get("among", "uncoloured"), avoid=e.get("avoid", "neighbours"))
        return colour(fx, order_for(fx, e["strategy"]), e.get("avoid", "neighbours"))
    if fn == "greedy_color_valid":
        if e["strategy"] == "saturation_largest_first":
            colours = dsatur(fx)
        else:
            colours = colour(fx, order_for(fx, e["strategy"]))
        adj = simple_adj(fx)
        proper = all(colours[a] != colours[b] for a in adj for b in adj[a])
        if e["strategy"] == "smallest_last":
            # degeneracy: the largest degree met when repeatedly removing a
            # node of least degree
            alive = set(range(fx.n))
            bound = 0
            while alive:
                v = min(alive, key=lambda x: (len(adj[x] & alive), x))
                bound = max(bound, len(adj[v] & alive))
                alive.remove(v)
            bound += 1
        else:
            bound = max((len(adj[v]) for v in adj), default=0) + 1
        return [int(proper), int(len(set(colours)) <= bound)]
    if fn == "mis_check":
        return [(1, 1, 1)]
    if fn == "square_clustering":
        return square(fx)
    if fn == "generalized_degree":
        adj = simple_adj(fx)
        out = []
        for v in range(fx.n):
            tally = {}
            for w in adj[v]:
                k = len(adj[v] & adj[w])
                tally[k] = tally.get(k, 0) + 1
            out.append(tuple(x for k in sorted(tally) for x in (k, tally[k])))
        return out
    return None


def undefined(fx, spec):
    o = spec["oracles"][ORACLE]
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    return fx.name in o.get("undefined_on", []) or tags & set(o.get("undefined_when", []))


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    if ORACLE not in v["oracles"] or not applies(v, fx) or undefined(fx, v):
        return None
    if v.get("object") and v["object"]["check"] == "maximal_matching":
        return [1, 1]         # a matching to which no edge can be added exists on every graph
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
