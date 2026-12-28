#!/usr/bin/env python3
"""Which measures no network tells apart.

A tool that returns the value of one measure under the name of another is caught only on a network
where the two differ. This script compares the references of every two entries of the manifest, by
their numbers, on every network where both have one, and lists the pairs that are never told apart.
Each such pair must stand in harness/inseparable.toml, with its reason:

    equal    the two are the same answer on every network, by a theorem or because they are one quantity
             under two names
    forced   the two are different questions, and one of them has a reference only on networks where the
             answers must be the same, so that no network can part the references. `because` says how that is
             known and what is checked here: `components` (each of `entries` has a reference only where it is
             the partition into components, and the values say so), `no_answer` (the references of each of
             `entries` hold no answer, harness/unanswered_references.tsv, nor do the others' on the networks
             both cover), `theorem` (the reason is a proof, and nothing is checked but the values)
    open     they differ on some network that is not in harness/fixtures. harness/inseparable_witnesses.tsv
             holds one for each pair (scripts/separation_witness.py), for the networks added next

The number of open pairs is pinned in the same file and may only fall.

A copy is refused, whatever its reason. An entry that equals another and whose tools are all declared to
differ from it on every network where they answer holds nothing: its value is the other entry's, and what
its tool does is compared with neither. It must hold the tool's own reading, or go, with the tool's
difference declared at the entry that remains. (Two entries that are one answer and both have a tool that
agrees are one piece of evidence: scripts/corroboration.py counts them once.)

Two entries are not told apart when, on every network both cover, the reference of one passes the
comparison of the other (its `compare` mode and its tolerance, runner/verify.py), in one direction or
in the other: a one-way pass is enough for a wrong answer to be accepted. An entry compared as a bound
(ge, le) is read as a value here: a bound accepts any value on its side, which is no equality. The
reference of an entry on a network is each of its sides that stands for the value there: a side that
the manifest declares undefined or different on that network does not.

Left out, and counted in the last line: the entries whose reference never varies
(harness/constant_references.tsv, a list with its own check), and the pairs that share no network of
three nodes and an edge (on a node alone or a single edge nearly every measure is 0 or 1).

    python3 scripts/separation.py list [ENTRY ...]   # the pairs, with the number of networks they share
    python3 scripts/separation.py check              # every pair is listed with a reason, no line is stale
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tomllib
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from runner import references as refs, scaled  # noqa: E402

HARNESS = ROOT / "harness"
LIST = HARNESS / "inseparable.toml"
KINDS = ("equal", "forced", "open")
BECAUSE = ("components", "no_answer", "theorem")
MIN_NODES = 3


def networks_of(harness: Path) -> dict[str, tuple[int, set, bool]]:
    """{network: (nodes, tags, whether it can tell measures apart)}, small ones first."""
    out = {}
    for d in (harness / "fixtures").iterdir():
        if (d / "meta.json").exists():
            meta = json.loads((d / "meta.json").read_text())
            tags = set(meta["tags"]) | {"directed" if meta["directed"] else "undirected"}
            out[d.name] = (meta["n"], tags, meta["n"] >= MIN_NODES and "edgeless" not in tags)
    return dict(sorted(out.items(), key=lambda x: (x[1][0], x[0])))


def declared(block: dict, word: str, network: str, tags: set) -> bool:
    return network in (block.get(f"{word}_on") or ()) or bool(tags & set(block.get(f"{word}_when") or ()))


class References:
    """The references of every entry, read when they are asked for."""

    def __init__(self, harness: Path = HARNESS):
        self.harness = harness
        self.manifest = {k: s for _, k, s in refs.load_manifest(str(harness))}
        self.networks = networks_of(harness)
        constant = set(refs.classed_constant(str(harness)))
        self.constant = constant & set(self.manifest)
        self.files: dict = defaultdict(dict)       # entry -> network -> [(golden file, its lines that are the entry's, or None)]
        self.rule, self.read, self.flat = {}, {}, {}
        for key, spec in self.manifest.items():
            if key not in constant:
                self.rule[key] = (spec.get("compare") or "values", float(spec["tolerance"]["rel"]),
                                  float(spec["tolerance"]["abs"]))
                self._files(key, spec)

    def _files(self, key: str, spec: dict) -> None:
        sides = []
        for oracle, block in (spec.get("oracles") or {}).items():
            tool, entry = refs.golden_source(oracle, key)
            sides.append((oracle != "definition", tool, entry, block if isinstance(block, dict) else {}))
        sides.sort(key=lambda s: s[0])
        for g, (_, tags, _) in self.networks.items():
            stand = []
            for _, tool, entry, block in sides:
                if (block.get("only_on") and g not in block["only_on"] or declared(block, "undefined", g, tags)
                        or declared(block, "differs", g, tags)):
                    continue
                path = refs.golden_path(str(self.harness), tool, g, entry)
                if os.path.exists(path):
                    stand.append((path, block.get("lines")))
            if stand:
                self.files[key][g] = stand

    def informative(self, entry: str) -> set:
        return {g for g in self.files.get(entry, ()) if self.networks[g][2]}

    def vectors(self, entry: str, network: str, mode: str) -> list:
        key = (entry, network, mode)
        if key not in self.flat:
            out = []
            for path, lines in self.files[entry][network]:
                if path not in self.read:
                    self.read[path] = refs.parse_golden(path)
                try:
                    values = refs.reference_block(self.read[path], self.manifest[entry])
                    out.append(refs.mode_values(values if lines is None else refs.lines_of(values, lines), mode))
                except TypeError:       # rows and single numbers in one answer have no order: it does not take this form
                    pass
            self.flat[key] = out
        return self.flat[key]

    def weights(self, network: str) -> list:
        """The weights of a network, for a reference that holds only zeros (runner/scaled.py)."""
        with open(self.harness / "fixtures" / network / "edges.csv", newline="") as f:
            return [float(x["weight"]) for x in csv.DictReader(f) if "weight" in x]

    def passes(self, answer: str, target: str, network: str) -> bool:
        """Whether a reference of `answer` is accepted as the value of `target` on the network."""
        mode, rel, abs_ = self.rule[target]
        form = "values" if mode in ("ge", "le") else mode
        spec = self.manifest[target]
        return any(same(a, r, rel, abs_ * scaled.size(spec, r, lambda: self.weights(network))) for a in self.vectors(answer, network, form)
                   for r in self.vectors(target, network, form))


def same(a: list, r: list, rel: float, abs_: float) -> bool:
    if len(a) != len(r):
        return False
    for x, y in zip(a, r):
        if x == y or (x != x and y != y):
            continue
        slack = abs_ + rel * max(abs(x), abs(y))
        if not abs(x - y) <= slack or slack == float("inf"):
            return False
    return True


def pairs(r: References, entries: set | None = None) -> dict[tuple, list]:
    """{(a, b): the networks both cover} of the pairs no network tells apart, a < b."""
    covered = {k: r.informative(k) for k in sorted(r.files)}
    alive = {}                                     # pair -> [b passes as a so far, a passes as b so far]
    for a, b in combinations(covered, 2):
        if covered[a] & covered[b] and not (entries and not entries & {a, b}):
            alive[a, b] = [True, True]
    for g in r.networks:                           # small networks first: they part nearly every pair
        for (a, b), way in list(alive.items()):
            if g in r.files[a] and g in r.files[b]:
                way[0] = way[0] and r.passes(b, a, g)
                way[1] = way[1] and r.passes(a, b, g)
                if not any(way):
                    del alive[a, b]
        r.flat.clear()
        r.read.clear()
    return {p: sorted(covered[p[0]] & covered[p[1]]) for p in alive}


def why_not(r: References, a: str, b: str) -> str:
    """Why a listed pair is not among the pairs found."""
    for k in (a, b):
        if k not in r.manifest:
            return f"the manifest has no entry {k}"
        if k in r.constant:
            return f"the reference of {k} never varies, or is a trivial answer everywhere (harness/constant_references.tsv, trivial_references.tsv), so it is not compared"
    common = sorted(r.informative(a) & r.informative(b))
    if not common:
        return "they share no network of three nodes and an edge"
    return "told apart on " + ", ".join(g for g in common if not (r.passes(a, b, g) and r.passes(b, a, g)))


def listing(data: dict) -> tuple[dict[tuple, str], list[str]]:
    """{(a, b): equal, forced or open} of the file, and what is wrong with the file itself."""
    out, problems = {}, []
    for kind in KINDS:
        for block in data.get(kind, []):
            names, others = block.get("entries") or [], block.get("with") or []
            if not str(block.get("reason") or "").strip():
                problems.append(f"{kind} {', '.join(names)}: no reason")
            if (block.get("because") not in BECAUSE) if kind == "forced" else "because" in block:
                problems.append(f"{kind} {', '.join(names)}: `because` is for forced pairs, one of {', '.join(BECAUSE)}")
            for a, b in product(names, others) if others else combinations(names, 2):
                pair = (min(a, b), max(a, b))
                if a == b or pair in out:
                    problems.append(f"{pair[0]} and {pair[1]}: listed more than once")
                out[pair] = kind
    return out, problems


def copies(r: References, listed: dict) -> list[str]:
    """The entries of a pair `equal` that no tool of theirs stands beside anywhere, while the other entry has one. An entry
    that is a bound on its tool's answer (compare: le, ge) reads the tool all the same."""
    def tools(entry):
        sides = {o: s for o, s in (r.manifest[entry].get("oracles") or {}).items() if o != "definition"}
        blocks = (r.manifest[entry].get("oracles") or {}).values()
        bound = {"le", "ge"} & {r.manifest[entry].get("compare"), *(s.get("compare") for s in blocks if isinstance(s, dict))}
        return bool(sides) and not bound, any(
            f"{os.sep}definition{os.sep}" not in p for paths in r.files.get(entry, {}).values() for p, _ in paths)
    out = set()
    for (a, b), kind in listed.items():
        if kind == "equal" and a in r.manifest and b in r.manifest:
            for one, other in ((a, b), (b, a)):
                has, stands = tools(one)
                if has and not stands and tools(other)[1]:
                    out.add(f"{one} is a copy of {other}: every tool it has is declared to differ from it on every network, so "
                            f"its value is the other entry's and it reads no tool. Let its definition be the tool's reading, or "
                            f"drop it and declare the difference at {other}")
    return sorted(out)


def unforced(r: References, data: dict) -> list[str]:
    """The forced pairs whose `because` the references do not bear out."""
    out = []
    unanswered = {x.split("\t")[0] for x in (r.harness / "unanswered_references.tsv").read_text().splitlines()
                  if x and not x.startswith("#")} if (r.harness / "unanswered_references.tsv").exists() else set()
    for block in data.get("forced", []):
        names, others = block.get("entries") or [], block.get("with") or []
        if not set(names) | set(others) <= set(r.files):
            continue            # the pair is not found, which says it
        for a in names:
            if block.get("because") == "components":
                off = [g for g in r.files[a] if g in r.files["components_weak"] and not r.passes("components_weak", a, g)]
                if off or "components_weak" not in r.files:
                    out.append(f"{a}: forced because its reference is the partition into components, and it is not on {', '.join(off)}")
            if block.get("because") == "no_answer":
                if a not in unanswered:
                    out.append(f"{a}: forced because it has no answer, and it is not in unanswered_references.tsv")
                for b in others or [x for x in names if x != a]:
                    held = [g for g in r.files[a] if g in r.files[b] and any(
                        x == x and x not in (float("inf"), float("-inf")) for k in (a, b) for v in r.vectors(k, g, "values") for x in v)]
                    if held:
                        out.append(f"{a} and {b}: forced because neither has an answer, and one has on {', '.join(held)}")
    return out


def check(r: References, data: dict, witnesses: list | None = None) -> list[str]:
    listed, problems = listing(data)
    problems += copies(r, listed) + unforced(r, data)
    if witnesses is not None:
        import separation_witness
        problems += separation_witness.problems(witnesses, {p for p, kind in listed.items() if kind == "open"}, r.rule)
    found = pairs(r)
    for (a, b), common in found.items():
        if (a, b) not in listed:
            problems.append(f"{a} and {b}: no network tells them apart ({', '.join(common)}). Add a network where they "
                            f"differ, or, if they are one answer everywhere, say why in {LIST.name}")
    problems += [f"{a} and {b}: listed, but {why_not(r, a, b)}: drop the line" for a, b in listed if (a, b) not in found]
    n, pin = sum(kind == "open" for kind in listed.values()), data.get("open_pairs")
    if n != pin:
        problems.append(f"{n} open pairs listed, open_pairs says {pin}: " + (
            "lower it" if isinstance(pin, int) and n < pin else "it may only fall: a new pair needs a network of harness/fixtures that parts it, or an audited raise"))
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=("list", "check"))
    ap.add_argument("entries", nargs="*")
    a = ap.parse_args(argv)
    r = References()
    if a.cmd == "check":
        data = tomllib.loads(LIST.read_text())
        import separation_witness
        problems = check(r, data, separation_witness.rows())
        for x in problems:
            print(x)
        n = Counter(listing(data)[0].values())
        print(f"{len(r.files)} entries compared, {n['equal']} pairs equal by their definitions, {n['forced']} forced, {n['open']} open, "
              f"{len(problems)} problem(s)")
        return 1 if problems else 0
    for (x, y), common in pairs(r, set(a.entries)).items():
        print(x, y, len(common), ",".join(common), sep="\t")
    thin = sorted(k for k in r.files if not r.informative(k))
    print(f"# {len(r.files)} entries compared; no value on a network of three nodes: {', '.join(thin)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
