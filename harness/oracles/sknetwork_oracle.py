#!/usr/bin/env python3
# oracle-env: sknetwork
# oracle-entries: sknetwork
"""Golden values from scikit-network (Bonald et al. 2020), whose measures
are written as sparse-matrix computations on the adjacency matrix.

The adjacency matrix is built from the fixture with parallel edges summed
(rows are sources). An undirected self-loop is 2 on the diagonal, as
scikit-network's own from_edge_list builds it (the matrix plus its transpose),
except where the entry says that a loop counts once (`loops: once`). Calls
are recorded in the manifest's `call` entries.

    ~/oracle-envs/sknetwork/bin/python oracles/sknetwork_oracle.py
"""

from __future__ import annotations

import sys
import numpy as np
import sknetwork
from scipy import sparse
from sknetwork.clustering import get_modularity
from sknetwork.path import get_distances
import sknetwork.ranking as ranking
from sknetwork.linalg import LanczosSVD, get_laplacian, normalize
from sknetwork.ranking import HITS, PageRank
from sknetwork.topology import color_weisfeiler_lehman, get_connected_components, get_core_decomposition

from tool_common import adjacency, cell_of, node_rule
import unit  # noqa: E402
from common import NA  # noqa: E402  (no value: written NA)
from fiedler_common import fiedler_edges, fiedler_sign  # noqa: E402

ORACLE = "sknetwork"
AREA = None


class PinnedStart(LanczosSVD):
    """scikit-network's default HITS solver with its start vector pinned to ones. HITS() calls
    LanczosSVD.fit without a start vector, and scipy's svds then draws one from fresh OS entropy
    (rng=None), so every call started elsewhere: on a graph whose leading singular value is
    repeated the returned vector moved from run to run (update runs 50505496089 and 50596091596),
    and on real_small_go_slim, where it is unique, 85 calls in 300 returned a wrong vector (measured
    locally, scikit-network 0.33). With the start pinned the solver is deterministic for a given
    sequence of calls. The sign rule of HITS.fit is the tool's own and is kept (findings.md, F120)."""

    def fit(self, matrix, n_components, init_vector=None):
        return super().fit(matrix, n_components, init_vector=np.ones(min(matrix.shape)))


_HITS: list = [None, None, None]     # the fixture, the reading of A and the scores of the last fit


def hits_scores(fx, *, weighted: bool):
    """(hubs, authorities) of the fixture from one fit, kept for the entry of the other vector: where
    the leading singular value is repeated, two fits may return vectors of two different solutions
    (the solver keeps state between calls, so the second fit on a star starts elsewhere), and hubs of
    one with authorities of the other are no answer (runner/hits_spectrum.py pair_check)."""
    if _HITS[0] is not fx or _HITS[1] != weighted:
        h = HITS(solver=PinnedStart())
        h.fit(matrix(fx, weighted=weighted))
        _HITS[:] = [fx, weighted, (h.scores_row_, h.scores_col_)]
    return _HITS[2]


def matrix(fx, *, weighted=False, loops="once", simple=False):
    return sparse.csr_matrix(np.array(adjacency(fx, weighted=weighted, loops=loops,
                                                simple=simple), dtype=float))


def loops_of(e: dict) -> str:
    """How the entry counts an undirected loop: twice in the degree unless its params say once."""
    return e.get("loops", "twice")


def spectral_pairs(e: dict, fx):
    """graph_eigenvectors' normalized-Laplacian pairs 2 and 3 from
    Spectral (random-walk decomposition, no regularization, no row
    normalization): the eigenvalues are 1 minus its eigenvalues_, the
    eigenvectors its embedding times sqrt(degree), scaled to length 1 and
    signed by their largest entry (the sign rule of graph_eigenvectors)."""
    from sknetwork.embedding import Spectral
    n = fx.n
    a = matrix(fx, weighted=bool(e.get("weighted")))
    d = np.asarray(a.sum(axis=1)).ravel()
    if n < 3 or (d == 0).any():
        raise unit.Declined("fewer than three nodes, or one without ties")
    k = int(e.get("count", 3)) - int(e.get("skip", 0))
    s = Spectral(n_components=k, regularization=0, normalized=False)
    emb = s.fit_transform(a)
    values = [float(1 - x) for x in s.eigenvalues_]
    # Simplicity from the whole spectrum of the normalized Laplacian.
    h = 1 / np.sqrt(d)
    dense = np.eye(n) - h[:, None] * a.toarray() * h[None, :]
    spectrum = np.linalg.eigvalsh(dense)
    tol = 1e-8 * max(1.0, float(np.abs(dense).sum(axis=1).max()))
    simple = [0 if sum(abs(spectrum - x) <= tol) > 1 else 1 for x in values]
    out = values + [float(f) for f in simple]
    for j in range(k):
        if not simple[j]:
            out += [NA] * n
            continue
        v = emb[:, j] * np.sqrt(d)
        v = v / np.linalg.norm(v)
        largest = np.abs(v).max()
        first = int(np.nonzero(np.abs(v) >= largest * (1 - 1e-6))[0][0])
        out += [float(x) for x in (-v if v[first] < 0 else v)]
    return out


def fiedler_vector(fx, weighted):
    """gm_fiedler's vector of the normalized Laplacian: the first dimension of Spectral (random-walk
    decomposition, no regularization) times sqrt(degree). NA on a network that is not connected
    (get_connected_components) or whose second eigenvalue is repeated."""
    from sknetwork.embedding import Spectral
    from sknetwork.topology import get_connected_components
    if fx.n < 3:
        raise unit.Declined("fewer than three nodes")
    a = np.zeros((fx.n, fx.n))
    edges = fiedler_edges(fx, weighted)
    if not edges:
        return [NA]                         # the tool refuses a matrix of zeros
    for i, j, w in edges:
        a[i, j] = a[j, i] = w
    s = sparse.csr_matrix(a)
    if len(set(get_connected_components(s))) > 1:
        return [NA]
    d = a.sum(axis=1)
    h = 1 / np.sqrt(d)
    spectrum = np.linalg.eigvalsh(np.eye(fx.n) - h[:, None] * a * h[None, :])
    if spectrum[2] - spectrum[1] <= 1e-8 * max(1.0, abs(spectrum[2])):
        return [NA]
    emb = Spectral(n_components=1, regularization=0, normalized=False).fit_transform(s)
    return fiedler_sign(emb[:, 0] * np.sqrt(d))


def compute(variant: str, spec: dict, fx):
    e = spec["params"]
    fn = e["fn"]
    n = fx.n
    wt = bool(e.get("weighted"))
    if n == 0:
        raise unit.Declined("no nodes")
    if fn == "gm_fiedler":
        return fiedler_vector(fx, wt) if e.get("output") == "vector" and e.get("normalized") else None
    if fn == "wl_subgraph" and e.get("output") == "classes":
        a = matrix(fx, simple=True, loops="ignore")
        a = sparse.csr_matrix(a.maximum(a.T))
        rounds = []
        for k in range(1, int(e["iterations"]) + 1):
            seen: dict = {}
            rounds.append([float(seen.setdefault(int(c), len(seen))) for c in color_weisfeiler_lehman(a, max_iter=k)])
        return list(zip(*rounds))
    if fn == "matrix_operators" and e["kind"] == "transition":
        # rows divided by their sums; a row of zeros is left as it is
        return [float(x) for x in normalize(matrix(fx, weighted=wt), p=1).toarray().ravel()]
    if fn == "matrix_operators" and e["kind"] == "signless_laplacian":
        # L = D - A from the tool, D its row sums: L + 2A = D + A
        a = matrix(fx, weighted=wt)
        return [float(x) for x in (get_laplacian(a) + 2 * a).toarray().ravel()]
    if fn == "graph_eigenvectors":
        return spectral_pairs(e, fx)
    if fn == "pagerank" and e.get("directed", True) \
            and not e.get("dangling"):
        a = matrix(fx, weighted=wt, loops=loops_of(e))
        pr = PageRank(damping_factor=e["damping"], solver="piteration", n_iter=100000,
                      tol=1e-15)
        kwargs = {}
        if e.get("personalization"):
            w = np.array(node_rule(e["personalization"], n))
            kwargs["weights"] = w / w.sum()
        return [float(x) for x in pr.fit_predict(a, **kwargs)]
    if fn == "hits" and e.get("scale") == "sum":
        x = hits_scores(fx, weighted=wt)[0 if e["which"] == "hubs" else 1]
        x = np.asarray(x, dtype=float)      # x / its sum: the solver leaves the sign of the whole vector open
        return [float(v) for v in x / x.sum()]
    if fn == "closeness" and not wt and e.get("mode") == "out" \
            and e.get("unreachable") == "ignore" and e.get("normalized"):
        a = matrix(fx, simple=True, loops="ignore")
        return [float(v) for v in ranking.Closeness(method="exact").fit_predict(a)]
    if fn == "modularity" and e.get("partition") == "blocks3":
        a = matrix(fx, weighted=wt, loops=loops_of(e))
        labels = np.array(node_rule("blocks3", n), dtype=int)
        return [float(get_modularity(a, labels, resolution=e.get("resolution", 1.0)))]
    if fn == "coreness" and e["mode"] == "all":
        a = matrix(fx)
        return [float(v) for v in get_core_decomposition(a)]
    if fn == "components":
        a = matrix(fx)
        kind = "strong" if fx.directed and e["kind"] == "strong" else "weak"
        lab = get_connected_components(a, connection=kind)
        first: dict = {}
        for v, c in enumerate(lab):
            first.setdefault(int(c), v)
        return [float(first[int(c)]) for c in lab]
    if fn == "distances" and not wt and e["mode"] in ("out", "all"):
        a = matrix(fx, simple=True, loops="ignore")
        if e["mode"] == "all":
            a = a.maximum(a.T)
        out = []
        for s_ in range(n):
            d = np.asarray(get_distances(a, source=s_), dtype=float)
            out.append(tuple(float("inf") if x < 0 else float(x) for x in d))
        return out
    return None


def version() -> str:
    # the installed distribution's version: scikit-network 0.33.5 still reports __version__ 0.33.0,
    # so the module attribute named a version no lock installs (scripts/version_lock.py)
    from importlib.metadata import version as dist_version
    return f"scikit-network {dist_version('scikit-network')}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
