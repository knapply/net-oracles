#!/usr/bin/env python3
"""The R lock's own check: harness/tools/locks/r-packages.txt against r.txt and r-system.txt.

    python3 harness/tools/r_lock.py check

r.txt names the packages the oracle scripts call; r-packages.txt every package that is installed with them,
each with its version, the sha256 of the archive the dated snapshot serves for the image of r-system.txt, and
where it comes from. tools/r_install.R installs exactly those bytes and refuses others. `problems` returns
what is wrong (another snapshot date, R version or image than r.txt and r-system.txt; a package of r.txt that
is missing or at another version; a version left open; a line that is no line) and what is still open (a
package without a hash: the oracles workflow's `r-lock` job fills it in an update run). Standard library only.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

LOCKS = Path(__file__).resolve().parent / "locks"
SOURCE = re.compile(r"snapshot|archive|cdn|github:[\w.-]+/[\w.-]+@[0-9a-f]{40}")


def fields(path: Path) -> list[list[str]]:
    return [f for f in (ln.split("#", 1)[0].split() for ln in path.read_text().splitlines()) if f]


def read(path: Path) -> tuple[dict[str, str], dict[str, dict], list[str]]:
    """({snapshot, image}, {package: {version, sha256, source}}, lines that are none)."""
    head, pkgs, bad = {}, {}, []
    for f in fields(path):
        if f[0] in ("snapshot", "image") and len(f) == 2:
            head[f[0]] = f[1]
        elif len(f) == 4 and SOURCE.fullmatch(f[3]) and re.match(r"\d", f[1]) and \
                re.fullmatch(r"-|[0-9a-f]{64}" if not f[3].startswith("github:") else "commit", f[2]):
            if f[0] in pkgs:
                bad.append(f"{f[0]} listed twice")
            pkgs[f[0]] = {"version": f[1], "sha256": f[2], "source": f[3]}
        else:
            bad.append(f"not `PACKAGE VERSION SHA256 SOURCE`: {' '.join(f)}")
    return head, pkgs, bad


def same(a: str, b: str) -> bool:
    return a.replace("-", ".") == b.replace("-", ".")


def problems(locks: Path = LOCKS) -> tuple[list[str], list[str]]:
    name = "harness/tools/locks/r-packages.txt"
    if not (locks / "r-packages.txt").is_file():
        return [f"{name}: missing"], []
    head, pkgs, bad = read(locks / "r-packages.txt")
    bad = [f"{name}: {b}" for b in bad]
    system = {f[0]: f[1] for f in fields(locks / "r-system.txt")}
    if head.get("image") != system.get("image"):
        bad.append(f"{name}: made on {head.get('image')}, r-system.txt names {system.get('image')}")
    for f in fields(locks / "r.txt"):
        if f[0] == "snapshot":
            if head.get("snapshot") != f[1]:
                bad.append(f"r.txt: snapshot {f[1]}, but {name} was made from {head.get('snapshot')}: a new date needs "
                           "a new list of packages and hashes")
            continue
        have = pkgs.get(f[0])
        if f[1] == "-":
            bad.append(f"r.txt: {f[0]} takes any version")
        elif have is None:
            bad.append(f"r.txt: {f[0]} is not in {name}")
        elif not same(have["version"], f[1]):
            bad.append(f"r.txt: {f[0]} {f[1]}, {name} has {have['version']}")
        elif len(f) > 2 and have["source"] != f[2]:
            bad.append(f"r.txt: {f[0]} from {f[2]}, {name} has {have['source']}")
    return bad, [f"{name}: {p} {v['version']} has no sha256" for p, v in pkgs.items() if v["sha256"] == "-"]


def main(argv: list[str]) -> int:
    if argv != ["check"]:
        print(__doc__.strip())
        return 2
    bad, unhashed = problems()
    for b in bad:
        print(f"::error title=R lock::{b}", file=sys.stderr)
    print(f"{len(read(LOCKS / 'r-packages.txt')[1])} packages, {len(unhashed)} without a hash, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
