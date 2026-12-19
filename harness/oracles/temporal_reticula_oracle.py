#!/usr/bin/env python3
# oracle-env: reticula
"""Golden values from reticula (Badie-Modiri and Kivela, MIT), for the
temporal entries whose waiting rule is reticula's own: a contact may follow
another only when it starts strictly after the previous one arrives
(temporal_adjacency.simple), or, with a largest wait, at most max_wait after
it (temporal_adjacency.limited_waiting_time). On the integer times of
derived/temporal.py a smallest wait of 1 is the same rule as a strictly
positive one, so the entries with min_wait 1 are served too; entries that
allow a wait of zero are not, as reticula has no such rule.

Every contact is a directed delayed temporal edge (cause = start time,
effect = the arrival: the start time, or the end time when traversal is
duration), an undirected contact two of them, loops left out. For every
first contact leaving a node at or after the window's start, reticula's
out_cluster from that event gives the times at which each node is reached,
the earliest of which is the arrival over walks beginning with it; arrivals
after the window's end are dropped. Fewest contacts are the hop counts of
shortest_path_lengths_from in reticula's event graph, plus one for the first
contact. The earliest arrival, latest departure and fastest duration are the
minimum or maximum over first contacts, reach counts the reached nodes, and
Pan and Saramaki's closeness integrates the latency over starting times
piece by piece between consecutive departures (arithmetic on reticula's
arrivals). Inputs and encodings: the candidate's adapter.

    ~/oracle-envs/reticula/bin/python oracles/temporal_reticula_oracle.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path

try:
    import reticula as ret
    from importlib.metadata import version as dist_version
except ImportError:  # the tool is not installed here
    print("reticula is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402
from derived.temporal import contact_times  # noqa: E402

ORACLE = "reticula"
AREA = "temporal"

EDGE = ret.directed_delayed_temporal_edge[ret.int64, ret.double]
NETWORK = ret.directed_delayed_temporal_network[ret.int64, ret.double]


def served(e) -> bool:
    """reticula's rules ask for a strictly positive wait."""
    return bool(e.get("strict", False)) or e.get("min_wait", 0) == 1


def build(fx, e):
    start, end = contact_times(fx, e.get("instantaneous", False))
    traversal = e.get("traversal", "zero")
    events = []
    for c in range(len(fx.src)):
        u, v = fx.src[c], fx.tgt[c]
        if u == v:
            continue
        s = int(start[c])
        if traversal == "zero":
            a = s
        elif traversal == "duration":
            a = int(end[c])
        else:
            a = s + int(traversal)
        events.append(EDGE(u, v, float(s), float(a)))
        if not fx.directed:
            events.append(EDGE(v, u, float(s), float(a)))
    if "start" in e:
        lo = Fraction(e["start"])
    else:
        lo = Fraction(min((int(x.cause_time()) for x in events), default=0))
    if "end" in e:
        hi = Fraction(e["end"])
    else:
        hi = Fraction(max((int(x.effect_time()) for x in events), default=int(lo)))
    if "max_wait" in e:
        adjacency = ret.temporal_adjacency.limited_waiting_time[EDGE](float(e["max_wait"]))
    else:
        adjacency = ret.temporal_adjacency.simple[EDGE]()
    return NETWORK(events), adjacency, lo, hi


def first_contacts(net, i, lo):
    return [x for x in net.out_edges(i) if Fraction(int(x.cause_time())) >= lo]


def arrivals(net, adjacency, first, hi):
    cluster = ret.out_cluster(temporal_network=net, temporal_adjacency=adjacency, event=first)
    best = {}
    for v, intervals in cluster.interval_sets().items():
        t = min(Fraction(int(a)) for a, _ in intervals)
        if t <= hi:
            best[v] = t
    return best


def matrix(fx, e, net, adjacency, lo, hi):
    n = fx.n
    criterion = e.get("criterion", "shortest")
    events = ret.event_graph(net, adjacency) if criterion == "shortest" else None
    rows = []
    for i in range(n):
        row = [None] * n
        for first in first_contacts(net, i, lo):
            if criterion == "shortest":
                for b, hops in ret.shortest_path_lengths_from(events, first).items():
                    v = b.head()
                    if Fraction(int(b.effect_time())) <= hi and (row[v] is None or hops + 1 < row[v]):
                        row[v] = hops + 1
                continue
            dep = Fraction(int(first.cause_time()))
            for v, arr in arrivals(net, adjacency, first, hi).items():
                val = {"earliest_arrival": arr, "fastest": arr - dep,
                       "latest_departure": dep}[criterion]
                if row[v] is None or (val > row[v] if criterion == "latest_departure"
                                      else val < row[v]):
                    row[v] = val
        row[i] = {"earliest_arrival": lo, "latest_departure": hi}.get(criterion, 0)
        rows.append(row)
    return rows


def closeness(fx, net, adjacency, lo, hi):
    """Pan and Saramaki: the mean over the other nodes of 1 / tau, tau the latency
    averaged over starting times in [lo, hi], periodic beyond hi."""
    n = fx.n
    if n < 2 or hi <= lo:
        return [math.nan] * n
    span = hi - lo
    out = []
    for i in range(n):
        profile = {}
        for first in first_contacts(net, i, lo):
            dep = Fraction(int(first.cause_time()))
            for v, arr in arrivals(net, adjacency, first, hi).items():
                profile.setdefault(v, []).append((dep, arr))
        total = Fraction(0)
        for j, pairs in profile.items():
            if j == i:
                continue
            soonest = min(a for _, a in pairs)
            cuts = sorted({lo, hi} | {d for d, _ in pairs})
            area = Fraction(0)
            for x, y in zip(cuts, cuts[1:]):
                arrive = min([a for d, a in pairs if d >= y] + [soonest + span])
                area += (y - x) * (arrive - (x + y) / 2)
            total += span / area
        out.append(total / (n - 1))
    return out


def compute(fx, e):
    fn = e["fn"]
    if not served(e) or fn not in ("temporal_paths", "temporal_reach", "temporal_closeness"):
        return None
    net, adjacency, lo, hi = build(fx, e)
    if fn == "temporal_closeness":
        return closeness(fx, net, adjacency, lo, hi)
    rows = matrix(fx, e, net, adjacency, lo, hi)
    n = fx.n
    if fn == "temporal_reach":
        if e["direction"] == "out":
            return [sum(1 for j in range(n) if j != i and rows[i][j] is not None)
                    for i in range(n)]
        return [sum(1 for i in range(n) if i != j and rows[i][j] is not None)
                for j in range(n)]
    none = -math.inf if e.get("criterion") == "latest_departure" else math.inf
    return [none if x is None else float(x) for row in rows for x in row]


def version() -> str:
    return f"reticula {dist_version('reticula')}"


def cell(variant, v, fx):
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
