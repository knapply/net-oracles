"""The example candidate's adapter: NetworkX computing harness entries.

Served by runner.adapters.host (candidate.toml's cmd). A reference-pack fixture
arrives as `path` to its edges.csv with format "edges_csv"; a known-answer graph
as a generator description (runner.known.graph_edges). Values are returned in
the canonical form of the entry's comparison mode (settings.mode), as the
interface asks of every candidate.
"""
import csv
import hashlib
import struct

import networkx as nx

from runner import cells, graphio, references
from runner.adapters import networkx as known_adapter

BUILD = "example-1"


class Unsupported(Exception):
    pass


class Fixture:
    def __init__(self, graph):
        self.n = int(graph["n"])
        self.directed = bool(graph.get("directed"))
        self.weighted = bool(graph.get("weighted"))
        self.src, self.tgt, self.w = [], [], []
        with open(graph["path"], newline="") as f:
            rows = csv.reader(f)
            next(rows)
            for r in rows:
                if r:
                    self.src.append(int(r[0]))
                    self.tgt.append(int(r[1]))
                    self.w.append(float(r[2]) if self.weighted else 1.0)

    def multigraph(self):
        g = nx.MultiDiGraph() if self.directed else nx.MultiGraph()
        g.add_nodes_from(range(self.n))
        for a, b, w in zip(self.src, self.tgt, self.w):
            g.add_edge(a, b, weight=w)
        return g

    def path_graph(self):
        """Simple graph keeping the shortest of parallel edges (what path searches use)."""
        g = nx.DiGraph() if self.directed else nx.Graph()
        g.add_nodes_from(range(self.n))
        for a, b, w in zip(self.src, self.tgt, self.w):
            if not g.has_edge(a, b) or w < g[a][b]["weight"]:
                g.add_edge(a, b, weight=w)
        return g


def hello():
    return {"tool": "example-networkx", "version": nx.__version__, "build": BUILD}


def prepare(graph):
    if graph.get("format") == "edges_csv":
        return Fixture(graph)
    return known_adapter.prepare(graph)


def load_report(h):
    if isinstance(h, Fixture):
        mg = h.multigraph()
        degs = [d for _v, d in sorted(mg.degree())]
        return {"loaded_n": h.n, "loaded_m": mg.number_of_edges(),
                "degree_digest": hashlib.sha256(b"".join(struct.pack("<I", d) for d in sorted(degs))).hexdigest(),
                "edge_digest": graphio.edge_digest(mg.edges(data="weight"), h.directed, h.weighted)}
    return known_adapter.load_report(h)


def _labels(groups, n):
    out = [0.0] * n
    for c in groups:
        first = float(min(c))
        for v in c:
            out[v] = first
    return out


def _fixture_values(call, h):
    fn, nodes = call["fn"], range(h.n)
    if fn == "degree":
        g = h.multigraph()
        d = dict({"all": g.degree, "out": getattr(g, "out_degree", g.degree),
                  "in": getattr(g, "in_degree", g.degree)}[call["mode"]]())
        return [float(d[v]) for v in nodes]
    if fn in ("harmonic", "closeness_wf"):
        g = h.path_graph()
        if h.directed and call["mode"] == "out":
            g = g.reverse(copy=True)                   # NetworkX measures paths into a node
        dist = "weight" if call.get("weighted") else None
        if dist and any(w < 0 for w in h.w):
            return [cells.NA] * h.n                    # no value: shortest paths need non-negative lengths
        if fn == "harmonic":
            x = nx.harmonic_centrality(g, distance=dist)
        else:
            x = nx.closeness_centrality(g, distance=dist, wf_improved=True)
        return [float(x[v]) for v in nodes]
    if fn == "components":
        g = nx.DiGraph() if h.directed else nx.Graph()
        g.add_nodes_from(nodes)
        g.add_edges_from((a, b) for a, b in zip(h.src, h.tgt) if a != b)
        if not h.directed:
            groups = nx.connected_components(g)
        elif call["kind"] == "weak":
            groups = nx.weakly_connected_components(g)
        else:
            groups = nx.strongly_connected_components(g)
        return _labels(groups, h.n)
    if fn == "max_weight_matching":
        heaviest = {}
        for a, b, w in zip(h.src, h.tgt, h.w):
            if a != b:
                k = (min(a, b), max(a, b))
                heaviest[k] = max(heaviest.get(k, w), w)
        g = nx.Graph()
        g.add_nodes_from(nodes)
        g.add_weighted_edges_from((a, b, w) for (a, b), w in heaviest.items())
        opt = sum(g[a][b]["weight"] for a, b in nx.max_weight_matching(g))
        return [float(opt), float(opt)]
    raise Unsupported(f"call {call!r}")


def _seed_answers(call, h, seeds):
    """The randomized lane's answer (runner/randomized.py): for each seed, a block of its length,
    then the reported quality when the call asks for it, then a label per node."""
    g = nx.Graph()
    g.add_nodes_from(range(h.n))
    for a, b, w in zip(h.src, h.tgt, h.w):
        if a != b:
            g.add_edge(a, b, weight=w if call.get("weighted") else 1.0)
    weight = "weight" if call.get("weighted") else None
    res = float(call.get("resolution", 1.0))
    out = []
    for s in seeds:
        if call["fn"] == "louvain":
            groups = nx.community.louvain_communities(g, weight=weight, resolution=res, seed=s)
        elif call["fn"] == "lpa_retention":
            groups = nx.community.asyn_lpa_communities(g, weight=weight, seed=s)
        elif call["fn"] == "lpa_fast":
            groups = nx.community.fast_label_propagation_communities(g, weight=weight, seed=s)
        else:
            raise Unsupported(f"call {call!r}")
        groups = [set(c) for c in groups]
        block = _labels(groups, h.n)
        if call.get("quality"):
            block = [float(nx.community.modularity(g, groups, weight=weight, resolution=res))] + block
        out += [float(len(block))] + block
    return out


def measure(entry, settings, h):
    if isinstance(h, Fixture) and "seeds" in settings:
        return _seed_answers(settings["call"], h, settings["seeds"])
    if isinstance(h, Fixture):
        vals = _fixture_values(settings["call"], h)
        if "lines" in settings["call"]:                # an overlay row on chosen lines of a golden
            vals = [vals[i] for i in settings["call"]["lines"]]
        return references.mode_values(vals, settings.get("mode", "values"))
    return known_adapter.measure(entry, settings, h)


def values(entry, native, h):
    if isinstance(h, Fixture):
        return native
    return known_adapter.values(entry, native, h)
