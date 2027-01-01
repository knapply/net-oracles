"""Newman's leading-eigenvector division (Newman 2006) where it is not unique.

A group g is divided by the leading eigenvector u of its generalized modularity matrix B(g), and the
halves are divided again until no division raises the modularity. The method chooses s in {-1, +1}^g to
make u's as large as it can be: s_i = +1 where u_i > 0 and -1 where u_i < 0. A node with u_i = 0 adds
nothing to u's on either side, so every assignment of those nodes is a maximizer: that is the whole
freedom, node by node, and the two rules the papers of 2006 state for such a node (one side or the
other) are two of its members. A tool's rounding may take any of the others.

A partition is therefore an answer exactly when it is reached by such a sequence of divisions (`valid`),
and a modularity when it is that of such a partition (`values`). Nothing else passes: a node whose
component is not zero on the other side, a division left undone although every assignment of its zero
nodes raises the modularity, one made although it does not.

The method starts from the whole network. igraph's default starts from the connected components (fuzz.md,
C36; the oracle script tells it to start from one community), which is another procedure: its partition of a disconnected network is accepted only where Newman's
method reaches the same one, and a node without ties in a group of its own, which igraph's start gives,
is refused.

The arithmetic. The modularity of a group, and so the gain of a division, is exact (fractions). The
signs come from numpy's symmetric eigensolver. Where a component is below SMALL the vector is worked out
beyond double precision (`sharpened`), because the solver's rounding in a component that is zero lies on
either side of ZERO by the processor (3e-13 or 1.2e-12 on a path of 427 nodes). A component below ZERO of
the largest is then zero, one between ZERO and SMALL has no sign that a tool in double precision vouches
for, and an eigenvalue closer to the next than GAP has no determined vector; both leave the graph
`unresolved`, where this module answers nothing (the definition oracle declines by the same thresholds). An
eigenvalue below POSITIVE of the matrix's size is 0 only where the exact matrix has none above 0 (`semidefinite`): with strengths far
apart one can lie there, and its vector is not known to the solver.

Nodes without ties (a zero row of the adjacency matrix) have component zero in every division and
change no gain: they are set aside, and may end in any group that holds a node with ties.
"""
from __future__ import annotations

import json
import math
import os
from fractions import Fraction
from itertools import product

KIND = "leading_eigen"
ZERO, SMALL, GAP, POSITIVE = 1e-17, 1e-7, 1e-7, 1e-10
BITS = 160                        # of the fixed-point numbers of `sharpened`
MAX_NODES = 1000                  # beyond, the eigensolves and exact sums are too long for a judge (2 to 3 seconds on 913 nodes)
MAX_WORK = 20000                  # assignments tried on one graph


class Unresolved(Exception):
    """The freedom cannot be decided: a repeated eigenvalue, a component without a sign, too much work."""


def adjacency(n: int, edges, weights=None) -> list[list[Fraction]]:
    """The symmetric matrix modularity reads: parallel edges add, a loop of weight w counts 2w."""
    a = [[Fraction(0)] * n for _ in range(n)]
    for i, (s, t) in enumerate(edges):
        w = Fraction(1) if weights is None else Fraction(weights[i])
        a[s][t] += w
        a[t][s] += w
    return a


def sharpened(a, k, two_m, nodes, vals, vecs):
    """The leading eigenvector of B(g) for the group `nodes`, scaled to largest 1, right to about 1e-20: the eigensolver's
    `vecs` corrected by the residual (B - l) u, which is worked out in whole numbers of 2^-BITS from the exact entries.
    None where the corrections do not shrink. A step leaves about the last error times that of `vecs`."""
    import numpy as np
    one = 1 << BITS
    fixed = lambda x: int(x * one)                                       # noqa: E731
    row = [[(q, fixed(a[v][w])) for q, w in enumerate(nodes) if a[v][w]] for v in nodes]
    deg = [fixed(k[v]) for v in nodes]
    total, whole = fixed(two_m), sum(deg)
    # a group's own row sums of A - k k' / 2m are taken from the diagonal
    own = [sum(w for _q, w in r) - d * whole // total for r, d in zip(row, deg)]
    top = int(np.argmax(np.abs(vecs[:, -1])))
    u = [fixed(Fraction(float(x))) for x in vecs[:, -1] / vecs[top, -1]]
    apart = vals[-1] - vals[:-1]
    last = np.inf
    for _ in range(8):
        along = sum(d * x for d, x in zip(deg, u)) // total              # k'u / 2m
        bu = [(sum(w * u[q] for q, w in r) - d * along - o * x) >> BITS for r, d, o, x in zip(row, deg, own, u)]
        value = bu[top]                                                  # u[top] is 1, so B u there is the eigenvalue
        left = [y - (value * x >> BITS) for y, x in zip(bu, u)]
        size = max(map(abs, left))
        if not size:
            break
        step = vecs[:, :-1] @ ((vecs[:, :-1].T @ np.array([float(Fraction(x, size)) for x in left])) / apart)
        step -= step[top] * np.array([float(Fraction(x, one)) for x in u])
        now = float(np.abs(step).max()) * float(Fraction(size, one))
        u = [x + fixed(Fraction(float(y))) * size // one for x, y in zip(u, step)]
        if now < 1e-20:
            break
        if not now < last / 2:
            return None
        last = now
    else:
        return None
    return np.array([float(Fraction(x, one)) for x in u])


def semidefinite(rows, second, room) -> bool:
    """Whether the symmetric matrix of these exact rows, each of sum 0, has no eigenvalue above 0. 0 is one, of the constant
    vector: it is the largest where the solver's second largest lies below 0 by more than `room`, its error. Else
    by elimination on the diagonal in whole numbers of 2^-400 of the largest element."""
    if second < -room:
        return True
    most, one = max(abs(x) for r in rows for x in r), 1 << 400
    if not most:
        return True
    m = [[int(-x * one / most) for x in r] for r in rows]
    left, none = set(range(len(m))), 1 << 200
    while left:
        p = max(left, key=lambda i: m[i][i])
        if m[p][p] <= none or min(m[i][i] for i in left) < -none:
            return not any(abs(m[i][j]) > none for i in left for j in left)
        left.discard(p)
        for i in left:
            f = m[i][p]
            if f:
                for j in left:
                    m[i][j] -= f * m[p][j] // m[p][p]
    return True


class Divisions:
    """The divisions Newman's method can make on one undirected graph."""

    def __init__(self, n: int, edges, weights=None):
        import numpy as np
        if n > MAX_NODES:
            raise Unresolved(f"{n} nodes, over {MAX_NODES}")
        self.n = n
        self.a = adjacency(n, edges, weights)
        self.k = [sum(r) for r in self.a]
        self.two_m = sum(self.k)
        self.linked = [v for v in range(n) if any(self.a[v])]
        self.isolates = [v for v in range(n) if not any(self.a[v])]
        self.float = np.array([[float(x) for x in r] for r in self.a]).reshape(n, n)
        self._signs: dict = {}
        self._parts: dict = {}
        self._values: dict = {}
        self.work = 0
        self.least = 0.0            # a group whose leading eigenvalue lies below it is left whole: 0 in Newman's method

    def part(self, g: frozenset) -> Fraction:
        """What the group g adds to the modularity, exactly."""
        if g not in self._parts:
            inside = sum((self.a[i][j] for i in g for j in g), Fraction(0))
            deg = sum((self.k[i] for i in g), Fraction(0))
            self._parts[g] = inside / self.two_m - (deg / self.two_m) ** 2
        return self._parts[g]

    def matrix(self, nodes) -> list[list[Fraction]]:
        """B(g) of these nodes: A - k k' / 2m, its own row sums taken from the diagonal."""
        b = [[self.a[v][w] - self.k[v] * self.k[w] / self.two_m for w in nodes] for v in nodes]
        for i, r in enumerate(b):
            r[i] -= sum(r)
        return b

    def signs(self, g: frozenset):
        """(nodes of positive, of negative, of zero component), or None where B(g) has no positive
        eigenvalue and g is not divided."""
        import numpy as np
        if g in self._signs:
            return self._signs[g]
        out, nodes = None, sorted(g)
        if len(nodes) > 1:
            k = np.array([float(self.k[v]) for v in nodes])
            b, by_chance = self.float[np.ix_(nodes, nodes)], np.outer(k, k) / float(self.two_m)
            terms = np.abs(b) + np.abs(by_chance)           # their rounding is all there is of B(g) where it cancels
            b = b - by_chance
            b -= np.diag(b.sum(axis=1))
            scale = np.abs(b).sum() / len(nodes)
            vals, vecs = np.linalg.eigh(b)
            low = max(POSITIVE * scale, 1e-13 * terms.sum() / len(nodes))
            if vals[-1] <= low and (not self.least or vals[-1] >= self.least) and not semidefinite(
                    self.matrix(nodes), vals[-2], 1e-13 * float(terms.sum(axis=1).max())):
                raise Unresolved(f"the leading eigenvalue of a group of {len(nodes)} nodes is above 0 by too little")
            if vals[-1] > low and vals[-1] >= self.least:
                # the solver's vector is off by about the rounding of the terms over the gap: 1e-7 at the most here
                if vals[-1] - vals[-2] < max(GAP * scale, 1e-9 * terms.sum() / len(nodes)):
                    raise Unresolved(f"the leading eigenvalue of a group of {len(nodes)} nodes is repeated")
                u = vecs[:, -1] / np.abs(vecs[:, -1]).max()
                if np.abs(u).min() < SMALL:
                    u = sharpened(self.a, self.k, self.two_m, nodes, vals, vecs)
                    if u is None:
                        raise Unresolved(f"the eigenvector of a group of {len(nodes)} nodes is not found beyond double precision")
                if np.any((np.abs(u) >= ZERO) & (np.abs(u) < SMALL)):
                    raise Unresolved(f"a component of a group of {len(nodes)} nodes is too small for its sign")
                out = tuple(frozenset(v for v, x in zip(nodes, u) if keep(x)) for keep in
                            (lambda x: x >= ZERO, lambda x: x <= -ZERO, lambda x: abs(x) < ZERO))
        self._signs[g] = out
        return out

    def assignments(self, plus, minus, blocks):
        """Every division that puts each of `blocks` (sets of zero nodes) whole on either side."""
        for sides in product((0, 1), repeat=len(blocks)):
            self.work += 1
            if self.work > MAX_WORK:
                raise Unresolved(f"more than {MAX_WORK} assignments of nodes of zero component")
            p, m = set(plus), set(minus)
            for b, side in zip(blocks, sides):
                (m if side else p).update(b)
            yield frozenset(p), frozenset(m)

    def raises(self, p, m) -> bool:
        return self.part(p) + self.part(m) > self.part(p | m)

    # ---- partitions

    def valid(self, labels) -> tuple[bool, str]:
        """(True, "") when the partition `labels` (one label a node) is one the method can end in."""
        if len(labels) != self.n:
            return False, f"{len(labels)} labels for {self.n} nodes"
        if any(x != x for x in labels):
            return False, "a node without a label"
        if not self.linked or self.two_m <= 0:
            raise Unresolved("no ties, or total weight not positive")
        held = {labels[v] for v in self.linked}
        for v in self.isolates:
            if labels[v] not in held:
                return False, f"node {v}, without ties, is in no group with a node of the network"
        self.work = 0                    # each answer has the whole limit, whichever came before
        return self._valid(frozenset(self.linked), labels)

    def _valid(self, g, labels):
        classes: dict = {}
        for v in g:
            classes.setdefault(labels[v], set()).add(v)
        signs = self.signs(g)
        if signs is None:
            if len(classes) == 1:
                return True, ""
            return False, f"a group of {len(g)} nodes without a positive eigenvalue is divided"
        plus, minus, zero = signs
        if len(classes) == 1:
            if any(not self.raises(p, m) for p, m in self.assignments(plus, minus, [{v} for v in sorted(zero)])):
                return True, ""
            return False, f"a group of {len(g)} nodes is left whole, and its division raises the modularity"
        free, p0, m0 = [], set(plus), set(minus)
        for c in classes.values():
            if c & plus and c & minus:
                return False, (f"nodes {min(c & plus)} and {min(c & minus)} are together, with components of "
                               "opposite sign")
            if c & plus:
                p0 |= c
            elif c & minus:
                m0 |= c
            else:
                free.append(c)
        why, undecided = "", None
        for p, m in self.assignments(p0, m0, free):
            if not self.raises(p, m):
                why = why or f"a group of {len(g)} nodes is divided although that does not raise the modularity"
                continue
            try:
                for half in (p, m):
                    ok, w = self._valid(half, labels)
                    if not ok:
                        why = w
                        break
                else:
                    return True, ""
            except Unresolved as e:
                undecided = e
        if undecided is not None:
            raise undecided
        return False, why

    # ---- modularities

    def values(self) -> list[Fraction]:
        """The modularity of every partition the method can end in, exact, in increasing order."""
        if not self.linked or self.two_m <= 0:
            raise Unresolved("no ties, or total weight not positive")
        return sorted(self._reach(frozenset(self.linked)))

    def _reach(self, g) -> set:
        if g not in self._values:
            signs = self.signs(g)
            if signs is None:
                self._values[g] = {self.part(g)}
            else:
                out: set = set()
                plus, minus, zero = signs
                for p, m in self.assignments(plus, minus, [{v} for v in sorted(zero)]):
                    if not self.raises(p, m):
                        out.add(self.part(g))
                        continue
                    a, b = self._reach(p), self._reach(m)
                    self.work += len(a) * len(b)
                    if self.work > MAX_WORK:
                        raise Unresolved(f"more than {MAX_WORK} partitions to score")
                    out |= {x + y for x in a for y in b}
                self._values[g] = out
        return self._values[g]

    def free(self) -> bool:
        """Whether some node has component zero in a division the method can reach. The walk is over
        every reachable group; Unresolved where one of them has no determined division."""
        if not self.linked or self.two_m <= 0:
            return False
        if self.isolates and self.signs(frozenset(self.linked)) is not None:
            return True
        todo, seen = [frozenset(self.linked)], set()
        while todo:
            g = todo.pop()
            if g in seen:
                continue
            seen.add(g)
            signs = self.signs(g)
            if signs is None:
                continue
            if signs[2]:
                return True
            if self.raises(signs[0], signs[1]):
                todo += [signs[0], signs[1]]
        return False

    def summary(self) -> str:
        return "a node of component zero in the leading eigenvector may go to either side"


def check(div: Divisions, params: dict, values, rel: float, abs_: float) -> tuple[bool, str]:
    """(True, "") when `values` (the entry's output: a partition, or its modularity) is an answer of the
    method on the graph: a partition by `valid`, a modularity within the tolerance of one of `values()`."""
    flat = [v[0] if isinstance(v, tuple) and len(v) == 1 else v for v in values]
    if any(isinstance(v, tuple) for v in flat):
        return False, "not one value a line"
    if params.get("output") == "membership":
        try:
            return div.valid(flat)
        except Unresolved as e:
            return False, f"not decided: {e}"
    if len(flat) != 1:
        return False, f"{len(flat)} values for one modularity"
    q = float(flat[0])
    can = [float(x) for x in div.values()]
    if any(q == x or abs(q - x) <= abs_ + rel * max(abs(q), abs(x)) < math.inf for x in can):
        return True, ""
    return False, f"modularity {q!r} is of none of the {len(can)} values the method can end in"


def of_graph(params: dict, n: int, edges, weights, directed: bool) -> Divisions | None:
    """The graph's Divisions where the entry's value is not unique, else None (unique, or not decided:
    the value is then compared as any other)."""
    if directed or n < 2:
        return None
    try:
        div = Divisions(n, edges, weights if params.get("weighted") else None)
        if not div.free():
            return None
        if params.get("output") != "membership" and len(div.values()) < 2:
            return None
        return div
    except Unresolved:
        return None


_CACHE: dict = {}


def not_unique(params: dict, fixture_dir) -> Divisions | None:
    """of_graph of a fixture directory (meta.json, edges.csv)."""
    from runner import hits_spectrum
    key = (hits_spectrum.contents(fixture_dir), json.dumps(params, sort_keys=True))
    if key not in _CACHE:
        with open(os.path.join(fixture_dir, "meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
        edges, weights = hits_spectrum.read_edges_csv(os.path.join(fixture_dir, "edges.csv"))
        _CACHE[key] = of_graph(params, int(meta["n"]), edges, weights, bool(meta["directed"]))
    return _CACHE[key]
