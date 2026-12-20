#!/usr/bin/env python3
"""Which NetworkX answers are not uniquely defined: the evidence behind the `differs_on` lists of
the order-dependent NetworkX entries (harness/manifest/approximation.yaml, structure_nx.yaml).

For each entry below and each fixture it applies to, NetworkX's own procedure (the networkx oracle
script's function for the entry, unchanged) is run on the fixture with its nodes renamed by a
permutation, and its answer is mapped back to the original names. If some renaming gives another
answer, the procedure's result on that graph is fixed by the order in which Python iterates the
nodes (set and dict order), which NetworkX does not document, and not by the graph: several
answers fit the documented procedure, so the value is not uniquely defined there and may not
stand as a reference. Such a fixture belongs in the entry's `differs_on`; the entry's property
check (named in its reason) judges a candidate's answer instead. A fixture where no renaming
changes the answer keeps NetworkX's value as a reference. The renamings are the reversal and 39
shuffles of random.Random(20261220), in that order; the first one that changes the answer is the
witness.

The comparison is on the whole encoded answer after mapping back (sets compared as sets where the
encoding sorts them, orders and orientations as given): ap_nx_ramsey's sets and clique list,
ap_tw_min_degree's width, bags and tree, st_hampath's path, st_chordal_order's clique sequence,
st_junction's nodes in order and tree, st_asteroidal's triple, st_mwm_pairs' oriented pairs,
nxo_prominent_greedy's value and group in the order the greedy search added its members.

    python3 scripts/order_dependence.py list     # entry, fixture, witness renaming (or none)
    python3 scripts/order_dependence.py check    # the differs_on lists equal the witnessed fixtures
"""

from __future__ import annotations

import dataclasses
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))
import common  # noqa: E402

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
    return tuple(frozenset(m[x] for x in c) for c in out)


def junction(out, m):
    keys = [(x[0], frozenset(m[y] for y in x[1:])) for x in out if x[0] != -1]
    edges = frozenset(frozenset((keys[i], keys[j])) for x in out if x[0] == -1 for _, i, j in [x])
    return tuple(keys), edges


def triple(out, m):
    return "none" if list(out) == [-1] else frozenset(m[x] for x in out)


def value_group(out, m):
    return tuple(out) if len(out) != 2 else (out[0], tuple(m[x] for x in out[1]))


def oriented_pairs(out, m):
    it = iter(out)
    res = []
    for _ in range(3):
        k = next(it)
        res.append(frozenset((m[next(it)], m[next(it)]) for _ in range(k)))
    return tuple(res)


ENTRIES = {
    "ap_nx_ramsey": ("approximation_networkx_oracle", ramsey),
    "ap_tw_min_degree": ("approximation_networkx_oracle", treewidth),
    "st_hampath": ("structure_nx_networkx_oracle", path),
    "st_chordal_order": ("structure_nx_networkx_oracle", cliques),
    "st_junction": ("structure_nx_networkx_oracle", junction),
    "st_asteroidal": ("structure_nx_networkx_oracle", triple),
    "st_mwm_pairs": ("structure_nx_networkx_oracle", oriented_pairs),
    "nxo_prominent_greedy": ("nx_order_networkx_oracle", value_group),
}


def renamings(n):
    rng = random.Random(SEED)
    for t in range(TRIES):
        perm = list(range(n))
        if t == 0:
            perm.reverse()
        else:
            rng.shuffle(perm)
        yield t, perm


def witnesses(entry: str, manifest: dict) -> dict[str, int | None]:
    """{fixture: index of the first renaming that changes the answer, or None}."""
    modname, canon = ENTRIES[entry]
    mod = __import__(modname)
    f = mod.MEASURES[entry] if hasattr(mod, "MEASURES") else (lambda fx, e: mod.compute(fx, e))
    spec = manifest[entry]
    out = {}
    for name in common.fixture_names():
        fx = common.load_fixture(name)
        if not common.applies(spec, fx):
            continue
        base = canon(f(fx, spec["params"]), list(range(fx.n)))
        out[name] = None
        for t, perm in renamings(fx.n):
            back = [0] * fx.n
            for i, p in enumerate(perm):
                back[p] = i
            g = dataclasses.replace(fx, src=[perm[x] for x in fx.src], tgt=[perm[x] for x in fx.tgt])
            if canon(f(g, spec["params"]), back) != base:
                out[name] = t
                break
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in ("list", "check"):
        print(__doc__)
        return 2
    manifest = common.load_manifest()
    bad = 0
    for entry in ENTRIES:
        w = witnesses(entry, manifest)
        if argv[0] == "list":
            for name, t in w.items():
                print(f"{entry}\t{name}\t{'-' if t is None else t}")
            continue
        listed = set((manifest[entry]["oracles"]["networkx"] or {}).get("differs_on", []))
        found = {name for name, t in w.items() if t is not None}
        for name in sorted(found - listed):
            print(f"{entry}: {name} has a renaming (#{w[name]}) that changes NetworkX's answer, "
                  "but is not in differs_on")
            bad += 1
        for name in sorted(listed - found):
            print(f"{entry}: {name} is in differs_on, but no renaming changes NetworkX's answer")
            bad += 1
    if argv[0] == "check":
        print("order_dependence: " + ("ok" if not bad else f"{bad} problem(s)"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
