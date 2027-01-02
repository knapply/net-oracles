"""scipy.optimize.milp, whose answer counts only where the solver has proved it. Used by the definitions that state an optimum.

HiGHS (scipy 1.18.1) can end with the status "optimal" and a gap of its own left open: for the largest matching of a network of 94 tied
nodes and 3,210 ties, each worth 1e6, it gave 46 pairs, told the bound 47 beside them, and called it solved; 47 is right
(test_milp_proved.py). So the bound it tells is read: the answer is taken where the bound meets it. Else the program is solved again
without presolve, and then with the costs as they would be with the largest at 1; where no proof closes, the result is no success (status 4).
"""
from __future__ import annotations


def closed(got) -> bool:
    """Whether the bound of a solved program meets its total: to the 1e-6 at which HiGHS ends, and the last places of the sums."""
    return got.mip_dual_bound is not None and abs(got.fun - got.mip_dual_bound) <= 2e-6 + 1e-12 * abs(got.fun) < float("inf")


def milp(c, *, options=None, solve=None, **program):
    """What scipy's milp returns for the same program, with status 4 and no success where its optimum is not proved."""
    import numpy as np
    if solve is None:
        from scipy.optimize import milp as solve
    c, options = np.asarray(c, dtype=float), {"mip_rel_gap": 0.0, **(options or {})}
    got = solve(c, options=options, **program)
    if got.status != 0 or closed(got):
        return got
    again = solve(c, options={**options, "presolve": False}, **program)
    if again.status == 0 and closed(again):
        return again
    most = np.abs(c).max() if c.size else 0
    if most > 1:
        # the gap is asked of the costs as given: at the smaller ones the solver ends 1e-6 of the largest from the best total
        again = solve(c / most, options={**options, "presolve": False}, **program)
        if again.status == 0 and abs(again.fun - again.mip_dual_bound) * most <= 2e-6 + 1e-12 * abs(again.fun) * most < float("inf"):
            again.fun, again.mip_dual_bound = float(c @ again.x), again.mip_dual_bound * most
            return again
    got.status, got.success, got.message = 4, False, f"not proved: the total {got.fun!r} beside the bound {got.mip_dual_bound!r}"
    return got
