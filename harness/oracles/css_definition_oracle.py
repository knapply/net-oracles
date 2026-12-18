#!/usr/bin/env python3
"""Golden values for the css area (cognitive social structures) computed
directly from the definitions in manifest/css.yaml: the
informant reports by rule, the consensus structures dyad by dyad, and each
informant's agreement, hit rate and false alarm rate with exact fractions;
the Romney-Batchelder consensus by maximum likelihood (EM) of the informant
model with response bias.

This oracle shares no code or algorithmic idea with the candidate. Each fixture
has a hard time limit of 300 seconds (signal.alarm).

    python3 oracles/css_definition_oracle.py
"""

from __future__ import annotations

import signal
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "css"
# The consensus rules count every informant's report of every dyad in plain Python (n^3 steps),
# about 20 s for the whole script with the largest network of the corpus (200 nodes); the
# Romney-Batchelder EM works on arrays and takes about 2 s there. Both run on every network.
MAX_NODES = 200
CELL_TIME_LIMIT = 300
NAN = float("nan")


class TimeLimit(Exception):
    pass


def _alarm(signum, frame):
    raise TimeLimit()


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
    rate), independently. Maximum likelihood by EM (Dempster, Laird and Rubin 1977) from the
    share of informants reporting each dyad, until no posterior moves by more than `tol`; the
    consensus holds the dyads whose posterior probability of a tie exceeds 1/2."""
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
    c = np.zeros((n, n))
    c[off] = (p > 0.5) * 1.0
    return [tuple(float(v) for v in row) for row in c]


def compute(fx, e):
    if e["fn"] == "oracle_only" and e.get("method") == "romney_batchelder" and fx.n > 1:
        return romney_batchelder(reports(fx))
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
    signal.signal(signal.SIGALRM, _alarm)
    fixture = fx.name
    if fx.n > MAX_NODES and v["params"].get("method") != "romney_batchelder":
        return None
    signal.alarm(CELL_TIME_LIMIT)
    try:
        values = compute(fx, v["params"])
    except TimeLimit:
        print(f"  {variant} on {fixture}: over {CELL_TIME_LIMIT} s, skipped", file=sys.stderr)
        values = None
    finally:
        signal.alarm(0)
    return values


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
