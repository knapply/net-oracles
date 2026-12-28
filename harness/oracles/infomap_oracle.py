#!/usr/bin/env python3
# oracle-env: infomap
# oracle-entries: infomap
"""Golden values from Infomap (Rosvall and Bergstrom 2008; the `infomap`
package on PyPI), run as a black box through its Python interface.

Two uses, one per kind of variant:

- `infomap_native*`: the codelength Infomap reports for its own best two-level
  partition of an undirected network (flow of Rosvall and Bergstrom 2008,
  visit rates proportional to node strength, no teleportation). The candidate
  must find a codelength no larger; both are heuristics, so `le` is the
  comparison.
- `infomap_partition*`: Infomap's partition, scored with the definition oracle's
  map equation (map_equation.py; two levels,
  teleportation 0.15 recorded on directed networks). The entry's codelength
  must again be no larger. This isolates the search from flow conventions
  that differ between the tools for directed networks.

- `infomap_codelength`: Infomap's codelength for its own best two-level
  partition, with the flow the entry's codelength uses: undirected as
  `infomap_native*` (self-links left out), directed with teleportation 0.15 to
  nodes, recorded in the codelength, self-links kept (as `map_equation*`). A
  second search, so the value is compared exactly where both searches end at
  the same codelength; the manifest names the fixtures where they do not.
- `infomap_codelength_of_partition`: Infomap's codelength and modules as the runner checks a
  candidate's (runner/objects.py codelength_of_partition): is the length that of the partition?
- `map_equation*`: the codelength Infomap computes for the fixed partition
  floor(3 v / n) without searching (no_infomap, the partition given as the
  initial partition): Infomap's own map equation, a second source for the
  definition oracle's. Undirected: visit rates proportional to node strength,
  no teleportation; directed: teleportation 0.15 to nodes (to_nodes),
  recorded in the codelength (recorded_teleportation), as the definition
  oracle's map equation. Infomap counts an undirected self-link once in its
  node's flow, where the definition counts a loop twice (its degree).

Ten trials, seed 1 on Infomap's side too. A network without edges has no
random walk and no codelength, so no bound is written.

    ~/oracle-envs/infomap/bin/python oracles/infomap_oracle.py
"""

from __future__ import annotations

import sys
import importlib.metadata
from pathlib import Path

from infomap import Infomap

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from runner import objects  # noqa: E402

import map_equation as defn
from tool_common import cell_of
import unit  # noqa: E402

ORACLE = "infomap"
AREA = None


def infomap_run(fx, weighted, directed):
    im = Infomap(two_level=True, directed=directed, silent=True, num_trials=10, seed=1)
    for v in range(fx.n):
        im.add_node(v)
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            continue
        im.add_link(a, b, fx.weights[i] if weighted else 1.0)
    im.run()
    modules = im.get_modules()
    return im.codelength, [modules.get(v, -1 - v) for v in range(fx.n)]


def directed_search(fx, weighted):
    im = Infomap(two_level=True, directed=True, silent=True, num_trials=10, seed=1,
                 recorded_teleportation=True, teleportation_probability=0.15, to_nodes=True)
    for v in range(fx.n):
        im.add_node(v)
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        im.add_link(a, b, fx.weights[i] if weighted else 1.0)
    im.run()
    modules = im.get_modules()
    return im.codelength, [modules.get(v, -1 - v) for v in range(fx.n)]


def fixed_partition_length(fx, weighted):
    flow = dict(recorded_teleportation=True, teleportation_probability=0.15, to_nodes=True) \
        if fx.directed else {}
    im = Infomap(two_level=True, directed=fx.directed, silent=True, no_infomap=True, **flow)
    for v in range(fx.n):
        im.add_node(v)
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        im.add_link(a, b, fx.weights[i] if weighted else 1.0)
    im.run(initial_partition={v: 3 * v // fx.n for v in range(fx.n)})
    return im.codelength


def compute(variant: str, spec: dict, fx):
    e = spec["params"]
    weighted = bool(e.get("weighted", False))
    if fx.n == 0:
        return None
    if variant == "infomap_codelength" and fx.name in spec["oracles"][ORACLE].get("undefined_on", []):
        return None    # the search is not settled there (the manifest's reason): no value is written
    if e["fn"] == "map_equation":
        return [fixed_partition_length(fx, weighted)]
    if e.get("output") == "value_and_labels":
        if fx.directed:
            length, membership = directed_search(fx, False)
        elif any(a != b for a, b in zip(fx.src, fx.tgt)):
            length, membership = infomap_run(fx, False, False)
        else:
            return unit.nothing("no link, no random walk")
        return objects.of_fixture(spec, fx, [length, *membership])
    # an undirected network whose links all weigh 0 has no random walk either
    has_links = any(a != b and (fx.directed or not weighted or fx.weights[i] != 0)
                    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)))
    if variant == "infomap_codelength" and fx.directed:
        length, membership = directed_search(fx, weighted)
        exact = defn.map_equation(fx, membership, weighted)
        if exact is None or abs(exact - length) > 1e-9 * max(1.0, abs(exact)):
            raise ValueError(f"Infomap reports {length!r} for a partition whose map equation is {exact!r}")
        return [length]
    if "_native" in variant or variant == "infomap_codelength":
        if fx.directed:
            return None
        if not has_links:
            raise unit.Refused("no link, no random walk: there is no codelength to stay under")
        length, membership = infomap_run(fx, weighted, False)
        links = [i for i, (a, b) in enumerate(zip(fx.src, fx.tgt)) if a != b]
        loopless = type(fx)(fx.name, fx.n, fx.directed, fx.weighted, fx.tags,
                            [fx.src[i] for i in links], [fx.tgt[i] for i in links],
                            [fx.weights[i] for i in links] if fx.weights else None)
        exact = defn.map_equation(loopless, membership, weighted)
        if abs(exact - length) > 1e-9 * max(1.0, abs(exact)):
            raise ValueError(f"Infomap reports {length!r} for a partition whose map equation is {exact!r}")
        return [length]
    if not has_links:
        membership = [0] * fx.n  # no flow to optimize: any partition is a valid bound
    else:
        _, membership = infomap_run(fx, weighted, fx.directed)
    value = defn.map_equation(fx, membership, weighted)
    if value is None:
        raise unit.Refused("no link, no random walk: there is no codelength to stay under")
    return [float(value)]


def version() -> str:
    return f"infomap {importlib.metadata.version('infomap')}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
