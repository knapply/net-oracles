#!/usr/bin/env python3
"""graph-tool (https://graph-tool.skewed.de), C++ core with OpenMP. Set GRAPH_TOOL_PY to run it
under another interpreter (for example the one of a container image); the runner does that."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# An adapter named like its tool (networkx.py) must not shadow the tool itself.
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != HERE]
sys.path.insert(0, os.path.join(HERE, ".."))
from common import Adapter, betweenness_digest, closeness_digest, main, node_digest, part_digest, vec  # noqa: E402


class GraphTool(Adapter):
    tool = "graphtool"

    def __init__(self):
        import graph_tool.all as gt
        self.gt = gt

        def components(G, c):
            label, _ = gt.label_components(G, directed=False)
            return lambda: part_digest(label.a, c)

        def depths(r, c):
            x = r.a.astype("int64")
            x[x >= 2**31 - 1] = -1  # its distance to a node it does not reach
            return node_digest(x, c, reached=int((x >= 0).sum()))

        # the calls return a function: the digest is computed outside the clock
        self.calls = {
            "bfs": lambda G, c: (lambda r: lambda: depths(r, c))(gt.shortest_distance(G, source=G.vertex(c.sources[0]))),
            "components": components,
            "pagerank": lambda G, c: (lambda r: lambda: vec(r.a))(gt.pagerank(G, damping=0.85, epsilon=1e-6, max_iter=100)),
            "triangles": self._triangles,
            # its default normalization over pivots, as its published sums show it (tests/test_betweenness.py)
            "betweenness": lambda G, c: (lambda r: lambda: betweenness_digest(r[0].a, c, sampled=True))(gt.betweenness(G, pivots=[G.vertex(s) for s in c.sources])),
            # on a directed graph graph-tool's closeness uses the distances from each node along out-arcs
            "closeness": lambda G, c: (lambda r: lambda: closeness_digest(r.a, c, "reachable"))(gt.closeness(G)),
        }

    def _triangles(self, G, c):
        if c.directed:
            # local_clustering(undirected=True) keeps a reciprocal pair of arcs as two parallel edges, so its
            # clustering differs from the simple undirected skeleton the other tools use (flagged unequal-work
            # in run 48060372888): not the same work
            raise NotImplementedError("local_clustering(undirected=True) counts reciprocal arcs as parallel edges")
        r = self.gt.local_clustering(G, undirected=True)
        return lambda: node_digest(r.a, c, form="clustering")

    def version(self):
        return self.gt.__version__.split()[0]

    def threads(self, requested):
        if requested:
            self.gt.openmp_set_num_threads(requested)
        return self.gt.openmp_get_num_threads()

    def load(self, ctx):
        G = self.gt.Graph(directed=ctx.directed)
        G.add_vertex(ctx.n)
        G.add_edge_list(ctx.edges)
        return G


if __name__ == "__main__":
    main(GraphTool)
