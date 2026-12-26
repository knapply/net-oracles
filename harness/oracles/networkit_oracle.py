#!/usr/bin/env python3
# oracle-env: networkit
# oracle-entries: networkit
"""Golden values from NetworKit (Staudt, Sazonovs, and Meyerhenke 2016),
an independent C++ implementation. Only exact algorithms are used.

The fixture is loaded edge by edge into a NetworKit graph (parallel edges
and self-loops kept, edge ids in fixture order); a measure NetworKit
rejects on some input writes nothing for it, and the manifest records why.
Directed in-mode measures run on the reversed graph. Calls are written in
the manifest's `call` for each measure.

    ~/oracle-envs/networkit/bin/python oracles/networkit_oracle.py
"""

from __future__ import annotations

import math
import sys

import networkit as nk
import numpy as np
import scipy.stats

from tool_common import (adjacency, groups_of, has_loops, negative_cycle, node_rule, cell_of,
                         simple_edges, weights)
import unit  # noqa: E402
from common import NA  # noqa: E402  (no value: written NA)
from fiedler_common import fiedler_edges, fiedler_sign  # noqa: E402

ORACLE = "networkit"
AREA = None
nk.engineering.setNumberOfThreads(1)


def build(fx, *, weighted=False, reverse=False, edges=None, directed=None):
    directed = fx.directed if directed is None else directed
    g = nk.Graph(fx.n, weighted=weighted, directed=directed)
    if edges is None:
        edges = list(zip(fx.src, fx.tgt, weights(fx)))
    for a, b, w in edges:
        if reverse:
            a, b = b, a
        if weighted:
            g.addEdge(a, b, w)
        else:
            g.addEdge(a, b)
    g.indexEdges()
    return g


def scores(algo):
    algo.run()
    return [float(x) for x in algo.scores()]


def distribute_sinks():
    """The enum member that spreads a dangling node's rank, whatever the
    release names it."""
    sh = nk.centrality.SinkHandling
    for name in dir(sh):
        if name.replace("_", "").lower() == "distributesinks":
            return getattr(sh, name)
    raise RuntimeError("no SinkHandling member distributes sinks: " + ", ".join(dir(sh)))


def lambda_max(a) -> float:
    return float(max(abs(np.linalg.eigvals(np.array(a)))))


GAP = 1e-8
SIGN_TIE = 1e-6


def signed(v) -> list[float]:
    """Unit length, the entry of largest magnitude (the first within a
    relative 1e-6 of it) positive: the sign rule of graph_eigenvectors."""
    v = np.asarray(v, dtype=float).real
    v = v / np.linalg.norm(v)
    largest = np.abs(v).max()
    first = int(np.nonzero(np.abs(v) >= largest * (1 - SIGN_TIE))[0][0])
    return [float(x) for x in (-v if v[first] < 0 else v)]


def signless_entries(fx) -> dict:
    """The entries of D + A on and above the diagonal, as the edges of a weighted network: the number of edges of
    each pair, and at each node its degree, a self-loop counted once there and once as its entry of A."""
    out: dict = {}
    for a, b in zip(fx.src, fx.tgt):
        for pair in {(min(a, b), max(a, b)), (a, a), (b, b)}:
            out[pair] = out.get(pair, 0.0) + (2.0 if a == b else 1.0)
    return out


def eigenpairs(e: dict, fx):
    """graph_eigenvectors through algebraic.adjacencyEigenvectors and
    laplacianEigenvectors, in the encoding of the eigenvectors manifest.
    Simplicity is judged from the full spectrum of NetworKit's own matrix."""
    kind, end = e["kind"], e.get("end", "smallest")
    n = fx.n
    if kind not in ("adjacency", "laplacian", "signless_laplacian"):
        return None
    if n == 0:
        raise unit.Declined("no nodes")
    count = min(int(e.get("count", 2)), n)
    if kind == "signless_laplacian":
        g = nk.Graph(n, weighted=True)
        for (a, b), w in sorted(signless_entries(fx).items()):
            g.addEdge(a, b, w)
    else:
        g = build(fx, weighted=bool(e.get("weighted")))
    reverse = end == "smallest"
    if kind != "laplacian":
        vals, vecs = nk.algebraic.adjacencyEigenvectors(g, cutoff=count - 1, reverse=reverse)
        full = nk.algebraic.adjacencyMatrix(g).toarray()
    else:
        vals, vecs = nk.algebraic.laplacianEigenvectors(g, cutoff=count - 1, reverse=reverse)
        full = nk.algebraic.laplacianMatrix(g)
        full = full.toarray() if hasattr(full, "toarray") else np.asarray(full)
    pairs = sorted(zip([float(x) for x in vals], range(len(vals))))
    if not reverse:
        pairs = pairs[::-1]
    pairs = pairs[:count]
    spectrum = np.linalg.eigvalsh(full)
    tol = GAP * max(1.0, float(np.abs(full).sum(axis=1).max()))
    values = [p[0] for p in pairs]
    simple = [0 if sum(abs(spectrum - x) <= tol) > 1 else 1 for x in values]
    out = values + [float(x) for x in simple]
    for (value, index), flag in zip(pairs, simple):
        out += signed(vecs[index]) if flag else [NA] * n
    return out


def fiedler_vector(fx, weighted):
    """gm_fiedler's vector: the second of laplacianEigenvectors(cutoff = 1, reverse = True), NA on a
    network that is not connected (NetworKit's components) or whose second eigenvalue is
    repeated in the spectrum of NetworKit's own matrix."""
    edges = fiedler_edges(fx, weighted)
    g = build(fx, weighted=True, edges=[e for e in edges if e[2] > 0], directed=False)
    parts = nk.components.ConnectedComponents(g)
    parts.run()
    if fx.n < 3:
        return None
    if parts.numberOfComponents() > 1:
        return [NA]
    vals, vecs = nk.algebraic.laplacianEigenvectors(g, cutoff=1, reverse=True)
    full = nk.algebraic.laplacianMatrix(g)
    spectrum = np.linalg.eigvalsh(full.toarray() if hasattr(full, "toarray") else np.asarray(full))
    if spectrum[2] - spectrum[1] <= GAP * max(1.0, abs(spectrum[2])):
        return [NA]
    second = int(np.argsort(np.asarray(vals, dtype=float))[1])
    return fiedler_sign(vecs[second])


def group_closeness_greedy(fx):
    """NetworKit's greedy group closeness maximizer (GroupCloseness, Bergamini et al. 2018) on
    the simple undirected reading of the graph, k = min(3, n - 1), in the order it adds the
    nodes; nothing on a graph that is not connected or has fewer than two nodes."""
    n = fx.n
    if n < 2:
        raise unit.Declined("fewer than two nodes")
    g = build(fx, edges=sorted({(min(a, b), max(a, b), 1.0) for a, b in zip(fx.src, fx.tgt) if a != b}),
              directed=False)
    cc = nk.components.ConnectedComponents(g)
    cc.run()
    if cc.numberOfComponents() != 1:
        raise unit.Declined("NetworKit's group closeness needs a connected graph")
    gc = nk.centrality.GroupCloseness(g, k=min(3, n - 1))
    gc.run()
    return [float(v) for v in gc.groupMaxCloseness()]


def degree_distribution(fx, e):
    """The degrees from NetworKit (DegreeCentrality, in and out added for the total degree; without directions
    Graph.weightedDegree on unit weights, which counts a self-loop twice when asked to), their mean, population
    variance, least and largest from scipy.stats.describe, their Gini coefficient from networkit.stats.gini."""
    kept = [(a, b, 1.0) for a, b in zip(fx.src, fx.tgt) if e.get("loops", True) or a != b]
    g = build(fx, edges=kept)
    mode = e.get("mode", "all")
    sides = [True] if not fx.directed or mode == "out" else [False] if mode == "in" else [True, False]
    if fx.directed:
        parts = [scores(nk.centrality.DegreeCentrality(g, outDeg=out, ignoreSelfLoops=False)) for out in sides]
    else:       # DegreeCentrality counts a loop once
        parts = [[g.weightedDegree(v, countSelfLoopsTwice=True) for v in range(fx.n)]]
    deg = [int(sum(x)) for x in zip(*parts)]
    d = scipy.stats.describe(deg, ddof=0)
    gini = nk.stats.gini(deg) if any(deg) else math.nan       # all degrees 0: 0 / 0
    return ([float(deg.count(x)) for x in range(max(deg) + 1)]
            + [float(d.mean), float(d.variance), float(d.minmax[0]), float(d.minmax[1]), float(gini)])


def compute(variant: str, spec: dict, fx):
    e = spec["params"]
    fn = e["fn"]
    n = fx.n
    wt = bool(e.get("weighted"))
    pairs = [(a, b) if fx.directed or a <= b else (b, a) for a, b in zip(fx.src, fx.tgt)]
    messy = len(set(pairs)) < len(pairs) or any(a == b for a, b in pairs)
    # An input a measure below returns nothing for is declared by its tag in the manifest
    # (undefined_when) with the reason: NetworKit refuses it, its search does not end, or it has no
    # such option. Where NetworKit gives another value than the definition, that value is written.
    if fn == "degree_distribution":
        return degree_distribution(fx, e) if fx.n else None
    if fn == "group_closeness" and e.get("stat") == "nodes":
        return group_closeness_greedy(fx)
    if fn == "graph_eigenvectors":
        return eigenpairs(e, fx)
    if fn == "gm_fiedler":
        return fiedler_vector(fx, wt) if e.get("output") == "vector" and not e.get("normalized") else None
    if fn == "weighted_backbone":
        if e.get("model", "disparity") != "disparity" or e.get("stat", "pvalues") != "pvalues":
            return None
        g = build(fx, weighted=True)
        attribute = [0.0] * g.upperEdgeIdBound()
        for a, b, w in zip(fx.src, fx.tgt, weights(fx)):
            attribute[g.edgeId(a, b)] = w
        score = nk.sparsification.MultiscaleScore(g, attribute)
        score.run()
        values = score.scores()
        return [1.0 - float(values[g.edgeId(a, b)]) for a, b in zip(fx.src, fx.tgt)]
    if fn == "edge_betweenness" and messy:
        raise unit.Declined("edge ids are ambiguous with parallel edges or loops")
    if fn in ("betweenness", "edge_betweenness", "eigenvector", "katz") and n == 0:
        raise unit.Declined("no nodes")  # NetworKit stops the process ("node not in the graph")
    if fn == "degree":
        g = build(fx)
        mode = e["mode"]
        if not e.get("loops", True):
            g.removeSelfLoops()
        if mode == "out":
            return [g.degreeOut(v) for v in range(n)]
        if mode == "in":
            return [g.degreeIn(v) for v in range(n)]
        if fx.directed:
            return [g.degreeIn(v) + g.degreeOut(v) for v in range(n)]
        # G.degree counts a self-loop once; weightedDegree with countSelfLoopsTwice on the
        # unweighted graph is the degree with a loop counted at both of its ends.
        return [g.weightedDegree(v, True) for v in range(n)]
    if fn == "strength":
        g = build(fx, weighted=True)
        if fx.directed:
            return [g.weightedDegree(v) + g.weightedDegreeIn(v) for v in range(n)]
        return [g.weightedDegree(v, True) for v in range(n)]
    if fn == "betweenness" and not e.get("weights_as"):
        g = build(fx, weighted=wt)
        b = scores(nk.centrality.Betweenness(g, normalized=e["normalized"]))
        # NetworKit counts both orderings of an undirected pair.
        return b if e["normalized"] or fx.directed else [x / 2 for x in b]
    if fn == "edge_betweenness" and not e.get("weights_as") and not e.get("normalized"):
        g = build(fx, weighted=wt)
        b = nk.centrality.Betweenness(g, normalized=False, computeEdgeCentrality=True)
        b.run()
        es = [float(x) for x in b.edgeScores()]
        # Scores are indexed by NetworKit's own edge ids, which follow its
        # adjacency order and not the insertion order: look each input edge
        # up. An undirected pair is counted from both ends (twice).
        out = [es[g.edgeId(a, b2)] for a, b2 in zip(fx.src, fx.tgt)]
        return out if fx.directed else [x / 2 for x in out]
    if fn in ("closeness", "harmonic"):
        if e.get("weights_as") or e.get("simple") or e.get("symmetrize"):
            return None
        mode = e.get("mode", "out")
        if fx.directed and mode == "all":
            g = build(fx, weighted=wt, directed=False)
        else:
            g = build(fx, weighted=wt, reverse=fx.directed and mode == "in")
        if fn == "harmonic":
            return scores(nk.centrality.HarmonicCloseness(g, normalized=e["normalized"]))
        unreach = e.get("unreachable")
        if unreach == "wasserman_faust":
            variant_ = nk.centrality.ClosenessVariant.GENERALIZED
        elif unreach == "ignore":
            variant_ = nk.centrality.ClosenessVariant.STANDARD
        else:
            return None
        # NetworKit 11 returns the normalized value, (n - 1) / sum of distances,
        # whatever `normalized` says; the unnormalized one is that over n - 1.
        c = scores(nk.centrality.Closeness(g, True, variant_))
        if unreach == "ignore" and not e["normalized"]:
            if n < 2:
                raise unit.Declined("fewer than two nodes")  # its 0 cannot be divided by n - 1 = 0
            c = [x / (n - 1) for x in c]
        return c
    if fn == "eigenvector":
        if e.get("simple") or e.get("symmetrize") or e.get("mode", "in") not in ("in", "all"):
            return None
        directed = fx.directed and e.get("mode", "in") == "in"
        if directed:
            return None  # the iteration need not end: arcs 0 -> 1 of weight 5 and 1 -> 0 of 3
        g = build(fx, weighted=wt, directed=False)
        x = scores(nk.centrality.EigenvectorCentrality(g, tol=1e-9))  # its default
        if sum(x) < 0:
            x = [-v for v in x]     # an eigenvector's sign is free: the one whose entries sum to >= 0
        top = max(x, default=0.0) if e.get("scale") == "max" else math.sqrt(sum(v * v for v in x))
        return [v / top for v in x] if top else x
    if fn == "pagerank":
        if e.get("personalization") or e.get("directed") is False:
            return None
        # DISTRIBUTE_SINKS does nothing on an undirected graph: the rank of a node without edges
        # is lost there and the scores do not sum to 1 (F068). The value is NetworKit's own.
        g = build(fx, weighted=wt)
        pr = nk.centrality.PageRank(g, damp=e.get("damping", 0.85), tol=1e-15,
                                    normalized=False,
                                    distributeSinks=distribute_sinks())
        pr.maxIterations = 100000
        return scores(pr)
    if fn == "katz":
        if e.get("mode", "in") != "in" or e.get("beta"):
            return None
        a = adjacency(fx, weighted=wt, loops="once" if e.get("loops") == "once" else "ignore")
        top = lambda_max(a)
        alpha = e["alpha_fraction"] / top if top > 0 else e["alpha_fraction"]
        edges = list(zip(fx.src, fx.tgt, weights(fx)))
        if e.get("loops") == "ignore":
            edges = [x for x in edges if x[0] != x[1]]
        g = build(fx, weighted=wt, edges=edges)
        x = scores(nk.centrality.KatzCentrality(g, alpha=alpha, beta=1.0, tol=1e-15))
        return x
    if fn == "coreness":
        if e["mode"] != "all":
            return None
        # CoreDecomposition crashes (segmentation fault) on a directed
        # graph in NetworKit 11, so a directed fixture enters as the undirected
        # graph with one edge per arc (in- plus out-degree); its documentation
        # allows no self-loops, so they are left out.
        g = build(fx, edges=[(a, b, 1.0) for a, b in zip(fx.src, fx.tgt) if a != b],
                  directed=False)
        return scores(nk.centrality.CoreDecomposition(g))
    if fn == "clustering":
        if e.get("weighting") != "none":
            return None
        g = build(fx, edges=simple_edges(fx, undirected=True), directed=False)
        return scores(nk.centrality.LocalClusteringCoefficient(g, turbo=False))
    if fn == "average_clustering":
        if e.get("weighting") != "none" or e.get("undefined") != "zero":
            return None
        if n == 0:
            raise unit.Declined("no nodes")
        g = build(fx, edges=simple_edges(fx, undirected=True), directed=False)
        return [sum(scores(nk.centrality.LocalClusteringCoefficient(g, turbo=False))) / n]
    if fn == "transitivity":
        g = build(fx, edges=simple_edges(fx, undirected=True), directed=False)
        t = nk.globals.ClusteringCoefficient.exactGlobal(g)
        return [t]
    if fn == "components":
        g = build(fx)
        if not fx.directed:
            cc = nk.components.ConnectedComponents(g)
        elif e["kind"] == "weak":
            cc = nk.components.WeaklyConnectedComponents(g)
        else:
            cc = nk.components.StronglyConnectedComponents(g)
        cc.run()
        part = cc.getPartition()
        return [float(part[v]) for v in range(n)]
    if fn == "distances":
        if e.get("weights_as") or e["mode"] == "in":
            return None
        directed = fx.directed and e["mode"] == "out"
        if wt and negative_cycle(fx, directed):
            # its search does not end there, and the entries after this one were lost with it; without
            # such a cycle a negative length is taken right
            raise unit.Declined("a cycle of negative length: no shortest distances")
        g = build(fx, weighted=wt, directed=directed)
        apsp = nk.distance.APSP(g)
        apsp.run()
        d = apsp.getDistances()
        return [tuple(math.inf if x > 1e300 else float(x) for x in d[i]) for i in range(n)]
    if fn == "diameter":
        if e["mode"] != "out" or not e.get("unconnected"):
            return None
        if n == 0:
            raise unit.Declined("no nodes")
        if wt and any(w < 0 for w in weights(fx)):
            # the search does not end on a negative length (nor on a 3-node path)
            raise unit.Declined("a negative length, on which NetworKit's search does not end")
        g = build(fx, weighted=wt, edges=simple_edges(fx, keep="min"))
        if g.numberOfEdges() == 0 and not fx.directed:
            return [0.0]
        dm = nk.distance.Diameter(g, algo=nk.distance.DiameterAlgo.EXACT)
        dm.run()
        return [float(dm.getDiameter()[0])]
    if fn == "eccentricity":
        if wt or (fx.directed and e.get("mode") != "all"):
            return None
        g = build(fx, edges=simple_edges(fx, undirected=True), directed=False)
        return [float(nk.distance.Eccentricity.getValue(g, v)[1]) for v in range(n)]
    if fn == "density":
        if e.get("loops") or not e.get("simple"):
            return None
        g = build(fx, edges=simple_edges(fx))
        return [nk.graphtools.density(g)]
    if fn in ("max_cliques", "clique_number"):
        # NetworKit 11 crashes (segmentation fault) in MaximalCliques when
        # the graph has parallel edges, so the two directions of a
        # directed pair are merged first.
        g = build(fx, edges=simple_edges(fx, undirected=True), directed=False)
        mc = nk.clique.MaximalCliques(g)
        mc.run()
        # an isolated node is a clique of one in MaximalCliques' own output (it was once added
        # here a second time, which the script then hid by skipping inputs with isolated nodes)
        cl = [tuple(sorted(c)) for c in mc.getCliques()]
        if fn == "clique_number":
            return [max((len(c) for c in cl), default=0)]
        return [c for c in cl if len(c) >= e.get("min_size", 0)]
    if fn == "modularity":
        # The documented formula is the undirected one (volumes over 2 m), whatever the graph (F233).
        if e.get("resolution", 1.0) != 1.0:
            return None
        g = build(fx, weighted=wt)
        labels = node_rule(e["partition"], n)
        part = nk.Partition(n)
        part.setUpperBound(4)
        for v in range(n):
            part[v] = int(labels[v])
        return [nk.community.Modularity().getQuality(part, g)]
    if fn == "cx_laplacian":
        if fx.directed:
            raise unit.Declined("NetworKit takes an undirected graph here")
        g = build(fx, weighted=wt)
        return scores(nk.centrality.LaplacianCentrality(g, normalized=e.get("normalized", True)))
    if fn == "spanning_weight":
        if e.get("maximum"):
            return None
        g = build(fx, weighted=True, edges=None if wt else
                  [(a, b, 1.0) for a, b in zip(fx.src, fx.tgt)])
        msf = nk.graph.KruskalMSF(g)
        msf.run()
        return [msf.getTotalWeight()]
    if fn == "assortativity_degree":
        if e.get("weighted") or fx.directed or e.get("loops") != "twice":
            return None
        g = build(fx)
        deg = [float(g.weightedDegree(v, True)) for v in range(n)]  # a loop counts twice
        a = nk.correlation.Assortativity(g, deg)
        a.run()
        return [a.getCoefficient()]
    if fn == "bicomponents":
        # Defined for undirected graphs: a directed fixture enters as its undirected reading.
        g = build(fx, edges=simple_edges(fx, undirected=True), directed=False)
        bc = nk.components.BiconnectedComponents(g)
        bc.run()
        return [tuple(sorted(c)) for c in bc.getComponents()]
    if fn == "group" and e["measure"] in ("degree", "closeness"):
        # The standard group of the area's definition oracle.
        group = list(range(min(3, max(1, n - 2))))
        mode = e.get("mode", "out")
        if mode == "all" and fx.directed:
            raise unit.Declined("NetworKit has no undirected reading of a directed graph here")
        g = build(fx, weighted=wt, reverse=fx.directed and mode == "in")
        if e["measure"] == "degree":
            gd = nk.centrality.GroupDegree(g, k=len(group), countGroupNodes=False)
            return [gd.scoreOfGroup(group) / (n - len(group))]
        return [nk.centrality.GroupCloseness(g, k=len(group)).scoreOfGroup(group)]
    return None


def version() -> str:
    return f"networkit {nk.__version__}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
