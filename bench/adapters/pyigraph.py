#!/usr/bin/env python3
"""igraph through its Python interface (tool id pyigraph), one thread."""
import os
import sys

# igraph's PageRank (PRPACK) runs OpenMP threads when offered: the hosted thread check caught it using
# more than the one thread this adapter declares, so the adapter keeps igraph to one thread.
os.environ["OMP_NUM_THREADS"] = "1"

HERE = os.path.dirname(os.path.abspath(__file__))
# An adapter named like its tool (networkx.py) must not shadow the tool itself.
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != HERE]
sys.path.insert(0, os.path.join(HERE, ".."))
from common import Adapter, betweenness_digest, census_digest, closeness_digest, main, node_digest, part_digest  # noqa: E402


def depth_digest(r, c):
    """From Graph.bfs: the nodes in the order of the search, and where each depth starts in it."""
    order, starts, _ = r
    x = [-1] * c.n
    for depth, (a, b) in enumerate(zip(starts, starts[1:])):
        for v in order[a:b]:
            x[v] = depth
    return node_digest(x, c, reached=len(order))


class PyIgraph(Adapter):
    tool = "pyigraph"

    def __init__(self):
        import igraph as ig
        self.ig = ig
        # the calls return a function: the digest is computed outside the clock
        self.calls = {
            "bfs": lambda G, c: (lambda r: lambda: depth_digest(r, c))(G.bfs(c.sources[0], mode="out")),
            "components": lambda G, c: (lambda r: lambda: part_digest(r.membership, c))(G.connected_components(mode="weak")),
            "pagerank": lambda G, c: (lambda r: lambda: node_digest(r, c, form="solved"))(G.pagerank(damping=0.85)),
            "triangles": lambda G, c: (lambda r: lambda: node_digest(r, c, form="clustering"))(G.transitivity_local_undirected(mode="zero")),
            "betweenness": lambda G, c: (lambda r: lambda: betweenness_digest(r, c, halved=True))(G.betweenness(sources=c.sources, directed=c.directed)),
            # mode="out": the distances from each node along out-arcs (the default, "all", ignores direction)
            "closeness": lambda G, c: (lambda r: lambda: closeness_digest(r, c, "reachable"))(G.closeness(mode="out")),
            "triad_census": self._triad_census,
        }

    def _triad_census(self, G, c):
        if not c.directed:
            raise NotImplementedError("the census is timed on directed graphs only")
        r = G.triad_census()
        return lambda: census_digest(list(r))  # a TriadCensus in MAN order

    def version(self):
        return self.ig.__version__

    def load(self, ctx):
        return self.ig.Graph(n=ctx.n, edges=ctx.edges, directed=ctx.directed)


if __name__ == "__main__":
    main(PyIgraph)
