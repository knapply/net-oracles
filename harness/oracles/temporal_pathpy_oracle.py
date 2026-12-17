#!/usr/bin/env python3
# oracle-env: pathpy
"""Probe: pathpy 2.2 (Scholtes et al., AGPL-3.0) as a candidate second source
for the temporal paths, run as a black box from its documentation.

No manifest entry has a pathpy side, so the shared loop writes no golden file
(only the tool's VERSION). The probe, run at the loop's end (finish),
reads one fixture (cycle7_dir), takes its contacts at their start times
(derived/temporal.py, instantaneous), builds pathpy's time-unfolded paths with
a largest wait of delta = 1 (paths_from_temporal_network_dag) and prints the
fewest-contact distances pathpy reports (algorithms.shortest_paths.
distance_matrix) beside those of a breadth-first search over contacts written
here, where each next contact starts 1 to delta time units after the one
before. It stops the script with status 1 only when pathpy fails to import or
to run; whether the two agree is printed for reading, not checked.

    python3 oracles/temporal_pathpy_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import common  # noqa: E402
import unit  # noqa: E402
from derived.temporal import contact_times  # noqa: E402

ORACLE = "pathpy"
AREA = "temporal"

FIXTURE = "cycle7_dir"
DELTA = 1


def fewest_contacts(contacts, delta):
    """Fewest contacts from u to v over walks whose next contact starts 1 to delta after."""
    best = {}
    for i, (u, v, t) in enumerate(contacts):
        frontier = [(i, 1)]
        seen = {i}
        best[(u, v)] = min(best.get((u, v), 99), 1)
        while frontier:
            nxt = []
            for j, k in frontier:
                _, b, tb = contacts[j]
                for m, (c, d, tc) in enumerate(contacts):
                    if c == b and 0 < tc - tb <= delta and m not in seen:
                        seen.add(m)
                        best[(u, d)] = min(best.get((u, d), 99), k + 1)
                        nxt.append((m, k + 1))
            frontier = nxt
    return {k: v for k, v in best.items() if k[0] != k[1]}


def version() -> str:
    try:
        import pathpy as pp
    except Exception:
        return "pathpy (not importable)"
    return f"pathpy {getattr(pp, '__version__', '?')}"


def cell(variant, spec, fx):
    return None          # no manifest entry reads pathpy yet


def finish() -> None:
    if probe():
        raise SystemExit(1)


def probe() -> int:
    try:
        import pathpy as pp
    except Exception as exc:  # the probe's question
        print(f"pathpy probe: import failed: {exc!r}")
        return 1
    fx = common.load_fixture(FIXTURE)
    start, _ = contact_times(fx, instantaneous=True)
    contacts = [(a, b, int(t)) for a, b, t in zip(fx.src, fx.tgt, start)]
    try:
        tn = pp.TemporalNetwork()
        for a, b, t in contacts:
            tn.add_edge(str(a), str(b), t)
        paths = pp.path_extraction.paths_from_temporal_network_dag(tn, delta=DELTA)
        dm = pp.algorithms.shortest_paths.distance_matrix(paths)
    except Exception as exc:
        print(f"pathpy probe: pathpy {getattr(pp, '__version__', '?')} failed to run: {exc!r}")
        return 1
    theirs = {(int(u), int(v)): d for u, row in dm.items() for v, d in row.items()
              if u != v and d != float("inf")}
    ours = fewest_contacts(contacts, DELTA)
    print(f"pathpy probe: pathpy {getattr(pp, '__version__', '?')} ran on {FIXTURE}, delta {DELTA}")
    print(f"  contacts (from, to, time): {contacts}")
    print(f"  pathpy fewest-contact distances: {dict(sorted(theirs.items()))}")
    print(f"  breadth-first search here:       {dict(sorted(ours.items()))}")
    print(f"  agree: {theirs == ours}")
    return 0


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
