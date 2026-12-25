#!/usr/bin/env python3
"""Which NetworkX answers are not uniquely defined: the evidence behind the `differs_on` lists of
the order-dependent NetworkX entries (ENTRIES below, in the manifest files of their areas).

For each entry below and each fixture it applies to, NetworkX's own procedure (the networkx oracle
script's function for the entry, unchanged) is run on the fixture with its nodes renamed by a
permutation, and its answer is mapped back to the original names. If some renaming gives another
answer, the procedure's result on that graph is fixed by the order in which Python iterates the
nodes (set and dict order), which NetworkX does not document, and not by the graph: several
answers fit the documented procedure, so the value is not uniquely defined there and may not
stand as a reference. Such a fixture belongs in the entry's `differs_on`; the entry's property
check (named in its reason) judges a candidate's answer instead. A fixture where no renaming
changes the answer is no evidence that the definition singles it out: where the definition gives
no answer, NetworkX's is no reference on any fixture (scripts/excuses.py), and such an entry also
declares its difference `everywhere`; its `differs_on` stays the list of the witnesses, and of the networks on which the definition has the
answer and NetworkX gives another. Where the method leaves no choice (`held_on`, harness/forced.py) a witness
would refute the rule or NetworkX, and `check` fails on it. The
renamings are the reversal and 39
shuffles of random.Random(20261220), in that order; the first one that changes the answer is the
witness.

The comparison is on the whole encoded answer after mapping back (sets compared as sets where the
encoding sorts them, orders and orientations as given): ap_nx_ramsey's sets and clique list,
ap_tw_min_degree's width, bags and tree, st_hampath's path, st_chordal_order's set of cliques,
st_junction's nodes in order and tree, st_asteroidal's triple, st_mwm_pairs' sets of pairs,
nxo_prominent_greedy's value and group in the order the greedy search added its members,
nxo_prominent_group's value and group as a set.

The entries added on 22 December 2026 are the remaining NetworkX procedures for which the manifest
states that no definition exists (the definition block of each reads "no closed form"): the
seeded procedures, whose result follows the draws of Python's generator applied to the nodes in
NetworkX's iteration order, and the heuristics and constructions whose ties or starting points
follow that order. Their answers are compared for what they are, not for how they are written,
so that a witness is a different answer and never the same one in another order: partitions as
partitions (nx_label_propagation, label_prop_semisync, nx_greedy_modularity,
nx_greedy_modularity_res, nx_naive_greedy_exact, nx_louvain_seeded; nx_seeded_labels and
nx_leiden_seeded one partition per column), each of st_coloring's five colourings as its colour
classes, st_kfactor_edges' factors as sets of unordered edges, the walks of st_tsp, the tours of
ap_nx_anneal and gt_tsp_christofides_tour (from node 0, its length to six decimals) read in
either direction, the rotations of st_embedding, pl_embedding and pl_embedding_smallest as each
node's ring from its smallest neighbour, ap_nx_random's sets, counts and cut sizes,
max_weight_clique_nodes' clique as a set,
nx_kernighan_lin's bisection as a partition, the matchings of nx_hk_mates and nx_eppstein as
sets of matched pairs.

A renaming must keep what the entry reads from a node's name, or it would change the question:
st_tsp and ap_nx_anneal start at node 0, so node 0 keeps its name; max_weight_clique_nodes gives
node v the weight (7 v) mod 5 - 1, so nodes are renamed among those of equal weight;
nx_kernighan_lin starts from the first half of the names against the rest, so nodes are renamed
within each half; nx_hk_mates and nx_eppstein read each node's side from the fixture, so nodes
are renamed within their side (CLASSES). An
entry whose single run is slow gets the reversal and two shuffles above 40 nodes instead of 40
renamings (tries): a renaming that changes the answer is a witness however few were tried, and a
fixture without one is left out of the list. A fixture the manifest declares undefined for NetworkX
has no value and is not run.

    python3 scripts/order_dependence.py list [ENTRY ...]    # entry, fixture, witness renaming (or none)
    python3 scripts/order_dependence.py check [ENTRY ...]   # the differs_on lists hold the witnessed fixtures
"""

from __future__ import annotations

import dataclasses
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))
import common  # noqa: E402
import unit  # noqa: E402
from runner import cells  # noqa: E402

SEED = 20261220
TRIES = 40


def _take(it, m, k):
    return [m[next(it)] for _ in range(k)]


def ramsey(out, m):
    it = iter(out)
    sets = [frozenset(_take(it, m, next(it))) for _ in range(3)]
    cliques = [tuple(sorted(_take(it, m, next(it)))) for _ in range(next(it))]
    sets += [frozenset(_take(it, m, next(it))) for _ in range(2)]
    return tuple(sets), tuple(cliques), next(it)


def treewidth(out, m):
    bags = [frozenset(m[x] for x in b) for b in out[1:] if not (len(b) == 3 and b[0] == -1)]
    edges = [frozenset((bags[i], bags[j])) for b in out[1:] if len(b) == 3 and b[0] == -1
             for _, i, j in [b]]
    return out[0][0], frozenset(bags), frozenset(edges)


def path(out, m):
    return tuple(m[x] for x in out)


def cliques(out, m):
    return frozenset(frozenset(m[x] for x in c) for c in out)


def junction(out, m):
    keys = [(x[0], frozenset(m[y] for y in x[1:])) for x in out if x[0] != -1]
    edges = frozenset(frozenset((keys[i], keys[j])) for x in out if x[0] == -1 for _, i, j in [x])
    return tuple(keys), edges


def triple(out, m):
    return "none" if list(out) == [-1] else frozenset(m[x] for x in out)


def value_group(out, m):
    return tuple(out) if len(out) != 2 else (out[0], tuple(m[x] for x in out[1]))


def value_pair(out, m):
    """The value and the group as a set."""
    value, group = value_group(out, m)
    return value, frozenset(group)


def _flat(out):
    res = []
    for x in out:
        if isinstance(x, (tuple, list)):
            res += _flat(x)
        else:
            res.append(x)
    return res


def partitions(out, m):
    """One partition of the original nodes per column of a line-per-node answer."""
    rows = [tuple(x) if isinstance(x, (tuple, list)) else (x,) for x in out]
    res = []
    for j in range(len(rows[0]) if rows else 0):
        blocks = {}
        for w, row in enumerate(rows):
            blocks.setdefault(row[j], set()).add(m[w])
        res.append(frozenset(frozenset(b) for b in blocks.values()))
    return tuple(res)


def colour_classes(out, m):
    """Blocks of one colour per node (st_coloring: five colourings), each as its colour classes:
    which number a class carries is not compared."""
    f, n = _flat(out), len(m)
    res = []
    for b in range(len(f) // n if n else 0):
        blocks = {}
        for w in range(n):
            blocks.setdefault(f[b * n + w], set()).add(m[w])
        res.append(frozenset(frozenset(x) for x in blocks.values()))
    return tuple(res)


def rotations(out, m):
    """A rotation system, each node's ring written from its smallest neighbour: where the oracle
    starts a ring is not compared."""
    f = _flat(out)
    if f == [-1]:
        return "none"
    it = iter(f)
    res = {}
    for w in range(len(m)):
        ring = _take(it, m, next(it))
        if ring:
            k = ring.index(min(ring))
            ring = ring[k:] + ring[:k]
        res[m[w]] = tuple(ring)
    return tuple(sorted(res.items()))


def _undirected(seq):
    return min(tuple(seq), tuple(reversed(seq)))


def sequences(out, m):
    """Counted node sequences, one after another (walks, tours), each read in either direction;
    [-1] is no answer."""
    f = _flat(out)
    if f == [-1]:
        return "none"
    it = iter(f)
    return tuple(_undirected(_take(it, m, k)) for k in it)


def factors(out, m):
    """Counted edge lists, each as a set of unordered pairs; -1 is no factor."""
    it = iter(_flat(out))
    res = []
    for k in it:
        res.append("none" if k == -1 else frozenset(frozenset((m[next(it)], m[next(it)])) for _ in range(k)))
    return tuple(res)


def mates(out, m):
    """Each node's mate (-1 unmatched), as the set of matched pairs; [-1] is no answer."""
    if list(out) == [-1]:
        return "none"
    return frozenset(frozenset((m[v], m[w])) for v, w in enumerate(out) if isinstance(w, int) and w >= 0)


def matched_pairs(out, m):
    """(key, value) pairs of a matching, as the set of matched pairs; [-1] is no answer."""
    if list(out) == [-1]:
        return "none"
    return frozenset(frozenset((m[a], m[b])) for a, b in out if a >= 0)


def members(out, m):
    return frozenset(m[x] for x in _flat(out))


def tour_from_zero(out, m):
    """A closed tour (length first), from node 0 and in either direction."""
    f = _flat(out)
    if f == [-1]:
        return "none"
    body = [m[x] for x in f[1:-1]]
    k = body.index(0)
    body = body[k:] + body[:k]
    return round(f[0], 6), min(tuple(body), tuple(body[:1] + body[:0:-1]))


def random_sets(out, m):
    f = _flat(out)
    if f == [-1]:
        return "none"
    it = iter(f)
    mis = frozenset(_take(it, m, next(it)))
    closed, diameter = next(it), next(it)
    cuts = []
    for _ in range(2):
        size = next(it)
        cuts.append((size, frozenset(_take(it, m, next(it)))))
    return mis, closed, diameter, tuple(cuts)


ENTRIES = {
    "ap_nx_ramsey": ("approximation_networkx_oracle", ramsey),
    "ap_tw_min_degree": ("approximation_networkx_oracle", treewidth),
    "st_hampath": ("structure_nx_networkx_oracle", path),
    "st_chordal_order": ("structure_nx_networkx_oracle", cliques),
    "st_junction": ("structure_nx_networkx_oracle", junction),
    "st_asteroidal": ("structure_nx_networkx_oracle", triple),
    "st_mwm_pairs": ("structure_nx_networkx_oracle", factors),
    "nxo_prominent_greedy": ("nx_order_networkx_oracle", value_group),
    "nxo_prominent_group": ("nx_order_networkx_oracle", value_pair),
    "nx_label_propagation": ("community_nx_networkx_oracle", partitions),
    "nx_greedy_modularity": ("community_nx_networkx_oracle", partitions),
    "nx_greedy_modularity_res": ("community_nx_networkx_oracle", partitions),
    "nx_naive_greedy_exact": ("community_nx_networkx_oracle", partitions),
    "nx_seeded_labels": ("community_nx_networkx_oracle", partitions),
    "nx_louvain_seeded": ("community_nx_networkx_oracle", partitions),
    "nx_leiden_seeded": ("community_nx_networkx_oracle", partitions),
    "label_prop_semisync": ("communities_networkx_oracle", partitions),
    "st_coloring": ("structure_nx_networkx_oracle", colour_classes),
    "st_kfactor_edges": ("structure_nx_networkx_oracle", factors),
    "st_tsp": ("structure_nx_networkx_oracle", sequences),
    "st_embedding": ("structure_nx_networkx_oracle", rotations),
    "pl_embedding": ("planarity_networkx_oracle", rotations),
    "pl_embedding_smallest": ("planarity_networkx_oracle", rotations),
    "ap_nx_random": ("approximation_networkx_oracle", random_sets),
    "ap_nx_anneal": ("approximation_networkx_oracle", sequences),
    "max_weight_clique_nodes": ("combinatorial_networkx_oracle", members),
    "gt_tsp_christofides_tour": ("graph_theory_networkx_oracle", tour_from_zero),
    "nx_kernighan_lin": ("community_nx_networkx_oracle", partitions),
    "nx_hk_mates": ("bipartite_nx_networkx_oracle", mates),
    "nx_eppstein": ("bipartite_nx_networkx_oracle", matched_pairs),
}

# What an entry reads from a node's name: nodes are renamed only among those of one class.
CLASSES = {
    "st_tsp": lambda fx: [min(v, 1) for v in range(fx.n)],
    "ap_nx_anneal": lambda fx: [min(v, 1) for v in range(fx.n)],
    "max_weight_clique_nodes": lambda fx: [(7 * v) % 5 for v in range(fx.n)],
    "nx_kernighan_lin": lambda fx: [int(v >= fx.n // 2) for v in range(fx.n)],
    "nx_hk_mates": lambda fx: _side(fx),
    "nx_eppstein": lambda fx: _side(fx),
}


def _side(fx):
    """The side of each node (the fixture's `type`, else even and odd names), as the bipartite
    oracle script reads it."""
    import bipartite_nx_networkx_oracle
    top = bipartite_nx_networkx_oracle.side(fx) or set()
    return [int(v not in top) for v in range(fx.n)]


# Entries whose single run is slow: the reversal and two shuffles above 40 nodes.
SLOW = {"nx_naive_greedy_exact", "st_kfactor_edges", "nxo_prominent_group"}

# Entries run through the oracle script's cell(), as its own loop runs them.
BY_CELL = set(CLASSES) | SLOW | {
    "nx_label_propagation", "nx_greedy_modularity", "nx_greedy_modularity_res", "nx_seeded_labels",
    "nx_louvain_seeded", "nx_leiden_seeded", "label_prop_semisync", "st_coloring", "st_embedding",
    "pl_embedding", "pl_embedding_smallest", "ap_nx_random", "gt_tsp_christofides_tour"}


def marked(out):
    """The answer with the marker -1 where the oracle script writes NA (no such object), the form
    the readers above take."""
    if isinstance(out, (tuple, list)):
        return [marked(x) for x in out]
    return -1 if cells.is_na(out) else out


def renamings(n, classes=None):
    rng = random.Random(SEED)
    for t in range(TRIES):
        perm = list(range(n))
        if classes is None:
            if t == 0:
                perm.reverse()
            else:
                rng.shuffle(perm)
        else:
            for c in sorted(set(classes)):
                at = [v for v in range(n) if classes[v] == c]
                to = at[::-1]
                if t:
                    rng.shuffle(to)
                for a, b in zip(at, to):
                    perm[a] = b
        yield t, perm


def witnesses(entry: str, manifest: dict) -> dict[str, int | None]:
    """{fixture: index of the first renaming that changes the answer, or None}."""
    modname, canon = ENTRIES[entry]
    mod = __import__(modname)
    spec = manifest[entry]
    if entry in BY_CELL:
        f = lambda fx, e: mod.cell(entry, spec, fx)  # noqa: E731
    else:
        f = mod.MEASURES[entry] if hasattr(mod, "MEASURES") else (lambda fx, e: mod.compute(fx, e))
    no_value = set((spec["oracles"]["networkx"] or {}).get("undefined_on", []))
    out = {}
    for name in common.fixture_names():
        fx = common.load_fixture(name)
        if not common.applies(spec, fx) or name in no_value:
            continue
        try:
            first = f(fx, spec["params"])
        except unit.Refused:                    # an input the procedure rejects has no answer
            continue
        if first is None:
            continue
        base = canon(marked(first), list(range(fx.n)))
        out[name] = None
        classes = CLASSES[entry](fx) if entry in CLASSES else None
        for t, perm in renamings(fx.n, classes):
            if entry in SLOW and fx.n > 40 and t >= 3:
                break
            back = [0] * fx.n
            for i, p in enumerate(perm):
                back[p] = i
            g = dataclasses.replace(fx, src=[perm[x] for x in fx.src], tgt=[perm[x] for x in fx.tgt])
            if canon(marked(f(g, spec["params"])), back) != base:
                out[name] = t
                break
    return out


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("list", "check") or any(e not in ENTRIES for e in argv[1:]):
        print(__doc__)
        return 2
    manifest = common.load_manifest()
    bad = 0
    for entry in argv[1:] or ENTRIES:
        w = witnesses(entry, manifest)
        if argv[0] == "list":
            for name, t in w.items():
                print(f"{entry}\t{name}\t{'-' if t is None else t}", flush=True)
            continue
        listed = set((manifest[entry]["oracles"]["networkx"] or {}).get("differs_on", []))
        found = {name for name, t in w.items() if t is not None}
        for name in sorted(found - listed):
            print(f"{entry}: {name} has a renaming (#{w[name]}) that changes NetworkX's answer, "
                  "but is not in differs_on")
            bad += 1
        given = set((manifest[entry]["oracles"].get("definition") or {}).get("only_on", []))
        for name in sorted(listed - found - given):
            print(f"{entry}: {name} is in differs_on, but no renaming changes NetworkX's answer")
            bad += 1
    if argv[0] == "check":
        print("order_dependence: " + ("ok" if not bad else f"{bad} problem(s)"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
