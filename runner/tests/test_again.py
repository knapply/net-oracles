"""The values worked out a second time (runner/again.py): each rule against the definition's committed values on every network
it reaches, and against wrong ones planted in them."""
import itertools
import json
import math
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from runner import again, objects, proven, references  # noqa: E402

MOST_NODES = 60
# Entries whose definition has no committed value that the rule reaches: held to that of the tool, or by hand below.
OF_A_TOOL = {"bcapprox_all_weighted": "pyigraph", "conn_node_cut_networkx": "networkx"}
# (nodes, ties, value due) where the formula is 0 / 0: no committed network has it.
BY_HAND = {
    "cx_cfb_approx": (2, [(0, 1, 1.0)], [math.nan] * 2),
    "cx_cfc_weighted": (1, [], [math.nan]),
    "modularity_weighted": (3, [(0, 1, 2.0), (0, 2, -2.0)], [math.nan]),
    "louvain_quality": (3, [], [math.nan]),
    "louvain_quality_weighted": (3, [], [math.nan]),
    "vf2pp_iso_labels": (0, [], [1.0, 1.0]),
    **{e: (0, [], [math.nan]) for e in ("dm_schultz", "dm_schultz_weighted", "dm_gutman", "dm_gutman_weighted", "dm_hyper_wiener",
                                        "dm_global_efficiency_weighted")},
}


def numbers(values):
    return [x if isinstance(x, (int, float)) else math.nan for v in values for x in (v if isinstance(v, tuple) else (v,))]


def network(name):
    d = ROOT / "harness/fixtures" / name
    meta = json.loads((d / "meta.json").read_text())
    g = objects.Graph.from_csv(d / "edges.csv", meta["n"], meta["directed"], meta["weighted"])
    g.types = meta.get("type")
    return g


NETWORKS = {p.parent.name: network(p.parent.name) for p in sorted((ROOT / "harness/fixtures").glob("*/meta.json"))
            if json.loads(p.read_text())["n"] <= MOST_NODES}


SPECS = {k: s for _a, k, s in references.load_manifest(str(ROOT / "harness"), set(proven.AGAIN))}


def committed(entry):
    """{network: the committed values}: the definition's, or NetworkX's where it has none that the rule can speak of, and then not
    on a network with a loop where NetworkX declares that it reads loops otherwise."""
    of_rows = getattr(proven.AGAIN[entry], "of_rows", False)
    for side in [OF_A_TOOL[entry]] if entry in OF_A_TOOL else ["definition", "networkx"]:
        out = {}
        for name in NETWORKS:
            p = ROOT / "harness/golden" / side / name / f"{entry}.csv"
            if p.exists() and not (side == "networkx" and "loops" in SPECS[entry]["oracles"][side].get("differs_when", ())
                                   and any(a == b for a, b, _w in NETWORKS[name].edges)):
                v = references.parse_golden(p)
                out[name] = [math.nan if isinstance(x, str) else x for x in references.mode_values(v, SPECS[entry].get("compare", "values"))] if of_rows else numbers(v)
        if any(proven.AGAIN[entry](NETWORKS[name], v) is not None for name, v in out.items()):
            return out
    return {}


def planted(v):
    """Wrong answers made of a right one: a number moved, one lost, one too many, no value where there is one, a value
    where there is none."""
    yield [*v, 0.0]
    if v:
        yield v[:-1]
    for i in sorted({0, len(v) // 2, len(v) - 1} & set(range(len(v)))):
        x = v[i]
        for y in ([0.0] if x != x else [math.nan, x + 1, x * 1.001 + 0.01] if not math.isinf(x) else [0.0]):
            yield [*v[:i], y, *v[i + 1:]]


def spoiled(v):
    """Of a thing found, another may be as good: what is no such thing, one line lost and NA beside what was found, or nothing found at
    all where there is something and something where there is not."""
    if len(v) > 1:
        yield v[:-1]
        if v[0] == v[0]:
            yield [math.nan, *v[1:]]
    yield [0.0] if len(v) == 1 and v[0] != v[0] else [math.nan]


class Again(unittest.TestCase):
    def test_every_rule_gives_the_definitions_value_and_no_wrong_one(self):
        """A group of a partition may have any name: x + 1 can name the node's own group, or one that is as good."""
        for entry, rule in proven.AGAIN.items():
            if entry in BY_HAND or rule is again.no_value:
                continue
            with self.subTest(entry):
                right = wrong = 0
                for name, v in committed(entry).items():
                    got = rule(NETWORKS[name], v)
                    self.assertIn(got, ("", None), (entry, name))
                    if got is None:
                        continue
                    right += 1
                    if len(NETWORKS[name].edges) > 80:
                        continue
                    for w in planted(v) if not getattr(rule, "of_rows", False) else spoiled(v):
                        said = rule(NETWORKS[name], w)
                        if entry.endswith(("membership", "cut2")) and len(w) == len(v) and not any(x != x for x in w):
                            continue
                        self.assertNotEqual(said, "", (entry, name, w[:9]))
                        wrong += bool(said)
                self.assertGreater(right, 0)
                self.assertGreater(wrong, 0)

    def test_an_entry_without_a_value_anywhere(self):
        self.assertEqual(again.no_value(None, [math.nan]), "")
        for v in ([], [1.0], [math.nan, 1.0]):
            self.assertTrue(again.no_value(None, v))

    def test_the_rules_of_0_over_0(self):
        for entry, (n, ties, due) in BY_HAND.items():
            g, rule = objects.Graph(n, False, ties), proven.AGAIN[entry]
            self.assertEqual(rule(g, due), "", entry)
            for w in planted(due):
                self.assertTrue(rule(g, w), (entry, w))
            self.assertIsNone(rule(objects.Graph(4, False, [(0, 1, 1.0), (1, 2, 1.0)]), [0.5]), entry)

    def test_the_entries_are_the_manifests(self):
        self.assertLessEqual(set(proven.AGAIN), {k for _a, k, _s in references.load_manifest(str(ROOT / "harness"))})

    def test_groups_that_no_merger_ends_in(self):
        """Two triangles and a tie: the triangles are the groups, by either method. All in one is none."""
        g = objects.Graph(6, False, [(0, 1, 1), (1, 2, 1), (0, 2, 1), (3, 4, 1), (4, 5, 1), (3, 5, 1), (2, 3, 1)])
        for entry in ("fast_greedy_membership", "walktrap_membership", "walktrap_cut2"):
            rule = proven.AGAIN[entry]
            self.assertEqual(rule(g, [0, 0, 0, 1, 1, 1]), "")
            self.assertEqual(rule(g, [1, 1, 1, 0, 0, 0]), "")
            for bad in ([0] * 6, [0, 0, 1, 1, 1, 1], [0, 1, 2, 3, 4, 5], [0, 0, 0, 1, 1]):
                self.assertTrue(rule(g, bad), (entry, bad))

    def test_the_room_of_a_tool_is_its_own(self):
        g = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0)])
        rule = proven.AGAIN["betweenness_normalized"]
        self.assertTrue(rule(g, [0.0, 0.998, 0.0]))
        self.assertEqual(rule(g, [0.0, 0.998, 0.0], 0.0, 0.005), "")

    def test_a_network_beyond_the_rule_is_left_open(self):
        n = 4000
        g = objects.Graph(n, False, [(i, i + 1, 1.0) for i in range(n - 1)])
        for entry in ("betweenness_normalized", "walktrap", "fast_greedy", "ged", "eig_laplacian_smallest"):
            self.assertIsNone(proven.AGAIN[entry](g, [0.0] * n), entry)

    def test_three_parts_are_never_two_groups(self):
        """Whatever the size: no merger joins two parts. Two parts of a large network are beyond the rule."""
        rule, n = proven.AGAIN["walktrap_cut2"], 900
        ties = [(i, i + 1, 1.0) for i in range(n - 1)]
        three = objects.Graph(n, False, [e for e in ties if e[0] not in (300, 600)])
        self.assertEqual(rule(three, [float("nan")] * n), "")
        self.assertTrue(rule(three, [0.0] * n))
        self.assertIsNone(rule(objects.Graph(n, False, [e for e in ties if e[0] != 300]), [0.0] * n))

    def test_a_complex_pair_at_the_top_has_no_vector(self):
        """The eigenvalues are -2.578, -0.989 +- 2.671i and 2.278 +- 0.598i: no real vector is due, whatever a tool gives."""
        rows = {0: (0, -2, 2, 2, -2), 1: (3, 0, 2, -2, 2), 2: (2, 3, 0, -2, 3), 3: (3, -2, 1, 0, 2), 4: (2, -2, -2, 2, 0)}
        import numpy as np
        a = np.array([rows[i] for i in range(5)], float)
        self.assertGreater(abs(max(np.linalg.eigvals(a), key=lambda x: x.real).imag), 0.1)
        g = objects.Graph(5, True, [(i, j, float(rows[i][j])) for i in range(5) for j in range(5) if i != j])
        self.assertIsNone(proven.AGAIN["eigenvector_weighted"](g, [1.0, 0.52, 0.8, -0.35, 0.32]))
        g = objects.Graph(3, True, [(0, 1, 2.0), (1, 2, 2.0), (2, 0, 2.0), (0, 2, -0.5)])
        self.assertTrue(proven.AGAIN["eigenvector_weighted"](g, [1.0, 0.1, 0.8]))

    def test_the_leading_vector_where_two_parts_on_one_path_share_the_eigenvalue(self):
        """2 <-> 6 -> ... -> 4 <-> 5, both pairs with the root of 2: one Jordan block, whose one vector is 0 on the first pair. A tool that
        writes something there, and one that gives a vector of its own to each of two pairs apart, are told from it."""
        ties = [(2, 0, 2.0), (0, 2, 1.0), (0, 1, 1.0), (1, 3, 2.0), (3, 1, 1.0)]
        rule, r = proven.AGAIN["eigenvector_weighted"], math.sqrt(0.5)
        g = objects.Graph(4, True, ties)
        self.assertEqual(rule(g, [0.0, r, 0.0, 1.0]), "")
        for wrong in ([1e-3, r, 0.0, 1.0], [1.0, 0.0, r, 0.0], [0.0, 1.0, 0.0, r]):
            self.assertTrue(rule(g, wrong), wrong)
        apart = objects.Graph(4, True, [t for t in ties if t[:2] != (0, 1)])
        self.assertIsNone(rule(apart, [0.0, r, 0.0, 1.0]))

    def test_a_largest_eigenvalue_that_parts_share_is_told(self):
        """Five cycles of two nodes, each feeding the next: the eigenvalue 1 five times. The solver gives 1.0004 for the whole
        matrix, once, and the vector due, on the last cycle, was called wrong by it."""
        for turn in range(6):
            name = [(3 * i + turn) % 10 for i in range(10)]
            edges = [(name[2 * i + s], name[2 * i + 1 - s], 1.0) for i in range(5) for s in (0, 1)]
            edges += [(name[2 * i + 1], name[2 * i + 2], 1.0) for i in range(4)]
            for pair, right in ((name[8:], True), (name[:2], False)):       # one vector for the whole chain, on its last cycle
                said = proven.AGAIN["eigenvector_weighted"](objects.Graph(10, True, edges), [1.0 if i in pair else 0.0 for i in range(10)])
                self.assertEqual(said == "", right, said)

    def test_the_greedy_division_beyond_the_limit_of_all_runs(self):
        """Two triangles and a tie, 6 nodes times 7 ties: beyond a third of 90 and within half of it the run of the least names alone is followed, and what
        is not its end is left open; beyond half of 60 nothing is."""
        g = objects.Graph(6, False, [(0, 1, 1), (1, 2, 1), (0, 2, 1), (3, 4, 1), (4, 5, 1), (3, 5, 1), (2, 3, 1)])
        best = 6 / 7 - 1 / 2
        for entry in ("fast_greedy", "fast_greedy_weighted"):
            rule = proven.AGAIN[entry]
            self.assertTrue(rule(g, [best + 1e-9]))
            with mock.patch.object(again, "WORK", 90):
                self.assertEqual(rule(g, [best]), "")
                self.assertIsNone(rule(g, [best + 1e-9]))
                self.assertIsNone(again.AGAIN[entry](g, [best]))
            with mock.patch.object(again, "WORK", 60):
                self.assertIsNone(rule(g, [best]))

    def test_the_likelihood_filter_on_many_ties(self):
        """The tail of the binomial in fractions, on a network that the old rule left open; a term below 1e-20 of the sum is left out there."""
        ties = [(a, b, (3 * a + b) % 7) for a in range(12) for b in range(12) if a != b]
        out, into = ([sum(w for *e, w in ties if e[s] == v) for v in range(12)] for s in (0, 1))
        total = sum(out)

        def tail(w, p):
            return float(sum(math.comb(total, k) * p ** k * (1 - p) ** (total - k) for k in range(w, total + 1)))
        due = [tail(w, Fraction(out[a] * into[b], total ** 2)) for a, b, w in ties]
        g, rule = objects.Graph(12, True, [(a, b, float(w)) for a, b, w in ties], True), proven.AGAIN["bb_mlf_directed"]
        with mock.patch.object(again, "WORK", 20_000):
            self.assertIsNone(again.AGAIN["bb_mlf_directed"](g, due))
            self.assertEqual(rule(g, due), "")
            for i in (1, 60, 131):
                self.assertTrue(rule(g, [*due[:i], due[i] * (1 - 1e-6), *due[i + 1:]]))
        with mock.patch.object(again, "WORK", 100):
            self.assertIsNone(rule(g, due))

    def test_bonacichs_power_of_two_nodes_by_hand(self):
        """W = (0, p; q, 0) has the eigenvalue r = sqrt(p q), and with b = s / r the scores are (p + b p q, q + b p q) over 1 - s^2. sna takes this matrix for
        singular with p = 67394.6 and q = 0.0005. And without a cycle b is s itself: 0 -> 1 -> 2 gives (1 + s, 1, 0)."""
        p, q = 67394.6, 8.17405e-06 + 0.000504559
        g = objects.Graph(2, True, [(0, 0, 1e-05), (1, 1, 0.08), (0, 1, p), (1, 0, 8.17405e-06), (1, 0, 0.000504559)], True)
        path = objects.Graph(3, True, [(0, 1, 1.0), (1, 2, 1.0)], True)
        for entry, s in (("bonacich_weighted", 0.5), ("bonacich_weighted_negative", -0.5), ("bonacich_weighted_rescale", 0.5)):
            for net, x in ((g, [p + s * math.sqrt(p * q), q + s * math.sqrt(p * q)]), (path, [1 + s, 1.0, 0.0])):
                size = sum(x) if entry.endswith("rescale") else math.sqrt(sum(y * y for y in x) / len(x))
                due = [y / size for y in x]
                self.assertEqual(proven.AGAIN[entry](net, due), "", entry)
                for i in range(len(x)):
                    self.assertTrue(proven.AGAIN[entry](net, [y + 1e-7 * (k == i) for k, y in enumerate(due)]), (entry, i))

    def test_kemenys_constant_with_weights_by_hand(self):
        """A path of three nodes with weights 1 and 3: the walk has the eigenvalues 1, 0 and -1, so 1 + 1/2. With a loop of weight 2 at the first node they
        are 1 and the roots of x^2 + x / 3 - 1 / 2 = 0, and the sum of 1 / (1 - x) over those is (2 + 1/3) / (1 + 1/3 - 1/2)."""
        rule, path = proven.AGAIN["cx_kemeny_weighted"], [(0, 1, 1.0), (1, 2, 3.0)]
        loop = (2 + 1 / 3) / (1 + 1 / 3 - 1 / 2)
        for ties, due in ((path, 1.5), ([*path, (0, 0, 2.0)], loop)):
            g = objects.Graph(3, False, ties, True)
            self.assertEqual(rule(g, [due]), "")
            self.assertTrue(rule(g, [due * (1 + 1e-7)]))
        self.assertIsNone(rule(objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 0.0)], True), [1.5]))
        self.assertEqual(rule(objects.Graph(3, False, path[:1], True), [math.nan]), "")

    def test_no_nodes_have_no_wiener_index(self):
        for entry in ("dm_wiener", "dm_wiener_weighted", "dm_wiener_strength"):
            self.assertEqual(proven.AGAIN[entry](objects.Graph(0, False, []), [math.nan]), "")
            self.assertTrue(proven.AGAIN[entry](objects.Graph(0, False, []), [0.0]))

    def test_burts_constraint_by_hand(self):
        """A triangle: two contacts of share 1/2 each, one more path of 1/4 to either: 2 (3/4)^2. A pair: 1. Weights 1 and
        3 at node 0 of a path: 1/16 + 9/16. A node with a loop alone has no contact."""
        def net(n, *es):
            return objects.Graph(n, False, es)
        full, plain = again.burt_constraint(True), again.burt_constraint(False)
        self.assertEqual(plain(net(3, (0, 1, 5), (1, 2, 1), (2, 0, 1))), [1.125] * 3)
        self.assertEqual(full(net(3, (0, 1, 1), (0, 2, 3))), [0.625, 1.0, 1.0])
        got = plain(net(3, (0, 1, 1), (0, 1, 1), (2, 2, 1)))
        self.assertEqual(got[:2], [1.0, 1.0])
        self.assertTrue(math.isnan(got[2]))
        self.assertIsNone(full(net(2, (0, 1, -1))))

    def test_eigenpairs_beside_a_heavy_edge(self):
        """The third eigenvalue is 1e-7 of the matrix: apart by the entries' rule (1e-8), so its pair is judged. The value
        of another matrix, 1e-10 of the whole off, is not taken for it."""
        import numpy as np
        ties = [(0, 1, 1e6), (1, 2, 0.4), (2, 3, 0.5)]
        g = objects.Graph(4, False, ties, True)
        lap = np.zeros((4, 4))
        for a, b, w in ties:
            lap[[a, b], [a, b]] += w
            lap[a, b] = lap[b, a] = -w
        values, vectors = np.linalg.eigh(lap)
        self.assertLess(values[1] / 2e6, 1e-6)
        x = [v * np.sign(v[np.argmax(abs(v) >= abs(v).max() * (1 - 1e-6))]) for v in vectors.T[:3]]
        right = [*values[:3], 1, 1, 1, *np.concatenate(x)]
        self.assertEqual(proven.AGAIN["eig_laplacian_weighted"](g, right), "")
        self.assertTrue(proven.AGAIN["eig_laplacian_weighted"](g, [right[0], right[1] + 2e-4, *right[2:]]))
        self.assertTrue(proven.AGAIN["eig_laplacian_weighted"](g, [*right[:4], 0, *right[5:]]))


class GirthOfAnArcAndItsReturn(unittest.TestCase):
    """A digraph of 300 nodes with every arc 0 -> v, v -> v + 1 and one return, 7 -> 6 (seed 20261230400, l001_gnp_dense: 204 nodes and
    33,185 arcs, where the rule gave up and the definition's 2 stood unjudged). The search for each arc is too much work there, and the
    answer needs none: without a loop no cycle is shorter than two arcs."""

    def graph(self, back=True, loop=False):
        n = 300
        arcs = {(a, b) for a in range(n) for b in range(a + 1, n)}
        arcs |= {(7, 6)} if back else set()
        arcs |= {(9, 9)} if loop else set()
        return objects.Graph(n, True, [(a, b, 1.0) for a, b in sorted(arcs)])

    def test_two_at_any_size(self):
        rule = proven.AGAIN["cyc_girth"]
        self.assertEqual(rule(self.graph(), [2.0]), "")
        for bad in (3.0, 1.0, -2.0, 0.0, math.nan, math.inf):
            self.assertTrue(rule(self.graph(), [bad]), bad)
        self.assertEqual(rule(self.graph(loop=True), [1.0]), "")
        self.assertTrue(rule(self.graph(loop=True), [2.0]))

    def test_without_the_return_the_rule_does_not_reach(self):
        self.assertIsNone(proven.AGAIN["cyc_girth"](self.graph(back=False), [-2.0]))

    def test_two_arcs_the_same_way_are_no_cycle(self):
        g = objects.Graph(3, True, [(0, 1, 1.0), (0, 1, 1.0), (1, 2, 1.0)])
        self.assertEqual(proven.AGAIN["cyc_girth"](g, [float("inf")]), "")
        self.assertNotEqual(proven.AGAIN["cyc_girth"](g, [-2.0]), "")
        self.assertTrue(proven.AGAIN["cyc_girth"](g, [2.0]))
        g = objects.Graph(3, False, [(0, 1, 1.0), (0, 1, 1.0), (1, 2, 1.0)])
        self.assertEqual(proven.AGAIN["cyc_girth"](g, [2.0]), "")


class SwapOfThreeArcs(unittest.TestCase):
    """Where the entry's move a -> b -> c -> d to a -> c -> b -> d has a place in a digraph, by making every one of them."""

    @staticmethod
    def due(n, arcs):
        g = objects.Graph(n, True, [(a, b, 1.0) for a, b in arcs])
        return again.swap_owes(True)(g)

    @staticmethod
    def made(arcs):
        """Whether three arcs of the set in a row, replaced as the move says, leave a set of as many arcs with the same
        degrees and no loop that was not there."""
        def ends(s):
            return sorted(a for a, _b in s), sorted(b for _a, b in s)

        def loops(s):
            return {a for a, b in s if a == b}
        for a, b in arcs:
            for c in (y for x, y in arcs if x == b):
                for d in (y for x, y in arcs if x == c):
                    if len({(a, b), (b, c), (c, d)}) < 3 or a == b or b == c or c == d:
                        continue
                    left = arcs - {(a, b), (b, c), (c, d)}
                    got = left | {(a, c), (c, b), (b, d)}
                    if len(got) == len(left) + 3 == len(arcs) and not left & {(a, c), (c, b), (b, d)} \
                            and got != arcs and ends(got) == ends(arcs) and loops(got) <= loops(arcs):
                        return True
        return False

    def test_a_directed_triangle_has_its_reversal(self):
        self.assertEqual(self.due(3, {(0, 1), (1, 2), (2, 0)}), [1, 1, 1, 3])
        self.assertTrue(math.isnan(self.due(3, {(0, 1), (1, 2), (0, 2)})[0]))
        self.assertTrue(math.isnan(self.due(3, {(0, 1), (1, 2), (2, 0), (0, 2)})[0]))         # 0 -> 2 is there already

    def test_every_small_digraph(self):
        count = {True: 0, False: 0}
        for n, loops in ((1, True), (2, True), (3, True), (4, False)):
            cells = [(a, b) for a in range(n) for b in range(n) if a != b or loops]
            for bits in range(1 << len(cells)):
                arcs = {c for k, c in enumerate(cells) if bits >> k & 1}
                want = self.made(arcs)
                got = self.due(n, arcs)
                self.assertEqual(got == [1, 1, 1, len(arcs)], want, arcs)
                self.assertEqual(len(got) == 1 and math.isnan(got[0]), not want, arcs)
                count[want] += 1
        self.assertGreater(min(count.values()), 500)


class SwapOfTwoEdges(unittest.TestCase):
    """Where two edges, or a loop and an edge, have a swap, by trying every other pair of node pairs in their place."""

    @staticmethod
    def made(n, edges):
        """Whether two edges can be replaced by two others that are not there, no loop, with every degree kept (a loop counts
        twice)."""
        cells = [(a, b) for a in range(n) for b in range(a + 1, n)]
        return any(sorted((*p, *q)) == sorted((*r, *s)) for p, q in itertools.combinations(sorted(edges), 2)
                   for r, s in itertools.combinations(cells, 2) if r not in edges and s not in edges)

    def test_a_loop_and_an_edge_have_one(self):
        def due(n, *edges):
            return again.swap_owes(False)(objects.Graph(n, False, [(a, b, 1.0) for a, b in edges]))
        self.assertEqual(due(3, (0, 0), (1, 2)), [1, 1, 2])
        self.assertEqual(due(5, (0, 0), (1, 1), (2, 3), (3, 4), (2, 2)), [1, 1, 5])
        for none in (((0, 0), (1, 1)), ((0, 0), (0, 1)), ((0, 0), (1, 2), (0, 1)), ((0, 0),)):
            self.assertTrue(math.isnan(due(3, *none)[0]), none)
        self.assertTrue(self.made(3, {(0, 0), (1, 2)}))

    def test_every_small_graph(self):
        sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
        import rewiring_definition_oracle as oracle
        import types
        count = {True: 0, False: 0}
        for n, loops in ((1, True), (2, True), (3, True), (4, True), (5, False)):
            cells = [(a, b) for a in range(n) for b in range(a if loops else a + 1, n)]
            for bits in range(1 << len(cells)):
                edges = {c for k, c in enumerate(cells) if bits >> k & 1}
                want = self.made(n, edges)
                got = again.swap_owes(False)(objects.Graph(n, False, [(a, b, 1.0) for a, b in edges]))
                self.assertEqual(got == [1, 1, len(edges)], want, edges)
                self.assertEqual(len(got) == 1 and math.isnan(got[0]), not want, edges)
                fx = types.SimpleNamespace(n=n, directed=False, src=[a for a, _b in edges], tgt=[b for _a, b in edges])
                self.assertEqual(oracle.compute(fx, {"fn": "swap_contract", "procedure": "double"}),
                                 [(1, 1, len(edges))] if want else [oracle.NA], edges)
                count[want] += 1
        self.assertGreater(min(count.values()), 500)


if __name__ == "__main__":
    unittest.main()
