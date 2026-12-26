"""Eigenvector centrality (Bonacich 1972) where the leading eigenvalue is repeated.

The centrality is the eigenvector x = A x / lambda of the largest eigenvalue lambda of the weight matrix A. On a
connected network with positive weights lambda is simple (Perron-Frobenius). With negative weights, or where two
components reach the same lambda, it can be repeated: then every vector of its eigenspace satisfies the equation, and
the one a tool returns is set by where its iteration starts. The triangle with weights 1, 1 and -1 has the eigenvalues
1, 1 and -2, and (2, 1, 1) and (1, 1, 0), at length 1, are both answers.

`of_graph` says so only where it is certain: A is symmetric (an undirected network) and its entries are exact fractions,
and the characteristic polynomial has exactly one root above a point between the leading eigenvalues and the next one
(Sturm's theorem, runner/hits_spectrum.py) while two or more eigenvalues lie there. A gap however small is no
repetition. Not decided, and compared as any other value: a directed network, one of more than MAX_NODES nodes, and one
whose eigenspace double precision does not fix to DETERMINED.

`check` accepts a vector exactly when it lies in the eigenspace, element by element within the entry's tolerance and the
error of the computed space, has length 1 and a sum that is not negative (the entry's sign), and no negative element
where no weight is negative. A side that stops a power iteration is allowed what its stopping rule leaves: a residual r
puts a unit vector at most r / (lambda - next) from the space (Davis and Kahan 1970).
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
from fractions import Fraction

KIND = "eigenvector"
MAX_NODES = 60                    # the characteristic polynomial in fractions takes seconds beyond
DETERMINED = 1e-5                 # as runner/hits_spectrum.py
EPS = 2.0 ** -52


@dataclasses.dataclass
class Space:
    n: int
    value: float                  # the leading eigenvalue
    next: float                   # the largest one below it, -inf where there is none
    size: float                   # the largest eigenvalue in size
    count: int                    # how often the leading one is repeated
    basis: object                 # n x count, orthonormal
    negative: bool                # whether A has a negative element

    def summary(self) -> str:
        return f"the leading eigenvalue {self.value:.6g} is repeated {self.count} times"

    def gap(self) -> float:
        return self.value - self.next


def of_graph(params: dict, n: int, edges, weights, directed: bool) -> Space | None:
    """The eigenspace of the leading eigenvalue where that is positive and repeated, else None."""
    from runner import hits_spectrum as h
    if directed or not 1 < n <= MAX_NODES or params.get("loops", "twice") not in ("twice", "once", "ignore"):
        return None
    import numpy as np
    loop = {"twice": 2, "once": 1, "ignore": 0}[params.get("loops", "twice")]
    a = [[Fraction(0)] * n for _ in range(n)]
    for i, (u, v) in enumerate(edges):
        w = Fraction(weights[i]) if weights is not None and params.get("weighted") else Fraction(1)
        if u == v:
            a[u][u] += loop * w
        else:
            a[u][v] += w
            a[v][u] += w
    vals, vecs = np.linalg.eigh(np.array([[float(x) for x in row] for row in a]))
    size, top = float(abs(vals).max()), float(vals[-1])
    near = [i for i, x in enumerate(vals) if top - x <= 4 * n * EPS * size]
    if top <= 4 * n * EPS * size or len(near) < 2:
        return None
    rest = float(vals[near[0] - 1]) if near[0] else -math.inf
    if math.isfinite(rest) and 2 * n * EPS * size / (top - rest) > DETERMINED:
        return None
    between = Fraction((top + rest) / 2 if math.isfinite(rest) else top - 1)
    if h._sign_changes_above(h._charpoly(a), between) != 1:
        return None
    return Space(n, top, rest, size, len(near), vecs[:, near], any(x < 0 for row in a for x in row))


def left_by(space: Space, power_tol: float | None) -> float:
    """How far from the space a unit vector may lie whose iteration x -> (A + I) x stops at a step below n power_tol
    (fuzz/compare.py _eigen_bound), 0 for a side without that rule."""
    if power_tol is None or not math.isfinite(space.gap()):
        return 0.0
    return (space.size + 1) * space.n * power_tol / space.gap()


def check(space: Space, params: dict, values, rel: float, abs_: float, left: float = 0.0) -> tuple[bool, str]:
    """(True, "") when `values` is a vector of the eigenspace of length 1 with the entry's sign."""
    import numpy as np
    if params.get("scale") != "unit":
        raise ValueError("the eigenspace is judged at length 1 only")
    flat = [v[0] if isinstance(v, tuple) and len(v) == 1 else v for v in values]
    if len(flat) != space.n or any(isinstance(v, tuple) for v in flat):
        return False, "not one value a node"
    x = np.asarray([float(v) for v in flat])
    if not np.isfinite(x).all():
        return False, "not a number, where eigenvectors exist"
    if left > DETERMINED:
        return False, f"the stopping rule leaves {left:.3g}, too much to judge"
    norm = float(np.linalg.norm(x))
    error = 2 * space.n * EPS * space.size / space.gap() if math.isfinite(space.gap()) else 0.0
    room = (2 * error + space.n * EPS + left) * norm
    y = space.basis @ (space.basis.T @ x)
    allow = abs_ + rel * np.maximum(abs(x), abs(y)) + room
    off = abs(x - y) - allow
    if (off > 0).any():
        i = int(np.argmax(off))
        return False, f"index {i}: {x[i]!r} lies off the eigenspace (nearest vector {y[i]!r}, allowed {allow[i]:.3g})"
    if abs(norm - 1) > math.sqrt(space.n) * abs_ + rel + room:
        return False, f"length {norm!r}, the entry scales to 1"
    if float(x.sum()) < -float(allow.sum()):
        return False, "the sum is negative; the entry's sign makes it positive"
    if not space.negative and (x < -allow).any():
        return False, "a negative element, where no weight is negative"
    return True, ""


_CACHE: dict = {}


def not_unique(params: dict, fixture_dir) -> Space | None:
    """of_graph of a fixture directory (meta.json, edges.csv)."""
    from runner import hits_spectrum
    key = (str(fixture_dir), json.dumps(params, sort_keys=True))
    if key not in _CACHE:
        with open(os.path.join(fixture_dir, "meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
        edges, weights = hits_spectrum.read_edges_csv(os.path.join(fixture_dir, "edges.csv"))
        _CACHE[key] = of_graph(params, int(meta["n"]), edges, weights, bool(meta["directed"]))
    return _CACHE[key]
