"""The heaviest set of edges under limits at every node, by an integer program (HiGHS, in scipy), in a program of its own:
HiGHS keeps threads, and a check forked from a process that holds them (runner/guarded.py) waits for them until its
time is up.

    python3 -m runner.program < problem.json       {"edges": [[a, b, weight]], "least": [...], "most": [...], "count": k or null}
"""
import json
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
    # HiGHS stops 1e-6 from the best total, whatever the weights: the largest counts as 1e6
    got = milp(-w * (1e6 / np.abs(w).max() if w.any() else 1), constraints=held, integrality=np.ones(k), bounds=Bounds(0, 1), options={"mip_rel_gap": 0.0, "time_limit": SECONDS})
    if got.status == 2:
        return "none"
    return sum((e[2] for e, y in zip(edges, got.x) if y > 0.5), Fraction(0)) if got.status == 0 else None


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
