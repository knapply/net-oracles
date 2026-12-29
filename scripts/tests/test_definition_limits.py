"""The definitions that go beyond 200 nodes where their cost lets them: each is held, on small random networks, to the
formula taken literally over all pairs or triples of nodes, as the scripts did before; on larger networks each entry goes as
far as its own cost, and says so where it ends. Wrong recurrences and counts are planted.

    python3 -m unittest scripts.tests.test_definition_limits
"""
import importlib
import itertools
import math
import random
import sys
import unittest
from collections import Counter
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import common  # noqa: E402
import unit  # noqa: E402

core, topo, desc, pos, roles, spatial, paths, dist, readings = SCRIPTS = [importlib.import_module(f"{n}_definition_oracle") for n in (
    "core", "topography", "descriptive", "positions", "roles", "spatial", "paths", "distance_measures", "readings")]
MANIFEST = common.load_manifest()
_NAMES = iter(range(10 ** 6))


def network(n, edges, directed=False, weights=None):
    tags = sorted(common.structure_tags(n, list(edges), directed, weights, None) | {"directed" if directed else "undirected"})
    return common.Fixture(f"limits{next(_NAMES)}", n, directed, weights is not None, tags, [a for a, _ in edges], [b for _, b in edges], weights)


def drawn(rng, n, m, directed, weighted=True):
    return network(n, [(rng.randrange(n), rng.randrange(n)) for _ in range(m)], directed, [rng.choice([.1, .5, 1, 2.5]) for _ in range(m)] if weighted else None)


def small(seed, count=60):
    rng = random.Random(seed)
    for i in range(count):
        n = rng.randint(1, 8)
        yield drawn(rng, n, rng.randint(0, 3 * n), i % 2 == 0)


def ask(module, entry, fx):
    return unit.answer(module, entry, MANIFEST[entry], fx)


def cells(fx, weighted=False):
    """The full matrix of ties without loops, parallel edges added."""
    a = [[Fraction(0)] * fx.n for _ in range(fx.n)]
    for s, t, w in zip(fx.src, fx.tgt, fx.weights if weighted else itertools.repeat(1)):
        if s != t:
            a[s][t] += Fraction(w)
            if not fx.directed:
                a[t][s] += Fraction(w)
    return a


def reached(fx, both=False):
    """The recurrence of harness/closure.py cell by cell."""
    n = range(fx.n)
    r = [[i == j for j in n] for i in n]
    for a, b in zip(fx.src, fx.tgt):
        r[a][b] = True
        if both or not fx.directed:
            r[b][a] = True
    for k, i, j in itertools.product(n, repeat=3):
        r[i][j] = r[i][j] or r[i][k] and r[k][j]
    return r


def literal(entry, fx):
    """The value of the entry from its formula over all pairs or triples of nodes."""
    n, nodes, a = fx.n, range(fx.n), cells(fx)
    if entry == "triad_census":
        arc = {(i, j) for i in nodes for j in nodes if a[i][j]}
        found = Counter(core.classify(t, arc) for t in itertools.combinations(nodes, 3))
        return [float(found[x]) for x in ("003", "012", "102", "021D", "021U", "021C", "111D", "111U", "030T", "030C", "201", "120D", "120U", "120C",
                                          "210", "300")]
    if entry.startswith("reachability"):
        r = reached(fx, entry.endswith("all"))
        return [float(sum(r[v][i] if entry.endswith("in") else r[i][v] for v in nodes if v != i)) for i in nodes]
    if entry.startswith(("components", "fragmentation")):
        r = reached(fx, not entry.endswith("strong"))
        same = [[r[i][j] and r[j][i] for j in nodes] for i in nodes]
        if entry.startswith("components"):
            return [float(same[i].index(True)) for i in nodes]
        return [float(Fraction(sum(not x for row in same for x in row), n * (n - 1)))] if n > 1 else [math.nan]
    if entry == "reciprocity_dyadic":
        same = sum(bool(a[i][j]) == bool(a[j][i]) for i, j in itertools.combinations(nodes, 2))
        return [float(Fraction(same, math.comb(n, 2)))] if n > 1 else [math.nan]
    if entry == "brokerage":
        out = [[0] * 5 for _ in nodes]
        for i, j, k in itertools.permutations(nodes, 3):
            if a[i][j] and a[j][k] and not a[i][k]:
                x, y, z = i % 3, j % 3, k % 3
                out[j][0 if x == y == z else 1 if x == z else 2 if x == y else 3 if y == z else 4] += 1
        return [tuple([*r, sum(r)]) for r in out]
    a = cells(fx, entry.endswith("weighted"))
    z = [[a[i][j] + a[j][i] for j in nodes] for i in nodes]
    p = [[x / sum(r) if sum(r) else Fraction(0) for x in r] for r in z]
    out = []
    for i in nodes:
        near = [j for j in nodes if z[i][j]]
        if entry.startswith("constraint"):
            x = sum((p[i][j] + sum(p[i][q] * p[q][j] for q in nodes if q not in (i, j))) ** 2 for j in near)
        else:
            x = sum(1 - sum(p[i][q] * z[j][q] / max(z[j]) for q in nodes if q not in (i, j)) for j in near)
        out.append(float(x) if near else math.nan)
    return out


LITERAL = {core: ["triad_census"], desc: ["reachability", "reachability_in", "reachability_all", "reciprocity_dyadic"],
           topo: ["components_weak", "components_strong", "fragmentation", "fragmentation_strong"],
           pos: ["constraint", "constraint_weighted", "effective_size", "effective_size_weighted", "brokerage"]}


def wrong(seed=5):
    """The entries whose script differs from the literal formula on some drawn network."""
    return {e for fx in small(seed) for module, names in LITERAL.items() for e in names
            if common.applies(MANIFEST[e], fx) and repr(ask(module, e, fx)) != repr(literal(e, fx))}


class TheSameAsLiterally(unittest.TestCase):
    def test_on_small_networks(self):
        self.assertEqual(wrong(), set())

    def test_plant_a_closure_that_leaves_out_the_last_node(self):
        def short(n, arcs):
            reach = [1 << i for i in range(n)]
            for a, b in arcs:
                reach[a] |= 1 << b
            for k in range(n - 1):
                reach = [r | reach[k] if r >> k & 1 else r for r in reach]
            return reach
        with mock.patch.object(desc, "closure", short), mock.patch.object(topo, "closure", short):
            self.assertLessEqual({"reachability", "reachability_in", "reachability_all", "components_weak", "fragmentation"}, wrong())

    def test_plant_a_triad_told_wrongly(self):
        right = core.classify

        def swapped(nodes, arc):
            return {"021D": "021U", "021U": "021D"}.get(right(nodes, arc), right(nodes, arc))
        fx = network(3, [(0, 1), (0, 2)], True)
        want = literal("triad_census", fx)
        with mock.patch.object(core, "classify", swapped):
            self.assertNotEqual(ask(core, "triad_census", fx), want)

    def test_readings_over_the_ties(self):
        """NetworkX's holes and BCT's clustering, where neither has a rule of its own: a network without loops is the definition's."""
        rng = random.Random(9)
        for i in range(40):
            n = rng.randint(3, 8)
            fx = network(n, [e for e in itertools.combinations(range(n), 2) if rng.random() < .5])
            if not fx.src:
                continue
            for e in ("constraint", "effective_size"):
                got, want = ask(readings, f"{e}_as_networkx", fx), ask(pos, e, fx)
                self.assertTrue(all(x != x and y != y or abs(x - y) <= 1e-12 for x, y in zip(got, want, strict=True)), (e, got, want))
            got, want = ask(readings, "average_clustering_zero_as_bct", fx), ask(desc, "average_clustering_zero", fx)
            self.assertAlmostEqual(got[0], want[0], 12)


class Large(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = random.Random(626)
        cls.fx = drawn(rng, 626, 930, True)
        cls.und = drawn(rng, 1449, 2545, False)

    def test_degrees_and_density_are_counts(self):
        for fx in (self.fx, self.und):
            arcs = list(zip(fx.src, fx.tgt))
            self.assertTrue(any(a == b for a, b in arcs))
            ends = Counter(fx.src) + Counter(fx.tgt)
            self.assertEqual(ask(core, "degree_all", fx), [float(ends[v]) for v in range(fx.n)])
            plain = sum(a != b for a, b in arcs)
            possible = fx.n * (fx.n - 1) / (1 if fx.directed else 2)
            self.assertEqual(ask(topo, "density", fx), [plain / possible])
            self.assertEqual(ask(readings, "density_as_igraph", fx), [len(arcs) / possible])
        plain = [(a, b) for a, b in zip(self.fx.src, self.fx.tgt) if a != b]
        for way, end in (("out", 0), ("in", 1)):
            for tool, its in (("sna", plain), ("bct", set(plain))):
                count = Counter(e[end] for e in its)
                self.assertEqual(ask(readings, f"degree_{way}_as_{tool}", self.fx), [float(count[v]) for v in range(626)])

    def test_entries_that_go_on(self):
        for module, names in {**LITERAL, roles: ["hierarchy", "bridging_coefficient"], dist: ["dm_local_efficiency"],
                              desc: ["clustering", "clustering_barrat", "cut_points", "bridges", "reachability", "reciprocity_correlation"],
                              paths: ["paths_count_unweighted", "paths_multi_source_weighted"], spatial: ["spatial_edge_lengths_pl3"]}.items():
            for e in names:
                fx = next((x for x in (self.fx, self.und) if common.applies(MANIFEST[e], x)), None)
                self.assertTrue(ask(module, e, fx), e)

    def test_each_ends_where_its_own_cost_does(self):
        """A clique of 201 nodes is no larger than others that are answered, and has more ties; the rest needs all pairs."""
        clique = network(201, list(itertools.permutations(range(201), 2)), True, [1.0] * 40200)
        path = network(5001, [(i, i + 1) for i in range(5000)], True, [1.0] * 5000)
        for module, e, fx, why in ((core, "betweenness", clique, "steps along an arc from the nodes"), (core, "betweenness", path, "1000 nodes"),
                                   (core, "triad_census", clique, "triples with a tied pair"), (pos, "constraint", clique, "pairs of contacts"),
                                   (roles, "hierarchy", clique, "pairs of contacts"), (topo, "components_weak", path, "5000 nodes"),
                                   (desc, "reachability", path, "3000 nodes"), (desc, "cut_points", path, "steps to delete each node"),
                                   (paths, "paths_count_unweighted", path, "steps along an arc from one node"),
                                   (spatial, "spatial_edge_lengths_pl3", clique, "25000 edges"), (topo, "closeness", self.fx, "200 nodes"),
                                   (desc, "distances", self.fx, "200 nodes"), (pos, "concor", self.fx, "200 nodes"),
                                   (roles, "edge_betweenness", self.fx, "200 nodes"), (dist, "dm_center", self.fx, "200 nodes")):
            with self.assertRaisesRegex(unit.Declined, f"^more than .*{why}"):
                ask(module, e, fx)
        for e in ("degree_all", "degree_out"):
            self.assertEqual(set(ask(core, e, clique)), {400.0 if e == "degree_all" else 200.0})


if __name__ == "__main__":
    unittest.main()
