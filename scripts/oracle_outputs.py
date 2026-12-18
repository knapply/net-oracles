#!/usr/bin/env python3
"""The reference outputs a group of the oracles workflow changed, carried from its run job to the
update job with nothing lost, nothing applied in part, and every deletion named.

    python3 scripts/oracle_outputs.py collect GROUP --out DIR [--run-outcome OUTCOME]
    python3 scripts/oracle_outputs.py apply --artifacts DIR --groups JSON [--summary FILE] [--message FILE] [--applied FILE]
    python3 scripts/oracle_outputs.py stage --applied FILE

`collect` (end of each run job) reads `git status` of harness/golden and harness/golden-sized and
writes into DIR:

    outputs-GROUP.tar.gz   every changed or new file, read in full (a file that cannot be read fails)
    outputs-GROUP.json     {"group", "commit", "run_outcome", "written": {path: sha256}, "deleted": [path]}

A deletion is a path git reports deleted, listed by name: never inferred from what the archive lacks.

`apply` (the update job, on the same commit) refuses, before it changes any file, when
- a group of the run has no manifest (its job uploaded nothing): the update would be a part of the run;
- a manifest is of another commit than the checkout, or names a path outside the two reference
  directories;
- an archive's members are not exactly the files its manifest lists as written, with those sha256
  (a member missing, added, changed, or not a plain file);
- two groups write one file with different bytes, or one writes a file another deletes;
- a listed deletion is not a tracked file of the checkout.
Then it writes every file and removes every listed deletion, and states per group what it applied
and, where a group's run did not succeed, that it did not: in the job summary and in the commit
message (--message), so a partial update is never committed under a plain title. --applied records
every path it wrote and every path it removed.

`stage` (the update job, before it commits) stages the two reference directories and refuses when
a path `apply` recorded is not in the staged change: a file every check passed must reach the
commit, never be dropped on the way to it (a .gitignore rule matching it, a path git does not
take) with the job reporting "no change". It prints how many files it staged.
Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
DIRS = ("harness/golden", "harness/golden-sized")


class Refused(Exception):
    pass


def git(args: list[str], root: Path) -> bytes:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True).stdout


def head(root: Path) -> str:
    return git(["rev-parse", "HEAD"], root).decode().strip()


def under_dirs(path: str) -> bool:
    p = PurePosixPath(path)
    if p.is_absolute() or ".." in p.parts or "\\" in path or not path:
        return False
    return any(path.startswith(d + "/") for d in DIRS)


def changes(root: Path) -> tuple[list[str], list[str]]:
    """(present, deleted) paths of the two reference directories that git reports changed."""
    raw = git(["status", "--porcelain=v1", "-z", "--untracked-files=all", "--", *DIRS], root)
    items = raw.split(b"\0")
    present, deleted = set(), set()
    i = 0
    while i < len(items):
        e = items[i].decode("utf-8", "surrogateescape")
        i += 1
        if not e:
            continue
        xy, path = e[:2], e[3:]
        if "R" in xy or "C" in xy:          # a staged rename or copy: the next entry is its source
            src = items[i].decode("utf-8", "surrogateescape")
            i += 1
            if "R" in xy:
                deleted.add(src)
        if "D" in xy:
            deleted.add(path)
        else:
            present.add(path)
    return sorted(present), sorted(deleted - present)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def collect(group: str, out: Path, run_outcome: str, root: Path = ROOT) -> dict:
    present, deleted = changes(root)
    out.mkdir(parents=True, exist_ok=True)
    written = {}
    with tarfile.open(out / f"outputs-{group}.tar.gz", "w:gz", format=tarfile.PAX_FORMAT) as tar:
        for p in present:
            f = root / p
            if not f.is_file() or f.is_symlink():
                raise Refused(f"{p}: git reports it changed, but it is not a plain file")
            data = f.read_bytes()
            written[p] = hashlib.sha256(data).hexdigest()
            info = tarfile.TarInfo(p)
            info.size, info.mode, info.mtime = len(data), 0o644, 0
            tar.addfile(info, io.BytesIO(data))
    man = {"group": group, "commit": head(root), "run_outcome": run_outcome, "written": written, "deleted": deleted}
    (out / f"outputs-{group}.json").write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    return man


def read_group(d: Path, group: str, commit: str) -> tuple[dict, dict[str, bytes]]:
    mp = d / f"outputs-{group}.json"
    if not mp.is_file():
        raise Refused(f"group {group}: no outputs-{group}.json (its job uploaded no outputs); "
                      "applying the other groups would commit a part of the run")
    man = json.loads(mp.read_text())
    if man.get("group") != group:
        raise Refused(f"group {group}: its manifest names group {man.get('group')!r}")
    if man.get("commit") != commit:
        raise Refused(f"group {group}: outputs of commit {man.get('commit')}, the checkout is {commit}")
    written, deleted = man.get("written") or {}, man.get("deleted") or []
    for p in [*written, *deleted]:
        if not under_dirs(p):
            raise Refused(f"group {group}: path {p!r} is outside {' and '.join(DIRS)}")
    files: dict[str, bytes] = {}
    tp = d / f"outputs-{group}.tar.gz"
    if written and not tp.is_file():
        raise Refused(f"group {group}: lists {len(written)} written files and has no archive")
    if tp.is_file():
        with tarfile.open(tp, "r:gz") as tar:
            for m in tar.getmembers():
                if m.isdir():
                    continue
                if not m.isfile():
                    raise Refused(f"group {group}: archive member {m.name} is not a plain file")
                name = m.name[2:] if m.name.startswith("./") else m.name
                if name in files:
                    raise Refused(f"group {group}: archive member {name} appears twice")
                files[name] = tar.extractfile(m).read()
    missing = sorted(set(written) - set(files))
    extra = sorted(set(files) - set(written))
    changed = sorted(p for p in set(written) & set(files) if hashlib.sha256(files[p]).hexdigest() != written[p])
    if missing or extra or changed:
        raise Refused(f"group {group}: the archive is not what its manifest lists: "
                      f"missing {missing[:5]}, not listed {extra[:5]}, other bytes {changed[:5]}")
    return man, files


def apply(artifacts: Path, groups: list[str], root: Path = ROOT,
          applied: Path | None = None) -> tuple[list[str], list[str]]:
    """Apply every group's outputs; (summary lines, commit message lines). `applied`: the paths
    written and removed, for `stage`."""
    commit = head(root)
    tracked = set(git(["ls-files", "-z", "--", *DIRS], root).decode("utf-8", "surrogateescape").split("\0"))
    plan: dict[str, tuple[bytes, str]] = {}
    gone: dict[str, str] = {}
    per = []
    for g in groups:
        man, files = read_group(artifacts / f"oracles-{g}", g, commit)
        for p, data in files.items():
            if p in plan and plan[p][0] != data:
                raise Refused(f"{p}: written differently by groups {plan[p][1]} and {g}")
            plan.setdefault(p, (data, g))
        for p in man["deleted"]:
            if p not in tracked:
                raise Refused(f"group {g}: deletes {p}, which is not a tracked file of {commit}")
            gone.setdefault(p, g)
        per.append((g, len(files), len(man["deleted"]), man.get("run_outcome") or "unknown"))
    both = sorted(set(plan) & set(gone))
    if both:
        raise Refused(f"written by one group and deleted by another: {both[:5]}")
    for p, (data, _g) in sorted(plan.items()):
        f = root / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
    for p in sorted(gone):
        git(["rm", "-q", "--", p], root)
    if applied:
        applied.write_text(json.dumps({"written": sorted(plan), "deleted": sorted(gone)}, indent=1) + "\n")
    failed = [g for g, _w, _d, o in per if o != "success"]
    summary = ["| group | written | deleted | run |", "|---|---|---|---|"]
    summary += [f"| {g} | {w} | {d} | {o} |" for g, w, d, o in per]
    summary.append(f"{len(plan)} files written, {len(gone)} deleted, from {len(per)} groups")
    msg = []
    if failed:
        msg.append(f"PARTIAL: the run of {len(failed)} group(s) did not succeed: {', '.join(failed)}; "
                   "their outputs are what they wrote before stopping")
        summary.append(msg[-1])
    msg += [f"{g}: {w} written, {d} deleted (run {o})" for g, w, d, o in per if w or d]
    msg += [f"deleted: {p} ({g})" for p, g in sorted(gone.items())]
    return summary, msg


def stage(applied: Path, root: Path = ROOT) -> int:
    """Stage the reference directories; refuse when a path apply wrote or removed is not staged."""
    rec = json.loads(applied.read_text())
    dirs = [d for d in DIRS if (root / d).exists() or git(["ls-files", "--", d], root)]
    git(["add", "-A", "--", *dirs], root)
    raw = git(["diff", "--cached", "--name-status", "-z", "--no-renames", "--", *DIRS], root)
    items = raw.decode("utf-8", "surrogateescape").split("\0")
    staged = {items[i + 1]: items[i] for i in range(0, len(items) - 1, 2)}
    lost = [p for p in rec["written"] if staged.get(p, "D") == "D"]
    lost += [p for p in rec["deleted"] if staged.get(p) != "D"]
    if lost:
        raise Refused(f"{len(lost)} path(s) applied but not staged, so the commit would drop them "
                      f"(an ignore rule, or a path git does not take): {sorted(lost)[:10]}")
    return len(staged)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("group")
    c.add_argument("--out", required=True, type=Path)
    c.add_argument("--run-outcome", default="unknown")
    a = sub.add_parser("apply")
    a.add_argument("--artifacts", required=True, type=Path)
    a.add_argument("--groups", required=True, help="JSON list of the run's groups")
    a.add_argument("--summary", type=Path)
    a.add_argument("--message", type=Path, help="write the commit message's body here")
    a.add_argument("--applied", type=Path, help="write the paths written and removed here (for stage)")
    st = sub.add_parser("stage")
    st.add_argument("--applied", required=True, type=Path)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "collect":
            man = collect(args.group, args.out, args.run_outcome)
            print(f"{args.group}: {len(man['written'])} written, {len(man['deleted'])} deleted")
            return 0
        if args.cmd == "stage":
            n = stage(args.applied)
            print(f"{n} path(s) staged, every path apply wrote or removed among them")
            return 0
        summary, msg = apply(args.artifacts, json.loads(args.groups), applied=args.applied)
    except Refused as e:
        print(f"::error title=oracle outputs::{e}", file=sys.stderr)
        return 1
    print("\n".join(summary))
    if args.summary:
        with args.summary.open("a") as f:
            f.write("\n".join(summary) + "\n")
    if args.message:
        args.message.write_text("\n".join(msg) + ("\n" if msg else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
