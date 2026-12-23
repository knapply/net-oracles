#!/usr/bin/env python3
# oracle-env: graph-tool
# oracle-entries: graphtool
"""Golden values from graph-tool (Peixoto 2014, `peixoto2014graphtool`), the
reference implementation of the nonparametric stochastic block model
(`peixoto2017nonparametric`), run as a black box for the description length
of a partition and the change of it under a node move
(manifest/sbm.yaml, variants with a `graphtool` oracle).

    $NETORACLES_ORACLE_ENVS/graph-tool/bin/python oracles/graphtool_oracle.py

Runs on the heavy runner pool (graph-tool installs only through conda). Every
fixture is read as a multigraph (weights ignored, parallel edges kept) with
the partitions of derived/models.py. The pieces come from
state.entropy() with its terms switched on one at a time, in nats: the
adjacency term, the partition prior, the edge-count prior, and (degree
corrected) the degree prior with the uniform kind, which is the candidate's.
A move's change is the entropy of the state after the move minus before,
each built afresh from the partition.

Fits (manifest/models_fit.yaml, `sbm_fit` entries): the least description
length over FIT_RUNS seeded runs of minimize_blockmodel_dl, each refined by
greedy sweeps (fit_length). On the `*_optimum` entries, run only on the
fixtures their `only_on` lists, this is a second source for the exhaustive
minimum over every partition: graph-tool's own search and entropy against
the definition oracle's enumeration and formulas.

Posteriors (`sbm_sample_posterior` entries, on the fixtures their `only_on`
lists): the exact posterior over every partition with graph-tool's
description length of each (posterior), a second source for the definition
oracle's enumeration with its own formulas.

Epidemics (manifest/epidemics.yaml, discrete entries): the
SIState, SISState, SIRState and SIRSState processes from the entry's
source node, iterate_sync() once per step, the mean share of nodes in each
compartment over EPIDEMIC_RUNS runs (states S = 0, I = 1, R = 2); SEIR is
SIRState with exposed = True and epsilon = sigma, its exposed share the
nodes in none of S, I and R.
"""

from __future__ import annotations

import sys
import graph_tool.all as gt

from tool_common import cell_of  # noqa: I001  (puts the harness on the path)
import unit  # noqa: E402
from derived.models import blocks, move_target  # noqa: E402

ORACLE = "graphtool"
AREA = None


def compact(labels):
    ids = {}
    return [ids.setdefault(x, len(ids)) for x in labels]


def pieces(fx, labels, dc):
    g = gt.Graph(directed=fx.directed)
    g.add_vertex(fx.n)
    g.add_edge_list(list(zip(fx.src, fx.tgt)))
    b = g.new_vp("int", vals=compact(labels))
    st = gt.BlockState(g, b=b, deg_corr=dc)
    off = dict(adjacency=False, dl=True, partition_dl=False, degree_dl=False, edges_dl=False)
    total = st.entropy(degree_dl_kind="uniform")
    adj = st.entropy(adjacency=True, dl=False)
    part = st.entropy(**{**off, "partition_dl": True})
    edges = st.entropy(**{**off, "edges_dl": True})
    deg = st.entropy(**{**off, "degree_dl": True, "degree_dl_kind": "uniform"}) if dc else 0.0
    return [total, adj, part, edges, deg]


FIT_RUNS = 10


def fit_length(fx, dc):
    """The least description length (uniform degree prior, as the candidate's)
    over FIT_RUNS seeded runs of graph-tool's agglomerative minimization,
    each refined by greedy sweeps under the same entropy."""
    import numpy as np
    g = gt.Graph(directed=fx.directed)
    g.add_vertex(fx.n)
    g.add_edge_list(list(zip(fx.src, fx.tgt)))
    ea = dict(degree_dl_kind="uniform")
    best = None
    for run_id in range(FIT_RUNS):
        gt.seed_rng(1000 + run_id)
        gt.openmp_set_num_threads(1)
        found = gt.minimize_blockmodel_dl(g, state_args=dict(deg_corr=dc))
        st = gt.BlockState(g, b=found.get_blocks(), deg_corr=dc)
        prev = st.entropy(**ea)
        for _ in range(100):
            st.mcmc_sweep(beta=np.inf, niter=5, entropy_args=ea)
            now = st.entropy(**ea)
            if prev - now < 1e-9:
                break
            prev = now
        best = min(best, min(prev, now)) if best is not None else min(prev, now)
    return best


POSTERIOR_SEED = 20261223
POSTERIOR_CHAINS = 10000   # independent chains, one draw each
POSTERIOR_SWEEPS = 200     # sweeps of a chain before its draw


def posterior(fx, dc, beta):
    """graph-tool's own sampler, nothing enumerated or weighed here: POSTERIOR_CHAINS independent
    chains, chain c seeded with gt.seed_rng(POSTERIOR_SEED + c) and started from the partition into
    singletons, each run for POSTERIOR_SWEEPS sweeps of BlockState.multiflip_mcmc_sweep(beta,
    entropy_args = dict(degree_dl_kind = "uniform")); the partition it then holds is one draw. The
    share of the draws in which nodes i and j share a block (i < j, row-major), then the share
    with b blocks, b = 1..n: each a count of independent draws over POSTERIOR_CHAINS, so each is
    binomial around the probability the tool's sampler realizes."""
    import numpy as np
    g = gt.Graph(directed=fx.directed)
    g.add_vertex(fx.n)
    g.add_edge_list(list(zip(fx.src, fx.tgt)))
    gt.openmp_set_num_threads(1)
    ea = dict(degree_dl_kind="uniform")
    n = fx.n
    co = np.zeros((n, n))
    nblocks = np.zeros(n + 1)
    for c in range(POSTERIOR_CHAINS):
        gt.seed_rng(POSTERIOR_SEED + c)
        st = gt.BlockState(g, b=g.new_vp("int", vals=list(range(n))), deg_corr=dc)
        st.multiflip_mcmc_sweep(beta=beta, niter=POSTERIOR_SWEEPS, entropy_args=ea)
        b = np.array(st.b.a[:n])
        co += b[:, None] == b[None, :]
        nblocks[len(np.unique(b))] += 1
    iu = np.triu_indices(n, 1)
    return [float(x) for x in co[iu] / POSTERIOR_CHAINS] + [float(x) for x in nblocks[1:] / POSTERIOR_CHAINS]


def long_chain(fx, dc, beta, sweep):
    """Exploratory (removed with the run): one long chain of either sampler, printed."""
    import numpy as np
    g = gt.Graph(directed=fx.directed)
    g.add_vertex(fx.n)
    g.add_edge_list(list(zip(fx.src, fx.tgt)))
    gt.seed_rng(POSTERIOR_SEED)
    gt.openmp_set_num_threads(1)
    st = gt.BlockState(g, b=g.new_vp("int", vals=list(range(fx.n))), deg_corr=dc)
    ea = dict(degree_dl_kind="uniform")
    step = getattr(st, sweep)
    step(beta=beta, niter=2000, entropy_args=ea)
    n, draws = fx.n, 20000
    nblocks = np.zeros(n + 1)
    trace = []
    for _ in range(draws):
        step(beta=beta, niter=10, entropy_args=ea)
        b = np.array(st.b.a[:n])
        k = len(np.unique(b))
        nblocks[k] += 1
        trace.append(float(b[0] == b[1]))
    t = np.array(trace)
    se = t.reshape(50, -1).mean(axis=1).std(ddof=1) / 50 ** 0.5
    print(f"sampler {fx.name} dc={dc} beta={beta} {sweep}: P(0,1 share) {t.mean():.4f} (batch se {se:.4f}); "
          "P(B = 1..4) " + " ".join(f"{x:.4f}" for x in (nblocks[1:5] / draws)), file=sys.stderr, flush=True)


EPIDEMIC_RUNS = 10000


def epidemic_curve(e, fx):
    import numpy as np
    model = e["model"]
    if e.get("time", "discrete") != "discrete" or model not in ("si", "sis", "sir", "sirs", "seir"):
        return None
    g = gt.Graph(directed=fx.directed)
    g.add_vertex(fx.n)
    g.add_edge_list(list(zip(fx.src, fx.tgt)))
    gt.seed_rng(20261202)
    np.random.seed(20261202)
    code = {"S": 0, "I": 1, "R": 2, "E": None}
    letters = [code[x] for x in e["compartments"]]
    steps = int(e["steps"])
    sums = np.zeros((steps + 1, len(letters)))
    args = {"beta": e.get("beta", 0.1), "r": e.get("spontaneous", 0.0)}
    if model != "si":
        args["gamma"] = e.get("gamma", 0.1)
    if model == "sirs":
        args["mu"] = e.get("mu", 0.0)
    if model == "seir":
        # SIRState with exposed = True: an infection moves S to the exposed state, which
        # moves on to I with probability epsilon per step (the entry's sigma)
        args.update(exposed=True, epsilon=e.get("sigma", 0.5))
    kind = {"si": gt.SIState, "sis": gt.SISState, "sir": gt.SIRState, "sirs": gt.SIRSState,
            "seir": gt.SIRState}[model]
    for _ in range(EPIDEMIC_RUNS):
        s = g.new_vp("int32_t")
        s.a[int(e["source"])] = 1
        state = kind(g, s=s, **args)
        for t in range(steps + 1):
            a = state.get_state().a
            # E: every state other than S, I and R (its code is not read)
            share = {x: float((a == x).mean()) for x in (0, 1, 2)}
            for j, x in enumerate(letters):
                sums[t, j] += share[x] if x is not None else 1.0 - sum(share.values())
            if t < steps:
                state.iterate_sync()
    return [float(x) for x in (sums / EPIDEMIC_RUNS).ravel()]


def compute(variant, spec, fx):
    e = spec["params"]
    only = spec["oracles"][ORACLE].get("only_on")
    if only is not None and fx.name not in only:
        return None
    if e["fn"] == "epidemic_simulate":
        return epidemic_curve(e, fx)
    if fx.n < 2 or not fx.src:
        return None
    if e["fn"] == "sbm_fit":
        return [fit_length(fx, e.get("degree_corrected", False))]
    if e["fn"] == "sbm_sample_posterior":
        dc, beta = e.get("degree_corrected", False), float(e.get("beta", 1.0))
        for sweep in ("mcmc_sweep", "multiflip_mcmc_sweep"):       # exploratory, removed with the run
            long_chain(fx, dc, beta, sweep)
        out = posterior(fx, dc, beta)
        print(f"chains {fx.name} dc={dc} beta={beta}: P(0,1 share) {out[0]:.4f}; P(B = 1..4) "
              + " ".join(f"{x:.4f}" for x in out[-fx.n:][:4]), file=sys.stderr, flush=True)
        return out
    k, dc = e["blocks"], e.get("degree_corrected", False)
    labels = blocks(fx.n, k)
    if e["fn"] == "sbm_description_length":
        return pieces(fx, labels, dc)
    moved = list(labels)
    moved[0] = move_target(labels, k)
    return [pieces(fx, moved, dc)[0] - pieces(fx, labels, dc)[0]]


def version() -> str:
    # exploratory: the tool's own documentation of what its sampler draws from (removed with the run)
    for f in (gt.BlockState.mcmc_sweep, gt.BlockState.multiflip_mcmc_sweep, gt.BlockState.entropy,
              gt.mcmc_equilibrate, gt.PartitionModeState):
        print(f"==== documentation: {getattr(f, '__qualname__', f)}\n{f.__doc__}", file=sys.stderr, flush=True)
    return f"graph-tool {gt.__version__}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
