#!/usr/bin/env python3
# oracle-env: cdindex
"""Golden values from cdindex (Funk), the CD index's authors' own package
(Funk and Owen-Smith 2017), for the consolidation-destabilization index of
manifest/nx_shims.yaml, run as a black box: every node of the simple
digraph (derived/nx_shims.py: an arc j -> i is a citation of i by j) added
with its publication time, every arc added as a citation, and
Graph.cdindex(node, delta) per node; the package answers None where no
paper of the window cites the node or a reference of it (0 / 0), written
as NaN. The package has no citer weights, so the weighted entry is not
given to it. Inputs and encodings: the area's definition oracle.

    ~/oracle-envs/cdindex/bin/python oracles/nx_shims_cdindex_oracle.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

try:
    import cdindex
except ImportError:  # the tool is not installed here
    print("cdindex is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402
from derived import nx_shims as D  # noqa: E402

ORACLE = "cdindex"
AREA = "nx_shims"


def cd_index(fx, delta):
    s = D.simple_graph(fx)
    times = D.node_times(s.n)
    g = cdindex.Graph()
    for v in range(s.n):
        g.add_vertex(str(v), int(times[v]))
    for a, b in sorted(set(zip(s.src, s.tgt))):
        g.add_edge(str(a), str(b))
    out = []
    for v in range(s.n):
        val = g.cdindex(str(v), int(delta))
        out.append(math.nan if val is None else float(val))
    return out


def version() -> str:
    try:
        from importlib.metadata import version as dist_version
        return f"cdindex {dist_version('cdindex')}"
    except Exception:  # noqa: BLE001
        return "cdindex"


def cell(variant, v, fx):
    e = v["params"]
    if e.get("fn") != "nxs_cd_index" or e.get("weighted", False):
        return None
    return cd_index(fx, e["delta"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
