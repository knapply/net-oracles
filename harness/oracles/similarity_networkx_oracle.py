#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for
Weisfeiler-Lehman graph and subgraph hashes, SimRank, Panther similarity,
and graph edit distance, on the simple Graph or DiGraph of each fixture
(see the area's definition oracle for the derived inputs and encodings).

    python3 oracles/similarity_networkx_oracle.py
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "similarity"
GED_MAX_NODES = 10


def hex_ints(text):
    return tuple(int(text[i:i + 8], 16) for i in range(0, len(text), 8))


def simple(fx, labels=False):
    g = nx.DiGraph() if fx.directed else nx.Graph()
    for v in range(fx.n):
        g.add_node(v, label=str(v % 3))
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        g.add_edge(a, b, label=str(e % 2))
    return g


def multigraph(fx):
    g = nx.MultiDiGraph() if fx.directed else nx.MultiGraph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        g.add_edge(a, b, weight=fx.weights[i] if fx.weighted else 1.0)
    return g


def hub(fx):
    nbrs = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            nbrs[a].add(b)
            nbrs[b].add(a)
    return max(range(fx.n), key=lambda v: (len(nbrs[v]), -v))


def ged_graphs(fx, labels):
    n = fx.n
    edges = list(zip(fx.src, fx.tgt))[1:]
    present = set(edges) | (set() if fx.directed else {(b, a) for a, b in edges})
    if (0, n - 1) not in present:
        edges.append((0, n - 1))
    edges.append((n, min(1, n - 1)))
    out = []
    for nn, ee in ((n, list(zip(fx.src, fx.tgt))), (n + 1, edges)):
        g = nx.DiGraph() if fx.directed else nx.Graph()
        for v in range(nn):
            g.add_node(v, label=v % 2)
        for e, (a, b) in enumerate(ee):
            g.add_edge(a, b, label=e % 2)
        out.append(g)
    return out


def compute(fx, e):
    fn = e["fn"]
    if fn == "wl_subgraph" and e.get("output") == "classes":
        g = nx.Graph()
        g.add_nodes_from(range(fx.n))
        g.add_edges_from((a, b) for a, b in zip(fx.src, fx.tgt) if a != b)
        k = int(e["iterations"])
        hashes = nx.weisfeiler_lehman_subgraph_hashes(g, iterations=k)
        seen = [{} for _ in range(k)]     # per round, a class for each different hash
        return [tuple(float(s.setdefault(h, len(s))) for s, h in zip(seen, hashes[v])) for v in range(fx.n)]
    if fn == "wl_hash_equal":
        if fx.n == 0:
            return None
        n, edges = fx.n, list(zip(fx.src, fx.tgt))
        kind = nx.DiGraph if fx.directed else nx.Graph
        others = [((n, edges), (n, [(n - 1 - a, n - 1 - b) for a, b in edges]), kind),
                  ((n, edges), (n, edges[1:] + [(0, n - 1)]), kind),
                  ((2 * n, edges + [(a + n, b + n) for a, b in edges]),
                   (2 * n, [(a, b + n) for a, b in edges] + [(a + n, b) for a, b in edges]), kind),
                  # the same for every network: alike for two rounds, told apart by the third
                  ((7, [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6)]),
                   (7, [(0, 1), (1, 2), (0, 2), (3, 4), (4, 5), (5, 6)]), nx.Graph)]
        hashes = []
        for one, two, new in others:
            for m, es in (one, two):
                g = new()
                g.add_nodes_from(range(m))
                g.add_edges_from(es)
                hashes.append(nx.weisfeiler_lehman_graph_hash(g, iterations=int(e["iterations"])))
        return [tuple(float(a == b) for a, b in zip(hashes[::2], hashes[1::2]))]
    if fn in ("wl_hash", "wl_subgraph"):
        g = simple(fx)
        kw = dict(iterations=int(e.get("iterations", 3)), digest_size=int(e.get("digest_size", 16)),
                  node_attr="label" if e.get("node_labels") else None,
                  edge_attr="label" if e.get("edge_labels") else None)
        if fn == "wl_hash":
            return [hex_ints(nx.weisfeiler_lehman_graph_hash(g, **kw))]
        hashes = nx.weisfeiler_lehman_subgraph_hashes(
            g, include_initial_labels=bool(e.get("include_initial")), **kw)
        return [hex_ints("".join(hashes[v])) for v in range(fx.n)]
    if fn == "simrank":
        tol = float(e.get("tolerance", 1e-4))
        if e.get("stop", "allclose") == "relative":
            s = nx.similarity._simrank_similarity_python(simple(fx), tolerance=tol)
        elif e.get("weighted"):
            s = nx.simrank_similarity(multigraph(fx), tolerance=tol)
        else:
            g = nx.DiGraph() if fx.directed else nx.Graph()
            g.add_nodes_from(range(fx.n))
            g.add_edges_from(zip(fx.src, fx.tgt))
            s = nx.simrank_similarity(g, tolerance=tol)
        return [float(s[u][v]) for u in range(fx.n) for v in range(fx.n)]
    if fn == "panther":
        g = nx.Graph()
        g.add_nodes_from(range(fx.n))
        g.add_edges_from(zip(fx.src, fx.tgt))
        src = hub(fx)
        kept = [v for v in g if g.degree(v) > 0]
        r = nx.panther_similarity(g, src, k=len(kept) - 1, eps=float(e["eps"]),
                                  seed=int(e.get("seed", 1)))
        out = [NA] * fx.n
        for v, x in r.items():
            out[v] = x
        return out
    if fn == "ged":
        unit.within(fx.n, GED_MAX_NODES)
        g1, g2 = ged_graphs(fx, e["labels"])
        lab = e.get("labels", "none")
        same = lambda a, b: a["label"] == b["label"]  # noqa: E731
        d = nx.graph_edit_distance(g1, g2, node_match=same if lab in ("nodes", "both") else None,
                                   edge_match=same if lab == "both" else None)
        return [d]
    return None


def undefined(fx, spec):
    o = spec["oracles"][ORACLE]
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    return fx.name in o.get("undefined_on", []) or tags & set(o.get("undefined_when", []))


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    warnings.simplefilter("ignore")
    if undefined(fx, spec):
        return None
    return compute(fx, spec["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
