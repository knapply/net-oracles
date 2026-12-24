#!/usr/bin/env python3
"""Why NetworkX's Leiden follows another law than python-igraph's: its steps, changed one at a time
(the evidence of harness/randomized.md, "NetworkX's Leiden", and of finding F251).

    python3 harness/tools/nx_leiden_cause.py modularity|cpm [variant ...]      # SEEDS (200), FIXTURES

For every lane fixture of leiden_seeds (or leiden_seeds_cpm at 0.1) and every variant: the mean
quality and number of groups over the seeds, the seeds whose partition fails each guarantee of layer
(b), and whether the two laws are python-igraph's, at its stable iteration (the committed sample) and
after one iteration (`one`: n_iterations = 1), by the lane's two tests per statistic, Holm at 0.001
over the four. The variants run NetworkX's own functions (networkx/algorithms/community/leiden.py,
BSD) under another driver:

    nx        leiden_communities as it is
    driver    the driver below with nothing changed; it must reproduce `nx` seed for seed
    coarse    returns the moved partition P of the last level in place of the refined one
    iterate   one pass of all levels is an iteration; the next starts from its partition, until one
              changes nothing (the stable iteration of Traag, Waltman and van Eck 2019)
    shuffle   the refinement visits a community's nodes in random order, as the paper and NetworkX's
              own documentation say, not in the order of a Python set
    empty     the moving phase also offers a node an empty community, as the paper does
    zero      the refinement also merges at a gain of 0 and counts a set that is well connected
              with equality, as the paper does
    ig1       python-igraph with n_iterations = 1 in place of -1
Names joined by + combine. Not run by any job: a research tool whose output the text cites.
"""
import math
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "harness", "tools"))
import networkx as nx  # noqa: E402

import seed_laws  # noqa: E402
from runner import layers  # noqa: E402

nxl = sys.modules["networkx.algorithms.community.leiden"]
SEEDS = int(os.environ.get("SEEDS", "200"))
PROPS = ("connected", "node_optimal", "merge_optimal", "dense")


class Level:
    """A network of one level: the graph NetworkX's functions take, and the gain of joining a node
    or a set of nodes to a set, in the units of leiden.py (edge weight less the null model)."""

    def __init__(self, G, sizes, gamma, modularity):
        self.G, self.sizes, self.gamma, self.modularity = G, sizes, gamma, modularity

    def delta(self, add, community):
        if not community:
            return 0
        wts = self.G.graph["edge_wts"]
        if not isinstance(add, set):
            add = {add}
        a, c = (add, community) if len(add) <= len(community) else (community, add)
        e = sum(w for u in a for v, w in wts[u].items() if v in c)
        # the factors in leiden.py's order: ties between gains hang on the last bit
        joined, own = sum(self.sizes[u] for u in add), sum(self.sizes[u] for u in community)
        return e - (self.gamma * joined * own if self.modularity else self.gamma * own * joined)


def move(G, node2com, delta, rng):
    """The paper's MoveNodesFast, with the empty community among the choices."""
    P = {}
    for v, c in node2com.items():
        P.setdefault(c, set()).add(v)
    fresh = max(P) + 1
    queue = list(node2com)
    rng.shuffle(queue)
    queue = dict.fromkeys(queue)
    while queue:
        u = next(iter(queue))
        queue.pop(u)
        old = node2com[u]
        near = {node2com[v] for v in G[u]} - {old}
        rest = P[old] - {u}
        best, where = max(((delta(u, P[c]), c) for c in near), default=(-math.inf, None))
        if best < 0:
            best, where = 0, fresh
        if best > delta(u, rest) + 1e-12:
            fresh += where == fresh
            node2com[u] = where
            P[old].discard(u)
            P.setdefault(where, set()).add(u)
            queue.update((v, None) for v in G[u] if node2com[v] != where)
    return [p for p in P.values() if p]


def refine(C, G, delta, rng, theta, shuffle, zero):
    """The paper's MergeNodesSubset, with the two departures of leiden.py as switches."""
    def ok(x):
        return x > -1e-12 if zero else x > 0
    order = list(C)
    if shuffle:
        rng.shuffle(order)
    sets = [{u} for u in order]
    T = [delta(u, C - {u}) if len(C) > 1 else 0 for u in order]
    well = [i for i in range(len(order)) if ok(T[i])]
    for i in well:
        u = order[i]
        if len(sets[i]) != 1:
            continue
        nbrs = set(G[u])
        cand = [(j, delta(u, s)) for j, s in enumerate(sets) if j != i and s and s & nbrs and ok(T[j])]
        cand = [(j, d) for j, d in cand if ok(d)]
        if not cand:
            continue
        top = max(d for _, d in cand)
        j = rng.choices([j for j, _ in cand], weights=[math.exp((d - top) / theta) for _, d in cand])[0]
        sets[i].remove(u)
        T[i] = -1
        sets[j].add(u)
        T[j] = delta(sets[j], C - sets[j]) if C - sets[j] else 0
    return [s for s in sets if s]


def quality(G, parts, objective, resolution):
    if objective == "modularity":
        return nx.community.modularity(G, parts, resolution=resolution)
    m = G.number_of_edges()
    return sum(2 * G.subgraph(c).number_of_edges() - resolution * len(c) ** 2 for c in parts) / (2 * m)


def driver(G0, seed, objective, resolution, how, theta=0.01):
    """leiden_partitions' loop, with the changes named in `how`."""
    rng = random.Random(seed)
    start, before = {v: i for i, v in enumerate(G0)}, None
    while True:
        G = G0.copy()
        nx.set_edge_attributes(G, 1, "weight")
        G.graph["edge_wts"] = {u: {v: 1 for v in G[u]} for u in G}
        nx.set_node_attributes(G, {v: {v} for v in G}, "nodes")
        if objective == "modularity":
            sizes, gamma = dict(G.degree()), resolution / (2 * G.number_of_edges())
        else:
            sizes, gamma = dict.fromkeys(G, 1), resolution
        node2com, attrs = dict(start), {"size": sizes}
        Q = quality(G0, [{v} for v in G0], objective, resolution)
        while True:
            lev = Level(G, attrs["size"], gamma, objective == "modularity")
            P = (move(G, node2com, lev.delta, rng) if "empty" in how
                 else nxl._move_nodes_fast(G, node2com, lev.delta, seed=rng))
            if "shuffle" in how or "zero" in how:
                R = [refine(C, G, lev.delta, rng, theta, "shuffle" in how, "zero" in how) for C in P]
            else:
                R = [nxl._merge_node_subset(G, C, lev.delta, rng, theta) for C in P]
            names = dict(G.nodes(data="nodes"))
            coarse = [set().union(*(names[u] for u in C)) for C in P]
            fine = [set().union(*(names[u] for u in s)) for r in R for s in r]
            Qn = quality(G0, fine, objective, resolution)
            better, Q = Qn - Q > 1e-7, Qn
            if not better:
                break
            G, node2com = nxl._create_aggregate_graph(G, R, attrs)
        out = coarse if "coarse" in how or "iterate" in how else fine
        if "iterate" not in how:
            return out
        if {frozenset(c) for c in out} == before:
            return out
        before = {frozenset(c) for c in out}
        start = {v: i for i, c in enumerate(out) for v in c}


def partition(variant, G, seed, objective, resolution):
    if variant == "nx":
        return nx.community.leiden_communities(G, weight=None, resolution=resolution, seed=seed, metric=objective)
    if variant == "ig1":
        import igraph as ig
        random.seed(seed)
        g = ig.Graph(n=len(G), edges=list(G.edges()))
        return [set(c) for c in g.community_leiden(objective_function="CPM" if objective == "cpm" else "modularity",
                                                   resolution=resolution, n_iterations=1)]
    return driver(G, seed, objective, resolution, set(variant.split("+")))


def main():
    objective = sys.argv[1]
    variants = sys.argv[2:] or ["nx", "driver"]
    resolution = 1.0 if objective == "modularity" else 0.1
    key = "leiden_seeds" if objective == "modularity" else "leiden_seeds_cpm"
    pick = set(filter(None, os.environ.get("FIXTURES", "").split(",")))
    total = {v: [0, 0, 0] for v in variants}

    def same_law(a, b):
        ps = [p for i in (0, 1) for _t, _x, p in layers.two_sample([x[i] for x in a], [x[i] for x in b])]
        return not any(layers.holm(ps, 0.001)), min(ps)
    for gid, og in seed_laws.fixtures(False).items():
        if pick and gid not in pick:
            continue
        ref = seed_laws.randomized.reference_sample(seed_laws.HARNESS, "pyigraph", gid, key)
        G = nx.Graph()
        G.add_nodes_from(range(og.n))
        G.add_edges_from(seed_laws.simple_edges(og, False))
        sg = layers.SimpleGraph(og.n, og.edges, False)
        print(f"{gid}\tpython-igraph\tquality {sum(r[0] for r in ref) / len(ref):.5f}\tbest {max(r[0] for r in ref):.5f}\t"
              f"groups {sum(r[1] for r in ref) / len(ref):.2f}")
        one = [(round(quality(G, c, objective, resolution), layers.STAT_DIGITS), len(c))
               for c in (partition("ig1", G, s, objective, resolution) for s in range(SEEDS))]
        asis, seen = None, {}
        for v in variants:
            t0, sample, fails = time.time(), [], dict.fromkeys(PROPS, 0)
            for s in range(SEEDS):
                parts = partition(v, G, s, objective, resolution)
                k = frozenset(frozenset(c) for c in parts)
                if k not in seen:
                    lab = [0] * og.n
                    for i, c in enumerate(parts):
                        for u in c:
                            lab[u] = i
                    spec = {"objective": objective, "resolution": resolution, "slack": 1e-10, "properties": PROPS}
                    seen[k] = [p for p in PROPS if not layers.PROPERTIES[p](sg, lab, spec)[0]]
                for p in seen[k]:
                    fails[p] += 1
                sample.append((round(quality(G, parts, objective, resolution), layers.STAT_DIGITS), len(parts)))
            if v == "nx":
                asis = sample
            if v == "driver" and asis is not None and sample != asis:
                raise SystemExit(f"{gid}: the driver does not reproduce NetworkX")
            (same, p), (first, p1) = same_law(ref, sample), same_law(one, sample)
            total[v][0] += same
            total[v][1] += first
            total[v][2] += any(fails.values())
            print(f"  {v}\tquality {sum(x[0] for x in sample) / SEEDS:.5f}\tbest {max(x[0] for x in sample):.5f}\t"
                  f"groups {sum(x[1] for x in sample) / SEEDS:.2f}\tfails " + " ".join(f"{k}:{n}" for k, n in fails.items())
                  + f"\tstable: {'same' if same else 'other'} law (p {p:.1g})\tone: {'same' if first else 'other'} law "
                  f"(p {p1:.1g})\t{time.time() - t0:.0f}s", flush=True)
    for v, (same, first, bad) in total.items():
        print(f"{v}: python-igraph's law on {same} networks, its law after one iteration on {first}; "
              f"a guarantee fails on {bad}")


if __name__ == "__main__":
    main()
