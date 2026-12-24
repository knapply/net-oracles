#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for random
walks and random-walk sampling (manifest/random_walks.yaml,
entries with a `networkx` oracle).

  end     the share of 20000 paths of 4 moves from node 0 that end at each
          node, from nx.generate_random_paths(G, 20000, path_length = 4,
          source = 0, seed = 1): NetworkX's own sampler, compared with the
          candidate's by distribution
  visits  the personalized PageRank of node 0 with damping 0.8 and dangling
          nodes returning to node 0, nx.pagerank: the stationary distribution
          of a walk that restarts at node 0 with probability 0.2
  valid   the exact properties, on NetworkX's own walker: 200 paths of 6
          moves from node 0, nx.generate_random_paths(G, 200, path_length =
          6, source = 0, seed = 1), each [step follows an arc (of positive
          weight), 7 nodes, starts at node 0, the same seed redraws the same
          paths]; [1, 1, 1, 1] when all hold. NetworkX's walker is
          single-threaded, so the fourth property is its determinism under
          one seed (the candidate's is checked on 1 and 4 threads).
  nodes   [1 when the order of first visits of those paths, each restarting at
          node 0 as the sampling walk restarts, has distinct nodes, node 0
          first, each new node a neighbour of an earlier one, the same under
          the same seed, and min(5, reach) nodes; min(5, reach)] with reach
          the nodes nx.descendants finds from node 0 (along arcs of positive
          weight) plus node 0.

valid and nodes are written only where NetworkX's walker runs: it fails at a
node with no way out (division by zero), as for end.

NetworkX reads the fixture as a simple graph (nx.Graph or nx.DiGraph); with weights, the
weight of a pair is the sum of its parallel edges' weights, the multigraph walk's transition
weight.

    python3 oracles/random_walks_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "random_walks"
PATHS = 20000
END_STEPS = 4
RESTART = 0.2


def simple(fx, weighted):
    g = nx.DiGraph() if fx.directed else nx.Graph()
    g.add_nodes_from(range(fx.n))
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if weighted and fx.weighted:
            # A walker on the multigraph leaves a node along each parallel edge in proportion to
            # its weight, so a pair's transition weight is the sum of its parallel weights; keeping
            # only the last one drops a pair whose last parallel edge weighs 0 (fuzz seed
            # 20261222303, s004_cycle: 0-1 with weights 3, 0, 0).
            w = fx.weights[e] + (g[a][b]["weight"] if g.has_edge(a, b) else 0.0)
            g.add_edge(a, b, weight=w)
        else:
            g.add_edge(a, b, weight=1.0)
    return g


VALID_PATHS = 200
VALID_MOVES = 6
TARGET = 5


# The walks of the sample may leave a reachable node out where the way to it has a small weight (fuzz seed
# 20261230020, s025_gnp_dense: node 3 is entered from node 1 with probability 0.003 a move, and no walk of the
# 200 entered it, an event of probability 0.16). They then show fewer nodes than `want`, and that is NetworkX's
# law, not a fault, while the exact probability that every walk stays among the nodes seen is at least this.
MISSED = 1e-6


def stays_in(g, nodes):
    """The probability that a walk of VALID_MOVES moves from node 0 stays within `nodes`."""
    p = nx.to_numpy_array(g, nodelist=list(g), weight="weight")
    p = (p / p.sum(axis=1, keepdims=True))[np.ix_(nodes, nodes)]
    return float(np.linalg.matrix_power(p, VALID_MOVES)[nodes.index(0)].sum())


def properties(g, stat):
    def draw():
        return [list(p) for p in nx.generate_random_paths(g, VALID_PATHS, path_length=VALID_MOVES,
                                                           source=0, weight="weight", seed=1)]
    paths = draw()
    same = int(draw() == paths)

    def arc(u, v):
        return g.has_edge(u, v) and g[u][v]["weight"] > 0
    if stat == "valid":
        follows = all(arc(u, v) for p in paths for u, v in zip(p, p[1:]))
        length = all(len(p) == VALID_MOVES + 1 for p in paths)
        start = all(p[0] == 0 for p in paths)
        return [int(follows), int(length), int(start), same]
    positive = nx.DiGraph() if g.is_directed() else nx.Graph()
    positive.add_nodes_from(g)
    positive.add_edges_from((u, v) for u, v, w in g.edges(data="weight") if w > 0)
    want = min(TARGET, 1 + len(nx.descendants(positive, 0)))
    order = []
    for p in paths:
        for v in p:
            if v not in order:
                order.append(v)
    order = order[:want]
    ok = ((len(order) == want or stays_in(g, order) ** VALID_PATHS >= MISSED)
          and order[0] == 0 and len(set(order)) == len(order)
          and all(any(arc(u, v) for u in order[:k]) for k, v in enumerate(order) if k > 0))
    return [int(ok and same), want]


def compute(fx, spec):
    weighted = bool(spec.get("weighted"))
    if fx.n == 0 or (weighted and fx.weighted and any(w < 0 for w in fx.weights)):
        return []
    g = simple(fx, weighted)
    if spec["stat"] in ("valid", "nodes"):
        return properties(g, spec["stat"])
    if spec["fn"] == "random_walk":
        count = np.zeros(fx.n)
        for path in nx.generate_random_paths(g, PATHS, path_length=END_STEPS, source=0,
                                             weight="weight", seed=1):
            count[path[-1]] += 1
        return list(count / PATHS)
    rank = nx.pagerank(g, alpha=1 - RESTART, personalization={0: 1.0}, dangling={0: 1.0},
                       weight="weight", tol=1e-14, max_iter=100000)
    return [rank[v] for v in range(fx.n)]


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    o = spec["oracles"][ORACLE]
    if ("only_on" in o and fx.name not in o["only_on"]) or \
            set(fx.tags) & set(o.get("undefined_when", [])):
        return None
    try:
        return compute(fx, spec["params"])
    except Exception as exc:  # NetworkX fails where the answer is undefined
        raise unit.Refused(type(exc).__name__)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
