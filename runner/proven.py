"""The rules of runner/again.py of the same names are no longer asked: whoever judges asks AGAIN here (runner/verify.py, fuzz/triage.py;
runner/tests/test_perron.py holds them to it). They took the largest eigenvalue from a solver, which is off on weights that lie far apart
round a cycle, so that a right vector was called wrong; these take it between proven bounds (runner/perron.py). The old ones still
stand there because 20 scripts that compute reference values read runner/again.py, and their values would be due anew with any change
of it. For that reason the rules of entries that have none there (walks_ppr_push_weighted, Kemeny's constant and Bonacich's power with weights) stand here
too, two that reach larger networks than the ones there (the likelihood filter, the greedy division), and three whose number for "none" there is
no number here (the girth without a cycle, the class of a node that has none)."""
import math
from collections import Counter
from fractions import Fraction

from runner import again, cancels, scaled
from runner.again import MOST, held


def one_leading_line(a, top):
    """Whether a matrix without an element below 0 has one line of eigenvectors of its largest eigenvalue though that is
    repeated: the strong parts that have it lie on one path, each within reach of the next (runner/again.py names the source: the longest chain of them
    is then as long as the eigenvalue is often, one Jordan block). Two of them apart have a vector each."""
    import numpy as np

    from runner import perron
    n = len(a)
    reach = (np.eye(n) + (a > 0)) > 0
    for _ in range(max(1, n.bit_length())):
        reach = (reach.astype(float) @ reach) > 0
    parts = {frozenset(np.nonzero(reach[i] & reach[:, i])[0].tolist()) for i in range(n)}
    lead = [min(p) for p in parts if perron.enclosure(a[np.ix_(sorted(p), sorted(p))])[1] > top * (1 - 1e-5)]
    return all(reach[i, j] or reach[j, i] for i in lead for j in lead)


def leading_vector(weighted, loops, into, simple=False, unit=False):
    """An eigenvector of the largest eigenvalue, its largest number 1 or its length 1: the residual is rounding, and no
    number is below 0 where no weight is, their sum where one is. Not where that eigenvalue is
    repeated with more than one vector (one_leading_line) or one of a complex pair (weights below 0), which has no real vector, nor in a network without a cycle, all of whose eigenvalues are 0."""
    def rule(g, v, _rel=0.0, _abs=0.0):
        import numpy as np

        from runner import perron
        if g.n > 300 or not g.n or len(v) != g.n:
            return None
        a = np.zeros((g.n, g.n))
        for s, t, w in g.edges:
            w = w if weighted else 1.0
            if s == t:
                x = min(loops, 1) * w if g.directed else loops * w
                a[s, s] = x if simple else a[s, s] + x
            else:
                a[s, t] = 1 if simple else a[s, t] + w
                if not g.directed:
                    a[t, s] = a[s, t]
        a = a.T if into else a
        left = set(range(g.n))
        while ends := {i for i in left if not any(a[i, j] for j in left)}:
            left -= ends
        x = np.array(v, dtype=float)
        if np.isnan(x).any():
            return None
        if not left:
            return None
        below = (a < 0).any()
        if below:               # a solver's eigenvalues, where they are proven to be near enough (perron.values)
            got = perron.values(a)
            if got is None or got[1] > 1e-9 * max(abs(got[0])):
                return None
            top = max(got[0].real)
            if top <= 1e-9 * abs(a).max() or sum(abs(got[0] - top) < 1e-5 * max(abs(got[0]))) != 1:
                return None
        else:                   # part by part, each largest eigenvalue between proven bounds
            top = perron.root(a)
            if top is None or not top or not one_leading_line(a, top):
                return None
        size = x.max() if into and not unit else np.linalg.norm(x)
        if abs(size - 1) > 1e-9 or (x.sum() < -1e-9 if below else x.min() < -1e-9):
            return "the vector due has the size 1 and a sum above 0"
        if not below:
            return perron.judged(a, x)
        left = float(np.linalg.norm(a @ x - top * x))
        if left > 1e-7 * top:
            return f"no eigenvector of the largest eigenvalue {float(top)!r}"
        return "" if perron.near_the_line(a, top, left) else None       # beside an eigenvalue that near, as little is left of a wrong vector
    return rule


def katz(g):
    """x = a A' x + 1 with a half of 1 over the largest eigenvalue, solved whole; length 1."""
    import numpy as np

    from runner import perron
    if any(w < 0 for *_e, w in g.edges) or not 0 < g.n <= MOST:
        return None
    a = np.zeros((g.n, g.n))
    for s, t, w in g.edges:
        a[t, s] += w
        if not g.directed and s != t:
            a[s, t] += w
    top = perron.root(a)
    if not top:
        return None
    x = np.linalg.solve(np.eye(g.n) - a / (2 * top), np.ones(g.n))
    return list(x / np.linalg.norm(x))


def communicability_betweenness(g):
    """The measure of the same name in runner/again.py, which names its source: of the communicability G_pq = (e^A)_pq of two other nodes of one
    component the share that is lost with the node's ties, the mean over all pairs. That rule takes the exponentials from eigenvalues and gives up where the least G_pq is a rounding
    error of the largest, on a path of 12 nodes already. Here both are sums and products of numbers that are not negative: each element keeps
    its digits however small it is, up to a few thousand units of rounding. Not above 250 nodes, nor where the sum leaves the doubles."""
    import math

    import numpy as np
    n = g.n
    if n > 250:
        raise again.TooLarge
    if n < 3:
        return [math.nan] * n
    a = np.zeros((n, n))
    for x, y, _w in g.edges:
        a[x, y] = a[y, x] = 1
    halvings = math.ceil(math.log2(max(16 * a.sum(1).max(), 4 * n)))       # so that 2^halvings steps are above any path's length

    def walks(m):
        term, total = np.eye(n), np.eye(n)
        for k in range(1, 17):
            term = term @ m / (k * 2.0 ** halvings)
            total += term
        for _ in range(halvings):
            with np.errstate(over="ignore", invalid="ignore"):
                total = total @ total
        if not np.isfinite(total).all():
            raise again.TooLarge
        return total
    whole, out = walks(a), []
    met = whole > 0
    if whole[met].min() < 1e-280:           # below the doubles that keep all their digits a term may have been lost
        raise again.TooLarge
    for r in range(n):
        less = a.copy()
        less[r] = less[:, r] = 0
        pairs = met & ~np.eye(n, dtype=bool)
        pairs[r] = pairs[:, r] = False
        out.append(math.fsum(1 - walks(less)[pairs] / whole[pairs]) / ((n - 1) * (n - 2)))
    return out


def personal_rank_weighted(g):
    """The personalized PageRank of walks_ppr_push_weighted, solved whole: damping 0.7, a tie followed in proportion to its weight, an
    undirected loop at both its ends, and a start again at the first node (2 of 3 times) or the last, as from a node without a weight out.
    A negative weight is no transition probability."""
    import numpy as np
    if not 0 < g.n <= 2 * MOST or any(w < 0 for *_e, w in g.edges):
        raise again.TooLarge
    a, back = np.zeros((g.n, g.n)), np.zeros(g.n)
    back[0] += 2 / 3
    back[-1] += 1 / 3
    if g.n == 1:
        return [1.0]
    for s, t, w in g.edges:
        a[t, s] += w
        if not g.directed:
            a[s, t] += w
    d = a.sum(axis=0)
    p = np.where(d > 0, a / np.where(d > 0, d, 1), back[:, None])
    return list(np.linalg.solve(np.eye(g.n) - 0.7 * p, 0.3 * back))


def kemeny_weighted(g):
    """Kemeny and Snell: the sum of 1 / (1 - x) over the eigenvalues x of the walk but the first, 1, the walk taking a tie in proportion to its
    weight, all above 0; no value on a network in parts. None where the rounding of an eigenvalue, n of its last places, can move the sum by 1e-9 of it."""
    import numpy as np
    if not 0 < g.n <= MOST or any(w <= 0 for *_e, w in g.edges):
        return None
    if len(again.components(g)) > 1:
        return [math.nan]
    a = np.zeros((g.n, g.n))
    for s, t, w in g.edges:
        a[s, t] += w
        if s != t:                  # a loop is one way out
            a[t, s] += w
    d = a.sum(axis=1)
    if not d.all():
        return None
    x = np.linalg.eigvalsh(a / np.sqrt(np.outer(d, d)))[:-1]
    if x.max(initial=-1) >= 1 or g.n * 2.0 ** -52 * (1 / (1 - x) ** 2).sum() > 1e-9 * (1 / (1 - x)).sum():
        return None
    return [math.fsum(1 / (1 - x))]


def bonacich(share, rescale=False):
    """Bonacich's power centrality: x = W 1 + b W W 1 + b^2 W W W 1 + ..., W the weights along the arcs without the loops and b `share` of 1 over the largest
    eigenvalue of W (`share` itself where that is 0), the squares adding up to n or, `rescale`, the numbers to 1. The walks are added up one length after
    another, no system is solved: for a negative b those of odd and of even length apart, so that each sum has terms above 0 alone. The eigenvalue lies
    between proven bounds (runner/perron.py); None where the two give other digits, or where the two sums cancel."""
    def value(g):
        import numpy as np
        from runner import perron
        from runner.in_words import _parts
        if not 0 < g.n <= MOST or any(not 0 <= w < math.inf for *_e, w in g.edges):
            return None
        a = np.zeros((g.n, g.n))
        for s, t, w in g.edges:
            if s != t:
                a[s, t] += w
                if not g.directed:
                    a[t, s] += w
        if not a.any():
            return [math.nan] * g.n
        low = high = 0.0
        for p in _parts(a):
            if len(p) > 1:
                least, most = perron.enclosure(a[np.ix_(p, p)])[:2]
                low, high = max(low, least), max(high, most)

        def scores(root):
            m = a * (abs(share) / root if root else abs(share))
            sums, term = [np.zeros(g.n), np.zeros(g.n)], a.sum(axis=1)
            for k in range(50 * (g.n + 20)):
                before = sums[k % 2].copy()
                sums[k % 2] += term
                if k > 1 and (sums[k % 2] == before).all() and (term <= 1e-17 * (sums[0] + sums[1])).all():
                    break
                term = m @ term
            else:
                return None
            x = sums[0] + math.copysign(1, share) * sums[1]
            if (g.n + 50) * 2.0 ** -52 * (sums[0] + sums[1]).max() > 1e-10 * np.abs(x).max():
                return None
            whole = x.sum() if rescale else math.sqrt(float(x @ x) / g.n)
            return x / whole if whole and abs(whole) > 1e-3 * np.abs(x).max() else None
        x, y = scores(low), scores(high)
        if x is None or y is None or not np.abs(x - y).max() <= 1e-10 * np.abs(x).max() < math.inf:
            return None
        return list((x + y) / 2)
    return value


def likelihood(g):
    """The marginal likelihood filter of runner/again.py, which names its source: P(X >= w) of a binomial X of T draws, T the sum of the weights, each at s_u s_v / (2 T^2), of
    an arc at s_u^out s_v^in / T^2. Beyond the mean T p each term is less than the one before: they are added until one is below 1e-20 of the sum.
    The logarithm of T! costs a term about T log T of its last places: no answer above T = 70,000 (2e-10) on a network of many ties."""
    ws = [(a, b, again.written(w)) for a, b, w in g.edges]
    if any(w < 0 or w.denominator != 1 for *_e, w in ws):
        return None
    ws = [(a, b, int(w)) for a, b, w in ws]
    out, into = Counter(), Counter()
    for a, b, w in ws:
        if a != b:
            out[a] += w
            into[b] += w
    total = sum(out.values())
    if total * len(ws) > again.WORK and total > 70_000:
        raise again.TooLarge
    if not total:
        return None
    left = again.WORK
    if not g.directed:
        out = into = out + into

    def tail(w, p):
        if p >= 1:
            return 1.0
        if w <= 0:
            return 1.0
        if not p:
            return 0.0
        x, y = math.log(p), math.log1p(-float(p))

        def term(k):
            nonlocal left
            left -= 1
            if left < 0:
                raise again.TooLarge
            return math.exp(math.lgamma(total + 1) - math.lgamma(k + 1) - math.lgamma(total - k + 1) + k * x + (total - k) * y)
        if w <= total * p:
            return 1 - math.fsum(map(term, range(w)))
        terms, whole = [], 0.0
        for k in range(w, total + 1):
            terms.append(term(k))
            whole += terms[-1]
            if terms[-1] < 1e-20 * whole:
                break
        return math.fsum(terms)
    return [math.nan if a == b else tail(w, Fraction(out[a] * into[b], (1 if g.directed else 2) * total * total)) for a, b, w in ws]


def greedy_on_more(weighted):
    """The greedy division of runner/again.py. Where the network is beyond its limit, a third of WORK nodes times ties, the one run that takes the least names
    among equally good mergers is followed up to half of WORK (0.4 s on 209 nodes with 19,500 ties); a value that is not its end is left open."""
    before = again.greedy(weighted)

    def rule(g, v, _rel=0.0, _abs=0.0):
        said = before(g, v, _rel, _abs)
        ends = again.whole(g, weighted)
        if said is not None or ends is None or not any(w for *_e, w in ends) or not again.WORK // 3 < g.n * len(ends) <= again.WORK // 2:
            return said
        now = again.Merges(g, ends)
        top = now.q
        while (best := now.best())[1]:
            now = now.merged(*best[1][0], best[0])
            top = max(top, now.q)
        return None if again.compared([float(top)], v, 1e-12, 1e-14) else ""
    return rule


def held_by_size(value, goes, rel=again.CLOSE, abs_=1e-12, order=False, room=None):
    """`held` for an entry whose numbers go with the weights (`goes`: the manifest's `scaled`, runner/scaled.py). The absolute
    room is `abs_` times the size of the values that are due, as where the entry itself is judged, and never more than
    `abs_`: a flat 1e-12 is everything beside a distance of 2e-13, and a sum of such distances that was nine times too large
    passed as right.

    `room(g)`: for a value that is a small difference of large numbers, how far each number of a side that works in double
    precision may lie from the exact one, from the network alone (None: nothing follows). A number passes within the room
    above and that beside it. Without it the rule asked for digits that no such side has: what is left of two sums near
    600000 that cancel is off by 1e-10, and an absolute 1e-12 called it wrong."""
    def rule(g, v, own_rel=0.0, own_abs=0.0):
        try:
            due = value(g)
        except again.TooLarge:
            return None
        if due is None:
            return None
        v = sorted(v) if order else v
        size = scaled.size({"scaled": goes}, due, lambda: [w for *_e, w in g.edges])
        r, a = max(rel, own_rel), max(abs_ * size, own_abs)
        said = again.compared(due, v, r, a)
        more = room(g) if said and room is not None and len(due) == len(v) else None
        if more is None or len(more) != len(due):
            return said
        for i, (x, y) in enumerate(zip(due, v)):
            x, y = float(x), float(y)
            if again.compared([x], [y], r, a) and not (math.isfinite(x) and math.isfinite(y)
                                                     and abs(x - y) <= max(a, r * max(abs(x), abs(y))) + more[i]):
                return f"index {i}: {x!r} is due"
        return ""
    return rule


def vitality_room(g):
    """The rounding of a closeness vitality on lengths, the sum of the distances less that without the node, for a side that
    adds up both in full: runner/cancels.py `vitality`, the bound that the entry is judged by (manifest `conditioned: vitality`)."""
    return cancels.bound("vitality", g.n, g.edges, g.directed, {"fn": "dm_closeness_vitality", "weighted": True})


def modularity_room(g):
    """The rounding of the modularity matrix with weights, B_uv = A_uv - k_u k_v / m (k the out- and in-strengths and m their
    total; of an undirected network the row sums of A and their total), for a side that works in double precision.

    Such a side adds up the d_u weights at u, the d_v at v, all q of them for m and the p of the cell, in some order, so each
    sum is within gamma_(terms) of its sum of absolute values (runner/cancels.py gamma); it multiplies, divides and subtracts,
    three roundings more. With K_u, K_v and M those sums of absolute values, the term k_u k_v / m is off by at most
    K_u K_v / |m| (gamma_(d_u) + gamma_(d_v) + gamma_q M / |m| + gamma_3) to first order, the cell by gamma_(p + 1) of its sum
    of absolute values, and the difference rounds by u |B_uv|. Where a cell holds what its row and column lead to expect, A_uv
    and the term are nearly equal and B_uv is far smaller than either: the bound goes with them, not with B_uv. The weights
    are taken as they are held. None where m is not larger than its own rounding: the matrix is 0 / 0 or not settled."""
    cell, mass, terms = {}, {}, {}
    for a, c, w in g.edges:
        for i, j in ((a, c),) if g.directed or a == c else ((a, c), (c, a)):
            cell[i, j] = cell.get((i, j), Fraction(0)) + Fraction(w)
            mass[i, j] = mass.get((i, j), 0.0) + abs(w)
            terms[i, j] = terms.get((i, j), 0) + 1
    row, col = ([[Fraction(0), 0.0, 0] for _ in range(g.n)] for _ in range(2))
    for (i, j), w in cell.items():
        for s in (row[i], col[j]):
            s[0] += w
            s[1] += mass[i, j]
            s[2] += terms[i, j]
    total, whole, q = sum(s[0] for s in row), math.fsum(s[1] for s in row), sum(s[2] for s in row)
    if not q or not abs(float(total)) > 2 * cancels.gamma(q) * whole:
        return None
    gamma, m = cancels.gamma, abs(float(total))
    return [(1 + 1e-6) * (row[i][1] * col[j][1] / m * (gamma(row[i][2]) + gamma(col[j][2]) + gamma(q) * whole / m + gamma(3))
                          + gamma(terms.get((i, j), 0) + 1) * mass.get((i, j), 0.0)
                          + cancels.U * abs(float(cell.get((i, j), 0) - row[i][0] * col[j][0] / total)))
            for i in range(g.n) for j in range(g.n)]


def without(rule, number, stands_for):
    """A rule of runner/again.py whose `number` says that there is none: held with what stands for that here."""
    def value(g):
        due = rule(g)
        return None if due is None else [stands_for if x == number else x for x in due]
    return held(value)


def pairs_near(weighted, kind="laplacian", count=3, last=False, drops=False):
    """laplacian_pairs of runner/again.py, and right only where what a vector leaves over holds it to its eigenvector. That rule passes
    a vector of length 1 that leaves 1e-11 of the largest row sum, beside whatever other eigenvalue: with two ties of weights 1 and
    0.99999997 the adjacency matrix has 1 and 0.99999997, and 1, 1, 0.0002, 0.0002 over its length leaves 8.5e-12 where
    1, 1, 0, 0 over its length is due. A vector of a symmetric matrix lies no further from the eigenvector than what it leaves over the distance
    to the nearest other eigenvalue: right is what that holds within the room, 1e-10 or the tool's own, and the length as near 1;
    what the older rule passes beyond that is not decided. The rounding of a solver, n times 2^-52 of the largest row sum, is left
    to every vector: beside a tie of weight 1e6 the best vector in doubles leaves 1e-10."""
    before = again.laplacian_pairs(weighted, kind, count, last, drops)

    def rule(g, v, rel=0.0, abs_=0.0):
        import numpy as np
        said = before(g, v, rel, abs_)
        if said != "":
            return said
        n, k = g.n, min(count, g.n)
        m = np.zeros((n, n))
        for a, b, w in g.edges:
            w = w if weighted else 1.0
            if kind == "adjacency":
                m[a, b] += w
                m[b, a] += w if a != b else 0
            elif a != b:
                m[a, a] += w
                m[b, b] += w
                m[a, b] -= w
                m[b, a] -= w
        all_, room = np.linalg.eigvalsh(m), max(again.CLOSE, rel, abs_)
        rounding = n * 2.0 ** -52 * abs(m).sum(axis=1).max()        # what a solver leaves of its own vector (fuzz/compare.py _eigen_bound)
        for i in range(k):
            x = np.array(v[2 * k + i * n:2 * k + (i + 1) * n], dtype=float)
            if np.isnan(x).any():
                continue
            gap = min(sorted(abs(y - v[i]) for y in all_)[1:2], default=math.inf)
            if abs(np.linalg.norm(x) - 1) > room or np.linalg.norm(m @ x - v[i] * x) > room * gap + rounding:
                return None
        return ""
    return rule


def hubs_near(hubs):
    """hub_scores of runner/again.py, and right only where what the scores leave over holds them to the vector. That rule passes what
    leaves 1e-8 of the largest eigenvalue t of A A', beside whatever other eigenvalue, and a sum within 1e-9 of 1: one score of
    0.00064 raised by a millionth of itself passed, where the entry asks for 2e-11. The scores lie no further from the vector, as a share
    of their length, than what they leave over the distance from t to the next eigenvalue: right is what that holds within the room,
    1e-10 or the tool's own, and the sum as near 1; what the older rule passes beyond that is not decided."""
    before = again.hub_scores(hubs)

    def rule(g, v, rel=0.0, abs_=0.0):
        import numpy as np
        said = before(g, v, rel, abs_)
        if said != "" or not g.edges:
            return said
        n = g.n
        a = np.zeros((n, n))
        for x, y, _w in g.edges:
            a[x, y] += 1
            if not g.directed and x != y:
                a[y, x] += 1
        m, x = a @ a.T if hubs else a.T @ a, np.array(v, dtype=float)
        t, room = np.linalg.eigvalsh(m), max(again.CLOSE, rel, n * abs_)
        near = n == 1 or np.linalg.norm(m @ x - t[-1] * x) <= room * (t[-1] - t[-2]) * np.linalg.norm(x)
        return "" if near and abs(x.sum() - 1) <= room else None
    return rule


# How the numbers of the entries held by their size go with the weights: the manifest's `scaled` (runner/tests/test_judge_cases.py
# holds each to it, and every rule of an entry that says `scaled` to a wrong answer on light weights).
BY_SIZE = {"dm_closeness_vitality_weighted": 1, "gm_modularity_weighted": 1, "gmx_modularity_weighted": 1, "dm_wiener_weighted": 1,
           "dm_wiener_strength": -1, "symmetrize_max": [0, 0, 1], "symmetrize_min": [0, 0, 1], "cyc_min_basis_weights_weighted": 1,
           "information_centrality_weighted": 1, "tree_minimal_branching": 1}
PROVEN = {
    "cyc_girth": without(again.girth, -2, math.inf),                                     # no cycle
    "nxo_local_global_weighted": without(again.spread(True), -1, math.nan),              # no class
    "nxo_harmonic_function": without(again.spread(False), -1, math.nan),
    "dm_closeness_vitality_weighted": held_by_size(again.vitality("weights"), 1, room=vitality_room),
    "gm_modularity_weighted": held_by_size(again.modularity_matrix(True), 1, room=modularity_room),
    "gmx_modularity_weighted": held_by_size(again.modularity_matrix(True), 1, room=modularity_room),
    "dm_wiener_weighted": held_by_size(again.wiener("weights"), 1),
    "dm_wiener_strength": held_by_size(again.wiener("strength"), -1),
    "symmetrize_max": held_by_size(again.symmetrized(max), [0, 0, 1]),
    "symmetrize_min": held_by_size(again.symmetrized(min), [0, 0, 1]),
    "cyc_min_basis_weights_weighted": held_by_size(again.least_basis(True), 1, order=True),
    "information_centrality_weighted": held_by_size(again.information(True), 1, 1e-8),
    "tree_minimal_branching": held_by_size(again.lightest_branching, 1),
    "walks_ppr_push_weighted": held(personal_rank_weighted, 2e-9),
    "cx_cbc": held(communicability_betweenness, 1e-7, 1e-9),
    "eigenvector": leading_vector(False, 2, True),
    "eigenvector_weighted": leading_vector(True, 2, True),
    "eigenvector_sna": leading_vector(False, 0, False, True),
    "eigenvector_networkx": leading_vector(False, 1, True, unit=True),
    "katz_weighted": held(katz, 1e-9),
    "cx_kemeny_weighted": held(kemeny_weighted, 1e-8),
    "bonacich_weighted": held(bonacich(0.5), 1e-9, 1e-9),
    "bonacich_weighted_negative": held(bonacich(-0.5), 1e-9, 1e-9),
    "bonacich_weighted_rescale": held(bonacich(0.5, True), 1e-9, 1e-9),
    "bb_mlf": held(likelihood, 1e-9),
    "bb_mlf_directed": held(likelihood, 1e-9),
    "eig_laplacian_smallest": pairs_near(False),
    "eig_laplacian_smallest_lanczos": pairs_near(False),
    "eig_laplacian_weighted": pairs_near(True),
    "eig_adjacency_smallest": pairs_near(False, "adjacency", 2),
    "eig_adjacency_largest": pairs_near(False, "adjacency", 3, True),
    "eig_adjacency_largest_lanczos": pairs_near(False, "adjacency", 3, True),
    "hits_authorities_networkx": hubs_near(False),
    "hits_hubs_networkx": hubs_near(True),
    "fast_greedy": greedy_on_more(False),
    "fast_greedy_weighted": greedy_on_more(True),
}
AGAIN = {**again.AGAIN, **PROVEN}
