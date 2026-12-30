"""What the answer of every timed measure must be, from the graph file and PATH.sources alone, with no tool in
between. bench/rounds.py puts it in the cell record (`reference`), bench/verdict.py holds the digest to it.

A value per node is held to three numbers, node v having the value x(v):

    sum         the sum of x(v)
    id_sum      the sum of v * x(v): moves when any amount moves from one node to another
    at_sources  x at the shared sources themselves, in the order of PATH.sources

so that zeroing, scaling, exchanging or replacing the values is seen, not only a wrong total. The measures
(`FORMS` lists the answers each accepts; measures.yaml `work: reference` says who may give which):

- bfs: x(v) is the depth of v in the search from the first source, -1 when it is not reached; `reached`.
- components: x(v) is the smallest node id in the weak component of v (labels differ between tools, the
  parts do not); `components`, the number of parts. A tool that returns the number alone is held to it.
- triangles: x(v) is the number of triangles at v, or its local clustering coefficient 2 t / (d (d - 1)),
  0 below two neighbours: both of the simple undirected skeleton. A tool that returns one total: `triangles`.
- closeness: from r(v), the number of other nodes v reaches along out-arcs, and s(v), the sum of the
  distances to them: `reachable` r / s, `wasserman-faust` (r / (n - 1)) (r / s), both 0 where r = 0, and
  `freeman` (n - 1) / s where r = n - 1, else 0. The searches are the same.
- pagerank: damping 0.85, the mass of nodes without out-arcs spread evenly. `solved` is the fixed point,
  `iterated` the power iteration from the uniform vector, stopped at the first step whose change (sum of
  absolute differences) is below n x 1e-6, at most 100 steps: a run with fewer steps gives other values.
- betweenness from a set of sources S, each ordered pair once: x(v) = the sum over s in S and t, both
  different from v, of the share of the shortest s-t paths through v. A shortest s-t path has d(s, t) - 1
  inner nodes, so `sum` is the sum of d(s, t) - 1 over s in S and the nodes t it reaches: a whole number
  that takes a breadth-first search and nothing else.
- network_build, network_frame: an edge list: the number of edges, and over the edges (u, v) the sums of
  u + v and of u * v.
- triad_census: the 16 counts, from the listed triangles, the arcs at each node and the number of nodes.

The names of the nodes. bench/rounds.py also asks every subject for the answer on the same graph under other names
(`rename`), which it cannot have ready. `renamed` gives the reference there without computing the measure again:
the sum weighted by node id is another, and `id_bits` holds what it takes to know it (`sum` and the values at the
sources stay; of the components, whose values are ids, all three are worked out from the parts). The triad census is the same under any names, so its copies have a few pairs of arcs
exchanged as well: `exchanged` gives that graph, and its counts from the triples that the exchange touches.

Rounding. Whole numbers are compared exactly. The others are sums of products and quotients of numbers that
are never negative, so nothing cancels, each rounding adds at most 2^-53 of relative error, and `rtol` is a
bound on their number, for both sides together:
- betweenness: 8 (n + arcs + 16) 2^-53. The path counts of a node take at most one addition per arc; along a
  path the counts of the inner nodes cancel, computed as they are, so only those at the two ends stay; the
  accumulation takes at most one addition per arc and three operations per level (no more levels than
  nodes); the last sum takes one addition per node.
- closeness and clustering: 8 (n + 16) 2^-53, a few operations per node and the last sum.
- iterated PageRank: the bound of betweenness, once per step.
- solved PageRank: `atol`, because a solver stops at a residual: SOLVED on each value, on the sum, and n
  times that on id_sum.
A tool in single precision misses these bounds and is not the same work.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

SOLVED = 1e-8
DAMPING, TOL, STEPS = 0.85, 1e-6, 100
# above this many nodes times arcs the distances between all pairs are not computed, and closeness has no reference
CLOSENESS_MAX = 2e10
BLOCK = 1 << 20


def rounding(n, arcs):
    return 8 * (n + arcs + 16) * 2.0 ** -53


def digest(values, sources):
    """The three numbers of a vector, node v at values[v]. Nothing is rounded: the comparison knows the bounds."""
    x = np.asarray(values)
    x = x.astype(np.int64 if x.dtype.kind in "iub" else np.float64)
    ids = np.arange(len(x), dtype=x.dtype)
    return {"sum": x.sum().item(), "id_sum": (x * ids).sum().item(), "at_sources": [x[s].item() for s in sources]}


def id_width(n):
    """The largest k with 2^k <= n: renaming (`rename`) moves the nodes below 2^k and leaves the others."""
    return max(int(n).bit_length() - 1, 0)


def rename(nodes, mask, n):
    """The other names of `nodes` in a renamed graph: v becomes v xor mask, for v below 2^k (id_width), mask below it too.
    A block of 2^j neighbouring ids stays one, so the layout of the graph in memory, and with it the time of a
    search, stays what it was, while every answer that holds a node's id is another."""
    v = np.asarray(nodes)
    return np.where(v < (1 << id_width(n)), v ^ v.dtype.type(mask), v)


def held(values, sources):
    """`digest`, and with it what gives the id_sum under any other names (`renamed_id_sum`): `id_bits`, the sum of the
    values of the nodes below 2^k, then for every bit of an id the sum over those that have it."""
    x, k = np.asarray(values), id_width(len(values))
    x = x.astype(np.int64 if x.dtype.kind in "iub" else np.float64)[:1 << k]
    ids = np.arange(len(x))
    return digest(values, sources) | {"id_bits": [x.sum().item()] + [x[(ids >> b) & 1 == 1].sum().item() for b in range(k)]}


def renamed_id_sum(d, mask):
    """The id_sum of the renamed graph: a node without bit b of the mask gains 2^b, one with it loses as much."""
    low, bits = d["id_bits"][0], d["id_bits"][1:]
    return d["id_sum"] + sum((low - 2 * x) * (1 << b) for b, x in enumerate(bits) if mask >> b & 1)


def with_lone_node(reference, n):
    """The reference of the components of a graph of n nodes, for the graph with node n added and no edge at it: one part
    more, whose node carries its own id."""
    out = {}
    for form, d in (reference or {}).items():
        d = d | {"components": d["components"] + 1}
        if "id_sum" in d:
            d |= {"sum": d["sum"] + n, "id_sum": d["id_sum"] + n * n}
            d.pop("id_bits", None)
        out[form] = d
    return out or reference


def renamed(references, mask, labels=None, sources=()):
    """{measure: {form: what is another number on the renamed graph}}: `sum`, the values at the (renamed) sources, counts
    and a census stay. `labels`: component_labels of the graph with these `sources`; the smallest id of a part is another
    node's now, so all three numbers are."""
    out = {}
    for m, forms in references.items():
        for f, d in (forms or {}).items():
            if m == "components" and "id_sum" in d:
                new = rename(np.arange(len(labels)), mask, len(labels))
                least = np.full(len(labels), len(labels), dtype=np.int64)
                np.minimum.at(least, labels, new)
                x = least[labels]
                out.setdefault(m, {})[f] = {"sum": x.sum().item(), "id_sum": (x * new).sum().item(), "at_sources": [x[s].item() for s in sources]}
            elif "id_bits" in d:
                out.setdefault(m, {})[f] = {"id_sum": renamed_id_sum(d, mask)}
    return out


def exchanged(n, edges, draw, k):
    """(edges, census): the directed graph with up to `k` pairs of arcs a -> b, c -> d made a -> d, c -> b, and what that takes from and adds
    to the 16 counts. Every node keeps its arcs in and out, so nothing that is quick to see tells the two graphs apart, and the work is
    the same; the counts are not. `draw(m)` gives a random whole number below m."""
    e = np.asarray(edges).reshape(-1, 2).copy()
    was = e.astype(np.int64)
    keys = was[:, 0] * n + was[:, 1]
    now, moved = {}, []            # arcs made (True) and taken away (False); the rows changed
    for _ in range(50 * k if len(e) > 1 else 0):
        i, j = draw(len(e)), draw(len(e))
        (a, b), (c, d) = e[i].tolist(), e[j].tolist()
        if len({a, b, c, d}) < 4 or {i, j} & set(moved) or any(now.get(x, (keys == x[0] * n + x[1]).any()) for x in ((a, d), (c, b))):
            continue
        e[i, 1], e[j, 1] = d, b
        now |= {(a, b): False, (c, d): False, (a, d): True, (c, b): True}
        moved += [i, j]
        if len(moved) == 2 * k:
            break
    ends = sorted({v for x in now for v in x})
    before, after = ({(u, v) for u, v in x[np.isin(x, ends).any(axis=1)].tolist() if u != v} for x in (was, e))
    near = {v: set() for v in ends}
    for u, v in before | after:
        for x, y in ((u, v), (v, u)):
            if x in near:
                near[x].add(y)
    change, triples = dict.fromkeys(MAN, 0), set()
    for u, v in {tuple(sorted(x)) for x in now}:
        beside = (near[u] | near[v]) - {u, v}
        triples |= {tuple(sorted((u, v, w))) for w in beside}
        for arcs, sign in ((before, -1), (after, 1)):   # the pair, and a node tied to neither
            change[("003", "012", "102")[((u, v) in arcs) + ((v, u) in arcs)]] += sign * (n - 2 - len(beside))
    for t in triples:
        for arcs, sign in ((before, -1), (after, 1)):
            change[triad(t, arcs)] += sign
    return e, [change[x] for x in MAN]


def triad(t, arcs):
    """The MAN type of the three nodes `t`."""
    pairs = [((u, v) in arcs, (v, u) in arcs) for u, v in ((t[0], t[1]), (t[0], t[2]), (t[1], t[2]))]
    outs = [sum((x, y) in arcs for y in t if y != x) for x in t]
    ins = [sum((y, x) in arcs for y in t if y != x) for x in t]
    m, a = sum(x and y for x, y in pairs), sum(x != y for x, y in pairs)
    name = f"{m}{a}{3 - m - a}"
    lone = next((k for k, (x, y) in zip((2, 1, 0), pairs) if x and y), None)     # the node outside the mutual pair
    kind = {"021": "D" if 2 in outs else "U" if 2 in ins else "C",
            "111": "D" if lone is not None and outs[lone] else "U",              # D: the third node's arc points into the pair
            "030": "C" if outs == [1, 1, 1] else "T",
            "120": "D" if lone is not None and outs[lone] == 2 else "U" if lone is not None and ins[lone] == 2 else "C"}
    return name + kind.get(name, "")


class Graph:
    """The arcs of a graph file: the out-arcs of node u are head[first[u]:first[u + 1]], ascending."""

    def __init__(self, n, directed, edges, sources):
        self.n, self.directed, self.sources = int(n), bool(directed), [int(s) for s in sources]
        e = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
        self.edges = e[e[:, 0] != e[:, 1]]
        self.first, self.head = self._arcs(self.edges if directed else self._both(self.edges))

    @staticmethod
    def _both(e):
        return np.concatenate([e, e[:, ::-1]])

    def _arcs(self, e):
        keys = np.unique(e[:, 0] * self.n + e[:, 1])
        tail, head = keys // max(self.n, 1), keys % max(self.n, 1)
        return np.concatenate([[0], np.cumsum(np.bincount(tail, minlength=self.n))]), head

    @property
    def skeleton(self):
        """(first, head) of the simple undirected graph."""
        if not hasattr(self, "_skeleton"):
            self._skeleton = self._arcs(self._both(self.edges)) if self.directed else (self.first, self.head)
        return self._skeleton


def out_of(first, head, nodes):
    """(tail, head) of the arcs that leave `nodes`."""
    size = first[nodes + 1] - first[nodes]
    start = np.repeat(first[nodes] - np.concatenate([[0], np.cumsum(size)[:-1]]), size)
    return np.repeat(nodes, size), head[start + np.arange(len(start))]


# ---- the measures ------------------------------------------------------------------------------

def depths(first, head, s):
    d = np.full(len(first) - 1, -1, dtype=np.int64)
    d[s], front, level = 0, np.array([s]), 0
    while len(front):
        _, to = out_of(first, head, front)
        front, level = np.unique(to[d[to] < 0]), level + 1
        d[front] = level
    return d


def bfs(g):
    d = depths(g.first, g.head, g.sources[0])
    return {"depths": {"rtol": 0, "reached": int((d >= 0).sum())} | held(d, g.sources)}


def component_labels(g):
    first, head = g.skeleton
    label = np.where(np.diff(first) == 0, np.arange(g.n), -1)
    for s in np.flatnonzero(label < 0):
        if label[s] < 0:
            label[s], front = s, np.array([s])
            while len(front):
                _, to = out_of(first, head, front)
                front = np.unique(to[label[to] < 0])
                label[front] = s
    return label


def components(g):
    x = component_labels(g)
    k = len(np.unique(x))
    return {"parts": {"rtol": 0, "components": k} | digest(x, g.sources), "number": {"rtol": 0, "components": k}}


def listed_triangles(g):
    """Every triangle of the skeleton once, in blocks of about BLOCK: (u, v, w) arrays."""
    first, head = g.skeleton
    deg = np.diff(first)
    rank = np.empty(g.n, dtype=np.int64)
    rank[np.lexsort((np.arange(g.n), deg))] = np.arange(g.n)
    tail = np.repeat(np.arange(g.n), deg)
    up = rank[tail] < rank[head]  # each edge from its end of lower degree: few arcs leave any node
    tail, head = tail[up], head[up]
    first = np.concatenate([[0], np.cumsum(np.bincount(tail, minlength=g.n))])
    mark = np.zeros(g.n, dtype=bool)
    kept, size = [], 0
    for u in np.flatnonzero(np.diff(first) > 1):
        near = head[first[u]:first[u + 1]]
        mark[near] = True
        v, w = out_of(first, head, near)
        hit = mark[w]
        if hit.any():
            kept.append((np.full(int(hit.sum()), u), v[hit], w[hit]))
            size += len(kept[-1][0])
        mark[near] = False
        if size > BLOCK:
            yield tuple(np.concatenate(x) for x in zip(*kept))
            kept, size = [], 0
    if kept:
        yield tuple(np.concatenate(x) for x in zip(*kept))


def triangles(g):
    t = np.zeros(g.n, dtype=np.int64)
    for block in listed_triangles(g):
        for x in block:
            t += np.bincount(x, minlength=g.n)
    d = np.diff(g.skeleton[0])
    c = np.where(d > 1, 2 * t / np.maximum(d * (d - 1), 1), 0.0)
    return {"counts": {"rtol": 0} | held(t, g.sources), "clustering": {"rtol": rounding(g.n, 0)} | held(c, g.sources),
            "total": {"rtol": 0, "triangles": int(t.sum()) // 3}}


def near_blocks(g, size):
    """The nodes in blocks of at most `size`, each grown from one node along the edges: targets that lie
    close together are met by a narrow band of nodes at each level of a search."""
    first, head = g.skeleton
    free = np.ones(g.n, dtype=bool)
    block, room = [], size
    for s in range(g.n):
        front = np.array([s])[free[s:s + 1]]
        while len(front):
            front = front[:room]
            free[front] = False
            block.append(front)
            room -= len(front)
            if room == 0:
                yield np.concatenate(block)
                block, room = [], size
                break  # what is left near it starts a block of its own
            _, to = out_of(first, head, front)
            front = np.unique(to[free[to]])
    if block:
        yield np.concatenate(block)


def distance_sums(g, words=16):
    """(r, s): for every node the number of other nodes it reaches along out-arcs and the sum of the
    distances to them. Searched backwards from 64 x words targets at a time, one bit each."""
    r, s = np.zeros(g.n, dtype=np.int64), np.zeros(g.n, dtype=np.int64)
    tail = np.repeat(np.arange(g.n), np.diff(g.first))
    for t in near_blocks(g, 64 * words):
        bit = np.arange(len(t))
        seen = np.zeros((g.n, words), dtype=np.uint64)
        seen[t, bit // 64] = np.uint64(1) << (bit % 64).astype(np.uint64)
        nodes, front, level = t, seen[t], 0  # the nodes that hold a new bit, and those bits
        place = np.full(g.n, -1, dtype=np.int64)
        while len(nodes):
            level += 1
            place[nodes] = np.arange(len(nodes))
            to = place[g.head]
            use = to >= 0
            place[nodes] = -1
            at, to = tail[use], to[use]
            if not len(at):
                break
            starts = np.flatnonzero(np.diff(at, prepend=-1))
            at = at[starts]
            new = np.bitwise_or.reduceat(front[to], starts, axis=0) & ~seen[at]
            count = np.bitwise_count(new).sum(axis=1, dtype=np.int64)
            keep = count > 0
            nodes, front, count = at[keep], new[keep], count[keep]
            r[nodes] += count
            s[nodes] += level * count
            seen[nodes] |= front
    return r, s


def closeness(g):
    if g.n * len(g.head) > CLOSENESS_MAX:
        return None
    r, s = distance_sums(g)
    some = np.maximum(s, 1)
    reach = r / some
    forms = {"reachable": reach, "wasserman-faust": r / max(g.n - 1, 1) * reach,
             "freeman": np.where(r == g.n - 1, (g.n - 1) / some, 0.0)}
    return {k: {"rtol": rounding(g.n, 0)} | held(x, g.sources) for k, x in forms.items()}


def pagerank(g):
    out = np.diff(g.first)
    tail = np.repeat(np.arange(g.n), out)
    none, n = out == 0, g.n

    def step(x):
        y = np.bincount(g.head, weights=x[tail] / out[tail], minlength=n)
        return DAMPING * (y + x[none].sum() / n) + (1 - DAMPING) / n
    x, steps, found = np.full(n, 1.0 / n), 0, None
    for steps in range(1, 400):
        y = step(x)
        change, x = np.abs(y - x).sum(), y
        if found is None and change < n * TOL:
            found = {"rtol": steps * rounding(n, len(g.head)), "steps": steps} | held(x, g.sources)
        if steps == STEPS and found is None:
            found = {}  # the iteration does not converge in the steps allowed: no answer to hold it to
        if change < 1e-15 and found is not None:
            break
    solved = {"rtol": 0, "atol": {"sum": SOLVED, "id_sum": n * SOLVED, "at_sources": SOLVED}} | held(x, g.sources)
    return {"solved": solved} | ({"iterated": found} if found else {})


def accumulate(g, sources=None):
    """(values, pairs): Brandes' accumulation from the sources, and the whole number the distances alone give."""
    total, pairs = np.zeros(g.n), 0
    for s in g.sources if sources is None else sources:
        dist = np.full(g.n, -1, dtype=np.int64)
        paths = np.zeros(g.n)
        dist[s], paths[s] = 0, 1.0
        front, d, levels = np.array([s]), 0, []
        while len(front):
            tail, to = out_of(g.first, g.head, front)
            new = to[dist[to] < 0]
            dist[new] = d + 1
            on = dist[to] == d + 1
            tail, to = tail[on], to[on]
            np.add.at(paths, to, paths[tail])
            levels.append((tail, to))
            front, d = np.unique(new), d + 1
            pairs += len(front) * (d - 1)
        dep = np.zeros(g.n)
        for tail, to in reversed(levels):
            np.add.at(dep, tail, paths[tail] / paths[to] * (1 + dep[to]))
        dep[s] = 0
        total += dep
    return total, int(pairs)


def betweenness(g):
    """None when there is no reference: path counts beyond double precision's range, or an accumulation
    that misses the whole number."""
    with np.errstate(all="ignore"):
        values, pairs = accumulate(g)
    rtol = rounding(g.n, len(g.head))
    got = held(values, g.sources)
    if not abs(got["sum"] - pairs) <= rtol * pairs < math.inf:  # also when not a number
        return None
    return {"pairs": got | {"sum": pairs, "rtol": rtol}}


def triad_census(g):
    """The 16 counts in MAN order. Closed triads from the list of triangles; open ones (two arms at a
    centre) from the arcs at each node, less those that a triangle closes; the rest from the dyads."""
    n = g.n
    keys = np.repeat(np.arange(n), np.diff(g.first)) * n + g.head

    def arc(u, v):
        k = u * n + v
        at = np.minimum(np.searchsorted(keys, k), max(len(keys) - 1, 0))
        return keys[at] == k if len(keys) else np.zeros(len(k), dtype=bool)
    # arms seen from a centre: M both arcs, O the centre's own arc, I an arc to the centre
    names = {("O", "O"): "021D", ("I", "I"): "021U", ("I", "O"): "021C", ("I", "M"): "111D", ("M", "O"): "111U", ("M", "M"): "201"}
    out, closed = dict.fromkeys(MAN, 0), dict.fromkeys(names, 0)
    tri = tri_m = 0  # the triangles, and the mutual pairs in them
    for uvw in listed_triangles(g):
        a = {(i, j): arc(uvw[i], uvw[j]) for i in range(3) for j in range(3) if i != j}
        for c in range(3):
            p, q = (np.where(a[c, x] & a[x, c], "M", np.where(a[c, x], "O", "I")) for x in range(3) if x != c)
            for (s, t) in names:
                closed[s, t] += int((((p == s) & (q == t)) | ((p == t) & (q == s))).sum())
        mutual = sum((a[i, j] & a[j, i]).astype(np.int64) for i, j in ((0, 1), (0, 2), (1, 2)))
        outs = np.stack([sum(a[i, j].astype(np.int64) for j in range(3) if j != i) for i in range(3)])
        ins = np.stack([sum(a[j, i].astype(np.int64) for j in range(3) if j != i) for i in range(3)])
        total = outs.sum(axis=0)
        ring = (total == 3) & (outs == 1).all(axis=0) & (ins == 1).all(axis=0)
        four = (total == 4) & (mutual == 1)
        # the node outside the mutual pair sends two arcs (120D), receives two (120U) or one each (120C)
        down, up = four & ((outs == 2) & (ins == 0)).any(axis=0), four & ((ins == 2) & (outs == 0)).any(axis=0)
        for name, which in (("300", total == 6), ("210", total == 5), ("030C", ring), ("030T", (total == 3) & ~ring),
                            ("120D", down), ("120U", up), ("120C", four & ~down & ~up)):
            out[name] += int(which.sum())
        tri += len(total)
        tri_m += int(mutual.sum())
    tails = np.repeat(np.arange(n), np.diff(g.first))
    both = arc(g.head, tails)
    m = np.bincount(tails[both], minlength=n).astype(object)
    o = np.bincount(tails[~both], minlength=n).astype(object)
    i = np.bincount(g.head[~both], minlength=n).astype(object)
    of = {"M": m, "O": o, "I": i}
    for (s, t), name in names.items():
        pairs = (of[s] * (of[s] - 1) // 2 if s == t else of[s] * of[t]).sum()
        out[name] = int(pairs) - closed[s, t]
    mut, asym = int(both.sum()) // 2, int((~both).sum())
    # each dyad with each third node: a triad with k arcs-bearing dyads is met k times
    out["102"] = mut * (n - 2) - out["111D"] - out["111U"] - 2 * out["201"] - tri_m
    out["012"] = asym * (n - 2) - 2 * (out["021D"] + out["021U"] + out["021C"]) - out["111D"] - out["111U"] - (3 * tri - tri_m)
    out["003"] = n * (n - 1) * (n - 2) // 6 - sum(out.values())
    return {"census": {"rtol": 0, "census": [out[k] for k in MAN]}}


def edge_list(g):
    u, v = g.edges[:, 0], g.edges[:, 1]
    x = {"rtol": 0, "edges": len(u), "ends_sum": int((u + v).sum()), "ends_product_sum": int((u * v).sum())}
    return {"network": x | {"nodes": g.n}, "frame": x}


MAN = ["003", "012", "102", "021D", "021U", "021C", "111D", "111U", "030T", "030C", "201", "120D", "120U", "120C", "210", "300"]
MEASURES = {"bfs": bfs, "components": components, "triangles": triangles, "closeness": closeness, "pagerank": pagerank,
            "betweenness": betweenness, "triad_census": triad_census,
            "network_build": edge_list, "network_frame": edge_list}


def reference(measure, g):
    """{form: {key: value, ..., rtol, atol}} of one measure on Graph g, or None where there is none."""
    return MEASURES[measure](g)


def of_file(path, sha256, measures):
    """{measure: reference} of an edge file. Kept in PATH.reference.json, for this file, these sources and this
    code: a job times the same graph in both thread modes."""
    n, directed, edges = common.read_edges(path)
    g = Graph(n, directed, edges, common.pick_sources(None, n, "", graph_path=path))
    with open(__file__, "rb") as f:
        key = hashlib.sha256(json.dumps([sha256, g.sources]).encode() + f.read()).hexdigest()
    kept = path + ".reference.json"
    try:
        with open(kept) as f:
            have = json.load(f)
    except (OSError, ValueError):
        have = {}
    have = have if have.get("key") == key else {"key": key}
    for m in measures:
        if m not in have:
            t = time.process_time()
            have[m] = reference(m, g)
            have.setdefault("cpu_seconds", {})[m] = round(time.process_time() - t, 2)
    with open(kept + ".part", "w") as f:
        json.dump(have, f)
    os.replace(kept + ".part", kept)
    return {m: have[m] for m in measures}


def of_group(names, spec, cache):
    """Compute and keep every reference of these graphs (the bench workflow does it once per group, in a job of
    its own, and hands the PATH.reference.json files to the jobs that time)."""
    import graphs
    import yaml
    with open(os.path.join(HERE, "measures.yaml")) as f:
        measures = yaml.safe_load(f)["measures"]
    for name in names:
        path = graphs.materialize(name, spec["graphs"][name], spec["seed"], cache)
        directed, model = common.read_header(path)[1], bool(spec["graphs"][name].get("model"))
        t = time.process_time()
        of_file(path, graphs.sha256(path), [m for m, d in measures.items() if (d.get("work") or {}).get("reference") and bool(d.get("model")) == model
                                            and (directed or d.get("applies_to") != "directed")])
        with open(path + ".reference.json") as f:
            took = json.load(f)["cpu_seconds"]
        print(f"{name}: {time.process_time() - t:.0f} s of CPU time (" + ", ".join(f"{m} {s:.0f}" for m, s in took.items() if s >= 1) + ")", flush=True)


def main():
    """Without --group: write bench/results/hosted-references.json, the references of the published records that
    were made before a record held its own, for the measures whose digest in them is whole. With --group: compute
    the references of every graph of a group of graphs.yaml and keep them beside the graphs in the cache."""
    import gzip

    import graphs
    import yaml
    ap = argparse.ArgumentParser(description=main.__doc__)
    ap.add_argument("--records", default=os.path.join(HERE, "results", "hosted-cells.jsonl.gz"))
    ap.add_argument("--cache", default=os.environ.get("BENCH_CACHE", os.path.expanduser("~/.cache/net-oracles-bench")))
    ap.add_argument("--out", default=os.path.join(HERE, "results", "hosted-references.json"))
    ap.add_argument("--group", help="graph group of graphs.yaml")
    a = ap.parse_args()
    with open(os.path.join(HERE, "graphs.yaml")) as f:
        spec = yaml.safe_load(f)
    if a.group:
        return of_group(spec["groups"][a.group]["graphs"], spec, a.cache)
    whole = {"components": "components", "triad_census": "census"}  # measure -> the digest key that is all of an answer
    want = {}
    with gzip.open(a.records, "rt") as f:
        for r in map(json.loads, f):
            if r["kind"] == "cell" and "reference" not in r and whole.get(r["entry"]) in (r.get("digest") or {}):
                want.setdefault((r["graph"]["name"], r["graph"]["sha256"]), set()).add(r["entry"])
    out = {}
    for (name, sha), measures in sorted(want.items()):
        path = graphs.materialize(name, spec["graphs"][name], spec["seed"], a.cache)
        if graphs.sha256(path) != sha:
            sys.exit(f"{name}: not the graph of the records")
        out[sha] = of_file(path, sha, sorted(measures))
        print(name, ", ".join(sorted(measures)), flush=True)
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main()
