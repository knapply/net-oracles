#!/usr/bin/env python3
"""The searches of the communities area written from their statements (harness/statements/communities.toml), for the
draws of runner/catalog/search_spread.tsv: what a program that follows the text reaches, beside what the tools reach.
No network library is imported and no tool's code was read; every comparison of two qualities is one of whole numbers,
and every draw comes from Python's own generator (random.Random(seed)).

leiden(n, ties, objective, rng): the Leiden method as the statements of leiden_modularity, leiden_modularity_weighted
and leiden_cpm give it. Every node starts alone. A round moves the nodes, in random order, to the group of a neighbour
or to a group of their own where the quality rises most (a draw among equal rises), until no move raises it; inside
each group the nodes then start alone again, and a node that is still alone joins a subgroup of its group that it has
a tie to, drawn evenly among the joinings that do not lower the quality; the subgroups are the nodes of the next
network, the groups its first partition. The rounds end when a whole one changes nothing, and the method starts again
from the groups found, with the single nodes as its nodes, until a start ends at the groups it began with.

anneal(n, ties, null, rng): simulated annealing for the energy of spinglass_energy and spinglass_energy_simple. One
node at a time is offered a group drawn evenly from n names and takes it if the energy does not rise, or else with
probability exp(-rise / T); T falls from 1 by one percent a sweep for 600 sweeps; then nodes move and groups are joined
while that lowers the energy.

Both return the group of each node; quality() and energy() give the exact value of a partition as a fraction.
"""
from __future__ import annotations

import math
from fractions import Fraction


def whole(weights):
    """The weights as whole numbers and the factor that made them so (decimal texts are read exactly)."""
    fr = [Fraction(str(w)) for w in weights]
    scale = math.lcm(*(f.denominator for f in fr)) if fr else 1
    return [int(f * scale) for f in fr], scale


def matrix(n, ties):
    """A as the statements define it: A[i][j] the total weight of the ties between i and j, A[i][i] twice the loops."""
    a = [dict() for _ in range(n)]
    for u, v, w in ties:
        if u == v:
            a[u][u] = a[u].get(u, 0) + 2 * w
        else:
            a[u][v] = a[u].get(v, 0) + w
            a[v][u] = a[v].get(u, 0) + w
    return a


class Objective:
    """Q or H as  (1 / S) sum over the groups of (inside - cost * mass^2): a node's mass is k(i) and the cost 1 / S for the
    modularity, its number of single nodes and the cost the resolution for the constant Potts model. A rise is compared
    as the whole number  den * (weight to the group) - num * mass * (mass of the group)."""

    def __init__(self, a, kind, resolution=Fraction(1, 10)):
        self.total = sum(sum(row.values()) for row in a)
        if kind == "modularity":
            self.mass = [sum(row.values()) for row in a]
            self.num, self.den = 1, self.total
        else:
            self.mass = [1] * len(a)
            self.num, self.den = resolution.numerator, resolution.denominator

    def rise(self, weight, mass, group_mass):
        return self.den * weight - self.num * mass * group_mass


def quality(n, ties, kind, group, resolution=Fraction(1, 10)):
    """The exact Q (modularity) or H (constant Potts model) of a partition; None without a tie."""
    a = matrix(n, ties)
    ob = Objective(a, kind, resolution)
    if ob.total == 0:
        return None
    inside, mass = {}, {}
    for i in range(n):
        mass[group[i]] = mass.get(group[i], 0) + ob.mass[i]
        inside[group[i]] = inside.get(group[i], 0) + sum(w for j, w in a[i].items() if group[j] == group[i])
    return sum(Fraction(inside[g]) - Fraction(ob.num, ob.den) * mass[g] ** 2 for g in mass) / ob.total


def _move(a, mass, group, ob, rng):
    """Nodes to the group where the quality rises most, in random order, until no move raises it. Whether one moved."""
    held = {}
    for i, g in enumerate(group):
        held[g] = held.get(g, 0) + mass[i]
    free = max(held) + 1
    moved, again = False, True
    while again:
        again = False
        order = list(range(len(a)))
        rng.shuffle(order)
        for i in order:
            to = {}
            for j, w in a[i].items():
                if j != i:
                    to[group[j]] = to.get(group[j], 0) + w
            own = group[i]
            held[own] -= mass[i]
            stay = ob.rise(to.get(own, 0), mass[i], held[own])
            best, where = 0, [None] if held[own] else []         # a group of its own, unless it is alone already
            for g, w in to.items():
                r = ob.rise(w, mass[i], held[g])
                if g != own and r >= best:
                    where = where + [g] if r == best else [g]
                    best = r
            if where and best > stay:
                g = where[rng.randrange(len(where))] if len(where) > 1 else where[0]
                if g is None:
                    g, free = free, free + 1
                group[i] = g
                held[g] = held.get(g, 0) + mass[i]
                moved = again = True
            else:
                held[own] += mass[i]
    return moved


def _refine(a, mass, group, ob, rng):
    """Inside each group every node starts alone; a node still alone joins a subgroup of its group it has a tie to,
    drawn evenly among those whose joining does not lower the quality. The subgroup of each node."""
    sub = list(range(len(a)))
    held, size = list(mass), [1] * len(a)
    order = list(range(len(a)))
    rng.shuffle(order)
    for i in order:
        if size[sub[i]] != 1:
            continue
        to = {}
        for j, w in a[i].items():
            if j != i and group[j] == group[i]:
                to[sub[j]] = to.get(sub[j], 0) + w
        fit = sorted(s for s, w in to.items() if ob.rise(w, mass[i], held[s]) >= 0)
        if fit:
            s = fit[rng.randrange(len(fit))]
            size[sub[i]], held[sub[i]] = 0, 0
            sub[i] = s
            size[s] += 1
            held[s] += mass[i]
    return sub


def _rounds(a, mass, group, ob, rng):
    """The rounds from one first partition until a whole one changes nothing: the group of each node of `a`."""
    members = [[i] for i in range(len(a))]
    while True:
        moved = _move(a, mass, group, ob, rng)
        sub = _refine(a, mass, group, ob, rng)
        names = {s: k for k, s in enumerate(sorted(set(sub)))}
        if len(names) == len(a):
            if moved:
                continue
            break
        b, m2, g2, mem2 = [dict() for _ in names], [0] * len(names), [0] * len(names), [[] for _ in names]
        for i, s in enumerate(sub):
            k = names[s]
            m2[k] += mass[i]
            g2[k] = group[i]
            mem2[k] += members[i]
            for j, w in a[i].items():
                b[k][names[sub[j]]] = b[k].get(names[sub[j]], 0) + w
        a, mass, group, members = b, m2, g2, mem2
    out = {}
    for k, nodes in enumerate(members):
        for i in nodes:
            out[i] = group[k]
    return [out[i] for i in range(len(out))]


def same(x, y):
    return len(set(zip(x, y))) == len(set(x)) == len(set(y))


def leiden(n, ties, kind, rng, resolution=Fraction(1, 10), restart=True):
    """The group of each node at the end of one run; `ties` are (u, v, whole weight). restart = False ends after the
    first time the rounds change nothing (the method without its last sentence, kept to show what that sentence does)."""
    a = matrix(n, ties)
    ob = Objective(a, kind, resolution)
    group = list(range(n))
    if ob.total == 0:
        return group
    while True:
        new = _rounds(a, list(ob.mass), list(group), ob, rng)
        if not restart or same(new, group):
            return new
        group = new


# ------------------------------------------------------------------ the spin glass

def neighbours(n, ties):
    nb = [set() for _ in range(n)]
    for u, v, _w in ties:
        if u != v:
            nb[u].add(v)
            nb[v].add(u)
    return nb


def null_model(nb, kind):
    """(pull of each node, den): what is taken from A(i, j) is pull[i] * pull[j] / den, in whole numbers.
    degrees: k(i) k(j) / 2m.  simple: 0.5 p = m / (n (n - 1))."""
    n, m = len(nb), sum(map(len, nb)) // 2
    if kind == "degrees":
        return [len(x) for x in nb], 2 * m
    return [m] * n, m * n * (n - 1)


def energy(nb, pull, den, group):
    """E exactly: - sum over the pairs i < j of one group of (A(i, j) - pull[i] pull[j] / den)."""
    ties = sum(1 for i in range(len(nb)) for j in nb[i] if i < j and group[i] == group[j])
    held, squares = {}, {}
    for i, g in enumerate(group):
        held[g] = held.get(g, 0) + pull[i]
        squares[g] = squares.get(g, 0) + pull[i] ** 2
    pairs = sum(held[g] ** 2 - squares[g] for g in held)          # twice the sum over the pairs of pull[i] pull[j]
    return -(Fraction(ties) - Fraction(pairs, 2 * den))


def anneal(n, ties, kind, rng, sweeps=600):
    """The group of each node where one run of the annealing ends; all nodes alone where there is no tie."""
    nb = neighbours(n, ties)
    pull, den = null_model(nb, kind)
    if n < 2 or den == 0:
        return list(range(n))
    group = [rng.randrange(n) for _ in range(n)]
    held = [0] * n
    for i, g in enumerate(group):
        held[g] += pull[i]

    def rise(i, g):
        """den times the change of E when i goes to g (whole)."""
        own = group[i]
        inside = sum(1 for j in nb[i] if group[j] == own)
        there = sum(1 for j in nb[i] if group[j] == g)
        return den * (inside - there) + pull[i] * (held[g] - held[own] + pull[i])

    def put(i, g):
        held[group[i]] -= pull[i]
        held[g] += pull[i]
        group[i] = g

    t = 1.0
    for _ in range(sweeps):
        for _ in range(n):
            i, g = rng.randrange(n), rng.randrange(n)
            if g != group[i]:
                d = rise(i, g)
                if d <= 0 or rng.random() < math.exp(-d / (den * t)):
                    put(i, g)
        t *= 0.99
    better = True
    while better:
        better = False
        for i in range(n):
            empty = next(g for g in range(n) if held[g] == 0 and g != group[i]) if n > len(set(group)) else None
            for g in sorted({group[j] for j in nb[i]} | ({empty} if empty is not None else set())):
                if g != group[i] and rise(i, g) < 0:
                    put(i, g)
                    better = True
        names = sorted(set(group))
        for x in names:
            for y in names:
                if x < y and held[x] and held[y]:
                    across = sum(1 for i in range(n) if group[i] == x for j in nb[i] if group[j] == y)
                    if den * across > held[x] * held[y]:
                        for i in range(n):
                            if group[i] == y:
                                put(i, x)
                        better = True
    return group
