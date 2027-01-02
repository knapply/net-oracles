"""The object checks (runner/objects.py): each gives the reference on the objects of another lineage
on every fixture of the corpus, and the zero it must on planted faults; an object entry of the
manifest names a check the runner has, and a candidate's object is decoded as the judge receives it."""
import glob
import json
import math
import os
import sys
import unittest

from runner import cells, config, objects, references as refs

HARNESS = os.path.join(config.REPO, "harness")
CASES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "object_cases.json")


# Entries whose objects are not in data/object_cases.json but tested here: NetworkX's committed
# ap_nx_ramsey and ap_nx_anneal goldens, its trees drawn in the test, the hand-traced realizations.
# the tool whose exact answers are recorded; the definition's side is an answer's property, on every fixture
EXACT_TOOL = {"gt_fas_valid": "pyigraph", "gt_fvs_valid": "pyigraph", "gt_tsp_exact_valid": "jgrapht"}
OWN_TESTS = {"ap_nx_ramsey_valid", "ap_nx_anneal_valid", "rst_valid", "rst_valid_weighted",
             "gen_havel_hakimi", "gen_kleitman_wang",
             "nx_kernighan_lin_valid", "st_hampath_valid",      # test_networkx_bisections_and_paths_give_the_reference
             # runner/tests/test_delivered_objects.py: on every fixture, with NetworkX's objects and Boost's
             "ap_nx_random_valid", "ap_tw_min_degree_valid", "bmatching_valid", "cr_cycle_valid", "cr_cycle_valid_karp",
             "gb_spanner_ok", "pl_embedding_darts", "pl_embedding_valid", "pl_kuratowski_contained", "pl_kuratowski_valid",
             "pl_layout_valid", "pl_outerplanar_valid", "st_asteroidal_valid", "st_embedding_euler", "st_fill_valid", "st_junction_valid",
             "st_kuratowski", "st_mwm_pairs_valid", "st_kfactor_edges_valid", "st_tsp_valid"}
REALIZATIONS = os.path.join(os.path.dirname(CASES), "degree_realizations.json")


def _harness():
    sys.path.insert(0, HARNESS)
    import common
    return common


def graph_of(fx):
    w = fx.weights if fx.weighted else [1.0] * len(fx.src)
    return objects.Graph(fx.n, fx.directed, list(zip(fx.src, fx.tgt, w)), fx.weighted)


def lines_of_json(lines):
    one = lambda x: cells.NA if x is None else float(x)  # noqa: E731 (NA is null in the file)
    return [tuple(one(y) for y in x) if isinstance(x, list) else one(x) for x in lines]


def same(a, b, rel=0):
    """The two numbers are one, NA with NA."""
    return a == b or cells.is_na(a) and cells.is_na(b) or abs(a - b) <= 1e-12 + rel * abs(b)


def no_value(p):
    """Whether the reference file holds NA alone: there is no answer, so no object to check."""
    return all(cells.is_na(x) for x in refs.mode_values(refs.parse_golden(p), "values"))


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
                    self.assertTrue(same(a, b, rel), (c["entry"], c["fixture"], oracle, got, ref))
        self.assertGreater(compared, 400)

    def test_every_reference_of_an_object_entry_has_a_case(self):
        have = {(c["entry"], c["fixture"]) for c in self.data["cases"]}
        for entry in self.entries:
            if entry in OWN_TESTS:
                continue
            for p in glob.glob(os.path.join(HARNESS, "golden", "*", "*", entry + ".csv")):
                oracle, fixture = p.split(os.sep)[-3:-1]
                if oracle == "definition" and entry in EXACT_TOOL and not os.path.exists(
                        refs.golden_path(HARNESS, EXACT_TOOL[entry], fixture, entry)):
                    continue                # the one tool with an exact search does not run it there
                if self.common.declared_undefined(self.entries[entry], oracle, self.common.load_fixture(fixture)):
                    continue                # no reference, whatever the tool wrote: object_cases.py builds none either
                if not no_value(p):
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

    def test_networkx_bisections_and_paths_give_the_reference(self):
        for entry, check, least in (("nx_kernighan_lin", "kernighan_lin_valid", 15), ("st_hampath", "hamiltonian_path_valid", 1)):
            n = 0
            for p in sorted(glob.glob(os.path.join(HARNESS, "golden", "networkx", "*", entry + ".csv"))):
                fixture = p.split(os.sep)[-2]
                q = refs.golden_path(HARNESS, "networkx", fixture, entry + "_valid")
                if os.path.exists(q):
                    got = run(check, graph_of(self.common.load_fixture(fixture)), refs.parse_golden(p))
                    self.assertEqual(got, refs.mode_values(refs.parse_golden(q), "values"), (entry, fixture))
                    n += 1
            self.assertGreaterEqual(n, least, entry)

    def test_networkx_anneal_tours_give_the_reference(self):
        spec = self.entries["ap_nx_anneal_valid"]
        n = 0
        for p in sorted(glob.glob(os.path.join(HARNESS, "golden", "networkx", "*", "ap_nx_anneal.csv"))):
            fixture = p.split(os.sep)[-2]
            g = graph_of(self.common.load_fixture(fixture))
            tours = refs.parse_golden(p)
            for oracle, ref in self._reference("ap_nx_anneal_valid", fixture).items():
                self.assertEqual(refs.mode_values(run(spec["object"]["check"], g, tours), "values"), ref,
                                 (fixture, oracle))
                n += 1
            # planted: the second node of the first tour replaced by its third, so one node is missed
            flat = refs.mode_values(tours, "values")
            flat = [x for x in flat if not (isinstance(x, float) and x == -float("inf"))]
            flat[2] = flat[3]
            self.assertEqual(objects.evaluate(spec["object"], g, {}, flat)[0], 0.0, fixture)
        self.assertGreater(n, 20)
        with self.assertRaises(objects.ObjectError):       # the four ones are no answer
            run("anneal_tours_valid", g, [1.0, 1.0, 1.0, 1.0])

    def test_networkx_trees_give_the_reference_and_planted_trees_fail(self):
        try:
            import networkx as nx
        except ImportError:
            self.skipTest("networkx not installed")
        for entry, fixture in (("rst_valid", "kite"), ("rst_valid_weighted", "twomode_weighted")):
            spec, fx = self.entries[entry], self.common.load_fixture(fixture)
            g, weight = nx.Graph(), "weight" if entry.endswith("weighted") else None
            g.add_nodes_from(range(fx.n))
            position = {}
            for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
                g.add_edge(a, b, weight=fx.weights[e] if weight else 1.0)
                position[frozenset((a, b))] = e
            trees = [tuple(float(position[frozenset(x)]) for x in nx.random_spanning_tree(g, weight=weight, seed=k).edges())
                     for k in list(range(50)) + list(range(5))]

            def judge(lines, spec=spec, fx=fx):
                return run(spec["object"]["check"], graph_of(fx), lines, spec["params"])
            self.assertEqual(judge(trees), [1.0, 1.0], entry)
            for oracle, ref in self._reference(entry, fixture).items():
                self.assertEqual(ref, [1.0, 1.0], (entry, oracle))
            out = next(float(e) for e in range(len(fx.src)) if float(e) not in trees[7])
            for name, tree in {"an edge twice": trees[7][:-1] + trees[7][:1], "an edge short": trees[7][:-1],
                               "an edge more": trees[7] + (out,), "no such edge": trees[7][:-1] + (1e6,)}.items():
                self.assertEqual(judge(trees[:7] + [tree] + trees[8:]), [0.0, 1.0], (entry, name))
            other = next(t for t in trees if sorted(t) != sorted(trees[3]))
            self.assertEqual(judge(trees[:53] + [other] + trees[54:]), [1.0, 0.0], entry)
            with self.assertRaises(objects.ObjectError):   # the two ones are no answer
                judge([1.0, 1.0])

    def test_every_realization_passes_and_a_wrong_graph_does_not(self):
        with open(REALIZATIONS) as f:
            traced = json.load(f)
        _harness()
        from derived import generators_ext as D
        for entry, of in traced.items():
            spec = self.entries[entry]
            params = spec["params"]
            self.assertEqual(params["cases"], json.loads(json.dumps(D.realization_cases(params["family"]))), entry)
            ones = [(1.0, 1.0)] * len(params["cases"])

            def judge(lines, spec=spec, params=params):
                return run(spec["object"]["check"], None, lines_of_json(lines), params)
            self.assertEqual(judge(of["hand"]), ones, entry)
            self.assertEqual(judge(of["other"]), ones, f"{entry}: {of['why']}")
            self.assertNotEqual(of["hand"], of["other"], entry)
            for fam, row in self._reference(entry, "pair").items():
                self.assertEqual(row, refs.mode_values(ones, "values"), (entry, fam))
            last = len(of["hand"]) - 1
            for name, edge, got in (("another edge", of["hand"][last - 1], None), ("a loop", [0, 0], (0.0, 0.0))):
                bad = judge(of["hand"][:last] + [edge])
                self.assertEqual(bad[:-1], ones[:-1], (entry, name))
                self.assertEqual(bad[-1], got or (0.0, 0.0), (entry, name))
            with self.assertRaises(objects.ObjectError):
                judge([[1, 1]] * len(ones))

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
        self.assertEqual(run("greedy_color_valid", self.karate, many, p), [0.0, 0.0])
        with self.assertRaises(objects.ObjectError):
            run("greedy_color_valid", self.karate, [1.0, 1.0], p)          # the constant: not a colouring
        for k in (1.0196, 1 + 1e-6):                                         # the right classes under names that are no colours
            with self.assertRaises(objects.ObjectError):
                run("greedy_color_valid", self.karate, [k * v for v in good], p)
        self.assertEqual(run("greedy_color_valid", self.karate, [2 * v for v in good], p), [1.0, 1.0])

    def test_greedy_colour_on_a_directed_graph(self):
        """The planted mistake of F220: colours chosen against a node's successors only. On the
        directed cycle of 7 nodes that gives 0, 0, 0, 0, 0, 0, 1 by largest first (5 arcs inside
        one colour); the check reads an arc as an edge of the simple graph and answers 0."""
        cycle = graph_of(self.common.load_fixture("cycle7_dir"))
        p = {"strategy": "largest_first"}
        self.assertEqual(run("greedy_color_valid", cycle, [0.0, 1.0, 0.0, 1.0, 0.0, 1.0, 2.0], p), [1.0, 1.0])
        self.assertEqual(run("greedy_color_valid", cycle, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0], p)[0], 0.0)
        pair = graph_of(self.common.load_fixture("pair"))
        self.assertEqual(run("greedy_color_valid", pair, [0.0, 0.0], p)[0], 0.0)
        self.assertEqual(run("greedy_color_valid", pair, [0.0, 1.0], p), [1.0, 1.0])

    def test_st_colouring(self):
        good = self.case("st_coloring_valid")
        self.assertEqual(run("st_coloring_valid", self.karate, good), [1.0] * 5)
        with self.assertRaises(objects.ObjectError):
            run("st_coloring_valid", self.karate, [1.0196 * v for v in good])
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

    def test_eades_bound_of_a_disconnected_digraph(self):
        """The bound counts the nodes with an arc: a directed triangle needs one arc removed, which
        3/2 - 3/6 allows and 3/2 - 4/6, with a node apart, would not."""
        tri = [(0, 1), (1, 2), (2, 0)]
        for n in (3, 4, 9):
            g = graph_of(self.common.Fixture("t", n, True, False, [], [a for a, _ in tri], [b for _, b in tri], None))
            self.assertEqual(run("fas_eades_bound", g, [(2.0, 0.0)]), [1.0])
            self.assertEqual(run("fas_eades_bound", g, [(2.0, 0.0), (0.0, 1.0)]), [0.0])   # above it
            self.assertEqual(run("fas_eades_bound", g, []), [0.0])
        none = graph_of(self.common.Fixture("e", 5, True, False, [], [], [], None))
        self.assertEqual(run("fas_eades_bound", none, []), [1.0])

    def test_clique_removal(self):
        good = self.case("ap_clique_removal_valid")
        self.assertEqual(run("clique_removal_valid", self.karate, good), [1.0, 1.0])
        s = good[0] if isinstance(good[0], tuple) else (good[0],)
        nb = float(min(self.karate.simple_adj()[int(s[0])]))
        self.assertEqual(run("clique_removal_valid", self.karate, [s + (nb,)] + good[1:])[0], 0.0)
        self.assertEqual(run("clique_removal_valid", self.karate, good[:-1])[1], 0.0)   # a node not covered
        self.assertEqual(run("clique_removal_valid", self.karate, [1.0, 1.0]), [0.0, 0.0])  # the constant
        alone = [(float(v),) for v in range(self.karate.n)]
        self.assertEqual(run("clique_removal_valid", self.karate, [()] + alone), [0.0, 1.0])  # nothing found
        self.assertEqual(run("clique_removal_valid", self.karate, good + [()])[1], 0.0)     # an empty clique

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
        for large in (-12345.0, 1.0, 6.0, 4.5, math.nan):           # karate's largest clique has five nodes
            self.assertEqual(run("nx_ramsey_valid", self.karate, flat[:-1] + [large]), [1.0] * 4 + [0.0, 1.0])
        lone = [x for v in range(34) for x in (1.0, float(v))]
        self.assertEqual(run("nx_ramsey_valid", self.karate, [0.0, 0.0, 0.0, 34.0] + lone + [0.0, 0.0, 5.0]),
                         [0.0, 0.0, 1.0, 0.0, 0.0, 0.0])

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

    def test_threshold_order(self):
        g = graph_of(self.common.load_fixture("star8"))
        good = self.case("gt_threshold_valid", "star8")
        self.assertEqual(run("threshold_order", g, good), [1.0])
        hub = next(i for i, r in enumerate(good[1:], 1) if r[1] == 1.0)
        bad = list(good)
        bad[hub] = (good[hub][0], 0.0)                                      # the hub joins nothing
        self.assertEqual(run("threshold_order", g, bad), [0.0])
        self.assertEqual(run("threshold_order", g, good[:-1]), [0.0])       # a node left out
        self.assertEqual(run("threshold_order", g, good[:-1] + good[:1]), [0.0])   # a node twice
        self.assertEqual(run("threshold_order", self.karate, [(float(v), 0.0) for v in range(34)]), [0.0])
        with self.assertRaises(objects.ObjectError):
            run("threshold_order", g, [1.0])                                # the constant

    def test_two_matchings(self):
        good = self.case("gt_match_valid")
        k = int(good[0])
        greedy, growing = good[1:1 + k], good[k + 2:]

        def both(a, c):
            return run("two_matchings_valid", self.karate, [float(len(a))] + a + [float(len(c))] + c)
        self.assertEqual(both(greedy, growing), [1.0, 1.0, 1.0])
        self.assertEqual(both(greedy[1:], growing), [1.0, 0.0, 1.0])        # not maximal: an edge kept back
        self.assertEqual(both([], growing), [1.0, 0.0, 1.0])                # the empty set
        a, c = self.karate.edges[int(greedy[0])][:2]
        touching = next(float(i) for i, e in enumerate(self.karate.edges)
                        if float(i) != greedy[0] and {a, c} & set(e[:2]))
        self.assertEqual(both(greedy + [touching], growing)[0], 0.0)        # two edges at one node
        self.assertEqual(both(greedy, growing + growing[:1])[2], 0.0)       # an edge twice
        self.assertEqual(both(greedy + [999.0], growing)[0], 0.0)           # no such edge
        loop = objects.Graph(2, False, [(0, 0, 1.0), (0, 1, 0.0)], True)
        self.assertEqual(run("two_matchings_valid", loop, [1.0, 0.0, 0.0]), [0.0, 0.0, 1.0])   # a loop
        self.assertEqual(run("two_matchings_valid", loop, [0.0, 0.0]), [1.0, 1.0, 1.0])   # weight 0 may stay
        with self.assertRaises(objects.ObjectError):
            run("two_matchings_valid", self.karate, [1.0, 1.0, 1.0])        # the constant

    def test_closed_tours(self):
        g = graph_of(self.common.load_fixture("path10"))
        good = self.case("gt_tsp_exact_valid", "path10")
        self.assertEqual(run("closed_tour", g, good), [1.0])
        twice = list(good)
        twice[4] = twice[3]                                                 # a node repeated, one missed
        self.assertEqual(run("closed_tour", g, twice), [0.0])
        self.assertEqual(run("closed_tour", g, [good[0] - 1] + good[1:]), [0.0])       # a length it has not
        self.assertEqual(run("closed_tour", g, good[:-1] + [good[-2]]), [0.0])         # not closed
        self.assertEqual(run("closed_tour", g, good[:1] + good[2:] + good[2:3]), [0.0])   # not from node 0
        apart = graph_of(self.common.load_fixture("two_triangles_isolate"))
        n = apart.n
        self.assertEqual(run("closed_tour", apart, [float(n)] + [float(v) for v in range(n)] + [0.0]), [0.0])
        with self.assertRaises(objects.ObjectError):
            run("closed_tour", g, [1.0])                                    # the constant
        five = self.case("gt_tsp_heuristics_valid")
        self.assertEqual(run("five_closed_tours", self.karate, five), [1.0] * 5)
        n = self.karate.n + 2
        bad = list(five)
        bad[3 * n + 2] = bad[3 * n + 3]                                     # the fourth repeats a node
        self.assertEqual(run("five_closed_tours", self.karate, bad), [1.0, 1.0, 1.0, 0.0, 1.0])
        with self.assertRaises(objects.ObjectError):
            run("five_closed_tours", self.karate, [1.0] * 5)

    def test_maximum_flow(self):
        good = self.case("flow_max_flow_valid")
        value = good[0]
        self.assertEqual(run("maximum_flow", self.karate, good), [value, 1.0])
        self.assertEqual(run("maximum_flow", self.karate, [value + 1] + good[1:]), [value, 0.0])   # value not carried
        i, (a, c, w) = next((i, e) for i, e in enumerate(self.karate.edges)
                            if not {e[0], e[1]} & {0, 33} and abs(good[1 + i]) < 1)
        lost = list(good)
        lost[1 + i] += 0.5                                                  # an inner node passes on too much
        self.assertEqual(run("maximum_flow", self.karate, lost), [value, 0.0])
        self.assertEqual(run("maximum_flow", self.karate, [0.0] * len(good)), [0.0, 1.0])   # a flow, not the largest
        arc = objects.Graph(2, True, [(0, 1, 2.0)], True)
        self.assertEqual(run("maximum_flow", arc, [2.0, 2.0]), [2.0, 1.0])
        self.assertEqual(run("maximum_flow", arc, [3.0, 3.0]), [3.0, 0.0])               # over the capacity
        back = objects.Graph(2, True, [(1, 0, 2.0)], True)
        self.assertEqual(run("maximum_flow", back, [2.0, -2.0]), [2.0, 0.0])             # against an arc
        back = objects.Graph(2, False, [(1, 0, 2.0)], True)
        self.assertEqual(run("maximum_flow", back, [2.0, -2.0]), [2.0, 1.0])
        with self.assertRaises(objects.ObjectError):
            run("maximum_flow", self.karate, [value, 1.0])                  # the value and a claim

    def test_a_partition_no_run_leads_to_is_no_louvain_answer(self):
        """The first half of the nodes against the rest passes the check of the merges on three networks, and moving
        one node improves it: valid and no more. Half of the honest results have such a node too (the method moves
        single nodes on its first level alone), and the run that led to them is found."""
        from runner import optima, standing
        import networkx as nx
        spec, moved, agreed, runs = {"check": "louvain_partition"}, 0, 0, 0
        for g in (graph_of(self.common.load_fixture(x)) for x in ("karate", "florentine", "les_miserables")):
            half = [tuple(float(v) for v in p) for p in (range(g.n // 2), range(g.n // 2, g.n))]
            checks, why = objects.judged(spec, g, {}, refs.mode_values(half, "values"))
            self.assertEqual(checks, [1.0, 1.0])
            self.assertIn("no run of the method that ends there was found", why)
            self.assertIn("a stable iteration", standing._two(g, {}, [(1.0, *p) for p in half]))
            G, q = nx.Graph(), optima.Pairs(g.n, objects._simple_arcs(g))
            G.add_nodes_from(range(g.n))
            G.add_edges_from(sorted((a, c) for a, c in objects._simple_arcs(g) if a < c))
            for s in range(10):
                parts = [tuple(float(v) for v in sorted(c)) for c in nx.community.louvain_communities(G, seed=s)]
                checks, why = objects.judged(spec, g, {}, refs.mode_values(parts, "values"))
                self.assertEqual(checks, [1.0, 1.0])
                runs, agreed = runs + 1, agreed + (why == "")
                moved += q.move_gain(objects._labels_of(objects._parts(g, parts))) > 0
        self.assertGreater(moved, 5)            # the rule "no node's move gains" would refuse these honest results
        self.assertGreaterEqual(agreed, runs - 3)

    def test_a_greedy_run_is_followed(self):
        from runner import optima
        q = optima.Pairs(6, [(a, c) for x, y in ((0, 1), (1, 2), (0, 2), (2, 3), (3, 4), (4, 5), (3, 5)) for a, c in ((x, y), (y, x))])
        self.assertTrue(q.greedy_run([0, 0, 0, 1, 1, 1]))
        self.assertFalse(q.greedy_run([0, 0, 1, 1, 2, 2]))
        self.assertEqual(q.move_gain([0, 0, 0, 1, 1, 1]), 0)
        self.assertGreater(q.move_gain([0, 0, 0, 0, 1, 1]), 0)
        self.assertTrue(q.louvain_run([0, 0, 0, 1, 1, 1], 0))
        self.assertFalse(q.louvain_run([0, 1, 0, 1, 0, 1], 0))

    def test_louvain_partition(self):
        good = self.case("nx_louvain_seeded_valid")
        self.assertEqual(run("louvain_partition", self.karate, good), [1.0, 1.0])
        self.assertEqual(run("louvain_partition", self.karate, good[1:]), [0.0, 0.0])  # nodes in no group
        self.assertEqual(run("louvain_partition", self.karate, good + [good[0][:1]]), [0.0, 0.0])   # one in two
        self.assertEqual(run("louvain_partition", self.karate, [float(v) for v in range(34)]), [1.0, 0.0])   # none moved
        # the leaves of a star in one group, no edge inside: worse than the singletons
        star = graph_of(self.common.load_fixture("star8"))
        hub = max(star.simple_adj(), key=lambda v: len(star.simple_adj()[v]))
        leaves = tuple(float(v) for v in range(star.n) if v != hub)
        self.assertEqual(run("louvain_partition", star, [(float(hub),), leaves]), [1.0, 0.0])
        none = graph_of(self.common.load_fixture("empty"))
        lone = [float(v) for v in range(none.n)]
        first, second = run("louvain_partition", none, lone)
        self.assertEqual(first, 1.0)
        self.assertTrue(cells.is_na(second))
        self.assertEqual(run("louvain_partition", none, [tuple(lone)])[0], 0.0)        # merged without an edge
        self.assertEqual(run("louvain_partition", self.karate, [1.0, 1.0]), [0.0, 0.0])   # the constant

    def test_two_connected_partitions(self):
        good = self.case("nx_leiden_seeded_valid")
        self.assertEqual(run("two_connected_partitions", self.karate, good), [1.0] * 4)
        self.assertEqual(run("two_connected_partitions", self.karate, good[:-1]), [1.0, 1.0, 0.0, 0.0])
        everything = tuple(float(v) for v in range(34))
        kept = [ln for ln in good if ln[0] == 0.0]
        self.assertEqual(run("two_connected_partitions", self.karate, kept + [(1.0,) + everything]), [1.0] * 4)
        adj = self.karate.simple_adj()
        far = next(v for v in range(34) if v not in adj[0] and v)            # not joined to node 0
        rest = tuple(float(v) for v in range(1, 34) if v != far)
        self.assertEqual(run("two_connected_partitions", self.karate,
                             kept + [(1.0, 0.0, float(far)), (1.0,) + rest])[2:], [1.0, 0.0])
        self.assertEqual(run("two_connected_partitions", self.karate, [1.0] * 4)[:2], [0.0, 0.0])

    def test_seeded_labels_valid(self):
        good = self.case("nx_seeded_labels_valid")
        self.assertEqual(run("seeded_labels_valid", self.karate, good), [1.0] * 3)
        bad = [(9.0,) + r[1:] if v == 0 else r for v, r in enumerate(good)]
        self.assertEqual(run("seeded_labels_valid", self.karate, bad), [0.0, 1.0, 1.0])
        self.assertEqual(run("seeded_labels_valid", self.karate, [r[:2] + (0.0,) for r in good]), [1.0, 1.0, 0.0])
        apart = graph_of(self.common.load_fixture("two_triangles_isolate"))
        lab = self.case("nx_seeded_labels_valid", "two_triangles_isolate")
        self.assertTrue(cells.is_na(run("seeded_labels_valid", apart, lab)[2]))
        self.assertEqual(run("seeded_labels_valid", apart, [r[:2] + (0.0,) for r in lab])[2], 0.0)

    def test_fluid_group_count(self):
        good = self.case("fluid_groups")
        self.assertEqual(run("fluid_group_count", self.karate, good), [3.0])
        self.assertEqual(run("fluid_group_count", self.karate, [0.0] * 34), [1.0])      # two groups vanished
        self.assertEqual(run("fluid_group_count", self.karate, [float(v % 3) for v in range(34)]), [0.0])
        with self.assertRaises(objects.ObjectError):
            run("fluid_group_count", self.karate, [3.0])                    # the constant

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
        self.assertEqual(run("biconnected_components", g, good + [(11.0,)]), [-1.0] * 18)     # a loop it has not
        looped = objects.Graph(3, False, [(0, 1, 1), (1, 2, 1), (2, 2, 1)])                   # a loop it has, listed or not
        for answer in ([(1.0,), (5.0,)], [(1.0,), (5.0, 8.0)], [(1.0,), (5.0,), (8.0,)]):
            self.assertEqual(run("biconnected_components", looped, answer), [0.0, 1.0])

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
        # no number is no group: the path 0 - 1 - 2 in three groups, node 0 without one, and no node with one
        three = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0)], False)
        self.assertEqual(run("girvan_newman", three, [0.0, 1.0, 2.0], {"k": 3}), [1.0])
        for none in ([float("nan"), 1.0, 2.0], [float("nan"), float("nan"), float("nan")], [math.nan] * 3,
                     [math.inf, 1.0, 2.0], [0.0, 1.0, -math.inf]):
            with self.assertRaises(objects.ObjectError, msg=none):
                run("girvan_newman", three, none, {"k": 3})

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
        # an edge and a loop on one of its nodes: one module costs the entropy of (1, 1) / 2, (2, 1) / 3 or (3, 1) / 4, as the loop is left
        # out, counted once or twice
        looped = objects.Graph(2, False, [(0, 1, 1), (0, 0, 1)])
        for bits, due in ((1.0, 1.0), (math.log2(3) - 2 / 3, 1.0), (2 - 0.75 * math.log2(3), 1.0), (2.5 - math.log2(5), 0.0), (0.9, 0.0), (math.nan, 0.0)):
            self.assertEqual(run("codelength_of_partition", looped, [bits, 0.0, 0.0]), [due], bits)
        self.assertEqual(run("codelength_of_partition", objects.Graph(2, False, [(0, 1, 1)]), [2 - 0.75 * math.log2(3), 0.0, 0.0]), [0.0])
        self.assertEqual(run("codelength_of_partition", objects.Graph(2, True, [(0, 1, 1), (1, 0, 1), (0, 0, 1)]), [1.0, 0.0, 0.0]), [0.0])
        triangle = objects.Graph(3, False, [(0, 1, 1), (1, 2, 1), (0, 2, 1)])
        self.assertEqual(run("energy_of_partition", triangle, [-1.0, 0.0, 0.0, 0.0]), [1.0])
        self.assertEqual(run("energy_of_partition", triangle, [0.0, 0.0, 1.0, 2.0]), [1.0])


class ToolAnswers(unittest.TestCase):
    """The checks that judge a tool's own answer (`expect: [{property: ...}]`): the committed output of
    the tool passes, and each fault gives the zero of the test it breaks."""

    @classmethod
    def setUpClass(cls):
        cls.common = _harness()

    def tool(self, oracle, entry, fixture):
        path = os.path.join(str(self.common.GOLDEN), oracle, fixture, f"{entry}.csv")
        return graph_of(self.common.load_fixture(fixture)), list(refs.parse_golden(path))

    def test_seeded_labels(self):
        g, good = self.tool("networkx", "nx_seeded_labels", "karate")
        self.assertEqual(run("seeded_labels_fixed", g, good), [1.0, 1.0, 1.0])
        for k in range(3):
            bad = [list(x) for x in good]
            bad[0][k] = 99.0                                # a label no neighbour carries
            got = run("seeded_labels_fixed", g, [tuple(x) for x in bad])
            self.assertEqual(got[k], 0.0)
            self.assertEqual([got[i] for i in range(3) if i != k], [1.0, 1.0])
        with self.assertRaises(objects.ObjectError):
            run("seeded_labels_fixed", g, good[1:])

    def test_bipartite_matching(self):
        g, good = self.tool("networkx", "nx_hk_mates", "davis_twomode")
        self.assertEqual(run("bipartite_matching_maximum", g, good), [1.0, 1.0])
        v = next(i for i, x in enumerate(good) if x == x)
        smaller = [cells.NA if i in (v, int(good[v])) else x for i, x in enumerate(good)]
        self.assertEqual(run("bipartite_matching_maximum", g, smaller), [1.0, 0.0])        # one pair fewer
        one_sided = [cells.NA if i == v else x for i, x in enumerate(good)]
        self.assertEqual(run("bipartite_matching_maximum", g, one_sided), [0.0, 0.0])
        pairs = self.tool("networkx", "nx_eppstein", "davis_twomode")[1]
        self.assertEqual(run("bipartite_matching_maximum", g, pairs), [1.0, 1.0])
        self.assertEqual(run("bipartite_matching_maximum", g, pairs + [pairs[0]]), [0.0, 0.0])
        triangle = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)])
        self.assertEqual(run("bipartite_matching_maximum", triangle, [1.0, 0.0, cells.NA]), [1.0, 0.0])
        alone, edge = objects.Graph(1, False, []), objects.Graph(2, False, [(0, 1, 1.0)])
        self.assertEqual(run("bipartite_matching_maximum", alone, [(-2.0, -2.0)]), [1.0, 1.0])   # the empty matching
        self.assertEqual(run("bipartite_matching_maximum", edge, [(-2.0, -2.0)]), [1.0, 0.0])    # and not a maximum here
        # -1 and NaN are no way to write "no mate" (reference format 2)
        for x in (-1.0, float("nan")):
            self.assertEqual(run("bipartite_matching_maximum", triangle, [1.0, 0.0, x]), [0.0, 0.0])

    def test_lowest_common_ancestors(self):
        # 0 -> 1, 0 -> 2, 1 -> 3, 2 -> 3, and 4 alone; pairs u <= v, u-major
        g = objects.Graph(5, True, [(0, 1, 1.0), (0, 2, 1.0), (1, 3, 1.0), (2, 3, 1.0)])
        NA = cells.NA
        good = [0, 0, 0, 0, NA, 1, 0, 1, NA, 2, 2, NA, 3, NA, 4]
        self.assertEqual(run("dag_lca_valid", g, [float(x) for x in good]), [1.0])
        # an ancestor above, an invented one, none, no node, and -1, which is no way to write none
        for k, x in ((7, 0), (4, 0), (0, NA), (14, 9), (4, -1)):
            bad = list(good)
            bad[k] = x
            self.assertEqual(run("dag_lca_valid", g, [float(x) for x in bad]), [0.0], (k, x))

    def test_maximal_cliques(self):
        g, good = self.tool("networkx", "nx_cliques_order", "karate")
        self.assertEqual(run("maximal_cliques_twice", g, good), [1.0])
        self.assertEqual(run("maximal_cliques_twice", g, good[1:]), [0.0])                 # one left out
        self.assertEqual(run("maximal_cliques_twice", g, [good[1]] + good[1:]), [0.0])     # one repeated
        self.assertEqual(run("maximal_cliques_twice", g, [good[0][:-1]] + good[1:]), [0.0])   # not maximal

    def test_asteroidal_triple(self):
        # a claw with every edge subdivided: its three ends are the one asteroidal triple
        g = objects.Graph(7, False, [(0, 1, 1.0), (0, 2, 1.0), (0, 3, 1.0), (1, 4, 1.0), (2, 5, 1.0), (3, 6, 1.0)])
        self.assertEqual(run("asteroidal_triple_valid", g, [4.0, 5.0, 6.0]), [1.0])
        self.assertEqual(run("asteroidal_triple_valid", g, [4.0, 5.0, 3.0]), [0.0])
        self.assertEqual(run("asteroidal_triple_valid", g, [cells.NA]), [0.0])             # it has one
        path = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0)])
        self.assertEqual(run("asteroidal_triple_valid", path, [cells.NA]), [1.0])
        self.assertEqual(run("asteroidal_triple_valid", path, [-1.0]), [0.0])              # -1 is no node

    def test_greedy_group_closeness(self):
        g, good = self.tool("networkit", "grpcl_greedy", "karate")
        self.assertEqual(run("group_closeness_greedy", g, good), [1.0])
        self.assertEqual(run("group_closeness_greedy", g, [good[1], good[0], good[2]]), [0.0])
        self.assertEqual(run("group_closeness_greedy", g, good[:2]), [0.0])
        # NetworKit's first node on borders_europe is no least-sum choice; its search bound is (F170)
        g, t = self.tool("networkit", "grpcl_greedy", "real_small_borders_europe")
        self.assertEqual(run("group_closeness_greedy", g, t), [0.0])
        self.assertEqual(run("group_closeness_cut", g, t), [1.0])
        self.assertEqual(run("group_closeness_cut", g, [t[0], t[2], t[1]]), [0.0])         # the later steps are the greedy's

    def test_group_closeness_cut(self):
        # distance sums 15 10 10 9 10 15 11: node 3 is the least. The bound of node 2 at level 2 is
        # (3 * 1 + 2 * 2) + 4 * 1 - 2 = 9 as well (nodes 0 and 4 at distance 2, 5 beyond, node 4 with
        # two further links); no other node has a bound of 9
        e = [(0, 1), (1, 2), (1, 3), (2, 3), (2, 6), (3, 4), (4, 5), (4, 6)]
        g = objects.Graph(7, False, [(a, b, 1.0) for a, b in e])
        ok = {v for v in range(7) if any(run("group_closeness_cut", g, [v, a, b]) == [1.0]
                                         for a in range(7) for b in range(7) if len({v, a, b}) == 3)}
        self.assertEqual(ok, {2, 3})

    def test_steiner_tree(self):
        g, good = self.tool("rustworkx", "steiner_mehlhorn", "karate")
        self.assertEqual(run("steiner_mehlhorn_valid", g, good), [1.0, 1.0])
        self.assertEqual(run("steiner_mehlhorn_valid", g, good[1:])[0], 0.0)               # an edge left out
        # terminals 0 and 3 at distance 1, joined the long way round
        ring = objects.Graph(4, False, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (3, 0, 1.0)])
        self.assertEqual(run("steiner_mehlhorn_valid", ring, [3.0]), [1.0, 1.0])
        self.assertEqual(run("steiner_mehlhorn_valid", ring, [0.0, 1.0, 2.0]), [1.0, 0.0])
        self.assertEqual(run("steiner_mehlhorn_valid", ring, [3.0, 0.0]), [0.0, 0.0])      # a leaf that is none
        # of the terminals 0, 3, 6, 9 of a path of ten the first three: the tree that goes on to 9 is none for them
        path = objects.Graph(10, False, [(v, v + 1, 1.0) for v in range(9)])
        whole, three = [float(v) for v in range(9)], [float(v) for v in range(6)]
        for terminals, tree, other in (("third", whole, three), ("few", whole, three), ("three", three, whole)):
            self.assertEqual(run("steiner_mehlhorn_valid", path, tree, {"terminals": terminals}), [1.0, 1.0], terminals)
            self.assertEqual(run("steiner_mehlhorn_valid", path, other, {"terminals": terminals})[0], 0.0, terminals)


    def test_merge_optimum(self):
        # two triangles joined by an edge: the triangles are the optimum; a split one can be merged
        g = objects.Graph(6, False, [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0), (2, 3, 1.0),
                                     (3, 4, 1.0), (4, 5, 1.0), (3, 5, 1.0)])
        self.assertEqual(run("no_better_merge", g, [0.0] * 3 + [1.0] * 3), [1.0])
        self.assertEqual(run("no_better_merge", g, [0.0, 0.0, 2.0] + [1.0] * 3), [0.0])
        self.assertEqual(run("no_better_merge", g, [0.0] * 3 + [1.0] * 3, {"resolution": 0.1}), [0.0])
        cols = [(0.0, 0.0)] * 3 + [(1.0, 1.0)] * 3
        self.assertEqual(run("no_better_merge_arcs", g, cols), [1.0, 1.0])
        cols[2] = (0.0, 2.0)
        self.assertEqual(run("no_better_merge_arcs", g, cols), [1.0, 0.0])
        cols[2] = (2.0, 0.0)
        self.assertEqual(run("no_better_merge_arcs", g, cols), [1.0, 1.0])      # a lone node: gain 2 - 1 * 2
        # one arc: joining its ends gains 1 - 1 = 0 in a directed graph, 1 / 2 in an undirected one
        self.assertEqual(run("no_better_merge_arcs", objects.Graph(2, True, [(0, 1, 1.0)]), [0.0, 1.0]), [1.0])
        self.assertEqual(run("no_better_merge", objects.Graph(2, True, [(0, 1, 1.0)]), [0.0, 1.0]), [0.0])
        for e, c in (("nx_naive_greedy_exact", "no_better_merge"), ("nx_louvain_seeded", "no_better_merge_arcs")):
            g, good = self.tool("networkx", e, "karate")
            self.assertEqual(run(c, g, good), [1.0])
            alone = list(good)
            alone[11] = 99.0                                                    # its one neighbour is node 0
            self.assertEqual(run(c, g, alone), [0.0])
            for bad in (math.nan, math.inf):                                    # a node in no group, on a network without a tie too
                with self.assertRaisesRegex(objects.ObjectError, "names no group"):
                    run(c, objects.Graph(3, False, []), [bad, 1.0, 2.0])

    def test_tree_decompositions(self):
        g, good = self.tool("networkx", "ap_tw_min_degree", "kite")
        self.assertEqual(run("tree_decomposition_valid", g, good), [1.0, 1.0])
        self.assertEqual(run("tree_decomposition_valid", g, [4.0] + good[1:]), [1.0, 0.0])     # the width
        self.assertEqual(run("tree_decomposition_valid", g, good[:-1]), [0.0, 1.0])            # a link left out
        self.assertEqual(run("tree_decomposition_valid", g, good + [good[-1]]), [0.0, 1.0])    # a cycle
        g, good = self.tool("networkx", "st_junction", "kite")
        self.assertEqual(run("junction_tree_valid", g, good), [1.0, 1.0])
        self.assertEqual(run("junction_tree_valid", g, good[:-1])[0], 0.0)
        at = good.index((1.0, 7.0))
        self.assertEqual(run("junction_tree_valid", g, good[:at] + [(1.0, 6.0)] + good[at + 1:])[1], 0.0)
        g, good = self.tool("networkx", "st_chordal_order", "kite")
        self.assertEqual(run("chordal_cliques_valid", g, good), [1.0])
        self.assertEqual(run("chordal_cliques_valid", g, good[1:]), [0.0])
        self.assertEqual(run("chordal_cliques_valid", g, good + [(1.0, 3.0)]), [0.0])          # not maximal
        ring = objects.Graph(4, False, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (3, 0, 1.0)])
        self.assertEqual(run("chordal_cliques_valid", ring, [(0.0, 1.0), (1.0, 2.0), (2.0, 3.0), (0.0, 3.0)]), [0.0])

    def test_planar_embedding(self):
        g, good = self.tool("networkx", "st_embedding", "kite")
        self.assertEqual(run("planar_embedding_valid", g, good), [1.0, 1.0])
        swapped = list(good)
        swapped[1], swapped[2] = swapped[2], swapped[1]                 # another rotation at node 0
        self.assertEqual(run("planar_embedding_valid", g, swapped), [1.0, 0.0])
        other = list(good)
        other[1] = 9.0                                                  # no neighbour of node 0
        self.assertEqual(run("planar_embedding_valid", g, other), [0.0, 0.0])
        with self.assertRaises(objects.ObjectError):
            run("planar_embedding_valid", g, [cells.NA])

    def test_max_weight_clique(self):
        g, good = self.tool("networkx", "max_weight_clique_nodes", "karate")
        self.assertEqual(run("max_weight_clique_valid", g, good), [1.0, 1.0])
        self.assertEqual(run("max_weight_clique_valid", g, good[1:]), [1.0, 0.0])
        self.assertEqual(run("max_weight_clique_valid", g, [float(v) for v in range(g.n)])[0], 0.0)

    def test_hamiltonian_path(self):
        def held(g, lines):
            return run("hamiltonian_path_valid", g, lines)
        # 0 beats 1, 2 and 3, 1 beats 2 and 3, 2 beats 3: one path; the arc 3 -> 0 in place of 0 -> 3 leaves others
        order = objects.Graph(4, True, [(a, c, 1.0) for a in range(4) for c in range(a + 1, 4)])
        self.assertEqual(held(order, [0.0, 1.0, 2.0, 3.0]), [1.0])
        for bad in ([0.0, 1.0, 3.0, 2.0], [0.0, 1.0, 2.0], [0.0, 1.0, 2.0, 2.0], [3.0, 2.0, 1.0, 0.0], [0.0, 1.0, 2.0, 7.0],
                    [cells.NA], [0.0, 1.0, 2.0, cells.NA]):
            self.assertEqual(held(order, bad), [0.0], bad)
        fork = objects.Graph(4, True, [(0, 1, 1.0), (0, 2, 1.0), (0, 3, 1.0), (1, 0, 1.0), (2, 2, 1.0)])
        self.assertEqual((held(fork, [cells.NA]), held(fork, [1.0, 0.0, 2.0, 3.0])), ([1.0], [0.0]))
        self.assertEqual(held(objects.Graph(1, True, []), [0.0]), [1.0])
        hard = objects.Graph(4, True, order.edges)
        hard.found["hamiltonian"] = None                                # the search was cut short: no verdict on "none"
        with self.assertRaises(objects.NotDecided):
            held(hard, [cells.NA])
        self.assertEqual(held(hard, [0.0, 1.0, 2.0, 3.0]), [1.0])

    def test_bisection(self):
        karate, good = self.tool("networkx", "nx_kernighan_lin", "karate")
        self.assertEqual(run("kernighan_lin_valid", karate, good), [1.0, 1.0, 1.0])
        self.assertEqual(run("kernighan_lin_valid", karate, [1.0 - x for x in good]), [1.0, 1.0, 1.0])
        got = {tuple(run("kernighan_lin_valid", karate, [1.0 - x if v in (0, u) else x for v, x in enumerate(good)]))
               for u in range(34) if good[u] != good[0]} | {tuple(run("kernighan_lin_valid", karate, [
                   1.0 - x if v in (9, u) else x for v, x in enumerate(good)])) for u in range(34) if good[u] != good[9]}
        self.assertEqual(got, {(1.0, 0.0, 0.0), (1.0, 0.0, 1.0)})       # one exchange away, the one back lowers the cut
        self.assertEqual(run("kernighan_lin_valid", karate, [1.0 - good[0]] + good[1:]), [0.0] * 3)      # 16 and 18
        self.assertEqual(run("kernighan_lin_valid", karate, [1.0] * 34), [0.0] * 3)
        # three ties 0-1, 2-3, 4-5 and the start 0 1 2 | 3 4 5, which cuts one; 0 2 4 | 1 3 5 cuts all three
        ties = objects.Graph(6, False, [(0, 1, 1.0), (2, 3, 1.0), (4, 5, 1.0)])
        self.assertEqual(run("kernighan_lin_valid", ties, [0.0, 0.0, 0.0, 1.0, 1.0, 1.0]), [1.0, 1.0, 1.0])
        self.assertEqual(run("kernighan_lin_valid", ties, [0.0, 1.0, 0.0, 1.0, 0.0, 1.0]), [1.0, 0.0, 0.0])
        # the weights count: of 0-1 (5) and 0-2, 1-3 (1 each), 0 1 | 2 3 cuts two and is best, 0 2 | 1 3 cuts five
        heavy = objects.Graph(4, False, [(0, 1, 5.0), (0, 2, 1.0), (1, 3, 1.0)], True)
        self.assertEqual(run("kernighan_lin_valid", heavy, [0.0, 0.0, 1.0, 1.0]), [1.0, 1.0, 1.0])
        self.assertEqual(run("kernighan_lin_valid", heavy, [0.0, 1.0, 0.0, 1.0]), [1.0, 0.0, 0.0])
        for lines in ([1.0] * 33, [cells.NA] * 34):
            with self.assertRaises(objects.ObjectError):
                run("kernighan_lin_valid", karate, lines)
        # the start itself, which no single exchange betters, is valid and no more
        spec = {"check": "kernighan_lin_valid"}
        flat = [0.0, 0.0, 0.0, 1.0, 1.0, 1.0]
        self.assertIn("the one the method starts from", objects.judged(spec, ties, {}, flat)[1])
        self.assertEqual(objects.judged(spec, karate, {}, good)[1], "")

    def test_tours(self):
        g, good = self.tool("networkx", "gt_tsp_christofides_tour", "karate")
        self.assertEqual(run("christofides_tour_valid", g, good), [1.0, 1.0, 1.0])
        self.assertEqual(run("christofides_tour_valid", g, [good[0] + 1] + good[1:]), [1.0, 0.0, 1.0])
        self.assertEqual(run("christofides_tour_valid", g, good[:-1]), [0.0, 0.0, 0.0])
        # a path of eight nodes: twice its tree is 14, the tour that jumps about is longer
        path = objects.Graph(8, False, [(i, i + 1, 1.0) for i in range(7)])
        jump = [0.0, 7.0, 1.0, 6.0, 2.0, 5.0, 3.0, 4.0, 0.0]
        self.assertEqual(run("christofides_tour_valid", path, [32.0] + jump), [1.0, 1.0, 0.0])
        g, good = self.tool("networkx", "st_tsp", "kite")
        self.assertEqual(run("tour_walks_valid", g, good), [1.0] * 4)
        for i, k in ((0, 0), (1, int(good[0]) + 1), (2, int(good[0] + good[int(good[0]) + 1]) + 2)):
            bad = list(good)
            bad[k + 1] = 9.0 if bad[k + 1] != 9.0 else 0.0              # node 9 hangs on node 8 alone
            got = run("tour_walks_valid", g, bad)
            self.assertEqual((got[i], sum(got[:3])), (0.0, 2.0), i)


def flags(check, g, lines, params=None):
    return [x for ln in run(check, g, lines, params) for x in objects.group(ln)]


class HoldsWhatItSays(unittest.TestCase):
    """Answers a check once let through, each with the bound or rule that refuses it."""

    @classmethod
    def setUpClass(cls):
        cls.common = _harness()
        cls.graph = {f: graph_of(cls.common.load_fixture(f)) for f in ("karate", "star8", "davis_twomode", "path10")}

    def split_up(self, g, due):
        """A proper colouring with `due` colours: a two- or greedy colouring whose classes are split."""
        colour = {}
        for v, near in g.simple_adj().items():
            colour[v] = next(c for c in range(g.n) if all(colour.get(u) != c for u in near))
        while len(set(colour.values())) < due:
            by = {}
            for v, c in colour.items():
                by.setdefault(c, []).append(v)
            colour[max(by.values(), key=len)[-1]] = max(colour.values()) + 1
        return [float(colour[v]) for v in range(g.n)]

    def test_colours_are_held_to_the_bound_of_the_order(self):
        for fixture, strategy, due in (("karate", "largest_first", 18), ("star8", "largest_first", 8),
                                       ("davis_twomode", "saturation_largest_first", 15)):
            g = self.graph[fixture]
            self.assertIn(0.0, flags("greedy_color_valid", g, self.split_up(g, due), {"strategy": strategy}), fixture)
        g = self.graph["karate"]                              # and in all five of st_coloring_valid
        got = flags("st_coloring_valid", g, [float(v) for v in range(g.n)] * 5)
        self.assertEqual(got[:3], [0.0] * 3)

    def test_an_equitable_colouring_may_be_numbered_from_one(self):
        edge = objects.Graph(2, False, [(0, 1, 1.0)])
        self.assertEqual(flags("st_coloring_valid", edge, [1.0, 2.0] * 5), [1.0] * 5)

    def test_matchings_reach_half_of_the_largest_weight(self):
        path = objects.Graph(4, False, [(0, 1, 1.0), (1, 2, 5.0), (2, 3, 1.0)], True)
        got = flags("two_matchings_valid", path, [2.0, 0.0, 2.0, 0.0])
        self.assertIn(0.0, got[:2])
        self.assertEqual(got[2], 0.0)
        self.assertEqual(flags("two_matchings_valid", path, [1.0, 1.0, 1.0, 1.0]), [1.0] * 3)

    def test_feedback_sets_are_the_smallest_or_minimal(self):
        g = self.graph["karate"]
        every = [float(i) for i in range(len(g.edges))]
        self.assertEqual(flags("feedback_arc_set", g, every), [0.0])
        ring = objects.Graph(4, True, [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0), (2, 3, 1.0), (3, 0, 1.0)])
        self.assertEqual(flags("feedback_arc_set", ring, [0.0]), [1.0])
        self.assertEqual(flags("feedback_arc_set", ring, [2.0, 4.0]), [0.0])            # minimal, and one too many
        heuristic = {"fn": "gt_fas_eades_valid"}
        self.assertEqual(flags("feedback_arc_set", ring, [2.0, 4.0], heuristic), [1.0])     # as a heuristic may
        self.assertEqual(flags("feedback_arc_set", ring, [0.0, 1.0, 3.0], heuristic), [0.0])    # above half the arcs
        loop = objects.Graph(2, True, [(1, 0, 1)] * 4 + [(0, 1, 1), (1, 1, 1)])      # python-igraph's answer (F350)
        self.assertEqual(flags("feedback_arc_set", loop, [0.0, 1.0, 2.0, 3.0, 5.0], heuristic), [0.0])
        self.assertEqual(flags("feedback_arc_set", loop, [4.0, 5.0], heuristic), [1.0])
        two = objects.Graph(5, False, [(0, 1, 1), (1, 2, 1), (2, 0, 1), (2, 3, 1), (3, 4, 1), (4, 2, 1)])
        self.assertEqual(flags("feedback_vertex_set", two, [2.0]), [1.0])
        self.assertEqual(flags("feedback_vertex_set", two, [0.0, 3.0]), [0.0])
        self.assertEqual(flags("feedback_vertex_set", two, [float(v) for v in range(5)]), [0.0])

    def test_tours_are_what_their_names_say(self):
        path = objects.Graph(5, False, [(i, i + 1, 1.0) for i in range(4)])
        crossing = [12.0, 0.0, 3.0, 1.0, 4.0, 2.0, 0.0]              # 3 + 2 + 3 + 2 + 2
        line = [8.0, 0.0, 1.0, 2.0, 3.0, 4.0, 0.0]
        self.assertEqual(flags("closed_tour", path, crossing), [0.0])
        self.assertEqual(flags("closed_tour", path, line), [1.0])
        for k in (1, 3):                                             # 2-opt and nearest neighbour are local rules
            self.assertEqual(flags("five_closed_tours", path, [x for i in range(5) for x in (crossing if i == k else line)]),
                             [float(i != k) for i in range(5)])

    def test_the_stated_length_is_held_at_the_scale_of_the_weights(self):
        tiny = objects.Graph(3, False, [(0, 1, 1e-10), (1, 2, 1e-10)], True)
        for length, right in ((4e-10, 1.0), (0.0, 0.0), (-5e-10, 0.0), (4e-10 * (1 + 1e-12), 1.0)):
            self.assertEqual(flags("closed_tour", tiny, [length, 0.0, 1.0, 2.0, 0.0]), [right], length)

    def test_a_tie_that_rounding_breaks_is_a_tie(self):
        """0.1 + 0.2 is above 0.3 in floating point: a tool may take two such distances in either order."""
        unit = 10**16
        for off, right in ((0, True), (5, True), (unit // 1000, False)):
            # every pair at distance 1 but 2-3 at 2, and 0-1 longer by `off`: each start of the round 0-1-2-3
            # goes over 0-1 while another node is at distance 1
            d = [[0, unit + off, unit, unit], [unit + off, 0, unit, unit], [unit, unit, 0, 2 * unit],
                 [unit, unit, 2 * unit, 0]]
            self.assertEqual(objects._nearest_neighbour(d, [0, 1, 2, 3]), right, off)
            line = [[0, unit, unit + off, unit], [unit, 0, 9 * unit, 9 * unit],
                    [unit + off, 9 * unit, 0, 9 * unit], [unit, 9 * unit, 9 * unit, 0]]
            # node 0 is near the three others: the greedy tour takes any two of them that tie
            self.assertEqual(objects._greedy_edge(line, [0, 2, 3, 1]), right, off)

    def test_a_flow_keeps_every_capacity_and_may_be_rounded(self):
        g = objects.Graph(3, True, [(0, 1, 1e15), (1, 2, 1.0)], True)
        self.assertEqual(flags("maximum_flow", g, [4.0, 4.0, 4.0]), [4.0, 0.0])
        self.assertEqual(flags("maximum_flow", g, [1.0, 1.0, 1.0]), [1.0, 1.0])
        self.assertEqual(flags("maximum_flow", g, [1.0, 1.0, 1.0 + 1e-10]), [1.0, 1.0])      # a solver right to 1e-10
        self.assertEqual(flags("maximum_flow", g, [1.0, 1.0, 1.0 + 1e-6]), [1.0, 0.0])

    def test_nothing_is_hidden_in_a_line(self):
        path = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0)])
        for check, lines in (("closed_tour", [(4.0, 99.0), (0.0, 7.0), 1.0, 2.0, 0.0]),
                             ("two_matchings_valid", [(1.0, 9.0), 0.0, 1.0, 0.0]),
                             ("maximum_flow", [(1.0, 5.0), 1.0, 1.0]),
                             ("fluid_group_count", [(0.0, 1.0), 0.0, 0.0])):
            with self.assertRaises(objects.ObjectError, msg=check):
                run(check, path, lines)

    def test_labels_are_numbers(self):
        g = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)])
        for check in ("energy_of_partition", "codelength_of_partition"):
            for bad in (math.nan, cells.NA, math.inf):
                try:
                    self.assertEqual(flags(check, g, [0.0, bad, bad, bad]), [0.0], (check, bad))
                except objects.ObjectError:
                    pass

    def test_a_copy_of_an_edge_is_a_number(self):
        double = objects.Graph(2, False, [(0, 1, 1.0), (0, 1, 1.0)])
        self.assertEqual(flags("euler_circuit", double, [(k % 2, 1 - k % 2, float(k)) for k in range(4)]), [1.0] * 3)
        self.assertIn(0.0, flags("euler_circuit", double, [(k % 2, 1 - k % 2, float("nan")) for k in range(4)]))

    def test_no_edge_no_component(self):
        none = objects.Graph(3, False, [])
        self.assertEqual(run("biconnected_components", none, []), [])
        self.assertNotEqual(run("biconnected_components", none, [(999.0, -5.0)]), [])

    def test_random_trees_differ(self):
        g = self.graph["karate"]
        seen, tree = {0}, []
        for _ in range(g.n):
            for i, (a, c, _w) in enumerate(g.edges):
                if (a in seen) != (c in seen):
                    seen |= {a, c}
                    tree.append(float(i))
        spec = object_entries()["rst_valid"]
        self.assertIn(0.0, flags("spanning_trees_valid", g, [tuple(tree)] * 55, spec["params"]))

    def test_a_declared_difference_is_not_excused_by_an_idle_answer(self):
        """runner/declared.py has_property: an answer that needs no work is no evidence of the difference."""
        from runner import declared
        g, n = self.graph["karate"], self.graph["karate"].n
        everyone = tuple(float(v) for v in range(n))
        for check, lines in (("no_better_merge", [0.0] * n), ("no_better_merge_arcs", [0.0] * n),
                             ("tree_decomposition_valid", [float(n - 1), (0.0,) + everyone]),
                             ("junction_tree_valid", [(0.0,) + everyone]), ("chordal_cliques_valid", [everyone])):
            got, _why = declared.has_property(check, g, {}, refs.mode_values(lines, "values"))
            self.assertIsNot(got, True, check)
        self.assertIs(declared.has_property("no_better_merge", g, {}, [0.0])[0], False)

    def test_a_check_that_breaks_says_nothing_of_a_declared_difference(self):
        import functools
        from runner import declared
        from runner.tests.test_guarded import breaks, planted
        with planted(functools.partial(breaks, ZeroDivisionError("planted"))):
            with self.assertRaisesRegex(declared.CheckFailed, "ZeroDivisionError: planted"):
                declared.has_property("planted", self.graph["star8"], {}, [1.0])

    def test_a_declared_difference_is_read_under_the_limits(self):
        from runner import declared
        from runner.tests.test_guarded import planted, spins
        with planted(spins, cpu=1):
            ok, why = declared.has_property("planted", self.graph["star8"], {}, [1.0])
        self.assertIsNone(ok)
        self.assertIn("more than 1 s", why)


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


class ALightTieBesideHeavyOnes(unittest.TestCase):
    """A weight of 0.0001 beside weights of 1000000 is a whole tie, and an answer that is worse by it is worse: a relative
    1e-9 of the total hid it, where the rounding of a sum of doubles is all a tool is owed."""

    def checks(self, name, n, edges, lines, params=None):
        from runner import standing
        g = objects.Graph(n, False, edges, True)
        got = objects.CHECKS[name](g, params or {}, lines)
        return got, standing.of({"check": name}, g, params or {}, lines, got)

    def test_a_tour_that_is_longer_by_it_is_not_the_shortest(self):
        far, near = 1000000.0001, 1000000.0
        edges = [(0, 1, near), (1, 2, near), (2, 3, near), (3, 0, near), (0, 2, far), (1, 3, far)]
        for tour, length, right in (([0, 1, 2, 3, 0], 4000000.0, 1.0), ([0, 1, 3, 2, 0], 4000000.0002, 0.0)):
            self.assertEqual(self.checks("closed_tour", 4, edges, [length] + [float(v) for v in tour]), ([right], ""))
        short, long_ = [4000000.0, 0.0, 1.0, 2.0, 3.0, 0.0], [4000000.0002, 0.0, 1.0, 3.0, 2.0, 0.0]
        self.assertEqual(self.checks("five_closed_tours", 4, edges, short + long_ + short * 3)[0][1], 0.0)     # 2-opt: an exchange shortens it
        self.assertEqual(self.checks("five_closed_tours", 4, edges, short * 5)[0], [1.0] * 5)

    def test_labels_tie_within_the_margin_their_statement_writes(self):
        """harness/statements/communities.toml: scores are equal up to a relative 1e-9, so the light tie is none here."""
        edges = [(0, 1, 1000000.0), (0, 2, 1000000.0001), (2, 3, 5000000.0)]
        self.assertEqual(self.checks("label_prop_fixed_point", 4, edges, [1.0, 1.0, 2.0, 2.0], {"weighted": True})[0], [1.0])
        far = [(0, 1, 1000000.0), (0, 2, 1000000.01), (2, 3, 5000000.0)]
        self.assertEqual(self.checks("label_prop_fixed_point", 4, far, [1.0, 1.0, 2.0, 2.0], {"weighted": True})[0], [0.75])
        self.assertEqual(self.checks("label_prop_fixed_point", 4, edges, [2.0, 2.0, 2.0, 2.0], {"weighted": True})[0], [1.0])

    def test_a_path_that_is_longer_by_it_is_beyond_the_stretch(self):
        path = [(0, 1, 1000000.0), (1, 2, 1000000.0), (2, 3, 1000000.0001)]
        lines = [(0.0, 1.0), (1.0, 2.0), (2.0, 3.0)]
        self.assertEqual(self.checks("spanner", 4, path + [(0, 3, 1000000.0)], lines, {"stretch": 3})[0], [0.0])
        self.assertEqual(self.checks("spanner", 4, path + [(0, 3, 1000000.0001)], lines, {"stretch": 3})[0], [1.0])

    def test_the_last_place_of_a_sum_of_doubles_is_no_difference(self):
        self.assertTrue(objects.no_longer(0.1 + 0.2, 0.3, 2))
        self.assertFalse(objects.no_longer(1000000.0001, 1000000.0, 16))


class ABoundPassedByALightTie(unittest.TestCase):
    """What a method proves of its answer (twice a spanning tree, half a matching, the tree of the terminals' distances) and the
    order of its steps were held to a relative 1e-9 and 1e-12, which hid a tie of 0.0001 or 0.000001 beside 1000000."""
    PATH = [(0, 1, 1000000.0), (1, 2, 0.00005), (2, 3, 1000000.0)]         # a spanning tree of 2000000.00005

    def checks(self, name, n, edges, lines, params=None):
        return objects.CHECKS[name](objects.Graph(n, False, edges, True), params or {}, lines)

    def test_a_tour_longer_than_twice_the_tree(self):
        there = [4000000.0001, 0.0, 1.0, 2.0, 3.0, 0.0]                    # 0-1-2-3 and straight back: twice the tree
        over = [4000000.0002, 0.0, 2.0, 1.0, 3.0, 0.0]                     # the middle edge four times
        self.assertEqual(self.checks("christofides_tour_valid", 4, self.PATH, there), [1.0, 1.0, 1.0])
        self.assertEqual(self.checks("christofides_tour_valid", 4, self.PATH, over), [1.0, 1.0, 0.0])
        self.assertEqual(self.checks("five_closed_tours", 4, self.PATH, there * 4 + over)[4], 0.0)
        self.assertEqual(self.checks("five_closed_tours", 4, self.PATH, there * 5)[4], 1.0)

    def test_a_walk_longer_than_twice_the_tree(self):
        back = [7.0, 0.0, 1.0, 2.0, 3.0, 2.0, 1.0, 0.0]
        over = [9.0, 0.0, 1.0, 2.0, 1.0, 2.0, 3.0, 2.0, 1.0, 0.0]
        self.assertEqual(self.checks("tour_walks_valid", 4, self.PATH, back * 3), [1.0] * 4)
        self.assertEqual(self.checks("tour_walks_valid", 4, self.PATH, over + back * 2), [1.0, 1.0, 1.0, 0.0])

    def test_a_matching_of_less_than_half_the_greedy_one(self):
        edges = [(0, 1, 2000000.0002), (2, 3, 1000000.0), (0, 2, 1000000.0001)]
        self.assertEqual(self.checks("two_matchings_valid", 4, edges, [1.0, 0.0, 1.0, 1.0])[2], 0.0)
        self.assertEqual(self.checks("two_matchings_valid", 4, edges, [1.0, 0.0, 1.0, 2.0])[2], 1.0)

    def test_a_tree_heavier_than_the_terminals_distance(self):
        edges = [(0, 3, 1000000.0), (0, 1, 500000.0), (1, 2, 0.0001), (2, 3, 500000.0)]       # the terminals: nodes 0 and 3
        self.assertEqual(self.checks("steiner_mehlhorn_valid", 4, edges, [1.0, 2.0, 3.0], {"weighted": True}), [1.0, 0.0])
        self.assertEqual(self.checks("steiner_mehlhorn_valid", 4, edges, [0.0], {"weighted": True}), [1.0, 1.0])

    def test_a_step_to_a_node_that_is_farther_by_it(self):
        near, far = 1000000.0, 1000000.000001
        edges = [(0, 1, near), (1, 3, near), (2, 3, near), (0, 2, far), (0, 3, far), (1, 2, far)]
        first = [4000000.000001, 0.0, 1.0, 3.0, 2.0, 0.0]                  # the three near pairs and the pair that closes them
        third = [4000000.000003, 0.0, 2.0, 1.0, 3.0, 0.0]                  # one near pair: every start leaves a nearer node aside
        self.assertEqual(self.checks("five_closed_tours", 4, edges, first * 5), [1.0] * 5)
        got = self.checks("five_closed_tours", 4, edges, third * 5)
        self.assertEqual((got[0], got[3]), (0.0, 0.0))


class OnlyEdgesOfPositiveWeightAreHeldToTheGreedyMatching(unittest.TestCase):
    """two_matchings_valid: "every positive-weight non-loop edge meets an edge of the matching that weighs no less". An edge of
    weight -1 between two matched ties of -3 is no such edge, and was held to it."""

    def test_a_negative_edge_beside_lighter_matched_ones(self):
        g = objects.Graph(4, False, [(0, 1, -3.0), (2, 3, -3.0), (0, 2, -1.0)], True)
        self.assertEqual(objects.CHECKS["two_matchings_valid"](g, {}, [2.0, 0.0, 1.0, 0.0]), [1.0, 1.0, 1.0])

    def test_the_lighter_of_two_parallel_edges_of_negative_weight(self):
        g = objects.Graph(2, False, [(0, 1, -1.0), (0, 1, -2.0)], True)
        self.assertEqual(objects.CHECKS["two_matchings_valid"](g, {}, [1.0, 1.0, 1.0, 0.0]), [1.0, 1.0, 1.0])

    def test_a_positive_edge_is_still_held_to_it(self):
        g = objects.Graph(4, False, [(0, 1, -3.0), (2, 3, -3.0), (0, 2, 1.0)], True)
        self.assertEqual(objects.CHECKS["two_matchings_valid"](g, {}, [2.0, 0.0, 1.0, 0.0]), [1.0, 0.0, 1.0])


if __name__ == "__main__":
    unittest.main()
