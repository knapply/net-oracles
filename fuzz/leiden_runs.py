"""Two readings of the Leiden method (Traag, Waltman and van Eck 2019) on a network without loops and parallel edges, for
the causes of fuzz/causes.py that explain a difference between two libraries' seed samples:

    networkx_rows    the (quality, groups) that NetworkX's leiden_communities returns seed by seed: one iteration of
                     moving, refining and aggregating, ended when a level gains at most 1e-7. Written after NetworkX's
                     documentation and source (BSD) and checked against it; nothing of NetworkX runs here. Ties between
                     gains hang on the last bit and the refinement goes through a Python set, so both the order of the
                     factors and the way the sets are filled follow it.
    unseen           which (quality, groups) are of no division with every guarantee of a stable iteration that a search of
                     our own finds, each being checked against the guarantees themselves: connected groups, no node that
                     gains by moving to another group or to one of its own, no two groups that gain by joining, and
                     every group dense (runner/layers.py, the checks of the seeds lane).

An objective is ("modularity", 1.0) or ("cpm", gamma); a quality is on the scale of the entries, the diagonal counted.
"""
from __future__ import annotations

import math
import random
from bisect import bisect, insort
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


def _settle(n, adj, size, gamma, rng, lab=None, was=None) -> list[int]:
    """A division no single node and no two joined groups can improve, by moves in random order from `lab` or a random start.
    `was`: a division that this function returned and `lab` was made from. Then only what is in or beside a group that has changed
    since can gain, and nothing else is looked at."""
    lab, ties = (lab, 0.0) if lab else _start(n, adj, rng)
    fresh = None if was is None else {x for v in range(n) if lab[v] != was[v] for x in (lab[v], was[v])}     # the changed groups, None all
    total, count = [0] * (n + 1), [0] * (n + 1)
    for v in range(n):
        total[lab[v]] += size[v]
        count[lab[v]] += 1
    empty = [c for c in range(n + 1) if not count[c]]
    greedy = rng.random()
    while True:
        if fresh is None:
            queue = list(range(n))
        else:
            inside = [v for v in range(n) if lab[v] in fresh]
            queue = sorted({*inside, *(u for v in inside for u, _w in adj[v])})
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
            if fresh is not None:
                fresh |= {old, c}
            lab[u] = c
            for v, _w in adj[u]:
                if lab[v] != c and v not in waiting:
                    waiting.add(v)
                    queue.insert(rng.randrange(len(queue) + 1), v)
        between: dict = {}
        for u in range(n):
            a = lab[u]
            if fresh is None or a in fresh:
                for v, w in adj[u]:
                    b = lab[v]
                    if a < b or a > b and fresh is not None and b not in fresh:         # each tie from one of its ends
                        between[min(a, b), max(a, b)] = between.get((min(a, b), max(a, b)), 0) + w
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
        fresh = None if fresh is None else set(into.values())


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


def _in_order(edges) -> tuple:
    """The edges in one order, whichever the network was written in: a search that draws among them then answers from the network."""
    return tuple(sorted((min(u, v), max(u, v), w) for u, v, w in edges))


def stable_span(n, edges, objective, work=600_000) -> tuple[float, float] | None:
    """The lowest and the highest quality among the divisions with every guarantee of a stable iteration that a search from random
    starts finds (at most 4,000 runs, the same ones every time, in whatever order the edges come); None where it finds none. There
    may be some beyond."""
    return _stable_span(n, _in_order(edges), objective, work)


@lru_cache(maxsize=32)
def _stable_span(n, edges, objective, work) -> tuple[float, float] | None:
    from runner import layers
    size, gamma, _two_m = _sizes(n, edges, objective)
    adj: list[list] = [[] for _ in range(n)]
    for u, v, w in edges:
        adj[u].append((v, w))
        adj[v].append((u, w))
    g = layers.SimpleGraph(n, edges, True)
    rng, low, high = random.Random(n), math.inf, -math.inf
    for _ in range(min(4_000, work // (n + len(edges)))):
        lab = _settle(n, adj, size, gamma, rng)
        q = quality(n, edges, lab, objective)
        if not low <= q <= high:
            if _guaranteed(g, objective, lab):
                low, high = min(low, q), max(high, q)
    return (low, high) if high > -math.inf else None


def _leiden(n, nbrs, size, gamma, rng) -> list[int]:
    """A division from the whole method, iterated until nothing changes, as the paper describes it (Traag, Waltman and van Eck 2019):
    single nodes move, each group is refined into well connected parts, and the parts are the nodes of the next level. What the
    paper leaves open is drawn once a run: a node moves to the best group or to any that gains, a part joins the one that gains
    most, one drawn at the paper's theta of 0.01, or that of a neighbour drawn at random if it may."""
    greedy, joining = 1.0 if rng.random() < 0.7 else rng.random(), rng.random()
    lab, changed, eps = list(range(n)), True, 1e-9
    for _iteration in range(50):            # each one gains, so it ends of itself: a guard against rounding alone
        if not changed:
            break
        changed, near, own, at = False, nbrs, size, list(range(n))
        group = _named(lab)
        while True:
            k = len(near)
            total, count = [0] * (k + 1), [0] * (k + 1)
            for v in range(k):
                total[group[v]] += own[v]
                count[group[v]] += 1
            empty = [c for c in range(k + 1) if not count[c]]
            queue, waiting = rng.sample(range(k), k), [True] * k
            for u in queue:                 # it grows while it is read
                waiting[u] = False
                to: dict = {}
                for v, w in near[u].items():
                    to[group[v]] = to.get(group[v], 0) + w
                old, pull = group[u], gamma * own[u]
                stay = to.get(old, 0) - pull * (total[old] - own[u]) + eps
                better = [(w - pull * total[c], c) for c, w in to.items() if c != old and w - pull * total[c] > stay]
                if count[old] > 1 and stay < 0:
                    better.append((0, empty[-1]))
                if not better:
                    continue
                c = (max(better) if greedy == 1 or rng.random() < greedy else rng.choice(better))[1]
                if not count[c]:
                    empty.pop()
                for x, by in ((old, -1), (c, 1)):
                    total[x] += by * own[u]
                    count[x] += by
                if not count[old]:
                    total[old] = 0
                    empty.append(old)
                group[u], changed = c, True
                for v in near[u]:
                    if group[v] != c and not waiting[v]:
                        waiting[v] = True
                        queue.append(v)
            part, weight, alone, merged = list(range(k)), list(own), [True] * k, False
            out = [sum(w for v, w in near[u].items() if group[v] == group[u]) for u in range(k)]     # of each part to the rest of its group
            for u in rng.sample(range(k), k):
                whole = total[group[u]]
                if not alone[u] or count[group[u]] < 2 or out[u] < gamma * own[u] * (whole - own[u]) - eps:
                    continue
                to = {}
                for v, w in near[u].items():
                    if group[v] == group[u]:
                        to[part[v]] = to.get(part[v], 0) + w
                may = [(w - gamma * own[u] * weight[c], c) for c, w in to.items()]
                may = [(g, c) for g, c in may if g >= -eps and out[c] >= gamma * weight[c] * (whole - weight[c]) - eps]
                if not may:
                    continue
                if joining < 0.3:
                    c = max(may)[1]
                elif joining < 0.6:
                    top = max(may)[0]
                    c = rng.choices([c for _g, c in may], [math.exp((g - top) / THETA) for g, _c in may])[0]
                elif (c := part[rng.choice([v for v in near[u] if group[v] == group[u]])]) not in [c for _g, c in may]:
                    continue
                part[u], alone[u], alone[c], merged = c, False, False, True
                out[c] += out[u] - 2 * to[c]
                weight[c] += own[u]
            if not merged:
                break
            name: dict = {}
            into, first = [name.setdefault(c, len(name)) for c in part], {}
            rows: list[dict] = [{} for _ in name]
            sizes, groups = [0] * len(name), [0] * len(name)
            for u, a in enumerate(into):
                sizes[a] += own[u]
                groups[a] = first.setdefault(group[u], len(first))
                for v, w in near[u].items():
                    if into[v] != a:
                        rows[a][into[v]] = rows[a].get(into[v], 0) + w
            at, near, own, group = [into[x] for x in at], rows, sizes, groups
        lab = [group[x] for x in at]
    return lab


def _named(lab) -> list[int]:
    """The labels of a division as whole numbers in the order in which they are first met."""
    names: dict = {}
    return [names.setdefault(x, len(names)) for x in lab]


def _guaranteed(g, objective, lab) -> bool:
    """Whether the division has every guarantee of a stable iteration, each checked exactly."""
    from runner import layers
    spec = {"objective": objective[0], "resolution": objective[1], "slack": SLACK}
    return all(layers.PROPERTIES[p](g, _named(lab), spec) == (True, "") for p in GUARANTEES)


@lru_cache(maxsize=32)
def networkx_unstable(n, edges, objective, seeds) -> tuple[bool, frozenset]:
    """Of the divisions that NetworkX's one iteration ends in, seed by seed, asked for the guarantees of a stable one themselves:
    whether one of them lacks some; and the rows (quality, groups) of those that do, but for a row that another of them has with all."""
    from runner import layers
    g, stable, short = layers.SimpleGraph(n, edges, True), set(), set()
    for s in range(seeds):
        lab = _one_iteration(n, edges, objective, s)
        (stable if _guaranteed(g, objective, lab) else short).add((round(quality(n, edges, lab, objective), 10), float(len(set(lab)))))
    return bool(short), frozenset(short - stable)


def _nearest(rows_of, goal, two_m, wide) -> list:
    """The `wide` rows nearest to `goal`, one group more or less counting as much as one tie inside or outside the groups."""
    out: list = []
    for k in sorted(rows_of, key=lambda k: (abs(k - goal[1]), k)):
        far = abs(k - goal[1])
        if len(out) == wide and out[-1][0] < far:
            break
        at = bisect(rows_of[k], (goal[0], k))
        out = sorted(out + [(abs(r[0] - goal[0]) * two_m + far, r) for r in rows_of[k][max(0, at - wide):at + wide]])[:wide]
    return [r for _d, r in out]


def unseen(n, edges, objective, rows, work=40_000_000) -> frozenset:
    """Those of `rows` (quality, groups) for which the search found no division of the network with every guarantee of a
    stable iteration of the Leiden method, each division found being checked for them exactly; on a path of more than 400
    nodes those that no such division can have (on_a_path). A row that is returned may still be that of a stable division.

    The answer follows from the network, whatever the order of its edges, and `rows`, and from no other call: ask for one sample at a time, for the rows it
    looks for lead the search, and those of another sample would lead it elsewhere.

    It goes in turns, each of twice as many runs as the one before, 1,500 in the first, and begins none after 200,000 runs in all, or
    `work` / (nodes and edges) where that is less. A fifth of a turn starts afresh: in turn the whole method (_leiden), whose rows come about
    as often as a library's do, moves of nodes and groups from the single nodes, and the same from random starts; no one of the
    three reaches all that the others do. The rest starts beside divisions met before that are near a missing row (_beside): from the
    nearest 12, 50 or 200, since the nearest ones can be a dead end. On samples of 200 seeds of networks of 30 to 80 nodes
    each turn halves at least what is missing. So a turn that leaves three quarters of it ends the search where that is more than a tenth of all rows:
    they are rows that no stable division has, or the network has more divisions than can be come upon.

    What the answer is worth, measured on random networks (as many ties as chance gives, four blocks, trees and rings with chords) with
    samples of 200 seeds of python-igraph, modularity and the CPM quality at 0.1: 16 networks of 30 to 62 nodes and 6 of 184 to 240.
    Iterated until nothing changes, no row of 32 samples was returned on the small ones, and some were of 4 of 12 samples on the large ones,
    where nearly every seed has a row of its own (187 to 196 of up to 199 rows). After one iteration, two, or Louvain's method, of the rows of
    which no division with the guarantees was among python-igraph's own, 1,041 of 2,629 (40%) passed on the small ones and 792 of
    2,415 (33%) on the large ones, and 12 of 62 and 7 of 16 such samples passed whole: another division, a stable one, has the row.
    So a row that is not returned is one that a stable division has, and says little of the division that the library returned: a
    rule that rests on it holds a side in part (fuzz/causes.py ROWS)."""
    return _unseen(n, _in_order(edges), objective, frozenset(rows), work)


@lru_cache(maxsize=32)          # of identical calls alone: what it holds is what the search would return again
def _unseen(n, edges, objective, rows, work) -> frozenset:
    from runner import layers
    if objective == ("modularity", 1.0) and n > 400 and _is_path(n, edges):       # too many divisions to come upon each
        return frozenset(r for r in rows if not on_a_path(n - 1, *r))
    size, gamma, two_m = _sizes(n, edges, objective)
    nbrs: list[dict] = [{} for _ in range(n)]
    for u, v, w in edges:
        nbrs[u][v] = nbrs[v][u] = w
    adj, g = [list(x.items()) for x in nbrs], layers.SimpleGraph(n, edges, True)
    left, rng, failed = set(rows), random.Random(n), set()
    pool: dict = {}                         # a division for each row met, and those rows in order, by the number of groups
    rows_of: dict = {}
    runs, turn, most = 0, 300, min(200_000, work // (n + len(edges)))
    while left and runs < most:
        before = len(left)
        for i in range(5 * turn):
            if i < turn:
                lab = _leiden(n, nbrs, size, gamma, rng) if i % 3 == 0 else _settle(n, adj, size, gamma, rng, list(range(n)) if i % 3 == 1 else None)
            else:                           # a division near one that is missing is one move and what follows from it away
                if i % 8 == 0 or i == turn:
                    goal, wide = rng.choice(sorted(left)), rng.choice((12, 50, 200))
                    near = _nearest(rows_of, goal, two_m, wide)
                was = pool[rng.choice(near)]
                lab = _settle(n, adj, size, gamma, rng, _beside(n, adj, was, rng), was)
            q, k = quality(n, edges, lab, objective), len(set(lab))
            row = round(q, 10), k
            if row not in pool:
                insort(rows_of.setdefault(k, []), row)
            pool[row] = lab
            hit = [r for r in left if r[1] == k and abs(r[0] - q) <= 2e-9]
            if hit and (key := tuple(_named(lab))) not in failed:
                if _guaranteed(g, objective, lab):
                    left.difference_update(hit)
                    if not left:
                        break
                else:
                    failed.add(key)
        runs, turn = runs + 5 * turn, 2 * turn
        if 10 * len(left) > len(rows) and 4 * len(left) > 3 * before:
            break
    return frozenset(left)
