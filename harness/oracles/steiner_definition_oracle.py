#!/usr/bin/env python3
"""Definition oracle for approximate Steiner trees (manifest/
steiner.yaml, which names the statistics).

  bounds  [0, 2 (1 - 1/t) OPT, -OPT] for t terminals: OPT is the weight of
          a minimum Steiner tree in whole numbers, by the Dreyfus-Wagner
          dynamic program and again by an integer program, which must agree
          (steiner_exact.py); both approximations return trees of weight at most
          2 (1 - 1/l) times the optimum for l the leaves of an optimal tree,
          and l <= t (Kou, Markowsky and Berman 1981; Mehlhorn 1988)
  edges   (method kou) the positions in the fixture of the edges of Kou,
          Markowsky and Berman's tree, built as the paper states it: (1) a
          minimum spanning tree of the complete graph on the terminals
          weighted by shortest-path distance, (2) the union of a shortest
          path for each of its edges, (3) a minimum spanning tree of that
          union, (4) non-terminal leaves deleted until none is left. Every
          choice the steps leave open (equal closure trees, equal shortest
          paths, equal spanning trees) is followed, with exact (rational)
          path lengths; the value is written only where every choice gives
          the same tree. Where they give different trees the measure leaves
          the tree to a tie rule, and the manifest declares the fixture
          undefined for this oracle.

    python3 oracles/steiner_definition_oracle.py
"""

from __future__ import annotations

import heapq
import itertools
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "steiner"


def terminal_list(fx, kind):
    terms = list(range(0, fx.n, 3))
    return {"few": terms[:5], "three": terms[:3]}.get(kind, terms)


def unusable(fx, weighted):
    if fx.n == 0:
        return True
    parent = list(range(fx.n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in zip(fx.src, fx.tgt):
        parent[find(a)] = find(b)
    if len({find(v) for v in range(fx.n)}) > 1:
        return True
    pairs = [(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt) if a != b]
    if len(pairs) != len(set(pairs)):
        return True
    return bool(weighted and fx.weighted and any(w < 0 for w in fx.weights))


def optimum(fx, terms, weighted) -> Fraction:
    import steiner_exact        # here: other scripts take terminal_list from this one and need no solver
    return steiner_exact.optimum(fx.n, [(a, b, fx.weights[e] if weighted and fx.weighted else 1.0)
                                        for e, (a, b) in enumerate(zip(fx.src, fx.tgt)) if a != b], terms)


PATH_CAP = 10000


def spanning_trees(edges, ends, weight):
    """Every minimum spanning tree (as a set of edges) of the graph formed by `edges` (each
    edge's ends from `ends`, its weight from `weight`), by exhaustion over edge subsets."""
    nodes = {x for e in edges for x in ends(e)}
    best, found = None, []
    for subset in itertools.combinations(sorted(edges), max(len(nodes) - 1, 0)):
        parent = {x: x for x in nodes}

        def find(x):
            while parent[x] != x:
                x = parent[x]
            return x
        acyclic = True
        for e in subset:
            a, b = (find(x) for x in ends(e))
            if a == b:
                acyclic = False
                break
            parent[a] = b
        if not acyclic:
            continue
        w = sum((weight(e) for e in subset), Fraction(0))
        if best is None or w < best:
            best, found = w, [set(subset)]
        elif w == best:
            found.append(set(subset))
    return found


def kou_trees(fx, terms, weighted):
    """Every tree Kou, Markowsky and Berman's construction can return (see the docstring)."""
    def weight(e):
        return Fraction(fx.weights[e]) if weighted and fx.weighted else Fraction(1)

    def ends(e):
        return (fx.src[e], fx.tgt[e])
    adj = [[] for _ in range(fx.n)]
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a != b:
            adj[a].append((b, e))
            adj[b].append((a, e))

    def dijkstra(s):
        """Exact distances from s, then every predecessor arc on a shortest path: (u, e) for
        each edge e = uv with d(u) + w(e) = d(v), taken after the distances are final, so that an
        edge of weight 0 between two nodes at the same distance counts both ways (a predecessor
        list built during the search misses it when v was settled before u)."""
        dist, done, heap = {s: Fraction(0)}, set(), [(Fraction(0), s)]
        while heap:
            d, u = heapq.heappop(heap)
            if u in done:
                continue
            done.add(u)
            for v, e in adj[u]:
                nd = d + weight(e)
                if v not in dist or nd < dist[v]:
                    dist[v] = nd
                    heapq.heappush(heap, (nd, v))
        pred = {v: [] for v in dist}
        for u in dist:
            for v, e in adj[u]:
                if v != s and dist[u] + weight(e) == dist[v]:
                    pred[v].append((u, e))
        return dist, pred
    sp = {t: dijkstra(t) for t in terms}

    def shortest_paths(a, b):
        """Every simple shortest a-b path, as edge lists; with edges of weight 0 the predecessor
        arcs can form cycles, which a path does not repeat."""
        pred = sp[a][1]

        out, back, seen, left = [], [], {b}, [(b, iter(pred[b]))]     # back: the edges walked from b
        while left:
            v, arcs = left[-1]
            if v == a:
                out.append(back[::-1])
                if len(out) > PATH_CAP:
                    raise unit.Declined(f"more than {PATH_CAP} shortest paths between two terminals")
                arcs = iter(())
            step = next(((u, e) for u, e in arcs if u not in seen), None)
            if step is None:
                left.pop()
                seen.discard(v)
                if back:
                    back.pop()
            else:
                seen.add(step[0])
                back.append(step[1])
                left.append((step[0], iter(pred[step[0]])))
        return out
    closure = [(a, b) for i, a in enumerate(terms) for b in terms[i + 1:]]
    closure_trees = spanning_trees(range(len(closure)), lambda k: closure[k],
                                   lambda k: sp[closure[k][0]][0][closure[k][1]])
    trees = set()
    for tree in closure_trees:
        for choice in itertools.product(*(shortest_paths(*closure[k]) for k in sorted(tree))):
            union = {e for path in choice for e in path}
            for span in spanning_trees(union, ends, weight):
                while True:
                    degree: dict = {}
                    for e in span:
                        for x in ends(e):
                            degree[x] = degree.get(x, 0) + 1
                    leaves = {e for e in span
                              if any(degree[x] == 1 and x not in terms for x in ends(e))}
                    if not leaves:
                        break
                    span -= leaves
                trees.add(tuple(sorted(span)))
    return trees


def compute(fx, spec):
    weighted = bool(spec.get("weighted"))
    if fx.n == 0:
        return []
    if unusable(fx, weighted):
        raise unit.Refused("no single answer: a disconnected network, a parallel edge or a negative weight")
    if spec.get("stat") == "edges":
        trees = kou_trees(fx, terminal_list(fx, spec.get("terminals", "third")), weighted)
        if len(trees) != 1:
            raise unit.Declined(f"Kou's construction gives {len(trees)} different trees")
        return [float(e) for e in next(iter(trees))]
    terms = terminal_list(fx, spec.get("terminals", "third"))
    opt = optimum(fx, terms, weighted)
    t = len(terms)
    return [0, float(2 * (1 - Fraction(1, t)) * opt) if t else 0.0, -float(opt)]


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
