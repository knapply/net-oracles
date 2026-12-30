#!/usr/bin/env python3
"""Entries whose answer from a tool moves when the network is the same and only its writing is another.

    python3 scripts/tool_order.py measure --into DIR [--rows] [SCRIPT...]   # the NetworkX and python-igraph scripts, or these
    python3 scripts/tool_order.py list --from DIR [--rows]

`measure` runs each script on small networks as they stand and on renumbered copies (scripts/renaming.py measure), and with
`--rows` on copies whose nodes keep their numbers and whose rows stand in another order. `list` names every entry whose value does not
follow, beyond the entry's tolerance, on a network where a reference of that tool is committed, with how many of them, and what the
manifest makes of it:

- `held`: the answer is not compared as one value (an object check, a property, `uniqueness`, a seeded method, a declared difference);
- `one source`: no second source on any of these networks, so no candidate is judged by the value there (harness/one_source.tsv);
- `definition`: a definition gives the value too, so the entry states a rule: one that names nodes, asks about given ones, or
  settles ties by number or row;
- `OPEN`: tools alone give it, and a candidate is compared with it. Read whether the entry's words fix the answer.

A renumbering also moves what an entry asks about (the groups v mod 3, the way from node 0 to node n - 1); `--rows` does not. What moves
there and is no list of rows follows the order in which the tool reads its input.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "harness"), str(ROOT / "scripts")]

import renaming  # noqa: E402
from runner import references as refs, renamed, verify  # noqa: E402

TOOLS = ("networkx", "pyigraph")
NETWORKS = ("kite", "florentine", "two_cliques", "complete6", "karate", "gnp_und_sparse", "weighted_und", "real_weights_und",
            "cut_node_multi", "multi_loops_und", "twomode_weighted", "gnp_dir_sparse", "multi_loops_dir", "weighted_dir",
            "real_weights_dir", "repeated_arc_dir")


def moved(found: list, rows: bool) -> list[str]:
    """The networks on which the answer does not follow. `found`: [(network, kinds of runner/renamed.py that hold)]. With
    renumbered nodes the entry's kind is the one that holds on most networks; with rows alone moved, the answer is the same
    or one value per row."""
    if rows:
        return sorted({g for g, k in found if not {"graph", "line"} & set(k)})
    best = max(renamed.KINDS, key=lambda kind: sum(kind in k for _g, k in found))
    return sorted({g for g, k in found if best not in k})


def made_of_it(spec: dict, tool: str, single: set, networks: list[str]) -> str:
    """What the manifest makes of an answer that moves (module doc)."""
    side = spec["oracles"].get(tool) or {}
    if (spec.get("object") or spec.get("uniqueness") or spec.get("randomized") or spec.get("compare") in ("ge", "le", "distribution")
            or any(side.get(k) for k in ("expect", "everywhere", "differs_on", "differs_when"))):
        return "held"
    if set(networks) <= single:
        return "one source"
    return "definition" if "definition" in spec["oracles"] else "OPEN"


def listed(source: Path, rows: bool) -> list[tuple]:
    """[(entry, tool, networks where it moves, networks asked, what the manifest makes of it)]."""
    specs = {k: s for _a, k, s in refs.load_manifest(str(ROOT / "harness"))}
    one = verify.load_one_source()
    out = []
    for f in sorted(source.glob("*.json")):
        tool = next(t for t in TOOLS if t in f.name)
        for e, found in json.loads(f.read_text()).items():
            found = [(g, k) for g, k in found if e in specs and (ROOT / "harness" / "golden" / tool / g / f"{e}.csv").exists()]
            to = moved(found, rows) if found else []
            if to:
                out.append((e, tool, to, len({g for g, _k in found}), made_of_it(specs[e], tool, {g for x, g in one if x == e}, to)))
    return sorted(out, key=lambda x: (x[4], x[0], x[1]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=("measure", "list"))
    ap.add_argument("scripts", nargs="*")
    ap.add_argument("--into", type=Path)
    ap.add_argument("--from", dest="source", type=Path)
    ap.add_argument("--rows", action="store_true", help="leave the nodes their numbers and reorder the rows alone")
    ap.add_argument("--seconds", type=float, default=400, help="for one run of one script")
    a = ap.parse_args(argv)
    if a.cmd == "list":
        for e, tool, to, asked, word in listed(a.source, a.rows):
            print(f"{word}\t{e}\t{tool}\t{len(to)} of {asked}\t{' '.join(to)}")
        return 0
    scripts = [renaming.ro.ORACLES / s for s in a.scripts] or sorted(
        s for s in renaming.ro.ORACLES.glob("*_oracle.py") if s.name.endswith(tuple(f"{t}_oracle.py" for t in TOOLS)))
    a.into.mkdir(parents=True, exist_ok=True)
    for s in scripts:
        with tempfile.TemporaryDirectory(prefix="tool-order-") as tmp:
            try:
                got = renaming.measure(s, NETWORKS, 1 if a.rows else 2, Path(tmp), a.seconds, a.rows)
            except (subprocess.TimeoutExpired, RuntimeError, SystemExit) as x:
                print(f"{s.name}: not measured: {str(x)[-300:]}", flush=True)
                continue
        (a.into / (s.name + ".json")).write_text(json.dumps(got))
        print(s.name, len(got), "entries", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
