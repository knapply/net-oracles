"""Checks of an answer, beside those of runner/objects.py, for the entries that ask for one of several right answers: a smallest cut,
a tree of the least cuts, a most prominent group. The judges read this module (runner/declared.py). runner/objects.py stays as it is,
for the oracle scripts import it, and a change to it would call for their values anew."""
from __future__ import annotations

import heapq
import math
from fractions import Fraction
from itertools import combinations, permutations

from runner import objects
from runner.objects import NotDecided, b, check, group, no_longer, node, node_set, written


def judged(*args, **known):
    """objects.judged, for a process of its own that reads only the module of the function it is given: it finds these checks too."""
    return objects.judged(*args, **known)


# Capacities the least cuts of a network are worked out for: nodes times ties, a few seconds.
CUT_WORK = 400_000


def max_flow(cap, s, t):
    """(the largest flow from s to t, the nodes that s still reaches in what is left). `cap`: per node {node: capacity}, whole numbers;
    every arc has its reverse in it, of capacity 0 where there is none."""
    left, flow = [dict(x) for x in cap], 0
    while True:
        came, queue = {s: None}, [s]
        for v in queue:
            for w, x in left[v].items():
                if x > 0 and w not in came:
                    came[w] = v
                    queue.append(w)
        if t not in came:
            return flow, set(came)
        path, v = [], t
        while came[v] is not None:
            path.append((came[v], v))
            v = came[v]
        by = min(left[a][c] for a, c in path)
        for a, c in path:
            left[a][c] -= by
            left[c][a] += by
        flow += by


def least_cuts(g):
    """{(u, v): the least capacity of a cut between u and v}, u < v: a tie's weight is its capacity either way, parallel ties
    add up. n - 1 maximum flows, in whole numbers. Returns (cuts, the scale of the numbers)."""
    scale = math.lcm(1, *(written(w).denominator for *_e, w in g.edges))
    cap = [{} for _ in range(g.n)]
    for a, c, w in g.edges:
        if a != c:
            cap[a][c] = cap[c][a] = cap[a].get(c, 0) + int(written(w) * scale)
    parent, value = [0] * g.n, [0] * g.n
    for s in range(1, g.n):
        t = parent[s]
        value[s], side = max_flow(cap, s, t)
        for v in range(s + 1, g.n):
            if parent[v] == t and v in side:
                parent[v] = s
    return narrowest(g.n, [(s, parent[s], value[s]) for s in range(1, g.n)]), scale


def narrowest(n, ties):
    """{(u, v): the smallest weight on the path between u and v}, u < v, of a tree on n nodes; None where the ties are no such tree."""
    near = [[] for _ in range(n)]
    for a, c, w in ties:
        near[a].append((c, w))
        near[c].append((a, w))
    out = {}
    for s in range(n):
        least, stack = {s: math.inf}, [s]
        while stack:
            v = stack.pop()
            for w, x in near[v]:
                if w not in least:
                    least[w] = min(least[v], x)
                    stack.append(w)
        if len(least) < n or len(ties) != n - 1:
            return None
        out.update({(s, v): x for v, x in least.items() if v > s})
    return out


@check("cut_tree_valid")
def _cut_tree(g, params, lines):
    """[the ties are a tree on all nodes; for every two nodes the smallest weight on the tree's path between them is the least
    capacity of a cut that separates them]: what NetworkX and igraph both document of a Gomory-Hu tree. Several trees have it, and
    which one a tool builds follows the order in which it takes the nodes. Object: a line u, v, weight per tie of the tree.
    Not decided on a negative weight, or where the flows are too many to work out here. A weight of the tree is held to the least
    capacity but for the rounding of a sum of as many doubles as the network has ties (objects.no_longer): a relative 1e-9 passed
    1000000 for the least cut of 1000000.0001, which leaves out a whole tie of 0.0001."""
    rows = [group(ln) for ln in lines]
    if any(len(r) != 3 or node(g, r[0]) is None or node(g, r[1]) is None or not math.isfinite(r[2]) for r in rows):
        return [0.0, 0.0]
    if any(w < 0 for *_e, w in g.edges) or g.n * len(g.edges) > CUT_WORK:
        raise NotDecided("a negative capacity, or a network too large to cut between all its nodes here")
    got = narrowest(g.n, [(int(a), int(c), w) for a, c, w in rows])
    if got is None:
        return [0.0, 0.0]
    if "cuts" not in g.found:
        g.found["cuts"] = least_cuts(g)
    due, scale = g.found["cuts"]
    terms = max(1, len(g.edges))            # a capacity is a sum of at most so many weights
    return [1.0, b(all(no_longer(x, float(Fraction(due[e], scale)), terms) and no_longer(float(Fraction(due[e], scale)), x, terms)
                       for e, x in got.items()))]


@check("st_edge_cut_valid")
def _st_edge_cut(g, params, lines):
    """[distinct ties of the simple network (its arcs, from tail to head, on a directed one), as many as the fewest whose removal leaves no
    path from node 0 to node n - 1; without them no such path is left]: every smallest cut, on whichever side of the bottleneck
    a tool reads it. Object: the two ends of a tie per line, none where no path leads there or the two are one node."""
    ties = [tuple(node(g, x) for x in group(ln)) for ln in lines]
    cap = [{} for _ in range(g.n)]
    for a, c, _w in g.edges:
        if a != c:
            cap[a][c] = 1
            cap[c].setdefault(a, 0)
            if not g.directed:
                cap[c][a] = 1
    if any(len(e) != 2 or None in e or not cap[e[0]].get(e[1]) for e in ties):
        return [0.0, 0.0]
    if len({e if g.directed else frozenset(e) for e in ties}) != len(ties) or g.n < 2:
        return [b(not ties)] * 2
    if len(g.edges) * min(len(cap[0]), len(cap[-1])) > 50 * CUT_WORK:         # a search over the network for every unit of the flow
        raise NotDecided("a network too large to cut here")
    fewest = max_flow(cap, 0, g.n - 1)[0]
    for a, c in ties:
        cap[a][c] = 0
        if not g.directed:
            cap[c][a] = 0
    return [b(len(ties) == fewest), b(max_flow(cap, 0, g.n - 1)[0] == 0)]


def triples_betweenness(g, only=None):
    """{(a, c, e): the sum over the ordered pairs s != t of all nodes of the share of the shortest s-t paths, by weight, that meet
    a, c or e}, a < c < e, the ends of a path counted. Of the shortest paths through x and then z those with y between them are the share
    sigma(x, y) sigma(y, z) / sigma(x, z), whatever their ends, so tables over pairs of nodes are enough. Lengths are the weights as they
    are written, in whole numbers; the caller sees that all are above 0 and no pair of nodes has two ties. With `only`, the groups
    named alone, and in fractions: the counts of paths are whole numbers, so nothing is rounded."""
    part = (lambda x, y: Fraction(x, y)) if only is not None else (lambda x, y: x / y)
    unit = Fraction(1) if only is not None else 1.0
    n, scale = g.n, math.lcm(1, *(written(w).denominator for *_e, w in g.edges))
    near = [{} for _ in range(n)]
    for x, y, w in g.edges:
        if x != y:
            near[x][y] = int(written(w) * scale)
            if not g.directed:
                near[y][x] = near[x][y]
    d, sigma, sent = [], [], []                      # sent[s][v]: the shares of s's paths, one for each node they end at, that meet v
    for s in range(n):
        dist, paths, order, best, queue = [-1] * n, [0] * n, [], {s: 0}, [(0, s)]
        paths[s] = 1
        while queue:
            far, v = heapq.heappop(queue)
            if dist[v] >= 0:
                continue
            dist[v] = far
            order.append(v)
            for w, x in near[v].items():
                if dist[w] < 0 and far + x <= best.get(w, far + x):
                    paths[w] = paths[v] + (paths[w] if best.get(w) == far + x else 0)
                    best[w] = far + x
                    heapq.heappush(queue, (far + x, w))
        through = [unit * (x >= 0) for x in dist]
        for v in reversed(order):
            through[v] += sum(part(paths[v], paths[w]) * through[w] for w, x in near[v].items() if dist[w] == dist[v] + x)
        through[s] = (len(order) - 1) * unit               # every path that leaves s meets s; the one that stays is none
        d.append(dist)
        sigma.append(paths)
        sent.append(through)

    def share(x, y, z):
        """Of the shortest x-z paths, those through y."""
        on = d[x][y] >= 0 and d[y][z] >= 0 and d[x][y] + d[y][z] == d[x][z]
        return part(sigma[x][y] * sigma[y][z], sigma[x][z]) if on else 0 * unit
    one = [sum(sent[s][v] for s in range(n)) for v in range(n)]
    asked = range(n) if only is None else sorted({v for x in only for v in x})       # the table over the nodes of the groups asked
    two = {x: {z: sum(share(s, x, z) * sent[s][z] for s in range(n) if s != z) if x != z else 0 * unit for z in asked} for x in asked}

    def met(a, c, e):
        return (one[a] + one[c] + one[e] - sum(two[x][z] for x in (a, c, e) for z in (a, c, e) if x != z)
                + sum(two[x][z] * share(x, y, z) for x, y, z in permutations((a, c, e)) if two[x][z]))
    return {three: met(*three) for three in (combinations(range(n), 3) if only is None else sorted({tuple(sorted(x)) for x in only}))}


@check("prominent_three_valid")
def _prominent_three(g, params, lines):
    """[three nodes; the value is the group betweenness of the three with the ends counted and the weights as lengths, not
    divided, to two decimals; no three nodes have a larger one]: true of every group of three that may be called the most
    prominent, in whichever order a search lists its members. An undirected pair counts once. Object: the value, then the three nodes.
    Not decided where a length is 0 or below, or two ties join a pair: which paths are then the shortest is another choice.
    Which group has the most is a comparison of fractions: the groups that rounding leaves within 1e-9 of the most are counted
    again without it, so that a group with a little less than another is not called the one with the most (before, 1/105950 of a
    path less beside 17196 passed). A tool that adds the shares in doubles is left the rounding of that sum (objects.no_longer,
    with as many terms as there are ordered pairs of nodes), and no more."""
    flat = [x for ln in lines for x in group(ln)]
    three = node_set(g, flat[1:])
    if g.n < 3 or three is None or len(three) != 3:
        return [0.0] * 3
    ties = [(x, y) if g.directed else (min(x, y), max(x, y)) for x, y, _w in g.edges if x != y]
    if len(set(ties)) < len(ties) or any(w <= 0 for *_e, w in g.edges):
        raise NotDecided("lengths of 0 or below, or parallel ties")
    if "threes" not in g.found:
        g.found["threes"] = triples_betweenness(g)
    by, pairs = g.found["threes"], 1 if g.directed else 2
    mine = tuple(sorted(three))
    own, top = by[mine] / pairs, max(by.values()) / pairs
    best = top - own <= 1e-9 * max(1.0, top)
    if best:
        near = [k for k, x in by.items() if top - x / pairs <= 1e-9 * max(1.0, top)]
        if len(near) > 1:
            exact = triples_betweenness(g, near)
            best = no_longer(max(exact.values()), exact[mine], g.n * (g.n - 1))
    return [1.0, b(abs(flat[0] - own) <= 0.005 + 1e-9), b(best)]
