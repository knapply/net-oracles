"""Values worked out a second time: a formula of the manifest evaluated from the network alone, without the script of the
definition and by another route where there is one. fuzz/triage.py asks here where no other source on a network says
whether a value is right, because each of them declares a difference of its own there (or has no value): the definition's
value, or that of a tool that declares none, is then held to this one.

AGAIN: {entry: rule}. rule(g, v, rel, abs_) reads the network (runner/objects.py Graph, with `types` where the network
has two modes) and the value v, a flat list of numbers with NaN for no value; `rel` and `abs_` are the room that a tool's
own tolerance adds, 0 for the definition. It gives "" where v is right, what is wrong with it where it is not, and None
where the rule does not reach: the network is too large for it, or the answer is not unique and this one could not be
followed. None is never a pass: the pair stays unjudged and is counted so.

A name and a year in a rule say after whom the measure is named. What is computed is the formula written out there, and
what was opened of the work stands in data/citations.tsv.

The rules are held to the committed values of the definitions on every network they reach, and each to wrong values
(runner/tests/test_again.py).
"""
import functools
import heapq
import itertools
import math
import random
from collections import Counter, defaultdict
from fractions import Fraction

from runner import cells, guarded, objects
from runner.objects import Graph, written
from runner.tool_rules import burt_constraint

NAN = math.nan
CLOSE = 1e-10                   # relative room of a value worked out in floating point by both, and 1e-12 absolute
WORK = 12_000_000               # steps, about, that a rule may take on one network
MOST = 700                      # nodes, for a dense matrix
PATHS = 200_000                 # shortest paths listed one by one


class TooLarge(Exception):
    pass


def compared(due, v, rel=CLOSE, abs_=1e-12) -> str:
    """"" where the lists hold the same numbers, else the first difference."""
    if len(due) != len(v):
        return f"{len(due)} numbers are due, not {len(v)}"
    for i, (x, y) in enumerate(zip(due, v)):
        x, y = float(x), float(y)
        if (x != x) != (y != y) or x == x and x != y and not (math.isfinite(x) and math.isfinite(y)
                                                              and abs(x - y) <= max(abs_, rel * max(abs(x), abs(y)))):
            return f"index {i}: {x!r} is due"
    return ""


def held(value, rel=CLOSE, abs_=1e-12, order=False):
    """The rule of a value that is worked out whole: `value(g)` is the list due, None where it is not reached."""
    def rule(g, v, own_rel=0.0, own_abs=0.0):
        try:
            due = value(g)
        except TooLarge:
            return None
        if order:
            v = sorted(v)
        return None if due is None else compared(due, v, max(rel, own_rel), max(abs_, own_abs))
    return rule


def ratio(x, d):
    return x / d if d else NAN


# ------------------------------------------------------------------ neighbours and components

def near_of(g, mode="all"):
    """The distinct neighbours of each node along the arcs, loops left out."""
    out = [set() for _ in range(g.n)]
    for a, b, _w in g.edges:
        if a != b:
            if mode != "in" or not g.directed:
                out[a].add(b)
            if mode != "out" or not g.directed:
                out[b].add(a)
    return out


def reached(near, s):
    """{node: number of steps from s}."""
    d, now = {s: 0}, [s]
    while now:
        now = [w for v in now for w in near[v] if w not in d and d.setdefault(w, d[v] + 1)]
    return d


def components(g):
    near, seen, out = near_of(g), set(), []
    for v in range(g.n):
        if v not in seen:
            out.append(sorted(reached(near, v)))
            seen.update(out[-1])
    return out


# ------------------------------------------------------------------ shortest paths

class Paths:
    """The shortest paths of a network from each node. `lengths`: None (1 each), "weights" or "strength" (1 / w, a tie of
    weight 0 on no path); parallel edges count one by one (`distinct`) or a pair of nodes once, at its shortest edge.
    Lengths are whole numbers: the weights as they are written, times their common denominator. Where a length is 0
    the paths are listed, no node twice on one."""

    def __init__(self, g, lengths=None, distinct=True):
        self.n, self.directed, self.m = g.n, g.directed, len(g.edges)
        ws = [written(w) if lengths else Fraction(1) for _a, _b, w in g.edges]
        if any(w < 0 for w in ws):
            raise TooLarge("a length below 0")
        if lengths == "strength":
            ws = [1 / w if w else None for w in ws]
        scale = math.lcm(1, *(w.denominator for w in ws if w is not None))
        self.zero = any(w == 0 for w in ws)
        best: dict = defaultdict(list)
        for e, ((a, b, _w), w) in enumerate(zip(g.edges, ws)):
            if a != b and w is not None:
                for x, y in ((a, b),) if g.directed else ((a, b), (b, a)):
                    best[x, y].append((int(w * scale), e))
        self.out = [[] for _ in range(g.n)]
        for (x, y), es in best.items():
            self.out[x] += [(y, *e) for e in (es if distinct else [min(es)])]
        self.listed = 0
        if g.n * (self.m + 1) > WORK or self.zero and g.n * (self.m + 1) > WORK // 10:
            raise TooLarge

    def distances(self, s):
        d, todo = {}, [(0, s)]
        while todo:
            x, v = heapq.heappop(todo)
            if v not in d:
                d[v] = x
                for w, len_, _e in self.out[v]:
                    if w not in d:
                        heapq.heappush(todo, (x + len_, w))
        return d

    def each(self, s):
        """(distances, {target: [(the nodes, the edges) of a path]}): every shortest path from s, listed."""
        d, out = self.distances(s), defaultdict(list)

        def walk(v, nodes, edges):
            for w, len_, e in self.out[v]:
                if d[v] + len_ == d[w] and w not in nodes:
                    self.listed += 1
                    if self.listed > PATHS:
                        raise TooLarge
                    out[w].append((nodes + (w,), edges + (e,)))
                    walk(w, *out[w][-1])
        walk(s, (s,), ())
        return d, out

    def counts(self, s, without=frozenset()):
        """(distances, {target: number of shortest paths from s with none of `without` between or at its ends},
        the nodes by distance, {node: its predecessors, one for each edge})."""
        d = self.distances(s)
        order = sorted(d, key=d.get)
        before = {v: [] for v in order}
        for v in order:
            for w, len_, e in self.out[v]:
                if d[v] + len_ == d[w]:
                    before[w].append((v, e))
        k = {s: int(s not in without)}
        for v in order[1:]:
            k[v] = 0 if v in without else sum(k[u] for u, _e in before[v])
        return d, k, order, before

    def passing(self, s, targets=None):
        """({v: the shares of the shortest paths from s to every other node, or to those of `targets`, that pass through
        v, added up}, the same for each edge)."""
        nodes, edges = Counter(), Counter()
        if self.zero:
            for t, ps in self.each(s)[1].items():
                for path, es in ps if targets is None or t in targets else ():
                    for v in path[1:-1]:
                        nodes[v] += Fraction(1, len(ps))
                    for e in es:
                        edges[e] += Fraction(1, len(ps))
            return nodes, edges
        _d, k, order, before = self.counts(s)
        for w in reversed(order[1:]):
            for u, e in before[w]:
                x = k[u] / k[w] * ((targets is None or w in targets) + nodes[w])
                edges[e] += x
                if u != s:
                    nodes[u] += x
        return nodes, edges

    def through(self, group, s):
        """{target: the share of the shortest paths from s to it that pass a node of `group` between}."""
        if self.zero:
            return {t: Fraction(sum(any(v in group for v in p[1:-1]) for p, _e in ps), len(ps)) for t, ps in self.each(s)[1].items()}
        k = self.counts(s)[1]
        past = self.counts(s, group)[1]
        return {t: 1 - Fraction(past[t], k[t]) for t in k if t != s and t not in group}


def betweenness(lengths=None, distinct=True, normalized=False):
    """Freeman (1977): the shares of the shortest paths between two others that pass through a node, a pair counted once
    in an undirected network; normalized, over the number of those pairs."""
    def value(g):
        if normalized and g.n < 3:
            return [NAN] * g.n
        p = Paths(g, lengths, distinct)
        got = [p.passing(s)[0] for s in range(g.n)]
        d = (1 if g.directed else 2) if not normalized else (g.n - 1) * (g.n - 2)
        return [math.fsum(x[v] for x in got) / d for v in range(g.n)]
    return value


def percolation(g):
    """Piraveenan, Prokopenko and Hossain (2013): the share of the paths from s through v, weighted by x_s over the
    sum of the other nodes' states x, over n - 2. The states are the catalogue's, ((37 v) mod 11) / 10."""
    if g.n < 3:
        return [NAN] * g.n
    x = [Fraction((37 * v) % 11, 10) for v in range(g.n)]
    p = Paths(g, "weights", distinct=False)
    got = [p.passing(s)[0] for s in range(g.n)]
    rest = [sum(x) - y for y in x]
    if not all(rest):
        return None
    return [math.fsum(float(x[s] / rest[v]) * got[s][v] for s in range(g.n)) / (g.n - 2) for v in range(g.n)]


def of_group(p, group, endpoints=False):
    total = Fraction(0)
    for s in range(p.n):
        if s in group:
            if endpoints:
                total += len(p.distances(s)) - 1
            continue
        got = p.through(group, s)
        total += sum(x for t, x in got.items() if t not in group)
        if endpoints:
            total += sum(t in group for t in p.distances(s))
    return total


def group_betweenness(g):
    """Everett and Borgatti (1999): the shares of the shortest paths between two nodes outside the group, by weight, that
    pass through a member. The group is the catalogue's: the first nodes, three of them but at most n - 2."""
    p = Paths(g, "weights")
    return [float(of_group(p, set(range(min(3, max(1, g.n - 2))))) / (1 if g.directed else 2))]


def best_group(k, lengths=None, endpoints=False, normalized=True):
    """The largest group betweenness of k nodes, every group tried."""
    def value(g):
        if normalized and g.n < k + 2 or g.n < k:
            return [NAN]
        if math.comb(g.n, k) * g.n * (len(g.edges) + g.n) > WORK:
            raise TooLarge
        p = Paths(g, lengths, distinct=False)
        top = max(of_group(p, set(c), endpoints) for c in itertools.combinations(range(g.n), k))
        return [float(top / ((g.n - k) * (g.n - k - 1) if normalized else 1 if g.directed else 2))]
    return value


def closeness(g):
    """1 over the sum of the steps to the nodes reached; no value where none is."""
    near = near_of(g, "out")
    if g.n * (len(g.edges) + 1) > 2 * WORK:
        raise TooLarge
    return [ratio(1, sum(reached(near, v).values())) for v in range(g.n)]


def harmonic(g):
    near = near_of(g, "out")
    if g.n * (len(g.edges) + 1) > 2 * WORK:
        raise TooLarge
    return [ratio(math.fsum(1 / d for d in reached(near, v).values() if d), g.n - 1) for v in range(g.n)]


def twomode_closeness(g):
    """Borgatti and Everett (1997): n1 + 2 (n2 - 1), the least sum of distances of a node of the mode of n1 nodes,
    over the sum of its distances to the nodes it reaches."""
    if g.types is None:
        return None
    near, size = near_of(g), Counter(g.types)
    out = []
    for v in range(g.n):
        mine = size[g.types[v]]
        out.append(ratio(g.n - mine + 2 * (mine - 1), sum(reached(near, v).values())))
    return out


# ------------------------------------------------------------------ counts

def density(g):
    pairs = {(a, b) if g.directed else (min(a, b), max(a, b)) for a, b, _w in g.edges if a != b}
    return [ratio(len(pairs), g.n * (g.n - 1) / (1 if g.directed else 2))]


def twomode_density(g):
    if g.types is None:
        return None
    ties = {(min(a, b), max(a, b)) for a, b, _w in g.edges}
    return [ratio(len(ties), g.types.count(0) * g.types.count(1))]


def reciprocity_correlation(g):
    """The correlation of x_ij and x_ji over the ordered pairs: with p the density and r the share of arcs returned,
    (r - p) / (1 - p) (Garlaschelli and Loffredo 2004)."""
    arcs = {(a, b) for a, b, _w in g.edges if a != b}
    most = g.n * (g.n - 1)
    if not arcs or len(arcs) == most:
        return [NAN]
    p, r = Fraction(len(arcs), most), Fraction(sum((b, a) in arcs for a, b in arcs), len(arcs))
    return [float((r - p) / (1 - p))]


def ties_by_group(g):
    """For each node, its ties to the groups v mod 3, both directions together and a loop twice."""
    out = [[0] * min(3, g.n) for _ in range(g.n)]
    for a, b, _w in g.edges:
        out[a][b % 3] += 1
        out[b][a % 3] += 1
    return out


def node_ei(g):
    """Krackhardt and Stern (1988) for one node: (ties out of its group - ties within) / all."""
    return [ratio(sum(x) - 2 * x[v % 3], sum(x)) for v, x in enumerate(ties_by_group(g))]


TRIADS = "003 012 102 021D 021U 021C 111D 111U 030T 030C 201 120D 120U 120C 210 300".split()


def triads(g, meets=None):
    """Holland and Leinhardt (1970): the 16 types of three nodes, of those with a node in `meets` where it is given. A type is
    told by its mutual, asymmetric and empty pairs and, where these leave a choice, by where the asymmetric arcs begin and end."""
    n = g.n
    out = near_of(g, "out")
    near = near_of(g)
    if sum(len(x) for x in near) * n > 2 * WORK:
        raise TooLarge
    got = Counter()
    for u in range(n):
        for v in near[u]:
            if v < u:
                continue
            for w in range(n):
                # each triple once: from the first of its joined pairs
                if w in (u, v) or w < v and w in near[u] and (min(u, w), max(u, w)) < (u, v) \
                        or w in near[v] and (min(v, w), max(v, w)) < (u, v) \
                        or meets is not None and not meets & {u, v, w}:
                    continue
                pairs = ((u, v), (v, w), (u, w))
                both = [(a, b) for a, b in pairs if b in out[a] and a in out[b]]
                one = [(a, b) if b in out[a] else (b, a) for a, b in pairs if (b in out[a]) != (a in out[b])]
                name = f"{len(both)}{len(one)}{3 - len(both) - len(one)}"
                starts, ends = {a for a, _b in one}, {b for _a, b in one}
                if name in ("021", "120"):
                    name += "D" if len(starts) == 1 else "U" if len(ends) == 1 else "C"
                elif name == "111":             # whether the lone arc points at the pair that is mutual
                    name += "D" if one[0][1] in both[0] else "U"
                elif name == "030":
                    name += "C" if len(starts) == 3 else "T"
                got[name] += 1
    got["003"] = math.comb(n, 3) - (0 if meets is None else math.comb(n - len(meets), 3)) - sum(got.values())
    return [got[x] for x in TRIADS]


def krackhardt(g):
    """Connectedness, hierarchy and efficiency, as the entry states them."""
    out, n = near_of(g, "out"), g.n
    if n * (len(g.edges) + n) > WORK:
        raise TooLarge
    reach = [set(reached(out, v)) for v in range(n)]
    parts = components(g)
    joined = sum(len(c) * (len(c) - 1) // 2 for c in parts)
    one = both = 0
    for u, v in itertools.combinations(range(n), 2):
        a, b = v in reach[u], u in reach[v]
        one += a or b
        both += a and b
    least = sum(len(c) - 1 for c in parts)
    most = sum(len(c) * (len(c) - 1) for c in parts)
    return [ratio(joined, n * (n - 1) // 2), 1 - ratio(both, one), 1 - ratio(sum(map(len, out)) - least, most - least)]


def disparity(g):
    """Serrano, Boguna and Vespignani (2009): (1 - w / s)^(k - 1) at each end, the smaller of the two; loops left out."""
    s, k = [Fraction(0)] * g.n, [0] * g.n
    for a, b, w in g.edges:
        if w < 0:
            return None
        for x in (a, b) if a != b else ():
            s[x] += written(w)
            k[x] += 1
    def at(x, w):               # nothing at an end whose ties all weigh 0: w / s is 0 / 0
        return [Fraction(1)] if k[x] == 1 else [(1 - written(w) / s[x]) ** (k[x] - 1)] if s[x] else []
    return [NAN if a == b else float(min(at(a, w) + at(b, w), default=NAN)) for a, b, w in g.edges]


def barrat(g):
    """Barrat and others (2004), equation 5: over the triangles of a node, the mean weight of its two ties there, over
    s (k - 1)."""
    near = [{} for _ in range(g.n)]
    for a, b, w in g.edges:
        if a != b:
            if b in near[a]:
                return None                     # parallel edges: no tool of the entry has a value
            near[a][b] = near[b][a] = written(w)
    out = []
    for x in near:
        up = sum((x[j] + x[h] for j, h in itertools.combinations(x, 2) if h in near[j]), Fraction(0))
        down = sum(x.values()) * (len(x) - 1)
        out.append(float(up / down) if down else NAN)
    return out


# ------------------------------------------------------------------ linear algebra

def information(weighted=False):
    """Stephenson and Zelen (1989) through the resistance distances R of the ties as resistors of 1 / a, a the weight of a pair, in
    a directed network the larger of its two directions: n over the sum of a node's R. Nodes without a tie have 0; no
    value where the others are not in one piece."""
    def value(g):
        import numpy as np
        n = g.n
        a = np.zeros((n, n))
        for x, y, w in g.edges:
            if weighted and w < 0:
                return None
            if x != y:
                a[x, y] += w if weighted else 1
                if not g.directed:
                    a[y, x] += w if weighted else 1
        a = np.maximum(a, a.T) if weighted else np.minimum(a + a.T, 1)
        some = [v for v in range(n) if a[v].any()]
        if not some:
            return [0.0] * n
        near = [set(np.flatnonzero(x)) for x in a]
        if len(reached(near, some[0])) < len(some):
            return [NAN if v in some else 0.0 for v in range(n)]
        if len(some) > 400:
            raise TooLarge
        a = a[np.ix_(some, some)]
        lap = np.diag(a.sum(axis=1)) - a
        if np.linalg.cond(lap[1:, 1:]) > 1e6:
            return None
        x = np.zeros_like(lap)
        x[1:, 1:] = np.linalg.inv(lap[1:, 1:])          # the first node grounded
        d = np.diag(x)
        out = [0.0] * n
        for v, r in zip(some, (d[:, None] + d[None, :] - 2 * x).sum(axis=1)):
            out[v] = float(len(some) / r)
        return out
    return value


def _exponential(a):
    import numpy as np
    x, vec = np.linalg.eigh(a)
    return (vec * np.exp(x)) @ vec.T


def second_order(g):
    """Kermarrec and others (2009): the standard deviation of the return time T_i of the walk that goes to a neighbour j with
    probability 1 / max(d_i, d_j). Its law at rest is uniform, so E T_i = n and E T_i^2 = n (2 n D_ii + 1) with D the deviation
    matrix (I - P + J / n)^-1 - J / n (Kemeny and Snell, Finite Markov Chains)."""
    import numpy as np
    near, n = near_of(g), g.n
    if not 1 < n <= 1000:
        return None
    step = np.zeros((n, n))
    for i, x in enumerate(near):
        for j in x:
            step[i, j] = 1 / max(len(x), len(near[j]))
    seen, stack = {0}, [0]
    while stack:
        new = near[stack.pop()] - seen
        seen |= new
        stack += new
    if len(seen) < n:
        return None
    step[range(n), range(n)] = 1 - step.sum(axis=1)
    d = np.linalg.inv(np.eye(n) - step + 1 / n).diagonal() - 1 / n
    return [math.sqrt(max(0.0, float(n * (2 * n * x + 1) - n * n))) for x in d]


def communicability(g):
    """Estrada and Hatano (2008): the exponential of the 0/1 matrix of the ties, a loop once, through its eigenvectors; only where
    no number is a rounding error of the largest."""
    import numpy as np
    if g.n > 120:
        raise TooLarge
    a = np.zeros((g.n, g.n))
    for x, y, _w in g.edges:
        a[x, y] = a[y, x] = 1
    full, piece = _exponential(a), {v: i for i, c in enumerate(components(g)) for v in c}
    if g.n and full.max() > 1e7 * min(full[p, q] for p in range(g.n) for q in range(g.n) if piece[p] == piece[q]):
        raise TooLarge
    return [float(x) for x in full.ravel()]


def communicability_betweenness(g):
    """Estrada, Higham and Hatano (2009), by the difference of two matrix exponentials: only where that keeps
    its digits, on networks of 120 nodes at most whose least count of walks is no rounding error of the
    largest."""
    import numpy as np
    n = g.n
    if n > 120:
        raise TooLarge
    a = np.zeros((n, n))
    for x, y, _w in g.edges:
        a[x, y] = a[y, x] = 1
    if n < 3:                       # no pair of other nodes: 0 / 0
        return [NAN] * n
    full = _exponential(a)
    piece = {v: i for i, c in enumerate(components(g)) for v in c}
    if full.max() > 1e4 or full.max() > 1e7 * min(full[p, q] for p in range(n) for q in range(n) if piece[p] == piece[q]):
        raise TooLarge
    out = []
    for r in range(n):
        less = a.copy()
        less[r, :] = less[:, r] = 0
        rest = _exponential(less)
        out.append(math.fsum((full[p, q] - rest[p, q]) / full[p, q] for p in range(n) for q in range(n)
                             if p != q and r not in (p, q) and piece[p] == piece[q]) / ((n - 1) ** 2 - (n - 1)))
    return out


def burt_constraint(weighted):
    """Burt (1992), Structural Holes: the sum over a node's contacts j of (p_ij + sum over q of p_iq
    p_qj)^2, p_ij the share of i's ties that lie with j, both directions and parallel edges added up, loops left out.
    A node without contacts has no value."""
    def rule(g):
        if any(w < 0 for _a, _b, w in g.edges) and weighted:
            return None
        ties = [{} for _ in range(g.n)]
        for a, b, w in g.edges:
            w = w if weighted else 1.0
            if a != b and w:
                ties[a].setdefault(b, []).append(w)
                ties[b].setdefault(a, []).append(w)
        share = []
        for t in ties:
            all_ = math.fsum(w for ws in t.values() for w in ws)
            share.append({j: math.fsum(ws) / all_ for j, ws in t.items()})
        out = []
        for i, mine in enumerate(share):
            through = {j: [p] for j, p in mine.items()}
            for q, p in mine.items():
                for j, x in share[q].items():
                    if j in mine:
                        through[j].append(p * x)
            out.append(math.fsum(math.fsum(x) ** 2 for x in through.values()) if mine else NAN)
        return out
    return rule


def hierarchy(g, every=False):
    """Burt (1992): the Coleman-Theil index of concentration of a node's constraints c over its contacts, no value with
    fewer than two. A contact is a node whose ties to it do not add up to 0, or with `every` any that a tie leads to; each
    share of a node whose ties all add up to 0 is then 0 (NetworkX, normalized_mutual_weight), and its index 0/0."""
    z = [defaultdict(Fraction) for _ in range(g.n)]
    for a, b, w in g.edges:
        if w < 0:
            return None
        if a != b:
            for x, y in ((a, b), (b, a)):
                z[x][y] += written(w)
    share = [{j: float(w / sum(x.values())) if w else 0.0 for j, w in x.items() if every or w} for x in z]
    out = []
    for mine in share:
        if len(mine) < 2:
            out.append(NAN)
            continue
        c = [math.fsum([p, *(mine[q] * share[q][j] for q in mine if q != j and j in share[q])]) ** 2 for j, p in mine.items()]
        mean = math.fsum(c) / len(c)
        out.append(math.fsum(x / mean * math.log(x / mean) for x in c if x) / (len(c) * math.log(len(c))) if mean else NAN)
    return out


def laplacian_pairs(weighted, kind="laplacian", count=3, last=False, drops=False):
    """The three least eigenvalues of D - A (of A, a loop once on its diagonal; `last`: the largest first), for each a
    1 where it is simple, and its vector: length 1, its largest number (the first of those within 1e-6 of it) above 0
    and |L x - t x| no more than rounding, no value where the eigenvalue is repeated: another within 1e-8 of the largest
    row sum of |L|, as the entries say. A solver's rounding is below 1e-13 of that sum, so only a gap within a tenth of
    the 1e-8 is left alone, and an eigenvalue may be 1e-12 of the sum off. `drops`: a repeated eigenvalue may be given fewer times than it is there, but once at least."""
    def rule(g, v, rel=0.0, abs_=0.0):
        import numpy as np
        n = g.n
        k = min(count, n)
        if n > 1000 or not n:
            return None
        lap = np.zeros((n, n))
        for a, b, w in g.edges:
            w = w if weighted else 1.0
            if kind == "adjacency":
                lap[a, b] += w
                lap[b, a] += w if a != b else 0
            elif a != b:
                lap[a, a] += w
                lap[b, b] += w
                lap[a, b] -= w
                lap[b, a] -= w
        due = np.linalg.eigvalsh(lap)[::-1 if last else 1]
        size = (abs(lap).sum(axis=1).max() or 1.0)
        room = max(1e-12, rel, abs_) * size
        if len(v) != 2 * k + k * n:
            return f"{2 * k + k * n} numbers are due, not {len(v)}"
        if drops:
            kept: list = []
            for x in due:
                if len(kept) == k or not kept or abs(x - kept[-1]) > room or abs(v[len(kept)] - x) <= room:
                    kept.append(x)
            due, all_ = np.array((kept + [math.nan] * k)[:k]), due
        else:
            all_ = due
        for i in range(k):
            if not abs(v[i] - due[i]) <= room:
                return f"index {i}: the eigenvalue {float(due[i])!r} is due"
            gap = min(sorted(abs(x - due[i]) for x in all_)[1:2], default=math.inf) / size
            if 0.9e-8 < gap < 1.1e-8:
                return None
            if v[k + i] != (gap > 1e-8):
                return f"index {k + i}: whether {float(due[i])!r} is simple"
            x = np.array(v[2 * k + i * n:2 * k + (i + 1) * n], dtype=float)
            if gap < 1e-8:
                if not np.isnan(x).all():
                    return f"the repeated eigenvalue {float(due[i])!r} has no one vector"
            elif not (abs(np.linalg.norm(x) - 1) <= 1e-8 and np.linalg.norm(lap @ x - due[i] * x) <= 10 * room
                      and x[np.argmax(abs(x) >= abs(x).max() * (1 - 1e-6))] > 0):
                return f"vector {i} is not the unit eigenvector of {float(due[i])!r}"
        return ""
    return rule


def fiedler_of_two(g, v, rel=0.0, abs_=0.0):
    """Two nodes: the unit vector of the one nonzero eigenvalue, its first number below 0."""
    if g.n != 2 or not any(a != b for a, b, _w in g.edges):
        return None
    return compared([-math.sqrt(0.5), math.sqrt(0.5)], v, max(CLOSE, rel), max(1e-12, abs_))


def one_leading_line(a, top):
    """Whether a matrix without an element below 0 has one line of eigenvectors of its largest eigenvalue though that is
    repeated: the strong parts that have it lie on one path, each within reach of the next (Rothblum 1975: the longest chain of them
    is then as long as the eigenvalue is often, one Jordan block). Two of them apart have a vector each."""
    import numpy as np
    n = len(a)
    reach = (np.eye(n) + (a > 0)) > 0
    for _ in range(max(1, n.bit_length())):
        reach = (reach.astype(float) @ reach) > 0
    parts = {frozenset(np.nonzero(reach[i] & reach[:, i])[0].tolist()) for i in range(n)}
    lead = [min(p) for p in parts if max(np.linalg.eigvals(a[np.ix_(sorted(p), sorted(p))]).real) > top * (1 - 1e-5)]
    return all(reach[i, j] or reach[j, i] for i in lead for j in lead)


def leading_vector(weighted, loops, into, simple=False, unit=False):
    """An eigenvector of the largest eigenvalue, its largest number 1 or its length 1: the residual is rounding, and no
    number is below 0 where no weight is, their sum where one is. Not where that eigenvalue is
    repeated with more than one vector (one_leading_line) or one of a complex pair (weights below 0), which has no real vector, nor in a network without a cycle, all of whose eigenvalues are 0."""
    def rule(g, v, _rel=0.0, _abs=0.0):
        import numpy as np
        if g.n > 300 or not g.n or len(v) != g.n:
            return None
        a = np.zeros((g.n, g.n))
        for s, t, w in g.edges:
            w = w if weighted else 1.0
            if s == t:
                x = min(loops, 1) * w if g.directed else loops * w
                a[s, s] = x if simple else a[s, s] + x
            else:
                a[s, t] = 1 if simple else a[s, t] + w
                if not g.directed:
                    a[t, s] = a[s, t]
        a = a.T if into else a
        left = set(range(g.n))
        while ends := {i for i in left if not any(a[i, j] for j in left)}:
            left -= ends
        x = np.array(v, dtype=float)
        if np.isnan(x).any():
            return None
        if not left:
            return None
        from runner.in_words import _parts
        # part by part: an eigenvalue that parts share where one feeds the next, the solver returns for the whole only to 4e-4 or so
        values = np.concatenate([np.linalg.eigvals(a[np.ix_(p, p)]) for p in _parts(a)])
        top = max(values.real)
        if top <= 1e-9 * abs(a).max():
            return None
        below = (a < 0).any()
        if sum(abs(values - top) < 1e-5 * (abs(values).max() or 1.0)) != 1 and (below or not one_leading_line(a, top)):
            return None
        size = x.max() if into and not unit else np.linalg.norm(x)
        if abs(size - 1) > 1e-9 or (x.sum() < -1e-9 if below else x.min() < -1e-9):
            return "the vector due has the size 1 and a sum above 0"
        if np.linalg.norm(a @ x - top * x) > 1e-7 * top:
            return f"no eigenvector of the largest eigenvalue {float(top)!r}"
        return ""
    return rule


# ------------------------------------------------------------------ searches

def edit_distance(labels):
    """The least number of insertions, deletions and relabellings of nodes and ties that turn the network into the
    catalogue's second one: without its first edge, with a tie from the first node to the last, and with one node
    more, tied to the second. Every map of nodes to nodes or to none is tried, a branch left where it costs too much
    already."""
    def value(g):
        n = g.n
        if n > 7 or not n:
            raise TooLarge
        key = (lambda a, b: (a, b)) if g.directed else (lambda a, b: (min(a, b), max(a, b)))
        one = [(a, b) for a, b, _w in g.edges]
        two = one[1:]
        if key(0, n - 1) not in {key(*x) for x in two}:
            two.append((0, n - 1))
        two.append((n, min(1, n - 1)))
        first, second = ({key(*x): i % 2 for i, x in enumerate(es)} for es in (one, two))
        best = [n + n + 1 + len(first) + len(second)]

        def ties(m, i):
            """The cost of the ties of node i of the first network to the nodes before it, and how many are kept."""
            cost = kept = 0
            for j in range(i + 1):
                for a, b in {(i, j), (j, i)} if g.directed else {key(i, j)}:
                    if (a, b) in first:
                        x = key(m[a], m[b]) if m[a] is not None and m[b] is not None else None
                        if x in second:
                            kept += 1
                            cost += labels == "both" and first[a, b] != second[x]
                        else:
                            cost += 1
            return cost, kept

        def go(m, cost, kept):
            if cost >= best[0]:
                return
            i = len(m)
            if i == n:
                best[0] = min(best[0], cost + n + 1 - sum(x is not None for x in m) + len(second) - kept)
                return
            for x in [y for y in range(n + 1) if y not in m] + [None]:
                now = [*m, x]
                more, still = ties(now, i)
                go(now, cost + more + (x is None or labels != "none" and x % 2 != i % 2), kept + still)
        go([], 0, 0)
        return [best[0]]
    return value


def hypercube(g):
    d = min(g.n, 8)
    ties = sorted((a, a | 1 << i) for a in range(2 ** d) for i in range(d) if not a >> i & 1)
    return [2 ** d, *itertools.chain.from_iterable(ties)]


def turned(g):
    """The maps of the network onto its copy with the nodes in reverse order: how many, up to 5000, and whether there
    is one."""
    n = g.n
    if n > 6:
        raise TooLarge
    count = Counter((a, b) if g.directed else (min(a, b), max(a, b)) for a, b, _w in g.edges)

    def fits(p):
        return all(count[x, y] == c for (x, y), c in ((((p[a], p[b]) if g.directed or p[a] <= p[b] else (p[b], p[a])), c)
                                                      for (a, b), c in turn.items()))
    turn = Counter()
    for (a, b), c in count.items():
        x, y = n - 1 - a, n - 1 - b
        turn[(x, y) if g.directed else (min(x, y), max(x, y))] += c
    found = min(5000, sum(fits(p) for p in itertools.permutations(range(n))))
    return [found, int(found > 0)]


def colours_along(depth):
    """The least free colour for each node, in the order in which a search finds them: from the lowest node not yet
    found, neighbours by their number."""
    def value(g):
        near = [sorted(x) for x in near_of(g)]
        order, seen = [], set()
        for s in range(g.n):
            if s in seen:
                continue
            if depth:
                todo = [s]
                while todo:
                    v = todo.pop()
                    if v not in seen:
                        seen.add(v)
                        order.append(v)
                        todo += [w for w in reversed(near[v]) if w not in seen]
            else:
                found = [s]
                seen.add(s)
                for v in found:
                    new = [w for w in near[v] if w not in seen]
                    seen.update(new)
                    found += new
                order += found
        colour: dict = {}
        for v in order:
            used = {colour.get(w) for w in near[v]}
            colour[v] = next(c for c in itertools.count() if c not in used)
        return [colour[v] for v in range(g.n)]
    return value


def least_connectivity(g, v, _rel=0.0, _abs=0.0):
    """The greedy count of disjoint paths has 0 where some node has no tie, or is reached by none, and where an
    undirected network is in pieces, and 1 where all reach each other until one node is taken out, and n - 1 where all
    are joined; what it finds elsewhere depends on the paths it takes."""
    if not g.n:
        return None
    if g.directed:
        out, into = near_of(g, "out"), near_of(g, "in")
        if not all(out) or not all(into):
            return compared([0], v)

        def strong(without=None):
            left = [w for w in range(g.n) if w != without]
            return all(len(reached([y - {without} for y in near], left[0])) == len(left) for near in (out, into))
        if g.n * len(g.edges) > WORK // 10 or not strong():
            return None
        if all(len(x) == g.n - 1 for x in out):
            return compared([g.n - 1], v)
        return compared([1], v) if g.n == 2 or not all(strong(x) for x in range(g.n)) else None
    near = near_of(g)
    whole = reached(near, 0)
    if len(whole) < g.n or g.n == 1:
        return compared([0], v)
    if g.n * len(g.edges) > WORK:
        return None
    if g.n > 2:
        for x in range(g.n):
            rest = [y - {x} for y in near]
            if len(reached(rest, int(x == 0))) < g.n - 1:
                return compared([1], v)
    return compared([1], v) if g.n == 2 else None


def modularity(ends, total, lab):
    """sum over the groups of (ties within / m) - (degrees / 2 m)^2, from [(a, b, w)]."""
    within, degree = Counter(), Counter()
    for a, b, w in ends:
        degree[lab[a]] += w
        degree[lab[b]] += w
        if lab[a] == lab[b]:
            within[lab[a]] += w
    return sum((Fraction(within[c], total) - Fraction(degree[c], 2 * total) ** 2 for c in degree), Fraction(0))


STATES = 4000                   # partitions looked at where every choice among equally good mergers is followed


def whole(g, weighted):
    """[(a, b, w)] with the weights times their common denominator, None where one lies below 0."""
    ws = [written(w) if weighted else Fraction(1) for *_e, w in g.edges]
    scale = math.lcm(1, *(w.denominator for w in ws))
    return [(a, b, int(w * scale)) for (a, b, _w), w in zip(g.edges, ws)] if all(w >= 0 for w in ws) else None


class Merges:
    """The groups of Clauset, Newman and Moore (2004): `gain` of each pair of groups that a tie joins, in whole numbers
    ((2 m)^2 / 2 times that of the modularity). A group is named by its least member. A merger gives its groups and its modularity at
    once; the strengths `k` and the ties `tie`, which are the size of the network, are worked out when they are first asked for, from the
    level before. So the many mergers that are equally good (15,576 in a complete network of 177 nodes) cost a list of names each and no
    copy of the network until one is taken up."""

    def __init__(self, g, ends):
        self.two_m = 2 * sum(w for *_e, w in ends)
        self.k, self.tie = [0] * g.n, [Counter() for _ in range(g.n)]
        for a, b, w in ends:
            self.k[a] += w
            self.k[b] += w
            if a != b:
                self.tie[a][b] += w
                self.tie[b][a] += w
        self.lab = tuple(range(g.n))
        inside = sum(w for a, b, w in ends if a == b)
        self.q = Fraction(2 * inside, self.two_m) - Fraction(sum(k * k for k in self.k), self.two_m ** 2)

    def best(self):
        """(the most a merger gains, the pairs that gain it)."""
        most, pairs = None, []
        for x, near in enumerate(self.tie):
            for y, w in near.items():
                if x < y:
                    d = self.two_m * w - self.k[x] * self.k[y]
                    if most is None or d > most:
                        most, pairs = d, []
                    if d == most:
                        pairs.append((x, y))
        return most, sorted(pairs)

    def __getattr__(self, name):
        """`k` and `tie` of a level that a merger gave, the first time one is asked for."""
        if name not in ("k", "tie") or "from_" not in self.__dict__:
            raise AttributeError(name)
        old, x, y = self.__dict__.pop("from_")
        k, tie = list(old.k), list(old.tie)
        k[x] += k[y]
        k[y] = 0
        joined = tie[x] + tie[y] if all(tie[x].values()) and all(tie[y].values()) else Counter({z: tie[x][z] + tie[y][z] for z in {*tie[x], *tie[y]}})
        joined.pop(x, None)
        joined.pop(y, None)
        tie[x], tie[y] = joined, Counter()
        for z in joined:
            tie[z] = Counter({v: w for v, w in tie[z].items() if v != y})
            tie[z][x] = joined[z]
        self.k, self.tie = k, tie
        return self.__dict__[name]

    def merged(self, x, y, d):
        new = object.__new__(Merges)
        new.two_m, new.from_ = self.two_m, (self, x, y)
        new.lab = tuple(x if v == y else v for v in self.lab)
        new.q = self.q + Fraction(2 * d, self.two_m ** 2)
        return new


def greedy_ends(g, weighted, every):
    """{(modularity, groups)} of the best level along the merges, the first level of several equally good. The pair of
    the least names is taken among equally good ones, or (`every`) each of them in turn."""
    ends = whole(g, weighted)
    if ends is None or not any(w for *_e, w in ends) or g.n * len(ends) > WORK // 2:
        raise TooLarge
    start = Merges(g, ends)
    seen, todo, found = {start.lab}, [(start, (start.q, start.lab))], set()
    while todo:
        now, top = todo.pop()
        most, pairs = now.best()
        if not pairs:
            found.add(top)
        for x, y in pairs if every else pairs[:1]:
            new = now.merged(x, y, most)
            best = max(top, (new.q, new.lab), key=lambda t: t[0])
            if (new.lab, best) not in seen:
                seen.add((new.lab, best))
                todo.append((new, best))
        if len(seen) > STATES and every:
            raise TooLarge
    return found


def same_groups(v, lab):
    return len(v) == len(lab) and all(x == x for x in v) and len(set(v)) == len(set(lab)) == len(set(zip(v, lab)))


def greedy(weighted=False, groups=False):
    """The best level of the merges: of the run that takes the least names, or of any run where all can be followed."""
    def rule(g, v, _rel=0.0, _abs=0.0):
        if not any(w for *_e, w in g.edges) and not groups:
            return compared([NAN], v) if not g.edges else None

        def one_of(found):
            return any(same_groups(v, lab) if groups else not compared([float(q)], v, 1e-12, 1e-14) for q, lab in found)
        try:
            if one_of(greedy_ends(g, weighted, False)):
                return ""
            return "" if one_of(greedy_ends(g, weighted, True)) else "no run of the best mergers ends there"
        except TooLarge:
            return None
    return rule


def walk_sums(g, steps, weighted=False, loops=1):
    """Of each node i of Walktrap's network the numbers a_ij = P^(2t)_ij / d_j as whole numbers {j: c a_ij} with one common c,
    and the neighbours of each node. The squared distance of two nodes, the sum over k of (P^t_ik - P^t_jk)^2 / d_k, is a_ii
    + a_jj - 2 a_ij (the walk is reversible), and that of two groups follows from the sums of a over their pairs. Each node
    steps to itself with the mean weight of its ties (1 where it has none), on top of a loop. `loops`: 2 where a loop
    counts as two ties of its node, in its strength and in that mean."""
    n, ends = g.n, whole(g, weighted)
    if ends is None or n > 500:
        raise TooLarge
    near, count = [Counter() for _ in range(n)], [0] * n
    for a, b, w in ends:
        near[a][b] += w * (loops if a == b else 1)
        if a != b:
            near[b][a] += w
        if a != b or loops == 2:
            count[a] += 1
            count[b] += 1
    unit = math.lcm(1, *(c for c in count if c))
    step = [{j: w * unit for j, w in x.items()} for x in near]
    for v in range(n):
        mean = sum(w for j, w in near[v].items() if j != v or loops == 2) * unit // count[v] if count[v] else unit
        step[v][v] = step[v].get(v, 0) + mean
    d = [sum(x.values()) for x in step]
    if not all(d):
        raise TooLarge
    # P^(2t) D^-1 in whole numbers: every step times the common multiple of the degrees
    common = math.lcm(1, *d)
    if common.bit_length() > 600:
        raise TooLarge
    rows = []
    for i in range(n):
        x = {i: 1}
        for _ in range(2 * steps):
            y: dict = defaultdict(int)
            for j, p in x.items():
                q = p * (common // d[j])
                for k, w in step[j].items():
                    y[k] += q * w
            x = y
        rows.append(Counter({j: p * (common // d[j]) for j, p in x.items()}))
    return rows, [{j for j in step[v] if j != v} for v in range(n)]


def merge_cost(x, y, aa, bb, ab):
    """The rise of the summed squared distances, by a common factor, when groups of x and y nodes join."""
    return Fraction(y * y * aa + x * x * bb - 2 * x * y * ab, x * y * (x + y))


@functools.lru_cache(maxsize=16)
def walktrap_levels(n, edges, steps, weighted):
    """The groups of Pons and Latapy (2006) after each merger, from walk_sums. Of equally good mergers that of the least names
    is taken, new groups named after all older ones. The levels of the last networks are kept: the same are asked for several times."""
    rows, near = walk_sums(Graph(n, False, edges, True), steps, weighted)
    sums = dict(enumerate(rows))
    size = dict.fromkeys(range(n), 1)
    joined = dict(enumerate(near))

    def cost(a, b):
        return merge_cost(size[a], size[b], sums[a][a], sums[b][b], sums[a][b])
    costs = {(a, b): cost(a, b) for a in joined for b in joined[a] if a < b}
    lab = list(range(n))
    levels = [tuple(lab)]
    while costs:
        a, b = min(costs, key=lambda p: (costs[p], p))
        new = n + len(levels) - 1
        total = sums[a] + sums[b]
        total[new] = sums[a][a] + sums[b][b] + 2 * sums[a][b]
        for x in sums:
            if x not in (a, b):
                sums[x][new] = total[x]
        sums[new], size[new] = total, size[a] + size[b]
        joined[new] = (joined[a] | joined[b]) - {a, b}
        costs = {p: c for p, c in costs.items() if a not in p and b not in p}
        for x in joined[new]:
            joined[x] = joined[x] - {a, b} | {new}
            costs[x, new] = cost(x, new)
        for x in (a, b):
            del sums[x], joined[x]
        lab = [new if x in (a, b) else x for x in lab]
        levels.append(tuple(lab))
    return levels


def walktrap(steps, output, weighted=False):
    """The first best level of walktrap_levels, its modularity, or the level of two groups."""
    def value(g):
        n, ends = g.n, whole(g, weighted)
        if ends is None or n > 500:
            raise TooLarge
        if not g.edges and output == "modularity":
            return [NAN]
        levels = walktrap_levels(n, tuple(g.edges), steps, weighted)
        if output == "cut":
            two = next((x for x in levels if len(set(x)) == 2), None)
            return [NAN] * n if two is None else list(two)
        total = sum(w for *_e, w in ends)
        if not total:
            return [NAN] if output == "modularity" else None
        qs = [modularity(ends, total, x) for x in levels]
        return [float(max(qs))] if output == "modularity" else list(levels[qs.index(max(qs))])

    def rule(g, v, _rel=0.0, _abs=0.0):
        try:
            due = value(g)
        except TooLarge:
            return None
        if due is None or output == "modularity" or due and due[0] != due[0]:
            return None if due is None else compared(due, v, 1e-12, 1e-14)
        return "" if same_groups(v, due) else "the merges end in other groups"
    return rule


def shifted_distances(g):
    """The least lengths from the first node, each third length less 3 / 2, by as many rounds of all arcs as there are
    nodes: one that still changes in the last goes round a cycle below 0, and nothing has a value."""
    if g.n * len(g.edges) > WORK:
        raise TooLarge
    arcs = []
    for i, (a, b, w) in enumerate(g.edges):
        w = written(w) - (Fraction(3, 2) if i % 3 == 0 else 0)
        arcs += [(a, b, w)] if g.directed else [(a, b, w), (b, a, w)]
    d = {0: Fraction(0)}
    for _round in range(g.n):
        new = dict(d)
        for a, b, w in arcs:
            if a in d and (b not in new or d[a] + w < new[b]):
                new[b] = d[a] + w
        if new == d:
            return [float(d[v]) if v in d else math.inf for v in range(g.n)]
        d = new
    return None


# ------------------------------------------------------------------ paths from and to chosen nodes

def even(n):
    return range(0, n, 2)


def thirds(n):
    return set(range(0, n, 3))


def subset_betweenness(edges=False, sampled=False, lengths="weights", normalized=True):
    """The shares of the shortest paths from the even nodes to every third one (parallel edges one way), nothing
    halved; or from 7 nodes drawn with the seed 3 to all, n / 7 times, over (n - 1)(n - 2) or, not normalized, over 2 in an
    undirected network. An edge has the share of its pair in equal parts with those parallel to it that are as short."""
    def value(g):
        p, n = Paths(g, lengths, distinct=False), g.n
        if sampled:
            if normalized and n < 3:
                return [NAN] * n
            k, d = min(7, n), (n - 1) * (n - 2) if normalized else 1 if g.directed else 2
            got = [p.passing(s)[0] for s in random.Random(3).sample(range(n), k)]
            return [math.fsum(x[v] for x in got) * n / k / d for v in range(n)]
        got = [p.passing(s, thirds(n)) for s in even(n)]
        if not edges:
            return [math.fsum(x[v] for x, _e in got) for v in range(n)]
        same = defaultdict(list)
        for i, (a, b, w) in enumerate(g.edges):
            if a != b:
                same[(a, b) if g.directed else (min(a, b), max(a, b))].append((written(w) if lengths else 1, i))
        out = [0.0] * len(g.edges)
        for es in same.values():
            least = [i for w, i in es if w == min(es)[0]]
            for i in least:
                out[i] = math.fsum(x[j] for _n, x in got for j in least) / len(least)
        return out
    return value


def arc_betweenness(normalized=False, lengths=None):
    def value(g):
        if normalized and g.n < 2:
            return [NAN] * len(g.edges)
        p = Paths(g, lengths)
        got = [p.passing(s)[1] for s in range(g.n)]
        d = (g.n * (g.n - 1)) if normalized else 1 if g.directed else 2
        return [math.fsum(x[e] for x in got) / d for e in range(len(g.edges))]
    return value


def loads(g, cutoff=math.inf):
    """({arc: what passes over it}, [what passes through each node]) when each node sends a unit to each other it
    reaches in at most `cutoff` steps, split evenly at every node among those next on a shortest path (Goh, Kahng and
    Kim 2001)."""
    if g.n * (len(g.edges) + g.n) > WORK:
        raise TooLarge
    out, into = near_of(g, "out"), near_of(g, "in")
    arcs, nodes = defaultdict(list), [[] for _ in range(g.n)]
    for t in range(g.n):
        d = {v: x for v, x in reached(into, t).items() if x <= cutoff}
        have = defaultdict(lambda: Fraction(1))
        for v in sorted(d, key=d.get, reverse=True)[:-1]:
            on = [w for w in out[v] if d.get(w) == d[v] - 1]
            for w in on:
                have[w] += have[v] / len(on)
                arcs[v, w].append(float(have[v] / len(on)))
            nodes[v].append(float(have[v] - 1))
    return {a: math.fsum(x) for a, x in arcs.items()}, [math.fsum(x) for x in nodes]


def edge_load(cutoff=math.inf):
    def value(g):
        arcs, _nodes = loads(g, cutoff)
        rows = [(arcs.get((a, b), 0.0), arcs.get((b, a), 0.0)) for a, b, _w in g.edges]
        return [x for r in rows for x in (r if g.directed else (sum(r),) * 2)]
    return value


def node_load(normalized):
    def value(g):
        if normalized and g.n < 3:
            return [NAN] * g.n
        return [x / ((g.n - 1) * (g.n - 2) if normalized else 1) for x in loads(g)[1]]
    return value


def eccentric(which, lengths=None):
    """The nodes whose farthest other node is nearest (min) or farthest (max), none where one is out of reach."""
    def value(g):
        p = Paths(g, lengths)
        far = []
        for s in range(g.n):
            d = p.distances(s)
            if len(d) < g.n:
                return []
            far.append(max(d.values()))
        return [v for v in range(g.n) if far[v] == which(far)]
    return value


def lengths_of(g, kind):
    """The distances from each node, exact, and what they are to be divided by."""
    ws = [written(w) for *_e, w in g.edges]
    if kind == "strength":
        ws = [1 / w for w in ws if w]
    return Paths(g, kind), math.lcm(1, *(w.denominator for w in ws)) if kind else 1


def mean_distance(kind=None):
    def value(g):
        p, scale = lengths_of(g, kind)
        d = [x for s in range(g.n) for t, x in p.distances(s).items() if t != s]
        return [float(Fraction(sum(d), len(d) * scale)) if d else NAN]
    return value


def wiener_of(g, kind):
    """The distances added up, inf where a node does not reach another; of a network without nodes there is none."""
    p, scale = lengths_of(g, kind)
    d = [p.distances(s) for s in range(g.n)]
    if any(len(x) < g.n for x in d):
        return math.inf
    return Fraction(sum(sum(x.values()) for x in d), scale * (1 if g.directed else 2))


def wiener(kind=None):
    return lambda g: [float(wiener_of(g, kind)) if g.n else NAN]


def without(g, v):
    """The network without node v."""
    at = {x: i for i, x in enumerate(x for x in range(g.n) if x != v)}
    return Graph(g.n - 1, g.directed, [(at[a], at[b], w) for a, b, w in g.edges if v not in (a, b)], g.weighted)


def vitality(kind=None):
    """The sum of the distances less that without the node; none for a single node, without which there is no network."""
    def value(g):
        if g.n * g.n * (len(g.edges) + 1) > WORK:
            raise TooLarge
        if g.n == 1:
            return [NAN]
        all_ = wiener_of(g, kind)
        out = []
        for v in range(g.n):
            less = wiener_of(without(g, v), kind)
            out.append(NAN if less == math.inf == all_ else float(all_ - less))
        return out
    return value


def reach_over_distance(g):
    """The number of nodes that reach a node over the sum of their steps."""
    near = near_of(g, "in")
    if g.n * (len(g.edges) + 1) > 2 * WORK:
        raise TooLarge
    out = []
    for v in range(g.n):
        d = reached(near, v)
        out.append(ratio(len(d) - 1, sum(d.values())))
    return out


def last_steps(g):
    """For each node its predecessors: the tails u of the arcs that end a shortest path from the first node, one that does
    not pass the node before. A pair is written v (n + 1) + u, u = n where v has none."""
    p = Paths(g, "weights", distinct=False)
    if not g.n:
        return None
    before: list = [set() for _ in range(g.n)]
    if p.zero:
        for t, ps in p.each(0)[1].items():
            before[t] = {path[-2] for path, _es in ps}
    else:
        for t, us in p.counts(0)[3].items():
            before[t] = {u for u, _e in us}
    return [v * (g.n + 1) + u for v, us in enumerate(before) for u in sorted(us) or [g.n]]


def bridging(g):
    """Hwang and others (2006): betweenness times the share 1 / k has in the sum of 1 / k over the neighbours."""
    near = near_of(g)
    b = betweenness()(g)
    return [x / len(near[v]) / math.fsum(1 / len(near[u]) for u in near[v]) if near[v] else NAN for v, x in enumerate(b)]


def raw_group(normalized):
    def value(g):
        k = min(3, max(1, g.n - 2))
        pairs = (g.n - k) * (g.n - k - 1)
        if normalized and pairs <= 0:
            return [NAN]
        return [float(of_group(Paths(g), set(range(k))) / (pairs if normalized else 1 if g.directed else 2))]
    return value


def upper_bounds(g):
    """The share of the pairs of a component, beyond the n - 1 of a tree, that have a least upper bound: a node that
    reaches both and that every other such node reaches."""
    if g.n ** 3 > WORK * 10:
        raise TooLarge
    out = near_of(g, "out")
    reach = [set(reached(out, v)) for v in range(g.n)]
    none = most = 0
    for c in components(g):
        most += (len(c) - 1) * (len(c) - 2) // 2
        for i, j in itertools.combinations(c, 2):
            above = [k for k in c if i in reach[k] and j in reach[k]]
            none += not any(all(u in reach[k] for k in above) for u in above)
    return [1 - ratio(none, most)]


def disjoint_paths(near, s, t):
    """Menger: the most paths from s to t with no node between in common, a tie from s to t being one."""
    direct = t in near[s]
    out = {(v, 1): {(w, 0) for w in near[v] if (v, w) != (s, t)} for v in range(len(near))}
    out |= {(v, 0): {(v, 1)} for v in range(len(near))}
    found = 0
    while True:
        came, todo = {(s, 1): None}, [(s, 1)]
        while todo and (t, 0) not in came:
            x = todo.pop()
            for y in out[x]:
                if y not in came:
                    came[y] = x
                    todo.append(y)
        if (t, 0) not in came:
            return found + direct
        y = (t, 0)
        while came[y]:
            x = came[y]
            out[x].discard(y)
            out[y].add(x)
            y = x
        found += 1


def average_connectivity(g):
    if g.n > 40:
        raise TooLarge
    near = near_of(g, "out")
    pairs = [(s, t) for s in range(g.n) for t in range(g.n) if s != t and (g.directed or s < t)]
    return [ratio(sum(disjoint_paths(near, s, t) for s, t in pairs), len(pairs))]


def least_cut(g):
    """The fewest nodes that part two others (Menger), n - 1 where all are joined; 1: they do. Of one node more than there
    are in a least cut one lies outside it, so the pairs of the first nodes will do."""
    if g.n < 2:
        raise TooLarge
    out, into = near_of(g, "out"), near_of(g, "in")
    least = min(map(len, out + into))
    if (least + 1) * g.n * (len(g.edges) + g.n) * max(1, least) > WORK:
        raise TooLarge
    v = 0
    while v <= min(least, g.n - 1):
        for u in range(g.n):
            for s, t in ((v, u), (u, v)) if g.directed else ((v, u),):
                if u != v and t not in out[s]:
                    least = min(least, disjoint_paths(out, s, t))
        v += 1
    return [least, 1]


def autocorrelation(kind, mode):
    """Over the ordered pairs at a distance of 0 to 3 steps, of y = 7 v mod 11 less its mean: the mean product, over
    the variance for Moran's I; Geary's C from the squared differences, over the variance with n - 1."""
    def value(g):
        n = g.n
        if not n:
            return None
        near = near_of(g, mode)
        y = [7 * v % 11 for v in range(n)]
        z = [Fraction(n * x - sum(y), n) for x in y]
        square = sum(x * x for x in z)
        got: list = [[] for _ in range(4)]
        for v in range(n):
            for u, d in reached(near, v).items():
                if d < 4:
                    got[d].append((u, v))
        out = []
        for pairs in got:
            if not pairs or kind != "covariance" and not square:
                out.append(NAN)
            elif kind == "geary":
                out.append(float(sum((y[u] - y[v]) ** 2 for u, v in pairs) * (n - 1) / (2 * len(pairs) * square)))
            else:
                x = sum(z[u] * z[v] for u, v in pairs) / len(pairs)
                out.append(float(x if kind == "covariance" else x * n / square))
        return out
    return value


# ------------------------------------------------------------------ sums over ties

def degrees_of(g, kind, weighted=False):
    """Ends of ties at each node, a loop both of its own; "out", "in" or "in+out" in a directed network."""
    d = [Fraction(0)] * g.n
    for a, b, w in g.edges:
        w = written(w) if weighted else 1
        if kind != "in" or not g.directed:
            d[a] += w
        if kind != "out" or not g.directed:
            d[b] += w
    return d


def neighbour_sums(g, source, target, weighted):
    """For each node the sum over its ties of the weight times the degree at the other end, and the sum of the
    weights."""
    t = degrees_of(g, target)
    up = [Fraction(0)] * g.n
    for a, b, w in g.edges:
        w = written(w) if weighted else 1
        if source != "in" or not g.directed:
            up[a] += w * t[b]
        if source != "out" or not g.directed:
            up[b] += w * t[a]
    return up, degrees_of(g, source, weighted)


def neighbour_degree(source="out", target="out", weighted=False, subset=False):
    def value(g):
        up, down = neighbour_sums(g, source, target, weighted)
        return [float(x / y) if y else NAN for x, y in list(zip(up, down))[::2 if subset else 1]]
    return value


def degree_connectivity(source="in+out", target="in+out", weighted=False, subset=False):
    """Barrat and others (2004): the mean of the above over the nodes of a degree."""
    def value(g):
        up, down = neighbour_sums(g, source, target, weighted)
        by: dict = defaultdict(list)
        for v, k in enumerate(degrees_of(g, source)):
            if not subset or v % 2 == 0:
                by[k].append(up[v] / down[v] if down[v] else None)
        return [x for k in sorted(by) for x in (float(k), NAN if None in by[k] else float(sum(by[k]) / len(by[k])))]
    return value


def cuts(only_mixing=False, overlap=False, weighted=False):
    """The even nodes S and the rest T, or T the nodes with v mod 3 = 1: the ties between them, the ends of ties in each,
    and the ratios of these."""
    def value(g):
        s = set(even(g.n))
        t = {v for v in range(g.n) if v % 3 == 1} if overlap else set(range(g.n)) - s
        ws = [(a, b, written(w) if weighted else Fraction(1)) for a, b, w in g.edges]
        cut = sum((w for a, b, w in ws if (a in s and b in t) or (a in t and b in s)), Fraction(0))

        def over(x, y):
            return float(x / y) if y else NAN if not x else math.inf
        mixing = over(cut, 2 * sum(w for *_e, w in ws))
        if only_mixing:
            return [mixing]
        d = degrees_of(g, "out", weighted)
        vs, vt = sum(d[v] for v in s), sum(d[v] for v in t)
        near = {b for a, b, _w in ws if a in s} | ({a for a, b, _w in ws if b in s} if not g.directed else set())
        return [float(cut), float(vs), float(vt), over(cut * (vs + vt), vs * vt), over(cut, min(vs, vt)),
                over(cut, min(len(s), len(t))), mixing, over(len(near), len(s)), over(len(near - s), len(s))]
    return value


def diversity(weighted):
    """Eagle, Macy and Claxton (2010): the entropy of a node's shares of its strength over the log of its number of
    ties."""
    def value(g):
        ties: list = [[] for _ in range(g.n)]
        for a, b, w in g.edges:
            if w < 0 and weighted:
                return None
            for v in (a, b) if a != b else ():
                ties[v].append(w if weighted else 1.0)
        out = []
        for x in ties:
            s = math.fsum(x)
            out.append(math.fsum(-w / s * math.log(w / s) for w in x if w) / math.log(len(x)) if len(x) > 1 and s else NAN)
        return out
    return value


def nominal(subset):
    """Newman (2003), equation 2, for v mod 3 over the arcs (an undirected tie both ways, a loop once), or those that
    leave an even node."""
    def value(g):
        e = Counter()
        for a, b, _w in g.edges:
            for x, y in {(a, b)} if g.directed else {(a, b), (b, a)}:
                e[x % 3, y % 3] += not subset or x % 2 == 0
        m = sum(e.values())
        chance = sum(sum(e[i, j] for j in range(3)) * sum(e[j, i] for j in range(3)) for i in range(3))
        return [float(Fraction(m * sum(e[i, i] for i in range(3)) - chance, m * m - chance)) if m * m != chance else NAN]
    return value


def degrees_at_the_ends(kind="all", weighted=False):
    """Pearson's correlation, in exact numbers, of the out-degree of the tail and the in-degree of the head over the arcs: an
    undirected tie both ways, a loop as one arc that adds 2 to its node. `kind` even: the arcs that leave an even node."""
    def value(g):
        if weighted and any(w != w or abs(w) == math.inf for *_e, w in g.edges):
            raise TooLarge
        gone, come, arcs = [Fraction(0)] * g.n, [Fraction(0)] * g.n, []
        for a, b, w in g.edges:
            w = written(w) if weighted else 1
            for x, y in ((a, b),) if g.directed else ((a, b), (b, a)):
                gone[x] += w
                come[y] += w
            arcs += [(a, b)] if g.directed or a == b else [(a, b), (b, a)]
        ends = [(gone[a], come[b]) for a, b in arcs if kind == "all" or a % 2 == 0]
        if not ends:
            return [NAN]
        mx, my = (sum(x[i] for x in ends) / len(ends) for i in (0, 1))
        xx, yy = sum((x - mx) ** 2 for x, _y in ends), sum((y - my) ** 2 for _x, y in ends)
        return [float(sum((x - mx) * (y - my) for x, y in ends)) / math.sqrt(xx * yy) if xx * yy else NAN]
    return value


def group_shares(g):
    out = []
    for c in range(min(3, g.n)):
        size = len(range(c, g.n, 3))
        ends = [(a % 3, b % 3) for a, b, _w in g.edges if a != b and c in (a % 3, b % 3)]
        inside = 2 * sum(a == b for a, b in ends)
        outside = sum(a != b for a, b in ends)
        out += [size, inside, outside, ratio(inside, inside + outside), ratio(size - 1, g.n - 1)]
    return out


def symmetrized(which):
    def value(g):
        w: dict = defaultdict(Fraction)
        for a, b, x in g.edges:
            if a != b:
                w[a, b] += written(x) if g.weighted else 1
                if not g.directed:
                    w[b, a] += written(x) if g.weighted else 1
        rows = ((a, b, which(w.get((a, b), 0), w.get((b, a), 0))) for a, b in sorted({(min(p), max(p)) for p in w}))
        return [float(x) for r in rows if r[2] for x in r]
    return value


def citation_index(weighted):
    """Funk and Owen-Smith (2017), the papers of the three years after 7 v mod 11, their weights 1 + 3 v mod 5."""
    def value(g):
        cites, cited = near_of(g, "out"), near_of(g, "in")
        year = [7 * v % 11 for v in range(g.n)]
        out = []
        for v in range(g.n):
            later = {u for x in {v} | cites[v] for u in cited[x] if 0 < year[u] - year[v] <= 3}
            sums = [(-1 if cites[u] & cites[v] else 1) / (1 + 3 * u % 5 if weighted else 1) for u in later if v in cites[u]]
            out.append(ratio(math.fsum(sums), len(later)))
        return out
    return value


def square_clustering(g):
    """Zhang and others (2008): over the pairs of a node's neighbours, their other common neighbours q over q and the
    ties a that would make more."""
    near = near_of(g)
    if sum(len(x) ** 2 for x in near) > WORK:
        raise TooLarge
    out = []
    for v in range(g.n):
        up = down = 0
        for u, w in itertools.combinations(near[v], 2):
            q = len(near[u] & near[w]) - 1
            up += q
            down += len(near[u]) + len(near[w]) - 2 * (1 + q + (u in near[w])) + q
        out.append(ratio(up, down))
    return out


def squares_closed(g):
    """Robins and Alexander (2004): four times the 4-cycles over the paths of three ties, both counted from the
    degrees and the common neighbours of pairs."""
    near = near_of(g)
    if g.n ** 2 * max(1, max(map(len, near), default=0)) > 5 * WORK:
        raise TooLarge
    common = [len(near[u] & near[v]) for u, v in itertools.combinations(range(g.n), 2)]
    squares = sum(math.comb(c, 2) for c in common)              # each from both of its diagonals
    paths = sum((len(near[u]) - 1) * (len(near[v]) - 1) - len(near[u] & near[v]) for u in range(g.n) for v in near[u] if u < v)
    return [ratio(2 * squares, paths)]


def successor_transitivity(g):
    out = near_of(g, "out")
    return [ratio(sum(len(out[v] & out[w]) for v in range(g.n) for w in out[v]), sum(len(x) * (len(x) - 1) for x in out))]


def latapy(size):
    """Latapy, Magnien and Del Vecchio (2008): the mean share of common neighbours over the nodes two steps away."""
    def value(g):
        if any(a == b for a, b, _w in g.edges):
            return None
        near = near_of(g)
        out = []
        for v in range(g.n):
            two = {w for u in near[v] for w in near[u]} - {v}
            out.append(ratio(math.fsum(len(near[v] & near[w]) / size(near[v], near[w]) for w in two), len(two)))
        return out
    return value


def jaccard(non_edges):
    def value(g):
        near: list = [set() for _ in range(g.n)]
        for a, b, _w in g.edges:
            near[a].add(b)
            near[b].add(a)
        return [x for u, v in itertools.combinations(range(g.n), 2) if not (non_edges and v in near[u])
                for x in (u, v, ratio(len(near[u] & near[v] - {u, v}), len(near[u] | near[v])))]
    return value


def triangle_share(g):
    near = near_of(g)
    return [ratio(sum(h in near[j] for j, h in itertools.combinations(x, 2)), math.comb(len(x), 2)) for x in near]


def effective(weighted=False, share=False):
    """The effective size, the formula in our words (no source of it was opened, scripts/citations.py): over the contacts j of a
    node, 1 less the sum over its other contacts q of p_iq m_jq, m the tie of j and q over the strongest of j; `share`: over the
    number of contacts."""
    def value(g):
        z: list = [Counter() for _ in range(g.n)]
        for a, b, w in g.edges:
            if weighted and w < 0:
                return None
            if a != b:
                for x, y in ((a, b), (b, a)):
                    z[x][y] += w if weighted else 1.0
        z = [{j: w for j, w in x.items() if w} for x in z]
        if sum(len(x) ** 2 for x in z) > WORK:
            raise TooLarge
        most = [max(x.values(), default=0) for x in z]
        out = []
        for x in z:
            s = math.fsum(x.values())
            lost = math.fsum(x[q] / s * z[j][q] / most[j] for j in x for q in x if q in z[j])
            out.append((len(x) - lost) / (len(x) if share else 1) if x else NAN)
        return out
    return value


# ------------------------------------------------------------------ streams of events

def recency(g):
    """The events of the catalogue's stream (tie e gives 1 + (7e + 3) mod 3 of them, loops none, put in order by a hash, two to
    a time): for each event 1 / (1 + the time since the last earlier event of a dyad) of its own dyad, and that added up over all
    dyads, and its square."""
    events = sorted((((131 * e + 71 * j + 17) * 2654435761) % 2 ** 32, e, j, *((b, a) if (5 * e + 3 * j) % 4 == 3 else (a, b)))
                    for e, (a, b, _w) in enumerate(g.edges) if a != b for j in range(1 + (7 * e + 3) % 3))
    if len(events) // 2 * len({x[3:] for x in events}) > 4 * WORK:
        raise TooLarge
    out, last, waiting = [], {}, []
    for k, (*_order, s, r) in enumerate(events):
        t = k // 2 + 1
        if k % 2 == 0:
            last.update(waiting)
            waiting = []
            now = {d: 1 / (1 + t - u) for d, u in last.items()}
            sums = [math.fsum(now.values()), math.fsum(x * x for x in now.values())]
        out += [now.get((s, r), 0.0), *sums]
        waiting.append(((s, r), t))
    return out


# ------------------------------------------------------------------ statistics of networks of ties, and their changes

def ranges(near):
    """The range of 7 v mod 11 over the neighbours of each node, added up."""
    return sum(max(7 * u % 11 for u in x) - min(7 * u % 11 for u in x) for x in near if x)


def triad_statistics(g):
    """The triads of the types 120D, 030T, 120U and 300, those of 111D, 201, 111U, 021C and 030C, and the ranges above."""
    got = dict(zip(TRIADS, triads(g)))
    return [sum(got[x] for x in ("120D", "030T", "120U", "300")), sum(got[x] for x in ("111D", "201", "111U", "021C", "030C")),
            ranges(near_of(g))]


def degree_statistics(g):
    """The correlation of the degrees at the two ends of a tie, the mean of their product over the ties by 2, and the
    pairs of ties at a node that no third closes."""
    near = near_of(g)
    ends = [(len(near[u]), len(near[v])) for u in range(g.n) for v in near[u]]
    open_ = sum(v not in near[u] for x in near for u, v in itertools.combinations(x, 2))
    if not ends:
        return [NAN, NAN, 0]
    m = len(ends)
    mean = Fraction(sum(x for x, _y in ends), m)
    square = sum((x - mean) ** 2 for x, _y in ends)
    return [float(sum((x - mean) * (y - mean) for x, y in ends) / square) if square else NAN,
            float(Fraction(sum(x * y for x, y in ends), 2 * m)), open_]


def of_change(statistics):
    """The sum over the pairs of nodes of the statistics with a tie there less those without it."""
    def value(g):
        if g.n > 12:
            raise TooLarge
        ties = {(a, b) if g.directed else (min(a, b), max(a, b)) for a, b, _w in g.edges if a != b}
        got = []
        for p in (itertools.permutations if g.directed else itertools.combinations)(range(g.n), 2):
            more, less = (statistics(Graph(g.n, g.directed, [(*e, 1.0) for e in es])) for es in (ties | {p}, ties - {p}))
            got.append([x - y for x, y in zip(more, less)])
        return [math.fsum(x) if all(y == y for y in x) else NAN for x in zip(*got)] or None
    return value


# ------------------------------------------------------------------ backbones

def at_ends(g, test):
    """min over the ends of a tie of test(w, the weights there): of an arc, those that leave its source and enter its
    target. No value for a loop, which counts nowhere, nor where the test has none (None) at both ends."""
    if any(w < 0 for *_e, w in g.edges):
        return None
    ends: dict = defaultdict(list)
    for a, b, w in g.edges:
        if a != b:
            ends["out", a].append(written(w))
            ends["in" if g.directed else "out", b].append(written(w))
    def of(a, b, w):
        got = (test(written(w), ends["out", a]), test(written(w), ends["in" if g.directed else "out", b]))
        return min((x for x in got if x is not None), default=NAN)
    return [NAN if a == b else of(a, b, w) for a, b, w in g.edges]


def heavy_share(w, there):
    s = sum(there)
    return Fraction(1) if len(there) == 1 else (1 - w / s) ** (len(there) - 1) if s else None


def disparity_by(done):
    def value(g):
        got = at_ends(g, heavy_share)
        return None if got is None else [done(x) for x in got]
    return value


def lans(g):
    """Foti, Hughes and Rockmore (2011): the share of the node's ties that are heavier."""
    got = at_ends(g, lambda w, there: Fraction(sum(x > w for x in there), len(there)))
    return None if got is None else [float(x) for x in got]


def likelihood(g):
    """Dianati (2016): P(X >= w) of a binomial X of T draws, T the sum of the weights, each at s_u s_v / (2 T^2), of
    an arc at s_u^out s_v^in / T^2. Beyond the mean T p each term is less than the one before: they are added until one is below 1e-20 of the sum.
    The logarithm of T! costs a term about T log T of its last places: no answer above T = 70,000 (2e-10) on a network of many ties."""
    ws = [(a, b, written(w)) for a, b, w in g.edges]
    if any(w < 0 or w.denominator != 1 for *_e, w in ws):
        return None
    ws = [(a, b, int(w)) for a, b, w in ws]
    out, into = Counter(), Counter()
    for a, b, w in ws:
        if a != b:
            out[a] += w
            into[b] += w
    total = sum(out.values())
    if total * len(ws) > WORK and total > 70_000:
        raise TooLarge
    if not total:
        return None
    left = WORK
    if not g.directed:
        out = into = out + into

    def tail(w, p):
        if p >= 1:
            return 1.0
        if w <= 0:
            return 1.0
        if not p:
            return 0.0
        x, y = math.log(p), math.log1p(-float(p))

        def term(k):
            nonlocal left
            left -= 1
            if left < 0:
                raise TooLarge
            return math.exp(math.lgamma(total + 1) - math.lgamma(k + 1) - math.lgamma(total - k + 1) + k * x + (total - k) * y)
        if w <= total * p:
            return 1 - math.fsum(map(term, range(w)))
        terms, whole = [], 0.0
        for k in range(w, total + 1):
            terms.append(term(k))
            whole += terms[-1]
            if terms[-1] < 1e-20 * whole:
                break
        return math.fsum(terms)
    return [NAN if a == b else tail(w, Fraction(out[a] * into[b], (1 if g.directed else 2) * total * total)) for a, b, w in ws]


# ------------------------------------------------------------------ groups given by a rule

def by_thirds(n):
    return [3 * v // n for v in range(n)]


def given_modularity(g):
    """Newman (2004) for the groups floor(3 v / n)."""
    lab = by_thirds(g.n)
    if not g.directed:
        ends = [(a, b, written(w) if g.weighted else Fraction(1)) for a, b, w in g.edges]
        total = sum((w for *_e, w in ends), Fraction(0))
        return [float(modularity(ends, total, lab)) if total else NAN]
    out, into = degrees_of(g, "out", g.weighted), degrees_of(g, "in", g.weighted)
    total = sum(out)
    if not total:
        return [NAN]
    q = sum((written(w) if g.weighted else Fraction(1) for a, b, w in g.edges if lab[a] == lab[b]), Fraction(0)) / total
    return [float(q - sum(sum(out[v] for v in range(g.n) if lab[v] == c) * sum(into[v] for v in range(g.n) if lab[v] == c)
                          for c in set(lab)) / total ** 2)]


def overlapping_modularity(g):
    """Shen and others (2009) for floor(3 v / n) and the first three nodes as a fourth group."""
    near, n = near_of(g), g.n
    ends = sum(map(len, near))
    if not ends:
        return [NAN]
    lab = by_thirds(n)
    member = [1 + (v < 3) for v in range(n)]
    q = Fraction(0)
    for c in [[v for v in range(n) if lab[v] == k] for k in set(lab)] + [list(range(min(3, n)))]:
        for u in c:
            for v in c:
                q += (Fraction(v in near[u]) - Fraction(len(near[u]) * len(near[v]), ends)) / (member[u] * member[v])
    return [float(q / ends)]


def barber(g):
    """Barber (2007) for floor(3 v / n), the first mode as the network states it or the even nodes."""
    near, n = near_of(g), g.n
    first = {v for v in range(n) if (g.types[v] == 0 if g.types is not None else v % 2 == 0)}
    m = sum(len(near[v]) for v in first)
    if not m:
        return [NAN]
    lab = by_thirds(n)
    q = Fraction(sum(lab[u] == lab[v] for u in range(n) for v in near[u]), 2 * m)
    for u in first:
        q -= Fraction(len(near[u]) * sum(len(near[v]) for v in range(n) if v not in first and lab[v] == lab[u]), m * m)
    return [float(q)]


def adjusted_information(g):
    """Vinh, Epps and Bailey (2010) between floor(3 v / n) and 7 v mod 4, the expected information over the
    hypergeometric distribution of each cell, over the mean entropy."""
    n = g.n
    if not n:
        return None
    x, y = by_thirds(n), [7 * v % 4 for v in range(n)]
    a, b, both = Counter(x), Counter(y), Counter(zip(x, y))
    if len(a) == len(b) == 1 or len(a) == len(b) == n:
        return [NAN]

    def part(k, i, j):
        return k / n * math.log(n * k / (a[i] * b[j])) if k else 0.0
    entropy = [math.fsum(-k / n * math.log(k / n) for k in c.values()) for c in (a, b)]
    got = math.fsum(part(k, i, j) for (i, j), k in both.items())
    due = math.fsum(part(k, i, j) * float(Fraction(math.comb(b[j], k) * math.comb(n - b[j], a[i] - k), math.comb(n, a[i])))
                    for i in a for j in b for k in range(max(1, a[i] + b[j] - n), min(a[i], b[j]) + 1))
    return [(got - due) / (sum(entropy) / 2 - due)]


def map_equation(weighted):
    """Rosvall, Axelsson and Bergstrom (2009) for floor(3 v / n): L = q H(Q) + sum over the groups of p H(P), the
    visit rates of an undirected network its strengths, of a directed one those of a walk that jumps anywhere with
    0.15, or where no arc leaves."""
    def value(g):
        n = g.n
        ws = [(a, b, w if weighted else 1.0) for a, b, w in g.edges]
        if any(w < 0 for *_e, w in ws) or n * (len(ws) + n) > WORK:
            raise TooLarge
        if not n:
            return None
        lab = by_thirds(n)
        out = [math.fsum(w for a, b, w in ws if v in ((a, b) if not g.directed else (a,))) for v in range(n)]
        if not g.directed:
            out = [math.fsum(w * ((a == v) + (b == v)) for a, b, w in ws if v in (a, b)) for v in range(n)]
            total = math.fsum(out)
            if not total:
                return [NAN]
            p = [x / total for x in out]
            leave = [math.fsum(w for a, b, w in ws if lab[a] != lab[b] and c in (lab[a], lab[b])) / total for c in range(3)]
        else:
            p = [1 / n] * n
            for _ in range(260):
                jump = math.fsum(x * (0.15 if out[v] else 1.0) for v, x in enumerate(p)) / n
                new = [[jump] for _ in range(n)]
                for a, b, w in ws:
                    if w:
                        new[b].append(0.85 * p[a] * w / out[a])
                p = [math.fsum(x) for x in new]
            size = Counter(lab)
            leave = [math.fsum([*(p[v] * (0.15 if out[v] else 1.0) * (1 - size[c] / n) for v in range(n) if lab[v] == c),
                                *(0.85 * p[a] * w / out[a] for a, b, w in ws if w and lab[a] == c != lab[b])]) for c in range(3)]
        inside = [leave[c] + math.fsum(p[v] for v in range(n) if lab[v] == c) for c in range(3)]

        def h(xs, s):
            return -math.fsum(x / s * math.log2(x / s) for x in xs if x) if s else 0.0
        q = math.fsum(leave)
        return [q * h(leave, q) + math.fsum(inside[c] * h([leave[c], *(p[v] for v in range(n) if lab[v] == c)], inside[c])
                                            for c in range(3))]
    return value


# ------------------------------------------------------------------ colourings

def lowest_free(near, colour, v):
    used = {colour.get(w) for w in near[v]}
    return next(c for c in itertools.count() if c not in used)


def colour_largest_first(g):
    near, colour, ends = near_of(g), {}, degrees_of(g, "in+out")
    for v in sorted(range(g.n), key=lambda v: (-ends[v], v)):
        colour[v] = lowest_free(near, colour, v)
    return [colour[v] for v in range(g.n)]


def colour_saturated_first(g):
    near, colour = near_of(g), {}
    if g.n ** 2 * max(1, max(map(len, near), default=0)) > 5 * WORK:
        raise TooLarge
    while len(colour) < g.n:
        v = max((v for v in range(g.n) if v not in colour),
                key=lambda v: (len({colour[w] for w in near[v] if w in colour}), sum(w not in colour for w in near[v]), -v))
        colour[v] = lowest_free(near, colour, v)
    return [colour[v] for v in range(g.n)]


# ------------------------------------------------------------------ linear systems

def signed_centrality(by_rule, into):
    """Everett and Borgatti (2014): x = 1 + (P - 2 N) x / (2 n - 2)."""
    def value(g):
        import numpy as np
        n = g.n
        if n < 2 or n > 600:
            return None
        ties: dict = defaultdict(Fraction)
        for a, b, w in g.edges:
            if a != b:
                for x, y in ((a, b),) if g.directed else ((a, b), (b, a)):
                    ties[x, y] += (-1 if (a + b) % 3 == 0 else 1) if by_rule else written(w)
        m = np.eye(n)
        for (x, y), s in ties.items():
            m[(y, x) if into else (x, y)] -= (1 if s > 0 else -2 if s < 0 else 0) / (2 * n - 2)
        if np.linalg.cond(m) > 1e4:
            return None
        return list(np.linalg.solve(m, np.ones(n)))
    return value


def spread(consistent):
    """The class of each node from the seeds, every fourth node with the class v / 4 mod 3. Zhou and others (2004):
    the sum of the powers of 0.9 D^-1/2 W D^-1/2 times the seeds; Zhu, Ghahramani and Lafferty (2003): the scores that
    at each other node are the mean over its ties. -1 where the two best are equal or none is above 0."""
    def value(g):
        import numpy as np
        n = g.n
        if n > 400 or not n:
            raise TooLarge
        if consistent and any(w < 0 for *_e, w in g.edges):
            return None
        a = np.zeros((n, n))
        for x, y, w in g.edges:
            if x != y:
                a[x, y] += w if consistent else 1
                a[y, x] += w if consistent else 1
        y = np.zeros((n, 3))
        seeds = list(range(0, n, 4))
        for v in seeds:
            y[v, v // 4 % 3] = 1
        d = a.sum(axis=1)
        if consistent:
            r = np.divide(1, np.sqrt(d), out=np.zeros(n), where=d > 0)
            step = 0.9 * r[:, None] * a * r[None, :]
            f = y
            for _ in range(420):
                f = y + step @ f
        else:
            near = near_of(g)
            f = y
            free = sorted({v for s in seeds for v in reached(near, s)} - set(seeds))
            if free:
                lap = np.diag(d) - a
                f = y.copy()
                f[free] = np.linalg.solve(lap[np.ix_(free, free)], a[np.ix_(free, seeds)] @ y[seeds])
        out = []
        for row in f:
            best = sorted(row)[::-1]
            # the powers add up numbers of 0 or more, so a small score of a weakly tied node has its digits
            gap = (best[0] - best[1]) / best[0] if best[0] > (0 if consistent else 1e-12) else 0.0
            if 1e-11 < gap < 1e-7 or not consistent and 1e-15 < best[0] < 1e-9:
                return None                     # too close to tell
            out.append(int(np.argmax(row)) if gap else -1) if gap > 1e-9 else out.append(-1)
        return out
    return value


def modularity_matrix(weighted, half=False):
    """A - k k' / 2 m, k the row sums of A, or A - k_out k_in' / m; no value without a tie."""
    def value(g):
        n = g.n
        if n > 300:
            raise TooLarge
        a: dict = defaultdict(Fraction)
        for x, y, w in g.edges:
            w = written(w) if weighted else Fraction(1)
            a[x, y] += w
            if not g.directed and x != y:
                a[y, x] += w
        out, into = [Fraction(0)] * n, [Fraction(0)] * n
        for (x, y), w in a.items():
            out[x] += w
            into[y] += w
        m = sum(out)
        return [float(a.get((x, y), 0) - out[x] * into[y] / m) if m else NAN for x in range(n) for y in range(n)]
    return value


def laplacian_loss(weighted, share=True):
    """Laplacian centrality (Qi et al. 2012): what the network loses of its energy, the sum of the squared strengths and twice
    that of the squared ties, when a node is taken out, as a share of it; the energy of what is left is added up anew for each
    node, in whole numbers. Parallel ties are one, their weights added; self-loops are left out."""
    def energy(tie, out):
        strength = Counter()
        for (a, b), w in tie:
            if a != out and b != out:
                strength[a] += w
                strength[b] += w
        return sum(x * x for x in strength.values()) + 2 * sum(w * w for (a, b), w in tie if a != out and b != out)

    def value(g):
        ends, tie = None if g.directed else whole(g, weighted), Counter()
        for a, b, w in ends or ():
            if a != b:
                tie[min(a, b), max(a, b)] += w
        if ends is None or 5 * g.n * len(tie) > WORK or not share and weighted:
            return None
        tie = list(tie.items())
        full = energy(tie, None)
        lost = [full - energy(tie, v) for v in range(g.n)]
        return [ratio(x, full) for x in lost] if share else lost
    return held(value)


def stationary(loops):
    """PageRank at 0.85: the fixed point of the walk that jumps anywhere with 0.15, or where no tie leaves."""
    def rule(g, v, rel=0.0, abs_=0.0):
        n = g.n
        if len(v) != n or not n or n * 300 > WORK or any(w < 0 for *_e, w in g.edges):
            return None
        out = [0.0] * n
        arcs = []
        for a, b, w in g.edges:
            w = w if loops[0] else 1.0
            for x, y in ((a, b),) if g.directed or a == b and loops[1] == 1 else ((a, b), (b, a)):
                arcs.append((x, y, w))
                out[x] += w
        p = [1 / n] * n
        for _ in range(240):
            jump = math.fsum(x * (0.15 if out[u] else 1.0) for u, x in enumerate(p)) / n
            new = [jump] * n
            for x, y, w in arcs:
                if w:
                    new[y] += 0.85 * p[x] * w / out[x]
            p = new
        return compared(p, v, max(1e-9, rel), max(1e-11, abs_))
    return rule


def hub_scores(hubs):
    """The scores h of A A' h = t h (A' A for the authorities) for the largest t: none below 0, their sum 1, the
    residual rounding. Left alone where that t is repeated, and without a tie."""
    def rule(g, v, rel=0.0, abs_=0.0):
        import numpy as np
        n = g.n
        if not g.edges:
            return compared([NAN] * n, v)
        if n > 300 or len(v) != n or any(x != x for x in v):
            return None
        a = np.zeros((n, n))
        for x, y, _w in g.edges:
            a[x, y] += 1
            if not g.directed and x != y:
                a[y, x] += 1
        m = a @ a.T if hubs else a.T @ a
        t = np.linalg.eigvalsh(m)
        if n > 1 and t[-1] - t[-2] < 1e-6 * t[-1]:
            return None
        x = np.array(v)
        if x.min() < -1e-9 or abs(x.sum() - 1) > max(1e-9, n * abs_) or \
                np.linalg.norm(m @ x - t[-1] * x) > max(1e-8, 10 * rel) * t[-1] * np.linalg.norm(x):
            return "not the scores of the largest singular value, of sum 1"
        return ""
    return rule


def basis(g):
    """The number of independent cycles, and 1: each list is a cycle and they are independent."""
    return [len(g.edges) - g.n + len(components(g)), 1]


def least_basis(weighted):
    """The weights of a least cycle basis, sorted: the cycles through each tie and a shortest path tree (Horton 1987),
    taken from the lightest on while independent modulo 2."""
    def value(g):
        if g.n * len(g.edges) > 100_000 or weighted and any(w < 0 for *_e, w in g.edges):
            raise TooLarge
        if g.directed:
            return None
        ws = [written(w) if weighted else Fraction(1) for *_e, w in g.edges]
        due = basis(g)[0]
        cycles = {(ws[i], 1 << i) for i, (a, b, _w) in enumerate(g.edges) if a == b}
        at: dict = defaultdict(list)
        for i, (a, b, _w) in enumerate(g.edges):
            if a != b:
                at[a].append((b, i))
                at[b].append((a, i))
        for s in range(g.n):
            path, todo = {}, [(Fraction(0), 0, s, 0)]
            while todo:
                d, _k, v, es = heapq.heappop(todo)
                if v not in path:
                    path[v] = d, es
                    for w, i in at[v]:
                        if w not in path:
                            heapq.heappush(todo, (d + ws[i], len(cycles) + i, w, es | 1 << i))
            for i, (a, b, _w) in enumerate(g.edges):
                if a != b and a in path and not (path[a][1] | path[b][1]) >> i & 1:
                    ring = path[a][1] ^ path[b][1] ^ (1 << i)
                    cycles.add((sum((ws[j] for j in range(len(ws)) if ring >> j & 1), Fraction(0)), ring))
        rows, out = {}, []
        for w, ring in sorted(cycles):
            while ring and ring.bit_length() in rows:
                ring ^= rows[ring.bit_length()]
            if ring:
                rows[ring.bit_length()] = ring
                out.append(w)
        return sorted(map(float, out)) if len(out) == due else None
    return value


# ------------------------------------------------------------------ 0 / 0

def only(when, due):
    """The value on the networks where the formula is 0 / 0 or empty."""
    return held(lambda g: due(g) if when(g) else None)


def no_nodes(g):
    return not g.n


def no_ties(g):
    return not g.edges


def swapped(g):
    """What a swap that keeps the graph connected owes: the degrees kept, connected, as many edges as the simple graph with its loops
    has; no value on fewer than four nodes or a graph in parts, where the procedure refuses."""
    if g.n < 4 or len(components(g)) > 1:
        return [NAN]
    return [1, 1, len({(min(a, b), max(a, b)) for a, b, _w in g.edges})]


# ------------------------------------------------------------------ answers that are held to what they must be

def proved(check, params=None, none=None, na=False):
    """An answer that is a thing found, not a number worked out: the object check of its entry (runner/objects.py) finds
    it right. That it is the only right one, where the definition says so, is not asked. `none`: the networks on which there is
    nothing to find, where NA alone is due. `na`: the check itself takes NA for an answer and says NA where it is right."""
    def rule(g, v, _rel=0.0, _abs=0.0):
        if none and none(g):
            return no_value(g, [x for ln in v for x in objects.group(ln)])
        how, got = guarded.call(objects.evaluate, {"check": check}, g, params or {}, v,
                                known=(objects.NotDecided, objects.TooLarge, objects.ObjectError))
        if how == "ObjectError":
            return f"{check}: {got}"
        if how in ("NotDecided", "TooLarge", guarded.STOPPED):
            return None
        if how != guarded.OK:
            raise RuntimeError(f"the check {check} failed: {got}")
        bad = [i for i, x in enumerate(y for ln in got for y in objects.group(ln)) if x != 1.0 and not (na and cells.is_na(x))]
        return f"test {bad[0] + 1} of {check} fails" if bad else ""
    rule.of_rows = True
    return rule


def no_value(g, v, _rel=0.0, _abs=0.0):
    """The entry says that no value is defined on any network."""
    return "" if v and all(x != x for x in v) else "no value is due"


def dispersion(normalized=True, alpha=1, b=0, c=0):
    """Backstrom and Kleinberg (2014): the pairs of common neighbours of u and v that have no tie and no common neighbour among
    those of u but v, for both directions of each tie. No value on a directed network or with a self-loop."""
    def value(g):
        if g.directed or any(x == y for x, y, _w in g.edges):
            return None
        near = near_of(g)
        out = []
        for u in range(g.n):
            for v in sorted(near[u]):
                both = near[u] & near[v]
                far = sum(t not in near[s] and near[s] & near[t] & near[u] <= {v} for s, t in itertools.combinations(both, 2))
                out.append(float(far) if not normalized else (far + b) ** alpha / (len(both) + c) if len(both) + c else 0.0)
        return out
    return value


def onnela(directed=False, mean=False):
    """Onnela et al. (2005): the cube roots of the products of the weights of a node's triangles, each over the largest weight
    between two nodes, over the number of its pairs of neighbours; Fagiolo (2007) for arcs, whose weights add up in parallel."""
    def value(g):
        w: dict = defaultdict(Fraction)
        for a, b, x in g.edges:
            if a != b:
                w[a, b] += written(x)
                if not directed:
                    w[b, a] += written(x)
        if g.n > 400 or any(x < 0 for x in w.values()):
            return None
        most, near = max(w.values(), default=0), near_of(g)
        root = {k: float(x / most) ** (1 / 3) if most else 0.0 for k, x in w.items()}
        out = []
        for i in range(g.n):
            ends = sum((i, j) in w for j in near[i]) + sum((j, i) in w for j in near[i])
            back = sum((i, j) in w and (j, i) in w for j in near[i])
            both = {j: root.get((i, j), 0.0) + root.get((j, i), 0.0) for j in near[i]}
            got = math.fsum(both[j] * both[k] * (root.get((j, k), 0.0) + root.get((k, j), 0.0))
                            for j, k in itertools.combinations(sorted(near[i]), 2))
            pairs = ends * (ends - 1) - 2 * back if directed else 4 * back * (back - 1)
            out.append(got / pairs if pairs else 0.0)
        return [ratio(math.fsum(out), g.n)] if mean else out
    return value


def katz(g):
    """x = a A' x + 1 with a half of 1 over the largest eigenvalue, solved whole; length 1."""
    import numpy as np
    if any(w < 0 for *_e, w in g.edges) or not 0 < g.n <= MOST:
        return None
    a = np.zeros((g.n, g.n))
    for s, t, w in g.edges:
        a[t, s] += w
        if not g.directed and s != t:
            a[s, t] += w
    top = max(abs(np.linalg.eigvals(a)))
    if top <= 1e-6 * abs(a).max() or not a.any():
        return None
    x = np.linalg.solve(np.eye(g.n) - a / (2 * top), np.ones(g.n))
    return list(x / np.linalg.norm(x))


def kemeny(weighted=False):
    """Kemeny and Snell: the sum of 1 / (1 - x) over the eigenvalues x of the walk but the first, 1; no value on a network in
    parts. `weighted`: the walk takes a tie in proportion to its weight, all above 0; None where the rounding of an eigenvalue, n of its last
    places, can move the sum by 1e-9 of it."""
    def value(g):
        import numpy as np
        if g.n > MOST or not g.n or weighted and any(w <= 0 for *_e, w in g.edges):
            return None
        if len(components(g)) > 1:
            return [NAN]
        a = np.zeros((g.n, g.n))
        for s, t, w in g.edges:
            a[s, t] += w if weighted else 1
            if s != t:                  # a loop is one way out
                a[t, s] += w if weighted else 1
        d = a.sum(axis=1)
        if not d.all():
            return None
        x = np.linalg.eigvalsh(a / np.sqrt(np.outer(d, d)))[:-1]
        if weighted and (x.max(initial=-1) >= 1 or g.n * 2.0 ** -52 * (1 / (1 - x) ** 2).sum() > 1e-9 * (1 / (1 - x)).sum()):
            return None
        return [math.fsum(1 / (1 - x))]
    return value


def bonacich(share, rescale=False):
    """Bonacich (1987): x = W 1 + b W W 1 + b^2 W W W 1 + ..., W the weights along the arcs without the loops and b `share` of 1 over the largest
    eigenvalue of W (`share` itself where that is 0), the squares adding up to n or, `rescale`, the numbers to 1. The walks are added up one length after
    another, no system is solved: for a negative b those of odd and of even length apart, so that each sum has terms above 0 alone. The eigenvalue lies
    between proven bounds (runner/perron.py); None where the two give other digits, or where the two sums cancel."""
    def value(g):
        import numpy as np
        from runner import perron
        from runner.in_words import _parts
        if not 0 < g.n <= MOST or any(not 0 <= w < math.inf for *_e, w in g.edges):
            return None
        a = np.zeros((g.n, g.n))
        for s, t, w in g.edges:
            if s != t:
                a[s, t] += w
                if not g.directed:
                    a[t, s] += w
        if not a.any():
            return [NAN] * g.n
        low = high = 0.0
        for p in _parts(a):
            if len(p) > 1:
                least, most = perron.enclosure(a[np.ix_(p, p)])[:2]
                low, high = max(low, least), max(high, most)

        def scores(root):
            m = a * (abs(share) / root if root else abs(share))
            sums, term = [np.zeros(g.n), np.zeros(g.n)], a.sum(axis=1)
            for k in range(50 * (g.n + 20)):
                before = sums[k % 2].copy()
                sums[k % 2] += term
                if k > 1 and (sums[k % 2] == before).all() and (term <= 1e-17 * (sums[0] + sums[1])).all():
                    break
                term = m @ term
            else:
                return None
            x = sums[0] + math.copysign(1, share) * sums[1]
            if (g.n + 50) * 2.0 ** -52 * (sums[0] + sums[1]).max() > 1e-10 * np.abs(x).max():
                return None
            whole = x.sum() if rescale else math.sqrt(float(x @ x) / g.n)
            return x / whole if whole and abs(whole) > 1e-3 * np.abs(x).max() else None
        x, y = scores(low), scores(high)
        if x is None or y is None or np.abs(x - y).max() > 1e-10 * np.abs(x).max():
            return None
        return list((x + y) / 2)
    return value


def rings(g):
    """The steps to every node by bits: {node: [the nodes at 0 steps, at 1, ...]}, each a whole number."""
    if g.n * (len(g.edges) + g.n) > 4 * WORK:
        raise TooLarge
    near = [sum(1 << w for w in x) for x in near_of(g, "out")]
    for v in range(g.n):
        seen, now, out = 1 << v, 1 << v, []
        while now:
            out.append(now)
            new = 0
            while now:
                low = now & -now
                new |= near[low.bit_length() - 1]
                now ^= low
            now = new & ~seen
            seen |= now
        yield v, out


def diameter(g):
    """The most steps to a node that is reached."""
    return [float(max((len(r) - 1 for _v, r in rings(g)), default=NAN))]


def girth(g):
    """The fewest ties of a cycle: a self-loop 1, a parallel pair 2, else for each tie what it takes to go back without it;
    -2 where there is none."""
    if any(a == b for a, b, _w in g.edges):
        return [1.0]
    ties = Counter((a, b) if g.directed else (min(a, b), max(a, b)) for a, b, _w in g.edges)
    if not g.directed and any(k > 1 for k in ties.values()):
        return [2.0]
    if len(ties) * (len(ties) + g.n) > 2 * WORK:
        raise TooLarge
    near, best = near_of(g, "out"), math.inf
    for a, b in ties:
        d, todo = {b: 0}, [b]
        for v in todo:
            if d[v] + 2 > best:
                break
            for w in near[v]:
                if w not in d and (g.directed or {v, w} != {a, b}):
                    d[w] = d[v] + 1
                    todo.append(w)
        if a in d:
            best = min(best, d[a] + 1)
    return [-2.0 if best == math.inf else float(best)]


def edge_disjoint(g):
    """Menger: the most paths from the first node to the last that share no tie, parallel ones each of its own."""
    if g.n < 2:
        return None
    left: Counter = Counter()
    near = near_of(g)
    for a, b, _w in g.edges:
        if a != b:
            left[a, b] += 1
            if not g.directed:
                left[b, a] += 1
    s, t, found = 0, g.n - 1, 0
    if min(len(near[s]), len(near[t])) * (len(g.edges) + g.n) > WORK:
        raise TooLarge
    while True:
        came, todo = {s: None}, [s]
        for v in todo:
            for w in near[v]:
                if left[v, w] > 0 and w not in came:
                    came[w] = v
                    todo.append(w)
        if t not in came:
            return [float(found)]
        v = t
        while came[v] is not None:
            left[came[v], v] -= 1
            left[v, came[v]] += 1
            v = came[v]
        found += 1


def intersection(g):
    """The numbers b_i and c_i of a distance-regular graph: a node i steps from another has b_i neighbours a step farther from
    it and c_i a step nearer, the same for every such pair; NA where they are not or the graph is in parts."""
    near = near_of(g)
    if g.n * g.n * max(map(len, near), default=0) > WORK:
        raise TooLarge
    if g.n < 1 or len(components(g)) > 1:
        return [NAN]
    seen: dict = {}
    for v in range(g.n):
        d = reached(near, v)
        for w, i in d.items():
            x = sum(d[u] == i + 1 for u in near[w]), sum(d[u] == i - 1 for u in near[w])
            if seen.setdefault(i, x) != x:
                return [NAN]
    far = max(seen)
    return [float(seen[i][0]) for i in range(far)] + [float(seen[i][1]) for i in range(1, far + 1)]


def lightest_branching(g):
    """At most one arc into each node and no cycle: the most arcs, then the least weight. A root with an arc to every node,
    dearer than all the others together, makes it a spanning arborescence (Chu and Liu 1965; Edmonds 1967)."""
    ws = [written(w) for *_e, w in g.edges]
    dear = 2 * sum(map(abs, ws), Fraction(1)) + 1
    arcs = [(a, b, w) for (a, b, _w), w in zip(g.edges, ws) if a != b] + [(g.n, v, dear) for v in range(g.n)]
    if g.n * len(arcs) > WORK:
        raise TooLarge
    root, n, total = g.n, g.n + 1, Fraction(0)
    while True:
        least: dict = {}
        for a, b, w in arcs:
            if b != root and (b not in least or w < least[b][0]):
                least[b] = w, a
        total += sum(w for w, _a in least.values())
        name, mark, new = [-1] * n, [-1] * n, 0
        for v in range(n):
            x = v
            while x != root and mark[x] == -1:
                mark[x] = v
                x = least[x][1]
            if x != root and mark[x] == v and name[x] == -1:
                while name[x] == -1:
                    name[x] = new
                    x = least[x][1]
                new += 1
        if not new:
            roots = round(total // dear) if total >= 0 else 0
            for k in (roots, roots + 1):
                if abs(total - k * dear) < dear / 2:
                    return [float(total - k * dear)]
        for v in range(n):
            if name[v] == -1:
                name[v] = new
                new += 1
        arcs = [(name[a], name[b], w - (least[b][0] if b != root else 0)) for a, b, w in arcs if name[a] != name[b]]
        root, n = name[root], new


def walk_end(weighted=False):
    """Where a walk of four steps from the first node ends: each step along an arc in proportion to its weight, none where
    there is no arc."""
    def value(g):
        out: list[Counter] = [Counter() for _ in range(g.n)]
        for a, b, w in g.edges:
            w = written(w) if weighted else 1
            if w < 0:
                return None
            for x, y in {(a, b)} if g.directed else {(a, b), (b, a)}:      # a loop is one way out
                out[x][y] += w
        at = {0: Fraction(1)} if g.n else {}
        for _ in range(4):
            to: dict = defaultdict(Fraction)
            for v, p in at.items():
                total = sum(out[v].values())
                if not total:
                    to[v] += p
                for w, x in out[v].items() if total else ():
                    to[w] += p * x / total
            at = to
        return [float(at.get(v, 0)) for v in range(g.n)]
    return value


def personal_rank(g):
    """PageRank with damping 0.85 that starts again at the first node (2 of 3 times) or the last, solved whole; a node without an
    arc out starts again."""
    import numpy as np
    if not 0 < g.n <= 2 * MOST:
        raise TooLarge
    a, back = np.zeros((g.n, g.n)), np.zeros(g.n)
    back[0] += 2 / 3
    back[-1] += 1 / 3
    if g.n == 1:
        return [1.0]
    for s, t, _w in g.edges:
        a[t, s] += 1
        if not g.directed:
            a[s, t] += 1
    d = a.sum(axis=0)
    p = np.where(d > 0, a / np.where(d > 0, d, 1), back[:, None])
    return list(np.linalg.solve(np.eye(g.n) - 0.85 * p, 0.15 * back))


def triads_that_meet(g):
    """The census of the triples that hold any node, an even one, the first one."""
    return [x for s in (None, set(even(g.n)), {0} & set(range(g.n))) for x in triads(g, s)]


def clique_number(g):
    """The most nodes that are all joined, by the order of their numbers of neighbours."""
    near, top = near_of(g), 0
    steps = [0]

    def grow(size, may):
        nonlocal top
        steps[0] += 1
        if steps[0] > 200_000:
            raise TooLarge
        top = max(top, size)
        while may and size + len(may) > top:
            v = max(may, key=lambda x: len(near[x] & may))
            grow(size + 1, may & near[v])
            may = may - {v}
    grow(0, set(range(g.n)))
    return [float(top)]


def greedy_group(g, v, rel=0.0, _abs=0.0):
    """Three times a node whose joining gives the largest group betweenness with endpoints, any of them where several do; then the
    group's without endpoints over (n - 3)(n - 4)."""
    if g.n < 5:
        return compared([NAN] * len(v), v) or ("" if v else "no value is due")
    if len(v) != 4 or not all(x == int(x) and 0 <= x < g.n for x in v[1:] if x == x) or any(x != x for x in v):
        return "a value and three nodes are due"
    if 3 * g.n * g.n * (len(g.edges) + g.n) > WORK:
        return None
    try:
        p = Paths(g, distinct=False)
        group: list[int] = []
        for x in map(int, v[1:]):
            gain = {y: of_group(p, {*group, y}, True) for y in range(g.n) if y not in group}
            if gain.get(x) != max(gain.values()):
                return f"node {x} is not the best to join {group}"
            group.append(x)
        return compared([float(of_group(p, set(group)) / ((g.n - 3) * (g.n - 4)))], v[:1], max(rel, CLOSE))
    except TooLarge:
        return None


def best_pair(g, v, rel=0.0, _abs=0.0):
    """The largest group betweenness of two nodes over (n - 2)(n - 3), and two nodes that have it."""
    if g.n < 4:
        return compared([NAN] * len(v), v) or ("" if v else "no value is due")
    if len(v) != 3 or not all(x == x and x == int(x) and 0 <= x < g.n for x in v[1:]) or v[1] >= v[2]:
        return "a value and two nodes in order are due"
    try:
        top = best_group(2)(g)
        mine = of_group(Paths(g, distinct=False), {int(x) for x in v[1:]}) / ((g.n - 2) * (g.n - 3))
    except TooLarge:
        return None
    return compared([top[0], top[0]], [v[0], float(mine)], max(rel, CLOSE))


def swap_owes(arcs):
    """What a swap owes: the degrees kept, no new self-loop, as many ties; no value where there is none to make: a -> b -> c -> d
    to a -> c -> b -> d for arcs (d may be a: a triangle turned round), a - b and c - d to a - d and c - b for edges, of which one
    may be a loop: a - a and c - d to a - d and c - a."""
    def value(g):
        near, m = near_of(g, "out"), {(a, b) if g.directed else (min(a, b), max(a, b)) for a, b, _w in g.edges}
        if len(m) > 3000:
            raise TooLarge
        ties = [(a, b) for a, b in m if a != b]
        if arcs:
            can = any(d not in (b, c) and a != c and c not in near[a] and b not in near[c] and d not in near[b]
                      for a, b in ties for c in near[b] for d in near[c])
        else:
            ends = [*m, *((b, a) for a, b in ties)]
            can = any(a != d and c != b and d not in near[a] and b not in near[c] and {a, d} != {c, b}
                      for a, b in ends for c, d in ends)
        return [1.0] * (3 if arcs else 2) + [float(len(m))] if can else [NAN]
    return value


AGAIN = {
    "swap_connected": held(swapped),
    "constraint": held(burt_constraint(False), 1e-12),
    "constraint_weighted": held(burt_constraint(True), 1e-12),
    "betweenness_normalized": held(betweenness(normalized=True)),
    "bcapprox_all": held(betweenness()),
    "bcapprox_all_weighted": held(betweenness("weights")),
    "betweenness_weighted": held(betweenness("weights")),
    "betweenness_weighted_strength": held(betweenness("strength")),
    "cx_bc_all_distinct": held(betweenness()),
    "cx_bc_all_distinct_weighted": held(betweenness("weights")),
    "cx_percolation_weighted": held(percolation),
    "edge_betweenness_weighted": held(arc_betweenness(lengths="weights")),
    "group_betweenness_weighted": held(group_betweenness),
    "nxo_prominent_value": held(best_group(2)),
    "nxo_prominent_value_options": held(best_group(3, "weights", True, False)),
    "closeness": held(closeness),
    "harmonic_normalized": held(harmonic),
    "twomode_closeness_ignore": held(twomode_closeness),
    "density_simple": held(density),
    "twomode_density": held(twomode_density),
    "reciprocity_correlation": held(reciprocity_correlation),
    "assortativity_nominal_networkx": held(nominal(False)),
    "mixing_matrix_nodes": held(lambda g: [x for row in ties_by_group(g) for x in row]),
    "ei_index_node_homophily": held(node_ei),
    "triad_census": held(triads),
    "krackhardt_dimensions": held(krackhardt),
    "bb_disparity": held(disparity),
    "clustering_barrat": held(barrat),
    "information_centrality": held(information(), 1e-8),
    "cx_cbc": held(communicability_betweenness, 1e-7, 1e-9),
    "hierarchy_weighted": held(hierarchy),
    "eig_laplacian_smallest": laplacian_pairs(False),
    "eig_laplacian_smallest_lanczos": laplacian_pairs(False),
    "eig_laplacian_weighted": laplacian_pairs(True),
    "gm_fiedler_vector": fiedler_of_two,
    "gm_fiedler_vector_normalized": fiedler_of_two,
    "eigenvector_weighted": leading_vector(True, 2, True),
    "eigenvector_sna": leading_vector(False, 0, False, True),
    "ged": held(edit_distance("none")),
    "ged_labels": held(edit_distance("both")),
    "ged_node_labels": held(edit_distance("nodes")),
    "construct_hypercube": held(hypercube),
    "vf2pp_iso": held(turned),
    "vf2pp_iso_labels": only(lambda g: g.n == 0, lambda g: [1, 1]),
    "color_connected_sequential_bfs": held(colours_along(False)),
    "color_connected_sequential_dfs": held(colours_along(True)),
    "ap_node_connectivity_any": least_connectivity,
    "fast_greedy": greedy(),
    "fast_greedy_weighted": greedy(True),
    "fast_greedy_membership": greedy(groups=True),
    "walktrap": walktrap(4, "modularity"),
    "walktrap_steps2": walktrap(2, "modularity"),
    "walktrap_weighted": walktrap(4, "modularity", True),
    "walktrap_membership": walktrap(4, "groups"),
    "walktrap_cut2": walktrap(4, "cut"),
    "paths_goldberg_radzik_shift": held(shifted_distances),
    "dm_periphery_weighted": held(eccentric(max, "weights")),
    "compare_adjusted_rand": only(lambda g: g.n < 4, lambda g: [NAN]),
    "centralization_eigenvector": only(lambda g: g.n == 2 or no_ties(g), lambda g: [NAN]),
    "hits_authorities": only(no_ties, lambda g: [NAN] * g.n),
    "hits_hubs": only(no_ties, lambda g: [NAN] * g.n),
    "louvain_quality": only(no_ties, lambda g: [NAN]),
    "louvain_quality_weighted": only(no_ties, lambda g: [NAN]),
    "dm_center": held(eccentric(min)),
    "dm_periphery": held(eccentric(max)),
    "dm_center_weighted": held(eccentric(min, "weights")),
    "cx_edge_load": held(edge_load()),
    "cx_edge_load_cutoff": held(edge_load(2)),
    "cx_load": held(node_load(False)),
    "cx_load_normalized": held(node_load(True)),
    "cx_ebc_subset_nx_weighted": held(subset_betweenness(edges=True)),
    "cx_bc_subset_nx_weighted": held(subset_betweenness()),
    "cx_bc_sampled_weighted": held(subset_betweenness(sampled=True)),
    "cx_ebc_all_distinct": held(arc_betweenness()),
    "edge_betweenness_normalized": held(arc_betweenness(True)),
    "edge_betweenness_weighted_strength": held(arc_betweenness(lengths="strength")),
    "mean_distance_weighted_strength": held(mean_distance("strength")),
    "mean_distance_in": held(mean_distance()),
    "dm_wiener": held(wiener()),
    "dm_wiener_weighted": held(wiener("weights")),
    "dm_wiener_strength": held(wiener("strength")),
    "dm_closeness_vitality": held(vitality()),
    "dm_closeness_vitality_weighted": held(vitality("weights")),
    "clapprox_all": held(reach_over_distance),
    "bridging_centrality": held(bridging),
    "group_betweenness": held(raw_group(True)),
    "group_betweenness_raw": held(raw_group(False)),
    "krackhardt_lubness": held(upper_bounds),
    "conn_node_cut": held(least_cut),
    "conn_node_cut_networkx": held(least_cut),
    "conn_average_node": held(average_connectivity),
    "network_autocorrelation_moran": held(autocorrelation("moran", "out")),
    "network_autocorrelation_moran_in": held(autocorrelation("moran", "in")),
    "network_autocorrelation_geary": held(autocorrelation("geary", "out")),
    "network_autocorrelation_geary_total": held(autocorrelation("geary", "all")),
    "network_autocorrelation_covariance": held(autocorrelation("covariance", "out")),
    "avg_nbr_deg": held(neighbour_degree()),
    "avg_nbr_deg_weighted": held(neighbour_degree(weighted=True)),
    "avg_nbr_deg_subset": held(neighbour_degree(subset=True)),
    "avg_nbr_deg_in_in": held(neighbour_degree("in", "in")),
    "avg_nbr_deg_out_in": held(neighbour_degree("out", "in")),
    "avg_nbr_deg_total": held(neighbour_degree("in+out", "in+out")),
    "avg_deg_conn": held(degree_connectivity()),
    "avg_deg_conn_weighted": held(degree_connectivity(weighted=True)),
    "avg_deg_conn_subset": held(degree_connectivity(subset=True)),
    "avg_deg_conn_out_out": held(degree_connectivity("out", "out")),
    "avg_deg_conn_in_in": held(degree_connectivity("in", "in")),
    "mixing_expansion_weighted": held(cuts(only_mixing=True, weighted=True)),
    "cut_measures_overlap": held(cuts(overlap=True)),
    "gt_diversity": held(diversity(False)),
    "gt_diversity_weighted": held(diversity(True)),
    "assort_attribute": held(nominal(False)),
    "assort_attribute_subset": held(nominal(True)),
    "group_shares": held(group_shares),
    "symmetrize_max": held(symmetrized(max)),
    "symmetrize_min": held(symmetrized(min)),
    "nxs_cd_index_delta3_weighted": held(citation_index(True)),
    "square_clustering": held(square_clustering),
    "robins_alexander": held(squares_closed),
    "nxo_successor_transitivity": held(successor_transitivity),
    "latapy_clustering_dot": held(latapy(lambda a, b: len(a | b))),
    "latapy_clustering_min": held(latapy(lambda a, b: min(len(a), len(b)))),
    "latapy_clustering_max": held(latapy(lambda a, b: max(len(a), len(b)))),
    "lp_jaccard_all": held(jaccard(False)),
    "lp_jaccard_non_edges": held(jaccard(True)),
    "clustering": held(triangle_share),
    "effective_size": held(effective()),
    "effective_size_weighted": held(effective(True)),
    "efficiency": held(effective(share=True)),
    "bb_disparity_kept": held(disparity_by(lambda x: int(x == x and x < Fraction(1, 5)))),
    "bb_disparity_directed": held(disparity_by(float)),
    "bb_lans": held(lans),
    "bb_lans_directed": held(lans),
    "bb_mlf": held(likelihood, 1e-9),
    "bb_mlf_directed": held(likelihood, 1e-9),
    "nx_modularity_nx": held(given_modularity),
    "nx_overlapping_modularity": held(overlapping_modularity),
    "bipartite_modularity": held(barber),
    "compare_ami": held(adjusted_information, 1e-9),
    "map_equation": held(map_equation(False), 1e-9),
    "map_equation_weighted": held(map_equation(True), 1e-9),
    "color_largest_first": held(colour_largest_first),
    "color_saturation_largest_first": held(colour_saturated_first),
    "pn_centrality": held(signed_centrality(False, False)),
    "pn_centrality_signed": held(signed_centrality(True, False)),
    "pn_centrality_signed_in": held(signed_centrality(True, True)),
    "nxo_local_global_weighted": held(spread(True)),
    "nxo_harmonic_function": held(spread(False)),
    "gm_modularity": held(modularity_matrix(False)),
    "gmx_modularity": held(modularity_matrix(False)),
    "gm_modularity_weighted": held(modularity_matrix(True)),
    "gmx_modularity_weighted": held(modularity_matrix(True)),
    "eig_adjacency_smallest": laplacian_pairs(False, "adjacency", 2),
    "eig_adjacency_largest": laplacian_pairs(False, "adjacency", 3, True),
    "eig_adjacency_largest_lanczos": laplacian_pairs(False, "adjacency", 3, True),
    "eigenvector": leading_vector(False, 2, True),
    "pagerank": stationary((False, 2)),
    "pagerank_networkx": stationary((False, 1)),
    "pagerank_weighted": stationary((True, 2)),
    "hits_authorities_networkx": hub_scores(False),
    "hits_hubs_networkx": hub_scores(True),
    "cyc_basis_check": held(basis),
    "cyc_min_basis_check": held(basis),
    "cyc_min_basis_weights": held(least_basis(False), order=True),
    "cyc_min_basis_weights_weighted": held(least_basis(True), order=True),
    "nx_kernighan_lin_valid": held(lambda g: [1, 1, 1]),
    "information_centrality_weighted": held(information(True), 1e-8),
    "paths_predecessors_weighted": held(last_steps, order=True),
    "ergm_terms_stats_directed_contested": held(triad_statistics),
    "ergm_terms_change_sums_directed_contested": held(of_change(triad_statistics)),
    "ergm_terms_change_sums_undirected_contested": held(of_change(degree_statistics)),
    "modularity_weighted": only(lambda g: not sum(written(w) for *_e, w in g.edges), lambda g: [NAN]),
    "cx_cfc": only(lambda g: g.n == 1, lambda g: [NAN]),
    "cx_cfc_weighted": only(lambda g: g.n == 1, lambda g: [NAN]),
    "cx_cfb_approx": only(lambda g: g.n in (1, 2), lambda g: [NAN] * g.n),
    "dm_schultz": only(no_nodes, lambda g: [NAN]),
    "dm_schultz_weighted": only(no_nodes, lambda g: [NAN]),
    "dm_gutman": only(no_nodes, lambda g: [NAN]),
    "dm_gutman_weighted": only(no_nodes, lambda g: [NAN]),
    "dm_hyper_wiener": only(no_nodes, lambda g: [NAN]),
    "dm_global_efficiency_weighted": only(lambda g: g.n < 2, lambda g: [NAN]),
    "cx_laplacian": laplacian_loss(False),
    "cx_laplacian_raw": laplacian_loss(False, False),
    "cx_laplacian_weighted": laplacian_loss(True),
    "cx_second_order": held(second_order, 1e-9, 1e-6),
    "cx_communicability": held(communicability, 1e-9, 1e-9),
    "rem_recency_dyad_ties": held(recency),
    "cx_dispersion": held(dispersion()),
    "cx_dispersion_raw": held(dispersion(normalized=False)),
    "cx_dispersion_params": held(dispersion(alpha=2, b=1, c=0.5)),
    "cx_bc_subset_nx": held(subset_betweenness(lengths=None)),
    "cx_ebc_subset_nx": held(subset_betweenness(edges=True, lengths=None)),
    "cx_bc_sampled": held(subset_betweenness(sampled=True, lengths=None)),
    "cx_bc_sampled_raw": held(subset_betweenness(sampled=True, lengths=None, normalized=False)),
    "clustering_onnela": held(onnela()),
    "average_clustering_onnela": held(onnela(mean=True)),
    "nxo_directed_clustering_weighted": held(onnela(directed=True)),
    "katz_weighted": held(katz, 1e-9),
    "cx_kemeny": held(kemeny(), 1e-8),
    "cx_kemeny_weighted": held(kemeny(True), 1e-8),
    "bonacich_weighted": held(bonacich(0.5), 1e-9, 1e-9),
    "bonacich_weighted_negative": held(bonacich(-0.5), 1e-9, 1e-9),
    "bonacich_weighted_rescale": held(bonacich(0.5, True), 1e-9, 1e-9),
    "diameter": held(diameter),
    "cyc_girth": held(girth),
    "gb_edge_disjoint": held(edge_disjoint),
    "st_intersection": held(intersection),
    "st_triads": held(triads_that_meet),
    "tree_minimal_branching": held(lightest_branching),
    "rw_end": held(walk_end()),
    "rw_end_weighted": held(walk_end(True)),
    "walks_ppr_exact": held(personal_rank),
    "walks_ppr_push": held(personal_rank, 1e-9),
    "eigenvector_networkx": leading_vector(False, 1, True, unit=True),
    "ap_large_clique_size": held(clique_number),
    "nxo_prominent_greedy": greedy_group,
    "nxo_prominent_group_members": best_pair,
    "swap_directed": held(swap_owes(True)),
    "swap_double": held(swap_owes(False)),
    "ap_clique_removal": no_value,
    "ap_nx_anneal": no_value,
    "ap_nx_random": no_value,
    "ap_nx_ramsey": proved("nx_ramsey_valid"),
    "ap_tw_min_degree": proved("tree_decomposition_valid"),
    "nx_eppstein": proved("bipartite_matching_maximum"),
    "nx_hk_mates": proved("bipartite_matching_maximum"),
    "nx_greedy_modularity": proved("no_better_merge", {"resolution": 1.0}),
    "nx_greedy_modularity_res": proved("no_better_merge", {"resolution": 0.6}),
    "nx_naive_greedy_exact": proved("no_better_merge"),
    "nx_kernighan_lin": proved("bisection_no_worse"),
    "nx_label_propagation": proved("label_prop_fixed_point"),
    "nx_leiden_seeded": proved("no_better_merge_arcs"),
    "nx_louvain_seeded": proved("no_better_merge_arcs"),
    "nx_seeded_labels": proved("seeded_labels_fixed"),
    "pl_embedding": proved("planar_rotation", na=True),
    "pl_embedding_smallest": proved("planar_rotation", na=True),
    "st_asteroidal": proved("asteroidal_triple_valid"),
    "st_chordal_order": proved("chordal_cliques_valid"),
    "st_coloring": proved("st_coloring_valid"),
    "st_embedding": proved("planar_rotation", na=True),
    "st_hampath": proved("tournament_path_valid"),
    "st_junction": proved("junction_tree_valid"),
    "st_kfactor_edges": proved("k_factors_valid"),
    "st_mwm_pairs": proved("three_matchings_valid"),
    "st_tsp": proved("tour_walks_valid", none=lambda g: g.n < 2 or len(components(g)) > 1),
    "assort_degree": held(degrees_at_the_ends()),
    "assort_degree_subset": held(degrees_at_the_ends("even")),
    "assort_degree_weighted": held(degrees_at_the_ends(weighted=True)),
    "assortativity_degree_networkx": held(degrees_at_the_ends()),
    "assortativity_degree_weighted": held(degrees_at_the_ends(weighted=True)),
}
