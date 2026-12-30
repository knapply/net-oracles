"""What the two nauty scripts give pynauty in place of a network, and how its answers are taken back to the nodes.

The network is `n` nodes, a colour (a tuple) for each, and {(a, b): m}, m > 0 ties between two different nodes (a < b where
undirected); a loop is part of the colour. Two steps, each exact:

1. Twins. Two nodes u, v of one colour are twins where exchanging them and nothing else is an automorphism: as many ties u -> v
   as v -> u, and the same ties to and from every other node. (u v)(v w)(u v) = (u w), so being twins is an equivalence, every order
   of a class is an automorphism, and all pairs in a class have the same number c of ties. A class of k > `many` twins is given as one
   node, its colour (colour, k, c). An automorphism takes twins to twins, so it is one of the smaller network; every
   automorphism of the smaller one comes from some of the whole, and those that leave each class where it is are all the orders
   of the classes. Hence |Aut| = |Aut of the smaller| times k! for each class; the orbits are those of the smaller network with every
   class joined to its node; and two networks are isomorphic exactly where their smaller ones are. nauty finds one exchange at a
   time, going through all the nodes for each: 4.4 s for 1,821 nodes without an edge, and without an end in sight for all pairs of 180
   nodes. On networks of up to WHOLE nodes classes of up to MANY stay as they are, so that on all but such networks the search is nauty's
   own; on larger ones every class is one node (a tree of 730 nodes: 0.1 s for 5). Two isomorphic networks have the same rule.
2. Directions and parallel ties. nauty sorts the nodes by the arcs out of them alone, so on a digraph those that only the arcs into
   them tell apart are tried one after another, on a tree of 71 nodes without an end. A digraph is therefore given as an undirected
   graph: beside each node v a node v' for its arcs out and a node v'' for those in, tied to v, of two colours of their own, and
   for each arc u -> v the edge u' - v''. An automorphism of it keeps the colours, and v' is the one node of its colour tied to v, and
   v'' likewise, so it is given by what it does to the nodes v, and it keeps the edges u' - v'' exactly where it keeps the arcs. (With two
   nodes for each, v' - v'', these edges could be exchanged with those of the arcs: a directed cycle would turn round.)
   m > 1 parallel ties go between ends of a colour for that m; undirected, both are of one. A node without a tie of a kind has no
   end of it, which its ties tell.

3. Pieces. On a network of more than WHOLE nodes the group is worked out piece by piece (a piece: nodes joined by ties, whatever their
   direction). An automorphism takes pieces to pieces, so with k pieces of one form, each with a group of order g, they give g^k k!, and
   the i-th nodes of their canonical orders go to one another. Of 300 arcs apart the whole takes 300 searches of 1,200 nodes, 24 s.

The nodes of the smaller network come first in the graph, so nauty's orbits of them are read off its answer. The order of the group is
the product of the sizes of the orbits met while one node after another is given a colour of its own (orbit and stabilizer).

`form` is equal for two networks exactly where they are isomorphic: nauty's certificate is the graph in its canonical order, the colours
in that order are compared with it, and with both equal the one canonical order followed by the inverse of the other is an isomorphism.
"""
from __future__ import annotations

import math

import pynauty

from nauty_limit import call

WHOLE, MANY = 200, 32


def twin_classes(n: int, colours, ties: dict, directed: bool) -> list:
    """[(the nodes of a class of two twins or more, in increasing order, the ties c from one to another)]"""
    out: list = [{} for _ in range(n)]
    into: list = [{} for _ in range(n)] if directed else out
    for (a, b), m in ties.items():
        out[a][b] = m
        into[b][a] = m
    groups: dict = {}
    for v in range(n):
        groups.setdefault((colours[v], 0, frozenset(out[v].items()), frozenset(into[v].items())), []).append(v)
        for c in set(out[v].values()) & set(into[v].values()):
            sides = [frozenset([*x[v].items(), (v, c)]) for x in (out, into)]       # the node among its own neighbours
            groups.setdefault((colours[v], c, *sides), []).append(v)
    return [(g, key[1]) for key, g in groups.items() if len(g) > 1]


def smaller(n: int, colours, ties: dict, directed: bool, many: int | None = None):
    """(the node that stands for each node, the colours of those that stand, the ties between them, the sizes of the classes)"""
    if many is None:
        many = MANY if n <= WHOLE else 1
    stands, marks = list(range(n)), [(c, 1, 0) for c in colours]
    sizes = []
    for g, c in twin_classes(n, colours, ties, directed):
        if len(g) > many:
            sizes.append(len(g))
            marks[g[0]] = (colours[g[0]], len(g), c)
            for v in g:
                stands[v] = g[0]
    kept = [v for v in range(n) if stands[v] == v]
    at = {v: i for i, v in enumerate(kept)}
    return ([at[stands[v]] for v in range(n)], [marks[v] for v in kept],
            {(at[a], at[b]): m for (a, b), m in ties.items() if a in at and b in at}, sizes)


def drawn(marks: list, ties: dict, directed: bool):
    """(the neighbours of each node of the undirected simple graph, its colours)"""
    colours = [(0, m) for m in marks]
    near: list = [[] for _ in marks]
    ends: dict = {}

    def join(a, b):
        near[a].append(b)
        near[b].append(a)

    def end(v, kind):
        """The node for v's ties of a kind, made with the first of them."""
        if (v, kind) not in ends:
            ends[v, kind] = len(near)
            colours.append(kind)
            near.append([])
            join(v, len(near) - 1)
        return ends[v, kind]
    for (a, b), m in sorted(ties.items()):
        if directed:
            join(end(a, (1, m)), end(b, (2, m)))
        elif m == 1:
            join(a, b)
        else:
            join(end(a, (3, m)), end(b, (3, m)))
    return near, colours


def graph(near: list, colours: list):
    cells: dict = {}
    for v, c in enumerate(colours):
        cells.setdefault(c, set()).add(v)
    return pynauty.Graph(len(near), directed=False, adjacency_dict=dict(enumerate(near)),
                         vertex_coloring=[cells[c] for c in sorted(cells)])


def pieces(marks: list, ties: dict) -> list:
    """The pieces that no tie joins, each as (its nodes in increasing order, their colours, the ties between them by place)."""
    near: list = [[] for _ in marks]
    for a, b in ties:
        near[a].append(b)
        near[b].append(a)
    piece = [-1] * len(marks)
    members: list = []
    for v in range(len(marks)):
        if piece[v] < 0:
            piece[v], line = len(members), [v]
            for x in line:
                for y in near[x]:
                    if piece[y] < 0:
                        piece[y] = piece[v]
                        line.append(y)
            members.append(sorted(line))
    place = {v: i for nodes in members for i, v in enumerate(nodes)}
    inside: list = [{} for _ in members]
    for (a, b), m in sorted(ties.items()):
        inside[piece[a]][place[a], place[b]] = m
    return [(nodes, tuple(marks[v] for v in nodes), tuple(t.items())) for nodes, t in zip(members, inside)]


def canonical(marks, ties: dict, directed: bool, key):
    """(the form of the network, its nodes in nauty's canonical order)"""
    near, painted = drawn(list(marks), ties, directed)
    g = graph(near, painted)
    order = call("canon_label", g, key)
    return (len(near), call("certificate", g, key), tuple(painted[v] for v in order)), [v for v in order if v < len(marks)]


def order_and_orbits(marks, ties: dict, directed: bool, key):
    """(the order of the group, a label for each node, the same in one orbit)"""
    near, painted = drawn(list(marks), ties, directed)
    order, first, own = 1, None, 0
    while True:
        orbits = call("autgrp", graph(near, painted), key)[3][:len(marks)]
        members: dict = {}
        for v, orbit in enumerate(orbits):
            members.setdefault(orbit, []).append(v)
        if first is None:
            first = orbits
        moved = next((x for x in members.values() if len(x) > 1), None)
        if moved is None:
            return order, first
        order *= len(moved)
        painted[moved[0]], own = (4, own), own + 1


def group(n: int, colours, ties: dict, directed: bool, key, many: int | None = None, whole: int = WHOLE):
    """(the order of the automorphism group, the least node of each node's orbit)"""
    stands, marks, ties, sizes = smaller(n, colours, ties, directed, many)
    order = math.prod(map(math.factorial, sizes))
    if n <= whole:
        more, label = order_and_orbits(marks, ties, directed, key)
        order *= more
    else:
        alike, forms, known = {}, {}, {}
        for nodes, inks, inside in pieces(marks, ties):
            if (inks, inside) not in forms:
                forms[inks, inside] = canonical(inks, dict(inside), directed, key)
            form_, line = forms[inks, inside]
            alike.setdefault(form_, []).append((nodes, inks, inside, line))
        label = [None] * len(marks)
        for form_, copies in alike.items():
            _nodes, inks, inside, line = copies[0]
            size, orbits = order_and_orbits(inks, dict(inside), directed, key)
            order *= size ** len(copies) * math.factorial(len(copies))
            for nodes, _inks, _inside, theirs in copies:            # the i-th node of one copy goes to the i-th of another
                for a, b in zip(line, theirs):
                    label[nodes[b]] = known.setdefault((form_, orbits[a]), len(known))
    least: dict = {}
    for v in range(n):
        least.setdefault(label[stands[v]], v)
    return order, [least[label[stands[v]]] for v in range(n)]


def form(n: int, colours, ties: dict, directed: bool, key, many: int | None = None):
    _stands, marks, ties, _sizes = smaller(n, colours, ties, directed, many)
    return canonical(marks, ties, directed, key)[0]
