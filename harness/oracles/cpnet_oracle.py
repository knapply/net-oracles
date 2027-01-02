#!/usr/bin/env python3
# oracle-env: cpnet
# oracle-entries: cpnet
"""Core-periphery assignments from cpnet (Kojaku and Masuda 2017, 2018),
run as a black box, scored with the definition oracle's objectives.

cpnet's algorithms are heuristics, so each one gives a feasible solution,
not the optimum, and an answer must do at least as well on the entry's
objective:

- `core_periphery*_vs_cpnet`: Borgatti and Everett's (2000) discrete
  model. cpnet's BE core set (computed on the undirected, unweighted,
  loop-free network) is scored by the correlation between the observed
  values and the ideal pattern, for the link convention of the entry
  (missing | ones | zeros) and the observed values it uses (weighted or
  not). An answer's best correlation must be at least that.
- `core_periphery_minres_vs_cpnet`: the least residual sum of squares
  sum (a_ij - c_i c_j)^2 over non-negative coreness vectors. The coreness
  vectors of cpnet's continuous algorithms (MINRES, Rombach, Rossa) are
  feasible where no element is negative, and the smallest residual among
  them is written; where one of the three fails there is no bound. An answer's residual must be at most that.

cpnet's searches draw from NumPy's global generator, inside numba-compiled code (which keeps
a state of its own that only compiled code can seed) and outside it. The script seeds both before
every detect call (SEED), so a rerun returns the same core set and the same coreness vectors:
unseeded, two runs of one commit gave correlations up to 2.0 apart (relative) and residuals up to
0.32 apart.

Where the observed values do not vary (or fewer than three nodes leave every
ideal pattern constant) no core set has a correlation: the definition oracle's
value is nan and there is nothing to bound. Where only cpnet's own core set
makes the ideal pattern constant, that answer bounds nothing either. Both
cells are declined.

    ~/oracle-envs/cpnet/bin/python oracles/cpnet_oracle.py
"""

from __future__ import annotations

import importlib.metadata
import sys

import cpnet
import networkx as nx
import numba
import numpy as np

import groups_definition_oracle as defn
from tool_common import cell_of
import unit  # noqa: E402

ORACLE = "cpnet"
AREA = None
NO_VARIANCE = "the observed values do not vary: the definition has no value here, so there is nothing to bound"


SEED = 20261223

# cpnet 0.0.21 writes np.Infinity, which NumPy 2.0 removed; its Rossa ends in an AttributeError without the old name.
if not hasattr(np, "Infinity"):
    np.Infinity = np.inf


@numba.njit
def _seed_compiled(s):
    np.random.seed(s)


def seed():
    """The same draws for every detect call: numba's generator (seeded from compiled code only)
    and NumPy's global one."""
    _seed_compiled(SEED)
    np.random.seed(SEED)


def plain_graph(fx):
    g = nx.Graph()
    g.add_nodes_from(range(fx.n))
    g.add_edges_from((a, b) for a, b in zip(fx.src, fx.tgt) if a != b)
    return g


def be_core(fx):
    alg = cpnet.BE()
    seed()
    alg.detect(plain_graph(fx))
    x = alg.get_coreness()
    return np.array([x[v] >= 0.5 for v in range(fx.n)])


def correlation(fx, core, links, weighted):
    a, mask = defn.value_matrix(fx, weighted)
    if fx.n < 3 or defn.same_throughout(a[mask]):
        raise unit.Refused(NO_VARIANCE)
    both = np.outer(core, core)
    neither = np.outer(~core, ~core)
    if links == "missing":
        keep = mask & (both | neither)
        d = both[keep].astype(float)
    elif links == "ones":
        keep = mask
        d = (~neither)[keep].astype(float)
    else:
        keep = mask
        d = both[keep].astype(float)
    x = a[keep]
    if len(x) < 2 or defn.same_throughout(x) or defn.same_throughout(d):
        raise unit.Refused("the ideal pattern of cpnet's core set is constant: it scores no correlation, so it bounds nothing")
    return float(np.corrcoef(x, d)[0, 1])


def coreness_vectors(fx):
    g = plain_graph(fx)
    out = []
    for name in ("MINRES", "Rombach", "Rossa"):
        cls = getattr(cpnet, name, None)
        if cls is None:
            continue
        try:
            alg = cls()
            seed()
            alg.detect(g)
            x = alg.get_coreness()
            c = np.array([float(x[v]) for v in range(fx.n)])
        except Exception as exc:
            # The bound is the best of all three: passed over, a failure would loosen it and nobody would know. Rossa
            # failed on every network that way (np.Infinity) until 25 December 2026.
            raise unit.Refused(f"cpnet.{name}: {type(exc).__name__}: {exc}") from exc
        if np.all(np.isfinite(c)) and np.all(c >= 0):       # the entry bounds coreness vectors without a negative element
            out.append(c)
    return out


def residual(fx, c, weighted):
    a, mask = defn.value_matrix(fx, weighted)
    r = a[mask] - np.outer(c, c)[mask]
    return float(r @ r)


def compute(variant: str, spec: dict, fx):
    e = spec["params"]
    weighted = bool(e.get("weighted", False))
    if fx.n < 2:
        raise unit.Refused(NO_VARIANCE)
    if e["fn"] == "core_periphery":
        if not any(a != b for a, b in zip(fx.src, fx.tgt)):
            raise unit.Refused(NO_VARIANCE)
        return [correlation(fx, be_core(fx), e.get("links", "missing"), weighted)]
    a, mask = defn.value_matrix(fx, weighted)
    if defn.same_throughout(a[mask]):
        raise unit.Refused(NO_VARIANCE)
    best = [residual(fx, c, weighted) for c in coreness_vectors(fx)]
    if not best:
        raise unit.Refused("none of cpnet's coreness vectors is free of negative elements: they bound nothing")
    return [min(best)]


def version() -> str:
    return f"cpnet {importlib.metadata.version('cpnet')}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
