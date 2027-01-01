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


if __name__ == "__main__":
    unittest.main()
