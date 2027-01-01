#!/usr/bin/env python3
"""Golden values for density, components, fragmentation, closeness,
harmonic centrality, centralization, and eigenvector centrality, computed
directly from their definitions.

All distances come from the Floyd-Warshall recurrence in exact rational
arithmetic (no breadth-first search, bucket queue or Dijkstra's algorithm in
floating point); components and fragmentation come from the boolean
transitive closure; betweenness counts shortest paths pair by pair with
exact integers; eigenvectors come from a dense eigendecomposition with
numpy (no power iteration).

Undefined values (NaN) are written as -1.
With the weights as lengths, a cycle of negative length (a negative loop, or a node
whose distance to itself comes out negative; an undirected edge of negative length is
one, walked along and back) leaves no shortest distance between the nodes whose walks
can pass it: closeness and harmonic centrality are nan at a node whose distances pass
one, as in distance_measures and paths (values settled by reachability alone stand).

    python3 oracles/topography_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
from closure import closure, mutual  # noqa: E402
import between_exact  # noqa: E402
import exact_lengths  # noqa: E402
import unit  # noqa: E402
from eigen_check import exact_vector  # noqa: E402

ORACLE = "definition"
AREA = "topography"
MAX_NODES = 200         # distances over all triples of nodes, a dense eigenvector proved exactly
MAX_NODES_BETWEENNESS = 1000            # n matrices of n x n are compared: 3 s; and by the work, between_exact.py
MAX_NODES_STEPS = 400                   # closeness centralization: distances in steps over all triples, 11 s on 400 nodes with half the arcs
MAX_NODES_CLOSURE = 5000                # components and fragmentation: n^2 operations on rows of n bits, 2 s on 3,000 nodes
UNDEFINED = math.nan     # written nan (reference format 2, runner/cells.py)
INF = None  # no path


# ---- Reading a fixture -------------------------------------------------------

def arcs(fx, simple=False, symmetrize=False):
    """(source, target, weight) for every arc. Undirected edges give two arcs
    (a loop gives one). simple: the adjacency-matrix reading, with parallel
    edges merged (largest weight) and loops dropped. symmetrize: as simple,
    and every arc mirrored."""
    out = []
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = Fraction(fx.weights[i]) if fx.weighted else Fraction(1)
        out.append((a, b, w))
        if (not fx.directed or symmetrize) and a != b:
            out.append((b, a, w))
    if simple or symmetrize:
        merged = {}
        for a, b, w in out:
            if a != b:
                merged[(a, b)] = max(merged.get((a, b), w), w)
        out = [(a, b, w) for (a, b), w in sorted(merged.items())]
    return out


def directed_arcs(fx, mode, simple=False):
    """Arcs whose direction is the direction of the paths `mode` asks for:
    out as given, in reversed, all both ways."""
    base = arcs(fx, simple)
    if not fx.directed or mode == "out":
        return base
    if mode == "in":
        return [(b, a, w) for a, b, w in base]
    return base + [(b, a, w) for a, b, w in base if a != b]


# ---- Distances by Floyd-Warshall in exact arithmetic ------------------------

def distances(n, arc_list, weighted, strength=False):
    lengths = []
    for a, b, w in arc_list:
        if weighted and strength and w == 0:
            continue  # length 1/0 = +infinity: no path uses the edge
        lengths.append((a, b, (1 / w if strength else w) if weighted else Fraction(1)))
    return exact_lengths.distances(n, lengths)


def negative_loops(arc_list, weighted):
    """Nodes with a loop of negative length (`distances` skips loops, which lie on no shortest
    path unless negative; a negative one is a cycle of negative length by itself). A weight
    read as a strength has length 1/w, negative exactly when w is."""
    return {a for a, b, w in arc_list if a == b and w < 0} if weighted else set()


def undefined_pairs(n, d, loops=frozenset()):
    """und[i][j]: no shortest distance from i to j exists, because a walk from i to j can pass
    a cycle of negative length and go round it without end (Floyd-Warshall's number there then
    depends on its order of updates). Every node of such a cycle comes out at a negative
    distance from itself, or carries a negative loop; reachability does not depend on the
    lengths, so i reaches j through such a node c exactly when d[i][c] and d[c][j] are not
    INF. None when every distance is defined."""
    bad = [c for c in range(n) if d[c][c] < 0 or c in loops]
    if not bad:
        return None
    return [[any(d[i][c] is not INF and d[c][j] is not INF for c in bad) for j in range(n)]
            for i in range(n)]


def closeness(n, d, rule, normalized, und=None):
    """Closeness per node under the `rule` for unreachable nodes. A node whose distances pass a
    negative cycle (`und`) has none to sum: nan, unless the rule settles its value from
    reachability alone (0 for a node that reaches too few); max_plus_one reads the longest
    distance of all, so every node is nan when any distance is undefined. A sum of 0 (zero
    lengths, or negative ones that cancel) has no reciprocal: no value, as for a distance of 0
    in compactness (groups_definition_oracle.py)."""
    def row_undefined(i):
        return und is not None and any(und[i][j] for j in range(n) if j != i)
    any_undefined = und is not None and any(row_undefined(i) for i in range(n))
    longest = max((x for row in d for x in row if x is not INF), default=Fraction(0))
    out = []
    for i in range(n):
        reach = [d[i][j] for j in range(n) if j != i and d[i][j] is not INF]
        r, total = len(reach), sum(reach, Fraction(0))
        if rule == "ignore":
            if r == 0 or row_undefined(i):
                out.append(UNDEFINED)
            elif total == 0:
                return unit.nothing("the distances from a node are 0 in all: no reciprocal")
            else:
                out.append(float(Fraction(r) / total if normalized else 1 / total))
        elif rule == "wasserman_faust":
            if r == 0:
                out.append(0.0)                 # reaches nobody: the share reached is 0, and so is the index
            elif row_undefined(i):
                out.append(UNDEFINED)
            elif total == 0:
                return unit.nothing("the distances from a node are 0 in all: no reciprocal")
            else:
                out.append(float((Fraction(r) / total) * Fraction(r, n - 1)))
        elif rule == "zero":
            if n < 2:
                out.append(UNDEFINED)
            elif r < n - 1:
                out.append(0.0)
            elif row_undefined(i):
                out.append(UNDEFINED)
            elif total == 0:
                return unit.nothing("the distances from a node are 0 in all: no reciprocal")
            else:
                out.append(float(Fraction(n - 1) / total if normalized else 1 / total))
        elif rule == "max_plus_one":
            if n < 2 or any_undefined:
                out.append(UNDEFINED)
                continue
            total += (n - 1 - r) * (longest + 1)
            if total == 0:
                return unit.nothing("the distances from a node are 0 in all: no reciprocal")
            out.append(float(Fraction(n - 1) / total if normalized else 1 / total))
        else:
            raise ValueError(rule)
    return out


def harmonic(n, d, normalized, und=None):
    """Harmonic centrality per node: nan where a distance of the node passes a negative cycle
    (`und`); no value when two distinct nodes are at distance 0 (no reciprocal, as in
    compactness)."""
    out = []
    for i in range(n):
        if und is not None and any(und[i][j] for j in range(n) if j != i):
            out.append(UNDEFINED)
            continue
        if any(d[i][j] == 0 for j in range(n) if j != i and d[i][j] is not INF):
            return unit.nothing("two nodes at distance 0: no reciprocal")
        h = sum((1 / d[i][j] for j in range(n) if j != i and d[i][j] is not INF), Fraction(0))
        if normalized:
            if n == 1:
                out.append(UNDEFINED)       # 0/0: no other node to average over
                continue
            h /= n - 1
        out.append(float(h))
    return out


# ---- Components from the transitive closure ---------------------------------

def same_component(fx, kind):
    """Row i: the nodes of the component of i, as the bits of a number (closure.py)."""
    if kind == "weak" or not fx.directed:
        return closure(fx.n, [(a, b) for a, b, _ in arcs(fx, symmetrize=True)])
    return mutual(fx.n, zip(fx.src, fx.tgt))


def membership(fx, kind):
    # Label each node by the lowest-numbered node in its component: the lowest bit of its row.
    return [float((row & -row).bit_length() - 1) for row in same_component(fx, kind)]


def fragmentation(fx, kind):
    n = fx.n
    if n < 2:
        return UNDEFINED
    apart = sum(n - row.bit_count() for row in same_component(fx, kind))
    return float(Fraction(apart, n * (n - 1)))


# ---- Density -----------------------------------------------------------------

def density(fx, loops, simple, count_loops=False):
    """Ties over possible ties. A loop is a possible tie only with `loops`, and is counted only then;
    `count_loops` counts it over the pairs of distinct nodes too (density_as_igraph)."""
    n = fx.n
    if simple:
        pairs = {(a, b) if fx.directed else tuple(sorted((a, b)))
                 for a, b in zip(fx.src, fx.tgt) if a != b}
        m = len(pairs)
    else:
        m = sum(1 for a, b in zip(fx.src, fx.tgt) if a != b or loops or count_loops)
    if n == 0 or (n == 1 and not loops):
        return UNDEFINED
    if fx.directed:
        possible = n * n if loops else n * (n - 1)
    else:
        possible = n * (n + 1) // 2 if loops else n * (n - 1) // 2
    return float(Fraction(m, possible))


# ---- Centralization ------------------------------------------------------------

def degrees(fx, mode, loops, simple):
    out = [0] * fx.n
    for a, b, _ in (arcs(fx, simple=True) if simple else
                    [(a, b, 1) for a, b in zip(fx.src, fx.tgt)]):
        if simple and not fx.directed and a > b:
            continue  # each undirected edge appears twice in arcs()
        if a == b and not loops:
            continue
        if not fx.directed or mode != "in":
            out[a] += 1
        if not fx.directed or mode != "out":
            out[b] += 1
    return out


def betweenness(fx, simple):
    """Freeman betweenness: for every ordered pair (s, t), the share of
    shortest s-t paths through each other node, with parallel edges as
    distinct paths unless simple. Halved for undirected graphs."""
    n = fx.n
    unit.within(n, MAX_NODES_BETWEENNESS)
    a = arcs(fx, simple)
    bc = between_exact.through(n, [(s, t, 1) for s, t, _w in a])
    if bc is None:
        bc = pair_by_pair(n, a)
    if not fx.directed:
        bc = [b / 2 for b in bc]
    return bc


def pair_by_pair(n, a):
    """The same sums in Python's whole numbers and fractions throughout, where the numbers of paths are too large for 64 bits."""
    unit.within(n, MAX_NODES)
    _, d = exact_lengths.whole_distances(n, [(s, t, 1) for s, t, _ in a])
    mult = {}
    for s, t, _ in a:
        if s != t:
            mult[(s, t)] = mult.get((s, t), 0) + 1
    into = [[] for _ in range(n)]
    for (s, t), k in mult.items():
        into[t].append((s, k))
    sigma = [[0] * n for _ in range(n)]
    for s in range(n):
        sigma[s][s] = 1
        order = sorted((v for v in range(n) if d[s][v] is not INF), key=lambda v: d[s][v])
        for t in order:
            if t == s:
                continue
            sigma[s][t] = sum(sigma[s][u] * k for u, k in into[t] if d[s][u] is not INF and d[s][u] + 1 == d[s][t])
    bc = [Fraction(0)] * n
    for s in range(n):
        for t in range(n):
            if s == t or d[s][t] is INF:
                continue
            for v in range(n):
                if v in (s, t) or d[s][v] is INF or d[v][t] is INF:
                    continue
                if d[s][v] + d[v][t] == d[s][t]:
                    bc[v] += Fraction(sigma[s][v] * sigma[v][t], sigma[s][t])
    return bc


def freeman_max(n, directed, measure, mode, loops, convention, unreachable="undefined"):
    """The divisor of the centralization index: Freeman's (1979) general form, the largest sum of
    differences any network of n nodes has (held against every graph on 4 and 5 nodes and every
    digraph on 3 and 4 by scripts/tests/test_centralization_maxima.py).

    Undirected, the star attains it: (n - 1)(n - 2) for degree, (n - 1)^2 (n - 2) / 2 for
    betweenness, (n - 1)(n - 2) / (2n - 3) for closeness. Directed, the star with arcs both ways for
    betweenness and the total degree, the out-star for the out-degree.

    Closeness on digraphs, every node reaching every other: the sum over i = 1 .. n - 1 of
    1 - (n - 1) / B_i, B_i = (i + 1)(2n - 2 - i) / 2. A centre with arcs to all nodes and the way back
    along one path has it: the i-th node from the end reaches the centre in i steps, the i - 1 nodes on
    its way in 1 .. i - 1 and the others in i + 1, B_i in all. No digraph has more. Let c be the node of
    the largest score, T_c = n - 1 + a its sum of distances, and v a node at distance k to c. The nodes on
    a shortest path from v to c are at 1 .. k, and any other u at no more than k + d(c, u), so v's sum is
    at most B_k + a, and c's score less v's at most (n - 1) / (n - 1 + a) - (n - 1) / (B_k + a), which
    falls as a grows since B_k >= n - 1. B_k grows with k up to n - 1, and the nodes at distances
    1, 2, ... fill every distance up to the largest, so the i-th nearest is at i at most.

    With `unreachable: zero` a node that does not reach every other scores 0: the out-star gives n - 1,
    and no sum of n differences of scores in [0, 1], one of them 0, is larger.

    `convention: igraph | sna` divides closeness on digraphs by (n - 1)^2 / n, the tools' own number,
    which is no maximum of the index (their readings)."""
    mode = mode if directed else "all"
    loops = loops and convention == "igraph"
    if measure == "degree":
        if not directed:
            return (n - 1) * (n if loops else n - 2)
        if mode == "all":
            return 2 * (n - 1) * ((n - 1) if loops else (n - 2))
        return (n - 1) * (n if loops else n - 1)
    if measure == "betweenness":
        t = Fraction((n - 1) ** 2 * (n - 2))
        return t if directed else t / 2
    if mode == "all":
        return Fraction((n - 1) * (n - 2), 2 * n - 3)
    if convention in ("igraph", "sna"):
        return Fraction((n - 1) ** 2, n)
    if unreachable == "zero":
        return Fraction(n - 1)
    return sum((1 - Fraction(2 * (n - 1), (i + 1) * (2 * n - 2 - i)) for i in range(1, n)), Fraction(0))


def centralization(fx, e):
    conv = e.get("convention", "igraph")
    simple = conv in ("sna", "ucinet", "freeman")
    measure = e["measure"]
    mode = e.get("mode", "all") if fx.directed else "all"
    n = fx.n
    if n == 0:
        return UNDEFINED
    if measure == "degree":
        loops = e.get("loops", True) and conv == "igraph"
        scores = [Fraction(x) for x in degrees(fx, mode, loops, simple)]
    elif measure == "betweenness":
        scores = betweenness(fx, simple)
    else:
        # Closeness needs every node to reach every other; `unreachable: zero` gives 0 to one that does
        # not (sna), and igraph takes the mean distance to the nodes reached.
        rule = {"igraph": "ignore", "sna": "zero"}.get(conv, e.get("unreachable", "undefined"))
        d = distances(n, directed_arcs(fx, mode, simple), weighted=False)
        if rule == "undefined" and any(x is INF for row in d for x in row):
            return UNDEFINED
        scores = []
        for i in range(n):
            reach = [d[i][j] for j in range(n) if j != i and d[i][j] is not INF]
            r, total = len(reach), sum(reach, Fraction(0))
            if rule == "ignore":
                if r == 0:
                    return UNDEFINED
                scores.append(Fraction(r) / total)
            else:
                scores.append(Fraction(0) if r < n - 1 or n < 2 else Fraction(n - 1) / total)
    tmax = freeman_max(n, fx.directed, measure, mode, e.get("loops", True), conv, e.get("unreachable", "undefined"))
    if tmax == 0:
        return UNDEFINED
    top = max(scores)
    return float(sum(top - c for c in scores) / tmax)


# ---- Eigenvector centrality by dense eigendecomposition ---------------------

def _principal(exact, undirected, whole=True):
    """The eigenvector of the largest eigenvalue of `exact` (rows of fractions; x = m x / lambda), any length, or None
    where there is none (see eigenvector)."""
    m = np.array([[float(x) for x in row] for row in exact]).reshape(len(exact), len(exact))
    n = m.shape[0]
    top = float(np.abs(m).max(initial=0.0))
    if top:                             # the bounds below are for a largest element between 1/2 and 1; a power of 2 rounds nothing
        m = np.ldexp(m, -math.frexp(top)[1])
    if undirected:
        vals, vecs = np.linalg.eigh(m)
    else:
        vals, vecs = np.linalg.eig(m)
    order = np.argsort(-vals.real)
    lead = vals[order[0]].real
    if lead <= 1e-12 and not (m < 0).any() and cycle(m):
        return unit.nothing("the largest eigenvalue is too small beside the weights to be told from 0")
    if lead <= 1e-12:
        # No positive eigenvalue (an acyclic digraph or a network without ties: the matrix is
        # nilpotent, its only eigenvalue 0 with multiplicity n). Bonacich's centrality is the
        # eigenvector of the largest eigenvalue with x = A x / lambda, which needs lambda > 0:
        # there is no principal eigenvector and no value. (One tool gives 1 to the nodes
        # without an outgoing tie in the mode's direction and 0 to the rest; the manifest
        # records it as that tool's rule.)
        return unit.nothing("no positive eigenvalue: no leading eigenvector")
    # A largest eigenvalue that is repeated and has one eigenvector only (below) comes back from the solver as two values
    # that differ by the root of its rounding, about 1e-8 of it: as a complex pair with one real part, or as two real ones
    # 2e-8 apart, by the order of the nodes alone (arcs 0 -> 1, 0 -> 2, 0 -> 3, 1 <-> 2, 3 -> 0 against the same network
    # under other names). So a vector that double precision does not determine is asked as a repeated one too.
    near = n > 1 and abs(vals[order[1]].real - lead) <= 1e-8 * lead
    loose = n > 1 and not near and not determined(m, vals, vecs, order[0], undirected)
    if loose and (undirected or not whole or (m < 0).any()):
        return unit.nothing("the leading eigenvector is not determined in double precision")
    if near or loose:
        # The eigenvalue is repeated. A symmetric matrix then has a plane of eigenvectors and
        # nonnegative ones in it for every component that reaches the eigenvalue: no value.
        # A nonnegative matrix that is not symmetric can still have one nonnegative
        # eigenvector only: where the strongly connected classes that reach the eigenvalue
        # feed one another in a chain, the vector lives on the nodes that receive from the
        # last of them (perron.py; arcs 0 <-> 1, 1 -> 2, 2 <-> 3: in-scores 0, 0, 1, 1).
        if undirected or not whole or (m < 0).any():
            return unit.nothing("the largest eigenvalue is repeated: no one eigenvector")
        import nx_power_definition_oracle as power
        import perron
        b = m.T                          # x b = lambda x: scores flow along the arcs of b
        roots = power.perron_roots(b)
        top = roots[0][0]
        tied = [(root, cls) for root, cls in roots if root >= top * (1 - 1e-8)]
        if loose and (len(tied) < 2 or any(root < top * (1 - power.SAME) for root, cls in tied)):
            return unit.nothing("the leading eigenvector is not determined in double precision")
        if len(tied) < 2 or any(root < top * (1 - power.SAME) for root, cls in tied):
            return unit.nothing("the largest eigenvalue is repeated: no one eigenvector")  # not told from a tie, or from equal roots, in double precision
        final = perron.final_classes(b, [cls for root, cls in tied])
        if len(final) != 1 or len(final[0][1]) == n:
            return unit.nothing("the largest eigenvalue is repeated: no one eigenvector")
        support = final[0][1]
        sub = _principal([[exact[i][j] for j in support] for i in support], False, whole=False)
        if sub is None:
            return None
        x = np.zeros(n)
        x[support] = sub
        return x
    # the solver's vector is off by up to DETERMINED: worked out from the exact matrix and proved (harness/eigen_check.py)
    x = exact_vector(exact, float(np.ldexp(lead, math.frexp(top)[1])), vecs[:, order[0]].real)
    if x is None:
        return unit.nothing("the leading eigenvector is not determined in double precision")
    if x.sum() < 0:
        x = -x
    x[np.abs(x) < 1e-17] = 0.0          # what is left of an element that is 0
    return x


def cycle(m) -> bool:
    """Whether the ties of m close a cycle (a loop is one, a tie of both directions another): a matrix of elements of 0
    or more has an eigenvalue above 0 just then."""
    left = np.ones(len(m), dtype=bool)
    while True:                         # the nodes that no tie of the others enters go, until none does
        into = (m[:, left] != 0).any(axis=1) & left
        if (into == left).all():
            return bool(left.any())
        left = into


def eigenvector(fx, e):
    """The principal eigenvector of the matrix whose rows sum the scores a
    node receives. Returns None when the eigenvector of the principal eigenvalue is
    not unique (for nonnegative weights: more than one nonnegative eigenvector,
    _principal), since no definition applies then, and when double precision does not
    determine it (determined; fuzz.md, H14)."""
    n = fx.n
    if n == 0:
        return []
    mode = e.get("mode", "in") if fx.directed else "all"
    if e.get("symmetrize"):
        mode = "all"
    loops = e.get("loops", "twice")
    weighted = e.get("weighted", False) and fx.weighted
    a = [[Fraction(0)] * n for _ in range(n)]
    if e.get("symmetrize"):
        edges = [(s, t, w) for s, t, w in arcs(fx, symmetrize=True) if s < t]
        undirected = True
    elif e.get("simple"):
        edges = arcs(fx, simple=True)
        if not fx.directed:
            edges = [(s, t, w) for s, t, w in edges if s < t]
        undirected = not fx.directed
    else:
        edges = [(s, t, Fraction(fx.weights[i]) if fx.weighted else Fraction(1))
                 for i, (s, t) in enumerate(zip(fx.src, fx.tgt))]
        undirected = not fx.directed
    if mode == "all" and not undirected:
        undirected = True  # direction ignored: A + A^T
    # An undirected loop is two edge endpoints (igraph) or one (NetworkX); a
    # directed loop is one arc.
    loop_factor = {"twice": 2 if undirected else 1, "once": 1, "ignore": 0}[loops]
    for s, t, w in edges:
        x = Fraction(w) if weighted else Fraction(1)
        if s == t:
            a[s][s] += loop_factor * x
        elif undirected:
            a[s][t] += x
            a[t][s] += x
        else:
            a[s][t] += x
    # Row i of m sums the scores node i receives.
    a = [list(row) for row in zip(*a)] if mode == "in" else a
    m = np.array([[float(x) for x in row] for row in a])
    x = _principal(a, undirected)
    if x is None:
        return None
    if e.get("scale", "max") == "max":
        # The largest absolute value is 1, which fixes the sign as well (an eigenvector has none of
        # its own; with negative weights its entries have both signs, and the sum decides nothing).
        # Where the largest absolute value is reached with both signs, nothing fixes it: no value.
        top = np.abs(x).max()
        if (x > top * (1 - 1e-9)).any() and (x < -top * (1 - 1e-9)).any():
            return unit.nothing("the largest element is reached with both signs: nothing fixes the sign")
        x = x / x[int(np.argmax(np.abs(x)))]
    else:
        # Unit norm, the sum positive. NetworkX documents nonnegative values, which fixes the sign of a vector without
        # entries of both signs; for one with both (negative weights) no document names a sign, and the sum decides, as in
        # NetworkX's code (norm = sign(sum) * ||x||) and in a power iteration from equal numbers on a symmetric matrix; on a
        # digraph such an iteration can end at the negative (fuzz.md, C54). Where the sum is 0 to the rounding of an eigensolver nothing fixes the sign: no value (the edge 0 - 1 of weight -0.15:
        # (1, -1) / sqrt(2) or its negative). A power iteration from equal numbers misses the vector there (F381).
        x = x / np.linalg.norm(x)
        if (x < 0).any() and abs(x.sum()) <= n * 1e-13 + 2 * math.sqrt(n) * angle(m, undirected):
            return unit.nothing("the elements add up to 0: nothing fixes the sign")
    return [float(v) for v in x]


# The largest angle (normwise) a backward-stable eigensolver may leave between the leading
# eigenvector it returns and the exact one, above which double precision does not determine the
# vector and the oracle declines, as for HITS (runner/hits_spectrum.py, DETERMINED). A solver
# returns the exact eigenvector of A + E, ||E||_2 <= n u ||A||_2; to first order the vector moves
# by S E x, S the group inverse of A - lambda I (the reduced resolvent; for a symmetric A,
# ||S||_2 = 1 / delta, delta the distance from lambda to the rest of the spectrum). Over 1e-5 the
# conditioned bounds of fuzz/compare.py give no bound either.
DETERMINED = 1e-5


def determined(m, vals, vecs, k, symmetric):
    """Whether double precision determines the eigenvector k of m (eigenpairs vals, vecs) to an
    angle of DETERMINED."""
    return angle_of(m, vals, vecs, k, symmetric) <= DETERMINED


def angle(m, symmetric):
    """angle_of the leading eigenvector of m."""
    vals, vecs = np.linalg.eigh(m) if symmetric else np.linalg.eig(m)
    return angle_of(m, vals, vecs, int(np.argmax(vals.real)), symmetric) if len(vals) > 1 else 0.0


def angle_of(m, vals, vecs, k, symmetric):
    """n u ||m||_2 ||S||_2, S the group inverse of m - lambda I: the angle a backward-stable solver may leave between the
    eigenvector k it returns and the exact one; infinite where S has no value."""
    n = m.shape[0]
    u = 2.0 ** -53
    norm = float(np.linalg.norm(m, 2))
    lam = vals[k]
    if symmetric:
        rest = np.abs(np.delete(vals, k) - lam)
        s_norm = 1.0 / float(rest.min()) if rest.min() > 0 else math.inf
    else:
        x = vecs[:, k]
        wl, yl = np.linalg.eig(m.T)
        y = yl[:, int(np.argmin(np.abs(wl - lam)))]
        yx = complex(y @ x)
        if abs(yx) == 0:
            return math.inf
        p = np.outer(x, y) / yx
        try:
            s = np.linalg.inv(m - lam * np.eye(n) + p) - p
        except np.linalg.LinAlgError:
            return math.inf
        s_norm = float(np.linalg.norm(s, 2))
    return n * u * norm * s_norm


# ---- Driver --------------------------------------------------------------------

def compute(fx, e):
    fn = e["fn"]
    if fn == "density":
        return [density(fx, e["loops"], e.get("simple", False), e.get("count_loops", False))]
    if fn == "components":
        return membership(fx, e["kind"])
    if fn == "fragmentation":
        return [fragmentation(fx, e["kind"])]
    if fn in ("closeness", "harmonic"):
        mode = e.get("mode", "out")
        arc_list = directed_arcs(fx, mode, e.get("simple", False))
        weighted = e.get("weighted", False)
        d = distances(fx.n, arc_list, weighted, e.get("weights_as") == "strength")
        und = undefined_pairs(fx.n, d, negative_loops(arc_list, weighted)) if weighted else None
        if fn == "harmonic":
            return harmonic(fx.n, d, e.get("normalized", False), und)
        return closeness(fx.n, d, e.get("unreachable", "ignore"), e.get("normalized", False), und)
    if fn == "centralization":
        return [centralization(fx, e)]
    if fn == "eigenvector":
        return eigenvector(fx, e)
    if fn == "degree_simple":
        return [float(x) for x in degrees(fx, e["mode"], False, simple=True)]
    if fn == "betweenness_simple" and not e["weighted"]:
        return [float(b) for b in betweenness(fx, simple=True)]
    return None


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


ZERO = "distances of 0 (weights of 0 or below): no reciprocal"


def one_pass(e):
    """Whether the entry is a count over the edges, which no size of network makes dear."""
    return e["fn"] in ("density", "degree_simple") or e["fn"] == "centralization" and e["measure"] == "degree"


def betweenness_alone(e):
    """Whether the entry has the limits of betweenness() itself."""
    return e["fn"] == "betweenness_simple" or e["fn"] == "centralization" and e["measure"] == "betweenness"


def steps_alone(e):
    """Whether the entry needs the distances in steps and nothing dearer."""
    return e["fn"] == "centralization" and e["measure"] == "closeness"


def cell(variant, v, fx):
    if v["params"]["fn"] in ("components", "fragmentation"):
        unit.within(fx.n, MAX_NODES_CLOSURE)
    elif steps_alone(v["params"]):
        unit.within(fx.n, MAX_NODES_STEPS)
    elif not one_pass(v["params"]) and not betweenness_alone(v["params"]):
        unit.within(fx.n, MAX_NODES)
    values = compute(fx, v["params"])
    if values is None and not unit.WHY:         # else the function that has none gave its reason
        raise unit.Declined(ZERO)
    return values


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
