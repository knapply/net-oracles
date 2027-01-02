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

Where the input of a rule comes from: c.edges, the network's own edges, and what the measure and the tool's
documentation say of parallel edges and loops. Never from a script of harness/oracles, called or copied: a rule that
repeats what a script did to the network cannot see that the script was wrong, and puts its mistake down to the tool
(sna's load was given the last of parallel lengths, and the rule copied that). fuzz/tests/test_tool_inputs.py holds it.
"""
from __future__ import annotations

import hashlib
import heapq
import itertools
import math
from collections import Counter, defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction
from functools import cached_property, lru_cache, reduce, wraps
from operator import add

CAUSES: dict = {}
# How far a rule holds the side that the key does not blame. BOTH: to its one right value. DEFINED: where the method has more
# than one right answer, to all that it asks of an answer, checked in full. PART: to something less, so that a wrong answer there may pass.
# A rule other_is_* is of the first kind unless it is marked as another; of any other rule nothing is taken for granted (computes_other).
BOTH: set[str] = set()
DEFINED: set[str] = set()
PART: set[str] = set()
# Of these, the rules that hold a sample of the Leiden method by its rows alone, (quality, number of groups): such a row is one that a
# stable division has, and the library may have returned another division with it (fuzz/leiden_runs.py unseen, with the rates measured).
# fuzz/triage.py asks a third side beside them, for a key of any side too, and leaves the pair open where there is none.
ROWS: set[str] = set()
ONE_ITERATION = "networkx"          # it ends after one iteration, and is no witness that another library's divisions are stable


def cause(fn):
    CAUSES[fn.__name__] = fn
    return fn


def both(fn):
    """A cause that works out the right value from the network as well and holds the other side to it, beside the tool's own
    wrong one. Where no third side has a value this is what one would have said (fuzz/triage.py blame): no key needs to name
    the pair in `alone` for it. scripts/key_teeth.py plants errors on the other side of the bare pair."""
    BOTH.add(fn.__name__)
    return cause(fn)


def defined(fn):
    """As `both`, where the method leaves more than one answer right (which of the tied edges goes first, which vector of a leading
    space, at which stable division a seed ends): the other side is held to all that the method asks of an answer. A third side is
    held to no more, so one that differs from it says nothing against it."""
    DEFINED.add(fn.__name__)
    return cause(fn)


def in_part(fn):
    """A cause that looks at the other side as well but does not settle it: a wrong answer there may pass. A key with it needs a third side to
    bear it out, and one that agrees with the blamed tool contradicts it (fuzz/triage.py blame)."""
    PART.add(fn.__name__)
    return cause(fn)


def by_rows(fn):
    """As `in_part`, of rows (ROWS)."""
    ROWS.add(fn.__name__)
    return in_part(fn)


def held_by_rows(names) -> bool:
    """Whether a key's causes hold a side by the rows of its sample and by nothing more."""
    return any(c in ROWS for c in names) and not computes_other(names)


def computes_other(names) -> bool:
    """Whether one of a key's causes holds the other side to a right answer (`both`, `defined`, or other_is_* by its name), and may so
    stand in for a third side."""
    return any(c in BOTH or c in DEFINED or c.startswith("other_is_") and c not in PART for c in names)


def per_graph(fn):
    """The function's value for the last graphs and arguments it was asked about (a Case and hashable arguments)."""
    seen: dict = {}

    @wraps(fn)
    def ask(c, *args):
        key = (c.n, c.directed, tuple(c.edges), *args)
        if key not in seen:
            if len(seen) >= 16:
                seen.pop(next(iter(seen)))
            seen[key] = fn(c, *args)
        return seen[key]
    return ask


class Case:
    """One graph and the two values of a pair on it."""

    def __init__(self, n, edges, directed, t, o, rel=0.0, abs_=0.0, room=0.0):
        self.n, self.directed = n, directed
        self.edges = [(int(u), int(v), float(w)) for u, v, w in edges]
        self._t = [x if isinstance(x, tuple) else (x,) for x in t]
        self._o = [x if isinstance(x, tuple) else (x,) for x in o]
        self.rel, self.abs = rel, abs_
        self.room = room        # how far the other side may lie from the right value: 0 but for a tool that keys hold to a bound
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


def holds(name: str, n, edges, directed, t, o, rel=0.0, abs_=0.0, room=0.0) -> bool:
    """Whether the cause `name` holds; a value of another shape than the rule reads is not the defect's."""
    try:
        return bool(CAUSES[name](Case(n, edges, directed, t, o, rel, abs_, room)))
    except (IndexError, ValueError, OverflowError):
        return False


# ------------------------------------------------------------ no ties, weights that cancel

@cause
def no_ties(c) -> bool:
    """No edge but loops."""
    return not c.ties


@cause
def nobody_reached(c) -> bool:
    """No edge but loops, where a group reaches itself alone: the other side has the group's share of the nodes,
    of each node (one value a node) or of two."""
    return not c.ties and all(abs(y - (1 if len(c.o) == c.n else min(2, c.n)) / c.n) <= 1e-12 for y in c.flat(c.o))


@cause
def nobody_joined(c) -> bool:
    """No edge but loops, and the other side leaves every node a group of its own."""
    return not c.ties and len(c.o) == len(set(c.o)) == c.n


@cause
def total_weight_zero(c) -> bool:
    """The weights add to 0: a modularity is 0/0."""
    ws = [w for *_e, w in c.edges]
    return abs(math.fsum(ws)) <= 1e-12 * math.fsum(abs(w) for w in ws)


def _louvain_ends(c) -> list[float] | None:
    """The modularities at which a run of the Louvain method with the weights may end on a network of at most 7 nodes without directions: of
    the divisions in which no two groups joined gain more than 1e-7 (NetworkX's threshold), since a run ends on a level where no
    group moves to another. None for other networks and above 8 values."""
    from runner import optima
    ties = [(u, v, Fraction(w)) for u, v, w in c.edges]
    m = sum(w for *_e, w in ties)
    if c.directed or not 0 < c.n <= 7 or min((w for *_e, w in ties), default=0) < 0 or not m:
        return None
    ends = set()
    for g in optima.partitions(c.n):
        inside, degree = defaultdict(Fraction), defaultdict(Fraction)
        for u, v, w in ties:
            inside[tuple(sorted((g[u], g[v])))] += w / m
            degree[g[u]] += w / (2 * m)
            degree[g[v]] += w / (2 * m)
        if all(a == b or x - 2 * degree[a] * degree[b] <= Fraction(1, 10 ** 7) for (a, b), x in inside.items()):
            ends.add(sum(x for (a, b), x in inside.items() if a == b) - sum(d * d for d in degree.values()))
    return sorted(map(float, ends)) if len(ends) <= 8 else None


@both
def means_of_twenty_louvain_runs(c) -> bool:
    """Each side's value is a mean of 20 modularities at which a run of the Louvain method may end (_louvain_ends), to 1e-11: the runs
    of one side met another end more often than those of the other. A mean no higher than half way from the lowest end to the highest is
    reported: twenty runs of which most stop at a poor division are no accident of the draw."""
    ends = _louvain_ends(c)
    if ends is None or len(ends) < 2 or len(c.t) != 1 or len(c.o) != 1:
        return False
    sums = [math.fsum(x) / 20 for x in itertools.combinations_with_replacement(ends, 20)]
    half = (ends[0] + ends[-1]) / 2
    return all(len(v) == 1 and v[0] > half + 1e-11 and any(abs(v[0] - x) <= 1e-11 for x in sums) for v in (c.t[0], c.o[0]))


@cause
def fewer_than_three_nodes(c) -> bool:
    """A census of triads on a network without a triad."""
    return c.n < 3


@cause
def modularity_over_zero(c) -> bool:
    """The weights add to 0 (total_weight_zero), and each cell of the tool's matrix is a - k_i k_j / 0 in floating point:
    infinite, against the sign of the product of the two strengths, or NaN where the product is 0. Where a product is
    within the rounding of the sums its sign is not known, and any of the three passes."""
    import numpy as np
    t = c.flat(c.t)
    if not total_weight_zero(c) or len(t) != c.n ** 2 or any(map(math.isfinite, t)):
        return False
    a = _matrix(c, True)
    out, into, size = a.sum(axis=1), a.sum(axis=0), 1e-12 * np.abs(a).sum()
    for x, (i, j) in zip(t, itertools.product(range(c.n), repeat=2)):
        if min(abs(out[i]), abs(into[j])) > size and x != -math.copysign(math.inf, out[i] * into[j]) \
                or 0 in (out[i], into[j]) and not math.isnan(x):
            return False
    return True


def _hits_stopped(c, weights, scale) -> bool:
    """`scale`: what a vector is divided by, its largest element or its sum."""
    import numpy as np
    from runner import hits_spectrum
    if len(c.t) != 2 * c.n or len(c.o) != 2 * c.n or c.n < 2:
        return False
    a = hits_spectrum.hits_matrix(c.n, c.directed, [(u, v) for u, v, _w in c.edges], "once", weights)
    s = np.linalg.svd(a, compute_uv=False)
    r = s[0] ** 2 * 1e-8 / math.sqrt(1 - 1e-8) + 4 * c.n * 2.0 ** -53 * np.abs(a).sum(axis=0).max() * np.abs(a).sum(axis=1).max()
    if not s[0] ** 2 - s[1] ** 2 <= 2 * r:
        return False
    o = np.array(c.flat(c.o))
    for m, y in ((a @ a.T, o[:c.n]), (a.T @ a, o[c.n:])):
        if not np.isfinite(y).all() or abs(scale(y) - 1) > 1e-12 or np.abs(m @ y - s[0] ** 2 * y).max() > 1e-14 * c.n * s[0] ** 2 * y.max():
            return False
    h = np.full(c.n, 1 / c.n)
    for _step in range(100):
        last, x = h, h @ a
        h = a @ x
        if not h.max() > 0:
            return False
        h = h / h.max()
        if np.abs(h - last).sum() < 1e-8:
            got, t = np.concatenate([h / scale(h), x / scale(x)]), np.array(c.flat(c.t))
            return bool(np.abs(got - t).max() <= 1e-10 * got.max())
    return False


@cause
def hits_stopped_between(c) -> bool:
    """NetworkX's hits, raw, with weights: its rule (a step below 1e-8 in the 1-norm) stops within sigma_1^2 1e-8 of an
    eigenvector, no less than half the gap between the squares of the two leading singular values, so the vector it returns is
    still a mixture of the two. The tool's vectors are where that iteration, run here from the uniform vector, stops; the
    other side's are eigenvectors of sigma_1^2."""
    return _hits_stopped(c, [w for *_e, w in c.edges], lambda x: x.max())


@cause
def hits_stopped_between_sums(c) -> bool:
    """As hits_stopped_between, without the weights, each vector divided by its sum."""
    return _hits_stopped(c, None, lambda x: x.sum())


# ------------------------------------------------------------ ties of weight 0

@cause
def few_scores_above_zero(c) -> bool:
    """At most half of the scores are not 0: a vector whose sign is taken by counting entries can then be turned
    the wrong way (F120). The tool then clips every one of those scores to 0 and scales the residue left on the
    others to sum 1. The other side is held to the hub or authority vector itself: it lies in the leading singular
    subspace of the matrix to 1e-9, and a score of 0 may be a rounding below 0 in it (graph-tool's -7e-17), n u at most. The scores are those of one block of the hub-authority graph that holds the
    leading singular value; the residue is a product of the matrix and so lies only on nodes with an arc out (hubs)
    or in (authorities), those of the other blocks. It is the sign with more entries that is kept, so it has at least
    as many entries above 0 as there are true scores."""
    from runner import hits_spectrum
    o, t = c.flat(c.o), c.flat(c.t)
    if not o or len(t) != len(o) or len(o) != c.n or not all(map(math.isfinite, o + t)) or min(o) < -c.n * 2.0 ** -53 or min(t) < 0 \
            or not any(o) or abs(math.fsum(t) - 1) > 1e-9:
        return False
    sp = hits_spectrum.classify(hits_spectrum.hits_matrix(c.n, c.directed, [(u, v) for u, v, _w in c.edges], "once"))
    for which in ("hubs", "authorities"):
        if not hits_spectrum.subspace_check(sp, o, which, "sum", 0.0, 1e-9)[0] \
                or hits_spectrum.subspace_check(sp, t, which, "sum", 0.0, 1e-6)[0]:
            continue                # with several leading blocks the tool's vector may be another right answer
        sides = [set(b.rows if which == "hubs" else b.cols) for b in sp.blocks]
        for k in {i for i, _k in sp.cluster}:
            rest = set().union(*(x for i, x in enumerate(sides) if i != k))
            if len(sides[k]) <= sum(x > 0 for x in t) and all(x <= 1e-12 for i, x in enumerate(t) if i not in rest):
                return True
    return False


@cause
def zero_loop_rows(c) -> bool:
    """Per edge: only the loops of weight 0 differ, where the tool has the count of its search, which follows such a loop
    from its node to itself (_path_betweenness), and the other side 0."""
    loops = {i for i, (u, v, w) in enumerate(c.edges) if u == v and w == 0}
    if not c.rows(loops):
        return False
    want = _path_betweenness(c, True, True)
    return all(_is(c, [want[i]], [c.t[i]]) and c.o[i] == (0.0,) for i in loops if i < len(c.t))


def _constraints(c) -> tuple:
    """Burt's constraint on the summed strengths, over the contacts of strength 0 as well and without them (a node of
    no strength has none)."""
    z = [[0.0] * c.n for _ in range(c.n)]
    linked = c.nbrs(c.ties, False)
    for u, v, w in c.ties:
        z[u][v] += w * (1 if c.directed else 2)
        z[v][u] += w * (1 if c.directed else 2)
    sums = [math.fsum(r) for r in z]
    p = [[x / s if s else 0.0 for x in r] for r, s in zip(z, sums)]

    def over(i, real):
        return math.fsum((p[i][j] + math.fsum(p[i][q] * p[q][j] for q in linked[i] if q != j)) ** 2
                         for j in linked[i] if not real or z[i][j])
    every, real = ([over(i, k) if sums[i] else math.nan for i in range(c.n)] for k in (False, True))
    return every, real


@cause
def zero_ties_in_constraint(c) -> bool:
    """Burt's constraint (_constraints): each side's is the one that sums over the contacts of strength 0 as well, or
    the one that does not."""
    every, real = _constraints(c)
    return bool(c.zero) and all(_is(c, every, s) or _is(c, real, s) for s in (c.t, c.o))


@cause
def empty_contact_rows(c) -> bool:
    """Per node: a node q tied only by ties of weight 0 has no proportion p_qj = 0/0 to give. Burt's constraint of i takes
    p_iq p_qj for each two contacts q and j of i that have a tie: there, and at no other node with a value, the tool has
    no number. Everywhere else both sides give the constraint, over the contacts of strength 0 as well or without them
    (_constraints)."""
    alone = {x for x in range(c.n) if any(x in e[:2] for e in c.ties) and all(w == 0 for u, v, w in c.ties if x in (u, v))}
    near = {x: {b for u, v, _w in c.ties for a, b in ((u, v), (v, u)) if a == x != b} for x in range(c.n)}
    beside = {i for i in range(c.n) if any(near[q] & near[i] for q in near[i] & alone)}
    if not beside or len(c.t) != c.n:
        return False
    every, real = _constraints(c)
    given = [[math.nan if i in beside or i in alone else x for i, x in enumerate(r)] for r in (every, real)]
    return any(_is(c, r, c.t) for r in given) and any(_is(c, r, c.o) for r in (every, real))


@cause
def zero_tie_reach_rows(c) -> bool:
    """Closeness (nodes reached / sum of the distances to them, lengths 1 / w): the other side's leaves the ties of weight 0 out (no
    value where nobody is reached), the tool's is the same but for the nodes that reach somebody through such
    ties alone, which it gives 0 (a node at infinite distance makes the sum infinite)."""
    a, b = c.reach(c.ties), c.reach([e for e in c.ties if e[2] != 0])
    far = {v for v in range(c.n) if a[v] != b[v]}
    if not c.rows(far) or any(c.t[i] != (0.0,) for i in far):
        return False
    d = _shortest(Case(c.n, [(u, v, 1 / w) for u, v, w in c.ties if w], c.directed, [], []))
    near = [[x for j, x in enumerate(d[i]) if j != i and x < math.inf] for i in sorted(far)]
    return _is(c, [len(x) / math.fsum(x) if x else math.nan for x in near], [c.o[i] for i in sorted(far)])


@cause
def zero_tie_joins(c) -> bool:
    """Ties of weight 0 alone join nodes that have no path without them."""
    return bool(c.zero) and c.reach(c.ties) != c.reach([e for e in c.ties if e[2] != 0])


@cause
def zero_tie_no_conductance(c) -> bool:
    """zero_tie_joins, and the tool's closenesses are what solving with the singular Laplacian leaves: a pivot between two
    parts is a rounding of 0, at most 4 n u times the weights' sum, and every closeness, one over resistances, no more."""
    size = 4 * c.n * 2.0 ** -52 * math.fsum(w for *_e, w in c.edges)
    return zero_tie_joins(c) and all(abs(x) <= size for x in c.flat(c.t))


@cause
def zero_tie_no_return(c) -> bool:
    """zero_tie_joins, and the tool's values are what solving for the return times across two parts leaves, which are
    infinite: a pivot is a rounding of 0, at most 4 n u, and a value at least the square root of 2 over it."""
    return zero_tie_joins(c) and all(x >= math.sqrt(2 / (4 * c.n * 2.0 ** -52)) for x in c.flat(c.t))


@cause
def zero_tie_kemeny(c) -> bool:
    """zero_tie_joins, and the tool's value is the sum of 1 / (1 - e) over all but the largest eigenvalue e of
    D^-1/2 A D^-1/2 with 0 for the rows of nodes without a weight: finite where one part alone has a weight, 1 over a
    rounding of 0 (at most 16 n u) where two or more have."""
    import numpy as np
    t = c.flat(c.t)
    if len(t) != 1 or not zero_tie_joins(c):
        return False
    a, down = _matrix(c, True), c.reach([e for e in c.edges if e[2] != 0], False)
    d = a.sum(axis=1)
    if len({min(down[v]) for v in range(c.n) if d[v]}) > 1:
        return abs(t[0]) >= 1 / (16 * c.n * 2.0 ** -52)
    r = np.array([1 / math.sqrt(x) if x else 0.0 for x in d])
    want = float((1 / (1 - np.sort(np.linalg.eigvalsh(r[:, None] * a * r))[:-1])).sum())
    return abs(t[0] - want) <= 1e-9 * abs(want) < math.inf


def zero_length_cycle(c) -> bool:
    """A closed walk of length 0: an undirected tie or a loop of weight 0, or a directed cycle of them (two
    nodes each other's predecessor on a shortest path)."""
    zero = [e for e in c.edges if e[2] == 0]
    if any(u == v for u, v, _w in zero) or zero and not c.directed:
        return True
    r = c.reach(zero)
    return any(u in r[v] for u, v, _w in zero)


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
def _paths_listed(n, directed, edges, steps=2_000_000):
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
    after = [[v for v in adj[u] if v != u and u in dist and dist[u] + adj[u][v] == dist[v]] for u in range(n)]
    before = {u for u in range(n) if 0 in after[u]}
    # a path that leaves a part whose nodes reach each other over lengths of 0 does not come back: the simple paths are
    # listed inside each part and multiplied from part to part; the nodes before node 0 are all in its own
    part, order = _parts(n, after)
    into: list = [[0, 0] for _ in range(n)]
    out: list = [[0, 0] for _ in range(n)]
    into[0] = [1, 1]
    for nodes in order:
        for a in nodes:
            if not into[a][0]:
                continue
            todo = [(a, frozenset((a,)))]
            while todo:
                steps -= 1
                if steps < 0:
                    return None
                v, on = todo.pop()
                out[v][0] += into[a][0]
                out[v][1] += into[a][1] * (1 + len(before - on) if part[a] == part[0] else 1)
                todo += [(x, on | {x}) for x in after[v] if part[x] == part[a] and x not in on]
        for a in nodes:
            for x in after[a]:
                if part[x] != part[a]:
                    into[x][0] += out[a][0]
                    into[x][1] += out[a][1]
    return [tuple(x) for x in out]


def _parts(n, after) -> tuple[list[int], list[list[int]]]:
    """(the strong component of every node, the components, each before those it leads to) of the arcs `after` (Kosaraju)."""
    seen, done = [False] * n, []
    for s in range(n):
        todo = [] if seen[s] else [(s, iter(after[s]))]
        seen[s] = True
        while todo:
            v, rest = todo[-1]
            x = next((y for y in rest if not seen[y]), None)
            if x is None:
                done.append(todo.pop()[0])
            else:
                seen[x] = True
                todo.append((x, iter(after[x])))
    back: list[list[int]] = [[] for _ in range(n)]
    for v, xs in enumerate(after):
        for x in xs:
            back[x].append(v)
    part, order = [-1] * n, []
    for s in reversed(done):
        if part[s] < 0:
            part[s], got = len(order), [s]
            for v in got:
                for x in back[v]:
                    if part[x] < 0:
                        part[x] = part[s]
                        got.append(x)
            order.append(got)
    return part, order


def _each_has_its_own(choices) -> bool:
    """Whether every one of the lists can be given one of its elements, no element twice: a matching by augmenting paths
    (Berge 1957)."""
    owner: dict = {}
    for i in range(len(choices)):
        back, queue, end = {}, [i], None
        for j in queue:
            for x in choices[j]:
                if x not in back:
                    back[x] = j
                    if x not in owner:
                        end = x
                        break
                    queue.append(owner[x])
            if end is not None:
                break
        if end is None:
            return False
        while end is not None:              # every list on the path takes the next element and leaves its own to the one before
            j = back[end]
            before = next((x for x, k in owner.items() if k == j), None)
            owner[end], end = j, before
    return True


@per_graph
def _voronoi_field(c, apart):
    """(density of each node, distances as whole numbers or None, the whole number of the radius 1) of the Voronoi method
    (Deritei et al. 2014) on the simple digraph c. `apart`: an arc and its reverse count as two ties, in the degrees and
    densities and in the common neighbours; otherwise as one."""
    n, arcs = c.n, {(u, v) for u, v, _w in c.ties}
    ties = Counter()
    for u, v in arcs:
        ties[u, v] += 1
        ties[v, u] += 1
    near = [defaultdict(int) for _ in range(n)]
    for (u, v), k in ties.items():
        near[u][v] = k if apart else 1
    degree = [sum(x.values()) for x in near]
    density = []
    for v in range(n):
        closed = {v, *near[v]}
        inside = sum(k for a in closed for b, k in near[a].items() if b in closed) // 2
        out = sum(k for a in closed for b, k in near[a].items() if b not in closed)
        density.append(Fraction(sum(ties[v, u] for u in near[v]) * inside, inside + out) if inside + out else Fraction(0))
    length = {(u, v): (max(min(degree[u], degree[v]) - 1, 0),
                       sum(min(k, near[v][w]) for w, k in near[u].items() if w in near[v]) + 1) for u, v in arcs}
    one = math.lcm(*(b for _a, b in length.values()))        # distances as whole numbers: the radius is `one`
    out_of = [[] for _ in range(n)]
    for (u, v), (a, b) in length.items():
        out_of[u].append((v, a * (one // b)))
    far = []
    for s in range(n):
        best, heap = [None] * n, [(0, s)]
        while heap:
            d, u = heapq.heappop(heap)
            if best[u] is None:
                best[u] = d
                for v, x in out_of[u]:
                    if best[v] is None:
                        heapq.heappush(heap, (d + x, v))
        far.append(best)
    return density, far, one


def _voronoi_searched(c, apart) -> list:
    """The radii at which the cells of _voronoi_field can change: every distance, and one beyond them all."""
    _density, far, _one = _voronoi_field(c, apart)
    seen = sorted({x for row in far for x in row if x})
    return [*seen, (seen or [0])[-1] + 1]


def _quality(c, cells) -> int:
    """The directed modularity of a partition of the simple digraph c without weights, times the square of its arcs."""
    arcs = {(u, v) for u, v, _w in c.ties}
    a, b = Counter(cells[u] for u, _v in arcs), Counter(cells[v] for _u, v in arcs)
    return len(arcs) * sum(cells[u] == cells[v] for u, v in arcs) - sum(a[x] * b[x] for x in a)


def _voronoi_cells(c, apart) -> list:
    """[(_quality, the cells as labels)] at every radius, from the smallest to the largest. Of nodes that tie the first is taken."""
    density, far, _one = _voronoi_field(c, apart)
    cells = [_cells_within(density, far, radius) for radius in _voronoi_searched(c, apart)]
    return [(_quality(c, x), x) for x in cells]


def _cells_within(density, far, radius) -> list:
    """The cells as labels: a node is a generator unless a denser one is nearer to it than the radius, and each node is with
    its nearest. Of nodes that tie the first is taken."""
    n, gone, chosen = len(density), set(), []
    for v in sorted(range(n), key=lambda v: (-density[v], v)):
        if v not in gone:
            chosen.append(v)
            gone |= {v} | {x for x in range(n) if far[v][x] is not None and far[v][x] < radius}
    return _labels([min((far[s][v], i) for i, s in enumerate(chosen) if far[s][v] is not None)[1] for v in range(n)])


def _voronoi_best(c):
    """The cells of highest directed modularity over every radius, a pair of arcs one tie; None where two radii with other
    cells share it. The entry has no value where a tie of nodes decides."""
    cells = _voronoi_cells(c, False)
    top = {x for q, x in cells if q == max(cells)[0]}
    return next(iter(top)) if len(top) == 1 else None


def _voronoi_possible(c, rows, apart, radius=None):
    """Whether a partition is one that the method can end with at the radius (1 without one), over every order of the
    generators of equal density and every choice between equally near generators."""
    n, (density, far, one) = c.n, _voronoi_field(c, apart)
    one = one if radius is None else radius
    groups = defaultdict(set)
    for v in range(n):
        groups[density[v]].add(v)
    cells = defaultdict(set)
    for v, x in enumerate(rows):
        cells[x].add(v)

    def fits(chosen) -> bool:
        if len(chosen) < len(cells):       # a generator at distance 0 from another one may keep no node
            return False
        least = [min((far[s][v] for s in chosen if far[s][v] is not None), default=None) for v in range(n)]
        return _each_has_its_own([[s for s in chosen if all(far[s][v] is not None and far[s][v] == least[v] for v in members)]
                                  for members in cells.values()])

    left = [groups[x] for x in sorted(groups, reverse=True)]
    seen, stack = set(), [(0, frozenset(), frozenset())]
    while stack:
        state = stack.pop()
        if state in seen:
            continue
        seen.add(state)
        if len(seen) > 20000:
            return False
        i, out, chosen = state
        if i == len(left):
            if fits(chosen):
                return True
            continue
        free = left[i] - out
        if not free:
            stack.append((i + 1, out, chosen))
            continue
        reach = {u: {v for v in range(n) if far[u][v] is not None and far[u][v] < one} | {u} for u in free}
        if all(reach[u] & free == {u} for u in free):
            stack.append((i + 1, out.union(*reach.values()), chosen | free))
            continue
        stack.extend((i, out | reach[u], chosen | {u}) for u in free)
    return False


@cause
def arcs_both_ways(c) -> bool:
    """Some pair of nodes is tied by an arc each way, which one tool counts as two ties and another as one: the tool's
    partition is one the Voronoi method gives at radius 1 with the two arcs counted apart, and the other side's one it
    gives with the pair as one tie."""
    t, o = c.flat(c.t), c.flat(c.o)
    return _arcs_and_reverses(c) and len(t) == len(o) == c.n and _voronoi_possible(c, t, True) and _voronoi_possible(c, o, False)


def _arcs_and_reverses(c) -> bool:
    arcs = {(u, v) for u, v, _w in c.ties}
    return c.directed and len(arcs) == len(c.edges) and any((v, u) in arcs for u, v in arcs)


@cause
def arcs_both_ways_searched(c) -> bool:
    """The same where the radius is searched for the highest modularity, up to 60 nodes. The tool looks for it by a local
    search, so its partition is one the method gives at some radius with the two arcs counted apart, of more modularity
    than at the smallest radius and at the largest, or the most of all (python-igraph's on 282 of 287 random digraphs without
    a tie); the other side's is the one of highest modularity over every radius with the pair as one tie. Where a node is as
    near to two generators the tool draws one, anew each time it asks, so the partition it ends with need not be the one whose
    modularity led it to the radius: there the modularity of the radius counts, whichever draw has it."""
    t, o = c.flat(c.t), c.flat(c.o)
    if not _arcs_and_reverses(c) or not len(t) == len(o) == c.n <= 60 or not all(map(math.isfinite, (*t, *o))):
        return False
    found, got = [q for q, _x in _voronoi_cells(c, True)], _quality(c, t)
    good = lambda q: q > max(found[0], found[-1]) or q == max(found)     # noqa: E731
    return _labels(o) == _voronoi_best(c) and any(
        (good(got) or good(q)) and _voronoi_possible(c, t, True, r) for q, r in zip(found, _voronoi_searched(c, True)))


@cause
def arcs_both_ways_modularity(c) -> bool:
    """As arcs_both_ways_searched, for the modularity alone: the other side's is that of the cells of highest modularity
    with the pair as one tie, the tool's that of the cells at some radius with the arcs counted apart, more than at the
    smallest radius and at the largest, or the most of all."""
    if not _arcs_and_reverses(c) or c.n > 60 or len(c.t) != 1 or len(c.o) != 1:
        return False
    best, found, whole = _voronoi_best(c), [q for q, _x in _voronoi_cells(c, True)], len({e[:2] for e in c.ties}) ** 2
    near = lambda x, q: abs(x - q / whole) <= 1e-12     # noqa: E731
    return best is not None and near(c.o[0][0], _quality(c, best)) and any(
        near(c.t[0][0], q) and (q > max(found[0], found[-1]) or q == max(found)) for q in found)


# ------------------------------------------------------------ negative weights

@cause
def negative_cycle(c) -> bool:
    """A cycle of negative length (an undirected tie of negative weight is one: back and forth). Where a walk can go round it
    no shortest distance exists: one side has no number for exactly those pairs and the distance for the others, the other
    side what one pass of Floyd and Warshall's updates, made in place, leaves (from a diagonal of 0; a loop is read or
    not). Or each side has what such a pass leaves, one with the loops and one without."""
    if not _negative_cycle(c):
        return False

    d = _one_pass(c.n, c.directed, c.edges, True)
    round_ = [v for v in range(c.n) if d[v][v] < 0]
    right = [math.nan if any(d[i][v] < math.inf and d[v][j] < math.inf for v in round_) else x
             for i, row in enumerate(d) for j, x in enumerate(row)]
    left = [[x for row in _one_pass(c.n, c.directed, c.edges, loops) for x in row] for loops in (True, False)]
    for tool, other in ((c, c.o), (Case(c.n, c.edges, c.directed, c.o, c.t), c.t)):
        if _is(tool, right, other) and any(_is(tool, x) for x in left) or _is(tool, left[0]) and _is(tool, left[1], other):
            return True
    return False


def _one_pass(n, directed, edges, loops: bool) -> list:
    """What Floyd and Warshall's updates, made once and in place from a diagonal of 0, leave of the distances."""
    d = [[0.0 if i == j else math.inf for j in range(n)] for i in range(n)]
    for u, v, w in edges:
        if u != v or loops:
            d[u][v] = min(d[u][v], w)
            if not directed:
                d[v][u] = min(d[v][u], w)
    for k in range(n):
        for i in range(n):
            for j in range(n):
                if d[i][k] + d[k][j] < d[i][j]:
                    d[i][j] = d[i][k] + d[k][j]
    return d


def loops_in_one_pass(n: int, directed: bool, edges) -> float:
    """The most by which what one pass leaves with the loops lies from what it leaves without them (negative_cycle)."""
    if n > 200:
        return 0.0
    got = [_one_pass(n, directed, edges, loops) for loops in (True, False)]
    return max((abs(x - y) for a, b in zip(*got) for x, y in zip(a, b) if x != y and math.isfinite(x) and math.isfinite(y)), default=0.0)


def _negative_cycle(c) -> bool:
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


def _sna_load(n, directed, edges):
    """The load that sna's loadcent gives with ignore.eval = FALSE, less the endpoint credit the script takes off, by a
    rule found from its output alone (it is a black box: fuzz.md, O12). A list of nodes sorted by distance is worked off
    from its head, the arcs of a node to the others in ascending order. A new node goes behind the head where the head
    is no farther, and there before the first that is not nearer; at the head, where that is farther. A node whose
    distance falls is taken out of the list and put in anew, before a head that is not nearer; but a node that is itself
    the head, with others behind it, is not taken out: it stays in the list a second time, and when it comes up again its
    arcs are gone through again. Every arc that then ties adds the node once more to the predecessors of the next, and
    the pass back over the nodes meets it twice. Of a digraph with a single arc both ends lack one credit (F101)."""
    held: dict = {}
    for u, v, w in edges:                   # the matrix the script gives it: of parallel edges the shortest
        for a, b in ((u, v),) if directed else ((u, v), (v, u)):
            if a != b:
                held[a, b] = min(w, held.get((a, b), math.inf))
    held = {e: w for e, w in held.items() if w != 0}
    if directed and len(held) == 1:
        (ends,) = held
        return [-1.0 if v in ends else 0.0 for v in range(n)]
    into: list = [[] for _ in range(n)]
    for (u, v), w in sorted(held.items()):
        into[v].append((u, w))
    total = [0.0] * n
    for s in range(n):
        dist, preds, line, order = {s: 0.0}, {s: []}, [(0.0, s)], []
        while line:
            _key, v = line.pop(0)
            order.append(v)
            for u, w in into[v]:
                x = dist[v] + w
                old = dist.get(u, math.inf)
                if x == old:
                    preds[u].append(v)
                if not x < old:
                    continue
                dist[u], preds[u] = x, [v]
                if old < math.inf:
                    at = [i for i, e in enumerate(line) if e[1] == u]
                    if not at:
                        return None             # only an arc of negative length comes back to a node that is done
                    if at[-1] or len(line) == 1:
                        line.pop(at[0] or at[1] if len(at) > 1 else at[0])
                at = 0
                if line and not (line[0][0] > x or old < math.inf and line[0][0] == x):
                    at = next((i for i in range(1, len(line)) if line[i][0] >= x), len(line))
                line.insert(at, (x, u))
        load = dict.fromkeys(dist, 1.0)
        for v in reversed(order):
            for p in preds[v]:
                load[p] += load[v] / len(preds[v])
            total[v] += load[v]
        for v in dist:
            total[v] -= 1
        total[s] -= len(dist) - 1
    return total


def _load(n, directed, edges):
    """The load of Goh, Kahng and Kim on lengths, every tie of two paths judged in whole numbers; None where arcs of length
    0 close a cycle."""
    near: dict = {}
    for u, v, w in edges:
        for a, b in ((u, v),) if directed else ((u, v), (v, u)):
            if a != b:
                near[a, b] = min(w, near.get((a, b), math.inf))
    if any(w < 0 or not math.isfinite(w) for w in near.values()):
        return None
    unit = max((Fraction(w).denominator for w in near.values()), default=1)     # a power of 2
    into: list = [[] for _ in range(n)]
    for (u, v), w in near.items():
        into[v].append((u, int(Fraction(w) * unit)))
    total = [0.0] * n
    for s in range(n):
        dist, heap, done = {s: 0}, [(0, s)], set()
        while heap:
            x, v = heapq.heappop(heap)
            if v in done:
                continue
            done.add(v)
            for u, w in into[v]:
                if u not in dist or x + w < dist[u]:
                    dist[u] = x + w
                    heapq.heappush(heap, (x + w, u))
        preds = {v: [] for v in dist}
        left = dict.fromkeys(dist, 0)
        for v in dist:
            for u, w in into[v]:
                if u != s and dist[v] + w == dist[u]:
                    preds[u].append(v)
                    left[v] += 1
        ready, load, gone = [v for v in dist if not left[v]], dict.fromkeys(dist, 1.0), 0
        while ready:
            v = ready.pop()
            gone += 1
            for p in preds[v]:
                load[p] += load[v] / len(preds[v])
                left[p] -= 1
                if not left[p]:
                    ready.append(p)
        if gone < len(dist):
            return None
        for v in dist:
            if v != s:
                total[v] += load[v] - 1
    return total


@lru_cache(maxsize=16)
def _both_loads(n, directed, edges):
    return _sna_load(n, directed, edges), _load(n, directed, edges)


@cause
def loads_of_sna(c) -> bool:
    """The tool's values are the load by sna's rule (_sna_load), the other side's the right ones."""
    tool, right = _both_loads(c.n, c.directed, tuple(c.edges))
    return tool is not None and right is not None and _is(c, tool) and _is(c, right, c.o)


def _number_over_no_strength(c, i: int, nbrs: list[set]) -> float | None:
    """What Barrat's quotient over a strength of exactly 0 comes to at node i, the zero being +0 as a sum that cancels is:
    an infinity with the sign of the sum over the triangles, nan where that is 0 too. None where the network does not
    say: a loop or parallel ties at the node or a neighbour, which the tools count in ways of their own, or weights that
    are not whole, whose sum can leave a rounding of either sign."""
    near = nbrs[i] | {i}
    pairs = [(min(u, v), max(u, v)) for u, v, _w in c.edges if u in near or v in near]
    mine = {u + v - i: w for u, v, w in c.ties if i in (u, v)}
    if any(u == v for u, v in pairs) or len(set(pairs)) < len(pairs) or any(w != int(w) or abs(w) > 2 ** 40 for w in mine.values()):
        return None
    top = sum(mine[j] + mine[h] for j in mine for h in nbrs[j] if h in mine)
    return math.copysign(math.inf, top) if top else math.nan


@cause
def zero_strength_or_no_pair(c) -> bool:
    """Per node: the nodes differ whose tie weights cancel to 0 (a ratio over the strength), neither side having a number
    there, and an infinity having the sign of the sum it is made of (_number_over_no_strength); beside them those with
    fewer than two neighbours, where one side writes 0 and the other no number."""
    nbrs = c.nbrs(c.ties, False)
    lone = {x for x in range(c.n) if len(nbrs[x]) < 2}
    s, a = [0.0] * c.n, [0.0] * c.n
    for u, v, w in c.ties:
        for x in (u, v):
            s[x] += w
            a[x] += abs(w)
    odd = {x for x in range(c.n) if a[x] > 0 and abs(s[x]) <= 1e-12 * a[x]} - lone
    if not odd or not c.rows(odd | lone) or any(map(math.isfinite, (y for i in odd for y in c.t[i] + c.o[i]))):
        return False
    if any(math.isinf(y) and y != due for i in odd if (due := _number_over_no_strength(c, i, nbrs)) is not None for y in c.t[i] + c.o[i]):
        return False
    differ = [(t, o) for t, o in ((c.t[i][0], c.o[i][0]) for i in lone) if (t == t) != (o == o)]
    return all(math.isnan(t) or math.isnan(o) or t == o for t, o in ((c.t[i][0], c.o[i][0]) for i in lone)) \
        and (all(o != o and t == 0 for t, o in differ) or all(t != t and o == 0 for t, o in differ))


@cause
def nobody_away(c) -> bool:
    """Weighted closeness: only the nodes differ that reach some others, all of them at distance 0. The sum of their
    distances is 0 and has no reciprocal: the tool gives infinity, the other side 0."""
    if any(w < 0 for _u, _v, w in c.edges):
        return False
    far, near = c.reach(c.ties), c.reach(c.zero)
    at = {i for i in range(c.n) if len(far[i]) > 1 and far[i] == near[i]}
    return c.rows(at) and all(c.t[i] == (math.inf,) and c.o[i] == (0.0,) for i in at)


# ------------------------------------------------------------ loops, parallel edges

def loop_node_rows(c) -> bool:
    """Per node: only nodes with a loop differ."""
    return c.rows({u for u, v, _w in c.edges if u == v})


@cause
def loops_carry_current(c) -> bool:
    """_current_of_loops, every edge of conductance 1, all pairs of nodes."""
    return _current_of_loops(c, False)


@lru_cache(maxsize=64)
def _loop_current(n, edges):
    """(added, room) for the normalized measure with the weights w as conductances: added[x, v] what the loops at v add
    when node x is grounded, room[x, v] how far a double-precision value of the measure with it may lie from the exact one;
    None where there is no loop or the conditioning leaves no bound.

    A loop of weight w at v carries w |C_vs - C_vt|, C the inverse of the grounded Laplacian. The factors of a
    backward-stable solve belong to L_1 + E, ||E|| <= t lam_max (compare._walk_bound); NetworkX adds the loops to the
    diagonal and takes them off again (D - A), which leaves the rounding of a sum with w in it, so that here ||E|| <= T =
    t (lam_max + 2 max w). It moves C_vs by |e_v' C E C e_s| <= ||C e_v|| T ||C e_s||; the solve itself is exact to g_4n of an element, C_vs. A
    pair of sources has the two of them, times w, and the measure adds the pairs, n - 1 for a source, at 2 / ((n - 1)
    (n - 2)). The sum of n^2 terms rounds by g_(n^2) of itself. The rest of the measure has the bound of a network
    without loops, times T / (t lam_max)."""
    import numpy as np
    from fuzz import compare
    loops = [(u, w) for u, v, w in edges if u == v]
    params = {"fn": "cx_current_flow", "weighted": True}
    rest = compare.conditioned_bound("current_flow", n, edges, False, params, cap=math.inf) if loops and 2 < n <= 200 else None
    if rest is None:
        return None
    g = compare._closeness_conductances(n, edges, False, params)
    lam = np.linalg.eigvalsh(np.diag(g.sum(1)) - g)
    m = compare._exact_pseudo_inverse(g)
    moved = compare.tau(n) * (lam[-1] + 2 * max(w for _v, w in loops))
    if not lam[1] > 0 or moved / lam[1] >= 0.5:
        return None
    pad = 1 / (1 - moved / lam[1])
    more = moved / (compare.tau(n) * lam[-1]) * pad
    added, room = np.zeros((n, n)), np.tile(2 * more * np.array([float(x) for x in rest]), (n, 1))
    for x in range(n):
        inv = np.abs(m - m[x][None, :] - m[:, x][:, None] + m[x, x])          # C with x grounded: no element is negative
        size = np.linalg.norm(inv, axis=0)
        for v, w in loops:
            more = float(np.sort(inv[v]) @ (2 * np.arange(n) - n + 1.0)) * w * 2 / ((n - 1) * (n - 2))
            wrong = moved * size[v] * size.sum() * pad + 1.01 * 4 * (n + 1) * compare.U * inv[v].sum()
            added[x, v] += more
            room[x, v] += w * wrong * 2 / (n - 2) + 1.01 * (n * n + 4) * compare.U * more
    return added, room


@cause
def loops_carry_current_weighted(c) -> bool:
    """The other side is the current-flow betweenness, on which a loop has no effect, and the tool has that and the current
    of the loops (_loop_current, some node grounded), each node to 1e-8 or to the rounding its conditioning leaves,
    whichever is more."""
    import numpy as np
    got = _loop_current(c.n, tuple(c.edges)) if not c.directed and len(c.o) == c.n else None
    if got is None or not _other_is(c, _current_flow(c), 1e-12):
        return False
    want = np.array(c.flat(c.o)) + got[0]
    return bool((np.abs(want - np.array(c.flat(c.t))) <= np.maximum(1e-8 * np.maximum(1.0, want), got[1])).all(1).any())


def loop_current_gap(n: int, directed: bool, edges) -> float:
    """The most the loops of this network add to a node, some node grounded, with the rounding (_loop_current)."""
    got = None if directed else _loop_current(n, tuple(edges))
    return 0.0 if got is None else float((got[0] + got[1] + 1e-8 * (1 + got[0])).max())


@cause
def loops_carry_current_subset(c) -> bool:
    """_current_of_loops, every edge of conductance 1, pairs of the two node sets."""
    return _current_of_loops(c, True)


def _unit_currents(c, m, nodes, sources, sinks):
    """The sum over the pairs s, t of nodes (s in `sources`, t in `sinks`; of all, each once, where `sources` is None) of the
    current through each edge, every edge of conductance 1 and a loop without one, or through each node: half that of its
    edges, over the pairs without it. `m`: the inverse of the Laplacian."""
    import numpy as np

    def apart(x):                       # the sum over the pairs of |x_i - x_j|
        return float(np.sort(x) @ (2 * np.arange(len(x)) - len(x) + 1.0))
    out = np.zeros(c.n if nodes else len(c.edges))
    for i, (u, v, _w) in enumerate(c.edges):
        if u == v:
            continue
        x = m[u] - m[v]
        if sources is None:
            whole, ends = apart(x), {y: np.abs(x - x[y]).sum() for y in (u, v)}
        else:
            a, b = x[sources], x[sinks]
            whole = apart(np.concatenate([a, b])) - apart(a) - apart(b)
            ends = {y: (y in sources) * np.abs(b - x[y]).sum() + (y in sinks) * np.abs(a - x[y]).sum() for y in (u, v)}
        if not nodes:
            out[i] = whole
        for y in (u, v) if nodes else ():
            out[y] += (whole - ends[y]) / 2
    return out


def _current_of_loops(c, subset) -> bool:
    """Current-flow betweenness, per node or per edge: a loop at v adds to the tool's value, there alone, what an
    edge from v to the node its solver holds at potential 0 would carry: the sum over the pairs s, t of
    |C_vs - C_vt|, C the inverse Laplacian with that node (some node of the network) grounded; halved for an edge,
    over the pairs of the two node sets (even nodes, every third node) for the subset entries, and scaled as they are.
    The other side is the measure itself (_unit_currents), scaled alike. Of as many edges as nodes either may be meant."""
    if not c.o or not has_loops(c):
        return False
    return (len(c.o) == c.n and loop_node_rows(c) and _current_of_loops_at(c, subset, True)
            or len(c.o) == len(c.edges) and loop_rows(c) and _current_of_loops_at(c, subset, False))


def _current_of_loops_at(c, subset, nodes) -> bool:
    """_current_of_loops, its rows the nodes (`nodes`) or the edges."""
    import numpy as np
    loops = [(i, u) for i, (u, v, w) in enumerate(c.edges) if u == v]
    pairs = (c.n - 1) * (c.n - 2) or 1
    even, third = np.arange(0, c.n, 2), np.arange(0, c.n, 3)
    g = _matrix(Case(c.n, c.ties, False, [], []), False)
    ones = np.full((c.n, c.n), 1.0 / c.n)
    m = np.linalg.pinv(np.diag(g.sum(1)) - g + ones) - ones
    carried = np.zeros((c.n, len(c.o)))
    for i, v in loops:
        r = m[v][None, :] - m                           # ground x: r[x, s] = C_vs but for a constant of the row
        if subset:
            total = np.abs(r[:, even][:, :, None] - r[:, third][:, None, :]).sum((1, 2))
        else:
            total = np.sort(r, axis=1) @ (2 * np.arange(c.n) - c.n + 1.0)
        carried[:, v if nodes else i] += total
    t, o = np.array(c.flat(c.t)), np.array(c.flat(c.o))
    if not np.isfinite(t).all() or not np.isfinite(o).all():
        return False
    right = _unit_currents(c, m, nodes, even if subset else None, third)
    for scale in (1 / pairs,) if subset else (1.0, 2 / pairs):
        want = o + carried * scale * (1 if nodes else 0.5)
        if not (np.abs(o - right * scale * (1 if nodes else 0.5)) <= 1e-9 * np.maximum(1.0, np.abs(o))).all():
            continue
        if (np.abs(want - t) <= 1e-8 * np.maximum(1.0, np.abs(want))).all(1).any():
            return True
    return False


def loop_rows(c) -> bool:
    """Per edge: only the loops differ."""
    return c.rows({i for i, (u, v, _w) in enumerate(c.edges) if u == v})


def has_loops(c) -> bool:
    return any(u == v for u, v, _w in c.edges)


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
def parallel_arcs_merged(c) -> bool:
    """LANS p-values: the tool's are those of the network with parallel arcs made one of their summed weight, the
    other side's those of every arc."""
    total: dict = defaultdict(float)
    for u, v, w in c.ties:
        total[(u, v) if c.directed or u < v else (v, u)] += w
    p = _backbone(c, [(u, v, w) for (u, v), w in total.items()], "lans")
    by = {(u, v): x for (u, v, _w), x in p.items()}
    every = _backbone(c, c.ties, "lans")
    end = lambda u, v: (u, v) if c.directed or u < v else (v, u)  # noqa: E731
    return bool(_parallel(c)) and _is(c, [by.get(end(u, v), math.nan) for u, v, _w in c.edges]) \
        and _is(c, [every.get(e, math.nan) for e in c.edges], c.o)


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


def _residue_most(arcs, k) -> float:
    """The most NetworkX's assortativity coefficient can be where one end value y is the same on every arc and the
    coefficient 0/0. arcs: the pairs of end values; k: the number of values its matrix of shares e is made over; u = 2^-53.

    The numerator is sum x y (e - a b), exactly 0. A share is off by at most (k + 1) u of itself (two divisions by a
    sum), a sum of k of them by k u more, a product and a difference by 2 u, so the numerator by at most
    2 (2 k + 3) u |y| E|x|; where the y differ by a part eta of themselves, as sums of the same weights in another order
    do, k^2 u for the longer sum and 2 eta are added. The variance of y is the difference of two numbers near
    y^2, so it comes out as 0 (the coefficient is then nan or infinite) or as no less than their spacing, u y^2.
    The variance of x is right to (2 k + 6) u E x^2. The quotient of the root of the two is the bound; 1e-6 where it is more
    or there is none (x constant too), for no residue above 1.1e-7 was seen on 2,143 random digraphs."""
    u, best = 2.0 ** -53, 1e-6
    for xs, ys in (list(zip(*arcs)), list(zip(*arcs))[::-1]):
        top, low = max(ys), min(ys)
        eta = (top - low) / max(abs(top), abs(low), 5e-324)
        if eta > 1e-12:
            continue
        m = len(xs)
        square = math.fsum(x * x for x in xs) / m
        spread = square - (math.fsum(xs) / m) ** 2 - (2 * k + 6) * u * square
        if spread > 0:
            off = (2 * (2 * k + 3) + (k * k if eta else 0)) * u + 2 * eta
            best = min(best, off * math.fsum(map(abs, xs)) / m / math.sqrt(spread * u))
    return best


def _rounding_of_nothing(c, most=1e-6) -> bool:
    """The other side has no number; the tool's is the rounding of 0/0: near 0 (within `most`), or infinite."""
    a, b = c.flat(c.t), c.flat(c.o)
    return len(a) == len(b) and all(y != y and (x != x or math.isinf(x) or abs(x) <= most) for x, y in zip(a, b))


def _even_pairs(c) -> list:
    """(degree at the start, degree at the end) of the arcs that leave an even node."""
    out, into = [0] * c.n, [0] * c.n
    for u, v, _w in c.edges:
        out[u] += 1
        into[v] += 1
    if not c.directed:
        out = into = [x + y for x, y in zip(out, into)]
    return [(out[u], into[v]) for u, v in _both_ways(c) if u % 2 == 0]


def _both_ways(c) -> list:
    """The arcs; an undirected edge one each way, a loop one."""
    ends = [(u, v) for u, v, _w in c.edges]
    return ends if c.directed else ends + [(v, u) for u, v in ends if u != v]


def _correlation(pairs) -> float:
    """Pearson's, from integer sums; nan where a variance is 0."""
    m, sx, sy = len(pairs), sum(x for x, _ in pairs), sum(y for _, y in pairs)
    vx, vy = m * sum(x * x for x, _ in pairs) - sx * sx, m * sum(y * y for _, y in pairs) - sy * sy
    return (m * sum(x * y for x, y in pairs) - sx * sy) / math.sqrt(vx) / math.sqrt(vy) if vx and vy else math.nan


def _tie_strengths(n, edges, number=Fraction):
    """[(strength, strength)] at the two ends of each tie of an undirected simple network, exact."""
    s = [Fraction(0)] * n
    for u, v, w in edges:
        s[u] += number(w)
        s[v] += number(w)
    return [(s[u], s[v]) for u, v, _w in edges]


def _newman_terms(ends):
    """(a, b, d) of the coefficient (a - b) / (d - b) of an undirected network as Newman (2002) writes it: the means over the
    ties of x y, of (x + y) / 2, squared, and of (x^2 + y^2) / 2, exact."""
    m = len(ends)
    return (sum(x * y for x, y in ends) / m, (sum(x + y for x, y in ends) / (2 * m)) ** 2,
            sum(x * x + y * y for x, y in ends) / (2 * m))


def newman_strength_digits(n: int, directed: bool, edges) -> float:
    """How far Newman's formula (a - b) / (d - b) (_newman_terms), evaluated in double precision for the strengths, may lie
    from its value. A strength is a sum of up to n numbers, off by n u of itself; each of the three
    means over m ties adds m + 5 roundings, b being a square; so each is off by at most g = 2 (n + m + 5) u of itself,
    and each is at most d. The numerator and the denominator D = d - b lose 2 g d each, so the quotient, at most 1 in size,
    loses 4 g d / (D - 2 g d), and 2 u more. No bound where D is not above 2 g d; there the value is any number."""
    if directed or not edges or any(w <= 0 or u == v for u, v, w in edges) or len({frozenset(e[:2]) for e in edges}) < len(edges):
        return 0.0
    _a, b, d = _newman_terms(_tie_strengths(n, edges))
    lost = 2 * Fraction(2 * (n + len(edges) + 5), 2 ** 53) * d
    return float(2 * lost / (d - b - lost)) + 2.0 ** -52 if d - b > lost else 0.0


def _newman_in_doubles(n, edges):
    """Newman's coefficient of the strengths as double precision leaves it, with the ties summed in the orders that a tool
    meets them in: as listed and backwards, by rows and by columns of the matrix, plainly and in one correct sum."""
    s = [0.0] * n
    for u, v, w in edges:
        s[u] += w
        s[v] += w
    low = [(min(e[:2]), max(e[:2])) for e in edges]
    for order in ([e[:2] for e in edges], [e[:2] for e in edges][::-1], sorted(low), sorted(low, key=lambda e: e[::-1])):
        x, y, m = [s[u] for u, _v in order], [s[v] for _u, v in order], len(order)
        for total in (lambda xs: reduce(add, xs), math.fsum):
            a = total([p * q for p, q in zip(x, y)]) / m
            b = (total([0.5 * (p + q) for p, q in zip(x, y)]) / m) ** 2
            d = total([0.5 * (p * p + q * q) for p, q in zip(x, y)]) / m
            if d != b:
                yield (a - b) / (d - b)


@cause
def strengths_cancel(c) -> bool:
    """The other side is Newman's coefficient of the strengths, from exact sums, and the tool's is what the three means of the
    formula leave of it in double precision (_newman_in_doubles), within the bound that the key's `within` holds."""
    if len(c.t) != 1 or len(c.o) != 1 or not math.isfinite(c.t[0][0]) or not 1e-12 < newman_strength_digits(c.n, c.directed, c.edges) <= 0.05:
        return False
    if not any(abs(c.t[0][0] - x) <= 1e-9 * abs(x) + 1e-12 for x in _newman_in_doubles(c.n, c.edges)):
        return False
    for number in (Fraction, lambda w: Fraction(repr(w))):
        a, b, d = _newman_terms(_tie_strengths(c.n, c.edges, number))
        if abs(c.o[0][0] - float((a - b) / (d - b))) <= 1e-8 * abs(c.o[0][0]) + 1e-12 < math.inf:
            return True
    return False


@cause
def strength_variance_zero(c) -> bool:
    """As degree_variance_zero, with the weights."""
    out, into = [0.0] * c.n, [0.0] * c.n
    for u, v, w in c.edges:
        out[u] += w
        into[v] += w
    d = (lambda v, end: (out, into)[end][v]) if c.directed else (lambda v, _end: out[v] + into[v])
    return bool(c.edges) and _constant_ends(c, d) and _residue_over_nothing(c, *_strength_arcs(c), constant=True)


def _networkx_mixing(arcs, x) -> float:
    """NetworkX's coefficient (_numeric_ac), in its own floating-point order: the pairs of end values as a matrix of
    shares e over the values x, sum of x y (e - a b) over the root of the two variances."""
    import numpy as np
    at = {y: i for i, y in enumerate(x)}
    x, e = np.array(x), np.zeros((len(x), len(x)))
    for s, t in arcs:
        e[at[s], at[t]] += 1
    for _once_more in range(2):                 # the shares of a rounded sum are divided by theirs again
        e = e / e.sum()
    ends = [e.sum(axis=0), e.sum(axis=1)]
    var = [(p * x**2).sum() - (p * x).sum() ** 2 for p in ends]
    with np.errstate(divide="ignore", invalid="ignore"):
        return float((np.outer(x, x) * (e - np.outer(*ends))).sum() / np.sqrt(var[0] * var[1]))


def _value_arcs(c, value, step=1):
    """The pairs of node values along the arcs, and the values in the order of their set, which is NetworkX's. With `step`
    2 the arcs that leave an even node, and the values of the even nodes: NetworkX drops an arc to any other, as it
    documents."""
    arcs = [(u, v) for u, v, _w in c.edges] + ([] if c.directed else [(v, u) for u, v, _w in c.edges if u != v])
    held = {value(v) for v in range(0, c.n, step)}
    return [(value(u), value(v)) for u, v in arcs if u % step == 0 and value(v) in held], list(held)


def _degree_arcs(c, start="out", end="in", step=1):
    """As _value_arcs for the degrees: of a digraph, the `start` degree of an arc's tail and the `end` degree of its head.
    With `step` 2 the arcs between even nodes."""
    d = {"out": [0] * c.n, "in": [0] * c.n}
    for u, v, _w in c.edges:
        d["out"][u] += 1
        d["in"][v] += 1
    if not c.directed:
        deg = [a + b for a, b in zip(d["out"], d["in"])]
        d = {"out": deg, "in": deg}
    arcs = [(u, v) for u, v, _w in c.edges] + ([] if c.directed else [(v, u) for u, v, _w in c.edges if u != v])
    held = [{x for x in d[k][::step]} if k in (start, end) else set() for k in ("in", "out")]
    return [(d[start][u], d[end][v]) for u, v in arcs if u % step == v % step == 0], \
        list(set.union(*held) if c.directed else held[0])


def _strength_arcs(c):
    """As _degree_arcs with the weights. The float sums decide which strengths are one value and the order of their set, so
    each is taken as NetworkX takes it: `sum` (compensated since Python 3.12) over the node's neighbours in the order they
    first come up and over the edges to each, a loop's second end added last."""
    ends = {k: [defaultdict(list) for _ in range(c.n)] for k in ("out", "in")}
    for u, v, w in c.edges:
        ends["out"][u][v].append(w)
        if c.directed or u != v:
            ends["in" if c.directed else "out"][v][u].append(w)
    d = {k: [sum(w for near in x.values() for w in near) for x in xs] for k, xs in ends.items()}
    if not c.directed:
        d["out"] = d["in"] = [x + sum(ends["out"][v].get(v, [])) for v, x in enumerate(d["out"])]
    arcs = [(u, v) for u, v, _w in c.edges] + ([] if c.directed else [(v, u) for u, v, _w in c.edges if u != v])
    held = [{x for x in d[k]} for k in ("in", "out")]
    return [(d["out"][u], d["in"][v]) for u, v in arcs], list(set.union(*held) if c.directed else held[1])


def _residue_over_nothing(c, arcs, values, constant=False) -> bool:
    """Whether every arc starts, or every arc ends, at one value (`constant`: the caller has seen so), so that the
    assortativity coefficient is 0/0, and the tool's number is what NetworkX's formula leaves of it: _networkx_mixing's
    number to 1e-9 of itself, its infinity, or its 0. Where that is nan, there is no such difference."""
    if not arcs or not (constant or any(len(set(x)) == 1 for x in zip(*arcs))) \
            or not _rounding_of_nothing(c, _residue_most(arcs, len(values))) or len(c.t) != 1:
        return False
    want, got = _networkx_mixing(arcs, values), c.t[0][0]
    return got == want or abs(got - want) <= 1e-9 * abs(want) < math.inf


def _cancellation(c, arcs, values, counted=None) -> bool:
    """The other side is the coefficient from integer sums (_correlation) or igraph's (_igraph_sums), the tool's what
    NetworkX's sums of shares in double precision leave of it: that formula reproduces the difference to a hundredth.
    `counted`: the arcs of the other side, where they are not the tool's."""
    if len(c.t) != 1 or len(c.o) != 1 or not arcs:
        return False
    t, o, right, other = c.t[0][0], c.o[0][0], _correlation(arcs), counted or arcs
    return math.isfinite(right) and (abs(o - _correlation(other)) <= 1e-14 or abs(o - _igraph_sums(other)) <= 1e-15) \
        and abs(t - _networkx_mixing(arcs, values)) <= 0.01 * abs(t - right)


def _igraph_sums(arcs) -> float:
    """igraph's quotient of five running sums over the arcs in double precision (finding F361: its output, to the last bit)."""
    xy, x, y, xx, yy = (sum(float(p) for p in s) for s in zip(*((a * b, a, b, a * a, b * b) for a, b in arcs)))
    m = len(arcs)
    vx, vy = xx - x * x / m, yy - y * y / m
    return (xy - x * y / m) / (math.sqrt(vx) * math.sqrt(vy)) if vx > 0 and vy > 0 else math.nan


def _igraph_cancellation(c, arcs) -> bool:
    """The tool's value is igraph's quotient (_igraph_sums), the other side's the coefficient from integer sums, or NetworkX's
    within its tolerance."""
    if len(c.t) != 1 or len(c.o) != 1 or not arcs:
        return False
    right = _correlation(arcs)
    return math.isfinite(right) and abs(c.o[0][0] - right) <= 2e-8 * abs(right) + 2e-12 \
        and abs(c.t[0][0] - _igraph_sums(arcs)) <= 1e-15


@cause
def igraph_cancellation_even(c) -> bool:
    """igraph's cancellation, for the degrees along the arcs that leave an even node."""
    return _igraph_cancellation(c, _even_pairs(c))


@cause
def igraph_cancellation_both_ends(c) -> bool:
    """igraph's cancellation, for the degrees along the arcs between even nodes."""
    return _igraph_cancellation(c, _degree_arcs(c, step=2)[0])


@cause
def num5_residue_over_variance_zero(c) -> bool:
    """NetworkX's quotient of two roundings of 0, for the values (7 v) % 5."""
    return _residue_over_nothing(c, *_value_arcs(c, lambda v: (7 * v) % 5))


@cause
def num7_residue_over_variance_zero(c) -> bool:
    """NetworkX's quotient of two roundings of 0, for the values (7 v) % 11."""
    return _residue_over_nothing(c, *_value_arcs(c, lambda v: (7 * v) % 11))


@cause
def degree_variance_zero(c) -> bool:
    """NetworkX's quotient of two roundings of 0, for the degrees."""
    return _residue_over_nothing(c, *_degree_arcs(c))


@cause
def degree_cancellation(c) -> bool:
    """NetworkX's cancellation (_cancellation), for the degrees."""
    return _cancellation(c, *_degree_arcs(c))


@cause
def degree_cancellation_in_in(c) -> bool:
    """As degree_cancellation, in-degree against in-degree."""
    return _cancellation(c, *_degree_arcs(c, "in", "in"))


@cause
def degree_cancellation_out_out(c) -> bool:
    """As degree_cancellation, out-degree against out-degree."""
    return _cancellation(c, *_degree_arcs(c, "out", "out"))


@cause
def degree_cancellation_both_ends(c) -> bool:
    """As degree_cancellation, for the arcs between even nodes."""
    return _cancellation(c, *_degree_arcs(c, step=2))


@cause
def degree_cancellation_even(c) -> bool:
    """As degree_cancellation_both_ends, where the other side counts every arc that leaves an even node (F133)."""
    return _cancellation(c, *_degree_arcs(c, step=2), _even_pairs(c))


@cause
def even_ends_variance_zero(c) -> bool:
    """NetworkX's quotient of two roundings of 0, for the degrees at the ends of the arcs between even nodes."""
    return _residue_over_nothing(c, *_degree_arcs(c, step=2))


@cause
def even_ends_variance_zero_kept(c) -> bool:
    """As even_ends_variance_zero, against the entry that counts every arc that leaves an even node: NetworkX keeps
    those between even nodes alone (F133) and leaves the rounding of their 0/0, and the other side's value is the
    coefficient of the arcs it counts."""
    if len(c.t) != 1 or len(c.o) != 1:
        return False
    o, r = c.o[0][0], _correlation(_even_pairs(c))
    return (o != o if r != r else abs(o - r) <= 1e-9) and \
        _residue_over_nothing(Case(c.n, c.edges, c.directed, c.t, [(math.nan,)]), *_degree_arcs(c, step=2))


@cause
def subset_variance_zero(c) -> bool:
    """NetworkX's quotient of two roundings of 0, for the values (7 v) % 5 along the arcs that leave an even node and that it
    keeps, where no other side has a value either."""
    return _constant_ends(c, lambda v, _end: (7 * v) % 5, lambda u: u % 2 == 0) \
        and _residue_over_nothing(c, *_value_arcs(c, lambda v: (7 * v) % 5, 2))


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


@cause
def copies_of_zero_missed(c) -> bool:
    """The second and third pair of the normalized Laplacian on a network of two parts or more: the eigenvalue 0 stands there once
    for each part, and the tool has the spectrum with one copy or more of it left out (an iteration from one start vector sees
    the others by rounding alone, F460): the two values, whether each is simple, and the vector of a simple one, length 1, its
    largest element positive. The other side's values are the second and third of the whole spectrum."""
    import numpy as np
    t, o, n = c.flat(c.t), c.flat(c.o), c.n
    if c.directed or n < 3 or len(t) != 4 + 2 * n or len(o) != len(t):
        return False
    a = _matrix(c, False)
    d = a.sum(axis=1)
    if not (d > 0).all():
        return False
    lam, q = np.linalg.eigh(np.eye(n) - a / np.sqrt(np.outer(d, d)))
    zeros, near = len(c.reach(c.ties, False)[0]) < n and int((lam < 1e-8).sum()), 1e-9
    if zeros < 2:
        return False

    def due(have):
        want = [lam[i] for i in have] + [float((np.abs(lam - lam[i]) <= 1e-8).sum() == 1) for i in have]
        for i, one in zip(have, want[2:]):
            x = q[:, i] if one else np.full(n, np.nan)
            top = np.abs(x) >= np.abs(x).max() * (1 - 1e-6) if one else None
            want += list(-x if one and x[int(np.flatnonzero(top)[0])] < 0 else x)
        return want

    def is_(side, want):
        return all(x != x and y != y or abs(x - y) <= near for x, y in zip(side, want))
    if not is_(o, due([1, 2])):
        return False
    for left in range(1, zeros):                            # of the copies the tool has `left`; the first pair is skipped
        have = [*range(left), *range(zeros, n)][1:3]
        if len(have) < 2 or have == [1, 2]:
            continue
        if is_(t, due(have)):
            return True
    return False


def _restarted_walk(c, weighted) -> list | None:
    """The share of its time that a walk spends at each node which from any node returns to node 0 with chance 1/5, and from one
    without a way out always. An undirected loop is one way."""
    import numpy as np
    if weighted and any(w < 0 for *_e, w in c.edges):
        return None
    a = _matrix(c, weighted)
    total = a.sum(axis=1)
    p = np.divide(a, total[:, None], out=np.zeros_like(a), where=total[:, None] > 0)
    p[total == 0, 0] = 1.0
    start = np.zeros(c.n)
    start[0] = 0.2
    return [float(x) for x in np.linalg.solve(np.eye(c.n) - 0.8 * p.T, start)]


def walk_stop_digits(n: int, directed: bool, edges) -> float:
    """What NetworkX's PageRank may leave: it ends when a step moves the shares by less than n tol in all (its documentation),
    tol = 1e-14 here, and each step at damping 0.8 moves them by at most 0.8 of the one before, so that 0.8 / (1 - 0.8) = 4
    times the last step is still to come."""
    return 4 * n * 1e-14


@cause
def other_is_restarted_walk(c) -> bool:
    """The other side is the walk of _restarted_walk, each arc alike."""
    return _other_is(c, _restarted_walk(c, False), 1e-13)


@cause
def other_is_restarted_walk_weighted(c) -> bool:
    """The other side is the walk of _restarted_walk, by the weights."""
    return _other_is(c, _restarted_walk(c, True), 1e-13)


@cause
def within_unit(c) -> bool:
    """The tool's values lie between 0 and 1, the largest 1."""
    x = c.flat(c.t)
    return bool(x) and all(0 <= y <= 1 for y in x) and abs(max(x) - 1) <= 1e-9


def _spectrum(a):
    """The eigenvalues of a, kept for the last matrices: those of its strong components, since one that several share is
    returned for the whole matrix only to the root of the rounding (harness/spectral_radius.py). ValueError, so that no cause holds,
    where the solver's largest one is not between the proven bounds (runner/perron.py): then none of the others is known either."""
    return _spectrum_of(a.tobytes(), len(a))


@lru_cache(maxsize=16)
def _spectrum_of(raw, n):
    import numpy as np
    from runner import perron
    from runner.in_words import _parts
    a = np.frombuffer(raw).reshape(n, n)
    if not np.array_equal(a, a.T) and perron.solver_is_off(a):
        raise ValueError("the solver's largest eigenvalue is not the largest there is")
    return np.concatenate([np.linalg.eigvals(a[np.ix_(p, p)]) for p in _parts(a)])


def _leading_modulus_tied(a, tol=1e-9) -> bool:
    import numpy as np
    m = np.sort(np.abs(_spectrum(a)))[::-1] if len(a) else []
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


def _chained_root(m):
    """How many strongly connected parts of the digraph (m[u, v] > 0 an arc) have the leading eigenvalue for their
    own root, where they feed one another so that one eigenvector is left (harness/perron.py): that eigenvalue is
    then defective. 0 otherwise."""
    import numpy as np
    from harness import perron
    from runner.perron import enclosure
    n = m.shape[0]
    down = [set(perron.reached(m, [v])) for v in range(n)]
    parts = {frozenset(x for x in down[v] if v in down[x]) for v in range(n)}
    roots = {p: sum(enclosure(m[np.ix_(sorted(p), sorted(p))])[:2]) / 2 for p in parts}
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
    """The two largest eigenvalues of the undirected network agree within n rounding units, and both sides are
    vectors of length 1 that satisfy the eigenvalue equation: mixtures of the two eigenvectors."""
    import numpy as np
    if c.directed or c.n < 2 or not len(c.t) == len(c.o) == c.n:
        return False
    a = _matrix(c, False)
    v = np.linalg.eigvalsh(a)
    sides = [np.array([r[0] for r in s]) for s in (c.t, c.o)]
    return bool(v[-1] - v[-2] <= c.n * 2.3e-16 * abs(v[-1])) and all(
        np.isfinite(x).all() and x.sum() > 0 and abs(np.linalg.norm(x) - 1) <= 1e-9 and _eigen_equation(a, x, v[-1], 1e-9)
        for x in sides)


def _eigen_equation(a, x, value, near=1e-6) -> bool:
    import numpy as np
    return bool(np.abs(a.T @ x - value * x).max() <= near * np.abs(a).sum(0).max() * np.abs(x).max())


def _is_perron(a, rows) -> bool:
    """Whether the rows are the leading eigenvector of a^T: no value below 0, the largest 1 or the length 1, and
    a^T x = rho x."""
    import numpy as np
    x = np.array([r[0] for r in rows])
    if len(x) != len(a) or not np.isfinite(x).all() or x.min() < -1e-9 or min(abs(x.max() - 1), abs(np.linalg.norm(x) - 1)) > 1e-8:
        return False
    if (a < 0).any() or np.array_equal(a, a.T):
        return _eigen_equation(a, x, max(abs(_spectrum(a))), 1e-8)
    from runner import perron
    root = perron.root(a)
    return root is not None and _eigen_equation(a, x, root, 1e-8) and (root == 0 or perron.judged(a.T, x) == "")      # 0: no cycle, and it is exact


def _rounded_stop(c, weighted, most) -> bool:
    import numpy as np
    if c.directed or not c.edges or c.n > most or len(c.t) != c.n or any(len(r) != 1 or not math.isfinite(r[0]) for r in c.t):
        return False
    cells: dict = defaultdict(float)
    for u, v, w in c.edges:
        cells[u, v] += w if weighted else 1.0
        if u != v:
            cells[v, u] += w if weighted else 1.0
    if min(cells.values()) < 0 or not any(cells.values()):
        return False
    row, col = (np.array(e) for e in zip(*cells))
    w = np.array(list(cells.values()))
    a = np.zeros((c.n, c.n)) if c.n <= 200 else None
    if a is not None:
        a[row, col] = w
    t, x, last = np.array([r[0] for r in c.t]), np.ones(c.n), 0.0
    for _ in range(1_000_000 if c.n <= 200 else 200_000):
        x = a @ x if a is not None else np.bincount(row, w * x[col], minlength=c.n)
        length = math.sqrt(x @ x)
        x = x / length
        off, slack = abs(length - last), 2 * (c.n + 3) * 2.0 ** -53 * length
        if off <= 1e-9 + slack and abs(x / x.max() - t).max() <= 1e-10:
            return True
        if off <= 1e-9 - slack:
            return False
        last = length
    return False


@cause
def iterate_at_a_rounded_stop(c) -> bool:
    """NetworKit's power iteration with the weights (a loop once, from all ones) ends when two successive lengths differ by
    at most 1e-9. A length l of n values is rounded by up to (n + 3) u l, so with large weights the rounding, not the
    iterate, says when. The tool's value is the iterate, to 1e-10, of a step at which the lengths differ by at most 1e-9 and
    the rounding of both, and no earlier step had to end it (1e-9 less the rounding). Not a million steps, and none on more
    than 200 nodes."""
    return _rounded_stop(c, True, 200)


@cause
def iterate_at_a_rounded_stop_unweighted(c) -> bool:
    """iterate_at_a_rounded_stop, every tie of weight 1: on up to 1,000 nodes, above 200 no more than 200,000 steps."""
    return _rounded_stop(c, False, 1000)


def _signs_of_leading(a, stop=1e-14):
    """(x, s, own, stopped) of a square matrix a whose eigenvalue of largest real part is real, single and, one added to
    each, of the largest modulus: x its right eigenvector of a^T of length 1 with a positive sum, s the sign with which
    y <- (a^T + I) y / |y| ends at x from equal numbers, own and stopped the distance from x a dense solver may leave and
    that iteration once a step moves it by less than n `stop` in all. None where a sign rests on a rounding.

    The iteration keeps of its start the part l.1 / l.x along x, l the left eigenvector, and multiplies it by a positive
    number at every step where 1 + lambda > 0: that quotient has the sign. For a symmetric a, l = x and it is the
    sum's. A solver has the vector of a matrix n u |a| away, the iteration one of residual (|a| + 1) n `stop` and its products'
    rounding; either moves x by that times the norm of the group inverse of a^T - lambda I, taken twice for what is
    of second order."""
    import numpy as np
    n, m = len(a), a.T
    vals, vecs = np.linalg.eig(m)
    k = int(np.argmax(vals.real))
    lam, rest = vals[k], np.delete(vals, k)
    if not (a < 0).any() and not np.array_equal(a, a.T):
        from runner import perron
        if perron.solver_is_off(a) is not False:
            return None
    if abs(lam.imag) > 0 or lam.real <= 0 or len(rest) and abs(rest + 1).max() >= (lam.real + 1) * (1 - 1e-9):
        return None
    left, back = np.linalg.eig(a)
    x, l = vecs[:, k].real, back[:, int(np.argmin(abs(left - lam)))].real
    x, l = x / np.linalg.norm(x), l / np.linalg.norm(l)
    if abs(l @ x) <= 1e-9:
        return None
    p = np.outer(x, l) / (l @ x)
    size = np.linalg.norm(m, 2)
    s = np.linalg.norm(np.linalg.inv(m - lam.real * np.eye(n) + p) - p, 2)
    u = 2.0 ** -53
    own = 2 * s * n * u * size + 1e-13
    stopped = own + 2 * s * ((size + 1) * n * stop + n * u * (abs(a).sum(0).max() + 1))
    if stopped > 1e-5 or min(abs(x.sum()), abs(l.sum())) <= 2 * n * own:
        return None
    x = x * np.sign(x.sum())
    return x, float(np.sign(l.sum() * (l @ x))), own, stopped


@cause
def nx_eigenvector_stops_early(c) -> bool:
    """The other side is the Perron vector: of length 1, no element below 0, and A'x = r x to 1e-10 for the leading
    eigenvalue r. The tool's is where NetworkX's documented rule ends: x <- (x + A'x) / |x + A'x| from equal numbers until
    the elements change by less than n 1e-6 in all, run here. With a second eigenvalue next to r a step is that small while the
    vector is still a mixture of the two."""
    import numpy as np

    from runner import perron
    if not c.n or len(c.t) != c.n or len(c.o) != c.n:
        return False
    a = np.zeros((c.n, c.n))
    for u, v, _w in c.edges:
        a[v, u] += 1
        if not c.directed and u != v:
            a[u, v] += 1
    o = np.array(c.flat(c.o))
    r = float(o @ a @ o)
    if not np.isfinite(o).all() or (o < 0).any() or abs(o @ o - 1) > 1e-9 or np.abs(a @ o - r * o).max() > 1e-10 \
            or (root := perron.root(a)) is None or r < root - 1e-9:
        return False
    return _where_networkx_stops(c, a, 100)


def _where_networkx_stops(c, a, steps) -> bool:
    """The tool's vector is the first one of x <- (x + a x) / |x + a x| from equal numbers that differs from the last by less
    than n 1e-6 in all, reached within `steps`."""
    import numpy as np
    x = np.full(c.n, 1.0 / c.n)
    for _step in range(steps):
        last, x = x, x + a @ x
        x = x / np.linalg.norm(x)
        if np.abs(x - last).sum() < c.n * 1e-6:
            return bool(np.abs(np.array(c.flat(c.t)) - x).max() <= 1e-9)
    return False


@cause
def nx_eigenvector_stops_early_weighted(c) -> bool:
    """nx_eigenvector_stops_early with weights and the 21 steps of nxp_eigenvector_weighted_capped, where the weights lie so far
    apart that no bound follows from the norms of the matrix. That the other side is the Perron vector is read off its elements,
    each to its own size: for a nonnegative matrix and a vector above 0 throughout, the largest eigenvalue lies between the least and the
    largest of (A'x)_i / x_i (`_perron_in_digits` says why), here within 1e-10 of each other; and it is the only one of length 1 where the
    network is strongly connected."""
    import numpy as np
    if not c.n or len(c.t) != c.n or len(c.o) != c.n or any(w < 0 for _u, _v, w in c.edges):
        return False
    a = np.zeros((c.n, c.n))
    for u, v, w in c.edges:
        a[v, u] += w
        if not c.directed and u != v:
            a[u, v] += w
    o = np.array(c.flat(c.o))
    if not np.isfinite(o).all() or (o <= 0).any() or abs(o @ o - 1) > 1e-9:
        return False
    reach = (np.eye(c.n) + (a > 0) > 0).astype(float)            # walks of up to 1, 2, 4, ... steps
    for _ in range(c.n.bit_length()):
        reach = (reach @ reach > 0).astype(float)
    share = (a @ o) / o
    if not (reach > 0).all() or not share.max() - share.min() <= 1e-10 * share.max():
        return False
    return _where_networkx_stops(c, a, 21)


@cause
def iteration_ends_at_the_negative(c) -> bool:
    """Both sides have the leading eigenvector of the weight matrix of a digraph, the other side with a positive sum and the
    tool with a negative one, because a power iteration from equal numbers ends there (_signs_of_leading). Each is
    held to its own distance from the vector: the other side to a solver's, the tool to its stopping rule's."""
    import numpy as np
    if not c.directed or not 1 < c.n <= 200 or any(len(v) != c.n or any(len(r) != 1 or not math.isfinite(r[0]) for r in v) for v in (c.t, c.o)):
        return False
    found = _signs_of_leading(_matrix(c, True))
    if found is None or found[1] > 0:
        return False
    x, _s, own, stopped = found
    t, o = (np.array([r[0] for r in v]) for v in (c.t, c.o))
    return bool(np.linalg.norm(t + x) <= stopped and np.linalg.norm(o - x) <= own)


def leading_vector_top(n: int, directed: bool, edges) -> float:
    """How far apart two leading eigenvectors of a digraph's weight matrix that differ in sign alone lie: twice the largest
    element at length 1, and what the rounding of both may add. 0 where the matrix has no such vector."""
    c = Case(n, edges, directed, [], [])
    found = _signs_of_leading(_matrix(c, True)) if directed and 1 < n <= 200 else None
    return float(2 * (abs(found[0]).max() + found[3])) if found else 0.0


@defined
def other_is_perron(c) -> bool:
    """The other side's value is the leading eigenvector of the adjacency matrix."""
    return _is_perron(_matrix(c, False), c.o)


@defined
def other_is_perron_loops_twice(c) -> bool:
    """The other side's value is the leading eigenvector of the weight matrix of an undirected network, a loop twice in it."""
    import numpy as np
    a = _matrix(c, True)
    return not c.directed and _is_perron(a + np.diag(np.diag(a)), c.o)


@defined
def other_is_perron_loops_twice_unweighted(c) -> bool:
    """other_is_perron_loops_twice, every tie of weight 1."""
    import numpy as np
    a = _matrix(c, False)
    return not c.directed and _is_perron(a + np.diag(np.diag(a)), c.o)


def _complex_pairs(c):
    """(a, the eigenvalues of the weight matrix a of a digraph, the largest of them in size, z): z the one of largest real part, one of a
    complex pair and of no other's real part. None where it is real, where another shares it, or where the spectrum is not known to 1e-7."""
    if not c.directed or not 1 < c.n <= 200 or all(w >= 0 for *_e, w in c.edges):
        return None
    a = _matrix(c, True)
    from runner import perron
    known = perron.values(a)
    if known is None or known[1] > 1e-7 * abs(known[0]).max():
        return None
    values = known[0]
    z = max(values, key=lambda y: (y.real, y.imag))
    size = abs(values).max()
    if abs(z.imag) <= 1e-6 * size or sum(abs(y.real - z.real) <= 1e-6 * size for y in values) != 2:
        return None
    return a, values, size, z


def _in_plane(a, rows, z, size) -> bool:
    """Whether the values, their element of largest size 1, are a vector x of the real plane that belongs to the complex pair of z:
    a^T a^T x - 2 Re(z) a^T x + |z|^2 x = 0, and no eigenvector of a^T."""
    import numpy as np
    x = np.array([r[0] for r in rows])
    if len(x) != len(a) or any(len(r) != 1 for r in rows) or not np.isfinite(x).all() or abs(x.max() - 1) > 1e-9 or x.min() < -1 - 1e-9:
        return False
    x = x / np.linalg.norm(x)
    one = a.T @ x
    return bool(np.abs(a.T @ one - 2 * z.real * one + abs(z) ** 2 * x).max() <= 1e-9 * size ** 2 and np.linalg.norm(one - (x @ one) * x) > 1e-6 * size)


@cause
def plane_of_a_complex_pair(c) -> bool:
    """The eigenvalue z of largest real part of the weight matrix a of a digraph is one of a complex pair, so there is no
    leading eigenvector in real numbers. Both sides give a vector of the real plane that belongs to the pair:
    a^T a^T x - 2 Re(z) a^T x + |z|^2 x = 0, its element of largest size 1, and neither is an eigenvector of a^T. Only with a weight below 0 (Perron and
    Frobenius: without one the root is real)."""
    known = _complex_pairs(c)
    return known is not None and all(_in_plane(known[0], rows, known[3], known[2]) for rows in (c.t, c.o))


@cause
def plane_of_a_pair_beside_a_real_root(c) -> bool:
    """As plane_of_a_complex_pair, where a real eigenvalue has the same largest real part as the complex pair: the order by real parts
    does not say which comes first, and the tool's vector is of the real plane of the pair, no eigenvector. On 36 nodes with weights below 0 the
    eigenvalues are 0 and +- i sqrt(3), and python-igraph's vector x solves B B x = -3 x, B the weights into each node."""
    if not c.directed or not 1 < c.n <= 200 or all(w >= 0 for *_e, w in c.edges):
        return False
    a = _matrix(c, True)
    from runner import perron
    known = perron.values(a)
    if known is None or known[1] > 1e-7 * abs(known[0]).max():
        return False
    size = abs(known[0]).max()
    top = [y for y in known[0] if y.real >= max(known[0].real) - 1e-6 * size]
    return any(abs(y.imag) <= 1e-6 * size for y in top) and any(y.imag > 1e-6 * size and _in_plane(a, c.t, y, size) for y in top)


def _near_vector_of_no_cycle(c, rows) -> bool:
    """Whether the values, one a node and the largest 1, are the real part of an eigenvector of B + E, B the weights into each node, for an E of
    2-norm n u ||B||_2 at most (_backward_error): what an iteration that has ended gives, whatever B is. The imaginary part is no longer than
    the real one: B sends vectors to 0 here, and with a long one of them for the imaginary part any values would do. On a ring of nine nodes
    with one tie of weight 0 the two elements before the largest may so be anything small (z and its square, z the number near 0 the
    iteration ended at), and one moved by 1e-9 at a node that has a tie of weight 0 before it is refused.
    Or the vector at length 1, as NetworkX has it. And a vector without an element below 0 may have 0 where the eigenvector
    has a number below 0, as R igraph writes it: the elements that are 0 are then fitted as well, none of them above 0. On m002_cycle of
    seed 20261231600 the six numbers before the largest follow one z, which makes the seventh -3e-11, where R igraph has 0."""
    import numpy as np
    x = _at_length_1(c, rows)
    if x is None:
        return False
    m, most = _matrix(c, True).T, c.n * 2.0 ** -53
    return min(_backward_error(m, x, 1.0)) <= most or x.min() >= 0 and 0 < (x == 0).sum() < c.n and _backward_error_at_0(m, x) <= most


@cause
def near_vectors_without_a_cycle_of_weight(c) -> bool:
    """The ties of a digraph whose weight is not 0 close no cycle, so that every eigenvalue of the weight matrix is 0 and the measure has no value,
    though the ties of weight 0 close one and a tool that looks for a cycle finds it. Rounding puts numbers that are no eigenvalues beside 0, of
    size e^(1 / k) for an error e along k ties, and each side has ended at one of them, as it may: its vector, the largest element 1, is the real
    part of an eigenvector of a matrix within n u ||B||_2 of the weight matrix (_near_vector_of_no_cycle). At which, the start of its iteration
    decides. On a ring of 194 nodes with 37 ties of weight 0 and others below 0 both are so to 3e-16, with 0.29 and 0.71 at one node."""
    if not c.directed or not 1 < c.n <= 1000 or _with_a_cycle(Case(c.n, [e for e in c.edges if e[2] != 0], True, [], [])) or not _with_a_cycle(c):
        return False
    return all(_near_vector_of_no_cycle(c, rows) for rows in (c.t, c.o))


@defined
def plane_of_another_pair(c) -> bool:
    """As plane_of_a_complex_pair, but the tool's vector is of the plane of another complex pair of eigenvalues, whose real part is
    smaller; the other side's is of the pair of largest real part. The plane is one complex eigenvector times any number, of which the real
    part is given, and the method leaves that number to its start: a vector of the plane is all that it asks."""
    known = _complex_pairs(c)
    if known is None:
        return False
    a, values, size, z = known
    return _in_plane(a, c.o, z, size) and any(y.imag > 1e-6 * size and y.real < z.real - 1e-6 * size and _in_plane(a, c.t, y, size) for y in values)


@defined
def other_is_perron_weighted(c) -> bool:
    """The other side's value is the leading eigenvector of the weight matrix."""
    return _is_perron(_matrix(c, True), c.o)


def _of_another_eigenvalue(a, rows, near=1e-9) -> bool:
    """Whether the rows are, at length 1 (NetworkX divides the real part by its own length) and up to a rounding, the real part of an eigenvector of a^T whose eigenvalue z
    is not the leading (Perron) root r: x satisfies a^T a^T x - 2 Re(z) a^T x + |z|^2 x = 0. The Perron vector leaves
    |r - z|^2 x there, so an eigenvalue too near r to tell the two apart is not looked at."""
    import numpy as np
    x = np.array([r[0] for r in rows])
    if len(x) != len(a) or not np.isfinite(x).all() or abs(np.linalg.norm(x) - 1) > 1e-9 or x.sum() < -1e-6 or abs(x).max() < 1 / len(x):
        return False
    z = _spectrum(a)
    root = max(y.real for y in z)
    size = abs(z).max() ** 2
    one, two = a.T @ x, a.T @ (a.T @ x)
    return any(np.abs(two - 2 * y.real * one + abs(y) ** 2 * x).max() <= near * size * abs(x).max()
               for y in z if abs(y - root) ** 2 > 1e-5 * size)


@cause
def tool_of_another_eigenvalue(c) -> bool:
    """The tool's value is an eigenvector of another eigenvalue than the leading one (_of_another_eigenvalue)."""
    return _of_another_eigenvalue(_matrix(c, False), c.t)


@cause
def tool_of_another_eigenvalue_weighted(c) -> bool:
    """As tool_of_another_eigenvalue, of the weight matrix."""
    return _of_another_eigenvalue(_matrix(c, True), c.t)


def _perron_in_digits(c, start, steps=40) -> tuple[list[float], float] | None:
    """The leading eigenvector x of the weight matrix of a strongly connected digraph without a negative weight, B x = r x, B
    the arcs into each node, at length 1, and r: in 100 digits, for a matrix whose spectrum double precision does not know.
    With t the largest (B x)_v / x_v of a positive x, solve (t I - B) y = x and take y for x. t falls to r,
    and r lies between the least and the largest of those ratios for every positive x (with u > 0 and u'B = r u', B x <= t x gives
    r u'x = u'B x <= t u'x, and so from below), so the end, where
    they are within 1e-40 of one another, needs no trust in the way there. `start` is only where it begins, the ones
    where it has no positive value. None on more than 200 nodes or after `steps` steps."""
    n = c.n
    if not c.directed or not 1 < n <= 200 or any(not 0 <= w < math.inf for *_e, w in c.edges) or len(start) != n:
        return None
    if any(len(r) < n for r in c.reach([e for e in c.edges if e[2] > 0], True)):
        return None
    into: list[dict] = [{} for _ in range(n)]
    with localcontext() as ctx:
        ctx.prec = 100
        for u, v, w in c.edges:
            if w:
                into[v][u] = into[v].get(u, Decimal(0)) + Decimal(w)
        good = all(math.isfinite(a) and a > 0 for a in start)
        x = [Decimal(a) if good else Decimal(1) for a in start]
        for _ in range(steps):
            ratios = [sum((w * x[u] for u, w in r.items()), Decimal(0)) / x[v] for v, r in enumerate(into)]
            top = max(ratios)
            if top - min(ratios) <= top * Decimal("1e-40"):
                size = sum(a * a for a in x).sqrt()
                return [float(a / size) for a in x], float(top)
            shift = top * (1 + Decimal("1e-60"))
            rows = [{u: -w for u, w in r.items()} for r in into]
            for v, r in enumerate(rows):
                r[v] = shift + r.get(v, Decimal(0))
            for k in range(n):                          # an M-matrix: every pivot is positive, no exchange of rows
                for i in range(k + 1, n):
                    f = rows[i].pop(k, None)
                    if f:
                        f /= rows[k][k]
                        for j, a in rows[k].items():
                            if j > k:
                                rows[i][j] = rows[i].get(j, Decimal(0)) - f * a
                        x[i] -= f * x[k]
            for k in reversed(range(n)):
                x[k] = (x[k] - sum((a * x[j] for j, a in rows[k].items() if j > k), Decimal(0))) / rows[k][k]
            top = max(x)
            x = [a / top for a in x]
            if min(x) <= 0:
                return None
    return None


@cause
def other_is_perron_in_digits(c) -> bool:
    """The other side's value is the leading eigenvector of the weight matrix, worked out in 100 digits
    (_perron_in_digits), every element at length 1 within 1e-7. A power iteration stops at a step of n 1e-14 while the error is as many times
    larger as the iteration is slow: 1e-8 on a ring of 60 nodes."""
    y = _at_length_1(c, c.o)
    if y is None:
        return False
    got = _perron_in_digits(c, y)
    return got is not None and max(abs(a - b) for a, b in zip(got[0], y)) <= 1e-7


def _at_length_1(c, rows):
    """The numbers, one a node, at length 1, where they are given so or with the largest 1; None where they are not."""
    import numpy as np
    x = np.array([r[0] for r in rows])
    if len(x) != c.n or any(len(r) != 1 for r in rows) or not np.isfinite(x).all():
        return None
    size = float(np.linalg.norm(x))
    return x / size if abs(size - 1) <= 1e-9 or abs(x.max() - 1) <= 1e-9 else None


def _backward_error_at_0(m, x) -> float:
    """As _backward_error for a complex eigenvalue z + i b, the elements of x that are 0 fitted with y, z and b (Gauss-Newton), and then, z and b
    held, again with 0 for the largest that came out above 0, until none does by more than 1e-18 (in a part of the network with one number above 0 alone, the sign of the
    next is free). The e of that vector, whichever it is; |y| at most 1."""
    import numpy as np
    n, size, at, x = len(x), float(np.linalg.norm(m, 2)), np.flatnonzero(x == 0), x.copy()
    one, given = m @ x, x.copy()
    z, b = np.linalg.lstsq(np.c_[one, x], m @ one, rcond=None)[0]
    z, b = z / 2, -b - z * z / 4
    if not b > 0:
        return math.inf
    b, eye = math.sqrt(b), np.eye(n)
    y = (z * x - one) / b
    for _ in range(12):
        left = np.r_[m @ x - z * x + b * y, m @ y - z * y - b * x]
        move = np.linalg.lstsq(np.block([[b * eye, -x[:, None], y[:, None], (m - z * eye)[:, at]],
                                         [m - z * eye, -y[:, None], -x[:, None], -b * eye[:, at]]]), -left, rcond=1e-15)[0]
        y, z, b = y + move[:n], z + move[n], b + move[n + 1]
        x[at] += move[n + 2:]
        if not (np.isfinite(y).all() and np.isfinite(x).all() and b > 0):
            return math.inf
    both = np.block([[b * eye, (m - z * eye)[:, at]], [m - z * eye, -b * eye[:, at]]])
    want = np.r_[z * given - m @ given, b * given]
    free, got = np.ones(n + len(at), bool), np.zeros(n + len(at))
    while True:
        got[:] = 0.0
        got[free] = np.linalg.lstsq(both[:, free], want, rcond=1e-15)[0]
        top = n + int(got[n:].argmax())
        if got[top] <= 1e-18:
            break
        free[top] = False           # one at a time: held at 0, it turns the ones before it below 0
    y = got[:n]
    return float(np.linalg.norm(both @ got - want)) / math.sqrt(given @ given + got[n:] @ got[n:] + y @ y) / size if y @ y <= 1 else math.inf


def _backward_error(m, x, most=math.inf) -> list[float]:
    """e: x is the real part of an eigenvector of m + E, E of 2-norm e ||m||_2 and no less; for a real eigenvalue, and
    for a complex one where there is one. With x + i y, z + i b and what is left over of
    the equation, p = m x - z x + b y and q = m y - z y - b x, the least E (complex, if need be) has the 2-norm |p + i q| / |x + i y|; y, z and b are fitted by least squares (Gauss-Newton).
    `most`: the largest |y| that counts, x being of length 1. Without it a matrix that sends some k to 0 makes every x such a real part, of
    x + i K k for a K large enough, and the number says nothing."""
    import numpy as np
    n, size, one = len(x), float(np.linalg.norm(m, 2)), m @ x
    z = float(x @ one)
    out = [float(np.linalg.norm(one - z * x)) / size]
    z, b = np.linalg.lstsq(np.c_[one, x], m @ one, rcond=None)[0]
    z, b = z / 2, -b - z * z / 4
    if not b > 0:
        return out
    b, eye, best = math.sqrt(b), np.eye(n), math.inf
    y = (z * x - one) / b
    for _ in range(12):
        left = np.r_[one - z * x + b * y, m @ y - z * y - b * x]
        if y @ y <= most ** 2:
            best = min(best, float(np.linalg.norm(left)) / math.sqrt(1 + y @ y) / size)
        move = np.linalg.lstsq(np.block([[b * eye, -x[:, None], y[:, None]], [m - z * eye, -y[:, None], -x[:, None]]]), -left, rcond=None)[0]
        y, z, b = y + move[:n], z + move[n], b + move[n + 1]
        if not (np.isfinite(y).all() and b > 0):
            break
    return [*out, best]


@cause
def tool_of_a_matrix_within_rounding(c) -> bool:
    """Double precision does not determine the leading eigenvector of the weight matrix A' to the tolerance of the entries: a
    rounding of n u ||A||_2 (what a backward-stable eigensolver may leave: the measure of the definition's own
    `determined`) moves the leading eigenvalue r by n u ||A||_2 / (l.x), l and x its left and right vectors of length 1
    (Wilkinson's condition number, both vectors in 100 digits), and that is more than 1e-9 r. And the tool's vector, brought to length 1,
    its sum not negative, is right for such a matrix: the real part of an eigenvector of A' + E, ||E||_2 <= n u ||A||_2.
    On a ring whose weights span twelve orders of magnitude such an E moves 1.68 to 10. Which E, and so which vector, is the
    solver's: the cause does not say which vector comes out, but that it is one of those."""
    import numpy as np
    x = _at_length_1(c, c.t)
    if x is None or x.sum() < 0:
        return False
    got = _perron_in_digits(c, [r[0] for r in c.o])
    left = got and min(got[0]) > 0 and _perron_in_digits(Case(c.n, [(v, u, w) for u, v, w in c.edges], True, [], []), [1 / a for a in got[0]], 200)    # on a ring l_v = 1 / x_v
    if not left:
        return False
    m, u = _matrix(c, True).T, c.n * 2.0 ** -53
    if u * np.linalg.norm(m, 2) <= 1e-9 * got[1] * sum(a * b for a, b in zip(left[0], got[0])):
        return False
    return min(_backward_error(m, x)) <= u


def _missed_leading(c, weighted) -> bool:
    """The tool's vector is not of the leading eigenvalue of a digraph's matrix a^T, in one of the ways that R igraph's Arnoldi
    iteration misses it: 0 at every node where another eigenvalue has at least 19/20 of the leading one's size (0.92 above 150 nodes: 19.62 beside
    21.15 on 211; 0.7 there if that one is a number below 0: -1.432 beside 2.010 on 190), or with weights on
    three nodes, a loop among them, with three real eigenvalues and the second at least 2/5 of the leading one's size (seen, not derived:
    on 163 of 7,133 random networks of three nodes, from 0.43 on, the same in every call; on none of 26,588 of four to nine whose
    second is below 19/20), the real part of
    an eigenvector of another eigenvalue (to a thousandth, above 100 nodes to three: it has not converged to that one either), that real part with its values below 0 set to 0
    (_positive_part_of_another, every element to 1e-8), or where the leading eigenvalue r is repeated a vector x that is no eigenvector, though
    x a^T x is r within a two-hundredth (1.00003 for 1; 1.0039 for 1, which is there four times). The largest element of each is 1 in size."""
    import numpy as np
    x, a = np.array(c.flat(c.t), dtype=float), _matrix(c, weighted)
    if not c.directed or len(x) != c.n or not np.isfinite(x).all() or not a.any() or not _leading_verdict(weighted, c, c.t):
        return False
    z = _spectrum(a)
    size, root = np.sort(abs(z)), max(z.real)
    if not x.any():
        three = weighted and c.n == 3 and a.diagonal().any() and abs(z.imag).max() <= 1e-9 * size[-1]
        second = z[np.argsort(abs(z))[-2]] if len(z) > 1 else 0
        below = second.real < 0 and abs(second.imag) <= 1e-9 * size[-1]
        near = 0.4 if three else 0.95 if c.n <= 150 else 0.7 if below else 0.92
        return len(z) > 1 and size[-2] >= near * size[-1] > 1e-9 * abs(a).max()
    if abs(abs(x).max() - 1) > 1e-9:
        return False                    # igraph divides its vector by the largest element
    top, x = x.max(), x / np.linalg.norm(x)
    if sum(abs(z - root) <= 1e-6 * size[-1]) > 1:
        return bool(abs(top - 1) <= 1e-9 and abs(x @ a.T @ x - root) <= 5e-3 * size[-1])
    return _of_another_eigenvalue(a, [(y,) for y in (x if x.sum() >= 0 else -x)], 3e-3 if c.n > 100 else 1e-3) or _positive_part_of_another(a, x, root, size[-1])


def _positive_part_of_another(a, x, root, size) -> bool:
    """x, at its own scale, is what R igraph makes of a converged eigenvector y of a^T whose eigenvalue z is not the leading one r: the real
    part of y, its values below 0 set to 0 (on 65 nodes with the eigenvalues 1.365, 1.203 and 0.505 + 1.074 i, 1.187 in size, the vector of
    the third, 0 at 49 nodes of which 20 have a score). z is an eigenvalue with one vector, at least a thousandth of the largest size from r
    and a millionth from every other but its conjugate; the turn of y in the complex plane (for a real z its sign) is fitted to the elements
    of x above 0, which have to be more than the numbers fitted, and every element of x is then the one worked out to 1e-8 of the largest."""
    import numpy as np
    top = float(x.max())
    if not top > 0 or x.min() < 0:
        return False
    x, on = x / top, x > 0
    values, vectors = np.linalg.eig(a.T)
    for k, z in enumerate(values):
        if z.imag < 0 or abs(z - root) <= 1e-3 * size:
            continue
        if any(abs(z - y) <= 1e-6 * size for j, y in enumerate(values) if j != k):
            continue
        y = vectors[:, k]
        parts = np.c_[y.real, -y.imag] if z.imag > 1e-6 * size else y.real[:, None]
        if on.sum() <= parts.shape[1]:
            continue
        due = np.maximum(parts @ np.linalg.lstsq(parts[on], x[on], rcond=None)[0], 0)
        if np.abs(due - x).max() <= 1e-8:
            return True
    return False


@cause
def vector_of_a_near_eigenvalue(c) -> bool:
    """The tool's vector x belongs to a complex number z that double precision cannot tell from an eigenvalue of the adjacency matrix, B the arcs
    into each node, though it is none: B y = z y holds to n u ||B||_2 (the least singular value of B - z), where the largest eigenvalue r lies elsewhere.
    A digraph of long paths has such numbers all around 0: along k arcs without a way back an error e at the first node lets every z of size e^(1 / k) through.
    x is the real part of y, its negative values set to 0 and its largest to 1. It is worked out so: at a node where x is above 0, as at all
    that lead there in one step and in two, B B x - s B x + p x = 0 with s = z + z*, p = |z|^2, which gives z where three such nodes or more agree; then y is the
    one vector that B - z sends to 0, its turn in the complex plane fitted to x. Every element of x has to be the one worked
    out to 1e-8. (The residual of a finished iteration would be rounding; on a path of 115 nodes the tool's is 3e-9, seen and not derived.)"""
    import numpy as np
    x = np.array(c.flat(c.t), dtype=float)
    if not c.directed or len(x) != c.n or not 4 <= c.n <= 1000 or not np.isfinite(x).all() or x.min() < 0 or abs(x.max() - 1) > 1e-9:
        return False
    b = _matrix(c, False).T
    from runner import in_words
    r = max(z.real for p in in_words._parts(b) for z in np.linalg.eigvals(b[np.ix_(p, p)]))
    size, on = float(np.linalg.norm(b, 2)), x > 0
    one = on & ~(b @ ~on > 0)                       # nothing that leads there is 0, or below 0 and written as 0
    two = one & ~(b @ ~one > 0)
    first, second = b @ x, b @ (b @ x)
    two &= first > 1e-3                             # the others say little of z
    if two.sum() < 3:
        return False
    s, p = np.linalg.lstsq(np.c_[first, -x][two], second[two], rcond=None)[0]
    if not p > s * s / 4:
        return False                                # a real number, or none
    z = complex(s / 2, math.sqrt(p - s * s / 4))
    if abs(z - r) ** 2 <= 1e-5 * size ** 2 or abs(z) >= r:
        return False
    _left, sizes, right = np.linalg.svd(b - z * np.eye(c.n))
    if sizes[-1] > c.n * 2.0 ** -53 * size or sizes[-2] <= 1e-3 * size:
        return False                                # no eigenvalue even in double precision, or more than one vector
    y = right[-1].conj()
    parts = np.c_[y.real, -y.imag]
    due = np.maximum(parts @ np.linalg.lstsq(parts[on], x[on], rcond=None)[0], 0)
    return bool(np.abs(due - x).max() <= 1e-8)


def _leading_verdict(weighted, c, rows) -> str | None:
    """What the rule of runner/in_words.py says of the rows as a leading eigenvector with the largest number 1."""
    from runner import in_words
    return in_words.leading_eigenvector(weighted, loops=2, scale="max")(c, c.flat(rows))


@cause
def missed_repeated_leading_vector(c) -> bool:
    """As missed_leading_vector, where the leading eigenvalue is repeated and the tool's vector is not 0."""
    import numpy as np
    if not any(c.flat(c.t)) or not _missed_leading(c, False):
        return False
    z = _spectrum(_matrix(c, False))
    root, size = max(z.real), np.abs(z).max()
    return sum(bool(abs(x - root) <= 1e-6 * size < math.inf) for x in z) > 1


def _vector_of_a_ring(c) -> list[float] | None:
    """The leading eigenvector of the weights of a directed ring, the largest element 1: each node has one arc in and one out, they join all, and
    the weights are above 0. Every eigenvalue has the size of the geometric mean r of the weights, one of them is r, and x_v = w x_u / r along
    each arc u -> v: above 0 at every node, and the only such vector up to its length. None on any other network."""
    out = {u: (v, w) for u, v, w in c.edges}
    if not c.directed or c.n < 3 or not len(c.edges) == len(out) == len({v for v, _w in out.values()}) == c.n or not all(0 < w < math.inf for *_e, w in c.edges):
        return None
    mean = math.fsum(math.log(w) for *_e, w in c.edges) / c.n
    logs, v = {0: [0.0]}, 0
    for _ in range(c.n - 1):
        u, (v, w) = v, out[v]
        if v in logs:
            return None                     # more rings than one
        logs[v] = [*logs[u], math.log(w) - mean]
    size = {v: math.fsum(x) for v, x in logs.items()}
    top = max(size.values())
    return [math.exp(size[v] - top) for v in range(c.n)]


@cause
def zeros_on_a_ring_of_arcs(c) -> bool:
    """The tool gives 0 at every node of a directed ring whose weights are above 0, where the one vector is above 0 everywhere (_vector_of_a_ring).
    As leading_modulus_tied_weighted, for weights so far apart that an eigensolver in double precision has not the spectrum."""
    return len(c.t) == c.n and not any(x != 0 for r in c.t for x in r) and _vector_of_a_ring(c) is not None


@defined
def other_is_of_a_ring_within_rounding(c) -> bool:
    """The other side's vector on a directed ring is that of a matrix within a rounding of its weights (tool_of_a_matrix_within_rounding)."""
    x = _vector_of_a_ring(c)
    return x is not None and tool_of_a_matrix_within_rounding(Case(c.n, c.edges, c.directed, c.o, [(y,) for y in x]))


@cause
def missed_leading_vector(c) -> bool:
    """The tool's vector is not of the leading eigenvalue of the adjacency matrix (_missed_leading)."""
    return _missed_leading(c, False)


@cause
def missed_leading_vector_weighted(c) -> bool:
    """As missed_leading_vector, of the weight matrix."""
    return _missed_leading(c, True)


def _second_vector(c, weighted) -> bool:
    """The largest eigenvalue r of a digraph's matrix B, the arcs into each node, has one eigenvector e and is repeated all
    the same: (B - r) z = e has a solution. The tool's vector is not e but the z at right angles to e, its negative values set to 0,
    the largest set to 1. e and z / |z| are the first two columns of a Schur form of B, of which only the first is an eigenvector."""
    import numpy as np
    x = np.array(c.flat(c.t), dtype=float)
    if not c.directed or len(x) != c.n or not 2 <= c.n <= 1000 or not np.isfinite(x).all():
        return False
    b = _matrix(c, weighted).T
    from runner import in_words, perron
    r = max((z.real for p in in_words._parts(b) for z in np.linalg.eigvals(b[np.ix_(p, p)])))
    if (b >= 0).all() and perron.solver_is_off(b) is not False:
        return False
    left, sizes, right = np.linalg.svd(b - r * np.eye(c.n))
    if r <= 0 or sizes[-1] > 1e-9 * sizes[0] or sizes[-2] <= 1e-9 * sizes[0]:
        return False                    # no cycle, or two eigenvectors
    e = right[-1]
    z = right[:-1].T @ ((left[:, :-1].T @ e) / sizes[:-1])          # at right angles to e
    if np.abs(b @ z - r * z - e).max() > 1e-6:
        return False                    # r is there once: no second vector
    z = np.maximum(z if z[np.abs(z).argmax()] > 0 else -z, 0)
    return bool(np.abs(z / z.max() - x).max() <= 1e-6)


def _with_a_cycle(c) -> bool:
    """Whether the arcs close a cycle, a loop among them; an undirected network with an edge does."""
    if not c.directed:
        return bool(c.edges)
    into = {v: {a for a, b, _w in c.edges if b == v} for v in range(c.n)}
    while ends := [v for v, a in into.items() if not a & into.keys()]:
        for v in ends:
            del into[v]
    return bool(into)


@cause
def second_vector_without_a_cycle_weighted(c) -> bool:
    """As second_vector_of_a_block, where a digraph with a weight below 0 has no cycle: every eigenvalue of B, the weights into each node, is 0 and
    repeated. The tool's vector x, its largest element 1, is no eigenvector, but B x is one, and at right angles to x: B x is not 0, and B B x and
    x' B x are."""
    import numpy as np
    x = np.array(c.flat(c.t), dtype=float)
    if not c.directed or len(x) != c.n or not 2 <= c.n <= 1000 or not np.isfinite(x).all() or abs(x.max() - 1) > 1e-9 \
            or all(w >= 0 for *_e, w in c.edges):
        return False
    if _with_a_cycle(c):
        return False
    b = _matrix(c, True).T
    size, once = np.linalg.norm(b, 2), b @ x
    return bool(np.linalg.norm(once) > 1e-3 * size and np.linalg.norm(b @ once) <= 1e-9 * size ** 2
                and abs(x @ once) <= 1e-9 * size)


@per_graph
def _gephi_iteration(c) -> list[float] | None:
    """Gephi's eigenvector centrality of the network without its weights (F014): a million steps z = z + B x, x = z / max z from x = 1, B the
    ties into each node, one by one. At most 60 nodes, some seconds."""
    import numpy as np
    if not 0 < c.n <= 60:
        return None
    b, z, x = np.zeros((c.n, c.n)), np.zeros(c.n), np.ones(c.n)
    for u, v, _w in c.edges:
        b[v, u] += 1
        if not c.directed and u != v:
            b[u, v] += 1
    if not b.any():
        return [0.0] * c.n
    for _ in range(10 ** 6):
        z += b @ x
        x = z / z.max()
    return x.tolist()


@cause
def other_is_vector_of_0_weighted(c) -> bool:
    """On a digraph without a cycle, where every eigenvalue is 0: the other side is the one vector y with B y = 0, B the weights into each
    node, its element of largest size 1 or -1; or it is Gephi's iteration without the weights. Where B y = 0 has more than one such
    vector, as on most of these networks, none of them is the one due, and the rule says nothing of them."""
    import numpy as np
    y = np.array(c.flat(c.o), dtype=float)
    if len(y) != c.n or not 1 < c.n <= 1000 or not np.isfinite(y).all() or _with_a_cycle(c):
        return False
    _u, s, rows = np.linalg.svd(_matrix(c, True).T)
    one = rows[-1] / np.abs(rows[-1]).max()
    if s[-2] > 1e-6 * s[0] and min(np.abs(y - one).max(), np.abs(y + one).max()) <= 1e-9:
        return True
    return _is(c, _gephi_iteration(c) or [math.nan], c.o)


@cause
def second_vector_of_a_block(c) -> bool:
    """The tool gives the second vector of the leading eigenvalue's block for the eigenvector (_second_vector)."""
    return _second_vector(c, False)


@cause
def second_vector_of_a_block_weighted(c) -> bool:
    """As second_vector_of_a_block, of the weight matrix."""
    return _second_vector(c, True)


@cause
def only_zero_ties_close_cycles(c) -> bool:
    """A digraph without weights below 0 has a cycle, and none whose ties all have a weight above 0."""
    def cyclic(ties):
        left = {v for u, v, _w in ties} & {u for u, v, _w in ties}
        while ends := {u for u in left if not any(a == u and b in left for a, b, _w in ties)}:
            left -= ends
        return bool(left)
    return c.directed and all(w >= 0 for *_e, w in c.edges) and cyclic(c.edges) and not cyclic([e for e in c.edges if e[2] > 0])


@defined
def other_is_leading_vector(c) -> bool:
    """The other side's vector is of the leading eigenspace of the adjacency matrix (runner/in_words.py)."""
    return _leading_verdict(False, c, c.o) == ""


@defined
def other_is_leading_vector_weighted(c) -> bool:
    """As other_is_leading_vector, of the weight matrix."""
    return _leading_verdict(True, c, c.o) == ""


@cause
def zero_eigenvalue_inverted(c) -> bool:
    """Resistance distances: the other side's are d_ii + d_jj - 2 d_ij of the inverse of L + J / n (every edge of conductance 1).
    The tool's inverse of L holds 1 / (n z) in every entry too, z the rounding of the eigenvalue 0. That cancels but for the
    last digit of such a number: all its values are multiples of one power of 2, no larger than the last digit of
    1 / (n z) for the least z that is not cut off (1e-15 of the largest eigenvalue), and lie within six of it."""
    import numpy as np
    if len(c.t) != c.n or len(c.o) != c.n or c.n < 2 or any(len(r) != c.n for r in c.t + c.o):
        return False
    lap = np.zeros((c.n, c.n))
    for u, v, _w in c.ties:
        for i, j in ((u, v), (v, u)):
            lap[i, i] += 1
            lap[i, j] -= 1
    if len(c.reach(c.ties, False)[0]) < c.n:
        return False
    inv, top = np.linalg.inv(lap + 1 / c.n), np.linalg.eigvalsh(lap)[-1]
    right, t = np.add.outer(inv.diagonal(), inv.diagonal()) - inv - inv.T, np.array(c.t)
    unit = math.ulp(1 / (c.n * 1e-15 * top))
    while unit > 1e-9 and np.isfinite(t).all() and (t / unit != np.round(t / unit)).any():
        unit /= 2
    return bool(unit > 1e-9 and np.abs(np.array(c.o) - right).max() <= 1e-9 and np.abs(t - right).max() <= 6 * unit)


def _loop_digits(n: int, directed: bool, edges) -> list[float]:
    """For each node how far its degree less its loop may lie from the sum of its other weights in double precision, both
    taken with the loop: of k weights at the node each sum adds k roundings of at most u of the sum of their sizes."""
    size, count, loop = [0.0] * n, [0] * n, [False] * n
    for u, v, w in edges:
        for x in {u} if directed or u == v else {u, v}:
            size[x] += abs(w)
            count[x] += 1
        loop[u] |= u == v
    return [2 * (k + 1) * 2.0 ** -53 * s if on else 0.0 for k, s, on in zip(count, size, loop)]


@cause
def loop_added_and_taken_off(c) -> bool:
    """The Laplacian D - A: the other side's is that of the weights without the loops, exact; the tool's is the same but on
    the diagonal at a node with a loop, whose weight is added to the degree and taken off again, and there within
    _loop_digits of it."""
    right = [[Fraction(0)] * c.n for _ in range(c.n)]
    for u, v, w in c.edges:
        for a, b in ((u, v),) if c.directed or u == v else ((u, v), (v, u)):
            if a != b:
                right[a][a] += Fraction(w)
                right[a][b] -= Fraction(w)
    t, o, room = c.flat(c.t), c.flat(c.o), _loop_digits(c.n, c.directed, c.edges)
    if not len(t) == len(o) == c.n * c.n or not all(map(math.isfinite, t + o)):
        return False
    want = [float(x) for r in right for x in r]
    near = lambda x, y, more: abs(x - y) <= c.abs + c.rel * abs(y) + more      # noqa: E731
    return all(near(y, x, 0) for x, y in zip(want, o)) and all(
        near(y, x, room[i // c.n] if i % (c.n + 1) == 0 else 0) for i, (x, y) in enumerate(zip(want, t)))


def _resistance_laplacian(n: int, edges):
    """The Laplacian of the network whose weights are resistances, loops left out, parallel conductances added; None where
    a weight is no resistance or the network falls apart."""
    import numpy as np
    from fuzz import compare
    g = np.zeros((n, n))
    for u, v, w in edges:
        if u != v:
            if not 0 < w < math.inf:
                return None
            g[u, v] += 1 / w
            g[v, u] += 1 / w
    return np.diag(g.sum(axis=1)) - g if n > 1 and max(compare._labels(g)) == 0 else None


def inverted_zero_digits(n: int, directed: bool, edges) -> float:
    """How far NetworkX's resistance distances may lie from the right ones where it inverts the eigenvalue 0 of the Laplacian
    (F102): six of the last digit of 1 / (n z), z = 1e-15 of the largest eigenvalue, the least that is not cut off. 0 where
    the weights are no resistances of a connected network."""
    import numpy as np
    lap = None if directed else _resistance_laplacian(n, edges)
    return 0.0 if lap is None else 6 * math.ulp(1 / (n * 1e-15 * float(np.linalg.eigvalsh(lap)[-1])))


@cause
def zero_eigenvalue_inverted_weighted(c) -> bool:
    """As zero_eigenvalue_inverted, the weights resistances. NetworkX takes a self-loop into the degree and off again, so the
    eigenvalue 0 comes out as far from 0 as the largest degree is rounded, and is inverted more often than without loops.
    The other side's distances are those of the Laplacian inverted in decimal arithmetic."""
    import numpy as np
    from fuzz import compare
    if c.directed or len(c.t) != c.n or len(c.o) != c.n or any(len(r) != c.n for r in c.t + c.o) or c.n > compare.EXACT_INVERSE:
        return False
    lap = _resistance_laplacian(c.n, c.edges)
    if lap is None:
        return False
    y, t = compare._exact_pseudo_inverse(np.diag(np.diag(lap)) - lap), np.array(c.t)
    right = np.add.outer(y.diagonal(), y.diagonal()) - y - y.T
    unit, least = inverted_zero_digits(c.n, False, c.edges) / 6, 1e-9 * right.max()
    while unit > least and np.isfinite(t).all() and (t / unit != np.round(t / unit)).any():
        unit /= 2
    return bool(unit > least and np.abs(np.array(c.o) - right).max() <= least and np.abs(t - right).max() <= 6 * unit)


def _inverted_tree(c, pairs: bool):
    """(right values, rooms, unit) of the two causes below: of each edge the probability that a random spanning tree (all
    weights 1) holds it, R, or of each two e, f of the first eight edges R_e R_f - K^2, K = (R(a, d) + R(b, c) - R(a, c) -
    R(b, d)) / 2. NetworkX's R lies within r = six units of the right one (inverted_zero_digits), so K within 2 r and the
    difference of the products within r (R_e + R_f) + r^2 + 4 r |K| + 4 r^2. None where the network falls apart."""
    import numpy as np
    ends = [(u, v) for u, v, _w in c.edges][:PAIRED if pairs else None]
    ones = [(u, v, 1.0) for u, v, _w in c.edges]
    lap = None if c.directed else _resistance_laplacian(c.n, ones)
    if lap is None:
        return None
    r = inverted_zero_digits(c.n, False, ones)
    inv = np.linalg.inv(lap + 1 / c.n)
    y = np.array([[inv[a, x] + inv[b, z] - inv[a, z] - inv[b, x] for x, z in ends] for a, b in ends])
    if not pairs:
        return [y[e, e] for e in range(len(ends))], [r] * len(ends), r / 6
    at = [(e, f) for e in range(len(ends)) for f in range(e + 1, len(ends))]
    return ([y[e, e] * y[f, f] - y[e, f] ** 2 for e, f in at],
            [r * (y[e, e] + y[f, f]) + 5 * r * r + 4 * r * abs(y[e, f]) for e, f in at], (r / 6) ** 2 / 4)


def _inverted_tree_digits(pairs: bool):
    def bound(n: int, directed: bool, edges) -> float:
        """The largest room of a value (_inverted_tree)."""
        got = _inverted_tree(Case(n, edges, directed, [], []), pairs)
        return max(got[1], default=0.0) if got else 0.0
    return bound


TIED_RITZ = 8                 # units of 2^-53 of sigma_1^2 (tied_singular_vector): measured, and below the bound that is derived there


@defined
def tied_singular_vector(c) -> bool:
    """The authorities of scikit-network's HITS (SciPy's svds, ARPACK) where the largest singular value sigma_1 is there more than once. The solver gives
    y = V s, V its basis of orthonormal vectors and s a unit eigenvector, for the largest eigenvalue, of the small matrix T = V' M V (M = A'A or
    AA'), worked out with a backward error F: y' M y = s' T s >= sigma_1^2 - 2 |F| once a vector of the leading space has converged in V.
    So the loss sigma_1^2 - y' M y is bounded, whatever the vector's angle to the leading space: with the error that fuzz/compare.py allows a
    method on n unknowns, |F| <= 2 tau(n) sigma_1^2, by 4 tau(n) sigma_1^2, 128 units of 2^-53 sigma_1^2 at the least. The angle a has no
    such bound of the form error over gap: T has two eigenvalues that are one number in double precision, one of a vector that has converged
    and one of a copy that has not, and which mixture of the two comes out is the rounding's. It costs a^2 (sigma_1^2 - sigma_i^2),
    sigma_i the singular values that a falls on, so a may be as large as the root of the loss over the gap. The bound asked here is the
    stricter 8 units, which is measured and not derived: at most 3.9 in 257,450 vectors of 128,833 random networks (scikit-network 0.33.5) and
    5.8 in the 28,362 of 14,181 bipartite networks and cycles of up to 60 nodes (SciPy 1.18.1's svds from the same start, a up to 2.6e-8);
    a is 5.1e-11 on the cycle of 40 nodes that showed it. The other side's vector lies in the leading space to 1e-9, and
    both are of sum 1 with nothing below 0."""
    import numpy as np
    from runner import hits_spectrum
    t, o = c.flat(c.t), c.flat(c.o)
    if len(t) != c.n or len(o) != c.n or not all(map(math.isfinite, t + o)) or min(t + o) < 0 or abs(math.fsum(t) - 1) > 1e-9:
        return False
    a = hits_spectrum.hits_matrix(c.n, c.directed, [(u, v) for u, v, _w in c.edges], "once")
    sp = hits_spectrum.classify(a)
    if len(sp.cluster) < 2:
        return False
    y = np.array(t) / np.linalg.norm(t)
    values, q = np.linalg.eigh(a.T @ a)
    below = slice(0, c.n - len(sp.cluster))
    lost = float(((q[:, below].T @ y) ** 2 * (values[-1] - values[below])).sum())
    return hits_spectrum.subspace_check(sp, o, "authorities", "sum", 0.0, 1e-9)[0] and lost <= TIED_RITZ * 2.0 ** -53 * values[-1]


def _zero_inverted_in_trees(c, pairs: bool) -> bool:
    """The other side is the right probabilities; the tool's values lie within the rooms of _inverted_tree and are multiples of
    one power of 2, which a rounding elsewhere does not make them: of 1e-9 at least for an edge, of 1e-13 for a pair."""
    import numpy as np
    got = _inverted_tree(c, pairs)
    if got is None:
        return False
    right, rooms, unit = got
    t, o, least = np.array(c.flat(c.t)), np.array(c.flat(c.o)), 1e-13 if pairs else 1e-9
    if not len(t) == len(o) == len(right) > 0 or not np.isfinite(t).all():
        return False
    while unit > least and (t / unit != np.round(t / unit)).any():
        unit /= 4 if pairs else 2
    return bool(unit > least and np.abs(o - right).max() <= 1e-9 and (np.abs(t - right) <= rooms).all())


@cause
def zero_eigenvalue_inverted_edges(c) -> bool:
    """The probability that a random spanning tree holds an edge, from resistances with the eigenvalue 0 inverted
    (zero_eigenvalue_inverted)."""
    return _zero_inverted_in_trees(c, False)


@cause
def zero_eigenvalue_inverted_pairs(c) -> bool:
    """As zero_eigenvalue_inverted_edges, for the pairs of the first eight edges."""
    return _zero_inverted_in_trees(c, True)


def _eigenpairs_stated(a, spectrum, values, flat) -> bool:
    """Whether a side states the eigenpairs of the symmetric matrix `a` for these eigenvalues, in the entry's own form:
    the values, for each 1 where it is simple in the spectrum or 0, and for each a vector: NaN throughout at a 0, else of
    unit length with its first largest entry positive, and an eigenvector of its value. A pair that is simple by less than
    the rounding of the two solvers may be stated either way."""
    import numpy as np
    n, k = len(a), len(values)
    if len(flat) != 2 * k + k * n:
        return False
    size = float(np.abs(a).sum(axis=1).max()) or 1.0
    for i, right in enumerate(values):
        value, simple, x = flat[i], flat[k + i], np.array(flat[2 * k + i * n:2 * k + (i + 1) * n])
        if not abs(value - right) <= 1e-9 * size or simple not in (0, 1):
            return False
        gap = min((abs(right - y) for y in np.delete(spectrum, int(np.argmin(np.abs(spectrum - right))))), default=math.inf)
        if simple != (gap > 1e-8 * size) and not 0.5e-8 * size < gap < 2e-8 * size:
            return False
        if not simple:
            if not np.isnan(x).all():
                return False
            continue
        top = np.abs(x).max()
        if not abs(np.linalg.norm(x) - 1) <= 1e-7 or np.abs(a @ x - right * x).max() > 1e-7 * size:
            return False
        if x[np.nonzero(np.abs(x) >= top * (1 - 1e-6))[0][0]] < 0:
            return False
    return True


def _largest_eigenpairs(c):
    """(the adjacency matrix without its parallel edges and its spectrum from the top, whether the other side states the
    three largest eigenpairs of the network with them or without)."""
    import numpy as np
    many, k = _matrix(c, False), min(3, c.n)
    one, o = np.minimum(many, 1.0), c.flat(c.o)
    down = lambda a: np.linalg.eigvalsh(a)[::-1]    # noqa: E731
    v = down(one)
    return one, v, _eigenpairs_stated(one, v, v[:k], o) or _eigenpairs_stated(many, down(many), down(many)[:k], o)


@cause
def adjacency_eigenvalue_repeated(c) -> bool:
    """One of the three largest eigenvalues is repeated, and the three the tool states are the largest of the matrix
    without one or more of the copies (it returned the next eigenvalue in place of a copy), each stated as the entry asks;
    the other side states the three largest."""
    import numpy as np
    one, v, right = _largest_eigenpairs(c)          # `one`: without the parallel edges, of which NetworKit keeps one
    k, t = min(3, c.n), c.flat(c.t)
    if not right or len(t) != 2 * k + k * c.n:
        return False
    size, at, taken = max(1.0, float(np.abs(one).sum(axis=1).max())), 0, []
    for x in t[:k]:                     # the tool's values are met in order from the top; what is passed over is a copy
        while at < c.n and not abs(v[at] - x) <= 1e-9 * size:
            if not (taken and abs(v[at] - v[taken[-1]]) <= 1e-9 * size):
                return False
            at += 1
        if at == c.n:
            return False
        taken.append(at)
        at += 1
    return taken != list(range(k)) and _eigenpairs_stated(one, v, v[taken], t)


@cause
def adjacency_eigenvalue_zero_missed(c) -> bool:
    """0 is one of the three largest eigenvalues of the network without its parallel edges, once, and the tool states the
    three largest with 0 left out; the other side states the three largest. Not only loops give a simple 0: a complete
    network less one edge has one too."""
    import numpy as np
    one, v, right = _largest_eigenpairs(c)
    zero = [i for i, x in enumerate(v) if abs(x) <= 1e-9 * max(1.0, v[0])]
    return right and c.n >= 5 and len(zero) == 1 and zero[0] <= 2 \
        and _eigenpairs_stated(one, v, np.delete(v, zero[0])[:3], c.flat(c.t))


@both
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
    # between two order statistics that are equal the quantile is that cell, without a rounding
    near = 1e-12 * max(1.0, abs(q)) if h > k and cells[min(k + 1, len(cells) - 1)] != cells[k] else -1.0
    pairs = [(i, j) for i in range(c.n) for j in range(c.n) if c.directed or i <= j]
    sure = {p for p in pairs if w.get(p, 0.0) > q + max(near, 0.0)}
    may = {p for p in pairs if abs(w.get(p, 0.0) - q) <= near}
    got = set(c.t)
    if any(rows != sorted(set(rows)) for rows in (c.t, c.o)):
        return False
    return sure <= got <= sure | may and set(c.o) == {tuple(map(float, k)) for k in _heaviest(c, 0.3)}


@per_graph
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
        row[v] = 0
    for k, via in enumerate(d):
        for row in d:
            if row[k] < math.inf:
                for j, y in enumerate(via):
                    if row[k] + y < row[j]:
                        row[j] = row[k] + y
    return d


def _distances_from(c, start: float, strength: bool) -> list[list[float]]:
    """For each node, the distances to the nodes it reaches (itself left out) as a search keeps them that starts at `start`
    and takes it off at the end: from 1, a length far below 1 is lost in the sum."""
    adj: list[list] = [[] for _ in range(c.n)]
    for u, v, w in c.ties:
        length = 1 / w if strength else w
        adj[u].append((v, length))
        if not c.directed:
            adj[v].append((u, length))
    out = []
    for s in range(c.n):
        d, heap = {s: start}, [(start, s)]
        while heap:
            x, u = heapq.heappop(heap)
            if x > d[u]:
                continue
            for v, length in adj[u]:
                if x + length < d.get(v, math.inf):
                    d[v] = x + length
                    heapq.heappush(heap, (d[v], v))
        out.append([x - start for v, x in d.items() if v != s])
    return out


def _from_one(c, strength: bool, value) -> bool:
    """Whether at every node the tool's value is `value` of the distances kept as 1 + d, and the other side's that of the
    distances kept as d."""
    if any(w <= 0 for *_e, w in c.ties):
        return False
    return all(_near_each(c.flat(rows), [value(d) for d in _distances_from(c, start, strength)])
               for rows, start in ((c.t, 1.0), (c.o, 0.0)))


def _near_each(a, want) -> bool:
    return len(a) == len(want) and all(x == y or x != x and y != y or abs(x - y) <= 1e-9 * abs(y) < math.inf for x, y in zip(a, want))


def _closeness_of(d) -> float:
    return len(d) / sum(d) if sum(d) else math.nan


@cause
def closeness_from_one(c) -> bool:
    """The tool's closeness is that of distances kept as 1 + d, nan where none is left above 0; the other's is the right one."""
    return _from_one(c, False, _closeness_of)


@cause
def closeness_from_one_strength(c) -> bool:
    """As closeness_from_one, a length being 1 over the weight."""
    return _from_one(c, True, _closeness_of)


@cause
def harmonic_from_one(c) -> bool:
    """The tool's harmonic centrality is the sum of 1 / d over distances kept as 1 + d; the other's is the right one."""
    return _from_one(c, False, lambda d: sum(1 / x if x else math.inf for x in d))


@cause
def modularity_in_doubles(c) -> bool:
    """Every cell the two sides give otherwise is on both sides a value that A_uv - k_u k_v / m takes in double
    precision: with each strength and the total added up exactly, or one by one in the order of the edges or of the nodes at
    their other ends, up or down (the total also strength by strength), the product before the quotient or after it, and 1 / m taken first or not, or the exact cell itself."""
    n = c.n
    a, b = c.flat(c.t), c.flat(c.o)
    if len(a) != n * n or len(b) != n * n:
        return False
    arcs = [(u, v, w) for x, y, w in c.edges for u, v in (((x, y),) if c.directed or x == y else ((x, y), (y, x)))]

    def sum_in_order(ws):
        t = 0.0
        for w in ws:
            t += w
        return t

    def sums(ends):     # (the arc's other end, its weight)
        by_node = sorted(ends)
        return {math.fsum(w for _e, w in ends), *(sum_in_order([w for _e, w in x]) for x in (ends, ends[::-1], by_node, by_node[::-1]))}
    exact = sum((Fraction(w) for *_e, w in arcs), Fraction(0))
    total = sums([((s, t), w) for s, t, w in arcs])
    for at in (0, 1):
        strengths = [sum_in_order([a[2] for a in sorted(arcs) if a[at] == u]) for u in range(n)]
        total |= sums(list(enumerate(strengths)))
    # an undirected total is also twice the sum over the edges
    if not c.directed:
        total |= {2 * x for x in sums([((u, v), w if u != v else w / 2) for u, v, w in c.edges])}
    if not exact or 0.0 in total:
        return False
    for i, (x, y) in enumerate(zip(a, b)):
        if c.same(x, y):
            continue
        u, v = divmod(i, n)
        out, into, cell = ([(t, w) for s, t, w in arcs if s == u], [(s, w) for s, t, w in arcs if t == v],
                           [(s, w) for s, t, w in arcs if (s, t) == (u, v)])
        a_uv, k_u, k_v = (sum((Fraction(w) for _e, w in ends), Fraction(0)) for ends in (cell, out, into))
        right = a_uv - k_u * k_v / exact
        may = {float(right)} | {e - q for e in sums(cell) for k in sums(out) for h in sums(into) for m in total
                                for q in (k * h / m, k * (h / m), k / m * h, k * h * (1 / m), 1 / m * k * h, 1 / m * h * k)}
        if any(not min(abs(z - m) for m in may) <= 1e-12 * abs(z) < math.inf for z in (x, y)):
            return False
    return True


def _other_is(c, right, room=0.0) -> bool:
    """Whether every value of the side the key does not blame is the right one, to the pair's tolerance and `room` (or
    the bound of a tool that keys hold to one, c.room)."""
    o, room = c.flat(c.o), max(room, c.room)
    return right is not None and len(o) == len(right) and all(
        c.same(x, y) or abs(x - y) <= room for x, y in zip(o, right))


@cause
def other_is_modularity(c) -> bool:
    """The other side is A_uv - k_u k_v / m, a self-loop once in A, computed here in rational numbers, to the rounding of
    its two terms."""
    from fuzz import compare
    a = [[Fraction(0)] * c.n for _ in range(c.n)]
    for u, v, w in c.edges:
        a[u][v] += Fraction(w)
        if u != v and not c.directed:
            a[v][u] += Fraction(w)
    out, into = [sum(r) for r in a], [sum(r) for r in zip(*a)]
    m = sum(out)
    if not m:
        return False
    b = compare.conditioned_bound("modularity_matrix", c.n, c.edges, c.directed, {"fn": "gm_modularity", "weighted": True},
                                  cap=math.inf)
    room = max((float(x) for r in b or [] for x in (r if isinstance(r, tuple) else (r,))), default=0.0)
    return _other_is(c, [float(a[u][v] - out[u] * into[v] / m) for u in range(c.n) for v in range(c.n)], room)


EXACT_NODES = 300           # nodes of a network solved in decimal arithmetic (some ten seconds)


def _inverse(m, digits=60):
    """The inverse of a matrix of Decimal numbers, a numpy array, by elimination with row pivoting; None where it has none."""
    import numpy as np
    k, m = len(m), m.copy()
    rows = np.arange(k)
    with localcontext() as ctx:
        ctx.prec = digits
        for i in range(k):
            q = max(range(i, k), key=lambda r: abs(m[r, i]))
            if not m[q, i]:
                return None
            m[[i, q]], rows[[i, q]] = m[[q, i]], rows[[q, i]]
            x = m[i, i]
            m[i, i] = Decimal(1)
            m[i] = m[i] / x
            for r in range(k):
                f = m[r, i]
                if r != i and f:
                    m[r, i] = Decimal(0)
                    m[r] = m[r] - f * m[i]
        out = m.copy()
        out[:, rows] = m
    return out


def _decimals(shape):
    import numpy as np
    out = np.empty(shape, dtype=object)
    out.fill(Decimal(0))
    return out


def _strengths(c, lengths=False):
    """The symmetric matrix of the summed weights of parallel ties, Decimal numbers, self-loops on the diagonal once; the
    larger direction of an arc pair; with `lengths` of 1 / w. None where a weight is below 0 or no number (a length: not
    above 0)."""
    a = _decimals((c.n, c.n))
    with localcontext() as ctx:
        ctx.prec = 60
        for u, v, w in c.edges:
            if not (0 < w if lengths else 0 <= w) or w == math.inf:
                if u == v:
                    continue
                return None
            x = 1 / Decimal(w) if lengths else Decimal(w)
            a[u, v] += x
            if u != v and not c.directed:
                a[v, u] += x
        for i in range(c.n if c.directed else 0):
            for j in range(i):
                a[i, j] = a[j, i] = max(a[i, j], a[j, i])
    return a


@per_graph
def _grounded(c, lengths=False):
    """(strengths, G) of a connected network: G the inverse of its Laplacian without the last node, that node's row and
    column 0; None for another network, or one of more than EXACT_NODES nodes."""
    if not 2 <= c.n <= EXACT_NODES:
        return None
    a = _strengths(c, lengths)
    if a is None or len(c.reach([(u, v) for u in range(c.n) for v in range(u) if a[u, v]], False)[0]) < c.n:
        return None
    k = c.n - 1
    with localcontext() as ctx:
        ctx.prec = 60
        m = -a[:k, :k]
        for i in range(k):
            m[i, i] = sum(a[i]) - a[i, i]
        inv = _inverse(m)
    if inv is None:
        return None
    g = _decimals((c.n, c.n))
    g[:k, :k] = inv
    return a, g


def _resistances(c, lengths=False):
    """(strengths, resistances between all pairs, Decimal), None where _grounded has none."""
    got = _grounded(c, lengths)
    if got is None:
        return None
    a, g = got
    with localcontext() as ctx:
        ctx.prec = 60
        d = g.diagonal()
        return a, d[:, None] + d[None, :] - g - g.T


@per_graph
def _current_flow(c) -> list[float] | None:
    """Current-flow betweenness, weights conductances: for each node v and each pair s < t without it, half the currents
    through the ties of v when a unit enters at s and leaves at t, summed over (n - 1) (n - 2) / 2. The current from u
    to v is a_uv (x_u - x_v), x = G e_s - G e_t: a difference of two columns taken in decimals."""
    import numpy as np
    got = _grounded(c)
    if got is None or c.n < 3:
        return None if got is None else [0.0] * c.n
    a, g = got
    n, through = c.n, np.zeros((c.n, c.n))      # through[v, s]: the sum over t of the currents through v
    with localcontext() as ctx:
        ctx.prec = 60
        ties = [(u, v, (a[u, v] * (g[u] - g[v])).astype(float)) for u in range(n) for v in range(u) if a[u, v]]
    for u, v, x in ties:
        far = np.abs(x[:, None] - x[None, :])
        for y in (u, v):
            others = np.arange(n) != y
            through[y] += np.where(others, far[:, others].sum(axis=1), 0.0) / 2
    return [float(row.sum() / 2 / ((n - 1) * (n - 2) / 2)) for row in through]


@cause
def other_is_current_flow(c) -> bool:
    """The other side is current-flow betweenness, weights conductances and loops without effect, from node potentials in 60
    digits (_current_flow)."""
    return _other_is(c, _current_flow(c), 1e-12)


@per_graph
def _unit_flows(c) -> tuple | None:
    """(current-flow betweenness of the nodes, as _current_flow; for each edge half the sum of its currents over the pairs
    s < t), every edge of conductance 1. On a tree of any size counted, for each pair's unit runs along its one path: k (n - k)
    pairs through an edge with k nodes on one side, and through a node the pairs its branches make. On another
    network of up to EXACT_NODES nodes from node potentials in 60 digits. None elsewhere, and where it falls apart."""
    n, ties = c.n, [(u, v, 1.0) for u, v, _w in c.ties]
    if c.directed or n < 3:
        return None
    if len(ties) == n - 1:
        near = [[] for _ in range(n)]
        for u, v, _w in ties:
            near[u].append(v)
            near[v].append(u)
        above, order = {0: 0}, [0]
        for u in order:
            for v in near[u]:
                if v not in above:
                    above[v] = u
                    order.append(v)
        if len(order) < n:
            return None
        size = [1] * n
        for v in order[:0:-1]:
            size[above[v]] += size[v]
        side = [size[v] if above[u] != v or u == 0 else size[u] for u, v, _w in ties]
        nodes = []
        for v in range(n):
            parts = [size[x] for x in near[v] if x != above[v] or v == 0] + ([n - size[v]] if v else [])
            nodes.append(float(Fraction((n - 1) ** 2 - sum(x * x for x in parts), (n - 1) * (n - 2))))
        return nodes, [s * (n - s) / 2 for s in side]
    unit = Case(n, ties, False, [], [])
    got = _grounded(unit)
    if got is None:
        return None
    import numpy as np
    out = []
    with localcontext() as ctx:
        ctx.prec = 60
        for u, v, _w in ties:
            x = np.sort((got[1][u] - got[1][v]).astype(float))
            out.append(float((2 * np.arange(n) - n + 1) @ x) / 2)      # the sum of |x_s - x_t| over the pairs
    return _current_flow(unit), out


@cause
def other_is_unit_current_flow(c) -> bool:
    """The other side is current-flow betweenness without weights, self-loops without effect (_unit_flows)."""
    got = _unit_flows(c)
    return got is not None and _other_is(c, got[0])


@cause
def other_is_unit_edge_flow(c) -> bool:
    """The other side is, for each edge, half its currents over the pairs of nodes, without weights; a loop carries none."""
    got = _unit_flows(c)
    if got is None:
        return False
    left = iter(got[1])
    return _other_is(c, [0.0 if u == v else next(left) for u, v, _w in c.edges])


def _node_closeness(c) -> list[float] | None:
    got = _resistances(c)
    return None if got is None else [float(1 / sum(r)) for r in got[1]]


@cause
def other_is_current_flow_closeness(c) -> bool:
    """The other side is 1 over the sum of the resistances of a node, weights conductances, computed in 60 digits."""
    return _other_is(c, _node_closeness(c))


@per_graph
def _resistances_by_part(c, lengths=False) -> list | None:
    """[(nodes, resistances between them, Decimal)] of each part of two nodes or more that the ties with a strength join; None
    where one of them has none (_resistances)."""
    a = _strengths(c, lengths) if c.n <= EXACT_NODES else None
    if a is None:
        return None
    ties, out = [(u, v, float(a[u, v])) for u in range(c.n) for v in range(u) if a[u, v]], []
    for part in sorted({min(x): sorted(x) for x in c.reach(ties, False)}.values()):
        if len(part) > 1:
            at = {v: i for i, v in enumerate(part)}
            inner = [(at[u], at[v], w) for u, v, w in c.edges if u in at and v in at]
            got = _resistances(Case(len(part), inner, c.directed, [], []), lengths)
            if got is None:
                return None
            out.append((part, got[1]))
    return out


@cause
def other_is_unit_edge_flow_mean(c) -> bool:
    """As other_is_unit_edge_flow, over (n - 1) (n - 2) / 2."""
    got = _unit_flows(c)
    if got is None:
        return False
    left = iter(got[1])
    return _other_is(c, [0.0 if u == v else 2 * next(left) / ((c.n - 1) * (c.n - 2)) for u, v, _w in c.edges])


def _node_information(c) -> list[float] | None:
    """m over the sum of a node's resistances to the m nodes with ties, which are one part; 0 at a node without."""
    got = _resistances_by_part(c)
    if got is None or len(got) != 1:
        return None
    out = [0.0] * c.n
    for v, r in zip(*got[0]):
        out[v] = float(len(got[0][0]) / sum(r))
    return out


def _tree_order(n: int, ties):
    """(the node above each, the nodes from node 0 down) of a tree given by its ties; None for another network."""
    if n < 1 or len(ties) != n - 1:
        return None
    near: list[list[int]] = [[] for _ in range(n)]
    for u, v, *_w in ties:
        near[u].append(v)
        near[v].append(u)
    above, order = {0: 0}, [0]
    for u in order:
        for v in near[u]:
            if v not in above:
                above[v] = u
                order.append(v)
    return (above, order) if len(order) == n else None


def _steps_on_a_tree(n: int, ties) -> list[int] | None:
    """The sum of the steps from each node of a tree to all others, counted."""
    tree = _tree_order(n, ties)
    if tree is None:
        return None
    above, order = tree
    size, down = [1] * n, [0] * n
    for v in order[:0:-1]:
        size[above[v]] += size[v]
        down[above[v]] += down[v] + size[v]
    out = [0] * n
    out[0] = down[0]
    for v in order[1:]:
        out[v] = out[above[v]] + n - 2 * size[v]
    return out


def _refined_information(n: int, ties) -> list[float] | None:
    """n over the sum of each node's resistances, ties of conductance 1, for a connected network too large for an inverse in
    decimals. With X the inverse in double precision of the Laplacian without its last node and E = I - L X, formed in extended
    precision, X + X E is off by X E^2 alone; the sums need its diagonal and its row sums. None where E is not small."""
    import numpy as np
    tie = np.zeros((n, n), dtype=bool)
    for u, v, *_w in ties:
        tie[u, v] = tie[v, u] = True
    degree, k = tie.sum(axis=1), n - 1
    x = np.linalg.inv((np.diag(degree) - tie)[:k, :k].astype(float))
    wide = x.astype(np.longdouble)
    e = np.stack([-degree[i] * wide[i] + wide[np.flatnonzero(tie[i, :k])].sum(axis=0) for i in range(k)])
    e[np.diag_indices(k)] += 1
    if not np.abs(e).sum(axis=0).max() < 1e-6:
        return None
    diagonal = np.append(np.diag(wide) + (wide * e.T).sum(axis=1), 0)
    rows = np.append(wide.sum(axis=1) + wide @ e.sum(axis=1), 0)
    return [float(y) for y in n / (n * diagonal + diagonal.sum() - 2 * rows)]


@cause
def other_is_unit_information(c) -> bool:
    """As other_is_information_centrality on the simple network without weights; on a tree of any size the resistances are
    the steps, counted, and on another of more than EXACT_NODES nodes one step of refinement gives them."""
    ties = [(u, v, 1.0) for u, v in _simple(c)]
    steps = _steps_on_a_tree(c.n, ties) if c.n > 1 else None
    if steps:
        return _other_is(c, [c.n / s for s in steps])
    if c.n > EXACT_NODES and len(c.reach(ties, False)[0]) == c.n:
        return _other_is(c, _refined_information(c.n, ties))
    return _other_is(c, _node_information(Case(c.n, ties, False, [], [])))


def unit_information_digits(n: int, directed: bool, edges) -> float:
    """What an inverse of L + J in double precision leaves of information centrality without weights, of the largest value: 5e-11
    at the condition number 7.9e6 of a path of 427 nodes, where sna lost 1.07e-11 (H12), and in proportion to that number,
    max(lambda_max, m) / lambda_2 over the m nodes with ties: a twentieth of u times it. 0 where they are not one part."""
    import numpy as np
    pairs = {(min(u, v), max(u, v)) for u, v, _w in edges if u != v}
    at = {v: i for i, v in enumerate(sorted({x for p in pairs for x in p}))}
    m = len(at)
    if m < 2:
        return 0.0
    lap = np.zeros((m, m))
    for u, v in pairs:
        lap[at[u], at[v]] = lap[at[v], at[u]] = -1.0
    np.fill_diagonal(lap, -lap.sum(axis=1))
    lam = np.linalg.eigvalsh(lap)
    if not lam[1] > m * 1e-15 * lam[-1]:
        return 0.0
    y = np.linalg.inv(lap + 1.0 / m)
    d = np.diag(y)
    # the sum of a node's resistances: m y_vv + trace y - 2 (the row sum of y, which is 1)
    return 5e-11 * float(max(lam[-1], m) / lam[1]) / 7.9e6 * float((m / (m * d + d.sum() - 2)).max())


@cause
def other_is_information_centrality(c) -> bool:
    """The other side is n over the sum of the resistances of a node, weights conductances, computed in 60 digits."""
    return _other_is(c, _node_information(c))


def _all_resistances(c) -> list[float] | None:
    """Row by row, infinite between two parts of the network."""
    got = None if c.directed else _resistances_by_part(c, True)
    if got is None:
        return None
    out = [0.0 if i == j else math.inf for i in range(c.n) for j in range(c.n)]
    for part, r in got:
        for u, row in zip(part, r):
            for v, x in zip(part, row):
                out[u * c.n + v] = float(x) if u != v else 0.0
    return out


@cause
def other_is_resistance(c) -> bool:
    """The other side is the resistance between every two nodes, the weights resistances, computed in 60 digits."""
    return _other_is(c, _all_resistances(c))


def _tree_current(c, first=None):
    """(Y, room) of the first `first` edges, all without it: Y_ef = sqrt(w_e w_f) b_e' L+ b_f, b_e = 1 at one end of e and
    -1 at the other, in 60 digits, and how far a correct double-precision method may be off it: of all pairs of edges, or
    without `first` of each edge with itself. The room is None where the condition number leaves none.

    The method, NetworkX's resistance_distance: P, the pseudo-inverse of the Laplacian from its eigenvectors without the
    one whose eigenvalue is 0, and sums of four of its elements. Let y_e = L+ b_e, lam the smallest eigenvalue above 0 and
    lam_max the largest, t = n u as for every conditioned bound (fuzz/compare.py tau), and k = t lam_max / lam. The
    eigensolver works with L + E, ||E|| <= t lam_max, the eigenvalue it drops counted in, and v its vector: (L + E) v = 0.
    P = (L + E)+ and x = P b_f solve (L + E) x = b_f - (v' b_f) v, so
        b_e' x - b_e' y_f = - (v' b_f) (v' y_e) - y_e' E x .
    L v = -E v gives |v' b_f| <= t lam_max ||y_f|| and |v' y_e| <= k ||y_e||, and x, orthogonal to v, has ||x|| (1 - 2 k) <=
    ||y_f|| (1 + k^2). So P loses at most t lam_max ||y_e|| ||y_f|| ((1 + k^2) / (1 - 2 k) + k): an edge's own weight and
    y, not the largest resistance, say what it loses. Forming P rounds by g_n sqrt(P_ii P_jj), its four elements by 3 u and
    their factors by 2 u. From k = 1/2 on there is no bound."""
    import numpy as np
    from fuzz import compare
    got = None if c.directed else _grounded(c)
    if got is None:
        return None
    g, ends = got[1], c.edges[:first]
    with localcontext() as ctx:
        ctx.prec = 60
        x = _decimals((len(ends), c.n))
        for e, (a, b, _w) in enumerate(ends):
            if a != b:
                x[e] = g[a] - g[b]
                x[e] -= sum(x[e]) / c.n
        root = [Decimal(w).sqrt() if a != b else Decimal(0) for a, b, w in ends]
        at = [(e, f) for e in range(len(ends)) for f in (range(len(ends)) if first is not None else (e,))]
        y = {(e, f): float((x[e][ends[f][0]] - x[e][ends[f][1]]) * root[e] * root[f]) for e, f in at}
        rows, inner = g.sum(axis=0) / c.n, g.sum() / c.n ** 2
        pinv = (g - rows[None, :] - rows[:, None] + inner).astype(float)
        lap = (np.diag([sum(r) - r[i] for i, r in enumerate(got[0])]) - got[0] * (1 - np.eye(c.n, dtype=int))).astype(float)
    most, u = float(np.linalg.eigvalsh(lap)[-1]) * (1 + c.n * compare.EPS), compare.U
    loss = compare.tau(c.n) * most
    k = loss * float(np.linalg.norm(pinv, 2))
    if k >= 0.5:
        return y, None
    long, top = np.linalg.norm(x.astype(float), axis=1), np.sqrt(np.diag(pinv))
    turn, formed = (1 + k * k) / (1 - 2 * k) + k, c.n * u / (1 - c.n * u) + 3 * u
    size = [float(top[a] + top[b]) for a, b, _w in ends]
    return y, {(e, f): float(root[e] * root[f]) * float(loss * long[e] * long[f] * turn + formed * size[e] * size[f])
               + 2 * u * abs(y[e, f]) for e, f in at}


PAIRED = 8              # the edges whose pairs rst_pair_freq reads


@per_graph
def _tree_probabilities(c, pairs=False):
    """(right values, rooms) of the probability that a random spanning tree holds an edge, Y_ee, or both of a pair of the
    first eight, Y_ee Y_ff - Y_ef^2: how far each may be off in double precision (_tree_current), infinite where that is
    more than MOST_LOST, a twentieth of the range of a probability, or where there is no bound."""
    got = _tree_current(c, PAIRED if pairs else None)
    if got is None:
        return None
    y, room = got
    m = min(PAIRED, len(c.edges)) if pairs else len(c.edges)
    if not pairs:
        right, rooms = [y[e, e] for e in range(m)], [room[e, e] if room else math.inf for e in range(m)]
    else:
        at = [(e, f) for e in range(m) for f in range(e + 1, m)]
        right = [y[e, e] * y[f, f] - y[e, f] ** 2 for e, f in at]
        rooms = [abs(y[e, e]) * room[f, f] + abs(y[f, f]) * room[e, e] + room[e, e] * room[f, f]
                 + 2 * abs(y[e, f]) * room[e, f] + room[e, f] ** 2 if room else math.inf for e, f in at]
    return right, [x if x <= MOST_LOST else math.inf for x in rooms]


def _tree_digits(pairs):
    def bound(n: int, directed: bool, edges) -> float:
        """The largest room of a value that has one."""
        got = _tree_probabilities(Case(n, edges, directed, [], []), pairs)
        return max((x for x in got[1] if x < math.inf), default=0.0) if got else 0.0
    return bound


def _tree_digits_lost(c, pairs, judged: bool) -> bool:
    """The other side is the probabilities in 60 digits, and each value of the tool lies within its own room of them.
    `judged`: whether every value has a room; without, one at least has none, and is held to its size alone: finite, and no further off than
    a probability can be."""
    got = _tree_probabilities(c, pairs)
    if got is None or not _other_is(c, got[0]):
        return False
    t, rooms = c.flat(c.t), got[1]
    return len(t) == len(rooms) and (max(rooms, default=0.0) < math.inf) == judged and all(
        abs(x - y) <= min(room, 1.0) + c.abs + c.rel * abs(y) for x, y, room in zip(t, got[0], rooms))


@cause
def other_is_tree_edge_probability(c) -> bool:
    """The other side is, for each edge, the probability that a random spanning tree holds it, the weights conductances, and the tool's
    is off it by no more than the conditioning of the edge leaves in double precision (_tree_current)."""
    return _tree_digits_lost(c, False, True)


@cause
def other_is_tree_pair_probability(c) -> bool:
    """As other_is_tree_edge_probability, for the pairs of the first eight edges."""
    return _tree_digits_lost(c, True, True)


@cause
def tree_edges_not_judgeable(c) -> bool:
    """The condition number leaves some value of the tool no bound below MOST_LOST: a correct double-precision method may give
    any probability there. The other side is right in 60 digits, and what has a bound lies within it."""
    return _tree_digits_lost(c, False, False)


@cause
def tree_pairs_not_judgeable(c) -> bool:
    """As tree_edges_not_judgeable, for the pairs of the first eight edges."""
    return _tree_digits_lost(c, True, False)


def _total_resistance(c) -> list[float] | None:
    got = None if c.directed else _resistances(c, True)
    return None if got is None else [float(sum(x for r in got[1] for x in r) / 2)]


@cause
def other_is_total_resistance(c) -> bool:
    """The other side is the sum of the resistances of all pairs of nodes, the weights resistances, computed in 60 digits."""
    return _other_is(c, _total_resistance(c))


def _second_order(c) -> list[float] | None:
    """The standard deviation of the time a walk takes to return, its tie weights raised by loops to the
    largest weight at a node, d: with R the resistances and S_i their sums the mean time from s to i is h = d / 2 (n R_si + S_i
    - S_s), n from i itself, and the variance 2 sum h - n (n + 1), computed in 60 digits."""
    got = None if c.directed else _resistances(c)
    if got is None:
        return None
    (a, r), n = got, c.n
    with localcontext() as ctx:
        ctx.prec = 60
        d, sums = max(sum(row) for row in a), [sum(row) for row in r]
        out = []
        for i in range(n):
            h = sum(d / 2 * (n * r[s, i] + sums[i] - sums[s]) for s in range(n) if s != i) + n
            out.append(float(max(2 * h - n * (n + 1), Decimal(0)).sqrt()))
    return out


@cause
def other_is_second_order(c) -> bool:
    """The other side is the standard deviation of the time a walk takes to return, computed in 60 digits (_second_order)."""
    return _other_is(c, _second_order(c))


def _kemeny(c) -> list[float] | None:
    """Kemeny's constant of the walk that takes a self-loop as one step: with d the weights at a node, a loop once, and R the
    resistances, d' R d / (2 sum d), computed in 60 digits."""
    got = None if c.directed else _resistances(c)
    if got is None:
        return None
    with localcontext() as ctx:
        ctx.prec = 60
        d = got[0].sum(axis=1)
        return [float(d @ (got[1] @ d) / (2 * sum(d)))]


@cause
def other_is_kemeny(c) -> bool:
    """The other side is Kemeny's constant, computed in 60 digits (_kemeny)."""
    return _other_is(c, _kemeny(c))


@cause
def other_is_trophic_levels(c) -> bool:
    """The other side is the trophic levels: 1 where nothing is eaten, else 1 and the mean level of the prey by their
    weights, computed in 60 digits; an arc of weight 0 is no feeding."""
    if not c.directed or not 1 <= c.n <= EXACT_NODES or any(not 0 <= w < math.inf for *_e, w in c.edges):
        return False
    with localcontext() as ctx:
        ctx.prec = 60
        a = _decimals((c.n, c.n))
        for u, v, w in c.edges:
            a[v, u] += Decimal(w)
        for i in range(c.n):
            total = sum(a[i])
            a[i] = -a[i] / total if total else a[i]
            a[i, i] += 1
        inv = _inverse(a)
    return inv is not None and _other_is(c, [float(x) for x in inv.sum(axis=1)])


@per_graph
def _communicability_betweenness(c) -> list[float] | None:
    """The mean over the pairs p, q of 1 - H_pq / G_pq for each node r, G = e^A and H the same without r's edges, a self-loop
    once in A; both exponentials are series of non-negative terms, so each element keeps its digits however small it is.
    None for more than 250 nodes, or walks too many to count."""
    import numpy as np
    n = c.n
    a = np.zeros((n, n))
    for u, v, _w in c.edges:
        a[u, v] = a[v, u] = 1.0
    if n < 3 or n > 250 or a.sum(axis=1).max() > 300:
        return None

    apart = np.full((n, n), n)          # the steps between two nodes; n where no walk joins them
    np.fill_diagonal(apart, 0)

    def exponential(m, steps=0):
        """e^m, the element p, q times d!, d the steps between them in a: 1 / 169! is no number of double precision. `steps`:
        those that a took, for the network without a node: its walks are among those of a, so what they leave out of g
        a leaves out of its own. To wait for the pairs that only a long way round still joins would be endless: on a ring of
        200 nodes a neighbour's neighbour is 198 steps off without the node between, and 2! / 198! is 0 here."""
        g, walks, share, k, far = np.eye(n), np.eye(n), np.eye(n), 0, True
        while k < steps if steps else far or (walks * share > 2.0 ** -56 * g).any():
            k += 1
            walks = walks @ m
            if walks.max() > 1e290:
                return None
            if m is a:
                apart[(walks > 0) & (apart == n)] = k
            share = np.where(apart == k, 1.0, share / k)
            far = bool(((walks > 0) & (g == 0)).any())     # no pair first joined by k steps: none by more
            g += walks * share
        return g, k
    got = exponential(a)
    if got is None:
        return None
    g, steps = got
    out = []
    for r in range(n):
        m = a.copy()
        m[r, :] = m[:, r] = 0.0
        x = np.where(g > 0, 1 - exponential(m, steps)[0] / np.where(g > 0, g, 1.0), 0.0)
        np.fill_diagonal(x, 0.0)
        x[r, :] = x[:, r] = 0.0
        out.append(float(x.sum()) / ((n - 1) * (n - 2)))
    return out


@cause
def other_is_communicability_betweenness(c) -> bool:
    """The other side is communicability betweenness with a self-loop once in A, computed here without subtracting the
    two exponentials."""
    return _other_is(c, _communicability_betweenness(c), 1e-12)


def _is(c, want, rows=None) -> bool:
    """Whether the tool's value (or the rows given) is `want`, to nine digits."""
    a = c.flat(c.t if rows is None else rows)
    return len(a) == len(want) and all(x == y or x != x and y != y or abs(x - y) <= 1e-9 * max(1.0, abs(y)) < math.inf for x, y in zip(a, want))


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


@per_graph
def _forced_levels(c, parts):
    """(the partitions that every run of the division passes, those before the first removal at which edges tie for the
    largest exact betweenness; whether the run is over there: no edge left, or `parts` groups or more reached)."""
    edges, levels = _simple(c), []
    while True:
        lab = tuple(_components(c.n, sorted(edges)))
        if not levels or lab != levels[-1]:
            levels.append(lab)
        if not edges or parts and len(set(lab)) >= parts:
            return levels, True
        b = _edge_betweenness(c.n, sorted(edges))
        top = max(b.values())
        best = [e for e in edges if b[e] == top]
        if len(best) > 1:
            return levels, False
        edges -= set(best)


@per_graph
def _seen_by_every_run(c) -> Fraction:
    """A modularity that every run of the division has reached, whichever of the edges that tie is removed: all runs are followed
    together, removal by removal, each network that is left with the least that a run brings to it, as far as the budget of
    _divisions goes; the least over the networks at that depth. Of the levels before the first tie it is the best."""
    left = {frozenset(_simple(c)): _modularity(c, _components(c.n, sorted(_simple(c))))}
    budget = max(400, 2_000_000 // max(1, c.n * len(_simple(c))))
    while next(iter(left)) and budget >= len(left):         # each removal takes one edge, so all end together
        budget -= len(left)
        then: dict = {}
        for edges, best in left.items():
            b = _edge_betweenness(c.n, sorted(edges))
            top = max(b.values())
            for e in edges:
                if b[e] == top:
                    rest = edges - {e}
                    q = max(best, _modularity(c, _components(c.n, sorted(rest))))
                    then[rest] = min(q, then.get(rest, q))
        left = then
    return min(left.values())


def _of_no_division(c, labels, parts) -> bool:
    """A partition that no run of the division gives, whichever of the edges that tie is removed, by what every run has: a group
    is held together by ties, and the partition is one of the levels before the first tie or divides the last of them
    further. With `parts`: it is the first of that many groups or more, and each removal makes one group more. Without: its
    modularity is no lower than what every run reaches (_seen_by_every_run)."""
    levels, _over = _forced_levels(c, parts)
    groups = set(labels)
    if len(labels) != c.n or parts and len(groups) != parts:
        return True
    if (parts or labels not in levels) and len(set(zip(levels[-1], labels))) != len(groups):
        return True
    reach = c.reach([e for e in c.ties if labels[e[0]] == labels[e[1]]], False)
    return any(len(reach[labels.index(x)]) != labels.count(x) for x in groups) \
        or not parts and _modularity(c, labels) < _seen_by_every_run(c)


def _modularity(c, lab) -> Fraction:
    """Of a partition of the network with each pair of nodes tied once and no loop."""
    edges, total = _simple(c), defaultdict(int)
    for u, v in edges:
        total[lab[u]] += 1
        total[lab[v]] += 1
    m = len(edges)
    return Fraction(sum(lab[u] == lab[v] for u, v in edges), m) - sum(Fraction(x, 2 * m) ** 2 for x in total.values()) if m else Fraction(0)


def _modularity_of_no_division(c, q) -> bool:
    """A number that is the largest modularity of no run: not a whole number of 1 / 4 m^2, below what every run
    reaches (_seen_by_every_run), or above 1 - 1 / k for the most groups k with a tie in each."""
    m = len(_simple(c))
    x = q * 4 * m * m
    return not m or not math.isfinite(q) or abs(x - round(x)) > 1e-10 * max(1, 4 * m * m) or q > 1 - 1 / m + 1e-12 \
        or q < _seen_by_every_run(c) - 1e-12


@lru_cache(maxsize=64)
def _divisions(n, edges, parts, budget=None):
    """The outcomes of Girvan and Newman's division (one edge of the largest exact betweenness removed at a time,
    any of those that tie) on a network without loops and parallel edges, None where more than `budget` networks
    would have to be judged: 400, and on small ones as many as some four seconds allow, 2,000,000 / (n m). With `parts` = k: the sequences of partitions from the first up to the first one of k
    groups or more; without: (the largest modularity of the run, every partition of the run that has it)."""
    m = len(edges)
    budget = budget or max(400, 2_000_000 // max(1, n * m))
    deg = [0] * n
    for u, v in edges:
        deg[u] += 1
        deg[v] += 1

    def quality(lab):
        inside, total = sum(lab[u] == lab[v] for u, v in edges), defaultdict(int)
        for v in range(n):
            total[lab[v]] += deg[v]
        return Fraction(inside, m) - sum(Fraction(x, 2 * m) ** 2 for x in total.values()) if m else Fraction(0)
    first = tuple(_components(n, sorted(edges)))
    start = (first,) if parts else (quality(first), (first,))
    out, seen, stack, judged = set(), set(), [(frozenset(edges), start)], {}
    while stack:
        left, got = stack.pop()
        if (left, got) in seen:
            continue
        seen.add((left, got))
        if parts and len(set(got[-1])) >= parts or not left:
            out.add(got)
            continue
        if left not in judged:
            if len(judged) >= budget:
                return None
            b = _edge_betweenness(n, sorted(left))
            top = max(b.values())
            judged[left] = [left - {e} for e in left if b[e] == top]
        for rest in judged[left]:
            lab = tuple(_components(n, sorted(rest)))
            now = got
            if parts:
                now = got if lab == got[-1] else (*got, lab)
            elif lab not in got[1]:
                q = quality(lab)
                now = (q, (lab,)) if q > got[0] else (q, (*got[1], lab)) if q == got[0] else got
            stack.append((rest, now))
    return out


def a_run(n, edges, parts) -> list:
    """The partitions of one run of the division, the first of the edges that tie removed, up to the first of `parts` groups."""
    left, out = sorted(edges), [tuple(_components(n, edges))]
    while left and len(set(out[-1])) < parts:
        b = _edge_betweenness(n, left)
        left.remove(max(left, key=b.get))
        lab = tuple(_components(n, left))
        out += [lab] * (lab != out[-1])
    return out


def _labels(v) -> tuple:
    """A partition with each group named by its first node."""
    first: dict = {}
    return tuple(first.setdefault(x, i) for i, x in enumerate(v))


def _runs_on_a_forest(c, many: int):
    """Modularities of runs of Girvan and Newman's division of a network without a cycle, each the best of its levels, by drawing which
    of the edges that tie is removed. An edge of a tree of s nodes that leaves a on one side has the betweenness a (s - a)."""
    import random
    edges = sorted(_simple(c))
    m, rng = len(edges), random.Random(c.n)
    near: list = [[] for _ in range(c.n)]
    for i, (u, v) in enumerate(edges):
        near[u].append((v, i))
        near[v].append((u, i))

    def tree(root, gone):
        """(degree sum, betweenness of each edge) of the tree the node is in"""
        order, up = [root], {root: (None, None)}
        for v in order:
            for w, i in near[v]:
                if i not in gone and w not in up:
                    up[w] = (v, i)
                    order.append(w)
        size = dict.fromkeys(order, 1)
        for v in reversed(order[1:]):
            size[up[v][0]] += size[v]
        return sum(len(near[v]) for v in order), {up[v][1]: size[v] * (len(order) - size[v]) for v in order[1:]}
    whole, seen = {}, set()
    for v in range(c.n):
        if v not in seen:
            seen_now, stack = {v}, [v]
            while stack:
                for w, _i in near[stack.pop()]:
                    if w not in seen_now:
                        seen_now.add(w)
                        stack.append(w)
            seen |= seen_now
            whole[v] = tree(v, ())
    for _ in range(many):
        parts, gone, squares = dict(whole), set(), sum(d * d for d, _b in whole.values())
        best = Fraction(4 * m * m - squares, 4 * m * m)
        while len(gone) < m:
            top = max(max(b.values()) for _d, b in parts.values() if b)
            root, cut = rng.choice([(r, i) for r, (_d, b) in parts.items() for i, x in b.items() if x == top])
            gone.add(cut)
            squares -= parts.pop(root)[0] ** 2
            for end in edges[cut]:
                parts[end] = tree(end, gone)
                squares += parts[end][0] ** 2
            best = max(best, Fraction(4 * m * (m - len(gone)) - squares, 4 * m * m))
        yield best


@defined
def runs_of_the_division_on_a_forest(c) -> bool:
    """Each side's modularity is that of a run of the division that was carried out here, the edges that tie drawn: for networks
    without a cycle where the runs are too many to follow all (division_of_tied_edges then holds a value to bounds alone)."""
    if c.directed or len(c.t) != 1 or len(c.o) != 1 or not 1 < c.n <= 400:
        return False
    edges = _simple(c)
    root = list(range(c.n))

    def top(v):
        while root[v] != v:
            v = root[v]
        return v
    for u, v in edges:
        if top(u) == top(v):
            return False
        root[top(u)] = top(v)
    left = {c.t[0][0], c.o[0][0]}
    if not edges or len(edges) != len(c.edges) or not all(map(math.isfinite, left)):
        return False
    for q in _runs_on_a_forest(c, 2000):
        left = {x for x in left if abs(x - float(q)) > 1e-12}
        if not left:
            return True
    return False


@per_graph
def _flow_through(c) -> list | None:
    """Freeman, Borgatti and White's flow betweenness with the weights as capacities, in fractions, on up to 10 nodes: by how much the maximum
    flow between two nodes falls without a third, over the pairs (ordered ones in a digraph). None with a capacity below 0."""
    if c.n > 10 or not all(0 <= w < math.inf for *_e, w in c.ties):
        return None
    cap: dict = defaultdict(Fraction)
    for u, v, w in c.ties:
        for arc in ((u, v),) if c.directed else ((u, v), (v, u)):
            cap[arc] += Fraction(w)

    def flow(s, t, gone=None) -> Fraction:
        left = defaultdict(Fraction, {a: w for a, w in cap.items() if gone not in a})
        near, found = defaultdict(set), Fraction(0)
        for u, v in list(left):
            near[u].add(v)
            near[v].add(u)
        while True:
            up, queue = {s: None}, [s]
            for x in queue:
                for y in near[x]:
                    if y not in up and left[x, y] > 0:
                        up[y] = x
                        queue.append(y)
            if t not in up:
                return found
            path = []
            while up[t] is not None:
                path.append((up[t], t))
                t = up[t]
            t, most = path[0][1], min(left[a] for a in path)
            for u, v in path:
                left[u, v] -= most
                left[v, u] += most
            found += most
    out = [Fraction(0)] * c.n
    for s in range(c.n):
        for t in range(0 if c.directed else s + 1, c.n):
            if s != t:
                whole = flow(s, t)
                for v in set(range(c.n)) - {s, t}:
                    out[v] += whole - flow(s, t, v)
    return out


def flows_in_rounding(n: int, directed: bool, edges) -> float:
    """What rounding can move a node's flow betweenness by capacities: two maximum flows for every pair, and each flow is the sum and
    difference of capacities, of which the largest, C, is rounded to 2^-53 C. 9,000 flows of python-igraph between two nodes of 1,500 random networks
    of 3 to 9 nodes, capacities from 1e-6 to 1e6, lie up to 2.08 such units from the exact ones; the bound allows 4 a flow."""
    pairs = (n - 1) * (n - 2) // (1 if directed else 2)
    return 2 * pairs * 4 * 2.0 ** -53 * max((abs(w) for u, v, w in edges if u != v), default=0.0)


@both
def flows_of_large_capacities(c) -> bool:
    """Both sides' values are the flow betweenness by capacities (_flow_through) to what rounding moves it by where a capacity is far above
    the value (flows_in_rounding)."""
    right = _flow_through(c)
    room = flows_in_rounding(c.n, c.directed, c.edges)
    return right is not None and all(len(x) == c.n and all(abs(a - float(b)) <= room < math.inf for a, b in zip(x, right))
                                     for x in (c.flat(c.t), c.flat(c.o)))


class _Division:
    """Girvan and Newman's division of a network of ties each there once: the edge of the largest betweenness goes, among those that tie
    the one that `pick` takes. The betweenness is worked out part by part in double precision, as the tools have it, and edges
    within 1e-9 of the largest tie; a part met again is not worked out again."""

    def __init__(self, c):
        self.n, self.edges, self.judged = c.n, sorted(_simple(c)), {}
        self.deg = [0] * c.n
        for e in self.edges:
            for v in e:
                self.deg[v] += 1

    def parts(self, edges, among) -> list:
        """(nodes, edges) of each part that holds one of the nodes `among`."""
        near, out, seen = defaultdict(list), [], set()
        for u, v in edges:
            near[u].append(v)
            near[v].append(u)
        for v in among:
            if v not in seen:
                part, stack = {v}, [v]
                while stack:
                    for w in near[stack.pop()]:
                        if w not in part:
                            part.add(w)
                            stack.append(w)
                seen |= part
                out.append((frozenset(part), frozenset(e for e in edges if e[0] in part)))
        return out

    def top(self, part) -> tuple:
        """The largest betweenness in the part, and the edges that have it."""
        if part not in self.judged:
            edges = sorted(part[1])
            b = _betweenness_of_a_part(sorted(part[0]), edges)
            self.judged[part] = float(b.max()), [e for e, x in zip(edges, b) if x >= b.max() * (1 - 1e-9)]
        return self.judged[part]

    def run(self, pick) -> tuple:
        """(the largest modularity of the run, the partitions that have it)"""
        m, begun = len(self.edges), self.parts(self.edges, range(self.n))
        groups = {p for p, _e in begun}
        active = [x for x in begun if x[1]]

        def quality() -> int:
            at = {v: i for i, p in enumerate(groups) for v in p}
            return 4 * m * sum(at[u] == at[v] for u, v in self.edges) - sum(sum(self.deg[v] for v in p) ** 2 for p in groups)
        best, held = quality(), {frozenset(groups)}
        while active:
            tops = [self.top(x) for x in active]
            most = max(b for b, _e in tops)
            i, e = pick([(i, e) for i, (b, es) in enumerate(tops) if b >= most * (1 - 1e-9) for e in es])
            whole, edges = active.pop(i)
            new = self.parts(edges - {e}, e)
            active += [x for x in new if x[1]]
            if len(new) == 2:
                groups = groups - {whole} | {p for p, _e in new}
                q = quality()
                if q >= best:
                    best, held = q, {frozenset(groups)} | (held if q == best else set())
        return Fraction(best, 4 * m * m), held


def _betweenness_of_a_part(nodes, edges):
    """The betweenness of each edge of a connected network, each pair of nodes once: the numbers of shortest paths level by level."""
    import numpy as np
    at, k = {v: i for i, v in enumerate(nodes)}, len(nodes)
    u, v = (np.array([at[e[i]] for e in edges]) for i in (0, 1))
    a = np.zeros((k, k))
    a[u, v] = a[v, u] = 1
    far, paths, front, level = np.where(np.eye(k) > 0, 0, -1), np.eye(k), np.eye(k), 0
    while True:
        front = np.where(far < 0, front @ a, 0)
        if not front.any():
            break
        level += 1
        far[front > 0] = level
        paths += front
    on = np.zeros((k, k))                   # on[s, v]: what flows from s through v to the nodes behind it
    for x in range(level, 0, -1):
        on += np.where(far == x - 1, paths * (np.where(far == x, (1 + on) / paths, 0) @ a), 0)
    share = (1 + on) / paths
    return sum(np.where(far[:, y] == far[:, x] + 1, paths[:, x] * share[:, y], 0).sum(axis=0) for x, y in ((u, v), (v, u))) / 2


@defined
def runs_of_the_division_drawn(c) -> bool:
    """Each side's answer is that of a run of the division that was carried out here (_Division), on up to 400 nodes: the modularity
    the largest of the run, or the partition one that has it. The edges that tie are drawn, for a partition those first that lie
    between two of its groups. For networks where the runs are too many to follow all (division_of_tied_edges then
    holds an answer to what every run has). At most 200 runs a side."""
    import random
    if not _simple(c) or not 1 < c.n <= 400:
        return False
    rng, division = random.Random(c.n), _Division(c)

    def met(rows) -> bool:
        if not all(len(r) == 1 and math.isfinite(r[0]) for r in rows):
            return False
        if len(rows) == 1:
            return any(abs(float(division.run(rng.choice)[0]) - rows[0][0]) <= 1e-12 for _ in range(200))
        if len(rows) != c.n:
            return False
        groups = defaultdict(set)
        for v, (x,) in enumerate(rows):
            groups[x].add(v)
        want = frozenset(map(frozenset, groups.values()))

        def toward(ties):
            return rng.choice([x for x in ties if rows[x[1][0]] != rows[x[1][1]]] or ties)
        return any(want in division.run(toward)[1] for _ in range(200))
    return met(c.t) and met(c.o)


@cause
def division_of_tied_edges(c) -> bool:
    """Both sides' value (a partition, or its modularity) is that of some run of the division, whichever of the edges
    that tie is removed. Where the runs are too many to follow, edges tie and each side's value is held to what every run's
    has: _of_no_division, _modularity_of_no_division."""
    e = tuple(sorted(_simple(c)))
    runs = _divisions(c.n, e, 0)
    if runs is None:
        if _forced_levels(c, 0)[1]:
            return False
        if len(c.t) == len(c.o) == 1 and c.n > 1:
            return not any(_modularity_of_no_division(c, s[0][0]) for s in (c.t, c.o))
        return not any(_of_no_division(c, _labels(s), 0) for s in (c.t, c.o))
    if len(c.t) == len(c.o) == 1 and c.n > 1:
        return all(any(abs(float(q) - s[0][0]) <= 1e-9 for q, _p in runs) for s in (c.t, c.o))
    return all(_labels(s) in {p for _q, best in runs for p in best} for s in (c.t, c.o))


@cause
def division_into_three(c) -> bool:
    """As division_of_tied_edges, the first partition of three groups or more."""
    runs = _divisions(c.n, tuple(sorted(_simple(c))), 3)
    if runs is None:
        return not _forced_levels(c, 3)[1] and not any(_of_no_division(c, _labels(s), 3) for s in (c.t, c.o))
    return all(_labels(s) in {r[-1] for r in runs} for s in (c.t, c.o))


# the causes that hold a pair to less, what every run must have, once the runs are too many to list: scripts/key_teeth.py plants on
# networks where that is so as well (the part `beyond` of teeth.json)
GIVES_UP = {
    "division_of_tied_edges": lambda c: _divisions(c.n, tuple(sorted(_simple(c))), 0) is None,
    "division_into_three": lambda c: _divisions(c.n, tuple(sorted(_simple(c))), 3) is None}



@both
def equal_votes(c) -> bool:
    """Both lists are runs of VoteRank: each node elected has the largest score of its round, or one within
    rounding of it, and the list stops where no score is left (a tie taken the other way may end it sooner). The other
    side's takes the first node of a tie."""
    return _votes(c, c.t, False) and _votes(c, c.o, False, True)


@both
def votes_of_rounding(c) -> bool:
    """The other side's list is a run of VoteRank, the tool's is one that goes on past the round where no score is
    left, electing nodes whose votes are what rounding leaves of a voting ability of 0 (F261)."""
    return _votes(c, c.t, True) and not _votes(c, c.t, False) and _votes(c, c.o, False, True)


def _votes(c, rows, dust, first=False) -> bool:
    """`first`: each pick is the first node with the largest score, as the entry breaks a tie. `dust`: past the round where every score is 0, a pick may be one with the largest score in the abilities as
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
        elif first and pick != min(v for v in range(c.n) if v not in done and score[v] == top):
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
        if any(len(r) != 1 for r in rows) or any(x not in range(c.n) for x in picks):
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


@cause
def first_node_of_a_lower_bound(c) -> bool:
    """The tool's nodes are the greedy's for closeness of a group but for the first, whose distance sum is not the least and
    whose lower bound at a level of its search is (runner/objects.py group_closeness_cut); the other side's are the greedy's."""
    from runner import objects
    g = objects.Graph(c.n, c.directed, c.edges, False)

    def keeps(rule, rows):
        return all(len(r) == 1 for r in rows) and objects.CHECKS[rule](g, {}, [r[0] for r in rows]) == [1.0]
    return keeps("group_closeness_greedy", c.o) and keeps("group_closeness_cut", c.t) and not keeps("group_closeness_greedy", c.t)


def _branchings(c, sign, transform):
    """(arcs of a largest branching, cheapest weight a branching of k arcs could have, the constant added per
    arc) under the weights sign * w."""
    best: dict = {}
    for u, v, w in c.ties:
        best[v] = min(best.get(v, math.inf), sign * w)
    r = c.reach(c.ties)
    sources = {frozenset(x for x in range(c.n) if x in r[v] and v in r[x]) for v in range(c.n)
               if all(a in r[v] for a, b, _w in c.ties if b in r[v] and v in r[b])}
    low = [0.0]
    for w in sorted(best.values()):
        low.append(low[-1] + w)
    ws = [w for *_e, w in c.edges]
    return c.n - len(sources), low, transform(min(ws), max(ws))


def _heaviest_branching(arcs) -> float:
    """The largest total weight of a branching (Edmonds 1967): the heaviest arc into each node, if above 0; a cycle of
    them is made one node, an arc into it at v weighing its own weight less that of v's arc plus the least on the cycle."""
    into: dict = {}
    for u, v, w in arcs:
        if u != v and w > 0 and (v not in into or w > into[v][1]):
            into[v] = (u, w)
    for start in into:
        seen, v = [], start
        while v in into and v not in seen:
            seen.append(v)
            v = into[v][0]
        if v in seen:
            ring = set(seen[seen.index(v):])
            least = min(into[x][1] for x in ring)
            at = lambda x: ("ring", v, len(arcs)) if x in ring else x  # noqa: E731, B023
            rest = [(at(a), at(b), w - into[b][1] + least if b in ring else w) for a, b, w in arcs if at(a) != at(b)]
            return sum(into[x][1] for x in ring) - least + _heaviest_branching(rest)
    return sum(w for _u, w in into.values())


@cause
def fewer_arcs_weigh_less(c) -> bool:
    """The tool's branching has fewer arcs than the largest one and scores at least as much under the weights
    s - w it maximizes, s = 2 max - min + 1: with K arcs of weight o the largest, k < K arcs of weight t need
    k s - t >= K s - o. The largest score of a branching, k s - t, is worked out (_heaviest_branching)."""
    if not c.ties or not all(map(math.isfinite, c.t[0] + c.o[0])):
        return False
    top, _low, s = _branchings(c, 1, lambda a, b: 2 * b - a + 1)
    t, o = c.t[0][0], c.o[0][0]
    best = _heaviest_branching([(u, v, s - w) for u, v, w in c.ties])
    near = 1e-12 * max(abs(best), c.n * abs(s))
    return any(abs(k * s - best - t) <= near and t <= o - (top - k) * s + near for k in range(top))


@cause
def other_is_lightest_of_most(c) -> bool:
    """The other side's weight is that of the lightest of the branchings with the most arcs: the heaviest under
    b - w, b so large that an arc more outweighs any weights (exact rationals)."""
    if not c.ties or len(c.o) != 1:
        return False
    ws = [Fraction(w) for *_e, w in c.ties]
    big = max(ws) + (c.n - 1) * (max(ws) - min(ws)) + 1
    top, *_ = _branchings(c, 1, lambda a, b: 0)
    want = top * big - _heaviest_branching([(u, v, big - Fraction(w)) for u, v, w in c.ties])
    return abs(c.o[0][0] - float(want)) <= 1e-12 * abs(float(want))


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


def _second_leads(c, weighted: bool, hubs: bool):
    """The matrix of two nodes, a loop of an undirected network counting twice, where the matrix that is asked for a leading
    vector (itself, or A A' for the hubs) is diagonal and its larger element is node 1's; None otherwise. The vector is then
    (0, 1), and igraph gives (1, 0)."""
    if c.n != 2:
        return None
    a = _matrix(c, weighted)
    if not c.directed:
        a[0, 0], a[1, 1] = 2 * a[0, 0], 2 * a[1, 1]
    m = a @ a.T if hubs else a
    return a if m[0, 1] == m[1, 0] == 0 and m[1, 1] > max(m[0, 0], 0) else None


def _named_first(c, weighted: bool, hubs: bool) -> bool:
    return _second_leads(c, weighted, hubs) is not None and _is(c, [1.0, 0.0]) and _is(c, [0.0, 1.0], c.o)


@cause
def eigenvector_of_node_0(c) -> bool:
    """Two nodes that no edge joins, node 1 with the more loops: the vector is node 1's alone, and the tool names node 0."""
    return _named_first(c, False, False)


@cause
def eigenvector_of_node_0_weighted(c) -> bool:
    """The same with weighted loops, node 1 with the heavier."""
    return _named_first(c, True, False)


@cause
def hub_of_node_0(c) -> bool:
    """Two nodes that link to no common node, node 1 with the more links (the arc 1 -> 0, or a loop): the hub is node 1, and the
    tool names node 0."""
    return _named_first(c, False, True)


def _authorities_of_node_0(c):
    """(the right authorities, igraph's) for such a network: what the hub points to, that is node 1's links, and node 0's."""
    a = _second_leads(c, False, True)
    if a is None:
        return None
    if not c.directed:
        return [0.0, 1.0], [1.0, 0.0]           # node 0 links to nobody but itself
    return tuple([float(x) / max(max(row), 1.0) for x in row] for row in (a[1] / a[1].max(), a[0]))


@cause
def authority_of_node_0(c) -> bool:
    """The same: the authorities are the nodes that node 1 links to; the tool gives those of node 0, all 0 where it has no link
    (python-igraph), or no number there (igraph)."""
    both = _authorities_of_node_0(c)
    return both is not None and _is(c, both[0], c.o) and (_is(c, both[1]) or no_authority_of_node_0(c))


@cause
def no_authority_of_node_0(c) -> bool:
    """The tool's side alone, where node 0 has neither a link nor a loop: igraph gives no number at both nodes, 0 / 0."""
    a = _second_leads(c, False, True)
    return a is not None and not a[0].any() and _is(c, [math.nan, math.nan])


@cause
def other_is_gephis_zero_without_links(c) -> bool:
    """The other side is Gephi's HITS where every tie is a loop: it leaves loops out and gives 0 at every node of a network without links
    (harness/manifest/readings.yaml, hits_authorities_as_gephi)."""
    return bool(c.edges) and all(u == v for u, v, _w in c.edges) and _is(c, [0.0] * c.n, c.o)


@cause
def authorities_of_node_0(c) -> bool:
    """The same, the two tools at fault beside each other where node 0 has no link: igraph gives no number, and python-igraph no
    node a value, or on an undirected network node 0."""
    both = _authorities_of_node_0(c)
    return both is not None and no_authority_of_node_0(c) and _is(c, both[1], c.o)


def _pair_divisions(c, weighted):
    """Newman's division of the graph, and the same with every community of two nodes left whole, igraph's
    (F110): runner/leading_eigen.py, exact values. Where nodes without ties can sit with the pair igraph
    divides the three or more, so both outcomes stand."""
    from runner.leading_eigen import MAX_WORK, Divisions as Every

    class Divisions(Every):
        def assignments(self, plus, minus, blocks):
            """Where the nodes of component zero are too many to put each on either side, all of them go to the one or to the
            other: two of the method's divisions (27 such nodes in a group of 31, a tree of 106 nodes)."""
            blocks = list(blocks)
            return super().assignments(plus, minus, blocks if 2 ** len(blocks) <= MAX_WORK else [set().union(*blocks)])

    class PairsWhole(Divisions):
        def _reach(self, g):
            if len(g) == 2 and g not in self._values and self.signs(g) is not None:
                self._values[g] = {self.part(g)} | (super()._reach(g) if self.isolates else set())
            return super()._reach(g)

        def _valid(self, g, labels):
            if len(g) == 2 and self.signs(g) is not None:
                whole = len({labels[v] for v in g}) == 1
                if whole or not self.isolates:
                    return whole, "" if whole else "a community of two nodes is divided"
            return super()._valid(g, labels)
    edges, ws = [(u, v) for u, v, _w in c.edges], [w for _u, _v, w in c.edges] if weighted else None
    return Divisions(c.n, edges, ws), PairsWhole(c.n, edges, ws)


def _gap(x, div) -> float:
    """How far x lies from the nearest modularity of these divisions."""
    return min((abs(x - float(v)) for v in div.values()), default=math.inf)


def _of_these(x, div, others) -> bool:
    """Whether x is a modularity of `div` and none of `others`: within 1e-12 of the one, and a hundred times as far from the other
    (two small components left in one group cost 9.4e-13 of modularity beside a tie of 635: s029_components of seed
    20270101000)."""
    mine, other = _gap(x, div), _gap(x, others)
    return mine <= 1e-12 and 100 * mine <= other and other > 0


def _pair_left_whole(c, weighted) -> bool:
    from runner.leading_eigen import Unresolved
    if c.directed or len(c.t) != 1 or len(c.o) != 1:
        return False
    t, o = c.t[0][0], c.o[0][0]
    try:
        method, pairs = _pair_divisions(c, weighted)
        return _gap(o, method) <= 1e-12 and _of_these(t, pairs, method)
    except Unresolved:
        return False


@cause
def pair_left_whole(c) -> bool:
    """The tool's modularity is that of Newman's division with every community of two nodes left whole, the other
    side's that of the division itself."""
    return _pair_left_whole(c, False)


@cause
def pair_left_whole_weighted(c) -> bool:
    """As pair_left_whole, with the weights."""
    return _pair_left_whole(c, True)


EIGENVALUE_TAKEN = 1e-8       # igraph's cluster_leading_eigen divides from this leading eigenvalue on, whatever the weights' scale (F457)


@cause
def small_eigenvalue_left_whole_weighted(c) -> bool:
    """The tool's modularity is that of Newman's division with every community left whole whose leading eigenvalue lies below
    1e-8 (and every one of two nodes, as in pair_left_whole), the other side's that of the division itself."""
    from runner.leading_eigen import Unresolved
    if c.directed or len(c.t) != 1 or len(c.o) != 1:
        return False
    try:
        method, pairs = _pair_divisions(c, True)
        floor = _pair_divisions(c, True)[1]
        floor.least = EIGENVALUE_TAKEN
        return _gap(c.o[0][0], method) <= 1e-12 and _of_these(c.t[0][0], floor, pairs)
    except Unresolved:
        return False


@cause
def pair_left_whole_groups(c) -> bool:
    """As pair_left_whole, for the groups themselves."""
    from runner.leading_eigen import Unresolved
    if c.directed or len(c.t) != c.n or len(c.o) != c.n:
        return False
    t, o = [x[0] for x in c.t], [x[0] for x in c.o]
    try:
        method, pairs = _pair_divisions(c, False)
        return method.valid(o)[0] and pairs.valid(t)[0] and not method.valid(t)[0]
    except Unresolved:
        return False


def _rows_at_1(c, weighted):
    """The ties, or their weights, with every row that does not add up to 0 scaled to 1: the W of the autocorrelation models. Whether a
    row adds up to 0 is asked of the decimals the weights are written as, as the definition asks it (weight_matrix of
    inference_definition_oracle.py), and not of the sum in doubles."""
    import numpy as np
    w, rows = np.zeros((c.n, c.n)), [{} for _ in range(c.n)]
    for u, v, z in c.ties:
        for i, j in ((u, v),) if c.directed else ((u, v), (v, u)):
            w[i, j] = w[i, j] + z if weighted else 1.0
            rows[i][j] = rows[i].get(j, 0) + Fraction(repr(float(z))) if weighted else Fraction(1)
    s = w.sum(axis=1)
    for i, row in enumerate(rows):
        if not sum(row.values()):
            s[i] = 0.0
            for j, x in row.items():
                w[i, j] = float(x)
    w[s != 0] /= s[s != 0][:, None]
    return w


def _end_of_rho(w) -> float:
    """The end of the definition's interval of rho: 1 / r, r the spectral radius of W, where an element of W is below 0, and 1 elsewhere. A weight
    below 0 that is alone in its row is 1 in W."""
    import numpy as np
    top = float(abs(np.linalg.eigvals(w)).max()) if (w < 0).any() else 1.0
    return 1 / top if top > 0 else 1.0


@cause
def own_likelihood(c) -> bool:
    """The tool stopped at another value of the autocorrelation parameter: outside the definition's interval [-1 / r, 1 / r], where the likelihood
    (rows of the weights scaled to 1) has poles, or short of the maximum. Its coefficients, variance and
    log-likelihood must be those of the model at the parameter it reports, and inside the interval its likelihood
    no higher than the other side's, which must be those of the model at a parameter within it. r, the spectral radius, is 1
    without an element of W below 0; with one it can be larger (16.4 on s015_messy of seed 20261231600, from a complex pair)."""
    if not (len(c.t) == len(c.o) == 2 and len(c.t[1]) == len(c.o[1]) == 3):
        return False
    for w in (_rows_at_1(c, False), _rows_at_1(c, True)):
        for m in ("lag", "error"):
            if _profile(c, c.t, m, 1e-9, w) and _profile(c, c.o, m, 1e-9, w):
                end = _end_of_rho(w)
                if abs(c.o[1][0]) <= end * (1 + 1e-9) and (abs(c.t[1][0]) > end or c.t[1][2] <= c.o[1][2] + 1e-6 * abs(c.t[1][2])):
                    return True
    return False


def _runs_away(n, directed, edges) -> bool:
    """Whether the likelihood of the error model has no maximum over all rho: with W y = W X b for some b, W the ties with rows
    scaled to 1, the residual (I - rho W)(y - X b) is y - X b at every rho, so the variance stays below a bound while
    log |det(I - rho W)| grows without end with |rho|, as W is not 0."""
    import numpy as np
    if n < 3:
        return False
    w = np.zeros((n, n))
    for u, v, *_w in edges:
        w[u, v] = 1.0
        if not directed:
            w[v, u] = 1.0
    s = w.sum(axis=1)
    w[s != 0] /= s[s != 0][:, None]
    y = np.array([(7 * v) % 11 for v in range(n)], dtype=float)
    x = np.column_stack([np.ones(n), [(3 * v) % 5 for v in range(n)]])
    left, right = w @ y, w @ x
    rest = left - right @ np.linalg.lstsq(right, left, rcond=None)[0]
    # some eigenvalue of W is not 0: without one det(I - rho W) is 1 at every rho
    turns = abs(np.linalg.eigvals(w)).max() > 1e-3
    return bool(turns and left.any() and np.linalg.norm(rest) <= 1e-12 * np.linalg.norm(left))


@cause
def likelihood_without_end(c) -> bool:
    """The error model where the likelihood grows without end (_runs_away): the tool stopped far outside [-1, 1] at a likelihood
    above the other side's, and both sides' numbers are those of the model at the rho they report (own_likelihood)."""
    return own_likelihood(c) and _runs_away(c.n, c.directed, c.ties) and abs(c.t[1][0]) > 1 and c.t[1][2] > c.o[1][2]


def runaway_likelihood(n: int, directed: bool, edges) -> float:
    """No size bounds the rho at which a search stops where the likelihood has no maximum; 0 where it has one."""
    return math.inf if _runs_away(n, directed, edges) else 0.0


def _profile(c, rows, model, near, w) -> bool:
    """Whether the coefficients, variance and log-likelihood are the model's, W given, at the parameter reported."""
    import numpy as np
    if c.n < 3 or not all(map(math.isfinite, rows[0] + rows[1])):
        return False
    rho, sigma, like = rows[1]
    y = np.array([(7 * v) % 11 for v in range(c.n)], dtype=float)
    x = np.column_stack([np.ones(c.n), [(3 * v) % 5 for v in range(c.n)]])
    a = np.eye(c.n) - rho * w
    left, right = (a @ y, x) if model == "lag" else (a @ y, a @ x)
    beta = np.linalg.lstsq(right, left, rcond=None)[0]
    res = left - right @ beta
    var = float(res @ res) / c.n
    if var <= 0:
        return False
    ll = np.linalg.slogdet(a)[1] - c.n / 2 * (math.log(2 * math.pi * var) + 1)
    return all(abs(p - q) <= near * max(abs(p), abs(q), 0.01) < math.inf for p, q in zip([*beta, sigma, like], [*rows[0], math.sqrt(var), ll]))


@cause
def two_nodes_or_no_ties(c) -> bool:
    return c.n <= 2 or not c.ties


def _third_path_missed(adj, s, t, budget=5000) -> bool:
    """Whether two shortest paths taken one after another, each out of the network when it is found, can leave no path from
    s to t; not past `budget` paths tried."""
    tried = [0]

    def shortest(gone):
        """The shortest paths without the arcs `gone`, as lists of arcs; none where t is out of reach."""
        far, order = {s: 0}, [s]
        for u in order:
            for v in adj[u]:
                if v not in far and (u, v) not in gone:
                    far[v] = far[u] + 1
                    order.append(v)
        if t not in far:
            return

        def back(v):
            if v == s:
                yield []
            for u in far:
                if far[u] == far[v] - 1 and v in adj[u] and (u, v) not in gone:
                    for head in back(u):
                        yield [*head, (u, v)]
        yield from back(t)

    def without(gone, path, both):
        return gone | set(path) | ({(v, u) for u, v in path} if both else set())

    both = all(u in adj[v] for u, a in enumerate(adj) for v in a)       # an edge without direction goes both ways
    for first in shortest(frozenset()):
        left = without(set(), first, both)
        for second in shortest(left):
            tried[0] += 1
            if tried[0] > budget:
                return False
            if next(shortest(without(left, second, both)), None) is None:
                return True
    return False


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
        if len(r) != 2 or r[0] != float(k >= 2) or r[1] not in ((0.0, 1.0) if k >= 3 else (0.0,)) or \
                k >= 3 and not r[1] and not _third_path_missed(adj, u, v):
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


def _fewer_mappings(c, labels) -> bool:
    if not c.directed or not has_loops(c) or not len(c.t) == len(c.o) == 1 or not c.n:
        return False
    k, found = c.t[0]
    every = _reversals(c.n, tuple((u, v) for u, v, _w in c.edges), labels)
    return every is not None and c.o[0] == (float(every), 1.0) and k == int(k) and 0 <= k < every and found == float(k > 0)


@lru_cache(maxsize=64)
def _reversals(n, arcs, labels) -> int:
    """The bijections v -> f(v) that carry the arcs, with their multiplicity, to the same with node v named
    n - 1 - v; with `labels` those that keep v mod 2. At most 5000, the entry's cap; None where the search is too
    long to tell how many."""
    many = Counter(arcs)
    there = Counter((n - 1 - u, n - 1 - v) for u, v in arcs)
    if not (labels and n % 2 == 0):         # v -> n - 1 - v is one, and so is it after any exchange of nodes in no tie
        tied = {x for a in arcs for x in a}
        free = [v for v in range(n) if v not in tied]
        ways = 1
        for k in ([v % 2 for v in free].count(0), [v % 2 for v in free].count(1)) if labels else (len(free),):
            ways *= math.factorial(min(k, 12))
        if ways >= 5000:
            return 5000
    found, todo, steps = 0, [()], 0
    while todo and found < 5000:
        f = todo.pop()
        v, steps = len(f), steps + n * (len(f) + 1)
        if steps > 3_000_000:
            return None
        if v == n:
            found += 1
            continue
        todo += [(*f, x) for x in range(n) if x not in f and not (labels and (x - v) % 2)
                 and all(many[u, v] == there[y, x] and many[v, u] == there[x, y] for u, y in enumerate((*f, x)))]
    return found


@both
def fewer_mappings(c) -> bool:
    """A digraph with loops: the other side counts every isomorphism onto the reversed copy (_reversals), the
    tool some of them or none."""
    return _fewer_mappings(c, False)


@both
def fewer_mappings_labels(c) -> bool:
    """As fewer_mappings, labels v mod 2 kept."""
    return _fewer_mappings(c, True)


@cause
def long_cycle(c) -> bool:
    """The network is one cycle of 26 or more nodes, and the other side has its intersection array: b = 2, 1, ..., 1
    and c = 1, ..., 1, the last 2 where the length is even."""
    adj = c.nbrs(_simple(c), False)
    d = c.n // 2
    return c.n >= 26 and len(_simple(c)) == c.n and all(len(a) == 2 for a in adj) and len(c.reach(c.ties, False)[0]) == c.n \
        and c.flat(c.o) == [2.0] + [1.0] * (2 * d - 2) + [2.0 - c.n % 2] and len(c.t) == 1 and all(map(math.isnan, c.t[0]))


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


@both
def zero_ties_not_communicating(c) -> bool:
    """Communicability betweenness: the tool's is that of the network without its edges (loops too) of weight 0,
    the other side's that of all of them, worked out without subtracting two exponentials where the walks can be counted
    (_communicability_betweenness): on a tree of 99 nodes the subtraction is 1.6e-9 off. Where the lost edges part two nodes, the tool divides 0 by
    0 for them: nan at every node but the two themselves."""
    left = [e[:2] for e in c.edges if e[2] != 0]
    if len(left) == len(c.edges) or len(c.t) != c.n or len(c.o) != c.n:
        return False
    apart = [set(range(c.n)) - {v} - set(r) for v, r in enumerate(Case(c.n, [(*e, 1) for e in left], False, [], []).reach(left))]
    right = _communicability_betweenness(c) or _communicability(c.n, [e[:2] for e in c.edges])
    # nan at r: two nodes other than r that no walk joins
    lost = [any(p != r and apart[p] - {r} for p in range(c.n)) for r in range(c.n)]
    return all(x != x if gone else abs(x - y) <= 1e-9
               for x, y, gone in zip(c.flat(c.t), _communicability(c.n, left), lost)) and \
        all(abs(x - y) <= 1e-9 for x, y in zip(c.flat(c.o), right))


@per_graph
def _path_betweenness(c, own_predecessor, edges=False):
    """Weighted betweenness by Brandes's count, edges in the order given (of the nodes, or of the edges). With
    `own_predecessor` a loop of length 0 doubles its node's paths and makes the node its own predecessor, as in
    NetworkX."""
    adj: list[dict] = [{} for _ in range(c.n)]
    for u, v, w in c.edges if own_predecessor else c.ties:
        w = adj[u][v] = min(w, adj[u].get(v, w))                    # of parallel edges the shortest
        if not c.directed:
            adj[v][u] = w
    out, on = [0.0] * c.n, defaultdict(float)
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
            part = (1 + gain[v]) / paths[v]
            for p in pred[v]:
                gain[p] += paths[p] * part
                on[(p, v) if c.directed else (min(p, v), max(p, v))] += paths[p] * part
            if v != s:
                out[v] += gain[v]
    if edges:
        out = [on[(u, v) if c.directed else (min(u, v), max(u, v))] for u, v, _w in c.edges]
    return out if c.directed or c.n < (2 if edges else 3) else [x / 2 for x in out]     # NetworkX halves from the size where it expects a value


@cause
def loop_among_predecessors(c) -> bool:
    """Weighted betweenness: the tool's is the count in which a loop of length 0 makes its node its own
    predecessor, the other side's that without loops."""
    return zero_length_loop(c) and _is(c, _path_betweenness(c, True)) and _is(c, _path_betweenness(c, False), c.o)


@per_graph
def _on_simple_paths(c, edges=True, budget=2_000_000):
    """Weighted edge betweenness by listing the shortest paths (no node twice), None past `budget` steps. With `edges`
    False the betweenness of the nodes, each of several parallel edges a path of its own."""
    adj: list[dict] = [{} for _ in range(c.n)]
    many: Counter = Counter()
    for u, v, w in c.ties:
        for x, y in ((u, v),) if c.directed else ((u, v), (v, u)):
            if edges or w < adj[x].get(y, math.inf):
                adj[x][y], many[x, y] = w, 0
            many[x, y] += w == adj[x][y]
    d = _shortest(Case(c.n, [(u, v, w) for u in range(c.n) for v, w in adj[u].items()], True, [], []))
    on, steps = defaultdict(float), 0
    for s in range(c.n):          # every start of a shortest path is one itself: all targets in one listing
        total, count, stack = Counter(), defaultdict(Counter), [(s, (s,), 1)]
        while stack:
            v, path, k = stack.pop()
            steps += 1
            if steps > budget:
                return None
            if v != s:
                total[v] += k
                for x in zip(path, path[1:]) if edges else path[1:-1]:
                    count[v][x] += k
            stack += [(x, (*path, x), k * (1 if edges else many[v, x])) for x, w in adj[v].items()
                      if x not in path and abs(d[s][v] + w - d[s][x]) <= 1e-9 * abs(d[s][x])]
        for t, passed in count.items():
            for x, k in passed.items():
                on[x if not edges or c.directed else (min(x), max(x))] += k / total[t]
    where = [(u, v) if c.directed else (min(u, v), max(u, v)) for u, v, _w in c.edges] if edges else range(c.n)
    return [on[x] / (1 if c.directed else 2) for x in where]


@cause
def zero_length_edges_both_ways(c) -> bool:
    """Weighted edge betweenness with lengths 0: the tool's is Brandes's count, which follows such an edge from the
    node it settles first and counts paths that pass a node twice, the other side's the share of the listed paths."""
    if not zero_length_step(c) or not _is(c, _path_betweenness(c, True, True)):
        return False
    listed = _on_simple_paths(c)
    return listed is not None and _is(c, listed, c.o)


@per_graph
def _settled_first(c) -> list[float]:
    """The betweenness of the nodes by the count of the Boost Graph Library (its licence lets its header be read): the
    paths and predecessors of Brandes's count are taken over an edge only while its far end is not settled, so of two nodes
    joined by an edge of length 0 the one settled first never learns of the paths that reach it by the other. Which one that
    is, its heap of four children a node decides: a child moves up only when strictly nearer. A loop of length 0 doubles its
    node's paths and makes the node its own predecessor."""
    adj: list[list] = [[] for _ in range(c.n)]
    for u, v, w in c.edges:
        adj[u].append((v, w))
        if not c.directed:
            adj[v].append((u, w))
    out = [0.0] * c.n
    for s in range(c.n):
        dist, paths, pred = [math.inf] * c.n, [0.0] * c.n, [[] for _ in range(c.n)]
        dist[s], paths[s] = 0.0, 1.0
        heap, order, settled = [s], [], set()

        def rise(i):
            v = heap[i]
            while i and dist[v] < dist[heap[(i - 1) // 4]]:
                heap[i] = heap[(i - 1) // 4]
                i = (i - 1) // 4
            heap[i] = v
        while heap:
            v, last = heap[0], heap.pop()
            order.append(v)
            if heap:
                heap[0], i = last, 0
                while 4 * i + 1 < len(heap):
                    j = min(range(4 * i + 1, min(4 * i + 5, len(heap))), key=lambda j: dist[heap[j]])
                    if not dist[heap[j]] < dist[last]:
                        break
                    heap[i], heap[j], i = heap[j], last, j
            for x, w in adj[v]:
                if x in settled:
                    continue
                if dist[v] + w < dist[x]:
                    if dist[x] == math.inf:
                        heap.append(x)
                    dist[x], paths[x], pred[x] = dist[v] + w, paths[v], [v]
                    rise(heap.index(x))
                elif dist[v] + w == dist[x]:
                    paths[x] += paths[v]
                    pred[x].append(v)
            settled.add(v)
        gain = [0.0] * c.n
        for x in reversed(order):
            for v in pred[x]:
                gain[v] += paths[v] / paths[x] * (1 + gain[x])
            if x != s:
                out[x] += gain[x]
    return out if c.directed else [x / 2 for x in out]


@cause
def zero_length_edges_one_way(c) -> bool:
    """Weighted betweenness of the nodes with lengths 0: the tool's is the count that follows such an edge only from
    the end it settles first, the other side's the share of the listed paths that pass a node."""
    if not any(w == 0 for _u, _v, w in c.edges) or not _is(c, _settled_first(c)):
        return False
    listed = _on_simple_paths(c, False)
    return listed is not None and _is(c, listed, c.o)


@per_graph
def _infinite_lengths(c, edges, near, infinite, order=0, length=lambda w: 1 / w, sources=1, targets=1):
    """Betweenness of the nodes or the edges under the lengths 1 / w (or `length`). A tie of weight 0 is absent, or with
    `infinite` as long as infinity, and then every node past it is at the same infinite distance: one settled
    already gains the paths of the node that reaches it again, which Brandes's sums back along the predecessors
    then divide by. Two lengths are equal within a share `near` of their sum and 2 (igraph's rule, F100). `order`: which of two nodes at one distance
    is settled first. The routes from the nodes divisible by `sources` (or from those it lists) to those divisible by `targets` are counted."""
    step = (1, 7919, 15485863, 32452843, 49979687, 67867967)[order // 2]
    turn = -1 if order % 2 else 1

    def first(x):
        return turn * (x * step % 104729)
    adj: list[list] = [[] for _ in range(c.n)]
    for i, (u, v, w) in enumerate(c.edges):
        if u != v and (w or infinite):
            adj[u].append((v, length(w) if w else math.inf, i))
            if not c.directed:
                adj[v].append((u, length(w) if w else math.inf, i))
    nodes, on = [0.0] * c.n, [0.0] * len(c.edges)
    for s in range(0, c.n, sources) if isinstance(sources, int) else sources:
        dist, paths, pred, settled, heap = {s: 0}, {s: 1.0}, {s: []}, [], [(0, 0, s)]
        done = set()
        while heap:
            d, _first, v = heapq.heappop(heap)
            if v in done or d != dist[v]:
                continue
            done.add(v)
            settled.append(v)
            for x, w, i in adj[v]:
                new, old = d + w, dist.get(x)
                same = old is not None and (new == old or new < math.inf and abs(new - old) <= near * (new + old + 2))
                if old is None or new < old and not same:
                    dist[x], paths[x], pred[x] = new, paths[v], [(v, i)]
                    heapq.heappush(heap, (new, first(x), x))
                elif same and x != s:
                    paths[x] += paths[v]
                    if x not in done:
                        pred[x].append((v, i))
        gain = dict.fromkeys(settled, 0.0)
        for v in reversed(settled):
            for p, i in pred[v]:
                part = paths[p] / paths[v] * ((v % targets == 0) + gain[v])
                gain[p] += part
                on[i] += part
            if v != s:
                nodes[v] += gain[v]
    share = 1.0 if c.directed else 0.5
    return [x * share for x in (on if edges else nodes)]


def _eliminated(c, fraction) -> bool:
    """Katz centrality scaled to length 1. The other side's is the sum over the walks (_katz_system). The tool's is what an
    elimination in double precision leaves: x' with (I - M) x' equal in every element, to n u times the size of I - M."""
    import numpy as np
    t, o, got = np.array(c.flat(c.t)), np.array(c.flat(c.o)), _katz_system(c.n, c.directed, c.edges, fraction)
    if got is None or len(t) != c.n or len(o) != c.n or not np.isfinite(t).all():
        return False
    m, x = got
    size = np.linalg.norm(x)
    a = np.eye(c.n) - m
    if abs(np.linalg.norm(t) - 1) > 1e-9 or t.sum() <= 0:       # NetworkX divides by the length and by the sign of the sum
        return False
    return bool((abs(o - x / size) <= 1e-9 * x / size + 1e-15).all()
                and np.linalg.norm(a @ t - 1 / size) <= 2 * c.n * 2.0 ** -53 * np.linalg.norm(a))


@cause
def katz_eliminated_050(c) -> bool:
    """_eliminated, alpha 0.5 of the inverse leading eigenvalue."""
    return _eliminated(c, 0.5)


@cause
def katz_eliminated_080(c) -> bool:
    """_eliminated, alpha 0.8 of the inverse leading eigenvalue."""
    return _eliminated(c, 0.8)


@cause
def p_at_level(c) -> bool:
    """The disparity backbone keeps the edges with p = (1 - w / s)^(k - 1) below 1/5 at one of their ends. The two sides
    differ only at edges whose exact p is 1/5: the tool keeps some of them, computing p in doubles (1 - 0.8 is just
    below the double nearest to 0.2, which is itself above 1/5), the other side none; elsewhere both have the exact answer."""
    t, o = c.flat(c.t), c.flat(c.o)
    ends = [frozenset(e[:2]) for e in c.edges]
    if c.directed or len(t) != len(c.edges) or len(o) != len(t) or len(set(ends)) < len(ends) or any(w <= 0 for *_e, w in c.edges):
        return False
    at: list[list] = [[] for _ in range(c.n)]
    for u, v, w in c.edges:
        if u != v:
            at[u].append(Fraction(w))
            at[v].append(Fraction(w))
    differ = False
    for (u, v, w), a, b in zip(c.edges, t, o):
        p = min([(1 - Fraction(w) / sum(at[x])) ** (len(at[x]) - 1) for x in (u, v) if u != v and len(at[x]) > 1],
                default=Fraction(1))
        if a not in (0.0, 1.0) or b != float(p < Fraction(1, 5)) or a != b and p != Fraction(1, 5):
            return False
        differ |= a != b
    return differ


def _lightest_apart(n, edges) -> list:
    """The modularity of each partition of an undirected network into the k nodes of the least strengths, each alone, and one group of the
    others, for k from 1 to n - 1, from weights in fractions."""
    strength, near = [Fraction(0)] * n, defaultdict(list)
    for u, v, w in edges:
        strength[u] += w
        strength[v] += w
        if u != v:
            near[u].append((v, w))
            near[v].append((u, w))
    twice = sum(strength)
    inside, held, squares, apart, out = twice / 2, twice, twice ** 2, set(), []
    for v in sorted(range(n), key=lambda v: (strength[v], v))[:-1]:
        apart.add(v)
        inside -= sum(w for u, w in near[v] if u not in apart)      # its loops stay within a group, its own
        squares += (held - strength[v]) ** 2 - held ** 2 + strength[v] ** 2
        held -= strength[v]
        out.append(float(2 * inside / twice - squares / twice ** 2))
    return out


@cause
def near_best_partition(c) -> bool:
    """The tool's modularity is that of a partition and lies below the best one's, the other side's, by no more than the 1e-7 to which its
    integer program is solved. The partitions are scored in whole numbers, the strongest nodes placed first: a beginning is
    left where all the ties still to come, were they inside groups, could not bring it within 2e-7 of the other side's number, and the
    cause does not hold where that takes more than 400,000 steps. On more than 10 nodes, where the best is one group of all
    (0), the partitions that leave the nodes of the least strengths, each alone, out of that group are tried first."""
    t, o = c.flat(c.t), c.flat(c.o)
    exact = [(u, v, Fraction(w)) for u, v, w in c.edges]
    if len(t) != 1 or len(o) != 1 or not all(map(math.isfinite, t + o)) or not c.n or any(w < 0 for *_e, w in exact) or not any(w for *_e, w in exact):
        return False
    if c.n > 10 and (o[0] == 0 and not c.directed and -1e-7 <= t[0] < 0 and any(abs(t[0] - x) <= min(1e-15, 1e-3 * abs(x)) < math.inf for x in _lightest_apart(c.n, exact))):
        return True
    unit = 2 * math.lcm(*(w.denominator for *_e, w in exact))       # twice, so that half a strength is whole too
    strength = [0] * c.n
    for u, v, w in exact:
        strength[u] += w
        strength[v] += w
    place = {v: k for k, v in enumerate(sorted(range(c.n), key=lambda v: -strength[v]))}
    out, into, tie = [0] * c.n, [0] * c.n, [[0] * c.n for _ in range(c.n)]
    for a, b, w in exact:
        u, v, x = place[a], place[b], int(w * unit)
        out[u] += x
        into[v] += x
        tie[max(u, v)][min(u, v)] += x
    total = sum(out)
    if not c.directed:
        out = into = [(x + y) // 2 for x, y in zip(out, into)]
    rest = [0] * (c.n + 1)          # the ties that the nodes from v on bring
    for v in reversed(range(c.n)):
        rest[v] = rest[v + 1] + sum(tie[v])
    values, floor, steps = set(), (Fraction(o[0]) - Fraction(2, 10 ** 7)) * total ** 2, 0

    def split(groups, v, inside, chance):
        """`groups`: the nodes, the strength out and the strength in of each; `chance`: the sum of the products of the two."""
        nonlocal steps
        steps += 1
        if steps > 400_000 or (inside + rest[v]) * total - chance < floor:
            return
        if v == c.n:
            values.add(inside * total - chance)
            return
        for k, (nodes, x, y) in enumerate(groups):
            groups[k] = [*nodes, v], x + out[v], y + into[v]
            split(groups, v + 1, inside + tie[v][v] + sum(tie[v][a] for a in nodes), chance - x * y + (x + out[v]) * (y + into[v]))
            groups[k] = nodes, x, y
        split([*groups, ([v], out[v], into[v])], v + 1, inside + tie[v][v], chance + out[v] * into[v])
    split([], 0, 0, 0)
    if steps > 400_000 or not values:
        return False
    scores = [float(Fraction(x, total ** 2)) for x in values]
    best = max(scores)
    return abs(o[0] - best) <= 1e-12 and best - 1e-7 <= t[0] < best and any(abs(t[0] - x) <= 1e-15 for x in scores)


@per_graph
def _leading_parts(c, loop=2):
    """The graph read undirected (arcs between two nodes adding, a loop twice, or `loop` times): (its matrix, ||A||_2, the parts whose
    leading eigenvalue is ||A||_2, each as the eigenvector of its nodes with a largest element of 1). A part is
    connected, so its leading eigenvalue is simple and that vector is positive (Perron and Frobenius); two that
    share an eigenvalue differ by the rounding of eigh alone, n u ||A||_2 each."""
    import numpy as np
    a = np.zeros((c.n, c.n))
    for u, v, _w in c.edges:
        a[u, v] += loop / 2 if u == v else 1
        a[v, u] += loop / 2 if u == v else 1
    parts, seen = [], set()
    for v, near in enumerate(c.reach(c.edges, False)):
        if v not in seen:
            seen |= near
            at = sorted(near)
            values, vectors = np.linalg.eigh(a[np.ix_(at, at)])
            x = np.zeros(c.n)
            x[at] = abs(vectors[:, -1]) / abs(vectors[:, -1]).max()
            parts.append((float(values[-1]), x))
    norm = max((r for r, _x in parts), default=0.0)
    return a, norm, [x for r, x in parts if norm > 0 and r >= norm * (1 - 2 * c.n * 2.0 ** -53)]


def _near_pair(n, directed, edges):
    """(the matrix, ||A||_2, two unit vectors) of the network read undirected, a loop twice, where its two largest eigenvalues are
    one number to the rounding of a symmetric eigensolver, 2 n u ||A||_2, and the third is a thousandth of ||A||_2 below them;
    None otherwise. Two nodes with loops far apart on a long cycle do this: the exact values differ by some 0.41^(2 d) at a
    distance d. No solver in double precision tells the two vectors apart, and gives any mixture of them."""
    import numpy as np
    a = _leading_parts(Case(n, edges, directed, [], []))[0]
    if n < 3:
        return None
    w, q = np.linalg.eigh(a)
    norm = float(abs(w).max())
    if not 0 < norm or w[-2] < norm * (1 - 2 * n * 2.0 ** -53) or w[-3] > norm * (1 - 1e-3):
        return None
    return a, norm, q[:, -2:]


@cause
def near_pair_of_leading_values(c) -> bool:
    """The two largest eigenvalues of the network are one number in double precision (_near_pair), so the leading vector cannot be
    told from a mixture of two. Each side gives such a mixture with a largest element of 1, to the residual that
    leading_eigenvalue_of_parts allows: graph-tool's with a sum not below 0, igraph's with nothing below 0."""
    import numpy as np
    got = _near_pair(c.n, c.directed, c.edges)
    if got is None:
        return False
    a, norm, _q = got
    nu = c.n * 2.0 ** -53
    for rows, low in ((c.t, -math.inf), (c.o, 0.0)):
        x = np.array(c.flat(rows))
        if len(x) != c.n or not np.isfinite(x).all() or abs(x.max() - 1) > 2.0 ** -51 or x.min() < low or x.sum() < -nu * abs(x).sum():
            return False
        if not np.linalg.norm(a @ x - norm * x) <= (3 * nu + 2e-15) * norm * np.linalg.norm(x) < math.inf:
            return False
    return True


@per_graph
def _near_pair_range(c):
    """(the least, the largest) centralization of a mixture of the two vectors of _near_pair with a sum above 0 and a largest element
    of 1, over 20,000 mixtures around the circle, each end moved out by the largest step between neighbours; None without such a pair."""
    import numpy as np
    got = _near_pair(c.n, c.directed, c.edges)
    if got is None:
        return None
    turn = np.linspace(0, 2 * math.pi, 20_001)
    x = np.column_stack([np.cos(turn), np.sin(turn)]) @ got[2].T
    keep = x.sum(axis=1) > 1e-6
    top = x.max(axis=1)
    value = np.where(keep, c.n - x.sum(axis=1) / np.where(keep, top, 1.0), np.nan) / (c.n - 2)
    step = float(np.nanmax(abs(np.diff(value))))
    return float(np.nanmin(value)) - step, float(np.nanmax(value)) + step


@cause
def centralization_over_zero(c) -> bool:
    """Two nodes, each a part of its own, whose loops give them the same leading eigenvalue: every vector is a leading one. The centralization is
    the sum of (largest - x) over n - 2 = 0: nothing over nothing for equal elements (the other side), infinite for any others (the tool)."""
    return c.n == 2 and len(_leading_parts(c)[2]) == 2 and len(c.t) == len(c.o) == 1 and c.t[0] == (math.inf,) \
        and len(c.o[0]) == 1 and math.isnan(c.o[0][0])


@cause
def centralization_of_a_near_pair(c) -> bool:
    """Where the leading vector cannot be told from a mixture of two (_near_pair), each side is the centralization of some mixture."""
    ends = _near_pair_range(c)
    return ends is not None and all(len(s) == 1 and len(s[0]) == 1 and ends[0] <= s[0][0] <= ends[1] for s in (c.t, c.o))


def near_pair_centralization(n: int, directed: bool, edges) -> float:
    """How far the centralizations of two such mixtures can lie apart; 0 where the leading vector is one."""
    ends = _near_pair_range(Case(n, edges, directed, [], []))
    return ends[1] - ends[0] if ends else 0.0


@cause
def leading_eigenvalue_of_parts(c) -> bool:
    """The network read undirected has several parts with the same leading eigenvalue r = ||A||_2, so its eigenvector is
    not unique: every mixture of theirs is one. Each side gives a vector x of that space, its largest element 1 (igraph's to an ulp or two).
    graph-tool's (4.6, by the Lanczos method) may weigh a part below 0, but its sum is not below 0; igraph's has nothing
    below 0. An eigensolver in double precision leaves |A x - t x| <= (n u + e) r |x| (n u its backward error, e = 1e-15
    the relative residual at which graph-tool is told to stop; compare._eigen_bound) for a t as near to r as that, and
    the product here rounds by n u r |x| at most: |A x - r x| <= (3 n u + 2 e) r |x|, in the 2-norm."""
    import numpy as np
    a, norm, parts = _leading_parts(c)
    if len(parts) < 2:
        return False
    nu = c.n * 2.0 ** -53
    for rows, low in ((c.t, -math.inf), (c.o, 0.0)):
        x = np.array(c.flat(rows))
        if len(x) != c.n or not np.isfinite(x).all() or abs(x.max() - 1) > 2.0 ** -51 or x.min() < low or x.sum() < -nu * abs(x).sum():
            return False
        if np.linalg.norm(a @ x - norm * x) > (3 * nu + 2e-15) * norm * np.linalg.norm(x):
            return False
    return True


def _gephis_iterate(c, rows) -> bool:
    """The values are Gephi's eigenvector centrality (F014) as runner/at_least.py works it out, on up to 400 nodes: a million steps, a
    digraph without its directions, the weights not used."""
    from runner import at_least
    if c.n > at_least.GEPHI_MOST or not c.edges:
        return False
    return _is(c, at_least.gephi_iterate(c, c.directed)[0], rows)


@cause
def mixture_of_parts_beside_an_iterate(c) -> bool:
    """As leading_eigenvalue_of_parts for one side alone (graph-tool), whose vector of the leading eigenspace weighs one of the parts
    below 0. The other side ends an iteration from equal numbers before it is at a vector of that space, and is worked out: Gephi's
    (_gephis_iterate) or, without directions, NetworKit's (iterate_at_a_rounded_stop_unweighted, F064)."""
    import numpy as np
    a, norm, parts = _leading_parts(c)
    t, o, nu = np.array(c.flat(c.t)), np.array(c.flat(c.o)), c.n * 2.0 ** -53
    if len(parts) < 2 or len(t) != c.n or len(o) != c.n or not (np.isfinite(t).all() and np.isfinite(o).all()):
        return False
    rows = c.o
    if t.min() >= -2 * nu:
        t, o, rows = o, t, c.t
    return bool(abs(t.max() - 1) <= 2.0 ** -51 and t.min() < -2 * nu and t.sum() >= -nu * abs(t).sum()
                and np.linalg.norm(a @ t - norm * t) <= (3 * nu + 2e-15) * norm * np.linalg.norm(t) < math.inf
                and (_gephis_iterate(c, rows) or _rounded_stop(Case(c.n, c.edges, c.directed, rows, rows), False, 1000)))


@cause
def other_is_gephis_iterate(c) -> bool:
    """The other side is Gephi's iteration on the arcs into each node, without the weights (F014), on up to 400 nodes."""
    from runner import at_least
    return 0 < c.n <= at_least.GEPHI_MOST and bool(c.edges) and _is(c, at_least.gephi_iterate(c)[0], c.o)


@cause
def leading_eigenvalue_of_parts_unit(c) -> bool:
    """As leading_eigenvalue_of_parts, for the entry that gives vectors of length 1 and counts a loop once. The other side
    may be a power iteration x' = (A + I) x / |(A + I) x| that ends at a step of n 1e-14 in the 1-norm, which
    leaves |A x - r x| <= (r + 1) n 1e-14 more."""
    import numpy as np
    a, norm, parts = _leading_parts(c, 1)
    if len(parts) < 2 or c.directed:
        return False
    nu = c.n * 2.0 ** -53
    for rows, low, step in ((c.t, -math.inf, 0.0), (c.o, 0.0, c.n * 1e-14)):
        x = np.array(c.flat(rows))
        if len(x) != c.n or not np.isfinite(x).all() or abs(np.linalg.norm(x) - 1) > 4 * nu or x.min() < low or x.sum() < -nu * abs(x).sum():
            return False
        if np.linalg.norm(a @ x - norm * x) > (3 * nu + 2e-15) * norm + (norm + 1) * step:
            return False
    return True


@cause
def information_of_parts(c) -> bool:
    """Several parts of the network have ties of weight other than 0: L + J is singular and nothing has an information. The
    other side says so at every node with such a tie and gives the others 0; the tool's scores are the rounding of its
    inverse, no larger than n^2 u times the size of its matrix."""
    ties = [(u, v, w) for u, v, w in c.ties if w != 0 and u != v]
    tied, seen = {x for u, v, _w in ties for x in (u, v)}, set()
    t, o = c.flat(c.t), c.flat(c.o)
    if len(t) != c.n or len(o) != c.n or not tied or any(w < 0 for *_e, w in ties):
        return False
    todo = [min(tied)]
    while todo:
        x = todo.pop()
        if x not in seen:
            seen.add(x)
            todo += [b if a == x else a for a, b, _w in ties if x in (a, b)]
    size = c.n + 2 * max(sum(w for u, v, w in ties if x in (u, v)) for x in tied)
    return seen != tied and all(o[v] != o[v] and abs(t[v]) <= c.n ** 2 * 2.0 ** -53 * size if v in tied else t[v] == o[v] == 0
                                for v in range(c.n))


@cause
def capacities_rounded(c) -> bool:
    """Sums of the capacities can round: they are not whole numbers of one power of 2 whose sum stays below 2^53 of
    it, in which every sum and difference that a flow takes is exact."""
    exact = [Fraction(w) for *_e, w in c.ties]
    whole = max((x.denominator for x in exact), default=1)
    return any(x != Fraction(repr(w)) for x, (*_e, w) in zip(exact, c.ties)) or 2 * sum(exact) * whole >= 2 ** 53


def _far(c, exact) -> list:
    """The eccentricity of every node over the nodes it reaches, lengths added along the path from the node, as
    fractions or in doubles."""
    near = [[] for _ in range(c.n)]
    for u, v, w in c.ties:
        w = Fraction(repr(w)) if exact else float(w)
        near[u].append((v, w))
        if not c.directed:
            near[v].append((u, w))
    out = []
    for s in range(c.n):
        done, heap = {}, [(Fraction(0) if exact else 0.0, s)]
        while heap:
            d, x = heapq.heappop(heap)
            if x not in done:
                done[x] = d
                for y, w in near[x]:
                    if y not in done:
                        heapq.heappush(heap, (d + w, y))
        out.append(max(done.values()))
    return out


def _extreme_within_epsilon(c, least) -> bool:
    """The nodes of least or largest eccentricity (over the nodes reached), in rising order. graph-tool's center and
    periphery look for them among eccentricities it knows only to a relative 1e-8 (the documented epsilon of its
    eccentricity, F372): each node it lists has an eccentricity within twice that of the extreme one, and the list is
    not the right one, which the other side gives: the nodes of the exact extreme, or those of the extreme in doubles."""
    lists = []
    for rows in (c.t, c.o):
        x = c.flat(rows)
        if not x or any(v != int(v) or not 0 <= v < c.n for v in x) or any(v >= w for v, w in zip(x, x[1:])):
            return False
        lists.append([int(v) for v in x])
    far, right = _far(c, True), []
    pick = min if least else max
    end = pick(far)
    right = [[v for v, x in enumerate(far) if abs(x - end) <= end * Fraction(1, 10 ** 12)]]
    doubles = _far(c, False)
    right.append([v for v, x in enumerate(doubles) if x == pick(doubles)])
    return lists[1] in right and lists[0] not in right and all(abs(far[v] - end) <= end * Fraction(2, 10 ** 8) for v in lists[0])


@cause
def least_within_epsilon(c) -> bool:
    """_extreme_within_epsilon, the center."""
    return _extreme_within_epsilon(c, True)


@cause
def largest_within_epsilon(c) -> bool:
    """_extreme_within_epsilon, the periphery."""
    return _extreme_within_epsilon(c, False)


@cause
def largest_within_stated(c) -> bool:
    """The nodes of largest eccentricity over the nodes reached, two of them equal that differ by at most 1e-12 of the larger, as
    graph-tool's documentation says of its periphery. The tool lists those nodes, all of them and no other, but for the ones that the rounding of a
    sum, 2 n u, can take over that line; the other side lists the exact largest, or beside it what python-igraph's allowance adds
    (_extreme_within_rounding). A list that is the exact one as well is not of this cause."""
    lists = []
    for rows in (c.t, c.o):
        x = c.flat(rows)
        if not x or any(v != int(v) or not 0 <= v < c.n for v in x) or any(v >= w for v, w in zip(x, x[1:])):
            return False
        lists.append({int(v) for v in x})
    tool, other = lists
    far = _far(c, True)
    end, u = max(far), Fraction(1, 2 ** 53)
    if not end or min(w for *_e, w in c.ties) < 0:
        return False
    off = [(end - x) / end for x in far]
    line, room = Fraction(1, 10 ** 12), 2 * c.n * u
    exact = {v for v, x in enumerate(off) if not x}
    return (exact < tool and all(x <= line + room for v, x in enumerate(off) if v in tool)
            and all(v in tool for v, x in enumerate(off) if x <= line - room)
            and exact <= other and all(off[v] <= 2 * room for v in other))


def _farthest_in_doubles(c, empty) -> bool:
    lists = []
    for rows in (c.t, c.o):
        x = c.flat(rows)
        if any(v != int(v) or not 0 <= v < c.n for v in x) or any(v >= w for v, w in zip(x, x[1:])):
            return False
        lists.append([int(v) for v in x])
    far, doubles = _far(c, True), _far(c, False)
    right = [v for v, x in enumerate(far) if x == max(far)]
    apart = empty and any(len(r) < c.n for r in c.reach(c.ties, c.directed))
    return lists[0] == [v for v, x in enumerate(doubles) if x == max(doubles)] != right and lists[1] == ([] if apart else right)


@both
def farthest_in_doubles(c) -> bool:
    """The nodes of largest eccentricity over the nodes reached. Lengths added in doubles along a path from its one end and
    from its other can differ in the last place, so two nodes that tie exactly (the two ends of the longest shortest path of
    an undirected network do) are parted: the tool lists the nodes whose sum in doubles is the largest, the other side
    those of the exact largest."""
    return bool(c.n) and _farthest_in_doubles(c, False)


@both
def farthest_in_doubles_beside_none(c) -> bool:
    """farthest_in_doubles for the entry that has no node where some node does not reach every other: the other side is
    empty there, and the exact list elsewhere."""
    return bool(c.n) and _farthest_in_doubles(c, True)


def _extreme_within_rounding(c, least) -> bool:
    """The nodes of least or largest eccentricity from igraph's distances, in double precision, two of them one
    where the rounding of their sums can part them: 2 n u of the larger, as the manifest says of python-igraph's side. The other side gives the nodes of the exact extreme, in fractions. The tool gives those and at least one
    more, and each is within what the two roundings and the allowance come to, (n - 1) u + (n - 1) u + 2 n u < 4 n u of
    the larger; a node nearer than the allowance less the roundings, 2 u, is not left out."""
    lists = []
    for rows in (c.t, c.o):
        x = c.flat(rows)
        if not x or any(v != int(v) or not 0 <= v < c.n for v in x) or any(v >= w for v, w in zip(x, x[1:])):
            return False
        lists.append([int(v) for v in x])
    far, u = _far(c, True), Fraction(1, 2 ** 53)
    end = (min if least else max)(far)
    off = [abs(x - end) / max(x, end) / u if x != end else Fraction(0) for x in far]
    tool, other = lists
    return (other == [v for v, x in enumerate(far) if x == end] and set(other) < set(tool)
            and all(off[v] <= 4 * c.n for v in tool) and all(v in tool for v, x in enumerate(off) if x <= 2))


@cause
def least_within_rounding(c) -> bool:
    """_extreme_within_rounding, the center."""
    return _extreme_within_rounding(c, True)


@cause
def largest_within_rounding(c) -> bool:
    """_extreme_within_rounding, the periphery."""
    return _extreme_within_rounding(c, False)


def infinite_length_tally(edges):
    """How far a betweenness that takes a tie of strength 0 for an infinitely long edge may lie from the right one: the
    largest value _infinite_lengths reaches over twelve orders of settling the nodes at infinite distance (four
    above 400 nodes). That order, which the graph does not fix, decides the value, and no number of the graph bounds
    it: on 1,344 random networks python-igraph's largest value was up to 27 times the number of pairs, and at most
    1.6 times that largest value; twice it is allowed."""
    def bound(n: int, directed: bool, ties) -> float:
        if not any(w == 0 for _u, _v, w in ties):
            return 0.0
        c = Case(n, list(ties), directed, [], [])
        return 2 * max((x for k in range(12 if n <= 400 else 4) for x in _infinite_lengths(c, edges, 1e-10, True, k)),
                       default=0.0)
    return bound


def _lengths_tied(c, edges, strength) -> bool:
    """igraph's betweenness (F100): two path lengths within 1e-10 of their sum and 2 count as equal (measured on
    two routes of lengths from 1e-6 to 1e6), so routes shorter than about 1e-3 tie within 2e-10. Past a distance D an edge shorter than about 2e-10 D leads to a node "as far away" as the one it starts from, and a search counts
    routes that go over it and back. The tool's values are those of a search with that rule, in one of four orders of
    settling nodes at equal distance, and the other side's those of the lengths themselves, in exact arithmetic or
    in doubles that are equal only when their digits are."""
    if not c.edges or min(w for *_e, w in c.edges) <= 0:
        return False
    plain = (lambda w: 1 / w) if strength else (lambda w: w)
    exact = (plain, lambda w: plain(Fraction(w)), lambda w: plain(Fraction(repr(w))))
    return any(_is(c, _infinite_lengths(c, edges, 1e-10, False, k, plain), c.t) for k in range(4)) and any(
        _is(c, _infinite_lengths(c, edges, 0, False, 0, length), c.o) for length in exact)


@both
def lengths_tied(c) -> bool:
    """_lengths_tied: nodes, weights as lengths."""
    return _lengths_tied(c, False, False)


@both
def lengths_tied_strength(c) -> bool:
    """_lengths_tied: nodes, lengths 1 / w."""
    return _lengths_tied(c, False, True)


@both
def lengths_tied_edges(c) -> bool:
    """_lengths_tied: edges, weights as lengths."""
    return _lengths_tied(c, True, False)


@both
def lengths_tied_edges_strength(c) -> bool:
    """_lengths_tied: edges, lengths 1 / w."""
    return _lengths_tied(c, True, True)


@both
def lengths_tied_subset(c) -> bool:
    """_lengths_tied over the shortest routes from the even nodes to those divisible by 3, on the network with the lightest
    of parallel edges and no loop: the other side has the plain sum, the tool half of its own on an undirected network, and
    not half the plain one."""
    least: dict = {}
    for u, v, w in c.edges:
        at = (u, v) if c.directed else (min(u, v), max(u, v))
        if u != v:
            least[at] = min(w, least.get(at, math.inf))
    if not least or min(least.values()) <= 0:
        return False
    one, same = Case(c.n, [(u, v, w) for (u, v), w in least.items()], c.directed, [], []), lambda w: w      # noqa: E731
    whole = 1.0 if c.directed else 2.0
    if _is(c, [x / whole for x in c.flat(c.o)]):
        return False                # no tie counts: the tool halves, as declared
    return any(_is(c, _infinite_lengths(one, False, 1e-10, False, k, same, 2, 3), c.t) for k in range(4)) and any(
        _is(c, [whole * x for x in _infinite_lengths(one, False, 0, False, 0, length, 2, 3)], c.o)
        for length in (same, Fraction, lambda w: Fraction(repr(w))))


def _lengths_tied_sampled(c, reading: bool) -> bool:
    """_lengths_tied over the shortest routes from 7 nodes drawn with the seed 3 (fewer in a smaller network) to all, n / 7 times
    their share of the (n - 1)(n - 2) pairs, on the network with the lightest of parallel edges and no loop. The other
    side has that sum or, `reading`, NetworkX's reading of it: (n - 1) / 6 times at a node that is drawn and (n - 1) / 7 at another,
    where not every node is drawn."""
    import random
    least: dict = {}
    for u, v, w in c.edges:
        at = (u, v) if c.directed else (min(u, v), max(u, v))
        if u != v:
            least[at] = min(w, least.get(at, math.inf))
    if c.n < 3 or not least or min(least.values()) <= 0:
        return False
    k = min(7, c.n)
    drawn = tuple(random.Random(3).sample(range(c.n), k))
    one, pairs = Case(c.n, [(u, v, w) for (u, v), w in least.items()], c.directed, [], []), (c.n - 1) * (c.n - 2)
    whole = (1 if c.directed else 2) / pairs
    even = [whole * c.n / k] * c.n
    scale = even if k == c.n or not reading else [whole * (c.n - 1) / (k - 1 if v in drawn else k) for v in range(c.n)]

    def sums(near, order, length):
        return _infinite_lengths(one, False, near, False, order, length, drawn)
    same = lambda w: w      # noqa: E731
    return any(_is(c, [x * y for x, y in zip(sums(1e-10, order, same), even)], c.t) for order in range(4)) and any(
        _is(c, [float(x * y) for x, y in zip(sums(0, 0, length), scale)], c.o)
        for length in (same, Fraction, lambda w: Fraction(repr(w))))


@both
def lengths_tied_sampled(c) -> bool:
    """_lengths_tied_sampled, the other side with the sum."""
    return _lengths_tied_sampled(c, False)


@both
def lengths_tied_sampled_as_networkx(c) -> bool:
    """_lengths_tied_sampled, the other side with NetworkX's reading of the sum."""
    return _lengths_tied_sampled(c, True)


def _strength_betweenness(c, edges) -> bool:
    if not zero_tie_joins(c):
        return False
    absent = [_infinite_lengths(c, edges, near, False) for near in (1e-10, 0.0)]
    infinite = [_infinite_lengths(c, edges, 1e-10, True, order) for order in range(4)]
    steady = [max(x) - min(x) <= 1e-9 * max(1.0, x[0]) for x in zip(*infinite)]
    tied = {x for u, v, w in c.ties if w for x in (u, v)}

    def reading(rows):
        if any(_is(c, want, rows) for want in absent):
            return "absent"
        v = c.flat(rows)
        if not edges and len(v) == c.n and _is(c, absent[0], [(a if i not in tied and x != x else x,)
                                                              for i, (x, a) in enumerate(zip(v, absent[0]))]):
            return "absent"
        like = len(v) == len(steady) and all(
            abs(x - y) <= 1e-9 * max(1.0, y) < math.inf if same else 0 <= x < math.inf for x, y, same in zip(v, infinite[0], steady))
        return "infinite" if like else None
    a, b = reading(c.t), reading(c.o)
    return None not in (a, b) and "absent" in (a, b)


@cause
def infinite_lengths(c) -> bool:
    """Betweenness under the lengths 1 / w with ties of weight 0 that alone join nodes: one side has the value
    without them (or no number at a node that has no others), the other this or that of _infinite_lengths. Where
    the order in which a queue gives out nodes at infinite distance changes that value (four orders are tried), any
    number from 0 up will do."""
    return _strength_betweenness(c, False)


@cause
def infinite_lengths_edges(c) -> bool:
    """As infinite_lengths, of the edges."""
    return _strength_betweenness(c, True)


@per_graph
def _information(c, nodes, isolates=True):
    """Stephenson and Zelen's information of the nodes with a tie of weight other than 0 (a digraph's arcs as ties of
    strength 1), the others 0: 1 / (c_ii + (T - 2 R) / nodes), c = (L + J)^-1, T its trace, R its row sum."""
    import numpy as np
    g = _matrix(Case(c.n, c.ties, False, [], []), True)
    if c.directed:
        g = (g != 0).astype(float)
    keep = np.flatnonzero(g.any(1))
    out = np.zeros(c.n)
    if len(keep):
        g = g[np.ix_(keep, keep)]
        m = np.linalg.pinv(np.diag(g.sum(1)) - g + 1.0)
        out[keep] = 1 / (np.diag(m) + (np.trace(m) - 2 * m.sum(1)) / nodes)
    return [float(x) for x in out]


@cause
def information_of_part(c) -> bool:
    """Ties of weight 0 alone join nodes. If the nodes with other ties hang together, sna's value divides by the
    number of all nodes, the definition's by theirs; if not, the matrix is singular: the definition has no value,
    and sna and NetworkX (which has none but this) give its rounding, less than 1e-9."""
    if not zero_tie_joins(c):
        return False
    tied = [e for e in c.ties if e[2] != 0]
    held = {x for u, v, _w in tied for x in (u, v)}
    whole = not held or len(c.reach(tied, False)[min(held)]) == len(held)
    nothing = lambda rows: all(abs(x) <= 1e-9 for x in c.flat(rows))  # noqa: E731

    def right(rows):
        x = c.flat(rows)
        if not whole:
            return len(x) == c.n and (all(y != y for y in x) or nothing(rows))
        return _is_near(x, _information(c, c.n)) or not c.directed and _is_near(x, _information(c, len(held)))
    if c.directed:                      # the definition adds the two directions
        if whole:
            total = Case(c.n, c.ties, False, [], [])
            # NetworkX's matrix, with a node of no conductance, is singular as in the undirected case
            alone = len(held) < c.n == len(c.t) and nothing(c.t)
            return (alone or _is_near(c.flat(c.t), _information(c, c.n))) and _is_near(c.flat(c.o), _information(total, len(held)))
    return right(c.o) and (right(c.t) or nothing(c.t))


def _is_near(a, b) -> bool:
    return len(a) == len(b) and all(x == y or abs(x - y) <= 1e-10 * max(1.0, abs(y)) < math.inf for x, y in zip(a, b))


def _digest(groups) -> list[float]:
    """The harness's digest of a collection of node sets: their number and the sha256 of their sorted text."""
    text = "".join(" ".join(map(str, g)) + "\n" for g in sorted(tuple(sorted(g)) for g in groups))
    h = hashlib.sha256(text.encode()).digest()
    return [float(len(groups)), *(float(int.from_bytes(h[i:i + 4], "big")) for i in range(0, 32, 4))]


@per_graph
def _induced_cycles(c, bound, dropped, budget=300_000):
    """The cycles whose nodes carry no edge but the cycle's. `dropped`: pairs of nodes that count as unjoined.
    None past `budget` steps."""
    loops, joined, count = Counter(u for u, v, _w in c.edges if u == v), set(), Counter()
    for u, v, _w in c.ties:
        if (min(u, v), max(u, v)) not in dropped:
            count[min(u, v), max(u, v)] += 1
            joined |= {(u, v)} if c.directed else {(u, v), (v, u)}
    succ = c.nbrs(sorted(joined))
    out, steps = [(v,) for v, k in loops.items() if k == 1], 0
    if not c.directed:
        both = Counter((min(u, v), max(u, v)) for u, v, _w in c.ties)
        out += [p for p, k in both.items() if k == 2 and not loops[p[0]] and not loops[p[1]]]
    for s in range(c.n):
        stack = [] if loops[s] else [(s, (s,))]
        while stack:
            v, path = stack.pop()
            steps += 1
            if steps > budget:
                return None
            if len(path) == bound:
                continue
            for w in succ[v]:
                if w <= s or w in path or loops[w]:
                    continue
                more = sum(count[min(w, u), max(w, u)] for u in path)
                if more == 1:
                    stack.append((w, (*path, w)))
                elif more == 2 and s in succ[w] and (c.directed or len(path) > 1 and path[1] < w):
                    out.append((*path, w))
    return out


@per_graph
def _chords_unseen(c, bound):
    """(the chordless cycles, those cycles whose only chord is a pair of parallel edges that NetworkX's search can miss,
    the ones of them it misses when it takes up the nodes in ascending order); None past the budget of _induced_cycles.
    chordless_cycles starts at a node v with every pair of its neighbours u, w on a cycle u - v - w. It asks there
    whether u and w are joined, but of the graph from which it has removed the parallel edges; every later chord
    it asks of the whole graph. So it misses a chord only where it joins the two neighbours of the node the search
    starts from (in a digraph the arcs from w to u: those from u to w it does ask for)."""
    pairs = {(min(p), max(p)) for p in _parallel(c)}
    right, loose = _induced_cycles(c, bound, frozenset()), _induced_cycles(c, bound, frozenset(pairs))
    if right is None or loose is None:
        return None
    arcs, may, does = {(u, v) for u, v, _w in c.ties}, [], []
    for r in loose:
        k, at = len(r), {v: i for i, v in enumerate(r)}
        chords = [p for p in pairs if p[0] in at and p[1] in at]
        if k < 4 or len(chords) != 1:
            continue
        starts = [v for i, v in enumerate(r) if {r[i - 1], r[(i + 1) % k]} == set(chords[0])
                  and not (c.directed and (r[i - 1], r[(i + 1) % k]) in arcs)]
        if starts:
            may.append(r)
            does += [r] if min(r) in starts else []
    return right, may, does


def _chordless_of_networkx(c, bound, digest) -> bool:
    """The other side has the chordless cycles, the tool these and cycles with a chord it missed (_chords_unseen): those
    of an ascending search; with a node above 7, which a Python set may hand out before a smaller one, some of those it can
    miss. Not decided, and so no excuse, where the cycles are too many to list."""
    if not _parallel(c):
        return False
    got = _chords_unseen(c, bound)
    if got is None:
        return False
    right, may, does = got
    if not digest:
        def sets(rows):
            return Counter(tuple(sorted(map(int, r))) for r in rows)
        t, o = sets(c.t), sets(c.o)
        more = t - o
        return o == sets(right) and bool(more) and not o - t and (more == sets(does) or c.n > 8 and not more - sets(may))
    t = c.flat(c.t)                 # hashes are equal or not, never near
    if c.flat(c.o) != _digest(right) or not t:
        return False
    if does and t == _digest(right + does):
        return True
    k = t[0] - len(right)
    if c.n <= 8 or k != k // 1 or not 1 <= k <= len(may) or math.comb(len(may), int(k)) > 5000:
        return False
    return any(t == _digest(right + list(x)) for x in itertools.combinations(may, int(k)))


@cause
def chord_beside_start(c) -> bool:
    """The tool lists every chordless cycle, and more: cycles whose one chord is a pair of parallel edges between the two
    neighbours of the node its search starts from (F352)."""
    return _chordless_of_networkx(c, None, False)


@cause
def chord_beside_start_five(c) -> bool:
    """As chord_beside_start, cycles of five nodes or fewer."""
    return _chordless_of_networkx(c, 5, False)


@cause
def chord_beside_start_digest(c) -> bool:
    """As chord_beside_start, of the digests: the tool's is the digest of the chordless cycles and those it adds."""
    return _chordless_of_networkx(c, None, True)


@cause
def chord_beside_start_digest_five(c) -> bool:
    """As chord_beside_start_digest, cycles of five nodes or fewer."""
    return _chordless_of_networkx(c, 5, True)


def _arborescence(n, arcs):
    """The least weight of a spanning arborescence with any root (Chu and Liu, Edmonds), None if there is none.
    Arcs (u, v, w), w exact; the root is a further node, joined to all at a price above all others."""
    price = 1 + sum(abs(w) for *_e, w in arcs)
    arcs = [(u, v, w) for u, v, w in arcs if u != v] + [(n, v, price) for v in range(n)]
    total, root, size = Fraction(0), n, n + 1
    while True:
        best: dict = {}
        for u, v, w in arcs:
            if v != root and u != v and (v not in best or w < best[v][1]):
                best[v] = (u, w)
        total += sum(w for _u, w in best.values())
        name, group, k = [-1] * size, [-1] * size, 0
        for s in range(size):
            v = s
            while v != root and name[v] == -1 and group[v] == -1:
                name[v], v = s, best[v][0]
            if v != root and group[v] == -1 and name[v] == s:
                while group[v] == -1:
                    group[v], v = k, best[v][0]
                k += 1
        if not k:
            break
        for v in range(size):
            if group[v] == -1:
                group[v] = k
                k += 1
        arcs = [(group[u], group[v], w - (best[v][1] if v != root else 0)) for u, v, w in arcs if group[u] != group[v]]
        root, size = group[root], k
    return total - price if total < 2 * price else None


def _shifted_arborescence(c, heaviest: bool):
    """(least, most, room for the rounding of the sum over the arcs chosen) of the weight that NetworkX's minimum_ or maximum_spanning_arborescence can return (F270): each weight w is
    replaced by 2 max - min + 1 - w, or w - 2 min + max + 1, in double precision, the arborescence that is best under
    those is taken, and its arcs get their weights back by the opposite steps, rounded again. Where several are
    equally good under the shifted weights, the least and the most of theirs. None where there is no arborescence."""
    ws = [w for *_e, w in c.edges]
    if not ws or not all(map(math.isfinite, ws)):
        return None
    low, top = min(ws), max(ws)
    if heaviest:
        moved = [(u, v, w - low + 1 - (low - top)) for u, v, w in c.ties]
        back = [m + low - 1 + (low - top) for *_e, m in moved]
    else:
        moved = [(u, v, top + 1 + (top - low) - w) for u, v, w in c.ties]
        back = [top + 1 + (top - low) - m for *_e, m in moved]
    if not moved:
        return None if c.n != 1 else (0.0, 0.0, 0.0)
    # every sum of shifted weights is a multiple of `grid`; the weights given back are told apart below it
    grid = Fraction(1, max(Fraction(m).denominator for *_e, m in moved))
    small, ends = grid / (4 * (1 + sum(abs(Fraction(r)) for r in back))), []
    for sign, part in ((1, Fraction), (-1, Fraction), (-1, lambda r: abs(Fraction(r)))):
        x = _arborescence(c.n, [(u, v, sign * small * part(r) - Fraction(m)) for (u, v, m), r in zip(moved, back)])
        if x is None:
            return None
        ends.append(float((x - round(x / grid) * grid) / (sign * small)))
    # the tool adds the weights of the arcs it chose in double precision: n u of the sum of their sizes, at most the last end
    return ends[0], ends[1], c.n * 2.0 ** -53 * ends[2]


def _of_shifted(c, heaviest: bool) -> bool:
    got = _shifted_arborescence(c, heaviest)
    if got is None or len(c.t) != 1 or not math.isfinite(c.t[0][0]):
        return False
    return got[0] - got[2] <= c.t[0][0] <= got[1] + got[2]


@cause
def lightest_of_shifted_weights(c) -> bool:
    """NetworkX's minimum_spanning_arborescence, its shift worked out (_shifted_arborescence), against the lightest."""
    return _of_shifted(c, False) and other_is_lightest(c)


@cause
def heaviest_of_shifted_weights(c) -> bool:
    """NetworkX's maximum_spanning_arborescence, its shift worked out (_shifted_arborescence), against the heaviest."""
    return _of_shifted(c, True) and other_is_heaviest(c)


@cause
def other_is_lightest(c) -> bool:
    """The other side's value is the weight of the lightest spanning arborescence."""
    x = _arborescence(c.n, [(u, v, Fraction(w)) for u, v, w in c.ties]) if c.n else None
    return x is not None and _is(c, [float(x)], c.o)


@cause
def other_is_heaviest(c) -> bool:
    """The other side's value is the weight of the heaviest spanning arborescence."""
    x = _arborescence(c.n, [(u, v, -Fraction(w)) for u, v, w in c.ties]) if c.n else None
    return x is not None and _is(c, [float(-x)], c.o)


@lru_cache(maxsize=32)
def _logit_tails(n, directed, ties, by_y):
    """For a logistic regression of the ties on an intercept and the two covariates of the lr_qap entries, the
    observed z of each coefficient and its z under every relabeling of the nodes (None: no finite estimate), of the
    network, or of the covariate's residual on the others; None if there is no estimate of the network itself."""
    import numpy as np
    cells = [(r, k) for k in range(n) for r in range(n) if (r != k if directed else r > k)]
    y7 = [(7 * v) % 11 for v in range(n)]
    x = np.array([[1.0, (r + 2 * k) % 5 if directed else (r + k) % 4, abs(y7[r] - y7[k])] for r, k in cells])
    a = np.zeros((n, n))
    for u, v in ties:
        a[u, v] = 1
        if not directed:
            a[v, u] = 1

    def relabelled(m, p):
        return np.array([m[p[r], p[k]] for r, k in cells])

    def z(x, y):
        b = np.zeros(x.shape[1])
        for _ in range(100):
            p = 1 / (1 + np.exp(-x @ b))
            h = x.T @ (x * (p * (1 - p))[:, None])
            try:
                step = np.linalg.solve(h, x.T @ (y - p))
            except np.linalg.LinAlgError:
                return None
            b = b + step
            if np.abs(b).max() > 50:
                return None
            if (np.abs(step) <= 1e-12 * (1 + np.abs(b))).all():
                return b / np.sqrt(np.diag(np.linalg.inv(h)))
        return None
    y = relabelled(a, range(n))
    seen = z(x, y)
    if seen is None:
        return None
    draws, orders = [], list(itertools.permutations(range(n))) if n <= 5 else []
    if by_y and n > 5:          # the nodes with ties go to every choice of places equally often, and the others add nothing
        moved = sorted({v for e in ties for v in e if e[0] != e[1]})
        at = {cell: i for i, cell in enumerate(cells)}
        fits = []
        for places in itertools.permutations(range(n), len(moved)):
            to, there = dict(zip(moved, places)), np.zeros(len(cells))
            for u, v in ties:
                for e in () if u == v else ((u, v),) if directed else ((u, v), (v, u)):
                    if (to[e[0]], to[e[1]]) in at:
                        there[at[to[e[0]], to[e[1]]]] = 1
            fits.append((z(x, there), _where_the_steps_stop(x, there)))
        draws = [[(f if f is None else f[i], end[i]) for f, end in fits] for i in range(3)]
    elif by_y:
        fits = [z(x, relabelled(a, p)) for p in orders]
        draws = [[f if f is None else f[i] for f in fits] for i in range(3)]
    else:
        for i in range(3):
            others, m = np.delete(x, i, 1), np.zeros((n, n))
            left = x[:, i] - others @ np.linalg.lstsq(others, x[:, i], rcond=None)[0]
            for (r, k), v in zip(cells, left):
                m[r, k] = v
                if not directed:
                    m[k, r] = v
            fits = [z(np.column_stack([others, relabelled(m, p)]), y) for p in orders]
            draws.append([f if f is None else f[-1] for f in fits])
    return seen, draws


def _where_the_steps_stop(x, y):
    """The z of each coefficient where Fisher's scoring, begun at the fitted values (y + 1/2) / 2, stops by the rule that R documents
    for glm.control: the deviance D moved by less than 1e-8 (|D| + 0.1), or 25 steps. Where the ties are separated in part, some
    coefficients run off and the z of the others is a number like any."""
    import numpy as np
    mu = (y + 0.5) / 2
    eta, old = np.log(mu / (1 - mu)), math.inf
    for _ in range(25):
        w = mu * (1 - mu)
        h = x.T @ (x * w[:, None])
        try:
            b = np.linalg.solve(h, x.T @ (w * eta + y - mu))
            spread = np.sqrt(np.diag(np.linalg.inv(h)))
        except np.linalg.LinAlgError:
            return [0.0] * x.shape[1]
        eta = x @ b
        mu = np.clip(1 / (1 + np.exp(-np.clip(eta, -500, 500))), 2.0 ** -52, 1 - 2.0 ** -52)
        new = -2 * float(np.where(y == 1, np.log(mu), np.log1p(-mu)).sum())
        if abs(new - old) < 1e-8 * (abs(new) + 0.1) < math.inf:
            break
        old = new
    return [float(v) for v in b / spread]


def _relabeling_tails(c, by_y) -> bool:
    import numpy as np
    moved = len({v for u, w, _w in c.ties for v in (u, w) if u != w})
    if c.n < 2 or c.n > 5 and not (by_y and c.n <= 30 and 0 < moved and math.perm(c.n, moved) <= 1000):
        return False
    if any(len(s) != 3 or any(len(r) != 3 for r in s) for s in (c.t, c.o)):
        return False
    got = _logit_tails(c.n, c.directed, tuple(sorted({(u, v) for u, v, _w in c.ties})), by_y)
    if got is None:
        return False
    for i, (z, draws) in enumerate(zip(*got)):
        for side, split in ((c.o, False), (c.t, True)):
            if c.n > 5:         # each relabeling with its estimate, or none, and with what the steps end at
                d = np.array([end for _x, end in draws] if split else [x for x, _end in draws if x is not None])
            else:
                d = np.array([x if x is not None else 0.0 for x in draws if x is not None or split])
            near = 0.08 if split or c.n <= 5 or not len(d) else 0.08 * math.sqrt(len(draws) / len(d))
            for r, (stat, at) in enumerate(((-d, -z), (d, z), (np.abs(d), abs(z)))):
                most = (stat >= at - 1e-9 * max(1.0, abs(at))).mean() if len(d) else math.nan
                least = (stat > at + 1e-9 * max(1.0, abs(at))).mean() if split and len(d) else most
                if not least - near <= side[r][i] <= most + near:
                    return False
    return True


@cause
def relabeling_tails(c) -> bool:
    """Double semi-partialling, at most five nodes: each p-value is, within five standard deviations of 1000 draws
    (0.08), the exact share of the n! relabelings: the other side's counts ties with the observed statistic and leaves
    out relabelings without an estimate; the tool's has those at z = 0 and counts any part of the ties."""
    return _relabeling_tails(c, False)


@cause
def relabeling_tails_of_ties(c) -> bool:
    """As relabeling_tails, the network relabelled; also on more nodes, up to 30, where the few that have ties can be laid on
    the nodes in at most 1,000 ways. There a relabeling without an estimate has, on the tool's side, the z where the steps of the fit
    stop (_where_the_steps_stop), and the other side's draws are the fewer that have an estimate."""
    return _relabeling_tails(c, True)


@cause
def loops_matched_with_edges(c) -> bool:
    """Edit distance with labels: the other side's is the least cost over all maps of the nodes; the tool's is a whole
    number below it, as NetworkX lets a loop be matched with an edge that meets it in the search, but not below the
    least cost where every loop may be matched with any edge. The null graph: edit_of_nothing."""
    if c.n == 0:
        return edit_of_nothing(c)
    pair = _edit_pair(c)
    if pair is None or not has_loops(c) or not len(c.t) == len(c.o) == 1:
        return False
    t, o = c.t[0][0], c.o[0][0]
    return o == _least_edit(c.directed, *pair, False) and t == int(t) and _least_edit(c.directed, *pair, True) <= t < o


@per_graph
def _edit_pair(c):
    """(nodes, edge labels) of the entry's two networks: this one, and this one without its first edge, with an edge
    0 to n - 1 if there is none and a further node joined to node 1; an edge's label is its place mod 2, the last one
    of parallel edges counting."""
    if not 1 <= c.n <= 7:
        return None
    key = (lambda u, v: (u, v)) if c.directed else (lambda u, v: (min(u, v), max(u, v)))
    one = [key(u, v) for u, v, _w in c.edges]
    two = one[1:]
    if key(0, c.n - 1) not in two:
        two.append(key(0, c.n - 1))
    two.append(key(c.n, min(1, c.n - 1)))
    return c.n, {e: i % 2 for i, e in enumerate(one)}, {e: i % 2 for i, e in enumerate(two)}


@lru_cache(maxsize=64)
def _least(directed, n, one, two, loops_free) -> float:
    e1, e2 = dict(one), dict(two)
    m = n + 1
    key = (lambda u, v: (u, v)) if directed else (lambda u, v: (min(u, v), max(u, v)))
    at1 = [[e for e in e1 if v in e and max(e) == v] for v in range(n)]
    loops = sum(u == v for u, v in (*e1, *e2))
    slack = 2 * loops if loops_free else 0
    if loops_free and loops > 4:        # the search below is long
        return 0.0
    best = math.inf

    def freed(f):
        """The most that matching the loops with any edge saves."""
        image = {e: key(f[e[0]], f[e[1]]) for e in e1 if f[e[0]] is not None and f[e[1]] is not None}
        loops1, loops2 = ([e for e in x if e[0] == e[1]] for x in (e1, e2))
        rest = [e for e in e1 if e[0] != e[1] and image.get(e) in e2]

        def least(k, taken1, taken2):
            """The cost of the edges, the first k loops being settled."""
            if k < len(loops1):
                g = loops1[k]
                ways = [least(k + 1, taken1, taken2) + 1]
                return min(ways + [least(k + 1, taken1, taken2 | {h}) + (e1[g] != e2[h]) for h in e2 if h not in taken2])
            k -= len(loops1)
            if k < len(loops2):
                h, k = loops2[k], k + len(loops1) + 1
                if h in taken2:
                    return least(k, taken1, taken2)
                ways = [least(k, taken1, taken2 | {h}) + 1]
                return min(ways + [least(k, taken1 | {g}, taken2 | {h}) + (e1[g] != e2[h])
                                   for g in e1 if g not in taken1 and g[0] != g[1]])
            kept = [e for e in rest if e not in taken1 and image[e] not in taken2]
            return (len(e1) - len(loops1) - len(taken1) + len(e2) - len(taken2) - 2 * len(kept)
                    + sum(e1[e] != e2[image[e]] for e in kept))
        return least(0, frozenset(), frozenset())

    def walk(v, f, used, cost, matched):
        nonlocal best
        if cost - slack >= best:
            return
        if v == n:
            nodes = sum(1 if x is None else i % 2 != x % 2 for i, x in enumerate(f)) + m - len(used)
            if not loops_free:
                best = min(best, cost + m - len(used) + len(e2) - matched)
            elif cost + m - len(used) + len(e2) - matched - slack < best:
                best = min(best, nodes + freed(f))
            return
        for x in [*(x for x in range(m) if x not in used), None]:
            f.append(x)
            c2, m2 = cost + (1 if x is None else v % 2 != x % 2), matched
            for e in at1[v]:
                a, b = f[e[0]], f[e[1]]
                if a is None or b is None or key(a, b) not in e2:
                    c2 += 1
                else:
                    c2 += e2[key(a, b)] != e1[e]
                    m2 += 1
            walk(v + 1, f, used if x is None else used | {x}, c2, m2)
            f.pop()
    walk(0, [], frozenset(), 0, 0)
    return float(best)


def _least_edit(directed, n, e1, e2, loops_free) -> float:
    return _least(directed, n, tuple(e1.items()), tuple(e2.items()), loops_free)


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
    another fixed point of the same step, the majority of the reports but for at most two cells or one that the steps
    of the EM pass through on their way (sna ends after at most 30 rounds: on a network of 4 nodes the EM holds sna's structure
    from its 7th step to its 14th and is at rest after 104), and without a tie only if the majority, or the network, has none."""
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
    p, last, way = x.mean(0), None, set()
    for _ in range(10000):
        one, none = _informants(x, p)
        p, last = 1 / (1 + np.exp(np.clip(none - one, -700, 700))), p
        way.add(tuple(p > 0.5))
        if np.abs(p - last).max() < 1e-12:
            break
    t, o, most = np.array(c.t), np.array(c.o), x.mean(0) > 0.5
    if not {*t.flat, *o.flat} <= {0.0, 1.0} or t.trace() or o.trace() or not ((p > 0.5) == (o[off] == 1)).all():
        return False
    one, none = _informants(x, t[off])
    return bool(((one > none) == (t[off] == 1)).all()) and (bool(t.any() == most.any()) or not c.ties) \
        and (int((t[off] != most).sum()) <= 2 or tuple(t[off] == 1) in way)


def _joined_groups(c, rows) -> bool:
    """Whether every row (modularity, number of groups) may be that of groups that ties hold together, as each step of the Louvain and
    the Leiden methods leaves them: a number of groups no smaller than that of the components, and with k groups in c components k - c ties
    cut at least, the lightest ones: at most 1 less their share of the weight."""
    if any(len(r) != 2 or not all(map(math.isfinite, r)) or r[1] != r[1] // 1 or not 1 <= r[1] <= c.n for r in rows):
        return False
    parts = len(set(_components(c.n, [(u, v) for u, v, _w in c.edges])))
    if min(r[1] for r in rows) < parts:
        return False
    if any(w < 0 for *_e, w in c.edges) or not (total := math.fsum(w for *_e, w in c.edges)):
        return True                         # no share of a weight says anything there
    cut = [0.0, *itertools.accumulate(sorted(w for *_e, w in c.ties))]
    return all(k - parts < len(cut) and q <= 1 - cut[int(k) - parts] / total + 1e-9 for q, k in rows)


def _ranks_apart(c) -> list[float]:
    """The most that the two samples are apart at equal ranks, of each column."""
    return [max(abs(x - y) for x, y in zip(sorted(r[k] for r in c.t), sorted(r[k] for r in c.o))) for k in (0, 1)]


@cause
def seed_laws_near(c) -> bool:
    """Two libraries' samples of (modularity, number of groups): at equal ranks at most 0.082 of modularity and
    three groups apart, the farthest any two seeds were on 121 samples of random graphs and the corpus; and every
    row one that groups held together by ties can have (_joined_groups)."""
    if not c.t or len(c.t) != len(c.o) or not _joined_groups(c, c.t + c.o):
        return False
    quality, groups = _ranks_apart(c)
    return quality <= 0.0821 and groups <= 3


@cause
def seed_laws_near_of_many_groups(c) -> bool:
    """As seed_laws_near; or on a network of 1,000 nodes or more, where more groups are nearly as good apart as joined, the lowest seeds
    of one library may stop where some of them are joined. At equal ranks the two are at most six groups and 0.00002 of modularity
    apart, and so fewer than one group in a hundred; the samples meet, the ranges of the two overlapping in both columns; and what
    parts them is a few seeds: their mean modularities are within 0.000002. On 2,979 nodes leidenalg's lowest seed lies 6 of 703 groups
    and 0.000012 below NetworKit's, whose seeds all have 703, and the means 0.000001 apart."""
    if seed_laws_near(c):
        return True
    rows = c.t + c.o
    if c.n < 1000 or not c.t or len(c.t) != len(c.o) or not _joined_groups(c, rows) or min(r[1] for r in rows) < 600:
        return False
    quality, groups = _ranks_apart(c)
    return quality <= 2e-5 and groups <= 6 and abs(math.fsum(r[0] for r in c.t) - math.fsum(r[0] for r in c.o)) <= 2e-6 * len(c.t) and all(
        max(min(r[k] for r in side) for side in (c.t, c.o)) <= min(max(r[k] for r in side) for side in (c.t, c.o)) + room
        for k, room in ((0, 1e-9), (1, 0)))


def _cut_tie_lost(c, sources, sinks, smallest) -> bool:
    """Each side is the source side of a cut whose capacity, summed exactly with each capacity the decimal it is written
    as, is the least one or no further from it than a flow in double precision can tell (m sums, each rounded by u of
    the capacity of all arcs). One of the two is the source side the entry asks for, the smallest or the largest
    of a least cut, exactly."""
    t, o = c.flat(c.t), c.flat(c.o)
    if len(t) != c.n or len(o) != c.n or not {*t, *o} <= {0.0, 1.0} or any(w < 0 for *_e, w in c.ties):
        return False
    if any(x[v] != 1.0 for x in (t, o) for v in sources) or any(x[v] != 0.0 for x in (t, o) for v in sinks):
        return False
    exact = [Fraction(repr(w)) for *_e, w in c.ties]
    whole = max((x.denominator for x in map(Fraction, (w for *_e, w in c.ties))), default=1)
    if all(x == Fraction(w) for x, (*_e, w) in zip(exact, c.ties)) and sum(exact) * whole < 2 ** 53:
        return False

    def capacity(side):
        return sum((x for x, (u, v, _w) in zip(exact, c.ties)
                    if side[u] > side[v] or not c.directed and side[u] != side[v]), Fraction(0))
    least, *sides = _least_cut(c, exact, sources, sinks)
    room = least + 2 * len(exact) * Fraction(2) ** -53 * sum(exact)
    return capacity(t) <= room and capacity(o) <= room and sides[0 if smallest else 1] in (t, o)


def _least_cut(c, capacities, sources, sinks) -> tuple[Fraction, list, list]:
    """The least capacity of a cut between two sets of nodes, and the marks of the smallest and of the largest of its
    source sides: the largest flow, by shortest augmenting paths in whole numbers."""
    unit = math.lcm(*(x.denominator for x in capacities)) if capacities else 1
    left: list[dict] = [defaultdict(int) for _ in range(c.n)]
    for x, (u, v, _w) in zip(capacities, c.ties):
        left[u][v] += int(x * unit)
        left[v][u] += 0 if c.directed else int(x * unit)
    total = 0
    while True:
        prev, order, end = dict.fromkeys(sources), list(sources), None
        for u in order:
            if u in sinks:
                end = u
                break
            for v, x in left[u].items():
                if x > 0 and v not in prev:
                    prev[v] = u
                    order.append(v)
        if end is None:
            ahead, reach = list(sinks), set(sinks)
            for v in ahead:                     # the nodes that still reach a sink lie outside the largest side
                for u in range(c.n):
                    if u not in reach and left[u].get(v, 0) > 0:
                        reach.add(u)
                        ahead.append(u)
            return Fraction(total, unit), [float(v in prev) for v in range(c.n)], [float(v not in reach) for v in range(c.n)]
        path = []
        while prev[end] is not None:
            path.append((prev[end], end))
            end = prev[end]
        push = min(left[u][v] for u, v in path)
        for u, v in path:
            left[u][v] -= push
            left[v][u] += push
        total += push


@cause
def cut_tie_lost(c) -> bool:
    """_cut_tie_lost between node 0 and the last node, the largest source side."""
    return c.n >= 2 and _cut_tie_lost(c, (0,), (c.n - 1,), False)


@cause
def cut_tie_lost_smallest(c) -> bool:
    """_cut_tie_lost between node 0 and the last node, the smallest source side."""
    return c.n >= 2 and _cut_tie_lost(c, (0,), (c.n - 1,), True)


@cause
def cut_tie_lost_multi(c) -> bool:
    """_cut_tie_lost between nodes 0 and 1 and the last two."""
    return c.n >= 4 and _cut_tie_lost(c, (0, 1), (c.n - 2, c.n - 1), False)


def _plain_edges(c):
    """The edges in their order (NetworkX's runs hang on it), each of weight 1, None where the network is no plain one with an edge: loops, parallel
    edges, or arcs."""
    if c.directed or not c.edges or len(_simple(c)) != len(c.edges):
        return None
    return tuple((u, v, 1) for u, v, _w in c.edges)


def _samples(c) -> bool:
    """Whether both sides are seed samples of (quality, number of groups), one row a seed, of one size."""
    return bool(c.t) and len(c.t) == len(c.o) and all(
        len(r) == 2 and all(map(math.isfinite, r)) and r[1] == r[1] // 1 and 1 <= r[1] <= c.n for r in c.t + c.o)


def _of_one_iteration(c, t, objective=("cpm", 0.1)) -> bool:
    """Whether the rows `t` are, seed by seed, those of a single iteration of the Leiden method as NetworkX makes it for the
    objective (the CPM quality at 0.1), run here (fuzz/leiden_runs.py networkx_rows)."""
    from fuzz import leiden_runs
    return all(abs(x[0] - y[0]) <= 1e-9 and x[1] == y[1]
               for x, y in zip(t, leiden_runs.networkx_rows(c.n, _plain_edges(c), objective, len(t))))


@cause
def one_iteration_of_leiden(c) -> bool:
    """Seed samples of (CPM quality at 0.1, number of groups). The tool's row for every seed is the one of a single
    iteration of the Leiden method as NetworkX makes it (_of_one_iteration); every
    row of the other side is what some division of this graph into that many connected groups can give
    (_cpm_of_connected), and the other side's mean quality is the higher one, for it iterates until nothing changes."""
    if _plain_edges(c) is None or not _samples(c) or not sum(r[0] for r in c.o) - sum(r[0] for r in c.t) > 1e-9 * len(c.t):
        return False
    return all(_cpm_of_connected(c, *r) for r in set(c.o)) and _of_one_iteration(c, c.t)


@by_rows
def one_iteration_beside_stable(c) -> bool:
    """Seed samples of (CPM quality at 0.1, number of groups). The tool's row for every seed is the one of a single iteration of
    the Leiden method as NetworkX makes it (_of_one_iteration), and one of them at least is of a division that a further iteration
    changes. Every row of the other side is one that a division with each guarantee of a stable one has (_come_upon),
    whichever mean is the higher one: it may stop more often at the lower of two stable divisions."""
    from fuzz import leiden_runs
    e, cpm = _plain_edges(c), ("cpm", 0.1)
    if e is None or not _samples(c) or not all(_cpm_of_connected(c, *r) for r in {*c.o, *c.t}):
        return False
    return _of_one_iteration(c, c.t) and leiden_runs.networkx_unstable(c.n, e, cpm, len(c.t))[0] and _come_upon(c, e, cpm, c.o)


def _stable_rows(c, objective) -> bool:
    """Every (quality, number of groups) of either side is that of a division that has each guarantee of a stable iteration of the
    Leiden method (_come_upon). Of a method without them two rows in five are too, and one sample in five
    whole, on networks of 30 to 62 nodes (unseen), so this says little of the divisions behind the rows. Each side is asked about by itself, so whether a library's
    sample is one of stable divisions hangs on the network and that sample, and not on the library beside it."""
    e = _plain_edges(c)
    if e is None or not _samples(c):
        return False
    rows = {(round(q, 10), k) for q, k in c.t + c.o}
    if objective[0] == "cpm":
        may = all(_cpm_of_connected(c, *r) for r in rows)
    else:                                   # (4 m e - the sum of the squared degrees of the groups) / 4 m^2
        may = all(abs(x - round(x)) <= 1e-3 + 2e-10 * len(e) ** 2 for x in (4 * len(e) ** 2 * q for q, _k in rows))  # q to 10 digits
    if not may or len(rows) < 2:
        return False
    # NetworkX's divisions are known one by one, so its sample is asked about first: where it falls short nothing else is searched for
    return all(_come_upon(c, e, objective, side) for side in sorted((c.t, c.o), key=lambda side: not _of_one_iteration(c, side, objective)))


def _come_upon(c, e, objective, side) -> bool:
    """Whether every row of one sample is that of a stable division: the search has to come upon one for each row (fuzz/leiden_runs.py
    unseen). Where the sample is NetworkX's, seed by seed (_of_one_iteration), its divisions are made here and asked themselves, and
    only the rows of those that are not stable are searched for (networkx_unstable): another division may have such a row and be stable."""
    from fuzz import leiden_runs
    if _of_one_iteration(c, side, objective):
        rows = leiden_runs.networkx_unstable(c.n, e, objective, len(side))[1]
    else:
        rows = frozenset((round(q, 10), k) for q, k in side)
    return not leiden_runs.unseen(c.n, e, objective, rows)


@by_rows
def one_iteration_short_of_stable(c) -> bool:
    """As one_iteration_of_leiden, and the other side is held by itself: each of its rows is one that a division with every guarantee
    of a stable iteration has (_come_upon). For a network on which a third library's sample happens to look like NetworkX's."""
    return one_iteration_of_leiden(c) and _come_upon(c, _plain_edges(c), ("cpm", 0.1), c.o)


@by_rows
def stable_divisions(c) -> bool:
    """Two samples of (modularity, number of groups), each row one that a stable division has (_stable_rows): as far as the rows
    tell, the two sides differ only in how often they stop at which."""
    return _stable_rows(c, ("modularity", 1.0))


@by_rows
def one_iteration_of_leiden_modularity(c) -> bool:
    """As one_iteration_of_leiden, of (modularity, number of groups), the weights not read: the tool's row for every seed is
    that of one iteration as NetworkX makes it. The other side, whose mean is the higher one, has rows that divisions with every
    guarantee of a stable iteration have (_come_upon); on more than 400 nodes, where these are too many to come upon, every one of its
    rows is above the tool's row for the same rank and within what that many connected groups can have: with c components k groups cut
    k - c edges at least, and the squares of their degrees are least where these are equal, so q <= 1 - (k - c) / m - 1 / k. The rule
    says no more of that side: a third one has to bear it out."""
    from fuzz import leiden_runs
    e = _plain_edges(c)
    if e is None or not _samples(c) or not sum(r[0] for r in c.o) - sum(r[0] for r in c.t) > 1e-9 * len(c.t):
        return False
    objective = ("modularity", 1.0)
    if not _of_one_iteration(c, c.t, objective):
        return False
    if c.n > 400 and not leiden_runs._is_path(c.n, e):
        whole = 4 * len(e) ** 2
        parts = len(set(_components(c.n, [(u, v) for u, v, _w in e])))
        return all(x[0] < y[0] for x, y in zip(sorted(c.t), sorted(c.o))) \
            and all(k == k // 1 and parts <= k <= c.n and abs(whole * q - round(whole * q)) <= 1e-3 + 1e-15 * whole
                    and q <= 1 - (k - parts) / len(e) - 1 / k + 1e-12 for q, k in c.o)
    return _come_upon(c, e, objective, c.o)


@by_rows
def stable_divisions_cpm(c) -> bool:
    """As stable_divisions, of (CPM quality at 0.1, number of groups)."""
    return _stable_rows(c, ("cpm", 0.1))


@by_rows
def one_iteration_among_stable(c) -> bool:
    """One side's row for every seed is that of a single iteration as NetworkX makes it (_of_one_iteration), and here that
    iteration returns rows of stable divisions only: every row of both samples is one that a division with each guarantee has
    (_stable_rows). As far as the rows tell, the two sides differ in no more than how often each stops at which, whichever mean is
    the higher one. The sample of one iteration is known seed by seed, the other by its rows alone: that one needs a third side."""
    return c.t != c.o and _stable_rows(c, ("cpm", 0.1)) and any(_of_one_iteration(c, s) for s in (c.t, c.o))


@by_rows
def means_of_stable_divisions_cpm(c) -> bool:
    """The mean CPM quality at 0.1 of 20 seeds, of two libraries that both iterate the Leiden method until nothing changes. Each stops
    at stable divisions, at each at a rate of its own, and here these differ in quality by more than the two means do: both means
    lie between the lowest and the highest that a search of our own finds (fuzz/leiden_runs.py stable_span), and each is one of 20
    divisions, a whole number of 1 / 400 m. Not checked: how often a library stops at which, so a
    mean that is wrong and still between the two passes. The rows of the seeds are asked about one by one in leiden_seeds_cpm."""
    from fuzz import leiden_runs
    e, v = _plain_edges(c), [*c.flat(c.t), *c.flat(c.o)]
    if e is None or not e or len(c.t) != 1 or len(c.o) != 1 or not all(map(math.isfinite, v)) or any(w != 1 for *_e, w in e):
        return False
    if any(abs(x - round(x)) > 1e-3 for x in (400 * len(e) * q for q in v)):
        return False
    span = leiden_runs.stable_span(c.n, e, ("cpm", 0.1))
    return span is not None and span[0] - 1e-9 <= min(v) < max(v) <= span[1] + 1e-9


@cause
def one_best_quality(c) -> bool:
    """Seed samples of (CPM quality at 0.1, number of groups) of two libraries in which every row of both has one and the
    same quality, but not one and the same number of groups: joining two of the groups gains nothing, so the divisions tie
    for that quality, and the samples differ only in how often each library stops at which. Every row is what some
    division of this graph into that many connected groups can give (_cpm_of_connected)."""
    rows = {*c.t, *c.o}
    if not c.t or len(c.t) != len(c.o) or any(len(r) != 2 or not all(map(math.isfinite, r)) for r in rows) \
            or not c.edges or c.directed:
        return False
    return max(r[0] for r in rows) - min(r[0] for r in rows) <= 1e-9 and len({r[1] for r in rows}) > 1 \
        and all(_cpm_of_connected(c, *r) for r in rows)


@cause
def stable_cpm_laws(c) -> bool:
    """Seed samples of (CPM quality at 0.1, number of groups) of two libraries that both iterate the Leiden method until
    nothing changes. Every row of both is what some division of this graph into that many connected groups can give; the
    mean qualities are at most 0.0081 and the mean numbers of groups at most 3.1 apart, twice the largest of leidenalg and
    python-igraph on 69 graphs (0.0041 and 1.52; the corpus and the cases of the fuzz), or, since a number of groups grows
    with the network, 0.015 a node, twice the largest on 20 random and regular graphs of 300 and 1,000 nodes (0.0075): the
    refinement of leidenalg joins a node to a neighbouring part drawn at random, that of igraph to the best one or nearly.
    Row by row, each sample sorted, the qualities are at most 0.052 and the numbers of groups at most 16 apart, or 0.037 a
    node, twice the largest there (0.026; 8; 23 on 1,266 nodes). Measured between these two and explained by leidenalg: the
    key that asks for it names no other tool."""
    if not c.t or len(c.t) != len(c.o) or any(len(r) != 2 or not all(map(math.isfinite, r)) for r in c.t + c.o) \
            or not c.edges or c.directed:
        return False
    if any(abs(a[0] - b[0]) > 0.052 or abs(a[1] - b[1]) > max(16, 0.037 * c.n) for a, b in zip(sorted(c.t), sorted(c.o))):
        return False
    return all(abs(sum(r[k] for r in c.o) - sum(r[k] for r in c.t)) <= most * len(c.t) for k, most in ((0, 0.0081), (1, max(3.1, 0.015 * c.n)))) \
        and all(_cpm_of_connected(c, *r) for r in {*c.t, *c.o})


def _cpm_of_connected(c, q, k) -> bool:
    """Whether q = (2 e - S / 10) / 2m, with e the edges inside k connected groups of the n nodes and S the sum of the
    squares of their sizes, for some whole e and S such groups can have: e at least n - k and at most one per pair inside,
    S of n's parity and between k groups of equal size and one large group with k - 1 single nodes."""
    n, m = c.n, len(c.edges)
    if k != k // 1 or not 1 <= k <= n:
        return False
    for e in range(int(n - k), m + 1):
        s = 10 * (2 * e - 2 * m * q)
        w = round(s)
        if abs(s - w) <= 1e-4 and (w - n) % 2 == 0 and n * n <= w * k and w <= (n - k + 1) ** 2 + k - 1 and 2 * e <= w - n:
            return True
    return False


@both
def move_short_of_the_loops(c) -> bool:
    """Of at most 8 nodes, one of which has two self-loops or more. The CPM quality at 1/10 of every division is counted out in
    whole numbers. The tool's value is that of a division in which some node's move to another group (or to one of its own)
    gains, but no node's does once 2 (k - 1) is taken off the gain of a node with k > 1 loops, as leidenalg's diff_move
    announces it (F459); the other side's value is the best of all divisions."""
    from runner import optima
    if c.directed or not 2 <= c.n <= 8 or len(c.t) != 1 or len(c.o) != 1 or len(c.t[0]) != 1 or len(c.o[0]) != 1:
        return False
    a, loops = [[0] * c.n for _ in range(c.n)], [0] * c.n
    for u, v, _w in c.edges:
        if u == v:
            loops[u] += 1
        else:
            a[u][v] += 1
            a[v][u] += 1
    if max(loops) < 2:
        return False
    m = len(c.edges)

    def ten(lab):                                # 10 times 2 m times the quality: 2 per tie inside, 1/10 per pair of nodes
        size = [lab.count(g) for g in range(c.n)]
        return 20 * (sum(loops) + sum(a[u][v] for u in range(c.n) for v in range(u) if lab[u] == lab[v])) - sum(x * x for x in size)

    def gains(lab):                              # (node, ten times the true gain) of every move
        now = ten(lab)
        for v in range(c.n):
            for g in range(max(lab) + 2):
                if g != lab[v]:
                    yield v, ten(lab[:v] + [g] + lab[v + 1:]) - now
    best, stuck = -math.inf, set()
    for lab in map(list, optima.partitions(c.n)):
        best = max(best, ten(lab))
        moves = list(gains(lab))
        if any(x > 0 for _v, x in moves) and all(x <= 20 * max(0, loops[v] - 1) for v, x in moves):
            stuck.add(ten(lab))
    near = lambda x, y: abs(x - y / (20 * m)) <= 1e-9
    return near(c.o[0][0], best) and any(near(c.t[0][0], x) for x in stuck)


@lru_cache(maxsize=256)
def _lost_ties(n: int, directed: bool, edges: tuple) -> bool:
    """Whether shortest paths under the lengths 1 / w tie otherwise in double precision than exactly: from
    some source the arcs (u, v) with d(u) + 1 / w = d(v), d the sums a Dijkstra search forms from the source
    on, are not the arcs that satisfy it in rational arithmetic. A tool that compares lengths with == then drops
    a path (1/3 + 1/6 against 1/2) or adds one; without it, it counts the exact paths. Edges of weight 0 are
    no ties and loops lie on no path; a negative weight has no such length (False)."""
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


@per_graph
def _strength_shares(c, edges) -> list[float]:
    """Betweenness of the nodes or the edges on lengths 1 / w in rational numbers, a tie of weight 0 absent."""
    return _infinite_lengths(c, edges, 0, False, 0, lambda w: 1 / Fraction(w))


@cause
def strength_routes_in_doubles(c) -> bool:
    """The tool's value is the betweenness of the nodes whose path lengths, sums of 1 / w in doubles from the start of the path on, are equal
    only when their digits are."""
    return _is(c, _infinite_lengths(c, False, 0, False, 0, lambda w: 1 / w))


@cause
def other_is_strength_betweenness(c) -> bool:
    """The other side is betweenness on the lengths 1 / w, whose ties are found in rational numbers."""
    return _other_is(c, _strength_shares(c, False))


@cause
def other_is_strength_edge_betweenness(c) -> bool:
    """As other_is_strength_betweenness, of the edges."""
    return _other_is(c, _strength_shares(c, True))


@cause
def subset_value_missing(c) -> bool:
    """An arc leaves an even node for a node whose value, (7 v) % 5, no even node has (the node set and the
    values of the assort_*_subset entries): the arc NetworkX drops, as it documents. From 9 nodes on the even nodes have
    all five values. The other side is the correlation over every arc that leaves an even node."""
    held = {(7 * v) % 5 for v in range(0, c.n, 2)}
    ends = [((7 * u) % 5, (7 * v) % 5) for u, v in _both_ways(c) if u % 2 == 0]
    return any(y not in held for _x, y in ends) and _is(c, [_correlation(ends)], c.o)


@cause
def period_iterate(c) -> bool:
    """The digraph's cycle lengths share a divisor, the other side's value is its Perron vector (unit length,
    nonnegative), and the tool's is the iterate x <- A x from the uniform vector that an iteration of 100,000
    steps stops at, which alternates."""
    import numpy as np
    if not c.directed or len(c.t) != c.n or len(c.o) != c.n or any(len(r) != 1 for r in c.t + c.o):
        return False
    a = np.zeros((c.n, c.n))
    for u, v, _w in c.ties:
        a[u, v] = 1.0
    t, o = (np.array([r[0] for r in s]) for s in (c.t, c.o))
    if not (np.isfinite(t).all() and np.isfinite(o).all()) or o.min() < -1e-9 or abs(np.linalg.norm(o) - 1) > 1e-9:
        return False
    if np.abs(a @ o - (o @ a @ o) * o).max() > 1e-9 * max(1.0, a.sum(axis=1).max()):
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
    x = a @ x
    return bool(np.abs(x / np.linalg.norm(x) - t).max() <= 1e-9)


# ------------------------------------------------------------ Boost, JGraphT, Gephi, python-igraph

def _one_loop(c, costs, slack=0.0) -> bool:
    """Whether all the cost but `slack` lies on one loop: only then can a cycle's ratio reach the bound, the
    sum of |cost| over the least time, at which Boost says that there is no cycle (F201)."""
    loops = (abs(x) for x, (u, v, _w) in zip(costs, c.edges) if u == v)
    return sum(map(abs, costs)) - max(loops, default=0) <= slack


@cause
def one_loop_all_cost(c) -> bool:
    """One loop holds all the cost under the costs ((7 e + 3) % 11) - 3 of the cr_* entries (e the arc's
    position), or every cost is 0."""
    return _one_loop(c, [((7 * i + 3) % 11) - 3 for i in range(len(c.edges))])


@cause
def one_loop_all_weight(c) -> bool:
    """As one_loop_all_cost with the weights as costs, up to the 1e-8 by which Boost lowers its bound."""
    return _one_loop(c, [w for *_e, w in c.edges], 1e-8)


def _bound_returned(c, sign) -> bool:
    down, total, out = c.reach(c.ties), 0.0, [[] for _ in range(c.n)]
    for u, _v, w in c.edges:
        out[u].append(abs(w))
    for x in itertools.chain(*out):
        total += x
    return c.directed and total - 1e-8 == total and not any(u in down[v] for u, v, _w in c.edges) \
        and c.flat(c.t) == [sign * total] and len(c.o) == 1 and c.o[0][0] != c.o[0][0]


@cause
def bound_for_no_least_mean(c) -> bool:
    """No cycle, and the tool gives the bound it starts from, the sum of |cost| added in its order, where the 1e-8 by
    which it lowers that bound before it compares is lost in the rounding."""
    return _bound_returned(c, 1)


@cause
def bound_for_no_largest_mean(c) -> bool:
    """As bound_for_no_least_mean for the largest mean: the bound with its sign turned."""
    return _bound_returned(c, -1)


def _is_ratio(value: float, due: float) -> bool:
    """Whether the definition's cycle ratio is the one due: it is worked out in whole numbers (the tolerance of cycle_ratio.yaml)."""
    return value == due or abs(value - due) <= 1e-12 * abs(due) + 1e-14 < math.inf


def _other_is_ratio_of_loop(c, costs, times, least) -> bool:
    """Whether the other side is the least (or largest) ratio where one loop holds all the cost: the loop's own, or
    0 where the other arcs close a cycle; no value without a cycle."""
    at = max((i for i, (u, v, _w) in enumerate(c.edges) if u == v), key=lambda i: abs(costs[i]), default=None)
    rest = [e for i, e in enumerate(c.edges) if i != at]
    down = c.reach(rest, True)
    found = [costs[at] / times[at]] if at is not None else []
    if any(u in down[v] for u, v, _w in rest):
        found.append(0.0)
    o = c.flat(c.o)
    if len(o) != 1 or not found:
        return False
    return _is_ratio(o[0], (min if least else max)(found))


def _pattern(c) -> list[float]:
    return [((7 * i + 3) % 11) - 3 for i in range(len(c.edges))]


def _least_mean(n, arcs) -> Fraction | None:
    """The least mean cost of a cycle, exactly (Karp 1978): D_k(v), the least cost of a walk of k arcs that ends at v,
    in whole multiples of the smallest unit of the costs."""
    unit = max((Fraction(x).denominator for *_e, x in arcs), default=1)
    into = defaultdict(dict)
    for u, v, x in arcs:
        x = int(Fraction(x) * unit)
        into[v][u] = min(x, into[v].get(u, x))
    d = [[0] * n]
    for _k in range(n):
        last = d[-1]
        d.append([min((last[u] + x for u, x in into[v].items() if last[u] is not None), default=None) for v in range(n)])
    best = [max(Fraction(d[n][v] - d[k][v], n - k) for k in range(n) if d[k][v] is not None)
            for v in range(n) if d[n][v] is not None]
    return min(best) / unit if best else None


def _mean_within_slack(c, sign) -> bool:
    t, o = c.flat(c.t), c.flat(c.o)
    least = _least_mean(c.n, [(u, v, sign * w) for u, v, w in c.edges])
    if len(t) != 1 or len(o) != 1 or not math.isfinite(o[0]) or least is None:
        return False
    least, near = float(least), 1e-9 * abs(float(least)) + 4e-16 * c.n * max(abs(w) for *_e, w in c.edges)
    if math.isfinite(t[0]):
        far = sign * t[0] - least
    elif {u for u, _v, _w in c.edges} != set(range(c.n)):
        # a node without an arc out has the bound itself, the sum of |cost|, for its mean; ending there Boost says "no cycle"
        far = math.fsum(abs(w) for *_e, w in c.edges) - least
    else:
        return False
    # the tool's value is the mean of a cycle, so it lies on one side of the right one, and no further than the other extreme
    most = _least_mean(c.n, [(u, v, -sign * w) for u, v, w in c.edges])
    if math.isfinite(t[0]) and sign * t[0] > near - float(most):
        return False
    return abs(sign * o[0] - least) <= 1e-12 * abs(least) and -near <= far <= howard_slack(c.n, c.directed, c.edges) + near


@cause
def least_mean_within_slack(c) -> bool:
    """Boost's cycle mean, within the slack of its policy iteration above the least mean weight (howard_slack), or none
    where the bound that stands for "no cycle" lies within that slack and some node has no arc out; the other side is the least mean weight itself, by Karp's algorithm in whole numbers."""
    return _mean_within_slack(c, 1)


@cause
def largest_mean_within_slack(c) -> bool:
    """As least_mean_within_slack, below the largest mean weight."""
    return _mean_within_slack(c, -1)


@cause
def other_is_least_mean(c) -> bool:
    """The other side is the right least mean cost under one_loop_all_cost."""
    return _other_is_ratio_of_loop(c, _pattern(c), [1] * len(c.edges), True)


@cause
def other_is_largest_mean(c) -> bool:
    """The other side is the right largest mean cost under one_loop_all_cost."""
    return _other_is_ratio_of_loop(c, _pattern(c), [1] * len(c.edges), False)


@cause
def other_is_least_ratio(c) -> bool:
    """The other side is the right least ratio of cost to time (1 + e % 3) under one_loop_all_cost."""
    return _other_is_ratio_of_loop(c, _pattern(c), [1 + i % 3 for i in range(len(c.edges))], True)


@cause
def other_is_largest_ratio(c) -> bool:
    """The other side is the right largest ratio of cost to time (1 + e % 3) under one_loop_all_cost."""
    return _other_is_ratio_of_loop(c, _pattern(c), [1 + i % 3 for i in range(len(c.edges))], False)


@cause
def other_is_least_mean_weight(c) -> bool:
    """The other side is the right least mean weight under one_loop_all_weight."""
    return _other_is_ratio_of_loop(c, [w for *_e, w in c.edges], [1] * len(c.edges), True)


@cause
def other_is_largest_mean_weight(c) -> bool:
    """The other side is the right largest mean weight under one_loop_all_weight."""
    return _other_is_ratio_of_loop(c, [w for *_e, w in c.edges], [1] * len(c.edges), False)


def _other_is_pagerank(c, weighted: bool, loop: float) -> bool:
    """Whether the other side sums to 1 and satisfies PageRank's equation at damping 0.85: a node without weight
    passes its score to every node, an undirected loop counts `loop` times."""
    o = c.flat(c.o)
    if len(o) != c.n or not all(map(math.isfinite, o)) or abs(math.fsum(o) - 1) > 1e-8:
        return False
    links: list[list] = [[] for _ in range(c.n)]
    for u, v, w in c.edges:
        w = w if weighted else 1.0
        links[u].append((v, w * (loop if u == v and not c.directed else 1)))
        if not c.directed and u != v:
            links[v].append((u, w))
    total = [math.fsum(w for _v, w in out) for out in links]
    score = [(0.15 + 0.85 * math.fsum(x for x, s in zip(o, total) if s == 0)) / c.n] * c.n
    for x, s, out in zip(o, total, links):
        for v, w in out if s else ():
            score[v] += 0.85 * x * w / s
    return all(abs(x - y) <= 1e-8 for x, y in zip(o, score))


@cause
def other_is_pagerank(c) -> bool:
    """The other side is the PageRank with every edge at weight 1 and a loop counted once."""
    return _other_is_pagerank(c, False, 1.0)


@cause
def other_is_pagerank_weighted(c) -> bool:
    """The other side is the weighted PageRank, an undirected loop counted twice."""
    return _other_is_pagerank(c, True, 2.0)


def _first_step(c, weighted: bool) -> tuple[list[float], bool, bool]:
    """(the scores JGraphT's PageRank at damping 0.85 returns where one of its steps divides 0 by 0, whether
    some node's edges all weigh 0, whether node 0 of an undirected graph has no weight and some node a
    loop). The iteration ends after its first step from 1 / n; NaN are the heads of the arcs of a node
    whose arcs weigh 0 in total (F202) and, behind a first node without weight, every node with a loop
    (F203). Exactly so on 6,000 random graphs of 2 to 9 nodes with weights 0, 1 and 2."""
    links: list[list] = [[] for _ in range(c.n)]
    for u, v, w in c.edges:
        w = w if weighted else 1.0
        links[u].append((v, w))
        if not c.directed and u != v:
            links[v].append((u, w))
    total = [sum(w for _v, w in out) for out in links]
    idle = sum(1 for out in links if not out) / c.n
    score = [(0.15 + 0.85 * idle) / c.n] * c.n
    for u, out in enumerate(links):
        for v, w in out:
            score[v] += 0.85 / c.n * (w / total[u] if total[u] else math.nan)
    loops = {u for u, v, _w in c.edges if u == v}
    behind = not c.directed and bool(loops) and total[0] == 0
    if behind:
        for u in loops:
            score[u] = math.nan
    return score, any(out and not t for out, t in zip(links, total)), behind


def _is_first_step(c, score) -> bool:
    got = c.flat(c.t)
    return len(got) == len(score) and all(
        x != x and y != y or abs(x - y) <= 1e-9 for x, y in zip(got, score))


@cause
def weightless_node(c) -> bool:
    """Some node's edges all weigh 0, and the tool's scores are those of the first step (_first_step)."""
    score, weightless, _behind = _first_step(c, True)
    return weightless and _is_first_step(c, score)


@cause
def loop_after_first_without_weight(c) -> bool:
    """The first node of an undirected graph has no weight and some node a loop, and the tool's scores are
    those of the first step (_first_step)."""
    score, _weightless, behind = _first_step(c, True)
    return behind and _is_first_step(c, score)


@cause
def loop_after_isolated_first(c) -> bool:
    """As loop_after_first_without_weight with every edge at weight 1."""
    score, _weightless, behind = _first_step(c, False)
    return behind and _is_first_step(c, score)


@cause
def cycle_entered_late(c) -> bool:
    """The graph is directed and a depth-first walk (from each node in turn that it has not met, to the
    neighbours in the order of their numbers) meets some cycle first at another node than its smallest:
    every cycle that python-igraph's simple_cycles leaves out is of this kind (F206), not every cycle of
    this kind is left out. Two nodes on one closed walk count as on one cycle."""
    if not c.directed:
        return False
    after = c.nbrs(c.edges)
    before: list[set] = [set() for _ in range(c.n)]
    for u, v, _w in c.edges:
        before[v].add(u)
    met: dict[int, int] = {}
    for root in range(c.n):
        if root in met:
            continue
        met[root] = len(met)
        walk = [iter(sorted(after[root]))]
        while walk:
            v = next((v for v in walk[-1] if v not in met), None)
            if v is None:
                walk.pop()
            else:
                met[v] = len(met)
                walk.append(iter(sorted(after[v])))

    def reached(a: int, step: list[set]) -> set:
        seen, todo = {a}, [a]
        while todo:
            new = {v for v in step[todo.pop()] if met[v] >= met[a]} - seen
            seen |= new
            todo += new
        return seen
    return any(min(reached(a, after) & reached(a, before)) < a for a in range(c.n))


def _simple_cycles(n, arcs, bound=None):
    """Every simple cycle of a directed graph (of at most `bound` arcs) once, from its smallest node; a loop is a cycle of
    one, parallel arcs are one. A path from s goes on only to nodes from which s can still be reached past the path and
    within the bound, so every step leads to a cycle (Read and Tarjan 1975)."""
    out_of, into = [set() for _ in range(n)], [set() for _ in range(n)]
    for u, v in arcs:
        out_of[u].add(v)
        into[v].add(u)

    def back(s, path) -> dict:
        """The arcs from each node to s that avoid the path and the nodes before s."""
        far, queue = {s: 0}, [s]
        for v in queue:
            for u in into[v]:
                if u > s and u not in far and u not in path:
                    far[u] = far[v] + 1
                    queue.append(u)
        return far
    for s in range(n):
        todo = [(s,)]
        while todo:
            path = todo.pop()
            far = back(s, set(path))
            for v in sorted(out_of[path[-1]], reverse=True):
                if v == s:
                    yield path
                elif v in far and (bound is None or len(path) + far[v] <= bound):
                    todo.append((*path, v))


def _cycles_left_out(c, bound) -> bool:
    """Whether the other side lists every simple cycle (of at most `bound` edges) once, from its smallest node, parallel
    edges as one, and the tool some of them and nothing else."""
    theirs, every = Counter(c.o), Counter()
    if Counter(c.t) - theirs:
        return False
    for k, cycle in enumerate(_simple_cycles(c.n, {(u, v) for u, v, _w in c.edges}, bound)):
        row = tuple(map(float, cycle))
        if k >= 10_000 or row not in theirs:
            return False
        every[row] += 1
    return every == theirs


@cause
def cycles_left_out(c) -> bool:
    """The tool leaves out some of the simple cycles, the other side none (_cycles_left_out)."""
    return _cycles_left_out(c, None)


@cause
def cycles_left_out_four(c) -> bool:
    """As cycles_left_out for the cycles of at most four edges."""
    return _cycles_left_out(c, 4)


def _cut_below(adj, inside, k):
    """Fewer than k nodes whose removal parts the nodes `inside` of a simple graph, or None. Such a cut misses one of any k
    nodes, and that one lies apart from some node it is not tied to; between two nodes, a largest set of paths
    that share no node gives the least cut (Menger)."""
    inside = set(inside)
    near = {v: adj[v] & inside for v in inside}
    v = min(sorted(inside), key=lambda v: len(near[v]))
    if len(near[v]) < k and len(near[v]) + 1 < len(inside):
        return near[v]
    asked: set = set()
    for s in sorted(inside, key=lambda v: (-len(near[v]), v))[:k]:          # those tied to most leave the fewest pairs
        asked.add(s)
        for t in sorted(inside - near[s] - asked):
            between = near[s] & near[t]             # a path of two ties each
            if len(between) >= k:
                continue
            # a node is an arc from (v, 0), where paths arrive, to (v, 1), where they leave; `used`: the arcs with a path
            used = {x for v in between for x in (((s, 1), (v, 0)), ((v, 0), (v, 1)), ((v, 1), (t, 0)))}
            for _ in range(k - len(between)):
                back, queue = {(s, 1): None}, [(s, 1)]
                for v, side in queue:
                    if (v, side) == (t, 0):
                        break
                    ways = [(w, 0) for w in near[v]] if side else [(u, 1) for u in near[v] if ((u, 1), (v, 0)) in used]
                    if (((v, 0), (v, 1)) in used) == bool(side) and v != s:
                        ways.append((v, 1 - side))
                    for x in ways:
                        if x not in back:
                            back[x] = (v, side)
                            queue.append(x)
                if (t, 0) not in back:
                    return {v for v in inside if v != s and (v, 0) in back and (v, 1) not in back}
                x = (t, 0)
                while back[x] is not None:
                    a = back[x]
                    if (x, a) in used:
                        used.discard((x, a))
                    else:
                        used.add((a, x))
                    x = a
    return None


def _maximal_blocks(adj, k, among) -> set:
    """The largest sets of more than k nodes, each inside one of the sets `among`, that no k - 1 nodes part. A set that is
    parted by a cut of fewer than k nodes has each of its own such sets inside one part with the cut (Moody and White
    2003)."""
    found, seen, todo = set(), set(), [frozenset(s) for s in among]
    while todo:
        s = todo.pop()
        if s in seen or len(s) <= k:
            continue
        seen.add(s)
        cut = _cut_below(adj, s, k)
        if cut is None:
            found.add(s)
            continue
        left = set(s) - cut
        while left:
            part, queue = set(), [min(left)]
            while queue:
                v = queue.pop()
                if v in left:
                    left.discard(v)
                    part.add(v)
                    queue.extend(adj[v] & left)
            todo.append(frozenset(part | cut))
    return {s for s in found if not any(s < x for x in found)}


def _all_tied(adj, inside, size) -> bool:
    """Whether some `size` of the nodes `inside` are all tied to one another. Nodes of one colour, no two of them tied, give one at most, so a
    choice is followed only while the colours of a greedy colouring are enough."""
    order = sorted(inside, key=lambda v: (-len(adj[v] & inside), v))
    at = {v: i for i, v in enumerate(order)}
    near = [sum(1 << at[w] for w in adj[v] & inside) for v in order]

    def some(left, want) -> bool:
        if want <= 0:
            return True
        colour, last, rest = 0, [], left
        while rest:                                     # a class of nodes no two of which are tied at a time
            colour, free = colour + 1, rest
            while free:
                i = (free & -free).bit_length() - 1
                free &= ~(near[i] | 1 << i)
                rest &= ~(1 << i)
                if colour >= want:                      # the nodes coloured before hold fewer than `want` all tied
                    last.append(i)
        for i in reversed(last):
            left &= ~(1 << i)
            if some(left & near[i], want - 1):
                return True
        return False
    return some((1 << len(order)) - 1, size)


@per_graph
def _blocks(c) -> tuple:
    """(each node's neighbours, the maximal k-connected sets as (k, nodes) for every k) of the simple graph."""
    adj = {v: set() for v in range(c.n)}
    for u, v, _w in c.ties:
        if u != v:
            adj[u].add(v)
            adj[v].add(u)
    right, k, among = set(), 1, {frozenset(adj)}
    while among and all(among):
        among = _maximal_blocks(adj, k, among)
        right |= {(k, s) for s in among}
        k += 1
    return adj, right


@both
def blocks_not_maximal(c) -> bool:
    """The other side's sets (k * 1000 + node) are the maximal k-connected ones of the simple graph for every k; each of
    the tool's that is none of them has more than k nodes, is k-connected and lies inside one for the same k. The
    components (k = 1) are right; deeper down the tool may miss a set altogether, but none that holds k + 1 nodes all tied to
    one another, which no cut parts (3000 random graphs of 4 to 60 nodes). The maximal sets are computed here from
    least cuts (_maximal_blocks), so that a larger set than the tool's stands without a third side."""
    adj, right = _blocks(c)
    # from 1000 nodes on a number can be read in two ways, 2001 as node 1 for k = 2 and as node 1001 for k = 1: the maximal sets must then
    # have names of their own, and a set of the tool is read as one of them where it can be, else as the first k that holds (below)
    named = {frozenset(k * 1000 + v for v in s): (k, s) for k, s in right}
    t, o = [frozenset(map(int, r)) for r in c.t], [frozenset(map(int, r)) for r in c.o]
    if len(named) != len(right) or set(o) != set(named) or len(o) != len(named) \
            or len(set(t)) != len(t) or any(len(x) != len(r) for x, r in zip([*t, *o], [*c.t, *c.o])):
        return False

    def inside(x):
        """The set x as a k-connected one inside a maximal one for the same k, or None."""
        for k in range(1, max(x, default=0) // 1000 + 1):
            a = frozenset(y - 1000 * k for y in x)
            if all(0 <= v < c.n for v in a) and len(a) > k and any(k == j and a <= b for j, b in right) and _cut_below(adj, a, k) is None:
                return k, a
        return None
    t = [named.get(x) or inside(x) for x in t]
    return None not in t and {x for x in t if x[0] == 1} == {x for x in right if x[0] == 1} and all(
        any(k == j and b <= a for j, b in t) or not _all_tied(adj, a, k + 1) for k, a in right)


def _power_law_fit(values, low, exponent=None) -> tuple[float, float, float]:
    """The exponent, and the largest gap between the empirical distribution of the values from `low` on and the discrete power law fitted to
    them by maximum likelihood: just below the values alone, and at them as well (the Kolmogorov-Smirnov distance).
    With `exponent` the gaps to the law of that one."""
    import numpy as np
    steps = np.arange(4000.0)

    def zeta(a, q) -> float:
        """q^a times the Hurwitz zeta function (which itself falls below the smallest double on a narrow tail of large
        degrees), by Euler-Maclaurin after 4000 terms."""
        end = q + 4000
        return math.fsum(np.exp(-a * np.log1p(steps / q))) + (end / q) ** -a * (end / (a - 1) + 0.5 + a / (12 * end))

    tail = [x for x in values if x >= low]
    logs, n = math.fsum(math.log(x / low) for x in tail), len(tail)
    # over log(a - 1): the exponent of degrees 242 to 251 is 110, and nothing bounds it from above; the interval that holds
    # the least value shrinks by the golden section
    def cost(b) -> float:
        return (1 + math.exp(b)) * logs + n * math.log(zeta(1 + math.exp(b), low))
    lo, hi, gold = -9.0, 14.0, (math.sqrt(5) - 1) / 2
    x, y = hi - gold * (hi - lo), lo + gold * (hi - lo)
    fx, fy = cost(x), cost(y)
    while exponent is None and hi - lo > 1e-10:
        if fx <= fy:
            hi, y, fy = y, x, fx
            x = hi - gold * (hi - lo)
            fx = cost(x)
        else:
            lo, x, fx = x, y, fy
            y = lo + gold * (hi - lo)
            fy = cost(y)
    a = 1 + math.exp((lo + hi) / 2) if exponent is None else exponent
    share = lambda x: (x / low) ** -a * zeta(a, x) / zeta(a, low)  # noqa: E731
    below = at = 0.0
    seen = 0
    for x, k in sorted(Counter(tail).items()):
        below = max(below, abs(seen / n - 1 + share(x)))
        seen += k
        at = max(at, abs(seen / n - 1 + share(x + 1)))
    return a, below, max(below, at)


def _power_law_distances(values, low) -> tuple[float, float]:
    return _power_law_fit(values, low)[1:]


def _degrees(c) -> list[int]:
    return sorted(Counter(x for u, v, _w in c.edges for x in (u, v)).values())


@defined
def other_is_best_cutoff(c) -> bool:
    """The other side is the cut-off whose discrete power law, fitted to the degrees from it on by maximum likelihood, has
    the least Kolmogorov-Smirnov distance; cut-offs whose distances are equal to nine digits all pass."""
    values = _degrees(c)
    found = {float(low): _power_law_distances(values, low)[1] for low in sorted(set(values))[:-1]}
    o = c.flat(c.o)
    return len(o) == 1 and o[0] in found and found[o[0]] <= min(found.values()) + 1e-7


@cause
def cutoff_by_a_fit_stopped_short(c) -> bool:
    """igraph's cut-off where its fits of the exponent stop short of the best one. Its exponents at given cut-offs, seen from outside, leave a slope
    of the log-likelihood of at most 1e-5 times the exponent (8.8e-6 on random lists of 100 and 400 values), which is a long way
    where a few values lie close together: 136.23 for 137.80 on 14 values from 375 to 383. With each exponent anywhere in that
    range the tool's cut-off can have the smallest gap just below the degrees (F108), and with the best exponents it does not; the
    other side is the cut-off of least distance. From 50 values on: below that igraph corrects the exponent for their number."""
    values, t, o = _degrees(c), c.flat(c.t), c.flat(c.o)
    distinct = sorted(set(values))
    if len(values) < 50 or len(t) != 1 or len(o) != 1 or t[0] == o[0]:
        return False
    fits = {low: _power_law_fit(values, low) for low in distinct[:-1]}
    # as gt_plfit_xmin_as_igraph: not the largest, nor the second largest where the third occurs once
    tried = distinct[:-2] if len(distinct) > 2 and values.count(distinct[-3]) == 1 else distinct[:-1]
    if t[0] not in tried or o[0] not in fits or fits[o[0]][2] > min(f[2] for f in fits.values()) + 1e-7:
        return False
    if fits[t[0]][1] <= min(fits[x][1] for x in tried) + 1e-7:
        return False                        # with the best exponents it has the smallest gap already: that is F108 alone

    def gaps(low) -> list[float]:
        """The gap below the degrees at exponents over the range: the slope falls, for a unit of the exponent, by the
        number of values times the variance of their logarithm under the law."""
        a, below, _whole = fits[low]
        steps = [math.log1p(k / low) for k in range(4000)]
        p = [math.exp(-a * x) for x in steps]
        mean = math.fsum(q * x for q, x in zip(p, steps)) / math.fsum(p)
        spread = math.fsum(q * (x - mean) ** 2 for q, x in zip(p, steps)) / math.fsum(p)
        h = min(1e-5 * a / (sum(x >= low for x in values) * spread), (a - 1) / 2)
        return [below, *(_power_law_fit(values, low, a + k * h / 4)[1] for k in range(-4, 5) if k)]
    least = min(gaps(int(t[0])))
    return all(fits[x][1] >= least or max(gaps(x)) >= least for x in tried if x != t[0])


@cause
def cutoff_by_gap_below(c) -> bool:
    """Among the cut-offs whose fitted exponent is at most 3, the tool's has the smallest gap just below the degrees and the
    other side's the smallest gap below or at them (F371). The tool stops its fit 1e-5 from the best exponent."""
    values, t, o = _degrees(c), c.flat(c.t), c.flat(c.o)
    fits = {float(low): _power_law_fit(values, low) for low in sorted(set(values))[:-1]}
    if len(t) != 1 or len(o) != 1 or t[0] not in fits or o[0] not in fits:
        return False
    sure = [f for f in fits.values() if f[0] <= 3 - 1e-4]
    return all(fits[x][0] <= 3 + 1e-4 and fits[x][k] <= min((f[k] for f in sure), default=1.0) + slack
               for x, k, slack in ((t[0], 1, 1e-5), (o[0], 2, 1e-7)))


@cause
def gap_below_the_degrees(c) -> bool:
    """The tool's distance of the power law fitted to the degrees from 2 on is the largest gap just below an observed
    degree, and the other side's the largest one below or at them (F108), each to 1e-5 and half a percent of itself."""
    values, t, o = _degrees(c), c.flat(c.t), c.flat(c.o)
    if len(t) != 1 or len(o) != 1 or not values or values[-1] <= 2:
        return False
    below, both = _power_law_distances(values, 2)
    return abs(t[0] - below) <= min(1e-5, 0.005 * below) and abs(o[0] - both) <= min(1e-5, 0.005 * both)


@cause
def gap_below_the_points(c) -> bool:
    """As gap_below_the_degrees, of the powerlaw package (F371), whose exponent comes from an optimizer that it ends at
    1e-4: its distance lies between the gaps just below the degrees of the laws with exponents 1e-4 below and above the
    fitted one, to 1e-6. The other side's is the largest gap below or at them, to 1e-5."""
    values, t, o = _degrees(c), c.flat(c.t), c.flat(c.o)
    if len(t) != 1 or len(o) != 1 or not values or values[-1] <= 2:
        return False
    a, below, both = _power_law_fit(values, 2)
    ends = [below, *(_power_law_fit(values, 2, a + d)[1] for d in (-1e-4, 1e-4) if a + d > 1)]
    return min(ends) - 1e-6 <= t[0] <= max(ends) + 1e-6 and abs(o[0] - both) <= 1e-5


# ------------------------------------------------------------ bounds computed from the graph

def communicability_leak(n: int, directed: bool, edges) -> float:
    """The most that one eigendecomposition of the whole matrix can add between two nodes of a component without the
    largest eigenvalue (_leaks): |e^w - e^m| sin^2 for every eigenvalue w of the others, and the rounding of its own part."""
    parts = [w for _p, w, _v in _spectra(Case(n, list(edges), directed, [], []))]
    norm = max((float(abs(w).max()) for w in parts), default=0.0)
    if norm > 700:
        return math.inf
    d, most = 2 * math.sqrt(n) * 2.0 ** -53 * max(1.0, norm), 0.0
    lead = max(range(len(parts)), key=lambda i: parts[i].max(), default=0)
    for i, own in enumerate(parts):
        if i != lead:
            near = [(float(x), float(own[abs(own - x).argmin()])) for j, w in enumerate(parts) if j != i for x in w]
            most = max(most, d * math.exp(own.max()) + sum(
                abs(math.exp(x) - math.exp(m)) * min(1.0, d / max(abs(x - m), d)) ** 2 for x, m in near))
    return most


def second_order_digits_loops_lost(n: int, directed: bool, edges) -> float:
    """second_order_digits for NetworkX's walk on a network with loops, whose nodes carry the weight m_i = d_max less the
    loop that is replaced: the column sums that bound the solve grow by the largest m_i / m_j, and the error with them. 0, nothing
    excused, where that is more than MOST_LOST of the largest value."""
    strength, loop = [0.0] * n, [0.0] * n
    for u, v, w in edges:
        strength[u] += w
        if u == v:
            loop[u] += w
        else:
            strength[v] += w
    top = max(strength, default=0.0)
    m = [top - (x if s < top else 0.0) for x, s in zip(loop, strength)]
    if not m or min(m) <= 0:
        return 0.0
    lost = _digits_lost("second_order", "cx_second_order")(n, directed, edges) * max(m) / min(m)
    return lost if lost <= MOST_LOST * _largest("second_order", n, directed, edges) else 0.0


@per_graph
def _spectra(c) -> list:
    """(the nodes, the eigenvalues, the eigenvectors) of each component of the network without weights, a loop entered once as the entry
    has it."""
    import numpy as np
    a = np.minimum(_matrix(c, False), 1.0)
    out = []
    for part in sorted({tuple(sorted(r)) for r in c.reach(c.edges, False)}):
        out.append((list(part), *np.linalg.eigh(a[np.ix_(part, part)])))
    return out


def _leaks(c, rows, i: int) -> bool:
    """Whether `rows` are e^A between the nodes of component i, but for what one eigendecomposition V e^W V' of the whole
    matrix mixes in of the other components, and for its own rounding. The eigenvector k of another component, of eigenvalue
    w, has some x_k in place of 0 on this one, which adds e^w x_k x_k'. The same x_k stands in the elements between the two
    components, e^w x_k v_k' with v_k the eigenvector itself, where it can be read off, so the sum of e^w x_k x_k' is
    computed from the elements the side itself gives there, for the eigenvalues within 5 of the largest. A side without
    a leak has 0 there, and the sum is 0.

    The symmetric eigensolver is exact for A + E, and the length of x_k is at most sin = d / |w - m|, m the nearest eigenvalue
    of the component and d = 2 sqrt(n) u ||A||_2 (w x - A x = E x, whose part in the component
    is at least |w - m| |x_k|; ||E||_2 of a rounding whose elements are not of one
    sign: on 2,356 components beside a larger one it was at most 0.28 of that). An x_k beyond it is no rounding. The
    other eigenvalues may add |e^w - e^m| sin^2 each, and the component's own part is right to d times its e^m. A leak read off
    sums of n terms is known to 8 n u of itself."""
    import numpy as np
    t, parts = np.array(rows, dtype=float), _spectra(c)
    if t.shape != (c.n, c.n) or not np.isfinite(t).all():
        return False
    here, own, vectors = parts[i]
    norm = max(1.0, *(float(np.abs(w).max()) for _p, w, _v in parts))
    d = 2 * math.sqrt(c.n) * 2.0 ** -53 * norm
    if own.max() > 700 or norm > 700:
        return False
    left, room = t[np.ix_(here, here)] - (vectors * np.exp(own)) @ vectors.T, d * math.exp(own.max())
    top = max(float(w.max()) for _p, w, _v in parts)
    for j, (there, w, v) in enumerate(parts):
        for k in range(len(w)) if j != i else ():
            m = own[np.abs(own - w[k]).argmin()]
            sin = min(1.0, d / max(abs(w[k] - m), d))
            if w[k] > max(top - 5, own.max() + 1):
                x = [t[np.ix_(here, there)] @ v[:, k], t[np.ix_(there, here)].T @ v[:, k]]
                if max(np.linalg.norm(y) for y in x) > sin * math.exp(w[k]):
                    return False
                leak = np.outer(*x) / math.exp(w[k])
                left, room = left - leak, room + 8 * c.n * 2.0 ** -53 * np.abs(leak)
            else:
                room += abs(math.exp(w[k]) - math.exp(m)) * sin ** 2
    return bool((np.abs(left) <= room).all())


@in_part
def communicability_leaks(c) -> bool:
    """Both sides are e^A within every component but the one with the largest eigenvalue, each but for the leak it shows itself in the elements
    between the components (_leaks), and the two agree within that one."""
    import numpy as np
    if len(c.t) != c.n or len(c.o) != c.n or any(len(r) != c.n for r in c.t + c.o):
        return False
    parts = _spectra(c)
    lead = max(range(len(parts)), key=lambda i: parts[i][1].max(), default=0)
    for i, (part, _w, _v) in enumerate(parts):
        if i == lead:
            t, o = (np.array(x, dtype=float)[np.ix_(part, part)] for x in (c.t, c.o))
            if not (np.isfinite(t) & np.isfinite(o) & (np.abs(t - o) <= c.abs + c.rel * np.maximum(np.abs(t), np.abs(o)))).all():
                return False
        elif not (_leaks(c, c.t, i) and _leaks(c, c.o, i)):
            return False
    return True


@both
def no_tree_on_no_nodes(c) -> bool:
    """No node: our script writes (0, 1) of graph-tool's tree, no tree of n - 1 edges and the same one drawn again, and the other side
    writes nothing, for there is no tree to judge."""
    return c.n == 0 and c.flat(c.t) == [0, 1] and not c.o


@cause
def other_is_communicability_and_its_leak(c) -> bool:
    """The other side is e^A within every component, the largest one too, but for the leak it shows itself between the components
    and for the rounding of one eigendecomposition (_leaks); what stands between two components is held elsewhere (between_components)."""
    return all(_leaks(c, c.o, i) for i in range(len(_spectra(c))))


def communicability_rounding(n: int, directed: bool, edges: list[tuple[int, int, float]], loop: float = 0.0) -> float:
    """How far communicability betweenness computed from two matrix exponentials in double precision may lie
    from its exact value on any node, infinite where nothing holds it.

    The measure averages 1 - H_pq / G_pq over the pairs, G = e^A and H the same without the node's edges. The
    exponential of a symmetric A has condition number ||A||_2 in the 2-norm (Higham 2008, Functions of
    Matrices, chapter 10), so a backward stable method leaves eta = n u max(1, ||A||_2) ||e^A||_2 on every element
    of either (||H|| <= ||G||), and the term of a pair moves by at most 2 eta / (G_pq - eta). Where eta reaches
    G_pq, which falls like 1 / d! with the distance d, the tool divides one rounding error by another: its
    value can be anything. `loop`: what a self-loop puts on the diagonal of A. G is summed here as a series of non-negative terms, each element accurate."""
    import numpy as np
    a = np.zeros((n, n))
    for u, v, _w in edges:
        if u != v or loop:
            a[u, v] = a[v, u] = loop if u == v else 1.0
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
    if not len(pairs):
        return 0.0                  # loops alone: no pair of nodes communicates
    if pairs.min() <= eta:
        return float("inf")
    return float((2 * eta / (pairs - eta)).sum()) / ((n - 1) * (n - 2))


def _grounded_in_doubles(a):
    """The inverse of the Laplacian without its first node, that node's row and column 0, and the resistances it gives."""
    import numpy as np
    g = np.zeros(a.shape)
    g[1:, 1:] = np.linalg.inv((np.diag(a.sum(axis=1)) - a)[1:, 1:])
    d = np.diag(g)
    return g, d[:, None] + d[None, :] - g - g.T


def _flow_in_doubles(a):
    import numpy as np
    n, g = len(a), _grounded_in_doubles(a)[0]
    through = np.zeros(n)
    for u, v in zip(*np.nonzero(np.triu(a, 1))):
        x = a[u, v] * (g[u] - g[v])
        far = np.abs(x[:, None] - x[None, :])
        for y in (u, v):
            through[y] += far.sum() - 2 * far[y].sum()
    return through / (2 * (n - 1) * (n - 2))


def _return_in_doubles(a):
    """The solves of NetworkX's second_order_centrality (BSD, read): (I - P_i) h = 1, P_i the walk with column i zero."""
    import numpy as np
    n, p = len(a), a.copy()
    p[np.diag_indices(n)] += a.sum(axis=1).max() - a.sum(axis=1)
    p /= p.sum(axis=1)[:, None]
    out = np.zeros(n)
    for i in range(n):
        m = np.eye(n) - p
        m[:, i] = np.eye(n)[:, i]
        out[i] = 2 * np.linalg.solve(m, np.ones(n)).sum() - n * (n + 1)
    return np.sqrt(np.maximum(out, 0.0))


def _spectral_in_doubles(a):
    import numpy as np
    y = np.linalg.pinv(np.diag(a.sum(axis=1)) - a, hermitian=True)
    return np.diag(y)[:, None] + np.diag(y)[None, :] - y - y.T


def _spectrum_in_doubles(a):
    import numpy as np
    return np.array([len(a) * (1 / np.linalg.eigvalsh(np.diag(a.sum(axis=1)) - a)[1:]).sum()])


def _kemeny_in_doubles(a):
    """NetworkX's kemeny_constant (BSD, read): the sum of 1 / (1 - lambda) over the eigenvalues of D^-1/2 A D^-1/2 but the largest."""
    import numpy as np
    s = 1 / np.sqrt(a.sum(axis=1))
    return np.array([(1 / (1 - np.linalg.eigvalsh(s[:, None] * a * s[None, :])[:-1])).sum()])


def _kemeny_grounded_in_doubles(a):
    """The method of graph-tool's documentation: sum_i d_i C_ii - d' C d / sum d, C the inverse of the Laplacian without one node."""
    import numpy as np
    d, c = a.sum(axis=1), _grounded_in_doubles(a)[0]
    return np.array([d @ np.diag(c) - d @ c @ d / d.sum()])


def _information_in_doubles(a):
    """The formula that sna's documentation describes: C the inverse of the matrix with 1 - w_ij off the diagonal and 1 + d_i on it, and the
    value 1 / (C_ii + (trace C - 2 sum_j C_ij) / n)."""
    import numpy as np
    n = len(a)
    c = np.linalg.inv(np.ones((n, n)) + np.diag(a.sum(axis=1)) - a)
    return 1 / (np.diag(c) + (np.trace(c) - 2 * c.sum(axis=1)) / n)


# the methods of the tools, in double precision: (from the strengths, whether they are 1 / w, the right values)
IN_DOUBLES = {
    "current_flow": (_flow_in_doubles, False, lambda c: _current_flow(c)),
    "closeness": (lambda a: 1 / _grounded_in_doubles(a)[1].sum(axis=1), False, lambda c: _node_closeness(c)),
    "information": (lambda a: len(a) / _grounded_in_doubles(a)[1].sum(axis=1), False, lambda c: _node_information(c)),
    "information_inverse": (_information_in_doubles, False, lambda c: _node_information(c)),
    "kemeny_grounded": (_kemeny_grounded_in_doubles, False, lambda c: _kemeny(c)),
    "second_order": (_return_in_doubles, False, lambda c: _second_order(c)),
    "kemeny": (_kemeny_in_doubles, False, lambda c: _kemeny(c)),
    "resistance": (_spectral_in_doubles, True, lambda c: _all_resistances(c)),
    "kirchhoff": (_spectrum_in_doubles, True, lambda c: _total_resistance(c)),
    "resistance_grounded": (lambda a: _grounded_in_doubles(a)[1], True, lambda c: _all_resistances(c)),
    "kirchhoff_grounded": (lambda a: _grounded_in_doubles(a)[1].sum(keepdims=True).ravel() / 2, True, lambda c: _total_resistance(c)),
}
NUMBERINGS, NUMBERING_ROOM, MOST_LOST = 32, 2, 0.05
AS_GIVEN = ("resistance", "kirchhoff", "kemeny", "second_order")        # NetworkX takes the nodes in the network's order (the others by Cuthill and McKee)


def lost_in_doubles(method: str, n: int, directed: bool, edges) -> float:
    """What a tool's method loses on this network in double precision, measured: NUMBERING_ROOM times its largest
    distance from the values in 60 digits over NUMBERINGS numberings of the nodes, the rounding being another in each. For
    the networks whose condition number leaves no worst-case bound (n u kappa of 1/2 and more) or one of the size of the
    values, while the loss itself is of the order of u kappa. Where one of the
    numberings takes the room above MOST_LOST of the largest value, a method that keeps the network's own (AS_GIVEN) is asked in that alone: with
    each weight one rounding up, down or as it is, NUMBERINGS times. 0, nothing excused, where that is above MOST_LOST too."""
    import numpy as np
    from fuzz import compare
    if directed or not 2 < n <= compare.EXACT_INVERSE:
        return 0.0
    run, lengths, right = IN_DOUBLES[method]
    c = Case(n, edges, directed, [], [])
    want = right(c)
    if want is None:
        return 0.0
    a, want = _strengths(c, lengths).astype(float), np.array(want)
    if method not in ("second_order", "kemeny"):
        np.fill_diagonal(a, 0.0)
    order, most = np.random.default_rng(n), MOST_LOST * float(np.abs(want).max())
    for own in (False, True)[:1 + (method in AS_GIVEN)]:
        worst = 0.0
        for k in range(NUMBERINGS):
            p = np.arange(n) if own or not k else order.permutation(n)
            moved = np.triu(order.integers(-1, 2, size=a.shape), 1) if own and k else np.zeros(a.shape)
            try:
                got = run((a * (1 + compare.EPS * (moved + moved.T)))[np.ix_(p, p)])
            except np.linalg.LinAlgError:
                return 0.0
            back = np.argsort(p)
            got = got[np.ix_(back, back)].ravel() if got.ndim == 2 else got[back] if len(got) == n else got
            worst = max(worst, float(np.abs(got - want).max()))
        if NUMBERING_ROOM * worst <= most:
            return NUMBERING_ROOM * worst
    return 0.0


def _largest(method: str, n: int, directed: bool, edges) -> float:
    """The largest value of the measure; infinite where it has none or is 0 throughout."""
    return max(IN_DOUBLES[method][2](Case(n, edges, directed, [], [])) or [0.0]) or math.inf


def _digits_lost(kind, fn, method=None):
    """The conditioned bound `kind` (fuzz/compare.py) without its cap, where the cap refuses it: the largest element.
    0 where the graph is well enough conditioned for the comparison itself to allow the rounding; where it is too badly
    for any bound, or for one below MOST_LOST of the largest value, what the tool's `method` loses (lost_in_doubles). `whole`: the same whether the comparison allows it
    or not, for the other side of a pair."""
    def bound(n: int, directed: bool, edges, whole=False) -> float:
        from fuzz import compare
        params = {"fn": fn, "weighted": True}
        if not whole and compare.conditioned_bound(kind, n, edges, directed, params) is not None:
            return 0.0
        b = compare.conditioned_bound(kind, n, edges, directed, params, cap=math.inf)
        most = max((float(x) for r in b or [] for x in (r if isinstance(r, tuple) else (r,))), default=0.0)
        if method and (b is None or most > MOST_LOST * _largest(method, n, directed, edges)):
            return lost_in_doubles(method, n, directed, edges)
        return most
    bound.whole = lambda *graph: bound(*graph, whole=True)
    return bound


def _inverted_ties(n: int, directed: bool, edges) -> list | None:
    """The ties of the matrix that information centrality inverts, without directions: on a directed network the larger direction of each pair."""
    import numpy as np
    from fuzz import compare
    c = compare._closeness_conductances(n, edges, directed, {"fn": "information_centrality", "weighted": True})
    return None if c is None else [(int(i), int(j), float(c[i, j])) for i, j in zip(*np.nonzero(np.triu(c, 1)))]


def information_digits(n: int, directed: bool, edges) -> float:
    """What sna's information centrality may lose: the bound of its condition number, and where that leaves none, or one of more than
    MOST_LOST of the largest value, which would excuse any answer, what its method loses, measured (lost_in_doubles)."""
    ties = _inverted_ties(n, directed, edges)
    return 0.0 if ties is None else _digits_lost("closeness", "information_centrality", "information_inverse")(n, False, ties)


def information_digits_of_a_tree(n: int, directed: bool, edges) -> float:
    """information_digits, and where the condition number leaves none what the method loses (lost_in_doubles), but on a
    tree a bound from its ties where they leave one. NetworkX grounds a
    node g and solves with the Laplacian of the others. The matrix has no positive element off its diagonal and no row
    whose sum is negative, so elimination that takes a tie once cancels nothing but what the ties themselves do: its errors, and
    those of the solves and of the sums on the diagonal, are elements E_kl with row sums e_k = 8 (q_k + 2) u d_k, q_k the
    number of ties of k and d_k their sum (each element of the factors is a sum with one
    rounding a term, so |E| <= gamma |L| |U|). They move C, the
    inverse, by C E C, and S_v = sum_w (C_vv - 2 C_vw + C_ww) by at most sum_k e_k sum_w (C_kv + C_kw)^2, over 1 - sum_k
    e_k C_kk for the higher orders; C_kv = (R_kg + R_vg - R_kv) / 2, R the resistances, and the largest over g is taken, since the
    order that picks it is the tool's. The 3 n terms of S_v round by 4 (n + 4) u n max R. The value is n / S_v."""
    from fuzz import compare
    ties = _inverted_ties(n, directed, edges)
    if ties is None or not 2 < n <= compare.EXACT_INVERSE:
        return 0.0
    usual, most = _digits_lost("closeness", "information_centrality")(n, False, ties), MOST_LOST * _largest("information", n, False, ties)
    if 0 < usual <= most:
        return usual
    import numpy as np
    params = {"fn": "information_centrality", "weighted": True}
    if compare.conditioned_bound("closeness", n, edges, directed, params) is not None:
        return 0.0
    c = compare._closeness_conductances(n, edges, directed, params)
    if c is None or max(compare._labels(c)):
        return 0.0
    if (c > 0).sum() != 2 * (n - 1):
        # on a directed network the larger direction of each pair, the matrix that both sides invert: undirected as it stands
        return lost_in_doubles("information", n, False, ties)
    y = compare._exact_pseudo_inverse(c)
    r = np.maximum(np.diag(y)[:, None] + np.diag(y)[None, :] - y - y.T, 0.0)
    e = 8 * compare.U * ((c > 0).sum(axis=1) + 2) * c.sum(axis=1)
    ds, order = np.zeros(n), 0.0
    for g in range(n):
        k = np.maximum(r[:, [g]] + r[[g], :] - r, 0.0) / 2
        ds = np.maximum(ds, n * (e @ k ** 2) + 2 * (e * k.sum(axis=1)) @ k + float(e @ (k ** 2).sum(axis=1)))
        order = max(order, float(e @ np.diag(k)))
    s = r.sum(axis=1)
    if order < 0.5:
        ds = ds / (1 - order) + 4 * (n + 4) * compare.U * n * float(r.max())
        if (ds < 0.5 * s).all() and (worst := float((n / s * ds / (s - ds)).max())) <= most:
            return worst
    # too many ties for the worst case to stay below the values: what the method loses
    return lost_in_doubles("information", n, False, ties)


def paths_listed_again(n: int, directed: bool, edges) -> float:
    """The most entries NetworkX's all_shortest_paths repeats for a node."""
    listed = _paths_listed(n, directed, tuple((int(u), int(v), float(w)) for u, v, w in edges))
    return float(max((entries - paths for paths, entries in listed or []), default=0))


@per_graph
def _wl_rounds(c, joined, rounds=3) -> list[tuple]:
    """Per node its class after each round of the refinement of Weisfeiler and Lehman on the simple network, from the
    degrees; the classes of a round numbered in the order of their first nodes. With `joined` a round reads the text of
    a node's label followed by its neighbours' in order, without a mark between them, and the degrees are written in
    as many digits as they have; from the second round on the labels are hashes of one length."""
    nbrs = c.nbrs(c.ties, False)
    labels = [str(len(x)) for x in nbrs]
    out: list[list] = [[] for _ in range(c.n)]
    for r in range(rounds):
        if r:
            marks = [(labels[v], *sorted(labels[x] for x in nbrs[v])) for v in range(c.n)]
            marks = ["".join(x) for x in marks] if joined else marks
            names = {x: f"{i:08d}" for i, x in enumerate(sorted(set(marks)))}
            labels = [names[x] for x in marks]
        first: dict = {}
        for v in range(c.n):
            out[v].append(float(first.setdefault(labels[v], len(first))))
    return [tuple(x) for x in out]


@cause
def degrees_joined_without_a_mark(c) -> bool:
    """Classes of the Weisfeiler-Lehman refinement: the tool's are those of labels joined without a mark between them,
    where degree 2 beside degrees 2 and 75 reads like degree 2 beside 27 and 5 (2275); the other side's are the right ones."""
    right = _wl_rounds(c, False)
    return c.t == _wl_rounds(c, True) != right and c.o == right


@per_graph
def _walk_positions(c, weighted, steps=4):
    """What Walktrap starts from: each node's distribution after `steps` steps of the walk with a loop at every node (of
    the mean weight of its ties), the degrees, and the neighbours. None where a node has no strength or the network is large."""
    import numpy as np
    if c.n > 1500:
        return None
    a, count = np.zeros((c.n, c.n)), np.zeros(c.n)
    for u, v, w in c.ties:
        for x, y in ((u, v), (v, u)):
            a[x, y] += w if weighted else 1.0
            count[x] += 1
    nbrs = {i: {int(x) for x in np.nonzero(a[i])[0]} for i in range(c.n)}
    a += np.diag(np.where(count > 0, a.sum(axis=1) / np.maximum(count, 1), 1.0))
    d = a.sum(axis=1)
    return None if (d <= 0).any() else (np.linalg.matrix_power(a / d[:, None], steps), d, nbrs)


class _Merges:
    """The groups of a run of Walktrap and the delta sigma of every two that are joined (Pons and Latapy 2006)."""

    def __init__(self, n, walk):
        p, self.d, nbrs = walk
        self.n, self.at = n, {i: (1, p[i]) for i in range(n)}
        self.nbrs, self.members = {i: set(x) for i, x in nbrs.items()}, {i: [i] for i in range(n)}
        self.cost = {(a, b): self.delta(a, b) for a in nbrs for b in nbrs[a] if a < b}
        # two sums that are 0 but for rounding tie; a graph of heavy ties has every sum near 1e-17, and those differ
        self.slack = min(1e-18, 1e-9 * max(self.cost.values(), default=0.0))

    def delta(self, a, b) -> float:
        (sa, va), (sb, vb) = self.at[a], self.at[b]
        return sa * sb / (sa + sb) * float(((va - vb) ** 2 / self.d).sum()) / self.n

    def least(self) -> tuple:
        """The pair of the smallest delta sigma, the first by number of those that tie to rounding."""
        m = min(self.cost.values())
        return min(p for p, x in self.cost.items() if x <= m * (1 + 1e-9) + self.slack)

    def merge(self, a, b) -> None:
        new = max(max(self.at) + 1, self.n)
        (sa, va), (sb, vb) = self.at.pop(a), self.at.pop(b)
        self.at[new] = (sa + sb, (sa * va + sb * vb) / (sa + sb))
        self.members[new] = self.members.pop(a) + self.members.pop(b)
        around = (self.nbrs.pop(a) | self.nbrs.pop(b)) - {a, b}
        self.cost = {p: x for p, x in self.cost.items() if a not in p and b not in p}
        self.nbrs[new] = around
        for x in around:
            self.nbrs[x] = (self.nbrs[x] - {a, b}) | {new}
            self.cost[x, new] = self.delta(x, new)


@per_graph
def _walktrap_run(c, weighted, steps=4):
    """(the merges of the published rule, the members of the groups after each), None as for _walk_positions."""
    walk = _walk_positions(c, weighted, steps)
    if walk is None:
        return None
    run, merges, levels = _Merges(c.n, walk), [], [[[i] for i in range(c.n)]]
    while run.cost:
        merges.append(run.least())
        run.merge(*merges[-1])
        levels.append(list(run.members.values()))
    return merges, levels


@cause
def new_group_passed_over(c) -> bool:
    """The merges of Walktrap: the other side's are those of the published rule, the tool's a run that joins groups with a
    tie between them and passes over a pair of a smaller delta sigma at least once. When two groups join, the new one's pair
    with a neighbour takes the place in igraph's queue of the old pair (the higher of two) and may stay there where its own
    delta sigma is lower, and a pair that moves up to such a place has it from then on (F010; fitted: in 31,188 merges of 2,500
    random networks 310 pairs were passed over, no merge cost more than the old place of one, and in the merges of one fixture
    more than that of the pair but not of another): so no merge that passes one over costs more than the highest place left."""
    right, walk = _walktrap_run(c, False), _walk_positions(c, False)
    if right is None or c.o != [tuple(map(float, x)) for x in right[0]] or len(c.t) != len(c.o):
        return False
    run, passed, place, highest = _Merges(c.n, walk), False, {}, 0.0
    for a, b in c.t:
        cost = run.cost.get((a, b))
        if cost is None:
            return False
        less = [p for p, x in run.cost.items() if x < cost * (1 - 1e-9) - run.slack]
        if less and highest < cost * (1 - 1e-9) - run.slack:
            return False
        passed, before = passed or bool(less), dict(run.cost)
        run.merge(int(a), int(b))
        new = max(run.at)
        for x in run.nbrs[new]:
            place[x, new] = max(max(before[p], place.get(p, 0.0)) for p in ((min(x, y), max(x, y)) for y in (int(a), int(b))) if p in before)
            if place[x, new] > run.cost[x, new]:
                highest = max(highest, place[x, new])
    return passed


def _pair_at_its_old_place(name, entry):
    """Walktrap: the tool's answer is that of no run of the published method but of one with igraph's fault F010, a pair of a
    new group left at the place of an old one (runner/in_words.py), and the other side's is the definition's (runner/again.py)."""
    def rule(c) -> bool:
        from runner import again, in_words
        return again.AGAIN[entry](c, c.flat(c.o)) == "" and in_words.OWN[entry, "igraph"](c, c.flat(c.t)) == in_words.STALE
    rule.__name__ = name
    return both(rule)


pair_at_its_old_place = _pair_at_its_old_place("pair_at_its_old_place", "walktrap")
pair_at_its_old_place_two_steps = _pair_at_its_old_place("pair_at_its_old_place_two_steps", "walktrap_steps2")
pair_at_its_old_place_weighted = _pair_at_its_old_place("pair_at_its_old_place_weighted", "walktrap_weighted")
pair_at_its_old_place_groups = _pair_at_its_old_place("pair_at_its_old_place_groups", "walktrap_membership")
pair_at_its_old_place_two_groups = _pair_at_its_old_place("pair_at_its_old_place_two_groups", "walktrap_cut2")


def _levels_of_every_run(c, weighted, steps) -> list | None:
    """The levels of Walktrap that the choice under F010 cannot change, those before the first pair of least delta sigma that
    holds a group made by a merge: [(merges made, modularity)]. No run's best level lies below any of them."""
    run = _walktrap_run(c, weighted, steps)
    if run is None or not c.ties:
        return None
    forced = sum(1 for _ in itertools.takewhile(lambda m: max(m) < c.n, run[0]))
    return [_level_quality(c, level, weighted) for level in run[1][:forced + 1]]


def _level_quality(c, level, weighted) -> float:
    at = {v: i for i, g in enumerate(level) for v in g}
    inside, strength, total = [], [0.0] * len(level), 0.0
    for u, v, w in c.ties:
        w = w if weighted else 1.0
        total += w
        strength[at[u]] += w
        strength[at[v]] += w
        if at[u] == at[v]:
            inside.append(w)
    return math.fsum(inside) / total - math.fsum(x * x for x in strength) / (4 * total * total)


def _queue_not_searched_out(name, entry, weighted, steps):
    def rule(c) -> bool:
        from runner import again, in_words
        v = c.flat(c.t)
        if len(v) != 1 or not -0.5 <= v[0] <= 1 - 1 / c.n:
            return False
        least = _levels_of_every_run(c, weighted, steps)
        if least is None or v[0] < max(least) - 1e-12:
            return False
        if not weighted and abs((x := v[0] * 4 * len(c.ties) ** 2) - round(x)) > 1e-3:
            return False                                    # with ties of weight 1, a whole number of 1 / 4 m^2
        return in_words.OWN[entry, "igraph"](c, v) is None and again.AGAIN[entry](c, c.flat(c.o)) == ""
    rule.__name__ = name
    rule.__doc__ = """Walktrap: the other side's value is the definition's, the tool's no run of the published method, and whether a run
    with igraph's fault F010 gives it the search does not decide: where many pairs may stand at an old place the runs are too many
    to list, and networks of more than 200 nodes are not searched (runner/in_words.py TRIES, LARGE). The tool's value is then held to
    what every run must have: at least the modularity of each level before the first pair that the fault can move, at most
    1 - 1 / n, and without weights a whole number of 1 / 4 m^2."""
    return cause(rule)


queue_not_searched_out = _queue_not_searched_out("queue_not_searched_out", "walktrap_weighted", True, 4)
queue_not_searched_out_plain = _queue_not_searched_out("queue_not_searched_out_plain", "walktrap", False, 4)
queue_not_searched_out_two_steps = _queue_not_searched_out("queue_not_searched_out_two_steps", "walktrap_steps2", False, 2)


def walktrap_span(n: int, directed: bool, edges) -> float:
    """What the other keys of O60 allow, 0.5, whatever the network: the cause holds both values, this says no more."""
    return 0.5


def _from_the_first(labels) -> list:
    """The labels of a partition numbered in the order in which the nodes show them."""
    seen: dict = {}
    return [seen.setdefault(x, float(len(seen))) for x in labels]


@cause
def two_groups_of_another_run(c) -> bool:
    """Walktrap cut at two groups: the other side has those of the published rule; the tool has two groups, each held
    together by ties, that keep together what every run under F010 joins: the merges before the first pair of least
    delta sigma that holds a group made by a merge. Which pairs the tool passes over is not known, so the groups of its
    run are not computed."""
    right = _walktrap_run(c, False)
    if right is None or len(right[0]) != c.n - 1 or len(c.t) != c.n:
        return False
    label: dict = {}
    for i, g in enumerate(sorted(right[1][-2], key=min)):
        label.update(dict.fromkeys(g, float(i)))
    t, o = _from_the_first(c.flat(c.t)), _from_the_first(c.flat(c.o))       # the entry compares partitions: igraph's groups are 1 and 2
    if o != [label[v] for v in range(c.n)] or t == o or len(set(t)) != 2:
        return False
    reach = c.reach([e for e in c.ties if t[e[0]] == t[e[1]]], False)
    forced = itertools.takewhile(lambda m: max(m) < c.n, right[0])
    return all(len(reach[t.index(x)]) == t.count(x) for x in (0.0, 1.0)) and all(t[a] == t[b] for a, b in forced)


def _groups_named(names) -> set[frozenset]:
    groups = defaultdict(set)
    for v, x in enumerate(names):
        groups[x].add(v)
    return {frozenset(g) for g in groups.values()}


@both
def groups_of_another_run(c) -> bool:
    """The groups of Walktrap's best level: the other side has those of the published rule (runner/again.py), and whether a run
    under F010 gives the tool's the search does not decide (runner/in_words.py). The tool's are held to what every run's have:
    each group held together by ties; the merges that no choice of igraph's can change made, as far as there are that many; and
    a modularity no lower than that of any level that every run passes."""
    from runner import again, in_words
    if len(c.t) != c.n or len(c.o) != c.n:
        return False
    run, least = _walktrap_run(c, False), _levels_of_every_run(c, False, 4)
    if run is None or least is None:
        return False
    names = {*c.flat(c.t)}
    if names not in ({float(i) for i in range(len(names))}, {float(i + 1) for i in range(len(names))}):
        return False                                    # igraph numbers its groups one after another
    t = _from_the_first(c.flat(c.t))
    made = run[0][:min(len(least) - 1, c.n - len(set(t)))]
    reach = c.reach([e for e in c.ties if t[e[0]] == t[e[1]]], False)
    groups: dict = {}
    for v, x in enumerate(t):
        groups.setdefault(x, []).append(v)
    if any(len(reach[g[0]]) != len(g) for g in groups.values()) or any(t[a] != t[b] for a, b in made) \
            or _level_quality(c, list(groups.values()), False) < max(least) - 1e-12:
        return False
    if in_words.OWN["walktrap_membership", "igraph"](c, c.flat(c.t)) is not None:
        return False
    said = again.AGAIN["walktrap_membership"](c, c.flat(c.o))
    if said is None:                                        # a network too large for it: the first best level of the run worked out here
        quality = [_level_quality(c, level, False) for level in run[1]]
        best = run[1][next(i for i, q in enumerate(quality) if q >= max(quality) - 1e-12)]
        said = "" if {frozenset(g) for g in best} == _groups_named(c.flat(c.o)) else "another division"
    return said == ""


def _descend(loss, x) -> float:
    """The local minimum of `loss` (its value and its gradient) that Broyden, Fletcher, Goldfarb and Shanno's method finds from x."""
    import numpy as np
    f, g = loss(x)
    h, still = np.eye(len(x)), 0
    while abs(g).max() > 1e-10 and still < 5:           # or five steps that gain nothing
        step = -h @ g
        if step @ g >= 0:
            h, step = np.eye(len(x)), -g
        t = 1.0
        while (now := loss(x + t * step))[0] > f + 1e-4 * t * (step @ g) and t > 1e-14:
            t /= 2
        if t <= 1e-14:
            break
        s, y = t * step, now[1] - g
        still = still + 1 if f - now[0] <= 1e-13 else 0
        x, f, g = x + s, now[0], now[1]
        if (sy := s @ y) > 1e-300:
            hy = h @ y
            h += np.outer(s, s) * ((sy + y @ hy) / sy ** 2) - (np.outer(hy, s) + np.outer(s, hy)) / sy
    return float(f)


@cause
def best_level_of_another_run(c) -> bool:
    """The largest modularity along the merges of Walktrap with weights: the other side has that of the published rule. The
    tool's is another run's (F010); which pairs it passes over is not known, so its value is held to the key's size alone."""
    right = _walktrap_run(c, True)
    if right is None or all(max(m) < c.n for m in right[0]):       # no pair with a group made by a merge
        return False
    strength, total = [0.0] * c.n, 0.0
    for u, v, w in c.edges:
        strength[u] += w
        strength[v] += w
        total += w
    best = -math.inf
    for level in right[1]:
        at = {v: i for i, g in enumerate(level) for v in g}
        inside = math.fsum(w for u, v, w in c.edges if at[u] == at[v])
        best = max(best, inside / total - math.fsum(math.fsum(strength[v] for v in g) ** 2 for g in level) / (4 * total * total))
    return len(c.t) == len(c.o) == 1 and _is(c, [best], c.o) and not _is(c, [best])


def howard_slack(n: int, directed: bool, edges) -> float:
    """How far Boost's cycle mean by Howard's policy iteration may lie from the right one. Its search
    (boost/graph/howard_cycle_ratio.hpp, try_improve_policy) changes the arc of a node only where that improves the
    node's distance d by more than mcr_float::epsilon(), 0.005. When it ends with the mean r, every arc has
    d(u) - 0.005 <= w(u, v) - r + d(v). Summed over the L arcs of the best cycle the distances cancel and leave
    L r - 0.005 L <= the cycle's weight: r is at most 0.005 above its mean, whatever the scale of the weights."""
    return 0.005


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


def potential_digits(n: int, directed: bool, edges) -> float:
    """What rounding leaves of a current-flow betweenness without weights, computed from node potentials in double
    precision. A potential is as large as the largest resistance R between two nodes, so it is held to u R, and the
    current through an edge is a difference of two; the measure, a mean of currents, was never further than 5.3 u R from
    the exact one on paths, cycles, stars and random trees of 20 to 600 nodes (their values counted without a solver).
    The nodes of a path in random order leave more, for each potential is a sum along the path: 2.0 u R at 50 nodes, 5.9 at
    200, 18 at 400, 22 at 600, 41 at 1,300 and 44 at 2,517, at most 0.045 n. So n / 10 u R, and 6 u R below 60 nodes; 0 where no
    such value exists. On a tree R is its longest path, at any size."""
    import numpy as np
    pairs = {(min(int(u), int(v)), max(int(u), int(v))) for u, v, _w in edges if u != v}
    if directed or n < 3 or not pairs:
        return 0.0
    share = max(6.0, n / 10) * 2.0 ** -53
    if (tree := _tree_order(n, sorted(pairs))) is not None:
        above, order = tree
        deep, longest = [0] * n, 0
        for v in order[:0:-1]:
            longest = max(longest, deep[above[v]] + deep[v] + 1)
            deep[above[v]] = max(deep[above[v]], deep[v] + 1)
        return share * longest
    if n > 2000:
        return 0.0
    lap = np.zeros((n, n))
    for u, v in pairs:
        lap[u, v] = lap[v, u] = -1.0
    np.fill_diagonal(lap, -lap.sum(axis=1))
    if not np.linalg.eigvalsh(lap)[1] > n * 1e-13:
        return 0.0
    y = np.linalg.inv(lap + 1.0 / n)
    d = np.diag(y)
    return share * float((d[:, None] + d[None, :] - 2 * y).max())


def potential_digits_pairs(n: int, directed: bool, edges) -> float:
    """potential_digits for a sum over the n (n - 1) / 2 pairs of nodes instead of their mean. On paths, stars and random
    trees of 20 to 427 nodes, whose edges carry k (n - k) / 2 exactly, NetworkX's error was at most 1.5 u R a pair, and on
    the shuffled paths there half the nodes'."""
    return potential_digits(n, directed, edges) * n * (n - 1) / 2


def sna_load_gap(n: int, directed: bool, edges) -> float:
    """The most that sna's rule for loads on lengths (_sna_load) moves a node of this very network, with the nine digits to
    which the cause holds either side."""
    tool, right = _both_loads(n, directed, tuple((int(u), int(v), float(w)) for u, v, w in edges))
    if tool is None or right is None:
        return 0.0
    return max((abs(x - y) + 1e-9 * (2 + abs(x) + abs(y)) for x, y in zip(tool, right)), default=0.0)


def shifted_weight_digits(n: int, directed: bool, edges) -> float:
    """What NetworkX's shift of the weights can cost a branching (F270), u = 2^-53, x = 2 (max - min) + 1 + max |w| no less
    than any number met on the way, k <= n - 1 arcs. It replaces w by m = 2 max - min + 1 - w (one rounding, for both ways
    use the same rounded 2 max - min + 1) or by w - min + 1 - (min - max) (three), so m is off by at most 3 u x.
    Edmonds' algorithm then lowers the weights of the arcs into a circuit it contracts by a difference, two
    roundings; a branching has at most one arc into the contracted node, so each of the at most n - 1 contractions
    moves the weight of any branching by at most 2 u x and the one chosen is within 4 u x of the best. The weights are
    shifted back, three roundings again. The best under weights each off by e weighs within k e of the best, so the value
    returned lies within (3 + 4 + 3) (n - 1) u x of the right one."""
    ws = [w for *_e, w in edges]
    if n < 2 or not ws or not all(map(math.isfinite, ws)):
        return 0.0
    return 10 * (n - 1) * 2.0 ** -53 * (2 * (max(ws) - min(ws)) + 1 + max(map(abs, ws)))


def tied_division_spread(n: int, directed: bool, edges) -> float:
    """The distance between the largest and the least modularity that runs of Girvan and Newman's division end at, by
    which of the edges that tie is removed (_divisions); 0, no bound, where the runs are too many to follow."""
    runs = _divisions(n, tuple(sorted({(min(u, v), max(u, v)) for u, v, _w in edges if u != v})), 0)
    best = [q for q, _p in runs or ()]
    return float(max(best) - min(best)) * (1 + 1e-9) if best else 0.0


def group_number_span(n: int, directed: bool, edges) -> float:
    """The most by which the numbers of groups of two divisions of n nodes can differ, n - 1 (their qualities differ
    by less than 1.5). It says no more than that: for a key whose cause judges every row of both samples."""
    return float(max(n - 1, 2))


def zero_length_paths_through(n: int, directed: bool, edges) -> float:
    """How far the count of zero_length_edges_one_way lies from the share of the listed paths that pass a node; 0 where the
    paths are too many to list."""
    c = Case(n, edges, directed, [], [])
    far = [abs(x - y) for x, y in zip(_settled_first(c), _on_simple_paths(c, False) or [])]
    return (1 + 1e-9) * max(far, default=0.0)


def zero_length_paths(n: int, directed: bool, edges) -> float:
    """How far Brandes's count with lengths 0 lies from the share of the listed paths (zero_length_edges_both_ways);
    0 where the paths are too many to list."""
    c = Case(n, edges, directed, [], [])
    listed = _on_simple_paths(c)
    far = [abs(x - y) for x, y in zip(_path_betweenness(c, True, True), listed or [])]
    return (1 + 1e-9) * max(far, default=0.0)


def trophic_digits(n: int, directed: bool, edges) -> float:
    """The rounding of the trophic levels 1 + N 1, N = (I - P)^-1 with P the diet shares of the nodes that are fed. A
    double-precision inverse is that of M + E, M = I - P, ||E|| <= t ||M|| with t = n u, and the shares carry that much
    already, a sum of at most n weights in each: twice t. So the level of node i moves by at most ||row i of N|| 2 t
    ||M|| ||N 1|| / (1 - 2 t ||M|| ||N||), and the sum of its row rounds by n u of it. 0, no
    bound, where that divisor is not above 1/2 and where the equations have no solution."""
    import numpy as np
    from fuzz import compare
    a = np.zeros((n, n))
    for u, v, w in edges:
        a[v, u] += w
    fed = a.sum(axis=1) > 0
    if not directed or (a < 0).any() or not fed.any():
        return 0.0
    m = np.eye(int(fed.sum())) - (a / np.where(fed, a.sum(axis=1), 1.0)[:, None])[np.ix_(fed, fed)]
    try:
        inv = np.linalg.inv(m)
    except np.linalg.LinAlgError:
        return 0.0
    level, t = inv.sum(axis=1), 2 * compare.tau(n)
    norm, back = float(np.linalg.norm(m, 2)), float(np.linalg.norm(inv, 2))
    if t * norm * back >= 0.5:
        return 0.0
    return float((np.linalg.norm(inv, axis=1) * t * norm * np.linalg.norm(level) / (1 - t * norm * back)
                  + compare.tau(n) * np.abs(level)).max())


def kemeny_grounded_digits(n: int, directed: bool, edges) -> float:
    """What graph-tool's Kemeny constant of a connected network may lose in double precision. Its documentation gives the
    method: K = d' R d / (2 sum d), taken from the diagonal and the row sums of C, the inverse of the Laplacian with one
    node removed, so K = sum_i d_i C_ii - d' C d / sum d, two numbers that can be far larger than K. The node removed is
    the first: on 400 numberings of a path of 7 nodes with weights 1 and 1e9 its error is 0 in every numbering that puts
    an end of the heavy edge first, and never where another node is first (measured, the source not read).

    The factors of the matrix M that is left satisfy M + E with |E| <= g |L| |D| |L'|, at most g (|m_ij| + 2 sqrt(m_ii
    m_jj)) an element, g = 4 n u for the factors, the solves and the sums of weights on the diagonal; C moves by C E C and
    K by the sum over i, j of E_ij times (C diag(d) C - (C d)(C d)' / sum d)_ij, over 1 - ||E C|| for the higher orders; the
    two sums round by g of their size. Where ||E C|| is not below 1/2, or this worst case is more than MOST_LOST of K and would excuse
    any answer (64 in 100 of K, on 11 nodes whose weights span fourteen powers of ten, where the method loses 7 in 10,000), what the
    method loses, measured (lost_in_doubles), but 0, no bound, on a network with a self-loop."""
    import numpy as np
    if directed or n < 2:
        return 0.0
    a = np.zeros((n, n))
    for u, v, w in edges:                   # a loop twice in the degree, as graph-tool documents
        a[u, v] += w
        a[v, u] += w
    d = a.sum(axis=1)
    m = (np.diag(d) - a)[1:, 1:]
    if (a < 0).any() or not (np.diag(m) > 0).all():
        return 0.0
    try:
        c = np.linalg.inv(m)
    except np.linalg.LinAlgError:
        return 0.0
    g = 4 * n * 2.0 ** -53
    e = g * (np.abs(m) + 2 * np.sqrt(np.outer(np.diag(m), np.diag(m))))
    lost = float(np.linalg.norm(e @ np.abs(c), 2))
    measured = lambda: 0.0 if any(u == v for u, v, _w in edges) else lost_in_doubles("kemeny_grounded", n, directed, edges)  # noqa: E731
    if not lost < 0.5:
        return measured()
    r = d[1:]
    rows = c @ r
    moved = np.abs(c @ (r[:, None] * c) - np.outer(rows, rows) / d.sum())
    each, all_ = float(r @ np.diag(c)), float(r @ rows) / float(d.sum())
    bound = float((e * moved).sum()) / (1 - lost) + g * (each + all_)
    return bound if bound <= MOST_LOST * (each - all_) else measured()


def smallest_tie_digits(n: int, directed: bool, edges) -> float:
    """keyplayer's fragmentation of a network of lengths is 1 - w x, w the smallest length and x the mean of the inverse
    distances (F012), a number of double precision at most 1: a spacing of u. The script takes x = (1 - f) / w from
    it, which carries that spacing divided by w."""
    ties = [w for u, v, w in edges if u != v and w > 0]
    return 2.0 ** -53 / min(ties) if ties else 0.0


def _katz_system(n, directed, edges, fraction):
    """(M, x): M = alpha A^T of the entry (alpha the fraction over the leading eigenvalue, or itself where that is 0), x
    = 1 + M 1 + M^2 1 + ..., whose terms are not negative: every element to its last digits. None with a negative weight."""
    import numpy as np
    a = np.zeros((n, n))
    for u, v, w in edges:
        a[v, u] += w
        if not directed and u != v:
            a[u, v] += w
    if n == 0 or (a < 0).any() or not np.isfinite(a).all():
        return None
    from runner import perron
    top = perron.root(a.T)
    if top is None:
        return None
    m = a * (fraction / top if top > 0 else fraction)
    x = term = np.ones(n)
    for _ in range(100_000):
        term = m @ term
        x = x + term
        if (term <= 2.0 ** -60 * x).all():
            return m, x
    return None


def _katz_digits(fraction):
    def bound(n: int, directed: bool, edges) -> float:
        """How far x of (I - M) x = 1, scaled to length 1, may lie from the right one when it comes from an elimination.
        That solves (I - M + E) x' = 1, |E| <= n u |L| |U| element by element (one rounding a term
        of each sum that makes the factors), so x' - x is
        at most (I - M)^-1 |E| x, and (I - M)^-1 = 1 + M + M^2 + ... has no negative element: it takes the row
        sums of the same series."""
        import numpy as np
        got = _katz_system(n, directed, edges, fraction)
        if got is None:
            return 0.0
        m, x = got
        lu, low = np.eye(n) - m, np.zeros((n, n))
        rows = np.arange(n)
        for k in range(n):                      # elimination with partial pivoting
            q = k + int(np.argmax(abs(lu[k:, k])))
            lu[[k, q]], low[[k, q]], rows[[k, q]] = lu[[q, k]], low[[q, k]], rows[[q, k]]
            low[k, k] = 1.0
            if lu[k, k] == 0:
                return 0.0
            low[k + 1:, k] = lu[k + 1:, k] / lu[k, k]
            lu[k + 1:] -= np.outer(low[k + 1:, k], lu[k])
        e = np.zeros(n)
        e[rows] = n * 2.0 ** -53 * (abs(low) @ (abs(np.triu(lu)) @ x))
        moved = term = e
        for _ in range(100_000):
            term = m @ term
            moved = moved + term
            if (term <= 2.0 ** -30 * moved).all():
                break
        size = float(np.linalg.norm(x))
        return float((moved / size + x / size * float(np.linalg.norm(moved)) / size).max())
    return bound


def leading_parts_spread(n: int, directed: bool, edges) -> float:
    """How far two leading eigenvectors of a network read undirected can lie apart when both have a largest element
    of 1, one has nothing below 0 and the other no sum below 0. x = sum of w_j p_j over the parts that share the
    eigenvalue (_leading_parts), w_j <= 1, and sum of w_j s_j >= 0 with s_j the sum of p_j: w_j is at least minus the
    other parts' sums over its own. 0 where one part has the eigenvalue alone."""
    parts = _leading_parts(Case(n, edges, directed, [], []))[2]
    if len(parts) < 2:
        return 0.0
    sums = [float(x.sum()) for x in parts]
    return max(1 + (sum(sums) - s) / s for s in sums)


def leading_parts_spread_unit(n: int, directed: bool, edges) -> float:
    """How far two unit vectors of the space of the parts that share the leading eigenvalue can lie apart at a node, a loop
    once: the parts' unit vectors p_j have no node in common, so an element is at most the largest of theirs."""
    import numpy as np
    parts = _leading_parts(Case(n, edges, directed, [], []), 1)[2]
    return 2 * max(float((x / np.linalg.norm(x)).max()) for x in parts) if len(parts) > 1 else 0.0


# ------------------------------------------------------------ sums and searches of the hosted fuzz of seed 20270213777

def _upper_tail(total: int, p: Fraction, w: int):
    """P(X >= w), X ~ Binomial(total, p), in 80 digits, summed from whichever end has at most 10,000 terms (from w upward
    until the terms no longer count); None where neither has."""
    with localcontext() as ctx:
        ctx.prec = 80
        q = Decimal((1 - p).numerator) / Decimal((1 - p).denominator)
        r = Decimal(p.numerator) / Decimal(p.denominator)

        def run(k, x, y, stop):          # the terms of k, k + 1, ... successes of probability x, y = 1 - x
            t = Decimal(1)
            for j in range(k):
                t = t * (total - j) / (j + 1) * x
            t, s = t * (y.ln() * (total - k)).exp(), Decimal(0)
            while k <= stop and t > s * Decimal(10) ** -30:
                s, t, k = s + t, t * (total - k) / (k + 1) * x / y, k + 1
            return s
        if w <= 0:
            return Decimal(1)
        if w > total:
            return Decimal(0)
        if p >= 1 or p <= 0:
            return Decimal(int(p >= 1))
        if total - w <= 10_000:
            t = s = (r.ln() * total).exp()
            for j in range(1, total - w + 1):
                t = t * (total - j + 1) / j * q / r
                s += t
            return s
        if w <= 10_000 and total * p < 5_000:
            if w < total * p:                # the lower end, whose terms rise
                t = s = (q.ln() * total).exp()
                for j in range(1, w):
                    t = t * (total - j + 1) / j * r / q
                    s += t
                return 1 - s
            return run(w, r, q, min(total, w + 10_000))
        return None


@both
def weights_above_2_53(c) -> bool:
    """The marginal likelihood filter of a digraph of whole-number weights that add up to more than 2^53, where doubles no longer hold
    every whole number. The other side is P(X >= w), X ~ Binomial(T, s_u s_v / T^2), from exact sums. The tool's is the same
    formula in doubles: T and the strengths added in doubles, the probability s_u s_v / T^2 rounded, and P(X > w - 1) with
    w - 1 rounded, which from 2^53 on can be w itself."""
    if not c.directed or len(c.t) != len(c.edges) or len(c.o) != len(c.t) or len({e[:2] for e in c.edges}) < len(c.edges) \
            or any(w <= 0 or w != int(w) or u == v for u, v, w in c.edges) or sum(int(w) for *_e, w in c.edges) <= 2 ** 53:
        return False
    total, whole = 0.0, sum(int(w) for *_e, w in c.edges)
    out, into, out_, into_ = [0.0] * c.n, [0.0] * c.n, [0] * c.n, [0] * c.n
    for u, v, w in c.edges:
        total, out[u], into[v], out_[u], into_[v] = total + w, out[u] + w, into[v] + w, out_[u] + int(w), into_[v] + int(w)
    apart = False
    for (u, v, w), a, b in zip(c.edges, c.flat(c.t), c.flat(c.o)):
        right = _upper_tail(whole, Fraction(out_[u] * into_[v], whole ** 2), int(w))
        ways = {_upper_tail(int(total), Fraction(p), int(w - 1.0) + 1)
                for p in (out[u] * into[v] / total ** 2, out[u] / total * (into[v] / total)) if p < 1}
        if right is None or None in ways or not abs(b - float(right)) <= 1e-9 * float(right) + 1e-14 \
                or not any(abs(a - float(x)) <= 1e-9 * float(x) + 1e-14 for x in ways):
            return False
        apart |= abs(a - b) > 1e-9 * max(a, b) + 1e-14
    return apart


def _summable(c) -> bool:
    """One number on each side, weights above 0, and a network on which the lengths of all pairs are found in about a minute."""
    return len(c.flat(c.t)) == len(c.flat(c.o)) == 1 and 1 < c.n <= 2500 and c.n * len(c.edges) <= 60_000_000 \
        and all(0 < w < math.inf for *_e, w in c.edges)


def _lengths_from_each(c, first, length=lambda w: w):
    """Every length from every node along the ties, the nearest first, `first` added to each while it is built."""
    near: list = [[] for _ in range(c.n)]
    for u, v, w in c.ties:
        near[u].append((v, length(w)))
        if not c.directed:
            near[v].append((u, length(w)))
    for s in range(c.n):
        done, heap = set(), [(first, s)]
        while heap:
            d, x = heapq.heappop(heap)
            if x in done:
                continue
            done.add(x)
            if x != s:
                yield d - first
            for y, w in near[x]:
                if y not in done:
                    heapq.heappush(heap, (d + w, y))


def _one_sum(c, one, right) -> bool:
    """The other side is `right` to the rounding of n sums of n terms, the tool `one` to a few units of its last place, and the two are
    further apart than that rounding."""
    t, o, u = c.flat(c.t)[0], c.flat(c.o)[0], 2.0 ** -53
    return abs(o - right) <= 4 * (c.n + 3) * u * right and abs(t - one) <= 4 * u * right and abs(t - o) > 8 * (c.n + 3) * u * right


@both
def reciprocals_in_one_sum(c) -> bool:
    """The mean of 1/d over all ordered pairs of a network with weights above 0, 0 where no path leads. The other side has it to the
    rounding of a sum of n lengths and of n sums of n terms. The tool adds the terms into one double, node after node and
    for each the nearest first, and keeps 1 + d for a length d: with many equal terms the rounding of each addition goes
    the same way, and over n (n - 1) of them it adds up. Its value is that sum, run here, over n (n - 1)."""
    if not _summable(c):
        return False
    one = 0.0
    for d in _lengths_from_each(c, 1.0):
        if d <= 0:
            return False
        one += 1 / d
    pairs = c.n * (c.n - 1)
    return _one_sum(c, one / pairs, math.fsum(1 / d for d in _lengths_from_each(c, 0.0)) / pairs)


@both
def lengths_in_one_sum(c) -> bool:
    """The mean length over the ordered pairs that a path joins, a tie of weight w 1 / w long. As reciprocals_in_one_sum: the tool adds
    the lengths into one double, node after node, and its value is that sum, run here, over their number."""
    if not _summable(c):
        return False
    one, lengths = 0.0, list(_lengths_from_each(c, 0.0, lambda w: 1 / w))
    for d in lengths:
        one += d
    return bool(lengths) and _one_sum(c, one / len(lengths), math.fsum(lengths) / len(lengths))


@per_graph
def _ends_of_a_search(c, as_defined=False) -> list[float]:
    """The correlations of the ties with c_i c_j at which a search ends from each of 200 random starts, on a network with a tied and
    an untied pair; `as_defined`: from the 31 starts of the definition (continuous_cp of harness/oracles/groups_definition_oracle.py), an
    arc and its reverse two numbers."""
    import numpy as np
    i, j = np.triu_indices(c.n, 1)
    a = np.zeros((c.n, c.n))
    for u, v, _w in c.ties:
        a[u, v] = 1
        if not (as_defined and c.directed):
            a[v, u] = 1
    off, y = a[~np.eye(c.n, dtype=bool)], (a + a.T)[i, j]           # c_i c_j is one number for both arcs of a pair: their sum counts
    y = (y - y.mean()) / (math.sqrt(2) * np.linalg.norm(off - off.mean()))

    def loss(x):
        z = x * x
        p = z[i] * z[j]
        p = p - p.mean()
        size = np.linalg.norm(p)
        if size <= 1e-300:
            return 0.0, np.zeros(c.n)
        r = float(p @ y) / size
        g = np.zeros((c.n, c.n))
        g[i, j] = (y - r * p / size) / size
        return -r, -2 * x * ((g + g.T) @ z)
    if not as_defined:
        rng = np.random.default_rng(1)
        return [-_descend(loss, rng.random(c.n)) for _ in range(200)]
    rng, ties = np.random.default_rng(12345), a.sum(axis=0) + a.sum(axis=1) + 1
    return [-_descend(loss, x) for x in [np.sqrt(ties / np.linalg.norm(ties)), *(rng.uniform(0.05, 1.0, c.n) for _ in range(30))]]


@both
def stopped_at_a_lesser_maximum(c) -> bool:
    """The largest correlation of the ties, an arc and its reverse two numbers, with c_i c_j, c at least 0. The other side has the largest at
    which searches from the definition's starts end, and the tool the end of others of them: a maximum of its neighbourhood alone. Both
    ends are found here again, to 1e-9 and 1e-8. The greater can have a small basin: 5 of 2,650 starts on a network of 54 nodes, 7 of 72 on
    one of 124. At most 130 nodes, beyond which stats has no value (size_limit of its manifest entry), some pairs tied and some not."""
    t, o, tied = c.flat(c.t), c.flat(c.o), {(u, v) if c.directed else (min(u, v), max(u, v)) for u, v, _w in c.ties}
    if len(t) != 1 or len(o) != 1 or not 2 < c.n <= 130 or not 0 < t[0] < o[0] <= 1 or not 0 < len(tied) < c.n * (c.n - 1) // (2 - c.directed):
        return False
    ends = _ends_of_a_search(c, True)
    return abs(max(ends) - o[0]) <= 1e-9 and any(abs(x - t[0]) <= 1e-8 for x in ends)


@both
def missed_one_dominating_node(c) -> bool:
    """The largest correlation of the ties with c_i c_j, c at least 0, where it is a limit: one node's c grows past all others, and
    the products are the pairs of that node. With its k ties fitted and its other pairs at 0 that is the correlation of the
    m ties among N pairs with those k, sqrt(k (N - m) / (m (N - k))), largest for the node of most ties. The other side has
    it. The tool ended at a lesser value where a search from random starts ends as well: a maximum of its neighbourhood, found here again to
    1e-8, and no start of 200 finds one above the other side's. Undirected, no node of ties to all, at most 60 nodes."""
    t, o = c.flat(c.t), c.flat(c.o)
    if c.directed or len(t) != 1 or len(o) != 1 or not 2 < c.n <= 60 or not 0 < t[0] < o[0]:
        return False
    ties = _simple(c)
    big, m = c.n * (c.n - 1) // 2, len(ties)
    k = max(Counter(x for e in ties for x in e).values(), default=0)
    if not 0 < m < big or k == c.n - 1 or abs(o[0] - math.sqrt(k * (big - m) / (m * (big - k)))) > 1e-9:
        return False
    ends = _ends_of_a_search(c)
    return max(ends) <= o[0] + 1e-9 and any(abs(x - t[0]) <= 1e-8 for x in ends)


# `within = {derived = NAME}`: the largest error of one side, computed from the graph alone
def centralization_of_an_iteration(n: int, directed: bool, edges) -> float:
    """What a power iteration that ends once a step is below 1e-15 (the epsilon that graph-tool is given) may leave on the eigenvector
    centralization (fuzz/compare.py, eigenvector_centralization with power_tol); 0 where no bound follows."""
    from fuzz import compare
    got = compare.conditioned_bound("eigenvector_centralization", n, edges, directed, {}, power_tol=1e-15)
    return got[0] if got else 0.0


def degree_span(n: int, directed: bool, edges) -> float:
    """The span of the degrees, one of which every cut-off is."""
    values = _degrees(Case(n, edges, directed, [], []))
    return float(values[-1] - values[0]) if values else 0.0


DERIVED = {"degree_span": degree_span, "leading_vector_top": leading_vector_top, "paths_listed_again": paths_listed_again,
           "communicability_rounding": communicability_rounding,
           # graph-tool's readings: an undirected self-loop twice (harness/manifest/readings.yaml, *_as_graphtool)
           "communicability_rounding_loops_twice": lambda n, d, edges: communicability_rounding(n, d, edges, 2.0),
           "modularity_matrix_digits_loops_twice": lambda n, d, edges: _digits_lost("modularity_matrix", "gm_modularity")(
               n, d, [e for e in edges for _ in range(1 if d or e[0] != e[1] else 2)]),
           "chained_root": chained_root, "leading_parts_spread": leading_parts_spread,
           "runaway_likelihood": runaway_likelihood, "near_pair_centralization": near_pair_centralization, "flows_in_rounding": flows_in_rounding,
           "leading_parts_spread_unit": leading_parts_spread_unit, "howard_slack": howard_slack,
           "zero_length_paths": zero_length_paths, "zero_length_paths_through": zero_length_paths_through,
           "tied_division_spread": tied_division_spread, "group_number_span": group_number_span,
           "shifted_weight_digits": shifted_weight_digits, "sna_load_gap": sna_load_gap,
           "loop_current_gap": loop_current_gap,
           "current_flow_digits": _digits_lost("current_flow", "cx_current_flow", "current_flow"),
           "current_flow_closeness_digits": _digits_lost("closeness", "cx_current_flow_closeness", "closeness"),
           "information_digits": information_digits,
           "information_digits_of_a_tree": information_digits_of_a_tree,
           "resistance_digits": _digits_lost("resistance", "cx_resistance", "resistance"),
           "resistance_digits_grounded": _digits_lost("resistance", "cx_resistance", "resistance_grounded"),
           "inverted_zero_digits": inverted_zero_digits,
           "centralization_of_an_iteration": centralization_of_an_iteration,
           "effective_resistance_digits": _digits_lost("kirchhoff", "cx_effective_resistance", "kirchhoff"),
           "effective_resistance_digits_grounded": _digits_lost("kirchhoff", "cx_effective_resistance", "kirchhoff_grounded"),
           "loop_digits": lambda n, d, edges: max(_loop_digits(n, d, edges), default=0.0),
           "newman_strength_digits": newman_strength_digits,
           "inverted_zero_edge_digits": _inverted_tree_digits(False), "inverted_zero_pair_digits": _inverted_tree_digits(True),
           "tree_edge_digits": _tree_digits(False), "tree_pair_digits": _tree_digits(True),
           "modularity_matrix_digits": _digits_lost("modularity_matrix", "gm_modularity"),
           "unit_information_digits": unit_information_digits, "walktrap_span": walktrap_span, "loops_in_one_pass": loops_in_one_pass, "walk_stop_digits": walk_stop_digits, "potential_digits": potential_digits, "potential_digits_pairs": potential_digits_pairs,
           "trophic_digits": trophic_digits,
           "smallest_tie_digits": smallest_tie_digits, "kemeny_grounded_digits": kemeny_grounded_digits,
           "katz_digits_050": _katz_digits(0.5), "katz_digits_080": _katz_digits(0.8),
           "infinite_length_tally": infinite_length_tally(False),
           "infinite_length_tally_edges": infinite_length_tally(True),
           "kemeny_digits": _digits_lost("kemeny", "cx_kemeny", "kemeny"),
           "communicability_leak": communicability_leak, "second_order_digits_loops_lost": second_order_digits_loops_lost,
           "second_order_digits": _digits_lost("second_order", "cx_second_order", "second_order")}


WHOLE = ":whole"             # after a name of DERIVED: the bound also where the comparison itself allows for the rounding


@lru_cache(maxsize=256)
def _derived(name: str, n: int, directed: bool, edges: tuple) -> float:
    whole = name.endswith(WHOLE)
    f = DERIVED[name.removesuffix(WHOLE)]
    return (getattr(f, "whole", f) if whole else f)(n, directed, edges)


# the bounds that say how far the two values can lie apart, not how far one of them lies from the right one
APART = ("degree_span", "near_pair_centralization", "leading_parts_spread", "leading_parts_spread_unit", "tied_division_spread", "group_number_span", "infinite_length_tally",
         "infinite_length_tally_edges", "leading_vector_top")


def derived(name: str, n: int, edges, directed: bool) -> float:
    """The bound DERIVED[name] gives on the graph, computed once a graph."""
    return _derived(name, n, directed, tuple(edges))


# ------------------------------------------------------------ the prominent group

@per_graph
def _geodesics(c, weighted):
    """(distances, numbers of shortest paths) between all nodes, a pair tied once (by its lightest tie)."""
    import numpy as np
    d, paths = np.full((c.n, c.n), math.inf), np.zeros((c.n, c.n))
    ties: dict = {}
    for u, v, w in c.ties:
        for a, b in ((u, v),) if c.directed else ((u, v), (v, u)):
            ties[a, b] = min(ties.get((a, b), math.inf), Fraction(w) if weighted else 1)
    adj: list[list] = [[] for _ in range(c.n)]
    for (a, b), w in ties.items():
        adj[a].append((b, w))
    exact = []
    for s in range(c.n):
        far, count, heap, done = {s: 0}, {s: 1}, [(0, s)], set()
        while heap:
            x, v = heapq.heappop(heap)
            if v in done:
                continue
            done.add(v)
            for y, w in adj[v]:
                if y not in far or x + w < far[y]:
                    far[y], count[y] = x + w, count[v]
                    heapq.heappush(heap, (x + w, y))
                elif x + w == far[y]:
                    count[y] += count[v]
        exact.append(far)
        for t in far:
            d[s, t], paths[s, t] = far[t], count[t]
    on = np.zeros((c.n, c.n, c.n), dtype=bool)          # on[v, s, t]: v on a shortest path from s to t
    for s in range(c.n):
        for v in exact[s]:
            for t in exact[v]:
                on[v, s, t] = exact[s][v] + exact[v][t] == exact[s][t]
    return d, paths, on


def _group_share(c, group, weighted, ends):
    """The sum over the ordered pairs s != t of the share of shortest paths through the group; the pairs with an end in it
    count whole (`ends`) or not at all."""
    import numpy as np
    _d, paths, on = _geodesics(c, weighted)
    through = np.zeros((c.n, c.n))
    for size in range(1, len(group) + 1):               # the chains of members a path passes in turn, by inclusion-exclusion
        for chain in itertools.permutations(group, size):
            part = np.where(on[chain[0]], np.outer(paths[:, chain[0]], np.ones(c.n)), 0)
            for a, b in zip(chain, chain[1:]):
                part = np.where(on[b] & on[a][:, b][:, None], part * paths[a, b], 0)
            through += (-1) ** (size - 1) * part * paths[chain[-1]][None, :]
    held = [v for v in range(c.n) if v in group]
    share = np.where(paths > 0, through / np.where(paths > 0, paths, 1), 0.0)
    share[held, :] = share[:, held] = 0.0
    total = share.sum() - share.trace()
    return total + sum(paths[s, t] > 0 and s != t and (s in group or t in group) for s in range(c.n) for t in range(c.n)) * ends


def _greedy_by_networkx(c, k, named=None):
    """(group, betweenness without ends, tied) of NetworkX's greedy prominent group on a digraph, None where it stops (a member
    that does not reach exactly the nodes that reach it, F290). Its update of the path betweenness (_heuristic) skips a
    pair (x, y) unless paths lead x -> y, x -> member and member -> y, where the terms it needs also ask for the other
    directions (F115); the next member is the node with the largest share left by that update, the highest number among
    equals. `named`: the group to follow instead, None where a member of it is not a largest one. Third, whether two
    nodes were ever equal: NetworkX's sums decide such a tie by their last bits."""
    import numpy as np
    d, paths, on = _geodesics(c, False)
    share = np.divide(1.0, paths, out=np.zeros_like(paths), where=paths > 0)
    add = np.zeros((c.n, c.n))                          # add[s, v]: the share of the paths from s that pass v or end there
    for v in range(c.n):
        part = np.where(on[v], paths[:, v][:, None] * paths[v][None, :] * share, 0.0)
        np.fill_diagonal(part, 0.0)
        add[:, v] = part.sum(1)
        add[v, v] = (paths[v] > 0).sum() - 1
    between = np.array([((paths[:, x][:, None] * paths[x][None, :] * share * add) * on[x]).sum(0) for x in range(c.n)])
    total, count, group, tied = 0.0, paths, [], False
    others = np.ones(c.n, dtype=bool)
    for i in range(k):
        left = np.where(others, np.diag(between), -np.inf)
        top = [v for v in range(c.n) if left[v] >= left.max() - 1e-9]
        a, tied = top[-1] if named is None else named[i], tied or len(top) > 1
        if a not in top or ((paths[a] > 0) != (paths[:, a] > 0)).any():
            return None
        total += between[a, a]
        with np.errstate(divide="ignore", invalid="ignore"):
            whole = (count != 0) & (count[:, a] != 0)[:, None] & (count[a] != 0)[None, :]
            col, row = count[:, a][:, None], count[a][None, :]
            xvy = np.where(whole & (d == d[:, a][:, None] + d[a][None, :]), col * row / count, 0)
            xyv = np.where(whole & (d[:, a][:, None] == d + d[:, a][None, :]), count * count[:, a][None, :] / col, 0)
            vxy = np.where(whole & (d[a][None, :] == d[a][:, None] + d), count[a][:, None] * count / row, 0)
        less = between * xvy
        off = np.arange(c.n) != a
        less += between[:, a][:, None] * xyv * off[None, :] + between[a][None, :] * vxy * off[:, None]
        between, count = between - less, count * (1 - xvy)
        others[a] = False
        group.append(a)
    ends = sum(1 if x in group else 2 for a in group for x in range(c.n) if x != a and paths[a, x] > 0)
    return group, total - ends, tied


def _greedy(c, k):
    """(group, betweenness without ends) of the greedy search, the ends counted while it searches; None at a tie."""
    group: list = []
    for _ in range(k):
        got = sorted(((_group_share(c, group + [v], False, True), v) for v in range(c.n) if v not in group), reverse=True)
        if len(got) > 1 and got[0][0] - got[1][0] <= 1e-9:
            return None
        group.append(got[0][1])
    return group, _group_share(c, group, False, False)


@cause
def group_updated_twice(c) -> bool:
    """The greedy prominent group on a digraph: the other side has the greedy group and its betweenness, the tool what
    NetworkX's update of the path betweenness makes of both (_greedy_by_networkx, F115): the value, and from the second
    member on the group, can be another. The tool's number is the one computed here, rounded to two decimals."""
    t, o = c.flat(c.t), c.flat(c.o)
    k = len(o) - 1
    if not c.directed or k < 1 or c.n < k + 2 or len(t) != k + 1 or not all(x in range(c.n) for x in t[1:] + o[1:]):
        return False
    if any(v not in range(c.n) for v in t[1:]):
        return False
    div = (c.n - k) * (c.n - k - 1)
    named, true = _greedy_by_networkx(c, k, [int(v) for v in t[1:]]), _greedy(c, k)
    return named is not None and true is not None and true[0] == o[1:] \
        and abs(t[0] - named[1] / div) <= 0.005 + 1e-9 and abs(o[0] - true[1] / div) <= 1e-9


def _events(c) -> list[tuple[int, int]]:
    """(sender, receiver) of the events that the event entries make of a network's edges, the k-th of them at time k + 1, as the
    entries' own description says (harness/derived/rem.py): a loop makes none; edge e happens 1 + (7 e + 3) mod 3 times, the j-th time
    from its second end to its first where (5 e + 3 j) mod 4 = 3; and all are put in the order of (131 e + 71 j + 17) 2654435761 mod 2^32."""
    out = []
    for e, (u, v, _w) in enumerate(c.edges):
        if u != v:
            out += [((131 * e + 71 * j + 17) * 2654435761 % 2 ** 32, e, j, *((v, u) if (5 * e + 3 * j) % 4 == 3 else (u, v)))
                    for j in range(1 + (7 * e + 3) % 3)]
    return [x[3:] for x in sorted(out)]


def _shared_senders(n, events, age) -> list[tuple[int, int, int]]:
    """For each event s -> r, of the pairs (a, b) of two nodes the number of other nodes that sent to both a and b before it, `age` time
    units back at most (None: ever): that of (s, r), the sum over all pairs, and the sum of the squares."""
    import numpy as np
    sent, shared = np.zeros((n, n), dtype=np.int64), np.zeros((n, n), dtype=np.int64)
    total = squares = 0
    last, out = {}, []

    def turn(h, a, by):
        nonlocal total, squares
        to = np.flatnonzero(sent[h])
        to = to[to != a]
        old = shared[a, to]
        total += 2 * by * len(to)
        squares += 2 * int((2 * by * old + 1).sum())
        shared[a, to] += by
        shared[to, a] += by
        sent[h, a] = by > 0
    for t, (s, r) in enumerate(events):
        if age is not None and t - 1 - age >= 0 and last[events[t - 1 - age]] == t - 1 - age:
            turn(*events[t - 1 - age], -1)
        out.append((int(shared[s, r]), total, squares))
        if not sent[s, r]:
            turn(s, r, 1)
        last[s, r] = t
    return out


@both
def old_events_forgotten(c) -> bool:
    """The nodes that sent to both of two nodes, whenever they did: weights that halve every 5 time units stay above 0. The tool counts an
    event only while the double of 2^(-(t - 1 - t_e) / 5) is above 0, for 5,376 time units (F107); the other side counts all."""
    age = 5 * 1075 + 1          # t - 1 - t_e of the first that is lost: 2^-1074 is the least double, and what lies below 2^-1075 rounds to 0
    events = _events(c)
    if c.n > 200 or not age < len(events) <= 100_000 or len(c.t) != len(events) or len(c.o) != len(events):
        return False
    right, short = _shared_senders(c.n, events, None), _shared_senders(c.n, events, age)
    return right != short and all(len(x) == len(y) == 3 and all(map(c.same, x, y)) for x, y in [*zip(c.o, right), *zip(c.t, short)])
