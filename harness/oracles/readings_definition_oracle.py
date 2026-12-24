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

    python3 oracles/readings_definition_oracle.py
"""

from __future__ import annotations

import heapq
import math
import sys
import zlib
from dataclasses import replace
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import cell_limit  # noqa: E402
import common  # noqa: E402
import unit  # noqa: E402
from common import DEFINITION_VERSION  # noqa: E402
# The definition oracles the readings evaluate. Imported by name, so that a change of one of them
# reruns this script (run_oracles.py local_modules).
import approx_centrality_definition_oracle  # noqa: E402
import assortativity_definition_oracle  # noqa: E402
import backbone_definition_oracle  # noqa: E402
import blockmodels_definition_oracle  # noqa: E402
import centrality_extra_definition_oracle  # noqa: E402
import communities_definition_oracle  # noqa: E402
import core_definition_oracle  # noqa: E402
import cores_definition_oracle  # noqa: E402
import cycles_definition_oracle  # noqa: E402
import descriptive_definition_oracle  # noqa: E402
import descriptive_more_definition_oracle  # noqa: E402
import eigenvectors_definition_oracle  # noqa: E402
import graph_matrices_definition_oracle  # noqa: E402
import groups_definition_oracle  # noqa: E402
import matching_definition_oracle  # noqa: E402
import nx_order_definition_oracle  # noqa: E402
import nx_shims_definition_oracle  # noqa: E402
import positions_definition_oracle  # noqa: E402
import random_walks_definition_oracle  # noqa: E402
import resilience_definition_oracle  # noqa: E402
import roles_definition_oracle  # noqa: E402
import spectral_definition_oracle  # noqa: E402
import subgroups_definition_oracle  # noqa: E402
import topography_definition_oracle  # noqa: E402
import trees_definition_oracle  # noqa: E402

ORACLE = "definition"
AREA = "readings"

UNITS = {
    "approx_centrality": approx_centrality_definition_oracle,
    "assortativity": assortativity_definition_oracle,
    "backbone": backbone_definition_oracle,
    "blockmodels": blockmodels_definition_oracle,
    "centrality_extra": centrality_extra_definition_oracle,
    "communities": communities_definition_oracle,
    "core": core_definition_oracle,
    "cores": cores_definition_oracle,
    "cycles": cycles_definition_oracle,
    "descriptive": descriptive_definition_oracle,
    "descriptive_more": descriptive_more_definition_oracle,
    "eigenvectors": eigenvectors_definition_oracle,
    "graph_matrices": graph_matrices_definition_oracle,
    "groups": groups_definition_oracle,
    "matching": matching_definition_oracle,
    "nx_order": nx_order_definition_oracle,
    "nx_shims": nx_shims_definition_oracle,
    "positions": positions_definition_oracle,
    "random_walks": random_walks_definition_oracle,
    "resilience": resilience_definition_oracle,
    "roles": roles_definition_oracle,
    "spectral": spectral_definition_oracle,
    "subgroups": subgroups_definition_oracle,
    "topography": topography_definition_oracle,
    "trees": trees_definition_oracle,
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
    """Directions ignored, an arc against one already read dropped; arcs of one direction all kept."""
    seen, kept = set(), []
    for a, b, w in edges_of(fx):
        if a == b or (b, a) not in seen:
            seen.add((a, b))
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
    "reversed": lambda fx: with_edges(fx, [(b, a, w) for a, b, w in edges_of(fx)]),
    "over_smallest_weight": over_smallest,
    "half_loops": half_loops,                                  # use with weighted: true
}


@lru_cache(maxsize=None)
def entry_of(name: str):
    """(area, spec) of a manifest entry, read whatever NETORACLES_MANIFEST_ONLY narrows a run to."""
    import yaml
    for p in common.manifest_files():
        spec = (yaml.load(p.read_text(), getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}).get(name)
        if spec is not None:
            return p.stem, spec
    raise KeyError(name)


def evaluated(fx, e):
    """The definition of entry `of` on the network after the steps of `graph`, under `with`."""
    area, spec = entry_of(e["of"])
    given = fx
    for step in e.get("graph", []):
        fx = STEPS[step](fx)
    spec = dict(spec, params=dict(spec["params"], **e.get("with", {})))
    if not common.applies(spec, fx):
        return None
    values = UNITS[area].cell(e["of"], spec, fx)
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
    return [at.get(k, absent) / (keys.count(k) if how == "share" else 1) for k in keys]


# ------------------------------------------------------------ the tools' own formulas

RULES = {}


def rule(name):
    def add(f):
        RULES[name] = f
        return f
    return add


def base_params(e):
    return dict(entry_of(e["of"])[1]["params"], **e.get("with", {}))


@rule("infomap_fixed_partition")
def infomap_fixed_partition(fx, e):
    """Infomap's codelength of a given partition: the map equation with an undirected loop counted
    once in the degree and the total, and 0 where an undirected network has no link weight."""
    if not fx.directed and not (any(fx.weights) if base_params(e).get("weighted") else fx.src):
        return [0.0]
    base = fx if base_params(e).get("weighted") else STEPS["unit_weights"](fx)
    return evaluated(half_loops(base), dict(e, **{"with": {"weighted": True}}))


@rule("sknetwork_pagerank")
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
        return None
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


@rule("networkx_cd_index")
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


@rule("networkx_holes")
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
    a = [[Fraction(0)] * n for _ in range(n)]
    joined = [set() for _ in range(n)]
    for s, t, w in edges_of(fx):
        w = Fraction(w) if p["weighted"] else Fraction(1)
        joined[s].add(t)
        joined[t].add(s)
        a[s][t] += w / 2 if holes and s == t else w
        if not fx.directed and s != t:
            a[t][s] += w
    z = [[a[i][j] + a[j][i] for j in range(n)] for i in range(n)]
    total, top = [sum(r, Fraction(0)) for r in z], [max(r) for r in z]
    out = []
    for i in range(n):
        ties = sorted(joined[i])
        others = [j for j in ties if j != i]
        if (not others) if holes else (total[i] == 0 or total[i] ** 2 == 2 * z[i][i]):
            out.append(math.nan)
            continue
        share = {q: z[i][q] / total[i] for q in ties if z[i][q] != 0}
        value = Fraction(0)
        if holes:
            for j in ties:
                value += 1 - sum((x * z[j][q] / top[j] for q, x in share.items()), Fraction(0))
        else:
            for j in ties:
                if z[i][j] > 0:
                    value += (share[j] + sum((x * z[q][j] / total[q] for q, x in share.items()), Fraction(0))) ** 2
        out.append(float(value / len(others) if p["fn"] == "efficiency" else value))
    return out


@rule("sknetwork_core")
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


@rule("networkx_corona")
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


@rule("networkx_neighbours")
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
    to = [{} for _ in range(fx.n)]          # neighbour: weight of the edge
    for a, b, w in edges_of(fx):
        w = Fraction(1) if plain else Fraction(w)
        if not fx.directed or "out" in src:
            to[a][b] = w
        if not fx.directed or src == "in":
            to[b][a] = w
    if fx.directed and not conn and src == "in+out":
        raise ValueError("no entry reads successors and predecessors here")
    k, strength, end = ends(fx, src, False), ends(fx, src, weighted), ends(fx, tgt, False)
    nodes = [v for v in range(fx.n) if not p.get("subset") or v % 2 == 0]
    near = {v: sum((w * end[u] for u, w in to[v].items()), Fraction(0)) for v in nodes}
    if not conn:
        return [float(near[v] / strength[v]) if strength[v] else 0.0 for v in nodes]
    top, under = {}, {}
    for v in nodes:
        top[k[v]] = top.get(k[v], 0) + near[v]
        under[k[v]] = under.get(k[v], 0) + strength[v]
    return sorted((float(x), float(top[x] / under[x] if under[x] else top[x])) for x in top)


@rule("networkx_square_clustering")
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


@rule("networkx_second_order")
def networkx_second_order(fx, e):
    """NetworkX's second_order_centrality (networkx/algorithms/second_order.py, BSD): the entry's walk,
    but where a node's degree (its loop once) is below the largest, the loop that evens it
    replaces the node's own instead of being added to it, and each row is divided by its sum."""
    a = centrality_extra_definition_oracle.adjacency(fx, bool(base_params(e).get("weighted")))
    deg = a.sum(axis=1)
    if not deg.all():
        return None                         # a node without a step to take
    for i in np.nonzero(deg < deg.max())[0]:
        a[i, i] = deg.max() - deg[i]
    walk = a / a.sum(axis=1)[:, None]
    out = []
    for i in range(fx.n):
        q = walk.copy()
        q[:, i] = 0.0
        times = np.linalg.solve(np.eye(fx.n) - q, np.ones(fx.n))
        out.append(float(np.sqrt(2 * times.sum() - fx.n * (fx.n + 1))))
    return out


@rule("igraph_bonacich")
def igraph_bonacich(fx, e):
    """igraph's power_centrality has no weights: it reads the graph as edge counts, whatever the
    weights. The oracle script passes it the exponent of the weighted entry, a fraction of the
    reciprocal of the weighted matrix's spectral radius, as a number."""
    p = base_params(e)
    sp = spectral_definition_oracle
    exponent = sp.relative(p, "exponent", sp.adjacency(fx, True, p["loops"]))
    return sp.bonacich(fx, dict(p, weighted=False, exponent=exponent))


@rule("keyplayer_distances")
def keyplayer_distances(fx, e):
    """keyplayer's reach and fragmentation (An and Liu 2016) divide 1/d by its largest value over the
    network, 1/m with m the smallest positive edge value: distances are lengths over m, m taken
    from the whole network also where a node is left out. In double precision, as the tool."""
    n = fx.n
    m = min((w for _a, _b, w in edges_of(fx) if w > 0), default=None)
    if m is None:
        return None                         # no positive length to divide by
    d = np.full((n, n), np.inf)
    for a, b, w in edges_of(fx):
        for s, t in ((a, b),) if fx.directed else ((a, b), (b, a)):
            if s != t:
                d[s, t] = min(d[s, t], w / m)

    def inverse(keep):
        """1/d over the pairs of the nodes kept, by Floyd-Warshall among them."""
        x = d[np.ix_(keep, keep)].copy()
        np.fill_diagonal(x, 0.0)
        for k in range(len(keep)):
            np.minimum(x, x[:, [k]] + x[[k], :], out=x)
        np.fill_diagonal(x, np.inf)
        return 1.0 / x

    if base_params(e)["measure"] == "distance_reach":
        r = inverse(list(range(n)))
        return [(1.0 + math.fsum(row)) / n for row in r]
    out = []
    for v in range(n):
        keep = [u for u in range(n) if u != v]
        pairs = len(keep) * (len(keep) - 1)
        out.append(1.0 - math.fsum(inverse(keep).ravel()) / pairs if pairs else math.nan)
    return out


@rule("bct_eccentricity")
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
    d = do.floyd_warshall(fx.n, do.path_arcs(fx, "out", weighted, False))
    return [max((float(x) for j, x in enumerate(row) if j != i and x is not do.INF), default=nobody)
            for i, row in enumerate(d)]


@rule("bctpy_charpath")
def bctpy_charpath(fx, e):
    """bctpy's charpath with infinite distances left out (finding F200; the tool as a black box): a
    node's longest finite distance along the arcs to another node, 1e20 (numpy's fill value of a
    masked entry) for a node that reaches nobody; the radius is the least of those, the diameter the
    largest. Weighted, the matrix of lengths holds the shortest of parallel edges, and a length of 0
    is no connection."""
    p = base_params(e)
    weighted = bool(p.get("weighted"))
    g = STEPS["no_zero_weights"](STEPS["least_edge"](fx)) if weighted else fx
    ecc = longest_finite(g, weighted, 1e20)
    return {"eccentricity": ecc, "radius": [min(ecc)], "diameter": [max(ecc)]}[p["fn"]]


@rule("gephi_pagerank")
def gephi_pagerank(fx, e):
    """Gephi's PageRank (the tool as a black box; findings F017, F105 and F205). Unweighted, a node's rank
    goes to each of its distinct neighbours, itself left out, in shares of 1 / its degree, which counts
    every parallel edge and its loops (an undirected loop twice), so the shares of the others are lost.
    Weighted, the shares are the weights over the total weight of the edges to other nodes: 0 / 0
    where that total is 0, and the rank of a node with loops alone is lost. The iteration from 1 / n
    ends at the first step in which no score grows by 1e-14 of itself, after one step where every score
    falls."""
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
    x, grew = [1.0 / g.n] * g.n, True
    while grew:
        idle = sum(r for r, t in zip(x, tied) if not t)
        y = [(1 - d) / g.n + d * idle / g.n] * g.n
        for u, v, w in share:
            y[v] += d * w * x[u]
        grew, x = any((b - a) / b >= 1e-14 for a, b in zip(x, y)), y
    return x


@rule("strict_eccentricity")
def strict_eccentricity(fx, e):
    """The eccentricity along the arcs, infinite for a node that does not reach every other one
    (Boost's all_eccentricities, whose DBL_MAX the driver writes as inf; JGraphT's GraphMeasurer);
    the radius is the least of them."""
    do = descriptive_definition_oracle
    d = do.floyd_warshall(fx.n, do.path_arcs(fx, "out", False, False))
    ecc = [math.inf if any(x is do.INF for x in row) else float(max(row)) for row in d]
    return ecc if base_params(e)["fn"] == "eccentricity" else [min(ecc)]


@rule("bct_directed_clustering")
def bct_directed_clustering(fx, e):
    """BCT's clustering_coef_wd (Fagiolo 2007) on a matrix of weights in which 0 is no connection:
    the definition on the arcs whose weight is not 0, the first of parallel arcs, its weights over
    the largest weight of the network as given."""
    g = STEPS["no_zero_weights"](STEPS["one_edge"](fx))
    if not g.src:
        return [0.0] * fx.n
    x = nx_order_definition_oracle.directed_clustering(g, True)
    return [v * max(g.weights) / max(fx.weights) for v in x]


@rule("bct_betweenness")
def bct_betweenness(fx, e):
    """BCT's betweenness_bin on the binary matrix without loops: the sum over ordered pairs, twice
    the measure's sum over unordered ones on an undirected network. Weighted (betweenness_wei), the
    matrix of lengths holds the shortest of parallel edges, and a length of 0 is no connection."""
    weighted = bool(base_params(e).get("weighted"))
    g = STEPS["least_edge" if weighted else "one_edge"](STEPS["no_loops"](fx))
    if weighted:
        g = STEPS["no_zero_weights"](g)
    x = core_definition_oracle.cell(e["of"], entry_of(e["of"])[1], g)
    return None if x is None else [v if fx.directed else 2.0 * v for v in x]


@rule("graphblas_katz")
def graphblas_katz(fx, e):
    """graphblas-algorithms' katz_centrality (Apache-2.0): the iteration x <- alpha A^T x + beta on
    sparse vectors, where beta is added only where A^T x has an entry. A node keeps an entry while
    one of its in-neighbours has one, so what is left are the nodes some closed walk leads to, and
    the others are read as 0. A holds one arc per pair, with the last weight; alpha is the oracle
    script's, from the network as given. Unit norm (0 everywhere when no entry is left)."""
    p = base_params(e)
    sp = spectral_definition_oracle
    alpha = sp.relative(p, "alpha", sp.adjacency(fx, p.get("weighted", False), "once"))
    g = STEPS["last_edge"](fx)
    a = sp.adjacency(g, p.get("weighted", False), "once")
    pattern = sp.adjacency(g, False, "once") != 0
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


@rule("fagiolo")
def fagiolo(fx, e):
    """BCT's directed coefficients (Fagiolo 2007) on the binary matrix without loops: t_i =
    (A + A^T)^3_ii / 2 over d_i (d_i - 1) - 2 b_i. The mean of t_i / that (0 where it is 0), and
    for the transitivity the ratio of the two sums."""
    a = spectral_definition_oracle.adjacency(fx, simple=True).astype(int)
    s = a + a.T
    tri = np.diagonal(s @ s @ s)
    both = np.diagonal(a @ a)
    if not fx.directed:                    # a, not a + a^T, and every ordered pair of neighbours
        tri = 2 * np.diagonal(a @ a @ a)
        d = a.sum(axis=1)
        pairs = d * (d - 1)
    else:
        d = s.sum(axis=1)
        pairs = d * (d - 1) - 2 * both
    if base_params(e)["fn"] == "transitivity":
        total = int(pairs.sum())
        return [float(Fraction(int(tri.sum()), 2 * total)) if total else math.nan]
    vals = [Fraction(int(t), 2 * int(q)) if q and t else Fraction(0) for t, q in zip(tri, pairs)]
    return [float(sum(vals) / len(vals))]


@rule("bct_assortativity")
def bct_assortativity(fx, e):
    """BCT's assortativity_bin on the binary matrix without loops: Newman's (2002) undirected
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


@rule("bct_assortativity_weighted")
def bct_assortativity_weighted(fx, e):
    """BCT's assortativity_wei on the matrix of summed weights without its diagonal: Newman's
    formula of the strengths (every tie counted) over the ties of positive weight only."""
    g = STEPS["sum_edges"](STEPS["no_loops"](fx))
    strength = spectral_definition_oracle.adjacency(g, True, "once").sum(axis=1)
    return [newman([(Fraction(float(strength[a])), Fraction(float(strength[b])))
                    for a, b, w in edges_of(g) if w > 0])]


@rule("graspologic_laplacian")
def graspologic_laplacian(fx, e):
    """graspologic's to_laplacian, form I-DAD (graspologic/utils/utils.py, MIT): D^-1/2 (D - A) D^-1/2
    with D the in-degrees (column sums) also on a digraph, 1 / sqrt(0) read as 0."""
    a = spectral_definition_oracle.adjacency(fx, base_params(e).get("weighted", False), "once")
    d = a.sum(axis=0)
    if (d < 0).any():
        return None
    h = np.array([1.0 / math.sqrt(x) if x > 0 else 0.0 for x in d])
    return [float(x) for x in (h[:, None] * (np.diag(d) - a) * h[None, :]).ravel()]


@rule("jgrapht_clustering")
def jgrapht_clustering(fx, e):
    """JGraphT's ClusteringCoefficient (finding F051; the tool as a black box): the neighbours of a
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


@rule("jgrapht_transitivity")
def jgrapht_transitivity(fx, e):
    """JGraphT's getGlobalClusteringCoefficient (finding F172), found by running the tool on small random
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
                            return None
                        ways //= opposite.pop()
                    total += ways
    return [float(Fraction(3 * total, pairs))]


@rule("boost_clustering")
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


@rule("networkx_float_ties")
def networkx_float_ties(fx, e):
    """NetworkX's betweenness (networkx/algorithms/centrality/betweenness.py, BSD): float_ties on one arc
    per pair of nodes, the shortest of the parallel edges."""
    return float_ties(fx, True, base_params(e)["fn"] == "edge_betweenness")


@rule("graphtool_float_ties")
def graphtool_float_ties(fx, e):
    """graph-tool's betweenness as its outputs show it: float_ties with every parallel edge a path of its
    own."""
    return float_ties(fx, False, base_params(e)["fn"] == "edge_betweenness")


@rule("networkx_onnela")
def networkx_onnela(fx, e):
    """NetworkX divides the weights by the largest of the network, a self-loop's included (its
    documentation): the coefficient over ties, times their largest weight over that one."""
    x = evaluated(fx, {"of": e["of"]})
    ties = [w for a, b, w in edges_of(fx) if a != b]
    every = max((w for _a, _b, w in edges_of(fx)), default=0.0)
    return x if x is None or not ties or every <= 0 else [v * (max(ties) / every) for v in x]


@rule("igraph_symmetrize")
def igraph_symmetrize(fx, e):
    """igraph's as_undirected on the matrix of summed weights without its diagonal: only arcs that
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


@rule("no_single_nodes")
def no_single_nodes(fx, e):
    """The sets of the entry without those of one node."""
    x = evaluated(fx, {"of": e["of"]})
    return None if x is None else [s for s in x if len(s) > 1]


@rule("graspologic_modularity")
def graspologic_modularity(fx, e):
    """graspologic-native adds an undirected loop's weight once to its group's internal weight and
    twice to the node's degree: modularity less the loops' share w / 2m of the internal weight."""
    x = evaluated(fx, {"of": e["of"]})
    total = 2 * math.fsum(w for _a, _b, w in edges_of(fx))
    if x is None or not total or fx.directed:
        return x
    return [float(x[0]) - math.fsum(w for a, b, w in edges_of(fx) if a == b) / total]


@rule("graphblas_directed_clustering")
def graphblas_directed_clustering(fx, e):
    """graphblas-algorithms' clustering_directed (algorithms/cluster.py, Apache-2.0) on a DiGraph
    (the last parallel arc kept): of Fagiolo's triangle products, the ones that start from the
    transposed matrix keep its diagonal, so a loop stands for a side of a triangle (finding F106);
    the degrees leave loops out. 0 where no triangle is counted, one of weight 0 being counted; a
    loop counted at a node without two neighbours is divided by 0 (infinite, or NaN at weight 0)."""
    if not fx.directed:
        return None
    weighted = base_params(e).get("weighted", False)
    g = STEPS["last_edge"](fx)
    n = g.n
    full, tie = np.zeros((n, n)), np.zeros((n, n), dtype=bool)
    for a, b, w in edges_of(g):
        full[a, b] = w if weighted else 1.0
        tie[a, b] = True
    off = tie & ~np.eye(n, dtype=bool)
    if weighted and off.any():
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


@rule("graphblas_square_clustering")
def graphblas_square_clustering(fx, e):
    """graphblas-algorithms' square_clustering (algorithms/cluster.py, Apache-2.0) on the simple graph
    with its loops, which the tool leaves in the matrix and in the degrees: squares over
    sum of the neighbours' degrees * (d - 1) - d (d - 1) - triangles - squares."""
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
    return [float(Fraction(int(q), int(u))) if q and u else 0.0 for q, u in zip(squares, under)]


@rule("sna_quantile")
def sna_quantile(fx, e):
    """sna's event2dichot(method = "quantile", leq = FALSE) on the matrix of summed weights: the cells
    strictly above the (1 - value) quantile of every cell, the diagonal and the absent ties
    included; R's default quantile (linear interpolation)."""
    m = spectral_definition_oracle.adjacency(fx, fx.weighted, "once")
    if not m.size:
        return None
    cut = np.quantile(m, 1 - base_params(e)["value"])
    return [(i, j) for i in range(fx.n) for j in range(0 if fx.directed else i, fx.n) if m[i, j] > cut]


FLOW_MAX_EDGES = 200


@rule("sna_flow")
def sna_flow(fx, e):
    """sna's flowbet reads the adjacency matrix, one tie per pair of nodes: the entry's flow table on
    that network. The definition stops at 25 nodes; a network of up to 200 edges is computed here
    too, whatever its size."""
    g = STEPS["one_edge"](fx)
    if g.n > resilience_definition_oracle.FLOW_MAX_NODES and len(g.src) > FLOW_MAX_EDGES:
        return None
    if g.name not in _FLOW:
        _FLOW[g.name] = None                    # stays None when the time limit stops the table
        _FLOW[g.name] = resilience_definition_oracle.flow_table(g, False)
    table = _FLOW[g.name]
    return None if table is None else table[base_params(e).get("scale", "raw")]


_FLOW: dict = {}


def version() -> str:
    return DEFINITION_VERSION


GENERATED_LIMIT = 20     # seconds per cell on the graphs of a fuzz run (a graph has 180 s in all)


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
        return in_time(evaluated, fx, e)
    try:
        return in_time(RULES[e["rule"]], fx, e)
    except ZeroDivisionError:
        return None


def in_time(f, fx, e):
    """f(fx, e). On a generated graph within GENERATED_LIMIT, or None: a dense one would take the
    graph's whole time and lose every other reading of it (the pair then stays undecided)."""
    if common.FIXTURES == common.HERE / "fixtures":
        return f(fx, e)
    try:
        with cell_limit.limit(GENERATED_LIMIT):
            return f(fx, e)
    except cell_limit.TimeLimit:
        return None


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
