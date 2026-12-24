"""The causes a known key can name: rules that say, from the graph and the two values, whether a
disagreement can come from the defect or convention the key describes.

A key of fuzz/known/*.toml may carry `cause = "<name>"` (or a list, all of which must hold). Its tags
(`when`) say which graphs may show the defect and its `within` how large the difference may be; neither
says that this graph shows it, so without a cause a key excuses every wrong value of that size on every
graph with the tag. A rule here answers for one graph and one pair of values:

    rule(c) -> bool     c.n, c.directed, c.edges [(u, v, w)]; c.t, c.o the rows (tuples) of the
                        blamed tool and of the other side (for a key of any side, the two sides in
                        name order); c.same(x, y) agreement within the pair's tolerance

Three kinds: a property of the graph that the defect needs (a tied eigenvalue, a tie of weight 0 that
alone joins two parts); the places where it can show (`rows`: every other row must agree); and the
defect's own arithmetic (the tool's value is the stated function of the other side's, or of the graph).
scripts/key_teeth.py plants wrong values on graphs that carry a key's tags without its cause and holds
that no key explains them.
"""
from __future__ import annotations

import math
from collections import defaultdict
from fractions import Fraction
from functools import cached_property, lru_cache

CAUSES: dict = {}


def cause(fn):
    CAUSES[fn.__name__] = fn
    return fn


class Case:
    """One graph and the two values of a pair on it."""

    def __init__(self, n, edges, directed, t, o, rel=0.0, abs_=0.0):
        self.n, self.directed = n, directed
        self.edges = [(int(u), int(v), float(w)) for u, v, w in edges]
        self._t = [x if isinstance(x, tuple) else (x,) for x in t]
        self._o = [x if isinstance(x, tuple) else (x,) for x in o]
        self.rel, self.abs = rel, abs_
        self.read, self.allowed = False, None       # what the rule looked at: the values, the rows it lets differ

    @property
    def t(self) -> list:
        self.read = True
        return self._t

    @property
    def o(self) -> list:
        self.read = True
        return self._o

    def same(self, x, y) -> bool:
        if not (math.isfinite(x) and math.isfinite(y)):
            return x == y or (x != x and y != y)
        return abs(x - y) <= self.abs + self.rel * max(abs(x), abs(y))

    def rows(self, allowed) -> bool:
        """Whether every row outside `allowed` agrees (and the two have the same rows)."""
        self.allowed = {i for i in allowed if 0 <= i < len(self._o)}
        return len(self._t) == len(self._o) and all(
            i in allowed or len(a) == len(b) and all(self.same(x, y) for x, y in zip(a, b))
            for i, (a, b) in enumerate(zip(self._t, self._o)))

    @cached_property
    def ties(self) -> list:
        """The edges that are no loops."""
        return [(u, v, w) for u, v, w in self.edges if u != v]

    @cached_property
    def zero(self) -> list:
        """The ties of weight 0."""
        return [(u, v) for u, v, w in self.ties if w == 0]

    def nbrs(self, edges, directed=None) -> list[set]:
        out: list[set] = [set() for _ in range(self.n)]
        for e in edges:
            out[e[0]].add(e[1])
            if not (self.directed if directed is None else directed):
                out[e[1]].add(e[0])
        return out

    def reach(self, edges, directed=None) -> list[set]:
        """For each node, the nodes it reaches (itself included)."""
        adj, out = self.nbrs(edges, directed), []
        for s in range(self.n):
            seen, stack = {s}, [s]
            while stack:
                for v in adj[stack.pop()]:
                    if v not in seen:
                        seen.add(v)
                        stack.append(v)
            out.append(seen)
        return out

    def flat(self, rows) -> list[float]:
        return [x for r in rows for x in r]


def absent(name: str, n, edges, directed, v, rel=0.0, abs_=0.0) -> bool | None:
    """Whether the graph lacks the cause, read where the two sides agree on the value `v`: a graph property that
    does not hold, or no row that may differ. None for a rule that judges the values themselves."""
    c = Case(n, edges, directed, v, v, rel, abs_)
    try:
        r = bool(CAUSES[name](c))
    except (IndexError, ValueError, OverflowError):
        return None
    if c.allowed is not None:
        return not c.allowed
    return None if c.read else not r


def holds(name: str, n, edges, directed, t, o, rel=0.0, abs_=0.0) -> bool:
    """Whether the cause `name` holds; a value of another shape than the rule reads is not the defect's."""
    try:
        return bool(CAUSES[name](Case(n, edges, directed, t, o, rel, abs_)))
    except (IndexError, ValueError, OverflowError):
        return False


# ------------------------------------------------------------ no ties, weights that cancel

@cause
def no_ties(c) -> bool:
    """No edge but loops."""
    return not c.ties


@cause
def total_weight_zero(c) -> bool:
    """The weights add to 0: a modularity is 0/0."""
    ws = [w for *_e, w in c.edges]
    return abs(math.fsum(ws)) <= 1e-12 * math.fsum(abs(w) for w in ws)


@cause
def best_division_missed(c) -> bool:
    """The 4-cycle whose ties weigh 8, 1, 2 and 5 in turn: a run of the Louvain method ends in its best division,
    of modularity 7/128, or in one group, of modularity 0. The tool's mean over 20 runs holds one of the second
    kind at least, the other side's 20 all found the first."""
    if sorted(w for *_e, w in c.edges) != [1, 2, 5, 8] or c.n != 4 or len(c.t) != 1 or len(c.o) != 1:
        return False
    ends = {w: {u, v} for u, v, w in c.edges}
    ring = all(len(ends[a] & ends[b]) == 1 for a, b in ((8, 1), (1, 2), (2, 5), (5, 8))) and not ends[8] & ends[2]
    runs = c.t[0][0] / (7 / 128) * 20
    return ring and abs(runs - round(runs)) <= 1e-9 and 0 <= round(runs) < 20 and abs(c.o[0][0] - 7 / 128) <= 1e-9


@cause
def small_blocks(c) -> bool:
    """Both partitions compared are trivial: every node alone in both, which the blocks
    floor(3 v / n) and the stripes (7 v) % 4 give on two and three nodes and on no more."""
    return c.n in (2, 3)


@cause
def fewer_than_three_nodes(c) -> bool:
    """A census of triads on a network without a triad."""
    return c.n < 3


@cause
def hits_stopped_between(c) -> bool:
    """NetworkX's hits, raw, with weights: its rule (a step below 1e-8) stops within sigma_1^2 1e-8 of an
    eigenvector, no less than half the gap between the squares of the two leading singular values, so the vector it
    returns may be any mixture of the two; and both of the tool's vectors do satisfy the rule (the residuals of
    fuzz/compare.py _hits_bound)."""
    import numpy as np
    from runner import hits_spectrum
    if len(c.t) != 2 * c.n or len(c.o) != 2 * c.n or c.n < 2:
        return False
    a = hits_spectrum.hits_matrix(c.n, c.directed, [(u, v) for u, v, _w in c.edges], "once", [w for *_e, w in c.edges])
    s = np.linalg.svd(a, compute_uv=False)
    x = np.array(c.flat(c.t))
    if not np.isfinite(x).all() or x.min() < 0:
        return False
    r = s[0] ** 2 * 1e-8 / math.sqrt(1 - 1e-8) + 4 * c.n * 2.0 ** -53 * np.abs(a).sum(axis=0).max() * np.abs(a).sum(axis=1).max()
    if not s[0] ** 2 - s[1] ** 2 <= 2 * r:
        return False
    for m, y in ((a @ a.T, x[:c.n]), (a.T @ a, x[c.n:])):
        z = m @ y
        if abs(y.max() - 1) > 1e-12 or np.linalg.norm(z - (y @ z) / (y @ y) * y) > r * np.linalg.norm(y):
            return False
    return True


# ------------------------------------------------------------ ties of weight 0

@cause
def few_scores_above_zero(c) -> bool:
    """At most half of the scores are not 0: a vector whose sign is taken by counting entries can then be turned
    the wrong way (F120). The tool then clips every one of those scores to 0 and scales the residue left on the
    others to sum 1. The nodes with a score are read from the graph, the ones with an arc out (hubs) or in
    (authorities) in the one block of the hub-authority graph that holds the other side's scores: a side that
    iterates leaves a residue on the others, which is no score."""
    from runner import hits_spectrum
    o, t = c.flat(c.o), c.flat(c.t)
    if not o or len(t) != len(o) or len(o) != c.n or not all(map(math.isfinite, o + t)) or min(o) < 0 or min(t) < 0 \
            or not any(o):
        return False
    a = hits_spectrum.hits_matrix(c.n, c.directed, [(u, v) for u, v, _w in c.edges], "once")
    held = [set(s) for b in hits_spectrum.blocks_of(a) for s in (b.rows, b.cols)
            if math.fsum(o[i] for i in s) >= (1 - 1e-9) * math.fsum(o)]
    return abs(math.fsum(t) - 1) <= 1e-6 and any(len(s) <= c.n / 2 and all(t[i] <= 1e-12 for i in s) for s in held)


@cause
def zero_loop_rows(c) -> bool:
    """Per edge: only the loops of weight 0 differ."""
    return c.rows({i for i, (u, v, w) in enumerate(c.edges) if u == v and w == 0})


@cause
def zero_tie_rows(c) -> bool:
    """Per edge: only the ties of weight 0 differ."""
    return c.rows({i for i, (_u, _v, w) in enumerate(c.edges) if w == 0})


@cause
def zero_tie_near(c) -> bool:
    """Per node: only nodes with a tie of weight 0, and the neighbours of such nodes, differ."""
    ends = {x for e in c.zero for x in e}
    adj = c.nbrs(c.ties, False)
    return bool(ends) and c.rows(ends | {v for x in ends for v in adj[x]})


@cause
def empty_contact_rows(c) -> bool:
    """Per node: a node tied only by ties of weight 0 has no proportion p = 0/0 to give. The tool has no number at
    its neighbours, whose sums take that proportion, and at no other node with a value; what else differs lies at a
    tie of weight 0 (zero_tie_near)."""
    alone = {x for x in range(c.n) if any(x in e[:2] for e in c.ties) and all(w == 0 for u, v, w in c.ties if x in (u, v))}
    beside = {b for u, v, _w in c.ties for a, b in ((u, v), (v, u)) if a in alone}
    ends = {x for e in c.zero for x in e}
    adj = c.nbrs(c.ties, False)
    return (bool(beside) and c.rows(ends | {v for x in ends for v in adj[x]})
            and all((i in beside or i in alone) == (x[0] != x[0]) for i, x in enumerate(c.t))
            and all((x[0] == x[0]) or i in alone for i, x in enumerate(c.o)))


@cause
def zero_tie_reach_rows(c) -> bool:
    """Per node: only nodes that reach somebody through ties of weight 0 alone differ, and the tool gives
    them 0 (a node at infinite distance makes the sum infinite)."""
    a, b = c.reach(c.ties), c.reach([e for e in c.ties if e[2] != 0])
    far = {v for v in range(c.n) if a[v] != b[v]}
    return c.rows(far) and all(c.t[i] == (0.0,) for i in far)


@cause
def zero_tie_joins(c) -> bool:
    """Ties of weight 0 alone join nodes that have no path without them."""
    return bool(c.zero) and c.reach(c.ties) != c.reach([e for e in c.ties if e[2] != 0])


def zero_length_cycle(c) -> bool:
    """A closed walk of length 0: an undirected tie or a loop of weight 0, or a directed cycle of them (two
    nodes each other's predecessor on a shortest path)."""
    zero = [e for e in c.edges if e[2] == 0]
    if any(u == v for u, v, _w in zero) or zero and not c.directed:
        return True
    r = c.reach(zero)
    return any(u in r[v] for u, v, _w in zero)


@cause
def zero_length_step(c) -> bool:
    """A closed walk of length 0, or an arc of weight 0 into a node that another arc enters too: the search
    finishes that node at the distance of the arc's tail, before it has counted all the tail's paths."""
    into = defaultdict(set)
    for u, v, _w in c.ties:
        into[v].add(u)
    return zero_length_cycle(c) or any(len(into[v]) > 1 for _u, v in c.zero)


def zero_length_loop(c) -> bool:
    """A loop of weight 0."""
    return any(u == v and w == 0 for u, v, w in c.edges)


@cause
def loop_makes_predecessor(c) -> bool:
    """One node with a loop of weight 0: the other side lists the node as its own predecessor, the tool
    returns the same row without it."""
    return c.n == 1 and zero_length_loop(c) and len(c.t) == len(c.o) == 1 and len(c.o[0]) == len(c.t[0]) + 1 \
        and set(c.t[0]) == set(c.o[0]) == {0.0}


@cause
def paths_repeated(c) -> bool:
    """The tool lists paths of the other side's list more than once, and no other path."""
    return zero_length_cycle(c) and len(c.t) > len(c.o) and set(c.t) == set(c.o)


@cause
def paths_counted_again(c) -> bool:
    """Both counts of the shortest paths from node 0 are what the graph gives: the other side's counts each path once,
    the tool's once and again for every predecessor of node 0 (a node an edge of length 0 leads from) that is not on
    the path (_paths_listed)."""
    listed = _paths_listed(c.n, c.directed, tuple(c.edges)) if zero_length_cycle(c) else None
    return listed is not None and c.flat(c.o) == [float(x) for x, _ in listed] and \
        c.flat(c.t) == [float(y) for _, y in listed]


@lru_cache(maxsize=64)
def _paths_listed(n, directed, edges, steps=200_000):
    """For every node, (its shortest paths from node 0, the entries of the list of NetworkX's all_shortest_paths).
    That list is built from the node back along predecessors not on the path so far; at node 0 the path is given,
    and given again each time the search comes back from a predecessor of node 0. None past `steps`, or where a
    length is negative."""
    import heapq
    adj: list[dict] = [{} for _ in range(n)]
    for u, v, w in edges:
        if not w >= 0:
            return None
        for a, b in ((u, v),) if directed else ((u, v), (v, u)):
            adj[a][b] = min(adj[a].get(b, math.inf), Fraction(w))
    dist, heap = {}, [(Fraction(0), 0)]
    while heap:
        d, u = heapq.heappop(heap)
        if u in dist:
            continue
        dist[u] = d
        for v, w in adj[u].items():
            if v not in dist:
                heapq.heappush(heap, (d + w, v))
    before = [[u for u in dist if u != v and v in adj[u] and v in dist and dist[u] + adj[u][v] == dist[v]] for v in range(n)]
    out = []
    for t in range(n):
        paths = entries = 0
        todo = [(t, frozenset((t,)))] if t in dist else []
        while todo:
            steps -= 1
            if steps < 0:
                return None
            v, on = todo.pop()
            if v == 0:
                paths, entries = paths + 1, entries + 1 + sum(u not in on for u in before[0])
            else:
                todo += [(u, on | {u}) for u in before[v] if u not in on]
        out.append((paths, entries))
    return out


@cause
def every_arc_a_tie(c) -> bool:
    """The tool's count of inconsistencies is that of the network in which every arc is a tie, the other side's
    that of the arcs of positive weight (harness/oracles/blockmodels_definition_oracle.py, nodes v % 3)."""
    groups = [g for g in ([v for v in range(c.n) if v % 3 == k] for k in range(3)) if g]

    def count(edges, types):
        m = {(u, v) for u, v, _w in edges} | (set() if c.directed else {(v, u) for u, v, _w in edges})
        return sum(min(errors(m, a, b)[t] for t in types) for a in groups for b in groups)

    def errors(m, a, b):
        size, ties = len(a) * len(b), sum((r, x) in m for r in a for x in b)
        rows, cols = sum(any((r, x) in m for x in b) for r in a), sum(any((r, x) in m for r in a) for x in b)
        loops = sum((r, r) in m for r in a) if a is b else 0
        spare = min(loops, len(a) - loops) if a is b else 0
        return {"nul": ties - loops + spare, "com": size - (len(a) if a is b else 0) - (ties - loops) + spare,
                "reg": (len(b) - cols) * len(a) + (len(a) - rows) * cols,
                "rre": (len(a) - rows) * len(b), "cre": (len(b) - cols) * len(a)}
    (t,), (o,) = c.t[0], c.o[0]
    positive = [e for e in c.edges if e[2] > 0]
    return len(positive) < len(c.edges) and any(
        t == count(c.edges, k) and o == count(positive, k)
        for k in (("nul", "com"), ("nul", "reg"), ("nul", "com", "reg", "rre", "cre")))


@cause
def arcs_both_ways(c) -> bool:
    """Some pair of nodes is tied by an arc each way, which one tool counts as two ties and another as one."""
    arcs = {(u, v) for u, v, _w in c.ties}
    return c.directed and any((v, u) in arcs for u, v in arcs)


# ------------------------------------------------------------ negative weights

@cause
def negative_cycle(c) -> bool:
    """A cycle of negative length (an undirected tie of negative weight is one: back and forth): no shortest
    distance exists."""
    if any(w < 0 for _u, _v, w in (c.edges if not c.directed else [e for e in c.edges if e[0] == e[1]])):
        return True
    d = [0.0] * c.n
    for _ in range(c.n + 1):
        moved = False
        for u, v, w in c.edges:
            if d[u] + w < d[v] - 1e-12:
                d[v], moved = d[u] + w, True
        if not moved:
            return False
    return True


@cause
def both_infinite_rows(c) -> bool:
    """The rows that differ are infinite on both sides (a ratio with a 0 below: only its sign differs)."""
    return c.rows({i for i, (a, b) in enumerate(zip(c.t, c.o)) if all(map(math.isinf, a + b))})


@cause
def valued_or_one_way(c) -> bool:
    """Ties of different weights, or a network in which some node reaches another that does not reach it."""
    r = c.reach(c.ties)
    return len({w for *_e, w in c.ties}) > 1 or any(u not in r[v] for u in range(c.n) for v in r[u])


@cause
def zero_strength_rows(c) -> bool:
    """Per node: only nodes whose tie weights cancel to 0 differ (a ratio over the strength), one side having
    no number there and the other an infinity or none."""
    s, a = [0.0] * c.n, [0.0] * c.n
    for u, v, w in c.ties:
        for x in (u, v):
            s[x] += w
            a[x] += abs(w)
    odd = {x for x in range(c.n) if a[x] > 0 and abs(s[x]) <= 1e-12 * a[x]}
    return c.rows(odd) and not any(map(math.isfinite, (y for i in odd if i < len(c.t) for y in c.t[i] + c.o[i])))


# ------------------------------------------------------------ loops, parallel edges

def loop_node_rows(c) -> bool:
    """Per node: only nodes with a loop differ."""
    return c.rows({u for u, v, _w in c.edges if u == v})


@cause
def loop_rows(c) -> bool:
    """Per edge: only the loops differ."""
    return c.rows({i for i, (u, v, _w) in enumerate(c.edges) if u == v})


@cause
def has_loops(c) -> bool:
    return any(u == v for u, v, _w in c.edges)


@cause
def loops_cost(c) -> bool:
    """An edit distance off by at most the deletion and the insertion of every loop; on the null graph, whose
    pair the scripts build with an edge to a node the tool adds, by that node."""
    k = sum(u == v for u, v, _w in c.edges)
    return len(c.t) == len(c.o) == 1 and 0 < abs(c.t[0][0] - c.o[0][0]) <= (2 * k if c.n else 1)


def _parallel(c) -> set:
    """The pairs of nodes joined by more than one edge (of one direction, when directed)."""
    seen, out = set(), set()
    for u, v, _w in c.ties:
        k = (u, v) if c.directed else (min(u, v), max(u, v))
        if k in seen:
            out.add(k)
        seen.add(k)
    return out


@cause
def parallel_end_rows(c) -> bool:
    """Per edge: only edges that leave the source, or enter the target, of parallel arcs differ."""
    p = _parallel(c)
    out, into = {u for u, _v in p}, {v for _u, v in p}
    return bool(p) and c.rows({i for i, (u, v, _w) in enumerate(c.edges) if u in out or v in into})


@cause
def parallel_chords(c) -> bool:
    """The tool lists every cycle of the other side and more: cycles with a chord that is a pair of parallel edges."""
    p, more = _parallel(c), set(c.t) - set(c.o)
    return bool(more) and set(c.o) <= set(c.t) and all(
        any(u in r and v in r and abs(r.index(u) - r.index(v)) not in (1, len(r) - 1) for u, v in p) for r in more)


@cause
def parallel_on_cycle(c) -> bool:
    """Parallel edges between two nodes that a path without them also joins."""
    for u, v in _parallel(c):
        if v in c.reach([e for e in c.ties if {e[0], e[1]} != {u, v}], False)[u]:
            return True
    return False


# ------------------------------------------------------------ variances that are 0

def _constant_ends(c, value, keep=lambda u: True) -> bool:
    """Whether the arcs that leave a node of `keep` all start, or all end, at one value."""
    ends = [(u, v) for u, v, _w in c.edges]
    if not c.directed:
        ends += [(v, u) for u, v in ends]
    ends = [e for e in ends if keep(e[0])]
    if not ends:
        return True
    src, tgt = [value(u, 0) for u, _v in ends], [value(v, 1) for _u, v in ends]
    return any(max(x) - min(x) <= 1e-12 * max(map(abs, x)) for x in (src, tgt))


def _rounding_of_nothing(c) -> bool:
    """The other side has no number; the tool's is the rounding of 0/0: near 0, or infinite."""
    a, b = c.flat(c.t), c.flat(c.o)
    return len(a) == len(b) and all(y != y and (x != x or math.isinf(x) or abs(x) <= 1e-6) for x, y in zip(a, b))


@cause
def degree_variance_zero(c) -> bool:
    """Every edge starts, or every edge ends, at the same degree: the coefficient is 0/0."""
    out, into = [0] * c.n, [0] * c.n
    for u, v, _w in c.edges:
        out[u] += 1
        into[v] += 1
    d = (lambda v, end: (out, into)[end][v]) if c.directed else (lambda v, _end: out[v] + into[v])
    return _constant_ends(c, d) and _rounding_of_nothing(c)


def _even_pairs(c, both) -> list:
    """(degree at the start, degree at the end) of the arcs that leave an even node; `both`: and end at one."""
    out, into = [0] * c.n, [0] * c.n
    for u, v, _w in c.edges:
        out[u] += 1
        into[v] += 1
    if not c.directed:
        out = into = [x + y for x, y in zip(out, into)]
    ends = [(u, v) for u, v, _w in c.edges]
    if not c.directed:
        ends += [(v, u) for u, v in ends if u != v]
    return [(out[u], into[v]) for u, v in ends if u % 2 == 0 and not (both and v % 2)]


def _correlation(pairs) -> float:
    """Pearson's, from integer sums; nan where a variance is 0."""
    m, sx, sy = len(pairs), sum(x for x, _ in pairs), sum(y for _, y in pairs)
    vx, vy = m * sum(x * x for x, _ in pairs) - sx * sx, m * sum(y * y for _, y in pairs) - sy * sy
    return (m * sum(x * y for x, y in pairs) - sx * sy) / math.sqrt(vx) / math.sqrt(vy) if vx and vy else math.nan


@cause
def even_ends_variance_zero(c) -> bool:
    """The arcs between even nodes all start, or all end, at the same degree: their coefficient is 0/0."""
    pairs = _even_pairs(c, True)
    return bool(pairs) and math.isnan(_correlation(pairs)) and _rounding_of_nothing(c)


@cause
def even_ends_variance_zero_kept(c) -> bool:
    """As even_ends_variance_zero, against the entry that counts every arc that leaves an even node: NetworkX keeps
    those between even nodes alone (F133) and leaves the rounding of their 0/0, and the other side's value is the
    coefficient of the arcs it counts."""
    pairs = _even_pairs(c, True)
    if not pairs or not math.isnan(_correlation(pairs)) or len(c.t) != 1 or len(c.o) != 1:
        return False
    x, y, r = c.t[0][0], c.o[0][0], _correlation(_even_pairs(c, False))
    return (math.isinf(x) or abs(x) <= 1e-6) and (y != y if r != r else abs(y - r) <= 1e-9)


@cause
def strength_variance_zero(c) -> bool:
    """As degree_variance_zero, with the weights."""
    out, into = [0.0] * c.n, [0.0] * c.n
    for u, v, w in c.edges:
        out[u] += w
        into[v] += w
    d = (lambda v, end: (out, into)[end][v]) if c.directed else (lambda v, _end: out[v] + into[v])
    return _constant_ends(c, d) and _rounding_of_nothing(c)


@cause
def value_variance_zero(c) -> bool:
    """Every edge starts, or every edge ends, at the same node value (7 v) % 5: the coefficient is 0/0."""
    return _constant_ends(c, lambda v, _end: (7 * v) % 5) and _rounding_of_nothing(c)


@cause
def subset_variance_zero(c) -> bool:
    """As value_variance_zero, over the arcs that leave an even node (the node set of the entry)."""
    return _constant_ends(c, lambda v, _end: (7 * v) % 5, lambda u: u % 2 == 0) and _rounding_of_nothing(c)


# ------------------------------------------------------------ eigenvalues

def _matrix(c, weighted, loops=True):
    import numpy as np
    a = np.zeros((c.n, c.n))
    for u, v, w in c.edges if loops else c.ties:
        x = w if weighted else 1.0
        a[u, v] += x
        if not c.directed and u != v:
            a[v, u] += x
    return a


def _leading_modulus_tied(a, tol=1e-9) -> bool:
    import numpy as np
    m = np.sort(np.abs(np.linalg.eigvals(a)))[::-1] if len(a) else []
    return len(m) > 1 and m[0] - m[1] <= tol * m[0]


@cause
def leading_modulus_tied(c) -> bool:
    """Another eigenvalue of the adjacency matrix has the modulus of the leading one (a digraph of period d has d
    of them): a power or Arnoldi iteration has no single vector to converge to."""
    return _leading_modulus_tied(_matrix(c, False))


@cause
def leading_modulus_tied_weighted(c) -> bool:
    """As leading_modulus_tied, of the weight matrix."""
    return _leading_modulus_tied(_matrix(c, True))


@cause
def leading_modulus_tied_simple(c) -> bool:
    """As leading_modulus_tied, of the 0/1 matrix without loops. An eigenvalue repeated in a chain of strongly
    connected parts is defective: numpy finds it to the square root of its precision."""
    return _leading_modulus_tied((_matrix(c, False, False) > 0) * 1.0, 1e-5)


def _chained_root(m):
    """How many strongly connected parts of the digraph (m[u, v] > 0 an arc) have the leading eigenvalue for their
    own root, where they feed one another so that one eigenvector is left (harness/perron.py): that eigenvalue is
    then defective. 0 otherwise."""
    import numpy as np
    from harness import perron
    n = m.shape[0]
    down = [set(perron.reached(m, [v])) for v in range(n)]
    parts = {frozenset(x for x in down[v] if v in down[x]) for v in range(n)}
    roots = {p: max(abs(np.linalg.eigvals(m[np.ix_(sorted(p), sorted(p))]))) for p in parts}
    rho = max(roots.values(), default=0.0)
    tied = [sorted(p) for p, x in roots.items() if x > 0 and rho - x <= 1e-12 * rho]
    return len(tied) if len(tied) > 1 and len(perron.final_classes(m, tied)) == 1 else 0


@cause
def chained_root_residual(c) -> bool:
    """The leading eigenvalue is shared by parts of the digraph that feed one another (_chained_root), and the
    tool's vector is an eigenvector of the matrix to working precision: its residual is the backward error allowed
    a correct solver, n u ||A||. On a defective eigenvalue that leaves an error of the root of that size."""
    import numpy as np
    from fuzz import compare
    if not c.directed or c.n > 400 or len(c.t) != c.n or not all(map(math.isfinite, c.flat(c.t))):
        return False
    m, x = _matrix(c, False), np.array(c.flat(c.t))
    if not (m >= 0).all() or abs(x.max() - 1) > 1e-12 or x.min() < 0 or not _chained_root(m):
        return False
    r = m.T @ x
    return bool(np.linalg.norm(r - (x @ r) / (x @ x) * x) <= compare.tau(c.n) * np.linalg.norm(m, 2) * np.linalg.norm(x))


@cause
def leading_eigenvalue_near_tie(c) -> bool:
    """The two largest eigenvalues of the undirected network agree within n rounding units."""
    import numpy as np
    if c.directed or c.n < 2:
        return False
    v = np.linalg.eigvalsh(_matrix(c, False))
    return v[-1] - v[-2] <= c.n * 2.3e-16 * max(1.0, abs(v[-1]))


@cause
def no_perron_vector(c) -> bool:
    """With negative weights: the largest real eigenvalue is not positive, or not the one of largest
    modulus, so no nonnegative leading vector exists."""
    import numpy as np
    v = np.linalg.eigvals(_matrix(c, True)) if c.n else np.zeros(0)
    if not len(v):
        return True
    top = max((x.real for x in v if abs(x.imag) <= 1e-9 * max(1.0, abs(x))), default=0.0)
    return bool(top <= 1e-12 or top < np.abs(v).max() * (1 - 1e-9))


def _eigenvalue_skipped(c, a, k, rev) -> bool:
    import numpy as np
    v = np.linalg.eigvalsh(a)
    v = v[::-1] if rev else v
    near = lambda x, y: abs(x - y) <= 1e-6 * max(1.0, abs(x))    # noqa: E731
    if not any(near(v[i], v[i + 1]) for i in range(min(k, len(v) - 1))):
        return False
    t = [r[0] for r in c.t[:k]]
    return len(c.t) == len(c.o) and all(math.isfinite(x) and any(near(x, y) for y in v[:2 * k]) for x in t)


@cause
def adjacency_eigenvalue_repeated(c) -> bool:
    """One of the three largest eigenvalues is repeated, and the three the tool gives are eigenvalues of the
    matrix (it returned the next one in place of a copy)."""
    a = _matrix(c, False)
    return _eigenvalue_skipped(c, a, min(3, c.n), True)


@cause
def determinant_zero_row(c) -> bool:
    """The Ihara-Bass determinant det(I - uA + u^2 (D - I)) is 0 in exact arithmetic at one of the entry's points
    u = 1/10 and 1/5: it has no sign there and its log is -inf, and what each side gives is the sign and the log of a
    rounding residue, no larger than rounding can leave. The rows of a point where it is not 0 agree."""
    if len(c.t) != 4 or len(c.o) != 4 or not 0 < c.n <= 200:
        return False
    zero = [k for k, q in enumerate((10, 5)) if _ihara_zero(c, q)]
    a, b = c.flat(c.t), c.flat(c.o)
    return bool(zero) and c.rows({2 * k + i for k in zero for i in (0, 1)}) and all(
        x[2 * k] in (-1, 0, 1) and x[2 * k + 1] <= _ihara_residue(c, 1 / (10, 5)[k]) for k in zero for x in (a, b))


def _ihara_zero(c, q) -> bool:
    """Whether q^2 I - q A + D - I, whole numbers, is singular (elimination without fractions, Bareiss 1968)."""
    ties = c.nbrs(_simple(c), False)
    m = [[q * q + len(ties[i]) - 1 if i == j else -q * (j in ties[i]) for j in range(c.n)] for i in range(c.n)]
    last = 1
    for k in range(c.n):
        p = next((i for i in range(k, c.n) if m[i][k]), None)
        if p is None:
            return True
        m[k], m[p] = m[p], m[k]
        for i in range(k + 1, c.n):
            m[i] = [0] * (k + 1) + [(x * m[k][k] - m[i][k] * y) // last for x, y in zip(m[i][k + 1:], m[k][k + 1:])]
        last = m[k][k]
    return False


def _ihara_residue(c, u) -> float:
    """The log of the largest residue of a determinant that is 0: with a relative error d in each of N rows the
    determinant moves by at most (1 + d)^N - 1 times the product of the rows' norms (Hadamard), d = 8 N eps for an
    elimination; the larger of the two forms, n rows of the formula and one row per arc of I - uB."""
    deg = [len(s) for s in c.nbrs(_simple(c), False)]
    m = sum(deg) // 2
    left = sum(k * math.log1p(u * u * max(k - 1, 0)) for k in deg) / 2
    right = sum(math.log((1 + u * u * (k - 1)) ** 2 + u * u * k) for k in deg) / 2 + (m - c.n) * math.log1p(-u * u)
    return max(x + math.log(8 * n * n * 2.0 ** -52) for x, n in ((left, max(2 * m, 1)), (right, c.n)))


@cause
def negative_loop_unreached(c) -> bool:
    """A loop of negative length at a node that node 0 does not reach, and no negative cycle that it does: the tool
    writes its mark of a negative cycle, the other side the distances from node 0 (lengths w + u % 5 - v % 5, which
    leave a loop its weight)."""
    if not (len(c.t) == 1 and c.t[0][0] != c.t[0][0]) or len(c.o) != c.n or not any(u == v and w < 0 for u, v, w in c.edges):
        return False
    d: list = [Fraction(0)] + [None] * (c.n - 1)
    for step in range(c.n + 1):
        moved = False
        for u, v, w in c.edges:
            for a, b in ((u, v),) if c.directed else ((u, v), (v, u)):
                far = None if d[a] is None else d[a] + Fraction(w) + a % 5 - b % 5
                if far is not None and (d[b] is None or far < d[b]):
                    d[b], moved = far, True
        if not moved:
            break
    return not moved and all(c.same(float(x) if x is not None else math.inf, y) for x, y in zip(d, c.flat(c.o)))


# ------------------------------------------------------------ the defect's own arithmetic

@cause
def quantile_of_all_cells(c) -> bool:
    """The tool's ties are the cells of the matrix of summed weights (diagonal and absent ties included) above
    their 0.7 quantile (linear between the order statistics), the other side's the heaviest ones, up to 0.3 of
    the possible ties."""
    w: dict = defaultdict(float)
    for u, v, x in c.edges:
        w[(u, v)] += x
        if not c.directed and u != v:
            w[(v, u)] += x
    cells = sorted(list(w.values()) + [0.0] * (c.n * c.n - len(w)))
    if not cells:
        return False
    h = (len(cells) - 1) * 0.7
    k = int(h)
    q = cells[k] + (h - k) * (cells[min(k + 1, len(cells) - 1)] - cells[k])
    near = 1e-12 * max(1.0, abs(q))
    pairs = [(i, j) for i in range(c.n) for j in range(c.n) if c.directed or i <= j]
    sure = {p for p in pairs if w.get(p, 0.0) > q + near}
    may = {p for p in pairs if abs(w.get(p, 0.0) - q) <= near}
    got = set(c.t)
    return sure <= got <= sure | may and set(c.o) == {tuple(map(float, k)) for k in _heaviest(c, 0.3)}


def _heaviest(c, share) -> set:
    """The ties of the largest summed weights, all of a weight together, up to a share of the possible ones."""
    w: dict = defaultdict(float)
    for u, v, x in c.ties:
        w[(u, v) if c.directed or u <= v else (v, u)] += x
    limit = math.floor(share * (c.n * (c.n - 1) if c.directed else c.n * (c.n - 1) // 2))
    kept: set = set()
    for x in sorted(set(w.values()), reverse=True):
        group = {k for k, y in w.items() if y == x}
        if len(kept) + len(group) > limit:
            break
        kept |= group
    return kept


def _lengths(c, without=None):
    """Shortest distances by weight without one node, and the lightest tie, over the matrix that
    harness/oracles/r_resilience.R fills: a later parallel tie overwrites an earlier one, the cells (from, to)
    first and, when undirected, the cells (to, from) after them."""
    d = [[math.inf] * c.n for _ in range(c.n)]
    w = {(u, v): x for u, v, x in c.ties}
    if not c.directed:
        w.update({(v, u): x for u, v, x in c.ties})
    for (u, v), x in w.items():
        if without not in (u, v):
            d[u][v] = x
    return _closed(d), min(w.values(), default=0.0)


def _shortest(c, without=None):
    """Shortest distances by weight without one node, the lightest of parallel ties counting."""
    d = [[math.inf] * c.n for _ in range(c.n)]
    for u, v, x in c.ties:
        if without not in (u, v):
            d[u][v] = min(d[u][v], x)
            if not c.directed:
                d[v][u] = min(d[v][u], x)
    return _closed(d)


def _closed(d):
    for v, row in enumerate(d):
        row[v] = 0.0
    for k, via in enumerate(d):
        for row in d:
            if row[k] < math.inf:
                for j, y in enumerate(via):
                    if row[k] + y < row[j]:
                        row[j] = row[k] + y
    return d


def _is(c, want, rows=None) -> bool:
    """Whether the tool's value (or the rows given) is `want`, to nine digits."""
    a = c.flat(c.t if rows is None else rows)
    return len(a) == len(want) and all(x != x and y != y or abs(x - y) <= 1e-9 * max(1.0, abs(y)) for x, y in zip(a, want))


@cause
def fragmentation_over_largest(c) -> bool:
    """The tool's value is 1 less the mean inverse distance of the pairs left, divided by the largest inverse
    distance of the whole network (1 over its lightest tie), no number without ties; the other side's has no
    such divisor."""
    want, plain = [], []
    for v in range(c.n):
        d, light = _lengths(c, v)
        if light <= 0 or c.n < 3:
            want.append(math.nan)
            continue
        want.append(1 - _inverse(d, v) * light / ((c.n - 1) * (c.n - 2)))
    for v in range(c.n):
        plain.append(1 - _inverse(_shortest(c, v), v) / ((c.n - 1) * (c.n - 2)) if c.n > 2 else math.nan)
    return _is(c, want) and _is(c, plain, c.o)


def _inverse(d, gone) -> float:
    return math.fsum(1 / x if x else math.inf for i, row in enumerate(d) for j, x in enumerate(row)
                     if i != j and gone not in (i, j))


@cause
def reach_over_largest(c) -> bool:
    """The tool's value is the mean over all nodes of the inverse distance divided by the largest one (1 over the
    lightest tie), the node itself counting 1, no number without ties; the other side's has no such divisor."""
    d, light = _lengths(c)
    plain = [(1 + math.fsum(1 / x if x else math.inf for j, x in enumerate(row) if j != i)) / c.n
             for i, row in enumerate(_shortest(c))]
    if not _is(c, plain, c.o):
        return False
    if light <= 0:
        return _is(c, [math.nan] * c.n)
    return _is(c, [(1 + light * math.fsum(1 / x for j, x in enumerate(row) if j != i)) / c.n for i, row in enumerate(d)])


def _simple(c) -> set:
    return {(min(u, v), max(u, v)) for u, v, _w in c.ties}


def _components(n, edges) -> list[int]:
    adj: list[list[int]] = [[] for _ in range(n)]
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    lab = [-1] * n
    for s in range(n):
        if lab[s] < 0:
            lab[s], stack = s, [s]
            while stack:
                for v in adj[stack.pop()]:
                    if lab[v] < 0:
                        lab[v] = s
                        stack.append(v)
    return lab


def _edge_betweenness(n, edges) -> dict:
    adj: list[list[int]] = [[] for _ in range(n)]
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    out = dict.fromkeys(edges, Fraction(0))
    for s in range(n):
        dist, sigma, order, back = {s: 0}, defaultdict(int, {s: 1}), [s], defaultdict(list)
        for u in order:
            for v in adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    order.append(v)
                if dist[v] == dist[u] + 1:
                    sigma[v] += sigma[u]
                    back[v].append(u)
        dep: dict = defaultdict(Fraction)
        for v in reversed(order):
            for u in back[v]:
                x = Fraction(sigma[u], sigma[v]) * (1 + dep[v])
                dep[u] += x
                out[(min(u, v), max(u, v))] += x
    return out


def _removal_tie(c, stop) -> bool:
    """Whether two edges are equally central, both the most, at some step of the division (edges of largest
    exact betweenness removed one by one) before `stop(number of components)`."""
    edges = _simple(c)
    while edges and not stop(len(set(_components(c.n, edges)))):
        b = _edge_betweenness(c.n, sorted(edges))
        top = max(b.values())
        best = [e for e in edges if b[e] == top]
        if len(best) > 1:
            return True
        edges -= set(best)
    return False


@cause
def division_tie(c) -> bool:
    """At some removal two edges share the largest exact edge betweenness: the division goes by edge order."""
    return _removal_tie(c, lambda _k: False)


def _same_group_counts(c) -> bool:
    """Both sides number as many groups at each level, 0, 1, 2, ... without a gap."""
    if len(c.t) != len(c.o) or any(len(a) != len(b) for a, b in zip(c.t, c.o)):
        return False
    return all(set(x) == set(y) == set(range(len(set(x)))) for x, y in zip(zip(*c.t), zip(*c.o)))


@cause
def division_tie_three_groups(c) -> bool:
    """As division_tie, before the network has three parts; both sides give as many groups."""
    return _same_group_counts(c) and _removal_tie(c, lambda k: k >= 3)


@cause
def division_tie_three_levels(c) -> bool:
    """As division_tie, before the third split; both sides give as many groups at each level."""
    k0 = len(set(_components(c.n, _simple(c))))
    return _same_group_counts(c) and _removal_tie(c, lambda k: k >= k0 + 3)


@cause
def equal_votes(c) -> bool:
    """Both lists are runs of VoteRank: each node elected has the largest score of its round, or one within
    rounding of it, and the list stops where no score is left. The tool may go on from there, electing nodes whose
    votes are what rounding leaves of a voting ability of 0."""
    return _votes(c, c.t, True) and _votes(c, c.o, False)


def _votes(c, rows, dust) -> bool:
    """`dust`: past the round where every score is 0, a pick may be one with the largest score in the abilities as
    double precision has them: a vote less 1 / <k> for every elected node that reaches it, 1 - 1/3 - 1/3 - 1/3 =
    1.1e-16 (each ability is a run of equal subtractions, the same in any order), and the list then stops where these
    are 0 too."""
    if any(len(r) != 1 or r[0] != int(r[0]) or not 0 <= r[0] < c.n for r in rows) or len(set(rows)) != len(rows):
        return False
    m = len(c.edges)
    if not m or not c.n:
        return False
    avg, able, done = Fraction(m if c.directed else 2 * m, c.n), [Fraction(1)] * c.n, set()
    kept = [1.0] * c.n
    past = False

    def scores(ability, zero):
        score = [zero] * c.n
        for u, v, _w in c.edges:
            score[u] += ability[v]
            if not c.directed:
                score[v] += ability[u]
        return score, max((s for v, s in enumerate(score) if v not in done), default=zero)
    for pick in [int(r[0]) for r in rows] + [None]:
        score, top = scores(able, Fraction(0))
        if top == 0 and dust and pick is not None:
            past = True
            score, top = scores(kept, 0.0)
            if top == 0 or score[pick] < top * (1 - 1e-9):
                return False
        elif pick is None:
            return top <= Fraction(1, 10 ** 12) and not (past and scores(kept, 0.0)[1])
        elif score[pick] < top - Fraction(1, 10 ** 12) or top == 0:
            return False
        done.add(pick)
        able[pick], kept[pick] = Fraction(0), 0.0
        for u, v, _w in c.edges:
            if u == pick or not c.directed and v == pick:
                x = v if u == pick else u
                able[x] = max(able[x] - 1 / avg, Fraction(0))
                kept[x] = max(kept[x] - 1 / float(avg), 0.0)
    return False


@cause
def least_sum_picks(c) -> bool:
    """Both lists are runs of the greedy for closeness of a group: each node added gives the least sum of
    distances to the group, whichever of the nodes that do."""
    adj = c.nbrs(_simple(c), False)
    dist = []
    for s in range(c.n):
        d, order = {s: 0}, [s]
        for u in order:
            for v in adj[u]:
                if v not in d:
                    d[v] = d[u] + 1
                    order.append(v)
        dist.append([d.get(v, math.inf) for v in range(c.n)])

    def run(rows):
        picks = [r[0] for r in rows]
        if any(x != int(x) or not 0 <= x < c.n for x in picks if math.isfinite(x)) or not all(map(math.isfinite, picks)):
            return False
        near, taken = [math.inf] * c.n, set()
        for p in map(int, picks):
            cost = [sum(map(min, near, dist[v])) if v not in taken else math.inf for v in range(c.n)]
            if p in taken or cost[p] != min(cost):
                return False
            taken.add(p)
            near = list(map(min, near, dist[p]))
        return True
    return len(c.t) == len(c.o) and run(c.t) and run(c.o)


def _steiner(c, weighted) -> bool:
    terms = [v for v in range(c.n) if v % 3 == 0]

    def tree(rows):
        ids = [r[0] for r in rows]
        if len(set(ids)) != len(ids) or any(not math.isfinite(x) or x != int(x) or not 0 <= x < len(c.edges) for x in ids):
            return None
        es = [c.edges[int(i)] for i in ids]
        nodes = {x for u, v, _w in es for x in (u, v)} | set(terms[:1])
        lab = _components(c.n, [(u, v) for u, v, _w in es])
        if len(es) != len(nodes) - 1 or len({lab[v] for v in terms} | {lab[v] for v in nodes}) > 1:
            return None
        return sum(w if weighted else 1.0 for *_e, w in es)
    a, b = tree(c.t), tree(c.o)
    bound = 2 * (1 - 1 / max(1, len(terms)))
    return a is not None and b is not None and a <= bound * b + 1e-9 and b <= bound * a + 1e-9


@cause
def two_steiner_trees(c) -> bool:
    """Both lists are trees of the network that join its terminals (every third node), neither longer than the
    method's bound, 2 (1 - 1 / t) times the other's length."""
    return _steiner(c, False)


@cause
def two_steiner_trees_weighted(c) -> bool:
    """As two_steiner_trees, by weight."""
    return _steiner(c, True)


def _branchings(c, sign, transform):
    """(arcs of a largest branching, cheapest weight a branching of k arcs could have, the constant added per
    arc) under the weights sign * w."""
    best: dict = {}
    for u, v, w in c.ties:
        best[v] = min(best.get(v, math.inf), sign * w)
    r = c.reach(c.ties)
    sources = {frozenset(x for x in range(c.n) if x in r[v] and v in r[x]) for v in range(c.n)
               if all(v in r[x] or x not in {a for a, b, _w in c.ties if b in r[v] and v in r[b]} for x in range(c.n))}
    low = [0.0]
    for w in sorted(best.values()):
        low.append(low[-1] + w)
    ws = [w for *_e, w in c.edges]
    return c.n - len(sources), low, transform(min(ws), max(ws))


@cause
def fewer_arcs_weigh_less(c) -> bool:
    """The tool's branching has fewer arcs than the largest one and scores at least as much under the weights
    2 max - min + 1 - w it maximizes: with K arcs of weight o the largest, k < K arcs of weight t need
    k s - t >= K s - o, s = 2 max - min + 1, and t is at least the sum of the k lightest arcs into k nodes."""
    if not c.ties or not all(map(math.isfinite, c.t[0] + c.o[0])):
        return False
    top, low, s = _branchings(c, 1, lambda a, b: 2 * b - a + 1)
    t, o = c.t[0][0], c.o[0][0]
    return any(k < len(low) and low[k] - 1e-9 <= t <= o - (top - k) * s + 1e-9 for k in range(top))


@cause
def branching_beats_arborescence(c) -> bool:
    """A branching that does not span can score as much as the lightest spanning arborescence (weight o) under
    the tool's weights 2 max - min + 1 - w: the k lightest arcs into k nodes weigh at most o - (n - 1 - k) s."""
    if not c.ties or not math.isfinite(c.o[0][0]):
        return False
    _top, low, s = _branchings(c, 1, lambda a, b: 2 * b - a + 1)
    return any(k < len(low) and low[k] <= c.o[0][0] - (c.n - 1 - k) * s + 1e-9 for k in range(c.n - 1))


@cause
def branching_beats_arborescence_max(c) -> bool:
    """As branching_beats_arborescence for the heaviest arborescence, under w - 2 min + max + 1."""
    if not c.ties or not math.isfinite(c.o[0][0]):
        return False
    _top, low, s = _branchings(c, -1, lambda a, b: b - 2 * a + 1)
    return any(k < len(low) and -low[k] >= c.o[0][0] + (c.n - 1 - k) * s - 1e-9 for k in range(c.n - 1))


@cause
def one_arc_back(c) -> bool:
    """The digraph of two nodes with the arc 1 -> 0 alone."""
    return c.directed and c.n == 2 and {(u, v) for u, v, _w in c.edges} == {(1, 0)}


def _unlinked_pairs(c):
    e = _simple(c)
    deg = [0] * c.n
    for u, v in e:
        deg[u] += 1
        deg[v] += 1
    return e, deg


@cause
def divided_from_components(c) -> bool:
    """The tool's modularity is that of Newman's division started from the connected components, the other side's
    that of the division started from the whole network, whose first split can cut through one."""
    e, deg = _unlinked_pairs(c)
    if not e or len(c.t) != 1 or len(c.o) != 1:
        return False
    parts = defaultdict(list)
    for v, x in enumerate(_components(c.n, e)):
        parts[x].append(v)
    return len(parts) > 1 and abs(_divided(c.n, e, deg, list(parts.values())) - c.t[0][0]) <= 1e-9 \
        and abs(_divided(c.n, e, deg, [list(range(c.n))]) - c.o[0][0]) <= 1e-9


def _divided(n, e, deg, queue) -> float:
    """The modularity of Newman's repeated division by the leading eigenvector, started from the groups `queue`."""
    import numpy as np
    a, k, m2, done = np.zeros((n, n)), np.array(deg, dtype=float), 2.0 * len(e), []
    for u, v in e:
        a[u, v] = a[v, u] = 1.0
    while queue:
        g = queue.pop()
        b = a[np.ix_(g, g)] - np.outer(k[g], k[g]) / m2
        b -= np.diag(b.sum(axis=1))
        vals, vecs = np.linalg.eigh(b)
        scale, u = np.abs(b).sum() / len(g), vecs[:, -1]
        u = u if u[np.argmax(np.abs(u))] > 0 else -u
        s = np.where(u > 1e-12 * np.abs(u).max(), 1.0, -1.0)
        if vals[-1] <= 1e-10 * scale or abs(s.sum()) == len(g) or s @ b @ s <= 1e-10 * scale * len(g):
            done.append(g)
        else:
            queue += [[g[i] for i in range(len(g)) if s[i] == z] for z in (1.0, -1.0)]
    return math.fsum(a[np.ix_(g, g)].sum() / m2 - (k[g].sum() / m2) ** 2 for g in done)


@cause
def unlinked_pair_cost(c) -> bool:
    """The tool's modularity is below the other side's by no more than two unlinked nodes left together cost,
    k_i k_j / (2 m^2)."""
    e, deg = _unlinked_pairs(c)
    if not e:
        return False
    cost = max((deg[i] * deg[j] for i in range(c.n) for j in range(i) if (j, i) not in e), default=0) / (2 * len(e) ** 2)
    return 0 < c.o[0][0] - c.t[0][0] <= cost * (1 + 1e-9)


@cause
def unlinked_pair_kept(c) -> bool:
    """The tool's groups are the other side's, but for groups of two unlinked nodes that the other side splits."""
    e, _deg = _unlinked_pairs(c)
    a, b = defaultdict(set), defaultdict(set)
    if len(c.t) != len(c.o) or len(c.t) != c.n:
        return False
    for v in range(c.n):
        a[c.t[v]].add(v)
        b[c.o[v]].add(v)
    ours, theirs = {frozenset(x) for x in a.values()}, {frozenset(x) for x in b.values()}
    return all(len(g) == 2 and (min(g), max(g)) not in e and all(frozenset({v}) in theirs for v in g)
               for g in ours - theirs)


@cause
def own_likelihood(c) -> bool:
    """The tool stopped at another value of the autocorrelation parameter: outside [-1, 1], where the likelihood
    (rows of the weights scaled to 1) has poles, or short of the maximum. Its coefficients, variance and
    log-likelihood must be those of the model at the parameter it reports, and inside [-1, 1] its likelihood
    no higher than the other side's, which must be those of the model at a parameter within [-1, 1]."""
    return len(c.t) == len(c.o) == 2 and len(c.t[1]) == len(c.o[1]) == 3 and any(
        _profile(c, c.t, m, 2e-2) and _profile(c, c.o, m, 2e-2) and abs(c.o[1][0]) <= 1 + 1e-9 and (
            abs(c.t[1][0]) > 1 or c.t[1][2] <= c.o[1][2] + 1e-6 * abs(c.t[1][2])) for m in ("lag", "error"))


def _profile(c, rows, model, near) -> bool:
    """Whether the coefficients, variance and log-likelihood are the model's at the parameter reported."""
    import numpy as np
    if c.n < 3 or not all(map(math.isfinite, rows[0] + rows[1])):
        return False
    rho, sigma, like = rows[1]
    y = np.array([(7 * v) % 11 for v in range(c.n)], dtype=float)
    x = np.column_stack([np.ones(c.n), [(3 * v) % 5 for v in range(c.n)]])
    for weighted in (False, True):
        w = np.zeros((c.n, c.n))
        for u, v, z in c.ties:
            for i, j in ((u, v),) if c.directed else ((u, v), (v, u)):
                w[i, j] = w[i, j] + z if weighted else 1.0
        s = w.sum(axis=1)
        w[s != 0] /= s[s != 0][:, None]
        a = np.eye(c.n) - rho * w
        left, right = (a @ y, x) if model == "lag" else (a @ y, a @ x)
        beta = np.linalg.lstsq(right, left, rcond=None)[0]
        res = left - right @ beta
        var = float(res @ res) / c.n
        sign, logdet = np.linalg.slogdet(a)
        if var <= 0:
            continue
        ll = logdet - c.n / 2 * (math.log(2 * math.pi * var) + 1)
        if all(abs(p - q) <= near * max(abs(p), abs(q), 0.01)
               for p, q in zip([*beta, sigma, like], [*rows[0], math.sqrt(var), ll])):
            return True
    return False


@cause
def two_nodes_or_no_ties(c) -> bool:
    return c.n <= 2 or not c.ties


@cause
def locally_connected_any_length(c) -> bool:
    """Per edge, for l = 2 and 3: the tool keeps it only where its ends are joined by l edge-disjoint paths of any
    length in the whole network, and always where l = 2 (for l = 3 it takes shortest paths one after another,
    which can miss the third). The other side keeps the largest set in which paths of length two or less do it."""
    edges = sorted({(u, v) for u, v, _w in c.ties} if c.directed else _simple(c))
    adj = [sorted(a) for a in c.nbrs(edges)]
    into = [sorted(a) for a in c.nbrs([(v, u) for u, v in edges])]

    def flow(s, t, want):
        used: set = set()
        for k in range(want):
            prev, order = {s: None}, [s]
            for u in order:
                for v in adj[u]:
                    if v not in prev and (u, v) not in used:
                        prev[v] = u
                        order.append(v)
                for v in into[u]:
                    if v not in prev and (v, u) in used:
                        prev[v] = u
                        order.append(v)
            if t not in prev:
                return k
            v = t
            while prev[v] is not None:
                u = prev[v]
                if (v, u) in used:
                    used.discard((v, u))
                else:
                    used.add((u, v))
                v = u
        return want
    if len(c.t) != len(edges):
        return False
    for r, (u, v) in zip(c.t, edges):
        k = flow(u, v, 3)
        if len(r) != 2 or r[0] != float(k >= 2) or r[1] not in ((0.0, 1.0) if k >= 3 else (0.0,)):
            return False
    return len(c.o) == len(edges) and all(
        [r[i] for r in c.o] == [float(e in kept) for e in edges]
        for i, kept in enumerate((_locally_connected(c, edges, 1), _locally_connected(c, edges, 2))))


def _locally_connected(c, edges, common) -> set:
    """The largest set of edges whose ends have `common` common neighbours within it (from u, to v)."""
    kept = set(edges)
    while True:
        succ, pred = c.nbrs(kept), c.nbrs([(v, u) for u, v in kept])
        drop = {(u, v) for u, v in kept if len((succ[u] & pred[v]) - {u, v}) < common}
        if not drop:
            return kept
        kept -= drop


@cause
def fewer_mappings(c) -> bool:
    """The tool finds some of the mappings of a digraph with loops, never more than there are."""
    a, b = c.flat(c.t), c.flat(c.o)
    return c.directed and has_loops(c) and len(a) == len(b) and all(0 <= x <= y for x, y in zip(a, b))


@cause
def long_cycle(c) -> bool:
    """The network is one cycle of 26 or more nodes."""
    adj = c.nbrs(_simple(c), False)
    return c.n >= 26 and len(_simple(c)) == c.n and all(len(a) == 2 for a in adj) and len(c.reach(c.ties, False)[0]) == c.n


@cause
def edit_of_nothing(c) -> bool:
    """The null graph: the edit distance is 3 where the script's edge to node -1 brings that node, 2 where not."""
    return c.n == 0 and sorted(c.flat(c.t) + c.flat(c.o)) == [2, 3]


# ------------------------------------------------------------ both values from the graph

@cause
def zero_ties_in_effective_size(c) -> bool:
    """Burt's effective size on the summed strengths: each side's is the one that counts a contact of strength 0,
    or the one that does not."""
    z = [[0.0] * c.n for _ in range(c.n)]
    linked = c.nbrs(c.ties, False)
    for u, v, w in c.ties:
        z[u][v] += w * (1 if c.directed else 2)
        z[v][u] += w * (1 if c.directed else 2)

    def size(i, contacts):
        if not contacts:
            return math.nan
        total, es = math.fsum(z[i]), 0.0
        for j in contacts:
            top = max((z[j][k] for k in range(c.n) if k != j), default=0.0)
            es += 1 - (math.fsum(z[i][q] / total * z[j][q] / top for q in contacts if q != j) if top and total else 0.0)
        return es
    every = [size(i, sorted(linked[i])) for i in range(c.n)]
    real = [size(i, [j for j in sorted(linked[i]) if z[i][j]]) for i in range(c.n)]
    return bool(c.zero) and all(_is(c, every, s) or _is(c, real, s) for s in (c.t, c.o))


def _backbone(c, edges, model) -> dict:
    """Edge -> its p-value under the disparity filter or LANS over `edges`, the smaller of its two ends'."""
    ends: dict = defaultdict(list)
    for u, v, w in edges:
        for end in ((u, "out"), (v, "in" if c.directed else "out")):
            ends[end].append(w)
    out = {}
    for u, v, w in edges:
        best = 1.0
        for ws in (ends[(u, "out")], ends[(v, "in" if c.directed else "out")]):
            if model == "lans":
                best = min(best, sum(x > w for x in ws) / len(ws))
            elif len(ws) > 1 and math.fsum(ws) > 0:
                best = min(best, (1 - w / math.fsum(ws)) ** (len(ws) - 1))
        out[(u, v, w)] = best
    return out


@cause
def zero_ties_not_tested(c) -> bool:
    """Backbone p-values (or p < 0.2): the tool's are those of the network without its ties of weight 0, which
    have none, the other side's those of all ties."""
    if not c.zero:
        return False
    for model in ("disparity", "lans"):
        some, every = _backbone(c, [e for e in c.ties if e[2] != 0], model), _backbone(c, c.ties, model)
        a, b = [[p.get(e, math.nan) if e[0] != e[1] else math.nan for e in c.edges] for p in (some, every)]
        if _is(c, a) and _is(c, b, c.o):
            return True
        if _is(c, [float(x < 0.2 - 1e-12) for x in a]) and _is(c, [float(x < 0.2 - 1e-12) for x in b], c.o):
            return True
    return False


def _current_flow(n, edges):
    """Current-flow betweenness (not scaled, ends left out) of a connected network of unit resistors."""
    import numpy as np
    g = np.zeros((n, n))
    for u, v in edges:
        g[u, v] += 1
        g[v, u] += 1
    ones = np.full((n, n), 1.0 / n)
    inv = np.linalg.inv(np.diag(g.sum(1)) - g + ones) - ones
    out = np.zeros(n)
    for s in range(n):
        for t in range(s + 1, n):
            p = inv[:, s] - inv[:, t]
            through = 0.5 * (g * np.abs(p[:, None] - p[None, :])).sum(1)
            through[[s, t]] = 0
            out += through
    return out.tolist()


@cause
def parallel_edges_collapsed(c) -> bool:
    """Current-flow betweenness: the tool's is that of the network with each pair tied once, the other side's
    counts every parallel edge (nodes with a loop, which NetworkX treats its own way, may be above it)."""
    if not _parallel(c) or c.n < 3 or len(c.reach(c.ties)[0]) < c.n:
        return False
    loops = {u for u, v, _w in c.edges if u == v}
    want, got = _current_flow(c.n, [e[:2] for e in c.ties]), c.flat(c.o)
    return _is(c, _current_flow(c.n, _simple(c))) and len(got) == c.n and all(
        abs(x - y) <= 1e-9 * max(1.0, abs(y)) or v in loops and x > y for v, (x, y) in enumerate(zip(got, want)))


@cause
def loops_only_add(c) -> bool:
    """Per node: only nodes with a loop differ, and the tool's value is the larger there."""
    a, b = c.flat(c.t), c.flat(c.o)
    return loop_node_rows(c) and all(x >= y - 1e-9 * max(1.0, abs(y)) for x, y in zip(a, b))


def _communicability(n, edges):
    """Communicability betweenness of the network without weights."""
    import numpy as np
    a = np.zeros((n, n))
    for u, v in edges:
        a[u, v] = a[v, u] = 1

    def walks(m):
        x, q = np.linalg.eigh(m)
        return (q * np.exp(x)) @ q.T
    whole, linked, out = walks(a), np.zeros((n, n), dtype=bool), []
    for v, reached in enumerate(Case(n, [(u, v, 1) for u, v in edges], False, [], []).reach([(u, v) for u, v in edges])):
        linked[v, sorted(reached)] = True
    for r in range(n):
        b = a.copy()
        b[r, :] = b[:, r] = 0
        part = linked & ~np.eye(n, dtype=bool)
        part[r, :] = part[:, r] = False
        out.append(float(((whole - walks(b))[part] / whole[part]).sum()) / ((n - 1) ** 2 - (n - 1) if n > 2 else 1))
    return out


@cause
def zero_ties_not_communicating(c) -> bool:
    """Communicability betweenness: the tool's is that of the network without its edges (loops too) of weight 0,
    the other side's that of all of them (to six digits). Where the lost edges part two nodes, the tool divides 0 by
    0 for them: nan at every node but the two themselves."""
    left = [e[:2] for e in c.edges if e[2] != 0]
    if len(left) == len(c.edges) or len(c.t) != c.n or len(c.o) != c.n:
        return False
    apart = [set(range(c.n)) - {v} - set(r) for v, r in enumerate(Case(c.n, [(*e, 1) for e in left], False, [], []).reach(left))]
    # nan at r: two nodes other than r that no walk joins
    lost = [any(p != r and apart[p] - {r} for p in range(c.n)) for r in range(c.n)]
    return all(x != x if gone else abs(x - y) <= 1e-6
               for x, y, gone in zip(c.flat(c.t), _communicability(c.n, left), lost)) and \
        all(abs(x - y) <= 1e-6 for x, y in zip(c.flat(c.o), _communicability(c.n, [e[:2] for e in c.edges])))


def _path_betweenness(c, own_predecessor):
    """Weighted betweenness by Brandes's count, edges in the order given. With `own_predecessor` a loop of
    length 0 doubles its node's paths and makes the node its own predecessor, as in NetworkX."""
    import heapq
    adj: list[dict] = [{} for _ in range(c.n)]
    for u, v, w in c.edges if own_predecessor else c.ties:
        adj[u][v] = w
        if not c.directed:
            adj[v][u] = w
    out = [0.0] * c.n
    for s in range(c.n):
        order, pred, paths = [], [[] for _ in range(c.n)], [0.0] * c.n
        paths[s] = 1.0
        done, seen, heap, k = set(), {s: 0.0}, [(0.0, 0, s, s)], 0
        while heap:
            d, _k, p, v = heapq.heappop(heap)
            if v in done:
                continue
            paths[v] += paths[p]
            order.append(v)
            done.add(v)
            for x, w in adj[v].items():
                if x not in done and (x not in seen or d + w < seen[x]):
                    seen[x] = d + w
                    k += 1
                    heapq.heappush(heap, (d + w, k, v, x))
                    paths[x], pred[x] = 0.0, [v]
                elif d + w == seen[x]:
                    paths[x] += paths[v]
                    pred[x].append(v)
        gain = [0.0] * c.n
        for v in reversed(order):
            for p in pred[v]:
                gain[p] += paths[p] * (1 + gain[v]) / paths[v]
            if v != s:
                out[v] += gain[v]
    return out if c.directed else [x / 2 for x in out]


@cause
def loop_among_predecessors(c) -> bool:
    """Weighted betweenness: the tool's is the count in which a loop of length 0 makes its node its own
    predecessor, the other side's that without loops."""
    return zero_length_loop(c) and _is(c, _path_betweenness(c, True)) and _is(c, _path_betweenness(c, False), c.o)


def _informants(x, p):
    """One step of the informant model (reports x, informants by dyads; p the chance that each dyad is tied): the
    log-probabilities of the reports with the dyad tied and not."""
    import numpy as np
    eps = 1e-12
    h = np.clip((x * p).sum(1) / max(p.sum(), eps), eps, 1 - eps)
    f = np.clip((x * (1 - p)).sum(1) / max((1 - p).sum(), eps), eps, 1 - eps)
    q = min(max(p.mean(), eps), 1 - eps)
    return (np.log(q) + (x * np.log(h)[:, None] + (1 - x) * np.log(1 - h)[:, None]).sum(0),
            np.log(1 - q) + (x * np.log(f)[:, None] + (1 - x) * np.log(1 - f)[:, None]).sum(0))


@cause
def two_consensus_fits(c) -> bool:
    """The other side's structure is where the informant model's EM leads from the shares of the reports of the
    harness (informant k turns the dyads with (i + 2 j + 3 k) % 5 = 0, i + j + 3 k undirected); the tool's is
    another fixed point of the same step, the majority of the reports but for at most two cells, and without a tie
    only if that, or the network, has none."""
    import numpy as np
    if len(c.t) != c.n or len(c.o) != c.n or c.n < 2 or any(len(r) != c.n for r in c.t + c.o):
        return False
    a = np.zeros((c.n, c.n), dtype=int)
    for u, v, _w in c.ties:
        a[u, v] = 1
        if not c.directed:
            a[v, u] = 1
    i, j = np.indices((c.n, c.n))
    off = i != j
    x = np.array([(a ^ (((i + (2 if c.directed else 1) * j + 3 * k) % 5 == 0) & off))[off] for k in range(c.n)], dtype=float)
    p, last = x.mean(0), None
    for _ in range(10000):
        one, none = _informants(x, p)
        p, last = 1 / (1 + np.exp(np.clip(none - one, -700, 700))), p
        if np.abs(p - last).max() < 1e-12:
            break
    t, o, most = np.array(c.t), np.array(c.o), x.mean(0) > 0.5
    if t.trace() or o.trace() or not ((p > 0.5) == (o[off] == 1)).all():
        return False
    one, none = _informants(x, t[off])
    return bool(((one > none) == (t[off] == 1)).all()) and (bool(t.any() == most.any()) or not c.ties) \
        and int((t[off] != most).sum()) <= 2


@cause
def seed_laws_near(c) -> bool:
    """Two libraries' samples of (modularity, number of groups): at equal ranks at most 0.082 of modularity and
    three groups apart, the farthest any two seeds were on 121 samples of random graphs and the corpus; and every
    number of groups one a partition of the nodes has."""
    if not c.t or len(c.t) != len(c.o) or any(len(r) != 2 or r[1] != r[1] // 1 or not 1 <= r[1] <= c.n for r in c.t + c.o):
        return False
    return all(abs(x - y) <= most for k, most in ((0, 0.0821), (1, 3))
               for x, y in zip(sorted(r[k] for r in c.t), sorted(r[k] for r in c.o)))


@cause
def few_relabelings(c) -> bool:
    """At most five nodes: 120 relabelings or fewer, so that the ones that tie with the observed statistic, or
    leave the regression without an estimate, are a visible share of them."""
    return 2 <= c.n <= 5


@lru_cache(maxsize=256)
def _lost_ties(n: int, directed: bool, edges: tuple) -> bool:
    """Whether shortest paths under the lengths 1 / w tie otherwise in double precision than exactly: from
    some source the arcs (u, v) with d(u) + 1 / w = d(v), d the sums a Dijkstra search forms from the source
    on, are not the arcs that satisfy it in rational arithmetic. A tool that compares lengths with == then drops
    a path (1/3 + 1/6 against 1/2) or adds one; without it, it counts the exact paths. Edges of weight 0 are
    no ties and loops lie on no path; a negative weight has no such length (False)."""
    import heapq
    if any(w < 0 for *_e, w in edges):
        return False
    edges = [(u, v, w) for u, v, w in edges if u != v and w > 0]
    exact = {w: 1 / Fraction(w) for *_e, w in edges}
    # multiples of one power of two whose sums fit 53 bits add without rounding: nothing is lost
    grid = max((x.denominator for x in exact.values()), default=1)
    if all(x.denominator & (x.denominator - 1) == 0 for x in exact.values()) \
            and n * max(exact.values(), default=0) * grid < 2 ** 53:
        return False
    # lengths as whole numbers of a common unit, where that unit is not absurdly small
    unit = math.lcm(*(x.denominator for x in exact.values()))
    if unit.bit_length() < 2000:
        exact = {w: int(x * unit) for w, x in exact.items()}
    adj: list[list] = [[] for _ in range(n)]
    for u, v, w in edges:
        adj[u].append((v, (1 / w, exact[w])))
        if not directed:
            adj[v].append((u, (1 / w, exact[w])))

    def distances(s: int, k: int) -> dict:
        d = {s: 0 if k else 0.0}
        heap = [(d[s], s)]
        while heap:
            x, u = heapq.heappop(heap)
            if x > d[u]:
                continue
            for v, length in adj[u]:
                y = x + length[k]
                if v not in d or y < d[v]:
                    d[v] = y
                    heapq.heappush(heap, (y, v))
        return d

    def lost(s: int) -> bool:
        d = distances(s, 0)
        # both sets of tight arcs lie among the arcs within rounding of a tie; one such arc a node is no tie
        near = [(u, v, length) for u in d for v, length in adj[u] if d[u] + length[0] <= d[v] * (1 + 1e-9)]
        if len({v for _u, v, _l in near}) == len(near):
            return False
        x = distances(s, 1)
        return any((d[u] + length[0] == d[v]) != (x[u] + length[1] == x[v]) for u, v, length in near)
    return any(lost(s) for s in range(n))


@cause
def lost_ties(c) -> bool:
    """A tie of path lengths 1 / w that double precision loses, on some shortest path (_lost_ties)."""
    return _lost_ties(c.n, c.directed, tuple(c.edges))


@cause
def subset_value_missing(c) -> bool:
    """An arc leaves an even node for a node whose value, (7 v) % 5, no even node has (the node set and the
    values of the assort_*_subset entries): the arc NetworkX drops (F133). From 9 nodes on the even nodes have
    all five values."""
    held = {(7 * v) % 5 for v in range(0, c.n, 2)}
    arcs = [(u, v) for u, v, _w in c.edges] + ([] if c.directed else [(v, u) for u, v, _w in c.edges])
    return any(u % 2 == 0 and (7 * v) % 5 not in held for u, v in arcs)


@cause
def period_iterate(c) -> bool:
    """The digraph's cycle lengths share a divisor, the other side's value is its Perron vector (unit length,
    nonnegative), and the tool's is the iterate x <- A x from the uniform vector that an iteration of 100,000
    steps stops at (or one step to either side), which alternates."""
    import numpy as np
    if not c.directed or len(c.t) != c.n or len(c.o) != c.n or any(len(r) != 1 for r in c.t + c.o):
        return False
    a = np.zeros((c.n, c.n))
    for u, v, _w in c.ties:
        a[u, v] = 1.0
    t, o = (np.array([r[0] for r in s]) for s in (c.t, c.o))
    if not (np.isfinite(t).all() and np.isfinite(o).all()) or o.min() < -1e-9 or abs(np.linalg.norm(o) - 1) > 1e-6:
        return False
    if np.abs(a @ o - (o @ a @ o) * o).max() > 1e-6 * max(1.0, a.sum(axis=1).max()):
        return False
    power, x, k = a, np.ones(c.n), 99_999          # A^k by squaring, scaled as it goes
    while k:
        if k % 2:
            x = power @ x
            if not x.max() > 0:
                return False
            x /= x.max()
        k //= 2
        power = power @ power
        power /= max(power.max(), 1e-300)
    steps = [x, a @ x, a @ (a @ x)]
    return min(np.abs(y / np.linalg.norm(y) - t).max() for y in steps) <= 1e-6


# ------------------------------------------------------------ bounds computed from the graph

def communicability_rounding(n: int, directed: bool, edges: list[tuple[int, int, float]]) -> float:
    """How far communicability betweenness computed from two matrix exponentials in double precision may lie
    from its exact value on any node, infinite where nothing holds it.

    The measure averages 1 - H_pq / G_pq over the pairs, G = e^A and H the same without the node's edges. The
    exponential of a symmetric A has condition number ||A||_2 in the 2-norm (Higham 2008, Functions of
    Matrices, chapter 10), so a backward stable method leaves eta = n u max(1, ||A||_2) ||e^A||_2 on every element
    of either (||H|| <= ||G||), and the term of a pair moves by at most 2 eta / (G_pq - eta). Where eta reaches
    G_pq, which falls like 1 / d! with the distance d, the tool divides one rounding error by another: its
    value can be anything. G is summed here as a series of non-negative terms, each element accurate."""
    import numpy as np
    a = np.zeros((n, n))
    for u, v, _w in edges:
        if u != v:
            a[u, v] = a[v, u] = 1.0
    if n < 3 or not a.any():
        return 0.0
    norm = float(np.linalg.norm(a, 2))
    if norm > 700:
        return float("inf")         # e^A overflows
    eta = n * 2.0 ** -53 * max(1.0, norm) * math.exp(norm)      # ||e^A||_2 = e^||A||_2: A has no negative element
    joined = a > 0
    while True:
        wider = joined | (joined.astype(float) @ joined > 0)
        if (wider == joined).all():
            break
        joined = wider
    np.fill_diagonal(joined, False)
    g, term, k = np.eye(n), np.eye(n), 0
    while (joined & (g == 0)).any() or (term > 2.0 ** -53 * g).any():
        k += 1
        term = term @ a / k
        g += term
        # the terms left add at most norm^(k + 1) / (k + 1)! (1 + norm / (k + 2) + ...) to any element
        if k > 2 * norm and (joined & (g == 0)).any() and \
                math.exp((k + 1) * math.log(norm) - math.lgamma(k + 2)) * 2 <= eta:
            return float("inf")
    pairs = g[joined]
    if pairs.min() <= eta:
        return float("inf")
    return float((2 * eta / (pairs - eta)).sum()) / ((n - 1) * (n - 2))


def _digits_lost(kind, fn):
    """The conditioned bound `kind` (fuzz/compare.py) without its cap, where the cap refuses it: the largest element.
    0 where the graph is well enough conditioned for the comparison itself to allow the rounding, or too badly for
    any bound."""
    def bound(n: int, directed: bool, edges) -> float:
        from fuzz import compare
        params = {"fn": fn, "weighted": True}
        if compare.conditioned_bound(kind, n, edges, directed, params) is not None:
            return 0.0
        b = compare.conditioned_bound(kind, n, edges, directed, params, cap=math.inf)
        return max((float(x) for r in b or [] for x in (r if isinstance(r, tuple) else (r,))), default=0.0)
    return bound


def paths_listed_again(n: int, directed: bool, edges) -> float:
    """Half the most entries NetworkX's all_shortest_paths repeats for a node (`within` allows twice the bound)."""
    listed = _paths_listed(n, directed, tuple((int(u), int(v), float(w)) for u, v, w in edges))
    return max((entries - paths for paths, entries in listed or []), default=0) / 2


def chained_root(n: int, directed: bool, edges) -> float:
    """Where the leading eigenvalue is shared by k parts of the digraph in a chain (_chained_root), the most an
    element (largest 1) moves when every element of the matrix is raised by the backward error e = n u ||A|| of a
    correct solver: raising them all moves the leading root further than any error of that size (Perron-Frobenius).
    It is measured at e' = 1e-8, where double precision resolves it, and grows as e^(1/k)."""
    import numpy as np
    from fuzz import compare
    if not directed or not 1 < n <= 400:
        return 0.0
    m = _matrix(Case(n, edges, directed, [], []), False)
    k = _chained_root(m) if (m >= 0).all() else 0
    if not k:
        return 0.0

    def lead(a):
        vals, vecs = np.linalg.eig(a)
        x = np.abs(vecs[:, int(np.argmax(vals.real))].real)
        return x / x.max()
    e, shift = compare.tau(n) * float(np.linalg.norm(m, 2)), 1e-8
    near, far = lead(m.T + shift / 2 ** k), lead(m.T + shift)
    # an element grows as (1 + c e^(1/k)): twice the difference of the two is the whole of it
    return float(2 * np.abs(far - near).max() * (e / shift) ** (1 / k))


def shifted_weight_digits(n: int, directed: bool, edges) -> float:
    """What NetworkX's shift of the weights can cost a branching (F270): it replaces w by s - w, s = 2 max - min + 1,
    or by w + 1 + max - 2 min, and takes the shift off again in the result. Each of the two roundings is at most u
    times the largest shifted weight x = 2 (max - min) + 1 + max |w|, on each of at most n - 1 arcs; and the branching
    taken is the best one for weights moved by the first, so at most 2 (n - 1) u x from the best."""
    ws = [w for *_e, w in edges]
    if n < 2 or not ws or not all(map(math.isfinite, ws)):
        return 0.0
    return 3 * (n - 1) * 2.0 ** -53 * (2 * (max(ws) - min(ws)) + 1 + max(map(abs, ws)))


# `within = {derived = NAME}`: the largest error of one side, computed from the graph alone
DERIVED = {"paths_listed_again": paths_listed_again,
           "communicability_rounding": communicability_rounding,
           "chained_root": chained_root,
           "shifted_weight_digits": shifted_weight_digits,
           "current_flow_digits": _digits_lost("current_flow", "cx_current_flow"),
           "current_flow_closeness_digits": _digits_lost("closeness", "cx_current_flow_closeness"),
           "information_digits": _digits_lost("closeness", "information_centrality"),
           "resistance_digits": _digits_lost("resistance", "cx_resistance"),
           "effective_resistance_digits": _digits_lost("kirchhoff", "cx_effective_resistance"),
           "second_order_digits": _digits_lost("second_order", "cx_second_order")}


@lru_cache(maxsize=256)
def _derived(name: str, n: int, directed: bool, edges: tuple) -> float:
    return DERIVED[name](n, directed, edges)


def derived(name: str, n: int, edges, directed: bool) -> float:
    """The bound DERIVED[name] gives on the graph, computed once a graph."""
    return _derived(name, n, directed, tuple(edges))
