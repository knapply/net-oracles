"""Whether the edge flows a tool answers with are a flow: the check the oracle scripts of entries
flow_max_flow_valid and flow_max_flow_valid_multi run on the tool's own answer (the runner's check of
a candidate's answer is runner/objects.py maximum_flow)."""
from __future__ import annotations

import math
from fractions import Fraction


def is_flow(n, arcs, sources, sinks, value) -> bool:
    """arcs: (a, b, capacity, flow, directed), the flow of an undirected edge positive from a to b.
    True when every flow is within its capacity (0 <= f <= c along an arc, |f| <= c along an
    undirected edge), every node but the terminals passes on what it receives, and `value` leaves
    the sources and enters the sinks. The slack is rounding: 16 units in the last place of the
    largest capacity per arc."""
    slack = 16 * len(arcs) * 2.0 ** -53 * max((c for _a, _b, c, _f, _d in arcs), default=0.0)
    net = [0.0] * n
    for a, b, c, f, directed in arcs:
        if not (-slack if directed else -c - slack) <= f <= c + slack:
            return False
        net[a] += f
        net[b] -= f
    ends = set(sources) | set(sinks)
    return (all(abs(x) <= slack for v, x in enumerate(net) if v not in ends)
            and abs(sum(net[v] for v in sources) - value) <= slack
            and abs(sum(net[v] for v in sinks) + value) <= slack)


def whole_capacities(arcs, sources, sinks):
    """The capacities of `arcs` (a, b, capacity) as whole numbers in one unit, each taken as the decimal it is written as, so
    that sums equal on paper are equal, and that number (least + 1 below) as the capacity for an arc no cut reaches; None
    where a double could not hold one of them. All arcs out of the sources
    together, and all into the sinks, are cuts, so no minimum cut holds an arc above the lesser of the two: such an arc
    gets that number plus one, which changes no minimum cut and no maximum flow."""
    exact = [Fraction(repr(float(c))) for *_e, c in arcs]
    unit = math.lcm(*(c.denominator for c in exact))
    whole = [int(c * unit) for c in exact]
    ends = [(set(sources), 0), (set(sinks), 1)]
    least = min(sum(c for arc, c in zip(arcs, whole) if arc[i] in t and arc[1 - i] not in t) for t, i in ends)
    return ([min(c, least + 1) for c in whole], least + 1) if least + 1 <= 2 ** 53 else None


def is_exact_flow(arcs, flow, cut, source, sink) -> bool:
    """Whether `flow`, one number per arc (a, b, whole capacity), is a flow of whole numbers that fills the arcs out of
    the node set `cut` and leaves those into it empty: then both are the best there is, by weak duality."""
    net: dict = {}
    for (a, b, c), f in zip(arcs, flow):
        if f != int(f) or not 0 <= f <= c or (a in cut and b not in cut and f != c) or (b in cut and a not in cut and f):
            return False
        net[a], net[b] = net.get(a, 0) + int(f), net.get(b, 0) - int(f)
    return source in cut and sink not in cut and not any(x for v, x in net.items() if v not in (source, sink))
