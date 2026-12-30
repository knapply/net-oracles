"""The rounding that is left where two large numbers cancel, for the few entries whose value is by its definition the difference
of two counts or two sums (manifest `conditioned: change_sums`, `conditioned: vitality`).

A flat tolerance relative to the value asks for digits that no program has which does what the entry says, both sides in full and then the
difference. The bounds here follow from the network and the definition alone, never from the values judged: every step is
the worst that double precision allows, with nothing calibrated. The judge adds them, number by number, to the tolerance of a candidate's row
(runner/verify.py, `more`), and the fuzz comparison gives each of two sides its own (fuzz/compare.py conditioned_bound)."""
from __future__ import annotations

import math

KINDS = ("change_sums", "vitality")
U = 2.0 ** -53
MOST = 1e-6                 # of the scale of the measure: beyond it no digits are left to judge, and there is no bound
MAX_NODES = 250             # vitality: a table of distances for each node


def bound(kind: str, n: int, edges, directed: bool, params: dict):
    """How far each number of one side may lie from the exact one, None where nothing follows. edges: (from, to, weight)."""
    return {"change_sums": _change_sums, "vitality": _vitality}[kind](n, edges, directed, params)


def room(spec: dict, n: int, edges, directed: bool, count: int) -> list | None:
    """`bound` for an entry of the manifest whose answer has `count` numbers, None for one that is no such difference."""
    if spec.get("conditioned") not in KINDS:
        return None
    out = bound(spec["conditioned"], n, edges(), directed, spec.get("params") or {})
    return out if out is not None and len(out) == count and any(out) else None


def gamma(k: int) -> float:
    """k u / (1 - k u), the bound on k roundings in a row (higham2002accuracy)."""
    return k * U / (1 - k * U)


def _change_sums(n, edges, directed, params):
    """Change statistics summed over every dyad (ergm_change_sums): of each term the sum over the N dyads of g(x with the tie)
    - g(x without it), the rounding of a side that counts both networks in double precision, as the entry says.

    A term of whole numbers (edges, stars, triads, attributes) is exact below 2^53 and gets 0. A geometrically weighted one is a
    sum of K weights w(k) = e^a (1 - r^k), r = 1 - e^-a, over the nodes (gwdegree, gwodegree, gwidegree: k the degree), the ties (gwesp: k
    their shared partners) or the dyads with a shared partner (gwdsp), K the most of these that a network has which differs from x in one
    dyad. Each operation returns its exact result times 1 + d, |d| <= 2 u for exp and the power (one unit in the last place) and u for the others: r is then
    within e = (2 e^-a / r + 1) u of itself (relative), r^k within k e + 2 u, and w(k) within c u e^a, c u = max over k of r^k (k e + 2 u) + u
    (1 - r^k) + 3 u (1 - r^k). As no weight is above e^a, a count lies within (gamma_K + 2 c u) K e^a of g, and the difference of two
    such counts within twice that. This does not shrink with the difference: where every node has nearly every tie, w(k) no longer moves with k and
    a difference of 1e-7 is what two counts near 60 leave. The N differences add up to N times it, and adding them rounds by gamma_(N + 1)
    times the sum of their sizes, S <= N e^a + 2 (n - 1) (E + 1) e^a: a tie moves its own weight, and the count of shared partners of
    at most as many pairs as its two ends have ties. No bound where it passes MOST of S, the scale of the measure."""
    if params.get("fn") != "ergm_change_sums" or n < 2:
        return None
    import numpy as np
    ties = np.zeros((n, n))
    for a, b, _w in edges:
        if a != b:
            ties[int(a), int(b)] = 1.0
            if not directed:
                ties[int(b), int(a)] = 1.0
    half = 1 if directed else 2
    dyads, count = n * (n - 1) // half, int(ties.sum()) // half
    out = []
    for term in params["terms"]:
        name, *rest = term.split(":")
        if not name.startswith("gw"):
            out.append(0.0)
            continue
        decay = float(rest[0])
        if name in ("gwdegree", "gwodegree", "gwidegree"):
            units = n
        elif name == "gwesp":
            units = min(count + 1, dyads)
        elif name == "gwdsp":
            shared = ties @ ties
            np.fill_diagonal(shared, 0)
            ends = float((ties.sum(axis=1)[:, None] + ties.sum(axis=0)[None, :]).max())
            units = min(int((shared > 0).sum()) // half + int(ends), dyads)
        else:
            return None
        top, r = math.exp(decay), 1.0 - math.exp(-decay)
        if not 0 < r < 1:
            return None
        e = (2 * math.exp(-decay) / r + 1) * U
        c = max(r ** k * (k * e + 2 * U) + 4 * U * (1 - r ** k) for k in range(1, n + 1))
        size = (dyads + 2 * (n - 1) * (count + 1)) * top
        bound = (2 * dyads * (gamma(units) + 2 * c) * units * top + gamma(dyads + 1) * size) * (1 + 1e-6)
        if not bound <= MOST * size:
            return None
        out.append(bound)
    return out


def _vitality(n, edges, directed, params):
    """Closeness vitality on lengths (dm_closeness_vitality, weighted): the Wiener index W of the network less W_v, that of the
    network without the node v.

    Each index is a sum of K = n (n - 1) distances, each a sum of at most n - 1 lengths, all of one sign. In double precision it is
    within gamma_(K + n) of itself (relative; an index over unordered pairs halves the sum or takes half the terms, and is within less). The difference then carries
    gamma_(K + n) (W + W_v), whatever is left of it, and rounds once more. W and W_v are taken from the network here (the least of parallel lengths,
    Floyd and Warshall's recurrence). No bound where every value is infinite, with a negative
    length, or where it passes MOST of W."""
    if params.get("fn") != "dm_closeness_vitality" or not params.get("weighted") or not 2 <= n <= MAX_NODES:
        return None
    import numpy as np
    far = np.full((n, n), np.inf)
    for a, b, w in edges:
        if not w >= 0:
            return None
        far[int(a), int(b)] = min(far[int(a), int(b)], w)
        if not directed:
            far[int(b), int(a)] = min(far[int(b), int(a)], w)
    np.fill_diagonal(far, 0.0)

    def index(keep):
        d = far[np.ix_(keep, keep)].copy()
        for k in range(len(keep)):
            np.minimum(d, d[:, k, None] + d[None, k, :], out=d)
        return float(d.sum()) / (1 if directed else 2)
    whole = index(list(range(n)))
    g = gamma(n * (n - 1) + n)
    rests = [index([u for u in range(n) if u != v]) for v in range(n)] if whole < math.inf else []
    most = max((r for r in rests if r < math.inf), default=None)
    if most is None:
        return None
    # one bound for every node: the largest
    out = (g * (whole + most) + U * max(whole, most)) * (1 + 1e-6)
    return [out] * n if out <= MOST * whole else None
