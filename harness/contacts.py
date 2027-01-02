"""The shares of Burt's structural holes, shared by the definition oracles of positions and roles: z_ij = a_ij + a_ji,
p_ij = z_ij / sum_k z_ik, and p_ij + sum over the other contacts q of i of p_iq p_qj. All of it is in whole numbers over one
divisor a node: in fractions each term would be brought to a common denominator by itself, with a hundred contacts of
as many different totals the greater part of the work."""

from __future__ import annotations

import math
from fractions import Fraction


def tie_cells(fx, weighted: bool) -> list[dict]:
    """Row i: {j: z_ij} for the ties of i, every other cell being 0, in one unit that makes every weight whole (p does not
    depend on the unit). Parallel edges add up, a loop is no tie, and a tie whose weights cancel keeps its cell of 0. They are
    added as the decimals they are written as: a node with ties of 0.1, 0.2 and -0.3 has no strength to take shares of, and in the
    doubles nearest them 2.8e-17 of one, which made an effective size of -5e15."""
    ws = [Fraction(repr(float(w))) for w in fx.weights] if weighted else [Fraction(1)] * len(fx.src)
    unit = math.lcm(1, *{w.denominator for w in ws}) * (1 if fx.directed else 2)
    z = [{} for _ in range(fx.n)]
    for s, t, w in zip(fx.src, fx.tgt, ws):
        if s != t:
            w = int(w * unit)
            z[s][t] = z[s].get(t, 0) + w
            z[t][s] = z[t].get(s, 0) + w
    return z


def invested(z: list[dict], total: list[int], i: int, contacts: list[int]) -> tuple[list[int], int]:
    """([m_j for j in contacts], d) with m_j / d = p_ij + sum of p_iq p_qj over the contacts q of i other than j. The shares
    of a node whose total is 0 are 0."""
    if not total[i]:
        return [0] * len(contacts), 1
    each = math.lcm(1, *{total[q] for q in contacts if total[q]})
    m = {j: z[i][j] * each for j in contacts}
    for q in contacts:
        if total[q]:
            u = z[i][q] * (each // total[q])
            for j, x in z[q].items():
                if j in m:                      # never q itself: a loop has no cell
                    m[j] += u * x
    return [m[j] for j in contacts], each * total[i]
