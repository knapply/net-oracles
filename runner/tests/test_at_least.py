"""The rules of runner/at_least.py: the committed answers beside them, and wrong answers made of these."""
import csv
import json
import math
import random
import sys
import unittest
from unittest import mock
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]
from runner import at_least, objects, words  # noqa: E402
from runner import references as refs  # noqa: E402

GOLDEN = ROOT / "harness/golden"
MOST = 36                       # nodes of the networks that are read here


def network(name):
    d = ROOT / "harness/fixtures" / name
    meta = json.loads((d / "meta.json").read_text())
    with open(d / "edges.csv", newline="") as f:
        rows = list(csv.reader(f))[1:]
    return objects.Graph(meta["n"], meta["directed"], [(int(r[0]), int(r[1]), float(r[2]) if len(r) > 2 else 1.0) for r in rows], True)


def answers(entry, side):
    """(fixture, network, answer as the rule reads it) of every small network with a committed answer."""
    rule = words.OWN[entry, side]
    for p in sorted((GOLDEN / side).glob(f"*/{entry}.csv")):
        name = p.parent.name
        g = network(name)
        if g.n > (MOST if entry != "nxo_prominent_group_members" else 12):
            continue
        rows = refs.parse_golden(str(p))
        if isinstance(rows, list):
            many = [r if isinstance(r, (list, tuple)) else [r] for r in rows]
            yield name, g, many if rule in words.OF_ROWS else [x for r in many for x in r]


def at(i, x):
    """The answer with x at place i, or x(old)."""
    return lambda v: [*v[:i], x(v[i]) if callable(x) else x, *(v[i + 1:] if i != -1 else [])]


def row(i, *r):
    return lambda v: [*v[:i], list(r), *v[i + 1:]]


GROUPS = [row(0, 0.3, 0), row(0, 0.3, 2.5), row(1, 1.0, 3), row(3, -20.0, 2), row(2, math.nan, 2), lambda v: v[:100]]
OFF_STEP = [lambda v: [[v[0][0] + 1e-7, v[0][1]], *v[1:]]]             # unweighted: no whole number of its parts
PLANTS = {
    ("bcapprox_all_weighted", "networkx"): [at(0, lambda x: x + 1), at(-1, -1.0)],
    ("cx_voterank", "networkx"): [lambda v: v[::-1], lambda v: v[:-1], at(0, 0.5), lambda v: [*v, v[0]]],
    ("dm_barycenter_weighted", "networkx"): [lambda v: [], lambda v: [v[0], v[0]], at(0, -1.0)],
    ("cx_reaching_local_weighted", "networkx"): [at(0, lambda x: x * 1.5 + 1), at(-1, -0.1), lambda v: v[1:]],
    ("cx_reaching_global_weighted", "networkx"): [at(0, lambda x: x + 0.5), at(0, -0.1)],
    ("nxo_prominent_group_members", "networkx"): [at(0, lambda x: x + 0.02), at(0, lambda x: x - 0.02), at(1, 0.5), lambda v: v[:2]],
    ("nxo_prominent_greedy", "networkx"): [at(0, lambda x: x + 0.02), at(0, lambda x: x - 0.02), lambda v: [*v, 1.0], at(0, math.nan)],
    ("network_lag_model", "sna"): [at(i, lambda x: x * 1.01 + 0.01) for i in range(5)],
    ("network_error_model", "sna"): [at(i, lambda x: x * 1.01 + 0.01) for i in (0, 1, 3, 4)],
    ("paths_goldberg_radzik_shift", "networkx"): [lambda v: [0.0], lambda v: [math.nan, 1.0]],
    ("color_saturation_largest_first", "definition"): [lambda v: [0.0] * len(v), at(0, 99.0)],
    ("color_connected_sequential_bfs", "definition"): [lambda v: [0.0] * len(v), at(0, 99.0)],
    ("color_connected_sequential_dfs", "definition"): [lambda v: [0.0] * len(v), at(0, 99.0)],
    ("ap_clique_removal", "networkx"): [at(0, 0.0), at(1, 1.0), at(1, 1000.0), at(0, 2.5), lambda v: v[:1]],
    ("ap_large_clique_size", "networkx"): [at(0, 1.0), at(0, 50.0), at(0, 2.5)],
    ("css_consensus_romney_batchelder", "definition"): [at(0, 1.0), at(1, 0.5), lambda v: v[1:]],
    ("cx_load_weighted_definition", "sna"): [at(0, 1e6), at(0, -1.0), lambda v: v[1:]],
    ("epi_sir_continuous", "igraph"): [at(0, 1.5), at(-1, 0.0), at(1, -0.1), lambda v: v[1:]],
    ("ergm_terms_change_sums_undirected_contested", "ergm"): [at(1, lambda x: x * 1.01 + 0.01), at(2, lambda x: x + 1), at(2, lambda x: x + 2 ** 32 * 10 ** 6)],
    ("infomap_codelength", "infomap"): [at(0, 30.0), at(0, -0.1), at(0, math.nan)],
    ("infomap_quality", "igraph"): [at(0, 30.0), at(0, -0.1)],
    ("voronoi_radius1", "pyigraph"): [at(0, 0.5), at(-1, -1.0), lambda v: v[1:]],
    ("transitivity", "jgrapht"): [at(0, lambda x: x + 1e-9), at(0, lambda x: x / 2), at(0, math.nan), lambda v: [*v, 1.0]],
    **{(e, "gephi"): [at(0, lambda x: x + 3e-9), at(-1, lambda x: x - 3e-9), at(0, math.nan), lambda v: [x / 2 for x in v], lambda v: [*v, 1.0]]
       for e in ("eigenvector", "eigenvector_undirected")},
    ("louvain_quality", "gephi"): [at(0, 1.0), at(0, -1.5), at(0, math.nan)],
    **{k: GROUPS + ([] if k[0].endswith("weighted") else OFF_STEP) for k in words.SAMPLES},
}


class AtLeast(unittest.TestCase):
    def test_every_rule_has_its_plants(self):
        self.assertEqual(set(PLANTS), set(words.AT_LEAST))

    def test_every_block_in_words_has_a_rule_or_the_reason_why_not(self):
        lines = (ROOT / "harness/declared_unchecked.tsv").read_text().splitlines()
        listed = {tuple(x.split("\t")[:2]) for x in lines if x and not x.startswith("#")} - {("entry", "oracle")}
        self.assertEqual({k for k in listed if not words.judged(*k)}, set(words.NO_RULE))
        self.assertLessEqual(set(words.AT_LEAST) - set(words.BESIDE), listed)
        self.assertFalse(set(words.BESIDE) & listed)

    def test_a_rule_that_only_refuses_finds_no_answer_right(self):
        for (entry, side) in PLANTS:
            if words.judged(entry, side) == "refused" and entry != "infomap_quality":
                self.assertEqual({words.verdict(entry, side, g, v) for _n, g, v in answers(entry, side)}, {None}, entry)

    def test_no_committed_answer_is_wrong_and_every_plant_is(self):
        for (entry, side), plants in PLANTS.items():
            met = [0] * len(plants)
            for name, g, v in answers(entry, side):
                block = {"differs_on": ["cycle7_dir"]}
                self.assertIn(words.told(entry, side, g, v, block, name), ("", None), (entry, side, name))
                if not v or not any(a != b for a, b, _w in g.edges):
                    continue
                for i, plant in enumerate(plants):
                    if not met[i] and words.told(entry, side, g, plant(list(v)), block, name):
                        met[i] = 1
            self.assertTrue(all(met), (entry, side, met))


class AGroupWithoutATie(unittest.TestCase):
    """Every group has the betweenness 0 there: NetworkX's group of no nodes is not the only answer (F291)."""

    def test_any_group_is_an_answer(self):
        for entry, k in (("nxo_prominent_greedy", 3), ("nxo_prominent_group_members", 2)):
            def said(*v):
                return words.verdict(entry, "networkx", objects.Graph(6, False, [(1, 1, 1.0)], True), list(v))
            for good in ((0.0,), (0.0, 0.0, 4.0, 5.0)[:k + 1], (0.0, 1.0, 2.0, 3.0)[:k + 1]):
                self.assertEqual(said(*good), "", (entry, good))
            for bad in ((), (0.1,), (math.nan,), (0.5, 0.0, 1.0, 2.0)[:k + 1], (0.0, 1.0), (0.0, 1.0, 1.0, 2.0)[:k + 1] if k == 3 else (0.0, 1.0, 1.0),
                        (0.0, 1.0, 9.0, 2.0)[:k + 1], (0.0, 1.0, 2.5, 3.0)[:k + 1], (0.0, 1.0, math.nan, 3.0)[:k + 1], (0.0, 0.0, 1.0, 2.0, 3.0), (0.0, -1.0, 2.0, 3.0)[:k + 1]):
                self.assertTrue(said(*bad), (entry, bad))
        self.assertTrue(words.verdict("nxo_prominent_group_members", "networkx", objects.Graph(6, False, [], True), [0.0, 3.0, 1.0]))

    def test_no_number_is_not_the_value_of_a_group(self):
        """A path of five nodes and its three inner ones: 1.0 is the value that the rule works out, and no number in its place once passed."""
        path = objects.Graph(5, False, [(v, v + 1, 1.0) for v in range(4)], True)
        self.assertEqual(words.verdict("nxo_prominent_greedy", "networkx", path, [1.0, 1.0, 2.0, 3.0]), "")
        for bad in (math.nan, math.inf, -math.inf, 1.02):
            self.assertIn("the betweenness of the group is 1.0", words.verdict("nxo_prominent_greedy", "networkx", path, [bad, 1.0, 2.0, 3.0]))
            self.assertTrue(words.verdict("nxo_prominent_group_members", "networkx", path, [bad, 1.0, 3.0]), bad)


class TheMeanWeightOfATie(unittest.TestCase):
    """cx_reaching_*_weighted: of parallel ties the strongest alone is on a shortest path; the mean that divides counts it alone, or all."""

    def test_a_doubled_tie_worked_out_by_hand(self):
        # ties 0-1 of 4 and of 2, and 1-2 of 3: the means of the paths are 4, 3.5 and 3, and the mean weight is 7 / 2 or 9 / 3
        for directed, local in ((False, [3.75, 3.5, 3.25]), (True, [3.75, 1.5, 0.0])):
            g = objects.Graph(3, directed, [(0, 1, 4.0), (0, 1, 2.0), (1, 2, 3.0)], True)
            whole = sum(max(local) - x for x in local) / 2
            for entry, sums in (("cx_reaching_local_weighted", local), ("cx_reaching_global_weighted", [whole])):
                def said(v):
                    return words.verdict(entry, "networkx", g, v)
                for mean in (3.5, 3.0):
                    self.assertEqual(said([x / mean for x in sums]), "", (entry, mean))
                for bad in ([x / 3.25 for x in sums], [x / 2 for x in sums], [x / 9 for x in sums], [math.nan] * len(sums), [*sums, 1.0]):
                    self.assertTrue(said(bad), (entry, bad))
            # one mean for a node and the other for the rest
            self.assertTrue(words.verdict("cx_reaching_local_weighted", "networkx", g, [local[0] / 3.5, local[1] / 3, local[2] / 3]))
            self.assertTrue(words.verdict("cx_reaching_local_weighted", "networkx", g, [local[0] / 3, local[1] / 3.5, local[2] / 3.5]))

    def test_without_parallel_ties_there_is_one_mean(self):
        g = objects.Graph(3, False, [(0, 1, 4.0), (1, 2, 3.0)], True)
        self.assertEqual(words.verdict("cx_reaching_local_weighted", "networkx", g, [3.75 / 3.5, 1.0, 3.25 / 3.5]), "")
        self.assertTrue(words.verdict("cx_reaching_local_weighted", "networkx", g, [3.75 / 3, 3.5 / 3, 3.25 / 3]))


class GephisIteration(unittest.TestCase):
    """Finding F014: the iteration followed in blocks of steps, beside the same steps taken one by one."""
    # 13 of the 106 nodes of m005_gnp_sparse, seed 20261229000: another node takes the largest sum after step 4,000
    LATE = 13, [(0, 1), (0, 8), (2, 0), (3, 5), (3, 10), (4, 3), (5, 1), (7, 9), (8, 6), (9, 11), (10, 12), (11, 4), (12, 2)]

    def alone(self, g, runs, either=False):
        b, z, x = np.zeros((g.n, g.n)), np.zeros(g.n), np.ones(g.n)
        for u, v, _w in g.edges:
            b[v, u] += 1
            if not g.directed and u != v:
                b[u, v] += 1
        if either:
            b = np.maximum(b, b.T)
        for _ in range(runs):
            z = z + b @ x
            x = z / z.max()
        return x

    def test_the_blocks_are_the_steps_taken_alone(self):
        rng = random.Random(5)
        for k in range(12):
            n, directed = rng.randint(4, 14), k % 3 > 0
            edges = [(rng.randrange(n), rng.randrange(n), 1.0) for _ in range(rng.randint(n, 2 * n))]
            if k % 3 == 2:                      # without a cycle
                edges = [(min(a, b), max(a, b), 1.0) for a, b, _w in edges if a != b]
            g = objects.Graph(n, directed, edges, False)
            for either in {False, directed}:
                got, _changes = at_least.gephi_iterate(g, either, 60_000)
                self.assertLess(abs(self.alone(g, 60_000, either) - got).max(), 1e-11, (k, either))

    def test_past_a_change_of_the_largest(self):
        g = objects.Graph(self.LATE[0], True, [(a, b, 1.0) for a, b in self.LATE[1]], False)
        got, changes = at_least.gephi_iterate(g, runs=60_000)
        self.assertEqual(changes, 1)
        self.assertLess(abs(self.alone(g, 60_000) - got).max(), 1e-11)
        due, _ = at_least.gephi_iterate(g)
        said = lambda v: words.verdict("eigenvector", "gephi", g, v)                    # noqa: E731
        self.assertEqual(said(due), "")
        i = max(range(g.n), key=lambda k: due[k] * (due[k] < 0.9))
        for d in (1.34e-8, -1.34e-8, 2e-9):
            self.assertTrue(said([x + d * (k == i) for k, x in enumerate(due)]), d)
        self.assertTrue(said(due[:-1]) and said([0.0] * g.n) and said([1.0] * g.n))

    def test_no_word_above_its_size(self):
        g = objects.Graph(401, True, [(0, 1, 1.0)], False)
        self.assertIsNone(words.verdict("eigenvector", "gephi", g, [0.0] * 401))
        self.assertEqual(words.verdict("eigenvector", "gephi", objects.Graph(3, True, [], False), [0.0] * 3), "")


class TriplesWithParallels(unittest.TestCase):
    """Finding F172. Nodes 0, 2 and 4 have six edges each and are joined: JGraphT gave 0.4375 and 0.625 on this network with 60 more
    nodes without edges, of 1000 times, and 1.25 without them."""
    EDGES = [(1, 0), (2, 0), (2, 0), (2, 1), (3, 1), (4, 0), (4, 0), (4, 0), (4, 2), (4, 2), (4, 2)]

    def said(self, x, edges=EDGES, n=65, directed=False):
        return words.verdict("transitivity", "jgrapht", objects.Graph(n, directed, [(a, b, 1.0) for a, b in edges], True), [x])

    def test_the_two_values_of_the_tool_and_no_other(self):
        self.assertEqual([self.said(x) for x in (0.4375, 0.625)], ["", ""])
        for x in (1.25, 0.5, 0.5625, 0.4375 + 1e-9, 0.625 - 1e-9, 0.0, 1.0, math.nan, math.inf, -0.4375):   # 0.5, 0.5625: between them
            self.assertIn("2 values are possible" if math.isfinite(x) else "", self.said(x) or "none", x)
            self.assertTrue(self.said(x), x)
        self.assertEqual([bool(self.said(x, n=5)) for x in (1.25, 0.625, 0.4375)], [False, True, True])

    def test_one_order_of_the_nodes_holds_for_all_triangles(self):
        """3,000 runs of the tool gave 0.75 and 0.875; 0.5, 0.625 and 1 would need another order in each triangle."""
        edges = [(0, 1), (0, 2), (0, 2), (0, 3), (1, 2), (1, 3), (1, 3), (2, 3)]
        self.assertEqual([k / 8 for k in range(13) if self.said(k / 8, edges) == ""], [0.75, 0.875])
        with mock.patch.object(at_least, "TIED", 3):                    # not all orders followed: wider, and still not everything
            self.assertEqual([k / 8 for k in range(13) if self.said(k / 8, edges) == ""], [0.5, 0.625, 0.75, 0.875, 1.0])

    def test_every_order_of_the_nodes(self):
        """Beside the sums over all orders one by one, on random networks of parallel edges and loops."""
        import random
        from fractions import Fraction
        from itertools import combinations, permutations
        rng, several = random.Random(3), 0
        for _ in range(150):
            n = rng.randint(4, 6)
            edges = [(a, b) for a, b in combinations(range(n), 2) if rng.random() < 0.6 for _t in range(rng.randint(1, 3))]
            edges += [(a, a) for a in range(n) if rng.random() < 0.2]
            deg = [sum((a == x) + (b == x) for a, b in edges) for x in range(n)]
            pairs = sum(d * (d - 1) // 2 for d in deg)
            if not pairs:
                continue
            m = lambda a, b: edges.count((min(a, b), max(a, b)))  # noqa: E731
            counts = []
            for t in combinations(range(n), 3):
                a, b, c = t
                every = m(a, b) * m(a, c) * m(b, c)
                if every:
                    low = min(deg[x] for x in t)
                    counts.append({x: every // m(*(y for y in t if y != x)) if low < 8 else every for x in t if deg[x] == low})
            due = {sum(next(c[x] for x in order if x in c) for c in counts) for order in permutations(range(n))}
            several += len(due) > 1
            for k in range(max(due) + 3):
                self.assertEqual(self.said(float(Fraction(3 * k, pairs)), edges) == "", k in due, (edges, k))
        self.assertGreater(several, 20)

    def test_what_it_does_not_judge(self):
        self.assertIsNone(self.said(0.5, directed=True))
        self.assertEqual(self.said(math.nan, [(0, 1)]), "")
        self.assertTrue(self.said(0.0, [(0, 1)]))


class Prominent(unittest.TestCase):
    RING = objects.Graph(7, True, [(i, (i + 1) % 7, 1.0) for i in range(7)])

    def test_the_overstated_value_is_named_and_passes_only_where_the_block_names_the_network(self):
        """F115: the directed cycle of 7 nodes, where NetworkX gives the group 6, 3, 2 a value of 1.58 and it has 10 / 12."""
        entry, side = "nxo_prominent_greedy", "networkx"
        given = [1.58, 6, 3, 2]
        self.assertEqual(words.verdict(entry, side, self.RING, given), at_least.OVERSTATED)
        self.assertEqual(words.told(entry, side, self.RING, given, {"differs_on": ["ring"]}, "ring"), "")
        self.assertEqual(words.told(entry, side, self.RING, given, {"differs_on": ["ring"]}, "other"), at_least.OVERSTATED)
        for wrong in (1.56, 1.6, 0.9):
            self.assertIn("0.8333", words.verdict(entry, side, self.RING, [wrong, 6, 3, 2]))

    def test_the_betweenness_of_a_group_by_hand(self):
        """A star of 5 leaves: the centre and any leaf have every pair of the other leaves, 6 of 6."""
        star = objects.Graph(6, False, [(0, i, 1.0) for i in range(1, 6)])
        self.assertEqual(at_least.prominent_members(star, [1.0, 0, 3]), "")
        self.assertIn("another pair", at_least.prominent_members(star, [0.0, 1, 2]))
        self.assertEqual(at_least.prominent_members(objects.Graph(4, False, []), [0.0]), "")


class Votes(unittest.TestCase):
    def test_either_of_two_equal_nodes_may_be_elected_first(self):
        """Two stars of 3 leaves: a centre has 3 votes; once both are elected each leaf has 1 - 1 / 1.5 left of a vote for a node
        that has none, so nobody is left with one."""
        g = objects.Graph(8, False, [(c, c + i, 1.0) for c in (0, 4) for i in (1, 2, 3)])
        self.assertEqual(at_least.elected(g, [0, 4]), "")
        self.assertEqual(at_least.elected(g, [4, 0]), "")
        self.assertIn("votes", at_least.elected(g, [1, 0]))
        self.assertIn("ends", at_least.elected(g, [0]))


class PeakOfTheLikelihood(unittest.TestCase):
    """rho with the beta, sigma and likelihood that belong to it passes at a peak alone."""

    def fitted(self, model, g, rho):
        """The five numbers at rho, worked out here by themselves."""
        import numpy as np
        w = np.zeros((g.n, g.n))
        for a, b, _w in g.edges:
            if a != b:
                w[a, b] = 1
                if not g.directed:
                    w[b, a] = 1
        w /= np.maximum(w.sum(1), 1)[:, None]
        a = np.eye(g.n) - rho * w
        y, x = np.array([7.0 * i % 11 for i in range(g.n)]), np.array([[1.0, 3 * i % 5] for i in range(g.n)])
        tx, ty = x if model == "lag" else a @ x, a @ y
        beta = np.linalg.solve(tx.T @ tx, tx.T @ ty)
        s2 = float(((ty - tx @ beta) ** 2).sum()) / g.n
        return [*map(float, beta), rho, math.sqrt(s2), float(-g.n / 2 * (math.log(2 * math.pi * s2) + 1) + math.log(abs(np.linalg.det(a))))]

    def test_down_the_slope_with_its_own_numbers(self):
        for model in ("lag", "error"):
            rule, seen, open_ = at_least.autocorrelation_model(model), 0, []
            for name, g, v in answers(f"network_{model}_model", "sna"):
                if not all(map(math.isfinite, v)):
                    continue
                self.assertEqual(rule(g, v), "", (model, name))
                for off in (-0.05, -0.01, 0.01, 0.05):
                    said = rule(g, self.fitted(model, g, v[2] + off))
                    if abs(off) == 0.05:
                        seen += 1
                        self.assertIn("is no peak", said or "undecided", (model, name, off))
                    self.assertNotEqual(said, "", (model, name, off))
                    open_ += [(name, off)] * (said is None)
            self.assertEqual((seen, len(open_)), (36, 16 if model == "error" else 14))      # moved by 0.01 these are not refused

    def test_halfway_down(self):
        """Where the likelihood has lost half of what it loses up to rho = 0, on the way there from the peak."""
        name, g, v = next(x for x in answers("network_lag_model", "sna") if x[0] == "path10")
        rule, floor = at_least.autocorrelation_model("lag"), self.fitted("lag", g, 0.0)[4]
        rho = min((v[2] * k / 200 for k in range(1, 200)), key=lambda z: abs(self.fitted("lag", g, z)[4] - (v[4] + floor) / 2))
        self.assertIn("is no peak", rule(g, self.fitted("lag", g, rho)))
        self.assertEqual(rule(g, self.fitted("lag", g, v[2] + 1e-6)), "")       # where the search may end

    def test_a_peak_past_a_pole_is_one(self):
        """The 1.2626 of the error model on two triangles and a node (F482): the rule asks for a peak, not for the highest."""
        g, v = next((g, v) for name, g, v in answers("network_error_model", "sna") if name == "two_triangles_isolate")
        self.assertGreater(v[2], 1)
        self.assertEqual(at_least.autocorrelation_model("error")(g, v), "")

    # sna 2.7.2 on five nodes of a round of the fuzz (seed 20270215999, s028_sbm), arcs 1 to 0 and 4 to 3: the peak is at 26.283
    FLAT = [0.018682116959524455, 2.485762402841428, 26.211950245446772, 0.22254082185951393, 0.4185309598401532]

    def test_a_search_that_ends_on_a_flat_slope_is_not_refused(self):
        g = objects.Graph(5, True, [(1, 0, 2.0), (4, 3, 1.0)], True)
        rule = at_least.autocorrelation_model("error")
        self.assertIsNone(rule(g, self.FLAT))
        self.assertEqual(rule(g, self.fitted("error", g, 26.28338)), "")
        for rho in (20.0, 5.0, 1.0):
            self.assertIn("is no peak", rule(g, self.fitted("error", g, rho)), rho)

    def test_the_end_of_the_definitions_interval_is_refused_as_the_tools_answer_and_says_so(self):
        """The definition looks in [-1, 1] alone, and some of its answers are an end: right by its reading, no peak by sna's."""
        ends, without = 0, 0
        for model in ("lag", "error"):
            for p in sorted((GOLDEN / "definition").glob(f"*/network_{model}_model.csv")):
                rows = refs.parse_golden(str(p))
                v = [x for r in rows for x in (r if isinstance(r, (list, tuple)) else [r])] if isinstance(rows, list) else []
                if len(v) != 5 or abs(abs(v[2]) - 1) > 1e-6:
                    continue
                said = at_least.autocorrelation_model(model)(network(p.parent.name), v)
                without += said is None             # the likelihood rises into the next pole: no peak that way, and none is named
                if said and "no peak" in said:
                    ends += 1
                    self.assertIn("without bounds on rho, which is the tool's reading", said)
                    self.assertIn("within [-1, 1], the definition's reading, an end can be right", said)
        inside = self.fitted("error", objects.Graph(5, True, [(1, 0, 2.0), (4, 3, 1.0)], True), 0.5)
        said = at_least.autocorrelation_model("error")(objects.Graph(5, True, [(1, 0, 2.0), (4, 3, 1.0)], True), inside)
        self.assertIn("no peak", said)
        self.assertNotIn("an end can be right", said)           # 0.5 is right by neither
        end = self.fitted("error", objects.Graph(5, True, [(1, 0, 2.0), (4, 3, 1.0)], True), 1.0)
        self.assertIn("an end can be right", at_least.autocorrelation_model("error")(objects.Graph(5, True, [(1, 0, 2.0), (4, 3, 1.0)], True), end))
        self.assertEqual((ends, without), (6, 5))

    def test_a_search_that_never_leaves_0_is_refused(self):
        """sna 2.7.2 gives 0 on five nodes with the arcs 0 to 3 and 2 to 3: the slope there is 0, and the likelihood the lowest around."""
        g = objects.Graph(5, True, [(0, 3, 1.0), (2, 3, 1.0)], True)
        self.assertIn("is no peak", at_least.autocorrelation_model("error")(g, self.fitted("error", g, 0.0)))

    def test_what_is_not_decided_is_said_to_be_judged_by_nobody(self):
        from runner import verify
        meta = {"entry": "network_error_model", "oracle": "sna", "graph": objects.Graph(5, True, [(1, 0, 2.0), (4, 3, 1.0)], True)}
        with mock.patch.object(verify, "words_fit", lambda _meta, _ours: at_least.autocorrelation_model("error")(meta["graph"], self.FLAT)):
            ok, said = verify.by_words(meta, self.FLAT, None)
        self.assertIsNone(ok)
        self.assertIn("no rule judges this answer", said)

    def test_a_slope_without_an_end_is_not_decided(self):
        inf, up = math.inf, lambda f, x, low, high: at_least.uphill(f, x, low, high)          # noqa: E731
        self.assertEqual([at for _top, at in up(lambda x: x, 0.0, -inf, inf)], [0.0, None])
        self.assertAlmostEqual(up(lambda x: -(x - 3) ** 2, 0.0, -inf, inf)[1][1], 3, places=5)
        self.assertIsNone(up(lambda x: -math.log(2 - x) if x < 2 else math.nan, 0.0, -inf, 2.0)[1][1])         # into a pole
        self.assertAlmostEqual(up(lambda x: math.log(2 - x) + x * 3, 0.0, -inf, 2.0)[1][1], 5 / 3, places=5)    # before one

    def said(self, f, x=0.0):
        said = at_least.peak_said(x, f(x), at_least.uphill(f, x, -math.inf, math.inf))
        return "refused" if said else said

    def test_the_last_digit_of_a_flat_slope_decides_nothing(self):
        """Flat at the start and lowest there, a peak on one side and no end on the other: refused on whichever side the peak is, and
        with a unit in the last place added of either sign, at random or always towards one side. Asked was the side whose first
        step rose at all, so that one processor refused what another left open."""
        import random

        peak = lambda x: -10.0 + x * x * math.exp(-x)                                             # noqa: E731
        shapes = {
            "refused": lambda x: peak(x) if x > 0 else -10.0 + math.log1p(x * x),                 # the peak at 2 against no end
            None: lambda x: -10.0 + math.log1p(x * x) / (1 if x > 0 else 2),                      # no end on both sides
            "": lambda x: -10.0 - x * x,
        }
        limit = lambda x: -10.0 - 1 / (1 + x) if x > 0 else -11.0 - x * x                         # noqa: E731   nears -10 for good
        for want, f in [*shapes.items(), (None, limit)]:
            for turn in (1, -1):
                for seed in range(12):
                    rng = random.Random(seed)
                    pushes = (lambda x: 0.0, lambda x: rng.choice((-1, 0, 1)), lambda x: 1 if x > 0 else -1, lambda x: 1 if x < 0 else -1)
                    for k, push in enumerate(pushes):
                        rough = lambda x: (y := f(turn * x)) + push(x) * math.ulp(y)              # noqa: E731, B023
                        self.assertEqual(self.said(rough), want, (want, turn, seed, k))

    def test_the_networks_whose_search_never_leaves_0(self):
        """The seven of 1,448 fits to sparse networks where 0 is no peak. Where a peak lies far above on one side, no end on the other does
        not save the answer; (2, 3) has no peak on either side, and (1, 3) one that is 1.5e-6 above and a pole that it rises into."""
        for arcs, want in (([(0, 3), (2, 3)], "refused"), ([(0, 2), (4, 2), (4, 3)], "refused"), ([(4, 3)], "refused"),
                           ([(2, 3)], None), ([(3, 4), (4, 3)], "refused"), ([(1, 3), (3, 1)], None)):
            g = objects.Graph(5, True, [(a, b, 1.0) for a, b in arcs], True)
            said = at_least.autocorrelation_model("error")(g, self.fitted("error", g, 0.0))
            self.assertEqual("refused" if said else said, want, arcs)


if __name__ == "__main__":
    unittest.main()
