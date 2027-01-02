"""The rounding that is left where two large numbers cancel, for the few entries whose value is by its definition the difference
of two counts or two sums (manifest `conditioned: change_sums`, `conditioned: vitality`), and where an eigenvalue of 0 stands
beside a large one (`conditioned: classical_scaling`).

A flat tolerance relative to the value asks for digits that no program has which does what the entry says, both sides in full and then the
difference. The bounds here follow from the network and the definition alone, never from the values judged: every step is
the worst that double precision allows, with nothing calibrated. The judge adds them, number by number, to the tolerance of a candidate's row
(runner/verify.py, `more`), and the fuzz comparison gives each of two sides its own (fuzz/compare.py conditioned_bound)."""
from __future__ import annotations

import math

KINDS = ("change_sums", "vitality", "classical_scaling")
U = 2.0 ** -53
MOST = 1e-6                 # of the scale of the measure: beyond it no digits are left to judge, and there is no bound
MAX_NODES = 250             # vitality: a table of distances for each node
MAX_DENSE = 3000            # classical scaling: all eigenvalues of a full matrix


def bound(kind: str, n: int, edges, directed: bool, params: dict):
    """How far each number of one side may lie from the exact one, None where nothing follows. edges: (from, to, weight)."""
    return {"change_sums": _change_sums, "vitality": _vitality, "classical_scaling": _classical_scaling}[kind](n, edges, directed, params)


def room(spec: dict, n: int, edges, directed: bool, count: int) -> list | None:
    """`bound` for an entry of the manifest whose answer has `count` numbers, None for one that is no such difference, and for
    one that is judged as an object (runner/objects.py), whose check has its own tolerance."""
    if spec.get("conditioned") not in KINDS or spec.get("object"):
        return None
    out = bound(spec["conditioned"], n, edges(), directed, spec.get("params") or {})
    return out if out is not None and len(out) == count and any(out) else None


def gamma(k: int) -> float:
    """k u / (1 - k u), the bound on k roundings in a row (higham2002accuracy)."""
    return k * U / (1 - k * U)


def dense(n: int) -> float:
    """The backward error allowed a dense symmetric eigensolver on n unknowns, of the matrix's norm (fuzz/compare.py tau)."""
    return max(n, 32) * U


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


def _classical_scaling(n, edges, directed, params):
    """The two largest eigenvalues of B = -1/2 J D^2 J, D the hop distances (runner/objects.py classical_scaling), then the
    line (1, 0), which is given no room; or all n eigenvalues, in order, each of which has the same bound.

    The squared distances are integers. A side forms each entry of B from one of them, its row mean, its
    column mean and the grand mean, all at most q = max D^2, by divisions and three additions, so within 6 u q of B; as a
    matrix that is at most 6 n u q in the 2-norm. The eigenvalues it finds are those of a symmetric matrix within
    dense(n) ||B||_2 of what it formed, and by Weyl's theorem an eigenvalue moves by no more than the 2-norm of the change of
    the matrix, whatever its own size. The axes have the lengths of the square roots of the eigenvalues, so an eigenvalue 0 comes
    back as a second axis of that length, not as none. Reading the eigenvalues of Y'Y off its trace and discriminant
    rounds by 4 u of the largest."""
    if params.get("output") not in ("points", "stress", "eigenvalues") or params.get("weighted") or not params.get("k", 2) < n <= MAX_DENSE:
        return None
    import numpy as np
    from runner import objects
    sq = np.array(objects.scaling_distances(objects.Graph(n, False, edges).simple_adj()), dtype=float) ** 2
    b = -(sq - sq.mean(0) - sq.mean(1)[:, None] + sq.mean()) / 2
    e = (dense(n) + 4 * U) * float(np.linalg.norm(b, 2)) + 6 * n * U * float(sq.max())
    if params["output"] == "stress":
        return _stress(b, e, params.get("k", 2))
    return [e] * n if params["output"] == "eigenvalues" else [(e, e), (0.0, 0.0)]


def _stress(b, e, k):
    """Kruskal's stress-1 of the first k axes of B, ||sq. dist - D|| / ||dist|| over the pairs, for a side whose B lies
    within e in the 2-norm.

    The squared distance of two points is C_ii + C_jj - 2 C_ij, C the part of B on the r of the first k axes that have a
    positive eigenvalue (above 2 e). With the gap g to the next eigenvalue the projector on them turns by at most e / (g - e)
    (E moves a vector of one side by at least the gap times its part on the other),
    so C moves by at most f = 2 l_1 e / (g - e) + e, and an axis at most 2 e long, up to 3 e as computed,
    adds 3 e. The squared distance moves by at most 4 (f + 3 e) = h, a distance d by min(h / d, sqrt(h)); a coordinate, a unit vector's
    times the root of l_1, is rounded by dense(n) sqrt(l_1). The numerator is a norm, so it moves by no more than the norm of
    these, and the denominator by that part of itself. None where the axes are not settled."""
    import numpy as np
    w, v = np.linalg.eigh(b)
    w, v = w[::-1], v[:, ::-1]
    r = int((w[:k] > 2 * e).sum())
    if not r or not w[r - 1] - w[r] > 4 * e:
        return None
    x = v[:, :r] * np.sqrt(w[:r])
    at = np.triu_indices(len(b), 1)
    d = np.sqrt(((x[at[0]] - x[at[1]]) ** 2).sum(axis=1))
    h = 4 * (2 * w[0] * e / (w[r - 1] - w[r] - e) + 4 * e)
    off = np.minimum(h / np.maximum(d, 1e-300), math.sqrt(h)) + 2 * dense(len(b)) * math.sqrt(w[0])
    part = float(np.linalg.norm(off) / np.linalg.norm(d))
    true = np.sqrt(np.maximum(b[at[0], at[0]] + b[at[1], at[1]] - 2 * b[at], 0))        # the hop distances again
    return None if part >= 0.5 else [part * (1 + float(np.linalg.norm(d - true) / np.linalg.norm(d))) / (1 - part)]
