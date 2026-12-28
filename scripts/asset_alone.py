#!/usr/bin/env python3
"""The runner asset says of a candidate what the tree says.

    python3 scripts/asset_alone.py [--commit HEAD] [--networks A,B] --into DIR     # DIR must not exist
    python3 scripts/asset_alone.py --plant --into DIR           # must fail: the asset's list of single sources is empty

Packs the runner asset of a commit (scripts/refpack.py), unpacks it into DIR/asset, outside the tree and with nothing of the
tree on the path, and has both judge the replay candidate (runner/replay.py), which gives the references' own answers. Every
row must have one outcome and one class in the two. An asset that lacks a file the runner reads stops, or, where the reader
takes a missing file for an empty one, counts rows otherwise: rows that rest on one source were once agreed there. So the
run must hold rows of the classes that such files decide (CLASSES), or it would show nothing.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]

import refpack  # noqa: E402

NETWORKS = ("karate", "weighted_und", "gnp_dir_sparse", "davis_twomode")
CLASSES = ("match", "one_source", "match_constant")
PLANT = "harness/one_source.tsv"


def unpack(commit: str, into: Path) -> Path:
    """DIR/asset with the files of the asset, taken from the archive itself."""
    into.mkdir(parents=True)
    tree = refpack.runner_tree(commit)
    refpack.write_tar_zst(into / "runner.tar.zst", {k: v[0] for k, v in tree.items()}, {k for k, v in tree.items() if v[1]}, 0)
    for rel, data in refpack.read_tar_zst(into / "runner.tar.zst").items():
        p = into / "asset" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return into / "asset"


def python(top: Path, *args: str) -> int:
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "OPENED")}
    return subprocess.run([sys.executable, "-m", *args], cwd=top, env=env, stdout=subprocess.DEVNULL).returncode


def judged(top: Path, cand: Path, networks, out: Path, jobs: int) -> dict[str, tuple]:
    """{row: (verdict, outcome, class)} of the replay candidate as the runner under `top` judges it."""
    rc = python(top, "runner", "verify", "--candidate", str(cand), "--refs", str(ROOT / "harness"), "--pin", "--jobs", str(jobs),
                "--no-canaries", "--fixtures", ",".join(networks), "--out", str(out))
    if rc > 1 or not (out / "rows.jsonl").exists():             # 1: a row that no single answer can satisfy
        sys.exit(f"FAIL the runner under {top} stops with {rc}")
    rows = map(json.loads, (out / "rows.jsonl").read_text().splitlines())
    return {r["id"]: (r["klass"], r["outcome"], r["class"]) for r in rows}


def problems(tree: dict, alone: dict) -> list[str]:
    seen = {c for *_x, c in tree.values()}
    bad = [f"no row of the class {c}: the networks show nothing of it" for c in CLASSES if c not in seen]
    bad += [f"{k}: {tree.get(k, 'no row')} in the tree, {alone.get(k, 'no row')} in the asset"
            for k in sorted(set(tree) | set(alone)) if tree.get(k) != alone.get(k)]
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--commit", default="HEAD")
    ap.add_argument("--networks", type=lambda s: tuple(s.split(",")), default=NETWORKS)
    ap.add_argument("--into", type=lambda s: Path(s).resolve(), required=True)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--plant", action="store_true")
    a = ap.parse_args(argv)
    top = unpack(a.commit, a.into)
    if a.plant:
        lines = (top / PLANT).read_text().splitlines(keepends=True)
        (top / PLANT).write_text("".join(x for x in lines if x.startswith("#")) + "entry\tstatus\tsources\tnetworks\n")
    if python(ROOT, "runner.replay", "prepare", "--out", str(a.into / "cand"), "--fixtures", ",".join(a.networks)):
        sys.exit("FAIL no replay candidate")
    tree, alone = (judged(t, a.into / "cand", a.networks, a.into / n, a.jobs) for t, n in ((ROOT, "of-tree"), (top, "of-asset")))
    for name, rows in (("the tree", tree), ("the asset", alone)):
        print(f"{name}: {len(rows)} rows: " + ", ".join(f"{n} {c}" for c, n in collections.Counter(c for *_x, c in rows.values()).most_common()))
    bad = problems(tree, alone)
    for x in bad[:20]:
        print("FAIL", x)
    print(f"{len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
