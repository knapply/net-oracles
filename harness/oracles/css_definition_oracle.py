#!/usr/bin/env python3
"""Golden values for the css area (cognitive social structures) computed
directly from the definitions in manifest/css.yaml: the
informant reports by rule, the consensus structures dyad by dyad, and each
informant's agreement, hit rate and false alarm rate with exact fractions;
the Romney-Batchelder consensus as the fixed point EM reaches from the informants'
report shares in the informant model with response bias (a stated procedure: the
likelihood has several maxima and this one is not always the highest).

Each fixture
has a hard time limit of 300 seconds (cell_limit.py, on every platform).

    python3 oracles/css_definition_oracle.py
"""

from __future__ import annotations

import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402
import cell_limit  # noqa: E402

ORACLE = "definition"
AREA = "css"
# The consensus rules count every informant's report of every dyad in plain Python (n^3 steps),
# about 20 s for the whole script with the largest network of the corpus (200 nodes); the
# Romney-Batchelder EM works on arrays and takes about 2 s there. Both run on every network.
MAX_NODES = 200
CELL_TIME_LIMIT = 300
NAN = float("nan")
# A posterior this near 1/2 at the fixed point decides nothing (romney_batchelder). On the fixtures
# of up to 40 nodes the nearest other one is 0.3 away (complete5_dir); `pair` is 2.5e-13 away in
# doubles, 0 exactly.
UNDECIDED = 1e-9


def reports(fx):
    n = fx.n
    a = [[0] * n for _ in range(n)]
    for u, v in zip(fx.src, fx.tgt):
        if u != v:
            a[u][v] = 1
            if not fx.directed:
                a[v][u] = 1
    out = []
    for k in range(n):
        s = [[0] * n for _ in range(n)]
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                key = (i + 2 * j + 3 * k) if fx.directed else (i + j + 3 * k)
                s[i][j] = a[i][j] ^ (1 if key % 5 == 0 else 0)
        out.append(s)
    return out


def consensus(rep, method):
    m = len(rep)
    n = m
    c = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if method == "central_graph":
                c[i][j] = 1 if 2 * sum(rep[k][i][j] for k in range(m)) >= m else 0
            elif method == "las_intersection":
                c[i][j] = rep[i][i][j] & rep[j][i][j]
            elif method == "las_union":
                c[i][j] = rep[i][i][j] | rep[j][i][j]
            elif method == "or_row":
                c[i][j] = rep[i][i][j]
            elif method == "or_col":
                c[i][j] = rep[j][i][j]
    return c


def accuracy(rep, c):
    n = len(c)
    off = [(i, j) for i in range(n) for j in range(n) if i != j]
    ones = [(i, j) for i, j in off if c[i][j]]
    zeros = [(i, j) for i, j in off if not c[i][j]]
    out = []
    for s in rep:
        agree = Fraction(sum(1 for i, j in off if s[i][j] == c[i][j]), len(off)) if off else None
        hit = Fraction(sum(s[i][j] for i, j in ones), len(ones)) if ones else None
        fa = Fraction(sum(s[i][j] for i, j in zeros), len(zeros)) if zeros else None
        out.append(tuple(NAN if x is None else float(x) for x in (agree, hit, fa)))
    return out


def romney_batchelder(rep, tol=1e-12, max_iter=100000):
    """The consensus of the Batchelder-Romney informant model with response bias (Batchelder
    and Romney 1988): each dyad is a true tie with probability pi; informant k reports a true
    tie with probability h_k (hit rate) and a true non-tie with probability f_k (false alarm
    rate), independently. Fitted by EM (Dempster, Laird and Rubin 1977) started from the share
    of informants reporting each dyad (the start of Dawid and Skene 1979), until no posterior
    moves by more than `tol`; the consensus holds the dyads whose posterior probability of a tie
    exceeds 1/2.

    This is the fixed point that start leads to, a stationary point of the likelihood and not
    always its maximum: the likelihood has several maxima (and the mirror of each, ties and
    non-ties exchanged with every h_k and f_k, has the same value), and no method here finds
    the highest. On star8 with the reports of `reports` this start stops at a log-likelihood
    of -251.375 while 165 of 300 uniform random starts reach -247.734 (10 of 56 dyads
    differ), a fit of less able informants (mean h - f 0.37 against 0.61); on kite, path10
    and florentine none of 300 random starts passes it. The entry is this procedure, with
    its start, and sna's own fit (iterative, capped at 30 steps) is its second source.

    No consensus (None) where a posterior ends at 1/2: the model does not say whether that dyad is
    a tie, and which side a float lands on is rounding. On `pair` (one arc 0 -> 1; informant 0
    reports it, informant 1 reports nothing) the start p = (1/2, 0) is an exact fixed point: h =
    (1, 0), f = (1/3, 0), pi = 1/4 give the posterior (1/4 * 1 * 1) / (1/4 * 1 * 1 + 3/4 * 1/3 * 1)
    = 1/2 for dyad (0, 1) again (scripts/tests/test_definition_fixed_points.py, in fractions)."""
    import numpy as np
    r = np.array(rep, dtype=float)
    n = r.shape[1]
    off = ~np.eye(n, dtype=bool)
    x = r[:, off]                              # informants by off-diagonal dyads
    p = x.mean(0)
    eps = 1e-12
    for _ in range(max_iter):
        h = np.clip((x * p).sum(1) / max(p.sum(), eps), eps, 1 - eps)
        f = np.clip((x * (1 - p)).sum(1) / max((1 - p).sum(), eps), eps, 1 - eps)
        pi = min(max(p.mean(), eps), 1 - eps)
        l1 = np.log(pi) + (x * np.log(h)[:, None] + (1 - x) * np.log(1 - h)[:, None]).sum(0)
        l0 = np.log(1 - pi) + (x * np.log(f)[:, None] + (1 - x) * np.log(1 - f)[:, None]).sum(0)
        new = 1.0 / (1.0 + np.exp(l0 - l1))
        done = np.max(np.abs(new - p)) < tol
        p = new
        if done:
            break
    if np.any(np.abs(p - 0.5) < UNDECIDED):
        return None
    c = np.zeros((n, n))
    c[off] = (p > 0.5) * 1.0
    return [tuple(float(v) for v in row) for row in c]


def compute(fx, e):
    if e["fn"] == "oracle_only" and e.get("method") == "romney_batchelder" and fx.n > 1:
        table = romney_batchelder(reports(fx))
        if table is None:
            raise unit.Declined("a posterior of 1/2: the model does not say whether that dyad is a tie")
        return table
    if e["fn"] != "css_accuracy" or fx.n == 0:
        return None
    rep = reports(fx)
    c = consensus(rep, e["method"])
    if e.get("part") == "accuracy":
        return accuracy(rep, c)
    return [tuple(float(x) for x in row) for row in c]


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    fixture = fx.name
    if fx.n > MAX_NODES and v["params"].get("method") != "romney_batchelder":
        unit.within(fx.n, MAX_NODES)
    try:
        with cell_limit.limit(CELL_TIME_LIMIT):
            values = compute(fx, v["params"])
    except cell_limit.TimeLimit:
        print(f"  {variant} on {fixture}: over {CELL_TIME_LIMIT} s, skipped", file=sys.stderr)
        values = None
    return values


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
