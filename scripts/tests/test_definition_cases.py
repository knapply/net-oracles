"""Hand cases for definitions that follow the literature where a tool reads the measure its own
way: each case is the smallest graph on which the two readings part, with the value worked out
by hand in the comment. The test fails on the definition as it was before the change it pins.

    python3 -m pytest -q scripts/tests/test_definition_cases.py
"""
import importlib
import importlib.util
import math
import random
import shutil
import subprocess
import sys
import types
import unittest
import unittest.mock
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))
import common  # noqa: E402
import groups_definition_oracle as groups  # noqa: E402
import topography_definition_oracle as topography  # noqa: E402
import unit  # noqa: E402
from runner import again, leading_eigen  # noqa: E402

NAN = math.nan
NO_CLASS = common.NA

MANIFEST = common.load_manifest()


_NAMES = iter(range(10 ** 6))


def graph(n, edges, directed=False, weights=None):
    name = f"case{next(_NAMES)}"                 # some oracles keep distances by fixture name
    tags = sorted(common.structure_tags(n, list(edges), directed, weights, None)
                  | {"directed" if directed else "undirected"})
    return common.Fixture(name, n, directed, weights is not None, tags,
                          [a for a, _ in edges], [b for _, b in edges], weights)


def cell(script, entry, fx):
    return importlib.import_module(script).cell(entry, MANIFEST[entry], fx)


def value_or_none(script, entry, fx):
    """The value, or None where the definition says why it has none."""
    try:
        return cell(script, entry, fx)
    except unit.Declined:
        return None


def close(test, got, want, tol=1e-12):
    test.assertEqual(len(got), len(want), (got, want))
    for a, b in zip(got, want):
        test.assertTrue((a != a and b != b) or abs(a - b) <= tol, (got, want))


class ATieThatCancels(unittest.TestCase):
    def test_onnela_of_a_triangle_whose_one_side_cancels(self):
        """Parallel ties 0.3, -0.1 and -0.2 add up to no weight, so the triangle has the intensity 0. As doubles they add up to 2.8e-17,
        and the cube root made -3.4e-6 of it."""
        edges = [(0, 1), (0, 1), (0, 1), (1, 2), (2, 0), (2, 3)]
        fx = graph(4, edges, weights=[0.3, -0.1, -0.2, 0.7, 0.7, 0.1])
        whole = graph(4, edges, weights=[3.0, -1.0, -2.0, 7.0, 7.0, 1.0])
        for entry in ("clustering_onnela", "average_clustering_onnela"):
            got = value_or_none("descriptive_definition_oracle", entry, fx)
            self.assertEqual(got, value_or_none("descriptive_definition_oracle", entry, whole), entry)
            self.assertTrue(got is None or not any(got), (entry, got))


class WeightsThatCancelInTenths(unittest.TestCase):
    """The same network with its weights in whole numbers and in tenths. What is a share, or has no unit, is the same of both, also where
    the weights of a pair or of a node add up to 0: 0.1 + 0.2 - 0.3 is 2.8e-17 or 5.6e-17 in doubles, and a share of that is anything."""
    PAIR = (4, [(0, 1), (0, 1), (0, 1), (1, 2), (2, 0), (2, 3)], [3, -1, -2, 7, 7, 1])              # the ties of 0 and 1 cancel
    NODE = (5, [(0, 1), (0, 2), (0, 3), (1, 2), (2, 3), (3, 4)], [1, 2, -3, 5, 11, 4])              # the ties of 0 cancel
    ENTRIES = {"descriptive_definition_oracle": ("clustering_barrat", "clustering_onnela"),
               "backbone_definition_oracle": ("bb_disparity", "bb_disparity_directed"),
               "positions_definition_oracle": ("constraint_weighted", "effective_size_weighted"),
               "roles_definition_oracle": ("hierarchy_weighted",),
               "groups_definition_oracle": ("leading_eigen_weighted",),
               "nx_power_definition_oracle": ("nxp_eigenvector_weighted_capped", "nxp_pagerank_personalized_weighted"),
               "spectral_definition_oracle": ("pagerank_weighted", "pagerank_weighted_networkx_damping_060")}

    def test_the_same_in_whole_numbers_and_in_tenths(self):
        held = 0
        for script, entries in self.ENTRIES.items():
            for entry in entries:
                for n, edges, whole in (self.PAIR, self.NODE):
                    for directed in (False, True):
                        if MANIFEST[entry].get("applies_to") == ("undirected" if directed else "directed"):
                            continue
                        a, b = (value_or_none(script, entry, graph(n, edges, directed, w))
                                for w in ([float(x) for x in whole], [x / 10 for x in whole]))
                        self.assertEqual(a is None, b is None, (entry, edges, directed, a, b))
                        if a is not None:
                            held += 1
                            self.assertEqual(len(a), len(b), entry)
                            for x, y in zip(a, b):
                                self.assertTrue(x != x and y != y or abs(x - y) <= 1e-9 * (1 + abs(x)), (entry, edges, directed, a, b))
        self.assertGreater(held, 25)


class OneNumberThroughout(unittest.TestCase):
    """A profile, or a set of ties, that is one number has no correlation with anything (0/0). Its variance in doubles need not be 0:
    that of three times 0.1 is 1.9e-34, and a correlation made from it is rounding of any size."""

    def test_a_complete_network_of_equal_ties_has_no_core(self):
        """On the triangle with every tie 0.7 the search found a core and periphery that fit with 1.0."""
        for n in (3, 4, 5):
            for w in (0.1, 0.3, 0.5, 0.7):
                edges = [(i, j) for i in range(n) for j in range(i + 1, n)]
                fx = graph(n, edges, weights=[w] * len(edges))
                for got in [groups.discrete_cp(fx, links, True) for links in ("missing", "ones", "zeros")] + [groups.continuous_cp(fx, True)]:
                    self.assertTrue(len(got) == 1 and math.isnan(got[0]), (n, w, got))

    def test_ties_that_differ_keep_their_core(self):
        fx = graph(4, [(0, 1), (0, 2), (0, 3), (1, 2)], weights=[0.7, 0.7, 0.7, 0.1])
        self.assertGreater(groups.discrete_cp(fx, "missing", True)[0], 0.5)

    def test_concor_makes_no_block_from_a_column_that_does_not_vary(self):
        """9 nodes. The first split leaves {2, 6, 8}, whose correlations are 1, -1/13, 1; -1/13, 1, 1; 1, 1, 1: the third column
        is one number, so nothing correlates with it, and the second split has no sign to go by. Its rounding gave 0.82, and with it blocks
        under some orders of the nodes, others under others."""
        arcs = [(0, 1), (0, 7), (1, 0), (5, 1), (5, 4), (5, 7), (6, 2), (6, 8), (8, 2)]
        rng = random.Random(1)
        for k in range(20):
            p = list(range(9))
            rng.shuffle(p) if k else None
            fx = graph(9, [(p[a], p[b]) for a, b in arcs], directed=True)
            one = cell("positions_definition_oracle", "concor", fx)
            self.assertEqual(sorted(sorted(v for v in range(9) if one[p[v]] == b) for b in set(one)), [[0, 1, 4, 5, 7], [2, 6, 8], [3]])
            self.assertIsNone(value_or_none("positions_definition_oracle", "concor_depth2", fx))

    @unittest.skipUnless(shutil.which("Rscript") and subprocess.run(
        ["Rscript", "-e", "stopifnot(requireNamespace('igraph', quietly = TRUE))"], capture_output=True).returncode == 0,
        "R with igraph is not installed")
    def test_ties_that_are_one_sum_in_another_order_have_no_core_in_r_either(self):
        """Four nodes, every pair joined by three edges of 0.1, 0.2 and 0.3: every tie is their sum, 3/5 whatever the doubles are
        read as. Added in the order of the file one pair comes to 0.6000000000000001 and five to 0.6, and the variance of the six
        is above 0: R's side gave 0.7071 (links left out), 0.4082 and 0.9129 for the core of that pair, where the definition
        has no value. With the weights 1, 2 and 3 both had none."""
        code = """
for (x in parse("harness/oracles/r_groups.R"))
  if (is.call(x) && identical(x[[1]], quote(`<-`)) && as.character(x[[2]])[1] %in% c("same_throughout", "stats_core_periphery")) eval(x)
decline <- function(why) stop(why)
pairs <- t(utils::combn(4, 2))
fit <- function(w, links) {
  g <- igraph::add_edges(igraph::make_empty_graph(4, directed = FALSE), as.vector(t(pairs[rep(1:6, each = 3), ])), weight = w)
  stats_core_periphery(list(params = list(fn = "core_periphery", links = links, weighted = TRUE)), g, list(n = 4, directed = FALSE))
}
up <- c(0.1, 0.2, 0.3); down <- c(0.3, 0.2, 0.1)
for (links in c("missing", "ones", "zeros")) cat(fit(c(up, rep(down, 5)), links), fit(c(1, 2, 3, rep(c(3, 2, 1), 5)), links), "")
cat(fit(c(up, rep(down, 4), 0.3, 0.2, 0.2), "missing"), "\n")     # a tie that differs keeps its core
"""
        r = subprocess.run(["Rscript", "-e", code], cwd=ROOT, capture_output=True, text=True, check=True)
        got = r.stdout.split()
        self.assertEqual(got[:6], ["NaN"] * 6, r.stdout)
        self.assertGreater(float(got[6]), 0.5, r.stdout)
        edges = [(i, j) for i in range(4) for j in range(i + 1, 4) for _ in range(3)]
        fx = graph(4, edges, weights=[0.1, 0.2, 0.3] + [0.3, 0.2, 0.1] * 5)
        for links in ("missing", "ones", "zeros"):
            self.assertTrue(math.isnan(groups.discrete_cp(fx, links, True)[0]))


class TiesOfOneWeight(unittest.TestCase):
    """Dichotomizing to a density keeps whole levels of weight: all the ties of one weight or none of them. Which ties are of
    one weight was asked of the sums of their parallel weights in doubles."""

    def test_one_sum_in_another_order_is_one_weight(self):
        """Four nodes, so one tie may be kept (floor(0.3 x 6)). 0 - 1 has three ties of 0.1, 0.2 and 0.3 and 2 - 3 three of 0.3,
        0.2 and 0.1: both 0.6, two ties of the top weight, so none is kept, as with 1, 2 and 3. In doubles the first sum is
        0.6000000000000001, and 0 - 1 alone was kept."""
        pairs = [(0, 1)] * 3 + [(2, 3)] * 3
        for weights in ([0.1, 0.2, 0.3, 0.3, 0.2, 0.1], [1.0, 2.0, 3.0, 3.0, 2.0, 1.0], [0.3, 0.1, 0.2, 0.2, 0.3, 0.1]):
            self.assertEqual(cell("descriptive_more_definition_oracle", "dichotomize_density", graph(4, pairs, weights=weights)), [])
        two = graph(4, [(0, 1), (0, 1), (2, 3)], weights=[0.1, 0.2, 0.3])           # 0.1 + 0.2 is the 0.3 that is written
        self.assertEqual(cell("descriptive_more_definition_oracle", "dichotomize_density", two), [])
        got = cell("descriptive_more_definition_oracle", "dichotomize_density", graph(4, pairs, weights=[0.1, 0.2, 0.3, 0.3, 0.2, 0.2]))
        self.assertEqual([tuple(map(int, row)) for row in got], [(2, 3)])


class TiesThatCancel(unittest.TestCase):
    """The symmetrized network has no tie where the weights of a pair cancel (manifest/descriptive_more.yaml). Whether they
    do was asked of their sum in doubles."""

    def test_weights_that_cancel_leave_no_tie(self):
        """Two nodes with six ties of 0.1, 0.2, 0.3, -0.1, -0.2 and -0.3: they add up to 0, as 1, 2, 3, -1, -2 and -3 do, and
        to 1.1e-16 in doubles, which was a tie: of weight 1 by the weak and the strong rule."""
        for weights in ([0.1, 0.2, 0.3, -0.1, -0.2, -0.3], [1.0, 2.0, 3.0, -1.0, -2.0, -3.0], [0.1, 0.2, -0.3, 0.7, -0.7, 0.0]):
            fx = graph(2, [(0, 1)] * 6, weights=weights)
            for rule in ("weak", "strong", "sum", "max", "min", "mean", "product", "upper", "lower"):
                with self.subTest(weights=weights, rule=rule):
                    self.assertEqual(cell("descriptive_more_definition_oracle", f"symmetrize_{rule}", fx), [])

    def test_weights_that_do_not_cancel_are_added_as_before(self):
        fx = graph(2, [(0, 1)] * 6, weights=[0.1, 0.2, 0.3, -0.1, -0.2, -0.25])
        self.assertEqual([tuple(row) for row in cell("descriptive_more_definition_oracle", "symmetrize_weak", fx)], [(0, 1, 1.0)])
        got = cell("descriptive_more_definition_oracle", "symmetrize_upper", fx)
        self.assertEqual([tuple(row) for row in got], [(0, 1, 0.1 + 0.2 + 0.3 - 0.1 - 0.2 - 0.25)])


class OneNetworkInOtherUnits(unittest.TestCase):
    """The modularity of a partition is that of the same network with every weight times one number, so its largest value
    is too. The proof that the integer program ended at it was held to 1 over the common denominator of the costs: small
    for whole weights and a 2^-55 for 0.1, so the same star was answered or declined by the unit of its weights."""

    def test_a_star_of_equal_ties_has_one_answer(self):
        star = [(0, v) for v in range(1, 11)]                                       # eleven nodes: past the listing of every partition
        for w in (1.0, 0.5, 0.1, 0.3, 0.7, 1 / 3):
            with self.subTest(w=w):
                got = cell("communities_definition_oracle", "optimal_modularity_weighted", graph(11, star, weights=[w] * 10))
                self.assertEqual([float(x) for x in got], [0.0])

    def test_a_network_with_groups_has_one_answer(self):
        """Two triangles joined, and a path of five: the best of all partitions with ties of 1 (the entry without weights)."""
        ties = [(0, 1), (1, 2), (0, 2), (3, 4), (4, 5), (3, 5), (2, 3), (6, 7), (7, 8), (8, 9), (9, 10), (5, 6)]
        plain = cell("communities_definition_oracle", "optimal_modularity", graph(11, ties))
        for w in (0.1, 0.7, 3.0):
            got = cell("communities_definition_oracle", "optimal_modularity_weighted", graph(11, ties, weights=[w] * len(ties)))
            close(self, [float(x) for x in got], [float(x) for x in plain], 1e-15)


class SignsOfTiesThatCancel(unittest.TestCase):
    """The tie of a pair in a signed network has the sign of the sum of its weights (signed_definition_oracle.py), and none
    where they cancel. The sum was taken in doubles."""
    SIX = [(0, 1)] * 6

    def test_weights_that_cancel_are_no_tie(self):
        """Two nodes without a tie have the PN index 1 each; with a positive tie (I - A / 2)^-1 1 = 2. Ties of 0.1, 0.2, 0.3,
        -0.1, -0.2 and -0.3 cancel, as 1, 2, 3, -1, -2 and -3 do; their sum in doubles is 1.1e-16, which was a positive tie."""
        for weights in ([0.1, 0.2, 0.3, -0.1, -0.2, -0.3], [1.0, 2.0, 3.0, -1.0, -2.0, -3.0], [0.1, 0.2, -0.3, 0.7, -0.7, 0.0]):
            got = cell("signed_definition_oracle", "pn_centrality", graph(2, self.SIX, weights=weights))
            self.assertEqual([float(x) for x in got], [1.0, 1.0])
        got = cell("signed_definition_oracle", "pn_centrality", graph(2, self.SIX, weights=[0.1, 0.2, 0.3, -0.1, -0.2, -0.25]))
        self.assertEqual([float(x) for x in got], [2.0, 2.0])

    @unittest.skipUnless(shutil.which("Rscript"), "no R")
    def test_r_hands_the_tool_the_same_signs(self):
        code = """
for (x in parse("harness/oracles/r_signed.R"))
  if (is.call(x) && identical(x[[1]], quote(`<-`)) && as.character(x[[2]])[1] %in% c("sign_matrix", "whole_weights")) eval(x)
say <- function(w) cat(sign_matrix(list(n = 2L, from = rep(0, 6), to = rep(1, 6), weight = w, directed = FALSE), "weights"), "\n")
say(c(0.1, 0.2, 0.3, -0.1, -0.2, -0.3))
say(c(0.1, 0.2, -0.3, 0.7, -0.7, 0))
say(c(0.1, 0.2, 0.3, -0.1, -0.2, -0.25))
say(c(0.1, 0.2, 0.3, -0.1, -0.2, -0.35))
say(c(1 / 3, 1e16, -1e16, 1, 1, -1 / 3))       # no decimals of 15 digits: added in doubles, as before
"""
        r = subprocess.run(["Rscript", "-e", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(r.stdout.split("\n")[:5], ["0 0 0 0 ", "0 0 0 0 ", "0 1 1 0 ", "0 -1 -1 0 ", "0 1 1 0 "], r.stdout)


class OneMatchingInOtherUnits(unittest.TestCase):
    """The heaviest matching of a network is that of the same network with every weight times one number. A total of 0
    was held to a power of two (the denominator of the doubles), so K4 with three ties of w and three of -w was answered
    for w = 1 and declined for w = 0.1."""

    def test_the_same_ties_times_one_number(self):
        k4 = [(0, 1), (2, 3), (0, 2), (1, 3), (0, 3), (1, 2)]
        for w in (1.0, 0.5, 0.1, 0.7):
            with self.subTest(w=w):
                got = cell("structure_nx_definition_oracle", "st_mwm", graph(4, k4, weights=[w, -w] * 3))
                self.assertEqual([float(x) for row in got for x in (row if isinstance(row, (list, tuple)) else [row])],
                                 [w, 1.0, 0.0, 2.0, 0.0, 2.0])


class TieTypesOfOneWeight(unittest.TestCase):
    """Weighted regular equivalence matches ties of one type, the weights of the pair both ways. Whether two weights are
    one was asked of the sums of parallel edges in doubles."""

    def test_one_sum_in_another_order_is_one_type(self):
        """0 - 1 with ties of 0.1, 0.2 and 0.3 and 1 - 2 with 0.3, 0.2 and 0.1: both 0.6, so every node has a tie of that
        type to an equivalent one and all are one class, as with 1, 2 and 3. In doubles the sums are 0.6000000000000001
        and 0.6, and each node was a class of its own."""
        pairs = [(0, 1)] * 3 + [(1, 2)] * 3
        for weights in ([0.1, 0.2, 0.3, 0.3, 0.2, 0.1], [1.0, 2.0, 3.0, 3.0, 2.0, 1.0], [0.3, 0.1, 0.2, 0.2, 0.3, 0.1]):
            got = cell("roles_definition_oracle", "regular_equivalence_weighted", graph(3, pairs, weights=weights))
            self.assertEqual([float(x) for x in got], [0.0, 0.0, 0.0])
        got = cell("roles_definition_oracle", "regular_equivalence_weighted", graph(3, pairs, weights=[0.1, 0.2, 0.3, 0.3, 0.2, 0.2]))
        self.assertEqual([float(x) for x in got], [0.0, 1.0, 2.0])


class NoWeightAtAll(unittest.TestCase):
    """The leading eigenvector method has no value where the weights add up to 0 (0 / 0). Whether they do was asked of
    their sum in doubles, and the division was made in fractions."""

    def test_a_star_whose_weights_cancel_has_no_value_in_any_order(self):
        """Six ties of 0.1, 0.2, 0.3, -0.1, -0.2 and -0.3 from one node: 0 in all, as 1, 2, 3, -1, -2 and -3. In doubles they
        are 1.1e-16 in this order, which passed for weight, and the script stopped at a division by 0; in the order 0.1,
        -0.1, 0.2, -0.2, 0.3, -0.3 they are 0 and the answer was nan."""
        star = [(0, v) for v in range(1, 7)]
        for weights in ([0.1, 0.2, 0.3, -0.1, -0.2, -0.3], [0.1, -0.1, 0.2, -0.2, 0.3, -0.3], [1.0, 2.0, 3.0, -1.0, -2.0, -3.0],
                        [0.7, 1.4, 2.1, -0.7, -1.4, -2.1]):
            with self.subTest(weights=weights):
                got = cell("groups_definition_oracle", "leading_eigen_weighted", graph(7, star, weights=weights))
                self.assertEqual(len(got), 1)
                self.assertTrue(math.isnan(float(got[0])))


class RowsThatAddUpToNothing(unittest.TestCase):
    """The weight matrix of the network autocorrelation models is divided row by row by the sum of the row, and a row whose
    weights add up to 0 is handed over as it is (manifest/inference.yaml). Whether they do was asked of their sum in doubles."""
    ARCS = [(0, v) for v in range(1, 7)] + [(v, v % 6 + 1) for v in range(1, 7)]

    def test_ties_that_cancel_are_no_shares_of_their_rounding(self):
        """Node 0 has ties of 0.1, 0.2, 0.3, -0.1, -0.2 and -0.3: they add up to 0, and to 1.1e-16 in doubles, by which the row was
        divided (9e14 for 0.1), and the model was declined as fitting exactly. The value is that of the row as written: with rho
        on a grid of 400,000 points and a ternary search, rho = 0.1228060, beta = 0.3122862, 2.3228069, sigma = 0.6701663,
        log-likelihood -7.1309670 (NumPy alone; the maximum is flat, so rho holds to some 1e-8)."""
        inference = importlib.import_module("inference_definition_oracle")
        for order in ([1, 2, 3, -1, -2, -3], [1, -1, 2, -2, 3, -3], [3, -2, 1, -3, 2, -1]):
            ends = {1: 1, 2: 2, 3: 3, -1: 4, -2: 5, -3: 6}
            arcs = [(0, ends[x]) for x in order] + self.ARCS[6:]
            fx = graph(7, arcs, directed=True, weights=[x / 10 for x in order] + [1.0] * 6)
            self.assertEqual(inference.weight_matrix(fx, True)[0].tolist(), [0.0, 0.1, 0.2, 0.3, -0.1, -0.2, -0.3])
            got = cell("inference_definition_oracle", "network_lag_model_weighted", fx)
            close(self, [float(x) for row in got for x in row], [0.3122862, 2.3228069, 0.1228060, 0.6701663, -7.1309670], 2e-7)

    def test_a_sum_that_is_0_as_written_is_0(self):
        inference = importlib.import_module("inference_definition_oracle")
        fx = graph(4, [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)], directed=True, weights=[0.1, 0.2, -0.3, 2.0, -2.0, 0.7])
        w = inference.weight_matrix(fx, True)
        self.assertEqual([w[0].tolist(), w[1].tolist(), w[2].tolist()], [[0.0, 0.1, 0.2, -0.3], [0.0, 0.0, 2.0, -2.0], [0.0, 0.0, 0.0, 1.0]])

    @unittest.skipUnless(shutil.which("Rscript"), "R is not installed")
    def test_r_asks_the_decimals_too(self):
        code = """
for (x in parse("harness/oracles/r_inference.R"))
  if (is.call(x) && identical(x[[1]], quote(`<-`)) && as.character(x[[2]])[1] == "rows_of_no_sum") eval(x)
fx <- function(from, to, weight, n, directed = TRUE) list(n = n, from = from, to = to, weight = weight, directed = directed)
say <- function(x) cat(as.integer(rows_of_no_sum(x)), "\n")
say(fx(c(0,0,0,0,0,0, 1,2), c(1,2,3,4,5,6, 2,1), c(0.1,0.2,0.3,-0.1,-0.2,-0.3, 0.1, 0.000161476), 7))
say(fx(c(0,0,0, 1,1, 2), c(1,2,3, 0,2, 3), c(0.1,0.2,-0.3, 2,-2, 0.7), 4))
say(fx(c(0,0,1), c(1,2,2), c(0.7,-0.7,0.7), 3, FALSE))
say(fx(c(0,0,1,1), c(1,2,0,2), c(1e16, -1e16, 1/3, -1/3), 3))      # no decimals of 15 digits, or sums past 2^53: the doubles decide
say(fx(integer(), integer(), numeric(), 3))
"""
        r = subprocess.run(["Rscript", "-e", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(r.stdout.split("\n")[:5], ["1 0 0 0 0 0 0 ", "1 1 0 0 ", "1 0 1 ", "0 0 0 ", "0 0 0 "], r.stdout)


class SpectralBipartivity(unittest.TestCase):
    def test_a_network_whose_powers_grow_for_hundreds_of_steps(self):
        # K_n has the eigenvalue n - 1 once and -1 n - 1 times: exp(A)_ii = (e^(n-1) + (n - 1) / e) / n and cosh(A)_ii =
        # (cosh(n - 1) + (n - 1) cosh 1) / n, 1/2 and nothing else in double precision for n = 430. A series ended at 400
        # terms gave 0.4999999911 on 500 nodes with degrees about 300 (seed 20261225000).
        for n in (3, 430):
            got = cell("bipartite_nx_definition_oracle", "spectral_bipartivity",
                       graph(n, [(a, b) for a in range(n) for b in range(a)]))
            low = (n - 1) * math.exp(-n)                                    # over e^(n-1)
            want = (0.5 * (1 + math.exp(-2 * (n - 1))) + (n - 1) * math.cosh(1) * math.exp(1 - n)) / (1 + low)
            close(self, got, [want] * (n + 1), 1e-13)
        # an even cycle and a path have closed walks of even length alone
        close(self, cell("bipartite_nx_definition_oracle", "spectral_bipartivity",
                         graph(7, [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5)])), [1.0] * 8, 0)


class Disparity(unittest.TestCase):
    def test_the_level_is_the_decimal_not_its_double(self):
        # path 1 - 0 - 2 with weights 4 and 1, level 0.2: at node 0 (degree 2) the edge of share
        # 4/5 has p = (1 - 4/5)^(2 - 1) = 1/5, which is not below 1/5: not kept. (The double
        # nearest 0.2 is above 1/5, and kept it.) The edge of share 1/5 has p = 4/5; an end of
        # degree 1 has p = 1.
        fx = graph(3, [(1, 0), (0, 2)], weights=[4.0, 1.0])
        self.assertEqual(cell("backbone_definition_oracle", "bb_disparity_kept", fx), [0.0, 0.0])

    def test_ties_of_weight_0_alone_are_no_shares(self):
        # triangle 0 1 2 of weight 0, node 2 tied to 3 by `last`; the edge 4 - 5 of weight 0 ends at nodes of one tie
        edges = [(0, 1), (1, 2), (2, 0), (2, 3), (4, 5)]
        for last, want in ((0.0, [NAN, NAN, NAN, 1.0, 1.0]), (2.0, [NAN, 1.0, 1.0, 0.0, 1.0])):
            fx = graph(6, edges, weights=[0.0, 0.0, 0.0, last, 0.0])
            g = again.Graph(6, False, [(a, b, w) for (a, b), w in zip(edges, fx.weights)], True)
            for got in (cell("backbone_definition_oracle", "bb_disparity", fx), again.AGAIN["bb_disparity"](g, want)):
                self.assertEqual(str(got), str(want) if isinstance(got, list) else "")
            kept = cell("backbone_definition_oracle", "bb_disparity_kept", fx)
            self.assertEqual(kept, [float(p < 0.2) for p in want])
        fx = graph(4, [(0, 1), (0, 2), (3, 1), (3, 2)], True, [0.0] * 4)
        self.assertEqual(str(cell("backbone_definition_oracle", "bb_disparity_directed", fx)), str([NAN] * 4))


class StrengthsFarApart(unittest.TestCase):
    """A number is small beside the others of its network, and no less above 0."""

    def ring(self, weights):
        n = len(weights)
        return graph(n, [(v, (v + 1) % n) for v in range(n)], weights=weights)

    def exact_scores(self, fx, steps=2500, digits=60):
        """The sum of the powers of 0.9 D^-1/2 W D^-1/2 times the seeds, term by term."""
        with localcontext() as c:
            c.prec = digits
            tie = [{} for _ in range(fx.n)]
            for a, b, w in zip(fx.src, fx.tgt, fx.weights):
                tie[a][b] = tie[b][a] = Decimal(w)
            root = [sum(r.values()).sqrt() for r in tie]
            step = [[(b, Decimal("0.9") * w / root[a] / root[b]) for b, w in r.items()] for a, r in enumerate(tie)]
            term = [[Decimal(int(v % 4 == 0 and v // 4 % 3 == x)) for x in range(3)] for v in range(fx.n)]
            total = term
            for _ in range(steps):
                term = [[sum(p * term[b][x] for b, p in r) for x in range(3)] for r in step]
                total = [[p + q for p, q in zip(s, t)] for s, t in zip(total, term)]
            return total

    def test_the_class_of_a_node_whose_scores_are_all_small(self):
        # node 2 has two weak ties to nodes that strong ones bind elsewhere: its scores are 1e-5 and less
        weights = [8e5, 8e-6, 3e-6, 8e5, 5e5, 1.0, 2e3, 4e5, 6e5, 8e-6, 8e-6, 7e5, 9e5]
        fx = self.ring(weights)
        want = self.exact_scores(fx)
        got = cell("nx_order_definition_oracle", "nxo_local_global_weighted", fx)
        self.assertEqual(got, [float(r.index(max(r))) for r in want])
        self.assertLess(max(want[2]), Decimal("1e-4"))
        # and with ties that leave every score of some node far below what a double holds beside 1
        fx = self.ring([w ** 9 for w in weights])
        want = self.exact_scores(fx, digits=200)
        self.assertLess(max(want[2]), Decimal("1e-40"))
        self.assertEqual(cell("nx_order_definition_oracle", "nxo_local_global_weighted", fx), [float(r.index(max(r))) for r in want])

    def test_no_seed_reaches_a_node_by_the_ties_alone(self):
        # 1 - 2 are tied to each other, 3 to none; 5 - 6 by a tie of weight 0 to the seed 4
        fx = graph(7, [(1, 2), (4, 5), (5, 6)], weights=[1e-300, 0.0, 1.0])
        self.assertEqual(cell("nx_order_definition_oracle", "nxo_local_global_weighted", fx), [0.0, NO_CLASS, NO_CLASS, NO_CLASS, 1.0, NO_CLASS, NO_CLASS])
        fx = graph(7, [(1, 2), (4, 5), (5, 6)], weights=[1e-300, 1e-300, 1e300])
        self.assertEqual(cell("nx_order_definition_oracle", "nxo_local_global_weighted", fx), [0.0, NO_CLASS, NO_CLASS, NO_CLASS, 1.0, 1.0, 1.0])

    def test_two_seeds_as_near_as_each_other(self):
        fx = graph(5, [(0, 2), (2, 4)], weights=[1e-9, 1e-9])
        self.assertIs(cell("nx_order_definition_oracle", "nxo_local_global_weighted", fx)[2], NO_CLASS)

    def test_a_group_whose_division_gains_little_is_not_called_whole(self):
        # three pairs, each a part of the network: the best division parts them, whatever two of them weigh
        edges, division = [(0, 1), (2, 3), (4, 5)], [0.0, 0.0, 1.0, 1.0, 2.0, 2.0]
        for w in (1e-3, 1e-11, 1e-15, 1e-30):
            fx = graph(6, edges, weights=[1.0, w, w])
            newman = leading_eigen.Divisions(6, edges, fx.weights)
            if w == 1e-3:
                self.assertEqual(groups.leading_eigen(fx, True, "membership"), division)
                self.assertTrue(newman.valid(division)[0])
                continue
            with self.assertRaises(groups.Degenerate):
                groups.leading_eigen(fx, True, "membership")
            with self.assertRaises(leading_eigen.Unresolved):
                newman.valid([0.0] * 6)
        fx = graph(4, [(0, 1), (0, 1)], weights=[1.0, 1e-30])              # a pair and two nodes without ties: one group
        self.assertEqual(groups.leading_eigen(fx, True, "membership"), [0.0] * 4)

    def test_a_small_eigenvalue_is_not_called_none(self):
        # 0 -> 1 of weight 1 and the way back: the eigenvalue is the root of the product
        for w, why in ((1e-60, "too small beside the weights"), (0.0, "no positive eigenvalue")):
            with self.assertRaisesRegex(unit.Declined, why):
                unit.answer(topography, "eigenvector_weighted", MANIFEST["eigenvector_weighted"], graph(2, [(0, 1), (1, 0)], True, [1.0, w]))
        # two eigenvalues, 1e-9 and 5e-10, beside an arc of weight 1 are not one repeated
        fx = graph(6, [(0, 1), (1, 0), (2, 3), (3, 2), (4, 5)], True, [1e-9, 1e-9, 5e-10, 5e-10, 1.0])
        with self.assertRaisesRegex(unit.Declined, "not determined in double precision"):
            unit.answer(topography, "eigenvector_weighted", MANIFEST["eigenvector_weighted"], fx)


    def test_a_repeated_eigenvalue_with_one_vector_is_answered_under_every_numbering(self):
        """Arcs 0 <-> 3, 1 <-> 2 and 0 -> 1, 0 -> 2: the eigenvalue 1 twice, and x = A' x says x0 = x3, x1 = x0 + x2,
        x2 = x0 + x1, so x0 = 0 and the in-scores are (0, 1, 1, 0) alone; the out-scores, x = A x with x1 = x2, x3 = x0 and x0 = x1 + x2 + x3,
        are (1, 0, 0, 1). The solver returns the two eigenvalues as a complex
        pair or as 1 - 1.1e-8 and 1 + 1.1e-8 by the numbering of the nodes, and under 2 of the 24 numberings the definition
        had taken the second for another eigenvalue and declined."""
        import itertools
        arcs = [(0, 1), (0, 2), (0, 3), (1, 2), (2, 1), (3, 0)]
        for perm in itertools.permutations(range(4)):
            fx = graph(4, [(perm[a], perm[b]) for a, b in arcs], True)
            for entry, ones in (("eigenvector", (1, 2)), ("eigenvector_sna", (0, 3))):
                due = [0.0] * 4
                for v in ones:
                    due[perm[v]] = 1.0
                got = unit.answer(topography, entry, MANIFEST[entry], fx)
                self.assertEqual([x / max(got) for x in got], due, (entry, perm))

class SwapsOfLoops(unittest.TestCase):
    def test_two_loops_become_one_edge(self):
        # Loops at 0 and 1 and two single nodes: the one swap there is would make the edge 0 - 1 twice, so the
        # definition has none; NetworkX makes it once, and then refuses, for it finds no other swap for its ten.
        fx = graph(4, [(0, 0), (1, 1)])
        self.assertEqual(cell("rewiring_definition_oracle", "swap_double", fx), [common.NA])
        with self.assertRaises(unit.Declined):
            cell("readings_definition_oracle", "swap_double_as_networkx", fx)
        reading = importlib.import_module("readings_definition_oracle").networkx_double_swap
        self.assertEqual(reading(fx, {}, nswap=1), [(0, 1, 1)])
        # without a loop every swap keeps the degrees and the number of edges
        fx = graph(6, [(0, 1), (2, 3), (4, 5), (1, 2)])
        self.assertEqual(reading(fx, {}), [(1, 1, 4)])

    def test_two_loops_become_one_edge_in_a_connected_graph(self):
        # The path of 4 nodes with a loop at each end: NetworkX makes 0 - 3 of the two loops (F461), and on 7 nodes with five
        # loops it takes such a swap back and stops with an error.
        path = [(0, 1), (1, 2), (2, 3)]
        fx = graph(4, [*path, (0, 0), (3, 3)])
        self.assertEqual(cell("rewiring_definition_oracle", "swap_connected", fx), [(1, 1, 5)])
        self.assertEqual(cell("readings_definition_oracle", "swap_connected_as_networkx", fx), [(0, 1, 4)])
        self.assertEqual(cell("readings_definition_oracle", "swap_connected_as_networkx", graph(4, [*path, (0, 0)])), [(1, 1, 4)])
        self.assertEqual(cell("readings_definition_oracle", "swap_connected_as_networkx", graph(4, path[:2])), [common.NA])
        fx = graph(7, [(1, 0), (2, 0), (3, 2), (4, 2), (5, 2), (6, 1), (0, 0), (1, 1), (2, 2), (4, 4), (6, 6)])
        with self.assertRaises(unit.Declined):
            cell("readings_definition_oracle", "swap_connected_as_networkx", fx)


class PairwiseDistances(unittest.TestCase):
    def test_only_the_pairs_that_can_go_round_a_negative_cycle_have_no_distance(self):
        # A loop of -2 at node 2 and the arcs 0 -> 1 (3), 1 -> 2 (-1), 3 -> 1 (1): each walk that ends at 2 can turn
        # there as often as it likes; 0 and 3 still reach 1 in 3 and 1, and 2 reaches nobody else.
        nan, inf = math.nan, math.inf
        fx = graph(4, [(2, 2), (0, 1), (1, 2), (3, 1)], directed=True, weights=[-2.0, 3.0, -1.0, 1.0])
        rows = cell("descriptive_definition_oracle", "distances_weighted", fx)
        want = [(0.0, 3.0, nan, inf), (inf, 0.0, nan, inf), (inf, inf, nan, inf), (inf, 1.0, nan, 0.0)]
        close(self, [x if x != inf else 1e300 for r in rows for x in r], [x if x != inf else 1e300 for r in want for x in r])

    def test_the_column_holds_the_diagonal_the_tool_returned(self):
        # 0 -> 1 (-2), 1 -> 0 (1): a cycle of -1, which Floyd and Warshall's updates leave on the diagonal
        rows = cell("rustworkx_oracle", "distances_weighted", graph(2, [(0, 1), (1, 0)], directed=True, weights=[-2.0, 1.0]))
        self.assertLess(rows[0][0], 0)


class StrengthAssortativity(unittest.TestCase):
    ARCS = dict(n=8, edges=[(0, 3), (3, 7), (3, 3)], directed=True, weights=[1.0, 0.3, 0.7])

    def test_equal_strengths_are_equal_in_decimals(self):
        # both nodes that send have strength 1 (0.3 + 0.7), but the doubles nearest 0.3 and 0.7 do not add to 1: no
        # variance at the start of the arcs, so 0/0 (0.5 before)
        for script, entry in (("assortativity_definition_oracle", "assort_degree_weighted"),
                              ("spectral_definition_oracle", "assortativity_degree_weighted")):
            close(self, cell(script, entry, graph(**self.ARCS)), [math.nan])

    def test_igraphs_quotient_of_roundings_is_written_and_read(self):
        # an arc and a loop out of one node: 0/0; python-igraph divides two roundings (F361)
        fx = graph(2, [(0, 1), (0, 0)], directed=True, weights=[0.3, 0.5])
        got = cell("pyigraph_oracle", "assort_degree_weighted", fx)
        self.assertEqual(got, [-math.inf])
        self.assertEqual(cell("readings_definition_oracle", "assort_degree_weighted_as_pyigraph", fx), got)


class PathsBetweenTwoNodes(unittest.TestCase):
    def test_igraph_gets_the_network_as_it_is(self):
        """0 - 3 twice, 0 - 1 - 3 with 0 - 1 twice, a loop at 1: three paths that share no edge, two that share no node (the
        parallel ones differ in none), and 2 + 3 straight with 5 over node 1. As arcs, 3 -> 0 leads nowhere from 0."""
        edges, w = [(0, 3), (3, 0), (0, 1), (1, 1), (1, 0), (1, 3)], [2.0, 3.0, 4.0, 9.0, 6.0, 5.0]
        for directed, flow, by_edge, by_node in ((False, 10, 3, 2), (True, 6, 2, 2)):
            fx = graph(4, edges, directed, w)
            for entry, want in (("gb_maxflow", flow), ("gb_edge_disjoint", by_edge), ("gb_node_disjoint", by_node)):
                for script in ("traversal_b_pyigraph_oracle", "traversal_b_definition_oracle"):
                    self.assertEqual(cell(script, entry, fx), [want], (script, entry, directed))


class LoopsAsTheToolCountsThem(unittest.TestCase):
    """The tools get an undirected network with self-loops as it is: each differs from the entry there and gives its reading.
    Before, the scripts handed over arcs both ways, or a node's loops as one, and the tools seemed to agree."""
    LOOPED = dict(n=3, edges=[(0, 0), (0, 1), (1, 2), (2, 2), (2, 2)], weights=[0.5, 1.5, 2.0, 0.25, 0.7])
    CASES = (("pyigraph", "gm_modularity_weighted", "graph_matrices"), ("pyigraph", "assort_degree_weighted", "assortativity"),
             ("pyigraph", "assortativity_degree_weighted", "spectral"), ("rustworkx", "gm_adjacency_weighted", "graph_matrices"),
             ("rustworkx", "gm_adjacency", "graph_matrices"))

    def test_the_tool_gives_its_reading_and_not_the_entry(self):
        for tool, entry, area in self.CASES:
            with self.subTest(entry):
                fx = graph(**self.LOOPED)
                got = cell(f"{tool}_oracle", entry, fx)
                close(self, got, cell("readings_definition_oracle", f"{entry}_as_{tool}", fx))
                right = cell(f"{area}_definition_oracle", entry, fx)
                self.assertGreater(max(abs(x - y) for x, y in zip(got, right)), 0.01)

    def test_loops_that_cancel_begin_anew(self):
        """rustworkx takes a 0 on the diagonal for an entry not yet made: a loop that comes then enters once (F210; s060_gnm
        of seed 20270109111, loops of 2, -1 and -2: 2 - 1 - 1 - 2 = -2, against the total -1)."""
        for weights in ([2.0, -1.0, 1.0, -2.0], [2.0, -1.0, 1.0, -0.5], [0.0, 3.0, 1.0, 1.0], [0.3, -0.15, 1.0, 0.7],
                        [0.3, -0.1, 1.0, -0.05], [1.0, 1.0, 1.0, -2.0]):
            fx = graph(2, [(0, 0), (0, 0), (0, 1), (0, 0)], weights=weights)
            read = cell("readings_definition_oracle", "gm_adjacency_weighted_as_rustworkx", fx)
            for entry in ("gm_adjacency_weighted", "gmx_adjacency_weighted"):
                close(self, cell("rustworkx_oracle", entry, fx), read)
            close(self, cell("rustworkx_oracle", "gm_adjacency", fx), cell("readings_definition_oracle", "gm_adjacency_as_rustworkx", fx))
            if weights[:2] == [2.0, -1.0]:
                self.assertEqual(read, [weights[3], 1.0, 1.0, 0.0])
        self.assertEqual(cell("graph_matrices_definition_oracle", "gm_adjacency_weighted",
                              graph(2, [(0, 0), (0, 0), (0, 1), (0, 0)], weights=[2.0, -1.0, 1.0, -2.0]))[0], -1.0)

    def test_walks_leave_by_both_ends_of_a_loop(self):
        fx = graph(**self.LOOPED)
        got = cell("pyigraph_oracle", "rw_end", fx)
        near = lambda name, area: max(abs(x - y) for x, y in zip(got, cell(f"{area}_definition_oracle", name, fx)))  # noqa: E731
        self.assertLess(near("rw_end_as_pyigraph", "readings"), 0.018)
        self.assertGreater(near("rw_end", "random_walks"), 0.018)


class KComponents(unittest.TestCase):
    def test_splitting_at_cuts_gives_what_every_subset_gives(self):
        import random

        import connectivity_definition_oracle as cd
        rng = random.Random(3)
        for _ in range(60):
            n = rng.randint(2, 8)
            adj = [set() for _ in range(n)]
            for _ in range(rng.randint(1, 4 * n)):
                a, b = rng.sample(range(n), 2)
                adj[a].add(b)
                adj[b].add(a)
            self.assertEqual(sorted(cd.k_components_by_cuts(adj, n)), sorted(cd.k_components(adj, n)), adj)

    def test_a_pocket_joined_by_two_paths(self):
        # 15 nodes (the case louvain_seeds_resolution--any--cba6d2ce), counted over all 2^15 subsets: node 8 hangs on 1
        # and 12, so it is in the 2-component, which python-igraph leaves it out of (F096)
        fx = graph(15, [(0, 1), (1, 5), (1, 6), (1, 7), (1, 8), (1, 9), (2, 3), (2, 4), (2, 5), (3, 4), (3, 11), (4, 6), (4, 11),
                        (6, 7), (7, 12), (8, 12), (8, 13), (9, 10), (11, 12), (12, 14)])
        got = cell("connectivity_definition_oracle", "conn_k_components", fx)
        self.assertEqual(got, [tuple(1000.0 + v for v in range(15)), tuple(2000.0 + v for v in (1, 2, 3, 4, 5, 6, 7, 8, 11, 12))])


class TwoColouring(unittest.TestCase):
    def test_a_graph_with_a_loop_has_none(self):
        # the path 0 - 1 has the colours 1, 0; a loop at node 1 joins it to itself (both scripts left the loop out)
        for script in ("bipartite_nx_definition_oracle", "bipartite_nx_networkx_oracle"):
            for directed in (True, False):
                self.assertEqual(cell(script, "bipartite_color", graph(2, [(0, 1)], directed=directed)), [1.0, 1.0])
                with self.assertRaises(unit.Refused):
                    cell(script, "bipartite_color", graph(2, [(0, 1), (1, 1)], directed=directed))


class SecondOrder(unittest.TestCase):
    def test_a_loop_is_an_edge_of_the_walk(self):
        # star of hub 0 and leaves 1..4 with a loop at leaf 1: degrees 4, 2, 1, 1, 1, so the
        # walk of the entry (1 / d_max per edge) gets 2 more loop steps at leaf 1 (not 3 in
        # place of the loop) and 3 at the other leaves. Return-time standard deviations sqrt(12) at the hub
        # and sqrt(132) at every leaf (every leaf then has the same row: 1/4 to the hub, 3/4
        # stay).
        import centrality_extra_definition_oracle as cx
        fx = graph(5, [(0, 1), (0, 2), (0, 3), (0, 4), (1, 1)])
        close(self, cx.second_order(fx, False), [math.sqrt(12)] + [math.sqrt(132)] * 4, 1e-9)

    def test_a_walk_between_two_nodes_always_returns_in_two_steps(self):
        """One tie of any weight: the return time is 2 without fail, so its deviation is 0, not what the last digit of the
        variance leaves (seed 20270101333, s226_star, weight 1091.36: -1e-40, and so no value)."""
        import centrality_extra_definition_oracle as cx
        for w in (1091.36, 1.0, 0.1, 3.0, 1e-9, 1e12):
            self.assertEqual(cx.second_order(graph(2, [(0, 1)], weights=[w]), True), [0.0, 0.0], w)


class ZeroDistance(unittest.TestCase):
    def test_efficiency_and_harmonic_diameter_have_no_value(self):
        # path 0 - 1 - 2 with lengths 0 and 1: nodes 0 and 1 are at distance 0, whose
        # reciprocal does not exist, so neither mean of reciprocals does
        import distance_measures_definition_oracle as dm
        fx = graph(3, [(0, 1), (1, 2)], weights=[0.0, 1.0])
        for entry in ("dm_global_efficiency_weighted", "dm_harmonic_diameter_weighted"):
            got = dm.compute(MANIFEST[entry], fx)
            self.assertTrue(len(got) == 1 and got[0] != got[0], (entry, got))
            self.assertIsNone(dm.cell(entry, MANIFEST[entry], fx))            # declared: no row

    def test_positive_lengths(self):
        # lengths 2 and 1: distances 2, 1, 3; efficiency (1/2 + 1 + 1/3) / 3 = 11/18 and
        # harmonic diameter 3 / (11/6) = 18/11
        fx = graph(3, [(0, 1), (1, 2)], weights=[2.0, 1.0])
        close(self, cell("distance_measures_definition_oracle", "dm_global_efficiency_weighted", fx),
              [11 / 18])
        close(self, cell("distance_measures_definition_oracle", "dm_harmonic_diameter_weighted", fx),
              [18 / 11])


class Krackhardt(unittest.TestCase):
    """[connectedness, hierarchy, efficiency] of Krackhardt (1994)."""

    def run_case(self, fx):
        return cell("descriptive_more_definition_oracle", "krackhardt_dimensions", fx)

    def test_hierarchy_counts_unordered_pairs(self):
        # arcs 0 <-> 1, 1 -> 2: all three pairs are linked by reachability, one of them both
        # ways, so hierarchy 1 - 1/3 = 2/3 (ordered pairs gave 1/2). Efficiency: 3 arcs where
        # 2 are needed, of at most 6: 1 - 1/4.
        close(self, self.run_case(graph(3, [(0, 1), (1, 0), (1, 2)], True)), [1.0, 2 / 3, 0.75])

    def test_an_out_tree_is_the_ideal(self):
        close(self, self.run_case(graph(4, [(0, 1), (0, 2), (1, 3)], True)), [1.0, 1.0, 1.0])

    def test_efficiency_is_per_component(self):
        # two triangles and an isolate: each triangle holds every tie it can, so nothing is
        # left of 1 - excess / most excess = 1 - 2/2 (the whole-graph count gave 0.7895);
        # 6 of the 21 pairs are connected; no pair is linked one way only
        fx = graph(7, [(0, 1), (1, 2), (0, 2), (3, 4), (4, 5), (3, 5)])
        close(self, self.run_case(fx), [6 / 21, 0.0, 0.0])


class Corona(unittest.TestCase):
    def test_directed_degrees_are_in_plus_out(self):
        # one arc 0 -> 1: both ends have degree 1 in the 1-core, as the core numbers count it
        self.assertEqual(cell("cores_definition_oracle", "core_corona_k1", graph(2, [(0, 1)], True)),
                         [0, 1])
        # directed 7-cycle: every node has degree 2 in the 2-core
        cycle = graph(7, [(i, (i + 1) % 7) for i in range(7)], True)
        self.assertEqual(cell("cores_definition_oracle", "core_corona_k2", cycle), list(range(7)))


class CutMeasures(unittest.TestCase):
    def test_an_arc_between_overlapping_sets_is_cut_once(self):
        # S = {0, 2, 4}, T = {1, 4}; arcs 4 -> 0, 0 -> 1, 1 -> 2, 2 -> 3. The arc 4 -> 0 runs
        # from T to S: one arc of the cut, with 0 -> 1 and 1 -> 2, so the cut is 3 (counting
        # it from S to T as well gave 4)
        fx = graph(5, [(4, 0), (0, 1), (1, 2), (2, 3)], True)
        self.assertEqual(cell("cut_measures_definition_oracle", "cut_measures_overlap", fx)[0], 3.0)

    def test_weighted_mixing_expansion_divides_by_the_weight(self):
        # path 0 - 1 - 2 - 3 with weights 1, 2, 5; S = {0, 2}, T = {1, 3}: every edge is cut,
        # weight 8, and the mixing expansion is the cut over twice the total weight, 1/2
        # (over twice the number of edges it was 8/6)
        fx = graph(4, [(0, 1), (1, 2), (2, 3)], weights=[1.0, 2.0, 5.0])
        self.assertEqual(cell("cut_measures_definition_oracle", "mixing_expansion_weighted", fx), [0.5])
        got = cell("cut_measures_definition_oracle", "cut_measures_weighted", fx)
        self.assertEqual((got[0], len(got)), (8.0, 8))


class ObjectiveOptima(unittest.TestCase):
    """The exact optimum of the objective a heuristic search works on (the bound sides of the
    Leiden, spinglass and Infomap value entries)."""

    def setUp(self):
        import partitions_exact
        self.pe = partitions_exact

    def optimum(self, params, fx):
        return self.pe.objective_optimum(params, fx)

    def test_two_triangles_joined_by_an_edge(self):
        # 7 edges; the two triangles: modularity 2 (3/7 - (7/14)^2) = 5/14, and no partition
        # of the 6 nodes does better
        fx = graph(6, [(0, 1), (1, 2), (0, 2), (3, 4), (4, 5), (3, 5), (2, 3)])
        close(self, self.optimum({"fn": "leiden", "objective": "modularity"}, fx), [5 / 14])
        # CPM at resolution 1/10: the two triangles give (12 - (9 + 9) / 10) / 14 = 51/70,
        # one group (14 - 36/10) / 14 = 52/70: the maximum is the single group
        close(self, self.optimum({"fn": "leiden", "objective": "cpm", "resolution": 0.1}, fx), [52 / 70])
        # spinglass, configuration null model, gamma 1: minus (edges inside - sum of k_i k_j /
        # 2m over the pairs inside); the two triangles: -(6 - 2 (4 + 6 + 6) / 14) = -26/7
        close(self, self.optimum({"fn": "spinglass"}, fx), [-26 / 7])

    def test_every_partition_is_scored(self):
        # the optimum is the best of an independent listing of the set partitions
        fx = graph(5, [(0, 1), (1, 2), (2, 3), (3, 4), (0, 2)])
        best = max(self.pe.modularity(fx, list(p), False, Fraction(1))
                   for p in self.pe.restricted_growth(5))
        close(self, self.optimum({"fn": "leiden", "objective": "modularity"}, fx), [float(best)])
        codes = [self.pe.map_equation(fx, list(p), False) for p in self.pe.restricted_growth(5)]
        close(self, self.optimum({"fn": "infomap"}, fx), [min(codes)])

    def test_no_bound_where_tools_read_the_graph_their_own_way(self):
        loop = graph(3, [(0, 1), (1, 2), (1, 1)])
        double = graph(3, [(0, 1), (0, 1), (1, 2)])
        for fx in (loop, double, graph(3, [])):
            for params in ({"fn": "leiden", "objective": "modularity"}, {"fn": "spinglass"}):
                self.assertIsNone(self.optimum(params, fx))
        # parallel links add up in every tool: Infomap's bound leaves out the undirected self-link alone
        for fx in (loop, graph(3, [])):
            self.assertIsNone(self.optimum({"fn": "infomap"}, fx))
        close(self, self.optimum({"fn": "infomap"}, double),
              self.optimum({"fn": "infomap", "weighted": True}, graph(3, [(0, 1), (1, 2)], weights=[2.0, 1.0])))
        # the least spinglass energy exists on a disconnected graph too, though igraph takes none: two
        # edges, each its own part, give -2 (1 - k_i k_j / 2m) = -2 (1 - 1/4)
        close(self, self.optimum({"fn": "spinglass"}, graph(4, [(0, 1), (2, 3)])), [-1.5])

    def test_the_committed_tool_values_respect_the_bound(self):
        # every tool's committed value on a fixture where the bound is written is on its side
        checked = 0
        for entry, side in (("leiden_modularity", 1), ("leiden_modularity_weighted", 1), ("leiden_cpm", 1),
                            ("spinglass_energy", -1), ("spinglass_energy_simple", -1),
                            ("infomap_codelength", -1)):
            spec = MANIFEST[entry]
            for name in spec["oracles"]["definition"]["only_on"]:
                # a network the entry has just taken on has no committed bound yet: the one the script gives now
                bound = common.read_values("definition", name, entry) or self.optimum(spec["params"], common.load_fixture(name))
                self.assertIsNotNone(bound, (entry, name))
                for tool in spec["oracles"]:
                    value = common.read_values(tool, name, entry) if tool != "definition" else None
                    if value is None or value[0] == -1:
                        continue
                    slack = 1e-9 * max(1.0, abs(bound[0]))
                    self.assertLessEqual(side * (value[0] - bound[0]), slack, (entry, name, tool))
                    checked += 1
        self.assertGreater(checked, 25)


class ShortestCodelength(unittest.TestCase):
    """codelength_exact.py lists every partition and scores it from exact flows; map_equation.py, written apart from
    it, scores one partition in floating point."""

    def test_every_partition_is_listed_and_the_two_formulas_agree(self):
        import codelength_exact
        import partitions_exact as pe
        bell = {2: 2, 5: 52, 6: 203}
        for n, arcs, directed, weights in (
                (2, [(0, 1)], True, [1.0]), (5, [(0, 1), (1, 1), (1, 2), (2, 0), (3, 4), (0, 1)], True, [1.0, 0.5, 2.0, 3.0, 0.1, 1.0]),
                (6, [(0, 1), (1, 2), (0, 2), (3, 4), (4, 5), (3, 5), (2, 3), (2, 3)], False, [1.0, 2.0, 0.3, 1.0, 1.0, 4.0, 0.1, 0.1])):
            fx = graph(n, arcs, directed=directed, weights=weights)
            got, listed = codelength_exact.shortest(n, [(a, b, Fraction(w)) for (a, b), w in zip(arcs, weights)], directed)
            self.assertEqual(listed, bell[n])
            self.assertAlmostEqual(got, min(pe.map_equation(fx, list(p), True) for p in pe.restricted_growth(n)), delta=1e-13)

    def test_a_length_known_by_hand(self):
        """Two pairs: one module for each pair, no step between them, so a bit for the node: 1."""
        import codelength_exact
        self.assertAlmostEqual(codelength_exact.shortest(4, [(0, 1, Fraction(1)), (2, 3, Fraction(1))], False)[0], 1.0, delta=1e-15)

    def test_nothing_where_there_is_no_walk_or_too_many_partitions(self):
        import codelength_exact
        one = Fraction(1)
        for n, links in ((0, []), (3, []), (2, [(0, 1, Fraction(0))]), (2, [(0, 1, -one)]), (11, [(0, 1, one)])):
            self.assertIsNone(codelength_exact.shortest(n, links, False))


class ShortestCodelengthBothWays(unittest.TestCase):
    """infomap_quality: every link walked in both directions, with jumps. igraph's codelength is that of its partition on networks
    without parallel links, and of none with them (F489): there the least over every partition is the reference."""

    def least(self, fx):
        import communities_definition_oracle as cd
        return cd.cell("infomap_quality", MANIFEST["infomap_quality"], fx)[0]

    def test_two_nodes_need_one_bit_however_many_links_join_them(self):
        spec = {**MANIFEST["infomap_quality"], "oracles": {"definition": {}}}
        import communities_definition_oracle as cd
        for links in (1, 2, 3):                         # igraph: 1, 0.5252, 1
            self.assertAlmostEqual(cd.cell("infomap_quality", spec, graph(2, [(0, 1)] * links))[0], 1.0, delta=1e-14)

    def test_igraph_reaches_it_where_no_links_are_parallel(self):
        sides, seen = MANIFEST["infomap_quality"]["oracles"], 0
        for name in sides["definition"]["only_on"]:
            fx = common.load_fixture(name)
            if "multi_edges" not in fx.tags:
                self.assertAlmostEqual(common.read_values("igraph", name, "infomap_quality")[0], self.least(fx), delta=1e-8)
                seen += 1
        self.assertEqual(seen, 6)

    def test_the_bound_takes_a_right_length_and_neither_of_igraphs(self):
        from runner import verify
        spec, fx = MANIFEST["infomap_quality"], common.load_fixture("twomode_split")
        side, least = spec["oracles"]["definition"], self.least(fx)
        said = lambda x: str(verify.ordered_outcome(spec["compare"], [x], [least], spec["tolerance"], side["other_side"])[0])  # noqa: E731
        self.assertAlmostEqual(least, 2.576343555514188, delta=1e-12)
        self.assertEqual([said(x) for x in (least, least + 0.019)], ["match"] * 2)
        # igraph's length with the parallel link; the one of one module; 1e-6 below the least; the walk without jumps
        self.assertEqual([said(x) for x in (2.9496102234629107, 3.17, least - 0.021, 2.1258145836939115)], ["mismatch.value"] * 4)

    def test_igraph_has_no_value_on_any_network_with_parallel_links(self):
        for name in common.fixture_names():
            fx = common.load_fixture(name)
            if not fx.directed and "multi_edges" in fx.tags:
                self.assertIn(name, MANIFEST["infomap_quality"]["oracles"]["igraph"]["undefined_on"])
                self.assertIsNone(common.read_values("igraph", name, "infomap_quality"), name)


class SteinerOptimum(unittest.TestCase):
    """steiner_exact.py: a dynamic programme and an integer programme, in whole numbers."""
    #  0 - 1 - 2 the terminals around node 3: the star (3 x 2) beats two sides (4 + 4)
    STAR = [(0, 1, 4.0), (1, 2, 4.0), (0, 2, 4.0), (0, 3, 2.0), (1, 3, 2.0), (2, 3, 2.0)]

    def test_a_node_between_the_terminals(self):
        import steiner_exact
        for scale in (1.0, 2.0**70, 2.0**-70):          # no absolute room: the tree is the same at every scale
            edges = [(a, b, w * scale) for a, b, w in self.STAR]
            self.assertEqual(steiner_exact.optimum(4, edges, [0, 1, 2]), 6 * Fraction(scale))

    def test_a_method_that_misses_is_caught_by_the_other(self):
        import steiner_exact
        two_sides = {0, 1}
        for name in ("dreyfus_wagner", "integer_programme"):
            for scale in (1.0, 1e-9, 1e12):
                with self.subTest(name, scale=scale), unittest.mock.patch.object(steiner_exact, name, lambda *a: two_sides):
                    with self.assertRaisesRegex(RuntimeError, "two methods, two least weights"):
                        steiner_exact.optimum(4, [(a, b, w * scale) for a, b, w in self.STAR], [0, 1, 2])

    def test_weights_over_twelve_orders_of_magnitude(self):
        """m004_clique of seed 20270207111 (73 nodes): HiGHS gave a tree of 10336 for one of 2.15e-5 while the heaviest edge
        counted as 1. An edge above the weight of a known tree is in no lighter one."""
        import steiner_exact
        rng = random.Random(3)
        edges = [(a, b, 10 ** rng.uniform(-6, 6)) for a in range(24) for b in range(a + 1, 24)]
        seen = []

        def programme(n, some, terms, top, solve=steiner_exact.integer_programme):
            seen.append((len(some), max(w for *_, w in some) <= top))
            return solve(n, some, terms, top)
        with unittest.mock.patch.object(steiner_exact, "integer_programme", programme):
            least = steiner_exact.optimum(24, edges, [0, 3, 6, 9, 12])
        self.assertLess(least, 1)
        self.assertEqual([ok for _m, ok in seen], [True])
        self.assertLess(seen[0][0], len(edges))
        self.assertEqual(steiner_exact.optimum(3, [(0, 1, 0.0), (1, 2, 0.0), (0, 2, 5.0)], [0, 1, 2]), 0)

    def test_a_tree_that_leaves_a_terminal_out_is_caught(self):
        import steiner_exact
        with unittest.mock.patch.object(steiner_exact, "integer_programme", lambda *a: {3, 4}):
            with self.assertRaises(RuntimeError):
                steiner_exact.optimum(4, self.STAR, [0, 1, 2])


class GroupCentreOnTheSphere(unittest.TestCase):
    """The centre of a group of located nodes is the direction of the mean of their unit vectors.
    Where the vectors cancel there is no direction: no centre and no dispersion."""
    def test_antipodal_points_have_no_centre(self):
        sp = importlib.import_module("spatial_definition_oracle")
        spec = {"crs": "lonlat", "dim": 3, "height": "surface"}
        rows = [[10.0, 20.0, 100.0], [-170.0, -20.0, 300.0], [30.0, 0.0, 0.0]]
        got = sp.group_line(spec, [0, 1], 3, rows)
        self.assertEqual((got[0], got[3]), (2.0, 200.0))
        self.assertTrue(all(math.isnan(got[i]) for i in (1, 2, 4, 5)), got)
        got = sp.group_line(spec, [0, 2], 3, rows)
        self.assertTrue(all(math.isfinite(v) for v in got), got)
        rows2 = [r[:2] for r in rows]
        got = sp.group_line({"crs": "lonlat", "dim": 2, "height": "chord"}, [0, 1], 3, rows2)
        self.assertEqual(len(got), 5)
        self.assertTrue(all(math.isnan(v) for v in got[1:]), got)


class VoronoiTies(unittest.TestCase):
    def setUp(self):
        import partitions_exact
        self.pe = partitions_exact

    def test_a_node_between_two_generators_has_no_one_cell(self):
        # path 0 - 1 - 2 - 3 - 4: the two middle edges have length 1 (their ends share no
        # neighbour and the smaller degree is 2), the two end edges length 0 (an end of degree
        # 1). Densities: the ends 1/2, nodes 1 and 3 4/3, node 2 1. At radius 3/2 the
        # generators are 1 and 3 (at distance 2 of each other; node 2, at distance 1 of node
        # 1, is out of the search), and node 2 is at distance 1 from both: a tie.
        fx = graph(5, [(0, 1), (1, 2), (2, 3), (3, 4)])
        params = {"fn": "voronoi", "mode": "out", "radius": 1.5, "output": "membership"}
        self.assertEqual(self.pe.voronoi_ties(fx, params), ["equidistant"])
        self.assertIsNone(self.pe.voronoi_values(fx, params))
        # at radius 1 node 2 is not within the radius of node 1, so it is a generator too:
        # three cells and no tie
        params = dict(params, radius=1.0)
        self.assertEqual(self.pe.voronoi_ties(fx, params), [])
        self.assertEqual(self.pe.voronoi_values(fx, params), [0, 0, 1, 2, 2])

    def test_equal_densities_that_give_one_partition_are_no_tie(self):
        # K4: every node has the same density and removes the others from the search, and
        # whichever is the generator the partition is the one group
        fx = graph(4, [(a, b) for a in range(4) for b in range(a + 1, 4)])
        params = {"fn": "voronoi", "mode": "out", "radius": 1.0, "output": "membership"}
        self.assertEqual(self.pe.voronoi_ties(fx, params), [])
        self.assertEqual(self.pe.voronoi_values(fx, params), [0, 0, 0, 0])

    def test_the_manifest_lists_exactly_the_fixtures_with_a_tie(self):
        # on the fixtures small enough to run here; the hosted verify covers the rest
        for entry in ("voronoi_radius1", "voronoi_all_radius1"):
            spec = MANIFEST[entry]
            listed = set(spec["oracles"]["definition"]["undefined_on"])
            for name in common.fixture_names():
                fx = common.load_fixture(name)
                if fx.n > 40 or not common.applies(spec, fx):
                    continue
                self.assertEqual(bool(self.pe.voronoi_ties(fx, spec["params"])), name in listed,
                                 (entry, name))


class SampledMeans(unittest.TestCase):
    """The derived bounds of bcapprox_mean and clapprox_mean."""

    def setUp(self):
        import approx_centrality_definition_oracle
        self.ac = approx_centrality_definition_oracle

    def test_dependencies_sum_to_the_betweenness(self):
        for name in ("karate", "cycle7_dir", "multi_loops_dir", "kite"):
            fx = common.load_fixture(name)
            delta = self.ac.dependencies(fx)
            half = 1 if fx.directed else 2
            got = [float(sum(delta[s][v] for s in range(fx.n))) / half for v in range(fx.n)]
            close(self, got, self.ac.betweenness(fx), 1e-9)

    def test_bernstein_by_hand(self):
        # variance 1, reach 2, 100 draws, L = 2: sqrt(2 * 2 / 100) + 2 * 2 * 2 / 300
        self.assertAlmostEqual(self.ac.bernstein(1.0, 2.0, 100, 2.0), 0.2 + 8 / 300, places=15)

    def test_a_symmetric_network_has_an_exact_sum(self):
        # on a directed cycle every source has the same total dependency, so the sum of any
        # sample's estimate is the exact sum: the first bound is the rounding slack alone
        first, second = self.ac.betweenness_mean_bounds(common.load_fixture("cycle7_dir"))
        self.assertEqual(first, self.ac.ROUNDING)
        self.assertGreater(second, 0.01)

    def test_a_correct_sampler_passes_and_a_wrong_scale_fails(self):
        import random
        fx = common.load_fixture("karate")
        n, k = fx.n, fx.n // 2
        delta = [[float(x) for x in row] for row in self.ac.dependencies(fx)]
        exact = [sum(delta[s][v] for s in range(n)) for v in range(n)]
        first, second = self.ac.betweenness_mean_bounds(fx)
        rng = random.Random(20261223)

        def statistics(scale):
            mean = [0.0] * n
            for _ in range(self.ac.DRAWS):
                for s in rng.sample(range(n), k):
                    for v in range(n):
                        mean[v] += scale * delta[s][v]
            mean = [x / self.ac.DRAWS for x in mean]
            return (abs(sum(mean) / sum(exact) - 1),
                    sum(abs(a - b) for a, b in zip(mean, exact)) / sum(exact))

        good = statistics(n / k)
        self.assertLess(good[0], first)
        self.assertLess(good[1], second)
        bad = statistics(1.0)                    # the n / k factor left out
        self.assertGreater(bad[0], first)
        self.assertGreater(bad[1], second)

    def test_a_sampler_repeating_one_source_passes_the_means_and_fails_the_spread(self):
        """The planted fault of bcapprox_spread: one source drawn and counted k times. Its estimate
        is unbiased, so the mean of 400 passes bcapprox_mean; the single estimates scatter
        k (n - 1) / (n - k) times as widely, and the spread bound catches it."""
        import random
        for name in ("karate", "florentine", "kite", "path10", "star8", "gnp_und_dense", "gnp_und_sparse",
                     "gnp_dir_sparse"):
            fx = common.load_fixture(name)
            n, k = fx.n, fx.n // 2
            delta = [[float(x) for x in row] for row in self.ac.dependencies(fx)]
            exact = [sum(delta[s][v] for s in range(n)) for v in range(n)]
            norm = sum(x * x for x in exact)
            first, second = self.ac.betweenness_mean_bounds(fx)
            (spread,) = self.ac.betweenness_spread_bound(fx)
            rng = random.Random(20261224)

            def statistics(sources):
                mean, scatter = [0.0] * n, 0.0
                for _ in range(self.ac.DRAWS):
                    est = [0.0] * n
                    for s in sources():
                        for v in range(n):
                            est[v] += n / k * delta[s][v]
                    scatter += sum((a - b) ** 2 for a, b in zip(est, exact)) / norm
                    mean = [m + e for m, e in zip(mean, est)]
                mean = [x / self.ac.DRAWS for x in mean]
                return (abs(sum(mean) / sum(exact) - 1), sum(abs(a - b) for a, b in zip(mean, exact)) / sum(exact),
                        scatter / self.ac.DRAWS)

            good = statistics(lambda: rng.sample(range(n), k))
            self.assertLess(good[0], first, name)
            self.assertLess(good[1], second, name)
            self.assertLess(good[2], spread, name)
            bad = statistics(lambda: [rng.randrange(n)] * k)
            self.assertGreater(bad[2], spread, name)      # the spread sees it on every one
            if name in ("florentine", "path10", "star8", "gnp_und_dense"):
                # ... where the means do not (they are within twice the bound everywhere, and
                # inside or outside it by the luck of the draw on the other networks)
                self.assertLess(bad[0], first, name)
                self.assertLess(bad[1], second, name)

    def test_the_spread_bound_by_hand(self):
        # path 0 - 1 - 2: dependencies on node 1 are 1, 0, 1 from the sources 0, 1, 2; exact 2
        # (unhalved), k = 1. x_s(1) = 3, 0, 3: squared distances to 2 over 2^2 are 1/4, 1, 1/4,
        # mean 1/2 = E[Y] (k = 1: no correction), M = 1.
        fx = graph(3, [(0, 1), (1, 2)])
        (bound,) = self.ac.betweenness_spread_bound(fx)
        log_term = math.log(1 / self.ac.RISK)
        want = 0.5 + math.sqrt(2 * 1 * 0.5 * log_term / 400) + 2 * 1 * log_term / 1200 + self.ac.ROUNDING
        self.assertAlmostEqual(bound, want, places=14)
        # every node sampled: the estimate is exact
        self.assertEqual(self.ac.betweenness_spread_bound(graph(1, [])), [])
        self.assertEqual(self.ac.betweenness_mean_bounds(graph(2, [(0, 1)])), [])

    def test_closeness_bound_holds_the_bias_of_an_unreached_node(self):
        # 20 nodes: a directed path 0 -> 1 -> ... -> 19. Node 1 is reached by node 0 alone, so
        # half the samples of 10 sources give it 0: the bound must leave room for that bias
        fx = graph(20, [(i, i + 1) for i in range(19)], True)
        (bound,) = self.ac.closeness_mean_bound(fx)
        self.assertGreater(bound, 0.5 / 19)
        self.assertEqual(self.ac.closeness_mean_bound(graph(19, [(i, i + 1) for i in range(18)], True)), [])


class CurrentFlowLoops(unittest.TestCase):
    """cx_cfb_subset_nx, what NetworkX returns: the current it lets a loop carry. The networks of the corpus
    with a loop have parallel edges too, which the function refuses, so the clause is held to it here."""

    def test_a_loop_in_a_path_by_hand(self):
        # Path 0-1-2-3, sources 0 and 2, targets 0 and 3: the pairs 0-3, 2-0 and 2-3. An end of a pair has half its
        # current, a node between the ends all of it: 1, 2, 2, 1. Over (n - 1)(n - 2) = 6, less 1 / (n - 2) = 1/2:
        # -1/3, -1/6, -1/6, -1/3. A loop at 1 adds what an edge from 1 to the grounded node 0 would carry: 1 for
        # 0-3 and for 2-0, nothing for 2-3: 2/6.
        path = [(0, 1), (1, 2), (2, 3)]
        for edges, at_1 in ((path, -1 / 6), (path + [(1, 1)], 1 / 6)):
            close(self, cell("centrality_extra_definition_oracle", "cx_cfb_subset_nx", graph(4, edges)),
                  [-1 / 3, at_1, -1 / 6, -1 / 3])

    @unittest.skipUnless(importlib.util.find_spec("networkx"), "networkx is not installed")
    def test_networkx_gives_the_same_with_loops(self):
        rng, moved = random.Random(3), 0
        for _ in range(12):
            n = rng.randint(4, 10)
            tree = {(rng.randrange(v), v) for v in range(1, n)}
            edges = sorted(tree | {tuple(sorted(rng.sample(range(n), 2))) for _ in range(n)})
            looped = edges + [(v, v) for v in rng.sample(range(n), 2)]
            rng.shuffle(looped)
            ours = cell("centrality_extra_definition_oracle", "cx_cfb_subset_nx", graph(n, looped))
            close(self, ours, cell("centrality_extra_networkx_oracle", "cx_cfb_subset_nx", graph(n, looped)), 1e-10)
            plain = cell("centrality_extra_definition_oracle", "cx_cfb_subset_nx", graph(n, edges))
            moved += any(abs(a - b) > 1e-6 for a, b in zip(ours, plain))
        self.assertGreater(moved, 8)          # the loops change the value: a clause left out would fail


class CurrentFlowTies(unittest.TestCase):
    """nx_edge_current_flow_partition: scores within rounding of the largest are compared exactly."""

    def scores(self, n, edges):
        import community_nx_definition_oracle as o
        return o.cf_exact_scores(list(range(n)), edges, edges), o.cf_float_scores(list(range(n)), edges)

    def test_every_pair_joined(self):
        """Any renumbering keeps the graph, so no partition into three sets is the one; said before anything is computed (177 nodes, whose
        scores need more memory than an entry before it leaves). As many nodes as sets have one partition, and one tie less is searched."""
        import community_nx_definition_oracle as o
        import unit
        from unittest import mock

        def answer(n, left_out=()):
            pairs = [(a, b) for a in range(n) for b in range(a + 1, n) if (a, b) not in left_out]
            return o._cf(types.SimpleNamespace(n=n, src=[a for a, _ in pairs], tgt=[b for _, b in pairs]), {"k": 3})
        with mock.patch.object(o, "cf_outcomes", side_effect=MemoryError) as search:
            for n in 4, 5, 177:
                with self.assertRaisesRegex(unit.Declined, "several partitions"):
                    answer(n)
            search.assert_not_called()
            for n, left_out in (3, ()), (5, [(0, 1)]):
                with self.assertRaises(MemoryError):
                    answer(n, left_out)
        self.assertEqual(answer(3), [0, 1, 2])
        for n in 4, 5, 6:                       # the search itself finds two partitions there
            self.assertGreater(len(o.cf_outcomes(n, [(a, b) for a in range(n) for b in range(a + 1, n)], 3)), 1)

    def test_the_exact_scores_are_rationals(self):
        # A score is half the sum over the pairs of nodes of the current through the edge.
        # Triangle 0-1-2 with the pendant 3 at node 2. The bridge carries one unit for each of the 3
        # pairs with node 3: 3/2. In the triangle a unit between two corners sends 2/3 along their own
        # edge and 1/3 the long way. Edge 0-1: the pair {0,1} 2/3, {0,2} and {1,2} 1/3 each, {0,3}
        # and {1,3} as {0,2} and {1,2}, 1/3 each: half of 2. Edge 0-2: {0,2} and {0,3} 2/3 each, {0,1},
        # {1,2} and {1,3} 1/3 each: half of 7/3. Edge 1-2 the same by symmetry.
        exact, _ = self.scores(4, [(0, 1), (0, 2), (1, 2), (2, 3)])
        self.assertEqual(exact, {(0, 1): 1, (0, 2): Fraction(7, 6), (1, 2): Fraction(7, 6),
                                 (2, 3): Fraction(3, 2)})
        self.assertTrue(all(isinstance(x, Fraction) for x in exact.values()))

    def test_a_dense_graph_stays_exact(self):
        # In a complete graph every edge has the same score; a step that left the integers would
        # split the tie by rounding, or overflow a double on larger graphs (the determinant is
        # n^(n - 2)).
        n = 60
        exact, floating = self.scores(n, [(i, j) for i in range(n) for j in range(i + 1, n)])
        self.assertEqual(len(set(exact.values())), 1)
        # one pair across the edge: 2/n; the 2 (n - 2) pairs with one end on it: 1/n each; halved
        self.assertEqual(set(exact.values()), {Fraction(n - 1, n)})
        self.assertTrue(all(abs(floating[e] / float(x) - 1) < 1e-10 for e, x in exact.items()))


def spider(leg):
    """Three legs from node 0 and at the first node of each a pendant of two nodes, a path on one and two leaves on the others:
    the second and the third eigenvalue of its Laplacian are nearly equal."""
    edges, nxt = [], 1
    for k in range(3):
        path = [0, *range(nxt, nxt + leg)]
        nxt += leg
        edges += list(zip(path, path[1:])) + [(path[1], nxt), (nxt if k == 0 else path[1], nxt + 1)]
        nxt += 2
    return nxt, edges


class VectorsOfNearEigenvalues(unittest.TestCase):
    """That an eigenvalue is told from the next does not bound the error of its vector."""

    def test_the_fiedler_vector_of_a_spider(self):
        """Against inverse iteration in 60 digits; numpy's vector is 1e-10 to 5e-9 off, beyond the entry's tolerance."""
        import numpy as np
        from decimal import Decimal, localcontext
        n, edges = spider(20)
        lap = np.zeros((n, n))
        for a, b in edges:
            lap[a, a] += 1
            lap[b, b] += 1
            lap[a, b] = lap[b, a] = -1
        vals, vecs = np.linalg.eigh(lap)
        self.assertLess((vals[2] - vals[1]) / vals[2], 1e-5)
        with localcontext() as c:
            c.prec = 60
            x, shift = [Decimal(float(v)) for v in vecs[:, 1]], Decimal(float(vals[1])) * (1 - Decimal("1e-12"))
            for _ in range(6):
                m = [[Decimal(float(v)) - (shift if i == j else 0) for j, v in enumerate(row)] + [x[i]] for i, row in enumerate(lap)]
                for i in reversed(range(n)):            # the leaves first: a tree fills nothing in
                    for r in range(i):
                        if m[r][i]:
                            f = m[r][i] / m[i][i]
                            m[r] = [a - f * b if b else a for a, b in zip(m[r], m[i])]
                for i in range(n):
                    x[i] = (m[i][n] - sum(m[i][j] * x[j] for j in range(i))) / m[i][i]
                size = sum(v * v for v in x).sqrt() * (1 if x[0] < 0 else -1)
                x = [v / size for v in x]
        big = max(abs(v) for v in x)
        sign = 1 if next(v for v in x if abs(v) > big * Decimal("1e-9")) < 0 else -1
        close(self, cell("graph_matrices_definition_oracle", "gm_fiedler_vector", graph(n, edges)), [float(sign * v) for v in x], 1e-15)

    def test_plant_the_solver_s_vectors_carry_an_error(self):
        """Every definition that writes an eigenvector gives the same where the solver's vectors are 1e-8 off."""
        import numpy as np
        import eigenvectors_definition_oracle as eigenvectors
        n, edges = spider(4)
        plain, arcs = graph(n, edges), graph(n, edges + [(b, a) for a, b in edges[::2]] + [(5, 0)], directed=True)
        shaken = lambda f: (lambda *a, **k: [x * (1 + 1e-8 * np.cos(np.arange(x.size).reshape(x.shape))) if x.ndim == 2 else x for x in f(*a, **k)])  # noqa: E731
        entries = [e for e, s in MANIFEST.items() if s["params"].get("fn") in ("gm_fiedler", "graph_eigenvectors", "eigenvector", "hits", "nxp_hits")
                   and s["params"].get("output") != "value" and not s.get("requires_weights") and not s["params"].get("weighted")]
        where = {"gm_fiedler": "graph_matrices", "graph_eigenvectors": "eigenvectors", "eigenvector": "topography", "hits": "spectral", "nxp_hits": "nx_power"}
        asked = [(where[MANIFEST[e]["params"]["fn"]] + "_definition_oracle", e, fx) for e in entries for fx in (plain, arcs)]
        asked = [(s, e, fx) for s, e, fx in asked if value_or_none(s, e, fx) is not None]
        self.assertGreater(len(asked), 20)
        want = [cell(*a) for a in asked]
        with unittest.mock.patch.object(np.linalg, "eigh", shaken(np.linalg.eigh)), \
                unittest.mock.patch.object(np.linalg, "eig", shaken(np.linalg.eig)), \
                unittest.mock.patch.object(np.linalg, "svd", shaken(np.linalg.svd)), \
                unittest.mock.patch.object(eigenvectors, "certified_eigh", lambda m: (*np.linalg.eigh(m), 0.0)):
            for a, w in zip(asked, want):
                with self.subTest(entry=a[1], network=a[2].directed):
                    close(self, cell(*a), w, 1e-15)


class FeedbackSizes(unittest.TestCase):
    """The smallest feedback sets by the exact search, which the definition uses beyond 22 nodes, against every
    subset of a small graph."""

    def test_the_search_finds_what_the_subsets_do(self):
        oracle = importlib.import_module("graph_theory_definition_oracle")
        rng = random.Random(7)
        before = oracle.SUBSETS_TO
        try:
            for i in range(400):
                n, directed = rng.randint(1, 8), i % 2 == 0
                edges = [(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(0, 2 * n))]
                fx = graph(n, edges, directed)
                for entry in ("gt_fas_size", "gt_fvs_size"):
                    oracle.SUBSETS_TO = before
                    want = cell("graph_theory_definition_oracle", entry, fx)
                    oracle.SUBSETS_TO = 0
                    self.assertEqual(cell("graph_theory_definition_oracle", entry, fx), want, (entry, n, edges))
        finally:
            oracle.SUBSETS_TO = before

    def test_the_integer_program_finds_what_the_subsets_do(self):
        oracle = importlib.import_module("graph_theory_definition_oracle")
        rng, most = random.Random(11), 0
        for _ in range(300):
            n = rng.randint(2, 7)
            arcs = [(a, c) for a in range(n) for c in range(n) for _ in range(rng.choice([0, 0, 1, 1, 2])) if a != c]
            want = cell("graph_theory_definition_oracle", "gt_fas_size", graph(n, arcs, True))
            self.assertEqual([oracle.cover_fas_size(n, arcs)], want, (n, arcs))
            most = max(most, want[0])
        self.assertGreater(most, 5)

    def test_a_search_that_is_stopped_gives_no_size(self):
        oracle = importlib.import_module("graph_theory_definition_oracle")
        rng, n = random.Random(1), 30
        fx = graph(n, [(a, c) for a in range(n) for c in range(n) if a != c and rng.random() < 0.5], True)
        before = oracle.SEARCH_STEPS, oracle.COVER_CYCLES
        oracle.SEARCH_STEPS, oracle.COVER_CYCLES = 1000, 40
        try:
            with self.assertRaises(oracle.unit.Refused):
                cell("graph_theory_definition_oracle", "gt_fas_size", fx)
        finally:
            oracle.SEARCH_STEPS, oracle.COVER_CYCLES = before

    def test_katz_keeps_the_digits_of_small_elements(self):
        # no cycle: x_v = 1 + sum of alpha w x_u, alpha = 1/2 where the leading eigenvalue is 0, in whole fractions.
        # Elimination leaves nodes 0 and 2, which nothing points at, 6e-8 apart; both are 1
        arcs = [(2, 4, 51800.0), (1, 3, 151000.0), (0, 3, 13.0), (4, 5, 175000.0), (2, 5, 9.26), (1, 4, 0.0603),
                (0, 4, 21400.0), (0, 1, 187000.0)]

        def exact(v):
            return 1 + sum((Fraction(w) / 2 * exact(a) for a, b, w in arcs if b == v), Fraction(0))
        want = [float(exact(v)) for v in range(6)]
        size = math.sqrt(math.fsum(x * x for x in want))
        got = cell("spectral_definition_oracle", "katz_weighted", graph(6, [a[:2] for a in arcs], True, [a[2] for a in arcs]))
        for x, y in zip(got, want):
            self.assertLess(abs(x * size / y - 1), 1e-13)

    def test_two_modes_of_which_one_has_no_nodes(self):
        # nothing can be shared out over no nodes, 0/0; nobody has a partner; a projection has no ties. One node of each mode
        # with a tie: the degree is 1 / 1, and the largest betweenness is 0
        import twomode_definition_oracle as twomode
        for types, edges, share, raw in (([0], [], NAN, 0.0), ([0, 0, 0], [], NAN, 0.0), ([1, 1], [], NAN, 0.0), ([0, 1], [(0, 1)], 1.0, 1.0)):
            n, fx = len(types), graph(len(types), edges)
            with unittest.mock.patch.object(twomode, "node_types", lambda _fx: types):      # noqa: B023
                got = {e: cell("twomode_definition_oracle", e, fx) for e, s in MANIFEST.items() if (s.get("params") or {}).get("fn") in ("twomode", "project")}
            close(self, got["twomode_degree"], [share] * n)
            close(self, got["twomode_degree_raw"], [raw] * n)
            close(self, got["twomode_betweenness"], [NAN] * n)
            close(self, got["twomode_betweenness_raw"], [0.0] * n)
            close(self, got["twomode_density"], [share])
            close(self, got["twomode_closeness_ignore"], [share] * n)
            self.assertEqual({len(v) for e, v in got.items() if e.startswith("project_") and not MANIFEST[e]["params"].get("loops")}, {0})

    def test_an_isolate_has_no_part_in_concor(self):
        # concorR leaves isolates out of the network it correlates: with their rows of zeros in, other blocks come out
        rng, kept = random.Random(2), 0
        for _ in range(60):
            n = rng.randint(5, 8)
            arcs = [(a, b) for a in range(n) for b in range(n) if a != b and rng.random() < 0.35]
            if len({v for a in arcs for v in a}) < n:
                continue
            alone = value_or_none("positions_definition_oracle", "concor_missing", graph(n, arcs, True))
            beside = value_or_none("positions_definition_oracle", "concor_missing", graph(n + 2, arcs, True))
            self.assertEqual(alone is None, beside is None, arcs)
            if alone is not None:
                self.assertEqual(beside[n], beside[n + 1], arcs)
                self.assertNotIn(beside[n], beside[:n], arcs)
                self.assertEqual([alone.index(x) for x in alone], [beside.index(x) for x in beside[:n]], arcs)
                kept += len(set(alone)) > 1
        self.assertGreater(kept, 10)

    def test_the_blocks_of_concor_do_not_hang_on_the_names_of_the_nodes(self):
        """Two networks of 4 nodes on which rounding chose the blocks, another choice for another order of the nodes: there is no
        partition. And one that every order splits alike. Six orders of each are asked from outside."""
        swaps = [(0, 1, 2, 3), (3, 2, 1, 0), (1, 2, 3, 0), (2, 0, 3, 1), (1, 0, 3, 2), (0, 3, 1, 2)]
        for entry, arcs, want in (("concor_missing", [(0, 2), (0, 3), (1, 0), (1, 2)], None),
                                  ("concor_missing", [(3, 0), (0, 2), (1, 0), (1, 2)], None),
                                  ("concor", [(0, 1), (1, 2), (2, 0)], None),
                                  ("concor", [(0, 1), (1, 0), (2, 3), (3, 2), (0, 2)], "one")):
            got = set()
            for q in swaps:
                v = value_or_none("positions_definition_oracle", entry, graph(4, [(q[a], q[b]) for a, b in arcs], True))
                got.add(None if v is None else frozenset(frozenset(k for k in range(4) if v[q[k]] == x) for x in set(v)))
            self.assertEqual(len(got), 1, (entry, arcs, got))
            self.assertEqual(got == {None}, want is None, (entry, arcs, got))


class NoWeightAboveZero(unittest.TestCase):
    def test_onnela_over_a_largest_weight_of_zero(self):
        """Onnela's clustering takes each weight over the largest: 0 / 0 in a triangle whose weights are all 0, which the
        definition says and does not end in an error over. Without a triangle nothing is taken over the largest: 0."""
        path, triangle = [(0, 1), (1, 2)], [(0, 1), (1, 2), (0, 2)]
        for entry in ("clustering_onnela", "average_clustering_onnela"):
            with self.assertRaisesRegex(unit.Declined, "the largest weight is 0"):
                unit.answer(importlib.import_module("descriptive_definition_oracle"), entry, MANIFEST[entry], graph(3, triangle, weights=[0.0] * 3))
            self.assertEqual(set(cell("descriptive_definition_oracle", entry, graph(3, path, weights=[0.0] * 2))), {0.0})
            close(self, cell("descriptive_definition_oracle", entry, graph(3, triangle, weights=[2.0] * 3)), [1.0] * (3 if entry[0] == "c" else 1))


if __name__ == "__main__":
    unittest.main()
