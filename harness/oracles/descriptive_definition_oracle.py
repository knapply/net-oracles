#!/usr/bin/env python3
"""Golden values for reciprocity, transitivity and clustering, distances,
mean distance, diameter, eccentricity, radius, reachability, cut points,
and bridges, computed directly from their definitions.

How each is computed:
- reciprocity counts dyads in an adjacency set, and its correlation form
  is a Pearson correlation computed by numpy (not the closed form of
  Garlaschelli and Loffredo);
- transitivity counts ordered two-paths and the closed ones by brute
  force, and local coefficients enumerate every pair of neighbors (no
  triangle listing over a degree ordering);
- weighted coefficients evaluate the published sums over ordered neighbor
  pairs, in exact rational arithmetic for Barrat's;
- distances come from the Floyd-Warshall recurrence in exact rational
  arithmetic (no breadth-first search, bucket queue or Dijkstra's
  algorithm in floating point);
- reachability comes from the boolean transitive closure;
- cut points and bridges are found by deleting each node or edge and
  counting components (not by one depth-first search).

NaN is written as nan and infinity as inf (reference format 2).

    python3 oracles/descriptive_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
from closure import closure  # noqa: E402
import exact_lengths  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "descriptive"
MAX_NODES = 200         # up to here every entry runs; beyond, each by what it costs (affordable):
MAX_NODES_MATRIX = 3000                 # reachability, n^2 operations on rows of n bits (2 s on 3,000 nodes); reciprocity's correlation, two rows of n^2 numbers
MAX_PAIRS_OF_TIES = 12_000_000          # clustering and transitivity: two ties of one node, 1 s
MAX_WEIGHTED_TRIANGLES = 2_000_000      # clustering with weights: those pairs whose ends are joined, exact fractions, 8 s
MAX_DELETIONS = 36_000_000              # cut points and bridges: nodes times nodes and edges, 8 s
UNDEFINED = math.nan     # written nan (reference format 2, runner/cells.py)
INFINITE = math.inf      # written inf
INF = None  # no path


def mark(x):
    if x is INF:
        return INFINITE
    x = float(x)
    if math.isnan(x):
        return UNDEFINED
    return x                 # an infinity keeps its sign (written inf or -inf)


# ---- Readings of a fixture ---------------------------------------------------

def arc_set(fx):
    """Distinct arcs between distinct nodes (both directions if undirected)."""
    out = set()
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            out.add((a, b))
            if not fx.directed:
                out.add((b, a))
    return out


def neighbor_sets(fx):
    """The simple undirected reading: distinct neighbors other than self."""
    nb = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            nb[a].add(b)
            nb[b].add(a)
    return nb


def weight_matrix(fx):
    """Total weight between two distinct nodes over every edge joining them,
    in either direction, as exact fractions. Weights that cancel as the decimals they are written as (0.3 - 0.1 - 0.2) leave 0:
    the doubles nearest them leave 2.8e-17, whose cube root is 3e-6."""
    w, written = {}, {}
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            continue
        x = Fraction(fx.weights[i])
        key = (min(a, b), max(a, b))
        w[key] = w.get(key, Fraction(0)) + x
        written[key] = written.get(key, 0) + Fraction(repr(float(fx.weights[i])))
    return {key: x if written[key] else Fraction(0) for key, x in w.items()}


def path_arcs(fx, mode, weighted, strength):
    """(source, target, length) along which paths in `mode` run."""
    out = []
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if weighted:
            w = Fraction(fx.weights[i])
            if strength and w == 0:
                continue  # length 1/0 = +infinity: no path uses the edge
            length = 1 / w if strength else w
        else:
            length = Fraction(1)
        if not fx.directed or mode == "all":
            out += [(a, b, length), (b, a, length)]
        elif mode == "out":
            out.append((a, b, length))
        else:
            out.append((b, a, length))
    return out


# ---- Reciprocity ------------------------------------------------------------------

def reciprocity(fx, mode):
    n = fx.n
    arcs = arc_set(fx)
    dyads = math.comb(n, 2)
    tied = {(min(p), max(p)) for p in arcs}
    mutual = sum(1 for i, j in tied if (i, j) in arcs and (j, i) in arcs)
    asym = len(tied) - mutual
    null = dyads - mutual - asym
    if mode == "default":
        total = 2 * mutual + asym
        return UNDEFINED if total == 0 else float(Fraction(2 * mutual, total))
    if mode == "ratio":
        total = mutual + asym
        return UNDEFINED if total == 0 else float(Fraction(mutual, total))
    if mode == "dyadic":
        return UNDEFINED if not dyads else float(Fraction(mutual + null, dyads))
    if mode == "correlation":
        if not dyads:
            return UNDEFINED
        a = np.zeros((n, n))
        for i, j in arcs:
            a[i, j] = 1.0
        other = ~np.eye(n, dtype=bool)
        x, y = a[other], a.T[other]         # over the ordered pairs (i, j), row by row
        if x.std() == 0 or y.std() == 0:
            return UNDEFINED
        return float(np.corrcoef(x, y)[0, 1])
    raise ValueError(mode)


# ---- Transitivity and clustering --------------------------------------------

def transitivity(fx, undefined):
    nb = neighbor_sets(fx)
    paths = closed = 0
    for j in range(fx.n):
        for i in nb[j]:
            for k in nb[j]:
                if i != k:
                    paths += 1
                    closed += k in nb[i]
    if paths == 0:
        return 0.0 if undefined == "zero" else UNDEFINED
    return float(Fraction(closed, paths))


def local(fx, weighting):
    """Local coefficients as exact values or floats; None below two neighbors (and, for Barrat's,
    at a strength of zero)."""
    nb = neighbor_sets(fx)
    w = weight_matrix(fx) if weighting != "none" else None
    if weighting == "onnela" and w:         # its products are over the cube of the largest: any unit does
        scale = exact_lengths.scale_of(w.values())
        w = {p: exact_lengths.whole(x, scale) for p, x in w.items()}

    def wt(a, b):
        return w[(min(a, b), max(a, b))]

    top = max(w.values()) if w else None
    out = []
    for i in range(fx.n):
        k = len(nb[i])
        if k < 2:
            out.append(None)
            continue
        ordered = [(j, h) for j in nb[i] for h in nb[i] if j != h and h in nb[j]]       # the pairs that are joined
        if weighting == "none":
            out.append(Fraction(len(ordered), k * (k - 1)))
        elif weighting == "barrat":
            s = sum(wt(i, j) for j in nb[i])
            if s == 0:           # signed weights summing to zero: the ratio has no value
                out.append(None)
                continue
            total = sum((wt(i, j) + wt(i, h)) / 2 for j, h in ordered)
            out.append(total / (s * (k - 1)))
        elif weighting == "onnela":
            if top == 0 and ordered:
                return unit.nothing("the largest weight is 0: a weight over the largest is 0 / 0")
            total = sum(math.cbrt(float(wt(i, j) * wt(i, h) * wt(j, h) / top ** 3))
                        for j, h in ordered)
            out.append(total / (k * (k - 1)))
        else:
            raise ValueError(weighting)
    return out


def clustering(fx, weighting, undefined):
    c = local(fx, weighting)
    return None if c is None else [(0.0 if undefined == "zero" else UNDEFINED) if x is None else float(x) for x in c]


def average_clustering(fx, weighting, undefined):
    c = local(fx, weighting)
    if c is None:
        return None
    if undefined == "zero":
        values = [Fraction(0) if x is None else x for x in c]
    else:
        values = [x for x in c if x is not None]
    if not values:
        return UNDEFINED
    if weighting == "onnela":
        return float(sum(float(v) for v in values) / len(values))
    return float(sum(values, Fraction(0)) / len(values))


# ---- Distances ----------------------------------------------------------------

def distance_matrix(fx, e):
    """All-pairs shortest distances, or None when a cycle of negative length exists: a walk
    round it can be repeated without end, so no shortest distance is defined (an undirected
    edge of negative weight is such a cycle, walked along and back; so is a negative loop).
    Floyd-Warshall itself would return finite numbers that depend on its order of updates."""
    arcs = path_arcs(fx, e.get("mode", "out"), e.get("weighted", False),
                     e.get("weights_as") == "strength")
    d = exact_lengths.distances(fx.n, arcs)
    if any(a == b and length < 0 for a, b, length in arcs) or any(d[v][v] < 0 for v in range(fx.n)):
        return unit.nothing("a cycle of negative length: no shortest distances")
    return d


def distances(fx, e):
    """All-pairs shortest distances, the pair i, j without a value where a walk from i to j can go round a cycle of
    negative length: each round makes it shorter, so none is the shortest. Every other pair keeps its distance, since
    no walk between the two meets such a cycle (0 from a node to itself, infinite where there is no walk)."""
    arcs = path_arcs(fx, e.get("mode", "out"), e.get("weighted", False),
                     e.get("weights_as") == "strength")
    d = exact_lengths.distances(fx.n, arcs)
    # A node of each negative cycle's strong component has a negative d[v][v] or a negative loop
    round_ = {a for a, b, length in arcs if a == b and length < 0} | {v for v in range(fx.n) if d[v][v] < 0}
    out = [[mark(x) for x in row] for row in d]
    for i in range(fx.n):
        for v in round_:
            if d[i][v] is not INF:
                out[i] = [x if d[v][j] is INF else UNDEFINED for j, x in enumerate(out[i])]
    return [tuple(row) for row in out]


def finite_pairs(d):
    return [d[i][j] for i in range(len(d)) for j in range(len(d)) if i != j and d[i][j] is not INF]


def mean_distance(d, unconnected):
    n = len(d)
    pairs = finite_pairs(d)
    if not unconnected and len(pairs) < n * (n - 1):
        return INFINITE
    if not pairs:
        return UNDEFINED
    return float(sum(pairs, Fraction(0)) / len(pairs))


def diameter(d, unconnected):
    n = len(d)
    if n == 0:
        return UNDEFINED
    pairs = finite_pairs(d)
    if not unconnected and len(pairs) < n * (n - 1):
        return INFINITE
    return float(max(pairs, default=Fraction(0)))


def eccentricity(d):
    return [max((x for x in row if x is not INF), default=Fraction(0)) for row in d]


# ---- Reachability ---------------------------------------------------------------

def reachability(fx, mode):
    arcs = list(zip(fx.src, fx.tgt))
    if not fx.directed or mode == "all":
        arcs += [(b, a) for a, b in arcs]
    elif mode == "in":
        arcs = [(b, a) for a, b in arcs]
    return [float(row.bit_count() - 1) for row in closure(fx.n, arcs)]


# ---- Cut points and bridges by deletion ----------------------------------------

def count_components(n, edges, removed_node=None):
    """Components of the undirected graph on the nodes other than
    removed_node, by depth-first search over an adjacency list."""
    adj = [[] for _ in range(n)]
    for a, b in edges:
        if removed_node in (a, b):
            continue
        adj[a].append(b)
        adj[b].append(a)
    seen = [False] * n
    count = 0
    for s in range(n):
        if s == removed_node or seen[s]:
            continue
        count += 1
        stack = [s]
        seen[s] = True
        while stack:
            v = stack.pop()
            for w in adj[v]:
                if not seen[w]:
                    seen[w] = True
                    stack.append(w)
    return count


def cut_points(fx):
    edges = [(a, b) for a, b in zip(fx.src, fx.tgt) if a != b]
    base = count_components(fx.n, edges)
    out = []
    for v in range(fx.n):
        # Removing a node removes one component if it was isolated.
        isolated = all(v not in e for e in edges)
        if count_components(fx.n, edges, v) > base - (1 if isolated else 0):
            out.append(float(v))
    return out


def bridges(fx):
    edges = list(zip(fx.src, fx.tgt))
    base = count_components(fx.n, [e for e in edges if e[0] != e[1]])
    # An edge between two nodes that the edges before it join closes a cycle with them: taking it away parts nothing. The
    # at most n - 1 others are tried one by one.
    group, tried = list(range(fx.n)), []
    for k, (a, b) in enumerate(edges):
        if group[a] != group[b]:
            tried.append((k, a, b))
            old, new = group[b], group[a]
            group = [new if g == old else g for g in group]
    out = []
    for k, a, b in tried:
        rest = [e for i, e in enumerate(edges) if i != k and e[0] != e[1]]
        if count_components(fx.n, rest) > base:
            out.append((float(min(a, b)), float(max(a, b))))
    return out


# ---- Driver --------------------------------------------------------------------

def compute(fx, e):
    fn = e["fn"]
    if fn == "reciprocity":
        return [reciprocity(fx, e["mode"])]
    if fn == "transitivity":
        return [transitivity(fx, e.get("undefined", "nan"))]
    if fn == "clustering":
        return clustering(fx, e.get("weighting", "none"), e.get("undefined", "nan"))
    if fn == "average_clustering":
        c = average_clustering(fx, e.get("weighting", "none"), e.get("undefined", "nan"))
        return None if c is None else [c]
    if fn == "distances":
        return distances(fx, e)
    if fn in ("mean_distance", "diameter", "eccentricity", "radius"):
        d = distance_matrix(fx, e)
        if d is None:  # a negative cycle: some shortest distance does not exist
            return [UNDEFINED] * (fx.n if fn == "eccentricity" else 1)
    if fn == "mean_distance":
        return [mean_distance(d, e.get("unconnected", True))]
    if fn == "diameter":
        return [diameter(d, e.get("unconnected", True))]
    if fn == "eccentricity":
        return [float(x) for x in eccentricity(d)]
    if fn == "radius":
        ecc = eccentricity(d)
        return [float(min(ecc)) if ecc else UNDEFINED]
    if fn == "reachability":
        return reachability(fx, e["mode"])
    if fn == "cut_points":
        return cut_points(fx)
    if fn == "bridges":
        return bridges(fx)
    return None


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def affordable(fx, e):
    """Declines a network of more than MAX_NODES nodes where the entry costs too much on it."""
    fn = e["fn"]
    if fx.n <= MAX_NODES:
        return
    if fn in ("transitivity", "clustering", "average_clustering"):
        nb = neighbor_sets(fx)
        unit.within(sum(len(x) ** 2 for x in nb), MAX_PAIRS_OF_TIES, "pairs of ties at one node")
        if e.get("weighting", "none") != "none":
            unit.within(sum(len(x & nb[j]) for x in nb for j in x), MAX_WEIGHTED_TRIANGLES, "pairs of ties whose ends are joined")
    elif fn in ("cut_points", "bridges"):
        unit.within(fx.n * (fx.n + len(fx.src)), MAX_DELETIONS, "steps to delete each node in turn")
    else:
        unit.within(fx.n, MAX_NODES_MATRIX if fn in ("reciprocity", "reachability") else MAX_NODES)


def cell(variant, v, fx):
    affordable(fx, v["params"])
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
