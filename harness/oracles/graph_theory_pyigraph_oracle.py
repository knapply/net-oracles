#!/usr/bin/env python3
# oracle-env: pyigraph
"""Golden values from python-igraph (Csardi and Nepusz 2006) for the graph
theory and combinatorics measures: completeness and cliques, the minimum
feedback arc set size (exact integer program), diversity, and power-law fits
(plfit). Inputs and encodings: the candidate's adapter. igraph is run as a
black box.

    ~/oracle-envs/pyigraph/bin/python oracles/graph_theory_pyigraph_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    import igraph as ig
except ImportError:  # the tool is not installed here
    print("python-igraph is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import applies  # noqa: E402
import unit  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cpu_limit  # noqa: E402

ORACLE = "pyigraph"
AREA = "graph_theory"
MEASURES = {}


def measure(*names):
    def wrap(f):
        for name in names:
            MEASURES[name] = f
        return f
    return wrap


def build(fx):
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=fx.directed)
    if fx.weighted:
        g.es["weight"] = list(fx.weights)
    return g


def candidate(rule, n):
    return {"all": None, "even": [v for v in range(n) if v % 2 == 0],
            "first3": list(range(min(3, n)))}[rule]


@measure("gt_is_complete")
def _complete(fx, e):
    return [int(build(fx).is_complete())]


@measure("gt_is_clique_all", "gt_is_clique_even", "gt_is_clique_first3", "gt_is_clique_even_mutual")
def _clique(fx, e):
    return [int(build(fx).is_clique(candidate(e["candidate"], fx.n), directed=bool(e.get("directed"))))]


@measure("gt_fas_size")
def _fas(fx, e):
    return [len(feedback_arcs(fx, "ip"))]      # the exact (integer programming) method


def degrees(fx):
    d = [0] * fx.n
    for a, b in zip(fx.src, fx.tgt):
        d[a] += 1
        d[b] += 1
    return d


def below_two_edges_undefined(fx, values):
    """The normalized entropy of fewer than two edge shares is 0 / 0. igraph
    fills it by convention (1.0 for every node of the unweighted call, 0.0 for
    one edge of the weighted call, NaN for none); the candidate leaves it NaN, so
    these nodes carry no igraph value and are written as NaN."""
    return [float("nan") if d < 2 else float(x) for x, d in zip(values, degrees(fx))]


@measure("gt_diversity")
def _diversity(fx, e):
    return below_two_edges_undefined(fx, build(fx).diversity(weights=None))


@measure("gt_diversity_weighted")
def _diversity_weighted(fx, e):
    return below_two_edges_undefined(fx, build(fx).diversity(weights="weight"))


def fit(fx, xmin, method):
    positive = [x for x in degrees(fx) if x >= 1]
    if xmin and not any(x > xmin for x in positive):
        raise unit.Refused("no degree above the cut-off: the likelihood has no maximum")
    if not xmin and len(set(positive)) < 2:
        raise unit.Refused("no cut-off with two distinct degrees in its tail")
    try:
        return ig.power_law_fit(positive, xmin=xmin, method=method)
    except ig.InternalError as exc:
        raise unit.Refused(f"igraph: {exc}") from exc


def plfit_runner(attribute):
    def run(fx, e):
        xmin = e.get("xmin")
        method = "discrete" if e.get("discrete", True) else "continuous"
        result = fit(fx, float(xmin) if xmin else None, method)
        return [float(getattr(result, attribute))]
    return run


# igraph applies the finite-size correction alpha (n - 1) / n + 1 / n when the data
# vector has fewer than 50 entries, so alpha and the log-likelihood are compared
# with the candidate's `small_sample_below: 50` variants.
measure("gt_plfit_alpha_small", "gt_plfit_alpha_continuous_small")(plfit_runner("alpha"))
measure("gt_plfit_loglik_small")(plfit_runner("L"))
measure("gt_plfit_distance")(plfit_runner("D"))
measure("gt_plfit_xmin")(plfit_runner("xmin"))


# ---- feedback sets: igraph's sets, and the properties the entries state ----------------------
def acyclic_without(fx, nodes=(), edge_ids=()):
    """igraph's own test that removing the nodes (or edges) leaves no cycle: is_dag when
    directed, a forest (no loop, no parallel pair, m = n - c) when undirected."""
    g = build(fx)
    if edge_ids:
        g.delete_edges(sorted(edge_ids))
    if nodes:
        g.delete_vertices(sorted(nodes))
    if fx.directed:
        return g.is_dag()
    return g.is_tree() if g.vcount() and g.is_connected() else (
        g.ecount() == g.vcount() - len(g.connected_components()) and g.is_simple())


@measure("gt_fvs_size")
def _fvs_size(fx, e):
    return [len(feedback_vertices(fx))]


@measure("gt_fvs_valid")
def _fvs_valid(fx, e):
    """1 when removing igraph's minimum feedback vertex set leaves no cycle and its members are
    distinct: the property the entry asks of the candidate's set, checked on igraph's."""
    fvs = feedback_vertices(fx)
    return [int(len(set(fvs)) == len(fvs) and acyclic_without(fx, nodes=fvs))]


def feedback_vertices(fx):
    return cpu_limit.held(lambda: build(fx).feedback_vertex_set(), "feedback_vertex_set", fx.name)


def feedback_arcs(fx, method):
    def call():
        g = build(fx)
        try:                    # the keyword was renamed from `algo` between python-igraph releases
            return g.feedback_arc_set(method=method)
        except TypeError:
            return g.feedback_arc_set(algo=method)
    return cpu_limit.held(call, "feedback_arc_set's integer program", fx.name) if method == "ip" else call()


@measure("gt_fas_valid")
def _fas_valid(fx, e):
    """1 when removing igraph's exact minimum feedback arc set leaves no cycle, as asked of the
    candidate's set."""
    fas = feedback_arcs(fx, "ip")
    return [int(len(set(fas)) == len(fas) and acyclic_without(fx, edge_ids=fas))]


@measure("gt_fas_eades_valid")
def _fas_eades_valid(fx, e):
    """1 when removing igraph's Eades-Lin-Smyth set leaves no cycle."""
    fas = feedback_arcs(fx, "eades")
    return [int(len(set(fas)) == len(fas) and acyclic_without(fx, edge_ids=fas))]


@measure("gt_fas_eades_bound")
def _fas_eades_bound(fx, e):
    """1 when igraph's Eades-Lin-Smyth set on the simple digraph without 2-cycles (loops
    dropped; of each antiparallel pair the arc from the smaller node kept) has at most
    m / 2 - n / 6 arcs (Eades, Lin and Smyth 1993), n the nodes with an arc: the bound is proved
    for connected digraphs with arcs and holds in each weak component (the manifest entry)."""
    pairs = {(a, b) for a, b in zip(fx.src, fx.tgt) if a != b}
    arcs = sorted((a, b) for a, b in pairs if (b, a) not in pairs or a < b)
    g = ig.Graph(n=fx.n, edges=arcs, directed=True)
    try:
        fas = g.feedback_arc_set(method="eades")
    except TypeError:
        fas = g.feedback_arc_set(algo="eades")
    held = len({v for a in arcs for v in a})
    return [int(len(fas) <= len(arcs) / 2 - held / 6 + 1e-12)]


def version() -> str:
    return f"python-igraph {ig.__version__}"


def cell(variant, v, fx):
    name = fx.name
    ospec = v["oracles"].get(ORACLE)
    if ospec is None or not applies(v, fx) or name in ospec.get("undefined_on", []):
        return None
    if set(fx.tags) & set(ospec.get("undefined_when", [])):
        return None
    f = MEASURES.get(variant)
    if f is None:
        return None
    return f(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
