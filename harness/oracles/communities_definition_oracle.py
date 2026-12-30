#!/usr/bin/env python3
"""Definition oracle for the communities area: seed samples of label propagation (the randomized
lane, harness/randomized.md), each rule run as its paper states it, in exact arithmetic, with
Python's own generator (random.Random(seed)) for every draw. Shares no code with any tool or with
the other oracles; no network library is imported.

- Dominance rule (Raghavan, Albert and Kumara 2007, section III): every node starts with a label
  of its own; each sweep visits the nodes in a fresh random order (random.shuffle), and a visited
  node with neighbours takes a label of largest total weight among its neighbours' labels, drawn
  uniformly among the tied ones (random.choice over them, in increasing label order) whether or
  not its own label is one of them. The run stops after a sweep at whose end every node's label
  is of largest weight among its neighbours'.
- Retention rule (the same, but a node whose label is already of largest weight keeps it; the
  run stops after a sweep without change, which is the same stopping state).
- Fast label propagation (Traag and Subelj 2023, Scientific Reports 13, 2701, Algorithm 1): a
  queue holds every node in a random order (random.shuffle); the first node in it is taken out
  and, when it has neighbours, takes a label of largest weight among its neighbours' drawn
  uniformly among the tied ones; when its label changed, every neighbour whose label differs from
  the new one and that is not in the queue is appended, in increasing node order. The run stops
  when the queue is empty.

For each seed 0..N-1 (the entry's `seeds`) one line `quality groups`: the modularity of the
partition at resolution 1 (Newman and Girvan 2004), sum over groups of W_c / m - (K_c / 2m)^2 in
exact rational arithmetic, and the number of groups. Written only on simple graphs with positive
weights and an edge (the lane's inputs, as the manifest declares).

The deterministic measures of the area (Walktrap, Voronoi communities, the map equation of a fixed
partition, exact maximum modularity, the number of fluid communities, partition comparison) are
computed from their definitions in partitions_exact.py. The label propagation fixed-point entries
get the value every stopped label propagation has, 1, and the Leiden connectedness entries the
value every Leiden partition has, 1 (the runner computes the share from the labels a tool answers
with). The entries that report the value of one seeded heuristic run (Leiden's modularity and CPM
quality, the spinglass energy, Infomap's codelength) have no value of that run here: the
definition writes the exact optimum of the objective over every partition on the small graphs
where every partition can be listed (partitions_exact.objective_optimum), which the manifest
compares as a bound on any tool's answer. The mean codelength of seeded runs over links in both
directions (infomap_quality) has the same bound, the least over every partition of that directed flow.

    python3 oracles/communities_definition_oracle.py
"""

from __future__ import annotations

import math
import random
import sys
from collections import deque
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, NA, applies  # noqa: E402
import unit  # noqa: E402
import codelength_exact  # noqa: E402  (the shortest codelength of any partition)
import partitions_exact  # noqa: E402  (Walktrap, Voronoi, exact modularity, comparison)

ORACLE = "definition"
AREA = "communities"


def adjacency(fx, weighted):
    """[{u: w}] of the simple undirected graph (loops left out, parallel weights added)."""
    adj = [dict() for _ in range(fx.n)]
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            continue
        w = Fraction(fx.weights[i]) if weighted and fx.weighted else Fraction(1)
        adj[a][b] = adj[a].get(b, Fraction(0)) + w
        adj[b][a] = adj[b].get(a, Fraction(0)) + w
    return adj


def heaviest(adj, lab, v):
    """The labels of largest total weight among v's neighbours, in increasing order."""
    score = {}
    for u, w in adj[v].items():
        score[lab[u]] = score.get(lab[u], Fraction(0)) + w
    top = max(score.values())
    return [c for c in sorted(score) if score[c] == top]


def sweeps(adj, rng, retain):
    """Raghavan et al.'s asynchronous label propagation: the dominance rule, or with `retain` the
    retention rule."""
    n = len(adj)
    lab = list(range(n))
    while True:
        order = list(range(n))
        rng.shuffle(order)
        for v in order:
            if not adj[v]:
                continue
            best = heaviest(adj, lab, v)
            if retain and lab[v] in best:
                continue
            lab[v] = rng.choice(best)
        if all(not adj[v] or lab[v] in heaviest(adj, lab, v) for v in range(n)):
            return lab


def fast(adj, rng, start="random"):
    """Traag and Subelj's fast label propagation (a queue of the nodes whose label may change). With
    start = "index" the queue starts with the nodes in index order instead of a random one: not the
    paper's rule, but the one whose law python-igraph's fast variant follows (runner/tests/test_layers.py
    shows the agreement; the manifest's reason on label_prop_fast_seeds cites it)."""
    n = len(adj)
    lab = list(range(n))
    order = list(range(n))
    if start == "random":
        rng.shuffle(order)
    queue, queued = deque(order), set(order)
    while queue:
        v = queue.popleft()
        queued.discard(v)
        if not adj[v]:
            continue
        new = rng.choice(heaviest(adj, lab, v))
        if new != lab[v]:
            lab[v] = new
            for u in sorted(adj[v]):
                if lab[u] != new and u not in queued:
                    queue.append(u)
                    queued.add(u)
    return lab


def modularity(adj, lab):
    """Newman's modularity of the partition, exactly; None without an edge."""
    k = [sum(d.values(), Fraction(0)) for d in adj]
    two_m = sum(k, Fraction(0))
    if two_m == 0:
        return unit.nothing("no weight between nodes: the modularity divides by it")
    inside, strength = Fraction(0), {}
    for v, d in enumerate(adj):
        strength[lab[v]] = strength.get(lab[v], Fraction(0)) + k[v]
        for u, w in d.items():
            if lab[u] == lab[v]:
                inside += w          # each inside edge twice: 2 W_c
    return inside / two_m - sum(x * x for x in strength.values()) / (two_m * two_m)


RULES = {"dominance": lambda adj, rng: sweeps(adj, rng, False),
         "retention": lambda adj, rng: sweeps(adj, rng, True),
         "fast": fast}


def seed_sample(e, fx):
    rule = RULES.get(e.get("variant"))
    if rule is None:
        return None
    adj = adjacency(fx, bool(e.get("weighted")))
    out = []
    for s in range(int(e["seeds"])):
        lab = rule(adj, random.Random(s))
        q = modularity(adj, lab)
        if q is None:
            return None
        out.append((float(q), float(len(set(lab)))))
    return out


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    e = v["params"]
    ospec = v["oracles"].get(ORACLE)
    if ospec is None:
        return None
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    if not applies(v, fx) or fx.name in ospec.get("undefined_on", []) \
            or tags & set(ospec.get("undefined_when", [])) \
            or ("only_on" in ospec and fx.name not in ospec["only_on"]):
        return None
    if e.get("fn") == "leiden" and e.get("output") == "membership":
        # The guarantee, not a value of any partition: every group of a partition the Leiden
        # method returns is connected (Traag, Waltman and van Eck 2019, the refinement phase), so
        # the share of connected groups in an answer is 1. The runner computes that share from
        # the labels a tool answers with (the entry's `object`); this is the value it must equal
        # (harness/constant_references.tsv), on a graph with a node.
        if not fx.n:
            raise unit.Declined("no nodes")
        return [1.0]
    if e.get("output") == "value_and_labels":
        # A stated value is that of the stated partition or it is wrong: 1, which the runner computes
        # from the value and the labels answered (the entry's `object`). Nothing where no value exists:
        # no edge (the energy), no edge of an undirected network but self-links (the codelength).
        if e["fn"] == "infomap" and fx.directed:
            return [1.0] if fx.n else None
        if all(a == b for a, b in zip(fx.src, fx.tgt)):
            raise unit.Declined("no edge between two nodes: the value stated has none to equal")
        return [1.0]
    if e.get("fn") == "label_propagation" and e.get("output") == "seed_sample":
        return seed_sample(unit.sample_params(v, fx), fx)
    if e.get("fn") == "label_propagation" and e.get("output") == "fixed_point":
        # The fixed-point property, not a value of any partition: label propagation stops only
        # when every node's label is of largest weight among its neighbours' (Raghavan et al. 2007;
        # the fast variant's empty queue, Traag and Subelj 2023, and the semi-synchronous rule's
        # stable labelling likewise), so the fraction of such nodes in an answer is 1. The runner
        # computes that fraction from the labels of the tool judged (the entry's `object`); this is
        # the value it must equal (harness/constant_references.tsv), on a graph with a node.
        if not fx.n:
            raise unit.Declined("no nodes")
        return [1.0]
    if e.get("fn") == "infomap" and e.get("output") == "quality":
        # the network the entry asks about: every link in both directions, the walk that teleports
        got = codelength_exact.shortest(fx.n, [link for a, b in zip(fx.src, fx.tgt)
                                               for link in ((a, b, Fraction(1)), (b, a, Fraction(1)))], True)
        values = None if got is None else [got[0]]
    else:
        values = partitions_exact.compute(e, fx)
    if values is None:
        raise unit.Declined("no partition to score: no edges, or none that the search may list")
    # a value that is not defined: the entry's non-number where it declares one; an entry that
    # declares none is undefined on this input (undefined_when), and the cell is declined
    declared = v.get("non_numbers", [])
    if None in values and not declared:
        raise unit.Refused("the measure has no value on this input")
    undefined = math.nan if "nan" in declared else NA
    return [undefined if x is None else x for x in values]


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
