"""What the two tools that answer gm_fiedler's vector are given and how their answer is written: the
entry's reading of the network and its sign rule (networkit_oracle.py, sknetwork_oracle.py)."""

from __future__ import annotations

from tool_common import weights


def fiedler_edges(fx, weighted: bool = False) -> list[tuple[int, int, float]]:
    """The network gm_fiedler reads: directions and loops left out, the edges between two nodes
    (of either direction) as one of their number, or of the sum of their absolute weights."""
    out: dict[tuple[int, int], float] = {}
    for a, b, w in zip(fx.src, fx.tgt, weights(fx)):
        if a != b:
            key = (min(a, b), max(a, b))
            out[key] = out.get(key, 0.0) + (abs(w) if weighted else 1.0)
    return [(a, b, w) for (a, b), w in sorted(out.items())]


def fiedler_sign(v) -> list[float]:
    """The unit vector with its first entry above 1e-9 of the largest negative: the sign gm_fiedler
    gives a vector that is defined up to sign."""
    size = sum(x * x for x in v) ** 0.5
    top = max(abs(x) for x in v)
    first = next(x for x in v if abs(x) > 1e-9 * top)
    return [float(-x if first > 0 else x) / size for x in v]
