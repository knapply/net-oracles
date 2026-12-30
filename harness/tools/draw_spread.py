#!/usr/bin/env python3
"""The spread of one random draw behind a mean over drawn networks: runner/catalog/draw_spread.tsv, from which
runner/drawn.py makes the room of every value of small_world_sigma and rich_club_normalized.

    python3 harness/tools/draw_spread.py rich_club_normalized [--only NETWORK] [--draws N] >> lines.tsv
    python3 harness/tools/draw_spread.py small_world_sigma [--only NETWORK] [--draws N] [--by networkx] >> lines.tsv

It runs in the environment of python-igraph (harness/oracles/envs), whose rewiring is fast enough for tens of
thousands of networks; `--by networkx` draws with NetworkX's own procedure instead, for the networks on which
python-igraph's side has no value. The tools are run, never read.

One draw:

- rich_club_normalized: one network rewired as the entry says (20 trials a tie), and phi_rewired(k) / phi(k) at each
  k: the entry's answer at k is 1 over the mean of 200 such draws, so the line is on the scale `reciprocal`. Where
  phi(k) is 0 the answer is 0 whatever is drawn, and the line holds a spread of 0;
- small_world_sigma: one round as the entry says, sigma against 20 connected rewired networks: the entry's answer
  is the mean of 10 rounds (scale `value`).

A line: entry, network, index, scale, per (the draws behind one answer of the entry), draws (those drawn here), mean,
sd and range (largest less smallest) of one draw, the rule of the room (runner/drawn.py: RULE below), the tool that
drew, and what the rule does to right answers: `pairs` pairs of answers, each the mean of `per` draws taken at random
from those drawn here, and how many of them lie `beyond` the room. A mean of 10 or 200 draws is not normal in its
tail, and this column is where that would show. The draws
of a network start from the seed SEED, so a table is drawn again as it is."""
from __future__ import annotations

import argparse
import math
import random
import statistics
import sys
from pathlib import Path

HARNESS = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(HARNESS), str(HARNESS / "oracles"), str(HARNESS.parent)]

import common  # noqa: E402
from runner import drawn  # noqa: E402

SEED = 20261230
DRAWS = {"rich_club_normalized": 20000, "small_world_sigma": 4000}
PAIRS, CHUNK = 200000, 2000
RULE = {"rich_club_normalized": "bounded", "small_world_sigma": "normal"}
HEAD = ["entry", "network", "index", "scale", "per", "draws", "mean", "sd", "range", "rule", "by", "pairs", "beyond"]


def beyond(col, per, most, rng):
    """Of PAIRS pairs of means of `per` draws of `col`, those further apart than the room `most`."""
    import numpy as np
    if most == 0:
        return 0
    a, n = np.asarray(col), 0
    for _ in range(PAIRS // CHUNK):
        x = a[rng.integers(0, len(a), (2, CHUNK, per))].mean(axis=2)
        n += int((np.abs(x[0] - x[1]) > most).sum())
    return n


def compared(entry, spec, by):
    """The small networks on which the side `by` of the entry holds a value."""
    out = []
    for name in common.fixture_names():
        fx = common.load_fixture(name)
        if common.applies(spec, fx) and not common.declared_undefined(spec, by, fx) and not common.size_skip(spec, by, fx):
            out.append(fx)
    return out


def phi_of(deg, pairs, top):
    """phi(k) for k = 0 .. top - 1 of the ties `pairs` between nodes of the degrees `deg` (pyigraph_oracle.rich_club)."""
    ties = [0] * (top + 2)
    for a, b in pairs:
        ties[min(min(deg[a], deg[b]), top + 1)] += 1
    nodes = [0] * (top + 2)
    for d in deg:
        nodes[min(d, top + 1)] += 1
    out = []
    for k in range(top):
        n, e = sum(nodes[k + 1:]), sum(ties[k + 1:])
        out.append(2 * e / (n * (n - 1)))
    return out


def rich_club(fx, e, draws):
    import pyigraph_oracle as unit_
    g = unit_.simple_undirected(fx)
    phi, deg = unit_.rich_club(g), g.degree()
    assert phi == phi_of(deg, g.get_edgelist(), len(phi)), fx.name
    random.seed(SEED)
    rows = []
    for _ in range(draws):
        h = g.copy()
        h.rewire(n=int(e["q"]) * g.ecount(), allowed_edge_types="simple")
        drawn = phi_of(deg, h.get_edgelist(), len(phi))
        rows.append([x / p if p else 0.0 for x, p in zip(drawn, phi)])
    return "reciprocal", int(e["n_samples"]), list(zip(*rows))


def sigma_igraph(fx, e, draws):
    import pyigraph_oracle as unit_
    g = unit_.simple_undirected(fx)
    c, ell = g.transitivity_undirected(), g.average_path_length()
    random.seed(SEED)
    vals = []
    for _ in range(draws):
        refs = [unit_.connected_reference(g, int(e["niter"])) for _ in range(int(e["nrand"]))]
        cr = sum(h.transitivity_undirected() for h in refs) / len(refs)
        lr = sum(h.average_path_length() for h in refs) / len(refs)
        vals.append(math.nan if cr == 0 else (c / cr) / (ell / lr))
    return "value", int(e["seeds"]), [vals]


REFERENCES = 2000           # of NetworkX, from which its rounds are made


def sigma_networkx(fx, e, draws):
    """Rounds of NetworkX's own procedure, as nx.sigma makes one (the transitivity and the mean distance of the network over
    their means on `nrand` networks of nx.random_reference). A reference takes a quarter of a second on 200 nodes, so the
    rounds are made of REFERENCES references drawn once, `nrand` of them taken at random for each round."""
    import networkx as nx
    import numpy as np
    import rewiring_networkx_oracle as unit_
    g = unit_.simple(fx)
    c, ell = nx.transitivity(g), nx.average_shortest_path_length(g)
    refs = [nx.random_reference(g, niter=e["niter"], seed=SEED + d) for d in range(REFERENCES)]
    cs = np.array([nx.transitivity(h) for h in refs])
    ls = np.array([nx.average_shortest_path_length(h) for h in refs])
    pick = np.random.default_rng(SEED).integers(0, REFERENCES, (draws, int(e["nrand"])))
    cr, lr = cs[pick].mean(axis=1), ls[pick].mean(axis=1)
    return "value", int(e["seeds"]), [[float(x) for x in (c / cr) / (ell / lr)]]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("entry", choices=sorted(DRAWS))
    ap.add_argument("--only")
    ap.add_argument("--draws", type=int)
    ap.add_argument("--by", default="pyigraph", choices=("pyigraph", "networkx"))
    a = ap.parse_args()
    spec = common.load_manifest()[a.entry]
    e, draws = spec["params"], a.draws or DRAWS[a.entry]
    if a.entry == "rich_club_normalized" and a.by != "pyigraph":
        ap.error("the rewired networks of the rich club are drawn with python-igraph")
    f = rich_club if a.entry == "rich_club_normalized" else sigma_igraph if a.by == "pyigraph" else sigma_networkx
    import numpy as np
    rng = np.random.default_rng(SEED)
    for fx in compared(a.entry, spec, a.by):
        if a.only and fx.name != a.only:
            continue
        try:
            scale, per, columns = f(fx, e, draws)
        except Exception as ex:      # noqa: BLE001 (the tool has no answer there; said, and no line)
            print(f"{a.entry} {fx.name}: no draws ({type(ex).__name__}: {ex})", file=sys.stderr)
            continue
        for i, col in enumerate(columns):
            if any(x != x for x in col):
                print(f"{a.entry} {fx.name} index {i}: a draw is no number, no line", file=sys.stderr)
                continue
            mean, sd, wide = statistics.fmean(col), statistics.pstdev(col), max(col) - min(col)
            if wide <= 1e-12 * max(1.0, abs(mean)):
                sd = wide = 0.0              # one value in every draw, to the rounding of its sum
            rec = {"per": per, "sd": sd, "range": wide, "rule": RULE[a.entry]}
            print("\t".join([a.entry, fx.name, str(i), scale, str(per), str(len(col)), repr(mean), repr(sd), repr(wide),
                             rec["rule"], a.by, str(PAIRS), str(beyond(col, per, drawn.room(rec), rng))]), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
