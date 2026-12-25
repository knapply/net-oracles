"""The range a measure's definition gives (harness/value_ranges.tsv), read by every judge that excuses a
difference: a value outside it is wrong whatever a convention, a documented difference or a known key says.

A line is measure, low, high and why. An end is a number (inf where the definition bounds one end only) or an
expression in the size of the graph the value is of:

    n     nodes                     s     the sum of the |weights| (the edges, without weights)
    m     edges                     neg   the sum of the |weights| below 0
    net   |the sum of the weights|

An end whose size is not at hand, or that divides by 0, is open: 1/0**neg is 1 without a negative weight and open with one (0**0 is 1). SLACK is the rounding allowed at the ends;
nothing a wrong domain gives is that close.
"""
from __future__ import annotations

import math
import re
from functools import cache
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "harness" / "value_ranges.tsv"
HEADER = "measure\tlow\thigh\twhy"
SLACK = 1e-9


SYMBOLS = ("n", "m", "s", "neg", "net")
Range = tuple          # (low, high, why); an end is a float or the text of an expression


def _end(text: str):
    try:
        return float(text)
    except ValueError:
        names = set(re.findall(r"[a-z]+", text))
        if not names or names - set(SYMBOLS) or not re.fullmatch(r"[a-z0-9.+\-*/() ]+", text):
            raise ValueError(f"an end is a number or an expression in {', '.join(SYMBOLS)}: {text!r}") from None
        try:
            eval(text, {"__builtins__": {}}, dict.fromkeys(SYMBOLS, 2.0))   # parses
        except ZeroDivisionError:
            pass
        return text


def size_of(n: int, weights) -> dict:
    """The symbols of a graph of n nodes with these edge weights (1 each without weights)."""
    w = [float(x) for x in weights]
    return {"n": n, "m": len(w), "s": math.fsum(map(abs, w)), "neg": math.fsum(-x for x in w if x < 0),
            "net": abs(math.fsum(w))}


def at(rng, size: dict | None) -> tuple[float, float] | None:
    """(low, high) of a range on a graph of this size (None: no graph at hand, its expressions are open)."""
    if rng is None:
        return None
    out = []
    for end, open_ in zip(rng[:2], (-math.inf, math.inf)):
        if isinstance(end, str):
            try:
                end = float(eval(end, {"__builtins__": {}}, dict(size))) if size is not None else open_
            except (ZeroDivisionError, OverflowError):
                end = open_
        out.append(end)
    return out[0], out[1]


def load(path: Path = PATH) -> dict[str, Range]:
    out = {}
    for line in path.read_text().splitlines():
        if line.strip() and not line.startswith("#") and line != HEADER:
            k, lo, hi, why = line.split("\t")
            if k in out:
                raise ValueError(f"{path}: {k} is listed twice")
            lo, hi = _end(lo), _end(hi)
            if not why.strip() or isinstance(lo, float) and isinstance(hi, float) and not lo < hi:
                raise ValueError(f"{path}: {k} needs low < high and a reason")
            out[k] = (lo, hi, why)
    return out


@cache
def live() -> dict[str, Range]:
    """The committed ranges ({} where the file is absent, as in a copy without the harness)."""
    return load() if PATH.exists() else {}


def outside(rng, values, size: dict | None = None) -> list[float]:
    """The finite values outside the range on a graph of this size, none where the measure has no range."""
    ends = at(rng, size)
    if ends is None:
        return []
    slack = [SLACK * max(1.0, abs(e)) if math.isfinite(e) else 0.0 for e in ends]
    return [x for x in values if isinstance(x, (int, float)) and math.isfinite(x)
            and not ends[0] - slack[0] <= x <= ends[1] + slack[1]]


def of(measure: str, n: int, weights) -> tuple[float, float] | None:
    """(low, high) of a measure on a graph of n nodes with these edge weights, None where it has no range."""
    rng = live().get(measure)
    return None if rng is None else at(rng, size_of(n, weights))


def file_weights(path) -> list[float]:
    """The edge weights of an edges.csv (1 each without weights, or where the cell is empty)."""
    head, *lines = Path(path).read_text().splitlines() or [""]
    col = head.split(",").index("weight") if "weight" in head.split(",") else None
    cells = [ln.split(",") for ln in lines if ln.strip()]
    return [1.0 if col is None or col >= len(f) or f[col] in ("", "NA") else float(f[col]) for f in cells]
