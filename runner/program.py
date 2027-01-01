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
        got = heaviest_once([(*e[:2], written(e[2])) for e in edges], least, most, count)
        return float(got) if isinstance(got, Fraction) else got
    left, best, top = edges, None, max(written(e[2]) for e in edges)
    while True:
        lacks = [written(e[2]) - top for e in left]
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
            total = sum((e[2] for e, y in zip(edges, got.x) if y > 0.5), Fraction(0))
            # what the proof leaves open, in the weights' own units: twice the 2e-6 and the last places of proved()
            open_ = Fraction(2 * (2e-6 + 1e-12 * abs(got.fun * (1e6 / units)))) * Fraction(float(top)) / 10**6
            return total if step(edges) > open_ else none_heavier(edges, least, most, count, total)
    return None


def written(w):
    """A weight as the decimal it is written as (runner/objects.py written)."""
    return Fraction(repr(float(w)))


def step(edges):
    """A number of which every weight, and so every total, is a whole multiple: two totals differ by nothing or by this at least."""
    return Fraction(1, math.lcm(*(e[2].denominator for e in edges)))


SEARCH_STEPS = 2_000_000         # of the search that closes what the solver leaves open: a few seconds


def none_heavier(edges, least, most, count, total, steps=None):
    """The largest total of a set of `edges` under the limits, `total` being that of a set at hand: the solver's proof ends 2e-12
    of the largest weight from the best total, and where the weights are further apart than that a heavier set may hide behind it
    (a tie of 1e-6 beside one of 1e6). Every set that could be heavier is tried, in fractions: the edges by falling weight, each
    in or out, a branch left where the room at the nodes and the heaviest edges still to come cannot pass the best total. None
    where the search is not over after SEARCH_STEPS, or a node must have an edge (`least`): the optimum is then not established."""
    if any(least):
        return None
    rows = sorted((e for e in edges if count is not None or e[2] > 0), key=lambda e: -e[2])
    ahead = [Fraction(0)]                         # ahead[i]: the weight of the first i rows
    for e in rows:
        ahead.append(ahead[-1] + e[2])
    room, best, left = list(most), total, [SEARCH_STEPS if steps is None else steps]
    stack = [(0, Fraction(0), 0, None)]           # the row, the weight and the number taken so far, a row to give back
    while stack:
        i, have, taken, back = stack.pop()
        if back is not None:
            room[back[0]] += 1
            room[back[1]] += 1
            continue
        left[0] -= 1
        if left[0] < 0:
            return None
        if count is None:
            more = min(len(rows) - i, sum(room) // 2)
            if have > best:
                best = have
        else:
            more = count - taken
            if more == 0:
                best = max(best, have)
                continue
            if more > min(len(rows) - i, sum(room) // 2):
                continue
        if i == len(rows) or have + ahead[i + more] - ahead[i] <= best:
            continue
        a, c = rows[i][:2]
        stack.append((i + 1, have, taken, None))
        if room[a] and room[c] and (a != c or room[a] > 1):
            room[a] -= 1
            room[c] -= 1
            stack.append((0, 0, 0, (a, c)))
            stack.append((i + 1, have + rows[i][2], taken + 1, None))
    return best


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
