#!/usr/bin/env python3
# oracle-env: pynauty
# oracle-entries: nauty
"""Golden values from nauty 2.8.8 (McKay and Piperno 2014) through pynauty:
orbits of the automorphism group (automorphic equivalence) and its order
(the number of isomorphisms between a network and its node-reversed copy).

Networks with parallel edges are not representable in nauty (undefined). A loop is part of its node's
colour; nauty_reduce.py says what a network is given as and why the answers are the network's.

    python3 oracles/nauty_oracle.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pynauty

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import unit  # noqa: E402
import nauty_reduce  # noqa: E402

ORACLE = "nauty"
AREA = None
CAP = 5000


def network(fx, labels: bool, reverse: bool = False):
    """The network, or its node-reversed copy i -> n-1-i, as nauty_reduce takes it; vertices are
    coloured by index parity when `labels` (the manifest's label rule)."""
    looped, ties = [0] * fx.n, {}
    for a, b in zip(fx.src, fx.tgt):
        if reverse:
            a, b = fx.n - 1 - a, fx.n - 1 - b
        if a == b:
            looped[a] = 1
        else:
            ties[(a, b) if fx.directed or a < b else (b, a)] = 1
    return fx.n, [(v % 2 if labels else 0, looped[v]) for v in range(fx.n)], ties, fx.directed


def version() -> str:
    return f"nauty via pynauty {pynauty.__version__} (nauty {getattr(pynauty, "nauty_version", None) or getattr(pynauty, "_nauty_version", "?")})"


def cell(variant, spec, fx):
    if "multi_edges" in fx.tags or fx.n == 0:
        return None
    if variant == "automorphic_equivalence":
        return nauty_reduce.group(*network(fx, False), (fx.name, False))[1]
    elif variant in ("vf2pp_iso", "vf2pp_iso_labels"):
        labels = variant.endswith("labels")
        key = (fx.name, labels)
        # Isomorphisms onto the reversed copy: as many as the
        # automorphisms when the two (coloured) graphs are isomorphic.
        same = (nauty_reduce.form(*network(fx, labels), key)
                == nauty_reduce.form(*network(fx, labels, True), key))
        c = min(nauty_reduce.group(*network(fx, labels), key)[0], CAP) if same else 0
        return [(c, 1 if c else 0)]
    else:
        return None


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
