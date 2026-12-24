#!/usr/bin/env python3
"""Definition oracle for isomorphism, induced subgraph isomorphism,
monomorphism, the quick isomorphism checks, and tree isomorphism. Shares
no code with the candidate:

- mappings: injective node maps built one node at a time, each partial map
  checked against the definition (equal edge multiplicities for every pair
  of mapped nodes, or no more in the pattern for monomorphisms; equal
  labels), counted up to 5000; isomorphisms by every permutation on
  networks of at most 8 nodes;
- quick checks: per-node degree, triangle, and maximal-clique counts by
  brute force over node triples and subsets;
- trees: canonical parenthesis strings rooted at a centre.

    python3 oracles/isomorphism_definition_oracle.py
"""

from __future__ import annotations

import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "isomorphism"
CAP = 5000
ISO_MAX_NODES = 8
MAX_CLIQUES = 10 ** 6  # beyond this many maximal cliques, no value (could_be_iso_dtc)


class TooManyCliques(Exception):
    pass
PATTERNS = {
    "path3": (3, [(0, 1), (1, 2)]),
    "triangle": (3, [(0, 1), (1, 2), (2, 0)]),
    "star3": (4, [(0, 1), (0, 2), (0, 3)]),
    "cycle4": (4, [(0, 1), (1, 2), (2, 3), (3, 0)]),
    "feedforward": (3, [(0, 1), (1, 2), (0, 2)]),
}


def counts(pairs, directed):
    c = {}
    for a, b in pairs:
        k = (a, b) if directed else frozenset((a, b))
        c[k] = c.get(k, 0) + 1
    return c


def mult(c, a, b, directed):
    return c.get((a, b) if directed else frozenset((a, b)), 0)


def count_maps(sg, fg, problem, directed, labels):
    (ns, ps), (nf, pf) = sg, fg
    cs, cf = counts(ps, directed), counts(pf, directed)
    mono = problem == "mono"
    total = 0
    m = []

    def ok_pair(u, w):
        s = mult(cs, u, w, directed)
        f = mult(cf, m[u], m[w], directed)
        return s <= f if mono else s == f

    def rec():
        nonlocal total
        if total >= CAP:
            return
        u = len(m)
        if u == ns:
            total += 1
            return
        for x in range(nf):
            if x in m or (labels and x % 2 != u % 2):
                continue
            m.append(x)
            if all(ok_pair(u, w) and (not directed or ok_pair(w, u)) for w in range(u + 1)):
                rec()
            m.pop()
    rec()
    return min(total, CAP)


def count_isos(fx, other, labels):
    n = fx.n
    pf = list(zip(fx.src, fx.tgt))
    cs, cf = counts(other[1], fx.directed), counts(pf, fx.directed)
    total = 0
    for perm in itertools.permutations(range(n)):
        if labels and any(u % 2 != perm[u] % 2 for u in range(n)):
            continue
        if all(mult(cs, u, w, fx.directed) == mult(cf, perm[u], perm[w], fx.directed)
               for u in range(n) for w in range(n)):
            total += 1
            if total >= CAP:
                break
    return total


def props(n, pairs, directed, which):
    deg = [0] * n
    for a, b in pairs:
        deg[a] += 1
        deg[b] += 1
    adj = [set() for _ in range(n)]
    for a, b in pairs:
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    rows = [[] for _ in range(n)]
    tables = []
    for p in which:
        if p == "d":
            for v in range(n):
                rows[v].append(deg[v])
        elif p == "t":
            # Every triangle a < b < c once: b and c among a's higher neighbours.
            tri = [0] * n
            for a in range(n):
                for b in adj[a]:
                    if b <= a:
                        continue
                    for c in adj[a] & adj[b]:
                        if c > b:
                            tri[a] += 1
                            tri[b] += 1
                            tri[c] += 1
            for v in range(n):
                rows[v].append(tri[v])
        elif p == "c":
            cl = [0] * n
            for c in maximal_cliques(adj):
                for v in c:
                    cl[v] += 1
            for v in range(n):
                rows[v].append(cl[v])
        tables.append(sorted(tuple(r) for r in rows))
    return tables


def maximal_cliques(adj):
    """Maximal cliques by Bron and Kerbosch's recursion (1973) with a pivot
    (Tomita, Tanaka and Takahashi 2006): R a clique, P the nodes that extend
    it, X those that extend it but were reported already; R is maximal when P
    and X are empty. Growing every clique, as this did, takes 2^k steps on a
    k-clique and ran out of memory on a 27-clique."""
    out = []

    def expand(r, p, x):
        if not p and not x:
            if r:
                out.append(frozenset(r))
                if len(out) > MAX_CLIQUES:
                    raise TooManyCliques
            return
        pivot = max(p | x, key=lambda u: len(p & adj[u]))
        for v in sorted(p - adj[pivot]):
            expand(r | {v}, p & adj[v], x & adj[v])
            p = p - {v}
            x = x | {v}
    expand(set(), set(range(len(adj))), set())
    return out


def canon(adj, root):
    """AHU canonical string of the tree rooted at root: "(" + the sorted strings
    of the children + ")". Built bottom-up without recursion, as a depth-first
    spanning tree can be as deep as the network is large."""
    parent = {root: -1}
    order = [root]
    for v in order:
        for w in adj[v]:
            if w not in parent:
                parent[w] = v
                order.append(w)
    kids = {v: [] for v in order}
    for v in reversed(order):
        code = "(" + "".join(sorted(kids[v])) + ")"
        if parent[v] == -1:
            return code
        kids[parent[v]].append(code)


def centres(adj):
    """The one or two nodes of least eccentricity, found by peeling leaves."""
    n = len(adj)
    deg = [len(a) for a in adj]
    layer = [v for v in range(n) if deg[v] <= 1]
    left = n
    while left > 2:
        left -= len(layer)
        nxt = []
        for v in layer:
            for w in adj[v]:
                deg[w] -= 1
                if deg[w] == 1:
                    nxt.append(w)
        layer = nxt
    return layer


def tree(fx, depth_first):
    nbrs = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            nbrs[a].add(b)
            nbrs[b].add(a)
    name = {0: 0}
    edges = []
    if depth_first:
        stack, seen = [0], {0}
        while stack:
            v = stack[-1]
            nxt = next((w for w in sorted(nbrs[v]) if w not in seen), None)
            if nxt is None:
                stack.pop()
                continue
            seen.add(nxt)
            name[nxt] = len(name)
            edges.append((name[v], name[nxt]))
            stack.append(nxt)
    else:
        queue = [0]
        for v in queue:
            for w in sorted(nbrs[v]):
                if w not in name:
                    name[w] = len(name)
                    edges.append((name[v], name[w]))
                    queue.append(w)
    adj = [set() for _ in range(len(name))]
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
    return adj


def compute(fx, e):
    fn = e["fn"]
    pf = list(zip(fx.src, fx.tgt))
    if fn == "vf2pp":
        if e["problem"] == "iso":
            n = fx.n
            unit.within(n, ISO_MAX_NODES)     # every permutation is tried: the manifest runs it on at most 8 nodes
            other = (n, [(n - 1 - a, n - 1 - b) for a, b in pf][::-1])
            c = count_isos(fx, other, e.get("labels"))
        else:
            c = count_maps(PATTERNS[e["pattern"]], (fx.n, pf), e["problem"], fx.directed,
                           e.get("labels"))
        return [(c, 1 if c else 0)]
    if fn == "could_be_iso":
        n = fx.n
        if n == 0 and e["against"] == "perturbed":
            raise unit.Declined("no nodes")  # perturbed(fixture) adds the arc (0, n - 1): no such nodes
        other = ([(n - 1 - a, n - 1 - b) for a, b in pf][::-1] if e["against"] == "rev"
                 else pf[1:] + [(0, n - 1)])
        try:
            a = props(n, pf, fx.directed, e["properties"])
            b = props(n, other, fx.directed, e["properties"])
        except TooManyCliques:
            raise unit.Declined(f"more than {MAX_CLIQUES} maximal cliques") from None
        return [int(all(x == y for x, y in zip(a, b)))]
    if fn == "tree_iso":
        if fx.n == 0:
            raise unit.Declined("no nodes")  # the trees are spanning trees from node 0: no such node
        t1, t3 = tree(fx, False), tree(fx, True)
        k = len(t1)
        t2 = [set() for _ in range(k)]
        for v in range(k):
            for w in t1[v]:
                t2[k - 1 - v].add(k - 1 - w)

        def free(a, b):
            if len(a) != len(b):
                return 0
            # An isomorphism maps centres to centres, so one rooting of a at a
            # centre against b at each of its centres decides it.
            ca = canon(a, centres(a)[0])
            return int(any(canon(b, r) == ca for r in centres(b)))

        def rooted(r2):
            return int(canon(t1, 0) == canon(t2, r2))
        fr = free(t1, t2)
        fd = free(t1, t3)
        ro = rooted(k - 1)
        wr = rooted(k - 2) if k > 2 else 0
        return [(fr, fr), (fd, fd), (ro, ro), (wr, wr)]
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
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
