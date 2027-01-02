"""An optimum of an integer program counts only where the solver has proved it: harness/oracles/milp_proved.py, used by the
definitions, and runner/program.py, used by the checks. HiGHS once ended "optimal" one pair short of the largest matching."""
import random
import sys
import types
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np
import scipy.optimize
from scipy.optimize import Bounds, LinearConstraint

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness" / "oracles"))

import milp_proved  # noqa: E402

from runner import program  # noqa: E402


def half_of_all_pairs():
    """50 nodes and 603 ties in the order in which scipy 1.18.1 stops at 24 pairs beside a bound of 25."""
    draw = random.Random(141889)
    ties = [(a, b) for a in range(50) for b in range(a + 1, 50) if draw.random() < 0.5]
    draw.shuffle(ties)
    return ties


def short(fun, bound, status=0):
    """A solver that gives this total beside this bound, whatever it is asked."""
    def solve(c, **_program):
        return types.SimpleNamespace(status=status, success=status == 0, fun=fun, mip_dual_bound=bound, x=np.ones(len(c)), message="planted")
    return solve


class TestAnOptimumIsProved(unittest.TestCase):
    def largest(self, units):
        ties = half_of_all_pairs()
        at = np.zeros((50, len(ties)))
        for k, e in enumerate(ties):
            at[list(e), k] = 1
        return milp_proved.milp(np.full(len(ties), -units), constraints=LinearConstraint(at, -np.inf, 1),
                                integrality=np.ones(len(ties)), bounds=Bounds(0, 1))

    def test_all_nodes_are_paired_whatever_the_units(self):
        for units in (1.0, 1e6):
            got = self.largest(units)
            self.assertEqual((got.status, round(got.fun / units), int(got.x.round().sum())), (0, -25, 25))

    def test_the_checks_pair_them_too(self):
        ties = [(a, b, 1.0) for a, b in half_of_all_pairs()]
        self.assertEqual(program.solve(ties, [0] * 50, [1] * 50), 25.0)

    def test_an_open_gap_is_no_answer(self):
        got = milp_proved.milp([-1e6, -1e6], solve=short(-1e6, -2e6))
        self.assertEqual((got.status, got.success), (4, False))
        self.assertIn("not proved", got.message)
        with mock.patch.object(scipy.optimize, "milp", short(-1e6, -2e6)):
            self.assertIsNone(program.solve([(0, 1, 1.0), (2, 3, 1.0)], [0] * 4, [1] * 4))

    def test_a_bound_that_is_not_told_proves_nothing(self):
        self.assertEqual(milp_proved.milp([1.0], solve=short(1.0, None)).status, 4)
        self.assertFalse(program.proved(1.0, None))
        self.assertFalse(program.proved(float("inf"), 1.0))

    def test_a_closed_gap_and_a_program_without_a_solution_pass_as_they_are(self):
        self.assertEqual(milp_proved.milp([1.0], solve=short(1.0, 1.0 - 1e-9)).status, 0)
        self.assertEqual(milp_proved.milp([1.0], solve=short(None, None, status=2)).status, 2)
        self.assertEqual(program.solve([(0, 1, 1.0)], [1, 1, 1], [1, 1, 1]), "none")

    def test_the_units_of_the_largest_cost_do_not_widen_the_proof(self):
        """A gap of 1e-3 where the largest cost is 1e6 is 1e-9 in the units of the last try: still open."""
        def solve(c, **_program):
            most = float(np.abs(c).max())
            return types.SimpleNamespace(status=0, success=True, fun=most, mip_dual_bound=most * (1 - 1e-9), x=np.ones(1), message="")
        self.assertEqual(milp_proved.milp([1e6], solve=solve).status, 4)
        self.assertEqual(Fraction(1), program.heaviest_once([(0, 1, Fraction(1))], [0, 0], [1, 1], None))

    def test_no_definition_takes_the_solver_without_the_proof(self):
        """graph_theory_definition_oracle.py compares the bound itself."""
        bare = {p.name for p in (ROOT / "harness" / "oracles").glob("*.py")
                if any("scipy.optimize" in x and "milp" in x and "import" in x for x in p.read_text().splitlines())}
        self.assertEqual(bare, {"graph_theory_definition_oracle.py", "milp_proved.py"})


class TestALightTieBesideAHeavyOne(unittest.TestCase):
    """Two ties apart, of 1000000 and of 0.0001: both are the heaviest matching. The heavy one alone is 1e-10 of the total short,
    which a relative 1e-9 passed, and is below what the solver's proof can see where the light one weighs 1e-6."""
    FAR = [(0, 1, 1000000.0), (2, 3, 0.0001)]

    def checks(self, name, answer):
        from runner import objects
        return objects.CHECKS[name](objects.Graph(4, False, self.FAR, True), {}, [float(x) for x in answer])

    def test_the_heavy_tie_alone_is_no_heaviest_matching(self):
        both = [2, 0, 1, 2, 3]
        self.assertEqual(self.checks("three_best_matchings", both * 3), [1.0, 1.0, 1.0])
        self.assertEqual(self.checks("three_best_matchings", [1, 0, 1] + both * 2), [0.0, 1.0, 1.0])
        self.assertEqual(self.checks("three_bmatchings", [2, 0, 1] * 3), [1.0, 1.0, 1.0])
        self.assertEqual(self.checks("three_bmatchings", [2, 0, 1, 1, 0, 2, 0, 1]), [1.0, 0.0, 1.0])

    def test_the_last_place_of_a_sum_of_doubles_is_no_shortfall(self):
        from runner import objects
        self.assertTrue(objects.as_heavy([0.1, 0.2], 0.1 + 0.2))
        self.assertTrue(objects.as_heavy([0.1, 0.2], 0.3))
        self.assertFalse(objects.as_heavy([1000000.0], 1000000.0001))
        self.assertFalse(objects.as_heavy([], 1e-6))

    def test_what_the_solver_cannot_see_is_searched(self):
        """A solver that ends at the heavy tie, with a bound that meets it to 1e-6 of a largest weight of 1e6."""
        def blind(c, **_program):
            return types.SimpleNamespace(status=0, success=True, fun=float(c[0]), mip_dual_bound=float(c.sum()), x=np.array([1.0, 0.0]), message="")
        far = [(0, 1, 1000000.0), (2, 3, 0.000001)]
        with mock.patch.object(scipy.optimize, "milp", blind):
            self.assertEqual(program.solve(far, [0] * 4, [1] * 4), 1000000.000001)
            with mock.patch.object(program, "SEARCH_STEPS", 1):
                self.assertIsNone(program.solve(far, [0] * 4, [1] * 4))
            self.assertIsNone(program.solve(far, [0, 0, 1, 0], [1] * 4))              # a node that must be met: no search
        self.assertEqual(program.solve(far, [0] * 4, [1] * 4), 1000000.000001)

    def test_the_search_finds_the_heaviest_set_of_a_given_size(self):
        rows = [(0, 1, Fraction(5)), (1, 2, Fraction(7)), (2, 3, Fraction(5)), (3, 0, Fraction(1))]
        self.assertEqual(program.none_heavier(rows, [0] * 4, [1] * 4, None, Fraction(0)), 10)
        self.assertEqual(program.none_heavier(rows, [0] * 4, [1] * 4, 1, Fraction(0)), 7)
        self.assertEqual(program.none_heavier(rows, [0] * 4, [1] * 4, 2, Fraction(0)), 10)
        self.assertEqual(program.none_heavier(rows, [0] * 4, [2] * 4, 3, Fraction(0)), 17)
        self.assertEqual(program.none_heavier(rows, [0] * 4, [1] * 4, 3, Fraction(-99)), -99)      # no set of three: what was at hand


class TestAHeavyTieThatNoSetOfTheSizeHolds(unittest.TestCase):
    """With a count the weights are counted as what they lack to the heaviest tie. Where no set of that size holds it, every tie
    lacks nearly all of it, and the solver ends 2e-12 of the largest cost from the best total: two networks on which it then said 9
    for 21 and 7 for 8, every matching of three pairs listed in fractions."""
    SIX = [(0, 1, 1.0), (0, 2, 8.0), (1, 2, 8.0), (1, 3, 4e18), (1, 5, 6.0), (2, 4, 1.0), (3, 4, 7.0), (3, 5, 7.0)]
    SEVEN = [(0, 1, -1.0), (0, 5, 6.0), (1, 2, 5.0), (1, 3, 6.0), (1, 6, 8e14), (2, 5, 5.0), (3, 5, 1.0), (4, 6, -4.0), (5, 6, 5.0)]

    @staticmethod
    def listed(edges, count):
        def rec(i, used, size, total):
            if i == len(edges):
                return [total] if size == count else []
            a, b, w = edges[i]
            out = rec(i + 1, used, size, total)
            return out + rec(i + 1, used | {a, b}, size + 1, total + Fraction(w)) if not {a, b} & used else out
        return max(rec(0, frozenset(), 0, Fraction(0)))

    def test_the_heaviest_three_pairs(self):
        for n, edges, due in ((6, self.SIX, 21), (7, self.SEVEN, 8)):
            self.assertEqual(self.listed(edges, 3), due)
            self.assertEqual(program.solve(edges, [0] * n, [1] * n, 3), float(due))

    def test_the_lightest_three_pairs_by_the_weights_turned_round(self):
        for n, edges in ((6, self.SIX), (7, self.SEVEN)):
            back = [(a, b, -w) for a, b, w in edges]
            self.assertEqual(program.solve(back, [0] * n, [1] * n, 3), float(self.listed(back, 3)))

    def test_a_search_that_does_not_end_leaves_it_undecided(self):
        with mock.patch.object(program, "SEARCH_STEPS", 1):
            self.assertIsNone(program.solve(self.SIX, [0] * 6, [1] * 6, 3))


if __name__ == "__main__":
    unittest.main()
