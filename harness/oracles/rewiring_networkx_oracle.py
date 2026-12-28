#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for edge
swaps, reference graphs, the small-world coefficients, and the rich-club
coefficient (see the area's definition oracle for the contracts and encodings).

    python3 oracles/rewiring_networkx_oracle.py
"""

from __future__ import annotations

import math
import multiprocessing
import re
import sys
import warnings
from collections import Counter
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402
import unit  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from runner import portable  # noqa: E402

ORACLE = "networkx"
AREA = "rewiring"
MOST_PROCESSES = 60     # Windows waits for at most 63 handles at once


def simple(fx):
    g = nx.DiGraph() if fx.directed else nx.Graph()
    g.add_nodes_from(range(fx.n))
    g.add_edges_from(zip(fx.src, fx.tgt))
    return g


# What NetworkX raises on an input it cannot take. Any other exception (a wrong parameter name, an
# error of this script) stops the cell.
REFUSALS = (nx.NetworkXException, ZeroDivisionError, IndexError, ValueError, StopIteration)
# Its words for a network outside the conditions of a swap, the entries' "no value" (NA): too few nodes or
# edges, and for the connected swap a disconnected network. Every other end is a refusal, the search that is
# out of tries among them: it does not say whether a swap exists.
NO_SWAP = re.compile(r"(Di)?Graph has fewer tha[nt] (four nodes|[23] edges)\.?|Graph not connected")


def adds_no_loop(before, after):
    """Whether every self-loop of the result was in the input: the part of `simple` a result can
    fail. A Graph or DiGraph holds no parallel edges; a swap that would make one loses an edge, and
    the number of edges in the contract shows it."""
    return set(nx.nodes_with_selfloops(after)) <= set(nx.nodes_with_selfloops(before))


def contract(fx, procedure, before, after):
    simple_ok = adds_no_loop(before, after)
    if procedure == "directed":
        return (int(dict(before.in_degree) == dict(after.in_degree)),
                int(dict(before.out_degree) == dict(after.out_degree)), int(simple_ok),
                after.number_of_edges())
    same = Counter(dict(before.degree)) == Counter(dict(after.degree)) and \
        dict(before.degree) == dict(after.degree)
    m = after.number_of_edges()
    if procedure == "double":
        return (int(same), int(simple_ok), m)
    if procedure == "connected":
        return (int(same), int(nx.is_connected(after)), m)
    keeps = (not nx.is_connected(before)) or nx.is_connected(after)
    return (int(same), int(keeps), m)


def draw(job):
    f, g, niter, nrand, s = job
    return f(g, niter=niter, nrand=nrand, seed=s)


def draws(f, g, niter, nrand, seeds):
    """f(g) at the seeds 0 to seeds - 1, over the cores the process may use: a draw depends on its
    seed alone, so the values and their order are those of one core. The first draw runs here, so a
    network that the tool refuses is refused at once.

    The cost, measured for this whole script on hosted runners of 4 CPUs: 281 s with 10 draws of
    small_world_omega on one core (16 December 2026), 978 s with 200 draws (run 51607684548), 1,271 s
    with 160 draws on another runner (run 51620419142). Nearly all of the rise is
    real_small_senate_month (2,791 edges, about 12 CPU seconds a draw)."""
    first = draw((f, g, niter, nrand, 0))
    jobs = [(f, g, niter, nrand, s) for s in range(1, seeds)]
    cores = min(portable.usable_cpus(), MOST_PROCESSES)
    if cores < 2 or seeds < 50:
        return [first] + [draw(j) for j in jobs]
    # started afresh, not forked: Windows has no fork, and every platform takes the same way
    with multiprocessing.get_context("spawn").Pool(cores) as pool:
        return [first] + pool.map(draw, jobs, chunksize=1)


def compute(fx, e):
    g = simple(fx)
    fn = e["fn"]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if fn == "swap_contract":
                p = e["procedure"]
                h = g.copy()
                if p == "double":
                    # a dense graph takes about 1 try in 90, so 1000 are too few for 10 swaps
                    nx.double_edge_swap(h, nswap=10, max_tries=100000, seed=7)
                elif p == "connected":
                    nx.connected_double_edge_swap(h, nswap=20, seed=7)
                elif p == "directed":
                    # a dense digraph takes up to 1 try in 7,000 (11 nodes, 103 of 110 arcs)
                    nx.directed_edge_swap(h, nswap=5, max_tries=100000, seed=7)
                elif p == "random":
                    h = nx.random_reference(g, niter=2, seed=7)
                else:
                    h = nx.lattice_reference(g, niter=2, seed=7)
                return [contract(fx, p, g, h)]
            if fn == "small_world":
                f = nx.sigma if e["coefficient"] == "sigma" else nx.omega
                vals = draws(f, g, e["niter"], e["nrand"], e.get("seeds", 1))
                r = sum(vals) / len(vals)
                return [r]                   # NaN written nan
            if fn == "rich_club":
                rc = nx.rich_club_coefficient(g, normalized=bool(e.get("normalized")),
                                              Q=e.get("q", 100), n_samples=e.get("n_samples", 1),
                                              seed=7)
                return [rc[k] for k in range(len(rc))]
    except REFUSALS as ex:                   # NetworkX refuses the input
        if fn == "swap_contract" and isinstance(ex, nx.NetworkXError) and NO_SWAP.fullmatch(str(ex)):
            return [NA]
        raise unit.Refused(f"NetworkX raises {type(ex).__name__}: {ex}") from ex
    return None


def undefined(fx, spec):
    o = spec["oracles"][ORACLE]
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    return fx.name in o.get("undefined_on", []) or tags & set(o.get("undefined_when", []))


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    if undefined(fx, spec):
        return None
    return compute(fx, spec["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
