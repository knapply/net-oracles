#!/usr/bin/env python3
"""Definition oracle for NetworkX's approximation package. The approximate
values are heuristics, defined by their procedures and tie rules, which the
manifest states: White and Newman's greedy node-independent paths (node and
local connectivity), Vazirani's greedy weighted dominating set, Bar-Yehuda
and Even's local ratio vertex cover, the minimum fill-in elimination ordering
and Greedy++ densest subgraphs, each written here from its published
description and stated tie rules, apart from NetworkX's code (no NetworkX
import). The clique size bound is the clique number where the greedy is exact
by construction, and the validity entries hold by construction. The Ramsey
recursions, the minimum-degree decomposition and the seeded procedures follow
Python's set order or NetworkX's draws and have no value here (see the
manifest). Inputs and encodings: manifest/approximation.yaml.

    python3 oracles/approximation_definition_oracle.py
"""

from __future__ import annotations

import heapq
import itertools
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, NA  # noqa: E402
import forced  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "approximation"
MEASURES = {}


def measure(name):
    def wrap(f):
        MEASURES[name] = f
        return f
    return wrap


def simple_adjacency(fx):
    """Neighbour sets of the simple undirected graph (loops dropped, parallel
    edges merged)."""
    adj = {v: set() for v in range(fx.n)}
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    return adj


class Graph:
    """Successor and predecessor lists in node order and NetworkX's degree
    (a loop counted twice; out- plus in-degree in a digraph)."""

    def __init__(self, fx, simple=True):
        self.directed = fx.directed and not simple
        self.succ = {v: [] for v in range(fx.n)}
        self.pred = {v: [] for v in range(fx.n)} if self.directed else self.succ
        if self.directed:
            for a, b in sorted(set(zip(fx.src, fx.tgt))):
                self.succ[a].append(b)
                self.pred[b].append(a)
            self.degree = {v: len(self.succ[v]) + len(self.pred[v]) for v in self.succ}
        else:
            pairs = {(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt) if a != b or not simple}
            for a, b in sorted(pairs):
                self.succ[a].append(b)
                if a != b:
                    self.succ[b].append(a)
            for v in self.succ:
                self.succ[v].sort()
            self.degree = {v: len(self.succ[v]) + (v in self.succ[v]) for v in self.succ}

    def neighbours(self, v):
        return self.pred[v] + self.succ[v] if self.directed else self.succ[v]

    def connected(self):
        if not self.succ:
            return True
        seen, stack = {0}, [0]
        while stack:
            x = stack.pop()
            for y in self.neighbours(x):
                if y not in seen:
                    seen.add(y)
                    stack.append(y)
        return len(seen) == len(self.succ)


def meeting_path(g, s, t, removed):
    """A shortest s-t path avoiding the removed nodes, found by two
    breadth-first searches that alternate a level at a time, the search from s
    first: each level scans its nodes in the order they were reached and
    their successors (predecessors, from t) in node order, and the first node
    reached from both sides joins the two halves. None when there is none."""
    back = {s: None}
    ahead = {t: None}
    fronts = ([s], [t])
    level = 0
    while fronts[0] and fronts[1]:
        side = level % 2
        level += 1
        reached, nbrs = (back, g.succ) if side == 0 else (ahead, g.pred)
        other = ahead if side == 0 else back
        grown = []
        for x in fronts[side]:
            for y in nbrs[x]:
                if y in removed:
                    continue
                if y not in reached:
                    reached[y] = x
                    grown.append(y)
                if y in other:
                    path, z = [], y
                    while z is not None:
                        path.append(z)
                        z = back[z]
                    path.reverse()
                    z = ahead[y]
                    while z is not None:
                        path.append(z)
                        z = ahead[z]
                    return path
        fronts = (grown, fronts[1]) if side == 0 else (fronts[0], grown)
    return None


def disjoint_paths(g, s, t, cutoff=None):
    """White and Newman's (2001) greedy count of node-independent s-t paths:
    take a shortest path (meeting_path), remove its nodes (s and t too: later
    paths meet in between), repeat; at most min(out-degree of s, in-degree of
    t) (NetworkX's degrees in an undirected graph) and at most the cutoff."""
    bound = min(len(g.succ[s]), len(g.pred[t])) if g.directed else min(g.degree[s], g.degree[t])
    if cutoff is not None:
        bound = min(bound, cutoff)
    k, removed = 0, set()
    while k < bound:
        path = meeting_path(g, s, t, removed)
        if path is None:
            break
        removed |= set(path)
        k += 1
    return k


def greedy_connectivity(g, start):
    """0 if disconnected (weakly, in a digraph); else from the bound `start`
    the least greedy count over the pivot v (least NetworkX degree, first in
    node order) and each node not adjacent to it, and over each pair of its
    neighbours not adjacent (ordered pairs in a digraph), each count capped
    by the running bound. The least over all pairs does not depend on the
    order they are taken in."""
    if not g.connected():
        return 0
    v = min(g.succ, key=lambda u: (g.degree[u], u))
    k = start(g, v)
    near = g.neighbours(v)
    for w in sorted(set(g.succ) - set(near) - {v}):
        k = min(k, disjoint_paths(g, v, w, k))
    for i, x in enumerate(near):
        for j, y in enumerate(near):
            if (i < j or (g.directed and i != j)) and x != y and y not in g.succ[x]:
                k = min(k, disjoint_paths(g, x, y, k))
    return k


@measure("ap_node_connectivity")
def _nc(fx, e):
    """The greedy approximation on the simple undirected graph, from the
    least degree."""
    return [greedy_connectivity(Graph(fx), lambda g, v: g.degree[v])] if fx.n else None


@measure("ap_node_connectivity_any")
def _nc_any(fx, e):
    """The same procedure on the fixture as given (direction and loops kept,
    parallel edges merged), from the least loop-free degree (least of out-
    and in-degree in a digraph, a bound on the node connectivity: the
    `simple` start) or from NetworkX's least degree (`networkx`)."""
    if fx.n == 0:
        return None
    g = Graph(fx, simple=False)
    if e.get("start", "simple") == "networkx":
        return [greedy_connectivity(g, lambda g, v: g.degree[v])]

    def loop_free(g, v):
        def lf(nbrs, u):
            return sum(1 for w in nbrs[u] if w != u)
        if g.directed:
            return min(min(lf(g.succ, u), lf(g.pred, u)) for u in g.succ)
        return min(lf(g.succ, u) for u in g.succ)

    return [greedy_connectivity(g, loop_free)]


@measure("ap_local_connectivity")
def _lc(fx, e):
    """The greedy count from 0 to n - 1, then from n - 1 to 1 capped at 2, on the
    simple undirected graph."""
    if fx.n < 3:
        raise unit.Refused("fewer than three nodes: a source would be its own target")
    g = Graph(fx)
    return [disjoint_paths(g, 0, fx.n - 1), disjoint_paths(g, fx.n - 1, 1, 2)]


@measure("ap_vertex_cover")
def _vc(fx, e):
    """Bar-Yehuda and Even's (1985) local ratio with node weights v mod 4 + 1:
    the edges (u < v) in lexicographic order; an edge not yet covered takes
    the end of smaller residual weight (u on ties) into the cover and lowers
    the other end's residual weight by it. Sorted."""
    adj = simple_adjacency(fx)
    left = {v: v % 4 + 1 for v in adj}
    cover = set()
    for u in sorted(adj):
        for v in sorted(w for w in adj[u] if w > u):
            if u in cover or v in cover:
                continue
            if left[u] <= left[v]:
                cover.add(u)
                left[v] -= left[u]
            else:
                cover.add(v)
                left[u] -= left[v]
    return sorted(cover)


@measure("ap_dominating_set")
def _ds(fx, e):
    """Vazirani's (2001) greedy weighted dominating set with node weights
    v mod 3: repeatedly take the node, not yet taken, whose closed
    neighbourhood costs least per node it newly covers (exactly, as a
    fraction; the first in node order on ties; when none covers a new node,
    the first left), until every node is covered. Sorted."""
    adj = simple_adjacency(fx)
    uncovered = set(adj)
    left = {v: adj[v] | {v} for v in adj}
    taken = []
    while uncovered:
        best = None
        for v in sorted(left):
            k = len(left[v] & uncovered)
            if k and (best is None or Fraction(v % 3, k) < best[0]):
                best = (Fraction(v % 3, k), v)
        v = min(left) if best is None else best[1]
        taken.append(v)
        uncovered -= left.pop(v)
    return sorted(taken)


def eliminate(adj, pick):
    """Elimination game: remove the node `pick` names, joining its neighbours
    into a clique, until it names none. The bags: what is left, then each
    eliminated node with its neighbours at elimination, last eliminated
    first. Returns the width (largest bag less one) and the distinct bags."""
    adj = {v: set(w) for v, w in adj.items()}
    stack = []
    v = pick(adj)
    while v is not None:
        nbrs = adj.pop(v)
        for a in nbrs:
            adj[a] |= nbrs - {a}
            adj[a].discard(v)
        stack.append(nbrs | {v})
        v = pick(adj)
    bags = [frozenset(adj)]
    for bag in reversed(stack):
        if frozenset(bag) not in bags:
            bags.append(frozenset(bag))
    return max(len(b) for b in bags) - 1, bags


def least_fill_in(adj):
    """The node whose neighbours miss the fewest edges among themselves, ties
    to the smaller degree and then the first in node order; none when what is
    left is a clique."""
    if not adj:
        return None
    order = sorted(adj, key=lambda v: (len(adj[v]), v))
    if len(adj[order[0]]) == len(adj) - 1:
        return None
    best = None
    for v in order:
        fill = sum(1 for a in adj[v] for b in adj[v] if a < b and b not in adj[a])
        if best is None or fill < best[0]:
            best = (fill, v)
    return best[1]


@measure("ap_treewidth")
def _tw(fx, e):
    """The minimum fill-in elimination ordering (Bodlaender and Koster 2010)
    on the simple graph: (width, number of distinct bags)."""
    w, bags = eliminate(simple_adjacency(fx), least_fill_in)
    return [(w, len(bags))]


@measure("ap_densest")
def _dn(fx, e):
    """Greedy++ (Boob et al. 2020), two passes: each pass peels the node of
    least load plus current degree (the first queued on ties, a node queued
    again when its value falls), adding its current degree to its load; the
    best density m / n seen over both passes (floating point, as the ratio is
    taken) and the size of the first node set reaching it. (0.0, 0) without
    edges."""
    adj = simple_adjacency(fx)
    m = sum(len(a) for a in adj.values()) // 2
    if m == 0:
        return [(0.0, 0)]
    load = {v: 0 for v in adj}
    best, size = 0.0, 0
    for _ in range(2):
        queue, value, ticket = [], {}, itertools.count()
        degree = {v: len(adj[v]) for v in adj}
        for v in adj:
            value[v] = load[v] + degree[v]
            heapq.heappush(queue, (value[v], next(ticket), v))
        left, edges = set(adj), m
        while left:
            if edges / len(left) > best:
                best, size = edges / len(left), len(left)
            while True:
                val, _, v = heapq.heappop(queue)
                if value.get(v) == val:
                    break
            del value[v]
            load[v] += degree[v]
            for w in sorted(adj[v]):
                if w in left and w != v:
                    degree[w] -= 1
                    edges -= 1
                    value[w] = load[w] + degree[w]
                    heapq.heappush(queue, (value[w], next(ticket), w))
            left.discard(v)
    return [(best, size)]


@measure("ap_large_clique_size")
def _lcs(fx, e):
    """The heuristic grows cliques greedily; on graphs whose largest clique
    is found from its first node (complete graphs, stars, paths, and
    triangle unions) it equals the clique number, computed here by
    enumeration."""
    adj = {v: set() for v in range(fx.n)}
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    best = 0

    def grow(c, cand):
        nonlocal best
        best = max(best, len(c))
        for w in sorted(cand):
            if w > (c[-1] if c else -1):
                grow(c + [w], cand & adj[w])

    grow([], set(range(fx.n)))
    return [best]


@measure("ap_clique_removal_valid")
def _clique_removal_valid(fx, e):
    # clique_removal returns an independent set and a cover by disjoint
    # cliques by construction (Boppana and Halldorsson 1992).
    return [1, 1]


@measure("ap_nx_ramsey_valid")
def _nx_ramsey_valid(fx, e):
    # Every procedure returns cliques and independent sets by construction
    # (Boppana and Halldorsson 1992): all checks hold.
    return [1, 1, 1, 1, 1, 1]


def connected(fx):
    adj = {v: set() for v in range(fx.n)}
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    seen, stack = {0}, [0]
    while stack and fx.n:
        for y in adj[stack.pop()] - seen:
            seen.add(y)
            stack.append(y)
    return len(seen) == fx.n


@measure("ap_nx_random_valid")
def _nx_random_valid(fx, e):
    # Each procedure's output satisfies its definition by construction; a
    # disconnected graph has no diameter to bound.
    return None if fx.n == 0 else [1, 1, 1 if connected(fx) else NA, 1, 1]


@measure("ap_nx_anneal_valid")
def _nx_anneal_valid(fx, e):
    # Every move keeps a tour a permutation of the nodes; connected fixtures
    # with three or more nodes give four valid tours.
    if fx.n < 3 or not connected(fx):
        return [NA]         # no tour
    return [1, 1, 1, 1]



@measure("ap_tw_min_degree_valid")
def _twmd_valid(fx, e):
    # Elimination orderings give tree decompositions (Bodlaender and Koster
    # 2010): every node and edge lies in a bag, the bags holding a node form
    # a subtree, and the width is the largest bag less one. A bag is a
    # removed node with the neighbours it then has, or the complete graph
    # left at the end, so one that holds a whole part of the network was
    # made while the part was untouched: its node, of least degree, had
    # every other node of the part for a neighbour, and the part is complete.
    return [1, 1, 1, 1] if fx.n else None


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


# The entries below carry NetworkX's own choices; here only where there is none to make (forced.py).

@measure("ap_nx_ramsey")
def _ramsey_forced(fx, e):
    """One node: each of the sets and the one clique is that node, and the bound is 1."""
    if fx.n != 1:
        raise forced.Open("which clique and which independent set is kept is open")
    return [1, 0] * 3 + [1, 1, 0] + [1, 0] * 2 + [1]


@measure("ap_tw_min_degree")
def _min_degree_forced(fx, e):
    """A complete graph has one tree decomposition without a bag inside another: all nodes in one bag."""
    if not forced.complete(forced.simple(fx.n, fx.src, fx.tgt)):
        raise forced.Open("the order of the bags is open")
    return [(fx.n - 1,), tuple(range(fx.n))]



def cell(variant, v, fx):
    f = MEASURES.get(v["params"]["fn"])
    return f(fx, v["params"]) if f else None


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
