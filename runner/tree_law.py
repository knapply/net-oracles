"""Whether a sample of random spanning trees can come from the law it is said to come from: a tree with
probability proportional to the product of its weights (Kirchhoff).

Four tests, each against probabilities that are computed and never estimated:

- edges: in how many of the drawn trees an edge lies, against the binomial law of its probability, its weight times
  the resistance between its ends (Kirchhoff's theorem, in double precision). Every edge, on both sides.
- sum: the chances of all drawn edges added up, so that many small shifts to likely or to unlikely edges count
  together. The chance of a sum as far out is bounded by Chernoff's inequality, whose moments Kirchhoff's determinant
  gives exactly: with every weight w turned into w exp(t c), the total weight of the trees over what it was is the
  mean of exp(t times the sum of c over a tree). It refuses minimum spanning trees of random weights, which no single edge
  shows, on some networks of about 80 nodes and more; on smaller ones they pass (harness/manifest/trees_random.yaml).
- trees: how often each spanning tree was drawn, where the network has at most MOST_TREES of them, which are then listed.
- shapes: how often a tree of each shape was drawn (the sorted degrees of its nodes), on the same networks. A law can
  give every edge its probability and still be wrong: paths alone, on a complete network.

The false alarm. An answer is refused where one of its counts lies so far out that a right sample has a count as far out,
on that side, with a chance below LEVEL / (NETWORKS * 4 * 2 * the number of counts in its test). By the sum of the chances a right
library is refused on any network of a run with a chance of at most LEVEL, whatever the dependence of the counts: 1 in
10,000. The draws of a library are fixed by its seeds, so it is refused always or never; the chance is over libraries.

What passes. Fifty trees tell little: Law.says gives for each network how far an edge may be from its probability and pass.
Beyond MOST_TREES trees nothing but the edges is tested, and a wrong law with the right edges passes there."""
import math

from runner import optima

LEVEL = 1e-4             # the chance that a right library is refused anywhere in a run
NETWORKS = 100           # more than the answers of a run that are tested: 24 undirected networks and 9 weighted ones, again renamed, and those made in the run
MOST_TREES = 3000
TESTS = ("edges", "sum", "trees", "shapes")


def edge_chances(n, edges):
    """The probability of each edge (ends, weight) of a connected network to lie in a random spanning tree: weight times
    resistance, from the inverse of the Laplacian without node 0 (Gauss and Jordan)."""
    k = n - 1
    a = [[0.0] * (2 * k) for _ in range(k)]
    for i in range(k):
        a[i][k + i] = 1.0
    for x, y, w in edges:
        if x != y:
            for u, v in ((x, y), (y, x)):
                if u:
                    a[u - 1][u - 1] += w
                    if v:
                        a[u - 1][v - 1] -= w
    for i in range(k):
        top = a[i]
        d = top[i]
        a[i] = top = [z / d for z in top]
        for j in range(k):
            f = a[j][i]
            if j != i and f:
                a[j] = [z - f * t for z, t in zip(a[j], top)]

    def g(u, v):
        return a[u - 1][k + v - 1] if u and v else 0.0
    return [0.0 if x == y else min(1.0, max(0.0, w * (g(x, x) + g(y, y) - 2 * g(x, y)))) for x, y, w in edges]


def spanning_trees(n, edges, most=MOST_TREES):
    """{the edge numbers of a tree: its weight} of every spanning tree, or None where there are more than `most`."""
    out = {}

    def grow(i, group, picked, weight):
        """Edges i, i + 1, .. are open; `group` names the part each node is in. False: too many."""
        if len(picked) == n - 1:
            out[tuple(picked)] = weight
            return len(out) <= most
        rest = list(group)                                 # whether the edges left can still join the parts
        for x, y, _w in edges[i:]:
            if rest[x] != rest[y]:
                rest = [rest[x] if z == rest[y] else z for z in rest]
        if len(set(rest)) > 1:
            return True
        x, y, w = edges[i]
        if group[x] != group[y] and w > 0:
            if not grow(i + 1, [group[x] if z == group[y] else z for z in group], picked + [i], weight * w):
                return False
        return grow(i + 1, group, picked, weight)
    return out if grow(0, list(range(n)), [], 1.0) else None


def shape(n, ends):
    d = [0] * n
    for x, y in ends:
        d[x] += 1
        d[y] += 1
    return tuple(sorted(d))


def tail(k, n, p):
    """The chance that a count of `n` draws, each a hit with chance p, is as far out as k on k's side."""
    if p <= 0 or p >= 1:
        return 1.0 if k == (n if p >= 1 else 0) else 0.0
    each = [math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * math.log(p)
                     + (n - i) * math.log1p(-p)) for i in range(n + 1)]
    return min(1.0, math.fsum(each[:k + 1]), math.fsum(each[k:]))


def bar(counts):
    """The chance below which one of `counts` counts is refused."""
    return LEVEL / (NETWORKS * len(TESTS) * 2 * max(1, counts))


def allowed(n, p, counts):
    """(least, most) of the counts of n draws that pass."""
    ok = [k for k in range(n + 1) if tail(k, n, p) >= bar(counts)]
    return ok[0], ok[-1]


class Law:
    """What is computed once of a network: `edges` are (end, end, weight), a sample names them by their numbers."""

    def __init__(self, n, edges):
        self.n, self.edges = n, edges
        self.p = edge_chances(n, edges)
        self.trees = self.shapes = None
        if optima.log_trees(n, [(x, y, 1.0) for x, y, w in edges if w > 0]) < math.log(MOST_TREES + 0.5):
            weights = spanning_trees(n, edges)
            total = math.fsum(weights.values())
            self.trees = {t: w / total for t, w in weights.items()}
            self.shapes = {}
            for t, p in self.trees.items():
                self.shapes.setdefault(self.shape(t), []).append(p)
            self.shapes = {s: math.fsum(ps) for s, ps in self.shapes.items()}

    def shape(self, tree):
        return shape(self.n, [self.edges[e][:2] for e in tree])

    def moments(self, t):
        """The logarithm of the mean of exp(t times the chances of a tree's edges added up)."""
        return optima.log_trees(self.n, [(x, y, w * math.exp(t * p)) for (x, y, w), p in zip(self.edges, self.p)]) - self.base

    def sum_tail(self, total, n):
        """A bound of the chance that the chances of the edges of n trees add up to as far out as `total`, on its side."""
        off = total - n * math.fsum(p * p for p in self.p)
        if abs(off) < 1e-6 * n:
            return 1.0
        self.base = optima.log_trees(self.n, self.edges)
        h = 1e-2
        spread = (self.moments(h) + self.moments(-h)) / (h * h)
        if spread < 1e-9:
            return 1.0
        best = 0.0                                         # any t of the right sign bounds it: a few near the best one
        for k in (0.6, 0.8, 1.0, 1.25, 1.6):
            t = k * off / (n * spread)
            best = min(best, n * self.moments(t) - t * total)
        return math.exp(best)

    def sum_refused(self, sample):
        n, total = len(sample), math.fsum(self.p[e] for t in sample for e in t)
        chance = self.sum_tail(total, n)
        if chance < bar(1):
            return (f"the exact chances of the edges drawn add up to {total / n:.4g} a tree, where the law gives "
                    f"{math.fsum(p * p for p in self.p):.4g} (a sum as far out has a chance of {chance:.1e} at most)")
        return ""

    def refused(self, sample):
        """Why the sample (a sorted tuple of edge numbers per tree) is none of this law, or ""."""
        n = len(sample)
        seen = [0] * len(self.edges)
        for t in sample:
            for e in t:
                seen[e] += 1
        what = [("edges", {e: (seen[e], p) for e, p in enumerate(self.p)})]
        if self.trees is not None:
            for name, law, of in (("trees", self.trees, sample), ("shapes", self.shapes, [self.shape(t) for t in sample])):
                count = {}
                for x in of:
                    count[x] = count.get(x, 0) + 1
                what.append((name, {x: (count.get(x, 0), p) for x, p in law.items()} |
                             {x: (k, 0.0) for x, k in count.items() if x not in law}))
        for name, counts in what:
            if name == "trees" and (why := self.sum_refused(sample)):
                return why
            asked = {}
            for x, (k, p) in counts.items():
                if (k, p) not in asked:
                    asked[k, p] = tail(k, n, p)
                if asked[k, p] < bar(len(counts)):
                    label = {"edges": "edge", "trees": "the tree of edges", "shapes": "a tree with the degrees"}[name]
                    where = f"{self.edges[x][0]}-{self.edges[x][1]}" if name == "edges" else " ".join(map(str, x))
                    return (f"{label} {where} {'is in' if name == 'edges' else 'is'} {k} of the {n} trees, where its chance is "
                            f"{p:.3g} (a count as far out has a chance of {asked[k, p]:.1e})")
        return "" if self.trees is not None else self.sum_refused(sample)

    def says(self, n):
        """What a passed sample of n trees was held to, in words."""
        free = [p for p in self.p if 1e-9 < p < 1 - 1e-9]
        if not free:
            return "the network has one spanning tree, so that nothing is random"
        p = min(free, key=lambda x: abs(x - 0.5))
        lo, hi = allowed(n, p, len(self.p))
        text = f"held to the exact chance of each edge (one of {p:.2f} may be in {lo} to {hi} of the {n} trees) and to their sum"
        if self.trees is None:
            return text + f"; with more than {MOST_TREES} trees nothing else, so a wrong law with the right edges passes"
        return text + f", and to that of each of the {len(self.trees)} trees and {len(self.shapes)} shapes; a law nearer than that is not told apart"
