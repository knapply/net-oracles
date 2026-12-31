#!/usr/bin/env python3
"""Tool readings: what a tool returns under its own documented reading of a measure.

A declared difference (`differs_when`, `differs_on`) is checkable when some other output says
what the tool returns there (`expect: same_as`, harness/declared.md). Where the tool reads the
network or the formula in its own way, that output is an entry of manifest/readings.yaml, computed
here by this repository's own code. Each entry names the tool (`tool`), the entry whose value the
tool gives under its reading (`of`), and the reading, in one of two forms:

    graph: [STEP, ...]     the definition oracle of `of`, evaluated on the network as the tool
    with: {param: value}   reads it (STEPS below, applied in order), under the entry's parameters
                           with those of `with` in place of its own
    rule: NAME             a formula of the tool that is no transform of the network: a function of
                           RULES below, written from the tool's public documentation, or from its
                           source where the licence is permissive (never from GPL or LGPL code)

`edgeless: c` (either form): on a network without edges the tool returns the constant c (loops
    are no edges where `with` ignores them).

These values say what one tool computes, not what is right. They carry that tool's lineage
(scripts/corroboration.py: a reading is never a second source) and exist to refuse a tool value
that is neither the established one nor the reading.

A reading starts from the network itself and does what the tool does, by its documentation; no script that calls a
tool is imported or repeated here. What our own script does to the network is not the tool's reading: such a step is
put right in the script (fuzz/tests/test_tool_inputs.py).

    python3 oracles/readings_definition_oracle.py
"""

from __future__ import annotations

import bisect
import collections
import heapq
import math
import random
import sys
import zlib
from dataclasses import replace
from fractions import Fraction
from functools import lru_cache
from itertools import accumulate, combinations
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import cell_limit  # noqa: E402
import common  # noqa: E402
import exact_lengths  # noqa: E402
import unit  # noqa: E402
from common import DEFINITION_VERSION, NA  # noqa: E402
# The definition oracles the readings evaluate. Imported by name, so that a change of one of them
# reruns this script (run_oracles.py local_modules).
import approx_centrality_definition_oracle  # noqa: E402
import assortativity_definition_oracle  # noqa: E402
import backbone_definition_oracle  # noqa: E402
import bipartite_nx_definition_oracle  # noqa: E402
import blockmodels_definition_oracle  # noqa: E402
import centrality_extra_definition_oracle  # noqa: E402
import communities_definition_oracle  # noqa: E402
import core_definition_oracle  # noqa: E402
import cores_definition_oracle  # noqa: E402
import cut_measures_definition_oracle  # noqa: E402
import cycles_definition_oracle  # noqa: E402
import descriptive_definition_oracle  # noqa: E402
import descriptive_more_definition_oracle  # noqa: E402
import eigenvectors_definition_oracle  # noqa: E402
import ergm_definition_oracle  # noqa: E402
import graph_matrices_definition_oracle  # noqa: E402
import graph_theory_definition_oracle  # noqa: E402
import groups_definition_oracle  # noqa: E402
import inference_definition_oracle  # noqa: E402
import laplacian  # noqa: E402
import matching_definition_oracle  # noqa: E402
import nx_order_definition_oracle  # noqa: E402
import nx_power_definition_oracle  # noqa: E402
import nx_shims_definition_oracle  # noqa: E402
import positions_definition_oracle  # noqa: E402
import random_walks_definition_oracle  # noqa: E402
import rem_definition_oracle  # noqa: E402
import resilience_definition_oracle  # noqa: E402
import roles_definition_oracle  # noqa: E402
import spectral_definition_oracle  # noqa: E402
import spectral_matrices_definition_oracle  # noqa: E402
import structure_nx_definition_oracle  # noqa: E402
import subgroups_definition_oracle  # noqa: E402
import topography_definition_oracle  # noqa: E402
import traversal_b_definition_oracle  # noqa: E402
import trees_definition_oracle  # noqa: E402
import twomode_definition_oracle  # noqa: E402

ORACLE = "definition"
AREA = "readings"

UNITS = {
    "approx_centrality": approx_centrality_definition_oracle,
    "assortativity": assortativity_definition_oracle,
    "backbone": backbone_definition_oracle,
    "bipartite_nx": bipartite_nx_definition_oracle,
    "blockmodels": blockmodels_definition_oracle,
    "centrality_extra": centrality_extra_definition_oracle,
    "communities": communities_definition_oracle,
    "core": core_definition_oracle,
    "cores": cores_definition_oracle,
    "cut_measures": cut_measures_definition_oracle,
    "cycles": cycles_definition_oracle,
    "descriptive": descriptive_definition_oracle,
    "descriptive_more": descriptive_more_definition_oracle,
    "eigenvectors": eigenvectors_definition_oracle,
    "ergm": ergm_definition_oracle,
    "graph_matrices": graph_matrices_definition_oracle,
    "groups": groups_definition_oracle,
    "inference": inference_definition_oracle,
    "matching": matching_definition_oracle,
    "nx_order": nx_order_definition_oracle,
    "nx_power": nx_power_definition_oracle,
    "nx_shims": nx_shims_definition_oracle,
    "positions": positions_definition_oracle,
    "random_walks": random_walks_definition_oracle,
    "rem": rem_definition_oracle,
    "resilience": resilience_definition_oracle,
    "roles": roles_definition_oracle,
    "spectral": spectral_definition_oracle,
    "spectral_matrices": spectral_matrices_definition_oracle,
    "structure_nx": structure_nx_definition_oracle,
    "subgroups": subgroups_definition_oracle,
    "topography": topography_definition_oracle,
    "traversal_b": traversal_b_definition_oracle,
    "trees": trees_definition_oracle,
    "twomode": twomode_definition_oracle,
}


# ------------------------------------------------------------ the network as the tool reads it

def edges_of(fx):
    """[(source, target, weight)] in the fixture's order, weight 1 when it has none."""
    ws = fx.weights if fx.weights is not None else [1.0] * len(fx.src)
    return list(zip(fx.src, fx.tgt, ws))


def renamed(fx, *content):
    """A name of its own for a network read another way: a definition oracle that keeps results by
    fixture name (resilience_definition_oracle._FLOWS) would hand one reading another's."""
    return f"{fx.name}'{zlib.crc32(repr(content).encode()):08x}"


def with_edges(fx, edges, directed=None):
    """`fx` with these edges, its structure tags computed again. The name is another one: a
    definition oracle's declarations (`undefined_on`) and its caches are of the network as given."""
    directed = fx.directed if directed is None else directed
    src, tgt = [a for a, _b, _w in edges], [b for _a, b, _w in edges]
    ws = [w for _a, _b, w in edges] if fx.weights is not None else None
    types = [0] if "twomode" in fx.tags else None
    tags = common.structure_tags(fx.n, list(zip(src, tgt)), directed, ws, types)
    return replace(fx, name=renamed(fx, src, tgt, ws, directed), src=src, tgt=tgt, weights=ws, directed=directed,
                   weighted=fx.weights is not None, tags=sorted(tags))


def merged(fx, combine):
    """Parallel edges (of one direction in a digraph) as one, at the place of the first, with the
    weight combine(weights)."""
    groups: dict = {}
    for a, b, w in edges_of(fx):
        key = (a, b) if fx.directed or a <= b else (b, a)
        groups.setdefault(key, []).append(w)
    return with_edges(fx, [(a, b, combine(ws)) for (a, b), ws in groups.items()])


def union(fx):
    """Directions ignored, each pair of nodes joined once whatever the number and direction of its
    arcs (weight of the first)."""
    return merged(with_edges(fx, edges_of(fx), directed=False), lambda ws: ws[0])


def opposites_once(fx):
    """Directions ignored, each arc of a pair one edge with one arc against it, so that a pair with p arcs one way and q
    the other keeps max(p, q) edges: the k-th arc of a direction is dropped where k against it were read before."""
    seen, kept = {}, []
    for a, b, w in edges_of(fx):
        seen[a, b] = seen.get((a, b), 0) + 1
        if a == b or seen[a, b] > seen.get((b, a), 0):
            kept.append((a, b, w))
    return with_edges(fx, kept, directed=False)


def over_smallest(fx):
    """Every weight divided by the smallest positive one of the network."""
    m = min((w for _a, _b, w in edges_of(fx) if w > 0), default=1.0)
    return with_edges(fx, [(a, b, w / m) for a, b, w in edges_of(fx)])


def half_loops(fx):
    """An undirected loop once in the degree and in the total, where a definition written for loops
    that count twice reads weights: every edge at its weight (1 when unweighted), a loop at half; a
    directed loop is one arc either way."""
    ws = [w / 2 if a == b and not fx.directed else float(w) for a, b, w in edges_of(fx)]
    return replace(fx, name=renamed(fx, fx.src, fx.tgt, ws, fx.directed), weights=ws, weighted=True)


def further_loops_twice(fx):
    """A self-loop of an undirected network once where the loops of its node before it, entered so, add up to 0 in double
    precision (as before the first one), and twice elsewhere (finding F210): rustworkx takes a 0 in its matrix for an
    entry not yet made."""
    held, out = {}, []
    for a, b, w in edges_of(fx):
        times = 2 if a == b and held.get(a, 0.0) != 0 and not fx.directed else 1
        out += [(a, b, w)] * times
        if a == b:
            for _ in range(times):
                held[a] = held.get(a, 0.0) + w
    return with_edges(fx, out)


STEPS = {
    "one_edge": lambda fx: merged(fx, lambda ws: ws[0]),       # parallel edges once
    "last_edge": lambda fx: merged(fx, lambda ws: ws[-1]),     # parallel edges once, the last weight
    "least_edge": lambda fx: merged(fx, min),                  # parallel edges once, the least weight
    "sum_edges": lambda fx: merged(fx, math.fsum),             # parallel edges once, weights summed
    "no_loops": lambda fx: with_edges(fx, [e for e in edges_of(fx) if e[0] != e[1]]),
    "no_zero_weights": lambda fx: with_edges(fx, [e for e in edges_of(fx) if e[2] != 0]),
    "unit_weights": lambda fx: with_edges(fx, [(a, b, 1.0) for a, b, _w in edges_of(fx)]),
    "union": union,
    "opposites_once": opposites_once,
    "undirected": lambda fx: with_edges(fx, edges_of(fx), directed=False),    # an arc as an edge, all kept
    "reversed": lambda fx: with_edges(fx, [(b, a, w) for a, b, w in edges_of(fx)]),
    "over_smallest_weight": over_smallest,
    "loops_twice": lambda fx: with_edges(fx, [e for e in edges_of(fx) for _ in range(1 if fx.directed or e[0] != e[1] else 2)]),
    "further_loops_twice": further_loops_twice,
    "half_loops": half_loops,                                  # use with weighted: true
}


@lru_cache(maxsize=None)
def entries() -> dict[str, tuple[str, dict]]:
    """{entry: (area, spec)} of the whole manifest. Read once: a reading looks its entry up, some 190 of them on every
    graph, and to read the files anew for each took 20 of the 21 seconds of a graph of one node, so that a deep fuzz
    (seed 20261231232) spent its time for this script on the small graphs and had no reading of the others."""
    import yaml
    out: dict = {}
    for p in common.manifest_files():
        for name, spec in (yaml.load(p.read_text(), getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}).items():
            out.setdefault(name, (p.stem, spec))
    return out


def entry_of(name: str):
    """(area, spec) of a manifest entry, read whatever NETORACLES_MANIFEST_ONLY narrows a run to. Not to be written to."""
    return entries()[name]


def evaluated(fx, e):
    """The definition of entry `of` on the network after the steps of `graph`, under `with`."""
    area, spec = entry_of(e["of"])
    given = fx
    for step in e.get("graph", []):
        fx = STEPS[step](fx)
    spec = dict(spec, params=dict(spec["params"], **e.get("with", {})))
    if not common.applies(spec, fx):
        return None
    try:
        values = UNITS[area].cell(e["of"], spec, fx)
    except (unit.Declined, unit.Refused):
        values = None
    if values is None:                         # its own script says why
        raise unit.Declined("the definition of the entry it reads has no value there")
    if not values or "edges" not in e:         # no value, or the definition declines (an empty answer)
        return values
    return per_edge(given, fx, values, e["edges"], e.get("absent", math.nan))


def pair(fx, a, b):
    return (a, b) if fx.directed or a <= b else (b, a)


def per_edge(given, fx, values, how, absent):
    """An edge measure of the network `fx` (one edge per pair) on the edges of the network as given:
    every parallel edge gets its pair's value (`each`) or an equal share of it (`share`); an edge
    whose pair the reading drops has the value `absent`."""
    at = {pair(fx, a, b): v for a, b, v in zip(fx.src, fx.tgt, values)}
    keys = [pair(given, a, b) for a, b in zip(given.src, given.tgt)]
    many = collections.Counter(keys)
    return [at.get(k, absent) / (many[k] if how == "share" else 1) for k in keys]


# ------------------------------------------------------------ the tools' own formulas

RULES = {}
# Where each rule comes from. `source`: the tool's code, read under a permissive licence, which the
# rule's text names. `documentation`: what the tool's documentation states. `output`: fitted to what
# the tool returned (a tool under the GPL or LGPL is run as a black box, and a behaviour its
# documentation does not state can be had no other way); such a rule says "fitted to its output"
# in its text and in the `call` of every entry that uses it (scripts/tests/test_readings.py lists
# them), and is evidence of what the tool did on the graphs tried, not of a rule it follows.
BASES = ("source", "documentation", "output")
BASIS = {}
FITTED = "fitted to its output"


def rule(name, basis):
    if basis not in BASES:
        raise ValueError(basis)

    def add(f):
        RULES[name] = f
        BASIS[name] = basis
        return f
    return add


def base_params(e):
    return dict(entry_of(e["of"])[1]["params"], **e.get("with", {}))


@rule("graphtool_normalized_laplacian", "documentation")
def graphtool_normalized_laplacian(fx, e):
    """graph-tool's normalized Laplacian (its documentation): -A_uv / sqrt(d_u d_v) off the diagonal and 1 on it wherever
    d is not 0, A with an undirected loop twice and d its sums."""
    out = evaluated(STEPS["loops_twice"](fx), e)
    weighted, d = base_params(e).get("weighted"), [0.0] * fx.n
    for a, b, w in edges_of(fx):
        for v in (a,) if fx.directed else (a, b):
            d[v] += w if weighted else 1.0
    for v in range(fx.n):
        out[v * fx.n + v] = 1.0 if d[v] else 0.0
    return out


@rule("infomap_fixed_partition", "output")
def infomap_fixed_partition(fx, e):
    """Infomap's codelength of a given partition, fitted to its output: the map equation with an
    undirected loop counted once in the degree and the total, and 0 where an undirected network has
    no link weight."""
    if not fx.directed and not (any(fx.weights) if base_params(e).get("weighted") else fx.src):
        return [0.0]
    base = fx if base_params(e).get("weighted") else STEPS["unit_weights"](fx)
    return evaluated(half_loops(base), dict(e, **{"with": {"weighted": True}}))


@rule("sknetwork_pagerank", "source")
def sknetwork_pagerank(fx, e):
    """scikit-network's random surfer (sknetwork/linalg/ppr_solver.py, BSD): the leading eigenvector
    of d P^T + b 1^T, scaled to sum 1, with P the row-normalized adjacency matrix (a zero row for a
    node without out-links) and b_i = (1 - d [i has out-links]) y_i, y the restart distribution.
    The rank of a node without out-links is not spread over y, so where one exists the matrix is
    not stochastic and its leading eigenvalue is not 1."""
    p = base_params(e)
    n = fx.n
    a = spectral_definition_oracle.adjacency(fx, p.get("weighted", False), p.get("loops", "twice"))
    out = a.sum(axis=1)
    if not a.any():
        return unit.nothing("no tie of a weight other than 0")
    d = float(p["damping"])
    y = np.ones(n) if not p.get("personalization") else np.array(
        spectral_definition_oracle.rule(p["personalization"], n), dtype=float)
    y = y / y.sum()
    has = out != 0
    pt = np.zeros((n, n))
    pt[has] = a[has] / out[has, None]
    m = d * pt.T + np.outer(np.where(has, 1.0 - d, 1.0) * y, np.ones(n))
    vals, vecs = np.linalg.eig(m)          # positive (y > 0): one leading eigenvector, of one sign
    x = np.abs(vecs[:, int(np.argmax(np.abs(vals)))].real)
    return [float(v) for v in x / x.sum()]


@rule("networkx_cd_index", "source")
def networkx_cd_index(fx, e):
    """NetworkX's cd_index (its source, BSD): with T the focal node's time plus the window, the
    numerator sums over every citer of the node published by T, before the node too, and the pool
    n is those citers with every other citer of a reference, whatever its time."""
    p = base_params(e)
    derived = nx_shims_definition_oracle.D
    g = derived.simple_graph(fx)
    times, wts = derived.node_times(g.n), derived.node_weights(g.n)
    refs, cites = [set() for _ in range(g.n)], [set() for _ in range(g.n)]
    for a, b in zip(g.src, g.tgt):
        refs[a].add(b)
        cites[b].add(a)
    out = []
    for i in range(g.n):
        citers = {j for j in cites[i] if times[j] <= times[i] + p["delta"]}
        pool = citers.union(*(cites[r] - {i} for r in refs[i]))
        total = sum((-1.0 if refs[j] & refs[i] else 1.0) / (wts[j] if p.get("weighted") else 1.0)
                    for j in sorted(citers))
        out.append(total / len(pool) if pool else math.nan)
    return out


def tie_rows(fx, weighted, loop=0):
    """Row i of z = A + A^T as {j: z_ij}, the cells of the edges alone (a sum of weights can be 0), in fractions: an edge between
    two nodes once in a digraph and twice in an undirected network, a loop `loop` times."""
    z = [{} for _ in range(fx.n)]
    for s, t, w in edges_of(fx):
        w = Fraction(w) if weighted else Fraction(1)
        if s == t:
            if loop:
                z[s][s] = z[s].get(s, 0) + loop * w
            continue
        for a, b in ((s, t), (t, s)):
            z[a][b] = z[a].get(b, 0) + (w if fx.directed else 2 * w)
    return z


def over_totals(z, total):
    """sum over q of z[i][q] z[q][j] / total[q] for all i and every j of row i, a node q of total 0 left out (a caller for
    whom it counts divides by 0), in whole numbers of one unit (in fractions each of the terms would be
    brought to a common denominator by itself)."""
    b = [{j: x / total[q] for j, x in r.items()} if total[q] else {} for q, r in enumerate(z)]
    ua = math.lcm(1, *{x.denominator for r in z for x in r.values()})
    ub = math.lcm(1, *{x.denominator for r in b for x in r.values()})
    if ub.bit_length() > exact_lengths.MOST_BITS:       # weights with many digits: 256 bits behind the point are kept, of
        ub = 2 ** 256                                   # which a value in doubles shows 53
    left = [{q: x.numerator * (ua // x.denominator) for q, x in r.items()} for r in z]
    right = [{j: x.numerator * ub // x.denominator for j, x in r.items()} for r in b]
    return [{j: Fraction(sum(x * right[q].get(j, 0) for q, x in r.items()), ua * ub) for j in r} for r in left]


@rule("networkx_holes", "source")
def networkx_holes(fx, e):
    """NetworkX's constraint and effective_size (their source, BSD): Burt's formulas on
    z = A + A^T with its diagonal kept, so a self-loop is a tie of the node to itself. It enters
    the node's total, the largest tie its neighbours' redundancy is measured by, and the sums.
    A holds an undirected loop once and parallel edges by their total weight. The constraint is NaN
    where the node's total equals twice its loop's share of it (NetworkX tests for a node with
    loops alone after dividing by the total: a loop of weight 1 gives NaN, a heavier one 4), the
    effective size where the node has loops alone. For effective_size the oracle script hands NetworkX the graph of z itself,
    with a loop at its own weight and not doubled, and every neighbour is a contact, one of weight
    0 too. Efficiency is that effective size over the number of other neighbours."""
    p = base_params(e)
    n = fx.n
    holes = p["fn"] != "constraint"
    z = tie_rows(fx, p["weighted"], 1 if holes else 2)
    total = [sum(r.values(), Fraction(0)) for r in z]
    top = [max([*r.values(), *([0] if len(r) < n else [])]) for r in z]        # one of the cells of 0 where some node is no neighbour
    out = []
    scale = exact_lengths.scale_of(x for r in z for x in r.values())
    row = [{j: exact_lengths.whole(x, scale) for j, x in r.items()} for r in z] if holes else []
    through = [] if holes else over_totals(z, total)
    for i in range(n):
        ties = sorted(z[i])
        others = [j for j in ties if j != i]
        if (not others) if holes else (total[i] == 0 or total[i] ** 2 == 2 * z[i].get(i, 0)):
            out.append(math.nan)
            continue
        share = {q: z[i][q] / total[i] for q in ties if z[i][q] != 0}
        value = Fraction(0)
        if holes:
            for j in ties:                  # 1 - the sum of share[q] z[j][q] / top[j]
                value += 1 - (Fraction(sum(row[i][q] * row[j].get(q, 0) for q in share)) / (total[i] * scale) / (top[j] * scale)
                              if share else 0)
        else:
            if any(x > 0 for x in z[i].values()) and not all(total[q] for q in share):
                raise ZeroDivisionError
            for j in ties:
                if z[i][j] > 0:
                    value += (share[j] + through[i][j] / total[i]) ** 2
        out.append(float(value / len(others) if p["fn"] == "efficiency" else value))
    return out


@rule("sknetwork_core", "source")
def sknetwork_core(fx, e):
    """scikit-network's get_core_decomposition (sknetwork/topology/core.pyx and minheap.pyx, BSD),
    on the matrix the oracle script hands it (one entry per pair, a loop one entry too): a node's
    degree is its number of out-neighbours, itself among them with a loop, the node of least degree leaves first (ties by the positions in its
    binary heap), and leaving lowers the degree of the nodes it points to, not of those that point
    to it. On a digraph the core numbers therefore follow that order; undirected they are the
    k-cores."""
    g = STEPS["one_edge"](fx)
    out = [set() for _ in range(g.n)]
    for a, b in zip(g.src, g.tgt):
        out[a].add(b)
        if not g.directed:
            out[b].add(a)
    deg = [len(x) for x in out]
    heap, pos = [], [0] * g.n

    def up(i):
        while i > 0 and deg[heap[(i - 1) // 2]] > deg[heap[i]]:
            swap(i, (i - 1) // 2)
            i = (i - 1) // 2

    def swap(i, j):
        heap[i], heap[j] = heap[j], heap[i]
        pos[heap[i]], pos[heap[j]] = i, j

    def down(i):
        while True:
            least = i
            for c in (2 * i + 1, 2 * i + 2):
                if c < len(heap) and deg[heap[c]] < deg[heap[least]]:
                    least = c
            if least == i:
                return
            swap(i, least)
            i = least

    for v in range(g.n):
        heap.append(v)
        pos[v] = v
        up(v)
    core, level, left = [0.0] * g.n, 0, set(range(g.n))
    while heap:
        v = heap[0]
        last = heap.pop()
        if heap:
            heap[0], pos[last] = last, 0
            down(0)
        left.discard(v)
        level = max(level, deg[v])
        core[v] = float(level)
        for u in sorted(out[v]):
            deg[u] -= 1
            if u in left:
                up(pos[u])
    return core


@rule("networkx_corona", "source")
def networkx_corona(fx, e):
    """NetworkX's k_corona (networkx/algorithms/core.py, BSD) on the graph without loops and parallel
    edges: the nodes of core number k (total degree, in plus out, on a digraph) with exactly k
    neighbours of core number k or more, where a node's neighbours on a digraph are its successors
    only."""
    g = STEPS["one_edge"](STEPS["no_loops"](fx))
    k = base_params(e)["k"]
    core = cores_definition_oracle.core_numbers(g)
    held = [0] * g.n
    for a, b in zip(g.src, g.tgt):
        held[a] += core[b] >= k
        if not g.directed:
            held[b] += core[a] >= k
    return [v for v in range(g.n) if core[v] == k and held[v] == k]


def parallel(fx):
    """Whether NetworkX's scripts hand it a multigraph (two edges of one pair)."""
    return len({pair(fx, a, b) for a, b in zip(fx.src, fx.tgt)}) < len(fx.src)


def ends(fx, kind, weighted):
    """NetworkX's degrees: every edge of the kind (`in`, `out`, `in+out`), a loop at both its ends."""
    return assortativity_definition_oracle.degrees(fx, kind, weighted)


@rule("networkx_neighbours", "source")
def networkx_neighbours(fx, e):
    """NetworkX's average_neighbor_degree and average_degree_connectivity (their source, BSD): the sum
    over a node's distinct neighbours of their degrees, each times the weight of the edge, over the
    node's degree (weighted) with every parallel edge; on a multigraph the weight is looked up among
    the keys of the parallel edges, not on an edge, and is always 1. For the connectivity by degree
    the two sums run over the nodes of each degree, and of a digraph's neighbours only the
    successors count when the degree is in and out together."""
    p = base_params(e)
    weighted = bool(p.get("weighted"))
    conn = p["fn"] == "avg_deg_conn"
    default = "in+out" if conn else "out"
    src, tgt = ((p.get("source", default), p.get("target", default)) if fx.directed else ("in+out",) * 2)
    plain = not weighted or parallel(fx)    # every edge read as weight 1
    to = [{} for _ in range(fx.n)]          # neighbour (and which way, of a digraph): weight of the edge
    for a, b, w in edges_of(fx):
        w = Fraction(1) if plain else Fraction(w)
        if not fx.directed or "out" in src:
            to[a][b, 0] = w
        if not fx.directed or src == "in":
            to[b][a, 0] = w
        elif src == "in+out" and not conn:
            to[b][a, 1] = w
    k, strength, end = ends(fx, src, False), ends(fx, src, weighted), ends(fx, tgt, False)
    nodes = [v for v in range(fx.n) if not p.get("subset") or v % 2 == 0]
    near = {v: sum((w * end[u] for (u, _way), w in to[v].items()), Fraction(0)) for v in nodes}
    if not conn:
        return [float(near[v] / strength[v]) if strength[v] else 0.0 for v in nodes]
    top, under = {}, {}
    for v in nodes:
        top[k[v]] = top.get(k[v], 0) + near[v]
        under[k[v]] = under.get(k[v], 0) + strength[v]
    return sorted((float(x), float(top[x] / under[x] if under[x] else top[x])) for x in top)


@rule("networkx_square_clustering", "source")
def networkx_square_clustering(fx, e):
    """NetworkX's square_clustering (networkx/algorithms/cluster.py, BSD) on successor sets without
    loops: with d the number of a node's successors, squares the sum over the other nodes reached
    in two steps, and over the successors, of q (q - 1) / 2 for q common successors, and possible =
    sum of the successors' degrees * (d - 1) - d (d - 1) - triangles - squares; 0 where possible is
    not positive (finding F118)."""
    near = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            near[a].add(b)
            if not fx.directed:
                near[b].add(a)
    out = []
    for v, mine in enumerate(near):
        d = len(mine)
        if d < 2:
            out.append(0.0)
            continue
        reach = set().union(*(near[u] for u in mine)) - {v}
        q = {x: len(mine & near[x]) for x in mine | reach}
        squares = sum(x * (x - 1) for x in q.values()) // 2
        possible = (sum(len(near[u]) for u in mine) * (d - 1) - d * (d - 1) - sum(q[u] for u in mine) - squares)
        out.append(float(Fraction(squares, possible)) if possible > 0 else 0.0)
    return out


@rule("networkx_second_order", "source")
def networkx_second_order(fx, e):
    """NetworkX's second_order_centrality (networkx/algorithms/second_order.py, BSD): each edge at a node
    is taken with probability w / d_max, d_max the largest degree (a loop once), by a loop of weight
    d_max - d_i given to node i. Where d_i < d_max that loop replaces the node's own instead of
    being added to it, and each row is divided by its sum, d_max less the loop lost. Solved with 40
    digits or more (laplacian.py), so that NetworkX's own rounding shows. Where ties of weight 0 alone
    hold the network together the walk cannot cross them: NetworkX's linear system is singular
    (LinAlgError), and there is no value."""
    a = centrality_extra_definition_oracle.adjacency(fx, bool(base_params(e).get("weighted")))
    deg = a.sum(axis=1)
    if not deg.all() or centrality_extra_definition_oracle.components(a - np.diag(np.diag(a)))[1] > 1:
        return unit.nothing("a node without a step to take, or one out of reach")
    row = [deg.max() - (a[i, i] if deg[i] < deg.max() else 0.0) for i in range(fx.n)]
    return centrality_extra_definition_oracle.return_deviation(a - np.diag(np.diag(a)), row)


@rule("networkx_edge_load", "source")
def networkx_edge_load(fx, e):
    """NetworkX's edge_load_centrality (networkx/algorithms/centrality/load.py, BSD), in rational
    arithmetic: every source gives 1 to both ordered keys (u, v) and (v, u) of every edge; from
    each source s, the shortest-path predecessors of every node within the cutoff (edge
    directions followed, weights, parallel edges and loops ignored: a predecessor is a distinct
    neighbour one step nearer s); then, nodes taken from the farthest inward, for each
    predecessor w of v that is not s and each predecessor x of w, the key (w, x) gains the value
    of (v, w) and the key (x, w) the value of (w, v), each divided by w's number of
    predecessors. Values for (u, v) and (v, u) of every edge, in edge-list order."""
    n = fx.n
    cutoff = base_params(e).get("cutoff")
    out_nbrs = [set() for _ in range(n)]
    into = [set() for _ in range(n)]
    for a, b in zip(fx.src, fx.tgt):
        for u, v in ((a, b),) if fx.directed else ((a, b), (b, a)):
            if u != v:
                out_nbrs[u].add(v)
                into[v].add(u)
    more = {}                               # beyond the 1 that a key has of every source
    for s in range(n):
        dist, order = {s: 0}, [s]           # `order` by distance
        for u in order:
            if cutoff is None or dist[u] < cutoff:
                for w in out_nbrs[u]:
                    if w not in dist:
                        dist[w] = dist[u] + 1
                        order.append(w)
        preds = {v: [u for u in into[v] if dist.get(u) == dist[v] - 1] for v in dist}
        val = {}
        for v in reversed(order):
            for w in preds[v]:
                if w == s:
                    continue
                there, back = (1 + val.get(k, 0) for k in ((v, w), (w, v)))
                for x in preds[w]:
                    val[(w, x)] = val.get((w, x), 0) + there / Fraction(len(preds[w]))
                    val[(x, w)] = val.get((x, w), 0) + back / Fraction(len(preds[w]))
        for k, x in val.items():
            more[k] = more.get(k, 0) + x
    return [(float(n + more.get((a, b), 0)), float(n + more.get((b, a), 0))) for a, b in zip(fx.src, fx.tgt)]


@rule("igraph_bonacich", "documentation")
def igraph_bonacich(fx, e):
    """igraph's power_centrality has no weights: it reads the graph as edge counts, whatever the
    weights. The oracle script passes it the exponent of the weighted entry, a fraction of the
    reciprocal of the weighted matrix's spectral radius, as a number."""
    p = base_params(e)
    sp = spectral_definition_oracle
    exponent = sp.relative(p, "exponent", sp.adjacency(fx, True, p["loops"]))
    return sp.bonacich(fx, dict(p, weighted=False, exponent=exponent))


@rule("bct_eccentricity", "documentation")
def bct_eccentricity(fx, e):
    """BCT's charpath on the binary matrix without loops, infinite distances left out: a node's
    longest finite distance along the arcs to another node, NaN for a node that reaches nobody;
    the radius is the least of those that are numbers (NaN when there is none)."""
    ecc = longest_finite(STEPS["no_loops"](fx), False, math.nan)
    if base_params(e)["fn"] == "eccentricity":
        return ecc
    return [min((x for x in ecc if x == x), default=math.nan)]


def longest_finite(fx, weighted, nobody):
    """Each node's longest finite distance along the arcs to another node, `nobody` where it
    reaches none."""
    do = descriptive_definition_oracle
    d = exact_lengths.distances(fx.n, do.path_arcs(fx, "out", weighted, False))
    return [max((float(x) for j, x in enumerate(row) if j != i and x is not do.INF), default=nobody)
            for i, row in enumerate(d)]


@rule("bctpy_charpath", "output")
def bctpy_charpath(fx, e):
    """bctpy's charpath with infinite distances left out, fitted to its output (finding F200): a
    node's longest finite distance along the arcs to another node, 1e20 (numpy's fill value of a
    masked entry) for a node that reaches nobody; the radius is the least of those, the diameter the
    largest. Weighted, the matrix of lengths holds the shortest of parallel edges, and a length of 0
    is no connection."""
    p = base_params(e)
    weighted = bool(p.get("weighted"))
    g = STEPS["no_zero_weights"](STEPS["least_edge"](fx)) if weighted else fx
    ecc = longest_finite(g, weighted, 1e20)
    return {"eccentricity": ecc, "radius": [min(ecc)], "diameter": [max(ecc)]}[p["fn"]]


@rule("gephi_pagerank", "output")
def gephi_pagerank(fx, e):
    """Gephi's PageRank, fitted to its output (findings F017 and F205). Unweighted, a node's rank
    goes to each of its distinct neighbours, itself left out, in shares of 1 / its degree, which counts
    every parallel edge and its loops (an undirected loop twice), so the shares of the others are lost.
    Weighted, the shares are the weights over the total weight of the edges to other nodes: 0 / 0
    where that total is 0, and the rank of a node with loops alone is lost. The iteration from 1 / n
    ends at the first step in which no score grows by 1e-14 of itself, after one step where every score
    falls. Rounding can keep a score moving by a little more than that for ever (1.4e-14 on senate_month),
    so 1,000 steps, after which nothing is left of the start at this damping, end it too."""
    p, g = base_params(e), fx
    d, weighted = p["damping"], bool(p.get("weighted"))
    if p.get("directed") is False:
        g = opposites_once(fx)
    links, total = [{} for _ in range(g.n)], [0.0] * g.n        # to each other node; of all edges
    tied = [False] * g.n
    for a, b, w in edges_of(g):
        for u, v in [(a, b)] if g.directed else [(a, b), (b, a)]:
            tied[u] = True
            if weighted and a != b:
                links[u][v] = links[u].get(v, 0.0) + w
                total[u] += w
            elif not weighted:
                total[u] += 1
                if a != b:
                    links[u][v] = 1.0
    share = [(u, v, w / total[u] if total[u] else math.nan) for u, vs in enumerate(links) for v, w in vs.items()]
    x = [1.0 / g.n] * g.n
    for _ in range(1000):
        idle = sum(r for r, t in zip(x, tied) if not t)
        y = [(1 - d) / g.n + d * idle / g.n] * g.n
        for u, v, w in share:
            y[v] += d * w * x[u]
        grew, x = any((b - a) / b >= 1e-14 for a, b in zip(x, y)), y
        if not grew:
            break
    return x


ALONE = 8               # steps of a block that is no longer halved
SAME = 1e-13            # two largest sums nearer than this are those of nodes alike, which rounding parts


@rule("gephi_eigenvector", "output")
def gephi_eigenvector(fx, e, runs=10 ** 6, first=4000):
    """Gephi's eigenvector centrality, fitted to its output (finding F014; the same to the last digits after
    1, 2, 3, ... steps as after a million). It is a power iteration that never clears its sums: from z = 0 and
    x = 1 each step is z = z + A x, x = z / max z, A_uv the edges v -> u (a loop once, opposite arcs as
    opposites_once has them where directions are ignored), so the share of another eigenvalue falls as a power of the number of
    steps and not geometrically. The oracle asks for a million steps; 0 where A x is 0.

    A step is z = (I + A / m) z with m = max z. The first `first` steps are taken one by one. After them B steps
    are taken at once, B a quarter of those behind: they multiply z by exp(sum of log(I + A / m_j)), of which the
    terms to A^4 / m^4 are kept, and m_j, which grows by nearly the same amount at each step, is a polynomial
    through its values at eight steps of the block, repeated until those values stand still. That holds while one
    node has the largest sum. Where another takes over, m_j has a corner that no polynomial follows (on 106 nodes and 87 arcs
    without a cycle, node 56 passes node 35 at step 42,614, and the block across it left 1.3e-8): a block at whose eight steps the node
    of the largest sum is not the same is halved, down to `ALONE` steps, which are taken one by one. A node that is largest between two of
    the eight and at none of them passes twice within a part of the block, over growths that differ by less than those steps show."""
    g = opposites_once(fx) if base_params(e).get("mode") == "all" else fx
    a = np.zeros((g.n, g.n))
    for u, v, w in edges_of(g):
        w = w if base_params(e).get("weighted") else 1.0
        a[v, u] += w
        if not g.directed and u != v:
            a[u, v] += w
    z, x, k = np.zeros(g.n), np.ones(g.n), 0
    while k < min(first, runs):
        z = z + a @ x
        if not z.any():
            return [0.0] * g.n
        x, k = z / z.max(), k + 1
    poly, longest = np.polynomial.polynomial, runs
    while k < runs:
        size, held, one = min(max(1, k // 4), runs - k, longest), int(z.argmax()), True
        if longest <= ALONE:                                                # beside a change of the node: one step
            z, k, longest = z + a @ (z / z.max()), k + 1, 2 * ALONE
            continue
        at = np.unique(np.round((1 - np.cos(np.pi * np.arange(8) / 7)) / 2 * size).astype(int))
        top = z.max()
        m = top * (1 + at / k)
        for _ in range(20):
            grown = top * poly.polyval(np.arange(size) / size, poly.polyfit(at / size, m / top, len(at) - 1))
            sums = [np.concatenate(([0.0], np.cumsum(grown ** -p)))[at, None] * (-1) ** (p + 1) / p for p in (1, 2, 3, 4)]
            y = term = np.repeat(z[None], len(at), 0)
            for i in range(1, 60):
                power, term = term, 0.0
                for c in sums:
                    power = power @ a.T
                    term = term + c * power / i
                y = y + term
                if np.abs(term).max() <= 1e-17 * y.max():
                    break
            last, m = m, y.max(axis=1)
            one = bool((y[:, held] >= m * (1 - SAME)).all())
            if not one or np.abs(m - last).max() <= 1e-14 * m.max():
                break
        if one:
            z, k, longest = y[-1], k + size, 4 * size if longest < runs else runs
        else:
            longest = size // 2
    return [float(t) for t in z / z.max()]


@rule("igraph_strength_assortativity", "output")
def igraph_strength_assortativity(fx, e):
    """igraph's assortativity coefficient of the strengths, fitted to its output, which it gives to the last bit on 20,000
    random lists of end values (finding F361): five running sums over the arcs in double precision, x y, x, y, x^2, y^2,
    then (S_xy - S_x S_y / m) / (sqrt(S_xx - S_x^2 / m) sqrt(S_yy - S_y^2 / m)). Where all arcs start, or end, at one strength
    that is no whole number the differences are rounding, and so is their quotient. Undirected, Newman's (2002, eq. 4)
    formula over the edges, fitted in the same way: P = sum x y / m, Q = sum (x^2 + y^2) / 2m, S = (sum (x + y) / 2m)^2 and
    (P - S) / (Q - S), so a self-loop counts in both orientations as every edge does. A strength is summed over the edges in
    order, those of the node as larger end first."""
    n, ends = fx.n, list(zip(fx.src, fx.tgt, fx.weights))
    out, into = [0.0] * n, [0.0] * n
    if fx.directed:
        for a, b, w in ends:
            out[a] += w
            into[b] += w
    else:
        for first in (max, min):
            for a, b, w in ends:
                out[first(a, b)] += w
        if not ends:
            return [math.nan]
        m, xy, both, squares = len(ends), 0.0, 0.0, 0.0
        for a, b, _w in ends:
            xy += out[a] * out[b]
            both += out[a] + out[b]
            squares += out[a] * out[a] + out[b] * out[b]
        mean = (both / (2.0 * m)) ** 2
        top, below = xy / m - mean, squares / (2.0 * m) - mean
        return [top / below if below else math.nan if top == 0 or top != top else math.copysign(math.inf, top)]
    m, xy, x, y, xx, yy = len(ends), 0.0, 0.0, 0.0, 0.0, 0.0
    if not m:
        return [math.nan]
    for a, b, _w in ends:
        xy += out[a] * into[b]
        x += out[a]
        y += into[b]
        xx += out[a] * out[a]
        yy += into[b] * into[b]
    vx, vy, top = xx - x * x / m, yy - y * y / m, xy - x * y / m
    if vx < 0 or vy < 0 or vx * vy == 0 and top == 0 or top != top:
        return [math.nan]
    below = math.sqrt(vx) * math.sqrt(vy)
    return [top / below if below else math.copysign(math.inf, top)]


@rule("igraph_powerlaw_cutoff", "output")
def igraph_powerlaw_cutoff(fx, e):
    """igraph's power-law cut-off, fitted to its output (finding F108; on 2,500 random degree lists igraph's own
    distances at the fixed cut-offs give its choice every time): the smallest distance, ties to the smaller,
    among the distinct degrees but the largest, and but the second largest too where the third largest occurs
    once. The distance of a cut-off takes the gap just below each observed degree and not the one at it."""
    fit = graph_theory_definition_oracle
    xs = sorted(x for x in fit.degrees(fx) if x >= 1)
    values = sorted(set(xs))
    if len(values) < 2:
        raise unit.Refused("no cut-off with two distinct degrees in its tail")
    last = 2 if len(values) > 2 and xs.count(values[-3]) == 1 else 1
    best = None
    for cut in values[:-last]:
        tail = [x for x in xs if x >= cut]
        alpha = fit.alpha_discrete(tail, cut)
        d = max(abs(sum(y < x for y in tail) / len(tail) - 1 + fit.share_from(alpha, x, cut)) for x in set(tail))
        if best is None or d < best[0] - 1e-9:
            best = (d, cut)
    return [float(best[1])]


@rule("strict_eccentricity", "documentation")
def strict_eccentricity(fx, e):
    """The eccentricity along the arcs, infinite for a node that does not reach every other one
    (Boost's all_eccentricities, whose DBL_MAX the driver writes as inf; JGraphT's GraphMeasurer);
    the radius is the least of them."""
    do = descriptive_definition_oracle
    d = exact_lengths.distances(fx.n, do.path_arcs(fx, "out", False, False))
    ecc = [math.inf if any(x is do.INF for x in row) else float(max(row)) for row in d]
    return ecc if base_params(e)["fn"] == "eccentricity" else [min(ecc)]


@rule("bct_betweenness", "documentation")
def bct_betweenness(fx, e):
    """BCT's betweenness_bin on the binary matrix without loops: the sum over
    ordered pairs, twice the measure's sum over unordered ones on an undirected network (its help: BC / [(N - 1)(N - 2)]
    reaches the range [0, 1]). Weighted (betweenness_wei), the
    matrix of lengths holds the shortest of parallel edges, and a length of 0 is no connection."""
    weighted = bool(base_params(e).get("weighted"))
    g = STEPS["least_edge" if weighted else "one_edge"](STEPS["no_loops"](fx))
    if weighted:
        g = STEPS["no_zero_weights"](g)
    x = core_definition_oracle.cell(e["of"], entry_of(e["of"])[1], g)
    return None if x is None else [v if fx.directed else 2.0 * v for v in x]


@rule("graphblas_katz", "source")
def graphblas_katz(fx, e):
    """graphblas-algorithms' katz_centrality (Apache-2.0): the iteration x <- alpha A^T x + beta on
    sparse vectors, where beta is added only where A^T x has an entry. A node keeps an entry while
    one of its in-neighbours has one, so what is left are the nodes some closed walk leads to, and
    the others are read as 0. Parallel arcs add their weights; alpha is the oracle
    script's, from the network as given. Unit norm (0 everywhere when no entry is left)."""
    p = base_params(e)
    sp = spectral_definition_oracle
    alpha = sp.relative(p, "alpha", sp.adjacency(fx, p.get("weighted", False), "once"))
    a = sp.adjacency(fx, p.get("weighted", False), "once")
    pattern = sp.adjacency(fx, False, "once") != 0
    keep = np.ones(fx.n, dtype=bool)
    while True:
        after = (pattern & keep[:, None]).any(axis=0)
        if (after == keep).all():
            break
        keep = after
    x = np.zeros(fx.n)
    k = np.nonzero(keep)[0]
    if len(k):
        sub = a[np.ix_(k, k)]
        x[k] = np.linalg.solve(np.eye(len(k)) - alpha * sub.T, np.ones(len(k)))
        x = x / np.linalg.norm(x)
    return [float(v) for v in x]


@rule("fagiolo", "documentation")
def fagiolo(fx, e):
    """BCT's directed coefficients (Fagiolo 2007) on the binary matrix without loops: t_i =
    (A + A^T)^3_ii / 2 over d_i (d_i - 1) - 2 b_i. The mean of t_i / that (0 where it is 0), and
    for the transitivity the ratio of the two sums."""
    a = spectral_definition_oracle.adjacency(fx, simple=True).astype(float)     # counts, exact in doubles below 2^53
    s = a if not fx.directed else a + a.T
    tri = ((s @ s) * s.T).sum(axis=1).astype(int)       # the diagonal of s s s
    both = (a * a.T).sum(axis=1).astype(int)
    if not fx.directed:                    # a, not a + a^T, and every ordered pair of neighbours
        tri = 2 * tri
        d = a.sum(axis=1).astype(int)
        pairs = d * (d - 1)
    else:
        d = s.sum(axis=1).astype(int)
        pairs = d * (d - 1) - 2 * both
    if base_params(e)["fn"] == "transitivity":
        total = int(pairs.sum())
        return [float(Fraction(int(tri.sum()), 2 * total)) if total else math.nan]
    vals = [Fraction(int(t), 2 * int(q)) if q and t else Fraction(0) for t, q in zip(tri, pairs)]
    return [float(sum(vals) / len(vals))]


@rule("bct_assortativity", "output")
def bct_assortativity(fx, e):
    """BCT's assortativity_bin on the binary matrix without loops, fitted to its output (its
    documentation says a correlation of the degrees at the two ends of a link, not which): Newman's (2002) undirected
    formula over the ties, (E[jk] - E[(j + k) / 2]^2) / (E[(j^2 + k^2) / 2] - E[(j + k) / 2]^2),
    with j the out-degree at the source and k the in-degree at the target when directed (one mean
    and one variance for both, where a correlation keeps them apart; finding F058). NaN without
    ties or without variance."""
    g = STEPS["one_edge"](STEPS["no_loops"](fx))
    out, inc, _total = spectral_definition_oracle.degrees(g, False)
    pairs = [(out[a], inc[b]) for a, b in zip(g.src, g.tgt)]
    return [newman(pairs)]


def newman(pairs):
    m = len(pairs)
    if not m:
        return math.nan
    mean = sum((j + k for j, k in pairs), Fraction(0)) / (2 * m)
    top = sum((j * k for j, k in pairs), Fraction(0)) / m - mean ** 2
    var = sum((j * j + k * k for j, k in pairs), Fraction(0)) / (2 * m) - mean ** 2
    return float(top / var) if var else math.nan


@rule("bct_assortativity_weighted", "output")
def bct_assortativity_weighted(fx, e):
    """BCT's assortativity_wei on the matrix of summed weights without self-connections, as its
    documentation asks (the oracle script removes the diagonal before the call): Newman's formula
    of the strengths (every tie counted) over the ties of positive weight only. Undirected (flag 0),
    the only form the oracle script calls. That only ties of positive weight count is fitted to its
    output on one signed network (senate_month); its documentation does not say it."""
    if fx.directed:
        return None
    g = STEPS["sum_edges"](STEPS["no_loops"](fx))
    strength = spectral_definition_oracle.adjacency(g, True, "ignore").sum(axis=1)
    return [newman([(Fraction(float(strength[a])), Fraction(float(strength[b])))
                    for a, b, w in edges_of(g) if w > 0])]


@rule("jgrapht_clustering", "output")
def jgrapht_clustering(fx, e):
    """JGraphT's ClusteringCoefficient (finding F051; the tool as a black box, the rule fitted to its output): the neighbours of a
    node are its in- and out-neighbours, and the node itself when it has a loop; the distinct arcs
    among them, loops included (an undirected edge is two arcs, a loop one), over k (k - 1); 0
    below two neighbours."""
    arcs = set(zip(fx.src, fx.tgt)) | (set() if fx.directed else set(zip(fx.tgt, fx.src)))
    near = [set() for _ in range(fx.n)]
    for a, b in arcs:
        near[a].add(b)
        near[b].add(a)
    out = []
    for k in near:
        m = sum(1 for a, b in arcs if a in k and b in k)
        out.append(Fraction(m, len(k) * (len(k) - 1)) if len(k) > 1 else Fraction(0))
    if base_params(e)["fn"] == "average_clustering":
        return [float(sum(out) / len(out))]
    return [float(x) for x in out]


@rule("jgrapht_transitivity", "output")
def jgrapht_transitivity(fx, e):
    """JGraphT's getGlobalClusteringCoefficient (finding F172), fitted to its output on small random
    pseudographs: 3 T / sum of d (d - 1) / 2, d the degree with parallel edges counted and a loop twice.
    T counts a triangle once per choice of its parallel edges; but where the degree of its node of least
    degree is below floor(sqrt(n)), the edges opposite that node count once, however many are parallel.
    Which of two nodes of equal least degree the tool takes follows no rule its outputs show, so a
    network on which that choice changes T has no value here."""
    many, deg = {}, [0] * fx.n
    near = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        deg[a] += 1
        deg[b] += 1
        if a != b:
            many[a, b] = many[b, a] = many.get((a, b), 0) + 1
            near[a].add(b)
            near[b].add(a)
    pairs, total, low = sum(d * (d - 1) // 2 for d in deg), 0, math.isqrt(fx.n)
    if not pairs:
        return [math.nan]
    for a in range(fx.n):
        for b in near[a]:
            for c in near[a] & near[b]:
                if a < b < c:
                    least = min(deg[a], deg[b], deg[c])
                    ways = many[a, b] * many[b, c] * many[a, c]
                    if least < low:
                        opposite = {many[y, z] for x, y, z in ((a, b, c), (b, a, c), (c, a, b)) if deg[x] == least}
                        if len(opposite) > 1:
                            return unit.nothing("triads whose middle node is a matter of the order of the nodes")
                        ways //= opposite.pop()
                    total += ways
    return [float(Fraction(3 * total, pairs))]


@rule("boost_clustering", "source")
def boost_clustering(fx, e):
    """The Boost Graph Library's clustering_coefficient (boost/graph/clustering_coefficient.hpp, Boost
    licence) on its adjacency list, where a parallel edge is a neighbour again and an undirected loop
    is the node itself twice: the pairs of list positions whose two nodes are joined by an edge (a
    loop joins a node to itself), over d (d - 1) / 2 for a list of d; 0 below two."""
    near = [[] for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        near[a].append(b)
        near[b].append(a)
    joined = {pair(fx, a, b) for a, b in zip(fx.src, fx.tgt)}
    out = [Fraction(sum(pair(fx, a, b) in joined for a, b in combinations(k, 2)), len(k) * (len(k) - 1) // 2)
           if len(k) > 1 else Fraction(0) for k in near]
    if base_params(e)["fn"] == "average_clustering":
        return [float(sum(out) / len(out))]
    return [float(x) for x in out]


def float_ties(fx, merge, of_edges):
    """Betweenness of the nodes or edges, not normalized, with lengths 1 / w and the distances a Dijkstra
    search sums in double precision from each source: an arc u -> v lies on a shortest path where
    d(u) + 1 / w == d(v) in doubles, and two paths tie only where their sums agree to the last bit. The
    counts and shares are exact. Loops and weights of 0 lie on no path. `merge`: parallel edges are one
    arc of the least length, whose share the edges of that length divide; otherwise each counts."""
    arcs = [{} for _ in range(fx.n)]                      # u: {v: [(length, edge), ...]}
    for i, (a, b, w) in enumerate(edges_of(fx)):
        if a != b and w != 0:
            for u, v in [(a, b)] if fx.directed else [(a, b), (b, a)]:
                arcs[u].setdefault(v, []).append((1.0 / w, i))
    if merge:
        arcs = [{v: [p for p in ps if p[0] == min(ps)[0]] for v, ps in near.items()} for near in arcs]
    out = [Fraction(0)] * (len(fx.src) if of_edges else fx.n)
    for s in range(fx.n):
        dist, heap, order, done = {s: 0.0}, [(0.0, s)], [], set()
        while heap:
            d, u = heapq.heappop(heap)
            if u in done:
                continue
            done.add(u)
            order.append(u)
            for v, ps in arcs[u].items():
                y = d + min(ps)[0]
                if v not in dist or y < dist[v]:
                    dist[v] = y
                    heapq.heappush(heap, (y, v))
        paths, back = {s: 1}, {}
        for u in order:
            for v, ps in arcs[u].items():
                tight = [i for x, i in ps if dist[u] + x == dist[v]] if v != s else []
                if tight:
                    ways = 1 if merge else len(tight)
                    paths[v] = paths.get(v, 0) + paths[u] * ways
                    back.setdefault(v, []).append((u, tight, ways))
        share = dict.fromkeys(order, Fraction(0))
        for v in reversed(order):
            for u, tight, ways in back.get(v, []):
                part = (1 + share[v]) * paths[u] * ways / paths[v]
                share[u] += part
                if of_edges:
                    for i in tight:
                        out[i] += part / len(tight)
            if not of_edges and v != s:
                out[v] += share[v]
    return [float(x if fx.directed else x / 2) for x in out]


@rule("networkx_float_ties", "source")
def networkx_float_ties(fx, e):
    """NetworkX's betweenness (networkx/algorithms/centrality/betweenness.py, BSD): float_ties on one arc
    per pair of nodes, the shortest of the parallel edges."""
    return float_ties(fx, True, base_params(e)["fn"] == "edge_betweenness")


@rule("networkx_subsets", "source")
def networkx_subsets(fx, e):
    """NetworkX's betweenness from a set of sources, of nodes or of edges, to all nodes or to a set of
    targets (betweenness.py and betweenness_subset.py of networkx/algorithms/centrality, BSD): a
    Dijkstra search in double precision from each source, a predecessor of v being a node at a
    distance equal to v's less the edge, whatever was searched before, so the two ends of an edge of
    length 0 precede each other (F103); a node's share goes to its predecessors by their numbers of
    paths, but over the edges of a subset in equal parts unless the node is a target (F024).
    Parallel edges are one edge of the least length, whose share the edges of that length divide.
    Scaled as NetworkX scales subsets and samples (networkx_scaled): over the edges an undirected network's sum is
    halved, but not on one node, whose loop of length 0 keeps the whole."""
    p, n = base_params(e), fx.n
    near = [{} for _ in range(n)]
    for i, (a, b, w) in enumerate(edges_of(fx)):
        for u, v in [(a, b)] if fx.directed else [(a, b), (b, a)]:
            near[u].setdefault(v, []).append((float(w) if p.get("weighted") else 1.0, i))
    of_edges, sampled = p.get("output") == "edges", None
    if "sample" in p:
        sampled = centrality_extra_definition_oracle.sampled_sources(n, min(int(p["sample"]), n), int(p["seed"]))
    sources = centrality_extra_definition_oracle.node_subset(n, p.get("sources", "all")) if sampled is None else sampled
    targets = set(centrality_extra_definition_oracle.node_subset(n, p.get("targets", "all")))
    node, arc = [0.0] * n, {}
    for s in sources:
        order, back, paths, dist, seen, turn = [], {}, [0.0] * n, {}, {s: 0.0}, 1
        paths[s], heap = 1.0, [(0.0, 0, s, s)]
        while heap:
            d, _, before, v = heapq.heappop(heap)
            if v in dist:
                continue
            paths[v] += paths[before]
            order.append(v)
            dist[v] = d
            for w, ps in near[v].items():
                y = d + min(ps)[0]
                if w not in dist and (w not in seen or y < seen[w]):
                    seen[w] = y
                    heapq.heappush(heap, (y, turn, v, w))
                    turn += 1
                    paths[w], back[w] = 0.0, [v]
                elif y == seen[w]:
                    paths[w] += paths[v]
                    back.setdefault(w, []).append(v)
        share = [0.0] * n
        for w in reversed(order):
            whole = share[w] + (w in targets and (of_edges or w != s))
            for v in back.get(w, []):
                if of_edges:                # read again for every predecessor: a loop of length 0 has added to it
                    whole = share[w] + (w in targets)
                part = (share[w] / len(back[w]) if of_edges and w not in targets
                        else paths[v] / paths[w] * whole)
                share[v] += part
                arc[v, w] = arc.get((v, w), 0.0) + part
            if w != s:
                node[w] += share[w]
    scale = centrality_extra_definition_oracle.networkx_scaled
    if not of_edges:
        return [math.nan if x is None else x for x in scale(
            node, n, fx.directed, bool(p.get("normalized")), False, "networkx" if sampled else "networkx_subset", sampled)]
    out = [0.0] * len(fx.src)
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        same = [j for x, j in near[a][b] if x == min(near[a][b])[0]]
        if i in same:
            both = arc.get((a, b), 0.0) + (arc.get((b, a), 0.0) if not fx.directed and a != b else 0.0)
            out[i] = both / len(set(same)) / (1 if fx.directed or n < 2 else 2)
    return out


@rule("networkx_bipartite_modularity", "source")
def networkx_bipartite_modularity(fx, e):
    """NetworkX's bipartite.modularity (networkx/algorithms/bipartite, BSD): Barber's modularity, and 0 where the
    degrees of the first mode add up to 0, that is where no edge but a loop has an end in it (0/0 by the definition):
    edges within the second mode alone do not count."""
    x = evaluated(fx, {"of": e["of"]})
    return [0.0] if x and math.isnan(x[0]) else x


@rule("networkx_triads", "source")
def networkx_triads(fx, e):
    """NetworkX's triadic_census (networkx/algorithms/triads.py, BSD): the census of the simple digraph,
    but for a subset of the nodes the mutual dyads outside it are half the number of (node, mutual
    neighbour) pairs, and a looped node is its own mutual neighbour (finding F262). With l looped
    nodes outside the subset, l(v) of them neighbours of v, 102 gains l // 2 - l(v) // 2 for every v
    of the subset, and 003, the rest, loses it."""
    out, n = evaluated(fx, {"of": e["of"]}), fx.n
    looped = {a for a, b in zip(fx.src, fx.tgt) if a == b}
    near = [set() for _ in range(n)]
    for a, b in zip(fx.src, fx.tgt):
        near[a].add(b)
        near[b].add(a)
    for i, subset in enumerate((set(range(n)), set(range(0, n, 2)), set(range(min(n, 1))))):
        far = looped - subset
        more = sum(len(far) // 2 - len(far & near[v]) // 2 for v in subset)
        kinds = len(out) // 3
        out[i * kinds + structure_nx_definition_oracle.TRIADS.index("102")] += more
        out[i * kinds + structure_nx_definition_oracle.TRIADS.index("003")] -= more
    return out


@rule("graphtool_float_ties", "output")
def graphtool_float_ties(fx, e):
    """graph-tool's betweenness, fitted to its output: float_ties with every parallel edge a path of its
    own."""
    return float_ties(fx, False, base_params(e)["fn"] == "edge_betweenness")


@rule("networkx_onnela", "documentation")
def networkx_onnela(fx, e):
    """NetworkX divides the weights by the largest of the network, a self-loop's included (its
    documentation): the coefficient over ties, times their largest weight over that one. Parallel
    arcs add their weights. 0 at a node with fewer than two partners."""
    fx = STEPS["sum_edges"](fx) if fx.directed else fx
    x = evaluated(fx, {"of": e["of"], "with": {"undefined": "zero"}})
    ties = [w for a, b, w in edges_of(fx) if a != b]
    every = max((w for _a, _b, w in edges_of(fx)), default=0.0)
    return x if x is None or not ties or every <= 0 else [v * (max(ties) / every) for v in x]


@rule("networkx_mixing_expansion", "documentation")
def networkx_mixing_expansion(fx, e):
    """NetworkX's mixing expansion with weights: the weighted cut over twice the number of edges, as
    its documentation words the quotient."""
    cut = cut_measures_definition_oracle.compute(fx, dict(base_params(e), only=None))[0]
    return [cut / (2 * len(fx.src))]


@rule("networkx_overlapping_cut", "source")
def networkx_overlapping_cut(fx, e):
    """NetworkX's cut of two sets that overlap (cut_size and edge_boundary, their source, BSD): the arcs
    out of S and then those out of T that have one end in S and the other in T, so an arc that starts in
    both sets and crosses is counted twice. The cut and the four ratios built on it follow."""
    values = evaluated(fx, {"of": e["of"]})
    cut, both = values[0], [a % 2 == 0 and a % 3 == 1 for a in fx.src] if fx.directed else []
    twice = sum(x and (b % 2 == 0 or b % 3 == 1) for x, b in zip(both, fx.tgt))
    return [v * ((cut + twice) / cut) if cut and i in (0, 3, 4, 5, 6) else v for i, v in enumerate(values)]


@rule("networkx_double_swap", "source")
def networkx_double_swap(fx, e, nswap=10, tries=100000, seed=7):
    """NetworkX's double_edge_swap (networkx/algorithms/swap.py, BSD) on the simple graph, loops kept: two nodes u and x
    drawn by degree, a neighbour v of u and y of x, and u - v, x - y become u - x, v - y where u != x, v != y and neither new
    edge is there. Two loops, u = v and x = y, pass that test and give the one edge u - x (F363). The entry's
    contract on the result: degrees kept, no new loop, the number of edges; NA below four nodes or two edges. Out of
    tries NetworkX refuses, and the reading has no value."""
    def graph_of(edges):
        out: list = [{} for _ in range(fx.n)]       # in the order the edges came, which the draws depend on
        for a, b in edges:
            out[a][b] = out[b][a] = None
        return out
    near = graph_of(zip(fx.src, fx.tgt))
    near = graph_of([(a, b) for a in range(fx.n) for b in near[a]])     # the script swaps in a copy

    def count():
        return sum(len(x) + (v in x) for v, x in enumerate(near)) // 2

    def degrees():
        return [len(x) + (v in x) for v, x in enumerate(near)]
    before, loops = degrees(), {v for v in range(fx.n) if v in near[v]}
    if fx.n < 4 or count() < 2:
        return [NA]
    total, ladder = 0.0, [0.0]
    for k in before:
        total += k
        ladder.append(total)
    ladder = [x / total for x in ladder]
    rng, done, tried = random.Random(seed), 0, 0
    while done < nswap:
        u, x = (bisect.bisect_left(ladder, r) - 1 for r in [rng.random(), rng.random()])
        if u == x:
            continue
        v, y = rng.choice(list(near[u])), rng.choice(list(near[x]))
        if v == y:
            continue
        if x not in near[u] and y not in near[v]:
            near[u][x] = near[x][u] = near[v][y] = near[y][v] = None
            for a, b in ((u, v), (x, y)):
                del near[a][b]
                if a != b:
                    del near[b][a]
            done += 1
        if tried >= tries:
            raise unit.Declined("NetworkX's search for ten swaps is out of tries")
        tried += 1
    return [(int(degrees() == before), int({v for v in range(fx.n) if v in near[v]} <= loops), count())]


@rule("networkx_connected_swap", "source")
def networkx_connected_swap(fx, e, nswap=20, seed=7, turn=3):
    """NetworkX's connected_double_edge_swap (networkx/algorithms/swap.py, BSD) on the simple graph, loops kept: as
    double_edge_swap (networkx_double_swap), two loops for one edge among it, in windows of `window` tries that count, 1 at first, `nswap`
    tries in all. Below `turn` each swap is taken back at once where u and v have no path left, and a window with one taken back is
    halved; from `turn` on the whole window is taken back where the graph is not connected at its end. The contract on the result: degrees
    kept, connected, the number of edges; NA below four nodes and for a disconnected network. Where a swap that made one
    edge of two loops is to be taken back, NetworkX removes that edge twice and stops with an error: no value."""
    near: list = [{} for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        near[a][b] = near[b][a] = None
    near, old = [{} for _ in range(fx.n)], near        # the script swaps in a copy
    for a in range(fx.n):
        for b in old[a]:
            near[a][b] = near[b][a] = None

    def reached(v):
        seen, todo = {v}, [v]
        while todo:
            new = [b for b in near[todo.pop()] if b not in seen]
            seen.update(new)
            todo += new
        return seen

    def turned(new, gone):
        for a, b in new:
            near[a][b] = near[b][a] = None
        for a, b in gone:
            if b not in near[a]:
                raise unit.Declined("NetworkX stops with an error: it takes back one edge twice")
            near[a].pop(b)
            near[b].pop(a, None)
    if fx.n < 4 or len(reached(0)) < fx.n:
        return [NA]
    before = [len(x) + (v in x) for v, x in enumerate(near)]
    ladder = [x / sum(before) for x in accumulate(before, initial=0.0)]
    rng, tried, window = random.Random(seed), 0, 1
    while tried < nswap:
        count, swapped, failed = 0, [], False
        while count < window and tried < nswap:
            u, x = (bisect.bisect_left(ladder, r) - 1 for r in [rng.random(), rng.random()])
            if u == x:
                continue
            v, y = rng.choice(list(near[u])), rng.choice(list(near[x]))
            if v == y:
                continue
            if x not in near[u] and y not in near[v]:
                for a, b in ((u, v), (x, y)):
                    near[a].pop(b)
                    near[b].pop(a, None)
                turned([(u, x), (v, y)], [])
                swapped.append((u, v, x, y))
            tried += 1
            if window >= turn or v in reached(u):
                count += 1
            else:
                turned([(u, v), (x, y)], [(u, x), (v, y)])
                failed = True
        if window >= turn and len(reached(0)) < fx.n:
            failed = True
            for u, v, x, y in reversed(swapped):
                turned([(u, v), (x, y)], [(u, x), (v, y)])
        window = math.ceil(window / 2) if failed else window + 1
    after = [len(x) + (v in x) for v, x in enumerate(near)]
    return [(int(after == before), int(len(reached(0)) == fx.n), sum(after) // 2)]


@rule("networkx_minimal_branching", "source")
def networkx_minimal_branching(fx, e):
    """NetworkX's minimal_branching (networkx/algorithms/tree/branchings.py, BSD): each weight w becomes
    (max + 1 + (max - min)) - w in double precision, the heaviest branching under those is taken, and the same
    subtraction gives its arcs their weights back, without the digits the shift cost them (F270). The shift need not
    make the most arcs win (F114). The branching is found here by trees_definition_oracle's Chu-Liu/Edmonds, in exact
    rationals of the shifted weights."""
    if not fx.weights:
        return [0.0]
    top, low = max(fx.weights), min(fx.weights)
    shifted = [top + 1 + (top - low) - w for w in fx.weights]
    n = fx.n
    arcs = [(a, b, Fraction(shifted[k]), k) for k, (a, b) in enumerate(zip(fx.src, fx.tgt)) if a != b]
    ids = trees_definition_oracle.chu_liu_edmonds(n + 1, arcs + [(n, v, Fraction(0), -1 - v) for v in range(n)], n)[1]
    return [math.fsum(top + 1 + (top - low) - shifted[k] for k in ids if k >= 0)]


@rule("igraph_symmetrize", "documentation")
def igraph_symmetrize(fx, e):
    """igraph's as_undirected on the matrix of summed weights without its diagonal, by the modes and the attribute
    combination its help states: only arcs that
    are present (weight not 0) are combined. `max` keeps a pair with either arc at the larger weight
    present, `min` (mode mutual) a pair with both arcs at the smaller."""
    method = base_params(e)["method"]
    a = spectral_definition_oracle.adjacency(fx, True, "ignore")
    out = []
    for i in range(fx.n):
        for j in range(i + 1, fx.n):
            ws = [float(x) for x in (a[i, j], a[j, i]) if x != 0]
            if len(ws) == 2 or (ws and method == "max"):
                out.append((i, j, max(ws) if method == "max" else min(ws)))
    return out


@rule("no_single_nodes", "output")
def no_single_nodes(fx, e):
    """The sets of the entry without those of one node (graph-tool's maximal cliques, fitted to its output)."""
    x = evaluated(fx, {"of": e["of"]})
    return None if x is None else [s for s in x if len(s) > 1]


@rule("graspologic_modularity", "output")
def graspologic_modularity(fx, e):
    """Fitted to its output: graspologic-native adds an undirected loop's weight once to its group's internal weight and
    twice to the node's degree: modularity less the loops' share w / 2m of the internal weight, where every edge weighs 1
    in an entry that reads no weights."""
    x = evaluated(fx, {"of": e["of"]})
    edges = edges_of(fx) if base_params(e).get("weighted") else [(a, b, 1.0) for a, b, _w in edges_of(fx)]
    total = 2 * math.fsum(w for _a, _b, w in edges)
    if x is None or not total or fx.directed:
        return x
    return [float(x[0]) - math.fsum(w for a, b, w in edges if a == b) / total]


@rule("networkit_modularity", "source")
def networkit_modularity(fx, e):
    """NetworKit's Modularity::getQuality (networkit/cpp/community/Modularity.cpp, MIT): the coverage
    less the sum over groups of (volume / 2m)^2, where a node adds to its group's volume
    G.weightedDegree(v) + G.weight(v, v): every undirected loop counts once in the total, in the
    internal weight and in the degree, and the weight of one loop of the node, the first, is added
    again. With one loop per node that is Newman's degree, with several the others count once only.
    Without edge weight the tool raises ('Modularity is undefined for graphs without edges'): no
    value. A directed graph is put into the same formula with out-degrees for the volumes (F233)."""
    p = base_params(e)
    edges = edges_of(fx) if p.get("weighted") else [(a, b, 1.0) for a, b, _w in edges_of(fx)]
    total = math.fsum(w for _a, _b, w in edges)
    if not total:
        return unit.nothing("no weight: NetworKit stops")  # the tool raises
    label = [3 * v // fx.n for v in range(fx.n)]          # partition blocks3
    volume, first = [[] for _ in range(3)], set()
    for a, b, w in edges:
        volume[label[a]].append(w)
        if a not in first if a == b else not fx.directed:
            volume[label[b]].append(w)
        if a == b:
            first.add(a)
    inside = math.fsum(w for a, b, w in edges if label[a] == label[b])
    return [inside / total - math.fsum((math.fsum(v) / (2 * total)) ** 2 for v in volume)]


@rule("igraph_pairs_whole", "output")
def igraph_pairs_whole(fx, e):
    """igraph's cluster_leading_eigen started from one community, fitted to its output: Newman's
    division, but a community of two nodes is never divided (F110)."""
    try:
        return groups_definition_oracle.leading_eigen(fx, e.get("weighted", False), "modularity", smallest=3)
    except groups_definition_oracle.Degenerate:
        return unit.nothing("a leading eigenvector that is not unique splits the network")


@rule("networkit_diameter", "output")
def networkit_diameter(fx, e):
    """NetworKit's exact weighted diameter (finding F140), fitted to its output: the largest finite
    distance as a Dijkstra search from each source sums it in double precision (d(v) the least
    d(u) + w over the arcs into v, which no order of the search changes, since adding a weight in
    doubles keeps order), cut to a whole number. A path of lengths 0.7, 0.6, 0.7 sums to
    1.9999999999999998 from either end and is returned as 1, where the exact 2 would be 2."""
    x = evaluated(fx, {"of": e["of"]})
    if not x or not math.isfinite(x[0]):
        return x
    near = [{} for _ in range(fx.n)]
    for a, b, w in edges_of(fx):
        if a != b:
            for u, v in [(a, b)] if fx.directed else [(a, b), (b, a)]:
                near[u][v] = min(float(w), near[u].get(v, math.inf))
    far = 0.0
    for s in range(fx.n):
        dist, heap = {s: 0.0}, [(0.0, s)]
        while heap:
            d, u = heapq.heappop(heap)
            if d > dist[u]:
                continue
            for v, w in near[u].items():
                if v not in dist or d + w < dist[v]:
                    dist[v] = d + w
                    heapq.heappush(heap, (d + w, v))
        far = max(far, max(dist.values()))
    return [float(math.floor(far))]


@rule("networkx_ppr", "source")
def networkx_ppr(fx, e):
    """NetworkX's personalized PageRank (algorithms/link_analysis/pagerank_alg.py, BSD) of the entry (restart 2 at node 0, 1 at node n - 1; the rank
    of a node without out-links goes to the restart): the linear system on the network with an
    undirected loop counted once, as NetworkX's adjacency holds it."""
    p, n = base_params(e), fx.n
    a = spectral_definition_oracle.adjacency(fx, p.get("weighted", False), "once")
    y = np.zeros(n)
    y[0], y[n - 1] = 2.0, 1.0              # one node: the later entry of the restart dict
    y /= y.sum()
    out = a.sum(axis=1)
    has = out > 0
    pt = np.tile(y, (n, 1))
    pt[has] = a[has] / out[has, None]
    d = 1.0 - float(p["alpha"])
    return [float(v) for v in np.linalg.solve(np.eye(n) - d * pt.T, (1 - d) * y)]


@rule("networkit_pagerank", "source")
def networkit_pagerank(fx, e):
    """NetworKit (networkit/cpp/centrality/PageRank.cpp, MIT) spreads the rank of a node without out-links on a directed graph only, whatever
    distributeSinks says (its iteration: x <- d P^T x + (1 - d) / n, plus the rank of the sinks when
    directed): on an undirected graph the rank of a node without edges is lost, and the scores sum
    to less than 1 (F068). An undirected loop counts once."""
    p = base_params(e)
    n = fx.n
    a = spectral_definition_oracle.adjacency(fx, p.get("weighted", False), "once")
    out = a.sum(axis=1)
    if fx.directed or not n or (out > 0).all():
        return evaluated(fx, {"of": e["of"], "with": {"loops": "once"}})
    has = out > 0
    pt = np.zeros((n, n))
    pt[has] = a[has] / out[has, None]
    d = float(p["damping"])
    return [float(v) for v in np.linalg.solve(np.eye(n) - d * pt.T, np.full(n, (1 - d) / n))]


KATZ_STEPS, KATZ_CYCLE = 10_000, 8     # steps followed; iterates remembered, to see a cycle of up to so many


@rule("networkit_katz", "source")
def networkit_katz(fx, e):
    """NetworKit (networkit/cpp/centrality/KatzCentrality.cpp, MIT) iterates x <- alpha A^T (x + 1) + beta from all ones, so
    its scores head for x = alpha A^T x + beta + alpha s with s the in-strengths, not for x = alpha A^T x + beta (F063).
    It stops when the lengths of two successive iterates differ by at most tol = 1e-15: with weights of 1e5 in the network
    a small score still on its way no longer shows in the length, and stays as it is. Unit norm, beta 1, alpha as in the entry.

    Above a length of 8 two doubles lie further apart than tol, and only equal lengths stop it. With no weight below 0
    they come: the first step lowers no score, and sums and products of such numbers, rounded, keep their order, so no score
    ever falls; they are bounded, and stand still after finitely many steps (some fifty, as alpha halves the error each time).
    An iterate that comes back otherwise repeats for ever, in its last digits: the reading ends there."""
    p = base_params(e)
    if not fx.n:
        return []
    a = spectral_definition_oracle.adjacency(fx, p.get("weighted", False), "once")
    alpha = spectral_definition_oracle.relative(p, "alpha", a)
    to, start = np.nonzero(a.T)
    w = a[start, to] * alpha
    x, length, last = np.ones(fx.n), 0.0, []
    for _ in range(KATZ_STEPS):
        x = np.bincount(to, w * (1 + x[start]), fx.n) + 1.0
        before, length = length, math.sqrt(sum((x * x).tolist()))
        if abs(length - before) <= 1e-15 or any(np.array_equal(x, y) for y in last):
            return [float(v) for v in x / length]
        last = [*last[1 - KATZ_CYCLE:], x]
    raise unit.Declined(f"NetworKit's iteration has not come to rest in {KATZ_STEPS} steps")


@rule("networkit_eigenvector", "source")
def networkit_eigenvector(fx, e):
    """NetworKit's power iteration (networkit/cpp/centrality/EigenvectorCentrality.cpp, MIT) from all ones, stopped when the lengths of two successive
    iterates differ by at most tol = 1e-9 (its default): the vector itself may still move, and on a
    bipartite graph it goes on alternating between two vectors, neither of them the eigenvector
    (F064). An undirected loop counts once. Largest entry 1; on a graph without edges the unit
    vector it starts from."""
    p = base_params(e)
    if fx.directed or not fx.n:
        return None
    a = spectral_definition_oracle.adjacency(fx, p.get("weighted", False), "once")
    if not a.any():
        return [1.0] * fx.n
    x, last = np.ones(fx.n), 0.0
    for _ in range(1_000_000):
        x = a @ x
        length = float(np.linalg.norm(x))
        x = x / length
        if abs(length - last) <= 1e-9:
            return [float(v) for v in np.abs(x) / np.abs(x).max()]
        last = length
    return unit.nothing("the iteration has not come to rest")


@rule("networkit_assortativity", "source")
def networkit_assortativity(fx, e):
    """NetworKit's Assortativity (networkit/cpp/correlation/Assortativity.cpp, MIT) on the degrees: the Pearson correlation over the edges as stored,
    each read once, from the end with the larger node number to the other. An undirected edge has no
    first end, so the value changes when the nodes are numbered in another way (F230)."""
    if fx.directed:
        return None
    out, _inc, _total = spectral_definition_oracle.degrees(fx, False)
    xs = [(Fraction(out[max(a, b)]), Fraction(out[min(a, b)])) for a, b in zip(fx.src, fx.tgt)]
    m = len(xs)
    if not m:
        return [math.nan]
    mx, my = sum(x for x, _ in xs) / m, sum(y for _, y in xs) / m
    top = sum((x - mx) * (y - my) for x, y in xs)
    var = sum((x - mx) ** 2 for x, _ in xs) * sum((y - my) ** 2 for _, y in xs)
    return [float(top) / math.sqrt(var) if var else math.nan]


@rule("networkit_laplacian", "source")
def networkit_laplacian(fx, e):
    """NetworKit's LaplacianCentrality (networkit/cpp/centrality/LaplacianCentrality.cpp, MIT) adds, for a node i of strength x_i (a loop counted once),
    x_i^2 and for every edge to j, one by one, 2 w^2 + x_j^2 - (x_j - w)^2; a loop is taken as an
    edge to i itself. On a simple graph that is the loss of Laplacian energy when i goes; with a
    loop or a parallel edge it is the loss of no matrix (F231). Normalized by the energy it finds,
    the sum of x_i^2, of 2 w^2 over the edges and of w^2 over the loops."""
    p = base_params(e)
    if fx.directed:
        return None
    edges = edges_of(fx) if p.get("weighted") else [(a, b, 1.0) for a, b, _w in edges_of(fx)]
    x = [0.0] * fx.n
    for a, b, w in edges:
        x[a] += w
        if a != b:
            x[b] += w
    out = [v * v for v in x]
    for a, b, w in edges:
        for i, j in ([(a, b)] if a == b else [(a, b), (b, a)]):
            out[i] += 2 * w * w + x[j] ** 2 - (x[j] - w) ** 2
    if p.get("normalized", True):
        energy = math.fsum(v * v for v in x) + math.fsum((1 if a == b else 2) * w * w for a, b, w in edges)
        out = [v / energy if energy else math.nan for v in out]
    return out


@rule("graphblas_directed_clustering", "source")
def graphblas_directed_clustering(fx, e):
    """graphblas-algorithms' clustering_directed (algorithms/cluster.py, Apache-2.0) on a DiGraph
    (parallel arcs as one, their weights summed): of Fagiolo's triangle products, the ones that start from the
    transposed matrix keep its diagonal, so a loop stands for a side of a triangle (finding F106);
    the degrees leave loops out. 0 where no triangle is counted, one of weight 0 being counted; a
    loop counted at a node without two neighbours is divided by 0 (infinite, or NaN at weight 0).
    With weights and no arc between two nodes (loops alone, or no arc at all) the tool raises
    (GrB_EMPTY_OBJECT: the largest weight of an empty matrix; finding F245): no value."""
    if not fx.directed:
        return None
    weighted = base_params(e).get("weighted", False)
    g = STEPS["sum_edges"](fx)
    n = g.n
    full, tie = np.zeros((n, n)), np.zeros((n, n), dtype=bool)
    for a, b, w in edges_of(g):
        full[a, b] = w if weighted else 1.0
        tie[a, b] = True
    off = tie & ~np.eye(n, dtype=bool)
    if weighted and not off.any():
        return unit.nothing("no tie between two nodes: the backend stops")  # the tool raises
    if weighted:
        full = np.cbrt(full / full[off].max())
    a, at = np.where(off, full, 0.0), full.T

    def triangles(a, at):
        c, d, x = ((m @ r) * a for m, r in ((a, a.T), (at, a.T), (at, at.T)))
        return c.sum(axis=1) + c.sum(axis=0) + d.sum(axis=1) + x.sum(axis=0)

    tri, held = triangles(a, at), triangles(off.astype(float), tie.T.astype(float))
    deg = off.sum(axis=0) + off.sum(axis=1)
    pairs = deg * (deg - 1) - 2 * (off & off.T).sum(axis=1)
    return [0.0 if not h else float(t / k) if k else math.copysign(math.inf, t) if t else math.nan
            for t, h, k in zip(tri, held, pairs)]


@rule("graphblas_square_clustering", "source")
def graphblas_square_clustering(fx, e):
    """graphblas-algorithms' square_clustering (algorithms/cluster.py, Apache-2.0) on the simple graph
    with its loops, which the tool leaves in the matrix and in the degrees: squares over
    sum of the neighbours' degrees * (d - 1) - d (d - 1) - triangles - squares, infinite where that is 0."""
    if fx.directed:
        return None
    n = fx.n
    a = np.zeros((n, n), dtype=np.int64)
    for s, t in zip(fx.src, fx.tgt):
        a[s, t] = a[t, s] = 1
    deg = a.sum(axis=1)
    p2 = a @ a
    np.fill_diagonal(p2, 0)
    squares = (p2 * (p2 - 1)).sum(axis=1) // 2
    under = (a @ deg) * (deg - 1) - deg * (deg - 1) - (p2 * a).sum(axis=1) - squares
    return [(float(Fraction(int(q), int(u))) if u else math.inf) if q else 0.0 for q, u in zip(squares, under)]


@rule("sna_quantile", "documentation")
def sna_quantile(fx, e):
    """sna's event2dichot(method = "quantile", leq = FALSE) on the matrix of summed weights: the cells
    strictly above the (1 - value) quantile of every cell, the diagonal and the absent ties
    included; R's default quantile (linear interpolation)."""
    m = spectral_definition_oracle.adjacency(fx, fx.weighted, "once")
    if not m.size:
        return None
    cut = np.quantile(m, 1 - base_params(e)["value"])
    return [(i, j) for i in range(fx.n) for j in range(0 if fx.directed else i, fx.n) if m[i, j] > cut]


def version() -> str:
    return DEFINITION_VERSION


GENERATED_LIMIT = 20     # seconds per cell on the graphs of a fuzz run (a graph has 180 s in all)


# ------------------------------------------------ rules in place of a one-sided bound

def both_ways(fx, weighted=False):
    """z[i][j]: the edges from i to j (or their weights), an undirected edge both ways and its loop once."""
    z = [[0] * fx.n for _ in range(fx.n)]
    for a, b, w in edges_of(fx):
        w = Fraction(w) if weighted else 1
        z[a][b] += w
        if not fx.directed and a != b:
            z[b][a] += w
    return z


@rule("manynet_effective_size", "output")
def manynet_effective_size(fx, e):
    """manynet's effective size, fitted to its output: with z_j the parallel ties from the node to contact j, k
    contacts (itself, where it has a loop) and d_j the contacts that j has a tie to, k - sum over the
    other contacts of z_j^2 d_j / (sum_q z_q max_q z_q); no value without a tie out."""
    z, out = both_ways(fx), []
    for i, row in enumerate(z):
        near = [j for j, x in enumerate(row) if x]
        redundant = sum(row[j] ** 2 * sum(1 for q in near if z[j][q]) for j in near if j != i)
        out.append(float(len(near) - Fraction(redundant, sum(row) * max(row))) if near else math.nan)
    return out


@rule("manynet_efficiency", "output")
def manynet_efficiency(fx, e):
    """manynet's efficiency, fitted to its output: its effective size over the total degree, the parallel ties out of
    and into the node counted, a loop twice."""
    total = [0] * fx.n
    for a, b in zip(fx.src, fx.tgt):
        total[a] += 1
        total[b] += 1
    return [x / t if t else math.nan for x, t in zip(manynet_effective_size(fx, e), total)]


@rule("homophily_assortativity", "output")
def homophily_assortativity(fx, e):
    """homophily's degree assortativity, fitted to its output: the correlation over all arcs, an undirected edge both
    ways and so a loop twice, of degrees that are sums of the adjacency matrix, where a loop is 1."""
    ends = list(zip(fx.src, fx.tgt))
    out, into = [0] * fx.n, [0] * fx.n
    for a, b in ends if fx.directed else ends + [(b, a) for a, b in ends if a != b]:
        out[a] += 1
        into[b] += 1
    pairs = [(out[a], into[b]) for a, b in (ends if fx.directed else ends + [(b, a) for a, b in ends])]
    m, x, y = len(pairs), sum(p for p, _ in pairs), sum(q for _, q in pairs)
    xx, yy, xy = (m * sum(t) - u for t, u in (((p * p for p, _ in pairs), x * x), ((q * q for _, q in pairs), y * y),
                                              ((p * q for p, q in pairs), x * y)))
    return [xy / math.sqrt(xx * yy) if xx and yy else math.nan]


@rule("sna_lubness", "output")
def sna_lubness(fx, e):
    """sna's least upper boundedness, fitted to its output (F260): a pair of one weak component is no violation where
    one of its upper bounds reaches every other upper bound, the most distant one, where sna's help
    page asks for one that every other reaches."""
    n = fx.n
    down = [1 << v for v in range(n)]                 # the nodes v reaches, as bits
    for a, b in descriptive_more_definition_oracle.arcs_of(fx):
        down[a] |= 1 << b
    for k in range(n):
        for i in range(n):
            if down[i] >> k & 1:
                down[i] |= down[k]
    up = [sum(1 << k for k in range(n) if down[k] >> v & 1) for v in range(n)]
    one = {reach: v for v, reach in enumerate(down)}  # nodes that reach the same set reach each other
    violations, most, known = 0, 0, {}
    for comp in descriptive_more_definition_oracle.weak_components(fx):
        if len(comp) < 3:
            continue
        most += (len(comp) - 1) * (len(comp) - 2) // 2
        for i, j in combinations(comp, 2):
            bounds = up[i] & up[j]
            if bounds not in known:
                known[bounds] = not any(bounds >> v & 1 and reach & bounds == bounds for reach, v in one.items())
            violations += known[bounds]
    return [float(1 - Fraction(violations, most)) if most else math.nan]


@rule("blockmodeling_sedist", "output")
def blockmodeling_sedist(fx, e):
    """blockmodeling's sedist, fitted to its output: the squared distance of the definition plus 2 (a_ij - a_ji)^2,
    the two nodes' ties to each other compared with each other in the row and in the column."""
    n, weighted = fx.n, bool(base_params(e).get("weighted"))
    a = np.array([[float(x) for x in r] for r in positions_definition_oracle.tie_matrix(fx, weighted)]).reshape(n, n)
    if not weighted:
        a = (a != 0).astype(float)
    profiles, out = np.hstack([a, a.T]), []
    for i in range(n):
        square = (profiles - profiles[i]) ** 2
        for j in range(n):
            square[j, [i, j, n + i, n + j]] = 0
        out.append(tuple(float(x) for x in np.sqrt(square.sum(axis=1) + 2 * (a[i] - a[:, i]) ** 2)))
    return out


@rule("homophily_shares", "output")
def homophily_shares(fx, e):
    """The shares from homophily's mixing matrix, fitted to its output: a loop is an internal tie at both its ends."""
    groups = spectral_definition_oracle.rule(base_params(e)["groups"], fx.n)
    out = []
    for c in sorted(set(groups)):
        ends = [groups[b] == c for s, t in zip(fx.src, fx.tgt) for a, b in ((s, t), (t, s)) if groups[a] == c]
        size, inside = groups.count(c), sum(ends)
        out.append((float(size), float(inside), float(len(ends) - inside), inside / len(ends) if ends else math.nan,
                    (size - 1) / (fx.n - 1) if fx.n > 1 else math.nan))
    return out


@rule("gephi_harmonic", "output")
def gephi_harmonic(fx, e):
    """Gephi's harmonic closeness, fitted to its output: the sum of 1 / distance over the number of nodes the node
    reaches, 0 where it reaches none."""
    to = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        to[a].add(b)
        if not fx.directed:
            to[b].add(a)
    out = []
    for s in range(fx.n):
        dist, queue = {s: 0}, [s]
        for v in queue:
            for u in to[v]:
                if u not in dist:
                    dist[u] = dist[v] + 1
                    queue.append(u)
        out.append(math.fsum(1 / d for d in dist.values() if d) / (len(dist) - 1) if len(dist) > 1 else 0.0)
    return out


@rule("gephi_clustering", "output")
def gephi_clustering(fx, e):
    """Gephi's local clustering on a network with loops, fitted to its output (F204): a node with a loop has itself
    as one more neighbour, so its triangles are over k (k + 1) / 2 pairs for k others. The triangle of
    itself, itself and a neighbour is counted for the neighbours outside a set H, and for none where
    the node is in H: the floor(sqrt n) nodes with the most neighbours, itself among them, the lower
    number first. The average is over the nodes with two neighbours or more, itself among them."""
    near = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        near[a].add(b)
        near[b].add(a)
    top = set(sorted(range(fx.n), key=lambda v: (-len(near[v]), v))[:math.isqrt(fx.n)])
    counts, values = [], []
    for v in range(fx.n):
        others = near[v] - {v}
        k = len(near[v])
        t = sum(len(near[u] & others - {u}) for u in others) // 2
        if v in near[v] and v not in top:
            t += len(others - top)
        counts.append(t)
        values.append(2 * t / (k * (k - 1)) if k > 1 else 0.0)
    fn = base_params(e)["fn"]
    if fn == "nxo_triangles":
        return counts
    if fn != "average_clustering":
        return values
    some = [x for x, k in zip(values, map(len, near)) if k > 1]
    return [math.fsum(some) / len(some) if some else math.nan]


@rule("networkx_kl", "source")
def networkx_kl(fx, e):
    """NetworkX's kl_connected_subgraph (its source, BSD; F097) with k = 2 and l = 2, 3: an edge of the simple graph
    stays where, the edge itself taken away, the graph still holds a path between its ends (l = 2),
    and a second one after a shortest such path is taken away too (l = 3), of any length. Which
    shortest path is taken can decide l = 3: here the first in the order of the node numbers."""
    edges = sorted({pair(fx, a, b) for a, b in zip(fx.src, fx.tgt) if a != b})
    to = [[] for _ in range(fx.n)]
    for a, b in edges:
        to[a].append(b)
        if not fx.directed:
            to[b].append(a)
    to = [sorted(x) for x in to]

    def path(a, b, gone):
        before, queue = {a: None}, [a]
        for v in queue:
            for u in to[v]:
                if u in before or pair(fx, v, u) in gone:
                    continue
                before[u] = v
                queue.append(u)
                if u == b:
                    steps = set()
                    while before[u] is not None:
                        steps.add(pair(fx, before[u], u))
                        u = before[u]
                    return steps
        return None

    out = []
    for a, b in edges:
        first = path(a, b, {(a, b)})
        second = path(a, b, {(a, b)} | first) if first else None
        out.append((int(first is not None), int(second is not None)))
    return out


@rule("cdlib_modularity", "output")
def cdlib_modularity(fx, e):
    """cdlib's newman_girvan_modularity, fitted to its output: parallel edges inside a group count once, in the edge
    total and the degrees each of them does."""
    m = len(fx.src)
    if not m:
        return unit.nothing("no edge: cdlib divides by their number")
    group = [3 * v // fx.n for v in range(fx.n)]      # partition blocks3
    volume = [0, 0, 0]
    for a, b in zip(fx.src, fx.tgt):
        volume[group[a]] += 1
        volume[group[b]] += 1
    inside = len({pair(fx, a, b) for a, b in zip(fx.src, fx.tgt) if group[a] == group[b]})
    return [float(Fraction(inside, m) - sum(Fraction(v, 2 * m) ** 2 for v in volume))]


@rule("igraph_constraint", "output")
def igraph_constraint(fx, e):
    """igraph's weighted constraint, fitted to its output: Burt's formula with a neighbour joined only by ties of
    weight 0 kept as a contact, and 0 for a node whose only ties are loops. A node whose ties all weigh 0 has shares 0 / 0,
    and so no number (nan) goes to every node joined to it and to a contact of it."""
    n, loop, z = fx.n, {s for s, t in zip(fx.src, fx.tgt) if s == t}, tie_rows(fx, True)
    contacts = [set(r) for r in z]
    total, out = [sum(r.values()) for r in z], []
    through = over_totals(z, total)
    for i in range(n):
        if not contacts[i] or not total[i]:
            out.append(0.0 if i in loop and not contacts[i] else math.nan)
            continue
        if any(not total[q] and contacts[q] & contacts[i] for q in contacts[i]):
            out.append(math.nan)
            continue
        if any(z[i][q] and not total[q] and contacts[i] != {q} for q in contacts[i]):
            raise ZeroDivisionError
        out.append(float(sum((Fraction(z[i][j] + through[i][j]) / total[i]) ** 2 for j in contacts[i])))
    return out


@rule("backbone_disparity_kept", "output")
def backbone_disparity_kept(fx, e):
    """backbone's disparity filter, fitted to its output: the loops and ties of weight 0 dropped and parallel ties summed, a
    pair is kept where (1 - w / s)^(k - 1) at one of its ends, computed in doubles, is below alpha. 1 - 0.8 is
    0.19999999999999996 there and kept at 0.2, which the exact 1/5 is not below."""
    alpha, tie = base_params(e)["alpha"], {}
    for a, b, w in edges_of(fx):
        if a != b:
            tie[pair(fx, a, b)] = tie.get(pair(fx, a, b), 0.0) + w
    held = [[w for k, w in tie.items() if v in k and w] for v in range(fx.n)]
    kept = {k for k, w in tie.items() if w and min((1 - w / math.fsum(held[v])) ** (len(held[v]) - 1) for v in k) < alpha}
    return [float(pair(fx, a, b) in kept) for a, b in zip(fx.src, fx.tgt)]
@rule("sna_information", "documentation")
def sna_information(fx, e):
    """sna's infocent, as its help page states it: Stephenson and Zelen's formula on the nodes that have a tie, but with the
    number of all nodes as the divisor of the last term; 0 for the others. A directed network is read as the 0/1
    matrix of the pairs joined by a tie of non-zero weight, unless its matrix of tie values (sums in doubles) is
    symmetric: then, as an undirected one, with its tie values. No value where the ties leave more than one component:
    the matrix is singular, and sna returns rounding."""
    n, tie = fx.n, {}
    for s, t, w in zip(fx.src, fx.tgt, fx.weights):
        if s != t:
            tie[min(s, t), max(s, t)] = tie.get((min(s, t), max(s, t)), Fraction(0)) + Fraction(repr(float(w)))
    if fx.directed:
        arcs = {}
        for s, t, w in zip(fx.src, fx.tgt, fx.weights):
            if s != t:
                arcs[s, t] = arcs.get((s, t), 0.0) + w
        even = all(arcs.get((t, s), 0.0) == w for (s, t), w in arcs.items())
        tie = {(min(p), max(p)): Fraction(w) if even else Fraction(1) for p, w in arcs.items() if w}
    tie = {p: w for p, w in tie.items() if w}
    kept = sorted({v for p in tie for v in p})
    if not kept:
        return [0.0] * n
    at, group = {v: i for i, v in enumerate(kept)}, list(range(len(kept)))
    for (s, t) in tie:
        a, b = group[at[s]], group[at[t]]
        group = [a if x == b else x for x in group]
    if len(set(group)) > 1:
        return [math.nan if v in at else 0.0 for v in range(n)]
    k = len(kept)
    diag = roles_definition_oracle.exact_inverse_diagonal({(at[s], at[t]): float(w) for (s, t), w in tie.items()}, k)
    if diag is None:            # tie values so far apart that no inverse in doubles is near enough to begin with
        if min(tie.values()) < 0:
            return unit.nothing("the inverse is not determined in double precision")
        m = np.zeros((k, k))
        for (s, t), w in tie.items():
            m[at[s], at[t]] = m[at[t], at[s]] = float(w)
        # from the sums S of the resistances from a node: C_ii = 1 / k^2 + (S_i - T0) / k, T0 = sum of all S / 2 k
        far = [Fraction(float(x)) for x in laplacian.resistances(m).sum(axis=1)]
        least = sum(far) / (2 * k)
        diag = [Fraction(1, k * k) + (x - least) / k for x in far]
    # every row of the inverse adds up to 1 / k
    return [float(1 / (diag[at[v]] + (sum(diag) - Fraction(2, k)) / n)) if v in at else 0.0 for v in range(n)]


@rule("tnet_strength", "output")
def tnet_strength(fx, e):
    """tnet's strength, fitted to its output: loops and ties of weight 0 dropped. tnet lists the nodes up to the last one
    that has a tie: 0 for a node before it without a tie, no row and so no value (nan) for the nodes after it."""
    ties = [[] for _ in range(fx.n)]
    for a, b, w in edges_of(fx):
        if a != b and w:
            ties[a].append(w)
            ties[b].append(w)
    last = max((v for v, x in enumerate(ties) if x), default=-1)
    return [math.fsum(x) if v <= last else math.nan for v, x in enumerate(ties)]


@rule("remstats_recency_ties", "output")
def remstats_recency_ties(fx, e):
    """remstats' recency of the dyad with simultaneous events, fitted to its output (F092): the events of the first time
    point are left out of the history."""
    spec = dict(base_params(e), _n=fx.n)
    stream = rem_definition_oracle.event_stream(fx, ties=True)
    if not stream[2]:
        raise unit.Declined("no tie between two nodes, so no event")
    late = [i for i, t in enumerate(stream[2]) if t != stream[2][0]]
    kept = [np.asarray([column[i] for i in late], dtype=kind)
            for column, kind in zip(stream, (int, int, float, float, None))]
    spec["_arrays"] = tuple(kept)
    off, out, now = ~np.eye(fx.n, dtype=bool), [], None
    for s, r, t in zip(*stream[:3]):        # in the order of time: the matrix of one time point is held, not of all
        if t != now:
            m = rem_definition_oracle.recency(rem_definition_oracle.history(kept, t, spec)[2], t)
            now, total, squares = t, m[off].sum(), (m[off] ** 2).sum()
        out.append((m[s, r], total, squares))
    return out


@rule("neighbour_set_flow", "source")
def neighbour_set_flow(fx, e):
    """NetworkX's edge_disjoint_paths builds its network of unit capacities from the neighbour sets, so parallel
    edges are one (connectivity/utils.py, BSD): the largest flow from node 0 to node n - 1 with capacity 1 per
    joined pair, by augmenting paths. The definition enumerates cuts and stops at 12 nodes; this does not."""
    if fx.n < 2:
        return [common.NA]
    cap = [{} for _ in range(fx.n)]
    for a, b, _w in edges_of(fx):
        if a != b:
            cap[a][b] = Fraction(1)
            if not fx.directed:
                cap[b][a] = Fraction(1)
    return [float(resilience_definition_oracle.max_flow(cap, 0, fx.n - 1))]


@rule("networkx_hits", "source")
def networkx_hits(fx, e):
    """NetworkX's hits (algorithms/link_analysis/hits_alg.py, BSD) by its power iteration: from hubs 1/n, each step
    takes a = A^T h and h = A a, h over its largest element, until h moves by less than 1e-8 in sum, in
    at most 100 steps (no value beyond). Where the two leading singular values are equal or close, that
    is a mixture of their vectors (F138); an undirected loop counts once."""
    p = base_params(e)
    a = spectral_definition_oracle.adjacency(fx, p.get("weighted", False), "once")
    h = np.full(fx.n, 1.0 / fx.n)
    for _ in range(100):
        last, auth = h, a.T @ h
        h = a @ auth
        if not h.max():
            return unit.nothing("no weight along the ties: nothing to scale by")
        h = h / h.max()
        if np.abs(h - last).sum() < 1e-8:
            break
    else:
        return unit.nothing("the iteration has not come to rest")
    auth = auth / auth.max()
    if p.get("normalized", True):
        h, auth = h / h.sum(), auth / auth.sum()
    return [float(v) for v in np.concatenate([h, auth])]


def cell(variant, spec, fx):
    """A graph without nodes, one the reading or the entry it reads declares undefined, and one on
    which a tool's formula divides by 0 have no value."""
    e = spec["params"]
    if not fx.n or unit.declared_undefined(spec["oracles"][ORACLE], fx):
        return None
    ignored = e.get("with", {}).get("loops") == "ignore"
    if "edgeless" in e and all(ignored and a == b for a, b in zip(fx.src, fx.tgt)):
        return [float(e["edgeless"])] * fx.n
    if "rule" not in e:
        values = in_time(evaluated, fx, e)
        if "no_value" in e and values:
            return [float(e["no_value"]) if x != x else x for x in values]
        return values
    try:
        return in_time(RULES[e["rule"]], fx, e)
    except ZeroDivisionError:
        return unit.nothing("the tool's formula divides by 0")


def in_time(f, fx, e):
    """f(fx, e). On a generated graph within GENERATED_LIMIT, or None: a dense one would take the
    graph's whole time and lose every other reading of it (the pair then stays undecided)."""
    if common.FIXTURES == common.HERE / "fixtures":
        return f(fx, e)
    try:
        with cell_limit.limit(GENERATED_LIMIT):
            return f(fx, e)
    except cell_limit.TimeLimit:
        return unit.nothing("the time limit of a reading on a generated network")


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
