"""NetworkX measure calls, shared by the NetworkX adapters (plain and backends)."""
import os

from common import Adapter, sig, vec


class NetworkXBase(Adapter):
    package = ""  # distribution name of the backend
    backend = None  # nx backend name, or None for the pure Python implementation
    measures = None  # the measure ids the backend implements (None: all)

    def __init__(self):
        os.environ.pop("NETWORKX_AUTOMATIC_BACKENDS", None)
        import networkx as nx
        self.nx = nx
        kw = {"backend": self.backend} if self.backend else {}
        if self.backend:
            # the conversion into the backend is part of every call: no converted graph is cached between calls
            try:
                nx.config.cache_converted_graphs = False
            except AttributeError:
                pass
        # Digests are computed outside the clock (the calls return a function).
        calls = {
            "bfs": lambda G, c: (lambda r: lambda: {"reached": len(r)})(nx.single_source_shortest_path_length(G, c.sources[0], **kw)),
            "components": lambda G, c: (lambda r: lambda: {"components": r})(
                nx.number_weakly_connected_components(G, **kw) if c.directed else nx.number_connected_components(G, **kw)),
            "pagerank": lambda G, c: (lambda r: lambda: vec(r.values()))(nx.pagerank(G, alpha=0.85, tol=1e-6, max_iter=100, **kw)),
            "triangles": lambda G, c: (lambda r: lambda: {"triangles": sum(r.values()) // 3})(
                nx.triangles(G.to_undirected(as_view=True) if c.directed else G, **kw)),
            "betweenness": ((lambda G, c: (lambda r: lambda: {"sum": sig(sum(r.values()))})(nx.betweenness_centrality_subset(G, c.sources, list(G))))
                            if not self.backend else
                            (lambda G, c: (lambda r: lambda: {"sum_sampled": sig(sum(r.values()))})(
                                nx.betweenness_centrality(G, k=len(c.sources), seed=1, **kw)))),
            "closeness": lambda G, c: (lambda r: lambda: vec(r.values()))(nx.closeness_centrality(G, **kw)),
        }
        self.calls = {k: f for k, f in calls.items() if self.measures is None or k in self.measures}

    def version(self):
        if not self.backend:
            return self.nx.__version__
        from importlib.metadata import version
        return version(self.package)  # the backend package; NetworkX itself is in the digest-free note

    def load(self, ctx):
        G = self.nx.DiGraph() if ctx.directed else self.nx.Graph()
        G.add_nodes_from(range(ctx.n))
        G.add_edges_from(map(tuple, ctx.edges.tolist()))
        return G
