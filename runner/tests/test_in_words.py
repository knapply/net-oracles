"""The rules of runner/in_words.py. runner/tests/data/in_words.json holds answers that the tools gave on networks of the
nightly fuzz runs of seeds 20261221000 to 20261226000 (the eigenvectors of NetworKit: seed 20270203777), right ones and
wrong ones, each with what its rule says; the wrong ones are findings of fuzz.md (O15, O60). Beside them the committed values, and wrong answers made of the right ones."""
import json
import math
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT)]
import triage  # noqa: E402
from runner import again, guarded, in_words, objects  # noqa: E402
from runner.tests.test_again import NETWORKS, planted  # noqa: E402

GAVE = json.loads((Path(__file__).parent / "data" / "in_words.json").read_text())
EIGEN = [k for k in in_words.OWN if k[0].startswith("eigenvector")]
WALKTRAP = [k for k in in_words.OWN if k[0].startswith("walktrap")]
# a network on which igraph's greedy joins a pair that is not the best (F480): the best mergers' modularity and igraph's
GREEDY = (8, [(0, 7), (0, 4), (2, 7), (3, 7), (2, 3), (6, 7), (0, 2), (4, 5), (1, 7), (2, 6), (1, 6), (1, 3), (4, 7)], 0.16272189349112426, 0.10946745562130161)
GROUPS = ("walktrap_membership", "walktrap_cut2", "fast_greedy_membership")
# committed answers that are those of a run with igraph's fault F010, which the manifest names there
STALE = {("walktrap", x) for x in ("davis_twomode", "karate", "southern_women")} | {
    ("walktrap_steps2", x) for x in ("davis_twomode", "southern_women")}
# and one that only the wider law of that queue gives, which decides nothing
WIDER = ("walktrap_steps2", "twomode_weighted")


def network(case):
    return objects.Graph(case["n"], case["directed"], [(*e, 1.0)[:3] for e in case["edges"]], any(len(e) > 2 for e in case["edges"]))


def cases(*keys, right=True):
    return [(c, network(c)) for c in GAVE if (c["entry"], c["side"]) in keys and (c["verdict"] == "") == right]


def said(case, g, values):
    return in_words.verdict(case["entry"], case["side"], g, values)


NUMBER = re.compile(r"-?\d+\.\d+(?:e[-+]?\d+)?|-?\d+e[-+]?\d+")


def same_words(a, b) -> bool:
    """The same words, and numbers with a fraction within 1e-12 of each other (or both below 1e-9): another processor rounds otherwise."""
    if a is None or b is None or NUMBER.sub("#", a) != NUMBER.sub("#", b):
        return a is b
    return all(math.isclose(float(x), float(y), rel_tol=1e-12, abs_tol=1e-9) for x, y in zip(NUMBER.findall(a), NUMBER.findall(b)))


def matrix(c, g):
    """The matrix whose leading eigenvector the entry asks for, as the manifest writes it."""
    import numpy as np
    a = np.zeros((g.n, g.n))
    sna = c["entry"] == "eigenvector_sna"
    for s, t, w in g.edges:
        w = w if "weighted" in c["entry"] else 1.0
        if s == t:
            a[s, s] += 0 if sna else w if g.directed or c["entry"].endswith("networkx") else 2 * w
            continue
        for i, j in ((s, t),) if g.directed else ((s, t), (t, s)):
            i, j = (i, j) if sna else (j, i)
            a[i, j] = 1.0 if sna else a[i, j] + w
    return a


def many_vectors(c, g) -> bool:
    """The leading eigenvalue is there more than once, as 0 is on a network without cycles: it has several vectors, or parts of
    one path share it and rounding moves it by a root of the last digit."""
    import numpy as np
    z = np.linalg.eigvals(matrix(c, g))
    return sum(abs(z - max(z.real)) < 1e-3) > 1


def divided(v):
    """The groups of a labelling, whatever their names."""
    return {tuple(i for i, y in enumerate(v) if y == x) for x in v}


class InWords(unittest.TestCase):
    def test_every_rule_has_answers_of_its_tool_and_says_the_same_of_them(self):
        self.assertEqual({(c["entry"], c["side"]) for c in GAVE if c["verdict"] == ""},
                         {k for k in in_words.OWN if k[1] != "definition"})
        for c in GAVE:
            got = said(c, network(c), c["values"])
            self.assertTrue(same_words(got, c["verdict"]), (got, c))

    def test_plants_other_words_or_another_number(self):
        one = "leaves 2.890855738039365 times the bound: 4.5 beside its own value -0.03"
        self.assertTrue(same_words(one, one.replace("365", "3605")))
        for other in (one.replace("2.8908", "2.8909"), one.replace("the b", "a b"), one + " 1.5", one.replace("4.5", "4"), "", None):
            self.assertFalse(same_words(one, other), other)

    def test_no_committed_answer_is_wrong(self):
        for entry, side in in_words.OWN:
            for name, g in NETWORKS.items():
                p = ROOT / "harness/golden" / side / name / f"{entry}.csv"
                if not p.exists() or not isinstance(v := triage.read_values(p), list):
                    continue
                stale = entry in GROUPS[:2] and ("walktrap", name) in STALE or (entry, name) in STALE
                due = (None,) if (entry, name) == WIDER else (in_words.STALE,) if stale else ("", None)
                self.assertIn(in_words.verdict(entry, side, g, v), due, (entry, side, name))

    def test_plants_no_answer_with_a_wrong_number_passes(self):
        """None would leave the pair in words, so every one is to be named wrong. A label is a name: only another division is
        another answer, and that may be of a run as well. Of a path of 27 nodes the runs are too many to show that none gives it."""
        seen = set()
        for c, g in cases(*(k for k in in_words.OWN if k[0] not in (*GROUPS, "max_cliques"))):
            if c["values"]:
                if (c["entry"], c["side"]) in EIGEN and many_vectors(c, g) or (c["entry"], c["side"]) in WALKTRAP and g.n > 12:
                    continue
                if c["entry"].startswith("cx_dispersion") and (g.directed or any(a == b for a, b, _w in g.edges)):
                    continue            # several numbers are of some order of the pairs: Dispersion below
                for w in planted([x for r in c["values"] for x in (r if isinstance(r, list) else [r])]):
                    self.assertTrue(said(c, g, w), (c, w))
                    seen.add((c["entry"], c["side"]))
        self.assertEqual(seen, {k for k in in_words.OWN if k[1] != "definition" and k[0] not in (*GROUPS, "max_cliques")})


class Dispersion(unittest.TestCase):
    def test_a_number_that_no_order_of_the_pairs_gives_is_wrong(self):
        """The network of F478: from 3 to 2 NetworkX counts 1 or 0, by the names of the nodes 0 and 1; every other pair of nodes has 0."""
        g = objects.Graph(4, True, [(a, b, 1.0) for a, b in ((1, 0), (2, 0), (2, 1), (3, 0), (3, 1), (3, 2))], False)
        for last, others, right in ((1.0, 0.0, True), (0.0, 0.0, True), (2.0, 0.0, False), (0.5, 0.0, False), (-1.0, 0.0, False), (1.0, 1.0, False)):
            said = in_words.verdict("cx_dispersion_raw", "networkx", g, [others] * 5 + [last])
            self.assertEqual(said == "", right, (last, others, said))
        self.assertEqual(in_words.verdict("cx_dispersion", "networkx", g, [0.0] * 5 + [0.5]), "")       # over two common neighbours
        self.assertIn("5 values", in_words.verdict("cx_dispersion", "networkx", g, [0.0] * 5))


class GroupInDoubles(unittest.TestCase):
    def test_the_count_of_the_doubles_and_not_of_the_lengths(self):
        """The network of F001: NetworkX's doubles give 7, the lengths 6; as whole numbers of millionths both give 6."""
        arcs = [(1, 3, 4.498309), (3, 6, 1.502522), (4, 2, 1.633862), (5, 7, 2.801985), (6, 4, 4.238676), (7, 1, 3.760802)]
        for unit, due, not_due in ((1, 7.0, 6.0), (10 ** 6, 6.0, 7.0)):
            g = objects.Graph(8, True, [(a, b, round(w * unit) if unit > 1 else w) for a, b, w in arcs], True)
            self.assertEqual(in_words.verdict("group_betweenness_weighted", "networkx", g, [due]), "")
            self.assertIn("is due", in_words.verdict("group_betweenness_weighted", "networkx", g, [not_due]))


class TwoNodes(unittest.TestCase):
    def test_networkx_does_not_halve_the_betweenness_of_two_nodes(self):
        """s003_path of fuzz seed 20270205999: a tie of 3 and a self-loop of weight 0 at node 1 (finding F103). NetworKit halves."""
        ties = [(1, 1, 0.0), (0, 1, 3.0)]
        two, three = (objects.Graph(n, False, ties, True) for n in (2, 3))
        for entry in ("betweenness_weighted", "cx_bc_all_distinct_weighted"):
            self.assertEqual(in_words.verdict(entry, "networkx", two, [0.0, 1.0]), "")
            self.assertEqual(in_words.verdict(entry, "networkx", three, [0.0, 0.5, 0.0]), "")
            for g, wrong in ((two, [0.0, 0.5]), (two, [1.0, 0.0]), (three, [0.0, 1.0, 0.0])):
                self.assertIn("is due", in_words.verdict(entry, "networkx", g, wrong))
        self.assertEqual(in_words.verdict("betweenness_weighted", "networkit", two, [0.0, 0.5]), "")


class Vectors(unittest.TestCase):
    def test_plants_a_vector_of_another_eigenvalue_the_zero_vector_and_one_of_another_size(self):
        import numpy as np
        other = 0
        for c, g in cases(*(k for k in EIGEN if k[1] != "networkit")):        # a step of an iteration is no eigenvector
            v = np.array(c["values"], dtype=float)
            if not any(w for *_e, w in g.edges):
                continue                        # the zero vector graph-tool documents where the matrix is 0
            self.assertIn("0 at every node", said(c, g, [0.0] * g.n))
            self.assertIn("a vector of size", said(c, g, list(v * 2)))
            if g.directed or c["entry"].endswith("sna"):
                continue
            roots, vectors = np.linalg.eigh(matrix(c, g))
            for r, x in zip(roots, vectors.T):
                if r < roots[-1] - 0.1:
                    x = x if c["entry"].endswith("networkx") else x / max(x) if max(x) > 0 else x / min(x)
                    self.assertRegex(said(c, g, list(x)), "times the bound: |^belongs to another eigenvalue: ", (c, r))
                    other += 1
        self.assertGreater(other, 20)

    def test_a_step_at_which_the_iteration_had_to_go_on_or_had_stopped(self):
        """Ties of 1 and 2 on a path of three nodes and a loop of 1 at its end, by hand: the iteration stops where two
        lengths agree to 1e-9. Ten steps before that and ten after it no run of NetworKit ends."""
        import numpy as np
        g = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 2.0), (0, 0, 1.0)], True)
        a, x, last, steps, stop = np.array([[1.0, 1, 0], [1, 0, 2], [0, 2, 0]]), np.ones(3), 0.0, [], None
        while stop is None or len(steps) < stop + 11:
            y = a @ x
            size = math.sqrt(y @ y)
            x = y / size
            steps.append(list(x / x.max()))
            if stop is None and abs(size - last) <= 1e-9:
                stop = len(steps) - 1
            last = size
        rule = in_words.OWN["eigenvector_weighted", "networkit"]
        self.assertEqual(rule(g, steps[stop]), "")
        self.assertIn("no step", rule(g, steps[stop - 10]))
        self.assertIn("had to stop", rule(g, steps[stop + 10]))

    def test_a_vector_that_turns_belongs_to_a_period(self):
        """Ties 0 -> 1 -> 2 -> 0: the eigenvector is the same at each node, and a plain power iteration gives back any x after
        three steps. With 0 -> 2 beside them the cycles of lengths 2 and 3 have no common divisor, and it converges."""
        rule = in_words.OWN["eigenvector_sna", "sna"]
        ring, x = [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0)], [2 / 3, 2 / 3, 1 / 3]
        self.assertEqual(rule(objects.Graph(3, True, ring), x), "")
        self.assertIn("times the bound: ", rule(objects.Graph(3, True, [*ring, (0, 2, 1.0)]), x))
        self.assertIn("times the bound: ", in_words.OWN["eigenvector_sna", "definition"](objects.Graph(3, True, ring), x))


    def test_a_block_that_turns_leaves_what_the_steps_leave(self):
        """Nodes 0 and 4 tied both ways, 1 and 3 too, and the arc 3 -> 4 (seed 20261230400, s014_mutual): both pairs have the
        eigenvalue 1 and a period of 2, and only the pair that reaches the other has the eigenvector. sna 2.7.2 leaves 0.00002 of
        its score at the other pair after its 100,000 steps; so it does on two rings of three and on three pairs in a row."""
        rule = in_words.OWN["eigenvector_sna", "sna"]
        g = objects.Graph(5, True, [(a, b, 1.0) for a, b in ((4, 0), (0, 4), (3, 1), (1, 3), (3, 4))])
        v = [1.4141852783846911e-05, 0.70710678104512281, 0.0, 0.7071067810451408, 1.4141852783846911e-05]
        self.assertEqual(rule(g, v), "")
        self.assertEqual(rule(g, [0.0, math.sqrt(0.5), 0.0, math.sqrt(0.5), 0.0]), "")

        def unit(x):
            return [y / math.sqrt(sum(z * z for z in x)) for y in x]
        self.assertIn("times the bound: ", rule(g, unit([v[1], v[0], 0.0, v[4], v[3]])))          # the scores at the other pair
        for wrong in ([10 * v[0], v[1], 0.0, v[3], 10 * v[4]],          # ten times what the steps leave
                      [v[0], v[1], 1e-6, v[3], v[4]],                   # a score at the node without a tie
                      [v[0], v[1], 0.0, v[3], 0.0]):                    # at one node of the other pair only
            self.assertIsNone(rule(g, unit(wrong)), wrong)              # never a pass: the pair is counted open
        self.assertIsNone(in_words.OWN["eigenvector_sna", "definition"](g, v))
        rings = objects.Graph(6, True, [(a, b, 1.0) for a, b in ((0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (3, 0))])
        self.assertEqual(rule(rings, [1.7319988466508882e-05] * 3 + [0.57736181553108346, 0.57734449554261003, 0.57734449554261313]), "")
        row = objects.Graph(6, True, [(a, b, 1.0) for a, b in ((0, 1), (1, 0), (2, 3), (3, 2), (4, 5), (5, 4), (2, 0), (4, 2))])
        self.assertEqual(rule(row, [5.6566279741915839e-10, 5.6566279741915839e-10, 2.8283705533754758e-05, 2.8283705533755127e-05,
                                    0.70712092204940324, 0.70709263890954621]), "")


class Walktrap(unittest.TestCase):
    def test_plants_groups_of_no_run(self):
        """A node moved to another group, or two groups made one."""
        wrong = 0
        for c, g in cases(*((e, s) for e, s in in_words.OWN if e in GROUPS)):
            v = c["values"]
            for i in range(g.n):
                for x in set(v):
                    w = [*v[:i], x, *v[i + 1:]]
                    if divided(w) != divided(v):
                        wrong += bool(said(c, g, w))
        self.assertGreater(wrong, 30)
        c, g = next((c, g) for c, g in cases(("walktrap_cut2", "igraph")) if g.n > 3)
        self.assertTrue(said(c, g, [0] * g.n))
        self.assertTrue(said(c, g, [i % 2 for i in range(g.n)]))

    def test_two_components_are_the_two_groups(self):
        rule, g = in_words.OWN["walktrap_cut2", "igraph"], objects.Graph(5, False, [(0, 1, 1.0), (2, 3, 1.0), (3, 4, 1.0)])
        self.assertEqual(rule(g, [0, 0, 1, 1, 1]), "")
        self.assertIn("components", rule(g, [0, 0, 0, 1, 1]))

    def test_the_search_says_the_same_when_it_is_asked_again(self):
        """The groups met by one search are kept for the next; the modularity of the nodes one by one is not theirs."""
        search = in_words._Search(NETWORKS["karate"], 4, False)
        before = search.apart()
        search.run(value=(0, 0))
        self.assertEqual(search.apart(), before)


class Fitted(unittest.TestCase):
    def test_plants_sets_that_are_no_cliques_along_the_arcs(self):
        for c, g in cases(("max_cliques", "jgrapht")):
            rows = [r if isinstance(r, list) else [r] for r in c["values"]]
            for w in (rows[1:], [*rows, rows[0]], [*rows, [0.5]], [[*rows[0], g.n], *rows[1:]]):
                self.assertTrue(said(c, g, w), (c, w))
            self.assertEqual(said(c, g, rows[::-1]), "")
        both = objects.Graph(2, True, [(0, 1, 1.0), (1, 0, 1.0)])
        self.assertEqual(in_words.verdict("max_cliques", "jgrapht", both, [(0, 1)]), "")
        self.assertIsNone(in_words.verdict("max_cliques", "jgrapht", objects.Graph(2, False, [(0, 1, 1.0)]), [(0, 1)]))

    def test_plants_the_definitions_value_where_the_tools_is_another(self):
        """A tool that gives the definition's value is not what its words say, and the pair would agree anyway."""
        one, two = objects.Graph(2, False, [(0, 1, 1.0)]), objects.Graph(1, True, [])
        for entry, side, g, right, wrong in (
                ("fast_greedy", "igraph", one, [-0.5], [0.0]), ("krackhardt_dimensions", "sna", two, [1.0, math.nan, math.nan], [math.nan] * 3),
                ("mixing_matrix_nodes", "homophily", one, [0, 2, 0, 0], [0, 1, 1, 0]),
                ("ei_index_node_homophily", "homophily", one, [1.0, math.nan], [1.0, 1.0]),
                ("centralization_eigenvector", "igraph", one, [math.nan], [0.0])):
            self.assertEqual(in_words.verdict(entry, side, g, right), "", entry)
            self.assertTrue(in_words.verdict(entry, side, g, wrong), entry)

    def test_a_greedy_merger_that_is_not_the_best(self):
        """F480: python-igraph 1.0.0 passes over the best pair of a merger on this network of 8 nodes, and R igraph gives the
        same value. What it picks by is not known, so the value is neither right nor wrong by its words; a value that no mergers of
        tied groups can end at is wrong, and so is one that is no modularity of the network."""
        rule = in_words.OWN["fast_greedy", "igraph"]
        g = objects.Graph(GREEDY[0], False, [(a, b, 1.0) for a, b in GREEDY[1]])
        self.assertEqual(rule(g, [GREEDY[2]]), "")
        self.assertIsNone(rule(g, [GREEDY[3]]))
        unit = (2 * len(GREEDY[1])) ** 2
        for wrong in (GREEDY[2] + 0.3 / unit, GREEDY[3] + 1e-9, GREEDY[2] * 1.001, 1.5, -0.7):
            self.assertTrue(rule(g, [wrong]), wrong)
        # the runs of any mergers are too many on a larger network: given up before their states fill the memory
        ties = [(a, b, 1000.0 + (7919 * a + 104729 * b) % 997) for a in range(80) for b in range(a) if (a * b + a) % 7 == 1]
        big, made, merged = objects.Graph(80, False, ties, True), [], in_words.Merges.merged
        with mock.patch.object(in_words.Merges, "merged", lambda *x: made.append(1) or merged(*x)):
            self.assertIsNone(in_words.OWN["fast_greedy_weighted", "igraph"](big, [0.0625]))
        self.assertTrue(80 < len(made) < 3 * again.STATES, len(made))
        path = objects.Graph(4, False, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0)])     # {0, 1}, {2, 3}: 1/6
        self.assertEqual(rule(path, [1 / 6]), "")
        self.assertIsNone(rule(path, [-1 / 18]))        # 1 and 2 first, then 0, then all: the last level is the best, so the one before
        for wrong in (0.0, -5 / 18, 1 / 18):            # one group; the nodes one by one, below the best of any run; no level
            self.assertTrue(rule(path, [wrong]), wrong)

    @unittest.skipUnless(sys.platform == "linux" and guarded.FORK, "needs a limit on the memory of a process")
    def test_equally_good_mergers_do_not_fill_the_memory(self):
        """In a complete network of 177 nodes each of the 15,576 first mergers is as good as the others. Every rule of the greedy
        mergers says there what it has to in a process that may take 400 MB more. Planted: a copy of the network for each merger, as it
        was made before, does not fit."""
        n, rules = 177, [again.AGAIN["fast_greedy_membership"], *(in_words.OWN["fast_greedy_membership", "networkx"],) * 2, in_words.OWN["fast_greedy", "igraph"]]
        full = objects.Graph(n, False, [(a, b, 1.0) for a in range(n) for b in range(a)])
        answers = [[float(i % 2) for i in range(n)], [0.0] * n, [float(i % 2) for i in range(n)], [-1 / n]]
        merged = again.Merges.merged

        def eager():
            def copied(*x):
                new = merged(*x)
                new.k                                   # works out the whole level
                return new
            again.Merges.merged = copied

        for rule, x, due in zip(rules, answers, (None, "", None, None)):
            self.assertEqual(guarded.call(rule, full, x, extra=400 << 20), (guarded.OK, due), (rule, x[:2]))
        for rule, x in zip(rules[::3], answers[::3]):
            self.assertEqual(guarded.call(rule, full, x, extra=400 << 20, first=(eager,))[0], guarded.STOPPED, rule)

    def test_a_level_worked_out_late_is_the_level(self):
        """The strengths and the ties after some mergers are those of the network whose nodes are the groups."""
        ties = [(a, b, float((a * b + a) % 5)) for a in range(12) for b in range(a + 1) if (3 * a + b) % 4]
        now = in_words.Merges(objects.Graph(12, False, ties, True), again.whole(objects.Graph(12, False, ties, True), True))
        while pairs := now.best()[1]:
            x, y = pairs[-1]
            now = now.merged(x, y, now.two_m * now.tie[x][y] - now.k[x] * now.k[y])
            told = in_words.Merges(objects.Graph(12, False, [(now.lab[a], now.lab[b], w) for a, b, w in ties], True),
                                   [(now.lab[a], now.lab[b], w) for a, b, w in again.whole(objects.Graph(12, False, ties, True), True)])
            self.assertEqual((now.k, now.tie, now.q), (told.k, told.tie, told.q))
        self.assertEqual(len(set(now.lab)), 1)

    def test_the_paths_of_length_zero_are_counted_as_the_tool_counts_them(self):
        """The recorded networks have ties of length 0 on which the definition's value is another, and each tool's its own."""
        for key in (("betweenness_weighted", "networkx"), ("betweenness_weighted", "networkit"), ("cx_percolation_weighted", "networkx")):
            apart = [c for c, g in cases(key) if any(w == 0 for *_e, w in g.edges) and again.AGAIN[key[0]](g, c["values"])]
            self.assertTrue(apart, key)
        g = objects.Graph(3, False, [(0, 1, 0.0), (0, 2, 2.0), (1, 2, 2.0)], True)
        self.assertEqual(in_words.verdict("betweenness_weighted", "networkit", g, [0.25, 1.0, 0.0]), "")
        self.assertTrue(in_words.verdict("betweenness_weighted", "networkit", g, [1.0, 0.25, 0.0]))

    def test_the_triads_with_two_ties_between_two_nodes(self):
        for directed, right in ((True, [0, 0, 1]), (False, [1, 0, 0])):
            g = objects.Graph(3, directed, [(0, 1, 1.0), (0, 1, 1.0)])
            for tool in ("igraph", "pyigraph"):
                self.assertEqual(in_words.verdict("triad_census", tool, g, [*right, *[0] * 13]), "")
                self.assertTrue(in_words.verdict("triad_census", tool, g, [0, 1, 0, *[0] * 13]))

    def test_networkit_keeps_the_last_of_parallel_weights(self):
        g = [objects.Graph(2, False, [(0, 1, x), (0, 1, y), (0, 0, 9.0)], True) for x, y in ((1.0, 3.0), (3.0, 1.0))]
        self.assertEqual([in_words.one_a_pair(x) for x in g], [[(0, 1, 3.0)], [(0, 1, 1.0)]])

    def test_a_repeated_eigenvalue_may_be_given_once(self):
        """Three nodes without ties: the eigenvalue 0 three times. A distinct one that is left out is an error all the same."""
        rule, strict = (again.laplacian_pairs(False, count=2, drops=d) for d in (True, False))
        g = objects.Graph(4, False, [(0, 1, 1.0), (2, 3, 1.0)])      # 0, 0, 2, 2
        once, nan = [0.0, 2.0, 0.0, 0.0, *[math.nan] * 8], math.nan
        self.assertEqual(rule(g, once), "")
        self.assertTrue(strict(g, once))
        self.assertTrue(rule(g, [2.0, 2.0, 0.0, 0.0, *[nan] * 8]))


if __name__ == "__main__":
    unittest.main()
