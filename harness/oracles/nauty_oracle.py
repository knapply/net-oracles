#!/usr/bin/env python3
# oracle-env: pynauty
# oracle-entries: nauty
"""Golden values from nauty 2.8.8 (McKay and Piperno 2014) through pynauty:
orbits of the automorphism group (automorphic equivalence) and its order
(the number of isomorphisms between a network and its node-reversed copy).

Networks with parallel edges are not representable in nauty (undefined);
a loop is the vertex's own adjacency, and a network with one is given as a
directed graph, its edges both ways: nauty asks for that (nauty_limit.py).

    python3 oracles/nauty_oracle.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pynauty

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import unit  # noqa: E402
from nauty_limit import call, looped  # noqa: E402

ORACLE = "nauty"
AREA = None
CAP = 5000


def graph(fx, labels: bool, reverse: bool = False):
    """The network, or its node-reversed copy i -> n-1-i; vertices are
    coloured by index parity when `labels` (the manifest's label rule)."""
    adj = {v: set() for v in range(fx.n)}
    flip = (lambda v: fx.n - 1 - v) if reverse else (lambda v: v)
    for a, b in zip(fx.src, fx.tgt):
        a, b = flip(a), flip(b)
        adj[a].add(b)
        if not fx.directed:
            adj[b].add(a)
    coloring = []
    if labels:
        coloring = [s for s in ({v for v in range(fx.n) if v % 2 == 0},
                                {v for v in range(fx.n) if v % 2 == 1}) if s]
    return pynauty.Graph(fx.n, directed=fx.directed or looped(adj),
                         adjacency_dict={v: sorted(w) for v, w in adj.items()},
                         vertex_coloring=coloring)


def version() -> str:
    return f"nauty via pynauty {pynauty.__version__} (nauty {getattr(pynauty, "nauty_version", None) or getattr(pynauty, "_nauty_version", "?")})"


def cell(variant, spec, fx):
    if "multi_edges" in fx.tags or fx.n == 0:
        return None
    if variant == "automorphic_equivalence":
        _, _, _, orbits, _ = call("autgrp", graph(fx, False), (fx.name, False))
        return orbits
    elif variant in ("vf2pp_iso", "vf2pp_iso_labels"):
        labels = variant.endswith("labels")
        key = (fx.name, labels)
        _, g1, g2, _, _ = call("autgrp", graph(fx, labels), key)
        # Isomorphisms onto the reversed copy: as many as the
        # automorphisms when the two (coloured) graphs are isomorphic.
        g_a, g_b = graph(fx, labels), graph(fx, labels, True)
        # nauty's certificate is the adjacency matrix in canonical
        # order; the vertex colours in that order must agree as well.
        color = [v % 2 if labels else 0 for v in range(fx.n)]
        same = (call("certificate", g_a, key) == call("certificate", g_b, key)
                and [color[v] for v in call("canon_label", g_a, key)]
                == [color[v] for v in call("canon_label", g_b, key)])
        # the order is g1 * 10^g2, beyond a double's range on a large star forest
        size = (CAP if g2 >= 4 else round(g1 * 10 ** g2)) if same else 0
        c = min(size, CAP)
        return [(c, 1 if c else 0)]
    else:
        return None


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
