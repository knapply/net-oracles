#!/usr/bin/env python3
# oracle-env: pyigraph
# oracle-entries: pyigraph in isomorphism nx_shims trees
"""Golden values from python-igraph (Csardi and Nepusz 2006, GPL: run as a black box, only its public
documentation is read) for entries that one tool alone had answered:

- could_be_iso_*: igraph's degrees, triangles per node and maximal cliques per node of the two graphs.
  Two isomorphic graphs have the same sorted tables of them; the script only sorts and compares.
- nxs_from_prufer: igraph's tree of a Pruefer sequence, each node's neighbours in the order of
  igraph's edge ids, which is the order in which its decoding added the edges.
- tree_mst_edges_*, tree_maxst_edges_kruskal: igraph's minimum spanning forest. Where weights tie, the
  entries take the edge met first in their stated order of the edges (node by node, each node's
  neighbours as first met, parallel edges by position). The position of an edge in the order (weight,
  place in that order) is a weight without ties, so there is one minimum spanning forest, whichever
  algorithm finds it; igraph gets these positions as weights and runs the algorithm the entry names
  (its Kruskal for Boruvka's, which it does not have).

    ~/oracle-envs/pyigraph/bin/python oracles/relations_pyigraph_oracle.py
"""

from __future__ import annotations

import sys

import igraph as ig

from tool_common import cell_of, weights  # noqa: I001  (puts the harness on the path)
from derived import nx_shims as derived  # noqa: E402
import unit  # noqa: E402

ORACLE = "pyigraph"
AREA = ("isomorphism", "nx_shims", "trees")
# igraph lists maximal cliques with no limit on their number, so a graph that may have too many to hold
# gets no value: a graph of degeneracy d has at most (n - d) 3^(d/3) (Eppstein, Loeffler and Strash 2010).
MAX_CLIQUES = 10 ** 12


def tables(n, pairs, directed, which):
    """Per property, igraph's count at every node."""
    g = ig.Graph(n=n, edges=pairs, directed=directed)
    simple = ig.Graph(n=n, edges=pairs).simplify()
    out = []
    for p in which:
        if p == "d":
            out.append(g.degree(mode="all", loops=True))
        elif p == "t":
            count = [0] * n
            for t in simple.cliques(min=3, max=3):
                for v in t:
                    count[v] += 1
            out.append(count)
        else:
            d = max(simple.coreness(), default=0)
            if (n - d) * 3 ** (d / 3) > MAX_CLIQUES:
                return None
            count = [0] * n
            for c in simple.maximal_cliques():
                for v in c:
                    count[v] += 1
            out.append(count)
    return sorted(zip(*out))


def could_be_iso(fx, e):
    n, pairs = fx.n, list(zip(fx.src, fx.tgt))
    if e["against"] == "rev":
        other = [(n - 1 - a, n - 1 - b) for a, b in pairs]
    elif n == 0:
        return None
    else:
        other = pairs[1:] + [(0, n - 1)]
    a, b = (tables(n, ps, fx.directed, e["properties"]) for ps in (pairs, other))
    return None if a is None or b is None else [int(a == b)]


def from_prufer(fx):
    k, _ = derived.bfs_tree(fx)
    if k < 3:
        return []
    seq = derived.prufer_sequence(k)
    near = [[] for _ in range(k)]
    for a, b in ig.Graph.Prufer(seq).get_edgelist():
        near[a].append(b)
        near[b].append(a)
    return [tuple(r) for r in near]


def forest(fx, e):
    w = weights(fx) if e.get("weighted") else [1.0] * len(fx.src)
    near = [{} for _ in range(fx.n)]
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        near[a].setdefault(b, []).append(i)
        if a != b:
            near[b].setdefault(a, []).append(i)
    listed = [i for a, row in enumerate(near) for b, ids in row.items() if b >= a for i in ids]
    # an edge is listed at its smaller end, the node met first
    listed.sort(key=lambda i: -w[i] if e.get("maximum") else w[i])
    rank = {i: r for r, i in enumerate(listed)}
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)))
    method = "prim" if e.get("algorithm") == "prim" else "kruskal"
    kept = g.spanning_tree(weights=[rank[i] + 1 for i in range(len(w))], return_tree=False, method=method)
    return [(min(fx.src[i], fx.tgt[i]), max(fx.src[i], fx.tgt[i]), w[i]) for i in sorted(kept, key=rank.get)]


def compute(variant, spec, fx):
    e = spec["params"]
    if e["fn"] == "could_be_iso":
        return could_be_iso(fx, e)
    if e["fn"] == "nxs_from_prufer" and e.get("ordered", True):
        return from_prufer(fx)
    if e["fn"] == "spanning_tree":
        return forest(fx, e)
    return None


def version() -> str:
    return f"python-igraph {ig.__version__}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
