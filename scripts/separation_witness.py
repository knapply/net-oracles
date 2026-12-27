#!/usr/bin/env python3
"""The networks that part the open pairs of harness/inseparable.toml.

An open pair is two entries that no network of harness/fixtures tells apart although some network does. That
some network does is shown, not said: harness/inseparable_witnesses.tsv holds one small network for each open
pair, with a number at which the two references differ, read both ways (as the one entry is compared, and as the
other). `scripts/separation.py check` holds the list to the open pairs and the two numbers to the tolerances;
`remake` here writes the networks as fixtures, runs the scripts of harness/oracles on them again and compares the
numbers. A pair that no search parts is a finding: the two may be one measure, or one is declared wrongly.

    python3 scripts/separation_witness.py remake                    # every witness worked out again
    python3 scripts/separation_witness.py search SEED [--graphs N] [--nodes N]  # for the open pairs without a network
    python3 scripts/separation_witness.py try NETWORK ...           # these networks, written as in the list

The definition answers wherever its rule does, also where the manifest names the networks of the corpus on which it
holds (`only_on`). Entries without a definition are answered by the scripts of TOOLS; a row whose entry needs a script
that this machine cannot run is counted, and is no error.
"""
from __future__ import annotations

import argparse
import csv
import functools
import json
import os
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT), str(ROOT / "harness"), str(ROOT / "fuzz")]
import separation  # noqa: E402

LIST = ROOT / "harness" / "inseparable_witnesses.tsv"
HEAD = """# One network for each open pair of harness/inseparable.toml that tells the two entries apart, none of which is in
# harness/fixtures (scripts/separation_witness.py, which finds them and works them out again).
#   network      nodes, `directed` or `undirected`, the edges in order (from-to, or from-to:weight; `weighted` alone
#                for a weighted network without edges), and where the network has two modes, the mode of each node
#   read_as_*    where the two references part when they are compared as that entry is: the position in the
#                compared numbers, the number of `entry` and the number of `with` (position `length`: how many
#                numbers each has)
"""
FIELDS = ("entry", "with", "network", "read_as_entry", "read_as_with")
TOOLS = ("*_definition_oracle.py", "*_networkx_oracle.py", "r_communities.R")
# A script of harness/oracles with the lists `only_on` of the definition blocks taken off
WRAP = """import sys, runpy; sys.path[:0] = [{h!r}, {o!r}]; import common; read = common._read_manifest_file
def free(path):
    d = read(path)
    for spec in d.values():
        for o, b in (spec.get("oracles") or {{}}).items():
            if o.split("/")[0] == "definition" and b: b.pop("only_on", None)
    return d
common._read_manifest_file = free; sys.argv = [{s!r}]; runpy.run_path({s!r}, run_name="__main__")"""


def network_text(g) -> str:
    edges = " ".join(f"{a}-{b}" + ("" if g.weights is None else f":{float(g.weights[i])!r}") for i, (a, b) in enumerate(g.edges))
    if g.weights is not None and not g.edges:
        edges = "weighted"
    return f"{g.n} {'directed' if g.directed else 'undirected'} {edges}" + (
        "" if g.types is None else " modes " + "".join(map(str, g.types)))


def network(text: str):
    from generators import FuzzGraph
    body, _, modes = text.partition(" modes ")
    n, kind, *edges = body.split()
    if kind not in ("directed", "undirected"):
        raise ValueError(f"{kind!r} is neither directed nor undirected")
    pairs, weights = [], []
    bare = edges == ["weighted"]            # weights asked for, and no edge to carry one
    for e in [] if bare else edges:
        ends, _, w = e.partition(":")
        a, b = map(int, ends.split("-"))
        if not (0 <= a < int(n) and 0 <= b < int(n)):
            raise ValueError(f"edge {e} of {n} nodes")
        pairs.append((a, b))
        weights += [float(w)] if w else []
    if weights and len(weights) != len(pairs):
        raise ValueError("some edges have a weight and some have none")
    return FuzzGraph(int(n), pairs, kind == "directed", [] if bare else weights or None, [int(x) for x in modes] or None)


def rows(path: Path | None = None) -> list[dict]:
    with open(path or LIST, newline="") as fh:
        return list(csv.DictReader((x for x in fh if not x.startswith("#")), delimiter="\t"))


def write(found: list[dict]) -> None:
    with open(LIST, "w", newline="") as fh:
        fh.write(HEAD)
        w = csv.DictWriter(fh, FIELDS, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(found, key=lambda r: (r["entry"], r["with"])))


def place(one: list, other: list, rel: float, abs_: float) -> str | None:
    """Where two lists of numbers part beyond the tolerance, the widest gap first, or None."""
    if len(one) != len(other):
        return f"length {len(one)} {len(other)}"
    gaps = [(abs(x - y) if x == x and y == y else float("inf"), -i) for i, (x, y) in enumerate(zip(one, other))
            if not separation.same([x], [y], rel, abs_)]
    if not gaps:
        return None
    i = -max(gaps)[1]
    return f"{i} {one[i]!r} {other[i]!r}"


def parts(text: str, rel: float, abs_: float) -> bool:
    """Whether the numbers of a `read_as` column lie beyond the tolerance."""
    at, x, y = text.split()
    if at == "length":
        return int(x) != int(y)
    int(at)
    return not separation.same([float(x)], [float(y)], rel, abs_)


def problems(found: list[dict], open_pairs: set, rule: dict) -> list[str]:
    """What is wrong with the list, for scripts/separation.py check: `rule` is {entry: (mode, rel, abs)}."""
    out, seen = [], set()
    for r in found:
        a, b = pair = r["entry"], r["with"]
        name = f"{LIST.name}: {a} and {b}"
        if pair in seen:
            out.append(f"{name}: listed twice")
        seen.add(pair)
        if pair not in open_pairs:
            out.append(f"{name}: no open pair of inseparable.toml, drop the line")
            continue
        try:
            network(r["network"])
            for entry, field in ((a, "read_as_entry"), (b, "read_as_with")):
                if entry in rule and not parts(r[field], *rule[entry][1:]):
                    out.append(f"{name}: {r[field]} does not part them within the tolerance of {entry}")
        except (ValueError, TypeError) as exc:
            out.append(f"{name}: not readable ({exc})")
    out += [f"{a} and {b}: open, without a network in {LIST.name} that parts them: find one, or say why there is none"
            for a, b in sorted(open_pairs - seen)]
    return out


def answers(networks: dict, entries: set, folder: Path) -> separation.References:
    """The references of the entries on the networks {name: graph}, computed here."""
    import run
    (folder / "golden").mkdir()
    (folder / "manifest").symlink_to(ROOT / "harness" / "manifest")
    for name, g in networks.items():
        run.write_fixture(folder / "fixtures", name, g, "a witness")
    oracles = ROOT / "harness" / "oracles"
    env = os.environ | {"NETORACLES_FIXTURES_DIR": str(folder / "fixtures"), "NETORACLES_GOLDEN_DIR": str(folder / "golden"),
                        "NETORACLES_MANIFEST_ONLY": ",".join(sorted(entries)), "PYTHONDONTWRITEBYTECODE": "1"}
    for script in sorted(p for pat in TOOLS for p in oracles.glob(pat)):
        cmd = ["Rscript", str(script)] if script.suffix == ".R" else [
            sys.executable, "-c", WRAP.format(h=str(ROOT / "harness"), o=str(oracles), s=str(script))]
        try:
            subprocess.run(cmd, cwd=oracles.parent if script.suffix == ".R" else oracles, env=env, capture_output=True, timeout=1800)
        except (OSError, subprocess.TimeoutExpired) as exc:
            print(f"  {script.name}: {type(exc).__name__}", file=sys.stderr)
    r = separation.References(folder)
    r.files, r.constant = defaultdict(dict), set()
    for k in entries:
        spec = r.manifest[k]
        blocks = spec.get("oracles") or {}
        own = {o: {x: y for x, y in (b or {}).items() if x != "only_on"} for o, b in blocks.items() if o.split("/")[0] == "definition"}
        r._files(k, spec | {"oracles": own or blocks})
        r.rule.setdefault(k, (spec.get("compare") or "values", float(spec["tolerance"]["rel"]), float(spec["tolerance"]["abs"])))
    return r


def clear(text: str) -> bool:
    """Whether the two numbers of a `read_as` column differ by more than rounding could."""
    at, x, y = text.split()
    return at == "length" or not separation.same([float(x)], [float(y)], 1e-3, 1e-3)


def told(r: separation.References, a: str, b: str, g: str) -> dict | None:
    """The row of a pair that the network g parts, or None."""
    if g not in r.files[a] or g not in r.files[b] or r.passes(a, b, g) or r.passes(b, a, g):
        return None
    out = {"entry": a, "with": b}
    for entry, field in ((a, "read_as_entry"), (b, "read_as_with")):
        mode, rel, abs_ = r.rule[entry]
        form = "values" if mode in ("ge", "le") else mode
        x, y = r.vectors(a, g, form), r.vectors(b, g, form)
        own = x if entry == a else y
        size = separation.scaled.size(r.manifest[entry], own[0], functools.partial(r.weights, g)) if own else 1.0
        out[field] = place(x[0], y[0], rel, abs_ * size) if x and y else None
        if out[field] is None:
            return None
    return out


def open_pairs() -> set:
    import tomllib
    listed, _ = separation.listing(tomllib.loads(separation.LIST.read_text()))
    return {p for p, kind in listed.items() if kind == "open"}


def small(seed: int, count: int, nodes: int = 8) -> dict:
    """`count` random networks of 3 to `nodes` nodes (12 at most) with an edge."""
    import generators
    families = [f for f in generators.FAMILIES if f not in generators.SMALL_ONLY]
    out, s = {}, seed * 100_000
    while len(out) < count:
        s += 1
        g = generators.draw(s, "small", families[s % len(families)])
        if 3 <= g.n <= nodes and g.edges:
            out[f"w{len(out):04d}"] = g
    return out


def search(nets: dict) -> int:
    have = {(r["entry"], r["with"]): r for r in rows()} if LIST.exists() else {}
    want = open_pairs() - set(have)
    order = sorted(nets, key=lambda g: (nets[g].n, len(nets[g].edges), g))
    with tempfile.TemporaryDirectory() as d:
        r = answers(nets, {k for p in want for k in p}, Path(d))
        for a, b in sorted(want):
            told_by = [(row, g) for g in order if (row := told(r, a, b, g))]
            best = next((x for x in told_by if clear(x[0]["read_as_entry"]) and clear(x[0]["read_as_with"])), (told_by or [None])[0])
            if best:
                have[a, b] = best[0] | {"network": network_text(nets[best[1]])}
            else:
                n = sum(g in r.files[a] and g in r.files[b] for g in order)
                print(f"{a} and {b}: not told apart on the {n} networks both answer")
    write(list(have.values()))
    print(f"{len(have)} witnesses")
    return 0


def remake() -> int:
    found, bad, unread = rows(), 0, 0
    nets = {f"w{i:04d}": network(r["network"]) for i, r in enumerate(found)}
    with tempfile.TemporaryDirectory() as d:
        r = answers(nets, {k for x in found for k in (x["entry"], x["with"])}, Path(d))
        for g, x in zip(nets, found):
            if g not in r.files[x["entry"]] or g not in r.files[x["with"]]:
                unread += 1
                print(f"{x['entry']} and {x['with']}: no answer here for one of the two")
            elif told(r, x["entry"], x["with"], g) is None:
                bad += 1
                print(f"PROBLEM {x['entry']} and {x['with']}: not told apart on {x['network']}")
    print(f"{len(found)} witnesses, {unread} not worked out here, {bad} problem(s)")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=("remake", "search", "try"))
    ap.add_argument("what", nargs="*")
    ap.add_argument("--graphs", type=int, default=300)
    ap.add_argument("--nodes", type=int, default=8)
    a = ap.parse_args(argv)
    if a.cmd == "remake":
        return remake()
    return search(small(int(a.what[0]) if a.what else 1, a.graphs, a.nodes) if a.cmd == "search" else
                  {f"t{i:04d}": network(x) for i, x in enumerate(a.what)})


if __name__ == "__main__":
    sys.exit(main())
