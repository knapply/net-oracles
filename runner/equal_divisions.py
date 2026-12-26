"""Girvan and Newman's division (2002, 2004) where several partitions of the run have the highest modularity.

The division removes the edge of largest betweenness, computes it again and goes on until no edge is left; the
answer is the partition into components, along the way, of highest modularity. No paper says which to take
where two of them have exactly the same one. The entry states a choice of its own, the first along the removals,
so its reference is one of several right answers there, and a candidate that returns another of them is not wrong.

A partition is therefore an answer exactly when it is one of the run's partitions with the highest modularity
(`of_graph`). Nothing else passes: not one of the run with a lower modularity, however little, nor one of that
modularity that the run does not reach. The run is the entry's: of edges of exactly equal betweenness, another
choice the papers leave open, the first in order is removed.

Betweenness and modularity are fractions, so equal means equal. The network is read as simple and without weights,
as the entry reads it. Beyond MAX_WORK the run is not followed: a partition of exactly the reference's modularity is
neither right nor wrong there (`undecided`), and any other is compared as elsewhere.
"""
from __future__ import annotations

import json
import os
from fractions import Fraction

KIND = "girvan_newman"
MAX_WORK = 10_000_000             # edges^2 times nodes: a few seconds


class Equals:
    """The partitions of highest modularity of one run, each as labels by first member, in the order of the run."""

    def __init__(self, n: int, partitions: list[tuple[int, ...]]):
        self.n, self.partitions = n, partitions

    def summary(self) -> str:
        return f"{len(self.partitions)} partitions of the run have exactly the highest modularity"


def labels(values) -> tuple[int, ...]:
    """A partition with every group named by the number of groups seen before it."""
    seen: dict = {}
    return tuple(seen.setdefault(x, len(seen)) for x in values)


def simple(edges) -> list[tuple[int, int]]:
    return sorted({(min(u, v), max(u, v)) for u, v in edges if u != v})


def modularity(n: int, edges, of) -> Fraction:
    """Newman and Girvan's (2004) of the partition `of` (a label per node), on simple edges."""
    m, tied = len(edges), {}
    for e in edges:
        for v in e:
            tied[of[v]] = tied.get(of[v], 0) + 1
    return Fraction(sum(of[u] == of[v] for u, v in edges), m) - sum(Fraction(x, 2 * m) ** 2 for x in tied.values())


def run(n: int, edges) -> list[tuple[Fraction, tuple[int, ...]]]:
    """(modularity, partition) before the first removal and after each one that parts a component."""
    from runner.objects import edge_betweenness, pieces
    left = simple(edges)
    adj: dict = {v: set() for v in range(n)}
    for u, v in left:
        adj[u].add(v)
        adj[v].add(u)
    whole, out, parts = list(left), [], None
    while True:
        now = pieces(adj)
        if now != parts:
            parts, of = now, {v: i for i, c in enumerate(now) for v in c}
            out.append((modularity(n, whole, of), labels(of[v] for v in range(n))))
        if not left:
            return out
        eb = edge_betweenness(adj)
        most = max(eb.values())
        u, v = next(e for e in left if eb[e] == most)
        left.remove((u, v))
        adj[u].discard(v)
        adj[v].discard(u)


def of_graph(params: dict, n: int, edges, directed: bool, work: int = MAX_WORK) -> Equals | None:
    """The run's partitions of highest modularity where there are several, else None (one, or not decided)."""
    m = len(simple(edges))
    if directed or params.get("output") != "membership" or not m or m * m * n > work:
        return None
    got = run(n, edges)
    top = max(q for q, _p in got)
    best = [p for q, p in got if q == top]
    return Equals(n, best) if len(best) > 1 else None


def check(eq: Equals, values) -> tuple[bool, str]:
    """(True, "") when `values`, one label a node, is one of the partitions."""
    flat = [v[0] if isinstance(v, tuple) and len(v) == 1 else v for v in values]
    if len(flat) != eq.n or any(isinstance(v, tuple) or v != v for v in flat):
        return False, "not one label a node"
    if labels(flat) in eq.partitions:
        return True, ""
    return False, f"none of the {len(eq.partitions)} partitions of highest modularity of the run"


_CACHE: dict = {}


def read(fixture_dir, weights: bool = False) -> tuple[int, list, bool]:
    """(nodes, edges, directed) of a fixture directory (meta.json, edges.csv); with `weights` those in place of the edges."""
    from runner import hits_spectrum
    with open(os.path.join(fixture_dir, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    return int(meta["n"]), hits_spectrum.read_edges_csv(os.path.join(fixture_dir, "edges.csv"))[int(weights)], bool(meta["directed"])


def not_unique(params: dict, fixture_dir) -> Equals | None:
    """of_graph of a fixture directory."""
    key = (str(fixture_dir), json.dumps(params, sort_keys=True))
    if key not in _CACHE:
        n, edges, directed = read(fixture_dir)
        _CACHE[key] = of_graph(params, n, edges, directed)
    return _CACHE[key]


def undecided(fixture_dir, ours, ref, work: int = MAX_WORK) -> bool:
    """Whether the run is too long to follow and the two partitions have exactly the same modularity."""
    n, edges, _directed = read(fixture_dir)
    edges = simple(edges)
    return (len(edges) ** 2 * n > work and len(ours) == len(ref) == n
            and modularity(n, edges, labels(ours)) == modularity(n, edges, labels(ref)))
