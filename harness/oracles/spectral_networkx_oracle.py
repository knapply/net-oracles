#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for
PageRank, Katz centrality, hubs and authorities, and assortativity
(manifest/spectral.yaml).

Networks are built as MultiGraph or MultiDiGraph, so parallel edges add
up as they do in NetworkX's adjacency matrices. Node attributes come from
the rules described in the area's definition oracle (restated here).
Undefined values are written as nan (reference format 2, runner/cells.py).

    python3 oracles/spectral_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402
from spectral_radius import spectral_radius  # noqa: E402

ORACLE = "networkx"
AREA = "spectral"


def rule(name, n):
    return {
        "mod3": [v % 3 for v in range(n)],
        "mod3plus1": [v % 3 + 1 for v in range(n)],
        "num7": [7 * v % 11 for v in range(n)],
        "num3": [3 * v % 5 for v in range(n)],
    }[name]


def multigraph(fx, weighted=True):
    g = nx.MultiDiGraph() if fx.directed else nx.MultiGraph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        g.add_edge(a, b, weight=fx.weights[i] if (fx.weighted and weighted) else 1.0)
    return g


def summed(fx, weighted):
    """A simple graph whose edge weights add up parallel edges (their
    weights, or their number), for functions that refuse multigraphs; its
    adjacency matrix is the multigraph's."""
    g = nx.DiGraph() if fx.directed else nx.Graph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = fx.weights[i] if (fx.weighted and weighted) else 1.0
        if g.has_edge(a, b):
            g[a][b]["weight"] += w
        else:
            g.add_edge(a, b, weight=w)
    return g


def defined(values):
    return list(values)  # NaN (undefined) is written nan


def loops_matter(fx):
    """Whether the count of an undirected self-loop changes the result."""
    return not fx.directed and any(a == b for a, b in zip(fx.src, fx.tgt))


def compute(spec, fx):
    e = spec["params"]
    fn = e["fn"]
    n = fx.n
    nodes = range(n)
    g = multigraph(fx)
    weight = "weight" if e.get("weighted") else None
    if fn == "pagerank":
        if (e.get("loops") != "once" and loops_matter(fx)) or not e.get("directed", True):
            return None
        kwargs = {}
        if e.get("personalization"):
            kwargs["personalization"] = dict(zip(nodes, rule(e["personalization"], n)))
        if e.get("dangling") == "uniform":
            kwargs["dangling"] = {v: 1.0 for v in nodes}
        # NetworkX stops once the L1 change of the iterate is below n * tol and returns the iterate
        # after that step, at most damping / (1 - damping) changes from the limit: with n * tol =
        # 1e-13 that is 5.7e-13 at damping 0.85 and 1.9e-12 at 0.95, whatever the size
        try:
            x = nx.pagerank(g, alpha=e["damping"], weight=weight, tol=1e-13 / max(n, 10),
                            max_iter=20000, **kwargs)
        except nx.PowerIterationFailedConvergence:
            # ours to answer for: a sum over some thousand terms rounds by more than that step (a star of 1,701 nodes)
            raise unit.Declined("the rounding of the sums stays above the step of 1e-13 asked for") from None
        return [x[v] for v in nodes]
    if fn == "katz":
        if (e.get("loops") != "once" and loops_matter(fx)) or n < 2:
            # katz_centrality_numpy fails on a single node (its result
            # squeezes to a scalar).
            return None
        s = summed(fx, bool(weight))
        a = nx.to_numpy_array(s, nodelist=list(nodes), weight="weight")
        lam = spectral_radius(a)
        alpha = e["alpha_fraction"] / lam if lam > 0 else e["alpha_fraction"]
        x = nx.katz_centrality_numpy(s, alpha=alpha, beta=1.0, weight="weight",
                                     normalized=e.get("normalized", True))
        return [x[v] for v in nodes]
    if fn == "hits":
        if (e.get("loops") != "once" and loops_matter(fx)) or e.get("scale") != "sum":
            return None
        try:
            h, a = nx.hits(summed(fx, bool(weight)), max_iter=200000, tol=1e-13,
                           normalized=True)
        except nx.PowerIterationFailedConvergence:
            return None
        x = h if e["which"] == "hubs" else a
        return [x[v] for v in nodes]
    if fn == "assortativity_degree":
        if (e.get("loops") != "once" and loops_matter(fx)) or not e.get("directed", True):
            return None
        return [nx.degree_assortativity_coefficient(g, weight=weight)]
    if fn == "assortativity_nominal":
        if (e.get("loops") != "once" and loops_matter(fx)):
            return None
        nx.set_node_attributes(g, dict(zip(nodes, rule(e["types"], n))), "group")
        return [nx.attribute_assortativity_coefficient(g, "group")]
    if fn == "assortativity_values":
        if (e.get("loops") != "once" and loops_matter(fx)) or e.get("values_in"):
            return None
        nx.set_node_attributes(g, dict(zip(nodes, rule(e["values"], n))), "value")
        with np.errstate(divide="ignore", invalid="ignore"):
            # inf, -inf, NaN or a number near 0 where the values at one end of the arcs do not vary (F360)
            return [nx.numeric_assortativity_coefficient(g, "value")]
    return None


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    if fx.name in spec["oracles"][ORACLE].get("undefined_on", []):
        return None
    with np.errstate(all="ignore"):
        values = compute(spec, fx)
    if values is None:
        return None
    return defined([float(x) for x in values])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
