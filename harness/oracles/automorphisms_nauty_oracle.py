#!/usr/bin/env python3
# oracle-env: pynauty
# oracle-entries: nauty
"""Golden values from nauty 2.8.8 (McKay and Piperno 2014) through pynauty for
the automorphism measures: group order, orbits, and canonical-form
self-consistency.

nauty takes simple coloured graphs; nauty_reduce.py says what each fixture is given as and why the
answers are those of the fixture. Self-loops become part of the node colour: whether a node has one, and
under `multiplicity` how many. Parallel ties are one tie, and under `multiplicity` a node
coloured by their number between the two ends. pynauty reports the group size as a double
(mantissa and exponent), so the exact order comes from its orbits by orbit-stabilizer: the
orbits of the graph, then of the graph with a node of a non-trivial orbit given its own
colour, and so on; the order is the product of the orbit sizes met.

Canonical forms: for each of 8 seeded relabelings, and for rev(fixture) and
perturbed(fixture), whether the certificate of `pynauty.certificate` and the
colours in the order of `pynauty.canon_label` equal those of the fixture.

    python3 oracles/automorphisms_nauty_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pynauty

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from aut_reduce import first_appearance, limbs16, perturbed_pairs, relabeled, rev_pairs, user_colors  # noqa: E402
import unit  # noqa: E402
import nauty_reduce  # noqa: E402

ORACLE = "nauty"
AREA = "automorphisms"
RELABELINGS = 8
FACTS: dict = {}


def network(n, pairs, directed, base, mode):
    """(n, the colour of each node with its loops, {(a, b): ties}, directed), as nauty_reduce takes them."""
    loops, ties = [0] * n, {}
    for a, b in pairs:
        if a == b:
            loops[a] += 1
        else:
            pair = (a, b) if directed or a < b else (b, a)
            ties[pair] = ties.get(pair, 0) + 1
    if mode != "multiplicity":
        loops, ties = [min(k, 1) for k in loops], dict.fromkeys(ties, 1)
    return n, list(zip(base, loops)), ties, directed


def compute(fx, spec):
    e = spec["params"]
    pairs = list(zip(fx.src, fx.tgt))
    kind, mode = e.get("colors", "none"), e.get("edges", "simple")
    base = user_colors(fx.n, kind)
    cache = (fx.name, kind, mode)
    given = network(fx.n, pairs, fx.directed, base, mode)
    if e["fn"] == "automorphism":
        if cache not in FACTS:
            FACTS[cache] = nauty_reduce.group(*given, cache)
        order, orbits = FACTS[cache]
        return first_appearance(orbits) if e["output"] == "orbits" else limbs16(order)
    mine = nauty_reduce.form(*given, cache)

    def same(perm, other_pairs):
        moved = [0] * fx.n
        for v in range(fx.n):
            moved[perm[v]] = base[v]
        return mine == nauty_reduce.form(*network(fx.n, other_pairs, fx.directed, moved, mode), cache)
    if e["check"] == "relabelings":
        return [sum(same(*relabeled(fx.n, pairs, fx.directed, f"nauty-{fx.name}-{s}"))
                    for s in range(RELABELINGS))]
    return [int(same(*rev_pairs(fx.n, pairs))), int(same(*perturbed_pairs(fx.n, pairs)))]


NAUTY_VERSION = (f"nauty via pynauty {pynauty.__version__} (nauty "
                 f"{getattr(pynauty, 'nauty_version', None) or getattr(pynauty, '_nauty_version', '?')})")


def version() -> str:
    return NAUTY_VERSION


def cell(variant, spec, fx):
    if fx.n == 0:
        return None
    return compute(fx, spec)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
