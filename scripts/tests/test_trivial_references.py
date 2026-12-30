"""The scan for references that a trivial answer meets everywhere (scripts/trivial_references.py), and why label
propagation is one: one label for each connected part is an end of the method on every small network. And the two
scalings of sampled betweenness, each with the exact value as its mean over all samples."""
import itertools
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import centrality_extra_definition_oracle as extra  # noqa: E402
import common  # noqa: E402
import trivial_references as tr  # noqa: E402
from runner import references as refs  # noqa: E402

GRAPHS = {"path": (4, [(0, 1), (1, 2), (2, 3)], False), "two": (4, [(0, 1), (2, 3)], False),
          "arcs": (3, [(0, 1), (1, 2)], True), "dot": (1, [], False)}


def dag_arcs(fx):
    """The arcs the entries of trees.yaml take for an acyclic network: those from a smaller number to a larger."""
    return {(a, b) for a, b in zip(fx.src, fx.tgt) if a < b}


def free_first(n, above, pick):
    """An order of the nodes in which each step takes, of those with nothing left above them, the one `pick` names."""
    out, left = [], set(range(n))
    while left:
        out.append(pick(v for v in left if not above[v] & left))
        left.remove(out[-1])
    return out


class Scan(unittest.TestCase):
    def scan(self, answers, partition=True):
        rows = [{"entry": "e", "fixture": g} for g in answers]
        return tr.scan(rows, {"e": {"compare": "partition" if partition else None}},
                       lambda r: answers[r["fixture"]], GRAPHS.get).get("e", (None,))[0]

    def test_the_components_are_found(self):
        self.assertEqual(self.scan({"path": [7, 7, 7, 7], "two": [1, 1, 0, 0]}), "components")
        self.assertEqual(self.scan({"path": [0, 0, 0, 0], "arcs": [0, 1, 2]}), "strong")
        self.assertEqual(self.scan({"path": [0, 1, 2, 3], "two": [0, 1, 2, 3]}), "singletons")

    def test_one_other_answer_takes_the_entry_off(self):
        self.assertIsNone(self.scan({"path": [0, 0, 1, 1], "two": [1, 1, 0, 0]}))

    def test_numbers(self):
        nan = float("nan")
        self.assertEqual(self.scan({"path": [0.0] * 4, "two": [0.0] * 4}, False), "zero")
        self.assertEqual(self.scan({"path": [4.0] * 4, "two": [0.0] * 4}, False), "one number")
        self.assertEqual(self.scan({"path": [nan] * 4, "two": [nan] * 4}, False), "no value")
        self.assertEqual(self.scan({"dot": [3.0]}, False), "one node")
        self.assertIsNone(self.scan({"path": [nan] * 4, "two": [0.0, 0.0, 0.0, 1.0]}, False))
        self.assertIsNone(self.scan({"path": [nan, 1.0, 1.0, nan]}, False))

    def test_counting_answers_no_question(self):
        """The nodes in their own order from 0 or 1, the number of nodes, the number of edges."""
        flat = lambda answers: self.scan(answers, False)  # noqa: E731
        self.assertEqual(flat({"path": [0, 1, 2, 3], "arcs": [0, 1, 2]}), "own order")
        self.assertEqual(flat({"path": [1, 2, 3, 4], "arcs": [0, 1, 2]}), "own order")
        self.assertEqual(flat({"path": [0, 1, 2], "two": [1, 2]}), "own order")          # an order of the edges
        self.assertEqual(flat({"path": [4], "arcs": [3]}), "nodes")
        self.assertEqual(flat({"path": [3], "two": [2]}), "edges")
        self.assertEqual(flat({"path": [0], "two": [0]}), "zero")
        for answers in ({"path": [0, 1, 2, 3], "arcs": [2, 1, 0]}, {"path": [4], "two": [2]}, {"path": [3], "two": [0]},
                        {"path": [0, 1, 2, 3, 4]}, {"path": [2, 3, 4, 5]}):
            self.assertIsNone(flat(answers), answers)

    def test_an_order_of_an_acyclic_network_takes_its_arcs(self):
        """dag_lexicographic: every arc it keeps goes up, so with the smallest number first the answer was the numbers
        themselves. With the largest first, each method that is not the definition fails."""
        import trees_definition_oracle as trees
        ways = {"own order": lambda n, above, arcs: list(range(n)), "largest numbers": lambda n, above, arcs: list(range(n))[::-1],
                "smallest first": lambda n, above, arcs: free_first(n, above, min)}
        refused = dict.fromkeys(ways, 0)
        for d in sorted((ROOT / "harness" / "golden" / "definition").glob("*/dag_lexicographic.csv")):
            fx = common.load_fixture(d.parent.name)
            want = [int(float(x)) for x in d.read_text().split()[1:]]
            arcs = dag_arcs(fx)
            above = [{a for a, b in arcs if b == v} for v in range(fx.n)]
            self.assertEqual(free_first(fx.n, above, max), want, d.parent.name)
            self.assertEqual([int(v) for v in trees.largest_first(fx)], want, d.parent.name)
            for name, way in ways.items():
                refused[name] += way(fx.n, above, arcs) != want
        self.assertTrue(all(k >= 30 for k in refused.values()), refused)

    def test_a_network_of_two_nodes_hides_nothing(self):
        inf, nan = float("inf"), float("nan")
        GRAPHS["pair"] = 2, [(0, 1)], False
        # an embedding: no value, no tie, and one pair
        self.assertEqual(self.scan({"path": [nan], "two": [0.0] * 4, "pair": [1.0, 1.0, 1.0, 0.0]}, False), "zero")
        bag = lambda n: [-inf, 2.0, 1.0, n - 1.0, float(n), *map(float, range(n))]  # noqa: E731
        self.assertEqual(self.scan({"path": bag(4), "arcs": bag(3), "pair": bag(2)}, False), "one bag")
        self.assertIsNone(self.scan({"path": bag(4), "arcs": [-inf, 3.0, 1.0, 1.0, 2.0, 0.0, 1.0, 2.0, 1.0, 2.0]}, False))
        # its own input: the network that carries it says nothing
        spec = {"oracles": {"definition": {"undefined_reason": "the cases are fixed and do not use the fixture graph"}}}
        got = tr.scan([{"entry": "e", "fixture": "pair"}], {"e": spec}, lambda r: [3.0, 1.0], GRAPHS.get)
        self.assertEqual(got, {})

    def test_the_list_is_held_to_the_scan(self):
        why = "a reason that is long enough here"
        self.assertEqual(tr.problems({"e": ("zero", 3)}, {"e": ("zero", "unsettled", why)}), [])
        for have, lines in (({"e": ("zero", 3)}, {}), ({}, {"e": ("zero", "unsettled", why)}),
                            ({"e": ("zero", 3)}, {"e": ("components", "unsettled", why)}),
                            ({"e": ("zero", 3)}, {"e": ("zero", "fine", why)}),
                            ({"e": ("zero", 3)}, {"e": ("zero", "right", "so it is")})):
            self.assertEqual(len(tr.problems(have, lines)), 1, (have, lines))

    def test_a_match_on_such_an_entry_checks_nothing(self):
        unchecked = {e for e, (_r, outcome, _w) in tr.listed().items() if outcome != "right"}
        self.assertEqual(set(refs.trivial_references()), unchecked)
        names = {"nx_label_propagation", "components_weak", "betweenness"}
        self.assertEqual(set(refs.classed_constant(str(ROOT / "harness"), names)), {"nx_label_propagation"})


def ends(adj, order):
    """The partitions semi-synchronous label propagation ends in when the nodes move in `order`, over every numbering
    of the labels: a node keeps its label if it is among the most frequent, else takes the largest of these. Nodes of
    one colour are no neighbours, so to move them together is to move them one after another."""
    out = set()
    for start in itertools.permutations(range(len(adj))):
        lab = list(start)
        while True:
            still = True
            for v in order:
                near = [lab[w] for w in adj[v]]
                top = max(map(near.count, near))
                best = [x for x in near if near.count(x) == top]
                if lab[v] not in best:
                    lab[v], still = max(best), False
            if still:
                break
        out.add(tr.canon(lab))
    return out


def connected(n):
    pairs = list(itertools.combinations(range(n), 2))
    for some in range(1 << len(pairs)):
        edges = [p for i, p in enumerate(pairs) if some >> i & 1]
        if tr.parts(n, edges, False)[0] == (0,) * n:
            yield [[b if a == v else a for a, b in edges if v in (a, b)] for v in range(n)]


class LabelPropagation(unittest.TestCase):
    """Every order of the nodes is a proper colouring with the classes in some order (each node a colour of its own),
    and every colouring moves as one of these orders."""

    def test_one_label_is_always_an_end(self):
        several = 0
        for n in (2, 3, 4):
            for adj in connected(n):
                found = set()
                for order in itertools.permutations(range(n)):
                    found |= ends(adj, order)
                self.assertIn((0,) * n, found, adj)
                several += len(found) > 1
        self.assertGreater(several, 0)          # and not always the only one

    def test_by_the_order_the_page_names(self):
        """The first node takes the largest label from a neighbour, the others follow by distance."""
        for adj in connected(5):
            order = [0]
            for v in order:
                order += [w for w in adj[v] if w not in order]
            self.assertIn((0,) * 5, ends(adj, order), adj)

    def test_with_two_colours_it_is_not(self):
        """What a bound on the colours would do: on the path of 6 nodes, two colours never end with one label."""
        path = [[w for w in (v - 1, v + 1) if 0 <= w < 6] for v in range(6)]
        for order in ((0, 2, 4, 1, 3, 5), (1, 3, 5, 0, 2, 4)):
            self.assertNotIn((0,) * 6, ends(path, order))


class SampledBetweenness(unittest.TestCase):
    def means(self, name, k, rules, normalized=True):
        fx = common.load_fixture(name)
        n, p = fx.n, extra.paths(fx, False, False)
        share = [[sum((p.node_share(s, v, t) for t in range(n) if t not in (s, v)), Fraction(0)) if v != s else
                  Fraction(0) for v in range(n)] for s in range(n)]

        def total(sources):
            return [sum(share[s][v] for s in sources) for v in range(n)]
        exact = extra.rescale_nodes(total(range(n)), n, fx.directed, normalized, False, "unordered", None)
        for rule in rules:
            every = [extra.rescale_nodes(total(s), n, fx.directed, normalized, False, rule, s)
                     for s in itertools.combinations(range(n), k)]
            self.assertEqual([sum(x) / len(every) for x in zip(*every)], exact, (name, k, rule))

    def test_both_scalings_are_unbiased(self):
        for name, k in (("kite", 3), ("cut_node_multi", 2), ("repeated_arc_dir", 2), ("cycle7_dir", 4)):
            self.means(name, k, ("pivots", "networkx"))

    def test_the_plain_sum_is_not(self):
        with self.assertRaises(AssertionError):
            self.means("kite", 3, ("unordered",))


if __name__ == "__main__":
    unittest.main()
