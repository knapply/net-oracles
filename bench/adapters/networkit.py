#!/usr/bin/env python3
"""NetworKit (https://networkit.github.io), C++ core with OpenMP; every CPU offered unless --threads is set."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# An adapter named like its tool (networkx.py) must not shadow the tool itself.
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != HERE]
sys.path.insert(0, os.path.join(HERE, ".."))
from common import Adapter, closeness_digest, main, node_digest, part_digest, sig, vec  # noqa: E402


class NetworKit(Adapter):
    tool = "networkit"
    note = ""

    def __init__(self):
        import networkit as nk
        self.nk = nk

        # Every call hands its answer over inside the clock (scores(), getDistances(), ...), as the calls of the
        # other tools do by returning it: run() alone leaves it in the library.
        def components(G, c):
            cc = (nk.components.WeaklyConnectedComponents(G) if c.directed else nk.components.ConnectedComponents(G))
            cc.run()
            r = cc.getPartition().getVector()
            return lambda: part_digest(r, c)

        def pagerank(G, c):
            pr = nk.centrality.PageRank(G, damp=0.85, tol=1e-6)
            if hasattr(pr, "maxIterations"):
                pr.maxIterations = 100
            pr.run()
            r = pr.scores()
            return lambda: vec(r)

        def closeness(G, c):
            cv = nk.centrality.ClosenessVariant
            cl = nk.centrality.Closeness(G, False, getattr(cv, "GENERALIZED", None) or cv.Generalized)
            cl.run()  # on a directed graph NetworKit searches from each node along out-arcs
            r = cl.scores()
            return lambda: closeness_digest(r, c, "wasserman-faust")

        def triangles(G, c):
            if c.directed:
                raise NotImplementedError("NetworKit's local clustering coefficient is not implemented for directed graphs")
            r = nk.centrality.LocalClusteringCoefficient(G, turbo=True).run().scores()
            return lambda: node_digest(r, c, form="clustering")

        self.calls = {
            "bfs": self._bfs,
            "components": components,
            "pagerank": pagerank,
            "triangles": triangles,
            # pivots of its own, which it neither takes nor reports: no proof of equal work (measures.yaml no_proof)
            "betweenness": lambda G, c: (lambda r: lambda: {"sum_sampled": sig(sum(r))})(
                nk.centrality.EstimateBetweenness(G, len(c.sources), False, True).run().scores()),
            "closeness": closeness,
        }

    def _bfs(self, G, c):
        b = self.nk.distance.BFS(G, c.sources[0], storePaths=False)
        b.run()
        r = b.getDistances()
        return lambda: self._depths(r, c)

    @staticmethod
    def _depths(distances, c):
        d = [int(x) if x < 1e300 else -1 for x in distances]
        return node_digest(d, c, reached=sum(1 for x in d if x >= 0))

    def version(self):
        return self.nk.__version__

    def threads(self, requested):
        if requested:
            self.nk.setNumberOfThreads(requested)
        return self.nk.getMaxNumberOfThreads()

    def load(self, ctx):
        import numpy as np
        nk = self.nk
        G = nk.Graph(ctx.n, weighted=False, directed=ctx.directed)
        a = np.ascontiguousarray(ctx.edges[:, 0], dtype=np.uint64)
        b = np.ascontiguousarray(ctx.edges[:, 1], dtype=np.uint64)
        try:
            G.addEdges((a, b))
        except TypeError:
            G.addEdges((np.ones(len(a)), (a, b)))
        return G


if __name__ == "__main__":
    main(NetworKit)
