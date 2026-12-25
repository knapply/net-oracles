"""Whether the edge flows a tool answers with are a flow: the check the oracle scripts of entries
flow_max_flow_valid and flow_max_flow_valid_multi run on the tool's own answer (the runner's check of
a candidate's answer is runner/objects.py maximum_flow)."""
from __future__ import annotations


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
