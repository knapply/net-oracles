"""The heaviest set of edges under limits at every node, by an integer program (HiGHS, in scipy), in a program of its own:
HiGHS keeps threads, and a check forked from a process that holds them (runner/guarded.py) waits for them until its
time is up.

    python3 -m runner.program < problem.json       {"edges": [[a, b, weight]], "least": [...], "most": [...], "count": k or null}
"""
import json
import math
import subprocess
import sys
from fractions import Fraction

from runner import config

SECONDS = 60                     # of the solver; a problem not settled by then stays undecided


def solve(edges, least, most, count=None):
    """The largest total weight of a set of `edges` with least[v] to most[v] of them at every node v, and `count` in all
    if it is given, to no gap; "none" where no set fits; None where the solver did not end. Where the count is given a constant
    may be taken off every weight, so each counts as what it lacks to the greatest one. An edge that lacks more than the whole
    set found is in no better one: without such edges the rest is solved again until nothing changes, since weights over many
    orders of magnitude hide a small difference from the solver."""
    if count is None:
        got = heaviest_once([(*e[:2], Fraction(e[2])) for e in edges], least, most, count)
        return float(got) if isinstance(got, Fraction) else got
    left, best, top = edges, None, max(Fraction(e[2]) for e in edges)
    while True:
        lacks = [Fraction(e[2]) - top for e in left]
        got = heaviest_once([(*e[:2], x) for e, x in zip(left, lacks)], least, most, count)
        if got in ("none", None):
            return got if best is None else float(best + count * top)
        if best is None or got > best:
            best = got
            fewer = [e for e, x in zip(left, lacks) if x >= best]
            if len(fewer) < len(left):
                left = fewer
                continue
        return float(best + count * top)


def heaviest_once(edges, least, most, count):
    """What solve says, by one program, weights and total in fractions."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import csr_array
    n, k, w = len(least), len(edges), np.array([e[2] for e in edges], dtype=float)
    at = csr_array((np.ones(2 * k), ([v for e in edges for v in e[:2]], [i for i in range(k) for _ in "ab"])), (n, k))
    held = [LinearConstraint(at, least, most)] + ([] if count is None else [LinearConstraint(np.ones((1, k)), count, count)])
    top = np.abs(w).max() if w.any() else 1
    # HiGHS stops 1e-6 from the best total, whatever the weights: the largest counts as 1e6. It can also say "optimal" with a gap of its own
    # left open (46 pairs beside a bound of 47, seed 20270101000, m000_isolates): a total counts where the bound meets it, else the
    # program is solved without presolve, and with the largest weight at 1
    for units, presolve in ((1e6, True), (1e6, False), (1, False)):
        got = milp(-w * (units / top), constraints=held, integrality=np.ones(k), bounds=Bounds(0, 1),
                   options={"mip_rel_gap": 0.0, "time_limit": SECONDS, "presolve": presolve})
        if got.status == 2:
            return "none"
        if got.status != 0:
            return None
        if proved(got.fun * (1e6 / units), got.mip_dual_bound, 1e6 / units):
            return sum((e[2] for e, y in zip(edges, got.x) if y > 0.5), Fraction(0))
    return None


def proved(total, bound, times=1.0):
    """Whether the bound the solver tells, `times` over, meets the total: to the 1e-6 at which it ends, and the last places of the sums."""
    return bound is not None and abs(total - bound * times) <= 2e-6 + 1e-12 * abs(total) < math.inf


def heaviest(edges, least, most, count=None):
    if not edges:
        return "none" if any(x > 0 for x in least) or count else 0.0
    problem = json.dumps({"edges": edges, "least": least, "most": most, "count": count})
    r = subprocess.run([sys.executable, "-P", "-m", "runner.program"], input=problem, capture_output=True, text=True, cwd=config.REPO,
                       env=config.child_env({}))
    if r.returncode:
        raise RuntimeError(f"the integer program broke: {r.stderr.strip()[-300:]}")
    return json.loads(r.stdout)


if __name__ == "__main__":
    print(json.dumps(solve(**json.load(sys.stdin))))
