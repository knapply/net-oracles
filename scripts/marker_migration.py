#!/usr/bin/env python3
"""Proof that a change of the reference outputs touched only the cells that spelt a non-number.

    python3 scripts/marker_migration.py BASE [--report FILE]

Compares every reference output under harness/golden/ (a .csv file) of the commit BASE with the
working tree and fails unless each changed file differs from its BASE bytes only in cells that held
an in-band marker or a spelling of a non-number of reference format 1, now written as one of the
tokens of format 2 (runner/cells.py):

    format 1 (BASE)                                   format 2 (now)
    -999, -1000, -1001, -1, -1e9, -2e9 (markers)      nan, inf, -inf, NA
    -2 (conn_local_bridges only: an infinite span)    inf
    NaN, nan, NA, Inf, -Inf, inf, -inf, -nan          nan, inf, -inf, NA
    an empty line (NaN in spectral, roles, positions) a line of one token

Every other byte must be the same: the header, the number of lines, the number of cells of each
line, every number. A file that appears or disappears fails, and so does a changed cell whose new
spelling is a number or whose old one is a number that is not a marker. The proof says nothing about
whether a marker was a marker: a -1 that the script now writes as NA was a non-number to the script
that wrote it, and -1 is a genuine value of many measures, so the report lists every -1 that changed
by (oracle, entry) for review, beside the counts of every (old, new) pair. The scripts themselves are
held to the migrated files by a verify run of the `oracles` workflow, which reruns every script and
compares what it writes with the committed bytes.
"""
from __future__ import annotations

import collections
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = "harness/golden"
OLD_TOKENS = {"NaN", "nan", "NA", "Inf", "-Inf", "inf", "-inf", "-nan"}
NEW_TOKENS = {"nan", "inf", "-inf", "NA"}
MARKERS = {-999.0, -1000.0, -1001.0, -1.0, -1e9, -2e9}
# A marker of one entry only: conn_local_bridges wrote an infinite span as -2 (and -1 for an edge
# that is not a local bridge); -2 is a genuine value elsewhere.
ENTRY_MARKERS = {"conn_local_bridges": {-2.0}}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def old_marker(tok: str, entry: str = "") -> bool:
    if tok in OLD_TOKENS:
        return True
    try:
        return float(tok) in MARKERS | ENTRY_MARKERS.get(entry, set())
    except ValueError:
        return False


def changed_files(base: str) -> list[tuple[str, str]]:
    """(status, path) of the reference outputs that differ between BASE and the working tree."""
    out = git("diff", "--name-status", "--no-renames", base, "--", GOLDEN)
    rows = []
    for line in out.splitlines():
        st, path = line.split("\t", 1)
        if path.endswith(".csv"):
            rows.append((st, path))
    return rows


def compare(old: str, new: str, entry: str = "") -> tuple[list[str], list[tuple[str, str]]]:
    """(problems, [(old cell, new cell)] of the cells that changed) of one file of `entry`."""
    a, b = old.split("\n"), new.split("\n")
    if len(a) != len(b):
        return [f"{len(a)} lines, now {len(b)}"], []
    if a[0] != b[0]:
        return [f"header {a[0]!r}, now {b[0]!r}"], []
    problems, pairs = [], []
    for i, (x, y) in enumerate(zip(a, b)):
        if x == y:
            continue
        xs, ys = x.split(), y.split()
        if not xs and len(ys) == 1 and ys[0] in NEW_TOKENS:
            pairs.append(("<empty line>", ys[0]))
            continue
        if len(xs) != len(ys):
            problems.append(f"line {i}: {len(xs)} cells, now {len(ys)}")
            continue
        if xs == ys:
            problems.append(f"line {i}: the same cells with other blanks")
            continue
        for c, d in zip(xs, ys):
            if c == d:
                continue
            if old_marker(c, entry) and d in NEW_TOKENS:
                pairs.append((c, d))
            else:
                problems.append(f"line {i}: {c!r} became {d!r}, not a marker written as a token")
    return problems, pairs


def main(argv: list[str]) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    base = argv[0]
    report = Path(argv[argv.index("--report") + 1]) if "--report" in argv else None
    files = changed_files(base)
    bad: list[str] = []
    pairs_by: dict[tuple[str, str], collections.Counter] = collections.defaultdict(collections.Counter)
    ones: dict[tuple[str, str], int] = collections.Counter()
    total: collections.Counter = collections.Counter()
    for st, path in files:
        if st != "M":
            bad.append(f"{path}: {'added' if st == 'A' else 'removed' if st == 'D' else st}")
            continue
        old = git("show", f"{base}:{path}")
        new = (ROOT / path).read_text()
        parts = path.split("/")
        key = (parts[2], parts[4][:-4])
        problems, pairs = compare(old, new, key[1])
        bad += [f"{path}: {p}" for p in problems]
        for c, d in pairs:
            pairs_by[key][(c, d)] += 1
            total[(c, d)] += 1
            if c in ("-1", "-1.0"):
                ones[key] += 1
    lines = [f"# Reference outputs changed since {base}: {len(files)} files, "
             f"{sum(total.values())} cells, {len(bad)} problems", "",
             "## Cells by old spelling and new token", "", "| old | new | cells |", "|---|---|---|"]
    lines += [f"| {c} | {d} | {n} |" for (c, d), n in sorted(total.items())]
    lines += ["", "## Markers -1 that changed, by (oracle, entry): -1 is a genuine value elsewhere", "",
              "| oracle | entry | cells |", "|---|---|---|"]
    lines += [f"| {o} | {e} | {n} |" for (o, e), n in sorted(ones.items())]
    lines += ["", "## Every (oracle, entry)", "", "| oracle | entry | old -> new (cells) |", "|---|---|---|"]
    for (o, e), cnt in sorted(pairs_by.items()):
        lines.append(f"| {o} | {e} | " + ", ".join(f"{c} -> {d} ({n})" for (c, d), n in sorted(cnt.items())) + " |")
    if bad:
        lines += ["", "## Problems", ""] + [f"- {b}" for b in bad]
    text = "\n".join(lines) + "\n"
    if report:
        report.write_text(text)
    print("\n".join(lines[:12 + len(total)]))
    for b in bad[:50]:
        print("PROBLEM", b)
    print(f"{len(files)} files changed, {sum(total.values())} marker cells rewritten, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
