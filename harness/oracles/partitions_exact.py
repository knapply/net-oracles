"""Reference values for Walktrap, Voronoi communities, exact maximum modularity, the number of
fluid communities, and partition comparison, computed from the definitions. Used by
communities_definition_oracle.py; imports no network library.

- Walktrap (Pons and Latapy 2006): the walk distributions P^t_i. are computed in exact rational
  arithmetic, r^2 = sum_k (P_ik - P_jk)^2 / d_k (which needs no square roots), and at every step
  every adjacent pair of groups is scored by Ward's delta sigma exactly. Exact ties go to the pair
  with the smallest group names (the fixtures with ties are reported). Modularity of each level is
  exact.
- Voronoi communities (Deritei et al. 2014; Molnar et al. 2024): edge clustering coefficients by
  counting common neighbours, local relative densities by counting edges, all-pairs distances in
  exact arithmetic (Dijkstra's method), and every radius where the partition can change (every
  distinct distance between two nodes, and infinity) decided with exact comparisons; the radii between two
  at which the generators can change are passed over in one step (radius_search):
  generators by decreasing density, a node to the nearest generator, the radius of largest
  modularity. The method does not say how a tie is broken (equal densities, a node equidistant
  from two generators, two radii of equal modularity): where one is met no value is written
  (voronoi_values).
- Exact maximum modularity: every partition (restricted growth strings) for n <= 10; otherwise
  the integer linear program of Brandes et al. (2008), solved by SciPy's MILP interface (HiGHS)
  with a zero optimality gap, up to 36 nodes, and the modularity of the partition it returns
  evaluated exactly. The fixtures the entry lists in `skip` are not computed, as
  the entry's parameters tell every tool.
- Partition comparison (Meila 2007; Danon et al. 2005; van Dongen 2000; Rand 1971; Hubert and
  Arabie 1985; Vinh, Epps, and Bailey 2010): from the contingency table, with the expected mutual
  information summed term by term with log-gamma functions.
"""

from __future__ import annotations

import bisect
import heapq
import math
from decimal import Decimal, localcontext
from fractions import Fraction

import numpy as np

import codelength_exact
import exact_lengths
import fraction_cost
import unit
from map_equation import map_equation

# Partitions enumerated exhaustively up to this many nodes; the integer
# program beyond, up to MILP_MAX_NODES.
ENUM_MAX_NODES = 10
WALK_FRACTIONS = 40     # nodes up to which the walks of Walktrap are followed in fractions alone
MILP_MAX_NODES = 36
# States of the search over the orders of equal densities (Voronoi generators) before it gives up
GENERATOR_STATES = 20000
MOST_BITS = 1 << 14     # of the common denominator of the lengths of Voronoi communities; fractions beyond
MOST_BITS_IN_ALL = 1 << 31      # of the distances of all pairs in that unit: 256 MB


# Fixtures on which Walktrap meets exact ties (smallest group names first), reported at the end.
TIED: set[str] = set()


def blocks(n):
    return [3 * v // n for v in range(n)]


def stripes(n):
    return [(7 * v) % 4 for v in range(n)]


def first_appearance(labels):
    seen = {}
    return [seen.setdefault(c, len(seen)) for c in labels]


def weight_of(fx, i, weighted):
    return Fraction(fx.weights[i]) if weighted else Fraction(1)


# ---- Modularity ------------------------------------------------------------

def modularity(fx, membership, weighted, gamma=Fraction(1)):
    """Exact modularity (Newman and Girvan 2004; directed form of Leicht
    and Newman 2008): a loop adds 2w to A_ii in an undirected network and
    w in a directed one. None without edges."""
    n = fx.n
    a = {}
    k_out = [Fraction(0)] * n
    k_in = [Fraction(0)] * n
    for i, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        w = weight_of(fx, i, weighted)
        if fx.directed:
            a[(s, t)] = a.get((s, t), 0) + w
            k_out[s] += w
            k_in[t] += w
        else:
            if s == t:
                a[(s, s)] = a.get((s, s), 0) + 2 * w
            else:
                a[(s, t)] = a.get((s, t), 0) + w
                a[(t, s)] = a.get((t, s), 0) + w
            k_out[s] += w
            k_out[t] += w
    if not fx.directed:
        k_in = k_out
    total = sum(k_out)
    if total == 0:
        return None
    q = sum(w for (i, j), w in a.items() if membership[i] == membership[j])
    groups = {}
    for v in range(n):
        o, i_ = groups.get(membership[v], (Fraction(0), Fraction(0)))
        groups[membership[v]] = (o + k_out[v], i_ + k_in[v])
    q -= gamma * sum(o * i_ for o, i_ in groups.values()) / total
    return q / total


def flt(q):
    return None if q is None else float(q)


# ---- Walktrap ----------------------------------------------------------------

class Near(Exception):
    """Two costs too close to tell apart in digits."""


def walktrap(fx, steps, weighted):
    """The merges, in order; Refused where the walk is not defined. The fractions of the walk grow with the network and
    the digits of its weights. Above WALK_FRACTIONS nodes the costs are worked out in 80 digits first: with no weight below 0
    everything is a mean or a sum of squares, so an error stays below 1e-60 of 1 / the least strength, and the merges
    are those of the fractions wherever the two least costs are further apart than 1e-40 of it. Else the fractions decide."""
    if fx.n > WALK_FRACTIONS and not (weighted and fx.weighted and min(fx.weights, default=0) < 0):
        try:
            with localcontext() as ctx:
                ctx.prec = 80
                return _walktrap(fx, steps, weighted, lambda q: Decimal(q.numerator) / Decimal(q.denominator), Decimal("1e-40"))
        except Near:
            pass
    return _walktrap(fx, steps, weighted, Fraction, 0)


def _walktrap(fx, steps, weighted, number, room):
    n = fx.n
    rows = [dict() for _ in range(n)]
    other = [[Fraction(0), 0] for _ in range(n)]
    for i, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        w = weight_of(fx, i, weighted)
        rows[s][t] = rows[s].get(t, 0) + w
        if s != t:
            rows[t][s] = rows[t].get(s, 0) + w
            for v in (s, t):
                other[v][0] += w
                other[v][1] += 1
    for v in range(n):
        total, count = other[v]
        rows[v][v] = rows[v].get(v, 0) + (total / count if count else Fraction(1))
    deg = [sum(r.values()) for r in rows]
    if any(d == 0 for d in deg):
        import unit
        raise unit.Refused("a node whose ties all have weight 0: its step probabilities are 0 / 0")
    room = room and room / number(min(deg))
    rows = [{k: number(a / d) for k, a in row.items()} for row, d in zip(rows, deg)]       # the step probabilities
    deg = [number(d) for d in deg]

    def walk(i):
        x = {i: number(Fraction(1))}
        for _ in range(steps):
            y = {}
            for j, xj in x.items():
                for k, a in rows[j].items():
                    y[k] = y.get(k, 0) + xj * a
            x = y
        return x

    vec = {i: walk(i) for i in range(n)}
    size = {i: 1 for i in range(n)}
    nbrs = {i: {j for j in rows[i] if j != i} for i in range(n)}

    def delta(a, b):
        va, vb = vec[a], vec[b]
        r2 = sum((va.get(k, 0) - vb.get(k, 0)) ** 2 / deg[k] for k in set(va) | set(vb))
        return r2 * (size[a] * size[b]) / ((size[a] + size[b]) * n)

    cache = {}
    for a in range(n):
        for b in nbrs[a]:
            if a < b:
                cache[(a, b)] = delta(a, b)
    merges = []
    while cache:
        best = min(cache.values())
        pairs = sorted(p for p, d in cache.items() if d - best <= room)
        if len(pairs) > 1:
            if room:
                raise Near
            TIED.add(fx.name)
        a, b = pairs[0]
        new = n + len(merges)
        merges.append((a, b))
        sa, sb = size[a], size[b]
        keys = set(vec[a]) | set(vec[b])
        vec[new] = {k: (sa * vec[a].get(k, 0) + sb * vec[b].get(k, 0)) / (sa + sb) for k in keys}
        size[new] = sa + sb
        around = (nbrs[a] | nbrs[b]) - {a, b}
        for p in [p for p in cache if a in p or b in p]:
            del cache[p]
        for x in around:
            nbrs[x] = (nbrs[x] - {a, b}) | {new}
            cache[(x, new)] = delta(x, new)
        nbrs[new] = around
        del vec[a], vec[b]
    return merges


def cut(n, merges, k):
    """Membership after the first k merges, labelled by first appearance."""
    members = {i: [i] for i in range(n)}
    for i, (a, b) in enumerate(merges[:k]):
        members[n + i] = members.pop(a) + members.pop(b)
    lab = [0] * n
    for ms in members.values():
        for v in ms:
            lab[v] = min(ms)
    return first_appearance(lab)


def walktrap_values(fx, e):
    merges = walktrap(fx, e.get("steps", 4), e.get("weighted", False))
    if merges is None:
        return None
    output = e.get("output", "modularity")
    if output == "merges":
        return [tuple(m) for m in merges]
    if output == "cut":
        k = e["groups"]
        if not 1 <= k <= fx.n or fx.n - k > len(merges):
            return [None] * fx.n      # no level of the dendrogram has k groups
        return cut(fx.n, merges, fx.n - k)
    path = [modularity(fx, cut(fx.n, merges, s), e.get("weighted", False))
            for s in range(len(merges) + 1)]
    if path[0] is None:
        best = 0
    else:
        best = max(range(len(path)), key=lambda s: (path[s], -s))
    if output == "membership":
        return cut(fx.n, merges, best)
    return [flt(path[best])]


# ---- Voronoi -----------------------------------------------------------------

def simple_neighbors(fx):
    nb = [set() for _ in range(fx.n)]
    for s, t in zip(fx.src, fx.tgt):
        if s != t:
            nb[s].add(t)
            nb[t].add(s)
    return nb


def distances(n, arcs):
    """[[the shortest distance from i to j, None without a path]] for arcs (from, to, length of 0 or more, exact), by Dijkstra's method.
    One length for each (1 / weight has a denominator of its own), so that the common one of them all, which exact_lengths takes,
    can be too long to work with."""
    near = [{} for _ in range(n)]
    for a, b, x in arcs:
        if a != b and (b not in near[a] or x < near[a][b]):
            near[a][b] = x
    out = []
    for s in range(n):
        best, heap = [None] * n, [(0, s)]
        least = {s: 0}
        while heap:
            x, u = heapq.heappop(heap)
            if best[u] is None:
                best[u] = x
                for v, y in near[u].items():
                    if best[v] is None and (v not in least or x + y < least[v]):
                        least[v] = x + y
                        heapq.heappush(heap, (least[v], v))
        out.append(best)
    return out


def score_of(fx, weighted):
    """f(partition) = its modularity times the square of the total weight and a constant, a whole number: it orders partitions as the
    modularity does. None without weight."""
    weights = [weight_of(fx, i, weighted) for i in range(len(fx.src))]
    one = math.lcm(*(w.denominator for w in weights))
    ties, k_out, k_in = [], [0] * fx.n, [0] * fx.n
    for s, t, w in zip(fx.src, fx.tgt, weights):
        w = w.numerator * (one // w.denominator)
        for a, b in ((s, t),) if fx.directed else ((s, t), (t, s)):
            ties.append((a, b, w))
            k_out[a] += w
            k_in[b] += w
    total = sum(k_out)

    def score(membership):
        out, into = {}, {}
        for v, c in enumerate(membership):
            out[c] = out.get(c, 0) + k_out[v]
            into[c] = into.get(c, 0) + k_in[v]
        return total * sum(w for a, b, w in ties if membership[a] == membership[b]) - sum(out[c] * into[c] for c in out)
    return score if total else lambda membership: None


def voronoi(fx, e, every_tie=True):
    """(partition, modularity, radius or None for infinity, the ties the method leaves open). Without `every_tie` the search ends at
    the first tie, and there is no partition: no value is written then, whatever the other radii give."""
    n = fx.n
    weighted = e.get("weighted", False)
    mode = e.get("mode", "out")
    nb = simple_neighbors(fx)
    deg = [len(x) for x in nb]
    strength = [Fraction(0)] * n
    for i, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        if s != t:
            w = weight_of(fx, i, weighted)
            strength[s] += w
            strength[t] += w
    density = []
    for v in range(n):
        closed = nb[v] | {v}
        inside = sum(1 for a in closed for b in nb[a] if b in closed and a < b)
        boundary = sum(1 for a in closed for b in nb[a] if b not in closed)
        density.append(Fraction(0) if inside + boundary == 0
                       else strength[v] * Fraction(inside, inside + boundary))
    order = sorted(range(n), key=lambda v: (-density[v], v))
    arcs = []
    for i, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        if s == t:
            continue
        # 1 / w itself, not the double next to it: 1/3 + 1/6 and 1/2 are one distance, and a radius between them there is not
        base = 1 / Fraction(fx.weights[i]) if e.get("lengths") == "inverse" else Fraction(1)
        lo = min(deg[s], deg[t])
        ln = Fraction(0) if lo <= 1 else base * Fraction(lo - 1, len(nb[s] & nb[t]) + 1)
        if not fx.directed or mode in ("all", "out"):
            arcs.append((s, t, ln))
        if not fx.directed or mode != "out":
            arcs.append((t, s, ln))
    if any(x < 0 for _s, _t, x in arcs):
        raise ValueError("a length below 0: the cells have no nearest generator")
    one = exact_lengths.scale_of((x for _s, _t, x in arcs), min(MOST_BITS, MOST_BITS_IN_ALL // max(n * n, 1)))
    arcs = [(s, t, exact_lengths.whole(x, one)) for s, t, x in arcs]
    if n > 200 and any(isinstance(x, Fraction) for _s, _t, x in arcs):
        near = [[] for _ in range(n)]
        for s, t, x in arcs:
            near[s].append((t, x))
        unit.within(fraction_cost.of_searches(near), fraction_cost.MOST, "steps to add the reciprocals of the weights as fractions")
    d = distances(n, arcs)

    # Every distance is replaced by its rank among all the finite distances (the diagonal's 0
    # included), so each comparison below is the exact comparison of the rationals, done on
    # small integers; an unreachable pair ranks above every finite distance.
    universe = sorted({x for row in d for x in row if x is not None})
    rank_of = {x: i for i, x in enumerate(universe)}
    unreachable = len(universe) + 1
    rk = np.array([[unreachable if x is None else rank_of[x] for x in row] for row in d],
                  dtype=np.int64).reshape(n, n)
    by_density = {}
    for v in range(n):
        by_density.setdefault(density[v], []).append(v)
    same_density = [by_density[density[v]] for v in range(n)]
    score, cells, ties = score_of(fx, weighted), {}, set()

    def evaluate(limit):
        """(partition, its score, the generators, whether an order of equal densities is open) at the radii that `limit` distances are below"""
        excluded = np.zeros(n, dtype=bool)
        gens = []
        open_order = False
        for v in order:
            if excluded[v]:
                continue
            # a tie the method leaves open: a node of the same density, still in the search,
            # that this generator removes from it or that would remove this one
            for u in same_density[v]:
                if u != v and not excluded[u] and (rk[v][u] < limit or rk[u][v] < limit):
                    open_order = True
            gens.append(v)
            excluded[v] = True
            excluded |= rk[v] < limit
        if open_order:
            # every generator set some order of the equal densities gives; the tie is open only
            # if two of them give different partitions (on a complete graph each gives one group)
            sets = generator_sets(limit)
            if sets is None or len({tuple(cells_of(tuple(sorted(g)))[0]) for g in sets}) > 1:
                ties.add("generators")
        return *cells_of(tuple(gens)), gens, open_order

    def cells_of(g):
        if g not in cells:
            # each node joins its nearest generator, the earlier generator on a tie (argmin
            # returns the first of equal ranks); every node is a generator or within reach of one
            reach = rk[list(g), :]
            if n and bool(((reach == reach.min(axis=0)).sum(axis=0) > 1).any()):
                ties.add("equidistant")
            memb = first_appearance(np.argmin(reach, axis=0).tolist() if n else [])
            cells[g] = memb, score(memb)
        return cells[g]

    def generator_sets(limit):
        """Every set of generators the search can end with, over every order of the nodes of
        equal density; None past GENERATOR_STATES states of the search (not decided)."""
        within = [int("".join("1" if x < limit else "0" for x in rk[v][::-1]), 2) for v in range(n)]
        groups = [by_density[x] for x in sorted(by_density, reverse=True)]
        out, visited, stack = set(), set(), [(0, 0, frozenset())]
        while stack:
            state = stack.pop()
            if state in visited:
                continue
            visited.add(state)
            if len(visited) > GENERATOR_STATES:
                return None
            gi, excluded, chosen = state
            if gi == len(groups):
                out.add(chosen)
                continue
            free = [u for u in groups[gi] if not excluded >> u & 1]
            if not free:
                stack.append((gi + 1, excluded, chosen))
                continue
            clash = any(within[u] >> w & 1 for u in free for w in free if u != w)
            if not clash:
                mask = excluded
                for u in free:
                    mask |= within[u] | 1 << u
                stack.append((gi + 1, mask, chosen | frozenset(free)))
                continue
            for u in free:
                stack.append((gi, excluded | within[u] | 1 << u, chosen | {u}))
        return out

    def radius_search():
        """The limits to evaluate, from the smallest radius to infinity: every distinct distance between two nodes is a radius
        where the partition can change, and `limit` is how many distances are below it (all of them, for infinity).

        A larger radius only leaves more nodes out. While no generator comes to be nearer than the radius to a later one, each of them
        stays one and each node they left out stays out, so the generators and their cells are the same: the next radius to
        ask is the one above the least distance, of those not below the radius yet, from a generator to a later one. An order
        of equal densities becomes open only with a distance to a node that shares its density, so those are asked too, and
        where one is open every radius is, since the orders that it leaves are not followed here."""
        to_shared = rk[:, [len(x) > 1 for x in same_density]].reshape(-1) if n else np.zeros(0, dtype=np.int64)
        to_shared = np.unique(to_shared)
        last = len(universe)
        limit = 0 if any(x == 0 for i, row in enumerate(d) for j, x in enumerate(row) if i != j) else min(1, last)
        while True:
            gens, open_order = yield limit
            if limit >= last:
                return
            if open_order:
                limit += 1
                continue
            between = rk[np.ix_(gens, gens)][np.triu_indices(len(gens), 1)]
            ahead = [x[x >= limit].min(initial=last) for x in (between, to_shared)]
            limit = min(last, int(min(ahead)) + 1)

    if e.get("radius", -1.0) >= 0:
        radius = Fraction(e["radius"])
        memb, *_ = evaluate(bisect.bisect_left(universe, radius * one))
        return memb, modularity(fx, memb, weighted), radius, sorted(ties)
    # the radius of highest modularity is kept, the smallest on a tie
    best = None
    equal = False
    search = radius_search()
    limit = next(search)
    while True:
        memb, q, gens, open_order = evaluate(limit)
        if ties and not every_tie:
            return None, None, None, sorted(ties)
        if best is None or (q is not None and best[1] is not None and q > best[1]):
            best = (memb, q, Fraction(universe[limit]) / one if limit < len(universe) else None)
            equal = False
        elif q == best[1] and memb != best[0]:
            equal = True
        try:
            limit = search.send((gens, open_order))
        except StopIteration:
            break
    if equal:
        ties.add("radius")
    return best[0], modularity(fx, best[0], weighted), best[2], sorted(ties)


def voronoi_values(fx, e):
    """The partition (or its modularity), or None where a tie the method leaves open is met:
    Deritei et al. (2014) order the generators by local relative density, give each node to its
    nearest generator and choose the radius of highest modularity, and say nothing of two
    nodes of equal density of which one removes the other from the search, when the orders give
    different partitions or too many to list ("generators"), of a
    node at the same distance from two generators ("equidistant"), or of two radii whose
    different partitions have the same modularity ("radius"). Where one of these is met, at the
    entry's radius or at any radius of the search, another way of breaking it can give another
    partition (and, in the search, another best radius), so the measure has no one answer and
    none is written; `voronoi_ties` names the ties met."""
    memb, q, _r, ties = voronoi(fx, e, every_tie=False)
    if ties:
        return None
    if e.get("output", "membership") == "modularity":
        return [flt(q)]
    return memb


def voronoi_ties(fx, e):
    return voronoi(fx, e)[3]


# ---- Exact maximum modularity ------------------------------------------------


def restricted_growth(n):
    a = [0] * n

    def rec(i, top):
        if i == n:
            yield a
            return
        for c in range(top + 2):
            a[i] = c
            yield from rec(i + 1, max(top, c))

    if n == 0:
        yield []
    else:
        yield from rec(1, 0)


_OPTIMA = {}


def optimal_modularity(fx, weighted, gamma):
    """The exact maximum, computed once per (fixture, weights, resolution) in a process: the
    optimal_modularity entries and the bounds of the heuristic entries ask for the same search."""
    key = (fx.name, fx.n, len(fx.src), bool(weighted), Fraction(gamma))
    if key not in _OPTIMA:
        _OPTIMA[key] = _optimal_modularity(fx, weighted, gamma)
    return _OPTIMA[key]


def _optimal_modularity(fx, weighted, gamma):
    if fx.n <= ENUM_MAX_NODES:
        best = None
        for p in restricted_growth(fx.n):
            q = modularity(fx, p, weighted, gamma)
            if q is None:
                return None
            if best is None or q > best:
                best = q
        return best
    if fx.n > MILP_MAX_NODES:
        return "skip"
    from scipy.optimize import Bounds, LinearConstraint
    from milp_proved import milp
    from scipy.sparse import lil_matrix
    n = fx.n
    a = np.zeros((n, n))
    for i, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        w = fx.weights[i] if weighted else 1.0
        if fx.directed:
            a[s, t] += w
        elif s == t:
            a[s, s] += 2 * w
        else:
            a[s, t] += w
            a[t, s] += w
    kout, kin = a.sum(axis=1), a.sum(axis=0)
    total = kout.sum()
    if total == 0:
        return None
    # a node without a tie adds nothing to the group it is in: it is left alone
    tied = [v for v in range(n) if a[v].any() or a[:, v].any()]
    pairs = [(i, j) for x, i in enumerate(tied) for j in tied[x + 1:]]
    if not pairs:
        return modularity(fx, list(range(n)), weighted, gamma)
    index = {p: x for x, p in enumerate(pairs)}
    c = np.array([-(a[i, j] + a[j, i] - float(gamma) * (kout[i] * kin[j] + kout[j] * kin[i])
                    / total) for i, j in pairs])
    rows = []
    for x, i in enumerate(tied):
        for y, j in enumerate(tied[x + 1:], x + 1):
            for k in tied[y + 1:]:
                ij, jk, ik = index[(i, j)], index[(j, k)], index[(i, k)]
                rows += [((ij, 1), (jk, 1), (ik, -1)), ((ij, 1), (jk, -1), (ik, 1)),
                         ((ij, -1), (jk, 1), (ik, 1))]
    mat = lil_matrix((len(rows), len(pairs)))
    for r, terms in enumerate(rows):
        for col, v in terms:
            mat[r, col] = v
    # HiGHS stops 1e-6 from the best total and takes a cost below 1e-7 for none: the largest counts as 1e6
    res = milp(c * (1e6 / np.abs(c).max() if c.any() else 1), integrality=np.ones(len(pairs)), bounds=Bounds(0, 1),
               constraints=LinearConstraint(mat.tocsr(), -np.inf, 1),
               options={"mip_rel_gap": 0.0, "time_limit": 600})
    if not res.success:
        return "skip"
    x = np.round(res.x)
    if not seen(fx, weighted, gamma, pairs, x):
        return "skip"
    label = list(range(n))

    def find(v):
        while label[v] != v:
            label[v] = label[label[v]]
            v = label[v]
        return v

    for (i, j), xv in zip(pairs, x):
        if xv > 0.5:
            label[find(i)] = find(j)
    return modularity(fx, [find(v) for v in range(n)], weighted, gamma)


SEEN = Fraction(1, 10**10)      # of a modularity: what the integer program may leave of it open


def seen(fx, weighted, gamma, pairs, x) -> bool:
    """Whether the program's partition has the largest modularity to SEEN of it. The solver ends 2e-6 from the best total
    with the largest cost at 1e6, and 1e-12 of the total (milp_proved.closed): a share of the largest cost, beside which the
    modularity itself can be small. With one tie of 1e14 and three triangles of weight 1 on eleven nodes it put every
    node alone, modularity 0, where the triangles and the heavy pair give 1.8e-13. So what is left open, in fractions, is
    held against the modularity found; or it is less than the least by which two totals can differ, the costs being
    multiples of one fraction (whole weights: 1 over their sum). That fraction is the largest of which every cost is a
    multiple, so that the same network in other units has the same answer: with 1 over the common denominator of the
    costs in its place, a star of ten ties of 0.1 (a double with 2^55 below the line) was declined, and of ten ties of 1
    or 0.5 given its 0."""
    n, gamma = fx.n, Fraction(gamma)
    a = [[Fraction(0)] * n for _ in range(n)]
    for i, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        w = Fraction(fx.weights[i]) if weighted else Fraction(1)
        for u, v in ((s, t),) if fx.directed else ((s, t), (t, s)):
            a[u][v] += w
    kout, kin = [sum(r) for r in a], [sum(r[v] for r in a) for v in range(n)]
    total = sum(kout)
    cost = [a[i][j] + a[j][i] - gamma * (kout[i] * kin[j] + kout[j] * kin[i]) / total for i, j in pairs]
    found = sum((c for c, xv in zip(cost, x) if xv > 0.5), Fraction(0))
    left_open = (2 * max(map(abs, cost)) + abs(found)) / 10**12
    below = math.lcm(*(c.denominator for c in cost))
    if left_open * below < math.gcd(*(int(c * below) for c in cost)) or not any(cost):
        return True
    alone = sum((a[v][v] - gamma * kout[v] * kin[v] / total for v in range(n)), Fraction(0))
    return left_open <= SEEN * abs(alone + found)


# ---- Exact optima of the objectives a heuristic search works on ---------------------
# A heuristic community search (Leiden, spinglass, Infomap) returns the partition where its own
# run stops: that value belongs to the run, and no definition gives it. What the definition does
# give is the exact optimum of the objective over every partition, which no partition passes: a
# bound on any tool's answer, written on the small simple graphs where every partition can be
# listed.

def is_simple(fx):
    keys = [(a, b) if fx.directed else (min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt)]
    return all(a != b for a, b in keys) and len(set(keys)) == len(keys)


def best_pair_sum(n, gain):
    """The maximum over every partition of n nodes of the sum of gain[i][j] (i < j) over the pairs
    in one group: every partition is visited as a restricted growth string, a node's gain added
    when it joins a group. Exact (the gains are scaled to integers)."""
    scale = 1
    for i in range(n):
        for j in range(i + 1, n):
            scale = scale * gain[i][j].denominator // math.gcd(scale, gain[i][j].denominator)
    g = [[int(gain[i][j] * scale) if i < j else 0 for j in range(n)] for i in range(n)]
    best = None
    lab = [0] * n

    def visit(i, top, total):
        nonlocal best
        if i == n:
            if best is None or total > best:
                best = total
            return
        for c in range(top + 2):
            lab[i] = c
            visit(i + 1, max(top, c), total + sum(g[j][i] for j in range(i) if lab[j] == c))

    if n == 0:
        return Fraction(0)
    visit(1, 0, 0)
    return Fraction(best, scale)


def objective_optimum(e, fx):
    """[the exact optimum over every partition] of the objective the entry's search works on, or
    None where it is not written: a graph with a self-loop or parallel edges (each tool reads
    those its own way), no edge, more than ENUM_MAX_NODES nodes (modularity: the exact search of
    optimal_modularity, to MILP_MAX_NODES).

    leiden, modularity   the maximum modularity (Brandes et al. 2008)
    leiden, cpm          the maximum of (1/2m) sum_ij (A_ij - g) delta, i = j included (Traag,
                         Van Dooren and Nesterov 2011), g the entry's resolution as its decimal
    spinglass            the minimum of the Hamiltonian -sum_{i<j} (A_ij - g p_ij) delta (Reichardt
                         and Bornholdt 2006), p_ij = k_i k_j / 2m, or 2m / (n (n - 1)) for the
                         simple null model
    infomap              the minimum of the two-level map equation (Rosvall and Bergstrom 2008;
                         codelength_exact.py: exact flow, teleportation 0.15 when directed). Parallel
                         links add up, as their weights do in every tool; on a directed network a self-link
                         is a step that stays, and only an undirected one is read in two ways
    """
    fn, n = e["fn"], fx.n
    weighted = bool(e.get("weighted")) and fx.weighted
    if fn == "infomap" and fx.src and (fx.directed or all(a != b for a, b in zip(fx.src, fx.tgt))):
        got = codelength_exact.shortest(n, [(a, b, Fraction(weight_of(fx, i, weighted)))
                                            for i, (a, b) in enumerate(zip(fx.src, fx.tgt))], fx.directed)
        return None if got is None else [got[0]]
    if not fx.src or not is_simple(fx):
        return None
    if fn == "leiden" and e.get("objective") == "modularity":
        if fx.name in e.get("skip", []):
            return None
        v = optimal_modularity(fx, weighted, Fraction(str(e.get("resolution", 1))))
        return None if v is None or v == "skip" else [float(v)]
    if n > ENUM_MAX_NODES:
        return None
    if fx.directed:
        return None
    a = [[Fraction(0)] * n for _ in range(n)]
    for i, (s_, t_) in enumerate(zip(fx.src, fx.tgt)):
        a[s_][t_] += weight_of(fx, i, weighted)
        a[t_][s_] += weight_of(fx, i, weighted)
    k = [sum(row) for row in a]
    two_m = sum(k)
    if fn == "leiden" and e.get("objective") == "cpm":
        g = Fraction(str(e["resolution"]))
        gain = [[2 * a[i][j] - 2 * g for j in range(n)] for i in range(n)]
        return [float((best_pair_sum(n, gain) - g * n) / two_m)]
    if fn == "spinglass":
        g = Fraction(str(e.get("gamma", 1)))
        if e.get("null_model") == "simple":
            null = [[two_m / (n * (n - 1))] * n for _ in range(n)]
        else:
            null = [[k[i] * k[j] / two_m for j in range(n)] for i in range(n)]
        gain = [[a[i][j] - g * null[i][j] for j in range(n)] for i in range(n)]
        return [float(-best_pair_sum(n, gain))]
    return None


# ---- Partition comparison ------------------------------------------------------

def compare(x, y, method):
    n = len(x)
    if n == 0:
        return None
    cells, a, b = {}, {}, {}
    for u, v in zip(x, y):
        cells[(u, v)] = cells.get((u, v), 0) + 1
        a[u] = a.get(u, 0) + 1
        b[v] = b.get(v, 0) + 1

    def h(sizes):
        return -sum(s / n * math.log(s / n) for s in sizes.values())

    mi = sum(c / n * math.log(n * c / (a[u] * b[v])) for (u, v), c in cells.items())
    if method == "vi":
        return max(h(a) + h(b) - 2 * mi, 0.0)
    if method == "nmi":
        return 1.0 if h(a) + h(b) == 0 else 2 * mi / (h(a) + h(b))
    if method == "split_join":
        rows, cols = {}, {}
        for (u, v), c in cells.items():
            rows[u] = max(rows.get(u, 0), c)
            cols[v] = max(cols.get(v, 0), c)
        return 2 * n - sum(rows.values()) - sum(cols.values())

    def c2(k):
        return k * (k - 1) // 2

    if method in ("rand", "adjusted_rand"):
        if n < 2:
            return None
        s = sum(c2(c) for c in cells.values())
        sa, sb, total = sum(c2(k) for k in a.values()), sum(c2(k) for k in b.values()), c2(n)
        if method == "rand":
            return (total + 2 * s - sa - sb) / total
        expected = Fraction(sa * sb, total)
        denom = Fraction(sa + sb, 2) - expected
        return None if denom == 0 else float((s - expected) / denom)      # 0 / 0: no value
    if method == "ami":
        lg = math.lgamma
        emi = 0.0
        for ai in a.values():
            for bj in b.values():
                for nij in range(max(1, ai + bj - n), min(ai, bj) + 1):
                    logp = (lg(ai + 1) + lg(bj + 1) + lg(n - ai + 1) + lg(n - bj + 1)
                            - lg(n + 1) - lg(nij + 1) - lg(ai - nij + 1) - lg(bj - nij + 1)
                            - lg(n - ai - bj + nij + 1))
                    emi += nij / n * math.log(n * nij / (ai * bj)) * math.exp(logp)
        mean_h = (h(a) + h(b)) / 2
        if len(a) == len(b) and len(a) in (1, n):
            return None         # both one block, or both single nodes: 0 / 0
        denom = mean_h - emi
        if denom == 0:
            return None
        return (mi - emi) / denom
    raise ValueError(method)


# ---- Dispatch ----------------------------------------------------------------

def connected(fx):
    nb = simple_neighbors(fx)
    if fx.n == 0:
        return False
    seen = {0}
    stack = [0]
    while stack:
        v = stack.pop()
        for u in nb[v] - seen:
            seen.add(u)
            stack.append(u)
    return len(seen) == fx.n


def compute(e, fx):
    """The entry's values on fx, None for a measure this module does not compute. A value that is
    not defined comes back as None inside the list (the caller writes it as the entry's
    non-number, or declines the cell)."""
    fn = e["fn"]
    weighted = e.get("weighted", False)
    if fn == "walktrap":
        return walktrap_values(fx, e)
    if fn == "voronoi":
        return voronoi_values(fx, e)
    if fn == "map_equation":
        v = map_equation(fx, blocks(fx.n), weighted)
        return [None if v is None else v]
    if fn == "compare_partitions":
        v = compare(blocks(fx.n), stripes(fx.n), e["method"])
        return [None if v is None else float(v)]
    if fn == "optimal_modularity":
        if fx.name in e.get("skip", []):
            return None
        v = optimal_modularity(fx, weighted, Fraction(e.get("resolution", 1.0)))
        if v == "skip":
            return None
        return [None if v is None else float(v)]
    if fn in ("leiden", "spinglass", "infomap") and e.get("output") is None:
        return objective_optimum(e, fx)
    if fn == "fluid_communities" and e.get("output") == "groups":
        ok = connected(fx) and fx.n >= 2 and e["k"] <= fx.n
        return [e["k"] if ok else None]
    return None
