"""Shared plumbing for the reference-tool oracles that run in their own
environments (`# oracle-env:` scripts): fixture conversions that do not
depend on any graph library, the deterministic node rules the manifest
names, and the loop that writes golden files.

Each tool script is a unit (harness/unit.py): it defines
`compute(variant, spec, fx)` returning the values to write (or None when
the tool has no answer for that variant and fixture), `version()`, and
`cell = cell_of(compute)`. An exception raised by the tool on one fixture
is a refusal: it is reported and writes nothing, so the comparison shows
the cell as not run until the manifest records it as undefined.
"""

from __future__ import annotations

import sys
import traceback
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import load_manifest_by_area  # noqa: E402
import unit  # noqa: E402


def encode(area: str, values):
    """The values as floats, NaN and the infinities kept as they are: common.write_values writes
    them as nan, inf and -inf (reference format 2, runner/cells.py), never as an in-band number.
    `area` is kept for the callers; no area has an encoding of its own any more."""
    def one(x):
        if isinstance(x, (list, tuple)):
            return tuple(one(y) for y in x)
        return float(x)
    return [one(x) for x in values]


def weights(fx) -> list[float]:
    return fx.weights if fx.weighted else [1.0] * len(fx.src)


def negative_cycle(fx, directed: bool) -> bool:
    """Whether some cycle has a negative length, in exact arithmetic (Bellman and Ford's relaxation from
    every node at once). An undirected edge of negative length is one, walked along it and back."""
    arcs = [(a, b, Fraction(w)) for a, b, w in zip(fx.src, fx.tgt, weights(fx))]
    if all(w >= 0 for _, _, w in arcs):
        return False
    if not directed:
        return True
    d = [Fraction(0)] * fx.n
    for _ in range(fx.n):
        changed = False
        for a, b, w in arcs:
            if d[a] + w < d[b]:
                d[b] = d[a] + w
                changed = True
        if not changed:
            return False
    return True


def has_loops(fx) -> bool:
    return any(a == b for a, b in zip(fx.src, fx.tgt))


def loops_matter(e: dict, fx) -> bool:
    """True when the entry's loop convention (`loops: twice | ignore`)
    changes the answer on this fixture and a tool that counts an undirected
    loop once cannot reproduce it."""
    mode = e.get("loops", "once")
    if mode == "once" or not has_loops(fx):
        return False
    return mode == "ignore" or not fx.directed


def has_multi(fx) -> bool:
    seen = set()
    for a, b in zip(fx.src, fx.tgt):
        key = (a, b) if fx.directed else (min(a, b), max(a, b))
        if key in seen:
            return True
        seen.add(key)
    return False


def simple_edges(fx, *, loops: bool = False, keep: str | None = None,
                 undirected: bool = False) -> list[tuple[int, int, float]]:
    """Edges with parallel copies collapsed (undirected pairs as (min, max)).
    keep: the weight of a collapsed pair, min | max | sum of its copies'. Without it every
    edge has weight 1, for what asks only which pairs are joined: the weight of one copy, chosen
    by the order of the file, is no property of the network.
    undirected: also collapse the two directions of a directed pair."""
    out: dict[tuple[int, int], float] = {}
    for a, b, w in zip(fx.src, fx.tgt, weights(fx)):
        if a == b and not loops:
            continue
        key = (a, b) if fx.directed and not undirected else (min(a, b), max(a, b))
        if keep is None:
            out[key] = 1.0
        elif key not in out:
            out[key] = w
        elif keep == "min":
            out[key] = min(out[key], w)
        elif keep == "max":
            out[key] = max(out[key], w)
        elif keep == "sum":
            out[key] += w
    return [(a, b, w) for (a, b), w in out.items()]


def adjacency(fx, *, weighted: bool = False, loops: str = "once", simple: bool = False):
    """Dense adjacency as nested lists. Undirected edges fill both cells;
    loops: once (a loop adds 1 to A[v][v]), twice (adds 2 when undirected),
    ignore. simple: entries are 0/1 (weights ignored when not weighted)."""
    n = fx.n
    a = [[0.0] * n for _ in range(n)]
    for u, v, w in zip(fx.src, fx.tgt, weights(fx)):
        x = w if weighted else 1.0
        if u == v:
            if loops == "ignore":
                continue
            a[u][u] += x * (2 if loops == "twice" and not fx.directed else 1)
            continue
        a[u][v] += x
        if not fx.directed:
            a[v][u] += x
    if simple:
        a = [[(1.0 if x else 0.0) for x in row] for row in a]
    return a


def node_rule(rule: str, n: int) -> list[float]:
    """The deterministic node values the manifest names."""
    if rule == "mod3":
        return [float(v % 3) for v in range(n)]
    if rule == "mod2":
        return [float(v % 2) for v in range(n)]
    if rule == "mod3plus1":
        return [float(v % 3 + 1) for v in range(n)]
    if rule == "blocks3":
        return [float(3 * v // n) for v in range(n)]
    if rule == "num7":
        return [float(7 * v % 11) for v in range(n)]
    if rule == "num3":
        return [float(3 * v % 5) for v in range(n)]
    if rule == "id":
        return [float(v) for v in range(n)]
    raise ValueError(f"unknown node rule {rule!r}")


def groups_of(labels) -> list[list[int]]:
    out: dict = {}
    for v, c in enumerate(labels):
        out.setdefault(c, []).append(v)
    return list(out.values())


def cell_of(compute, *, raw: bool = False):
    """The `cell` of a unit (harness/unit.py) from a tool script's `compute(variant, spec, fx)`:
    the values as floats (NaN and infinities as they are), None where compute gives none, and
    unit.Refused where the tool raised on this input (reported by the loop, nothing written, so the
    comparison shows the cell as not run until the manifest records it as undefined). raw: the
    values exactly as compute returns them."""
    area_of = {}

    def cell(variant, spec, fx):
        if not area_of:
            area_of.update({k: a for a, entries in load_manifest_by_area().items() for k in entries})
        try:
            values = compute(variant, spec, fx)
        except (unit.Declined, unit.Refused):
            raise
        except Exception as exc:  # the tool rejected this input
            first = traceback.format_exception_only(type(exc), exc)[-1].strip()
            raise unit.Refused(first[:200]) from None
        if values is None or raw:
            return values
        return encode(area_of[variant], values)
    return cell
