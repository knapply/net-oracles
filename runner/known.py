"""Known answers: closed forms on graph families (stage 0, package C).

Every value here is derived by hand from the family's structure, with the
derivation as one line next to it. Nothing is computed by running a graph
algorithm; the two ingredients that are sums or products (grid betweenness
as a sum of binomial ratios, the grid's spanning-tree count as a product over
Laplacian eigenvalues) are themselves closed forms. The tests in
runner/tests/test_known_formulas.py check them against an independent exact
brute force (Fractions) on the same graphs.

Families (undirected unless said, simple, unweighted, nodes 0..n-1):

  complete      K_n                  n nodes, all pairs
  path          P_n                  i -- i+1
  cycle         C_n                  P_n plus the edge n-1 -- 0
  star          S_n                  n nodes in all: hub 0, leaves 1..n-1
  grid          a x b                node r*b + c, rows r < a, columns c < b
  empty         E_n                  n nodes, no edge
  single        one node
  bipartite     K_{a,b}              A = 0..a-1, B = a..a+b-1
  two_complete  K_n + K_n            nodes 0..n-1 and n..2n-1, no edge between
  windmill      k triangles         2k + 1 nodes: hub 0, triangles 0, 2i-1, 2i. One node cuts it, one edge
                                    does not: node connectivity 1, edge connectivity 2, the two equal in
                                    every other family; of the small networks of the harness
                                    two_cliques (1 and 3) and cut_node_multi (1 and 2)
                                    part them
  stale_link    directed             three directed k-cycles A, B, C with the arcs A -> B, A -> C, C -> B, once
                                    for each of the six orders in which A, B and C can be numbered: 18k
                                    nodes. No arc leads back, so every cycle is a strong component. For a
                                    depth-first search that takes the low number of a component already
                                    finished (Tarjan's method without the test that the node is still on
                                    the stack): it joins two of them or leaves some unfinished, with
                                    nodes and arcs taken upwards or downwards

Measures (entry names are the harness's own; `settings` pin the
convention, which the adapters map onto each tool):

  node_count, edge_count            n, m
  density {loops: false}            m / C(n,2); undefined (NaN, 0/0) for one node
  density {loops: true}             m / (C(n,2) + n), the self-loops counted as
                                    possible edges (single node only: 0/1 = 0)
  degree                            per node
  connected_components              sizes, sorted descending (count = length)
  strong_components                 sizes, sorted descending (directed families only)
  eccentricity, diameter, radius, mean_distance
                                    connected graphs only (the maximum
                                    finite distance; mean over unordered pairs)
  closeness {normalized: true}      (n-1) / sum of distances, connected only
  harmonic_centrality {normalized: false}
                                    sum over the other nodes of 1/d (0 for
                                    unreachable), no division by n-1
  betweenness {normalized: false}   sum over unordered pairs {s,t}, s,t != v,
                                    of sigma_st(v)/sigma_st (each pair once)
  betweenness {normalized: true}    the raw value / C(n-1,2); n >= 3
  triangles                         triangles through each node
  local_clustering {undefined: zero}  2 T(v) / (d(d-1)), 0 when d < 2
  transitivity {undefined: zero}    3 * triangles / connected triples, 0 for
                                    no triple
  average_clustering                mean of local_clustering
  coreness                          core number of each node
  pagerank {damping: 17/20}         uniform teleport and dangling jumps,
                                    undirected edges as two arcs
  node_connectivity                 fewest nodes whose removal disconnects (strongly, when directed);
                                    n - 1 for a complete graph, 0 for one already disconnected; n >= 2
  edge_connectivity                 fewest edges whose removal disconnects, 0 likewise; n >= 2
  number_of_spanning_trees          Kirchhoff; integer valued but tools take a
                                    floating determinant, so compared as float

Value encoding: an int, or a Fraction. Vectors are lists; component sizes are
a list. `exact` rows are compared with tolerance 0 (integers, dyadic
rationals and single correctly rounded divisions), `float` rows with relative
tolerance 1e-12 (|x - y| <= 1e-12 * max(1, |y|)): sums of reciprocals,
iterative results, non-dyadic accumulations. A whole number among the `float` rows is held to 2/5 of one
unit where 1e-12 of it is more (tolerance).

    python3 -m runner.known gen        # rewrite the generated catalog files
    python3 -m runner.known check      # fail when the files differ from this module
"""

from __future__ import annotations

import hashlib
import math
import struct
import sys
from fractions import Fraction as F
from itertools import combinations, permutations
from pathlib import Path

from runner import graphio

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "catalog"

DAMPING = F(17, 20)

# Three sizes per family (single has one instance).
SIZES: dict[str, list[dict]] = {
    "complete": [{"n": 4}, {"n": 7}, {"n": 12}],
    "path": [{"n": 5}, {"n": 8}, {"n": 15}],
    "cycle": [{"n": 5}, {"n": 8}, {"n": 13}],
    "star": [{"n": 5}, {"n": 9}, {"n": 20}],
    "grid": [{"rows": 3, "cols": 3}, {"rows": 4, "cols": 6}, {"rows": 5, "cols": 7}],
    "empty": [{"n": 3}, {"n": 6}, {"n": 10}],
    "single": [{}],
    "bipartite": [{"a": 2, "b": 3}, {"a": 4, "b": 4}, {"a": 3, "b": 7}],
    "two_complete": [{"n": 3}, {"n": 5}, {"n": 8}],
    "windmill": [{"k": 2}, {"k": 3}, {"k": 6}],
    "stale_link": [{"k": 2}, {"k": 3}, {"k": 4}],
}
DIRECTED = frozenset({"stale_link"})

# measure label -> (entry, settings, shape)
MEASURES: dict[str, tuple[str, dict, str]] = {
    "node_count": ("node_count", {}, "scalar"),
    "edge_count": ("edge_count", {}, "scalar"),
    "density": ("density", {"loops": False}, "scalar"),
    "density_loops": ("density", {"loops": True}, "scalar"),
    "degree": ("degree", {}, "node_vector"),
    "connected_components": ("connected_components", {}, "sizes"),
    "strong_components": ("strong_components", {}, "sizes"),
    "eccentricity": ("eccentricity", {}, "node_vector"),
    "diameter": ("diameter", {}, "scalar"),
    "radius": ("radius", {}, "scalar"),
    "mean_distance": ("mean_distance", {}, "scalar"),
    "closeness": ("closeness", {"normalized": True}, "node_vector"),
    "harmonic_centrality": ("harmonic_centrality", {"normalized": False}, "node_vector"),
    "betweenness_raw": ("betweenness", {"normalized": False}, "node_vector"),
    "betweenness_normalized": ("betweenness", {"normalized": True}, "node_vector"),
    "triangles": ("triangles", {}, "node_vector"),
    "local_clustering": ("local_clustering", {"undefined": "zero"}, "node_vector"),
    "transitivity": ("transitivity", {"undefined": "zero"}, "scalar"),
    "average_clustering": ("average_clustering", {"undefined": "zero"}, "scalar"),
    "coreness": ("coreness", {}, "node_vector"),
    "pagerank": ("pagerank", {"damping": 0.85, "tol": 1e-14, "max_iter": 10000}, "node_vector"),
    "node_connectivity": ("node_connectivity", {}, "scalar"),
    "edge_connectivity": ("edge_connectivity", {}, "scalar"),
    "number_of_spanning_trees": ("number_of_spanning_trees", {}, "scalar"),
}

# The known answer "undefined": the reference gives no number (0/0). Rows carry
# the string "nan"; every loader maps it to this one object.
NAN = float("nan")

EXACT_TOL = 0
FLOAT_TOL = 1e-12
WHOLE = F(2, 5)                 # of one unit: the most a whole number may be missed by, whatever its size (tolerance)


class Known:
    """One known answer: value, comparison class and one-line derivation."""

    __slots__ = ("value", "exact", "why")

    def __init__(self, value, why: str, exact: bool = True):
        self.value, self.why, self.exact = value, why, exact


# ---------------------------------------------------------------- graphs

def graph_id(family: str, params: dict) -> str:
    return "known_" + family + "".join(f"_{k}{v}" for k, v in params.items())


def node_count(family: str, p: dict) -> int:
    return {"complete": lambda: p["n"], "path": lambda: p["n"], "cycle": lambda: p["n"],
            "star": lambda: p["n"], "grid": lambda: p["rows"] * p["cols"],
            "empty": lambda: p["n"], "single": lambda: 1,
            "bipartite": lambda: p["a"] + p["b"],
            "two_complete": lambda: 2 * p["n"], "windmill": lambda: 2 * p["k"] + 1,
            "stale_link": lambda: 18 * p["k"]}[family]()


def generate(family: str, p: dict) -> tuple[int, list[tuple[int, int]]]:
    """(n, canonical edges): each edge once as (u, v) with u < v, sorted; an arc as it points."""
    n = node_count(family, p)
    if family == "complete":
        e = list(combinations(range(n), 2))
    elif family == "path":
        e = [(i, i + 1) for i in range(n - 1)]
    elif family == "cycle":
        e = [(i, i + 1) for i in range(n - 1)] + [(0, n - 1)]
    elif family == "star":
        e = [(0, i) for i in range(1, n)]
    elif family == "grid":
        a, b = p["rows"], p["cols"]
        e = []
        for r in range(a):
            for c in range(b):
                v = r * b + c
                if c + 1 < b:
                    e.append((v, v + 1))
                if r + 1 < a:
                    e.append((v, v + b))
    elif family in ("empty", "single"):
        e = []
    elif family == "bipartite":
        a, b = p["a"], p["b"]
        e = [(i, a + j) for i in range(a) for j in range(b)]
    elif family == "two_complete":
        k = p["n"]
        e = list(combinations(range(k), 2)) + [(k + i, k + j) for i, j in combinations(range(k), 2)]
    elif family == "windmill":
        e = [x for i in range(1, n, 2) for x in ((0, i), (0, i + 1), (i, i + 1))]
    elif family == "stale_link":
        k = p["k"]
        e = []
        for copy, order in enumerate(permutations(range(3))):
            a, b, c = (3 * k * copy + k * x for x in order)         # the first node of each cycle
            e += [(s + i, s + (i + 1) % k) for s in (a, b, c) for i in range(k)] + [(a, b), (a, c), (c, b)]
    else:
        raise KeyError(family)
    if family in DIRECTED:
        return n, sorted(e)
    return n, sorted((min(u, v), max(u, v)) for u, v in e)


def all_graphs() -> list[tuple[str, dict, str]]:
    return [(f, p, graph_id(f, p)) for f, ps in SIZES.items() for p in ps]


def canonical_bytes(edges: list[tuple[int, int]], directed: bool = False) -> bytes:
    """Canonical edge list edges sorted as (u, v) with u <= v for an
    undirected graph, each as two little-endian u32; no weight block for an
    unweighted graph. (Weighted graphs append the f64 weights, little endian,
    in the same order; none of the known graphs are weighted.)"""
    return b"".join(struct.pack("<II", u, v) for u, v in sorted(
        (u, v) if directed else (min(u, v), max(u, v)) for u, v in edges))


def edge_sha256(edges, directed: bool = False) -> str:
    return hashlib.sha256(canonical_bytes(edges, directed)).hexdigest()


def degrees(n: int, edges) -> list[int]:
    d = [0] * n
    for u, v in edges:
        d[u] += 1
        d[v] += 1
    return d


def digest_degrees(degs) -> str:
    """sha256 of the ascending degree sequence as little-endian u32 (a loop
    would count twice; there are none here)."""
    return graphio.degree_digest(degs)


def degree_digest(n: int, edges) -> str:
    return digest_degrees(degrees(n, edges))


# ------------------------------------------------------------ helpers

def H(k: int) -> F:
    """Harmonic number H_k = 1 + 1/2 + ... + 1/k."""
    return sum((F(1, i) for i in range(1, k + 1)), F(0))


def C2(k: int) -> int:
    return k * (k - 1) // 2


def _betw_norm(vec, n):
    return [x / F((n - 1) * (n - 2), 2) for x in vec]


def _vec(x, n):
    return [x] * n


def _density(n, m):
    return F(0) if n < 2 else F(m, C2(n))


def _num_clust(vec):
    return F(sum(vec), len(vec))


def _int_if(x):
    """Fractions that are integers become ints (so tolerance classes and the
    TOML encoding stay honest)."""
    if isinstance(x, F) and x.denominator == 1:
        return int(x)
    return x


def _pagerank_star(n):
    d = DAMPING
    leaf = ((1 - d) / n + d / (n - 1)) / (1 + d)
    hub = 1 - (n - 1) * leaf
    return [hub] + [leaf] * (n - 1)


# ----------------------------------------------------------- families

def _complete(p):
    n = p["n"]
    out = {}
    out["node_count"] = Known(n, "n nodes by construction")
    out["edge_count"] = Known(C2(n), "every pair is an edge: C(n,2)")
    out["density"] = Known(F(1), "all C(n,2) possible edges present")
    out["degree"] = Known(_vec(n - 1, n), "each node is adjacent to the other n-1")
    out["connected_components"] = Known([n], "K_n is connected: one component of n nodes")
    out["eccentricity"] = Known(_vec(1, n), "every other node is at distance 1")
    out["diameter"] = Known(1, "maximum eccentricity is 1")
    out["radius"] = Known(1, "minimum eccentricity is 1")
    out["mean_distance"] = Known(F(1), "all C(n,2) pairs are at distance 1")
    out["closeness"] = Known(_vec(F(1), n), "(n-1) / (n-1 distances of 1) = 1")
    out["harmonic_centrality"] = Known(_vec(n - 1, n), "n-1 nodes each at distance 1: sum of 1/1")
    out["betweenness_raw"] = Known(_vec(0, n), "every pair is adjacent, so no node lies strictly between two others")
    out["betweenness_normalized"] = Known(_vec(0, n), "raw value 0 divided by C(n-1,2)") if n >= 3 else None
    out["triangles"] = Known(_vec(C2(n - 1), n), "a triangle through v is a pair of the other n-1 nodes: C(n-1,2)")
    out["local_clustering"] = Known(_vec(1, n), "all neighbours of v are mutually adjacent: C = 1")
    out["transitivity"] = Known(F(1), "every connected triple closes: 3T / triples = 1")
    out["average_clustering"] = Known(F(1), "mean of local coefficients, all 1")
    out["coreness"] = Known(_vec(n - 1, n), "K_n is its own (n-1)-core; no node has degree above n-1")
    out["pagerank"] = Known(_vec(F(1, n), n), "regular graph: the uniform vector is stationary for any damping and uniform teleport", False)
    out["node_connectivity"] = Known(n - 1, "no set of nodes disconnects K_n: n-1 by convention")
    out["edge_connectivity"] = Known(n - 1, "the n-1 edges at one node; n-1 edge-disjoint paths join every pair")
    out["number_of_spanning_trees"] = Known(n ** (n - 2), "Cayley's formula n^(n-2) (Cayley 1889)", False)
    return out


def _path_D(n):
    """Sum of distances from node i of P_n."""
    return [i * (i + 1) // 2 + (n - 1 - i) * (n - i) // 2 for i in range(n)]


def _path(p):
    n = p["n"]
    D = _path_D(n)
    out = {}
    out["node_count"] = Known(n, "n nodes by construction")
    out["edge_count"] = Known(n - 1, "a path on n nodes has n-1 edges")
    out["density"] = Known(_density(n, n - 1), "(n-1) / C(n,2) = 2/n")
    out["degree"] = Known([1] + [2] * (n - 2) + [1], "the two ends have one neighbour, the others two")
    out["connected_components"] = Known([n], "a path is connected")
    out["eccentricity"] = Known([max(i, n - 1 - i) for i in range(n)], "the farthest node is the farther end: max(i, n-1-i)")
    out["diameter"] = Known(n - 1, "distance between the two ends")
    out["radius"] = Known(n // 2, "the middle node: min over i of max(i, n-1-i) = floor(n/2)")
    out["mean_distance"] = Known(F(n + 1, 3), "Wiener index C(n+1,3) over C(n,2) pairs = (n+1)/3")
    out["closeness"] = Known([F(n - 1, d) for d in D], "(n-1) / (i(i+1)/2 + (n-1-i)(n-i)/2): distances 1..i on one side, 1..n-1-i on the other")
    out["harmonic_centrality"] = Known([H(i) + H(n - 1 - i) for i in range(n)], "H_i + H_(n-1-i): distances 1..i on one side and 1..n-1-i on the other", False)
    raw = [i * (n - 1 - i) for i in range(n)]
    out["betweenness_raw"] = Known(raw, "node i separates the i nodes before it from the n-1-i after it: i(n-1-i) pairs, one path each (Freeman 1977)")
    out["betweenness_normalized"] = Known(_betw_norm(raw, n), "i(n-1-i) / C(n-1,2)", False) if n >= 3 else None
    out["triangles"] = Known(_vec(0, n), "a tree has no triangle")
    out["local_clustering"] = Known(_vec(0, n), "no triangles; degree below 2 is defined 0 (undefined: zero)")
    out["transitivity"] = Known(F(0), "no triangles")
    out["average_clustering"] = Known(F(0), "all local coefficients 0")
    out["coreness"] = Known(_vec(1, n), "a tree with at least one edge is a 1-core and has no 2-core")
    out["node_connectivity"] = Known(1, "an inner node cuts the path (n >= 3)")
    out["edge_connectivity"] = Known(1, "any edge cuts it")
    out["number_of_spanning_trees"] = Known(1, "a tree is its own unique spanning tree", False)
    return out


def _cycle(p):
    n = p["n"]
    sd = n * n // 4  # sum of distances from any node
    odd = n % 2 == 1
    raw = F((n - 1) * (n - 3), 8) if odd else F((n - 2) ** 2, 8)
    out = {}
    out["node_count"] = Known(n, "n nodes by construction")
    out["edge_count"] = Known(n, "one edge per node")
    out["density"] = Known(_density(n, n), "n / C(n,2) = 2/(n-1)")
    out["degree"] = Known(_vec(2, n), "each node has its two ring neighbours")
    out["connected_components"] = Known([n], "a cycle is connected")
    out["eccentricity"] = Known(_vec(n // 2, n), "the antipode is at distance floor(n/2)")
    out["diameter"] = Known(n // 2, "floor(n/2)")
    out["radius"] = Known(n // 2, "vertex-transitive: radius equals diameter")
    out["mean_distance"] = Known(F(sd, n - 1), "floor(n^2/4) summed from each node over n-1 others")
    out["closeness"] = Known(_vec(F(n - 1, sd), n), "(n-1) / floor(n^2/4): distances 1..(n-1)/2 twice (odd n), or 1..n/2-1 twice plus n/2 (even n)")
    harm = 2 * H((n - 1) // 2) if odd else 2 * H(n // 2 - 1) + F(1, n // 2)
    out["harmonic_centrality"] = Known(_vec(harm, n), "odd n: 2 H_((n-1)/2); even n: 2 H_(n/2-1) + 2/n", False)
    out["betweenness_raw"] = Known(_vec(raw, n), "odd n: (n-1)(n-3)/8; even n: (n-2)^2/8 (the antipodal pairs have two paths and count 1/2 each; Brandes 2001 sums)")
    out["betweenness_normalized"] = Known(_vec(raw / F((n - 1) * (n - 2), 2), n), "raw / C(n-1,2)", False)
    out["triangles"] = Known(_vec(0, n), "a cycle longer than 3 has no triangle (n >= 4)")
    out["local_clustering"] = Known(_vec(0, n), "the two neighbours of a node are not adjacent when n >= 4")
    out["transitivity"] = Known(F(0), "no triangles")
    out["average_clustering"] = Known(F(0), "all local coefficients 0")
    out["coreness"] = Known(_vec(2, n), "the cycle is a 2-regular connected graph: a 2-core and no 3-core")
    out["pagerank"] = Known(_vec(F(1, n), n), "regular graph: the uniform vector is stationary", False)
    out["node_connectivity"] = Known(2, "one node leaves a path; two that are not adjacent cut it (n >= 4)")
    out["edge_connectivity"] = Known(2, "one edge leaves a path; two cut it")
    out["number_of_spanning_trees"] = Known(n, "remove any one of the n edges", False)
    return out


def _star(p):
    n = p["n"]
    raw = [C2(n - 1)] + [0] * (n - 1)
    leaf_ecc = 2
    out = {}
    out["node_count"] = Known(n, "hub plus n-1 leaves")
    out["edge_count"] = Known(n - 1, "one edge per leaf")
    out["density"] = Known(_density(n, n - 1), "(n-1) / C(n,2) = 2/n")
    out["degree"] = Known([n - 1] + [1] * (n - 1), "hub adjacent to all leaves, leaf only to the hub")
    out["connected_components"] = Known([n], "connected through the hub")
    out["eccentricity"] = Known([1] + [leaf_ecc] * (n - 1), "hub reaches all at 1; a leaf reaches other leaves through the hub at 2")
    out["diameter"] = Known(2, "leaf to leaf")
    out["radius"] = Known(1, "the hub")
    out["mean_distance"] = Known(F(2 * (n - 1), n), "(n-1) pairs at 1 plus C(n-1,2) at 2 sum to (n-1)^2, over C(n,2)")
    out["closeness"] = Known([F(1)] + [F(n - 1, 2 * n - 3)] * (n - 1), "hub (n-1)/(n-1) = 1; leaf (n-1)/(1 + 2(n-2)) = (n-1)/(2n-3)")
    out["harmonic_centrality"] = Known([F(n - 1)] + [1 + F(n - 2, 2)] * (n - 1), "hub n-1; leaf 1 + (n-2)/2", False)
    out["betweenness_raw"] = Known(raw, "every leaf pair has its unique path through the hub: C(n-1,2); leaves 0 (Freeman 1977)")
    out["betweenness_normalized"] = Known([F(1)] + [F(0)] * (n - 1), "hub C(n-1,2)/C(n-1,2) = 1", False) if n >= 3 else None
    out["triangles"] = Known(_vec(0, n), "a tree has no triangle")
    out["local_clustering"] = Known(_vec(0, n), "no triangles")
    out["transitivity"] = Known(F(0), "no triangles")
    out["average_clustering"] = Known(F(0), "all local coefficients 0")
    out["coreness"] = Known(_vec(1, n), "a tree: 1-core only")
    out["pagerank"] = Known(_pagerank_star(n), "leaf L = ((1-d)/n + d/(n-1)) / (1+d), hub 1-(n-1)L, from H = (1-d)/n + d(n-1)L and L = (1-d)/n + dH/(n-1), d = 17/20", False)
    out["node_connectivity"] = Known(1, "the hub (n >= 3)")
    out["edge_connectivity"] = Known(1, "any edge cuts off its leaf")
    out["number_of_spanning_trees"] = Known(1, "a tree is its own unique spanning tree", False)
    return out


def _grid(p):
    a, b = p["rows"], p["cols"]
    n = a * b
    m = 2 * a * b - a - b

    def S(k, x):  # sum over y in 0..k-1 of |x - y|
        return x * (x + 1) // 2 + (k - 1 - x) * (k - x) // 2

    nodes = [(r, c) for r in range(a) for c in range(b)]
    D = [b * S(a, r) + a * S(b, c) for r, c in nodes]
    ecc = [max(r, a - 1 - r) + max(c, b - 1 - c) for r, c in nodes]
    deg = [(r > 0) + (r < a - 1) + (c > 0) + (c < b - 1) for r, c in nodes]
    harm = [sum((F(1, abs(r - r2) + abs(c - c2)) for r2, c2 in nodes if (r2, c2) != (r, c)), F(0)) for r, c in nodes]
    wiener = sum(D) // 2

    def sigma(dr, dc):  # shortest paths between nodes dr rows and dc columns apart
        return math.comb(dr + dc, dr)

    raw = []
    for v in nodes:
        tot = F(0)
        for s, t in combinations(nodes, 2):
            if v in (s, t):
                continue
            ds = (abs(s[0] - v[0]), abs(s[1] - v[1]))
            dt = (abs(t[0] - v[0]), abs(t[1] - v[1]))
            dst = (abs(s[0] - t[0]), abs(s[1] - t[1]))
            if sum(ds) + sum(dt) == sum(dst):
                tot += F(sigma(*ds) * sigma(*dt), sigma(*dst))
        raw.append(tot)
    # Kirchhoff: tau = (1/n) * prod of the nonzero Laplacian eigenvalues of
    # P_a x P_b, which are (2-2cos(pi i/a)) + (2-2cos(pi j/b)).
    prod = 1.0
    for i in range(a):
        for j in range(b):
            if i or j:
                prod *= 4 - 2 * math.cos(math.pi * i / a) - 2 * math.cos(math.pi * j / b)
    tau = round(prod / n)
    out = {}
    out["node_count"] = Known(n, "a*b nodes")
    out["edge_count"] = Known(m, "a(b-1) horizontal plus b(a-1) vertical edges")
    out["density"] = Known(_density(n, m), "m / C(n,2)")
    out["degree"] = Known(deg, "number of in-grid neighbours: 2 at corners, 3 on edges, 4 inside")
    out["connected_components"] = Known([n], "a grid is connected")
    out["eccentricity"] = Known(ecc, "the farthest corner: max(r, a-1-r) + max(c, b-1-c) (distance is Manhattan)")
    out["diameter"] = Known(a + b - 2, "opposite corners")
    out["radius"] = Known(a // 2 + b // 2, "a central node: floor(a/2) + floor(b/2)")
    out["mean_distance"] = Known(F(wiener, C2(n)), "Manhattan distances summed over unordered pairs, over C(n,2)")
    out["closeness"] = Known([F(n - 1, d) for d in D], "(n-1) / (b S_a(r) + a S_b(c)) with S_k(x) = sum over y of |x-y|")
    out["harmonic_centrality"] = Known(harm, "sum over the other nodes of 1/(|dr|+|dc|)", False)
    out["betweenness_raw"] = Known(raw, "sum over pairs with v in their bounding box of C(dr1+dc1,dr1) C(dr2+dc2,dr2) / C(DR+DC,DR) (lattice path counts)", False)
    out["betweenness_normalized"] = Known(_betw_norm(raw, n), "raw / C(n-1,2)", False)
    out["triangles"] = Known(_vec(0, n), "a grid is bipartite (r+c parity): no odd cycle")
    out["local_clustering"] = Known(_vec(0, n), "no triangles")
    out["transitivity"] = Known(F(0), "no triangles")
    out["average_clustering"] = Known(F(0), "all local coefficients 0")
    out["coreness"] = Known(_vec(2, n), "peeling corners (degree 2) leaves 2-cores everywhere; no subgraph of a grid has minimum degree 3 (its corner has at most 2 neighbours); a, b >= 2")
    out["node_connectivity"] = Known(2, "the two neighbours of a corner; any one node leaves the rest connected (a, b >= 2)")
    out["edge_connectivity"] = Known(2, "the two edges at a corner; every edge lies on a square")
    out["number_of_spanning_trees"] = Known(tau, "Kirchhoff: (1/n) prod over nonzero eigenvalues (4 - 2cos(pi i/a) - 2cos(pi j/b)), rounded", False)

    return out


def _empty(p):
    n = p["n"]
    out = {}
    out["node_count"] = Known(n, "n isolated nodes")
    out["edge_count"] = Known(0, "no edges")
    out["density"] = Known(F(0), "0 of C(n,2) possible edges")
    out["degree"] = Known(_vec(0, n), "no incident edges")
    out["connected_components"] = Known([1] * n, "every node is its own component")
    out["harmonic_centrality"] = Known(_vec(F(0), n), "no node reaches another: empty sum")
    out["betweenness_raw"] = Known(_vec(0, n), "no paths")
    out["betweenness_normalized"] = Known(_vec(0, n), "raw 0 divided by C(n-1,2)") if n >= 3 else None
    out["triangles"] = Known(_vec(0, n), "no edges")
    out["local_clustering"] = Known(_vec(0, n), "degree below 2, defined 0 (undefined: zero)")
    out["transitivity"] = Known(F(0), "no connected triples, defined 0 (undefined: zero)")
    out["average_clustering"] = Known(F(0), "all local coefficients 0")
    out["coreness"] = Known(_vec(0, n), "isolated nodes have core number 0")
    out["pagerank"] = Known(_vec(F(1, n), n), "every node dangles: its mass is redistributed uniformly, plus uniform teleport, so 1/n", False)
    out["node_connectivity"] = Known(0, "disconnected as it is")
    out["edge_connectivity"] = Known(0, "disconnected as it is")
    out["number_of_spanning_trees"] = Known(0, "n >= 2 isolated nodes are not connected: no spanning tree", False)
    return out


def _single(p):
    out = {}
    out["node_count"] = Known(1, "one node")
    out["edge_count"] = Known(0, "no edge")
    out["density"] = Known(NAN, "0 possible edges without loops, 0/0")
    out["density_loops"] = Known(F(0), "1 possible edge (the self-loop), 0/1")
    out["degree"] = Known([0], "no edge")
    out["connected_components"] = Known([1], "one component of one node")
    out["eccentricity"] = Known([0], "the node reaches only itself")
    out["diameter"] = Known(0, "only distance is 0")
    out["radius"] = Known(0, "only eccentricity is 0")
    out["harmonic_centrality"] = Known([F(0)], "empty sum")
    out["betweenness_raw"] = Known([0], "no pair of other nodes")
    out["triangles"] = Known([0], "no edge")
    out["local_clustering"] = Known([0], "degree below 2, defined 0")
    out["transitivity"] = Known(F(0), "no triple, defined 0")
    out["average_clustering"] = Known(F(0), "the one coefficient is 0")
    out["coreness"] = Known([0], "isolated node")
    out["pagerank"] = Known([F(1)], "one node holds all the mass", False)
    out["number_of_spanning_trees"] = Known(1, "the empty edge set spans the single node", False)
    return out


def _bipartite(p):
    a, b = p["a"], p["b"]
    n = a + b
    DA = b + 2 * (a - 1)
    DB = a + 2 * (b - 1)
    rawA, rawB = F(C2(b), a), F(C2(a), b)
    raw = [rawA] * a + [rawB] * b
    d = DAMPING
    c = (1 - d) / n
    pA = c * (1 + d * F(b, a)) / (1 - d * d)
    pB = c * (1 + d * F(a, b)) / (1 - d * d)
    out = {}
    out["node_count"] = Known(n, "a + b nodes")
    out["edge_count"] = Known(a * b, "every A-B pair")
    out["density"] = Known(_density(n, a * b), "ab / C(a+b,2)")
    out["degree"] = Known([b] * a + [a] * b, "an A node meets all b B nodes and conversely")
    out["connected_components"] = Known([n], "connected for a, b >= 1")
    out["eccentricity"] = Known(_vec(2, n), "other side at 1, own side at 2 (a, b >= 2)")
    out["diameter"] = Known(2, "two nodes of the same side")
    out["radius"] = Known(2, "every eccentricity is 2")
    out["mean_distance"] = Known(F(a * b + 2 * (C2(a) + C2(b)), C2(n)), "ab pairs at 1, C(a,2)+C(b,2) pairs at 2")
    out["closeness"] = Known([F(n - 1, DA)] * a + [F(n - 1, DB)] * b, "(n-1) / (b + 2(a-1)) for A, (n-1) / (a + 2(b-1)) for B")
    out["harmonic_centrality"] = Known([b + F(a - 1, 2)] * a + [a + F(b - 1, 2)] * b, "A: b at distance 1, a-1 at 2; B: a at 1, b-1 at 2", False)
    out["betweenness_raw"] = Known(raw, "A node: each of the C(b,2) B pairs has a common neighbours (all of A), fraction 1/a through v; B node: C(a,2)/b", False)
    out["betweenness_normalized"] = Known(_betw_norm(raw, n), "raw / C(n-1,2)", False)
    out["triangles"] = Known(_vec(0, n), "bipartite: no odd cycle")
    out["local_clustering"] = Known(_vec(0, n), "no triangles")
    out["transitivity"] = Known(F(0), "no triangles")
    out["average_clustering"] = Known(F(0), "all local coefficients 0")
    out["coreness"] = Known(_vec(min(a, b), n), "the min(a,b)-core is everything (min degree is min(a,b)); removing it all leaves no larger core")
    out["pagerank"] = Known([pA] * a + [pB] * b, "pA = c(1 + d b/a)/(1-d^2), pB = c(1 + d a/b)/(1-d^2), c = (1-d)/n, d = 17/20, from pA = c + d b pB/a and pB = c + d a pA/b", False)
    out["node_connectivity"] = Known(min(a, b), "the smaller side; fewer nodes leave a node on each side, which joins the rest")
    out["edge_connectivity"] = Known(min(a, b), "the edges at a node of the smallest degree; min(a,b) edge-disjoint paths join every pair")
    out["number_of_spanning_trees"] = Known(a ** (b - 1) * b ** (a - 1), "a^(b-1) b^(a-1) (Scoins 1962)", False)
    return out


def _two_complete(p):
    k = p["n"]
    n = 2 * k
    out = {}
    out["node_count"] = Known(n, "2n nodes")
    out["edge_count"] = Known(2 * C2(k), "two copies of C(n,2)")
    out["density"] = Known(_density(n, 2 * C2(k)), "2 C(n,2) / C(2n,2) = (n-1)/(2n-1)")
    out["degree"] = Known(_vec(k - 1, n), "each node meets the other n-1 of its clique")
    out["connected_components"] = Known([k, k], "two components of n nodes")
    out["harmonic_centrality"] = Known(_vec(F(k - 1), n), "n-1 nodes at distance 1, the other clique unreachable (counts 0)")
    out["betweenness_raw"] = Known(_vec(0, n), "adjacent pairs only")
    out["betweenness_normalized"] = Known(_vec(0, n), "raw 0")
    out["triangles"] = Known(_vec(C2(k - 1), n), "C(n-1,2) per node as in K_n")
    out["local_clustering"] = Known(_vec(1, n), "neighbours are mutually adjacent")
    out["transitivity"] = Known(F(1), "every triple closes")
    out["average_clustering"] = Known(F(1), "all 1")
    out["coreness"] = Known(_vec(k - 1, n), "each clique is a (n-1)-core")
    out["pagerank"] = Known(_vec(F(1, n), n), "regular graph (components of equal size): uniform", False)
    out["node_connectivity"] = Known(0, "disconnected as it is")
    out["edge_connectivity"] = Known(0, "disconnected as it is")
    out["number_of_spanning_trees"] = Known(0, "disconnected: no spanning tree", False)
    return out


def _windmill(p):
    k = p["k"]
    n = 2 * k + 1
    d = DAMPING
    hub = ((1 - d) / n + d / 2) / (1 + d / 2)
    out = {}
    out["node_count"] = Known(n, "the hub and two nodes per triangle")
    out["edge_count"] = Known(3 * k, "k triangles without a common edge")
    out["density"] = Known(_density(n, 3 * k), "3k / C(2k+1,2) = 3/(2k+1)")
    out["degree"] = Known([2 * k] + [2] * (2 * k), "the hub is in all k triangles, any other node in one")
    out["connected_components"] = Known([n], "connected through the hub")
    out["eccentricity"] = Known([1] + [2] * (2 * k), "hub reaches all at 1; two triangles meet only in the hub (k >= 2)")
    out["diameter"] = Known(2, "nodes of two triangles")
    out["radius"] = Known(1, "the hub")
    out["mean_distance"] = Known(F(4 * k - 1, 2 * k + 1), "3k pairs at 1, the other C(2k+1,2) - 3k at 2, over C(2k+1,2) = k(2k+1)")
    out["closeness"] = Known([F(1)] + [F(k, 2 * k - 1)] * (2 * k), "hub 2k/2k = 1; another node 2k/(2 + 2(2k-2)) = k/(2k-1)")
    out["harmonic_centrality"] = Known([F(2 * k)] + [F(k + 1)] * (2 * k), "hub 2k; another node 2 + (2k-2)/2 = k+1", False)
    raw = [2 * k * (k - 1)] + [0] * (2 * k)
    out["betweenness_raw"] = Known(raw, "every pair of two triangles passes the hub: C(2k,2) - k = 2k(k-1); a pair of one triangle is adjacent")
    out["betweenness_normalized"] = Known(_betw_norm(raw, n), "raw / C(2k,2)", False)
    out["triangles"] = Known([k] + [1] * (2 * k), "the hub is in all k, any other node in its own")
    out["local_clustering"] = Known([F(1, 2 * k - 1)] + [F(1)] * (2 * k), "hub k / C(2k,2) = 1/(2k-1); another node's two neighbours are adjacent")
    out["transitivity"] = Known(F(3, 2 * k + 1), "3k closed of k(2k-1) + 2k = k(2k+1) triples")
    out["average_clustering"] = Known((F(1, 2 * k - 1) + 2 * k) / n, "(1/(2k-1) + 2k) / (2k+1)", False)
    out["coreness"] = Known(_vec(2, n), "every node has degree 2 or more; without the nodes of degree 2 the hub is alone")
    out["pagerank"] = Known([hub] + [(1 - hub) / (2 * k)] * (2 * k), "hub H = (1-d)/n + d(1-H)/2 (each other node gives it half): H = ((1-d)/n + d/2) / (1 + d/2), the rest shared equally, d = 17/20", False)
    out["node_connectivity"] = Known(1, "without the hub the triangles fall apart")
    out["edge_connectivity"] = Known(2, "every edge lies on a triangle, so no single edge disconnects; the two edges at a node of degree 2 do")
    out["number_of_spanning_trees"] = Known(3 ** k, "each triangle loses one of its three edges, independently", False)
    return out


def _stale_link(p):
    return {"strong_components": Known([p["k"]] * 18, "18 directed k-cycles, joined by arcs that never lead back"),
            "node_connectivity": Known(0, "not strongly connected as it is"),
            "edge_connectivity": Known(0, "not strongly connected as it is")}


_FAMILY = {"complete": _complete, "path": _path, "cycle": _cycle, "star": _star,
           "grid": _grid, "empty": _empty, "single": _single, "bipartite": _bipartite,
           "two_complete": _two_complete, "windmill": _windmill, "stale_link": _stale_link}

def values(family: str, params: dict) -> dict[str, Known]:
    """measure label -> Known, for the measures defined on this graph."""
    out = {k: v for k, v in _FAMILY[family](params).items() if v is not None}
    for label, k in out.items():
        k.value = _normalize(k.value)
    return out


def _normalize(v):
    if isinstance(v, list):
        return [_int_if(x) for x in v]
    return _int_if(v)


def tolerance(k: Known) -> float:
    """The tolerance of a known answer, per unit (max(1, |value|)). A whole number that is compared as a float (a count
    that tools take from a floating determinant) stays a whole number: 1e-12 of the 10,021,992,194,369 spanning trees
    of the 5 x 7 grid is 10 trees, so there the tolerance is WHOLE of one unit over the value, and a count that is
    one tree off fails."""
    if k.exact:
        return EXACT_TOL
    top = max((abs(x) for x in flat(k.value) if isinstance(x, F) and x.denominator == 1), default=0)
    return min(FLOAT_TOL, float(WHOLE / top)) if top else FLOAT_TOL


def flat(value) -> list[F]:
    """The flat list of values of a known answer (a scalar is one value)."""
    vs = value if isinstance(value, list) else [value]
    return [NAN if (x == "nan" or x is NAN) else F(x) for x in vs]


def as_float(value) -> list[float]:
    return [float(x) for x in flat(value)]


def within(got: float, want, tol: float) -> bool:
    """The comparison of the plan: tolerance 0 means equal; otherwise
    |got - want| <= tol * max(1, |want|), want the value rounded to a double."""
    w = float(want)
    if w != w:
        return got != got
    if tol == 0 or math.isinf(w) or math.isinf(got):
        return got == w
    return abs(got - w) <= tol * max(1.0, abs(w))


def read_edges(path) -> list[tuple[int, int]]:
    """Edges of a graph file: `.el` is the canonical binary form (u32 pairs,
    little endian); anything else is text with one `u v` (or `u,v`) per line."""
    path = Path(path)
    if path.suffix == ".el":
        raw = path.read_bytes()
        return [struct.unpack_from("<II", raw, i) for i in range(0, len(raw), 8)]
    out = []
    for line in path.read_text().splitlines():
        parts = line.replace(",", " ").split()
        if len(parts) >= 2 and parts[0].isdigit():
            out.append((int(parts[0]), int(parts[1])))
    return out


def graph_edges(graph: dict) -> tuple[int, list[tuple[int, int]]]:
    """(n, edges) of a graph description given to an adapter: the keys
    `n` and `edges`, or `n` and `path` (see read_edges), or a `source`
    "gen:<family>" with `params` (the generator above)."""
    if "edges" in graph:
        return int(graph["n"]), [tuple(e) for e in graph["edges"]]
    if "path" in graph:
        return int(graph["n"]), read_edges(graph["path"])
    src = graph["source"]
    if not src.startswith("gen:"):
        raise ValueError(f"cannot load source {src!r}")
    return generate(src[4:], graph.get("params", {}))


def write_edges_csv(path, edges) -> str:
    """Write the edge list as the verify lane hands it to a candidate (`from,to`, one edge a line) and
    return the sha256 of the file."""
    text = "from,to\n" + "".join(f"{u},{v}\n" for u, v in edges)
    Path(path).write_text(text, newline="")
    return hashlib.sha256(text.encode()).hexdigest()


# ----------------------------------------------------------- catalogs

def _fmt(x) -> str:
    if x is NAN:
        return '"nan"'
    if isinstance(x, F) and x.denominator != 1:
        return f'"{x.numerator}/{x.denominator}"'
    return str(int(x))


def _fmt_value(v) -> str:
    return "[" + ", ".join(_fmt(x) for x in v) + "]" if isinstance(v, list) else _fmt(v)


def _toml_settings(s: dict) -> str:
    def one(x):
        if isinstance(x, bool):
            return "true" if x else "false"
        if isinstance(x, str):
            return f'"{x}"'
        return repr(x)
    return "{ " + ", ".join(f"{k} = {one(v)}" for k, v in s.items()) + " }" if s else "{}"


BEGIN = "# BEGIN known graphs (generated by `python3 -m runner.known gen`; do not edit)"
END = "# END known graphs"


def graphs_toml() -> str:
    lines = [BEGIN]
    for family, params, gid in all_graphs():
        n, edges = generate(family, params)
        pt = ", ".join(f"{k} = {v}" for k, v in params.items())
        lines += [
            f"[{gid}]",
            'role = ["known"]',
            f'source = "gen:{family}"',
            f"params = {{ {pt} }}" if pt else "params = {}",
            "seed = 0",
            f"n = {n}",
            f"m = {len(edges)}",
            f"directed = {str(family in DIRECTED).lower()}",
            "weighted = false",
            f'sha256 = "{edge_sha256(edges, family in DIRECTED)}"',
            f'degree_digest = "{degree_digest(n, edges)}"',
            f'edge_digest = "{graphio.edge_digest(edges, family in DIRECTED)}"',
            'licence = "generated"',
            "",
        ]
    lines.append(END)
    return "\n".join(lines) + "\n"


def known_toml() -> str:
    lines = [
        "# Known answers: generated by `python3 -m runner.known gen` from runner/known.py.",
        "# value: an int, or a string \"p/q\" for a non-integer rational; a list for a vector",
        "# (connected_components, strong_components: the sizes, descending). tol 0: compare equal; otherwise",
        "# |x - y| <= tol * max(1, |y|). `settings` pin the convention (see the header of known.py).",
        "",
    ]
    for family, params, gid in all_graphs():
        for label, k in values(family, params).items():
            entry, settings, shape = MEASURES[label]
            why = k.why.replace("\\", "\\\\").replace('"', '\\"')
            lines += [
                "[[known]]",
                f'graph = "{gid}"',
                f'measure = "{label}"',
                f'entry = "{entry}"',
                f"settings = {_toml_settings(settings)}",
                f'shape = "{shape}"',
                f"tol = {tolerance(k)!r}".replace("0.0", "0"),
                f'formula = "{family}.{label}"',
                f"value = {_fmt_value(k.value)}",
                f'derivation = "{why}"',
                "",
            ]
    return "\n".join(lines)


def merge_region(existing: str | None, region: str) -> str:
    if not existing:
        return ("# Graph catalog. The known-answer graphs below are generated; other\n"
                "# roles are added outside the marked region.\n\n" + region)
    if BEGIN in existing and END in existing:
        head, rest = existing.split(BEGIN, 1)
        _, tail = rest.split(END, 1)
        return head + region.rstrip("\n") + tail
    return existing.rstrip("\n") + "\n\n" + region


def build() -> dict[Path, str]:
    gpath = CATALOG / "graphs.toml"
    existing = gpath.read_text() if gpath.exists() else None
    return {gpath: merge_region(existing, graphs_toml()), CATALOG / "known.toml": known_toml()}


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "check"
    files = build()
    if cmd == "gen":
        CATALOG.mkdir(parents=True, exist_ok=True)
        for path, text in files.items():
            path.write_text(text)
            print("wrote", path)
        return 0
    if cmd == "check":
        bad = [str(p) for p, t in files.items() if not p.exists() or p.read_text() != t]
        for p in bad:
            print("stale:", p)
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
