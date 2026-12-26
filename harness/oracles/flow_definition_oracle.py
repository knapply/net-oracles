#!/usr/bin/env python3
"""Definition oracle for maximum flows, minimum cuts, minimum-cost flows,
and Gomory-Hu trees.

By the max-flow min-cut theorem (Ford and Fulkerson 1956) the maximum flow
value is the least capacity of a cut, so it is found here by evaluating
the capacity of every node subset S (the arcs leaving S, or the edges with
one end in S if undirected) with numpy, on fixtures of at most MAX_NODES
nodes. On larger networks a flow in whole numbers is raised along shortest
augmenting paths until none is left; it is a maximum flow, and the cut a
minimum cut, because the flow's value is that cut's capacity (whole_flow).
The minimum cuts of a network are closed under union and
intersection, so the smallest and largest source sides are the
intersection and the union of every minimum cut's source side. Node cuts
are found by trying node sets in increasing size. Minimum-cost flows are
found in whole numbers, and shown to be of least cost by the potentials
of the nodes (least_cost_flow).

The flow problem of a fixture (terminals, capacities, costs, node
capacities) is the one manifest/flow.yaml describes.
Too few nodes for the terminals is no flow problem (unit.Refused); adjacent terminals have no node cut (NA).

    python3 oracles/flow_definition_oracle.py
"""

from __future__ import annotations

import heapq
import itertools
import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, NA, applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "flow"
MAX_NODES = 20
GH_MAX_NODES = 20
MISSING = NA             # adjacent terminals: no node set separates them (written NA)
NO_FLOW = "fewer nodes than terminals: a source would be a sink, no flow problem"


def problem(fx, multi=False):
    if multi:
        if fx.n < 4:
            return None
        s, t = [0, 1], [fx.n - 2, fx.n - 1]
    else:
        if fx.n < 2:
            return None
        s, t = [0], [fx.n - 1]
    m = len(fx.src)
    cap = list(fx.weights) if fx.weighted else [1.0] * m
    cost = [float((7 * e) % 11 - 3) for e in range(m)]
    return s, t, cap, cost


def cut_capacities(fx, cap):
    """Capacity of every node subset S (bit v of the index = v in S)."""
    n = fx.n
    idx = np.arange(1 << n, dtype=np.int64)
    bits = [((idx >> v) & 1).astype(bool) for v in range(n)]
    total = np.zeros(1 << n)
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b or cap[e] == 0:
            continue
        if fx.directed:
            crossing = bits[a] & ~bits[b]
        else:
            crossing = bits[a] ^ bits[b]
        total += np.where(crossing, cap[e], 0.0)
    return idx, total


def feasible_mask(idx, sources, sinks):
    mask = np.ones(len(idx), dtype=bool)
    for v in sources:
        mask &= ((idx >> v) & 1).astype(bool)
    for v in sinks:
        mask &= ~((idx >> v) & 1).astype(bool)
    return mask


def exact_capacities(fx, cap, sides):
    """The capacity of each node subset in `sides` as an integer, all in one unit: the capacities are taken as
    the decimals they are written as, so that two sums equal on paper are equal here."""
    exact = [Fraction(repr(float(c))) for c in cap]
    unit_ = math.lcm(*(c.denominator for c in exact))
    total = np.zeros(len(sides), dtype=object)
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b or cap[e] == 0:
            continue
        ina, inb = (sides >> a) & 1, (sides >> b) & 1
        crossing = (ina > inb) if fx.directed else (ina != inb)
        total[crossing] += int(exact[e] * unit_)
    return total


def min_cuts(fx, sources, sinks, cap):
    """The least capacity, and the union and the intersection of the source sides that reach it exactly: a cut
    above the minimum by however little is not a minimum cut. The tolerance only picks what is summed exactly."""
    idx, total = cut_capacities(fx, cap)
    mask = feasible_mask(idx, sources, sinks)
    best = total[mask].min()
    near = 1e-9 * max(1.0, sum(abs(c) for c in cap))
    sides = idx[mask & (total <= best + near)]
    exact = exact_capacities(fx, cap, sides)
    sides = sides[exact == exact.min()]
    union = np.bitwise_or.reduce(sides)
    inter = np.bitwise_and.reduce(sides)
    return best, int(union), int(inter)


def whole_flow(fx, sources, sinks, cap):
    """maximum_flow with its value as a double."""
    found = maximum_flow(fx, sources, sinks, cap)
    return None if found is None else (float(found[0]), *found[1:])


def maximum_flow(fx, sources, sinks, cap):
    """What min_cuts returns, the value a fraction, for a network of any size: capacities as whole numbers in one unit (each the decimal it is
    written as), a flow raised along shortest augmenting paths (Edmonds and Karp 1972), and the cuts of its
    residual network (Picard and Queyranne 1980). Nothing is taken on trust: the flow is checked to be one, and its value to
    be the capacity of both cuts, which by weak duality makes it a maximum flow and them minimum cuts."""
    if any(c < 0 for c in cap):
        return None             # no flow satisfies 0 <= f <= c
    exact = [Fraction(repr(float(c))) for c in cap]
    unit_ = math.lcm(*(c.denominator for c in exact))
    arcs: dict = {}             # (a, b) -> capacity; parallel arcs add
    for (a, b), c in zip(zip(fx.src, fx.tgt), exact):
        if a != b:
            for x, y in ((a, b),) if fx.directed else ((a, b), (b, a)):
                arcs[x, y] = arcs.get((x, y), 0) + int(c * unit_)
    n, s, t = fx.n, fx.n, fx.n + 1
    room = [{} for _ in range(n + 2)]
    for (a, b), c in arcs.items():
        room[a][b] = room[a].get(b, 0) + c
        room[b].setdefault(a, 0)
    endless = sum(arcs.values()) + 1
    for v in sources:
        room[s][v], room[v][s] = endless, 0
    for v in sinks:
        room[v][t], room[t][v] = endless, 0

    def reach(start, open_):
        before, queue = {start: None}, [start]
        for u in queue:
            for w in room[u]:
                if w not in before and open_(u, w):
                    before[w] = u
                    queue.append(w)
        return before

    value = 0
    while t in (before := reach(s, lambda u, w: room[u][w] > 0)):
        path, w = [], t
        while before[w] is not None:
            path.append((before[w], w))
            w = before[w]
        push = min(room[a][b] for a, b in path)
        for a, b in path:
            room[a][b] -= push
            room[b][a] += push
        value += push
    smallest = set(before) - {s}
    largest = set(range(n)) - set(reach(t, lambda u, w: room[w][u] > 0))
    # the net flow a -> b is the room lost there; along both arcs together at most their capacities
    net = [0] * n
    for a in range(n):
        for b in room[a]:
            if b < n:
                f = arcs.get((a, b), 0) - room[a][b]
                net[a] += f
                if f > arcs.get((a, b), 0) or f != -(arcs.get((b, a), 0) - room[b][a]):
                    raise ValueError("not a flow")
    if any(net[v] for v in range(n) if v not in sources and v not in sinks) or sum(net[v] for v in sources) != value:
        raise ValueError("not a flow")
    for side in (smallest, largest):
        if not set(sources) <= side or side & set(sinks) or \
                sum(c for (a, b), c in arcs.items() if a in side and b not in side) != value:
            raise ValueError("not a minimum cut")
    return Fraction(value, unit_), sum(1 << v for v in largest), sum(1 << v for v in smallest)


def flags(bits, n):
    return [float((bits >> v) & 1) for v in range(n)]


def separated(fx, removed, s, t):
    """Whether no path leads from s to t once `removed` is deleted."""
    adj = [[] for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        adj[a].append(b)
        if not fx.directed:
            adj[b].append(a)
    seen = {s} | set(removed)
    stack = [s]
    while stack:
        v = stack.pop()
        for w in adj[v]:
            if w == t:
                return False
            if w not in seen:
                seen.add(w)
                stack.append(w)
    return True


def min_node_cut(fx, weights):
    s, t = 0, fx.n - 1
    adjacent = any(a == s and b == t or (not fx.directed and a == t and b == s)
                   for a, b in zip(fx.src, fx.tgt))
    if adjacent:
        return MISSING
    others = [v for v in range(fx.n) if v not in (s, t)]
    best = None
    for k in range(len(others) + 1):
        if best is not None and k * min(weights) >= best:
            break
        for comb in itertools.combinations(others, k):
            w = sum(weights[v] for v in comb)
            if (best is None or w < best) and separated(fx, comb, s, t):
                best = w
    return float(best)


def least_cost_flow(fx, cap, cost):
    """[F, C]: the value of a maximum flow from 0 to n - 1 and the least cost of a flow of that value, `cost` whole numbers. In
    whole numbers throughout, the capacities in one unit: every arc of negative cost is filled, and what the nodes then have too
    much or too little of goes along cheapest paths of the residual network, all that fits at each length (the primal-dual method
    of Ford and Fulkerson 1962). The answer proves itself: the flow keeps every capacity and every balance, and under the
    final potentials no arc with room left has a reduced cost below 0, so that none costs less."""
    most = maximum_flow(fx, [0], [fx.n - 1], cap)
    if most is None:
        return None
    exact = [Fraction(repr(float(c))) for c in cap]
    unit_ = math.lcm(most[0].denominator, *(c.denominator for c in exact))
    n, value = fx.n, int(most[0] * unit_)
    price, out = [int(c) for c in cost], [[] for _ in range(n)]
    head, room, dear = [], [], []           # arc 2 e and, against it, arc 2 e + 1
    spare = [0] * n                         # what a node has yet to send on
    spare[0], spare[n - 1] = value, -value
    for e, (a, b, c) in enumerate(zip(fx.src, fx.tgt, exact)):
        full = int(c * unit_)
        fill = full if price[e] < 0 else 0
        head += [b, a]
        room += [full - fill, fill]
        dear += [price[e], -price[e]]
        out[a].append(2 * e)
        out[b].append(2 * e + 1)
        spare[a] -= fill
        spare[b] += fill
    high = [0] * n
    while any(x > 0 for x in spare):
        far = {v: 0 for v in range(n) if spare[v] > 0}
        queue, done = [(0, v) for v in far], set()
        while queue:
            d, v = heapq.heappop(queue)
            if v in done:
                continue
            done.add(v)
            for i in out[v]:
                w = head[i]
                if room[i] and d + dear[i] + high[v] - high[w] < far.get(w, math.inf):
                    far[w] = d + dear[i] + high[v] - high[w]
                    heapq.heappush(queue, (far[w], w))
        last = min(far[v] for v in far if spare[v] < 0)
        for v in range(n):
            high[v] += min(far.get(v, last), last)
        while True:                         # all that fits along arcs of reduced cost 0
            by = {v: None for v in range(n) if spare[v] > 0}
            queue, end = list(by), None
            for v in queue:
                if spare[v] < 0:
                    end = v
                    break
                for i in out[v]:
                    w = head[i]
                    if room[i] and w not in by and dear[i] + high[v] == high[w]:
                        by[w] = i
                        queue.append(w)
            if end is None:
                break
            path, v = [], end
            while by[v] is not None:
                path.append(by[v])
                v = head[by[v] ^ 1]
            push = min([spare[v], -spare[end], *(room[i] for i in path)])
            for i in path:
                room[i] -= push
                room[i ^ 1] += push
            spare[v] -= push
            spare[end] += push
    flow, net = room[1::2], [0] * n
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        net[a] -= flow[e]
        net[b] += flow[e]
        for v, w, i in ((a, b, 2 * e), (b, a, 2 * e + 1)):
            if room[i] < 0 or room[i] and dear[i] + high[v] - high[w] < 0:
                raise ValueError("not a flow of least cost")
        if flow[e] > exact[e] * unit_:
            raise ValueError("not a flow")
    if net[0] != -value or net[n - 1] != value or any(net[1:n - 1]):
        raise ValueError("not a flow")
    return [float(most[0]), float(Fraction(sum(map(int.__mul__, flow, price)), unit_))]


def gh_values(fx, cap):
    idx, total = cut_capacities(fx, cap)
    out = []
    for u in range(fx.n):
        bu = ((idx >> u) & 1).astype(bool)
        for v in range(u + 1, fx.n):
            bv = ((idx >> v) & 1).astype(bool)
            out.append(float(total[bu & ~bv].min()))
    return out


def compute(spec, fx):
    e = spec["params"]
    fn = e["fn"]
    if fn == "gomory_hu_values":
        unit.within(fx.n, GH_MAX_NODES)
        m = len(fx.src)
        return gh_values(fx, list(fx.weights) if fx.weighted else [1.0] * m)
    if fn == "max_flow_min_cost":
        p = problem(fx)
        if p is None:
            raise unit.Refused(NO_FLOW)
        found = least_cost_flow(fx, p[2], p[3])
        if found is None:
            raise unit.Declined("a capacity below 0 admits no flow")
        return found
    if fn == "min_node_cut":
        unit.within(fx.n, MAX_NODES)
        if fx.n < 2:
            raise unit.Refused(NO_FLOW)
        w = [float(v % 3 + 1) for v in range(fx.n)] if e.get("weighted") else [1.0] * fx.n
        return [min_node_cut(fx, w)]
    p = problem(fx, e.get("multi", False))
    if p is None:
        raise unit.Refused(NO_FLOW)
    s, t, cap, _ = p
    found = (min_cuts if fx.n <= MAX_NODES else whole_flow)(fx, s, t, cap)
    if found is None:
        raise unit.Declined("a capacity below 0 admits no flow")
    best, union, inter = found
    if fn == "max_flow":
        return [best]
    if fn == "min_cut":
        return flags(union if e["side"] == "largest" else inter, fx.n)
    raise ValueError(fn)


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, spec, fx):
    name = fx.name
    ospec = spec["oracles"].get(ORACLE)
    if ospec is None or not applies(spec, fx) or name in ospec.get("undefined_on", []):
        return None
    return compute(spec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
