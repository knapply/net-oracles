"""Girvan and Newman's division (2002, 2004) where its answer is a choice.

The division removes the edge of largest betweenness, computes it again and goes on until no edge is left; the
answer is the partition into components, along the way, of highest modularity. Two choices are left open:

- which edge goes where several have exactly the largest betweenness. Girvan and Newman (cond-mat/0210146) remove one
  of them at random, so every order is a run of the method, and two runs can end at other partitions and at another
  modularity. NetworkX takes the first in its own order, igraph one by its own rule, the definition the first by node.
- which partition is taken where several of one run have exactly the highest modularity. No paper says.

An answer is therefore right exactly when some run has it: a partition that is one of highest modularity of the run
(output membership), the highest modularity of a run (no output named), or the first partition of k groups of a run
(fn girvan_newman_cut). Nothing else passes: not a partition of a run that has a higher one before or after, nor one that
no run passes, whatever its modularity.

`Runs.settle` looks for such a run and removes one tied edge after the other, leaving out every step that no run to
this answer has: a removal that divides a group of the partition asked for, a modularity above its own. Betweenness and
modularity are fractions, so equal means equal. The network is read as simple and without weights, as the entries read
it. The search ends undecided after MAX_STATES networks or MAX_WORK; the answer is then neither right nor wrong.
"""
from __future__ import annotations

import json
import os
from collections import Counter
from fractions import Fraction

KIND = "girvan_newman"
FUNCTIONS = ("girvan_newman", "girvan_newman_cut")
MAX_STATES = 20_000               # networks looked at in one search
MAX_WORK = 3_000_000              # edges times nodes, summed over the components whose betweenness is computed: seconds
CLOSE = 1e-9                      # a modularity in double precision against the fraction


def labels(values) -> tuple[int, ...]:
    """A partition with every group named by the number of groups seen before it."""
    seen: dict = {}
    return tuple(seen.setdefault(x, len(seen)) for x in values)


def simple(edges) -> list[tuple[int, int]]:
    return sorted({(min(u, v), max(u, v)) for u, v in edges if u != v})


def modularity(n: int, edges, of) -> Fraction:
    """Newman and Girvan's (2004) of the partition `of` (a label per node), on simple edges."""
    m, tied = len(edges), {}
    for e in edges:
        for v in e:
            tied[of[v]] = tied.get(of[v], 0) + 1
    return Fraction(sum(of[u] == of[v] for u, v in edges), m) - sum(Fraction(x, 2 * m) ** 2 for x in tied.values())


def _split(edges) -> list[frozenset]:
    """The components of a set of edges, each the set of its edges."""
    adj: dict = {}
    for u, v in edges:
        adj.setdefault(u, []).append(v)
        adj.setdefault(v, []).append(u)
    seen, out = set(), []
    for s in sorted(adj):
        if s not in seen:
            part, todo = {s}, [s]
            while todo:
                for v in adj[todo.pop()]:
                    if v not in part:
                        part.add(v)
                        todo.append(v)
            seen |= part
            out.append(frozenset(e for e in edges if e[0] in part))
    return out


class TooLong(Exception):
    """The search reached its limit."""


class Runs:
    """The runs of the division on one network. A network along the way is the set of its components with an edge, each
    the set of its edges: betweenness is a component's own, so it is computed once for each."""

    def __init__(self, params: dict, n: int, edges, states: int = MAX_STATES, work: int = MAX_WORK):
        self.params, self.n, self.edges = params, n, simple(edges)
        self.max_states, self.max_work, self.work = states, work, 0
        self.charged: set = set()
        self.degree = [0] * n
        for e in self.edges:
            for v in e:
                self.degree[v] += 1
        self.start = frozenset(_split(self.edges))
        self.looked: dict = {}
        self.worth: dict = {}
        self.shapes: dict = {}
        self.forms: dict = {}
        self.cut = params["groups"] if params["fn"] == "girvan_newman_cut" else None

    def summary(self) -> str:
        return "edges of equal betweenness, or partitions of equal modularity, leave the division a choice"

    def look(self, part):
        """(largest betweenness, [the edges that have it]) of a component."""
        from runner.objects import edge_betweenness
        if part not in self.charged:            # also where an answer before this one has paid for it
            self.charged.add(part)
            self.work += len(part) * len({v for e in part for v in e})
            if self.work > self.max_work:
                raise TooLong
        if part not in self.looked:
            adj: dict = {}
            for u, v in part:
                adj.setdefault(u, set()).add(v)
                adj.setdefault(v, set()).add(u)
            eb = edge_betweenness(adj)
            most = max(eb.values())
            self.looked[part] = most, sorted(e for e in eb if eb[e] == most)
        return self.looked[part]

    def ties(self, state) -> list:
        """[(component, edge)]: the edges one of which goes next."""
        most = max(self.look(c)[0] for c in state)
        return sorted(((c, e) for c in state if self.look(c)[0] == most for e in self.look(c)[1]), key=lambda x: x[1])

    def of(self, state) -> tuple[int, ...]:
        """The partition into components."""
        name = list(range(self.n))
        for c in state:
            nodes = {v for e in c for v in e}
            for v in nodes:
                name[v] = min(nodes)
        return labels(name)

    def quality(self, state) -> int:
        """4 m^2 times the modularity of the partition into components (Newman and Girvan 2004)."""
        m, total, inside = len(self.edges), 0, set()
        for c in state:
            if c not in self.worth:
                nodes = {v for e in c for v in e}
                own = sum(u in nodes and v in nodes for u, v in self.edges)
                self.worth[c] = 4 * m * own - sum(self.degree[v] for v in nodes) ** 2, nodes
            total += self.worth[c][0]
            inside |= self.worth[c][1]
        return total - sum(d * d for v, d in enumerate(self.degree) if v not in inside)

    def shape(self, part):
        """A name that components share only where one is the other with its nodes renamed, their degrees in the network
        kept: a tree by its form from its centre, any other component by itself."""
        if part not in self.shapes:
            adj: dict = {}
            for u, v in part:
                adj.setdefault(u, []).append(v)
                adj.setdefault(v, []).append(u)
            self.shapes[part] = self._form(adj) if len(part) == len(adj) - 1 else part
        return self.shapes[part]

    def _form(self, adj) -> tuple:
        left, ends = {v: len(x) for v, x in adj.items()}, [v for v, x in adj.items() if len(x) == 1]
        order, inside = [], len(adj)
        while inside > 2:                # take off the leaves until the centre, one node or two, is left
            inside -= len(ends)
            order += ends
            gone, ends = ends, []
            for v in gone:
                left[v] = 0
                for w in adj[v]:
                    if left[w] > 0:
                        left[w] -= 1
                        if left[w] == 1:
                            ends.append(w)
        centre = [v for v in adj if v not in set(order)]
        form: dict = {}
        for v in order + centre:         # every number stands for (degree, the numbers of the branches)
            below = sorted(form[w] for w in adj[v] if w in form and not (v in centre and w in centre))
            form[v] = self.forms.setdefault((self.degree[v], tuple(below)), len(self.forms))
        return "tree", *sorted(form[v] for v in centre)

    def one(self) -> list[tuple[int, tuple[int, ...], bool]]:
        """(quality, partition, whether several edges tied) of each network of the entry's run: the first edge goes."""
        state, out = self.start, []
        while True:
            now = self.quality(state), self.of(state)
            if not state:
                return [*out, (*now, False)]
            due = self.ties(state)
            out.append((*now, len(due) > 1))
            c, e = due[0]
            state = (state - {c}) | frozenset(_split(c - {e}))

    def unique(self) -> bool:
        """Whether no choice is met: no tie and one partition of highest modularity."""
        run = self.one()
        top = max(q for q, _p, _t in run)
        return not any(t for _q, _p, t in run) and (self.cut is not None or len({p for q, p, _t in run if q == top}) == 1)

    def settle(self, values) -> tuple[bool | None, str]:
        """(True, "") where some run gives the answer, (False, why), or (None, why) where the search is too long."""
        self.work, self.charged = 0, set()      # each answer has the whole limit and no more, whichever came before
        flat = [v[0] if isinstance(v, tuple) and len(v) == 1 else v for v in values]
        scalar = self.cut is None and self.params.get("output") != "membership"
        if len(flat) != (1 if scalar else self.n) or any(isinstance(v, tuple) or v != v or abs(v) == float("inf") for v in flat):
            return False, "not one modularity" if scalar else "not one label a node"
        whole = 4 * len(self.edges) ** 2
        want = low = high = None
        if scalar:
            low, high = ((Fraction(flat[0]) + x * Fraction(CLOSE)) * whole for x in (-1, 1))
        else:
            want = labels(flat)
            if self.cut is None:
                low = high = modularity(self.n, self.edges, want) * whole
        groups = self.cut and max(self.cut, len(set(self.of(self.start))))
        if self.cut and len(set(want)) != groups:
            return False, f"{len(set(want))} groups, not {groups}"

        def whole_groups(state) -> bool:
            """Whether each group of the partition asked for lies in one component."""
            return want is None or len(set(zip(want, self.of(state)))) == len(set(want))

        def there(state) -> bool:
            return low <= self.quality(state) <= high if want is None else self.of(state) == want
        if not whole_groups(self.start) or (self.cut is None and self.quality(self.start) > high):
            return False, "no run of the division gives it"
        def name(state, met):
            """(what tells a network from another in this search, met): once only modularity counts, networks that differ
            in the names of their nodes alone have the same runs ahead of them."""
            same = want is None or met
            return (tuple(sorted(Counter(map(self.shape, state)).items(), key=repr)) if same else state), met
        first = self.start, there(self.start)
        seen, todo = {name(*first)}, [first]
        try:
            while todo:
                state, met = todo.pop()
                if met and (self.cut or not state):
                    return True, ""
                if not state:
                    continue
                for c, e in reversed(self.ties(state)):
                    left = (state - {c}) | frozenset(_split(c - {e}))
                    if (not met and not whole_groups(left)) or (self.cut is None and self.quality(left) > high):
                        continue
                    now = left, met or there(left)
                    if name(*now) not in seen:
                        seen.add(name(*now))
                        todo.append(now)
                if len(seen) > self.max_states:
                    raise TooLong
        except TooLong:
            return None, "the runs of the division are too many to follow all of them here"
        return False, "no run of the division gives it, whichever of the tied edges goes first"


def of_graph(params: dict, n: int, edges, directed: bool, states: int = MAX_STATES, work: int = MAX_WORK) -> Runs | None:
    """The runs where the division meets a choice, or is too long to say, else None: then its answer is one."""
    if directed or params.get("fn") not in FUNCTIONS or not simple(edges):
        return None
    runs = Runs(params, n, edges, states, work)
    try:
        return None if runs.unique() else runs
    except TooLong:
        return runs


def check(runs: Runs, values) -> tuple[bool, str]:
    """(True, "") when `values` is the answer of some run. Undecided is no pass: `Runs.settle` tells it apart."""
    ok, why = runs.settle(values)
    return bool(ok), why


_CACHE: dict = {}


def read(fixture_dir, weights: bool = False) -> tuple[int, list, bool]:
    """(nodes, edges, directed) of a fixture directory (meta.json, edges.csv); with `weights` those in place of the edges."""
    from runner import hits_spectrum
    with open(os.path.join(fixture_dir, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    return int(meta["n"]), hits_spectrum.read_edges_csv(os.path.join(fixture_dir, "edges.csv"))[int(weights)], bool(meta["directed"])


def not_unique(params: dict, fixture_dir) -> Equals | None:
    """of_graph of a fixture directory."""
    from runner import hits_spectrum
    key = (hits_spectrum.contents(fixture_dir), json.dumps(params, sort_keys=True))
    if key not in _CACHE:
        n, edges, directed = read(fixture_dir)
        _CACHE[key] = of_graph(params, n, edges, directed)
    return _CACHE[key]
