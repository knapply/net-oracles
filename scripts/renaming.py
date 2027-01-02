#!/usr/bin/env python3
"""How the answer of each manifest entry follows a renaming of the nodes, found by running its definition.

    python3 scripts/renaming.py measure SCRIPT... --into DIR     # run these oracle scripts (default: every definition)
    python3 scripts/renaming.py write --from DIR...              # runner/catalog/renaming.tsv from what they gave
    python3 scripts/renaming.py check [SCRIPT...]                # scripts run again on a few networks, held to the list

The verify lane asks a candidate again on networks whose nodes it has renamed (runner/verify.py run_relabel), and must know
which answers are due there without a reference for them. An entry qualifies when its definition, run on NETWORKS and on
RENAMINGS renamings of each (rows in another order, the ends of undirected ties swapped), gives every time
what one of the kinds of runner/renamed.py says (one value per node in the renamed order, a list of the renamed nodes, the
same value, ...), at the entry's own tolerance, its absolute part times the size of the first run's values where
the entry says `scaled` (runner/scaled.py). An entry whose values settle a tie by a node's number, name a node or read a list of nodes in
its parameters does none of it on some network and is left out: nobody has to judge which those are. So is one that gives
nothing on every network, or a value on fewer than MIN_NETWORKS. A slow script is measured a few networks at a time, and the
networks that are not in NETWORKS, the largest, with four renamings each: `write` takes all runs of an entry together.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "harness"), str(ROOT / "scripts")]

import run_oracles as ro  # noqa: E402
from runner import judge, references as refs, renamed, scaled, verify  # noqa: E402

NETWORKS = ("karate", "kite", "florentine", "two_cliques", "gnp_und_sparse", "multi_loops_und", "weighted_und", "real_weights_und",
            "cut_node_multi", "gnp_dir_sparse", "multi_loops_dir", "weighted_dir", "real_weights_dir", "repeated_arc_dir",
            "real_small_borders_africa", "davis_twomode", "twomode_weighted", "uniform_weights", "complete5_dir", "complete6", "cycle7_dir",
            "path10", "star8", "two_triangles_isolate", "twomode_random", "twomode_split", "southern_women", "gnp_und_dense", "gnp_dir_dense",
            "real_small_borders_europe", "empty")
# What `check` runs on: one renaming of each, one of them with two modes
FEW = ("karate", "weighted_dir", "cut_node_multi", "twomode_split")
RENAMINGS = 8           # two were too few: the value of a greedy group of four nodes moved under 22 of 60 (real_weights_und)
MIN_NETWORKS = 3        # with a value, for an entry to be listed
LIST = ROOT / "runner" / "catalog" / "renaming.tsv"
HEAD = """\
# How the answer of an entry follows a renaming of the nodes (written by scripts/renaming.py from runs of the definitions;
# never by hand). The kinds are those of runner/renamed.py.
# An entry that is not listed is not asked again on a renamed network.
entry\tkind
"""


def follows(was: list, now: list, mode: str, tol: dict, r: renamed.Renaming) -> set[str]:
    """The kinds (runner/renamed.py) under which `now`, the values on the renamed network, is what `was` says it is."""
    want = {k: renamed.of(k, was, mode, r) for k in renamed.KINDS}
    return {k for k, w in want.items() if w is not None and judge._same(now, w, tol)}


def tolerance(spec: dict, was: list, weights) -> dict:
    """The entry's or its definition's bound, the wider. `was`: the values on the network as it stands, whose size the absolute part
    takes where the entry's values go with the weights: 1e-9 would let any answer of that size follow every kind."""
    sides = [spec.get("tolerance") or {}, (spec["oracles"].get("definition") or {}).get("tolerance") or {}]
    tol = {k: max(float(s.get(k, 0)) for s in sides) for k in ("abs", "rel")}
    return dict(judge.DEFAULT_TOL, **scaled.times(tol, scaled.size(spec, was, weights)))


def kind_of(found: list[set[str]]) -> str | None:
    """The kind of an entry from what holds on each of its networks: the first that holds on all, and that on some network
    says another thing than "the same"; None when none does or no network tells."""
    held = [k for k in renamed.KINDS if found and all(k in f for f in found)]
    return held[0] if held and (held[0] == "graph" and any(len(f) < len(renamed.KINDS) for f in found)
                                or any("graph" not in f for f in found)) else None


def rename_network(src: Path, dest: Path, seed: str, rows_only: bool = False) -> renamed.Renaming:
    """`rows_only`: the nodes keep their numbers; only the rows change their order and undirected ties their direction."""
    rng = random.Random("renaming:" + seed)
    meta = json.loads((src / "meta.json").read_text())
    perm = list(range(meta["n"]))
    if not rows_only:
        rng.shuffle(perm)
    dest.mkdir(parents=True)
    if meta.get("type") is not None:
        meta["type"] = renamed.of_nodes(meta["type"], perm)
    (dest / "meta.json").write_text(json.dumps(meta))
    ties = [tuple(map(int, x.split(",")[:2])) for x in (src / "edges.csv").read_text().split()[1:]]
    order = rng.sample(range(len(ties)), len(ties))
    verify.write_renamed(src / "edges.csv", dest / "edges.csv", perm, rng, meta["directed"], order)
    return renamed.Renaming(perm, order, ties, meta["directed"])


def measure(script: Path, networks, renamings: int, tmp: Path, seconds: float, rows_only: bool = False) -> dict[str, list]:
    """{entry: [(network, kinds that hold)]} of one script."""
    cmd, why = ro.interpreter(script)
    if cmd is None:
        raise SystemExit(f"{script.name}: not run: {why}")
    specs, out = {k: s for _a, k, s in refs.load_manifest(str(ROOT / "harness"))}, {}
    perms = {}

    def run(where: Path, golden: Path):
        env = {**os.environ, **ro.SCRIPT_ENV, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0",
               "NETORACLES_FIXTURES_DIR": str(where), "NETORACLES_GOLDEN_DIR": str(golden)}
        golden.mkdir(parents=True)
        p = subprocess.run([*cmd, str(script)], cwd=ROOT / "harness", env=env, capture_output=True, text=True, timeout=seconds)
        if p.returncode:
            raise RuntimeError(f"ends with status {p.returncode}: {p.stderr.strip()[-300:]}")
        return {(f.parent.name, f.stem): f for f in golden.glob("*/*/*.csv")}
    base = tmp / "0"
    base.mkdir(parents=True)
    for g in networks:
        (base / g).symlink_to(ROOT / "harness" / "fixtures" / g)
    was = run(base, tmp / "g0")
    for k in range(1, renamings + 1):
        for g in networks:
            perms[k, g] = rename_network(ROOT / "harness" / "fixtures" / g, tmp / str(k) / g, f"{k}:{g}", rows_only)
        now = run(tmp / str(k), tmp / f"g{k}")
        for g, e in sorted(set(was) | set(now)):
            spec = specs.get(e)
            if spec is None or spec.get("object") or spec.get("compare") == "distribution":
                continue
            mode, tol = spec.get("compare", "values"), {}
            try:
                raw = [refs.parse_golden(str(x[g, e])) for x in (was, now)]
                a, b = (refs.mode_values(x, mode, perms[k, g].directed) for x in raw)
                tol = tolerance(spec, raw[0], lambda: verify.weights_of(str(base / g / "edges.csv")))
            except (KeyError, ValueError):
                a = b = None            # a value on one of the two alone: the answer depends on the numbering
            out.setdefault(e, []).append((g, sorted(follows(a, b, mode, tol, perms[k, g])) if a is not None else []))
    return out


def definitions() -> list[Path]:
    return sorted(ro.ORACLES.glob("*_definition_oracle.py"))


def kinds(measured: dict[str, list]) -> dict[str, str]:
    """{entry: kind}. A network of one or two nodes shows nothing, and an entry that has a value on fewer than MIN_NETWORKS
    others is left out: two or three trees do not show that no tie is ever settled by a number."""
    out, size = {}, {}
    for e, found in measured.items():
        for g, _f in found:
            if g not in size:
                size[g] = json.loads((ROOT / "harness" / "fixtures" / g / "meta.json").read_text())["n"]
        found = [(g, set(f)) for g, f in found if size[g] > 2]
        k = kind_of([f for _g, f in found])
        if k and len({g for g, f in found if len(f) < len(renamed.KINDS)}) >= MIN_NETWORKS:
            out[e] = k
    return out


def load(path: Path = LIST) -> dict[str, str]:
    return verify.load_relabel(renaming=str(path))["kinds"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=("measure", "write", "check"))
    ap.add_argument("scripts", nargs="*")
    ap.add_argument("--into", type=Path)
    ap.add_argument("--networks", type=lambda s: tuple(s.split(",")), help="fixtures to run on")
    ap.add_argument("--renamings", type=int, default=RENAMINGS, help="of each network, for measure")
    ap.add_argument("--seconds", type=float, default=600, help="for one run of one script")
    ap.add_argument("--from", dest="source", type=Path, nargs="+", help="directories of measure --into; an entry's runs count together")
    a = ap.parse_args(argv)
    if a.cmd == "write":
        runs: dict[str, list] = {}
        for f in sorted(f for d in a.source for f in d.glob("*.json")):
            for e, got in json.loads(f.read_text()).items():
                runs.setdefault(e, []).extend(got)
        found = kinds(runs)
        LIST.write_text(HEAD + "".join(f"{e}\t{k}\n" for e, k in sorted(found.items())))
        print(f"{len(found)} entries")
        return 0
    scripts = [ro.ORACLES / s for s in a.scripts] or definitions()
    bad, held = [], load() if a.cmd == "check" else {}
    for s in scripts:
        if a.cmd == "measure" and (a.into / (s.name + ".json")).exists():
            continue
        with tempfile.TemporaryDirectory(prefix="renaming-") as tmp:
            try:
                got = measure(s, a.networks or (NETWORKS if a.cmd == "measure" else FEW),
                              a.renamings if a.cmd == "measure" else 1, Path(tmp), a.seconds)
            except (subprocess.TimeoutExpired, RuntimeError) as x:
                print(f"{s.name}: not measured: {str(x)[-300:]}", flush=True)
                bad += [f"{s.name}: not measured"] if a.cmd == "check" else []
                continue
        if a.cmd == "measure":
            a.into.mkdir(parents=True, exist_ok=True)
            (a.into / (s.name + ".json")).write_text(json.dumps(got))
            print(s.name, len(got), "entries", len(kinds(got)), "listed", flush=True)
            continue
        for e, found in got.items():
            for g, f in found:
                if e in held and held[e] not in f:
                    bad.append(f"{e}: listed as {held[e]}, and on {g} its definition does not follow the renaming so")
    if a.cmd == "check":
        print(f"{len(bad)} problems in {len(scripts)} scripts")
    for x in bad:
        print("problem:", x, file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
