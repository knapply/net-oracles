#!/usr/bin/env python3
"""Entries whose reference is a trivial answer wherever there is one.

    python3 scripts/trivial_references.py check | list

An entry can hold a value on a few networks only, where the method leaves no choice, and those can be the networks on
which an answer without any work is right: every node in the group of its component, all nodes in one group, each in
its own, zero everywhere, one number for every node, one bag that holds them all. A program that gives that answer then passes every row, and a
match says nothing. (An entry whose value is one constant everywhere is harness/constant_references.tsv's, and is
left out here.) The scan reads the references an entry is judged by (tools/refpack.py: the rows of class
`value`) and names every entry that one such rule answers on all of them, a network of one or two nodes or without a value
left out: there is nothing to choose there (an entry that brings its own input, a generator or a reader, has no such network). harness/trivial_references.tsv lists them, each with an outcome and the reason:

    right       the rule is a theorem on every network the entry takes, or the measure itself: why
    fixtures    the measure varies, and none of the networks with a value shows it: what would
    unsettled   the method leaves its answer open on every other network, so nothing can be claimed: why

A match on an entry with one of the last two is not value-checked (runner/references.py classed_constant), nor is the
entry established (scripts/corroboration.py).

`check` fails on an entry the scan finds that is not listed, on a line the scan no longer finds, on another rule than the
listed one, and on a reason of fewer than 6 words. The rules:

    components     the partition into (weak) components, in an entry compared as a partition
    strong         the partition into strong components, the same
    one group      one label for all nodes of a partition
    singletons     each node its own label
    zero           0 everywhere
    own order      the nodes (or the edges of the file) in the order of their numbers, from 0 or from 1
    nodes, edges   a single number of the network: how many nodes it has, or how many lines its edge file has
    one number     a number, the same everywhere on one network, such as its number of nodes, but not 0 throughout
    one bag        a list of groups with all nodes in one of them, such as a tree decomposition of one bag
    no value       NaN or NA alone, on every network
    one node       a reference on networks of one or two nodes only, where there is nothing to choose
"""
from __future__ import annotations

import collections
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "harness"), str(ROOT / "tools"), str(ROOT / "scripts")]

from runner import objects, references as refs  # noqa: E402

HARNESS = ROOT / "harness"
LIST = HARNESS / "trivial_references.tsv"
OUTCOMES = ("right", "fixtures", "unsettled")
MIN_WORDS = 6
NUMBER = {"zero", "one number"}
RULES = ("components", "strong", "one group", "singletons", "own order", "nodes", "edges", "zero", "one number", "one bag", "no value", "one node")


def canon(values) -> tuple:
    seen: dict = {}
    return tuple(seen.setdefault(x, len(seen)) for x in values)


def parts(n: int, edges, directed: bool) -> tuple[tuple, tuple]:
    """The weak and the strong components, each as labels by first member."""
    out, back = [[] for _ in range(n)], [[] for _ in range(n)]
    for a, b in edges:
        out[a].append(b)
        back[b].append(a)
        if not directed:
            out[b].append(a)
            back[a].append(b)

    def reach(near, v):
        seen, todo = {v}, [v]
        while todo:
            x = todo.pop()
            for near_ in near:
                for y in near_[x]:
                    if y not in seen:
                        seen.add(y)
                        todo.append(y)
        return seen
    weak, strong = [None] * n, [None] * n
    for v in range(n):
        if weak[v] is None:
            for x in reach((out, back), v):
                weak[x] = v
        if strong[v] is None:
            for x in reach((out,), v) & reach((back,), v):
                strong[x] = v
    return canon(weak), canon(strong)


SMALL = 3                       # below this many nodes a network leaves nothing to choose
OWN_INPUT = "do not use the fixture graph"


def own_input(spec: dict) -> bool:
    """Whether the entry brings its cases with it (a generator's parameters, a file's text) and one network carries them:
    how small that network is says nothing of them."""
    return any(OWN_INPUT in " ".join(str((o or {}).get("undefined_reason", "")).split()) for o in (spec.get("oracles") or {}).values())


def one_bag(lines, n: int) -> bool:
    """Whether one line of the answer names every node, alone or after one number, and no other line says more than the
    size of a network: a tree decomposition of one bag, a junction tree of one clique."""
    groups = [g for g in lines if len(g) > 1]
    return (len(groups) == 1 and any(sorted(g) == list(range(n)) for g in (groups[0], groups[0][1:]))
            and all(len(g) == 1 and g[0] in (0, 1, n - 1, n) for g in lines if g is not groups[0]))


def counted(flat: list, n: int, m: int) -> set:
    """The rules that give these numbers by counting alone."""
    if len(flat) == 1:
        return {name for name, k in (("nodes", n), ("edges", m)) if flat[0] == k}
    return {"own order"} if len(flat) in (n, m) and any(list(flat) == list(range(k, k + len(flat))) for k in (0, 1)) else set()


def fits(values, partition: bool, n: int, comps, small: int = SMALL, m: int = 0) -> set | None:
    """The rules that give this reference, or None where it says nothing (no number, or a network of fewer than `small`
    nodes)."""
    try:
        lines = [objects.group(x) for x in objects.lines_of(values)] if len(values) > 1 and values[0] == -math.inf else None
    except objects.ObjectError:         # a plain vector whose first number is -inf
        lines = None
    if lines is not None:
        if n < small or all(x != x for g in lines for x in g):
            return None
        return {"one bag"} if small == SMALL and one_bag(lines, n) else set()
    flat = [x for v in values for x in (v if isinstance(v, tuple) else (v,))]
    if any(isinstance(x, str) for x in flat):
        return set()                     # names, not numbers
    numbers = [x for x in flat if x == x and not math.isinf(x)]
    if not numbers or n < small:
        return None
    if partition:
        if len(flat) != n:
            return set()
        got = canon(flat)
        weak, strong = comps
        return {name for name, want in (("components", weak), ("strong", strong), ("one group", (0,) * n),
                                        ("singletons", tuple(range(n)))) if got == want}
    if len(numbers) < len(flat) and any(math.isinf(x) for x in flat):
        return set()                     # which pairs are out of reach is information
    if len({x != x for x in flat}) > 1:
        return set()                     # so is which nodes have no value
    count = counted(flat, n, m) if small == SMALL else set()
    if len(set(numbers)) > 1 or len(numbers) == 1 and numbers[0] != 0:
        return count                     # a single number of a network is no answer for each node
    return count | ({"zero"} if numbers[0] == 0 else {"one number"})


def scan(rows, manifest: dict, read, graph) -> dict:
    """{entry: (rule, networks with a reference, all rows)}: the entries one rule answers on every network. `read(row)`
    gives a reference's values, `graph(fixture)` (n, edges, directed)."""
    left, void, single = {}, collections.defaultdict(set), set()
    seen, comps = collections.defaultdict(set), {}
    for r in rows:
        e = r["entry"]
        if left.get(e) == set():
            continue
        spec, g = manifest[e], r["fixture"]
        values = read(r)
        if values is None:
            continue
        n, edges, directed = graph(g)
        partition = spec.get("compare") == "partition"
        if partition and g not in comps:
            comps[g] = parts(n, edges, directed)
        small = 1 if own_input(spec) else SMALL
        now = fits(values, partition, n, comps.get(g), small, len(edges))
        if now is None:
            if len(values):
                void[e].add(g)
                if n < small and any(x == x for v in values for x in (v if isinstance(v, tuple) else (v,))):
                    single.add(e)
            continue
        seen[e].add(g)
        have = left.get(e)
        both = now if have is None else have & now
        if have and not both and have & NUMBER and now & NUMBER:
            both = {"one number"}        # 0 here and another number there
        left[e] = both
    order = {r: i for i, r in enumerate(RULES)}
    out = {e: (min(s, key=order.get), len(seen[e])) for e, s in left.items() if s}
    out.update({e: ("one node" if e in single else "no value", len(gs)) for e, gs in void.items() if e not in left})
    return dict(sorted(out.items()))


def found() -> dict:
    import agreement as agr
    import refpack
    from common import load_fixture
    from corroboration import Tree
    tree = Tree(HARNESS)
    manifest = {k: s for _f, k, s in refpack.manifest(tree)}
    rows = sorted((r for r in refpack.rows(tree) if r["class"] == "value" and r["compare"] not in agr.BOUNDS),
                  key=lambda r: r["fixture"])
    cache: dict = {}
    at = [None]
    graphs: dict = {}

    def read(r):
        if at[0] != r["fixture"]:
            cache.clear()
            at[0] = r["fixture"]
        return agr.side_values(str(HARNESS), r, manifest[r["entry"]], cache)

    def graph(g):
        if g not in graphs:
            fx = load_fixture(g)
            graphs[g] = fx.n, list(zip(fx.src, fx.tgt)), fx.directed
        return graphs[g]
    return scan(rows, manifest, read, graph)


def listed(path: Path = LIST) -> dict:
    """{entry: (rule, outcome, why)}."""
    lines = [ln.split("\t") for ln in path.read_text().splitlines() if ln and not ln.startswith("#")][1:]
    return {x[0]: tuple(x[1:4]) for x in lines}


def problems(have: dict, lines: dict) -> list[str]:
    out = [f"{e}: every one of its {n} references is a trivial answer ({rule}), and {LIST.name} does not say why"
           for e, (rule, n) in have.items() if e not in lines]
    for e, (rule, outcome, why) in lines.items():
        if e not in have:
            out.append(f"{LIST.name}: {e} has a reference that is no trivial answer: remove the line")
        elif rule != have[e][0]:
            out.append(f"{LIST.name}: {e} is listed as {rule!r}, the scan finds {have[e][0]!r}")
        if outcome not in OUTCOMES:
            out.append(f"{LIST.name}: {e}: the outcome must be one of {', '.join(OUTCOMES)}")
        if len(why.split()) < MIN_WORDS:
            out.append(f"{LIST.name}: {e}: a reason of at least {MIN_WORDS} words")
    return out


def main(argv) -> int:
    have = {e: v for e, v in found().items() if e not in refs.constant_references(str(HARNESS), [e])}
    if argv[:1] == ["list"]:
        for e, (rule, n) in have.items():
            print(f"{e}\t{rule}\t{n}")
        return 0
    if argv[:1] != ["check"]:
        print(__doc__)
        return 2
    bad = problems(have, listed())
    for p in bad:
        print(f"::error title=trivial references::{p}")
    print(f"{len(have)} entries with a trivial answer on every network, {len(bad)} problems")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
