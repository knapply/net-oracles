"""Comparison of two value files under the manifest's rules, shared by the
tool-against-tool triage (fuzz/triage.py) and the replay of a candidate
against a fuzz pack (scripts/fuzzpack.py replay).

Modes (manifest `compare`):

    values     as given (node-aligned vectors, scalars as one-element lists)
    sorted     order does not matter
    partition  group labels are arbitrary: relabelled by first appearance
    sets       a collection of groups: order within and between groups does not matter
    ge, le     a bound: the subject must be at least (ge) or at most (le) the
               oracle's value, within tolerance (heuristic optimizers)

NaN matches NaN only; equal infinities match. A tolerance admits
|a - b| <= abs + rel * max(|a|, |b|).
"""
from __future__ import annotations

import os
from pathlib import Path

BOUNDS = ("ge", "le")


def read_values(path: Path | str):
    """Numbers, or tuples of numbers for lines holding several values; None when
    the file does not exist. `NA` is NaN; an empty line is an empty group."""
    if not os.path.exists(path):
        return None
    out = []
    with open(path) as fh:
        next(fh, None)
        for line in fh:
            parts = ["nan" if x == "NA" else x for x in line.split()]
            if not parts:
                out.append(())
            elif len(parts) == 1:
                out.append(float(parts[0]))
            else:
                out.append(tuple(float(x) for x in parts))
    return out


def close(a: float, b: float, rel: float, abs_: float) -> bool:
    if a != a or b != b:
        return a != a and b != b
    if a == b:
        return True
    return abs(a - b) <= abs_ + rel * max(abs(a), abs(b))


def canonical(values, mode: str):
    if mode in ("values", "ge", "le"):
        return list(values)
    if mode == "sorted":
        return sorted(values)
    if mode == "partition":
        seen: dict = {}
        return [float(seen.setdefault(v, len(seen))) for v in values]
    if mode == "sets":
        groups = [v if isinstance(v, tuple) else (v,) for v in values]
        return sorted(tuple(sorted(g)) for g in groups)
    raise ValueError(f"unknown comparison mode {mode!r}")


def agree(ours, theirs, rel: float, abs_: float, mode: str = "values") -> bool:
    if len(ours) != len(theirs):
        return False
    if mode in BOUNDS:
        for a, b in zip(ours, theirs):
            if a != a or b != b:
                if not (a != a and b != b):
                    return False
                continue
            slack = abs_ + rel * max(abs(a), abs(b))
            if (mode == "ge" and a < b - slack) or (mode == "le" and a > b + slack):
                return False
        return True
    for a, b in zip(ours, theirs):
        if isinstance(a, tuple) or isinstance(b, tuple):
            a = a if isinstance(a, tuple) else (a,)
            b = b if isinstance(b, tuple) else (b,)
            if len(a) != len(b) or not all(close(x, y, rel, abs_) for x, y in zip(a, b)):
                return False
        elif not close(a, b, rel, abs_):
            return False
    return True


def uniform(values, mode: str):
    """A value file cannot tell a one-element group from a number: in the
    order-free modes a list that mixes tuples and numbers takes the numbers
    as one-element groups."""
    if mode in ("sorted", "sets") and any(isinstance(v, tuple) for v in values):
        return [v if isinstance(v, tuple) else (v,) for v in values]
    return values


def tolerance(spec: dict, ospec: dict) -> tuple[float, float]:
    """(rel, abs) of an oracle: its own tolerance, else the entry's."""
    t = ospec.get("tolerance") if "tolerance" in ospec else spec.get("tolerance") or {}
    t = t or {}
    return float(t.get("rel", 0)), float(t.get("abs", 0))


def undefined(ospec: dict, graph: str, tags: set[str]) -> bool:
    return (graph in ospec.get("undefined_on", []) or bool(tags & set(ospec.get("undefined_when", [])))
            or ("only_on" in ospec and graph not in ospec["only_on"]))


def documented(ospec: dict, graph: str, tags: set[str]) -> bool:
    return (graph in ospec.get("differs_on", []) or graph in ospec.get("pending_on", [])
            or bool(tags & set(ospec.get("differs_when", []))))


def first_difference(o, t, rel, abs_, a_name: str, b_name: str) -> str:
    if len(o) != len(t):
        return f"length {len(o)} vs {len(t)}"
    for i, (x, y) in enumerate(zip(o, t)):
        if not agree([x], [y], rel, abs_):
            return f"index {i}: {a_name} {x!r}, {b_name} {y!r}"[:300]
    return ""


def compare(a, b, mode: str, rel: float, abs_: float, partial_a: bool = False, partial_b: bool = False,
            names: tuple[str, str] = ("a", "b")) -> tuple[bool, str]:
    """(agree, detail) of the values a and b under mode and tolerance; a side
    marked partial is compared only where it has a value (not NaN)."""
    base = "values" if mode in BOUNDS else mode
    a, b = uniform(a, base), uniform(b, base)
    try:
        o, t = canonical(a, base), canonical(b, base)
    except TypeError as e:
        return False, f"uncomparable: {e}"[:300]
    if (partial_a or partial_b) and base == "values" and len(o) == len(t):
        keep = [i for i in range(len(o))
                if (not partial_a or o[i] == o[i]) and (not partial_b or t[i] == t[i])]
        o, t = [o[i] for i in keep], [t[i] for i in keep]
    try:
        ok = agree(o, t, rel, abs_, mode)
    except TypeError as e:
        return False, f"uncomparable: {e}"[:300]
    return ok, "" if ok else first_difference(o, t, rel, abs_, *names)
