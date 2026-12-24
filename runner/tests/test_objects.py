"""The object checks (runner/objects.py): each gives the reference on the objects of another lineage
on every fixture of the corpus, and the zero it must on planted faults; an object entry of the
manifest names a check the runner has, and a candidate's object is decoded as the judge receives it."""
import glob
import json
import math
import os
import sys
import unittest

from runner import config, objects, references as refs

HARNESS = os.path.join(config.REPO, "harness")
CASES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "object_cases.json")


def _harness():
    sys.path.insert(0, HARNESS)
    import common
    return common


def graph_of(fx):
    w = fx.weights if fx.weighted else [1.0] * len(fx.src)
    return objects.Graph(fx.n, fx.directed, list(zip(fx.src, fx.tgt, w)), fx.weighted)


def lines_of_json(lines):
    return [tuple(float(y) for y in x) if isinstance(x, list) else float(x) for x in lines]


def run(check, g, lines, params=None):
    return objects.evaluate({"check": check}, g, params or {}, refs.mode_values(lines, "values"))


def object_entries():
    common = _harness()
    return {k: v for k, v in common.load_manifest().items() if isinstance(v, dict) and v.get("object")}


class OtherLineages(unittest.TestCase):
    """NetworkX's and igraph's own objects (runner/tests/object_cases.py, recorded in
    data/object_cases.json) checked by the runner give every oracle's reference."""

    @classmethod
    def setUpClass(cls):
        cls.common = _harness()
        with open(CASES) as f:
            cls.data = json.load(f)
        cls.entries = object_entries()

    def _reference(self, entry, fixture):
        out = {}
        for p in glob.glob(os.path.join(HARNESS, "golden", "*", fixture, entry + ".csv")):
            out[p.split(os.sep)[-3]] = refs.mode_values(refs.parse_golden(p), "values")
        return out

    def test_every_case_gives_the_reference_of_every_oracle(self):
        compared = 0
        for c in self.data["cases"]:
            spec = self.entries[c["entry"]]
            rel = spec["tolerance"]["rel"] if c["entry"] == "classical_mds_points" else 0      # eigenvalues
            fx = self.common.load_fixture(c["fixture"])
            got = refs.mode_values(run(spec["object"]["check"], graph_of(fx), lines_of_json(c["lines"]),
                                       spec["params"]), "values")
            for oracle, ref in self._reference(c["entry"], c["fixture"]).items():
                compared += 1
                self.assertEqual(len(got), len(ref), (c["entry"], c["fixture"], oracle))
                for a, b in zip(got, ref):
                    self.assertTrue(a == b or abs(a - b) <= 1e-12 + rel * abs(b), (c["entry"], c["fixture"], oracle, got, ref))
        self.assertGreater(compared, 400)

    def test_every_reference_of_an_object_entry_has_a_case(self):
        have = {(c["entry"], c["fixture"]) for c in self.data["cases"]}
        for entry in self.entries:
            if entry == "ap_nx_ramsey_valid":
                continue                     # its objects are NetworkX's committed ap_nx_ramsey goldens
            for p in glob.glob(os.path.join(HARNESS, "golden", "*", "*", entry + ".csv")):
                self.assertIn((entry, p.split(os.sep)[-2]), have, p)

    def test_networkx_ramsey_sets_give_the_reference(self):
        spec = self.entries["ap_nx_ramsey_valid"]
        n = 0
        for p in sorted(glob.glob(os.path.join(HARNESS, "golden", "networkx", "*", "ap_nx_ramsey.csv"))):
            fixture = p.split(os.sep)[-2]
            fx = self.common.load_fixture(fixture)
            got = refs.mode_values(run(spec["object"]["check"], graph_of(fx), refs.parse_golden(p)), "values")
            for oracle, ref in self._reference("ap_nx_ramsey_valid", fixture).items():
                self.assertEqual(got, ref, (fixture, oracle))
                n += 1
        self.assertGreater(n, 50)

    def test_the_recorded_networkx_objects_are_networkx_s(self):
        try:
            import networkx as nx
        except ImportError:
            self.skipTest("networkx not installed")
        if nx.__version__ != self.data["versions"]["networkx"]:
            self.skipTest(f"recorded with networkx {self.data['versions']['networkx']}")
        from runner.tests import object_cases
        for c in self.data["cases"]:
            if c["source"] != "networkx":
                continue
            fx = self.common.load_fixture(c["fixture"])
            live = object_cases._jsonable(object_cases.nx_object(c["entry"], fx))
            self.assertEqual(live, c["lines"], (c["entry"], c["fixture"]))


class Planted(unittest.TestCase):
    """Each check fails the object it must: a fault planted in a correct object of a real fixture
    comes out at the zero (or the share) of the check it breaks, the others unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.common = _harness()
        cls.karate = graph_of(cls.common.load_fixture("karate"))
        cls.dir = graph_of(cls.common.load_fixture("cycle7_dir"))
        with open(CASES) as f:
            cls.cases = {(c["entry"], c["fixture"]): lines_of_json(c["lines"]) for c in json.load(f)["cases"]}

    def case(self, entry, fixture="karate"):
        return list(self.cases[(entry, fixture)])

    def test_spanning_forest(self):
        """Prim's forest passes; so does another one of the same weight; a dropped edge, a cycle, a
        repeated edge, a weight not in the network and a heavier tree do not give the reference."""
        g = graph_of(self.common.load_fixture("weighted_und"))
        p = {"weighted": True}
        good = self.case("tree_mst_forest", "weighted_und")
        ref = run("spanning_forest", g, good, p)
        self.assertEqual(ref[0], 1.0)
        self.assertEqual(run("spanning_forest", g, good[::-1], p), ref)
        self.assertEqual(run("spanning_forest", g, good[1:], p), [0.0, 0.0])
        self.assertEqual(run("spanning_forest", g, good[1:] + good[1:2], p), [0.0, 0.0])
        used = {(min(a, b), max(a, b)) for a, b, _w in good}
        spare = sorted((w, a, b) for a, b, w in g.edges if a != b and (min(a, b), max(a, b)) not in used)
        w, a, b = spare[-1]
        self.assertEqual(run("spanning_forest", g, good + [(a, b, w)], p), [0.0, 0.0])
        u, v, x = good[0]
        self.assertEqual(run("spanning_forest", g, [(u, v, x - 0.5)] + good[1:], p), [0.0, 0.0])
        heavier = [run("spanning_forest", g, good[:i] + good[i + 1:] + [(a, b, w)], p) for i in range(len(good))]
        heavier = [h for h in heavier if h[0] == 1.0]
        self.assertTrue(heavier)
        self.assertTrue(any(h[1] > ref[1] for h in heavier))
        self.assertEqual(run("spanning_forest", g, [1.0, 1.0], p), [0.0, 0.0])

    def test_mis(self):
        good = self.case("mis_check")
        self.assertEqual(run("mis_check", self.karate, good), [(1.0, 1.0, 1.0)])
        a = int(good[0])
        nb = min(self.karate.simple_adj()[a])
        self.assertEqual(run("mis_check", self.karate, good + [float(nb)])[0][0], 0.0)     # an edge inside
        self.assertEqual(run("mis_check", self.karate, good[1:])[0][1:], (0.0, 0.0))        # node 0 dropped
        self.assertEqual(run("mis_check", self.karate, [1.0, 1.0, 1.0]), [(0.0, 0.0, 0.0)])  # the constant
        self.assertEqual(run("mis_check", self.karate, good + [99.0]), [(0.0, 0.0, 0.0)])   # not a node

    def test_greedy_colour(self):
        good = self.case("color_smallest_last_valid")
        p = {"strategy": "smallest_last"}
        self.assertEqual(run("greedy_color_valid", self.karate, good, p), [1.0, 1.0])
        bad = list(good)
        a = 0
        bad[a] = bad[min(self.karate.simple_adj()[a])]
        self.assertEqual(run("greedy_color_valid", self.karate, bad, p)[0], 0.0)
        many = [float(v) for v in range(self.karate.n)]                    # proper, far above the bound
        self.assertEqual(run("greedy_color_valid", self.karate, many, p), [1.0, 0.0])
        with self.assertRaises(objects.ObjectError):
            run("greedy_color_valid", self.karate, [1.0, 1.0], p)          # the constant: not a colouring

    def test_st_colouring(self):
        good = self.case("st_coloring_valid")
        self.assertEqual(run("st_coloring_valid", self.karate, good), [1.0] * 5)
        n = self.karate.n
        bad = list(good)
        bad[0] = bad[min(self.karate.simple_adj()[0])]
        self.assertEqual(run("st_coloring_valid", self.karate, bad), [0.0, 1.0, 1.0, 1.0, 1.0])
        bad = list(good)
        big = max(len(x) for x in self.karate.simple_adj().values())
        # the equitable colouring with D + 1 colours made uneven: every node but one in colour 0 is
        # not proper, so move one node to a colour of its own beyond k instead
        bad[3 * n] = float(big + 1)
        self.assertEqual(run("st_coloring_valid", self.karate, bad)[3], 0.0)

    def test_feedback_arcs(self):
        cycle = graph_of(self.common.load_fixture("cycle7_dir"))
        self.assertEqual(run("feedback_arc_set", cycle, [0.0]), [1.0])
        self.assertEqual(run("feedback_arc_set", cycle, []), [0.0])             # the cycle stays
        self.assertEqual(run("feedback_arc_set", cycle, [0.0, 0.0]), [0.0])     # an arc twice
        self.assertEqual(run("feedback_arc_set", cycle, [99.0]), [0.0])         # no such arc
        good = self.case("gt_fas_eades_valid")
        self.assertEqual(run("feedback_arc_set", self.karate, good), [1.0])
        self.assertEqual(run("feedback_arc_set", self.karate, good[1:]), [0.0])  # one edge kept back

    def test_feedback_nodes(self):
        g = graph_of(self.common.load_fixture("kite"))
        good = self.case("gt_fvs_valid", "kite")
        self.assertEqual(run("feedback_vertex_set", g, good), [1.0])
        self.assertEqual(run("feedback_vertex_set", g, good[1:]), [0.0])
        self.assertEqual(run("feedback_vertex_set", g, [1.0]), [0.0])           # the constant

    def test_eades_bound(self):
        g = graph_of(self.common.load_fixture("gnp_dir_dense"))
        good = self.case("gt_fas_eades_bound", "gnp_dir_dense")
        self.assertEqual(run("fas_eades_bound", g, good), [1.0])
        self.assertEqual(run("fas_eades_bound", g, good[1:]), [0.0])            # a cycle left
        self.assertEqual(run("fas_eades_bound", g, []), [0.0])                  # nothing removed
        pairs = {(a, b) for a, b, _w in g.edges if a != b}
        arcs = sorted((a, b) for a, b in pairs if (b, a) not in pairs or a < b)
        every = [(float(a), float(b)) for a, b in arcs]                        # acyclic, above the bound
        self.assertEqual(run("fas_eades_bound", g, every), [0.0])
        with self.assertRaises(objects.ObjectError):
            run("fas_eades_bound", g, [1.0])                                   # the constant: not an arc

    def test_clique_removal(self):
        good = self.case("ap_clique_removal_valid")
        self.assertEqual(run("clique_removal_valid", self.karate, good), [1.0, 1.0])
        s = good[0] if isinstance(good[0], tuple) else (good[0],)
        nb = float(min(self.karate.simple_adj()[int(s[0])]))
        self.assertEqual(run("clique_removal_valid", self.karate, [s + (nb,)] + good[1:])[0], 0.0)
        self.assertEqual(run("clique_removal_valid", self.karate, good[:-1])[1], 0.0)   # a node not covered
        self.assertEqual(run("clique_removal_valid", self.karate, [1.0, 1.0]), [1.0, 0.0])  # the constant

    def test_ramsey(self):
        p = os.path.join(HARNESS, "golden", "networkx", "karate", "ap_nx_ramsey.csv")
        good = refs.parse_golden(p)
        self.assertEqual(run("nx_ramsey_valid", self.karate, good), [1.0] * 6)
        flat = [x for ln in good for x in objects.group(ln)]
        # the ramsey clique (first set) given a node that is not adjacent to the others
        k = int(flat[0])
        members = {int(x) for x in flat[1:1 + k]}
        stranger = next(v for v in range(self.karate.n)
                        if v not in members and not (self.karate.simple_adj()[v] >= members))
        bad = [float(k + 1)] + flat[1:1 + k] + [float(stranger)] + flat[1 + k:]
        self.assertEqual(run("nx_ramsey_valid", self.karate, bad)[0], 0.0)
        with self.assertRaises(objects.ObjectError):
            run("nx_ramsey_valid", self.karate, [1.0] * 6)

    def test_fixed_point(self):
        good = self.case("label_prop_fixed_point")
        self.assertEqual(run("label_prop_fixed_point", self.karate, good), [1.0])
        alone = [float(v) for v in range(self.karate.n)]                         # every node its own label
        share = run("label_prop_fixed_point", self.karate, alone)[0]
        self.assertLess(share, 1.0)
        with self.assertRaises(objects.ObjectError):
            run("label_prop_fixed_point", self.karate, [1.0])                   # the constant
        w = graph_of(self.common.load_fixture("weighted_und"))
        lab = self.case("label_prop_fixed_point_weighted", "weighted_und")
        self.assertEqual(run("label_prop_fixed_point", w, lab, {"weighted": True}), [1.0])

    def test_groups_connected(self):
        good = self.case("leiden_connected")
        self.assertEqual(run("groups_connected", self.karate, good), [1.0])
        adj = self.karate.simple_adj()
        bad = list(good)
        # a node moved into a group it has no edge to: that group is no longer connected
        lone = next(v for v in range(self.karate.n)
                    if not any(good[u] == good[0] for u in adj[v]) and good[v] != good[0])
        bad[lone] = good[0]
        share = run("groups_connected", self.karate, bad)[0]
        self.assertLess(share, 1.0)
        self.assertGreater(share, 0.0)
        self.assertEqual(run("groups_connected", self.karate, [0.0] * self.karate.n), [1.0])   # karate is connected
        two = graph_of(self.common.load_fixture("two_triangles_isolate"))
        self.assertEqual(run("groups_connected", two, [0.0] * 7), [0.0])           # one group, three pieces
        self.assertEqual(run("groups_connected", two, [0.0, 0, 0, 1, 1, 1, 1]), [0.5])
        with self.assertRaises(objects.ObjectError):
            run("groups_connected", self.karate, [1.0])                              # the constant


    def test_maximal_matching(self):
        good = self.case("matching_maximal")
        self.assertEqual(run("maximal_matching", self.karate, good), [1.0, 1.0])
        self.assertEqual(run("maximal_matching", self.karate, good[1:]), [1.0, 0.0])      # an edge can be added
        self.assertEqual(run("maximal_matching", self.karate, []), [1.0, 0.0])            # the empty matching
        self.assertEqual(run("maximal_matching", self.karate, good + [good[0]]), [0.0, 0.0])  # nodes met twice
        adj = self.karate.simple_adj()
        far = next((float(u), float(v)) for u in adj for v in adj if u < v and v not in adj[u])
        self.assertEqual(run("maximal_matching", self.karate, [far])[0], 0.0)             # no such edge
        with self.assertRaises(objects.ObjectError):
            run("maximal_matching", self.karate, [1.0, 1.0])                             # the constant

    def test_two_colouring(self):
        g = graph_of(self.common.load_fixture("path10"))
        good = self.case("bipartite_color", "path10")
        self.assertEqual(run("two_colouring", g, good), [1.0, 1.0])
        self.assertEqual(run("two_colouring", g, [1 - x for x in good]), [1.0, 1.0])       # the sides swapped
        self.assertEqual(run("two_colouring", g, [good[1]] + good[1:]), [0.0, 1.0])        # an edge in one colour
        self.assertEqual(run("two_colouring", g, [2.0] + good[1:]), [1.0, 0.0])            # a third colour
        loop = objects.Graph(2, False, [(0, 1, 1), (1, 1, 1)])
        self.assertEqual(run("two_colouring", loop, [0.0, 1.0]), [0.0, 1.0])               # a loop: none exists
        with self.assertRaises(objects.ObjectError):
            run("two_colouring", g, [1.0, 1.0])                                            # the constant

    def test_cycle_basis(self):
        good, p = self.case("cyc_basis"), {"order": "input"}
        due = 78.0 - 34 + 1
        self.assertEqual(run("cycle_basis", self.karate, good, p), [due, 1.0, due])
        self.assertEqual(run("cycle_basis", self.karate, good[1:], p), [due - 1, 1.0, due - 1])  # one missing
        a, b_ = next((x, y) for x in good for y in good if x != y and len(x) == len(y) == 3)
        self.assertEqual(run("cycle_basis", self.karate, [a[1:] + a[:1]] + [x for x in good if x != b_], p),
                         [due, 1.0, due - 1])                                              # one twice: dependent
        self.assertEqual(run("cycle_basis", self.karate, good[1:] + [(0.0, 1.0)], p)[1], 0.0)   # there and back
        self.assertEqual(run("cycle_basis", self.karate, good[1:] + [(0.0, 9.0, 33.0)], p)[1], 0.0)  # 0-9: no edge
        loop = objects.Graph(3, False, [(0, 1, 1), (1, 2, 1), (2, 0, 1), (1, 1, 1)])
        self.assertEqual(run("cycle_basis", loop, [(0.0, 1.0, 2.0), (1.0,)], p), [2.0, 1.0, 2.0])
        self.assertEqual(run("cycle_basis", loop, [(0.0, 1.0, 2.0), (1.0,)]), [2.0, 0.0, 1.0])   # loops left out

    def test_euler_circuit(self):
        for name, g in (("karate", self.karate), ("cycle7_dir", self.dir)):
            good = self.case("nxs_euler_circuit", name)
            self.assertEqual(run("euler_circuit", g, good), [1.0] * 3)
            self.assertEqual(run("euler_circuit", g, [x[:2] for x in good]), [1.0] * 3)      # no copy named
            self.assertEqual(run("euler_circuit", g, good[:-1])[0], 0.0)                     # a step missing
            self.assertEqual(run("euler_circuit", g, good + good[:1])[0], 0.0)               # a step twice
            self.assertEqual(run("euler_circuit", g, good[1:] + good[:1])[1:], [1.0, 0.0])   # starts elsewhere
            self.assertEqual(run("euler_circuit", g, good[1:2] + good[:1] + good[2:])[1], 0.0)   # a jump
        with self.assertRaises(objects.ObjectError):
            run("euler_circuit", self.karate, [1.0] * 3)                                     # the constant

    def test_biconnected_components(self):
        g = graph_of(self.common.load_fixture("kite"))
        good = self.case("nxo_biconnected", "kite")
        right = run("biconnected_components", g, good)
        self.assertEqual(right, [0.0] * 16 + [1.0, 2.0])
        self.assertEqual(run("biconnected_components", g, good[::-1]), right)                # the order is free
        turned = [tuple((c % 10) * 10 + c // 10 for c in objects.group(x)) for x in good]
        self.assertEqual(run("biconnected_components", g, turned), right)                    # and the ends
        self.assertNotEqual(run("biconnected_components", g, [sum(map(objects.group, good), ())]), right)  # one group
        self.assertIn(-1.0, run("biconnected_components", g, good[1:]))                      # edges left out
        self.assertEqual(run("biconnected_components", g, good + [(9.0,)]), [-1.0] * 18)      # 0-9: no edge

    def test_girvan_newman(self):
        kite, p = graph_of(self.common.load_fixture("kite")), {"level": 3}
        good = self.case("nx_girvan_newman_lawful", "kite")
        self.assertEqual(run("girvan_newman", kite, good, p), [1.0])
        swap = [1, 0, 4, 3, 2, 6, 5, 7, 8, 9]                # the mirror image of the kite: the tie broken the other way
        other = [good[swap[v]] for v in range(10)]
        self.assertNotEqual(good, other)
        self.assertEqual(run("girvan_newman", kite, other, p), [1.0])
        bad = list(good)
        bad[0] = (bad[0][0], bad[0][1], 9.0)                 # node 0 taken out at the third level
        self.assertEqual(run("girvan_newman", kite, bad, p), [0.0])
        self.assertEqual(run("girvan_newman", kite, [x[:2] for x in good], p), [0.0])         # a level missing
        self.assertEqual(run("girvan_newman", kite, [(0.0, 0.0, 0.0)] * 10, p), [0.0])         # one group
        k3 = self.case("nx_edge_betweenness_partition_lawful")
        self.assertEqual(run("girvan_newman", self.karate, k3, {"k": 3}), [1.0])
        self.assertEqual(run("girvan_newman", self.karate, [float(v % 3) for v in range(34)], {"k": 3}), [0.0])
        path = graph_of(self.common.load_fixture("path10"))
        for cut, right in ((5, 1.0), (4, 0.0)):              # the first cut of a path is its middle edge
            two = [float(v >= cut) for v in range(10)]
            self.assertEqual(run("girvan_newman", path, two, {"k": 2}), [right])
        self.assertIsNone(objects.only_division(path.simple_adj(), levels=3))                 # a tie that matters
        self.assertIsNotNone(objects.only_division(path.simple_adj(), levels=1))              # none yet
        with self.assertRaises(objects.ObjectError):
            run("girvan_newman", kite, [1.0], p)                                              # the constant

    def test_classical_scaling(self):
        p = {"k": 2}

        def judge(g, pts, want):
            got = run("classical_scaling", g, pts, p)
            near = all(abs(x - y) <= 1e-10 * max(1.0, abs(y)) for x, y in zip(got[0], want))
            return near, got[1] == (1.0, 0.0)
        good = self.case("classical_mds_points")
        want = refs.parse_golden(os.path.join(HARNESS, "golden", "definition", "karate", "classical_mds_points.csv"))[0]
        self.assertEqual(judge(self.karate, good, want), (True, True))
        c, s = math.cos(1.0), math.sin(1.0)
        turned = [(c * x - s * y, s * x + c * y) for x, y in good]
        self.assertEqual(judge(self.karate, turned, want), (True, True))                       # any rotation
        self.assertEqual(judge(self.karate, [(y, x) for x, y in good], want), (True, True))    # and reflection
        self.assertEqual(judge(self.karate, [(x, -y) for x, y in good[::-1]], want), (True, False))  # nodes swapped
        self.assertEqual(judge(self.karate, [(x, y * 1.001) for x, y in good], want), (False, False))  # a scale
        self.assertEqual(judge(self.karate, [(x, 0.0) for x, y in good], want), (False, True))   # an axis missing
        self.assertEqual(judge(self.karate, [(x + 0.01, y) for x, y in good], want)[1], False)  # not centred
        star = graph_of(self.common.load_fixture("star8"))                       # 2 four times and more
        r = math.sqrt(2.0)
        a, b_ = 1 / r, 1 / math.sqrt(6.0)
        basis = [(0.0, 0.0), (r * a, r * b_), (-r * a, r * b_), (0.0, -2 * r * b_)] + [(0.0, 0.0)] * 4
        self.assertEqual(judge(star, basis, (2.0, 2.0)), (True, True))           # another basis than the recorded
        self.assertNotEqual(basis, self.case("classical_mds_points", "star8"))
        leaves = [(0.0, 0.0), (1.2, 0.4), (-1.2, 0.4), (0.0, -0.8)] + [(0.0, 0.0)] * 4
        self.assertEqual(judge(star, leaves, (2.0, 2.0)), (False, False))        # axes of wrong lengths (F212)
        with self.assertRaises(objects.ObjectError):
            run("classical_scaling", self.karate, [want, (1.0, 0.0)], p)          # the constant

    def test_a_stated_value_is_that_of_the_partition(self):
        whole = [0.0] * 34
        for entry, check in (("infomap_codelength_of_partition", "codelength_of_partition"),
                             ("spinglass_energy_of_partition", "energy_of_partition")):
            good = self.case(entry)
            self.assertEqual(run(check, self.karate, good), [1.0])
            named = [good[0]] + [7.0 - 3 * x for x in good[1:]]
            self.assertEqual(run(check, self.karate, named), [1.0])                        # any labels
            self.assertEqual(run(check, self.karate, [good[0] * (1 + 1e-7)] + good[1:]), [0.0])   # the value off
            other = next(x for x in good[1:] if x != good[1])
            self.assertEqual(run(check, self.karate, [good[0], other] + good[2:]), [0.0])   # node 0 moved
            self.assertEqual(run(check, self.karate, [good[0]] + whole), [0.0])             # another partition
            self.assertEqual(run(check, self.karate, [math.nan] + good[1:]), [0.0])
            with self.assertRaises(objects.ObjectError):
                run(check, self.karate, [1.0])                                              # the constant
            with self.assertRaises(objects.ObjectError):
                run(check, objects.Graph(2, False, [(1, 1, 1)]), [0.0, 0.0, 0.0])           # no value exists
        # by hand: one module costs the entropy of the visit rates, 1 bit on an edge; one group of a triangle
        # has 3 - (4 / 6) 3 = 1 edge more than the null model
        self.assertEqual(run("codelength_of_partition", objects.Graph(2, False, [(0, 1, 1)]), [1.0, 0.0, 0.0]), [1.0])
        triangle = objects.Graph(3, False, [(0, 1, 1), (1, 2, 1), (0, 2, 1)])
        self.assertEqual(run("energy_of_partition", triangle, [-1.0, 0.0, 0.0, 0.0]), [1.0])
        self.assertEqual(run("energy_of_partition", triangle, [0.0, 0.0, 1.0, 2.0]), [1.0])


class Decoding(unittest.TestCase):
    def test_lines_round_trip_through_the_flat_vector(self):
        for lines, want in (([1.0, 2.0], [1.0, 2.0]), ([(1.0,), (2.0,)], [1.0, 2.0]),
                            ([(1.0, 2.0), (), (3.0,)], [(1.0, 2.0), (), (3.0,)]), ([], [])):
            self.assertEqual(objects.lines_of(refs.mode_values(lines, "values")), want)

    def test_a_broken_header_is_refused(self):
        import math
        for flat in ([-math.inf, 2.0, 1.0, 3.0], [-math.inf, 1.0, 2.0, 3.0, 4.0, 5.0], [-math.inf, 1.5]):
            with self.assertRaises(objects.ObjectError):
                objects.lines_of(flat)


class Manifest(unittest.TestCase):
    def test_every_object_entry_names_a_check_and_compares_by_values(self):
        entries = object_entries()
        self.assertGreaterEqual(len(entries), 15)
        for k, v in entries.items():
            self.assertIn(v["object"]["check"], objects.CHECKS, k)
            self.assertEqual(v.get("compare", "values"), "values", k)


if __name__ == "__main__":
    unittest.main()
