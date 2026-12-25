"""The heaviest set of edges under limits at every node, by an integer program (HiGHS, in scipy), in a program of its own:
HiGHS keeps threads, and a check forked from a process that holds them (runner/guarded.py) waits for them until its
time is up.

    python3 -m runner.program < problem.json       {"edges": [[a, b, weight]], "least": [...], "most": [...], "count": k or null}
"""
import json
import math
import subprocess
import sys

from runner import config

SECONDS = 60                     # of the solver; a problem not settled by then stays undecided


def solve(edges, least, most, count=None):
    """The largest total weight of a set of `edges` with least[v] to most[v] of them at every node v, and `count` in all
    if it is given, to no gap; "none" where no set fits; None where the solver did not end."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import csr_array
    n, k, w = len(least), len(edges), np.array([e[2] for e in edges], dtype=float)
    at = csr_array((np.ones(2 * k), ([v for e in edges for v in e[:2]], [i for i in range(k) for _ in "ab"])), (n, k))
    held = [LinearConstraint(at, least, most)] + ([] if count is None else [LinearConstraint(np.ones((1, k)), count, count)])
    got = milp(-w, constraints=held, integrality=np.ones(k), bounds=Bounds(0, 1), options={"mip_rel_gap": 0.0, "time_limit": SECONDS})
    if got.status == 2:
        return "none"
    return math.fsum(float(x) for x, y in zip(w, got.x) if y > 0.5) if got.status == 0 else None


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
