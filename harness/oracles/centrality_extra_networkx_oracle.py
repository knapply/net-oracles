#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for the
centrality variants: betweenness for sources and targets and from sampled
sources, percolation and load centrality, edge load, current-flow
betweenness (exact, subset, approximate) and closeness, resistance
distance, effective graph resistance, Kemeny's constant, second-order
centrality, communicability and communicability betweenness, dispersion,
VoteRank, Laplacian centrality, trophic levels, and reaching centrality.

Networks are MultiGraph or MultiDiGraph objects with the fixture weights in
"weight" (simple Graph objects for the functions NetworkX defines only for
graphs; the manifest marks multigraph fixtures there). Node sets, states,
dispersion pairs, and sampled sources repeat the definition
oracle's rules. Where NetworkX raises an error there is no value: the cell is
refused with NetworkX's own message and nothing is written, and the manifest
declares the input (undefined_on, undefined_when). A NaN that NetworkX returns
is written nan, Inf is inf (reference format 2).

    python3 oracles/centrality_extra_networkx_oracle.py
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import common  # noqa: E402
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "centrality_extra"
UNDEFINED = math.nan     # written nan (reference format 2, runner/cells.py)
INFINITE = math.inf      # written inf


def node_subset(n, kind):
    if kind == "all":
        return list(range(n))
    if kind == "even":
        return [v for v in range(n) if v % 2 == 0]
    if kind == "thirds":
        return [v for v in range(n) if v % 3 == 0]
    raise ValueError(kind)


def states(n):
    return [((37 * v) % 11) / 10 for v in range(n)]


def mark(x):
    x = float(x)
    if math.isnan(x):
        return UNDEFINED
    return x                 # an infinity keeps its sign (written inf or -inf)


def multi(fx, weighted=True):
    g = nx.MultiDiGraph() if fx.directed else nx.MultiGraph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if weighted and fx.weighted:
            g.add_edge(a, b, weight=fx.weights[i])
        else:
            g.add_edge(a, b)
    return g


def simple(fx, weighted=True, combine=lambda x, y: x + y):
    """The simple graph for a function that takes no multigraph. The weights of parallel edges add up,
    as conductances and as chances of a step do, unless `combine` says otherwise."""
    g = nx.DiGraph() if fx.directed else nx.Graph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if weighted and fx.weighted:
            w = fx.weights[i]
            g.add_edge(a, b, weight=combine(g[a][b]["weight"], w) if g.has_edge(a, b) else w)
        else:
            g.add_edge(a, b)
    return g


def edge_keys(fx):
    """The (u, v, key) NetworkX gives each input edge of a multigraph."""
    seen = {}
    out = []
    for a, b in zip(fx.src, fx.tgt):
        pair = (a, b) if fx.directed else (min(a, b), max(a, b))
        k = seen.get(pair, 0)
        seen[pair] = k + 1
        out.append((a, b, k))
    return out


def per_edge(fx, result, multigraph):
    out = []
    keys = edge_keys(fx)
    for (a, b, k) in keys:
        if multigraph:
            cands = [(a, b, k)] if fx.directed else [(a, b, k), (b, a, k)]
        else:
            cands = [(a, b)] if fx.directed else [(a, b), (b, a)]
        val = next((result[c] for c in cands if c in result), None)
        out.append(mark(val) if val is not None else 0.0)
    return out


def asked(fn):
    """fn(), or a refusal that carries the error NetworkX raised."""
    try:
        return fn()
    except (nx.NetworkXException, ZeroDivisionError, IndexError) as exc:
        raise unit.Refused(f"NetworkX raises {type(exc).__name__}: {exc}") from exc


def compute(spec, fx):
    e = spec["params"]
    fn = e["fn"]
    n = fx.n
    weight = "weight" if e.get("weighted") else None
    if fn == "cx_betweenness_subset":
        g = multi(fx)
        normalized = e.get("normalized", False)
        edges = e.get("output", "nodes") == "edges"
        if "sample" in e:
            k = min(int(e["sample"]), n)
            seed = int(e.get("seed", 1))
            if edges:
                r = nx.edge_betweenness_centrality(g, k=k, normalized=normalized, weight=weight,
                                                   seed=seed)
            else:
                r = nx.betweenness_centrality(g, k=k, normalized=normalized, weight=weight,
                                              endpoints=e.get("endpoints", False), seed=seed)
        elif e.get("rescale") == "sets":
            src = node_subset(n, e.get("sources", "all"))
            tgt = node_subset(n, e.get("targets", "all"))
            f = (nx.edge_betweenness_centrality_subset if edges
                 else nx.betweenness_centrality_subset)
            r = f(g, src, tgt, normalized=normalized, weight=weight)
        else:
            if edges:
                r = nx.edge_betweenness_centrality(g, normalized=normalized, weight=weight)
            else:
                r = nx.betweenness_centrality(g, normalized=normalized, weight=weight,
                                              endpoints=e.get("endpoints", False))
        if edges:
            return per_edge(fx, r, True)
        return [mark(r[v]) for v in range(n)]
    if fn == "cx_percolation":
        g = multi(fx)
        r = asked(lambda: nx.percolation_centrality(
            g, states=dict(enumerate(states(n))), weight=weight))
        return [mark(r[v]) for v in range(n)]
    if fn == "cx_load":
        g = multi(fx)
        cutoff = e.get("cutoff")
        r = nx.load_centrality(g, normalized=e.get("normalized", False), weight=weight,
                               cutoff=cutoff)
        return [mark(r[v]) for v in range(n)]
    if fn == "cx_edge_load":
        g = multi(fx)
        r = nx.edge_load_centrality(g, cutoff=e.get("cutoff", False))
        return [(mark(r[(a, b)]), mark(r[(b, a)])) for a, b in zip(fx.src, fx.tgt)]
    if fn in ("cx_current_flow", "cx_current_flow_subset", "cx_current_flow_approx",
              "cx_current_flow_closeness"):
        g = simple(fx)
        normalized = e.get("normalized", True)
        edges = e.get("output", "nodes") == "edges"
        if fn == "cx_current_flow":
            if edges:
                r = nx.edge_current_flow_betweenness_centrality(g, normalized=normalized,
                                                                weight=weight)
                return per_edge(fx, r, False)
            r = nx.current_flow_betweenness_centrality(g, normalized=normalized, weight=weight)
        elif fn == "cx_current_flow_subset":
            src = node_subset(n, e.get("sources", "even"))
            tgt = node_subset(n, e.get("targets", "thirds"))
            if edges:
                r = nx.edge_current_flow_betweenness_centrality_subset(
                    g, src, tgt, normalized=normalized, weight=weight)
                return per_edge(fx, r, False)
            r = asked(lambda: nx.current_flow_betweenness_centrality_subset(
                g, src, tgt, normalized=normalized, weight=weight))
            if not e.get("as_returned") and normalized and n > 2:
                # Endpoints excluded (cx_cfb_subset): NetworkX credits each endpoint of a pair
                # 1/2 and subtracts 1 / (n - 2) from every node; both are undone by counting.
                scale = 1.0 / ((n - 1) * (n - 2))
                ends = [sum(1 for s in src for t in tgt if s != t and v in (s, t)) for v in range(n)]
                return [mark(r[v] + 1.0 / (n - 2) - 0.5 * ends[v] * scale) for v in range(n)]
        elif fn == "cx_current_flow_approx":
            r = nx.approximate_current_flow_betweenness_centrality(
                g, normalized=normalized, weight=weight, epsilon=float(e.get("epsilon", 0.5)),
                seed=int(e.get("seed", 1)))
        else:
            r = nx.current_flow_closeness_centrality(g, weight=weight)
        return [mark(r[v]) for v in range(n)]
    if fn == "cx_resistance":
        g = multi(fx)
        r = nx.resistance_distance(g, weight=weight, invert_weight=True)
        return [tuple(mark(r[i][j]) for j in range(n)) for i in range(n)]
    if fn == "cx_effective_resistance":
        g = multi(fx)
        return [mark(nx.effective_graph_resistance(g, weight=weight, invert_weight=True))]
    if fn == "cx_kemeny":
        g = multi(fx)
        return [mark(nx.kemeny_constant(g, weight=weight))]
    if fn == "cx_second_order":
        g = simple(fx, weighted=bool(weight))
        r = nx.second_order_centrality(g, weight="weight")
        return [mark(r[v]) for v in range(n)]
    if fn == "cx_communicability":
        r = nx.communicability(simple(fx))
        return [tuple(mark(r[i][j]) for j in range(n)) for i in range(n)]
    if fn == "cx_communicability_betweenness":
        r = nx.communicability_betweenness_centrality(simple(fx))
        return [mark(r[v]) for v in range(n)]
    if fn == "cx_dispersion":
        g = multi(fx)
        r = nx.dispersion(g, normalized=e.get("normalized", True),
                          alpha=float(e.get("alpha", 1.0)), b=float(e.get("b", 0.0)),
                          c=float(e.get("c", 0.0)))
        pairs = set()
        for a, b in zip(fx.src, fx.tgt):
            pairs.add((a, b))
            if not fx.directed:
                pairs.add((b, a))
        return [mark(r[u][v]) for u, v in sorted(pairs)]
    if fn == "cx_voterank":
        g = multi(fx)
        return [float(v) for v in nx.voterank(g)]
    if fn == "cx_laplacian":
        g = multi(fx)
        r = asked(lambda: nx.laplacian_centrality(
            g, normalized=e.get("normalized", True), weight=weight))
        return [mark(r[v]) for v in range(n)]
    if fn == "cx_trophic":
        what = e["what"]
        g = multi(fx, weighted=bool(weight)) if what == "levels" else simple(
            fx, weighted=bool(weight))
        if what == "levels":
            r = asked(lambda: nx.trophic_levels(g, weight="weight"))
            return [mark(r[v]) for v in range(n)]
        if what == "differences":
            r = asked(lambda: nx.trophic_differences(g, weight="weight"))
            return [mark(r[(a, b)]) for a, b in zip(fx.src, fx.tgt)]
        r = asked(lambda: nx.trophic_incoherence_parameter(
            g, weight="weight", cannibalism=e.get("cannibalism", False)))
        return [mark(r)]
    if fn == "cx_reaching":
        # the length of an edge is the total weight over its own: the heaviest of parallel edges is
        # the one on a shortest path (NetworkX's weighted form fails on a multigraph)
        g = simple(fx, combine=max) if weight else multi(fx)
        normalized = e.get("normalized", True)
        if e.get("what", "local") == "global":
            r = asked(lambda: nx.global_reaching_centrality(g, weight=weight,
                                                              normalized=normalized))
            return [mark(r)]
        out = []
        for v in range(n):
            r = asked(lambda: nx.local_reaching_centrality(g, v, weight=weight,
                                                             normalized=normalized))
            out.append(mark(r))
        return out
    raise ValueError(f"no NetworkX oracle for {fn}")


def version() -> str:
    return f"networkx {nx.__version__}"


# Asked on the inputs the manifest declares undefined too (the older fixtures), so that the refusal
# it states is NetworkX's of this run.
ASKED = {"cx_percolation", "cx_laplacian", "cx_trophic", "cx_reaching"}


def cell(variant, spec, fx):
    if common.declared_undefined(spec, ORACLE, fx):
        if spec["params"]["fn"] in ASKED:
            try:
                compute(spec, fx)
            except unit.Refused:
                raise
            except Exception as exc:     # noqa: BLE001 (an error of any kind: no value)
                raise unit.Refused(f"NetworkX raises {type(exc).__name__}: {exc}") from exc
        return None
    return compute(spec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
