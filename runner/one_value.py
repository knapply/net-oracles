"""When two numbers that two programs add up for one partition are one value: the comparison of two seed samples by their laws
(fuzz/compare.py same_law, scripts/agreement.py compare_distribution) counts values before it tests them."""
from __future__ import annotations

import math

from runner.layers import STAT_DIGITS


def as_one(a, b, step=10.0 ** -STAT_DIGITS):
    """The samples a and b of one statistic, each value written as the least value that lies no more than `step` below
    it among the values of both, the groups taken from the smallest value up: what two programs make of one partition
    is one value, whatever its digits.

    Rounding each value to STAT_DIGITS places does not give that. A quality can lie on the border between two rounded
    values: the path 0 - 1 - 2 - 3 with weights 1, 1 and 158 in the groups {0, 1} and {2, 3} has the modularity
    631 / 51200 = 0.01232421875 exactly, which one library adds up as 0.012324218750000058 and another as
    0.012324218749999782; rounded to ten places they are 0.0123242188 and 0.0123242187, two values where there is one
    partition, and the tests refuse two samples that are the same answer at every seed. Any fixed grid has such borders.

    Here a border lies `step` above a value that occurs, so two numbers are parted only where they are more than
    `step` apart or a third value lies within `step` of both. The float sums of one partition differ by the rounding of
    their terms, at most k 2^-52 of a quality of order one with k terms, below 1e-10 up to 450,000 terms, so they are
    never parted by the first; and two partitions of an unweighted network of m edges differ in modularity by nothing or
    by 1 / (4 m^2) at least, above 1e-10 up to 50,000 edges, so there the second does not happen and every group is one
    partition's quality. Values that no number tells apart at `step` (denser qualities) are grouped as the grid grouped
    them, by width. NaN and the infinities stay what they are."""
    to, start = {}, None
    for x in sorted({x for x in [*a, *b] if x == x and abs(x) != math.inf}):
        if start is None or x - start > step:
            start = x
        to[x] = start
    return [to.get(x, x) for x in a], [to.get(x, x) for x in b]
