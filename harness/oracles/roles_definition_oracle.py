#!/usr/bin/env python3
"""Golden values for reach, proximity prestige, edge betweenness,
information centrality, bridging, Burt's hierarchy, eigenvector
centralization, regular and automorphic equivalence, blockmodels,
classical scaling, and geospatial measures, computed from their
definitions (manifest/roles.yaml).

How each is computed:

- Distances come from the Floyd-Warshall recurrence in exact rational
  arithmetic, and shortest-path counts from a dynamic program over nodes in
  order of exact distance (no breadth-first search, bucket queue or
  Dijkstra's algorithm in floating point).
- Edge and node betweenness sum sigma_su sigma_vt / sigma_st pair by pair
  over every arc (u, v) on a shortest s-t path, in exact arithmetic (not
  Brandes' accumulation).
- Information centrality inverts B = L + J with numpy.
- Hierarchy follows Burt's constraint terms in exact arithmetic before the
  logarithms.
- Eigenvector centralization uses numpy's dense symmetric eigensolver (no
  power iteration).
- Regular equivalence is the greatest fixed point of the defining
  condition on pairs of nodes, found by deleting violating pairs (not by
  refining a partition, as CATREGE does). Automorphic equivalence enumerates
  every permutation of networks with at most 8 nodes.
- Classical scaling forms its matrix in exact fractions and finds the eigenvalues by Jacobi's
  rotations in extended precision (no LAPACK).
- Geospatial distances use Vincenty's atan2 formula for a sphere (not the
  haversine formula), and proximity networks compare every pair of points
  (no spatial index).

Undefined values (NaN) are written as nan (reference format 2, runner/cells.py).
With the weights as lengths, a cycle of negative length (a negative loop, or a node
whose distance to itself comes out negative; an undirected edge of negative length is
one, walked along and back) leaves no shortest distance between the nodes whose walks
can pass it: a value that reads such a distance is nan (reach within a limit and
proximity prestige per node, edge betweenness as a whole), as in distance_measures and
paths; reach without a limit reads no length and stands.

    python3 oracles/roles_definition_oracle.py
"""

from __future__ import annotations

import functools
import itertools
import math
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import DEFINITION_VERSION  # noqa: E402
import along_exact  # noqa: E402
import exact_lengths  # noqa: E402
import laplacian  # noqa: E402
import unit  # noqa: E402
from contacts import invested, tie_cells  # noqa: E402
from eigen_check import sharp_leading  # noqa: E402

ORACLE = "definition"
AREA = "roles"
MAX_NODES = 200         # every entry that no line below names: distances over all triples of nodes, and dearer ones
ONE_PASS = {"bridging_coefficient", "edge_lengths", "group_geometry"}   # over the edges, or over the nodes of a group: no limit
MAX_PAIRS_OF_CONTACTS = 2_000_000       # hierarchy beyond that many nodes: two contacts of one node, whole numbers, 2 s
MAX_NODES_ORBITS = 8     # automorphic equivalence: every permutation is tried
MAX_NODES_EDGE_BETWEENNESS = 1000       # n matrices of n x n are compared; and by the work, along_exact.py; MAX_NODES the long way
MAX_NODES_INFORMATION = 600     # information centrality alone (exact_inverse_diagonal), seconds at this size
ENUM_MAX_STEPS = 2_000_000  # path steps listed_edge_betweenness takes before giving up
EARTH_RADIUS_M = 6371008.7714
INF = None


# ---- Inputs derived from a fixture (data rules shared with the other oracles) ------

def partition_for(rule: str, n: int) -> list[int]:
    if rule == "mod3":
        return [v % 3 for v in range(n)]
    if rule == "mod2":
        return [v % 2 for v in range(n)]
    raise ValueError(rule)


def hash_unit(v: int, salt: int) -> float:
    h = ((v + 1) * 2654435761 + salt * 40503 + 12345) % 4294967296
    h = (h ^ (h >> 13)) * 1274126177 % 4294967296
    return h / 4294967296.0


def coordinates(crs: str, n: int):
    u = [hash_unit(v, 1) for v in range(n)]
    w = [hash_unit(v, 2) for v in range(n)]
    if crs == "lonlat":
        return ([360.0 * a - 180.0 for a in u],
                [math.degrees(math.asin(2.0 * b - 1.0)) for b in w])
    return ([100.0 * a for a in u], [100.0 * b for b in w])


def mds_input(fx):
    """Hop distances on the undirected simple reading, by repeated
    relaxation; unreachable pairs get the largest finite distance plus 1."""
    n = fx.n
    d = [[math.inf] * n for _ in range(n)]
    for v in range(n):
        d[v][v] = 0.0
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            d[a][b] = d[b][a] = 1.0
    for k in range(n):
        for i in range(n):
            for j in range(n):
                if d[i][k] + d[k][j] < d[i][j]:
                    d[i][j] = d[i][k] + d[k][j]
    finite = [x for row in d for x in row if x != math.inf]
    fill = max(finite) + 1.0 if finite else 1.0
    return [[fill if x == math.inf else x for x in row] for row in d]


# ---- Arcs, distances, and path counts --------------------------------------------

def arcs(fx, mode="out", weighted=False, strength=False):
    """(u, v, edge, length) for every arc in the direction of `mode`.
    Undirected edges give two arcs; loops are dropped (they are never on a
    shortest path)."""
    out = []
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            continue
        if weighted:
            w = Fraction(fx.weights[e])
            if strength and w == 0:
                continue  # length 1/0 = +infinity: no path uses the edge
            length = 1 / w if strength else w
        else:
            length = Fraction(1)
        if not fx.directed or mode == "all":
            out.append((a, b, e, length))
            out.append((b, a, e, length))
        elif mode == "out":
            out.append((a, b, e, length))
        else:
            out.append((b, a, e, length))
    return out


def floyd(n, arc_list):
    return exact_lengths.distances(n, [(u, v, length) for u, v, _, length in arc_list])


def in_whole_numbers(n, arc_list):
    """(the arcs, `floyd`), every length and distance times one scale: whole numbers, compared sooner."""
    scale, d = exact_lengths.whole_distances(n, [(u, v, length) for u, v, _, length in arc_list])
    return [(u, v, e, exact_lengths.whole(length, scale)) for u, v, e, length in arc_list], d


def negative_loops(fx, weighted, strength=False):
    """Nodes with a loop of negative length (weight w, or 1/w read as a strength): `arcs`
    drops loops, which lie on no shortest path unless negative; a negative one is a cycle of
    negative length by itself."""
    if not weighted:
        return set()
    return {a for a, b, w in zip(fx.src, fx.tgt, fx.weights) if a == b and w < 0}


def undefined_pairs(n, d, loops=frozenset()):
    """und[i][j]: no shortest distance from i to j exists, because a walk from i to j can pass
    a cycle of negative length and go round it without end (Floyd-Warshall's number there then
    depends on its order of updates). Every node of such a cycle comes out at a negative
    distance from itself (the cycle is a closed walk through it), or carries a negative loop;
    reachability does not depend on the lengths, so i reaches j through a cycle node c exactly
    when d[i][c] and d[c][j] are not INF. None when every distance is defined."""
    bad = [c for c in range(n) if d[c][c] < 0 or c in loops]
    if not bad:
        return None
    return [[any(d[i][c] is not INF and d[c][j] is not INF for c in bad) for j in range(n)]
            for i in range(n)]


def path_counts(n, arc_list, d):
    """sigma[s][t]: number of shortest s-t paths, each arc distinct."""
    sigma = [[0] * n for _ in range(n)]
    into = defaultdict(list)
    for u, v, _, length in arc_list:
        into[v].append((u, length))
    for s in range(n):
        order = sorted((t for t in range(n) if d[s][t] is not INF), key=lambda t: d[s][t])
        sigma[s][s] = 1
        for t in order:
            if t == s:
                continue
            sigma[s][t] = sum(sigma[s][u] for u, length in into[t]
                              if d[s][u] is not INF and d[s][u] + length == d[s][t])
    return sigma


def listed_edge_betweenness(n, m, al, d):
    """Sum over ordered pairs (s, t) of the share of shortest s-t paths through each edge, the
    paths listed one by one: from every s, a depth-first search along the arcs u -> v with
    d(s, u) + len = d(s, v) that never revisits a node (a path, not a walk; parallel arcs are
    distinct paths). Used where an arc has length 0 or below (edge_betweenness): both ends of a zero-length edge then precede
    each other, so the predecessor arcs hold a cycle and the products sigma(s, u) sigma(v, t) of
    the formula below count walks through it (6 on edge 0-2 of the network 0-1 length 2, 0-2 length 0,
    where an edge of three nodes is on at most 3 paths). None after ENUM_MAX_STEPS steps."""
    out_arcs = defaultdict(list)
    for u, v, e, length in al:
        out_arcs[u].append((v, e, length))
    eb = [Fraction(0)] * m
    steps = 0
    for s in range(n):
        ds = d[s]
        tight = {u: [(v, e) for v, e, length in out_arcs[u]
                     if ds[u] is not INF and ds[v] is not INF and ds[u] + length == ds[v]]
                 for u in range(n)}
        count = [0] * n
        through = [defaultdict(int) for _ in range(n)]
        on_path = [False] * n
        on_path[s] = True
        edges = []
        stack = [iter(tight[s])]
        while stack:
            nxt = next(stack[-1], None)
            if nxt is None:
                stack.pop()
                if edges:
                    on_path[edges.pop()[0]] = False
                continue
            v, e = nxt
            if on_path[v]:
                continue
            steps += 1
            if steps > ENUM_MAX_STEPS:
                return unit.nothing(f"more than {ENUM_MAX_STEPS} steps along edges of length 0 to list the shortest paths")
            on_path[v] = True
            edges.append((v, e))
            count[v] += 1
            for _, f in edges:
                through[v][f] += 1
            stack.append(iter(tight[v]))
        for t in range(n):
            for f, c in through[t].items():
                eb[f] += Fraction(c, count[t])
    return eb


def edge_betweenness(fx, weighted, strength, normalized):
    n, m = fx.n, len(fx.src)
    if weighted and strength and any(w < 0 for w in fx.weights):
        return unit.nothing("a strength below 0: 1 / w is no length")
    al, loops = arcs(fx, "out", weighted, strength), negative_loops(fx, weighted, strength)
    if not loops and all(length > 0 for _, _, _, length in al):         # no cycle of length 0 or below
        unit_length = exact_lengths.scale_of(length for _, _, _, length in al)
        whole = [(u, v, e, exact_lengths.whole(length, unit_length)) for u, v, e, length in al]
        shares = along_exact.along(n, [(u, v, length) for u, v, _, length in whole])
        if shares is not None:
            shortest, eb = along_exact.least([(u, v, length) for u, v, _, length in whole]), [Fraction(0)] * m
            for u, v, e, length in whole:
                if length == shortest[u, v][0]:
                    eb[e] += shares[u, v]
            return scaled_edge_betweenness(fx, eb, normalized)
    unit.within(n, MAX_NODES)               # the long way, over all triples of nodes
    al, d = in_whole_numbers(n, al)
    und = undefined_pairs(n, d, loops)
    if und is not None and any(und[s][t] for s in range(n) for t in range(n) if s != t):
        # a pair without a shortest distance has no shortest paths to share out
        return [math.nan] * m
    if any(length <= 0 for _, _, _, length in al):
        # an arc of length 0 or below: ordering by distance is not a topological order of the
        # shortest-path arcs (both ends of a zero-length arc tie; a negative arc leads to a
        # nearer node, and arcs of lengths 1 and -1 close a cycle of length 0), so the paths
        # are listed one by one
        eb = listed_edge_betweenness(n, m, al, d)
        if eb is None:
            return None
        return scaled_edge_betweenness(fx, eb, normalized)
    sigma = path_counts(n, al, d)
    eb = [Fraction(0)] * m
    for u, v, e, length in al:
        for s in range(n):
            if d[s][u] is INF or d[s][u] + length != d[s][v]:
                continue        # the arc is on no shortest path from s
            for t in range(n):
                if t == s or d[v][t] is INF or d[s][t] is INF:
                    continue
                if d[s][u] + length + d[v][t] == d[s][t]:
                    eb[e] += Fraction(sigma[s][u] * sigma[v][t], sigma[s][t])
    return scaled_edge_betweenness(fx, eb, normalized)


def scaled_edge_betweenness(fx, eb, normalized):
    n, m = fx.n, len(fx.src)
    scale = Fraction(1) if fx.directed else Fraction(1, 2)
    if normalized:
        if n < 2:
            return [math.nan] * m
        pairs = n * (n - 1) if fx.directed else Fraction(n * (n - 1), 2)
        scale = scale / pairs
    return [float(x * scale) for x in eb]


def node_betweenness(fx):
    n = fx.n
    al, d = in_whole_numbers(n, arcs(fx, "out"))
    sigma = path_counts(n, al, d)
    b = [Fraction(0)] * n
    for v in range(n):
        for s in range(n):
            if s == v or d[s][v] is INF:
                continue
            for t in range(n):
                if t in (s, v) or d[v][t] is INF or d[s][t] is INF:
                    continue
                if d[s][v] + d[v][t] == d[s][t]:
                    b[v] += Fraction(sigma[s][v] * sigma[v][t], sigma[s][t])
    if not fx.directed:
        b = [x / 2 for x in b]
    return b


def reach(fx, spec):
    k = spec["k"]
    weighted = spec.get("weighted", False)
    strength = spec.get("weights_as") == "strength"
    mode = spec.get("mode", "out")
    d = floyd(fx.n, arcs(fx, mode, weighted, strength))
    limit = None if k == "inf" else Fraction(k)
    # Reach without a limit asks only whether a path exists, which the lengths do not change;
    # within a limit it reads node i's distances, none of which may pass a negative cycle.
    und = None if limit is None else undefined_pairs(fx.n, d, negative_loops(fx, weighted, strength))
    out = []
    for i in range(fx.n):
        if und is not None and any(und[i][j] for j in range(fx.n) if j != i):
            out.append(math.nan)
            continue
        c = sum(1 for j in range(fx.n) if j != i and d[i][j] is not INF
                and (limit is None or d[i][j] <= limit))
        if spec.get("normalized"):
            out.append(math.nan if fx.n < 2 else c / (fx.n - 1))
        else:
            out.append(float(c))
    return out


def proximity_prestige(fx, spec):
    """Lin (1976): (|I_i| / (n - 1)) / (mean distance from the influence
    domain I_i, the nodes that reach i). An empty domain has no mean distance; its share of the
    others is 0 and the index is set to 0, the convention the entry names."""
    weighted = spec.get("weighted", False)
    d = floyd(fx.n, arcs(fx, "out", weighted))
    n = fx.n
    und = undefined_pairs(n, d, negative_loops(fx, weighted))
    out = []
    for i in range(n):
        dom = [d[j][i] for j in range(n) if j != i and d[j][i] is not INF]
        if not dom:
            out.append(0.0)
            continue
        if und is not None and any(und[j][i] for j in range(n) if j != i):
            out.append(math.nan)  # a distance into i passes a negative cycle
            continue
        size = len(dom)
        total = sum(dom, Fraction(0))
        if total == 0:
            # mean distance 0 (zero lengths, or negative ones that cancel): no reciprocal, and
            # no value, as for a distance of 0 in compactness (groups_definition_oracle.py)
            return unit.nothing("the distances to a node are 0 in all: no reciprocal")
        out.append(float(Fraction(size, n - 1) / (total / size)))
    return out


# ---- Information centrality and bridging ------------------------------------------

def exact_inverse_diagonal(ties, k):
    """[the diagonal of (L + J)^-1], as Fractions within 2^-90 of the exact ones relative to its norm, L the
    Laplacian of `ties` ({(i, j): weight}) on k nodes, connected. A double-precision inverse X is
    corrected by X (I - (L + J) X), the residual computed in exact integers (L + J is a sum of
    dyadic numbers), until the residual is below 2^-100: each step squares it, whatever the
    conditioning, as long as the first one is below 1. None where it is not."""
    unit = max(Fraction(x).denominator for x in ties.values())        # a power of 2: floats are dyadic
    w = [(i, j, int(Fraction(x) * unit)) for (i, j), x in ties.items()]
    a = np.zeros((k, k))
    for i, j, x in w:
        a[i, j] = a[j, i] = x / unit
    try:
        x0 = np.linalg.inv(np.diag(a.sum(axis=1)) - a + 1.0)
    except np.linalg.LinAlgError:
        return None
    bits = 160
    x = np.frompyfunc(int, 1, 1)(np.ldexp(x0, bits))              # a power of 2 more: no rounding
    for _ in range(8):
        r = np.empty((k, k), dtype=object)
        r[:] = x.sum(axis=0) * unit                                   # J X
        for i, j, c in w:                                             # L X
            d = (x[i] - x[j]) * c
            r[i] = r[i] + d
            r[j] = r[j] - d
        r = -r
        r[np.diag_indices(k)] = r.diagonal() + (unit << bits)         # I - (L + J) X, times unit 2^bits
        size = max(r.max(), -r.min())
        if Fraction(size * k, unit << bits) >= Fraction(1, 2):
            return None
        if size * k <= (unit << bits) >> 100:
            return [Fraction(x[i, i], 1 << bits) for i in range(k)]
        shift = size.bit_length() - 60                                # the residual's leading bits, as doubles
        lead = (r >> shift if shift > 0 else r).astype(float)
        step = x0 @ lead                                              # times 2^shift / (unit 2^bits)
        x = x + np.frompyfunc(int, 1, 1)(np.ldexp(step, max(shift, 0) - unit.bit_length() + 1))
    return None


def information_centrality(fx, weighted):
    n = fx.n
    total = defaultdict(float)
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            continue
        key = (a, b) if fx.directed or a < b else (b, a)
        if weighted:
            total[key] += fx.weights[e]
        else:
            total[key] = 1.0
    ties = {}
    for (a, b), x in total.items():
        key = (min(a, b), max(a, b))
        ties[key] = max(ties.get(key, 0.0), x)
    # A tie of total weight 0 joins no one: it adds nothing to the weighted Laplacian, so it is
    # left out of the connectivity check and of the matrix as well (else a node held by weight-0
    # ties alone passes the check while B is singular, and the inverse is rounding noise).
    ties = {k: x for k, x in ties.items() if x != 0}
    kept = sorted({v for pair in ties for v in pair})
    out = [0.0] * n
    if not kept:
        return out
    idx = {v: i for i, v in enumerate(kept)}
    # Connectivity by depth-first search.
    nbrs = defaultdict(set)
    for a, b in ties:
        nbrs[a].add(b)
        nbrs[b].add(a)
    seen, stack = {kept[0]}, [kept[0]]
    while stack:
        v = stack.pop()
        for w in nbrs[v]:
            if w not in seen:
                seen.add(w)
                stack.append(w)
    if len(seen) != len(kept):
        for v in kept:
            out[v] = math.nan
        return out
    k = len(kept)
    if k > MAX_NODES:
        # Past the size of the committed fixtures the inverse in double precision is not enough to
        # judge by: on a 517-node cycle numpy's own rounding is as large as the tools'.
        diag = exact_inverse_diagonal({(idx[u], idx[v]): x for (u, v), x in ties.items()}, k)
        if diag is None:
            return None
        rest = (sum(diag) - Fraction(2, k)) / k       # every row of (L + J)^-1 sums to 1 / k
        for v in kept:
            out[v] = float(1 / (diag[idx[v]] + rest))
        return out
    a = np.zeros((k, k))
    for (u, v), x in ties.items():
        a[idx[u], idx[v]] = a[idx[v], idx[u]] = x
    # 1 / I_i = C_ii + (T - 2 R) / k with C = (L + J)^-1, T its trace and R its row sum 1 / k, which is S_i / k,
    # S_i the sum of the resistance distances from i
    s = laplacian.resistances(a).sum(axis=1)
    for v in kept:
        out[v] = float(k / s[idx[v]])
    return out


def distinct_neighbors(fx):
    nb = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            nb[a].add(b)
            nb[b].add(a)
    return nb


def bridging_coefficient(fx):
    nb = distinct_neighbors(fx)
    out = []
    for v in range(fx.n):
        if not nb[v]:
            out.append(None)
            continue
        s = sum(Fraction(1, len(nb[u])) for u in nb[v])
        out.append(Fraction(1, len(nb[v])) / s)
    return out


def bridging(fx, centrality):
    coef = bridging_coefficient(fx)
    if not centrality:
        return [math.nan if c is None else float(c) for c in coef]
    b = node_betweenness(fx)
    return [math.nan if c is None else float(c * x) for c, x in zip(coef, b)]


# ---- Hierarchy -----------------------------------------------------------------

def hierarchy(fx, weighted):
    n, z = fx.n, tie_cells(fx, weighted)
    if n > MAX_NODES:
        unit.within(sum(len(row) ** 2 for row in z), MAX_PAIRS_OF_CONTACTS, "pairs of contacts of one node")
    tot = [sum(row.values()) for row in z]
    out = []
    for i in range(n):
        contacts = sorted(j for j, x in z[i].items() if x != 0)
        if len(contacts) < 2:
            out.append(math.nan)
            continue
        c = [x * x for x in invested(z, tot, i, contacts)[0]]           # the divisor is the same for all, and leaves the ratio
        big_c, nn, h = sum(c), len(contacts), 0.0
        if not big_c:
            raise unit.Declined("a negative weight: the tie values of a node add up to 0, and it has no shares of them" if not tot[i] else
                                "a negative weight: a node's constraint by each of its contacts is 0, and its hierarchy 0/0")
        for cj in c:
            r = cj * nn / big_c             # of whole numbers: rounded once
            h += r * math.log(r) if r else 0.0      # its limit
        out.append(h / (nn * math.log(nn)))
    return out


# ---- Eigenvector centralization ------------------------------------------------

def eigenvector_centralization(fx, normalized):
    """Direction ignored, loops counted twice, scores scaled to a maximum of 1. The divisor n - 2 is
    igraph's (Freeman gives none for this centrality). nan where it is 0 or below, and without edges,
    where every vector is an eigenvector of the zero matrix and there are no scores to compare. None
    when the leading eigenvalue is not simple (the scores are then not unique)."""
    n = fx.n
    if n == 0 or (normalized and n < 3):
        return math.nan
    a = np.zeros((n, n))
    for s, t in zip(fx.src, fx.tgt):
        if s == t:
            a[s, s] += 2.0
        else:
            a[s, t] += 1.0
            a[t, s] += 1.0
    if not a.any():
        return math.nan
    vals, vecs = np.linalg.eigh(a)
    if n > 1 and vals[-1] - vals[-2] < 1e-9 * max(1.0, abs(vals[-1])):
        return unit.nothing("the largest eigenvalue is repeated: no one eigenvector")
    # beyond double precision: the eigensolver's rounding follows the processor, and on a regular network, whose value
    # is 0, it was all there was of it (4e-15 or 2e-14 on a drawn one of 17 nodes)
    v = sharp_leading([[Fraction(int(x)) for x in row] for row in a], vals, vecs)
    v = v if v.sum() > 0 else -v
    scores = v / np.abs(v).max()
    scores[np.abs(scores) < 1e-13] = 0.0
    raw = float((scores.max() - scores).sum())
    return raw / (n - 2) if normalized else raw


# ---- Regular and automorphic equivalence ------------------------------------------

def tie_values(fx, weighted):
    """{(a, b): the weight of the tie from a to b}, the weights of parallel edges added as the decimals they are written
    as: two ties are of one type where their weights are equal, and 0.1 + 0.2 + 0.3 and 0.3 + 0.2 + 0.1 differ in the
    last digit when added in doubles, which put their ends in two classes."""
    val = defaultdict(Fraction)
    for e, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        if s == t:
            continue
        x = Fraction(repr(float(fx.weights[e]))) if weighted else Fraction(1)
        for a, b in ([(s, t)] if fx.directed else [(s, t), (t, s)]):
            val[(a, b)] = val[(a, b)] + x if weighted else Fraction(1)
    return val


def regular_equivalence(fx, seed, weighted):
    """Greatest relation R with: (i, j) in R implies equal seed labels and,
    for every k with tie type t = (a_ik, a_ki) != (0, 0), some m with the
    same tie type from j and (k, m) in R, and symmetrically."""
    n = fx.n
    val = tie_values(fx, weighted)
    typ = {}
    for i in range(n):
        for k in range(n):
            if i != k:
                t = (val.get((i, k), 0.0), val.get((k, i), 0.0))
                if t != (0.0, 0.0):
                    typ[(i, k)] = t
    alters = defaultdict(list)
    for (i, k), t in typ.items():
        alters[i].append((k, t))
    labels = partition_for(seed, n) if seed else [0] * n
    rel = [[labels[i] == labels[j] for j in range(n)] for i in range(n)]

    def matched(i, j):
        for k, t in alters[i]:
            if not any(t2 == t and rel[k][m] for m, t2 in alters[j]):
                return False
        return True

    changed = True
    while changed:
        changed = False
        for i in range(n):
            for j in range(n):
                if rel[i][j] and not (matched(i, j) and matched(j, i)):
                    rel[i][j] = rel[j][i] = False
                    changed = True
    out, cls = [], {}
    for i in range(n):
        rep = next(j for j in range(n) if rel[i][j])
        out.append(float(cls.setdefault(rep, len(cls))))
    return out


def automorphic_equivalence(fx):
    """Orbits of the automorphisms of the network as given: a permutation is an
    automorphism when it maps every arc to an arc of the same multiplicity, so
    parallel edges and repeated loops count (an undirected edge is both arcs)."""
    n = fx.n
    arcs = defaultdict(int)
    for s, t in zip(fx.src, fx.tgt):
        arcs[(s, t)] += 1
        if not fx.directed and s != t:
            arcs[(t, s)] += 1
    orbit = list(range(n))
    for perm in itertools.permutations(range(n)):
        if all(arcs.get((perm[s], perm[t]), 0) == k for (s, t), k in arcs.items()):
            for v in range(n):
                a, b = orbit[v], orbit[perm[v]]
                if a != b:
                    lo, hi = min(a, b), max(a, b)
                    orbit = [lo if x == hi else x for x in orbit]
    cls = {}
    return [float(cls.setdefault(o, len(cls))) for o in orbit]


# ---- Blockmodels ----------------------------------------------------------------

def block_model(fx, spec):
    n = fx.n
    weighted, loops = spec.get("weighted", False), spec.get("loops", False)
    labels = partition_for(spec["partition"], n)
    blocks = {}
    b = [blocks.setdefault(x, len(blocks)) for x in labels]
    k = len(blocks)
    a = [[Fraction(0)] * n for _ in range(n)]
    for e, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        if s == t and not loops:
            continue
        x = Fraction(repr(float(fx.weights[e]))) if weighted else Fraction(1)      # as written: 0.3 - 0.1 - 0.2 is no tie
        pairs_ = [(s, t)] if fx.directed or s == t else [(s, t), (t, s)]
        for i, j in pairs_:
            a[i][j] = a[i][j] + x if weighted else Fraction(1)
    cells = [(i, j) for i in range(n) for j in range(n) if loops or i != j]
    sums = [[Fraction(0)] * k for _ in range(k)]
    cnt = [[0] * k for _ in range(k)]
    for i, j in cells:
        sums[b[i]][b[j]] += a[i][j]
        cnt[b[i]][b[j]] += 1
    dens = [[sums[r][s] / cnt[r][s] if cnt[r][s] else None for s in range(k)]
            for r in range(k)]
    if spec["fn"] == "block_density":
        return [tuple(math.nan if x is None else float(x) for x in row) for row in dens]
    total = sum(cnt[r][s] for r in range(k) for s in range(k))
    overall = math.nan if total == 0 else float(
        sum(sums[r][s] for r in range(k) for s in range(k)) / total)
    xs = [a[i][j] for i, j in cells]
    ys = [dens[b[i]][b[j]] for i, j in cells]
    if not cells:
        return [overall, math.nan]
    mx = sum(xs, Fraction(0)) / len(xs)
    my = sum(ys, Fraction(0)) / len(ys)
    cov = sum(((x - mx) * (y - my) for x, y in zip(xs, ys)), Fraction(0))
    vx = sum(((x - mx) ** 2 for x in xs), Fraction(0))
    vy = sum(((y - my) ** 2 for y in ys), Fraction(0))
    r2 = math.nan if vx == 0 or vy == 0 else float(cov * cov / (vx * vy))
    return [overall, r2]


# ---- Classical scaling ----------------------------------------------------------

DEGENERATE = 1e-6


def jacobi_eigen(b):
    """Eigenvalues of a symmetric matrix in decreasing order and its eigenvectors as columns, by
    Jacobi's rotations (1846; cyclic by rows, Golub and Van Loan, section 8.5) in extended
    precision: no library routine, so nothing is shared with the LAPACK behind a tool."""
    a = np.array(b, dtype=np.longdouble)
    n = len(a)
    v = np.eye(n, dtype=np.longdouble)
    size = np.sqrt((a * a).sum())
    for _sweep in range(60):
        off = np.sqrt(max((np.triu(a, 1) ** 2).sum() * 2, 0))
        if off <= np.finfo(np.longdouble).eps * size:
            break
        for p in range(n - 1):
            for q in range(p + 1, n):
                x = a[p, q]
                if abs(x) <= np.finfo(np.longdouble).eps * size * 1e-3:
                    continue
                theta = (a[q, q] - a[p, p]) / (2 * x)
                t = (1 if theta >= 0 else -1) / (abs(theta) + np.sqrt(theta * theta + 1))
                c = 1 / np.sqrt(t * t + 1)
                s = t * c
                row_p, row_q = a[p].copy(), a[q].copy()
                a[p], a[q] = c * row_p - s * row_q, s * row_p + c * row_q
                col_p, col_q = a[:, p].copy(), a[:, q].copy()
                a[:, p], a[:, q] = c * col_p - s * col_q, s * col_p + c * col_q
                col_p, col_q = v[:, p].copy(), v[:, q].copy()
                v[:, p], v[:, q] = c * col_p - s * col_q, s * col_p + c * col_q
    else:
        raise ArithmeticError("Jacobi's rotations did not settle")
    order = np.argsort(-np.diag(a), kind="stable")
    return np.diag(a)[order], v[:, order]


@functools.lru_cache(maxsize=1)
def scaling_eigen(d):
    """Eigenvalues and eigenvectors of B = -1/2 J D^2 J, B in exact fractions: the four entries share them."""
    n = len(d)
    mean = [Fraction(sum(x * x for x in row), n) for row in d]
    grand = sum(mean) / n
    b = [[-(d[i][j] * d[i][j] - mean[i] - mean[j] + grand) / 2 for j in range(n)] for i in range(n)]
    return jacobi_eigen([[np.longdouble(q.numerator) / np.longdouble(q.denominator) for q in row] for row in b])


def classical_mds(fx, spec):
    """Classical scaling (Torgerson 1952; Gower 1966) of the hop distances D: eigenvalues and
    eigenvectors of B = -1/2 J D^2 J, formed in exact fractions. The two measures of fit are those
    of Mardia, Kent and Bibby (1979, section 14.4): the k largest eigenvalues over the sum of all
    absolute ones, and over the sum of the positive ones. None for the stress where eigenvalues k and
    k + 1 are equal: which part of their space is kept is then free, and the stress with it."""
    k, what = spec["k"], spec["output"]
    n = fx.n
    if n <= k:
        raise unit.Refused("k dimensions need more than k nodes")
    d = mds_input(fx)
    vals, vecs = scaling_eigen(tuple(tuple(int(x) for x in row) for row in d))
    if what == "eigenvalues":
        return [float(x) for x in vals]
    if what == "gof":
        top = vals[:k].sum()
        return [float(top / np.abs(vals).sum()), float(top / np.maximum(vals, 0).sum())]
    floor = 1e-12 * abs(vals[0])
    if what == "points":
        # what the runner finds of any right configuration (runner/objects.py classical_scaling)
        return [tuple(float(x) if x > floor else 0.0 for x in vals[:2]), (1.0, 0.0)]
    dims = 0
    while dims < k and vals[dims] > floor:
        dims += 1
    if dims == k and n > k and vals[k] > floor and vals[k - 1] - vals[k] < DEGENERATE * vals[0]:
        return unit.nothing("two eigenvalues alike where the dimensions are cut off: no one configuration")
    pts = vecs[:, :dims] * np.sqrt(vals[:dims])
    if what == "stress":
        num = den = 0.0
        for i in range(n):
            for jj in range(i + 1, n):
                dist = float(np.sqrt(((pts[i] - pts[jj]) ** 2).sum()))
                num += (dist - float(d[i][jj])) ** 2
                den += dist ** 2
        return [math.sqrt(num / den) if den > 0 else math.nan]
    raise ValueError(what)


# ---- Geospatial -----------------------------------------------------------------

def great_circle(lon1, lat1, lon2, lat2, r=EARTH_RADIUS_M):
    """Vincenty's formula for a sphere (the atan2 form, accurate at every
    distance), a different formula from the haversine."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    num = math.hypot(math.cos(p2) * math.sin(dl),
                     math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl))
    den = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)
    return r * math.atan2(num, den)


def metric(crs):
    if crs == "lonlat":
        return lambda x, y, i, j: great_circle(x[i], y[i], x[j], y[j])
    return lambda x, y, i, j: math.hypot(x[i] - x[j], y[i] - y[j])


def spatial(fx, spec):
    fn, crs = spec["fn"], spec["crs"]
    x, y = coordinates(crs, fx.n)
    dist = metric(crs)
    n = fx.n
    if fn == "edge_lengths":
        return [dist(x, y, s, t) for s, t in zip(fx.src, fx.tgt)]
    if fn == "proximity" and spec.get("k", 0) > 0:
        out = []
        for i in range(n):
            cand = sorted((dist(x, y, i, j), j) for j in range(n) if j != i)
            out += [(float(i), float(j), dd) for dd, j in cand[:spec["k"]]]
        return out
    if fn == "proximity":
        r = float(spec["r"])
        return [(float(i), float(j), dist(x, y, i, j)) for i in range(n)
                for j in range(i + 1, n) if dist(x, y, i, j) <= r]
    if fn == "group_geometry":
        labels = partition_for(spec["partition"], n)
        groups = list(dict.fromkeys(labels))
        out = []
        for gl in groups:
            mem = [i for i in range(n) if labels[i] == gl]
            if crs == "planar":
                cx = sum(x[i] for i in mem) / len(mem)
                cy = sum(y[i] for i in mem) / len(mem)
            else:
                vs = [(math.cos(math.radians(y[i])) * math.cos(math.radians(x[i])),
                       math.cos(math.radians(y[i])) * math.sin(math.radians(x[i])),
                       math.sin(math.radians(y[i]))) for i in mem]
                m = [sum(v[c] for v in vs) / len(vs) for c in range(3)]
                norm = math.sqrt(sum(c * c for c in m))
                cx = math.degrees(math.atan2(m[1], m[0]))
                cy = math.degrees(math.asin(m[2] / norm))
            xs, ys = x + [cx], y + [cy]
            ds = [dist(xs, ys, i, n) for i in mem]
            out.append((float(len(mem)), cx, cy, sum(ds) / len(ds),
                        math.sqrt(sum(t * t for t in ds) / len(ds))))
        return out
    raise ValueError(fn)


# ---- Driver ---------------------------------------------------------------------

def evaluate(fx, spec):
    fn = spec["fn"]
    if fn == "reach":
        return reach(fx, spec)
    if fn == "closeness":
        return proximity_prestige(fx, spec)
    if fn == "edge_betweenness":
        return edge_betweenness(fx, spec.get("weighted", False),
                                spec.get("weights_as") == "strength",
                                spec.get("normalized", False))
    if fn == "information_centrality":
        return information_centrality(fx, spec.get("weighted", False))
    if fn == "bridging_coefficient":
        return bridging(fx, False)
    if fn == "bridging_centrality":
        return bridging(fx, True)
    if fn == "hierarchy":
        return hierarchy(fx, spec.get("weighted", False))
    if fn == "centralization_eigenvector":
        v = eigenvector_centralization(fx, spec.get("normalized", True))
        return None if v is None else [v]
    if fn == "regular_equivalence":
        return regular_equivalence(fx, spec.get("seed"), spec.get("weighted", False))
    if fn == "automorphic_equivalence":
        return automorphic_equivalence(fx)
    if fn in ("block_density", "block_fit"):
        return block_model(fx, spec)
    if fn == "classical_mds":
        return classical_mds(fx, spec)
    if fn in ("edge_lengths", "proximity", "group_geometry"):
        return spatial(fx, spec)
    raise ValueError(f"no definition for {fn!r}")


def as_lines(values):
    out = []
    for v in values:
        if isinstance(v, tuple):
            out.append(v)
        elif v is None or (isinstance(v, float) and math.isnan(v)):
            out.append(math.nan)  # undefined: written nan
        else:
            out.append(float(v))
    return out


def version() -> str:
    return DEFINITION_VERSION


ZERO = "distances of 0 (weights of 0 or below): no reciprocal"
NO_VALUE = {"closeness": ZERO,
            "information_centrality": "the inverse is not determined in double precision",
            "centralization_eigenvector": "the largest eigenvalue is repeated: not unique",
            "classical_mds": "an eigenvalue of the scaling is repeated: the axes are not unique",
            "edge_betweenness": "edges of length 0 or below tie more shortest paths than are listed"}


def cell(variant, spec, fx):
    fn = spec["params"]["fn"]
    if fn not in ONE_PASS and fn != "hierarchy":
        unit.within(fx.n, {"information_centrality": MAX_NODES_INFORMATION, "edge_betweenness": MAX_NODES_EDGE_BETWEENNESS,
                           "automorphic_equivalence": MAX_NODES_ORBITS}.get(fn, MAX_NODES))
    values = evaluate(fx, spec["params"])
    if values is None:
        raise unit.Declined(NO_VALUE.get(fn, "no value by the definition"))
    return as_lines(values)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
