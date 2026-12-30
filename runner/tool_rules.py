"""What a tool answers under a convention of its own, worked out from the network alone: the values that an `expect:
[{property: CHECK}]` of the manifest holds a tool's side to (harness/declared.md), through the checks of
runner/objects.py that bear these names. Each rule is written from the tool's documentation, from its source where its
licence lets it be read (NetworKit, NetworkX), or fitted to its output (igraph, tnet, centiserve), and is no
established value: it says what the tool does where it departs from the definition, so that any other value there is
an error. runner/tests/test_tool_rules.py says what each was tried on and keeps some of the tools' values.

AGAIN holds the other kind: a definition worked out a second time, from its formula and without its script, for an
entry whose tools all declare differences of their own on the networks of one tag, so that no other value there says
whether the definition's is right (fuzz/triage.py).
"""
import functools
import heapq
import math
from fractions import Fraction

MOST_WALKS = 200                # nodes, for a matrix exponential per node


def _ratio(x, d):
    """x / d as a processor divides: 0 / 0 is NaN, any other number over 0 infinite, of the sign of both (a 0 has one too)."""
    if math.isinf(x) or math.isinf(d):
        raise OverflowError("a sum of the weights is beyond double precision")
    return x / d if d else math.nan if x == 0 or x != x else math.copysign(math.inf, x) * math.copysign(1, d)


class Rounded(float):
    """A number worked out from a sum that cancels in doubles, where the order in which the tool adds decides what is left.
    `may(y)`: whether y is what some order can leave. Such a y is not the rule's number and not known to be another."""

    def __new__(cls, x, may):
        out = super().__new__(cls, x)
        out.may = may
        return out


def _off(terms) -> float:
    """How far a sum of the terms in doubles, in any order, may lie from the exact one: a term goes through fewer additions than there
    are terms, each of which rounds by at most 2^-53 of it. 0 where every partial sum is a double."""
    top = max((x.as_integer_ratio()[1] for x in terms), default=1)
    size = math.fsum(map(abs, terms))
    return 0.0 if size * top <= 2 ** 53 else len(terms) * 2.0 ** -53 * size * 1.001


def _shared(terms, weights, k):
    """sum of the terms / (sum of the weights times k), Rounded where the weights are of both signs and cancel."""
    x, s = math.fsum(terms), math.fsum(weights)
    value, dx, ds = _ratio(x, s * k), _off(terms), _off(weights)
    if not (dx or ds) or min(weights, default=0) >= 0 or not k:
        return value

    def may(y):
        if math.isinf(y) or y != y:                             # only a strength of 0 leaves these
            return abs(s) <= ds and (abs(x) <= dx if y != y else abs(x) + dx > 0)
        return abs(y * s * k - x) <= (abs(y * k) * ds + dx) * (1 + 1e-9) + 1e-15 * abs(x) < math.inf
    return Rounded(value, may)


def _ends(g):
    """Each node's edges as (the other end, weight), a loop twice."""
    out = [[] for _ in range(g.n)]
    for a, b, w in g.edges:
        out[a].append((b, w))
        out[b].append((a, w))
    return out


def _in_range(rule):
    """The rule, or None (not decided) on weights whose sums pass the range of double precision."""
    @functools.wraps(rule)
    def held(g):
        try:
            return rule(g)
        except OverflowError:
            return None
    return held


@_in_range
def barrat_igraph(g):
    """R igraph's transitivity(type = "barrat"), fitted: a loop is a neighbour that a node has twice, in its strength, in
    its degree k and among the neighbours j whose own neighbours h are looked through, so that sum over j and over h, h a
    neighbour of the node, of (w_j + w_h) / 2 is divided by s (k - 1). At a node of one tie too, where that is 0: 0 / 0 is
    no number, and beside a neighbour with a loop the sum is not 0, so the value is infinite. No value without a tie. In which
    order igraph adds is not known: where weights of both signs cancel, as -1 and three times 1/3, the value may be another (Rounded)."""
    ends, out = _ends(g), []
    for mine in ends:
        w = dict(mine)
        x = [(a + w[h]) / 2 for j, a in mine for h, _w in ends[j] if h in w]
        out.append(_shared(x, [a for _j, a in mine], len(mine) - 1))
    return out


def eigenvector_weighted_igraph(g, v):
    """What is wrong with igraph's weighted eigenvector centrality beside its documentation; empty: nothing; None: not decided. It is a
    vector of the leading eigenvalue (runner/in_words.py), whichever where strong components share it, or, in a directed network,
    0 at every node where no cycle has a weight on every arc (F113) or another eigenvalue is as large as the leading one, as on a directed cycle (F104)."""
    import numpy as np

    from runner import in_words
    if len(v) == g.n and g.directed and 0 < g.n <= in_words.MOST and not any(v):
        a = np.zeros((g.n, g.n))
        for s, t, w in g.edges:
            a[t, s] += w
        z, big = np.linalg.eigvals(a), np.linalg.norm(a, 2)
        top = max(z.real)
        if top <= 1e-9 * big or any((abs(abs(z) - top) <= 1e-9 * big) & (abs(z - top) > 1e-6 * big)):
            return ""
    return in_words.verdict("eigenvector_weighted", "igraph", g, v)


@_in_range
def barrat_pyigraph(g):
    """python-igraph's transitivity_local_undirected(weights) of every node, fitted: a loop counts twice in a node's
    strength and degree. The triangles are gone through once, from the end that comes first by falling degree and
    rising number, and an edge with a loop at its later end passes for two triangles: 4 w to the first, 4 (w + the
    loop's weight) to the later one, before the division by s (k - 1). No value below degree 2."""
    ends = _ends(g)
    near = [{j: w for j, w in e if j != i} for i, e in enumerate(ends)]
    loop = {a: w for a, b, w in g.edges if a == b}
    place = [(-len(e), i) for i, e in enumerate(ends)]
    out = []
    for i, e in enumerate(ends):
        x = [(w + near[i][h]) / 2 for j, w in near[i].items() for h in near[j] if h in near[i]]
        x += [4 * w for j, w in near[i].items() if j in loop and place[i] < place[j]]
        x += [4 * (w + loop[i]) for j, w in near[i].items() if i in loop and place[j] < place[i]]
        out.append(math.nan if len(e) < 2 else _shared(x, [w for _j, w in e], len(e) - 1))
    return out


def disparity_networkit(g):
    """1 - NetworKit's MultiscaleScore per input edge, the weights given by its edge ids (its source, MIT licence, and
    harness/oracles/networkit_oracle.py): parallel edges are looked up by their two nodes, which finds the first of them,
    so that one bears the last weight and the others 0. Seen from the end of the smaller number every copy is the first;
    from the other end, and at a loop, each is itself, and the share of the last copy, 0, stands for all. A loop
    counts once in the degree and the strength. A node of strength 0 tests nothing."""
    pairs = [(min(a, b), max(a, b)) for a, b, _w in g.edges]
    last, copies = {}, {}
    for p, (_a, _b, w) in zip(pairs, g.edges):
        last[p], copies[p] = w, copies.get(p, 0) + 1
    degree, strength = [0] * g.n, [[] for _ in range(g.n)]
    for (a, b), w in last.items():
        k = copies[a, b]
        degree[b] += k
        strength[b].append(w)
        if a != b:
            degree[a] += k
            strength[a].append(k * w)
    total = [math.fsum(x) for x in strength]
    off = [_off(x) if min(x, default=0) < 0 else 0.0 for x in strength]

    def beyond(p, v):
        w = last[p] if copies[p] == 1 or v == p[0] != p[1] else 0.0
        return (1 - w / total[v]) ** (degree[v] - 1) if total[v] else 1.0

    def ends(p, v):
        """The least and the largest of `beyond` for the strengths that some order of the sum can leave."""
        w = last[p] if copies[p] == 1 or v == p[0] != p[1] else 0.0
        if abs(total[v]) <= off[v]:
            return -math.inf, math.inf
        a, b = sorted(1 - w / (total[v] + x) for x in (-off[v], off[v]))
        x = sorted(y ** (degree[v] - 1) for y in (a, b, *((0.0,) if a < 0 < b else ())))
        return x[0], x[-1]

    def value(p):
        x = min(1.0, beyond(p, p[0]), beyond(p, p[1]))
        if not any(off[v] for v in p):
            return x
        low, high = (min(1.0, *y) for y in zip(ends(p, p[0]), ends(p, p[1])))
        return Rounded(x, lambda y: low - 1e-14 * max(1, abs(low)) <= y <= high + 1e-14 * max(1, abs(high)))
    return [value(p) for p in pairs]


def betweenness_tnet(g):
    """tnet's betweenness_w(alpha = 1), fitted: shortest paths of lengths 1 / w in exact numbers over the ties of a weight
    other than 0, one tie a pair, the strongest, loops left out. Its table ends at the last node that has a tie, so the
    nodes after that one have no value (NaN); a node without ties before it has 0."""
    best = {}
    for a, b, w in g.edges:
        if a != b and w != 0:
            for p in ((a, b),) if g.directed else ((a, b), (b, a)):
                best[p] = max(best.get(p, 0.0), w)
    near = [[] for _ in range(g.n)]
    for (a, b), w in best.items():
        near[a].append((b, 1 / Fraction(repr(w))))
    through = [0] * g.n
    for s in range(g.n):
        far, ways, before, order, heap = {s: 0}, {s: 1}, {s: []}, [], [(0, s)]
        done = set()
        while heap:
            d, v = heapq.heappop(heap)
            if v in done:
                continue
            done.add(v)
            order.append(v)
            for u, x in near[v]:
                y = d + x
                if u not in far or y < far[u]:
                    far[u], ways[u], before[u] = y, ways[v], [v]
                    heapq.heappush(heap, (y, u))
                elif y == far[u]:
                    ways[u] += ways[v]
                    before[u].append(v)
        on = dict.fromkeys(order, Fraction(0))
        for v in reversed(order):
            for u in before[v]:
                on[u] += Fraction(ways[u], ways[v]) * (1 + on[v])
            if v != s:
                through[v] += on[v]
    last = max((v for p in best for v in p), default=-1)
    return [float(x if g.directed else x / 2) if v <= last else math.nan for v, x in enumerate(through)]


def periphery_networkx(g):
    """NetworkX's periphery with weights (its source, BSD licence): the nodes whose eccentricity equals the largest, the
    lengths added up in doubles along the path from the node, and compared as they are."""
    near = [[] for _ in range(g.n)]
    for a, b, w in g.edges:
        near[a].append((b, w))
        if not g.directed:
            near[b].append((a, w))
    far = []
    for s in range(g.n):
        done, heap = {}, [(0.0, s)]
        while heap:
            d, v = heapq.heappop(heap)
            if v in done:
                continue
            done[v] = d
            for u, w in near[v]:
                if u not in done:
                    heapq.heappush(heap, (d + w, u))
        far.append(max(done.values()) if len(done) == g.n else math.inf)
    return [v for v, x in enumerate(far) if x == max(far)]


def communicability_centiserve(g):
    """centiserve's communibet(normalized), fitted: the mean over the pairs p, q of other nodes of 1 - H_pq / G_pq,
    G = e^A and H the same without the node's edges, A with the number of parallel edges and a loop once. A pair of two
    components is 0 / 0, so a node has no value unless all the others lie in one component. Both exponentials are
    sums and products of numbers that are not negative, so each element keeps its digits however small it is. None beyond MOST_WALKS
    nodes, or where the series leaves the doubles."""
    if g.n > MOST_WALKS:
        return None
    import numpy as np
    a, group = np.zeros((g.n, g.n)), list(range(g.n))
    for x, y, _w in g.edges:
        a[x, y] += 1
        if x != y:
            a[y, x] += 1
        group = [group[x] if c == group[y] else c for c in group]

    halvings = max(0, math.ceil(math.log2(max(4 * g.n, 16 * a.sum(axis=1).max(initial=0), 1))))

    def walks(m):                   # e^M = (e^(M / 2^h))^(2^h), sixteen terms: 2^h is far above every walk's length
        term, total = np.eye(g.n), np.eye(g.n)
        for k in range(1, 17):
            term = term @ m / (k * 2.0 ** halvings)
            total += term
        for _ in range(halvings):
            total = total @ total
        return total if np.isfinite(total).all() else None
    whole, out = walks(a), []
    for r in range(g.n):
        if whole is None or len({c for v, c in enumerate(group) if v != r}) > 1:
            out.append(math.nan)
            continue
        b = a.copy()
        b[r, :] = b[:, r] = 0
        without = walks(b)
        keep = ~np.eye(g.n, dtype=bool)
        keep[r, :] = keep[:, r] = False
        out.append(float((1 - without[keep] / whole[keep]).sum()) / ((g.n - 1) * (g.n - 2) if g.n > 2 else 1))
    return None if whole is None else out


def burt_constraint(weighted):
    """Burt (1992), Structural Holes: the sum over a node's contacts j of (p_ij + sum over q of p_iq p_qj)^2, p_ij
    the share of i's ties that lie with j, both directions and parallel edges added up, loops left out. A node without
    contacts has no value."""
    def rule(g):
        if any(w < 0 for _a, _b, w in g.edges) and weighted:
            return None
        ties = [{} for _ in range(g.n)]
        for a, b, w in g.edges:
            w = w if weighted else 1.0
            if a != b and w:
                ties[a].setdefault(b, []).append(w)
                ties[b].setdefault(a, []).append(w)
        share = []
        for t in ties:
            all_ = math.fsum(w for ws in t.values() for w in ws)
            share.append({j: math.fsum(ws) / all_ for j, ws in t.items()})
        out = []
        for i, mine in enumerate(share):
            through = {j: [p] for j, p in mine.items()}
            for q, p in mine.items():
                for j, x in share[q].items():
                    if j in mine:
                        through[j].append(p * x)
            out.append(math.fsum(math.fsum(x) ** 2 for x in through.values()) if mine else math.nan)
        return out
    return rule


AGAIN = {"constraint": burt_constraint(False), "constraint_weighted": burt_constraint(True)}
AGAIN_TOL = 1e-12               # relative and absolute
