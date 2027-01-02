"""The heaviest and the lightest matching of the most pairs (st_mwm of harness/oracles/structure_nx_definition_oracle.py) where
one tie weighs far more than the rest and no such matching can hold it: what the integer program leaves open is a share of
that weight, and the total is small beside it."""
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))

import unit  # noqa: E402
from common import Fixture  # noqa: E402
import structure_nx_definition_oracle as structure  # noqa: E402


def network(n, ties):
    return Fixture("hand", n, False, True, [], [a for a, _b, _w in ties], [b for _a, b, _w in ties], [w for *_, w in ties])


def matchings(ties):
    """Every matching, as the numbers of its ties."""
    def more(i, used):
        if i == len(ties):
            yield ()
            return
        yield from more(i + 1, used)
        a, b, _w = ties[i]
        if a not in used and b not in used:
            for m in more(i + 1, used | {a, b}):
                yield (i,) + m
    return more(0, frozenset())


def listed(ties):
    """[heaviest, heaviest of the most pairs, the most pairs, lightest of the most pairs], every matching weighed in fractions."""
    all_ = [(len(m), sum((Fraction(ties[i][2]) for i in m), Fraction(0))) for m in matchings(ties)]
    most = max(k for k, _t in all_)
    return [float(x) for x in (max(t for _k, t in all_), max(t for k, t in all_ if k == most), most, min(t for k, t in all_ if k == most))]


# no matching of two ties holds 0-2: the two there are weigh 10 and 2
FOUR = [(0, 1, 5.0), (2, 3, 5.0), (1, 2, 1.0), (0, 3, 1.0), (0, 2, 1e16)]
# drawn (seed 12 of the hunt): no matching of three ties holds 1-3; the heaviest weighs 21, and the program gave 9
SIX = [(0, 1, 1.0), (0, 2, 8.0), (1, 2, 8.0), (1, 3, 4e14), (1, 5, 6.0), (2, 4, 1.0), (3, 4, 7.0), (3, 5, 7.0)]


class TestTheMatchingOfTheMostPairs(unittest.TestCase):
    def test_a_tie_that_no_such_matching_holds_hides_nothing(self):
        for n, ties, heaviest in ((4, FOUR, 10.0), (6, SIX, 21.0)):
            got = structure._mwm(network(n, ties), {})
            self.assertEqual([got[2], got[3], got[4]], listed(ties)[1:])
            self.assertEqual(got[2], heaviest)
            self.assertAlmostEqual(got[0] / listed(ties)[0], 1, delta=1e-12)

    def test_the_same_with_the_heavy_tie_among_the_light_ones(self):
        for heavy in (1e6, 1e12, 1e14, 1e15, 1e18):
            ties = FOUR[:4] + [(0, 2, heavy)]
            got = structure._mwm(network(4, ties), {})
            self.assertEqual([got[0], got[2], got[3], got[4]], [heavy, 10.0, 2, 2.0])

    def test_whole_weights_are_told_apart_by_their_unit(self):
        # the lightest matching of two ties weighs -1 beside costs of 1e6: more than 1e-10 of it is left open, and less than 1
        ties = [(0, 1, -1e6), (1, 2, 1e6 - 1), (2, 3, -1e6), (0, 3, 1e6), (0, 2, 5.0), (1, 3, -6.0)]
        got = structure._mwm(network(4, ties), {})
        self.assertEqual([got[0], got[2], got[3], got[4]], listed(ties))

    def test_no_value_where_too_much_is_left_open(self):
        # every tie is in a matching of two, and the totals cancel to 1e-9 beside weights of 1: nothing is left out, and
        # the program's 5e-12 of them is a four-hundredth of the total
        ties = [(0, 1, 1.0), (2, 3, -1.0 + 1e-9), (1, 2, 0.5), (0, 3, -0.5 + 2e-9)]
        with self.assertRaises(unit.Declined):
            structure._mwm(network(4, ties), {})


if __name__ == "__main__":
    unittest.main()
