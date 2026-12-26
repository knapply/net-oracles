"""One small worked example for each of the best known measures (data/examples.json).

    python3 scripts/examples.py write|check

Every number is computed here from the definition, in exact fractions where the definition has them, on a network small
enough to follow with a pencil; none comes from a tool. The network is the smallest found that shows where conventions
part. scripts/tests/test_examples.py computes the values again by other means.
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "examples.json"


class Net:
    """A network written as 'ab bc c>d': ab is an undirected edge, a>b a directed one; a letter alone is a node."""
    def __init__(self, text: str):
        self.text, self.nodes, self.edges, self.directed = text, [], [], ">" in text
        for w in text.split():
            ends = w.replace(">", "")
            for v in ends:
                if v not in self.nodes: self.nodes.append(v)
            if len(ends) == 2: self.edges.append((ends[0], ends[1]))
        self.nodes.sort(); self.n, self.m = len(self.nodes), len(self.edges)
        self.out = {v: set() for v in self.nodes}
        for a, b in self.edges:
            self.out[a].add(b)
            if not self.directed: self.out[b].add(a)

    def dist(self, s):
        d, q = {s: 0}, [s]
        for u in q:
            for v in sorted(self.out[u]):
                if v not in d: d[v] = d[u] + 1; q.append(v)
        return d

    def paths(self, s, t):
        d = self.dist(s)
        if t not in d: return []
        done, todo = [], [[s]]
        while todo:
            p = todo.pop()
            if p[-1] == t: done.append(p); continue
            todo += [p + [v] for v in self.out[p[-1]] if d.get(v) == len(p) and v not in p]
        return done

    def parts(self):
        left, out = set(self.nodes), []
        while left:
            c = set(self.dist(min(left))); out.append(sorted(c)); left -= c
        return out


def num(x) -> str:
    if isinstance(x, F): return str(x) if x.denominator == 1 else "%s (%.4g)" % (x, float(x))
    return "%.4g" % x


def by(g, f, nodes=None) -> str:
    return ", ".join("%s %s" % (v, num(f(v))) for v in nodes or g.nodes)


def between(g, v):
    t = F(0)
    for s, e in itertools.combinations([x for x in g.nodes if x != v], 2):
        ps = g.paths(s, e)
        if ps: t += F(sum(v in p for p in ps), len(ps))
    return t


def power(step, x, rounds=3000):
    for _ in range(rounds): x = step(x)
    return x


def leading(g):
    def step(x):
        y = {v: x[v] + sum(x[u] for u in g.out[v]) for v in g.nodes}   # adding x keeps a two-sided network from swinging
        s = max(y.values()); return {v: y[v] / s for v in y}
    return power(step, {v: 1.0 for v in g.nodes})


def pagerank(g, d=0.85):
    def step(x):
        hang = sum(x[v] for v in g.nodes if not g.out[v])
        return {v: (1 - d + d * hang) / g.n + d * sum(x[u] / len(g.out[u]) for u in g.nodes if v in g.out[u]) for v in g.nodes}
    return power(step, {v: 1 / g.n for v in g.nodes})


def tri(g, v): return sum(b in g.out[a] for a, b in itertools.combinations(sorted(g.out[v]), 2))


def local(g, v):
    k = len(g.out[v]); return F(2 * tri(g, v), k * (k - 1)) if k > 1 else None


def modularity(g, groups):
    return sum(F(sum(a in c and b in c for a, b in g.edges), g.m) - F(sum(len(g.out[v]) for v in c), 2 * g.m) ** 2 for c in groups)


def constraint(g, v):
    p = lambda a, b: F(b in g.out[a], len(g.out[a]))
    return sum((p(v, j) + sum(p(v, q) * p(q, j) for q in g.out[v] if q != j)) ** 2 for j in g.out[v])


def partitions(xs):
    if not xs: yield []; return
    for p in partitions(xs[1:]):
        yield [[xs[0]]] + p
        for i in range(len(p)): yield p[:i] + [[xs[0]] + p[i]] + p[i + 1:]


def core(g, v):
    best = 0
    for r in range(1, g.n + 1):
        for s in itertools.combinations(g.nodes, r):
            if v in s: best = max(best, min(len(g.out[u] & set(s)) for u in s))
    return best


def cliques(g):
    full = [set(s) for r in range(1, g.n + 1) for s in itertools.combinations(g.nodes, r) if all(b in g.out[a] for a, b in itertools.combinations(s, 2))]
    return sorted("".join(sorted(c)) for c in full if not any(c < o for o in full))


def make() -> dict:
    X = {}

    def add(concept, net, say): X[concept] = {"network": net, "text": say(Net(net))}
    path, tail, two = "ab bc cd", "ab ac bc cd", "ab bc de"
    ds = lambda g, v: sum(g.dist(v).values())
    comp = lambda g, v: len(g.dist(v)) - 1
    add("degree", "aa ab bc", lambda g: "b has degree 2 and c has 1. The loop at a has both its ends there, so a has degree 3; a tool that counts a loop once gives 2.")
    add("betweenness", path, lambda g: "As a count of pairs: %s. b lies between a and c and between a and d. Divided by the %d pairs of other nodes, b has %s. A tool that counts each pair in both directions gives %s for b." % (by(g, lambda v: between(g, v)), 3, num(between(g, "b") / 3), num(2 * between(g, "b"))))
    add("edge_betweenness", path, lambda g: "ab lies on the paths of 3 pairs (a with b, c and d), bc on 4, cd on 3. Divided by the 6 pairs of nodes, bc has %s." % num(F(4, 6)))
    add("closeness", two, lambda g: "b reaches a and c at distance 1. Over the nodes it reaches: 2/2 = 1. d reaches only e and also gets 1/1 = 1. Scaled by the share of nodes reached (2 of 4, and 1 of 4), b has %s and d has %s. A tool that sums infinite distances gives 0 for every node." % (num(F(comp(g, "b"), 4) * F(comp(g, "b"), ds(g, "b"))), num(F(comp(g, "d"), 4) * F(comp(g, "d"), ds(g, "d")))))
    add("harmonic_centrality", two, lambda g: "a has 1/1 + 1/2 = %s, b has 2, d has 1: a node that cannot be reached adds 0. Divided by the 4 other nodes, a has %s." % (num(sum(F(1, x) for x in g.dist("a").values() if x)), num(sum(F(1, x) for x in g.dist("a").values() if x) / 4)))

    def eig(g):
        x = leading(g); s, n2 = sum(x.values()), math.sqrt(sum(v * v for v in x.values()))
        return "With the largest score set to 1: %s. With length 1, c has %s; with sum 1, %s. The ratios are the same, only the scale differs." % (by(g, x.get), num(x["c"] / n2), num(x["c"] / s))
    add("eigenvector_centrality", tail, eig)

    def katz(g):
        a = .1; x = power(lambda x: {v: 1 + a * sum(x[u] for u in g.out[v]) for v in g.nodes}, {v: 1.0 for v in g.nodes}, 200)
        n2 = math.sqrt(sum(v * v for v in x.values()))
        return "With alpha 0.1 and the constant 1: %s. Scaled to length 1, b has %s. Without the constant's own 1, b has %s." % (by(g, x.get), num(x["b"] / n2), num(x["b"] - 1))
    add("katz_centrality", "ab bc", katz)
    add("pagerank", "a>b b>c", lambda g: "With d = 0.85: %s. c has no outgoing edge, so the surfer jumps from it to any node; a tool that drops such a surfer gives scores that do not sum to 1." % by(g, pagerank(g).get))

    def hits(g):
        h = {v: 1.0 for v in g.nodes}
        for _ in range(300):
            a = {v: sum(h[u] for u in g.nodes if v in g.out[u]) for v in g.nodes}; h = {v: sum(a[u] for u in g.out[v]) for v in g.nodes}
            s = sum(h.values()); h = {v: h[v] / s for v in h}
        s = sum(a.values()); a = {v: a[v] / s for v in a}
        return "Scaled to sum 1, the hubs are %s and the authorities %s. d is pointed to by both hubs. Tools also scale to length 1 or to a largest score of 1." % (by(g, h.get, "ab"), by(g, a.get, "cd"))
    add("hits", "a>c a>d b>d", hits)
    add("density", "aa ab bc", lambda g: "Without the loop: 2 edges of 3 possible, %s. With loops allowed: 3 of 6, %s." % (num(F(2, 3)), num(F(3, 6))))
    add("reciprocity", "a>b b>a a>c", lambda g: "Of 3 edges, 2 are answered: %s. Of the 2 tied pairs, 1 is mutual: %s. Both are called reciprocity." % (num(F(2, 3)), num(F(1, 2))))
    add("dyad_census", "a>b b>a a>c", lambda g: "Of the 3 pairs, ab is mutual, ac is one-way and bc is null: 1, 1, 1.")
    add("triad_census", "a>b b>c c>a", lambda g: "There is one set of three nodes, a cycle: type 030C has count 1 and the other 15 types 0.")
    add("triangle_count", tail, lambda g: "One triangle in the network, abc. Counted at each node: a 1, b 1, c 1, d 0, which sums to 3.")
    add("global_transitivity", tail, lambda g: "5 connected triples (one at a, one at b, three at c), of which the triangle closes 3: %s. The mean of the local coefficients is another number, %s." % (num(F(3, 5)), num(sum(local(g, v) or F(0) for v in g.nodes) / 4)))
    add("local_clustering", tail, lambda g: "a and b have 1; c has %s, since one of its 3 pairs of neighbors is tied; d has one neighbor and no value. The mean is %s over the three nodes that have a value, and %s with 0 for d." % (num(local(g, "c")), num(sum(local(g, v) for v in "abc") / 3), num(sum(local(g, v) for v in "abc") / 4)))
    add("mean_distance", two, lambda g: "4 pairs are joined by a path, with distances 1, 1, 2, 1: the mean is %s. The other 6 pairs have no path; a tool that counts those as infinite has no finite mean." % num(F(5, 4)))
    add("diameter", two, lambda g: "Within the components the longest distance is 2 (a to c). The network is not connected: read strictly the diameter is infinite, and tools return 2, infinity or an error.")
    add("eccentricity", path, lambda g: ", ".join("%s %d" % (v, max(g.dist(v).values())) for v in g.nodes) + ". The smallest, 2, is the radius and the largest, 3, the diameter.")
    add("radius", path, lambda g: "The eccentricities are 3, 2, 2, 3, so the radius is 2. It is not half the diameter, which is 3.")
    add("wiener_index", path, lambda g: "The distances of the 6 pairs are 1, 1, 1, 2, 2, 3: the sum is 10. A tool that counts each pair in both directions gives 20.")
    add("global_efficiency", two, lambda g: "The sum of 1/distance over the pairs is 1 + 1 + 1/2 + 1 = 7/2; divided by all 10 pairs: %s. A pair without a path adds 0." % num(F(7, 20)))
    add("local_efficiency", tail, lambda g: "The neighbors of a (b and c) are tied: 1. The same holds for b. Of the 3 pairs of neighbors of c one is tied: %s. d has one neighbor: 0. The mean is %s." % (num(F(1, 3)), num(F(7, 12))))
    add("connected_components", "a>b b>c c>b", lambda g: "Weakly, all three nodes form 1 component. Strongly there are 2: b with c, and a alone, since no path leads back to a.")
    add("k_core", tail, lambda g: ", ".join("%s %d" % (v, core(g, v)) for v in g.nodes) + ". c has degree 3, but only the triangle keeps two ties for each of its members, so its core number is 2.")
    add("k_truss", tail, lambda g: "The edges of the triangle lie in one triangle each and form the 3-truss; cd is only in the 2-truss. Some authors number by triangles and call these 1 and 0.")
    add("maximal_cliques", tail, lambda g: "%s. ab is a clique too, but not maximal: c could join." % " and ".join(cliques(g)))
    add("structural_equivalence", "ac bc cd", lambda g: "a, b and d have the same neighbor, c, and are equivalent: the distance between their profiles is 0. If a and b were also tied to each other, their rows would differ in the places of a and b themselves, and tools differ on whether these places count.")

    def constr(g): return "c has %s; a and b, who are tied to c and to each other, have %s; d has %s. The sum counts how far a node's contacts lead to the same people." % (num(constraint(g, "c")), num(constraint(g, "a")), num(constraint(g, "d")))
    add("burt_constraint", tail, constr)
    add("effective_size", tail, lambda g: "c has 3 neighbors with 1 tie among them: 3 - 2*1/3 = %s. Divided by 3, its efficiency is %s." % (num(F(7, 3)), num(F(7, 9))))

    def mod(g):
        q = lambda *c: modularity(g, [set(x) for x in c]); best = max(partitions(g.nodes), key=lambda p: modularity(g, [set(c) for c in p]))
        assert sorted("".join(sorted(c)) for c in best) == ["abc", "def"], best
        return "The groups abc and def have modularity %s, the largest there is. All nodes in one group have 0, and each node alone %s." % (num(q("abc", "def")), num(q(*g.nodes)))
    add("modularity_maximization", "ab ac bc cd de df ef", mod)
    add("girvan_newman", "ab ac bc cd de df ef", lambda g: "cd lies on the shortest paths of 9 pairs, more than any other edge. Removing it leaves the groups abc and def.")
    add("minimum_spanning_tree", "ab ac bc", lambda g: "With the weights ab 1, ac 2 and bc 2 the least total is 3. ab with ac and ab with bc both reach it, so tools can return different trees with the same weight.")
    add("max_flow", "a>b a>c b>d c>d b>c", lambda g: "With capacity 1 on every edge, 2 units go from a to d, one by b and one by c. A method that first sends a unit along a, b, c and d has to take it back from bc to reach 2.")
    add("simrank", "a>b a>c", lambda g: "With the constant 0.8, b and c have the one in-neighbor a, so their similarity is 0.8*1 = 0.8. a has no in-neighbor, and its similarity to b is 0.")
    add("link_prediction", tail, lambda g: "a and d share one neighbor, c. Common neighbors 1; Jaccard 1 of 2 = %s; Adamic-Adar 1/ln 3 = %s; resource allocation %s." % (num(F(1, 2)), num(1 / math.log(3)), num(F(1, 3))))
    add("bipartite_projection", "ax bx by cy", lambda g: "Projected on a, b and c: a and b share x, b and c share y, and a and c share nothing. The projection is ab, bc, each with weight 1.")

    def assort(g):
        ends = [(len(g.out[a]), len(g.out[b])) for a, b in g.edges]; ends += [(b, a) for a, b in ends]
        n = len(ends); mx = F(sum(a for a, _ in ends), n)
        r = (F(sum(a * b for a, b in ends), n) - mx ** 2) / (F(sum(a * a for a, _ in ends), n) - mx ** 2)
        return "Correlation of the degrees at the two ends of an edge: %s. In a network where every degree is equal the correlation has no value (0/0)." % num(r)
    add("assortativity_coefficient", tail, assort)

    def info(g):
        r = {("a", "b"): 1, ("b", "c"): 1, ("a", "c"): 2}; tot = lambda v: sum(x for p, x in r.items() if v in p)
        return "The resistances are 1 between neighbors and 2 between a and c. Current-flow closeness, 2 over the sum: %s." % by(g, lambda v: F(2, tot(v)))
    add("information_centrality", "ab bc", info)
    add("vertex_coloring", path, lambda g: "2 colors are enough: a and c in one, b and d in the other. A greedy coloring that takes a, d, b, c in this order needs 3.")
    return X


def text() -> str: return json.dumps(make(), indent=1, ensure_ascii=False, sort_keys=True) + "\n"


def main(argv) -> int:
    if argv == ["write"]: OUT.write_text(text(), encoding="utf-8"); print("wrote", OUT.relative_to(ROOT)); return 0
    if argv == ["check"]:
        if OUT.read_text(encoding="utf-8") == text(): print("data/examples.json: %d examples, current" % len(make())); return 0
        print("data/examples.json is stale: run scripts/examples.py write"); return 1
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
