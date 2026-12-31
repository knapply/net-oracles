#!/usr/bin/env python3
"""Golden values for the centrality variants computed directly from their
definitions.

How each is computed:
- shortest-path betweenness (for sources and targets, sampled, with
  endpoints, of edges), percolation centrality: exact distances by the
  Floyd-Warshall recurrence in rational arithmetic, path counts sigma by
  the recurrence over predecessors, and for every pair (s, t) the share
  sigma_sv sigma_vt / sigma_st of each node (sigma_su sigma_vt / sigma_st
  of each arc) on a shortest path, summed pair by pair (not Brandes'
  accumulation per source); with an arc of length 0 or below, where that
  product counts walks, the paths are listed one by one (listed_paths);
- load centrality: for every pair (s, t) separately, a unit of flow
  pushed back from t to s and split equally among predecessors, in
  rational arithmetic (no accumulation over all targets of a source at
  once);
- current-flow measures, resistance distance: the Moore-Penrose inverse of
  the Laplacian (numpy), the current of every edge for every pair, and the
  throughput summed pair by pair (no sorted flow-matrix rows of a grounded
  inverse);
- Kemeny's constant: the trace of the fundamental matrix minus 1 (not from
  eigenvalues); second-order centrality: one linear solve per node for the
  mean first passage times, as published;
- communicability: scipy's matrix exponential (no eigendecomposition per
  component); communicability betweenness: the walks
  through each node as a series of non-negative terms in extended precision
  (no subtraction of exponentials);
- Laplacian centrality: the Laplacian energy before and after deleting each
  node, from explicit matrices (no closed form);
- trophic levels: Gaussian elimination in rational arithmetic;
- load and edge load: the units of Goh, Kahng and Kim (2001), split at every
  node among the next nodes on shortest paths, in rational arithmetic;
- reaching centrality (unweighted): reachability and exact distances;
- dispersion (undirected simple networks): the definition over pairs of
  common neighbors;
- VoteRank (Zhang et al. 2016): the voting rounds of the paper in rational
  arithmetic over the edges as given (parallel edges vote and weaken
  separately, a self-loop votes for its own node, twice when undirected),
  the average degree (out-degree in a digraph) as the weakening divisor, ties
  to the first node in node order.

Node sets, states, and sampled sources and pairs are those
manifest/centrality_extra.yaml names. NaN is written as nan and
infinity as inf (reference format 2).

    python3 oracles/centrality_extra_definition_oracle.py
"""

from __future__ import annotations

import copy
import decimal
import heapq
import itertools
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np
import scipy.linalg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, applies  # noqa: E402
import exact_lengths  # noqa: E402
import laplacian  # noqa: E402
import listed_paths  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "centrality_extra"
MAX_NODES = 80
# Polynomial in n (searches from every source, dense linear algebra on n x n matrices): no size
# cap, so they reach the four real small networks above 80 nodes.
UNCAPPED = {"cx_edge_load", "cx_betweenness_subset", "cx_current_flow", "cx_current_flow_approx",
            "cx_current_flow_subset", "cx_current_flow_closeness", "cx_dispersion",
            "cx_effective_resistance", "cx_kemeny", "cx_laplacian", "cx_load", "cx_percolation",
            "cx_reaching", "cx_resistance", "cx_second_order", "cx_voterank", "cx_trophic",
            # one matrix exponential, and n + 1 of them (measured on one core of a loaded
            # machine: 3 s and 62 s on activsg200, 1 s and 33 s on senate_month)
            "cx_communicability", "cx_communicability_betweenness"}
UNDEFINED = math.nan     # written nan (reference format 2, runner/cells.py)
INFINITE = math.inf      # written inf


def mark(x):
    if x is None:
        return UNDEFINED
    x = float(x)
    if math.isnan(x):
        return UNDEFINED
    return x                 # an infinity keeps its sign (written inf or -inf)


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


def sampled_sources(n, k, seed):
    return random.Random(seed).sample(list(range(n)), k)


def cuthill_mckee(fx):
    """The nodes in NetworkX's reverse Cuthill-McKee ordering, by which its current-flow measures number them."""
    import networkx as nx
    from networkx.utils import reverse_cuthill_mckee_ordering

    g = nx.Graph()
    g.add_nodes_from(range(fx.n))
    g.add_edges_from(zip(fx.src, fx.tgt))
    return list(reverse_cuthill_mckee_ordering(g))


def approximation_pairs(fx, seed, epsilon):
    """The pairs NetworkX's approximation draws (see the runner). They are positions in an ordering of the nodes by
    degree, where a self-loop counts twice, so the loops stay in although they carry no current."""
    n = fx.n
    if n < 3:
        return []
    ordering = cuthill_mckee(fx)
    cstar = n * (n - 1) / ((n - 1.0) * (n - 2.0))
    k = int(math.ceil((cstar / epsilon) ** 2 * math.log(n)))
    rng = random.Random(seed)
    out = []
    for _ in range(k):
        s, t = rng.sample(range(n), 2)
        out.append((ordering[s], ordering[t]))
    return out


# ---- Shortest paths, counted pair by pair -------------------------------------


class Paths:
    """Exact all-pairs distances (Floyd-Warshall in rationals), the shortest
    length and number of shortest parallel arcs of every ordered pair, and
    path counts. `negative_cycle` is True when a cycle of negative length exists
    (a negative loop on a node with other ties, or a distance from a node to itself that comes out
    negative; an undirected edge of negative length is such a cycle, walked along
    and back): a walk round it can be repeated without end, so no shortest path
    exists, and Floyd-Warshall's numbers then depend on its order of updates.
    The measures built on these paths give no value (nan) there. With an arc of length 0
    or below the shares come from the shortest paths listed one by one (listed_paths), `listed`;
    `too_many` is True when there are more than it lists, and no value is written."""

    def __init__(self, fx, weighted, distinct):
        n = fx.n
        self.n = n
        lens = [Fraction(fx.weights[e]) if weighted else Fraction(1) for e in range(len(fx.src))]
        self.edge_len = lens
        negative_loops = set()
        arcs = {}
        for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
            pairs = [(a, b)] if fx.directed else [(a, b), (b, a)]
            if a == b:
                if lens[e] < 0:
                    negative_loops.add(a)
                continue
            for p in set(pairs):
                L = lens[e]
                if p not in arcs or L < arcs[p][0]:
                    arcs[p] = [L, 1]
                elif L == arcs[p][0]:
                    arcs[p][1] += 1
        if not distinct:
            for p in arcs:
                arcs[p][1] = 1
        self.arcs = arcs
        lengths = [(a, b, L) for (a, b), (L, _) in arcs.items()]
        self.d = d = exact_lengths.distances(n, lengths)
        # the same in whole numbers of one unit, for the comparisons below
        scale, self.whole = exact_lengths.whole_distances(n, lengths)
        self.steps = {p: exact_lengths.whole(L, scale) for p, (L, _) in arcs.items()}
        self.into = {v: [] for v in range(n)}
        for u, v in arcs:
            self.into[v].append(u)
        self.negative_cycle = (any(v in negative_loops for arc in arcs for v in arc)
                               or any(d[v][v] < 0 for v in range(n)))
        self.sigma = []
        self.order = []
        self.listed = None
        self.too_many = False
        self.cyclic = False             # shortest-path arcs of some source close a cycle (of length 0)
        if self.negative_cycle:
            return
        if any(L <= 0 for L, _ in arcs.values()):
            out, budget = [[] for _ in range(n)], [listed_paths.MAX_STEPS]
            for (a, b), (L, m) in arcs.items():
                out[a].append((b, L, m))
            try:
                self.listed = [listed_paths.from_source(n, out, d[s], s, budget) for s in range(n)]
            except listed_paths.TooMany:
                self.too_many = True
        for s in range(n):
            order = self.dag_order(s)
            self.order.append(order)
            sig = [0] * n
            sig[s] = 1
            for v in order:
                if v == s:
                    continue
                sig[v] = sum(sig[u] * arcs[u, v][1] for u in self.preds(s, v))
            self.sigma.append(sig)

    def preds(self, s, v):
        """The nodes just before v on the shortest paths from s."""
        d, steps = self.whole[s], self.steps
        return [u for u in self.into[v] if d[u] is not None and d[u] + steps[u, v] == d[v]]

    def dag_order(self, s):
        """The nodes s reaches, in an order where every shortest-path predecessor comes before
        its successor: by distance from s (then node), which is such an order when every length
        is positive, and otherwise the topological order of the shortest-path arcs taken in
        that preference (an arc of negative length leads to a nearer node; Kahn's algorithm).
        Where the shortest-path arcs close a cycle (of length 0) no such order exists, and the
        order by distance is kept."""
        d = self.whole[s]
        reach = [v for v in range(self.n) if d[v] is not None]
        succ = {v: [] for v in reach}
        indeg = {v: 0 for v in reach}
        for (u, w), L in self.steps.items():
            if u in succ and w in succ and w != s and d[u] + L == d[w]:
                succ[u].append(w)
                indeg[w] += 1
        heap = [(d[v], v) for v in reach if indeg[v] == 0]
        heapq.heapify(heap)
        order = []
        while heap:
            _, u = heapq.heappop(heap)
            order.append(u)
            for w in succ[u]:
                indeg[w] -= 1
                if indeg[w] == 0:
                    heapq.heappush(heap, (d[w], w))
        if len(order) < len(reach):
            self.cyclic = True
            return sorted(reach, key=lambda v: (d[v], v))
        return order

    def on_path(self, s, v, t):
        d = self.whole
        return (d[s][v] is not None and d[v][t] is not None and d[s][t] is not None
                and d[s][v] + d[v][t] == d[s][t])

    def listed_share(self, s, x, t):
        count, through = self.listed[s]
        return Fraction(through[t].get(x, 0), count[t]) if count[t] else Fraction(0)

    def node_share(self, s, v, t):
        if self.listed is not None:
            return self.listed_share(s, v, t)
        if v in (s, t) or not self.on_path(s, v, t):
            return 0
        return Fraction(self.sigma[s][v] * self.sigma[v][t], self.sigma[s][t])

    def arc_share(self, s, u, v, t):
        """Share of one shortest arc u -> v in the shortest s-t paths."""
        if self.listed is not None:
            return self.listed_share(s, (u, v), t) / self.arcs[(u, v)][1]
        d = self.whole
        L = self.steps[(u, v)]
        if d[s][u] is None or d[v][t] is None or d[s][t] is None or d[s][u] + L + d[v][t] != d[s][t]:
            return Fraction(0)
        return Fraction(self.sigma[s][u] * self.sigma[v][t], self.sigma[s][t])


_paths: list = []     # the last Paths, newest first: [(what they were made of, Paths)]


def paths(fx, weighted, distinct):
    """Paths(fx, weighted, distinct); the last few are kept, for the raw and the normalized form of a measure and their
    readings ask for the same ones. Not to be written to."""
    made_of = (fx.n, fx.directed, list(fx.src), list(fx.tgt), list(fx.weights) if weighted else None, distinct,
               listed_paths.MAX_STEPS)
    for key, p in _paths:
        if key == made_of:
            return p
    p = Paths(fx, weighted, distinct)
    _paths.insert(0, (made_of, p))
    del _paths[3:]
    return p


def rescale_nodes(values, n, directed, normalized, endpoints, rescale, sampled):
    """What the sum over the pairs (s, t) is multiplied by, as the manifest's `rescale` names it:

    unordered   every ordered pair: halved on an undirected network (each pair once), or normalized,
                over the (n - 1)(n - 2) pairs of other nodes (n (n - 1) with the endpoints)
    sets        a source and a target set: the sum over s in S and t in T itself (Brandes 2008), or
                normalized, over the same number of pairs
    pivots      k sampled sources: n / k times the sum over them (graph-tool's documentation, with Brandes and
                Pich 2007), then as unordered

    No value where that number of pairs is 0. NetworkX's own factors (networkx, networkx_subset) are
    for its readings (manifest/readings.yaml)."""
    if rescale.startswith("networkx"):
        return networkx_scaled(values, n, directed, normalized, endpoints, rescale, sampled)
    f = Fraction(n, len(sampled)) if rescale == "pivots" and n else Fraction(1)
    if normalized:
        pairs = n * (n - 1) if endpoints else (n - 1) * (n - 2)
        if pairs <= 0:
            return [None] * n
        f /= pairs
    elif rescale != "sets" and not directed:
        f /= 2
    return [x * f for x in values]


def networkx_scaled(values, n, directed, normalized, endpoints, rescale, sampled):
    """NetworkX's scaling (_rescale of networkx/algorithms/centrality/betweenness.py, BSD): the subset
    sums of an undirected network halved; with sampled sources, a node that is a source has k - 1 of
    them and every other node k. Values of fewer than two other nodes stay as they are."""
    big = n if endpoints else n - 1
    if big < 2:
        return values
    corr = 1 if directed else 2
    if rescale == "networkx_subset" or sampled is None or endpoints:
        k = big if (rescale == "networkx_subset" or sampled is None) else len(sampled)
        f = Fraction(1, k * (big - 1)) if normalized else Fraction(big, k * corr)
        return [x * f for x in values]
    k = len(sampled)
    src = set(sampled)
    out = []
    for v, x in enumerate(values):
        here = k - 1 if v in src else k
        if here < 1:
            out.append(None)
        else:
            out.append(x * (Fraction(1, here * (big - 1)) if normalized else Fraction(big, here * corr)))
    return out


def rescale_edges(values, n, directed, normalized, rescale, sampled):
    """As rescale_nodes, an edge being on the paths of any of the n (n - 1) ordered pairs."""
    f = Fraction(n, len(sampled)) if rescale == "pivots" and n else Fraction(1)
    if normalized:
        if n < 2:
            return [None] * len(values)
        f /= n * (n - 1)
    elif rescale != "sets" and not directed:
        f /= 2
    return [x * f for x in values]


def equal_split_edges(p, sources, targets):
    """Arc values under NetworkX's subset accumulation: from each source s,
    walking the shortest-path DAG from the farthest node back, a target w
    passes sigma_sv / sigma_sw (1 + delta_w) to each predecessor v, and any
    other node w passes delta_w in equal parts to its predecessors (not in
    proportion to sigma_sv, as in the documented formula). Distances and
    path counts are exact (rationals; parallel arcs counted once)."""
    tset = set(targets)
    out = {arc: Fraction(0) for arc in p.arcs}
    for s in sources:
        reach = p.order[s]
        pred = {w: p.preds(s, w) for w in reach if w != s}
        delta = {v: Fraction(0) for v in reach}
        sig = p.sigma[s]
        for w in reversed(reach):
            if w == s:
                continue
            for v in pred[w]:
                if w in tset:
                    c = Fraction(sig[v], sig[w]) * (1 + delta[w])
                else:
                    c = delta[w] / len(pred[w])
                out[(v, w)] += c
                delta[v] += c
    return out


def betweenness(fx, e):
    n = fx.n
    weighted = bool(e.get("weighted"))
    distinct = e.get("parallel", "distinct") == "distinct"
    p = paths(fx, weighted, distinct)
    if p.negative_cycle:
        return [UNDEFINED] * (len(fx.src) if e.get("output", "nodes") == "edges" else n)
    if p.too_many:
        raise unit.Declined("more shortest paths over lengths of 0 or below than are listed one by one")
    if p.cyclic and e.get("edge_split") == "networkx":
        raise unit.Declined("a cycle of length 0 among the predecessors, which NetworkX's split walks without an end")
    sampled = None
    if "sample" in e:
        k = min(int(e["sample"]), n)
        sources = sampled_sources(n, k, int(e.get("seed", 1)))
        sampled = sources
    else:
        sources = node_subset(n, e.get("sources", "all"))
    targets = node_subset(n, e.get("targets", "all"))
    rescale = e.get("rescale", "unordered")
    normalized = bool(e.get("normalized", False))
    if e.get("output", "nodes") == "edges":
        m = len(fx.src)
        if e.get("edge_split") == "networkx":
            pair_value = equal_split_edges(p, sources, targets)
        else:
            pair_value = {}
            for (u, v) in p.arcs:
                pair_value[(u, v)] = sum((p.arc_share(s, u, v, t) for s in sources
                                          for t in targets if s != t), Fraction(0))
        vals = [Fraction(0)] * m
        groups = {}
        for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
            key = (a, b) if fx.directed else (min(a, b), max(a, b))
            groups.setdefault(key, []).append(i)
        for key, edges in groups.items():
            a, b = key
            if a == b:
                continue
            arcs = [(a, b)] if fx.directed else [(a, b), (b, a)]
            shortest = min(p.edge_len[i] for i in edges)
            tied = [i for i in edges if p.edge_len[i] == shortest]
            for (u, v) in arcs:
                val = pair_value.get((u, v), Fraction(0))
                if distinct:
                    for i in tied:
                        vals[i] += val
                else:
                    for i in tied:
                        vals[i] += val / len(tied)
        return [mark(x) for x in rescale_edges(vals, n, fx.directed, normalized, rescale,
                                               sampled)]
    endpoints = bool(e.get("endpoints", False))
    tset = set(targets)
    vals = [Fraction(0)] * n
    for s in sources:
        for t in targets:
            if s == t:
                continue
            for v in range(n):
                share = p.node_share(s, v, t)
                if share:
                    vals[v] += share
            if endpoints and p.d[s][t] is not None:
                vals[s] += 1
                vals[t] += 1
    del tset
    return [mark(x) for x in rescale_nodes(vals, n, fx.directed, normalized, endpoints, rescale,
                                           sampled)]


def percolation(fx, e):
    n = fx.n
    if n <= 2:
        return [UNDEFINED] * n
    p = paths(fx, bool(e.get("weighted")), e.get("parallel", "collapse") == "distinct")
    if p.negative_cycle:
        return [UNDEFINED] * n
    if p.too_many:
        raise unit.Declined("more shortest paths over lengths of 0 or below than are listed one by one")
    x = [Fraction(v).limit_denominator(1000) for v in states(n)]
    total = sum(x)
    out = []
    for v in range(n):
        acc = Fraction(0)
        undefined = False
        for s in range(n):
            for t in range(n):
                if s == t or v in (s, t):
                    continue
                share = p.node_share(s, v, t)
                if total - x[v] == 0:
                    if p.d[s][v] is not None:
                        undefined = True
                    continue
                acc += share * x[s] / (total - x[v])
        out.append(UNDEFINED if undefined else float(acc / (n - 2)))
    return out


def load(fx, e):
    """The load of Goh, Kahng and Kim (2001): every node sends one unit to every other node it reaches
    (within the cutoff) along the shortest paths, split in equal parts at every node among the next
    nodes, and a node's load is what passes through it. Computed on the network with its arcs turned
    round, where the unit from the target goes back over the nodes just before. The units of one source are taken together: at every
    node they are split in the same parts, so what passes is the sum of what each would give."""
    n = fx.n
    back = copy.copy(fx)
    back.src, back.tgt = fx.tgt, fx.src
    p = paths(back, bool(e.get("weighted")), False)
    if p.negative_cycle:
        return [UNDEFINED] * n
    if p.cyclic:
        raise unit.Declined("a cycle of length 0: the load passed from predecessor to predecessor has no end")
    cutoff = e.get("cutoff")
    lim = None if cutoff is None else Fraction(cutoff)
    vals = [Fraction(0)] * n
    for s in range(n):
        reach = [v for v in range(n) if p.d[s][v] is not None and (lim is None or p.d[s][v] <= lim)]
        inside = set(reach)
        preds = {v: [u for u in p.preds(s, v) if u in inside] for v in reach}
        flow = dict.fromkeys(reach, Fraction(1))            # each its own unit, and those that pass
        for w in reversed(p.order[s]):
            if w != s and w in inside:
                for u in preds[w]:
                    flow[u] += flow[w] / len(preds[w])
        for v in reach:
            if v != s:
                vals[v] += flow[v] - 1
    if e.get("normalized"):
        if n < 3:
            # 0 / 0: no pair of other nodes; `below: zero` is a tool's reading
            return [0.0 if e.get("below") == "zero" else UNDEFINED] * n
        vals = [x / ((n - 1) * (n - 2)) for x in vals]
    return [float(x) for x in vals]


def edge_load(fx, e):
    """The load of Goh, Kahng and Kim (2001) on the edges: every node sends one unit to every other
    node it reaches (within the cutoff), the unit going along the shortest paths and splitting in
    equal parts at every node among the next nodes; an edge's load is what goes through it. Parallel
    edges are one way. For every edge (u, v) the load of the arc from u to v and that of the arc from
    v to u (0 where there is none); an undirected edge has one load, both ways together. In rational
    arithmetic, all units for one target t taken together, from the farthest node inward."""
    n = fx.n
    cutoff = e.get("cutoff")
    into = [set() for _ in range(n)]
    out = [set() for _ in range(n)]
    for a, b in zip(fx.src, fx.tgt):
        for u, v in [(a, b)] if fx.directed else [(a, b), (b, a)]:
            if u != v:
                into[v].add(u)
                out[u].add(v)
    total = {}
    for t in range(n):
        dist, order = {t: 0}, [t]
        for v in order:
            if cutoff is None or dist[v] < cutoff:
                for u in into[v]:
                    if u not in dist:
                        dist[u] = dist[v] + 1
                        order.append(u)
        carried = {v: Fraction(1) for v in order}
        for u in reversed(order[1:]):
            nexts = [v for v in out[u] if v in dist and dist[v] == dist[u] - 1]
            for v in nexts:
                share = carried[u] / len(nexts)
                carried[v] += share
                total[(u, v)] = total.get((u, v), 0) + share
    rows = []
    for a, b in zip(fx.src, fx.tgt):
        there, back = (0, 0) if a == b else (total.get((a, b), 0), total.get((b, a), 0))
        rows.append((float(there), float(back)) if fx.directed else (float(there + back),) * 2)
    return rows


def conductances(fx, weighted, as_resistance):
    """Total conductance of every unordered pair, and per-edge conductances."""
    n = fx.n
    c = np.zeros((n, n))
    per_edge = []
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = fx.weights[i] if (weighted and fx.weighted) else 1.0
        if as_resistance and w == 0:
            raise unit.Declined("a resistance of 0: its conductance has no number")
        g = 1.0 / w if as_resistance else w
        per_edge.append(0.0 if a == b else g)
        if a != b:
            c[a, b] += g
            c[b, a] += g
    return c, per_edge


def components(c):
    n = c.shape[0]
    comp = [-1] * n
    k = 0
    for s in range(n):
        if comp[s] >= 0:
            continue
        stack = [s]
        comp[s] = k
        while stack:
            v = stack.pop()
            for u in np.nonzero(c[v])[0]:
                if comp[u] < 0:
                    comp[u] = k
                    stack.append(u)
        k += 1
    return comp, k


def edge_currents(c, lp):
    """The pairs (a, b) with a tie, a < b, and X[pair, s] = c_ab (Y_as - Y_bs), Y the pseudo-inverse: the
    current on the pair when one unit enters at s and leaves evenly everywhere, at most 1 in size. The current
    from s to t is X[., s] - X[., t]. The differences of Y, which can cancel, are taken in decimals."""
    pairs = [(a, b) for a in range(c.shape[0]) for b in range(a + 1, c.shape[0]) if c[a, b] > 0]
    with laplacian.precision(c):
        x = [(lp[a] - lp[b]) * decimal.Decimal(float(c[a, b])) for a, b in pairs]
    return pairs, np.array(x, dtype=float).reshape(len(pairs), c.shape[0])


def throughputs(n, pairs, x, s, t):
    """Node throughputs and edge currents (absolute, per unordered pair)."""
    flow = np.abs(x[:, s] - x[:, t])
    cur = np.zeros((n, n))
    ends = np.array(pairs, dtype=int).reshape(-1, 2)
    cur[ends[:, 0], ends[:, 1]] = flow
    cur[ends[:, 1], ends[:, 0]] = flow
    return 0.5 * cur.sum(axis=1), cur


def current_flow(fx, e):
    n = fx.n
    weighted = bool(e.get("weighted"))
    as_res = e.get("weights_as", "strength") == "distance"
    c, per_edge = conductances(fx, weighted, as_res)
    comp, k = components(c)
    edges = e.get("output", "nodes") == "edges"
    m = len(fx.src)
    if k > 1:
        return [UNDEFINED] * (m if edges else n)
    pairs, x = edge_currents(c, laplacian.pinv(c))
    normalized = e.get("normalized", True)
    # cx_cfb_approx_exact: the measure itself, over all pairs, which the tool's estimate is held to
    fn = "cx_current_flow" if e.get("against") == "exact" else e["fn"]
    node = np.zeros(n)
    pair_cur = np.zeros((n, n))
    if fn == "cx_current_flow":
        if n < 3 and normalized:
            return [UNDEFINED] * (m if edges else n)    # the mean over the pairs of other nodes, of which there are none
        for s, t in itertools.combinations(range(n), 2):
            tau, cur = throughputs(n, pairs, x, s, t)
            tau[s] = tau[t] = 0.0
            node += tau
            pair_cur += cur
        scale = 2.0 / ((n - 1) * (n - 2)) if normalized else 1.0
        node *= scale
        pair_cur *= 0.5 * scale
    elif fn == "cx_current_flow_subset":
        if n < 3 and normalized:
            return [UNDEFINED] * (m if edges else n)
        src = node_subset(n, e.get("sources", "even"))
        tgt = node_subset(n, e.get("targets", "thirds"))
        for s in src:
            for t in tgt:
                if s == t:
                    continue
                tau, cur = throughputs(n, pairs, x, s, t)
                # The definition leaves the endpoints out. NetworkX (cx_cfb_subset_nx, its reading:
                # current_flow_betweenness_subset.py and flow_matrix.py, BSD) credits each with
                # half the unit current it sends or receives ...
                tau[s] = tau[t] = 0.5 if e.get("networkx") else 0.0
                node += tau
                pair_cur += 0.5 * cur
        scale = 1.0 / ((n - 1) * (n - 2)) if normalized else 1.0
        node *= scale
        pair_cur *= scale
        if e.get("networkx") and normalized:
            # ... and subtracts the endpoint share of the all-pairs measure,
            # 1 / (n - 2), from every node whatever the subsets (F095).
            node -= 1.0 / (n - 2)
            looped = {a for a, b in zip(fx.src, fx.tgt) if a == b}
            if looped and not edges:
                # A loop of conductance 1 at v carries what an edge from v to the grounded node
                # would, the first of the reverse Cuthill-McKee ordering: the row of the incidence
                # matrix holds one end alone. The sum over the pairs of |C_vs - C_vt|, C the inverse
                # of the Laplacian without the grounded node, is added at v.
                ground = cuthill_mckee(fx)[0]
                rest = [v for v in range(n) if v != ground]
                inverse = np.zeros((n, n))
                inverse[np.ix_(rest, rest)] = np.linalg.inv((np.diag(c.sum(axis=1)) - c)[np.ix_(rest, rest)])
                for v in looped:
                    node[v] += scale * math.fsum(abs(inverse[v, s] - inverse[v, t]) for s in src for t in tgt)
    elif fn == "cx_current_flow_approx":
        drawn = approximation_pairs(fx, int(e.get("seed", 1)), float(e.get("epsilon", 0.5)))
        if not drawn or (n < 3 and normalized):
            return [UNDEFINED] * n                      # the mean of no pair, or 0/0 in the scale (n - 1)(n - 2)
        cstar = n * (n - 1) / ((n - 1.0) * (n - 2.0))
        for s, t in drawn:
            tau, _ = throughputs(n, pairs, x, s, t)
            tau[s] = tau[t] = 0.0
            node += tau
        node *= cstar / len(drawn)
        if not normalized:
            node *= (n - 1.0) * (n - 2.0) / 2.0
    if edges:
        out = []
        for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
            out.append(0.0 if a == b else float(pair_cur[a, b] * per_edge[i] / c[a, b]))
        return out
    return [float(x) for x in node]


def resistance_matrix(fx, weighted, as_res):
    n = fx.n
    c, _ = conductances(fx, weighted, as_res)
    comp, k = components(c)
    r = np.full((n, n), np.inf)
    for q in range(k):
        nodes = [v for v in range(n) if comp[v] == q]
        sub = c[np.ix_(nodes, nodes)]
        r[np.ix_(nodes, nodes)] = laplacian.resistances(sub).astype(float)
    np.fill_diagonal(r, 0.0)
    return r


def adjacency(fx, weighted):
    """Parallel edges summed, a self-loop once on the diagonal."""
    n = fx.n
    a = np.zeros((n, n))
    for i, (u, v) in enumerate(zip(fx.src, fx.tgt)):
        w = fx.weights[i] if (weighted and fx.weighted) else 1.0
        a[u, v] += w
        if u != v:
            a[v, u] += w
    return a


def kemeny(fx, weighted):
    a = adjacency(fx, weighted)
    _, k = components(a - np.diag(np.diag(a)))
    if k > 1:
        return UNDEFINED
    d = a.sum(axis=1)
    if fx.n == 0:
        return UNDEFINED       # no walk
    if fx.n == 1:
        return 0.0
    # K = sum over i < j of d_i d_j R_ij / D, D the sum of d and R the resistance distances: the commute time of
    # i and j is D R_ij (Chandra et al. 1989), a self-loop counting in d as a step that stays
    r = laplacian.resistances(a - np.diag(np.diag(a))).astype(float)
    return float(sum(d[i] * d[j] * r[i, j] for i in range(fx.n) for j in range(i)) / d.sum())


def return_deviation(c, m):
    """The standard deviation of the return time to each node, sqrt(2 sum_s M(s, i) - n (n + 1)) with M the mean
    first-passage times (formula 1 of Kermarrec, Le Merrer, Sericola and Tredan 2009), of the walk that goes from i
    to j with probability c_ij / m_i and stays with what is left: c symmetric with a zero diagonal, connected, m the
    nodes' weights. The walk is reversible, so M(s, i) = 1/2 sum_k m_k (R_si + R_ik - R_sk), R the resistance
    distances of the conductances c (Tetali 1991), and M(i, i) = sum(m) / m_i."""
    n = len(m)
    if n == 1:
        return [0.0]
    r = laplacian.resistances(c)
    with laplacian.precision(c):
        m = [decimal.Decimal(float(x)) for x in m]
        total = sum(m)
        by = [sum(m[k] * r[i, k] for k in range(n)) for i in range(n)]
        out = []
        for i in range(n):
            first = sum((total * r[s, i] + by[i] - by[s]) / 2 for s in range(n) if s != i) + total / m[i]
            var = 2 * first - n * (n + 1)
            # A return that always takes the same time (two nodes and one tie: 2 steps) has variance 0, and what the last
            # digits carried leave of it may be below 0; half the digits are more than the resistances lose.
            if abs(var) <= first.scaleb(-(decimal.getcontext().prec // 2)):
                var = decimal.Decimal(0)
            out.append(float(var.sqrt()) if var >= 0 else UNDEFINED)
        return out


def second_order(fx, weighted):
    """Second-order centrality: the standard deviation of the return time of a walk.

    Without weights the walk of Kermarrec, Le Merrer, Sericola and Tredan (2009), Algorithm 1: at i choose a neighbour j
    uniformly and go there if a uniform number of [0, 1] is at most d_i / d_j, else stay, so a step from i to j has
    probability min(1/d_i, 1/d_j) and every node is visited equally often. The paper's network is simple: a
    neighbour is another node, so loops and the copies of an edge do not count.
    What NetworkX computes is a reading of its own (readings_definition_oracle.py networkx_second_order).
    Weighted, the walk NetworkX documents, an extension the paper does not have: each edge with probability w / d_max;
    a loop of the input is a step that stays."""
    n = fx.n
    a = adjacency(fx, weighted)
    c = a - np.diag(np.diag(a))
    _, k = components(c)
    if k > 1:
        return [UNDEFINED] * n
    if weighted:
        return return_deviation(c, [a.sum(axis=1).max()] * n)
    near = c > 0
    d = near.sum(axis=1)
    return return_deviation(np.where(near, 1.0 / np.maximum(np.maximum(d[:, None], d[None, :]), 1), 0.0), [1.0] * n)


def binary(fx, loop=1.0):
    n = fx.n
    a = np.zeros((n, n))
    for u, v in zip(fx.src, fx.tgt):
        a[u, v] = a[v, u] = loop if u == v else 1.0
    return a


def walk_series(a, n):
    """The scaled powers A^k / k!, k = 0..K, in extended precision, with K
    large enough that the tail of the series past K is below 1e-24 of the
    smallest positive entry of e^A (and K >= n, so every pair joined by a walk
    has its first term). Every term is non-negative, so the sums lose no
    digits to cancellation."""
    rho = float(a.sum(axis=1).max()) if n else 0.0
    p = np.eye(n, dtype=np.longdouble)
    powers = [p]
    total = p.copy()
    k = 0
    while True:
        k += 1
        p = a @ p / k
        powers.append(p)
        total += p
        # tail past k: sum_{j>k} rho^j / j! <= rho^(k+1)/(k+1)! / (1 - rho/(k+2))
        if k >= n and k + 2 > 2 * rho:
            nxt = math.exp((k + 1) * math.log(rho) - math.lgamma(k + 2)) if rho > 0 else 0.0
            tail = nxt / (1 - rho / (k + 2))
            if tail <= 1e-24 * float(total[total > 0].min()):
                return powers, total


def communicability_betweenness(fx, loop=1.0, below_three=UNDEFINED):
    """Estrada, Higham and Hatano's communicability betweenness:
    sum over p != q (both != r, G_pq > 0) of (G - G^(r))_pq / G_pq,
    G = e^A, G^(r) = e^A with node r's edges removed. The difference counts
    the walks from p to q that visit r, weighted by 1/length!. Splitting each
    such walk at its first visit to r gives
        (G - G^(r))_pq = sum_{i>=1, j>=0} h_i(p) w_j(q) / (i+j)!,
    h_i = B^(i-1) A e_r (walks reaching r first at step i, B = A without r's
    edges), w_j = (A^j)_r. (Removing r's edges is a subtraction of two nearly
    equal exponentials on long cycles, which loses most digits in double
    precision; this form adds non-negative terms only.) Extended precision
    (long double) throughout. Below three nodes no pair is left: the sum and its number of
    terms are 0, no value (`below_three` for the reading of a tool that writes one)."""
    n = fx.n
    if n < 3:
        return [below_three] * n
    a = binary(fx, loop).astype(np.longdouble)
    powers, g = walk_series(a, n)
    K = len(powers) - 1
    # c[i, j] = i! j! / (i+j)!, so that h_i/i! * c * w_j/j! = h_i w_j / (i+j)!
    c = np.ones((K + 1, K + 1), dtype=np.longdouble)
    for i in range(1, K + 1):
        for j in range(K + 1):
            c[i, j] = c[i - 1, j] * i / (i + j)
    w = np.stack([pk[:, :] for pk in powers])  # w[j] = A^j / j!
    out = []
    for r in range(n):
        b = a.copy()
        b[r, :] = 0
        b[:, r] = 0
        h = np.zeros((K + 1, n), dtype=np.longdouble)  # h[i] = B^(i-1) A e_r / i!
        h[1] = a[:, r]
        for i in range(2, K + 1):
            h[i] = b @ h[i - 1] / i
        wr = w[:, r, :]  # (A^j / j!)_{r, q}
        d = h.T @ c @ wr
        total = np.longdouble(0)
        for p_ in range(n):
            if p_ == r:
                continue
            for q in range(n):
                if q == p_ or q == r or g[p_, q] <= 0:
                    continue
                total += d[p_, q] / g[p_, q]
        out.append(total)
    return [float(x / ((n - 1) ** 2 - (n - 1))) for x in out]


def laplacian_centrality(fx, weighted, normalized):
    n = fx.n
    a = adjacency(fx, weighted)
    np.fill_diagonal(a, 0.0)
    lap = np.diag(a.sum(axis=1)) - a
    energy = float((lap ** 2).sum())
    out = []
    for i in range(n):
        keep = [j for j in range(n) if j != i]
        sub = lap[np.ix_(keep, keep)].copy()
        for k, j in enumerate(keep):
            sub[k, k] = lap[j, j] - abs(lap[j, i])
        drop = energy - float((sub ** 2).sum())
        if normalized:
            out.append(UNDEFINED if energy == 0 else drop / energy)
        else:
            out.append(drop)
    return out


def trophic_levels(fx, weighted, drop_loops=False):
    """Levine's (1980) levels: 1 at a basal node (one that feeds on nothing), elsewhere 1 plus
    the mean level of the prey weighted by the diet shares w_ji / k_i. With weights an arc of
    weight 0 is no feeding: it is a share of 0 in every diet, so it is left out before the basal
    nodes are found, and a node whose every incoming arc weighs 0 is basal. Levels exist where
    the equations of the remaining arcs determine them (some node basal, every node reached
    from a basal one). Returns (levels or None, the arcs used)."""
    n = fx.n
    edges = [(a, b, Fraction(fx.weights[i]) if (weighted and fx.weighted) else Fraction(1))
             for i, (a, b) in enumerate(zip(fx.src, fx.tgt)) if not (drop_loops and a == b)]
    edges = [t for t in edges if t[2] != 0]
    indeg = [0] * n
    for a, b, _ in edges:
        indeg[b] += 1
    basal = [v for v in range(n) if indeg[v] == 0]
    if not basal:
        return None, edges
    reach = set(basal)
    frontier = list(basal)
    while frontier:
        v = frontier.pop()
        for a, b, _ in edges:
            if a == v and b not in reach:
                reach.add(b)
                frontier.append(b)
    if len(reach) < n:
        return None, edges
    others = [v for v in range(n) if indeg[v] > 0]
    pos = {v: i for i, v in enumerate(others)}
    k = len(others)
    strength = [Fraction(0)] * n
    for a, b, w in edges:
        strength[b] += w
    if any(strength[v] == 0 for v in others):
        # arcs of weight 0 are gone and negative weights are refused before this (trophic), so
        # no node with prey has in-strength 0; kept as a guard for a caller that passes them
        return None, edges
    # s_i - sum_j (w_ji / k_i) s_j = 1 over non-basal i, basal levels 1.
    m = [[Fraction(0)] * (k + 1) for _ in range(k)]
    for i in range(k):
        m[i][i] = Fraction(1)
        m[i][k] = Fraction(1)
    for a, b, w in edges:
        i = pos[b]
        if a in pos:
            m[i][pos[a]] -= w / strength[b]
        else:
            m[i][k] += w / strength[b]
    for col in range(k):
        piv = next((r for r in range(col, k) if m[r][col] != 0), None)
        if piv is None:
            return None, edges
        m[col], m[piv] = m[piv], m[col]
        for r in range(k):
            if r != col and m[r][col] != 0:
                f = m[r][col] / m[col][col]
                m[r] = [x - f * y for x, y in zip(m[r], m[col])]
    levels = [Fraction(1)] * n
    for i, v in enumerate(others):
        levels[v] = m[i][k] / m[i][i]
    return levels, edges


def trophic(fx, e):
    weighted = bool(e.get("weighted"))
    what = e["what"]
    if weighted and fx.weighted and any(w < 0 for w in fx.weights):
        # Levine's level is 1 plus the mean level of the prey weighted by diet shares
        # w_ji / k_i; a negative weight makes a share negative, so the solution of the
        # equations is no such mean (arcs 0 -> 1 (1), 2 -> 1 (-2), 0 -> 2 (1) put node 1 at
        # 1 + (1 - 4) / (-1) = 4, above both its prey's levels plus 1), and an in-strength
        # of 0 leaves none (0 -> 1 (1), 2 -> 1 (-1)): no value
        return None
    if what == "levels":
        levels, _ = trophic_levels(fx, weighted)
        return [UNDEFINED] * fx.n if levels is None else [float(x) for x in levels]
    if what == "differences":
        levels, _ = trophic_levels(fx, weighted)
        if levels is None:
            return [UNDEFINED] * len(fx.src)
        return [float(levels[b] - levels[a]) for a, b in zip(fx.src, fx.tgt)]
    levels, edges = trophic_levels(fx, weighted, drop_loops=not e.get("cannibalism", False))
    if levels is None or not edges:
        return [UNDEFINED]
    # Johnson et al. (2014): q = sqrt(<x^2> - 1) over the arcs, each parallel arc counted as the
    # levels count it. The mean difference over the arcs is exactly 1 (sum the level equations
    # k_i s_i = k_i + sum_j a_ji s_j over the nodes), so q is their population standard deviation.
    vals = [levels[b] - levels[a] for a, b, _ in edges]
    mean = sum(vals) / len(vals)
    var = sum((x - mean) ** 2 for x in vals) / len(vals)
    return [math.sqrt(var)]


def reaching(fx, e):
    n = fx.n
    if n <= 1 or not fx.src:
        return [UNDEFINED] * (1 if e.get("what") == "global" else n)
    p = paths(fx, False, False)
    local = []
    for v in range(n):
        if fx.directed:
            local.append(Fraction(sum(1 for u in range(n) if u != v and p.d[v][u] is not None),
                                  n - 1))
        else:
            local.append(sum((1 / p.d[v][u] for u in range(n)
                              if u != v and p.d[v][u] is not None), Fraction(0)) / (n - 1))
    if e.get("what") == "global":
        top = max(local)
        return [float(sum(top - c for c in local) / (n - 1))]
    return [float(x) for x in local]


def dispersion(fx, e):
    nbrs = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            nbrs[a].add(b)
            nbrs[b].add(a)
    pairs = sorted({(a, b) for a, b in zip(fx.src, fx.tgt)} | {(b, a) for a, b in zip(fx.src, fx.tgt)})
    out = []
    for u, v in pairs:
        common = sorted(nbrs[u] & nbrs[v])
        total = 0
        for s, t in itertools.combinations(common, 2):
            if t in nbrs[s]:
                continue
            if (nbrs[s] & nbrs[t] & nbrs[u]) - {u, v}:
                continue
            total += 1
        emb = len(common)
        if e.get("normalized", True):
            alpha, b, c = float(e.get("alpha", 1.0)), float(e.get("b", 0.0)), float(e.get("c", 0.0))
            val = (total + b) ** alpha
            if emb + c != 0:
                val /= emb + c
            out.append(val)
        else:
            out.append(float(total))
    return out


def voterank(fx):
    """Zhang et al. (2016): every round each node scores the sum of the voting
    abilities of the nodes that vote for it (its out-neighbours in a digraph,
    as NetworkX reads it, every neighbour when undirected), the elected score
    nothing, the highest-scoring node is elected (first in node order on a
    tie) unless its score is 0, its ability drops to 0 and each neighbour it
    reaches loses 1 / <k> of its ability (not below 0)."""
    n = fx.n
    if n == 0:
        return []
    edges = list(zip(fx.src, fx.tgt))
    m = len(edges)
    avg = Fraction(m if fx.directed else 2 * m, n)
    ability = [Fraction(1)] * n
    elected = []
    for _ in range(n):
        score = [Fraction(0)] * n
        for u, v in edges:
            score[u] += ability[v]
            if not fx.directed:
                score[v] += ability[u]
        for u in elected:
            score[u] = Fraction(0)
        best = max(range(n), key=lambda u: (score[u], -u))
        if score[best] == 0:
            break
        elected.append(best)
        ability[best] = Fraction(0)
        for u, v in edges:
            if u == best or (not fx.directed and v == best):
                other = v if u == best else u
                ability[other] = max(ability[other] - 1 / avg, Fraction(0))
    return [float(v) for v in elected]


def compute(spec, fx):
    e = spec["params"]
    fn = e["fn"]
    n = fx.n
    if fn == "cx_betweenness_subset":
        return betweenness(fx, e)
    if fn == "cx_percolation":
        return percolation(fx, e)
    if fn == "cx_load":
        return load(fx, e)
    if fn == "cx_edge_load":
        return edge_load(fx, e)
    if fn in ("cx_current_flow", "cx_current_flow_subset", "cx_current_flow_approx"):
        return current_flow(fx, e)
    if fn == "cx_current_flow_closeness":
        if n <= 1:
            return [UNDEFINED] * n                      # 1 over the sum of no distance
        r = resistance_matrix(fx, bool(e.get("weighted")), e.get("weights_as", "strength") == "distance")
        return [mark(1.0 / r[v].sum()) if np.isfinite(r[v].sum()) else UNDEFINED for v in range(n)]
    if fn == "cx_resistance":
        r = resistance_matrix(fx, bool(e.get("weighted")), e.get("weights_as", "distance") == "distance")
        return [tuple(mark(r[i, j]) for j in range(n)) for i in range(n)]
    if fn == "cx_effective_resistance":
        if n == 0:
            return [UNDEFINED]
        r = resistance_matrix(fx, bool(e.get("weighted")), e.get("weights_as", "distance") == "distance")
        return [mark(sum(r[i, j] for i in range(n) for j in range(i + 1, n)))]
    if fn == "cx_kemeny":
        return [mark(kemeny(fx, bool(e.get("weighted"))))]
    if fn == "cx_second_order":
        return second_order(fx, bool(e.get("weighted")))
    if fn == "cx_communicability":
        g = scipy.linalg.expm(binary(fx, e.get("loop", 1.0)))
        return [tuple(float(g[i, j]) for j in range(n)) for i in range(n)]
    if fn == "cx_communicability_betweenness":
        return communicability_betweenness(fx, e.get("loop", 1.0), 0.0 if e.get("undefined") == "zero" else UNDEFINED)
    if fn == "cx_laplacian":
        return [mark(x) for x in laplacian_centrality(fx, bool(e.get("weighted")),
                                                      e.get("normalized", True))]
    if fn == "cx_trophic":
        return trophic(fx, e)
    if fn == "cx_reaching":
        return reaching(fx, e)
    if fn == "cx_dispersion":
        return dispersion(fx, e)
    if fn == "cx_voterank":
        return voterank(fx)
    raise ValueError(f"no definition oracle for {fn}")


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, spec, fx):
    name = fx.name
    if fx.n > MAX_NODES and spec["params"]["fn"] not in UNCAPPED:
        unit.within(fx.n, MAX_NODES)
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    ospec = spec["oracles"].get(ORACLE)
    if ospec is None or not applies(spec, fx):
        return None
    if name in ospec.get("undefined_on", []) or tags & set(ospec.get("undefined_when",
                                                                      [])):
        return None
    return compute(spec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
