"""NetworkX measure calls, shared by the NetworkX adapters (plain and backends)."""
import os
import random

from common import MAN, Adapter, betweenness_digest, census_digest, closeness_digest, node_digest


class Given(random.Random):
    """A random state whose sample is the given one: `betweenness_centrality(G, k, seed=...)` takes a
    `random.Random` as `seed` and draws its k pivots from it, which makes the pivots the shared sources."""

    def __new__(cls, nodes):
        return super().__new__(cls)

    def __init__(self, nodes):
        super().__init__(0)
        self.nodes = list(nodes)

    def sample(self, population, k, **kw):
        if k != len(self.nodes) or not set(self.nodes) <= set(population):
            raise ValueError("the shared sources are not a sample of this size of these nodes")
        return list(self.nodes)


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
            # NetworkX's default: the graph converted for the backend is kept with the graph. The first call (the
            # warm-up, not timed) converts it, as `load` does for every other tool; the timed calls use it.
            nx.config.cache_converted_graphs = True
            nx.config.warnings_to_ignore.add("cache")
            self.conversion = "cached"
        self.other = {}  # the other forms of the graph: (the graph, its reverse or its undirected copy)
        # Digests are computed outside the clock (the calls return a function).
        calls = {
            "bfs": lambda G, c: (lambda r: lambda: node_digest([r.get(v, -1) for v in range(c.n)], c, reached=len(r)))(nx.single_source_shortest_path_length(G, c.sources[0], **kw)),
            "components": lambda G, c: (lambda r: lambda: {"components": r})(
                nx.number_weakly_connected_components(G, **kw) if c.directed else nx.number_connected_components(G, **kw)),
            "pagerank": lambda G, c: (lambda r: lambda: node_digest([r[v] for v in range(c.n)], c, form="iterated"))(nx.pagerank(G, alpha=0.85, tol=1e-6, max_iter=100, **kw)),
            "triangles": lambda G, c: (lambda r: lambda: node_digest([r[v] for v in range(c.n)], c, form="counts"))(
                nx.triangles(self._other("triangles", G), **kw)),
            "betweenness": ((lambda G, c: (lambda r: lambda: betweenness_digest([r[v] for v in range(c.n)], c, halved=True))(
                                nx.betweenness_centrality_subset(G, c.sources, list(G))))
                            if not self.backend else
                            (lambda G, c: (lambda r: lambda: betweenness_digest([r[v] for v in range(c.n)], c, sampled=True))(
                                nx.betweenness_centrality(G, k=len(c.sources), seed=Given(c.sources), **kw)))),
            # NetworkX's closeness of u uses the distances towards u (in-arcs) on a directed graph: the reversed
            # graph gives the distances from u along out-arcs, the direction every tool is pinned to
            "closeness": lambda G, c: (lambda r: lambda: closeness_digest([r[v] for v in range(c.n)], c, "wasserman-faust"))(
                nx.closeness_centrality(self._other("closeness", G), **kw)),
            "triad_census": self._triad_census,
        }
        self.calls = {k: f for k, f in calls.items() if self.measures is None or k in self.measures}

    def forget(self, G):
        self.other.clear()  # their converted copies go with them
        getattr(G, "__networkx_cache__", {}).clear()

    MADE = {"triangles": lambda G: G.to_undirected(), "closeness": lambda G: G.reverse()}

    def forms(self):
        return [m for m in self.MADE if m in self.calls]

    def ready(self, mid, G):
        if mid in self.MADE:
            self._other(mid, G)

    def _other(self, mid, G):
        """The graph a call takes in the place of a directed one: a graph of its own, as a user would make it, and one object for all
        calls. NetworkX's views of the same graph (reverse_view, to_undirected(as_view=True)) cost nothing to make and are looked
        up through a filter at every step: the calls took 1.2 to 1.8 times as long on them. `ready` makes it before the clock."""
        if not G.is_directed():
            return G
        if self.other.get(mid, (None,))[0] is not G:
            self.other[mid] = (G, self.MADE[mid](G))
        return self.other[mid][1]

    def _triad_census(self, G, c):
        if not c.directed:
            raise NotImplementedError("triadic_census is defined for directed graphs only")
        r = self.nx.triadic_census(G)
        return lambda: census_digest(r[k] for k in MAN)  # a dict keyed by MAN name, read by name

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
