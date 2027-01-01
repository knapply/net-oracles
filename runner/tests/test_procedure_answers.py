"""The properties of runner/objects.py that stand where no definition gives an answer (NetworkX's own procedures): each
holds for the answer the reference tool gives on every small network, and fails for one that breaks a single part."""
import json
import math
import glob
import heapq
import itertools
import os
import unittest
from fractions import Fraction

from runner import cells, config, declared, garbage, objects, references, several

REFS = os.path.join(config.REPO, "harness")
ENTRIES = {"st_kfactor_edges": "k_factors_valid", "st_mwm_pairs": "three_matchings_valid", "ap_nx_random": "random_answers_valid",
           "nx_kernighan_lin": "bisection_no_worse", "st_hampath": "tournament_path_valid",
           "nxo_prominent_group": "prominent_pair_valid"}
THREES = ("les_miserables", "twomode_weighted", "uniform_weights", "weighted_und")
SQUARE = objects.Graph(4, False, [(0, 1, 1.0), (1, 2, 5.0), (2, 3, 1.0), (3, 0, 5.0)], True)


def graph_of(fixture):
    d = os.path.join(REFS, "fixtures", fixture)
    with open(os.path.join(d, "meta.json")) as f:
        m = json.load(f)
    return objects.Graph.from_csv(os.path.join(d, "edges.csv"), m["n"], m["directed"], m["weighted"])


def has(check, g, flat):
    return declared.has_property(check, g, {}, [float(x) for x in flat])[0]


class Procedures(unittest.TestCase):
    def test_the_tools_own_answers_have_it(self):
        gold = os.path.join(REFS, "golden", "networkx")
        for entry, check in ENTRIES.items():
            seen = 0
            for fx in sorted(os.listdir(gold)):
                path = os.path.join(gold, fx, entry + ".csv")
                if not os.path.exists(path) or not os.path.exists(os.path.join(REFS, "fixtures", fx)):
                    continue
                g = graph_of(fx)
                if g.n > 60:
                    continue
                with open(path) as f:
                    flat = references.flatten([tuple(map(cells.parse_cell, x.split())) for x in f.read().splitlines()[1:]])
                if (entry, fx) == ("nxo_prominent_group", "empty"):         # F291: a value and no nodes
                    self.assertIs(has(check, g, flat), False)
                    continue
                self.assertIsNot(has(check, g, flat), False, (entry, fx))
                seen += 1
            self.assertGreater(seen, 10, entry)

    def test_the_tools_own_cuts_and_cut_trees_have_it(self):
        for entry, check, fewest in (("flow_gomory_hu_tree", "cut_tree_valid", 40), ("conn_st_edge_cut", "st_edge_cut_valid", 60)):
            seen = 0
            for tool in ("networkx", "pyigraph"):
                for path in glob.glob(os.path.join(REFS, "golden", tool, "*", entry + ".csv")):
                    fx = os.path.basename(os.path.dirname(path))
                    self.assertIs(has(check, graph_of(fx), references.flatten(references.parse_golden(path))), True, (tool, fx))
                    seen += 1
            self.assertGreater(seen, fewest)

    def test_the_tools_own_threes_have_it(self):
        for fx in THREES:
            with open(os.path.join(REFS, "golden", "networkx", fx, "nxo_prominent_group_options.csv")) as f:
                flat = references.flatten([tuple(map(cells.parse_cell, x.split())) for x in f.read().splitlines()[1:]])
            self.assertIs(has("prominent_three_valid", graph_of(fx), flat), True, fx)

    def test_factors(self):
        one, two = [2, 0, 1, 2, 3], [4, 0, 1, 1, 2, 2, 3, 3, 0]
        self.assertIs(has("k_factors_valid", SQUARE, one + two), True)
        self.assertIs(has("k_factors_valid", SQUARE, [1, 0, 1] + two), False)            # two nodes are left out
        self.assertIs(has("k_factors_valid", SQUARE, [2, 0, 2, 1, 3] + two), False)      # no edges of the graph
        self.assertIs(has("k_factors_valid", SQUARE, one + [4, 0, 1, 0, 1, 2, 3, 2, 3]), False)
        self.assertIsNone(has("k_factors_valid", SQUARE, one + [cells.NA]))              # there is one: not decided here
        self.assertIs(has("k_factors_valid", SQUARE, one + [math.nan]), False)           # a NaN is not "there is none"
        star = objects.Graph(4, False, [(0, 1, 1.0), (0, 2, 1.0), (0, 3, 1.0)])
        self.assertIs(has("k_factors_valid", star, [cells.NA, 0]), False)

    def test_matchings(self):
        light, heavy = [2, 0, 1, 2, 3], [2, 1, 2, 3, 0]
        self.assertIsNone(has("three_matchings_valid", SQUARE, heavy + heavy + light))   # valid; the weights are st_mwm's
        self.assertIs(has("three_matchings_valid", SQUARE, [1, 1, 2] + heavy + light), False)     # an edge can be added
        self.assertIs(has("three_matchings_valid", SQUARE, [2, 1, 2, 2, 3] + heavy + light), False)     # they meet in 2
        self.assertIs(has("three_matchings_valid", objects.Graph(1, False, []), [0, 0, 0]), True)
        self.assertIs(has("three_matchings_valid", objects.Graph(1, False, []), [3]), False)

    def test_prominent_pairs(self):
        star = objects.Graph(5, False, [(0, v, 1.0) for v in range(1, 5)])      # any pair with the centre: 6 ordered pairs of 6
        for flat in ([1, 0, 1], [1, 4, 0]):
            self.assertIs(has("prominent_pair_valid", star, flat), True, flat)
        for flat in ([0, 1, 2], [1, 1, 2], [0.99, 0, 1], [1, 0], [1, 0, 0], [1, 0, 5], [0], [cells.NA], [1, 0, 1, 2]):
            self.assertIs(has("prominent_pair_valid", star, flat), False, flat)
        two = objects.Graph(6, False, [(0, 1, 1.0), (1, 2, 1.0), (3, 4, 1.0), (4, 5, 1.0)])     # two paths: their middles, 4 of 12
        self.assertIs(has("prominent_pair_valid", two, [0.33, 4, 1]), True)
        self.assertIs(has("prominent_pair_valid", two, [0.17, 0, 1]), False)       # the value is theirs, and another pair has more
        self.assertIs(has("prominent_pair_valid", objects.Graph(3, False, []), [0, 0, 1]), False)

    def test_a_pair_with_a_little_less_is_not_the_most_prominent(self):
        """Three arms on a hub, each a node v with six parts hung on it: two ends s and t joined by D - 1 nodes between them,
        v tied to s and, in three of the six, to t as well. Where it is tied to both, v lies on 1 of the D shortest paths from
        s to t and back. Two arms are tied so to the parts of 7, 10 and 20, the third to those of 8, 11 and 13: every other
        pair of nodes counts alike in all three, so the pair of the first two arms has 2 (1/7 + 1/10 + 1/20) - 2 (1/8 + 1/11 +
        1/13) = 1/20020 more than a pair with the third, among 227 * 226 pairs of others: 9.7e-10 of them, which passed as no
        less."""
        edges, n, arms = [], 1, []
        for both in ((7, 10, 20), (7, 10, 20), (8, 11, 13)):
            v, n = n, n + 1
            arms.append(v)
            edges.append((0, v, 1.0))
            for d in (8, 11, 13, 7, 10, 20):
                s, t, n = n, n + 1, n + 2
                for _ in range(d - 1):
                    edges += [(s, n, 1.0), (n, t, 1.0)]
                    n += 1
                edges += [(v, s, 1.0)] + [(v, t, 1.0)] * (d in both)
        g = objects.Graph(n, False, edges)
        self.assertEqual(n, 229)
        exact = objects.pairs_betweenness(g, [(arms[0], arms[1]), (arms[0], arms[2]), (arms[1], arms[2])])
        self.assertEqual(exact[arms[0], arms[1]] - exact[arms[0], arms[2]], Fraction(1, 20020))
        self.assertEqual(exact[arms[0], arms[2]], exact[arms[1], arms[2]])
        value = float(exact[arms[0], arms[1]] / (227 * 226))
        self.assertEqual(objects.CHECKS["prominent_pair_valid"](g, {}, [value, float(arms[1]), float(arms[0])]), [1.0, 1.0, 1.0])
        for other in ((arms[0], arms[2]), (arms[2], arms[1])):
            self.assertEqual(objects.CHECKS["prominent_pair_valid"](g, {}, [value, *map(float, other)]), [1.0, 1.0, 0.0], other)

    def test_the_rounding_of_a_sum_of_doubles_is_left_to_a_tool(self):
        """What a pair may have less than the most and still be one a tool that adds in doubles can answer: the last places of
        a sum of as many terms as there are pairs of others, as every other check of a least or a most allows."""
        most, pairs = Fraction(1522751, 35), 227 * 226
        self.assertTrue(objects.no_longer(most, most - most * pairs / 2 ** 52, pairs))
        self.assertFalse(objects.no_longer(most, most - 2 * most * pairs / 2 ** 52, pairs))
        self.assertFalse(objects.no_longer(most, most - Fraction(1, 20020), pairs))

    def test_pairs_that_tie_are_each_the_most_prominent(self):
        ring = objects.Graph(7, True, [(i, (i + 1) % 7, 1.0) for i in range(7)])
        by = objects.pairs_betweenness(ring)
        top = [p for p, x in by.items() if x == max(by.values())]
        self.assertGreater(len(top), 1)
        for p in top:
            self.assertEqual(objects.CHECKS["prominent_pair_valid"](ring, {}, [by[p] / 20, *map(float, p)])[2], 1.0, p)
        exact = objects.pairs_betweenness(ring, list(by))
        self.assertTrue(all(abs(float(exact[p]) - by[p]) < 1e-12 for p in by))

    def test_three_with_a_little_less_are_not_the_most_prominent(self):
        """Two arms and two stars of 50 leaves, the four centres tied to each other. Each arm hangs two parts on its centre v:
        two ends s and t with layers of 3, 3, 6 and 6 nodes between them (324 shortest paths), or of 5, 5 and 13 (325). v is
        tied to s by half the length from s to t, and in one part of each arm to t as well, so that it lies on one more
        shortest path there: on 1 of 325 in the first arm, on 1 of 326 in the second. All else counts alike, so the group of
        the first arm and the two stars has 1/325 - 1/326 = 1/105950 more than the group with the second arm (in fractions,
        over all pairs, below), 5.5e-10 of 17196, which passed as no less."""
        edges, count = [], [0]

        def node():
            count[0] += 1
            return count[0] - 1

        def part(v, layers, both):
            s, t = node(), node()
            last = [s]
            for size in layers:
                here = [node() for _ in range(size)]
                edges.extend((a, c, 1.0) for a in last for c in here)
                last = here
            edges.extend((a, t, 1.0) for a in last)
            edges.extend((v, end, (len(layers) + 1) / 2) for end in ((s, t) if both else (s,)))
        centres = []
        for arm in (0, 1):
            centres.append(node())
            part(centres[-1], (3, 3, 6, 6), arm == 0)
            part(centres[-1], (5, 5, 13), arm == 1)
        for _ in (0, 1):
            centres.append(node())
            edges.extend((centres[-1], node(), 1.0) for _ in range(50))
        edges.extend((a, c, 1.0) for a, c in itertools.combinations(centres, 2))
        g = objects.Graph(count[0], False, edges, True)
        self.assertEqual(g.n, 194)
        first, second = (centres[0], centres[2], centres[3]), (centres[1], centres[2], centres[3])
        exact = several.triples_betweenness(g, [first, second])
        self.assertEqual(exact[first] - exact[second], Fraction(2, 105950))              # both ways of each pair
        near = {v: {} for v in range(g.n)}
        for a, c, w in edges:
            near[a][c] = near[c][a] = Fraction(w)

        def paths(s, without=()):
            """{t: (distance, number of shortest paths)} from s, in fractions, by a search that never enters `without`."""
            found, queue = {s: [Fraction(0), 1]}, [(Fraction(0), s)]
            while queue:
                far, v = heapq.heappop(queue)
                if far == found[v][0]:
                    for w, x in near[v].items():
                        if w not in without and (w not in found or far + x < found[w][0]):
                            found[w] = [far + x, found[v][1]]
                            heapq.heappush(queue, (far + x, w))
                        elif w not in without and far + x == found[w][0]:
                            found[w][1] += found[v][1]
            return found
        for three in (first, second):                     # the share that meets the group is what is left of the paths that avoid it
            total = Fraction(0)
            for s in range(g.n):
                every, avoiding = paths(s), paths(s, three) if s not in three else {}
                total += sum(1 - Fraction(avoiding[t][1] if t in avoiding and avoiding[t][0] == d else 0, k)
                             for t, (d, k) in every.items() if t != s)
            self.assertEqual(total, exact[three], three)
        value = float(exact[first] / 2)
        check = objects.CHECKS["prominent_three_valid"]
        self.assertEqual(check(g, {}, [value, *map(float, first)]), [1.0, 1.0, 1.0])
        self.assertEqual(check(g, {}, [value, *map(float, second)]), [1.0, 1.0, 0.0])
        self.assertEqual(check(g, {}, [float(exact[second] / 2), *map(float, second)]), [1.0, 1.0, 0.0])

    def test_prominent_threes(self):
        """The group is asked for, not NetworkX's order of its members, and a better group than the tool's is right."""
        line = objects.Graph(5, False, [(i, i + 1, w) for i, w in enumerate((1.0, 2.5, 1.0, 1.0))], True)   # every pair has 1, 2 or 3 on its path
        for flat in ([10, 1, 2, 3], [10, 3, 1, 2], [10, 1, 3, 0]):
            self.assertIs(has("prominent_three_valid", line, flat), True, flat)
        for flat in ([9.9, 1, 2, 3], [9, 0, 1, 4], [10, 0, 1, 4], [10, 1, 2], [10, 1, 2, 2], [10, 1, 2, 5], [cells.NA], [0.0]):
            self.assertIs(has("prominent_three_valid", line, flat), False, flat)
        self.assertIsNone(has("prominent_three_valid", objects.Graph(4, False, [(0, 1, 1.0), (1, 0, 2.0), (1, 2, 1.0), (2, 3, 1.0)]), [6, 0, 1, 2]))
        self.assertIsNone(has("prominent_three_valid", objects.Graph(4, True, [(0, 1, 0.0), (1, 2, 1.0), (2, 3, 1.0)]), [6, 0, 1, 2]))

    def test_the_value_and_not_the_group_is_wrong_with_fractional_lengths(self):
        """NetworkX 3.7 on real_weights_dir and real_weights_und (F001): the best group, with a value that no group has."""
        for fixture, said, exact, group in (("real_weights_dir", 1178, 1132, (26, 21, 3)), ("real_weights_und", 532.5, 523, (19, 37, 35))):
            g = graph_of(fixture)
            self.assertIs(has("prominent_three_valid", g, [said, *group]), False)
            self.assertIs(has("prominent_three_valid", g, [exact, *sorted(group)]), True)

    def test_triples_betweenness(self):
        """Against the count of each group by itself, in fractions (again.of_group)."""
        import random
        from itertools import combinations

        from runner import again
        rng = random.Random(5)
        for i in range(40):
            n = rng.randrange(3, 8)
            ties = [(u, v, rng.choice((1.0, 2.0, 3.0, 0.1, 0.2, 0.3))) for u in range(n) for v in range(n)
                    if u != v and (i % 2 or u < v) and rng.random() < 0.45] + [(0, 0, 1.0)]
            g = objects.Graph(n, bool(i % 2), ties, True)
            got, paths = several.triples_betweenness(g), again.Paths(g, "weights", distinct=False)
            for three in combinations(range(n), 3):
                self.assertAlmostEqual(got[three], float(again.of_group(paths, set(three), True)), 9)

    def test_cut_trees(self):
        """Any Gomory-Hu tree is right, not only the one that follows from the order 0, 1, 2, ... of the nodes."""
        #  0 -3- 1 -1- 2 -2- 3, and 0 -1- 3: two ties or more to cut everywhere
        g = objects.Graph(4, False, [(0, 1, 3.0), (1, 2, 1.0), (2, 3, 1.5), (0, 3, 1.0), (2, 3, 0.5), (1, 1, 9.0)], True)
        own = [(0, 1, 4), (0, 2, 2), (2, 3, 3)]
        flat = lambda rows: references.flatten([tuple(map(float, x)) for x in rows])  # noqa: E731
        for rows in (own, [(2, 1, 2), (3, 2, 3), (1, 0, 4)], [(1, 3, 2), (2, 3, 3), (0, 1, 4)]):
            self.assertIs(has("cut_tree_valid", g, flat(rows)), True, rows)
        for rows in ([(0, 1, 4), (0, 2, 2), (0, 3, 3)], [(0, 1, 4), (0, 2, 2), (2, 3, 2.9)], own[:2], own + [(1, 3, 2)],
                     [(0, 1, 4), (0, 1, 4), (2, 3, 3)], [(0, 1, 4), (0, 2, 2), (2, 4, 3)], [(0, 1, 0)] * 3):
            self.assertIs(has("cut_tree_valid", g, flat(rows)), False, rows)
        self.assertIsNone(has("cut_tree_valid", objects.Graph(2, False, [(0, 1, -1.0)], True), flat([(0, 1, -1)])))

    def test_a_cut_tree_that_leaves_out_a_light_tie_is_not_one(self):
        """0 and 1, and 1 and 2, tied by 1000000, 0 and 2 by 0.0001: every cut between two nodes has 1000000.0001 or 2000000
        (all six, below), so 1000000 is the capacity of none. At a relative 1e-9 the tree that states it passed."""
        ties = [(0, 1, 1000000.0), (1, 2, 1000000.0), (0, 2, 0.0001)]
        g = objects.Graph(3, False, ties, True)
        flat = lambda rows: references.flatten([tuple(map(float, x)) for x in rows])  # noqa: E731
        for u, v in itertools.combinations(range(3), 2):
            cuts = [sum(Fraction(repr(w)) for a, c, w in ties if (a in side) != (c in side))
                    for k in (1, 2) for side in itertools.combinations(range(3), k) if (u in side) != (v in side)]
            self.assertEqual(min(cuts), Fraction("1000000.0001"))
        self.assertIs(has("cut_tree_valid", g, flat([(0, 1, 1000000.0001), (1, 2, 1000000.0001)])), True)
        self.assertIs(has("cut_tree_valid", g, flat([(0, 2, 1000000.0001), (1, 2, 1000000.0001)])), True)
        self.assertTrue(objects.no_more(1000000.0001, 1000000.0))                        # what the check asked before
        for rows in ([(0, 1, 1000000.0), (1, 2, 1000000.0)], [(0, 1, 1000000.0001), (1, 2, 1000000.0)],
                     [(0, 1, 1000000.0002), (1, 2, 1000000.0001)]):
            self.assertIs(has("cut_tree_valid", g, flat(rows)), False, rows)

    def test_edge_cuts(self):
        """Any smallest cut is right: the one nearest to node 0 as the one nearest to the last node."""
        line = objects.Graph(4, True, [(0, 1, 1.0), (0, 1, 1.0), (1, 2, 1.0), (2, 1, 1.0), (2, 3, 1.0), (1, 1, 1.0)])
        for ties, right in (([(0, 1)], True), ([(1, 2)], True), ([(2, 3)], True), ([(2, 1)], False), ([(1, 0)], False), ([], False),
                            ([(0, 1), (2, 3)], False), ([(0, 3)], False), ([(1, 1)], False), ([(0, 4)], False)):
            self.assertIs(has("st_edge_cut_valid", line, references.flatten([tuple(map(float, x)) for x in ties])), right, ties)
        both = objects.Graph(4, False, [(0, 1, 1.0), (0, 2, 1.0), (1, 3, 1.0), (2, 3, 1.0), (1, 2, 1.0)])
        for ties, right in (([(1, 0), (0, 2)], True), ([(3, 1), (3, 2)], True), ([(0, 1), (1, 3)], False), ([(0, 1), (1, 0)], False)):
            self.assertIs(has("st_edge_cut_valid", both, references.flatten([tuple(map(float, x)) for x in ties])), right, ties)
        apart = objects.Graph(3, False, [(0, 1, 1.0)])
        self.assertIs(has("st_edge_cut_valid", apart, []), True)
        self.assertIs(has("st_edge_cut_valid", apart, references.flatten([(0.0, 1.0)])), False)

    def test_least_cuts(self):
        """Against every division of the nodes, listed; and the tie's ends are not taken for its weight."""
        import random
        rng = random.Random(3)
        for _ in range(40):
            n = rng.randrange(2, 7)
            ties = [(rng.randrange(n), rng.randrange(n), rng.choice((1.0, 2.0, 0.1, 0.7))) for _ in range(rng.randrange(12))]
            cuts, scale = several.least_cuts(objects.Graph(n, False, ties, True))
            for (u, v), got in cuts.items():
                least = min(sum(objects.written(w) for a, c, w in ties if (s >> a & 1) != (s >> c & 1))
                            for s in range(2 ** n) if s >> u & 1 and not s >> v & 1)
                self.assertEqual(got, least * scale)
        spec = {k: s for _a, k, s in references.load_manifest(REFS)}["flow_gomory_hu_tree"]
        self.assertNotEqual(*(references.mode_values([(0.0, *x)], spec.get("compare", "values")) for x in ((5.0, 4.0), (4.0, 5.0))))

    def test_an_estimate_of_the_current_flow_is_held_to_its_error(self):
        """cx_cfb_approx_exact asks for an estimate within 0.05 of the exact value: another draw of pairs is as right as NetworkX's.
        Every sampled answer was called wrong against the definition, at 1e-12."""
        from runner import judge
        entry = "cx_cfb_approx_exact"
        spec = {k: s for _a, k, s in references.load_manifest(REFS)}[entry]
        tol = {**judge.DEFAULT_TOL, **spec["tolerance"], **(spec["oracles"]["definition"].get("tolerance") or {})}
        for fx in ("karate", "kite", "les_miserables"):
            exact, drawn = (references.parse_golden(os.path.join(REFS, "golden", tool, fx, entry + ".csv")) for tool in ("definition", "networkx"))
            self.assertNotEqual(exact, drawn)
            for said, right in ((exact, True), (drawn, True), ([x + 0.049 for x in exact], True), ([x + 0.051 for x in exact], False),
                                ([0.0] * len(exact), False), ([x * 2 for x in exact], False)):
                self.assertEqual(str(judge.compare(said, exact, [], tol)[0]) == "match", right, fx)

    def test_pairs_betweenness(self):
        """Against the count by definition: every shortest path of every pair, one by one."""
        from itertools import combinations
        import random
        rng = random.Random(4)

        def paths(near, s, t):
            level = [[s]]
            while level and not any(p[-1] == t for p in level):
                seen = {v for p in level for v in p}
                level = [[*p, w] for p in level for w in near[p[-1]] if w not in seen]
            return [p for p in level if p[-1] == t]
        for directed in (False, True):
            for _ in range(6):
                n = rng.randrange(4, 8)
                arcs = [(u, v, 1.0) for u in range(n) for v in range(n) if u != v and rng.random() < 0.3]
                near = [{v for a, v, _w in arcs if a == u} | (set() if directed else {a for a, v, _w in arcs if v == u}) for u in range(n)]
                got = objects.pairs_betweenness(objects.Graph(n, directed, arcs))
                for pair in combinations(range(n), 2):
                    want = 0.0
                    for s in set(range(n)) - set(pair):
                        for t in set(range(n)) - set(pair) - {s}:
                            ways = paths(near, s, t)
                            want += sum(bool(set(p) & set(pair)) for p in ways) / len(ways) if ways else 0
                    self.assertAlmostEqual(got[pair], want, 9)

    def test_halves(self):
        self.assertIsNone(has("bisection_no_worse", SQUARE, [0, 0, 1, 1]))               # the halves it starts from
        self.assertIs(has("bisection_no_worse", SQUARE, [1, 0, 0, 1]), True)
        self.assertIs(has("bisection_no_worse", objects.Graph(4, False, [(0, 1, 1.0), (2, 3, 1.0)]), [0, 1, 0, 1]), False)
        for lab in ([0, 0, 0, 0], [0, 0, 0, 1], [0, 1, 2, 3]):
            self.assertIs(has("bisection_no_worse", SQUARE, lab), False)

    def test_path(self):
        cyclic = objects.Graph(3, True, [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0)])
        self.assertIs(has("tournament_path_valid", cyclic, [1, 2, 0]), True)
        self.assertIs(has("tournament_path_valid", cyclic, [0, 2, 1]), False)
        self.assertIs(has("tournament_path_valid", cyclic, [0, 1]), False)
        loose = objects.Graph(3, True, [(0, 1, 1.0)])
        self.assertIsNone(has("tournament_path_valid", loose, [2, 1, 0]))                # no tournament: any order

    def test_random_answers(self):
        good = [2, 0, 2, 0, 2, 4, 2, 0, 2, 4, 2, 1, 3]        # the set 0 and 2, no triangle, diameter 2, cuts of 4 edges
        self.assertIs(has("random_answers_valid", SQUARE, good), True)
        for i, x in ((2, 1), (3, 5), (4, 3), (4, math.nan), (5, 3), (9, 3)):
            self.assertIs(has("random_answers_valid", SQUARE, good[:i] + [x] + good[i + 1:]), False, i)
        self.assertIs(has("random_answers_valid", SQUARE, good[:9] + [2, 1, 0]), False)        # moving a node gains
        self.assertIs(has("random_answers_valid", SQUARE, [1, 0] + good[3:]), False)              # node 2 can be added

    def test_garbage_has_not_got_it(self):
        karate = graph_of("karate")
        for check in garbage.PARTITIONS:
            self.assertIs(has(check, karate, garbage.without(check, karate, {}, [0.0] * karate.n)), False, check)
        self.assertIsNone(garbage.without("st_coloring_valid", objects.Graph(1, False, []), {}, [7.0]))


if __name__ == "__main__":
    unittest.main()
