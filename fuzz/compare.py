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
    distribution  a seed sample, one line per seed (`quality groups`): two correct tools draw
               different seeds, so two samples are judged by the law of each column, never value
               by value: the two tests of the randomized lane's layer (c) per column
               (runner.layers.two_sample, on values rounded to layers.STAT_DIGITS), Holm at
               alpha 0.001, the rule scripts/agreement.py compare_distribution applies
               (harness/randomized.md)

NaN matches NaN only, NA (no value) NA only; an infinity matches only the same infinity. A tolerance admits
|a - b| <= abs + rel * max(|a|, |b|).

Entries between components (manifest `between_components: exp`, an undirected entry compared by
values whose row i, element j is the value of the pair i, j: communicability). exp(A) of a
graph's adjacency is block diagonal over its connected components, so the entry of two nodes in
different components is exactly 0. In double precision the tools' values there are not 0 but
rounding of the whole matrix: an eigendecomposition A = V diag(w) V^T (NetworkX; netrankr's
values carry the same noise) computes exp(A)_ij = sum_k V_ik V_jk exp(w_k), and the backward
error of the symmetric eigensolver, a perturbation of A of norm c(n) eps ||A||_2, moves every
entry of the result by up to about (c(n) + lambda) eps exp(lambda), lambda = lambda_max(A) =
||A||_2 and exp(lambda) = ||exp(A)||_2: the first term from the rotation of the eigenvectors, the
second from exp(w + dw) = exp(w)(1 + dw), dw <= eps lambda. The absolute error of an entry that
is exactly 0 is therefore bounded by the rounding scale of the whole matrix, not by any absolute
tolerance fixed in advance (exp(A) grows as exp(lambda_max)). Such an entry is judged
against its exact value 0 on each side: |x| <= (n + lambda_ub) eps exp(lambda_ub), with c(n)
taken as n (the worst case of Householder tridiagonalization) and lambda_ub an upper bound of
lambda_max from the graph alone (Collatz-Wielandt, components_and_scale), never from the values
judged. Measured: at most 0.23 eps exp(lambda) in NetworkX over 60 random graphs of 20 to 700
nodes with several components, 0.08 eps exp(lambda) in NetworkX and netrankr on m000_isolates of
fuzz seed 20261218303 (108 nodes): the bound is two to three orders above the noise and, there,
1e-12 of the largest entry. scipy's expm of the whole matrix leaves those entries exactly 0 (its
products keep the blocks). Every other entry, the diagonal of 1 at an isolated node included, is
compared elementwise under the tolerance as before.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parents[1]))
from runner import cells  # noqa: E402

BOUNDS = ("ge", "le")
LAW_ALPHA = 0.001     # every compare: distribution entry's randomized.alpha (harness/randomized.md)
EPS = 2.0 ** -52
BETWEEN_COMPONENTS = ("exp",)


def read_values(path: Path | str):
    """Numbers, or tuples of numbers for lines holding several values; None when
    the file does not exist; () for an empty line. Read by runner/cells.py (the
    one parser) in the current reference format: nan, inf, -inf and NA (no value)."""
    if not os.path.exists(path):
        return None
    with open(path) as fh:
        return cells.parse_text(fh.read())


def components_and_scale(n: int, edges, iterations: int = 300) -> tuple[list[int], float] | None:
    """(component label of each node, bound) for a graph of n nodes and undirected edges (pairs
    of node indices; parallel edges count once, a loop as 1 on the diagonal, the largest reading
    of the entry's sides), or None when it has fewer than two components. bound = (n + lam)
    eps exp(lam), lam an upper bound of the largest eigenvalue of the 0/1 adjacency A: power
    iteration on A + I (aperiodic), whose Collatz-Wielandt ratios max_i ((A + I)x)_i / x_i bound
    lambda_max + 1 from above for every positive x, so lam is an upper bound at every step and
    only its tightness depends on the number of steps (it stops once within 1e-3 of the lower
    bound, the largest over components of the least ratio in the component). inf when exp(lam)
    overflows (the entries overflow too)."""
    if n < 2:
        return None
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    nbrs: list[set[int]] = [set() for _ in range(n)]
    for a, b in edges:
        a, b = int(a), int(b)
        nbrs[a].add(b)
        nbrs[b].add(a)
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    roots: dict[int, int] = {}
    labels = [roots.setdefault(find(v), len(roots)) for v in range(n)]
    if len(roots) < 2:
        return None
    adj = [sorted(s) for s in nbrs]
    x = [1.0] * n
    ub, lb = math.inf, 0.0
    for _ in range(iterations):
        y = [x[i] + sum(x[j] for j in adj[i]) for i in range(n)]
        r = [y[i] / x[i] for i in range(n)]
        ub = min(ub, max(r) - 1.0)
        least: dict[int, float] = {}
        for i in range(n):
            least[labels[i]] = min(least.get(labels[i], math.inf), r[i])
        lb = max(lb, max(least.values()) - 1.0)
        if ub - lb <= 1e-3:
            break
        top = max(y)
        x = [v / top if v / top > 1e-300 else 1e-300 for v in y]
    try:
        scale = math.exp(ub)
    except OverflowError:
        scale = math.inf
    return labels, (n + ub) * EPS * scale


SOLVE_BOUNDS = ("bonacich",)
# A solve bound is used only where it still leaves digits: at most 1e-6 of the vector's norm.
SOLVE_BOUND_MAX = 1e-6


def solve_bound(kind: str, n: int, edges, directed: bool, beta: float) -> float | None:
    """An a priori bound, from the graph alone, on how far one double-precision tool's value of an
    element of a Bonacich power vector may lie from the exact value (known key field
    `solve_bound`; fuzz.md, H16). None when the graph leaves no such bound (I - beta A singular
    to working precision, or a bound over SOLVE_BOUND_MAX of the norm: no digits left to judge).

    The vector is c = s x with x the solution of (I - beta A) x = A 1 and s the scale that gives
    ||c||_2 = sqrt(n) (igraph's power_centrality, and the definition oracle with it). A backward
    stable solve (LU with partial pivoting) returns x^ with ||x^ - x|| <= c(n) kappa eps ||x||,
    kappa = sigma_max / sigma_min of I - beta A (2-norm), c(n) taken as n as in the bound of
    `between_components` above. Scaling x^ to norm sqrt(n) at most doubles that relative error
    and rounds once per element (n eps more), so every element of each side lies within
    (2 n kappa + n) eps sqrt(n) of the exact one, and two sides within twice that. The singular
    values come from numpy's SVD, whose absolute error is about n eps sigma_max: sigma_min is
    taken that much lower, never from the values judged (numpy, pinned in packs/requirements.txt
    with the version of runner/requirements.txt). A computes with the arcs as given,
    parallel arcs counted, loops left out (the entry's loops: ignore); where a graph has
    parallel arcs, the 0/1 reading is bounded as well and the larger bound kept."""
    if kind not in SOLVE_BOUNDS:
        raise ValueError(f"unknown solve_bound {kind!r}")
    if n < 1:
        return None
    import numpy as np
    counted = np.zeros((n, n))
    for a, b in edges:
        a, b = int(a), int(b)
        if a == b:
            continue
        counted[a, b] += 1.0
        if not directed:
            counted[b, a] += 1.0
    readings = [counted] + ([np.minimum(counted, 1.0)] if counted.max(initial=0.0) > 1.0 else [])
    bound = 0.0
    for adj in readings:
        s = np.linalg.svd(np.eye(n) - beta * adj, compute_uv=False)
        low = s[-1] - n * EPS * s[0]
        if not low > 0:
            return None
        bound = max(bound, (2 * n * (s[0] / low) + n) * EPS * math.sqrt(n))
    return bound if bound <= SOLVE_BOUND_MAX * math.sqrt(n) else None


def near_zero(x, bound: float) -> bool:
    """x is a number within bound of the exact value 0 (not NaN, NA or an infinity)."""
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and abs(x) <= bound


def close(a: float, b: float, rel: float, abs_: float) -> bool:
    if a != a or b != b:                  # NaN matches NaN only, NA (no value) NA only
        return a != a and b != b and cells.is_na(a) == cells.is_na(b)
    if a == b:                            # also inf == inf
        return True
    if math.isinf(a) or math.isinf(b):    # an infinity matches only itself (a relative
        return False                      # tolerance of an infinity is infinite)
    return abs(a - b) <= abs_ + rel * max(abs(a), abs(b))


def _key(x):
    """Numbers in order, then NaN, then NA (sorted() is not a total order with NaN in it)."""
    return ((2, 0.0) if cells.is_na(x) else (1, 0.0)) if x != x else (0, x)


def _gkey(g):
    return tuple(_key(x) for x in g) if isinstance(g, tuple) else (_key(g),)


def canonical(values, mode: str):
    if mode in ("values", "ge", "le"):
        return list(values)
    if mode == "sorted":
        return sorted(values, key=_key)
    if mode == "distribution":
        return sorted((v if isinstance(v, tuple) else (v,) for v in values), key=_gkey)
    if mode == "partition":
        seen: dict = {}
        # a NaN or NA label is no label: kept as it is (it matches only the same non-number)
        return [v if v != v else float(seen.setdefault(v, len(seen))) for v in values]
    if mode == "sets":
        groups = [v if isinstance(v, tuple) else (v,) for v in values]
        return sorted((tuple(sorted(g, key=_key)) for g in groups), key=_gkey)
    raise ValueError(f"unknown comparison mode {mode!r}")


def agree(ours, theirs, rel: float, abs_: float, mode: str = "values", between=None) -> bool:
    """`between`: (labels, bound) of components_and_scale, for an entry of mode values whose row
    i, element j is the pair i, j: an element of two nodes in different components agrees when
    both sides are within bound of 0, every other element as without it."""
    if len(ours) != len(theirs):
        return False
    if between is not None and mode == "values":
        return all(row_agrees(i, a, b, rel, abs_, between) for i, (a, b) in enumerate(zip(ours, theirs)))
    if mode in BOUNDS:
        for a, b in zip(ours, theirs):
            if a != a or b != b:
                if not close(a, b, rel, abs_):
                    return False
                continue
            slack = abs_ if math.isinf(a) or math.isinf(b) else abs_ + rel * max(abs(a), abs(b))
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


def row_agrees(i: int, a, b, rel: float, abs_: float, between) -> bool:
    labels, bound = between
    a = a if isinstance(a, tuple) else (a,)
    b = b if isinstance(b, tuple) else (b,)
    if len(a) != len(b) or len(a) != len(labels) or i >= len(labels):
        return False
    return all((near_zero(x, bound) and near_zero(y, bound)) if labels[i] != labels[j] else close(x, y, rel, abs_)
               for j, (x, y) in enumerate(zip(a, b)))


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


def between_of(spec: dict, n: int, edges, directed: bool):
    """components_and_scale of the graph when the entry declares `between_components` (an
    undirected graph), else None."""
    kind = spec.get("between_components")
    if kind is None or directed:
        return None
    if kind not in BETWEEN_COMPONENTS:
        raise ValueError(f"unknown between_components {kind!r}")
    return components_and_scale(n, edges)


def subspace_of(spec: dict, n: int, edges, directed: bool, params: dict | None = None):
    """The graph's runner.hits_spectrum Spectrum when the entry declares `uniqueness` and the value is
    not unique on this graph (its leading singular value is repeated, or tied within double
    precision), else None. `params` overrides the entry's (an oracle's own `convention`)."""
    kind = spec.get("uniqueness")
    if kind is None:
        return None
    from runner import hits_spectrum
    if kind not in hits_spectrum.KINDS:
        raise ValueError(f"unknown uniqueness {kind!r}")
    sp = hits_spectrum.spectrum_of(n, directed, list(edges), dict(spec.get("params") or {}, **(params or {})))
    return sp if sp.cls in ("not_unique", "unresolved") else None


def subspace_valid(spec: dict, ospec: dict, sp, values) -> tuple[bool, str]:
    """(True, "") when an oracle's values on a graph whose value is not unique (subspace_of) are a
    valid vector of the oracle's convention: in the leading singular subspace, nonnegative, with its
    scale, within the oracle's tolerance (runner.hits_spectrum.subspace_check)."""
    from runner import hits_spectrum
    params = dict(spec.get("params") or {}, **(ospec.get("convention") or {}))
    rel, abs_ = tolerance(spec, ospec)
    flat = [v[0] if isinstance(v, tuple) and len(v) == 1 else v for v in values]
    if any(isinstance(v, tuple) for v in flat):
        return False, "not a vector"
    return hits_spectrum.subspace_check(sp, flat, params["which"], params["scale"], rel, abs_)


def read_edges(text: str) -> list[tuple[int, int]]:
    """(from, to) of an edges.csv (header from,to[,weight])."""
    lines = text.splitlines()[1:]
    return [(int(f[0]), int(f[1])) for f in (ln.split(",") for ln in lines if ln.strip())]


def undefined(ospec: dict, graph: str, tags: set[str]) -> bool:
    return (graph in ospec.get("undefined_on", []) or bool(tags & set(ospec.get("undefined_when", [])))
            or ("only_on" in ospec and graph not in ospec["only_on"]))


def documented(ospec: dict, graph: str, tags: set[str]) -> bool:
    return (graph in ospec.get("differs_on", []) or graph in ospec.get("pending_on", [])
            or bool(tags & set(ospec.get("differs_when", []))))


def first_difference(o, t, rel, abs_, a_name: str, b_name: str, between=None) -> str:
    if len(o) != len(t):
        return f"length {len(o)} vs {len(t)}"
    for i, (x, y) in enumerate(zip(o, t)):
        if between is not None:
            if not row_agrees(i, x, y, rel, abs_, between):
                xs, ys = (v if isinstance(v, tuple) else (v,) for v in (x, y))
                labels, bound = between
                for j, (p, q) in enumerate(zip(xs, ys)):
                    cross = j < len(labels) and i < len(labels) and labels[i] != labels[j]
                    if cross and not (near_zero(p, bound) and near_zero(q, bound)):
                        return (f"index {i}, {j} (between components, exactly 0; bound {bound:.3g}): "
                                f"{a_name} {p!r}, {b_name} {q!r}")[:300]
                    if not cross and not close(p, q, rel, abs_):
                        return f"index {i}, {j}: {a_name} {p!r}, {b_name} {q!r}"[:300]
                return f"index {i}: {a_name} {x!r}, {b_name} {y!r}"[:300]
            continue
        if not agree([x], [y], rel, abs_):
            return f"index {i}: {a_name} {x!r}, {b_name} {y!r}"[:300]
    return ""


def same_law(a, b, alpha: float = LAW_ALPHA) -> tuple[bool, str]:
    """(agree, detail) of two seed samples: per column, the two tests of layer (c)
    (runner.layers.two_sample) on values rounded as the randomized lane rounds them, Holm over all
    tests at alpha. Equal values are no requirement."""
    from runner import layers
    rows_a = [v if isinstance(v, tuple) else (v,) for v in (a or [])]
    rows_b = [v if isinstance(v, tuple) else (v,) for v in (b or [])]
    if not rows_a or not rows_b:
        return (not rows_a and not rows_b), "" if not rows_a and not rows_b else \
            f"seed sample of {len(rows_a)} lines against {len(rows_b)}"
    tests = []
    for j in range(max(len(r) for r in rows_a + rows_b)):
        xa = [round(r[j], layers.STAT_DIGITS) for r in rows_a if len(r) > j]
        xb = [round(r[j], layers.STAT_DIGITS) for r in rows_b if len(r) > j]
        tests += [(j, t, x, p) for t, x, p in layers.two_sample(xa, xb)]
    rej = layers.holm([p for *_r, p in tests], alpha)
    bad = [f"column {j} {t} {x:.3g} (p {p:.2g})" for (j, t, x, p), r in zip(tests, rej) if r]
    return (False, "distribution: " + "; ".join(bad)) if bad else (True, "")


def compare(a, b, mode: str, rel: float, abs_: float, partial_a: bool = False, partial_b: bool = False,
            names: tuple[str, str] = ("a", "b"), between=None) -> tuple[bool, str]:
    """(agree, detail) of the values a and b under mode and tolerance; a side
    marked partial is compared only where it has a value (not NaN). `between`: see agree (mode
    values, no partial side). A seed sample (mode distribution) is judged by its law (same_law),
    never value by value."""
    if mode == "distribution":
        return same_law(a, b)
    base = "values" if mode in BOUNDS else mode
    a, b = uniform(a, base), uniform(b, base)
    try:
        o, t = canonical(a, base), canonical(b, base)
    except TypeError as e:
        return False, f"uncomparable: {e}"[:300]
    if mode != "values" or partial_a or partial_b:
        between = None
    if (partial_a or partial_b) and base == "values" and len(o) == len(t):
        keep = [i for i in range(len(o))
                if (not partial_a or o[i] == o[i]) and (not partial_b or t[i] == t[i])]
        o, t = [o[i] for i in keep], [t[i] for i in keep]
    try:
        ok = agree(o, t, rel, abs_, mode, between)
    except TypeError as e:
        return False, f"uncomparable: {e}"[:300]
    return ok, "" if ok else first_difference(o, t, rel, abs_, *names, between=between)
