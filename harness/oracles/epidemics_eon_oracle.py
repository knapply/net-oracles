#!/usr/bin/env python3
# oracle-env: eon
"""Golden values from EoN, Epidemics on Networks (Miller and Ting 2019), for
the continuous-time epidemics (manifest/epidemics.yaml, entries with
`time: continuous`): Gillespie_simple_contagion, its exact event-by-event
simulation of a Markov model given as transition graphs, with an S node
moving to I at rate beta per arc from an I node (the arc's multiplicity as
the transmission weight; loops left out, as an infected node never infects
itself) and I moving to S (SIS) or R (SIR) at rate gamma. The mean share of
I and R at each time of `at` (the state after the last event before it) and
the final share of R, over RUNS runs. Inputs and encodings: the area's
definition oracle.

    ~/oracle-envs/eon/bin/python oracles/epidemics_eon_oracle.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

try:
    import EoN
    import networkx as nx
    import numpy as np
except ImportError:  # the tool is not installed here
    print("EoN is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402

ORACLE = "eon"
AREA = "epidemics"
RUNS = 10000
SEED = 20261219


def network(fx):
    """The simple graph (directed when the fixture is) whose edge attribute
    `arcs` counts the fixture's arcs between the two nodes; loops dropped."""
    g = nx.DiGraph() if fx.directed else nx.Graph()
    g.add_nodes_from(range(fx.n))
    count = Counter((a, b) if fx.directed else (min(a, b), max(a, b))
                    for a, b in zip(fx.src, fx.tgt) if a != b)
    for (a, b), k in sorted(count.items()):
        g.add_edge(a, b, arcs=k)
    return g


class Draws:
    """numpy's generator, except that choice() over a list returns the element
    itself: EoN 2.0's weighted rejection sampler indexes its weights by
    rng.choice(items), which numpy returns as an array (unhashable) when the
    items are (source, target) pairs, so every weighted transmission raised
    TypeError. The draws are numpy's, one integer per choice."""

    def __init__(self, seed):
        self.g = np.random.default_rng(seed)

    def choice(self, items, *args, **kwargs):
        if args or kwargs or not isinstance(items, list):
            return self.g.choice(items, *args, **kwargs)
        return items[int(self.g.integers(len(items)))]

    def __getattr__(self, name):
        return getattr(self.g, name)


def times_shares(fx, e):
    model = e["model"]
    beta, gamma = float(e["beta"]), float(e["gamma"])
    t_max = float(e.get("t_max", 100.0))
    at = [float(x) for x in e["at"]]
    g = network(fx)
    h = nx.DiGraph()
    h.add_edge("I", "S" if model == "sis" else "R", rate=gamma)
    j = nx.DiGraph()
    j.add_edge(("I", "S"), ("I", "I"), rate=beta, weight_label="arcs")
    rng = Draws(SEED)
    source = int(e.get("source", -1))
    sums = np.zeros((len(at), 2))
    final = 0.0
    for _ in range(RUNS):
        start = int(rng.integers(fx.n)) if source < 0 else source
        ic = {v: "S" for v in range(fx.n)}
        ic[start] = "I"
        t, i_count, r_count = EoN.Gillespie_simple_contagion(
            g, h, j, ic, ("I", "R"), tmax=t_max, rng=rng)
        t = np.asarray(t)
        for k, a in enumerate(at):
            last = int(np.searchsorted(t, a, side="right")) - 1
            sums[k, 0] += i_count[last] / fx.n
            sums[k, 1] += r_count[last] / fx.n
        final += r_count[-1] / fx.n
    out = []
    for k in range(len(at)):
        out += [float(sums[k, 0] / RUNS), float(sums[k, 1] / RUNS)]
    return out + [float(final / RUNS)]


def version() -> str:
    return f"EoN {EoN.__version__}"


def cell(variant, v, fx):
    e = v["params"]
    if e.get("fn") != "epidemic_simulate" or e.get("time") != "continuous" or fx.n == 0:
        return None
    return times_shares(fx, e)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
