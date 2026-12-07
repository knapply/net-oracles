#!/usr/bin/env python3
"""Golden values for `epidemic_simulate` from the definitions of the
processes (manifest/epidemics.yaml):

- discrete steps on networks of at most six nodes: the exact distribution
  of the Markov chain, carried step by step over every joint state (each
  node moves independently given the previous step), and the expected
  shares read off it;
- discrete steps on larger networks: the mean of 40000 runs of a plain
  vectorized simulation (one row of states per run);
- continuous time: the mean of 40000 runs of Gillespie's algorithm, one
  event at a time, the next node drawn from the cumulative rates.

Shares no code with the candidate and draws from numpy's generator. The
`valid` statistic is the contract, [1, 1, 1, 1].

    python3 oracles/epidemics_definition_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import (DEFINITION_VERSION, applies, fixture_names, load_area,  # noqa: E402
                    load_fixture, write_values, write_version)

ORACLE = "definition"
EXACT_NODES = 6
RUNS = 40000
S, E, I, R = 0, 1, 2, 3
LETTER = {"S": S, "E": E, "I": I, "R": R}


def arcs(fx) -> np.ndarray:
    """C[u, v]: the number of arcs from u to v (both ways for an undirected
    edge; a loop is one arc)."""
    c = np.zeros((fx.n, fx.n))
    for a, b in zip(fx.src, fx.tgt):
        c[a, b] += 1
        if not fx.directed and a != b:
            c[b, a] += 1
    return c


def rules(e):
    model = e.get("model", "sir")
    infect_to = E if model == "seir" else I
    recover_to = {"si": None, "sis": S}.get(model, R)
    return model, infect_to, recover_to


def node_moves(state, node, c, e):
    """[(new state, probability)] of one node over one discrete step."""
    model, infect_to, recover_to = rules(e)
    beta, gamma = e.get("beta", 0.1), e.get("gamma", 0.1)
    mu, sigma, r = e.get("mu", 0.0), e.get("sigma", 0.5), e.get("spontaneous", 0.0)
    s = state[node]
    if s == S:
        pressure = sum(c[j, node] for j in range(len(state)) if state[j] == I)
        p = 1 - (1 - r) * (1 - beta) ** pressure
        return [(infect_to, p), (S, 1 - p)]
    if s == E:
        return [(I, sigma), (E, 1 - sigma)]
    if s == I:
        if recover_to is None:
            return [(I, 1.0)]
        return [(recover_to, gamma), (I, 1 - gamma)]
    if model == "sirs":
        return [(S, mu), (R, 1 - mu)]
    return [(R, 1.0)]


def exact_curve(fx, e, c):
    n = fx.n
    start = [S] * n
    start[int(e["source"])] = I
    dist = {tuple(start): 1.0}
    letters = [LETTER[x] for x in e["compartments"]]
    out = []

    def record(d):
        for x in letters:
            out.append(sum(p * sum(1 for s in st if s == x) for st, p in d.items()) / n)

    record(dist)
    for _ in range(int(e["steps"])):
        new: dict = {}
        for st, p in dist.items():
            partial = {(): p}
            for node in range(n):
                moves = node_moves(st, node, c, e)
                nxt: dict = {}
                for prefix, q in partial.items():
                    for to, w in moves:
                        if w > 0:
                            key = prefix + (to,)
                            nxt[key] = nxt.get(key, 0.0) + q * w
                partial = nxt
            for st2, q in partial.items():
                new[st2] = new.get(st2, 0.0) + q
        dist = new
        record(dist)
    return out


def simulated_curve(fx, e, c, rng):
    n = fx.n
    model, infect_to, recover_to = rules(e)
    beta, gamma = e.get("beta", 0.1), e.get("gamma", 0.1)
    mu, sigma, r = e.get("mu", 0.0), e.get("sigma", 0.5), e.get("spontaneous", 0.0)
    state = np.full((RUNS, n), S)
    state[:, int(e["source"])] = I
    letters = [LETTER[x] for x in e["compartments"]]
    out = []

    def record():
        for x in letters:
            out.append(float((state == x).mean()))

    record()
    for _ in range(int(e["steps"])):
        pressure = (state == I).astype(float) @ c
        u = rng.random((RUNS, n))
        new = state.copy()
        infect = (state == S) & (u < 1 - (1 - r) * (1 - beta) ** pressure)
        new[infect] = infect_to
        new[(state == E) & (u < sigma)] = I
        if recover_to is not None:
            new[(state == I) & (u < gamma)] = recover_to
        if model == "sirs":
            new[(state == R) & (u < mu)] = S
        state = new
        record()
    return out


def gillespie(fx, e, rng):
    """Gillespie's algorithm, every run advanced by one event per pass (the
    runs are independent; each keeps its own clock). A run's state at a
    time of `at` is its state when the time falls between two events."""
    n = fx.n
    c = arcs(fx)
    model, infect_to, recover_to = rules(e)
    beta, gamma = e.get("beta", 0.1), e.get("gamma", 0.1)
    mu, sigma, r = e.get("mu", 0.0), e.get("sigma", 0.5), e.get("spontaneous", 0.0)
    t_max = float(e.get("t_max", 100.0))
    at = np.array([float(x) for x in e["at"]])
    source = int(e.get("source", -1))
    state = np.full((RUNS, n), S)
    first = rng.integers(n, size=RUNS) if source < 0 else np.full(RUNS, source)
    state[np.arange(RUNS), first] = I
    now = np.zeros(RUNS)
    alive = np.ones(RUNS, dtype=bool)
    sums = np.zeros((len(at), 2))
    recorded = np.zeros((RUNS, len(at)), dtype=bool)
    while alive.any():
        idx = np.nonzero(alive)[0]
        st = state[idx]
        pressure = (st == I).astype(float) @ c
        rate = np.where(st == S, beta * pressure + r, 0.0)
        rate += np.where(st == E, sigma, 0.0)
        if recover_to is not None:
            rate += np.where(st == I, gamma, 0.0)
        if model == "sirs":
            rate += np.where(st == R, mu, 0.0)
        total = rate.sum(axis=1)
        wait = np.full(len(idx), np.inf)
        positive = total > 0
        wait[positive] = rng.exponential(1 / total[positive])
        nxt = now[idx] + wait
        ends = ~positive | (nxt > t_max)
        # Times passed before the next event (or for good, at the end).
        due = (~recorded[idx]) & (at[None, :] < np.where(ends, np.inf, nxt)[:, None])
        if due.any():
            inf_share = (st == I).mean(axis=1)
            rec_share = (st == R).mean(axis=1)
            sums[:, 0] += (due * inf_share[:, None]).sum(axis=0)
            sums[:, 1] += (due * rec_share[:, None]).sum(axis=0)
            recorded[idx] |= due
        alive[idx[ends]] = False
        go = ~ends
        if not go.any():
            break
        rows = idx[go]
        now[rows] = nxt[go]
        cum = np.cumsum(rate[go], axis=1)
        point = rng.random(len(rows)) * total[go]
        node = np.minimum((cum <= point[:, None]).sum(axis=1), n - 1)
        old = state[rows, node]
        new = np.where(old == S, infect_to, np.where(old == E, I, np.where(
            old == I, recover_to if recover_to is not None else I, S)))
        state[rows, node] = new
    final = float((state == R).mean(axis=1).mean())
    out = []
    for j in range(len(at)):
        out += [float(sums[j, 0] / RUNS), float(sums[j, 1] / RUNS)]
    return out + [final]


def compute(fx, e, rng):
    if fx.n == 0:
        return []
    stat = e.get("stat", "curve")
    if stat == "valid":
        return [1.0, 1.0, 1.0, 1.0]
    if stat == "times":
        return gillespie(fx, e, rng)
    c = arcs(fx)
    if fx.n <= EXACT_NODES:
        return exact_curve(fx, e, c)
    return simulated_curve(fx, e, c, rng)


def main() -> None:
    spec = load_area("epidemics")
    count = 0
    for fixture in fixture_names():
        fx = load_fixture(fixture)
        for variant, v in spec.items():
            if ORACLE not in v["oracles"] or not applies(v, fx):
                continue
            rng = np.random.default_rng(20261202)
            write_values(ORACLE, fixture, variant, compute(fx, v["params"], rng))
            count += 1
    write_version(ORACLE, DEFINITION_VERSION)
    print(f"definition (epidemics): wrote {count} golden files")


if __name__ == "__main__":
    main()
