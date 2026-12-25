#!/usr/bin/env python3
# oracle-env: pyigraph
# oracle-entries: pyigraph in isomorphism nx_shims trees community_nx nx_order cycles bipartite_nx roles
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
- nx_girvan_newman, nx_edge_betweenness_partition: igraph's edge betweenness communities, the
  dendrogram cut at each number of groups. The values are held where every choice among tied edges
  gives the same partition; the _lawful entries check igraph's own choice.
- nxo_kosaraju, nxo_biconnected: igraph's strong and biconnected components, as sets.
- cyc_basis, nxs_cycle_basis: igraph's fundamental cycles, and bipartite_color its two sides, held
  against the property of the entry (object checks).
- classical_mds_points, classical_mds_stress: igraph's layout_mds of igraph's own distances, given with
  a complete graph so that igraph does not lay the components out one by one. Nothing where the
  second eigenvalue repeats the first or the third: igraph's axes have wrong lengths there on some
  networks (finding F212: star8, complete6).

    ~/oracle-envs/pyigraph/bin/python oracles/relations_pyigraph_oracle.py
"""

from __future__ import annotations

import math
import sys

import igraph as ig
import numpy as np

from tool_common import cell_of, weights  # noqa: I001  (puts the harness on the path)
from common import NA  # noqa: E402
from derived import nx_shims as derived  # noqa: E402
import unit  # noqa: E402
from runner import objects  # noqa: E402

ORACLE = "pyigraph"
AREA = ("isomorphism", "nx_shims", "trees", "community_nx", "nx_order", "cycles", "bipartite_nx", "roles")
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
    if k < 2:
        return [NA]           # a sequence encodes a tree of two nodes or more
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


def simple(fx, loops=False):
    edges = sorted({(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt) if loops or a != b})
    return ig.Graph(n=fx.n, edges=edges)


def division(fx, e):
    """igraph's groups, numbered by their smallest node: at each of the first levels, or at k groups."""
    g = simple(fx)
    k = e.get("k")
    if k is not None and k > fx.n:
        raise unit.Refused("fewer nodes than the sets asked for")
    start = len(g.connected_components())
    cuts = [max(k, start)] if k else range(start + 1, min(start + e["level"], fx.n) + 1)
    dendrogram = g.community_edge_betweenness(directed=False) if g.ecount() else None
    out = []
    for c in cuts:
        label = dendrogram.as_clustering(c).membership if dendrogram and c > start else \
            g.connected_components().membership
        number = {}
        out.append([number.setdefault(x, len(number)) for x in label])
    return out[0] if k else [tuple(level[v] for level in out) for v in range(fx.n)]


def named(g):
    """The subgraphs of igraph's biconnected components, each edge with its number in g."""
    g.es["name"] = list(range(g.ecount()))
    return g.biconnected_components().subgraphs()


def fundamental_cycles(fx, loops):
    """The nodes of each fundamental cycle, in turn (igraph gives its edges)."""
    g, out = simple(fx, loops), []
    for ids in g.fundamental_cycles():
        near = {}
        for i in ids:
            a, b = g.es[i].tuple
            near.setdefault(a, []).append(b)
            near.setdefault(b, []).append(a)
        at = min(near)
        walk, before = [at], None
        while True:
            step = [x for x in near[at] if x != before] or [before]
            before, at = at, step[0]
            if at == walk[0]:
                break
            walk.append(at)
        out.append(tuple(walk))
    return out


def scaling(fx, e):
    if fx.n <= e["k"]:
        raise unit.Refused("k dimensions need more than k nodes")
    rows = simple(fx).distances()
    far = max(x for r in rows for x in r if x != math.inf) + 1
    d = [[far if x == math.inf else x for x in r] for r in rows]
    mean = [sum(x * x for x in r) / fx.n for r in d]
    b = np.array([[-(d[i][j] ** 2 - mean[i] - mean[j] + sum(mean) / fx.n) / 2 for j in range(fx.n)]
                  for i in range(fx.n)])
    top = np.linalg.eigvalsh(b)[::-1][:3]
    if any(x > 1e-9 * top[0] and w - x < 1e-6 * top[0] for w, x in zip(top, top[1:])):
        return None           # an eigenvalue that repeats: finding F212
    pts = ig.Graph.Full(fx.n).layout_mds(dist=d, dim=2).coords
    if e["output"] == "points":
        return [tuple(p) for p in pts]
    pairs = [(math.dist(pts[i], pts[j]), d[i][j]) for i in range(fx.n) for j in range(i)]
    return [math.sqrt(sum((x - y) ** 2 for x, y in pairs) / sum(x * x for x, _ in pairs))]


def two_sides(fx):
    ok, side = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt))).is_bipartite(return_types=True)
    if not ok:
        raise unit.Declined("an odd cycle: no two sides")
    return [int(x) for x in side]


def compute(variant, spec, fx):
    values = answer(variant, spec, fx)
    if not spec.get("object") or values is None:
        return values
    try:
        return objects.of_fixture(spec, fx, values)
    except objects.ObjectError:
        return None        # too many tied removals to decide (girvan_newman)


def answer(variant, spec, fx):
    e = spec["params"]
    if e["fn"] in ("cnx_girvan_newman", "cnx_edge_betweenness"):
        if not spec.get("object") and fx.n >= e.get("k", 0) and objects.only_division(
                objects.Graph(fx.n, fx.directed, [(a, b, 1) for a, b in zip(fx.src, fx.tgt)]).simple_adj(),
                e.get("level"), e.get("k")) is None:
            return None
        return division(fx, e)
    if e["fn"] == "nxo_kosaraju":
        g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=True)
        return [tuple(c) for c in g.connected_components(mode="strong")]
    if e["fn"] == "nxo_biconnected":
        g = simple(fx)
        return [tuple(a * fx.n + b for a, b in (g.es[i].tuple for i in c.es["name"])) for c in named(g)]
    if e["fn"] in ("cycle_basis", "nxs_cycle_basis"):
        return fundamental_cycles(fx, loops=e.get("order") == "input")
    if e["fn"] == "classical_mds" and e["output"] in ("points", "stress"):
        return scaling(fx, e)
    if e["fn"] == "bipartite_color":
        return two_sides(fx)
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
