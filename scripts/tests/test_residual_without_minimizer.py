"""The least residual of the MINRES coreness (core_periphery_minres of harness/oracles/groups_definition_oracle.py) where it
has none: on a star the residual falls towards 0 as the hub's coreness grows, and is 0 at no c. The script declined the
coreness there and still wrote the residual at which its search stopped, 4.2e-9 on the path of three nodes."""
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))

import unit  # noqa: E402
from common import Fixture  # noqa: E402
import groups_definition_oracle as groups  # noqa: E402

PATH3 = Fixture("hand", 3, False, False, [], [0, 0], [1, 2], None)
TRIANGLE_AND_TAIL = Fixture("hand", 4, False, False, [], [0, 0, 1, 2], [1, 2, 2, 3], None)


def residual(c, ties, n):
    """sum over the pairs i < j of (a_ij - c_i c_j)^2, in fractions."""
    return sum(((1 if (i, j) in ties else 0) - c[i] * c[j]) ** 2 for i in range(n) for j in range(i + 1, n))


class TestAResidualWithoutALeastValue(unittest.TestCase):
    def test_the_path_of_three_has_none(self):
        ties = {(0, 1), (0, 2)}
        # c = (t, 1/t, 1/t) fits both ties and leaves 1/t^4 at the pair without one: below any number above 0
        for t in (10, 10**3, 10**6):
            self.assertEqual(residual([Fraction(t), Fraction(1, t), Fraction(1, t)], ties, 3), Fraction(1, t ** 4))
        # and 0 is the residual of no c: c_0 c_1 = 1 = c_0 c_2 leaves c_1 c_2 = 1 / c_0^2 above 0
        for output in ("residual", "coreness"):
            with self.assertRaises(unit.Declined):
                groups.minres_cp(PATH3, False, output)

    def test_a_network_with_a_minimizer_keeps_its_residual(self):
        got = groups.minres_cp(TRIANGLE_AND_TAIL, False, "residual")[0]
        c = groups.minres_cp(TRIANGLE_AND_TAIL, False, "coreness")
        self.assertGreater(got, 0.1)
        self.assertEqual(len(c), 4)


if __name__ == "__main__":
    unittest.main()
