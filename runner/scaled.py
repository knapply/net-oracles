"""The absolute part of a tolerance where the values go with the weights.

A tolerance is `abs + rel * |x|`. The absolute part has a size of its own: 1e-9 is nothing beside a distance of 5, and
everything beside one of 2e-10, so on light weights a wrong answer passed. The manifest says of such an entry how its
numbers go with the weights:

    scaled: 1                every number: the weights times c give the numbers times c
    scaled: -1               every number, times 1/c (a closeness, or a distance over strengths)
    scaled: [0, 0, 1]        by place, over and over: two nodes and the weight of their edge
    scaled: [1, 0, ...]      the last word `...` repeats the number before it to the end: a length, then a tour
    scaled: eigenvalues      k eigenvalues, k flags and k vectors, k as in the entry's `count`: only the eigenvalues go with them

The absolute part of a row is then its number in the manifest times the size of the reference's own values: the
largest finite |x| among the numbers that go with the weights in one way, and the smallest such size where they go in several
ways. It is never more than the number in the manifest: heavy weights widen nothing, and the numbers that do not go
with the weights (counts, nodes, vectors of length 1) keep at least their bound.

Whose values: where a candidate is judged the reference's alone, so its answer has no say in the bound it is held to. Where two
tools are compared (triage, agreement, large networks) neither is the reference, and each side's part takes the size of that
side's own values before the two parts are added. A side far too large brings back at most its own unscaled part, never more
than the bound there was, and otherwise the parts are in proportion to the two sides' values.

Where all those numbers are 0 (or none is finite) the values have no size. The weights give one: the largest |w| ** p over
the edges with a weight other than 0. They also give it for a large network's answer of which only a digest is kept, where the
numbers go with the weights in several ways: a digest does not keep the places. Without such an edge everything is 0, exactly, and there is no size to go by: 1.

A zero against a number. A size made from the heaviest weight says nothing of a number made of the lightest: beside a tie of
5 a distance of 1e-13 lies within the bound, and a side that writes 0 for it would pass. So where one of two sides is exactly 0
and the other is not, they are one value only while the number is smaller than any one tie gives (`least`) or no more than the
rounding of the heaviest tie leaves (32 units in the last place); the size of the values has no say in it. That a difference
of two sums comes out as 1e-16 where the other side has 0 stays within it. An eigenvalue is found, not summed, and a 0 among
eigenvalues is held to the bound alone. This is asked wherever two tools meet on a network of any weights (fuzz/triage.py, the published fuzz
packs, the large networks); no network of harness/fixtures has a tie light enough for the case (test_scaled_entries.py).

The size is that of the reference, never of the answer that is judged: a wrong answer cannot widen its own bound.
scripts/scaled_entries.py runs every definition on weights and on the weights / 4096, and holds each `scaled` to what it finds."""
from __future__ import annotations

import math

WORDS = ("eigenvalues",)


def problem(said) -> str | None:
    """Why `said` is no way to write `scaled`, or None."""
    power = lambda p: isinstance(p, int) and not isinstance(p, bool) and -4 <= p <= 4
    if power(said) and said or said in WORDS and isinstance(said, str):
        return None
    if isinstance(said, list) and said:
        body = said[:-1] if said[-1] == "..." else said
        if body and all(map(power, body)) and any(body):
            return None
    return f"{said!r} is neither a power of the weights other than 0, nor a list of powers by place, nor one of {', '.join(WORDS)}"


def powers(spec: dict, m: int) -> list[int]:
    """The power of the weights that each of the m numbers of an answer goes with."""
    said = spec["scaled"]
    if isinstance(said, int):
        return [said] * m
    if said == "eigenvalues":
        k = int(spec["params"]["count"])            # k values, k flags, k vectors of n: m = k (2 + n), and k = n where n is less
        if k and (m % k or m // k - 2 < k):
            k = next((n for n in range(1, k) if n * (2 + n) == m), 0)
        return [1] * min(k, m) + [0] * (m - min(k, m))
    if said[-1] == "...":
        return (said[:-1] + [said[-2]] * m)[:m]
    return [said[i % len(said)] for i in range(m)]


def numbers(values) -> list[float]:
    """The numbers of an answer in their order: a flat vector (runner.references.flatten, whose lengths of groups go), or lines."""
    values = list(values)
    if len(values) >= 2 and values[0] == -math.inf and not any(isinstance(v, (tuple, list)) for v in values):
        from runner import objects
        try:
            values = objects.lines_of(values)
        except objects.ObjectError:
            pass                                    # -inf is the first value of a plain vector
    out = []
    for v in values:
        out += [x if isinstance(x, (int, float)) else math.nan for x in (v if isinstance(v, (tuple, list)) else (v,))]
    return out


def of_weights(p: int, weights) -> float:
    """The size that a network's weights give a number that goes with their power p."""
    ws = [abs(float(w)) for w in weights if w and math.isfinite(w)]
    return max((w ** p for w in ws), default=1.0)


def size(spec: dict, values, weights) -> float:
    """What the absolute part of a tolerance of the entry is taken times, for a reference with these values: 1 where the entry
    does not say `scaled`. `weights`: the weights of the network, or a function that gives them."""
    if not spec.get("scaled"):
        return 1.0
    if isinstance(values, dict):                # the digest of a large network's answer (runner.sized.summarize)
        plain = isinstance(spec["scaled"], int) and values.get("min") is not None
        values = [values["min"], values["max"]] if plain else None      # it does not say which number stood at which place
    xs = numbers(values) if values is not None else []
    top: dict[int, float] = {}
    for x, p in zip(xs, powers(spec, len(xs))):
        if p:
            top[p] = max(top.get(p, 0.0), abs(x) if math.isfinite(x) else 0.0)
    if not top:
        said = spec["scaled"]
        top = dict.fromkeys({said} if isinstance(said, int) else {1} if isinstance(said, str) else {p for p in said if p and p != "..."}, 0.0)
    if not all(top.values()):
        ws = weights() if callable(weights) else weights
        top = {p: t or of_weights(p, ws or ()) for p, t in top.items()}
    return min(1.0, *top.values())


ROUNDING = 32 * 2.0 ** -52


def least(spec: dict, weights) -> dict[int, float]:
    """{power: the smallest number that is no rounding} of a network's weights: that of its lightest tie, or what the rounding of the
    heaviest leaves where that is more. {} where no tie has a weight other than 0, and for eigenvalues."""
    said = spec.get("scaled")
    ws = [abs(float(w)) for w in weights if w and math.isfinite(w)] if said and not isinstance(said, str) else []
    out = {}
    for p in {said} if isinstance(said, int) else {p for p in said if p and p != "..."} if ws else ():
        given = [w ** p for w in ws]
        if given:
            out[p] = max(min(given), ROUNDING * max(given))
    return out


def zero_apart(spec: dict, a, b, floor: dict) -> str:
    """The first place where one of two answers is exactly 0 and the other a number that the ties give (`least`), "" without one.
    Lines are taken in their order for an entry compared by place, else sorted."""
    if not floor or a is None or b is None:
        return ""
    x, y = ((list(v) if spec.get("compare", "values") in ("values", "ge", "le") else sorted(v, key=repr)) for v in (a, b))
    x, y = numbers(x), numbers(y)
    if len(x) != len(y):
        return ""
    for i, (p, u, v) in enumerate(zip(powers(spec, len(x)), x, y)):
        if p and (u == 0) != (v == 0) and u == u and v == v and max(abs(u), abs(v)) >= floor.get(p, math.inf):
            return f"number {i}: {u!r} against {v!r}, 0 beside what a tie of this network gives (from {floor[p]:.3g})"
    return ""


def settled(spec: dict, values: dict, weights) -> dict:
    """The entry with the bounds that hold on one network: each side's `tolerance` and `precision` with their absolute part times
    the size of that side's own values (`values`: {side: its values}), and `least` for a zero against a number (zero_apart). The entry's own bound, for what no side states, takes the
    definition's values, else the smallest size of a side."""
    if not spec.get("scaled"):
        return spec
    by = {o: size(spec, v, weights) for o, v in values.items() if isinstance(v, list)}
    own = by.get("definition", min(by.values(), default=1.0))
    out = dict(spec, tolerance=times(spec.get("tolerance"), own), oracles={}, least=least(spec, weights() if callable(weights) else weights or ()))
    for o, block in spec["oracles"].items():
        block, s = dict(block or {}), by.get(o, own)
        block["tolerance"] = times(block.get("tolerance", spec.get("tolerance")), s)
        if isinstance(block.get("precision"), dict):
            block["precision"] = times(block["precision"], s)
        out["oracles"][o] = block
    return out


def times(tol, s: float) -> dict:
    """A bound {abs, rel} with its absolute part times s."""
    return dict(tol or {}, abs=float((tol or {}).get("abs", 0)) * s)
