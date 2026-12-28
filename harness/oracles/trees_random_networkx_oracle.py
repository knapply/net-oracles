#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for the
random spanning tree sampler (manifest/trees_random.yaml,
entries with a `networkx` oracle). Three layers, one per statistic:

  edge_freq, pair_freq (entries with `only_on`)  the fraction of 2000 draws of
          nx.random_spanning_tree(G, weight, multiplicative = True, seed = k),
          k = 0..1999, that contain each edge, in fixture edge order, or each
          pair of the first eight edges: NetworkX's own answer (simple graphs only, so a tree edge identifies an edge position). NetworkX
          samples by contraction and deletion with exact tree counts; the
          entry uses Wilson's algorithm, so the two draw different trees
          and are compared by distribution (tolerance of five standard errors).
  edge_freq, pair_freq (the other entries)  the exact probabilities from
          NetworkX's effective resistances, nx.resistance_distance(G, weight,
          invert_weight = False) on the multigraph with the weights as
          conductances (parallel edges add): P(e in T) = w_e R(a, b)
          (Kirchhoff 1847) and P(e, f in T) = Y_ee Y_ff - Y_ef^2 with the
          transfer current Y_ef = sqrt(w_e w_f) (R(a, d) + R(b, c) - R(a, c)
          - R(b, d)) / 2 for e = (a, b), f = (c, d) (Burton and Pemantle
          1993; the polarization of b_e' L+ b_f). The resistances are
          NetworkX's; both formulas for the probabilities are ours.
  valid   our checks of 50 draws of NetworkX's own sampler: every one is a
          spanning tree of the network (n - 1 edges of the network, acyclic,
          every node) and five seeds redrawn give the same trees. The trees
          are NetworkX's; the two ones are ours.

Loops never belong to a spanning tree (probability 0). Disconnected networks
have no spanning tree: no file is written (the definition oracle writes an
empty one).

    python3 oracles/trees_random_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "trees_random"
DRAWS = 2000
VALID_DRAWS = 50
REDRAWS = 5


_DRAWN: list = [None, None, None]


def drawn(fx, weighted):
    """The edge positions of each of the DRAWS trees (both statistics read the same trees)."""
    if _DRAWN[0] is not fx or _DRAWN[1] != weighted:
        _DRAWN[:] = [fx, weighted, draw_all(fx, weighted)]
    return _DRAWN[2]


def draw_all(fx, weighted):
    g = nx.Graph()
    g.add_nodes_from(range(fx.n))
    position = {}
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        assert a != b and (min(a, b), max(a, b)) not in position
        position[(min(a, b), max(a, b))] = e
        g.add_edge(a, b, weight=fx.weights[e] if weighted else 1.0)
    return [frozenset(position[(min(a, b), max(a, b))] for a, b in nx.random_spanning_tree(
        g, weight="weight" if weighted else None, seed=k).edges()) for k in range(DRAWS)]


def frequencies(fx, weighted, stat):
    trees = drawn(fx, bool(weighted))
    if stat == "pair_freq":
        first = min(8, len(fx.src))
        return [sum(i in t and j in t for t in trees) / DRAWS for i in range(first) for j in range(i + 1, first)]
    return [sum(e in t for t in trees) / DRAWS for e in range(len(fx.src))]


def multigraph(fx, weighted):
    g = nx.MultiGraph()
    g.add_nodes_from(range(fx.n))
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a != b:
            g.add_edge(a, b, weight=fx.weights[e] if weighted else 1.0)
    return g


def usable(fx):
    return fx.n >= 2 and nx.is_connected(multigraph(fx, False))


def transfer_current(fx, weighted):
    """Y[e][f] from NetworkX's effective resistances (zero rows for loops)."""
    g = multigraph(fx, weighted)
    r = nx.resistance_distance(g, weight="weight" if weighted else None, invert_weight=False)
    m = len(fx.src)
    w = [fx.weights[e] if weighted else 1.0 for e in range(m)]
    y = [[0.0] * m for _ in range(m)]
    for e in range(m):
        a, b = fx.src[e], fx.tgt[e]
        if a == b:
            continue
        for f in range(m):
            c, d = fx.src[f], fx.tgt[f]
            if c == d:
                continue
            cross = (r[a][d] + r[b][c] - r[a][c] - r[b][d]) / 2
            y[e][f] = (w[e] * w[f]) ** 0.5 * cross
    return y


def valid(fx, weighted):
    g = nx.Graph()
    g.add_nodes_from(range(fx.n))
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            continue
        x = fx.weights[e] if weighted else 1.0
        if g.has_edge(a, b):
            g[a][b]["weight"] += x  # parallel conductances add
        else:
            g.add_edge(a, b, weight=x)
    weight = "weight" if weighted else None

    def draw(k):
        return nx.random_spanning_tree(g, weight=weight, seed=k)
    trees = [draw(k) for k in range(VALID_DRAWS)]
    spanning = all(t.number_of_nodes() == fx.n and t.number_of_edges() == fx.n - 1 and nx.is_tree(t)
                   and all(g.has_edge(a, b) for a, b in t.edges()) for t in trees)
    same = all(sorted(map(sorted, draw(k).edges())) == sorted(map(sorted, trees[k].edges()))
               for k in range(REDRAWS))
    return [int(spanning), int(same)]


def compute(fx, params):
    if not usable(fx):
        return None
    weighted = bool(params.get("weighted", False))
    stat = params["stat"]
    if stat == "valid":
        return valid(fx, weighted)
    if weighted and any(w < 0 for a, b, w in zip(fx.src, fx.tgt, fx.weights) if a != b):
        return unit.nothing("a negative weight: the weights of the trees are no distribution")
    y = transfer_current(fx, weighted)
    if stat == "edge_freq":
        return [y[e][e] for e in range(len(fx.src))]
    if stat == "pair_freq":
        first = min(8, len(fx.src))
        return [y[i][i] * y[j][j] - y[i][j] ** 2 for i in range(first) for j in range(i + 1, first)]
    return None


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    # The *_nx entries list their fixtures (only_on): sampled frequencies;
    # the others are exact or checked properties.
    only = spec["oracles"][ORACLE].get("only_on")
    if only is not None:
        p = spec["params"]
        return frequencies(fx, p.get("weighted", False), p["stat"]) if fx.name in only else None
    return compute(fx, spec["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
