"""The entries whose answer is an object that the candidate once judged itself and reported as 1 (a decomposition, a
spanner, b-matchings, a cycle, an embedding, a drawing, a subgraph that proves something, a triple, walks). NetworkX's own
objects, built here by the scripts that write its references, and Boost's recorded ones give the reference on every
network; an object of another network, one with a fault in it, and the idle one do not."""
import importlib
import itertools
import json
import os
import random
import sys
import tempfile
import unittest
from fractions import Fraction
from unittest import mock

from runner import candidate, cells, config, guarded, lazy, objects, planarity, program, references as refs, verify
from runner.tests.test_objects import HARNESS, _harness, graph_of, lines_of_json, same

SCRIPTS = {"ap_nx_random_valid": "approximation", "ap_tw_min_degree_valid": "approximation", "gb_spanner_ok": "traversal_b",
           "pl_embedding_darts": "planarity", "pl_embedding_valid": "planarity", "pl_kuratowski_contained": "planarity",
           "pl_kuratowski_valid": "planarity", "pl_layout_valid": "planarity", "pl_outerplanar_valid": "planarity",
           "st_asteroidal_valid": "structure_nx", "st_embedding_euler": "structure_nx", "st_fill_valid": "structure_nx",
           "st_junction_valid": "structure_nx",
           "st_kuratowski": "structure_nx", "st_tsp_valid": "structure_nx", "st_mwm_pairs_valid": "structure_nx",
           "st_kfactor_edges_valid": "structure_nx"}
NO_TOOL = {"bmatching_valid", "cr_cycle_valid", "cr_cycle_valid_karp"}            # their objects are made below
DELIVERED = set(SCRIPTS) | NO_TOOL
SLOW = {"real_small_senate_month", "real_small_bea_use71", "real_small_state_migration"}       # seconds per object to make, in NetworkX
NA = cells.NA


def _here(edges, least, most, count=None):
    return program.solve(edges, least, most, count) if edges else "none" if any(least) else 0.0


IN_PROCESS = mock.patch.object(program, "heaviest", _here)      # the solver without a program started per case


def judged(spec, g, lines):
    """(checks, why no more than valid) of an answer, read as the judge reads one."""
    got, why = objects.judged(spec["object"], g, spec["params"], refs.mode_values(lines, "values"))
    return refs.mode_values(got, "values"), why


def agreed(spec, g, lines):
    try:
        got, only = judged(spec, g, lines)
    except objects.ObjectError:
        return False
    return not only and all(x == 1.0 for x in got if not cells.is_na(x)) and any(x == 1.0 for x in got)


class Delivered(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.common = _harness()
        cls.manifest = cls.common.load_manifest()
        sys.path.insert(1, os.path.join(HARNESS, "oracles"))
        cls.graphs, cls.loaded, cls.made = {}, {}, {}
        for name in cls.common.fixture_names():
            if name in SLOW:
                continue
            cls.loaded[name] = cls.common.load_fixture(name)
            cls.graphs[name] = graph_of(cls.loaded[name])
        import unit
        kept = []
        with mock.patch.object(objects, "of_fixture", lambda spec, fx, lines: kept.append(list(lines)) or [1.0]):
            for entry, area in SCRIPTS.items():
                mod, spec = importlib.import_module(area + "_networkx_oracle"), cls.manifest[entry]
                for name in cls.graphs:
                    fx = cls.loaded[name]
                    if cls.common.applies(spec, fx) and not cls.common.declared_undefined(spec, "networkx", fx):
                        kept.clear()
                        try:
                            if mod.cell(entry, spec, fx) is not None:
                                cls.made[entry, name] = kept[-1]
                        except unit.Declined:
                            pass

    def reference(self, entry, name, oracle="definition"):
        p = refs.golden_path(HARNESS, oracle, name, entry)
        return refs.mode_values(refs.parse_golden(p), "values") if os.path.exists(p) else None

    def meets(self, entry, name, lines):
        got, why = judged(self.manifest[entry], self.graphs[name], lines)
        ref = self.reference(entry, name)
        self.assertTrue(len(got) == len(ref) and all(map(same, got, ref)), (entry, name, got, ref))
        return why

    @IN_PROCESS
    def test_networkx_objects_give_the_reference(self):
        only = {}
        for (entry, name), lines in self.made.items():
            if self.reference(entry, name) is None:                 # no reference is committed yet
                self.assertNotIn(0.0, judged(self.manifest[entry], self.graphs[name], lines)[0], (entry, name))
            elif self.meets(entry, name, lines):
                only.setdefault(entry, []).append(name)
        self.assertEqual({e for e, _n in self.made}, set(SCRIPTS))
        self.assertGreater(len(self.made), 450)
        self.assertEqual(only, {
            "gb_spanner_ok": ["gnp_und_sparse", "real_weights_und", "twomode_weighted"],    # its spanner is the whole network
            "st_tsp_valid": ["real_small_activsg200"]})                                     # its greedy walk is long

    def test_boost_objects_give_the_reference(self):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "boost_objects.json")) as f:
            cases = json.load(f)["cases"]
        for c in cases:
            self.assertEqual(self.meets(c["entry"], c["fixture"], lines_of_json(c["lines"])), "")
        self.assertGreater(len(cases), 20)

    @IN_PROCESS
    def test_an_object_of_another_network_is_refused(self):
        """Every object on every network with other edges, those of 60 nodes at most and with a pair left apart (on a
        complete one any walk through its nodes is right). One bag of all nodes is valid anywhere, and agreed nowhere here."""
        tried, passed = {}, []
        for (entry, name), lines in self.made.items():
            if objects.absent([tuple(x) if isinstance(x, (tuple, list)) else float(x) for x in lines]):
                continue
            for other, g in self.graphs.items():
                fx = self.loaded[other]
                if other == name or (entry, other) not in self.made or not self.common.applies(self.manifest[entry], fx):
                    continue
                there = objects._pairs(g)
                if there == objects._pairs(self.graphs[name]) or g.n > 60 or 2 * len(there) == g.n * (g.n - 1):
                    continue
                if entry == "st_fill_valid" and self.made[entry, name] == self.made[entry, other] == [0]:
                    continue                    # nothing to add on either: the one answer where every cycle has its chords
                tried[entry] = tried.get(entry, 0) + 1
                if agreed(self.manifest[entry], g, lines):
                    passed.append((entry, name, other))
        self.assertEqual(set(tried), set(SCRIPTS))
        # three nodes far apart, or an odd subgraph, may be right on another network by chance: shown by the networks themselves
        right = {"st_asteroidal_valid", "pl_kuratowski_contained", "pl_kuratowski_valid", "st_kuratowski", "pl_outerplanar_valid"}
        # star8: one tie of a star is all its matchings have
        self.assertEqual([x for x in passed if x[0] not in right], [("st_mwm_pairs_valid", "pair", "star8")])
        for entry, name, other in passed:
            if entry not in right:
                continue
            edges = {tuple(sorted(map(int, e))) for e in self.made[entry, name]} if entry != "st_asteroidal_valid" else set()
            self.assertTrue(edges <= set(objects._pairs(self.graphs[other])), (entry, name, other))
        self.assertLess(len(passed), 0.2 * sum(tried.values()))

    def test_none_is_checked(self):
        """The answer NA is right exactly where there is no such object."""
        for entry in ("pl_embedding_valid", "pl_embedding_darts", "pl_layout_valid", "pl_kuratowski_valid", "st_kuratowski",
                      "pl_kuratowski_contained", "pl_outerplanar_valid", "st_asteroidal_valid", "st_tsp_valid", "st_embedding_euler"):
            seen = set()
            for name, g in self.graphs.items():
                ref = self.reference(entry, name)
                if ref is not None and self.common.applies(self.manifest[entry], self.loaded[name]):
                    got, _why = judged(self.manifest[entry], g, [NA])
                    none = cells.is_na(ref[0])
                    self.assertEqual(cells.is_na(got[0]) if none else got, True if none else [0.0] * len(ref), (entry, name))
                    seen.add(none)
            self.assertEqual(seen, {True, False}, entry)

    def test_none_reaches_the_check_in_the_verify_lane(self):
        """A lone NA of a candidate is an answer to these entries: held to the runner's search, right or wrong."""
        entries = {e: self.manifest[e] for e in ("st_hampath_valid", "pl_kuratowski_valid", "pl_embedding_valid", "cr_cycle_valid")}
        d, out = tempfile.mkdtemp(), tempfile.mkdtemp()
        for turn in range(3):
            lazy.write_candidate(d, entries, turn)
            _v, items, _s = verify.run_verify(config.load(), candidate.load(d), HARNESS, out, fixtures={"empty", "complete5_dir"},
                                              canaries=False, emit=lambda s: None)
            got = {(i["entry"], i["fixture"]): i["class"] for i in items if i["oracle"] == "definition"}
            if turn == 1:                                        # the second idle answer of the path and of the cycle is NA
                self.assertEqual(got["cr_cycle_valid", "empty"], verify.OBJECT_CHECKED)
                self.assertEqual(got["cr_cycle_valid", "complete5_dir"], "mismatch.value")
            if turn == 2:                                        # the third of the others
                self.assertEqual(got["pl_kuratowski_valid", "empty"], verify.OBJECT_CHECKED)
                self.assertEqual(got["pl_kuratowski_valid", "complete5_dir"], "mismatch.value")
                self.assertEqual(got["pl_embedding_valid", "complete5_dir"], verify.OBJECT_CHECKED)
                self.assertEqual(got["pl_embedding_valid", "empty"], "mismatch.value")
        self.assertFalse(objects.to_check({"check": "spanner"}, [NA]))                       # elsewhere NA is a refusal
        self.assertFalse(objects.to_check({"check": "planar_rotation"}, [NA], undefined=True))
        self.assertFalse(objects.to_check({"check": "planar_rotation"}, [NA, NA]))


def graph(n, edges, directed=False, weighted=False):
    return objects.Graph(n, directed, [(*e, 1.0) if len(e) == 2 else e for e in edges], weighted)


def held(check, g, lines, **params):
    return refs.mode_values(objects.evaluate({"check": check}, g, params, refs.mode_values(lines, "values")), "values")


def why(check, g, lines, **params):
    got, only = objects.judged({"check": check}, g, params, refs.mode_values(lines, "values"))
    return only


K5 = [(a, c) for a in range(5) for c in range(a + 1, 5)]
K4 = K5[:3] + K5[4:6] + K5[7:8]
SQUARE = [(0, 1), (1, 2), (2, 3), (3, 0)]


class Planted(unittest.TestCase):
    """Each fault comes out at the check it breaks."""

    def test_planar_rotation(self):
        g = graph(4, K4)                                         # K4 has one embedding and its mirror image
        good = [3, 1, 2, 3, 3, 0, 3, 2, 3, 0, 1, 3, 3, 0, 2, 1]
        self.assertEqual(held("planar_rotation", g, good), [1.0])
        self.assertEqual(held("planar_rotation", g, good[:14] + [1, 2]), [0.0])               # one node turned over: a torus
        self.assertEqual(held("planar_rotation", g, [3, 1, 2, 2] + good[4:]), [0.0])          # a neighbour twice
        self.assertEqual(held("planar_rotation", g, [2, 1, 2] + good[4:]), [0.0])             # one left out
        self.assertTrue(cells.is_na(held("planar_rotation", graph(5, K5), [NA])[0]))
        for lines in (good[:-1], [1.0], good + [0]):
            with self.assertRaises(objects.ObjectError):
                held("planar_rotation", g, lines)

    def test_planar_darts(self):
        g = graph(2, [(0, 1), (0, 1), (0, 0)])                   # a pair of parallel edges and a loop
        good = [4, 0, 2, 4, 5, 2, 3, 1]
        self.assertEqual(held("planar_darts", g, good), [1.0, 1.0, 1.0])
        self.assertEqual(held("planar_darts", g, [4, 0, 4, 2, 5, 2, 3, 1]), [1.0, 0.0, 0.0])  # the loop's ends apart
        self.assertEqual(held("planar_darts", g, [4, 0, 2, 4, 4, 2, 3, 1]), [0.0] * 3)        # an end twice
        self.assertEqual(held("planar_darts", g, [4, 0, 2, 4, 9, 2, 3, 1]), [0.0] * 3)        # none of the network
        self.assertEqual(held("planar_darts", g, [NA]), [0.0] * 3)

    def test_subgraphs_that_prove_something(self):
        g = graph(7, K5 + [(4, 5), (5, 6)])
        whole = objects._pairs(g)
        self.assertEqual(held("kuratowski_subdivision", g, K5), [1.0, 1.0])
        self.assertEqual(held("kuratowski_subdivision", g, [5, *K5]), [1.0, 1.0])
        self.assertEqual(held("kuratowski_subdivision", g, [33, *K5]), [0.0, 1.0])            # another kind
        self.assertEqual(held("kuratowski_subdivision", g, whole), [0.0, 1.0])                # edges to spare
        self.assertEqual(held("kuratowski_subdivision", g, K5[1:]), [0.0, 1.0])
        self.assertEqual(held("kuratowski_subdivision", g, [(0, 5), (5, 1), *K5[1:]]), [1.0, 0.0])   # no edges of the network
        self.assertEqual(held("kuratowski_subdivision", g, [NA]), [0.0, 0.0])
        self.assertEqual(held("kuratowski_subdivision", g, [(9, 1)]), [0.0, 0.0])
        for bad in (whole, K5[1:], [(0, 5), (5, 1), *K5[1:]], [NA], [], K5 + K5[:1]):
            self.assertEqual(held("kuratowski_in_the_graph", g, bad), [0.0], bad)
        self.assertEqual(held("kuratowski_in_the_graph", g, K5), [1.0])
        self.assertEqual((held("nonplanar_part", g, K5), why("nonplanar_part", g, K5)), ([1.0, 1.0], ""))
        self.assertEqual(held("nonplanar_part", g, whole), [1.0, 1.0])
        self.assertIn("not all are needed", why("nonplanar_part", g, whole))
        self.assertEqual(why("nonplanar_part", graph(5, K5), K5), "")                         # nothing can be left out
        self.assertEqual(held("nonplanar_part", g, K5[1:] + [(4, 5)]), [1.0, 0.0])
        self.assertEqual(held("nonplanar_part", g, K5 + [(0, 6)]), [0.0, 1.0])
        self.assertEqual(held("outerplanar_obstacle", g, K4), [1.0])
        for bad in (K4[1:], K5, [NA], SQUARE):
            self.assertEqual(held("outerplanar_obstacle", g, bad), [0.0], bad)
        self.assertTrue(cells.is_na(held("outerplanar_obstacle", graph(4, SQUARE), [NA])[0]))
        with self.assertRaises(objects.ObjectError):
            held("nonplanar_part", g, [0, 1, 2])

    def test_planar_drawing(self):
        g = graph(4, SQUARE + [(0, 2)])
        good = [(0, 0, 1, 2, 3), (2, 0, 2, 0), (2, 2, 3, 0, 1), (0, 2, 0, 2)]
        self.assertEqual(held("planar_drawing", g, good), [1.0] * 4)
        self.assertEqual(held("planar_drawing", g, [(-1, 0, 1, 2, 3), *good[1:]]), [0.0, 1.0, 1.0, 1.0])     # off the grid
        self.assertEqual(held("planar_drawing", g, [good[0], (2, 2, 2, 0), *good[2:]]), [1.0, 0.0, 0.0, 0.0])
        self.assertEqual(held("planar_drawing", g, [good[0], (0, 2, 2, 0), good[2], (0, 1, 0, 2)])[:3], [1.0, 1.0, 0.0])
        self.assertEqual(held("planar_drawing", g, [(0.5, 0, 1, 2, 3), *good[1:]]), [0.0] * 4)
        self.assertEqual(held("planar_drawing", g, [(0, 0, 1, 2), *good[1:]]), [1.0, 1.0, 1.0, 0.0])         # no such embedding
        star = graph(5, [(0, 1), (0, 2), (0, 3), (0, 4)])
        spokes = [(1, 1, 1, 2, 3, 4), (0, 1, 0), (1, 0, 0), (2, 1, 0), (1, 2, 0)]
        self.assertEqual(held("planar_drawing", star, spokes), [1.0] * 4)
        self.assertEqual(held("planar_drawing", star, [(1, 1, 1, 3, 2, 4), *spokes[1:]]), [1.0, 1.0, 1.0, 0.0])

    def test_triples(self):
        net = graph(7, [(0, 1), (1, 2), (0, 3), (3, 4), (0, 5), (5, 6)])       # three legs of two edges
        self.assertEqual(held("asteroidal_triple_found", net, [2, 4, 6]), [1.0])
        for bad in ([1, 3, 5], [2, 4, 0], [2, 4], [2, 4, 4], [NA], []):
            self.assertEqual(held("asteroidal_triple_found", net, bad), [0.0], bad)
        self.assertTrue(cells.is_na(held("asteroidal_triple_found", graph(4, SQUARE), [NA])[0]))

    def test_tree_decomposition(self):
        g = graph(4, SQUARE)
        good = [2, (0, 1, 2), (0, 2, 3), (-1, 0, 1)]
        self.assertEqual((held("tree_decomposition", g, good), why("tree_decomposition", g, good)), ([1.0] * 4, ""))
        self.assertEqual(held("tree_decomposition", g, [3, *good[1:]]), [1.0, 1.0, 0.0, 1.0])
        self.assertEqual(held("tree_decomposition", g, [1, (0, 1), (1, 2), (2, 3), (-1, 0, 1), (-1, 1, 2)]), [0.0, 1.0, 1.0, 1.0])
        self.assertEqual(held("tree_decomposition", g, good[:3]), [1.0, 0.0, 1.0, 1.0])       # 0 and 2 in bags apart
        ring = [2, (0, 1, 2), (0, 2, 3), (0, 2), (-1, 0, 1), (-1, 1, 2), (-1, 2, 0)]
        self.assertEqual(held("tree_decomposition", g, ring), [1.0, 0.0, 1.0, 1.0])
        self.assertEqual(held("tree_decomposition", g, [2, (0, 1, 9), (0, 2, 3), (-1, 0, 1)]), [0.0] * 4)

    def test_one_bag_of_a_whole_part(self):
        """One bag of all nodes is a tree decomposition of every network, with its true width: the first three results
        hold, and the fourth refuses it wherever the part it holds is not complete."""
        for name, n, edges, parts in (("square", 4, SQUARE, [range(4)]), ("path", 3, [(0, 1), (1, 2)], [range(3)]),
                                      ("two paths", 6, [(0, 1), (1, 2), (3, 4), (4, 5)], [range(3), range(3, 6)])):
            g = graph(n, edges)
            self.assertEqual(held("tree_decomposition", g, [n - 1, tuple(range(n))]), [1.0, 1.0, 1.0, 0.0], name)
            own = [len(parts[0]) - 1, *(tuple(p) for p in parts)]           # a bag for each part: as wrong
            self.assertEqual(held("tree_decomposition", g, own), [1.0, 1.0, 1.0, 0.0], name)
        # the bags that eliminating a node of least degree gives, begun at either end, written in either order
        path = graph(3, [(0, 1), (1, 2)])
        for right in ([1, (0, 1), (1, 2), (-1, 0, 1)], [1, (2, 1), (1, 0), (-1, 1, 0)]):
            self.assertEqual(held("tree_decomposition", path, right), [1.0] * 4)
        # a complete part is its own bag, and a part of one node too
        for n, edges, bags in ((4, K4, [(0, 1, 2, 3)]), (4, [(0, 1), (1, 2), (0, 2)], [(0, 1, 2), (3,)]), (2, [], [(0,), (1,)])):
            self.assertEqual(held("tree_decomposition", graph(n, edges), [max(map(len, bags)) - 1, *bags]), [1.0] * 4)
        # two parts in one bag: the bag holds a whole part that is not complete only if one of them is not
        self.assertEqual(held("tree_decomposition", graph(2, []), [1, (0, 1)]), [1.0] * 4)
        self.assertEqual(held("tree_decomposition", graph(4, [(0, 1), (1, 2)]), [3, (0, 1, 2, 3)])[3], 0.0)

    def test_junction_tree(self):
        g = graph(4, SQUARE)
        good = [(0, 0, 1, 2), (0, 0, 2, 3), (1, 0, 2), (-1, 0, 2), (-1, 2, 1)]
        self.assertEqual((held("junction_tree", g, good), why("junction_tree", g, good)), ([1.0] * 4, ""))
        self.assertEqual(held("junction_tree", g, good[:2] + [(1, 0), *good[3:]])[1], 0.0)
        self.assertEqual(held("junction_tree", g, good[:3]), [1.0, 0.0, 0.0, 0.0])
        self.assertEqual(held("junction_tree", g, [(0, 0, 1), (0, 1, 2), (0, 2, 3)])[0], 0.0)
        self.assertEqual(held("junction_tree", g, [(0, 0, 1, 2, 3), (0, 0, 1)])[0], 0.0)      # one inside the other
        # one clique of all nodes: a junction tree of the complete network, and of no other
        self.assertEqual(held("junction_tree", g, [(0, 0, 1, 2, 3)]), [1.0, 1.0, 1.0, 0.0])
        self.assertEqual((held("junction_tree", graph(4, K4), [(0, 0, 1, 2, 3)]), why("junction_tree", graph(4, K4), [(0, 0, 1, 2, 3)])),
                         ([1.0] * 4, ""))
        # the square can be made chordal by either diagonal, and both answers are right
        other = [(0, 1, 2, 3), (0, 0, 1, 3), (1, 3, 1), (-1, 0, 2), (-1, 2, 1)]
        self.assertEqual(held("junction_tree", g, other), [1.0] * 4)

    def test_junction_tree_of_a_chordal_network(self):
        """A chordal network has one list of maximal cliques: they are asked, in any order and tree, and nothing added."""
        path = graph(4, [(0, 1), (1, 2), (2, 3)])
        own = [(0, 0, 1), (0, 1, 2), (0, 2, 3), (1, 1), (1, 2), (-1, 0, 3), (-1, 3, 1), (-1, 1, 4), (-1, 4, 2)]
        self.assertEqual(held("junction_tree", path, own), [1.0] * 4)
        turned = [(0, 3, 2), (1, 2), (0, 2, 1), (1, 1), (0, 1, 0), (-1, 0, 1), (-1, 1, 2), (-1, 2, 3), (-1, 3, 4)]
        self.assertEqual(held("junction_tree", path, turned), [1.0] * 4)                       # the same tree, written from its end
        for bad in ([(0, 0, 1, 2, 3)],                                                      # everything in one clique
                    [(0, 0, 1, 2), (0, 2, 3), (1, 2), (-1, 0, 2), (-1, 2, 1)],              # the tie 0-2 added
                    [(0, 0, 1), (0, 1, 2, 3), (1, 1), (-1, 0, 2), (-1, 2, 1)]):             # the tie 1-3 added
            self.assertEqual(held("junction_tree", path, bad), [1.0, 1.0, 1.0, 0.0], bad)
        star = graph(4, [(0, 1), (0, 2), (0, 3)])
        self.assertEqual(held("junction_tree", star, [(0, 0, 1, 2, 3)]), [1.0, 1.0, 1.0, 0.0])
        parts = graph(4, [(0, 1), (2, 3)])                                                  # two parts: their cliques, not linked
        self.assertEqual(held("junction_tree", parts, [(0, 0, 1), (0, 2, 3)]), [1.0] * 4)
        self.assertEqual(held("junction_tree", parts, [(0, 0, 1, 2, 3)]), [1.0, 1.0, 1.0, 0.0])
        # a square with both diagonals to choose from: one is needed, two are one too many
        self.assertEqual(held("junction_tree", graph(4, SQUARE), [(0, 0, 1, 2, 3)])[3], 0.0)

    def test_minimal_fill(self):
        """On every graph of up to 5 nodes, every set of added edges passes exactly when it makes the graph chordal and no
        smaller part of it does: chordal by taking away nodes whose neighbours are pairwise tied, the parts tried one by one."""
        def chordal(n, edges):
            left = {v: {w for e in edges for w in e if v in e and w != v} for v in range(n)}
            while left:
                v = next((v for v, x in left.items() if all(x - {w} <= left[w] for w in x)), None)
                if v is None:
                    return False
                for w in left.pop(v):
                    left[w].discard(v)
            return True

        tried = passed = 0
        for n in range(1, 6):
            pairs = list(itertools.combinations(range(n), 2))
            good = {s for k in range(len(pairs) + 1) for s in map(frozenset, itertools.combinations(pairs, k)) if chordal(n, s)}
            for k in range(len(pairs) + 1):
                for there in map(frozenset, itertools.combinations(pairs, k)):
                    if n == 5 and k % 5 != 0 and min(there) != (0, 1):          # some of the largest will do
                        continue
                    rest = [e for e in pairs if e not in there]
                    for j in range(len(rest) + 1):
                        for new in itertools.combinations(rest, j):
                            least = not any(there | set(part) in good for i in range(j) for part in itertools.combinations(new, i))
                            got = held("minimal_fill", graph(n, there), [j, *new])
                            self.assertEqual(got, [float(there | set(new) in good), float(there | set(new) in good and least)], (there, new))
                            tried, passed = tried + 1, passed + (got == [1.0, 1.0])
        self.assertGreater(tried, 20000)
        self.assertGreater(passed, 800)
        g = graph(4, SQUARE)
        self.assertEqual(held("minimal_fill", g, [1, (0, 2)]), [1.0, 1.0])
        self.assertEqual(held("minimal_fill", g, [2, (0, 2), (1, 3)]), [1.0, 0.0])            # one of them would do
        self.assertEqual(held("minimal_fill", g, [0]), [0.0, 0.0])
        self.assertEqual(held("minimal_fill", g, [2, (0, 2)]), [1.0, 0.0])                    # another number than stated
        self.assertEqual(held("minimal_fill", g, [2, (0, 2), (2, 0)]), [1.0, 0.0])            # one pair twice
        self.assertEqual(held("minimal_fill", g, [2, (0, 2), (0, 1)]), [1.0, 0.0])            # an edge that is there
        self.assertEqual(held("minimal_fill", g, [1, (0, 9)]), [0.0, 0.0])
        with self.assertRaises(objects.ObjectError):
            held("minimal_fill", g, [1.0, 1.0])

    def test_walks(self):
        g = graph(4, [(0, 1), (1, 2), (2, 3)])
        good = [7, 0, 1, 2, 3, 2, 1, 0, 7, 3, 2, 1, 0, 1, 2, 3, 4, 0, 1, 2, 3]
        self.assertEqual((held("walks_that_meet_every_node", g, good), why("walks_that_meet_every_node", g, good)), ([1.0] * 3, ""))
        # the third walk need not end where it starts, and may: a closed walk past every node is one that passes
        closed = [*good[:16], *good[:8]]
        self.assertEqual((held("walks_that_meet_every_node", g, closed), why("walks_that_meet_every_node", g, closed)), ([1.0] * 3, ""))
        self.assertEqual(held("walks_that_meet_every_node", g, [*good[16:], *good[8:]]), [0.0, 1.0, 1.0])      # an open one for the first
        for k, bad in enumerate(([5, 0, 1, 2, 3, 0, *good[8:]], [*good[:8], 5, 1, 2, 3, 2, 1, *good[16:]], [*good[:16], 3, 0, 1, 2])):
            got = held("walks_that_meet_every_node", g, bad)
            self.assertEqual((got[k], sum(got)), (0.0, 2.0), k)
        long = [*good[:16], 9, 0, 1, 0, 1, 0, 1, 0, 1, 2]
        self.assertEqual(held("walks_that_meet_every_node", g, long), [1.0, 1.0, 0.0])
        long = [*good[:16], 10, 0, 1, 0, 1, 0, 1, 0, 1, 2, 3]
        self.assertIn("walk 3 is longer", why("walks_that_meet_every_node", g, long))
        self.assertEqual(held("walks_that_meet_every_node", g, [NA]), [0.0] * 3)
        self.assertTrue(cells.is_na(held("walks_that_meet_every_node", graph(3, [(0, 1)]), [NA])[0]))

    def test_spanner(self):
        g = graph(4, SQUARE)
        self.assertEqual(held("spanner", g, SQUARE[1:], stretch=3), [1.0])                    # 0-1 the long way round: 3
        self.assertEqual(held("spanner", g, SQUARE[2:], stretch=3), [0.0])
        self.assertEqual(held("spanner", g, SQUARE[1:], stretch=2), [0.0])
        self.assertEqual(held("spanner", g, SQUARE[2:] + [(0, 2)], stretch=3), [0.0])         # 0-2 is no edge
        self.assertEqual(held("spanner", g, SQUARE + SQUARE[:1], stretch=3), [0.0])
        self.assertEqual(held("spanner", g, [], stretch=3), [0.0])
        self.assertIn("could be left out", why("spanner", g, SQUARE, stretch=3))
        self.assertEqual(why("spanner", g, SQUARE, stretch=2), "")
        loops = graph(4, [*SQUARE, (1, 1), (2, 2)])                                          # seed 20270106888, s016_tree
        for kept, ok in ([], 1.0), ([(1, 1)], 1.0), ([(1, 1), (2, 2)], 1.0), ([(1, 1), (1, 1)], 0.0), ([(3, 3)], 0.0):
            self.assertEqual(held("spanner", loops, SQUARE[1:] + kept, stretch=3), [ok], kept)
        self.assertEqual(held("spanner", loops, [*SQUARE[2:], (1, 1), (2, 2)], stretch=3), [0.0])
        self.assertEqual(why("spanner", loops, [*SQUARE[1:], (1, 1), (2, 2)], stretch=3), "")
        self.assertIn("could be left out", why("spanner", loops, [*SQUARE, (1, 1)], stretch=3))
        heavy = graph(3, [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 0.5)], weighted=True)
        self.assertEqual(held("spanner", heavy, [(0, 1), (1, 2)], stretch=3), [0.0])          # 2 for an edge of 0.5
        self.assertEqual(held("spanner", heavy, [(0, 1), (0, 2)], stretch=3), [1.0])

    def test_best_cycle(self):
        """Against every cycle of small digraphs: the best one passes and every other fails, whichever ratio is stated."""
        draw, seen = random.Random(5), 0
        for _ in range(60):
            n = draw.randint(2, 5)
            g = graph(n, [(draw.randrange(n), draw.randrange(n)) for _ in range(draw.randint(1, 9))], directed=True)
            for params in ({"extreme": "minimum", "times": "pattern"}, {"extreme": "maximum"}):
                cost = [(7 * e + 3) % 11 - 3 for e in range(len(g.edges))]
                time = [1 + e % 3 if "times" in params else 1 for e in range(len(g.edges))]
                found = []
                for k in range(1, n + 1):
                    for at in itertools.permutations(range(len(g.edges)), k):
                        ends = [g.edges[i][:2] for i in at]
                        if len({a for a, _c in ends}) == k and all(x[1] == y[0] for x, y in zip(ends, ends[1:] + ends[:1])):
                            found.append((sum(cost[i] for i in at) / sum(time[i] for i in at), at))
                if not found:
                    self.assertEqual(held("best_cycle", g, [NA], **params), [1.0])
                    continue
                self.assertEqual(held("best_cycle", g, [NA], **params), [0.0])
                best = (max if params["extreme"] == "maximum" else min)(x for x, _at in found)
                for x, at in found:
                    self.assertEqual(held("best_cycle", g, [x, *at], **params), [float(abs(x - best) < 1e-9)], (g.edges, at))
                    self.assertEqual(held("best_cycle", g, [x + 0.01, *at], **params), [0.0])
                    seen += 1
        self.assertGreater(seen, 150)
        ring = graph(3, [(0, 1), (1, 2), (2, 0), (1, 0)], directed=True)
        for bad in ([0, 0, 1], [0, 0, 2, 1], [0, 0, 1, 2, 0, 3], [0, 0, 1, 9]):
            self.assertEqual(held("best_cycle", ring, bad, extreme="minimum"), [0.0], bad)

    @IN_PROCESS
    def test_bmatchings(self):
        """Against every set of edges of small networks."""
        draw = random.Random(3)
        for _ in range(25):
            n = draw.randint(2, 6)
            g = graph(n, [(draw.randrange(n), draw.randrange(n), float(draw.randint(-1, 5))) for _ in range(draw.randint(1, 8))],
                      weighted=True)
            may = [(), ()]
            for k in range(2):
                usable = [i for i, (a, c, w) in enumerate(g.edges) if a != c and (k == 0 or w > 0)]
                may[k] = [s for r in range(len(usable) + 1) for s in itertools.combinations(usable, r) if all(
                    sum(v in g.edges[i][:2] for i in s) <= 1 + v % 3 for v in range(n))]
            most, heaviest = max(map(len, may[0])), max(sum(g.edges[i][2] for i in s) for s in may[1])
            greedy, room = [], [1 + v % 3 for v in range(n)]
            for i in sorted(range(len(g.edges)), key=lambda i: -g.edges[i][2]):
                a, c, w = g.edges[i]
                if a != c and w > 0 and room[a] and room[c]:
                    room[a], room[c] = room[a] - 1, room[c] - 1
                    greedy.append(i)
            good = [next(s for s in may[0] if len(s) == most),
                    next(s for s in may[1] if sum(g.edges[i][2] for i in s) == heaviest), greedy]

            def three(*s):
                return held("three_bmatchings", g, [x for one in s for x in (len(one), *one)])
            self.assertEqual(three(*good), [1.0] * 3)
            for s in may[0]:
                self.assertEqual(three(s, *good[1:])[0], float(len(s) == most))
            for s in may[1]:
                self.assertEqual(three(good[0], s, greedy)[1], float(sum(g.edges[i][2] for i in s) == heaviest))
                if set(s) < set(greedy):
                    self.assertEqual(three(*good[:2], s)[2], 0.0)                    # one of its edges could still join
        two = graph(3, [(0, 1, 2.0), (0, 2, 1.0), (1, 1, 9.0)], weighted=True)         # node 0 has room for one edge
        self.assertEqual(held("three_bmatchings", two, [1, 1, 1, 1, 1, 1]), [1.0, 0.0, 0.0])    # the lighter edge taken
        self.assertEqual(held("three_bmatchings", two, [2, 0, 1] * 3), [0.0] * 3)               # too many at node 0
        self.assertEqual(held("three_bmatchings", two, [1, 2] * 3), [0.0] * 3)                  # a loop
        self.assertEqual(held("three_bmatchings", two, [2, 0, 0] * 3), [0.0] * 3)               # an edge twice

    def test_the_integer_program_leaves_no_threads_to_a_later_check(self):
        """A check forked from a process that solved one before, by itself or through the check, still ends (it once waited
        for the solver's threads)."""
        self.assertEqual(program.solve([[0, 1, 2.0], [0, 2, 1.0]], [0] * 3, [1] * 3), 2.0)
        two = graph(3, [(0, 1, 2.0), (0, 2, 1.0)], weighted=True)
        self.assertEqual(held("three_bmatchings", two, [1, 0] * 3), [1.0] * 3)
        again = graph(3, [(0, 1, 2.0), (0, 2, 1.0)], weighted=True)
        how, got = guarded.call(held, "three_bmatchings", again, [1.0, 0.0] * 3, cpu=20, wall=60)
        self.assertEqual((how, got), (guarded.OK, [1.0] * 3))

    @IN_PROCESS
    def test_three_best_matchings(self):
        """Against every matching of small networks, negative weights and parallel edges among them."""
        draw = random.Random(9)
        for _ in range(8):
            n = draw.randint(3, 6)
            g = graph(n, [(draw.randrange(n), draw.randrange(n), float(draw.randint(-2, 5))) for _ in range(draw.randint(2, 8))],
                      weighted=True)
            w, least = {}, {}                       # of parallel edges the heaviest counts, for the least weight the lightest
            for a, c, x in g.edges:
                if a != c:
                    e = (min(a, c), max(a, c))
                    w[e], least[e] = max(w.get(e, x), x), min(least.get(e, x), x)
            every = [m for r in range(n // 2 + 1) for m in itertools.combinations(w, r) if len({v for e in m for v in e}) == 2 * r]
            total = {m: sum(w[e] for e in m) for m in every}
            size = max(map(len, every))
            light = {m: sum(least[e] for e in m) for m in every}
            best = (max(total.values()), max(total[m] for m in every if len(m) == size))
            lowest = min(light[m] for m in every if len(m) == size)
            for m in every:
                got = held("three_best_matchings", g, [len(m), *(v for e in m for v in reversed(e))] * 3)
                self.assertEqual(got, [float(total[m] == best[0])] + [float(len(m) == size and total[m] == best[1]),
                                                                               float(len(m) == size and light[m] == lowest)])
        two = graph(4, [(0, 1), (1, 2), (2, 3)])
        good = [2, 0, 1, 2, 3]
        self.assertEqual(held("three_best_matchings", two, good * 3), [1.0] * 3)
        for bad in ([2, 0, 1, 1, 2], [2, 0, 1, 0, 1], [2, 0, 3, 1, 2], [2, 0, 1, 2, 9]):   # a node or a pair twice, no tie, no node
            self.assertEqual(held("three_best_matchings", two, bad + good * 2), [0.0, 1.0, 1.0], bad)
        for lines in (good * 2, good * 4, [NA], [3, 0, 1]):
            with self.assertRaises(objects.ObjectError):
                held("three_best_matchings", two, lines)

    @IN_PROCESS
    def test_a_matching_without_a_light_tie_is_not_the_heaviest(self):
        """Ties of weights 1 and 1e-10 that share no node: both together weigh 1.0000000001, in fractions, and the first alone 1. To a
        relative 1e-9 the first alone passed for a heaviest matching, and for a heaviest b-matching."""
        self.assertGreater(Fraction("1.0") + Fraction("1e-10"), Fraction("1.0"))
        for light in (1e-10, 1e-8, 1e-5):
            two = graph(4, [(0, 1, 1.0), (2, 3, light)], weighted=True)
            both = [2, 0, 1, 2, 3]
            self.assertEqual(held("three_best_matchings", two, both * 3), [1.0] * 3)
            self.assertEqual(held("three_best_matchings", two, [1, 0, 1] + both * 2), [0.0, 1.0, 1.0], light)
            self.assertEqual(held("three_bmatchings", two, [2, 0, 1] * 3), [1.0] * 3)
            self.assertEqual(held("three_bmatchings", two, [2, 0, 1, 1, 0, 2, 0, 1]), [1.0, 0.0, 1.0], light)
        # of the matchings with the most pairs, the one that is 1e-10 of the total lighter is not the heaviest, nor the heavier one the lightest
        path = graph(4, [(0, 1, 1.0), (1, 2, 5.0), (2, 3, 1.0), (0, 2, 1.0), (1, 3, 1.0 + 1e-10)], weighted=True)
        heavy, light = [2, 0, 2, 1, 3], [2, 0, 1, 2, 3]
        self.assertEqual(held("three_best_matchings", path, [1, 1, 2] + heavy + light), [1.0] * 3)
        self.assertEqual(held("three_best_matchings", path, [1, 1, 2] + light + heavy), [1.0, 0.0, 0.0])

    def test_two_factors(self):
        ring = graph(6, [(v, (v + 1) % 6) for v in range(6)] + [(0, 3)])
        one, two = [3, 0, 1, 2, 3, 5, 4], [6, *(x for v in range(6) for x in (v, (v + 1) % 6))]
        self.assertEqual(held("two_factors", ring, one + two), [1.0, 1.0])
        self.assertEqual(held("two_factors", ring, [2, 0, 1, 2, 3] + two), [0.0, 1.0])                 # two nodes left out
        self.assertEqual(held("two_factors", ring, [3, 0, 2, 1, 3, 5, 4] + two), [0.0, 1.0])           # 0-2 is no tie
        self.assertEqual(held("two_factors", ring, one + [6, *one[1:], *one[1:]]), [1.0, 0.0])         # each edge twice
        self.assertEqual(held("two_factors", ring, one + [NA]), [1.0, 0.0])                            # there is one
        self.assertEqual(held("two_factors", ring, [NA] + two), [0.0, 1.0])
        got = held("two_factors", graph(4, [(0, 1), (0, 2), (0, 3)]), [NA, NA])                      # a star: even, and none
        self.assertTrue(cells.is_na(got[0]) and cells.is_na(got[1]))
        got = held("two_factors", graph(3, [(0, 1), (1, 2), (2, 0)]), [NA, 3, 0, 1, 1, 2, 2, 0])       # odd
        self.assertTrue(cells.is_na(got[0]) and got[1] == 1.0)
        self.assertTrue(objects.to_check({"check": "two_factors"}, [NA, NA]))
        for lines in ([NA], one, one + two + [NA], [1, 0]):
            with self.assertRaises(objects.ObjectError):
                held("two_factors", ring, lines)

    def test_random_approximations(self):
        # a triangle with a tail 2-3-4: clustering (1 + 1 + 1/3) / 5 = 7/15, about 93 of 200; diameter 3
        g = graph(5, [(0, 1), (1, 2), (0, 2), (2, 3), (3, 4)])
        good = [2, 2, 4, 93, 3, 3, 1, 2, 4, 2, 2, 4]
        self.assertEqual(len(objects._pairs(g)), 5)
        self.assertEqual(held("random_approximations", g, good), [1.0] * 5)
        for k, at, x in ((0, 1, 3), (0, 2, 3), (1, 3, 0), (1, 3, 200), (2, 4, 4), (2, 4, 1), (3, 5, 2), (4, 8, 5)):
            bad = list(good)
            bad[at] = x
            got = held("random_approximations", g, bad)
            self.assertEqual((got[k], sum(got)), (0.0, 4.0), (k, at, x, got))
        poor = [*good[:8], 1, 1, 4]                                              # node 4 alone: moving 2 over cuts more
        self.assertEqual(held("random_approximations", g, poor), [1.0, 1.0, 1.0, 1.0, 0.0])
        self.assertIn("every node on one side", why("random_approximations", g, [*good[:5], 0, 0, *good[8:]]))
        apart = graph(3, [(0, 1)])
        got = held("random_approximations", apart, [2, 0, 2, 0, NA, 1, 1, 0, 1, 1, 0])
        self.assertTrue(cells.is_na(got[2]) and got[:2] + got[3:] == [1.0] * 4)
        self.assertEqual(held("random_approximations", apart, [2, 0, 2, 0, 1, 1, 1, 0, 1, 1, 0])[2], 0.0)


class Page(unittest.TestCase):
    """The examples of runner/JUDGE_YOUR_LIBRARY.md section 7."""

    def test_the_examples_are_right(self):
        manifest, seen = _harness().load_manifest(), set()
        with open(os.path.join(config.REPO, "runner", "JUDGE_YOUR_LIBRARY.md")) as f:
            rows = [ln.split("|")[1:-1] for ln in f.read().split("\n## 7. ")[1].split("\n## ")[0].splitlines() if ln.startswith("| `")]
        for names, net, answer in rows:
            edges = [tuple(map(int, e.replace("->", "-").split("-"))) for e in net.strip(" `").split()]
            lines = lines_of_json(json.loads(answer.split("`")[1]))
            for entry in names.replace("`", "").replace(" ", "").split(","):
                g = graph(1 + max(map(max, edges)), edges, directed="->" in net)
                got, only = judged(manifest[entry], g, lines)
                self.assertEqual((set(got), only), ({1.0}, ""), (entry, got))
                self.assertFalse(agreed(manifest[entry], g, [1]), entry)           # "mine is valid" is no object
                seen.add(entry)
        self.assertEqual(seen, DELIVERED)


class Planar(unittest.TestCase):
    def test_the_test_of_planarity_against_another(self):
        """Auslander and Parter's test and NetworkX's left-right one, on random networks near the edge between the two."""
        import networkx as nx
        draw, seen = random.Random(1), {True: 0, False: 0}
        for t in range(700):
            n = draw.randint(4, 13)
            g = nx.gnm_random_graph(n, draw.randint(n, min(3 * n, n * (n - 1) // 2)), seed=t)
            if t % 3 == 0:                                       # as many edges as stay planar, and perhaps one more
                pairs = list(itertools.combinations(range(n), 2))
                draw.shuffle(pairs)
                g = nx.empty_graph(n)
                for e in pairs:
                    g.add_edge(*e)
                    if not nx.check_planarity(g)[0]:
                        g.remove_edge(*e)
                if t % 2:
                    g.add_edge(*pairs[-1])
            want = nx.check_planarity(g)[0]
            self.assertEqual(planarity.planar(n, list(g.edges)), want, list(g.edges))
            seen[want] += 1
        self.assertGreater(min(seen.values()), 100)

    def test_no_verdict_is_said(self):
        g = graph(5, K5[:-1])
        self.assertIsNone(planarity.planar(5, K5[:-1], work=1))
        g.found["planar"] = None
        with self.assertRaises(objects.NotDecided):
            held("planar_rotation", g, [NA])


if __name__ == "__main__":
    unittest.main()
