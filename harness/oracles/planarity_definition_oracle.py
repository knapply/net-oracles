#!/usr/bin/env python3
"""Definition oracle for the planarity measures: planarity by path addition
(Demoucron, Malgrange and Pertuiset 1964) on each biconnected block of the
simple undirected graph underlying the fixture (code shared with
structure_nx_definition_oracle.py), outerplanarity by the apex graph (Chartrand and Harary 1967: G is
outerplanar exactly when G plus a node joined to every node is planar),
NetworkX's Kuratowski subgraph by its edge-deletion order (the edges left
depend on the order alone, not on the planarity test), and the properties every correct embedding, Kuratowski certificate and drawing
has (expected values of the validity entries; the checkers themselves are
in runner/objects.py and are run on NetworkX's and Boost's results by
the other oracles, and on a candidate's). Inputs and encodings: manifest/planarity.yaml.

    python3 oracles/planarity_definition_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, NA  # noqa: E402
import forced  # noqa: E402
import unit  # noqa: E402
from structure_nx_definition_oracle import block_planar, blocks, kuratowski_by_deletion  # noqa: E402

ORACLE = "definition"
AREA = "planarity"
MEASURES = {}


def measure(name):
    def wrap(f):
        MEASURES[name] = f
        return f
    return wrap


def simple_adjacency(n, pairs, apex=False):
    """Successor sets of the simple graph, plus an apex node n joined to
    every node when asked."""
    succ = {v: set() for v in range(n + (1 if apex else 0))}
    for a, b in pairs:
        succ[a].add(b)
        succ[b].add(a)
    if apex:
        for v in range(n):
            succ[v].add(n)
            succ[n].add(v)
    return succ


def planar(n, pairs, apex=False):
    succ = simple_adjacency(n, pairs, apex)
    return all(block_planar(b) for b in blocks(len(succ), succ))


def pairs_of(fx):
    return sorted({(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt) if a != b})


@measure("pl_planar")
def _planar(fx, e):
    return [int(planar(fx.n, pairs_of(fx)))]


@measure("pl_embedding_valid")
def _valid(fx, e):
    return [1 if planar(fx.n, pairs_of(fx)) else NA]


@measure("pl_embedding_darts")
def _darts(fx, e):
    return [1, 1, 1] if planar(fx.n, pairs_of(fx)) else [NA]


@measure("pl_kuratowski_valid")
def _kuratowski(fx, e):
    return [NA] if planar(fx.n, pairs_of(fx)) else [1, 1]


@measure("pl_kuratowski_contained")
def _kuratowski_contained(fx, e):
    return _kuratowski(fx, e)


@measure("pl_kuratowski_nx")
def _kuratowski_nx(fx, e):
    """NetworkX's deletion order on the graph built edge by edge in the
    fixture's order: node by node, each node's edges to larger nodes in the
    order the pair first appears in the fixture (an edge to a smaller node
    was tested from that node)."""
    nbrs = {v: [] for v in range(fx.n)}
    for a, b in zip(fx.src, fx.tgt):
        if a != b and b not in nbrs[a]:
            nbrs[a].append(b)
            nbrs[b].append(a)
    order = [(u, v) for u in range(fx.n) for v in nbrs[u] if v > u]
    k = kuratowski_by_deletion(fx.n, order)
    return [NA] if k is None else [x for p in k for x in p]


@measure("pl_outerplanar")
def _outerplanar(fx, e):
    return [int(planar(fx.n, pairs_of(fx), apex=True))]


@measure("pl_outerplanar_valid")
def _outer_valid(fx, e):
    return [NA] if planar(fx.n, pairs_of(fx), apex=True) else [1]


@measure("pl_layout_valid")
def _layout(fx, e):
    return [1, 1, 1, 1] if planar(fx.n, pairs_of(fx)) else [NA]


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def forced_rings(fx, from_smallest):
    rings = forced.rings(forced.simple(fx.n, fx.src, fx.tgt), bool(_planar(fx, None)[0]), from_smallest)
    return [NA] if rings is None else [x for r in rings for x in [len(r)] + r]


@measure("pl_embedding")
def _embedding_forced(fx, e):
    return forced_rings(fx, False)


@measure("pl_embedding_smallest")
def _smallest_forced(fx, e):
    return forced_rings(fx, True)



def cell(variant, v, fx):
    f = MEASURES.get(v["params"]["fn"])
    if f is not None:
        return f(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
