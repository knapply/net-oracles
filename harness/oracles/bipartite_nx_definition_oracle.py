#!/usr/bin/env python3
"""Definition oracle for NetworkX's bipartite measures: exact rational
arithmetic from the published formulas, brute-force enumeration of
4-cycles, 3-paths, and matchings, the matrix exponential as its power
series, BiRank's limit as the projection of the start vector onto the
leading eigenspace, and the minimum vertex cover as an integer program
(SciPy's HiGHS). Inputs and encodings: manifest/bipartite_nx.yaml.

    python3 oracles/bipartite_nx_definition_oracle.py
"""

from __future__ import annotations

import itertools
import json
import math
import sys
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, FIXTURES, NA  # noqa: E402
import forced  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "bipartite_nx"
MEASURES = {}


def measure(name):
    def wrap(f):
        MEASURES[name] = f
        return f
    return wrap


def sets(fx):
    """(successor sets, predecessor sets) of the simple graph."""
    succ = {v: set() for v in range(fx.n)}
    pred = {v: set() for v in range(fx.n)}
    for a, b in zip(fx.src, fx.tgt):
        if a == b:
            continue
        succ[a].add(b)
        pred[b].add(a)
        if not fx.directed:
            succ[b].add(a)
            pred[a].add(b)
    return succ, pred


def top(fx):
    t = json.loads((FIXTURES / fx.name / "meta.json").read_text()).get("type")
    if t is not None:
        return [v for v in range(fx.n) if t[v] == 0]
    return list(range(0, fx.n, 2))


def side(fx):
    """One side of a bipartition of the simple graph, as a set, or None without one: `top` where every edge
    joins it to the other nodes. A fixture that states no side and whose even nodes are none, but which
    is bipartite, is split by distance: in each component the nodes at an even distance from its lowest."""
    edges = [(a, b) for a, b in zip(fx.src, fx.tgt) if a != b]
    split = set(top(fx))
    typed = json.loads((FIXTURES / fx.name / "meta.json").read_text()).get("type") is not None
    if not typed and any((a in split) == (b in split) for a, b in edges):
        near = [[] for _ in range(fx.n)]
        for a, b in edges:
            near[a].append(b)
            near[b].append(a)
        far = {}
        for start in range(fx.n):
            if start in far:
                continue
            far[start], queue = 0, [start]
            for v in queue:
                for w in near[v]:
                    if w not in far:
                        far[w] = far[v] + 1
                        queue.append(w)
        split = {v for v in far if far[v] % 2 == 0}
    return None if any((a in split) == (b in split) for a, b in edges) else split


def two_colouring(fx):
    succ, pred = sets(fx)
    nb = {v: succ[v] | pred[v] for v in range(fx.n)}
    colour = {}
    for comp_start in range(fx.n):
        if comp_start in colour:
            continue
        comp, frontier = {comp_start}, [comp_start]
        while frontier:
            v = frontier.pop()
            for w in nb[v]:
                if w not in comp:
                    comp.add(w)
                    frontier.append(w)
        starts = sorted(v for v in comp if succ[v])
        if not starts:
            for v in comp:
                colour[v] = 0
            continue
        # Parity of the distance from the start.
        dist = {starts[0]: 0}
        layer = [starts[0]]
        while layer:
            nxt = []
            for v in layer:
                for w in nb[v]:
                    if w not in dist:
                        dist[w] = dist[v] + 1
                        nxt.append(w)
            layer = nxt
        for v in comp:
            colour[v] = 1 - dist[v] % 2
        if any(colour[v] == colour[w] for v in comp for w in nb[v]):
            return None
    return [colour[v] for v in range(fx.n)]


# No value, rather than a -1 that reads as a number (refused, declared in the manifest):
NOT_BIPARTITE = "the graph has an odd cycle (or a loop): not bipartite"
NOT_SPLIT = "an edge joins two nodes of one side of the split: not a bipartition"
NO_EXTENDABILITY = "the double cover is disconnected or has no perfect matching: extendability is not defined"


@measure("bipartite_color")
def _bc(fx, e):
    if any(a == b for a, b in zip(fx.src, fx.tgt)):
        raise unit.Refused(NOT_BIPARTITE)            # a loop joins a node to itself
    c = two_colouring(fx)
    if c is None:
        raise unit.Refused(NOT_BIPARTITE)
    return c


@measure("projection")
def _proj(fx, e):
    succ, pred = sets(fx)
    out = []
    for u in top(fx):
        reach = sorted({v for x in succ[u] for v in succ[x]} - {u})
        for v in reach:
            common = succ[u] & pred[v]
            if e["weight"] == "count":
                w = len(common)
            elif e["weight"] == "newman":
                w = sum((Fraction(1, len(succ[x]) - 1) for x in common if len(succ[x]) > 1),
                        Fraction(0))
            elif e["weight"] == "jaccard":
                w = Fraction(len(common), len(succ[u] | pred[v]))
            else:
                w = Fraction(len(common), min(len(succ[u]), len(pred[v])))
            out.append((u, v, float(w)))
    return out


@measure("latapy_clustering")
def _lat(fx, e):
    if two_colouring(fx) is None:
        raise unit.Refused(NOT_BIPARTITE)
    succ, _ = sets(fx)
    out = []
    for v in range(fx.n):
        far = {u for x in succ[v] for u in succ[x]} - {v}
        total = Fraction(0)
        for u in far:
            inter = len(succ[u] & succ[v])
            denom = {"dot": len(succ[u] | succ[v]), "min": min(len(succ[u]), len(succ[v])),
                     "max": max(len(succ[u]), len(succ[v]))}[e["mode"]]
            total += Fraction(inter, denom)
        out.append(float(total / len(far)) if far else math.nan)      # a mean over no node: 0/0
    return out


def four_cycles(fx):
    """Every 4-cycle, as a frozenset of its four edges."""
    succ, _ = sets(fx)
    found = set()
    for a in range(fx.n):
        for c in range(a + 1, fx.n):
            common = sorted(succ[a] & succ[c])
            for b, d in itertools.combinations(common, 2):
                found.add(frozenset([frozenset((a, b)), frozenset((b, c)), frozenset((c, d)),
                                     frozenset((d, a))]))
    return found


@measure("butterflies")
def _bf(fx, e):
    count = [0] * fx.n
    for cyc in four_cycles(fx):
        for v in set().union(*cyc):
            count[v] += 1
    return count


@measure("robins_alexander")
def _ra(fx, e):
    succ, _ = sets(fx)
    paths = set()
    for v in range(fx.n):
        for u in succ[v]:
            for w in succ[u] - {v}:
                for x in succ[w] - {v, u}:
                    paths.add(min((v, u, w, x), (x, w, u, v)))
    if not paths:
        return [math.nan]           # no path of three edges: 0/0
    return [float(Fraction(4 * len(four_cycles(fx)), len(paths)))]


@measure("node_redundancy")
def _nr(fx, e):
    succ, _ = sets(fx)
    out = []
    for v in range(fx.n):
        k = len(succ[v])
        if k < 2:
            out.append(NA)      # no pair of neighbours: no value (NetworkX raises on such a node)
            continue
        pairs = sum(1 for a, b in itertools.combinations(sorted(succ[v]), 2)
                    if (succ[a] & succ[b]) - {v})
        out.append(float(Fraction(2 * pairs, k * (k - 1))))
    return out


def adjacency(fx):
    a = np.zeros((fx.n, fx.n))
    succ, _ = sets(fx)
    for u in range(fx.n):
        for v in succ[u]:
            a[u, v] = 1.0
    return a


def exp_and_cosh(a):
    """(sum over k of A^k / k!, the same over the even k), until the terms vanish: they grow while k is below the largest
    eigenvalue, so their number follows the network. Nothing cancels, and the two carry one factor, for their ratios alone."""
    term = np.eye(len(a))
    whole, even = term.copy(), term.copy()
    k, most = 0, float(np.abs(a).sum(axis=1).max(initial=0.0))
    while k <= most or np.abs(term).max(initial=0.0) > 1e-18 * np.abs(whole).max(initial=0.0):
        k += 1
        term = term @ a / k
        whole += term
        if k % 2 == 0:
            even += term
        if np.abs(whole).max(initial=0.0) > 1e250:
            term, whole, even = term * 1e-200, whole * 1e-200, even * 1e-200
    return whole, even


@measure("spectral_bipartivity")
def _sb(fx, e):
    whole, even = exp_and_cosh(adjacency(fx))
    return [even[i, i] / whole[i, i] for i in range(fx.n)] + [np.trace(even) / np.trace(whole)]


@measure("birank")
def _br(fx, e):
    t = top(fx)
    if len(t) in (0, fx.n):
        raise unit.Refused("one side of the split is empty: no biadjacency to rank")
    tset = set(t)
    b = [v for v in range(fx.n) if v not in tset]
    succ, _ = sets(fx)
    w = np.zeros((len(b), len(t)))
    for i, u in enumerate(b):
        for j, v in enumerate(t):
            if v in succ[u]:
                w[i, j] = 1.0
    if not w.any():
        # No tie between the sides: S = 0 and the ranking is 0 / 0.
        return [float("nan")] * fx.n
    dp = w.sum(axis=0)
    dp[dp == 0] = 1.0
    du = w.sum(axis=1)
    du[du == 0] = 1.0
    s = w / np.sqrt(du)[:, None] / np.sqrt(dp)[None, :]
    # The limit of p <- S^T S p from the uniform start: its projection onto
    # the leading eigenspace of S^T S, then u = S p, both L1-normalized.
    vals, vecs = np.linalg.eigh(s.T @ s)
    lead = vals >= vals.max() * (1 - 1e-9)
    p0 = np.ones(len(t)) / len(t)
    p = vecs[:, lead] @ (vecs[:, lead].T @ p0)
    u = s @ p
    p, u = p / np.abs(p).sum(), u / np.abs(u).sum()
    out = [0.0] * fx.n
    for j, v in enumerate(t):
        out[v] = p[j]
    for i, v in enumerate(b):
        out[v] = u[i]
    return out


@measure("bipartite_modularity")
def _bm(fx, e):
    succ, _ = sets(fx)
    red = set(top(fx))
    label = [3 * v // fx.n for v in range(fx.n)]
    deg = {v: len(succ[v]) for v in range(fx.n)}
    m = sum(deg[v] for v in red)
    if m == 0:
        return [math.nan]       # shares of no edges: 0/0
    q = Fraction(0)
    for c in set(label):
        members = {v for v in range(fx.n) if label[v] == c}
        inside = sum(1 for u in members for v in succ[u] if v in members) // 2
        k = sum(deg[v] for v in members & red)
        d = sum(deg[v] for v in members - red)
        q += Fraction(inside, m) - Fraction(k * d, m * m)
    return [float(q)]


@measure("vertex_cover")
def _vc(fx, e):
    from scipy.optimize import Bounds, LinearConstraint
    from milp_proved import milp

    succ, _ = sets(fx)
    edges = sorted({(min(a, b), max(a, b)) for a in range(fx.n) for b in succ[a]})
    if side(fx) is None:
        raise unit.Refused(NOT_SPLIT)
    if not edges:
        return [(0, 1)]
    a = np.zeros((len(edges), fx.n))
    for i, (u, v) in enumerate(edges):
        a[i, u] = a[i, v] = 1
    res = milp(np.ones(fx.n), constraints=LinearConstraint(a, lb=1),
               integrality=np.ones(fx.n), bounds=Bounds(0, 1))
    if res.status != 0:
        raise RuntimeError(f"HiGHS: {res.message}")
    return [(int(round(res.fun)), 1)]


def _bip_edges(fx):
    succ, _ = sets(fx)
    t = side(fx)
    if t is None:
        return None, None
    return sorted({(min(a, b), max(a, b)) for a in range(fx.n) for b in succ[a]}), t


def _assignment(fx, edges, cost, need):
    """Integer program: choose edges, each node at most once, `need` edges
    in all; minimize the total cost. None if infeasible."""
    from scipy.optimize import Bounds, LinearConstraint
    from milp_proved import milp

    if not edges:
        return 0.0 if need == 0 else None
    a = np.zeros((fx.n, len(edges)))
    for j, (u, v) in enumerate(edges):
        a[u, j] = a[v, j] = 1
    cons = [LinearConstraint(a, ub=1), LinearConstraint(np.ones((1, len(edges))), lb=need, ub=need)]
    res = milp(np.array(cost), constraints=cons, integrality=np.ones(len(edges)),
               bounds=Bounds(0, 1))
    if res.status not in (0, 2):
        raise RuntimeError(f"HiGHS: {res.message}")
    return None if res.status == 2 else res.fun


@measure("hopcroft_karp")
def _hk(fx, e):
    edges, t = _bip_edges(fx)
    if edges is None:
        raise unit.Refused(NOT_SPLIT)
    if not edges:
        return [(0, 1)]
    from scipy.optimize import Bounds, LinearConstraint
    from milp_proved import milp
    a = np.zeros((fx.n, len(edges)))
    for j, (u, v) in enumerate(edges):
        a[u, j] = a[v, j] = 1
    res = milp(-np.ones(len(edges)), constraints=LinearConstraint(a, ub=1),
               integrality=np.ones(len(edges)), bounds=Bounds(0, 1))
    if res.status != 0:
        raise RuntimeError(f"HiGHS: {res.message}")
    return [(int(round(-res.fun)), 1)]


@measure("nx_eppstein_size")
def _epp_size(fx, e):
    # Eppstein's procedure returns a maximum matching (Hopcroft and Karp
    # 1973): its size is the integer program's optimum.
    return _hk(fx, e)


def least_full_matching(n, small, edges, cost):
    """(the least total of whole-number costs over the matchings that cover every node of `small`, the matched
    pairs), or None where there is none: each node of `small` in turn is joined by the cheapest alternating
    path (Bellman and Ford's relaxation, matched edges going back at minus their cost), which keeps the
    matching the cheapest of its size on the nodes joined so far. In whole numbers, no library."""
    ties, mate = {v: [] for v in small}, {}         # mate: node of the other side -> node of `small`
    price = {}
    for (u, v), c in zip(edges, cost):
        a, b = (u, v) if u in ties else (v, u)
        ties[a].append(b)
        price[a, b] = c
    for start in small:
        reach, before = {start: 0}, {}              # nodes of `small`: cost of the cheapest path; b -> its a
        ends = {}
        changed = True
        while changed:
            changed = False
            for a in list(reach):
                for b in ties[a]:
                    x = reach[a] + price[a, b]
                    if mate.get(b) != a and (b not in ends or x < ends[b]):
                        ends[b], before[b], changed = x, a, True
                        if b in mate:
                            reach[mate[b]] = x - price[mate[b], b]
        free = [b for b in ends if b not in mate]
        if not free:
            return None
        b = min(free, key=lambda v: (ends[v], v))
        while True:                                 # turn the path round
            a = before[b]
            old = next((x for x, y in mate.items() if y == a), None)
            mate[b] = a
            if old is None:
                break
            del mate[old]
            b = old
    return sum(price[a, b] for b, a in mate.items()), [(a, b) for b, a in mate.items()]


@measure("min_weight_full_matching")
def _mwfm(fx, e):
    edges, t = _bip_edges(fx)
    if edges is None:
        raise unit.Refused(NOT_SPLIT)
    cost = [(u + 2 * v) % 7 + 1 for u, v in edges]
    small = min(sorted(t), sorted(set(range(fx.n)) - set(t)), key=len)
    best = least_full_matching(fx.n, small, edges, cost)
    if best is None:
        raise unit.Refused("no matching covers the smaller side: no full matching")
    return [(float(best[0]), 1)]


def perfect_matchings_exist(n, edges, removed):
    """Whether the graph minus the nodes in `removed` has a perfect matching."""
    nb = {v: set() for v in range(n)}
    for u, v in edges:
        nb[u].add(v)
        nb[v].add(u)

    @lru_cache(maxsize=None)
    def ok(mask):
        free = [v for v in range(n) if not mask >> v & 1]
        if not free:
            return True
        v = free[0]
        return any(not mask >> w & 1 and ok(mask | 1 << v | 1 << w) for w in nb[v])

    return ok(sum(1 << v for v in removed))


def _matching(left, nb, removed):
    """A maximum matching avoiding the nodes in `removed`, {right: left}, by augmenting
    paths from each left node in turn (Kuhn 1955)."""
    match = {}

    def augment(u, seen):
        for w in nb[u]:
            if w in removed or w in seen:
                continue
            seen.add(w)
            if w not in match or augment(match[w], seen):
                match[w] = u
                return True
        return False

    for u in left:
        if u not in removed:
            augment(u, set())
    return match


def _in_a_perfect_matching(left, nb, removed):
    """A function telling whether the edge (left u, right w) lies in a perfect matching of the network without the nodes
    in `removed`; None where it has none. Given one, an edge outside it is in another exactly when it closes an
    alternating cycle: when its ends lie in one strong component of the arcs u -> w of every edge, w -> u of the matched."""
    match = _matching(left, nb, removed)
    if len(match) < sum(1 for u in left if u not in removed):
        return None
    into = {u: w for w, u in match.items()}
    # a right node is taken as the left one it is matched to: u -> v for every edge from u to the partner of v
    ahead = {u: [match[w] for w in nb[u] if w not in removed] for u in into}
    back = {u: [] for u in into}
    for u, vs in ahead.items():
        for v in vs:
            back[v].append(u)
    order, seen = [], set()
    for root in ahead:                                  # Kosaraju: the order in which a search leaves the nodes
        if root in seen:
            continue
        seen.add(root)
        stack = [(root, iter(ahead[root]))]
        while stack:
            u, rest = stack[-1]
            v = next((v for v in rest if v not in seen), None)
            if v is None:
                order.append(u)
                stack.pop()
            else:
                seen.add(v)
                stack.append((v, iter(ahead[v])))
    part: dict = {}
    for root in reversed(order):
        if root in part:
            continue
        part[root], stack = root, [root]
        while stack:
            for v in back[stack.pop()]:
                if v not in part:
                    part[v] = root
                    stack.append(v)
    return lambda u, w: part[u] == part[match[w]]


PAIR_CAP = 20000


def _me_large(n, cover):
    """Extendability of a double cover too large to enumerate, straight from the
    definition where a small witness decides it: refused when the cover is
    disconnected or has no perfect matching; 0 when an edge lies in no perfect
    matching (not 1-extendable); 1 when it is 1-extendable and some two
    disjoint edges lie in no perfect matching (found among the first PAIR_CAP
    pairs in sorted order); None (declined) otherwise."""
    nb = {v: [] for v in range(n)}
    for u, w in cover:
        nb[u].append(w)
        nb[w].append(u)
    seen, stack = {0}, [0]
    while stack:
        for w in nb[stack.pop()]:
            if w not in seen:
                seen.add(w)
                stack.append(w)
    left = list(range(0, n, 2))
    half = n // 2
    if len(seen) < n or len(_matching(left, nb, frozenset())) < half:
        raise unit.Refused(NO_EXTENDABILITY)

    lies = _in_a_perfect_matching(left, nb, frozenset())
    if not all(lies(*edge) for edge in cover):
        return [0]
    pairs = 0
    for i, e in enumerate(cover):
        lies = None
        for f in cover[i + 1:]:
            if len({*e, *f}) < 4:
                continue
            pairs += 1
            if pairs > PAIR_CAP:
                raise unit.Declined(f"no extension is ruled out after {PAIR_CAP} pairs of edges")
            lies = lies or _in_a_perfect_matching(left, nb, frozenset(e))       # there is one: e lies in one of the whole
            if not lies(*f):
                return [1]
    raise unit.Declined("every two disjoint edges lie in a perfect matching: a larger k is not searched")


@measure("maximal_extendability")
def _me(fx, e):
    if fx.n == 0:
        raise unit.Declined("no edges: no perfect matching to extend to")
    succ, _ = sets(fx)
    edges = sorted({(min(a, b), max(a, b)) for a in range(fx.n) for b in succ[a]})
    n = 2 * fx.n
    cover = [(2 * a, 2 * b + 1) for a, b in edges] + [(2 * b, 2 * a + 1) for a, b in edges]
    if n > 20:
        return _me_large(n, sorted(cover))
    nb = {v: set() for v in range(n)}
    for u, v in cover:
        nb[u].add(v)
        nb[v].add(u)
    seen, stack = {0}, [0]
    while stack:
        for w in nb[stack.pop()]:
            if w not in seen:
                seen.add(w)
                stack.append(w)
    if len(seen) < n or not perfect_matchings_exist(n, cover, ()):
        raise unit.Refused(NO_EXTENDABILITY)
    return [extendability(range(0, n, 2), nb)]


def extendability(left, nb):
    """The largest k such that every matching of k edges of a connected bipartite graph with a perfect matching lies in one.
    Taking the ends of k edges away leaves a perfect matching whichever they are exactly when every set X of 1 to h - k
    of the h left nodes has |X| + k neighbours or more (Hall's condition on what is left). So a set short of
    neighbours allows no k above |N(X)| - |X|, and one that has them all rules out nothing."""
    left = list(left)
    seen = [0] * (1 << len(left))                       # the neighbours of each set of left nodes, as bits
    best = len(left)
    every = sum(1 << w for w in {w for u in left for w in nb[u]})
    for x in range(1, len(seen)):
        low = (x & -x).bit_length() - 1
        seen[x] = seen[x & (x - 1)] | sum(1 << w for w in nb[left[low]])
        if seen[x] != every:
            best = min(best, seen[x].bit_count() - x.bit_count())
    return best


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def only_matching(fx):
    """Each node's mate (-1: none) where there is one maximum matching (forced.py)."""
    top_nodes = side(fx)
    if top_nodes is None:
        raise unit.Declined("the graph has an odd cycle: no two sides")
    return forced.only_bipartite_matching(forced.simple(fx.n, fx.src, fx.tgt), top_nodes)


@measure("nx_hk_mates")
def _mates(fx, e):
    return [NA if m < 0 else m for m in only_matching(fx)]


@measure("nx_eppstein")
def _mate_pairs(fx, e):
    """(node, mate) of every matched node, in any order."""
    return [(v, m) for v, m in enumerate(only_matching(fx)) if m >= 0] or [(-2, -2)]



def cell(variant, v, fx):
    f = MEASURES.get(v["params"]["fn"])
    values = f(fx, v["params"]) if f else None
    return [1, 1] if v.get("object") and values is not None else values   # a proper colouring exists


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
