#!/usr/bin/env python3
"""What the update job of the oracles workflow asks of the tree before it commits new reference outputs.

    python3 scripts/update_audits.py before --out FILE
    python3 scripts/update_audits.py after --before FILE [--summary FILE] [--message FILE]

Some audits read the reference outputs. Before an update they can be red only because its values are not
there yet: the VERSION of a tool whose lock moved, a value of the script's former rule. If such an audit had
to be green first, no update could ever make it green. So the job asks twice: `before` the outputs are applied
(it records, and never fails), and `after`, on the tree that would be committed. In that tree

  - `versions` and `orphans` must be green: a recorded version that is not the locked one, or a file no
    manifest row reads, is a fault of the run or of the tree;
  - a problem of the `manifest` that was there before and is still there is a fault of the tree. One that came
    with the new values (a tool returns a number where the manifest declares none) needs a decision about the
    manifest, not another run: the commit carries it in its message;
  - `missing` and `nonnumbers` say what the manifest still has to declare about the new values. They go into
    the message. The verify run after the merge fails on them.

The audits that read no reference output (scripts/oracle_jobs.py jobs --check, the pinned downloads) and the
orphans, which an update never removes, are also asked by the job `audits` at the start of the run; the update
job needs it green.

A sized pack that the update brought to its locked version leaves harness/version_stale.tsv here, since its
line, needed until now, would be red from now on."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
SHOWN = 40              # lines of one audit in the commit message
STOP, KNOWN, TELL = "must be green", "stops on what was there before", "told"


def orphans(root: Path) -> list[str]:
    import golden_audit as ga
    _oj, entries, fixtures = ga._live()
    return ga.check(root, entries, fixtures, ga.load_allow(root / ga.ALLOW))


def versions(root: Path) -> list[str]:
    import version_lock as vl
    return (vl.check_golden(root) + vl.check_sized(root, vl.read_stale(root / "harness" / "version_stale.tsv"))[0]
            + vl.check_r_runners(root) + vl.check_tools(root))


def manifest(root: Path) -> list[str]:
    sys.path.insert(0, str(root / "harness"))
    import check_manifest
    return check_manifest.check()


def missing(root: Path) -> list[str]:
    import golden_audit as ga
    _oj, entries, _fixtures = ga._live()
    return ga.check_missing(root, entries, ga.small_metas(root), ga.load_missing(root / ga.MISSING))


def nonnumbers(root: Path) -> list[str]:
    import golden_audit as ga
    _oj, entries, _fixtures = ga._live()
    return ga.nonnumber_problems(root, entries, ga.load_inband(root / ga.INBAND))


AUDITS = {"versions": (versions, STOP), "orphans": (orphans, STOP), "manifest": (manifest, KNOWN),
          "missing": (missing, TELL), "nonnumbers": (nonnumbers, TELL)}


def found(root: Path, audits: dict) -> dict[str, list[str]]:
    return {name: list(f(root)) for name, (f, _rule) in audits.items()}


def judge(before: dict[str, list[str]], after: dict[str, list[str]], audits: dict) -> tuple[list[str], dict[str, list[str]]]:
    """(problems that stop the commit, {audit: problems the commit message carries})."""
    stop, told = [], {}
    for name, (_f, rule) in audits.items():
        if name not in after or (rule == KNOWN and name not in before):
            stop.append(f"{name}: not judged")
            continue
        old = set(before.get(name, []))
        for p in after[name]:
            if rule == STOP or (rule == KNOWN and p in old):
                stop.append(f"{name}: {p}")
            else:
                told.setdefault(name, []).append(p)
    return stop, told


def drop_refreshed(root: Path) -> list[str]:
    """Remove from harness/version_stale.tsv the packs that now record the locked version."""
    import version_lock as vl
    path = root / "harness" / "version_stale.tsv"
    if not path.exists():
        return []
    now = refreshed(root, vl)
    out, gone = [], []
    for line in path.read_text().splitlines(keepends=True):
        pack = line.split("\t")[0]
        if not line.startswith("#") and "/" in pack and "golden-sized/" + pack in now:
            gone.append(pack)
        else:
            out.append(line)
    if gone:
        path.write_text("".join(out), newline="")
    return gone


def refreshed(root: Path, vl) -> set[str]:
    return {e.split(":")[0] for e in vl.check_sized(root, vl.read_stale(root / "harness" / "version_stale.tsv"))[0]
            if "listed in version_stale.tsv but records" in e}


def text(told: dict[str, list[str]], gone: list[str]) -> list[str]:
    out = [f"no longer stale, removed from harness/version_stale.tsv: {p}" for p in gone]
    for name, ps in told.items():
        out.append(f"{name}: {len(ps)} to settle in the manifest or its lists before the merge")
        out += [f"  {p}" for p in ps[:SHOWN]]
        if len(ps) > SHOWN:
            out.append(f"  and {len(ps) - SHOWN} more")
    return out


def main(argv: list[str], root: Path = ROOT, audits: dict | None = None) -> int:
    audits = AUDITS if audits is None else audits
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("before")
    b.add_argument("--out", type=Path, required=True)
    a = sub.add_parser("after")
    a.add_argument("--before", type=Path, required=True)
    a.add_argument("--summary", type=Path)
    a.add_argument("--message", type=Path)
    args = ap.parse_args(argv)
    if args.cmd == "before":
        got = found(root, audits)
        args.out.write_text(json.dumps(got, indent=1) + "\n")
        print(", ".join(f"{k}: {len(v)}" for k, v in got.items()))
        return 0
    before = json.loads(args.before.read_text())
    gone = drop_refreshed(root)
    stop, told = judge(before, found(root, audits), audits)
    lines = text(told, gone)
    for p in (args.summary, args.message):
        if p:
            with p.open("a") as f:
                f.write("".join(x + "\n" for x in ([""] + lines if lines else [])))
    print("\n".join(lines))
    for s in stop:
        print(f"::error title=the tree of the update::{s}")
    print(f"{len(stop)} problems stop the commit, {sum(map(len, told.values()))} are told in its message")
    return 1 if stop else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
