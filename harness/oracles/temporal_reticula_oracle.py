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
contact. The earliest arrival and the fastest duration are the minimum over
first contacts; the latest departure is the earliest arrival with the time
read backwards (latest_departure below); reach counts the reached nodes, and
Pan and Saramaki's closeness integrates the latency over starting times
piece by piece between consecutive departures (arithmetic on reticula's
arrivals). Inputs and encodings: the area's definition oracle.

Waits of zero (min_wait 0, not strict; traversal zero or duration) are
served through a slotted copy of the contacts on which reticula's strict rule
is exactly the non-strict one, proved here and not taken from any other
source. Let T(s) be the number of distinct nodes that arcs starting at time
s leave from, and N one more than the largest T(s). Every arc (u, v, s, a)
becomes the events k = 0 .. min(T(s), N - 1), with cause s N + k and
effect a N + k when a = s (traversal zero, or an instantaneous contact), a N when a > s; a largest
wait w becomes limited_waiting_time(w N), and walks start from the copies
k = 0 only. Slot to time is the floor of slot / N.
  Slot walk to walk: cause' > effect with |k' - k| < N gives s' > a - 1,
so s' >= a on integer times; under w N, (t' - t) N + k' - k <= w N gives
t' - t < w + 1, so t' - t <= w.
  Walk to slot walk: it suffices to map walks of the shape the optima take.
Without a largest wait, cutting the walk between two visits of a node keeps
it valid (the later departure is still no earlier than the first arrival)
and leaves its last arc, so the earliest arrival, the latest departure, the
fastest duration, reach and the fewest contacts are all attained by walks
that leave each node at most once (a cut through the origin moves the first
contact later, which closeness, a minimum over departures no earlier than the
starting time, also allows). With a largest wait (traversal zero only), each maximal run of
arcs at one time t from x to y can be replaced by a simple path from x to y
at t, or a simple cycle through x when x = y, without changing any wait or
the arcs either side, and without adding arcs. In both shapes the arcs that
start at one time s leave distinct nodes, so there are at most T(s) of them.
Number them k = 0, 1, ... along the walk at each time, starting at 1 after
an arc of positive duration arriving at that time and at 0 otherwise: k <=
T(s) <= N - 1, consecutive arcs at one time have k' = k + 1 > k, an arc after a
positive duration has k' >= 1 > 0, and from (t, k) to (t', 0) with t' > t
the slot wait (t' - t) N - k lies in [1, (t' - t) N], within w N exactly
when t' - t <= w. A largest wait is not combined with a duration here (the
slots would not keep it), and neither is a fixed traversal time (tsna
serves those).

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


def strict_rule(e) -> bool:
    """reticula's own rules ask for a strictly positive wait."""
    return bool(e.get("strict", False)) or e.get("min_wait", 0) == 1


def served(e) -> bool:
    """A strictly positive wait, or a wait of zero through the slotted copy (module docstring)."""
    if strict_rule(e):
        return True
    traversal = e.get("traversal", "zero")
    if e.get("min_wait", 0) != 0 or traversal not in ("zero", "duration"):
        return False
    return traversal == "zero" or "max_wait" not in e


def times_of(fx, e) -> list[tuple[int, int]]:
    """(departure, arrival) of every contact, loops among them: the window runs over the whole sequence."""
    start, end = contact_times(fx, e.get("instantaneous", False))
    traversal = e.get("traversal", "zero")
    return [(int(s), int(s) if traversal == "zero" else int(x) if traversal == "duration" else int(s) + int(traversal))
            for s, x in zip(start, end)]


def arcs_of(fx, e):
    arcs = []
    for (s, a), u, v in zip(times_of(fx, e), fx.src, fx.tgt):
        if u == v:
            continue
        arcs.append((u, v, s, a))
        if not fx.directed:
            arcs.append((v, u, s, a))
    return arcs


def tails_at(arcs) -> dict:
    """{start time: number of distinct nodes the arcs starting then leave}."""
    tails = {}
    for u, _, s, _ in arcs:
        tails.setdefault(s, set()).add(u)
    return {s: len(x) for s, x in tails.items()}


def slots(arcs, e) -> int:
    """N: 1 under reticula's own rule, else one more than the most distinct tails at one start time."""
    if strict_rule(e):
        return 1
    return 1 + max(tails_at(arcs).values(), default=0)


def network_of(arcs, e):
    """reticula's network of the arcs' slotted copies, and the rule that joins two of them."""
    n_slots = slots(arcs, e)
    tails = tails_at(arcs)
    events = []
    for u, v, s, a in arcs:
        # the numbers k a walk of the proved shape gives an arc starting at s: 0 .. tails[s]
        for k in range(min(n_slots, tails[s] + 1)):
            effect = a * n_slots + (k if a == s else 0)
            events.append(EDGE(u, v, float(s * n_slots + k), float(effect)))
    if "max_wait" in e:
        adjacency = ret.temporal_adjacency.limited_waiting_time[EDGE](float(e["max_wait"] * n_slots))
    else:
        adjacency = ret.temporal_adjacency.simple[EDGE]()
    return Slotted(NETWORK(events), n_slots), adjacency


def build(fx, e):
    net, adjacency = network_of(arcs_of(fx, e), e)
    # the first departure and the last arrival of any contact, as the definition and tsna's side take them:
    # a loop carries no walk and is a contact of the sequence all the same
    times = times_of(fx, e)
    if "start" in e:
        lo = Fraction(e["start"])
    else:
        lo = Fraction(min((s for s, _ in times), default=0))
    if "end" in e:
        hi = Fraction(e["end"])
    else:
        hi = Fraction(max((a for _, a in times), default=int(lo)))
    return net, adjacency, lo, hi


class Slotted:
    """reticula's network and the number of slots per time unit (1 under its own rule)."""

    def __init__(self, net, n_slots):
        self.net = net
        self.n = n_slots

    def time(self, slot) -> Fraction:
        return Fraction(int(slot) // self.n)

    def out_edges(self, i):
        return self.net.out_edges(i)


def first_contacts(net, i, lo):
    """The copies k = 0 of the arcs leaving i at or after lo."""
    return [x for x in net.out_edges(i)
            if int(x.cause_time()) % net.n == 0 and net.time(x.cause_time()) >= lo]


def arrivals(net, adjacency, first, hi):
    cluster = ret.out_cluster(temporal_network=net.net, temporal_adjacency=adjacency, event=first)
    best = {}
    for v, intervals in cluster.interval_sets().items():
        t = min(net.time(a) for a, _ in intervals)
        if t <= hi:
            best[v] = t
    return best


def backwards(fx, e):
    """The time read backwards: a contact from u to v that leaves at s and arrives at a is one from v to u that
    leaves at lo + hi - a and arrives at lo + hi - s, [lo, hi] the window. The waits are the same."""
    _, _, lo, hi = build(fx, e)
    arcs = [(v, u, lo + hi - a, lo + hi - s) for u, v, s, a in arcs_of(fx, e)]
    if any(x.denominator != 1 for _, _, s, a in arcs for x in (s, a)):
        raise unit.Declined("a window of fractions: the slots take whole times")
    return [(v, u, int(s), int(a)) for v, u, s, a in arcs], lo, hi


def latest_departure(fx, e):
    """The latest departure from u that still reaches v is, with the time read backwards, the earliest arrival
    at u from v, turned back by lo + hi - t."""
    arcs, lo, hi = backwards(fx, e)
    net, adjacency = network_of(arcs, e)
    rows = matrix(fx, {**e, "criterion": "earliest_arrival"}, net, adjacency, lo, hi)
    return [[None if rows[v][u] is None else lo + hi - rows[v][u] for v in range(fx.n)] for u in range(fx.n)]


def matrix(fx, e, net, adjacency, lo, hi):
    n = fx.n
    criterion = e.get("criterion", "shortest")
    events = ret.event_graph(net.net, adjacency) if criterion == "shortest" else None
    rows = []
    for i in range(n):
        row = [None] * n
        for first in first_contacts(net, i, lo):
            if criterion == "shortest":
                for b, hops in ret.shortest_path_lengths_from(events, first).items():
                    v = b.head()
                    if net.time(b.effect_time()) <= hi and (row[v] is None or hops + 1 < row[v]):
                        row[v] = hops + 1
                continue
            dep = net.time(first.cause_time())
            for v, arr in arrivals(net, adjacency, first, hi).items():
                val = {"earliest_arrival": arr, "fastest": arr - dep}[criterion]
                if row[v] is None or val < row[v]:
                    row[v] = val
        row[i] = lo if criterion == "earliest_arrival" else 0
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
            dep = net.time(first.cause_time())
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
    if e.get("criterion") == "latest_departure":
        rows = latest_departure(fx, e)
        return [-math.inf if x is None else float(x) for row in rows for x in row]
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
    return [math.inf if x is None else float(x) for row in rows for x in row]


def version() -> str:
    return f"reticula {dist_version('reticula')}"


def cell(variant, v, fx):
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
