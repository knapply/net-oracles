"""Two readings of the Leiden method (Traag, Waltman and van Eck 2019) on a network without loops and parallel edges, for
the causes of fuzz/causes.py that explain a difference between two libraries' seed samples:

    networkx_rows    the (quality, groups) that NetworkX's leiden_communities returns seed by seed: one iteration of
                     moving, refining and aggregating, ended when a level gains at most 1e-7. Written after NetworkX's
                     documentation and source (BSD) and checked against it; nothing of NetworkX runs here. Ties between
                     gains hang on the last bit and the refinement goes through a Python set, so both the order of the
                     factors and the way the sets are filled follow it.
    stable_rows      the (quality, groups) of divisions with every guarantee of a stable iteration, each found by a
                     search of our own and checked against the guarantees themselves: connected groups, no node that
                     gains by moving to another group or to one of its own, no two groups that gain by joining, and
                     every group dense (runner/layers.py, the checks of the seeds lane).

An objective is ("modularity", 1.0) or ("cpm", gamma); a quality is on the scale of the entries, the diagonal counted.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache

THETA = 0.01


def _sizes(n, edges, objective):
    """(size of each node in the null model, gamma as the gains use it, twice the weight of all edges)."""
    kind, gamma = objective
    two_m = 2 * sum(w for *_e, w in edges)
    if kind == "cpm":
        return [1] * n, gamma, two_m
    deg = [0] * n
    for u, v, w in edges:
        deg[u] += w
        deg[v] += w
    return deg, gamma / two_m, two_m


def quality(n, edges, lab, objective) -> float:
    size, gamma, two_m = _sizes(n, edges, objective)
    total: dict = {}
    for v in range(n):
        total[lab[v]] = total.get(lab[v], 0) + size[v]
    return (2 * sum(w for u, v, w in edges if lab[u] == lab[v]) - gamma * sum(x * x for x in total.values())) / two_m


# ------------------------------------------------------------ NetworkX's one iteration

class _Level:
    # NetworkX fills a node's set of neighbours one by one from an iterator; from a dict Python would make room for all of
    # them first, and the set would hand them out in another order. Hence set(iter(...)) below.
    def __init__(self, nbrs, size, held, gamma, swap):
        self.nbrs, self.size, self.held, self.gamma, self.swap = nbrs, size, held, gamma, swap

    def gain(self, add, group):
        """The gain of joining a node (or a set of them) to a group, in edge weight less the null model."""
        if not group:
            return 0
        one = not isinstance(add, set)
        own = self.size[add] if one else sum(self.size[u] for u in add)
        there = sum(self.size[u] for u in group)
        a, b = ((add,), group) if one else (add, group) if len(add) <= len(group) else (group, add)
        e = sum(w for u in a for v, w in self.nbrs[u].items() if v != u and v in b)
        return e - (self.gamma * own * there if self.swap else self.gamma * there * own)


def _move(lev, group_of, rng):
    groups = [set() for _ in group_of]
    for v, c in group_of.items():
        groups[c].add(v)
    order = list(group_of)
    rng.shuffle(order)
    queue = dict.fromkeys(order)
    while queue:
        u = next(iter(queue))
        queue.pop(u)
        old, near = group_of[u], set(iter(lev.nbrs[u]))
        cand = {group_of[v] for v in near} - {old}
        if not cand:
            continue
        best, where = max((lev.gain(u, groups[c]), c) for c in cand)
        if best > lev.gain(u, groups[old] - {u}):
            group_of[u] = where
            groups[old].remove(u)
            groups[where].add(u)
            queue.update((v, None) for v in near - groups[where])
    return [g for g in groups if g]


def _refine(lev, group, rng):
    held = [lev.gain(u, group - {u}) for u in group]
    parts = [{u} for u in group]
    for i, u in [(i, u) for i, u in enumerate(group) if held[i] > 0]:
        if len(parts[i]) != 1:
            continue
        near, cand = set(iter(lev.nbrs[u])), []
        for j, part in enumerate(parts):
            if j != i and held[j] > 0 and part & near:
                g = lev.gain(u, part)
                if g > 0:
                    cand.append((j, g))
        if cand:
            top = max(g for _j, g in cand)
            j = rng.choices([j for j, _g in cand], weights=[math.exp((g - top) / THETA) for _j, g in cand])[0]
            parts[i].remove(u)
            held[i] = 0
            parts[j].add(u)
            held[j] = lev.gain(parts[j], group - parts[j])
    return [p for p in parts if p]


def _join(lev, parts_of):
    """The next level: a node for every part, and the group it starts in."""
    at, group_of, size, held = {}, {}, {}, {}
    for c, parts in enumerate(parts_of):
        for part in parts:
            x = len(group_of)
            group_of[x], size[x], held[x] = c, sum(lev.size[u] for u in part), set()
            for u in part:
                at[u] = x
                held[x] |= lev.held[u]
    nbrs, seen = {x: {} for x in group_of}, set()
    for u, row in lev.nbrs.items():
        for v, w in row.items():
            if v not in seen:
                a, b = at[u], at[v]
                nbrs[a][b] = nbrs[a].get(b, 0) + w
                if a != b:
                    nbrs[b][a] = nbrs[b].get(a, 0) + w
        seen.add(u)
    return _Level(nbrs, size, held, lev.gamma, lev.swap), group_of


def _one_iteration(n, edges, objective, seed) -> list[int]:
    """The labels of NetworkX's division for one seed."""
    rng = random.Random(seed)
    size, gamma, _two_m = _sizes(n, edges, objective)
    first: dict = {v: {} for v in range(n)}
    for u, v, w in edges:
        first[u][v] = first[v][u] = w
    nbrs, seen = {v: {} for v in range(n)}, set()       # filled a second time, as a copy of the network is
    for u, row in first.items():
        for v, w in row.items():
            if v not in seen:
                nbrs[u][v] = nbrs[v][u] = w
        seen.add(u)
    lev = _Level(nbrs, dict(enumerate(size)), {v: {v} for v in range(n)}, gamma, objective[0] == "modularity")
    group_of, lab = {v: v for v in range(n)}, list(range(n))
    q = quality(n, edges, lab, objective)
    while True:
        lev, group_of = _join(lev, [_refine(lev, g, rng) for g in _move(lev, group_of, rng)])
        for x, vs in lev.held.items():
            for v in vs:
                lab[v] = x
        now = quality(n, edges, lab, objective)
        if not now - q > 1e-7:
            return lab
        q = now


@lru_cache(maxsize=8192)
def _networkx_row(n, edges, objective, seed) -> tuple[float, float]:
    lab = _one_iteration(n, edges, objective, seed)
    return quality(n, edges, lab, objective), float(len(set(lab)))


def networkx_rows(n, edges, objective, seeds):
    """(quality, number of groups) seed by seed, so that a reader who meets a row that is not the tool's stops there: 200
    seeds take 14 seconds on 1,345 nodes and 2,249 edges, minutes on a dense network of 200 nodes."""
    return (_networkx_row(n, edges, objective, s) for s in range(seeds))


# ------------------------------------------------------------ divisions with the guarantees of a stable iteration

def _start(n, adj, rng) -> list[int]:
    lab, start = list(range(n)), rng.randrange(3)
    ties = rng.choice((0.0, 0.25, 1.0))
    for v in rng.sample(range(n), n // 2) if start == 1 else ():        # half the nodes start with a neighbour
        if adj[v]:
            lab[v] = lab[rng.choice(adj[v])[0]]
    if start == 2:                          # the nodes around some of the nodes of most neighbours start together
        hubs = sorted(range(n), key=lambda v: (-len(adj[v]), v))[:rng.randint(1, 8)]
        for v in range(n):
            near = [h for h in hubs if v == h or any(u == h for u, _w in adj[v])]
            if near:
                lab[v] = v if v in hubs else rng.choice(near)
    return lab, ties


def _beside(n, adj, lab, rng) -> list[int]:
    """The division with a few nodes moved to the group of a neighbour, or of a neighbour's neighbour, or out of theirs: any of
    the nodes, or of the ones of most neighbours, whose moves change most; or two of these exchanged, and the others alone."""
    lab = list(lab)
    free = sorted(set(range(n)) - set(lab))
    most = sorted(range(n), key=lambda v: (-len(adj[v]), v))[:12]
    for _ in range(rng.choice((1, 1, 2, 3, 6))):
        v = rng.choice(most) if rng.random() < 0.5 else rng.randrange(n)
        if not adj[v]:
            continue
        u = rng.choice(adj[v])[0]
        if rng.random() < 0.5:
            u = rng.choice(adj[u])[0]
        lab[v] = free.pop() if free and rng.random() < 0.2 else lab[u]
    if rng.random() < 0.3:                  # two of the nodes of most neighbours change places, and the others choose anew
        u, v = rng.choice(most), rng.choice(most)
        lab[u], lab[v] = lab[v], lab[u]
        first: dict = {}
        for v in most:
            first.setdefault(lab[v], v)
        lab = [first[lab[v]] if v in most else v for v in range(n)]
    return lab


def _settle(n, adj, size, gamma, rng, lab=None) -> list[int]:
    """A division no single node and no two joined groups can improve, by moves in random order from `lab` or a random start."""
    lab, ties = (lab, 0.0) if lab else _start(n, adj, rng)
    total, count = [0] * (n + 1), [0] * (n + 1)
    for v in range(n):
        total[lab[v]] += size[v]
        count[lab[v]] += 1
    empty = [c for c in range(n + 1) if not count[c]]
    greedy = rng.random()
    while True:
        queue = list(range(n))
        rng.shuffle(queue)
        waiting = set(queue)
        while queue:
            u = queue.pop()
            waiting.discard(u)
            to: dict = {}
            for v, w in adj[u]:
                to[lab[v]] = to.get(lab[v], 0) + w
            old = lab[u]
            stay = to.get(old, 0) - gamma * size[u] * (total[old] - size[u])
            better = [(w - gamma * size[u] * total[c], c) for c, w in to.items() if c != old]
            if count[old] > 1:
                better.append((0, empty[-1]))
            better = [(g, c) for g, c in better if g > stay + 1e-9]
            if not better:
                continue
            c = max(better)[1] if rng.random() < greedy else rng.choice(better)[1]
            if not count[c]:
                empty.pop()
            for x, by in ((old, -1), (c, 1)):
                total[x] += by * size[u]
                count[x] += by
            if not count[old]:
                total[old] = 0
                empty.append(old)
            lab[u] = c
            for v, _w in adj[u]:
                if lab[v] != c and v not in waiting:
                    waiting.add(v)
                    queue.insert(rng.randrange(len(queue) + 1), v)
        between: dict = {}
        for u in range(n):
            for v, w in adj[u]:
                if lab[u] < lab[v]:
                    between[lab[u], lab[v]] = between.get((lab[u], lab[v]), 0) + w
        joins = [(w - gamma * total[a] * total[b], a, b) for (a, b), w in between.items()]
        # two groups whose joining neither gains nor loses may stand apart or be one
        joins = [(g, a, b) for g, a, b in joins if g > 1e-9 or abs(g) <= 1e-9 and rng.random() < ties]
        if not joins:
            return lab
        rng.shuffle(joins)
        into: dict = {}
        for _g, a, b in joins:              # each group in one join at most
            if a not in into and b not in into:
                into[a], into[b] = a, a
                total[a], count[a] = total[a] + total[b], count[a] + count[b]
                total[b] = count[b] = 0
                empty.append(b)
        lab = [into.get(x, x) for x in lab]


GUARANTEES = ("connected", "node_optimal", "merge_optimal", "dense")
SLACK = 1e-10               # of the entries' lane: a gain below it does not count


def _is_path(n, edges) -> bool:
    """Whether a network without loops and parallel edges is one path."""
    if n < 2 or len(edges) != n - 1 or any(w != 1 for *_e, w in edges):
        return False
    near: list[list[int]] = [[] for _ in range(n)]
    for u, v, _w in edges:
        near[u].append(v)
        near[v].append(u)
    if max(map(len, near)) > 2:
        return False
    at, last, seen = next(v for v in range(n) if len(near[v]) == 1), -1, 1
    while more := [v for v in near[at] if v != last]:
        at, last, seen = more[0], at, seen + 1
    return seen == n


def on_a_path(m: int, q: float, k: int) -> bool:
    """Whether (modularity, number of groups) can be that of a stable division of a path of m edges. Its groups are k pieces of
    degrees d_1 ... d_k, sum 2 m, and q = 1 - (k - 1) / m - S / 4 m^2, S the sum of their squares. No node at the end of a
    piece gains by moving over: two neighbours differ by at most 2, so two pieces i, j by at most 2 |i - j|, and S - 4 m^2 / k is
    at most k (k^2 - 1) / 3. No two neighbours gain by joining: d_i d_j >= 2 m, so 2 [k / 2] sqrt(2 m) <= 2 m. The outer two
    degrees are odd and the others even: S leaves 2 of a division by 4. Necessary, not sufficient."""
    s = 4 * m * m * (1 - (k - 1) / m - q)
    whole = round(s)
    return k > 1 and abs(s - whole) <= 1e-3 + 16 * m * m * 2.0 ** -53 + 4e-10 * m * m and whole % 4 == 2 \
        and 0 <= k * whole - 4 * m * m <= k * k * (k * k - 1) / 3 and (k // 2) ** 2 * 2 <= m


@lru_cache(maxsize=32)
def stable_span(n, edges, objective, work=600_000) -> tuple[float, float] | None:
    """The lowest and the highest quality among the divisions with every guarantee of a stable iteration that a search from random
    starts finds (at most 4,000 runs, the same ones every time); None where it finds none. There may be some beyond."""
    from runner import layers
    size, gamma, _two_m = _sizes(n, edges, objective)
    adj: list[list] = [[] for _ in range(n)]
    for u, v, w in edges:
        adj[u].append((v, w))
        adj[v].append((u, w))
    g, spec = layers.SimpleGraph(n, edges, True), {"objective": objective[0], "resolution": objective[1], "slack": SLACK}
    rng, low, high = random.Random(n), math.inf, -math.inf
    for _ in range(min(4_000, work // (n + len(edges)))):
        lab = _settle(n, adj, size, gamma, rng)
        q = quality(n, edges, lab, objective)
        if not low <= q <= high:
            names: dict = {}
            key = [names.setdefault(x, len(names)) for x in lab]
            if all(layers.PROPERTIES[p](g, key, spec) == (True, "") for p in GUARANTEES):
                low, high = min(low, q), max(high, q)
    return (low, high) if high > -math.inf else None


PROVED: dict = {}         # by network and objective: the rows that a division with every guarantee was found for, and those looked for in vain


def forget() -> None:
    """Forgets what the searches have proved. The judge does so before each network, so that no verdict rests on which others, perhaps the
    same one under another name, the same process has judged before."""
    PROVED.clear()
    unseen.cache_clear()


@lru_cache(maxsize=32)
def unseen(n, edges, objective, rows, work=3_000_000) -> frozenset:
    """Those of `rows` (quality, groups) for which the search found no division of the network with every guarantee of a
    stable iteration of the Leiden method, each division found being checked for them exactly; on a path of more than 400
    nodes those that no such division can have (on_a_path). The search makes at most
    20,000 runs from random starts, `work` / (nodes and edges) where that is less, ten times as many
    from divisions found that are near a missing one, while such runs still find rows, and the same ones every time.
    Where some are missing then, and not most, it goes on in the same way from the start igraph has, each node a group of its own,
    with four times as many runs near a missing one: on 194 nodes, 15 of them hubs, python-igraph stops 145 times of 200 at a
    division that random starts seldom reach. It does so up to four times, each time afresh: the 2 to 6 rare rows of 133 that one
    such search misses there are not those that the next one does; and from divisions farther from the missing one too, for the
    nearest ones can be a dead end.
    It gives up where more than a tenth of the rows is missing after the first of these times: a row that no stable division has
    is looked for in vain, and that takes the longest. Where a third is missing it gives up sooner: after a tenth of the runs from
    igraph's start, if none of them found a row, and else after a tenth of those beside them.
    The libraries' samples of one network are compared pair by pair, and what one search has found the next need not look for: a row
    found stands, for its division was checked. So does one looked for in vain by a search that found half of its rows at least; of
    one that found fewer nothing is kept, since the rows beside it may be what the way to a rare one starts from."""
    from runner import layers
    kind, resolution = objective
    if objective == ("modularity", 1.0) and n > 400 and _is_path(n, edges):       # too many divisions to come upon each
        return frozenset(r for r in rows if not on_a_path(n - 1, *r))
    size, gamma, two_m = _sizes(n, edges, objective)
    adj: list[list] = [[] for _ in range(n)]
    for u, v, w in edges:
        adj[u].append((v, w))
        adj[v].append((u, w))
    g = layers.SimpleGraph(n, edges, True)
    spec = {"objective": kind, "resolution": resolution, "slack": SLACK}
    found, vain = PROVED.setdefault((n, edges, objective), (set(), set()))
    left, rng, failed = set(rows) - found, random.Random(n), set()
    if left & vain:
        return frozenset(left & vain)
    most = min(20_000, work // (n + len(edges)))
    pool: dict = {}
    idle = 0                                # runs since a row was found
    rounds = 0                              # begun from igraph's start
    turns = ((False, False, most), (True, False, 10 * most), *((False, True, 2 * most), (True, True, 40 * most)) * 4)
    for beside, alone, many, done in ((*turn, i) for turn in turns for i in range(turn[2])):
        if not left:
            break
        if alone and not beside and not done:
            idle, pool = 0, {}
            # of a method that is not stable hardly a row is found; and of a stable one the first round leaves the rare rows alone
            if 5 * len(left) > 4 * len(rows) or rounds and 10 * len(left) > len(rows):
                break
            rounds += 1
        if beside and idle > (8 * most if alone else most):
            continue
        idle += 1
        # the rows of a stable method are found early but for the rare ones: with a third left after a tenth, there is no hope from
        # these starts, nor from igraph's where such a tenth finds no row, or a tenth of those beside it leaves a third
        if done >= many // 10 and 3 * len(left) > len(rows):
            if not alone:
                continue
            if beside or done == many // 10 and idle > done:
                break
        if beside:                          # a division near one that is missing is one move and what follows from it away
            if done % 8 == 0:
                goal = rng.choice(sorted(left))
                near = sorted(pool, key=lambda r: (abs(r[0] - goal[0]) * two_m + abs(r[1] - goal[1]), r))[:rng.choice((12, 50, 200)) if alone else 12]
            lab = _settle(n, adj, size, gamma, rng, _beside(n, adj, pool[rng.choice(near)], rng))
        else:
            lab = _settle(n, adj, size, gamma, rng, list(range(n)) if alone else None)
        q, k = quality(n, edges, lab, objective), len(set(lab))
        pool[round(q, 10), k] = lab
        hit = [r for r in left if r[1] == k and abs(r[0] - q) <= 2e-9]
        if hit:
            names: dict = {}
            key = tuple(names.setdefault(x, len(names)) for x in lab)
            if key not in failed:
                if all(layers.PROPERTIES[p](g, list(key), spec) == (True, "") for p in GUARANTEES):
                    left -= set(hit)
                    found.update(hit)
                    idle = 0
                else:
                    failed.add(key)
    if 2 * len(left) <= len(rows):
        vain.update(left)
    return frozenset(left)
