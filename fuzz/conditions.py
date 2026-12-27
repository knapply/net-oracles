"""What a line of fuzz/known/silent.tsv or stops.tsv may ask of a network beside its tags (harness/common.py structure_tags):
conditions under which tools have no value, each worked out from the edges and the weights as the network is written.

A line names them in `when` like a tag. They are kept apart from the tags, which the manifest and the packs hold: nothing here is
written into a network, and only the triage asks for them, of the networks that a line speaks of.
"""
from __future__ import annotations

import re
from collections import defaultdict
from fractions import Fraction


class Network:
    """The edges and weights (1 where there are none) and what several conditions ask of them."""

    def __init__(self, n: int, directed: bool, edges: list, weights: list | None):
        self.n, self.directed, self.edges = n, directed, edges
        self.weights = [Fraction(w) for w in weights] if weights is not None else [Fraction(1)] * len(edges)
        self.weighted = weights is not None
        self.ties = [(a, b, w) for (a, b), w in zip(edges, self.weights) if a != b]

    def strengths(self) -> tuple[dict, dict]:
        """The weights that leave a node and those that enter it, added up; both ends of an edge without directions."""
        out, into = defaultdict(Fraction), defaultdict(Fraction)
        for (a, b), w in zip(self.edges, self.weights):
            out[a] += w
            into[b] += w
            if not self.directed:
                out[b] += w
                into[a] += w
        return out, into

    def pairs(self) -> dict:
        """{(a, b): the weights of its edges}, each pair once without directions."""
        out = defaultdict(list)
        for a, b, w in self.ties:
            out[(a, b) if self.directed else (min(a, b), max(a, b))].append(w)
        return out


def acyclic(g: Network, but_0=False) -> bool:
    """Whether no walk along the arcs comes back, a loop included (with `but_0`: along those whose weights are not 0)."""
    into, after = defaultdict(int), defaultdict(list)
    for a, b in [e for e, w in zip(g.edges, g.weights) if w or not but_0]:
        into[b] += 1
        after[a].append(b)
    free, seen = [v for v in range(g.n) if not into[v]], 0
    while free:
        v = free.pop()
        seen += 1
        for w in after[v]:
            into[w] -= 1
            if not into[w]:
                free.append(w)
    return seen == g.n


def reaches_at_0(g: Network) -> bool:
    """Whether some node reaches others, all of them at distance 0 (the weights as lengths, along the arcs)."""
    zero, tied = defaultdict(set), defaultdict(set)
    for a, b, w in g.ties:
        for x, y in ((a, b),) if g.directed else ((a, b), (b, a)):
            tied[x].add(y)
            if w == 0:
                zero[x].add(y)
    for v in list(zero):
        near, todo = {v}, [v]
        while todo:
            new = zero[todo.pop()] - near
            near |= new
            todo += new
        if all(tied[x] <= near for x in near):
            return True
    return False


def pieces(g: Network, ties: list) -> int:
    """How many parts the ties hold the nodes together in, whatever their directions."""
    top = list(range(g.n))

    def find(v):
        while top[v] != v:
            top[v] = v = top[top[v]]
        return v
    for a, b, _w in ties:
        top[find(a)] = find(b)
    return len({find(v) for v in range(g.n)})


def triangle(g: Network) -> bool:
    """Whether three nodes are tied to one another, whatever the directions."""
    nbrs = defaultdict(set)
    for a, b, _w in g.ties:
        nbrs[a].add(b)
        nbrs[b].add(a)
    return any(nbrs[a] & nbrs[b] for a, b, _w in g.ties)


def degeneracy(g: Network) -> int:
    """The largest least degree of a part of the simple network without directions."""
    nbrs = defaultdict(set)
    for a, b, _w in g.ties:
        nbrs[a].add(b)
        nbrs[b].add(a)
    most = 0
    while nbrs:
        v = min(nbrs, key=lambda x: len(nbrs[x]))
        most = max(most, len(nbrs[v]))
        for u in nbrs.pop(v):
            nbrs[u].discard(v)
    return most


def negative_closed_walk(g: Network, strengths=False, loops=True) -> bool:
    """Whether a walk that comes back to its start is shorter than 0, a loop (unless not `loops`) and an edge there and back
    included; the weights are the lengths, or with `strengths` 1 over them, where an edge of weight 0 is no edge."""
    arcs = [(a, b, 1 / w if strengths else w) for (a, b), w in zip(g.edges, g.weights) if (w or not strengths) and (loops or a != b)]
    if not any(w < 0 for *_ab, w in arcs):
        return False
    if not g.directed:
        return True
    dist = [Fraction(0)] * g.n
    for _ in range(g.n + 1):
        moved = False
        for a, b, w in arcs:
            if dist[a] + w < dist[b]:
                dist[b], moved = dist[a] + w, True
        if not moved:
            return False
    return True


def not_from_basal(g: Network, weighted: bool, loops=True) -> bool:
    """Whether some node is reached from no basal node, one that nothing enters (with `weighted`: whose incoming weights add up to 0;
    unless `loops`, a loop enters none)."""
    into, after = defaultdict(Fraction), defaultdict(set)
    for (a, b), w in zip(g.edges, g.weights):
        if a == b and not loops:
            continue
        into[b] += w if weighted else 1
        after[a].add(b)
    seen = {v for v in range(g.n) if into[v] == 0}
    todo = list(seen)
    while todo:
        new = after[todo.pop()] - seen
        seen |= new
        todo += new
    return len(seen) < g.n


CONDITIONS = {
    "no_tie": lambda g: not g.ties,                                                       # no edge between two different nodes
    "no_tie_first_bare": lambda g: g.n > 0 and not g.ties and not any(a == 0 for a, _b in g.edges),     # nor a loop at the first node
    "ties_on_one_side": lambda g: bool(g.ties) and not any((a - b) % 2 for a, b in g.edges),   # no tie joins an even and an odd node
    "all_weights_0": lambda g: g.weighted and bool(g.edges) and not any(g.weights),
    "tie_weights_0": lambda g: g.weighted and not any(w for _a, _b, w in g.ties),         # every edge between two nodes, or none
    "no_weight_above_0": lambda g: g.weighted and not any(w > 0 for w in g.weights),
    "weights_sum_to_0": lambda g: g.weighted and sum(g.weights) == 0,
    "edges_sum_to_0": lambda g: g.weighted and bool(g.edges) and sum(g.weights) == 0,
    "pair_sums_to_0": lambda g: g.weighted and any(sum(ws) == 0 for ws in g.pairs().values()),
    "strength_0": lambda g: g.weighted and any(s == 0 for d in g.strengths() for s in d.values()),
    "strength_below_0": lambda g: g.weighted and any(s < 0 for d in g.strengths() for s in d.values()),
    "tie_weight_0": lambda g: g.weighted and any(w == 0 for _a, _b, w in g.ties),
    "tie_weight_below_0": lambda g: g.weighted and any(w < 0 for _a, _b, w in g.ties),
    "connected": lambda g: g.n > 0 and pieces(g, g.ties) == 1,                              # in one piece, whatever the directions
    "apart_without_0": lambda g: g.weighted and pieces(g, [t for t in g.ties if t[2]]) > 1,      # the edges of weight 0 taken away
    "triangle": triangle,
    "reaches_at_0": lambda g: g.weighted and reaches_at_0(g),
    "degeneracy_over_60": lambda g: g.n > 61 and degeneracy(g) > 60,
    "negative_closed_walk": lambda g: g.weighted and negative_closed_walk(g),
    "negative_closed_walk_ties": lambda g: g.weighted and negative_closed_walk(g, loops=False),      # without the loops
    "negative_closed_walk_strength": lambda g: g.weighted and negative_closed_walk(g, True),
    "not_from_basal": lambda g: g.directed and not_from_basal(g, False),
    "not_from_basal_ties": lambda g: g.directed and not_from_basal(g, False, loops=False),
    "not_from_basal_weighted": lambda g: g.directed and not_from_basal(g, True),
    "returned_arc": lambda g: g.directed and bool({(b, a) for a, b, _w in g.ties} & {(a, b) for a, b, _w in g.ties}),
    "acyclic": lambda g: g.directed and acyclic(g),
}


def met(names, n: int, directed: bool, edges: list, weights: list | None) -> set[str]:
    """Those of the conditions `names` that the network meets."""
    g = Network(n, directed, edges, weights)
    return {k for k in names if CONDITIONS[k](g)}


def _negative_somewhere(g: Network) -> bool:
    return any(w < 0 for w in g.weights)


# What a script says itself of a network it has no value on ("declined: no nodes"), each with what must then be so. Said of a network where it
# is not, the reason hides that the script lost a value, whatever line of stops.tsv lists the words.
# An edge of weight 0 may be read as none, a self-loop as none, and a length as the weight or 1 over it.
SAID = [(re.compile(p), so) for p, so in (
    (r"^(?:the network has )?no (?:nodes\b|node(?=$|:))", lambda g, m: g.n == 0),
    (r"^one node\b", lambda g, m: g.n == 1),
    (r"^fewer than (two|three) nodes(?=$|:| have)", lambda g, m: g.n < {"two": 2, "three": 3}[m[1]]),
    (r"^more than (\d+) nodes", lambda g, m: g.n > int(m[1])),
    (r"^more than (\d+) edges", lambda g, m: len(g.edges) > int(m[1])),
    (r"^(?:the graph has )?(?:no edges?\b|no ties?\b(?!,? or))", lambda g, m: not any(w for *_ab, w in g.ties)),
    (r"^a negative (?:weight|length)\b", lambda g, m: _negative_somewhere(g)),
    (r"^a (?:strength|capacity) below 0\b", lambda g, m: _negative_somewhere(g)),
    (r"^a cycle of negative length\b", lambda g, m: negative_closed_walk(g) or negative_closed_walk(g, True)),
    (r"^parallel edges:", lambda g, m: any(len(ws) > 1 for ws in g.pairs().values())),
    (r"^a (?:self-)?loop:", lambda g, m: any(a == b for a, b in g.edges)),
    (r"^(?:a resistance of 0|every weight 0)\b", lambda g, m: 0 in g.weights),
    (r"^(?:the weights|the arcs) (?:add up to|weigh) 0\b", lambda g, m: sum(g.weights) == 0 or not g.ties),
    (r"^fractional weights\b", lambda g, m: any(w.denominator != 1 for w in g.weights)),
    (r"^a weight of 0 or below\b", lambda g, m: any(w <= 0 for w in g.weights)),
    (r"^two nodes at distance 0\b", lambda g, m: any(w <= 0 for *_ab, w in g.ties)),
    (r"^no cycle\b", lambda g, m: acyclic(g, True) if g.directed else not any(g.weights)),
    (r"^more than one component\b", lambda g, m: parts(g) > 1),
)]


def parts(g: Network) -> int:
    """The number of components without directions."""
    top = list(range(g.n))

    def find(v):
        while top[v] != v:
            top[v] = v = top[top[v]]
        return v

    for a, b in g.edges:
        top[find(a)] = find(b)
    return len({find(v) for v in range(g.n)})


def untrue(words, n: int, directed: bool, edges: list, weights: list | None) -> set[str]:
    """Those of the reasons `words` ("declined: no nodes") that the network shows to be wrong."""
    asked = [(x, m, so) for x in words if x.startswith("declined: ") for p, so in SAID if (m := p.match(x.removeprefix("declined: ")))]
    g = Network(n, directed, edges, weights) if asked else None
    return {x for x, m, so in asked if not so(g, m)}
