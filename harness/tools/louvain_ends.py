#!/usr/bin/env python3
"""Where every run of the Louvain method ends: the proof behind the networks on which louvain_modularity and
louvain_modularity_resolution hold one value.

The entries carry the modularity of the partition one seeded run finds. A value is held there only where every run,
whatever the order of its nodes and whichever of several equal rises it takes, ends at one modularity. That 100 seeds
of three programs agree does not show it: on cut_node_multi at resolution 1/2 a run that takes the first of two
equal rises always ends at 1/2, and one that draws among them ends at 125/242 in one run of twenty (`witness`).

`ends` follows every run. A state is a partition of the nodes of the current network; from it any node may move next,
to any of the neighbouring groups where the quality rises most (as the statement of the entry has it: the rise must be above
that of staying). The runs of a real program, which takes the nodes in shuffled sweeps, are among these sequences. Where no
node can move, the groups become the nodes of the next network, and so on until a network on which nothing moves.
All comparisons are of whole numbers. A network of more than NODES nodes, or whose states pass LIMIT, is not decided,
and holds no value.

    python3 harness/tools/louvain_ends.py list [NETWORK ...]     # per entry and network: the modularities at the ends
    python3 harness/tools/louvain_ends.py check                  # the manifest's only_on lists are the networks proved
    python3 harness/tools/louvain_ends.py witness                # runs of both tie rules on cut_node_multi, resolution 1/2
"""
from __future__ import annotations

import random
import sys
from fractions import Fraction
from pathlib import Path

HARNESS = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(HARNESS), str(HARNESS / "oracles")]
import search_definition as sd  # noqa: E402

LIMIT = 400_000
NODES = 12              # larger networks are not followed: their states are too many
ENTRIES = ("louvain_modularity", "louvain_modularity_resolution")


class Open(Exception):
    """The runs were not all followed."""


def canon(group):
    seen = {}
    return tuple(seen.setdefault(g, len(seen)) for g in group)


def best_moves(a, mass, group, held, i, num, den):
    """The groups a node may move to: those where the quality rises most, if that is more than by staying."""
    to = {}
    for j, w in a[i].items():
        if j != i:
            to[group[j]] = to.get(group[j], 0) + w
    own = group[i]
    best, where = den * to.get(own, 0) - num * mass[i] * (held[own] - mass[i]), []
    for g, w in sorted(to.items()):
        if g != own:
            r = den * w - num * mass[i] * held[g]
            if r > best:
                best, where = r, [g]
            elif r == best and where:
                where.append(g)
    return where


def still(a, mass, num, den, budget):
    """Every partition of one network at which no node can move, reached from every node alone."""
    start = tuple(range(len(a)))
    seen, todo, out = {start}, [start], set()
    while todo:
        group = todo.pop()
        held = {}
        for i, g in enumerate(group):
            held[g] = held.get(g, 0) + mass[i]
        moved = False
        for i in range(len(a)):
            for g in best_moves(a, mass, group, held, i, num, den):
                moved = True
                new = list(group)
                new[i] = g
                new = canon(new)
                if new not in seen:
                    seen.add(new)
                    todo.append(new)
                    budget[0] -= 1
                    if budget[0] < 0:
                        raise Open(f"more than {LIMIT} states")
        if not moved:
            out.add(group)
    return out


def joined(a, mass, members, group):
    k = len(set(group))
    b, m2, mem2 = [dict() for _ in range(k)], [0] * k, [[] for _ in range(k)]
    for i, g in enumerate(group):
        m2[g] += mass[i]
        mem2[g] += members[i]
        for j, w in a[i].items():
            b[g][group[j]] = b[g].get(group[j], 0) + w
    return b, m2, mem2


def ends(n, ties, resolution=Fraction(1)):
    """{modularity: number of partitions} over the ends of every run; Open where they were not all followed."""
    a0 = sd.matrix(n, ties)
    total = sum(sum(r.values()) for r in a0)
    if total == 0:
        return {}
    num, den = resolution.numerator, resolution.denominator * total
    degree = [sum(r.values()) for r in a0]
    found, memo, budget = set(), set(), [LIMIT]

    def follow(a, mass, members):
        key = (tuple(tuple(sorted(r.items())) for r in a), tuple(tuple(sorted(m)) for m in members))
        if key in memo:
            return
        memo.add(key)
        for group in still(a, mass, num, den, budget):
            if len(set(group)) == len(a):
                part = [None] * n
                for x, nodes in enumerate(members):
                    for v in nodes:
                        part[v] = x
                found.add(canon(part))
            else:
                follow(*joined(a, mass, members, canon(group)))

    follow(a0, degree, [[i] for i in range(n)])
    out = {}
    for part in found:
        q = quality(a0, degree, total, part, resolution)
        out[q] = out.get(q, 0) + 1
    return out


def quality(a, degree, total, part, resolution):
    inside = sum(w for v in range(len(a)) for j, w in a[v].items() if part[j] == part[v])
    held = {}
    for v, g in enumerate(part):
        held[g] = held.get(g, 0) + degree[v]
    return Fraction(inside, total) - resolution * sum(Fraction(m, total) ** 2 for m in held.values())


def one_run(n, ties, resolution, rng, draw_ties):
    """The modularity at the end of one run in shuffled sweeps: among equal rises the first group, or one drawn."""
    a0 = sd.matrix(n, ties)
    total = sum(sum(r.values()) for r in a0)
    return quality(a0, [sum(r.values()) for r in a0], total, run_groups(n, ties, resolution, rng, draw_ties), resolution)


def run_groups(n, ties, resolution, rng, draw_ties):
    """The groups at the end of one such run, a group for each node."""
    a0 = sd.matrix(n, ties)
    total = sum(sum(r.values()) for r in a0)
    num, den = resolution.numerator, resolution.denominator * total
    degree = [sum(r.values()) for r in a0]
    a, mass, members = a0, list(degree), [[i] for i in range(n)]
    while True:
        group, held, any_move, again = list(range(len(a))), dict(enumerate(mass)), False, True
        while again:
            again = False
            order = list(range(len(a)))
            rng.shuffle(order)
            for i in order:
                where = best_moves(a, mass, group, held, i, num, den)
                if where:
                    g = rng.choice(where) if draw_ties else where[0]
                    held[group[i]] -= mass[i]
                    held[g] += mass[i]
                    group[i] = g
                    again = any_move = True
        if not any_move:
            break
        a, mass, members = joined(a, mass, members, canon(group))
    part = [None] * n
    for x, nodes in enumerate(members):
        for v in nodes:
            part[v] = x
    return part


def proved(spec, names):
    """{network: the one modularity at the end of every run, the several, or the reason none is proved}."""
    import common
    res, out = Fraction(str(spec["params"].get("resolution", 1))), {}
    for name in names:
        fx = common.load_fixture(name)
        if not common.applies(spec, fx):
            continue
        if not fx.src:
            out[name] = "no tie: every node stays alone"
            continue
        if fx.n > NODES:
            out[name] = f"not decided: more than {NODES} nodes"
            continue
        try:
            out[name] = sorted(ends(fx.n, list(zip(fx.src, fx.tgt, [1] * len(fx.src))), res))
        except Open as e:
            out[name] = f"not decided: {e}"
    return out


def main(argv):
    import common
    cmd, names = (argv + ["list"])[0], argv[1:]
    manifest = common.load_manifest()
    if cmd == "witness":
        fx = common.load_fixture("cut_node_multi")
        ties = list(zip(fx.src, fx.tgt, [1] * len(fx.src)))
        for draw in (False, True):
            count = {}
            for s in range(2000):
                q = one_run(fx.n, ties, Fraction(1, 2), random.Random(s), draw)
                count[q] = count.get(q, 0) + 1
            print("equal rises:", "one drawn" if draw else "the first", "; 2000 runs end at",
                  ", ".join(f"{q} in {c}" for q, c in sorted(count.items())))
        return 0
    bad = 0
    for entry in ENTRIES:
        spec = manifest[entry]
        listed = set(spec["oracles"]["definition"]["only_on"])
        got = proved(spec, names or common.fixture_names())
        for name, what in got.items():
            one = what.startswith("no tie") if isinstance(what, str) else len(what) == 1
            if cmd == "list":
                print(entry, name, what if isinstance(what, str) else ", ".join(map(str, what)), sep="\t")
            elif one != (name in listed):
                bad += 1
                print(f"{entry} on {name}: " + ("held to one value, and not proved: " if name in listed else "proved and not listed: ")
                      + (what if isinstance(what, str) else ", ".join(map(str, what))))
    if cmd == "check":
        print(f"louvain_ends: {bad} networks where the lists and the proof differ")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
