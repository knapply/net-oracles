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

`edgeless: c` (either form): on a network without edges the tool returns the constant c.

These values say what one tool computes, not what is right. They carry that tool's lineage
(scripts/corroboration.py: a reading is never a second source) and exist to refuse a tool value
that is neither the established one nor the reading.

    python3 oracles/readings_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from dataclasses import replace
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import common  # noqa: E402
import unit  # noqa: E402
from common import DEFINITION_VERSION  # noqa: E402
# The definition oracles the readings evaluate. Imported by name, so that a change of one of them
# reruns this script (run_oracles.py local_modules).
import centrality_extra_definition_oracle  # noqa: E402
import core_definition_oracle  # noqa: E402
import cores_definition_oracle  # noqa: E402
import descriptive_definition_oracle  # noqa: E402
import groups_definition_oracle  # noqa: E402
import nx_shims_definition_oracle  # noqa: E402
import positions_definition_oracle  # noqa: E402
import resilience_definition_oracle  # noqa: E402
import roles_definition_oracle  # noqa: E402
import spectral_definition_oracle  # noqa: E402
import subgroups_definition_oracle  # noqa: E402
import topography_definition_oracle  # noqa: E402

ORACLE = "definition"
AREA = "readings"

UNITS = {
    "centrality_extra": centrality_extra_definition_oracle,
    "core": core_definition_oracle,
    "cores": cores_definition_oracle,
    "descriptive": descriptive_definition_oracle,
    "groups": groups_definition_oracle,
    "nx_shims": nx_shims_definition_oracle,
    "positions": positions_definition_oracle,
    "resilience": resilience_definition_oracle,
    "roles": roles_definition_oracle,
    "spectral": spectral_definition_oracle,
    "subgroups": subgroups_definition_oracle,
    "topography": topography_definition_oracle,
}


# ------------------------------------------------------------ the network as the tool reads it

def edges_of(fx):
    """[(source, target, weight)] in the fixture's order, weight 1 when it has none."""
    ws = fx.weights if fx.weights is not None else [1.0] * len(fx.src)
    return list(zip(fx.src, fx.tgt, ws))


def with_edges(fx, edges, directed=None):
    """`fx` with these edges, its structure tags computed again. The name is another one: a
    definition oracle's declarations (`undefined_on`) and its caches are of the network as given."""
    directed = fx.directed if directed is None else directed
    src, tgt = [a for a, _b, _w in edges], [b for _a, b, _w in edges]
    ws = [w for _a, _b, w in edges] if fx.weights is not None else None
    types = [0] if "twomode" in fx.tags else None
    tags = common.structure_tags(fx.n, list(zip(src, tgt)), directed, ws, types)
    return replace(fx, name=fx.name + "'", src=src, tgt=tgt, weights=ws, directed=directed,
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


def over_smallest(fx):
    """Every weight divided by the smallest positive one of the network."""
    m = min((w for _a, _b, w in edges_of(fx) if w > 0), default=1.0)
    return with_edges(fx, [(a, b, w / m) for a, b, w in edges_of(fx)])


STEPS = {
    "one_edge": lambda fx: merged(fx, lambda ws: ws[0]),       # parallel edges once
    "last_edge": lambda fx: merged(fx, lambda ws: ws[-1]),     # parallel edges once, the last weight
    "sum_edges": lambda fx: merged(fx, math.fsum),             # parallel edges once, weights summed
    "no_loops": lambda fx: with_edges(fx, [e for e in edges_of(fx) if e[0] != e[1]]),
    "no_zero_weights": lambda fx: with_edges(fx, [e for e in edges_of(fx) if e[2] != 0]),
    "unit_weights": lambda fx: with_edges(fx, [(a, b, 1.0) for a, b, _w in edges_of(fx)]),
    "union": union,
    "reversed": lambda fx: with_edges(fx, [(b, a, w) for a, b, w in edges_of(fx)]),
    "over_smallest_weight": over_smallest,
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
    for step in e.get("graph", []):
        fx = STEPS[step](fx)
    spec = dict(spec, params=dict(spec["params"], **e.get("with", {})))
    if not common.applies(spec, fx):
        return None
    return UNITS[area].cell(e["of"], spec, fx)


# ------------------------------------------------------------ the tools' own formulas

RULES = {}


def rule(name):
    def add(f):
        RULES[name] = f
        return f
    return add


def base_params(e):
    return dict(entry_of(e["of"])[1]["params"], **e.get("with", {}))


@rule("sknetwork_pagerank")
def sknetwork_pagerank(fx, e):
    """scikit-network's random surfer (sknetwork/linalg/ppr_solver.py, BSD): the leading eigenvector
    of d P^T + b 1^T, scaled to sum 1, with P the row-normalized adjacency matrix (a zero row for a
    node without out-links) and b_i = (1 - d [i has out-links]) y_i, y the restart distribution.
    The rank of a node without out-links is not spread over y, so where one exists the matrix is
    not stochastic and its leading eigenvalue is not 1. The adjacency matrix holds an undirected
    loop once."""
    p = base_params(e)
    n = fx.n
    a = spectral_definition_oracle.adjacency(fx, p.get("weighted", False), "once")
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
    A holds an undirected loop once and parallel edges by their total weight. NaN for a node whose
    only ties are loops. For effective_size the oracle script hands NetworkX the graph of z itself,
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
        if not others or (not holes and total[i] == z[i][i]):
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
    on the matrix the oracle script hands it (one entry per pair, no loops): a node's degree is its
    number of out-neighbours, the node of least degree leaves first (ties by the positions in its
    binary heap), and leaving lowers the degree of the nodes it points to, not of those that point
    to it. On a digraph the core numbers therefore follow that order; undirected they are the
    k-cores."""
    g = STEPS["one_edge"](STEPS["no_loops"](fx))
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
    m = min(w for _a, _b, w in edges_of(fx) if w > 0)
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
    arcs = descriptive_definition_oracle.path_arcs(STEPS["no_loops"](fx), "out", False, False)
    d = descriptive_definition_oracle.floyd_warshall(fx.n, arcs)
    inf = descriptive_definition_oracle.INF
    ecc = [max((float(x) for j, x in enumerate(row) if j != i and x is not inf), default=math.nan)
           for i, row in enumerate(d)]
    if base_params(e)["fn"] == "eccentricity":
        return ecc
    return [min((x for x in ecc if x == x), default=math.nan)]


@rule("bct_betweenness")
def bct_betweenness(fx, e):
    """BCT's betweenness_bin on the binary matrix without loops: the sum over ordered pairs, twice
    the measure's sum over unordered ones on an undirected network."""
    g = STEPS["one_edge"](STEPS["no_loops"](fx))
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


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, spec, fx):
    e = spec["params"]
    if "edgeless" in e and not fx.src:
        return [float(e["edgeless"])] * fx.n
    if "rule" in e:
        return RULES[e["rule"]](fx, e)
    return evaluated(fx, e)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
