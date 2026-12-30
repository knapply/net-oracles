"""The definition oracles against their literature statements, on small inputs where the
statement can be checked by exhaustive search or by hand.

    python3 -m unittest discover -s scripts/tests -p 'test_definition_domains.py'

- Centralization (Freeman 1979): over every undirected graph on 4 and 5 nodes the closeness index
  is 1 at the star and never above it, for each of the three closeness conventions. Over every
  digraph on 4 nodes the directed divisors are not maxima: the values the manifest names.
- Minimal branching: the lightest among the branchings with the most arcs, against an independent
  enumeration of every arc subset; equal to the minimum spanning arborescence where one exists.
- Group closeness (Everett and Borgatti 1999): no value when a non-member is out of reach.
- Closeness on lengths of 0: a distance of 0 is a term of the sum; no value only where the sum is 0. Harmonic
  centrality has the term 1/0 there and no value.
- Eigenvector centrality: no value without a positive eigenvalue (acyclic digraphs, no ties).
- Two-mode eigenvector (Bonacich 1991): no value where the leading singular value is repeated.
- Weighted predecessors: only arcs that end a shortest path, with zero-length edges.
- The directed three-arc swap: found by search, the reversal of a triangle included.
- The weighted normalized Laplacian: no value with a negative weight.
- Maximum flow, edge-disjoint paths and the global minimum cut on parallel edges.
- The k shortest simple paths taken in the order of a bound, against every simple path listed.
"""
import itertools
import math
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))

import graph_matrices_definition_oracle as gm  # noqa: E402
import paths_definition_oracle as paths  # noqa: E402
import resilience_definition_oracle as resilience  # noqa: E402
import rewiring_definition_oracle as rewiring  # noqa: E402
import topography_definition_oracle as topography  # noqa: E402
import traversal_b_definition_oracle as traversal_b  # noqa: E402
import trees_definition_oracle as trees  # noqa: E402
import twomode_definition_oracle as twomode  # noqa: E402
import unit  # noqa: E402


class Graph:
    def __init__(self, n, edges, directed, weights=None, name="t"):
        self.n = n
        self.src = [e[0] for e in edges]
        self.tgt = [e[1] for e in edges]
        self.directed = directed
        self.weighted = weights is not None
        self.weights = weights
        self.name = name
        self.tags = []


def every_graph(n, directed):
    pairs = [(a, b) for a in range(n) for b in range(n) if (a != b if directed else a < b)]
    for mask in range(1 << len(pairs)):
        yield [p for i, p in enumerate(pairs) if mask >> i & 1]


def largest_index(n, directed, convention):
    best, where = -1.0, None
    for edges in every_graph(n, directed):
        v = topography.centralization(Graph(n, edges, directed),
                                      {"measure": "closeness", "mode": "out", "convention": convention})
        if isinstance(v, float) and not math.isnan(v) and v > best + 1e-12:
            best, where = v, edges
    return best, where


class Centralization(unittest.TestCase):
    def test_undirected_maximum_is_the_star(self):
        for convention in ("igraph", "sna", "freeman"):
            for n in (4, 5):
                best, where = largest_index(n, False, convention)
                self.assertAlmostEqual(best, 1.0, places=12, msg=f"{convention}, n = {n}")
                self.assertEqual(where, [(0, v) for v in range(1, n)])

    def test_the_tools_directed_divisors_are_not_maxima(self):
        # the numbers the manifest states for igraph and sna; the definition's divisor is the maximum
        # (test_centralization_maxima.py)
        for convention, value in (("igraph", 28 / 45), ("sna", 4 / 3), ("freeman", 1.0)):
            best, _ = largest_index(4, True, convention)
            self.assertAlmostEqual(best, value, places=12, msg=convention)


def lightest_of_the_largest(n, arcs):
    """(arcs, weight) of the lightest branching among those with the most arcs, by trying
    every subset of arcs: at most one arc into each node, no cycle."""
    best = (0, 0.0)
    for k in range(1, len(arcs) + 1):
        for sub in itertools.combinations(arcs, k):
            heads = [b for _, b, _ in sub]
            if len(set(heads)) != len(heads) or any(a == b for a, b, _ in sub):
                continue
            parent = {b: a for a, b, _ in sub}
            ok = True
            for v in parent:
                seen, x = set(), v
                while x in parent:
                    if x in seen:
                        ok = False
                        break
                    seen.add(x)
                    x = parent[x]
                if not ok:
                    break
            if ok:
                w = sum(x for _, _, x in sub)
                if k > best[0] or (k == best[0] and w < best[1]):
                    best = (k, w)
    return best


class MinimalBranching(unittest.TestCase):
    EXAMPLE = [(2, 1, 3.0), (0, 1, 2.0), (3, 0, 3.0), (1, 3, 3.0), (0, 3, 2.0)]

    def value(self, n, arcs, kind="minimal"):
        fx = Graph(n, arcs, True)
        w = [x for _, _, x in arcs]
        return trees.branching_weight(fx, w, kind), trees.branching_weight_edmonds(fx, w, kind)

    def test_the_manifest_example(self):
        # the only spanning arborescence is 2 -> 1 -> 3 -> 0 (weight 9); a two-arc branching of
        # weight 4 ties with it under the shifted weights 2 max - min + 1 - w
        self.assertEqual(lightest_of_the_largest(4, self.EXAMPLE), (3, 9.0))
        self.assertEqual(self.value(4, self.EXAMPLE), (9.0, 9.0))
        self.assertEqual(self.value(4, self.EXAMPLE, "min_arborescence")[0], 9.0)

    def test_against_enumeration(self):
        rng = random.Random(11)
        for _ in range(300):
            n = rng.randint(2, 5)
            arcs = [(rng.randrange(n), rng.randrange(n), rng.choice([1.0, 2.0, 3.0, 5.0, -1.0, 0.5]))
                    for _ in range(rng.randint(0, 8))]
            _, weight = lightest_of_the_largest(n, arcs)
            a, b = self.value(n, arcs)
            self.assertAlmostEqual(a, weight, places=9, msg=str(arcs))
            self.assertAlmostEqual(b, weight, places=9, msg=str(arcs))

    def test_equals_the_minimum_arborescence_where_one_spans(self):
        rng = random.Random(12)
        met = 0
        for _ in range(300):
            n = rng.randint(2, 5)
            arcs = [(rng.randrange(n), rng.randrange(n), float(rng.randint(1, 4)))
                    for _ in range(rng.randint(2, 9))]
            arb = self.value(n, arcs, "min_arborescence")[0]
            if lightest_of_the_largest(n, arcs)[0] == n - 1:
                met += 1
                self.assertAlmostEqual(self.value(n, arcs)[0], arb, places=9, msg=str(arcs))
        self.assertGreater(met, 20)


class Domains(unittest.TestCase):
    def test_group_closeness_needs_every_non_member_reached(self):
        spec = {"measure": "closeness", "mode": "out", "normalized": True}
        # the edge 2 - 3 and four isolated nodes: the group {0, 1, 2} reaches node 3 only
        self.assertIsNone(resilience.group(Graph(6, [(2, 3)], False), spec))
        # the path 0 - 1 - 2 - 3 - 4, group {0, 1, 2}: distances 1 and 2, so 2 / 3
        self.assertEqual(resilience.group(Graph(5, [(0, 1), (1, 2), (2, 3), (3, 4)], False), spec),
                         [2 / 3])

    def test_closeness_takes_lengths_of_0_and_harmonic_does_not(self):
        import roles_definition_oracle as roles
        ignore = {"fn": "closeness", "mode": "out", "weighted": True, "normalized": True, "unreachable": "ignore"}
        wf = dict(ignore, mode="in", unreachable="wasserman_faust")
        harmonic = {"fn": "harmonic", "mode": "out", "weighted": True, "normalized": False}
        # the path 0 - 1 - 2 with lengths 0 and 2: the sums of distances are 2, 2 and 4
        path = Graph(3, [(0, 1), (1, 2)], False, [0.0, 2.0])
        for spec in (ignore, wf):
            self.assertEqual(topography.compute(path, spec), [1.0, 1.0, 0.5])
        self.assertEqual(roles.evaluate(path, wf), [1.0, 1.0, 0.5])
        self.assertIsNone(topography.compute(path, harmonic))
        # every distance from 0 is 0: no reciprocal
        zero = Graph(2, [(0, 1)], False, [0.0])
        for spec in (ignore, wf, harmonic):
            self.assertIsNone(topography.compute(zero, spec))
        self.assertIsNone(roles.evaluate(zero, wf))

    def test_eigenvector_needs_a_positive_eigenvalue(self):
        spec = {"mode": "in", "scale": "max", "loops": "twice"}
        self.assertIsNone(topography.eigenvector(Graph(3, [(0, 1), (1, 2)], True), spec))
        self.assertIsNone(topography.eigenvector(Graph(3, [], False), spec))
        cycle = topography.eigenvector(Graph(3, [(0, 1), (1, 2), (2, 0)], True), spec)
        for x in cycle:
            self.assertAlmostEqual(x, 1.0, places=12)

    def test_twomode_eigenvector_needs_a_simple_leading_singular_value(self):
        spec = {"measure": "eigenvector"}
        two_edges = Graph(4, [(0, 2), (1, 3)], False)
        self.assertIsNone(twomode.twomode_measure(two_edges, [0, 0, 1, 1], spec))
        self.assertIsNone(twomode.twomode_measure(Graph(4, [], False), [0, 0, 1, 1], spec))
        path = twomode.twomode_measure(Graph(3, [(0, 2), (1, 2)], False), [0, 0, 1], spec)
        for x, y in zip(path, [math.sqrt(0.5), math.sqrt(0.5), 1.0]):
            self.assertAlmostEqual(x, y, places=12)

    def test_normalized_laplacian_declines_a_negative_weight(self):
        self.assertIsNone(gm.laplacian(Graph(2, [(0, 1)], False, [-1.0]), True, True))
        for x, y in zip(gm.laplacian(Graph(2, [(0, 1)], False, [2.0]), True, True),
                        [1.0, -1.0, -1.0, 1.0]):
            self.assertAlmostEqual(x, y, places=12)

    def test_weighted_predecessors_end_a_shortest_path(self):
        # 0 - 1 of length 1 and 1 - 2 of length 0: node 2 is reached through 1 only, so it does
        # not precede 1, though d(2) + 0 = d(1)
        arcs = [(0, 1, 1), (1, 0, 1), (1, 2, 0), (2, 1, 0)]
        d = [0, 1, 1]
        relation = paths.predecessors(3, arcs, d)
        self.assertEqual(relation, [set(), {0, 2}, {1}])
        self.assertEqual(paths.on_path_predecessors(3, relation, 0), [set(), {0}, {1}])
        # a zero-length arc into the source precedes nothing: the path to the source has no arc
        arcs = [(0, 1, 0), (1, 0, 0)]
        relation = paths.predecessors(2, arcs, [0, 0])
        self.assertEqual(paths.on_path_predecessors(2, relation, 0), [set(), {0}])
        # positive lengths: the relation and the paths are the same set
        arcs = [(0, 1, 1), (0, 2, 2), (1, 2, 1), (2, 3, 1)]
        relation = paths.predecessors(4, arcs, [0, 1, 2, 3])
        self.assertEqual(paths.on_path_predecessors(4, relation, 0), relation)

    def test_directed_swap_is_found_by_search(self):
        spec = {"fn": "swap_contract", "procedure": "directed"}
        triangle = Graph(3, [(0, 1), (1, 2), (2, 0)], True)
        self.assertEqual(rewiring.compute(triangle, spec), [(1, 1, 1, 3)])
        none, = rewiring.compute(Graph(4, [(0, 1), (2, 3)], True), spec)
        self.assertNotEqual(none, none)         # no contraction exists: no value
        self.assertEqual(rewiring.compute(Graph(4, [(0, 1), (1, 2), (2, 3)], True), spec),
                         [(1, 1, 1, 3)])

    def test_parallel_edges_carry_flow_side_by_side(self):
        def value(fn, fx, **params):
            return traversal_b.compute({"params": dict({"fn": fn}, **params)}, fx)
        two_arcs = Graph(2, [(0, 1), (0, 1)], True, [2.0, 3.0])
        self.assertEqual(value("gb_maxflow", two_arcs), [5.0])
        self.assertEqual(value("gb_disjoint_paths", two_arcs, nodes=False), [2.0])
        two_edges = Graph(2, [(0, 1), (0, 1)], False, [2.0, 3.0])
        self.assertEqual(value("gb_stoer_wagner", two_edges), [5.0])
        with self.assertRaisesRegex(unit.Declined, "parallel edges"):
            value("gb_mcb_weight", two_edges)
        fractional = Graph(3, [(0, 1), (1, 2), (0, 2)], True, [0.25, 0.5, 1.0])
        self.assertEqual(value("gb_mincost", fractional), [0.75])

    def test_dedensify_counts_the_compressors_that_save_edges(self):
        # K3,4: every node has more than 2 neighbours; the three nodes of one side share the
        # four of the other (12 edges against 7 through a compressor) and the other way round
        k34 = Graph(7, [(a, b) for a in range(3) for b in range(3, 7)], False)
        spec = {"params": {"fn": "gb_dedensify", "threshold": 2}}
        self.assertEqual(traversal_b.compute(spec, k34), [2.0])
        # a path: no node has more than 2 neighbours, nothing to compress
        path = Graph(4, [(0, 1), (1, 2), (2, 3)], False)
        self.assertEqual(traversal_b.compute(spec, path), [0.0])


class ShortestSimplePaths(unittest.TestCase):
    """The simple paths taken in the order of their bound give the lengths that listing every simple path gives."""

    def test_as_every_path_listed(self):
        from fractions import Fraction
        rng = random.Random(5)
        seen = negative = cycles = 0
        for _ in range(600):
            n = rng.randint(2, 7)
            directed = rng.random() < 0.6
            pairs = [(a, b) for a in range(n) for b in range(n) if (a != b if directed else a < b)]
            arcs = []
            for a, b in rng.sample(pairs, rng.randint(0, len(pairs))):
                length = Fraction(rng.randint(-2 if directed else 0, 6), rng.choice((1, 2)))
                arcs.append((a, b, length))
                if not directed:
                    arcs.append((b, a, length))
            ordered = paths.shortest_first(n, arcs, 0, n - 1, 10)
            if ordered is None:                       # a negative cycle reaches the target: no bound
                self.assertIsNone(paths.relax(n, [(v, u, x) for u, v, x in arcs], [n - 1]))
                cycles += 1
                continue
            self.assertEqual(ordered, paths.simple_paths(n, arcs, 0, n - 1)[:10])
            seen += 1
            negative += any(x < 0 for *_, x in arcs)
        self.assertGreater(negative, 80)
        self.assertGreater(cycles, 20)
        self.assertGreater(seen, 300)

    def test_one_negative_arc(self):
        from fractions import Fraction
        # 0 -> 1 -> 3 costs 2, 0 -> 2 -> 1 -> 3 costs 5 - 4 + 1 = 2 as well, 0 -> 2 -> 3 costs 9
        arcs = [(0, 1, Fraction(1)), (1, 3, Fraction(1)), (0, 2, Fraction(5)), (2, 1, Fraction(-4)), (2, 3, Fraction(4))]
        self.assertEqual(paths.shortest_first(4, arcs, 0, 3, 10), [2, 2, 9])

    def test_too_many_beginnings_are_declined(self):
        from fractions import Fraction
        n = 9
        arcs = [(a, b, Fraction(1)) for a in range(n) for b in range(n) if a != b]
        limit, paths.ENUM_MAX_STEPS = paths.ENUM_MAX_STEPS, 5
        try:
            with self.assertRaises(unit.Declined):
                paths.shortest_first(n, arcs, 0, n - 1, 10)
        finally:
            paths.ENUM_MAX_STEPS = limit


class Factors(unittest.TestCase):
    """A k-factor with k odd needs an even number of nodes in every connected part: there the program is not asked."""

    def test_odd_parts(self):
        from unittest import mock
        import structure_nx_definition_oracle as structure
        na = structure.NA
        triangle, edge = [(0, 1), (1, 2), (0, 2)], [(3, 4)]
        complete4 = [(a, b) for a in range(4) for b in range(a)]
        # nodes, edges, the answer, whether a part has an odd number of nodes
        cases = [(3, triangle, [na, 3, na], True), (5, triangle + edge, [na, na, na], True), (4, complete4, [2, 4, 6], False),
                 (4, [(0, 1), (1, 2), (2, 3)], [2, na, na], False), (6, triangle + [(3, 4), (4, 5), (3, 5)], [na, 6, na], True)]
        program = structure.edge_program
        for n, edges, due, odd in cases:
            asked = []

            def counted(nodes, pairs, cost, low, high, total=None):
                asked.append(low)
                return program(nodes, pairs, cost, low, high, total)

            with mock.patch.object(structure, "edge_program", counted):
                self.assertEqual(structure.MEASURES["st_kfactor"](Graph(n, edges, False), {}), due, edges)
            self.assertEqual(asked, [2] if odd else [1, 2, 3], edges)
            # and the program, asked all the same, finds none there either
            for k in (1, 3):
                if due[k - 1] is na:
                    pairs, _ = structure.simple_weighted(Graph(n, edges, False))
                    self.assertIsNone(program(n, pairs, [0.0] * len(pairs), k, k))


if __name__ == "__main__":
    unittest.main()
