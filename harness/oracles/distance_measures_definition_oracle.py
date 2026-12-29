#!/usr/bin/env python3
"""Golden values for the distance measures computed directly from their
definitions: exact distances by the Floyd-Warshall recurrence in rational
arithmetic (no breadth-first search, bucket queue or Dijkstra's
algorithm), then each measure as a sum over pairs; closeness
vitality recomputes the distances of the network without each node; local
efficiency recomputes the distances inside each neighborhood.

Non-numbers (reference format 2): nan, inf, -inf; node sets are
sorted node indices (empty when the network is not strongly connected).
With a cycle of negative length (a negative loop, or a node whose distance to
itself comes out negative; an undirected edge of negative length is one, walked
along and back) no shortest distance exists, and Floyd-Warshall's numbers then
depend on its order of updates: the numeric measures give nan, and the node
sets (center, periphery, barycenter) no value.

    python3 oracles/distance_measures_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "distance_measures"
MAX_NODES = 200         # distances over all triples of nodes
MAX_TRIPLES = 8_000_000                 # local efficiency beyond that many nodes: distances among the neighbours of each node
UNDEFINED = math.nan     # written nan (reference format 2, runner/cells.py)
INFINITE = math.inf      # written inf
NEG_INFINITE = -math.inf  # written -inf


def lengths(fx, e):
    out = []
    for i in range(len(fx.src)):
        if not e.get("weighted"):
            out.append(Fraction(1))
        elif e.get("weights_as", "distance") == "strength":
            # a zero strength has length 1/0 = +infinity: no path uses the edge (None)
            out.append(1 / Fraction(fx.weights[i]) if fx.weights[i] != 0 else None)
        else:
            out.append(Fraction(fx.weights[i]))
    return out


def distances(n, arcs, removed=None):
    d = [[None] * n for _ in range(n)]
    for v in range(n):
        if v != removed:
            d[v][v] = Fraction(0)
    for a, b, L in arcs:
        if a == b or removed in (a, b):
            continue
        if d[a][b] is None or L < d[a][b]:
            d[a][b] = L
    for k in range(n):
        for i in range(n):
            if d[i][k] is None:
                continue
            for j in range(n):
                if d[k][j] is not None and (d[i][j] is None or d[i][k] + d[k][j] < d[i][j]):
                    d[i][j] = d[i][k] + d[k][j]
    return d


def arcs_of(fx, e):
    lens = lengths(fx, e)
    mode = e.get("mode", "out")
    out = []
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if lens[i] is None:
            continue
        if not fx.directed or mode == "all":
            out += [(a, b, lens[i]), (b, a, lens[i])]
        elif mode == "out":
            out.append((a, b, lens[i]))
        else:
            out.append((b, a, lens[i]))
    return out


def wiener(n, d, nodes, halve):
    total = Fraction(0)
    for i in nodes:
        for j in nodes:
            if i == j:
                continue
            if d[i][j] is None:
                return None
            total += d[i][j]
    return total / 2 if halve else total


def local_efficiency(fx, e):
    """The mean over the nodes of the efficiency of the network that the neighbours of the node form without it."""
    n = fx.n
    if n == 0:
        return [UNDEFINED]
    nbrs = [set() for _ in range(n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            nbrs[a].add(b)
            nbrs[b].add(a)
        elif e.get("loop_is_neighbor"):
            nbrs[a].add(a)
    if n > MAX_NODES:
        unit.within(sum(len(x) ** 3 for x in nbrs), MAX_TRIPLES, "triples of neighbours of one node")
    total = Fraction(0)
    for v in range(n):
        members = sorted(nbrs[v])
        k = len(members)
        sub = [(a, b, Fraction(1)) for a in members for b in members
               if a != b and (b in nbrs[a])]
        idx = {x: i for i, x in enumerate(members)}
        dd = distances(k, [(idx[a], idx[b], L) for a, b, L in sub])
        inv = sum((1 / dd[i][j] for i in range(k) for j in range(k)
                   if i != j and dd[i][j] is not None), Fraction(0))
        total += inv / (k * (k - 1)) if k > 1 else 0     # fewer than two neighbours: 0/0, the convention's 0
    return [float(total / n)]


_CACHE: dict = {}


def compute(spec, fx):
    e = spec["params"]
    fn = e["fn"]
    n = fx.n
    if fn == "dm_local_efficiency":
        return local_efficiency(fx, e)
    arcs = arcs_of(fx, e)
    key = (fx.name, e.get("mode", "out"), bool(e.get("weighted")),
           e.get("weights_as", "distance"))
    if key not in _CACHE:
        _CACHE[key] = distances(n, arcs)
    d = _CACHE[key]
    negative_cycle = any(a == b and L < 0 for a, b, L in arcs) or any(d[v][v] < 0 for v in range(n))
    connected = all(d[i][j] is not None for i in range(n) for j in range(n))
    undirected_reading = not fx.directed or e.get("mode", "out") == "all"
    # Whether a pair is reachable does not depend on the lengths, so the answers that follow
    # from unreachability alone (an index of inf, an empty node set) stand on a negative
    # cycle too; every answer that reads a length is nan there (no value for node sets).
    if fn in ("dm_center", "dm_periphery"):
        if e.get("reachable", "require") == "require":
            if not connected:
                return []
            if negative_cycle:
                raise unit.Declined("a cycle of negative length: no shortest distances")
            ecc = [max(d[i]) for i in range(n)]
        else:
            if negative_cycle:
                raise unit.Declined("a cycle of negative length: no shortest distances")
            ecc = [max(x for x in d[i] if x is not None) for i in range(n)]
        if n == 0:
            raise unit.Declined("no nodes: no least or largest eccentricity")
        best = min(ecc) if fn == "dm_center" else max(ecc)
        return [float(v) for v in range(n) if ecc[v] == best]
    if fn == "dm_barycenter":
        if not connected:
            return []
        if negative_cycle:
            raise unit.Declined("a cycle of negative length: no shortest distances")
        tot = [sum(d[i]) for i in range(n)]
        return [float(v) for v in range(n) if tot[v] == min(tot)]
    if fn == "dm_index":
        index = e["index"]
        deg = [0] * n
        for a, b in zip(fx.src, fx.tgt):
            deg[a] += 1
            deg[b] += 1
        if negative_cycle and index in ("harmonic_diameter", "global_efficiency"):
            return [UNDEFINED]
        # Both measures take the reciprocal of the distance of every pair of distinct nodes
        # (Marchiori and Latora 2000; Latora and Marchiori 2001), which a distance of 0 between
        # two distinct nodes (lengths of 0) does not have: no number, by one rule for both.
        if index in ("harmonic_diameter", "global_efficiency") and any(
                d[i][j] == 0 for i in range(n) for j in range(n) if i != j and d[i][j] is not None):
            return [UNDEFINED]
        if index == "harmonic_diameter":
            inv = sum((1 / d[i][j] for i in range(n) for j in range(n)
                       if i != j and d[i][j] is not None), Fraction(0))
            if inv != 0:
                return [float(n * (n - 1) / inv)]
            return [INFINITE if n > 1 else UNDEFINED]
        if index == "global_efficiency":
            if n < 2:
                return [UNDEFINED]      # a mean over no pair
            inv = sum((1 / d[i][j] for i in range(n) for j in range(n)
                       if i != j and d[i][j] is not None), Fraction(0))
            return [float(inv / (n * (n - 1)))]
        if n == 0:
            return [UNDEFINED]
        if not connected:
            return [INFINITE]
        if negative_cycle:
            return [UNDEFINED]
        pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
        if index == "wiener":
            return [float(wiener(n, d, range(n), undirected_reading))]
        if index == "schultz":
            return [float(sum((deg[i] + deg[j]) * d[i][j] for i, j in pairs))]
        if index == "gutman":
            return [float(sum(deg[i] * deg[j] * d[i][j] for i, j in pairs))]
        if index == "hyper_wiener":
            return [float(sum(d[i][j] + d[i][j] ** 2 for i, j in pairs) / 2)]
        if index == "hyper_wiener_networkx":
            return [float(sum(d[i][j] + d[i][j] ** 2 for i, j in pairs))]
    if fn == "dm_closeness_vitality":
        if n <= 1 or negative_cycle:
            return [UNDEFINED] * n
        whole = wiener(n, d, range(n), undirected_reading)
        out = []
        for v in range(n):
            dv = distances(n, arcs, removed=v)
            after = wiener(n, dv, [u for u in range(n) if u != v], undirected_reading)
            if whole is None and after is None:
                out.append(UNDEFINED)
            elif whole is None:
                out.append(INFINITE)
            elif after is None:
                out.append(NEG_INFINITE)
            else:
                out.append(float(whole - after))
        return out
    raise ValueError(f"no definition oracle for {fn} {e}")


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, spec, fx):
    name = fx.name
    if spec["params"]["fn"] != "dm_local_efficiency":
        unit.within(fx.n, MAX_NODES)
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    ospec = spec["oracles"].get(ORACLE)
    if ospec is None or not applies(spec, fx):
        return None
    if name in ospec.get("undefined_on", []) or tags & set(ospec.get("undefined_when",
                                                                      [])):
        return None
    return compute(spec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
