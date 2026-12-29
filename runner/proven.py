"""The rules of runner/again.py of the same names are no longer asked: whoever judges asks AGAIN here (runner/verify.py, fuzz/triage.py;
runner/tests/test_perron.py holds them to it). They took the largest eigenvalue from a solver, which is off on weights that lie far apart
round a cycle, so that a right vector was called wrong; these take it between proven bounds (runner/perron.py). The old ones still
stand there because 20 scripts that compute reference values read runner/again.py, and their values would be due anew with any change
of it. For that reason a rule of an entry that has none there (walks_ppr_push_weighted) stands here too."""
from runner import again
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
        if np.linalg.norm(a @ x - top * x) > 1e-7 * top:
            return f"no eigenvector of the largest eigenvalue {float(top)!r}"
        return ""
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


PROVEN = {
    "walks_ppr_push_weighted": held(personal_rank_weighted, 2e-9),
    "cx_cbc": held(communicability_betweenness, 1e-7, 1e-9),
    "eigenvector": leading_vector(False, 2, True),
    "eigenvector_weighted": leading_vector(True, 2, True),
    "eigenvector_sna": leading_vector(False, 0, False, True),
    "eigenvector_networkx": leading_vector(False, 1, True, unit=True),
    "katz_weighted": held(katz, 1e-9),
}
AGAIN = {**again.AGAIN, **PROVEN}
