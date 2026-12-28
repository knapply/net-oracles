#!/usr/bin/env python3
"""Golden values for temporal networks, computed directly from the
definitions.

Every fixture is read as a contact sequence with the times of
derived/temporal.py. A time-respecting walk is a path in the
*arc graph*: its nodes are the temporal arcs (one per directed contact,
two per undirected contact, none for self-loops), and arc b may follow arc
a when b leaves the node where a arrives and the waiting time
dep(b) - arr(a) satisfies the waiting rule. Optimal walks are found by
breadth-first search in that graph from every possible first arc, in
exact rational arithmetic, so walks that revisit nodes are included and
nothing depends on the order in which contacts are processed (it is not
the one pass over contacts sorted by time of Wu et al. 2014).

Temporal closeness (Pan and Saramaki 2011) integrates the latency over
starting times piece by piece between consecutive departures, rather than
through a fastest-path profile and Eq. 1. Burstiness and memory
(Goh and Barabasi 2008) use exact rational moments.

Infinities are written as inf and NaN as nan (reference format 2).

    python3 oracles/temporal_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from bisect import bisect_left, bisect_right
from collections import deque
from fractions import Fraction
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402
from derived.temporal import contact_times  # noqa: E402

ORACLE = "definition"
AREA = "temporal"
UNREACHABLE = math.inf   # written inf
UNDEFINED = math.nan     # written nan (reference format 2, runner/cells.py)


def mark(v) -> float:
    if v is None:
        return UNREACHABLE
    if isinstance(v, float) and math.isnan(v):
        return UNDEFINED
    return float(v)


def exact(x):
    """The number as a whole one, on which Python is ten times faster, or else as a fraction. A quotient needs `Fraction`."""
    x = Fraction(x)
    return int(x) if x.denominator == 1 else x


# ---- Contacts, arcs, and the waiting rule ------------------------------------

class Model:
    def __init__(self, fx, e):
        start, end = contact_times(fx, e.get("instantaneous", False))
        self.fx = fx
        self.start = [int(s) for s in start]
        self.end = [int(x) for x in end]
        traversal = e.get("traversal", "zero")
        self.min_wait = exact(e.get("min_wait", 0))
        self.max_wait = None if "max_wait" not in e else exact(e["max_wait"])
        self.strict = e.get("strict", False)

        def lam(c):
            if traversal == "zero":
                return 0
            if traversal == "duration":
                return self.end[c] - self.start[c]
            return exact(traversal)

        m = len(fx.src)
        self.arcs = []  # (from, to, dep, arr)
        for c in range(m):
            u, v = fx.src[c], fx.tgt[c]
            if u == v:
                continue
            arr = self.start[c] + lam(c)
            self.arcs.append((u, v, self.start[c], arr))
            if not fx.directed:
                self.arcs.append((v, u, self.start[c], arr))
        if "start" in e:
            self.lo = exact(e["start"])
        else:
            self.lo = min(self.start) if m else 0
        if "end" in e:
            self.hi = exact(e["end"])
        else:
            self.hi = max(self.start[c] + lam(c) for c in range(m)) if m else self.lo
        # the arcs out of each node by departure, and for each arc the stretch of those that may follow it
        self.out = {}
        for j, a in enumerate(self.arcs):
            self.out.setdefault(a[0], []).append(j)
        for row in self.out.values():
            row.sort(key=lambda j: self.arcs[j][2])
        departures = {v: [self.arcs[j][2] for j in row] for v, row in self.out.items()}
        self.next = []
        for _, v, _, arr in self.arcs:
            times = departures.get(v, [])
            first = (bisect_right if self.strict else bisect_left)(times, arr + self.min_wait)
            self.next.append((first, len(times) if self.max_wait is None else bisect_right(times, arr + self.max_wait)))

    def bfs(self, starts):
        """Hop count (1 for the starts) of every arc reachable from `starts`."""
        depth = {}
        self.search(starts, depth, {})
        return depth

    def search(self, starts, depth, reached):
        """The arcs reachable from `starts` that are not in `depth` yet, put there with their hop counts. Earlier searches
        reached those in `depth`, and whatever may follow them. `reached`: without a longest wait, from which place on
        the arcs out of a node are in `depth`."""
        new = [s for s in starts if s not in depth]
        depth.update(dict.fromkeys(new, 1))
        for a in new:                       # grows as it is read
            v, (first, last) = self.arcs[a][1], self.next[a]
            if self.max_wait is None:
                last = reached.get(v, last)
                if first >= last:
                    continue
                reached[v] = first
            for b in self.out.get(v, [])[first:last]:
                if b not in depth:
                    depth[b] = depth[a] + 1
                    new.append(b)
        return new

    def starts(self, i):
        return [k for k in self.out.get(i, []) if self.arcs[k][2] >= self.lo]

    def latest_starts(self, i):
        """{arc: the latest departure of a walk from i that ends with it}: the starts are tried from the latest on, and
        what one reaches first leaves no later one."""
        latest, depth, reached = {}, {}, {}
        for a in reversed(self.starts(i)):              # they are in the order of departure
            for b in self.search([a], depth, reached):
                latest[b] = self.arcs[a][2]
        return latest


# ---- Paths -------------------------------------------------------------------

def matrix(md: Model, criterion: str):
    n = md.fx.n
    out = []
    for i in range(n):
        starts = md.starts(i)
        row = [None] * n
        if criterion in ("shortest", "earliest_arrival"):       # one search from every first arc at once
            for b, d in md.bfs(starts).items():
                _, v, _, arr = md.arcs[b]
                val = d if criterion == "shortest" else arr
                if arr <= md.hi and (row[v] is None or val < row[v]):
                    row[v] = val
        else:
            # of the walks that end with one arc, the one that leaves last is the fastest
            for b, dep in md.latest_starts(i).items():
                _, v, _, arr = md.arcs[b]
                if arr > md.hi:
                    continue
                val = {"fastest": arr - dep, "latest_departure": dep}[criterion]
                if row[v] is None or (val > row[v] if criterion == "latest_departure" else val < row[v]):
                    row[v] = val
        row[i] = {"earliest_arrival": md.lo, "latest_departure": md.hi}.get(criterion, 0)
        out.extend(row)
    return out


def reach_counts(md: Model, direction: str):
    n = md.fx.n
    m = matrix(md, "shortest")
    if direction == "out":
        return [sum(1 for j in range(n) if j != i and m[i * n + j] is not None)
                for i in range(n)]
    return [sum(1 for i in range(n) if i != j and m[i * n + j] is not None)
            for j in range(n)]


def average_distances(md: Model, i: int):
    """Pan and Saramaki's average temporal distance from i to every node, None where no walk leads."""
    pairs = [[] for _ in range(md.fx.n)]        # (latest departure, arrival) of the walks into a node, by their last arc
    for b, dep in md.latest_starts(i).items():
        _, v, _, arr = md.arcs[b]
        if arr <= md.hi:
            pairs[v].append((dep, arr))
    return [average_distance(md, p) if p else None for p in pairs]


def average_distance(md: Model, pairs):
    span = md.hi - md.lo
    arrive = min(p[1] for p in pairs) + span
    pairs = sorted(pairs, reverse=True)
    cuts = sorted({md.lo, md.hi} | {p[0] for p in pairs}, reverse=True)
    twice, k = 0, 0                     # twice the integral
    for y, x in zip(cuts, cuts[1:]):
        # Starting in (x, y], the earliest arrival comes from walks leaving
        # at or after y, or else from the first walk of the next period.
        while k < len(pairs) and pairs[k][0] >= y:
            arrive = min(arrive, pairs[k][1])
            k += 1
        twice += (y - x) * (2 * arrive - x - y)
    return Fraction(twice) / (2 * span)


def closeness(md: Model, distances: bool):
    n = md.fx.n
    if n < 2 or md.hi <= md.lo:
        if distances:
            return [0.0 if i == j else math.nan for i in range(n) for j in range(n)]
        return [math.nan] * n
    tau = [average_distances(md, i) for i in range(n)]
    for i in range(n):
        tau[i][i] = Fraction(0)
    if distances:
        return [tau[i][j] for i in range(n) for j in range(n)]
    return [sum((1 / tau[i][j] for j in range(n) if j != i and tau[i][j] is not None),
                Fraction(0)) / (n - 1) for i in range(n)]


# ---- Slicing and aggregation -------------------------------------------------

def active_in(s, e, a, b):
    if s == e:
        return a <= s < b
    return s < b and e > a


def active(md: Model):
    """The contacts active at each half unit from 1 before the first to 1 after the last: from their start until before their
    end, and one without a duration at its time."""
    if not md.start:
        return [()]
    lo, hi = 2 * min(md.start) - 2, 2 * max(md.end) + 2
    rows = [[] for _ in range(hi - lo + 1)]
    for c, (s, e) in enumerate(zip(md.start, md.end)):
        for t in range(2 * s, 2 * e) if s != e else (2 * s,):
            rows[t - lo].append(c)
    return [tuple(x) for x in rows]


def series(md: Model, width, step):
    if not md.start:
        return []
    lo, hi = min(md.start), max(md.end)
    out, k = [], 0
    while lo + k * step <= hi:
        out.append((lo + k * step, lo + k * step + width))
        k += 1
    return out


def aggregate(md: Model, window):
    fx = md.fx
    groups = {}
    for c in range(len(fx.src)):
        s, e = md.start[c], md.end[c]
        if window is not None and not active_in(s, e, *window):
            continue
        u, v = fx.src[c], fx.tgt[c]
        key = (u, v) if fx.directed else (min(u, v), max(u, v))
        if key not in groups:
            groups[key] = {"from": u, "to": v, "count": 0, "duration": 0,
                           "first": s, "last": e, "order": c}
        g = groups[key]
        g["count"] += 1
        if window is None:
            g["duration"] += e - s
        else:
            g["duration"] += max(0, min(e, window[1]) - max(s, window[0]))
        g["first"] = min(g["first"], s)
        g["last"] = max(g["last"], e)
    return sorted(groups.values(), key=lambda g: g["order"])


# ---- Events ------------------------------------------------------------------

def bm(times):
    """Goh and Barabasi's B and M of a sorted event sequence."""
    gaps = [b - a for a, b in zip(times, times[1:])]
    k = len(gaps)

    def mean(x):
        return sum(x, Fraction(0)) / len(x)

    def var(x, mu):
        return sum(((v - mu) ** 2 for v in x), Fraction(0)) / len(x)

    b = math.nan
    if k >= 2:
        mu = mean(gaps)
        sigma = math.sqrt(var(gaps, mu))
        if sigma + mu > 0:
            b = (sigma - float(mu)) / (sigma + float(mu))
    m = math.nan
    if k >= 3:
        x, y = gaps[:-1], gaps[1:]
        m1, m2 = mean(x), mean(y)
        v1, v2 = var(x, m1), var(y, m2)
        if v1 > 0 and v2 > 0:
            cov = sum(((p - m1) * (q - m2) for p, q in zip(x, y)), Fraction(0)) / (k - 1)
            m = float(cov) / math.sqrt(v1 * v2)
    return b, m


def node_events(md: Model, mode: str):
    fx = md.fx
    ev = [[] for _ in range(fx.n)]
    for c in range(len(fx.src)):
        u, v, t = fx.src[c], fx.tgt[c], md.start[c]
        if not fx.directed or mode == "all":
            ev[u].append(t)
            if v != u:
                ev[v].append(t)
        elif mode == "out":
            ev[u].append(t)
        else:
            ev[v].append(t)
    return [sorted(x) for x in ev]


def burstiness(md: Model, scope: str, mode: str):
    if scope == "node":
        rows = []
        for times in node_events(md, mode):
            b, m = bm(times)
            rows.append((len(times), mark(b), mark(m)))
        return rows
    fx = md.fx
    rows, at = [], {}
    for u, v, t in zip(fx.src, fx.tgt, md.start):
        at.setdefault((u, v) if fx.directed else (min(u, v), max(u, v)), []).append(t)
    for g in aggregate(md, None):
        u, v = g["from"], g["to"]
        times = sorted(at[(u, v) if fx.directed else (min(u, v), max(u, v))])
        b, m = bm(times)
        rows.append((g["from"], g["to"], len(times), mark(b), mark(m)))
    return rows


# ---- Dispatch ----------------------------------------------------------------

def compute(fx, e):
    fn = e["fn"]
    md = Model(fx, e)
    if fn == "temporal_paths":
        # no walk: the latest departure is the maximum of an empty set (-inf), every other
        # criterion the minimum of one (inf); tsna gives the same
        none = -math.inf if e["criterion"] == "latest_departure" else UNREACHABLE
        return [none if v is None else mark(v) for v in matrix(md, e["criterion"])]
    if fn == "temporal_reach":
        return reach_counts(md, e["direction"])
    if fn == "temporal_reachability_ratio":
        if fx.n < 2:
            return [UNDEFINED]
        return [Fraction(sum(reach_counts(md, "out")), fx.n * (fx.n - 1))]
    if fn == "temporal_closeness":
        return [mark(v) for v in closeness(md, False)]
    if fn == "temporal_average_distance":
        return [mark(v) for v in closeness(md, True)]
    if fn == "temporal_active":
        return active(md)
    if fn == "temporal_windows":
        return [tuple(c for c in range(len(fx.src)) if active_in(md.start[c], md.end[c], a, b))
                for a, b in series(md, exact(e["width"]), exact(e["step"]))]
    if fn == "temporal_aggregate":
        w = e.get("window")
        w = None if w is None else (exact(w[0]), exact(w[1]))
        return [(g["from"], g["to"], g["count"], g["duration"], g["first"], g["last"])
                for g in aggregate(md, w)]
    if fn == "temporal_burstiness":
        return burstiness(md, e["scope"], e.get("mode", "all"))
    if fn == "temporal_inter_event":
        rows = []
        for v, times in enumerate(node_events(md, e.get("mode", "all"))):
            rows.extend((v, b - a) for a, b in zip(times, times[1:]))
        return rows
    raise ValueError(f"unknown temporal function {fn!r}")


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
