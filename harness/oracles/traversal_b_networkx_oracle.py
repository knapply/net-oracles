#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for the
DAG, tree, flow, cycle, connectivity and structure measures of
manifest/traversal_b.yaml (encodings there).

    python3 oracles/traversal_b_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx
from networkx.algorithms.flow import edmonds_karp

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[2]))
import cpu_limit  # noqa: E402
import unit  # noqa: E402
from common import NA  # noqa: E402
from runner import objects  # noqa: E402

ORACLE = "networkx"
AREA = "traversal_b"
NONE = [NA]             # no value (written NA): reference format 2, runner/cells.py


def multigraph(fx):
    g = (nx.MultiDiGraph if fx.directed else nx.MultiGraph)()
    g.add_nodes_from(range(fx.n))
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = fx.weights[e] if fx.weighted else 1.0
        g.add_edge(a, b, key=e, weight=w)
    return g


def summed(M, key):
    """The simple graph of a multigraph, `key` the summed weight of each pair's parallel edges: a cut
    severs them all, and a flow runs through all of them at once."""
    g = (nx.DiGraph if M.is_directed() else nx.Graph)()
    g.add_nodes_from(M)
    for a, b, w in M.edges(data="weight"):
        g.add_edge(a, b, **{key: (g[a][b][key] if g.has_edge(a, b) else 0.0) + w})
    return g


# What NetworkX says of an input on which the entry has no value (the definition's NA too): its answer, written NA.
NO_ANSWER = ("graph contains a cycle", "graph should be directed acyclic", "graph is not strongly connected", "has no nodes",
             "graph has less than two nodes", "graph is not connected", "is not a tree", "no flow satisfies all node demands",
             "negative cycle with infinite capacity found")


def outcome(f):
    """(True, answered(f)), or (False, the words of the refusal)."""
    try:
        return True, answered(f)
    except unit.Refused as exc:
        return False, str(exc)


def answered(f):
    """f(), or NA where NetworkX says that the entry has no value there. Any other failure is a refusal: written as NA it
    would read as NetworkX's answer, and agree with a definition that has none."""
    try:
        return f()
    except (nx.NetworkXException, ValueError) as exc:
        if any(x in str(exc).lower() for x in NO_ANSWER):
            return NONE
        raise unit.Refused(f"{type(exc).__name__}: {exc}") from exc


def no_parallels(M):
    if any(len(d) > 1 for _, nbrs in M.adj.items() for d in nbrs.values()):
        raise unit.Declined("parallel edges: NetworkX's function takes no multigraph")


def compute(spec, fx):
    fn = spec["params"]["fn"]
    M = multigraph(fx)
    n = fx.n
    if fn == "gb_topo_levels":
        def levels():
            out = [0.0] * n
            for k, gen in enumerate(nx.topological_generations(M)):
                for v in gen:
                    out[v] = float(k)
            return out
        return answered(levels)
    if fn == "gb_lex_topo":
        return answered(lambda: [float(v) for v in nx.lexicographical_topological_sort(M)])
    if fn == "gb_longest_path_len":
        return answered(lambda: [float(max(len(nx.dag_longest_path(M, weight=None)) - 1, 0))])
    if fn == "gb_aperiodic":
        return answered(lambda: [float(nx.is_aperiodic(M))])
    if fn == "gb_antichain_width":
        def width():
            if not nx.is_directed_acyclic_graph(M):
                return NONE
            width = getattr(nx.algorithms.dag, "antichain_width", None)
            if width is None:  # older NetworkX
                return [float(max(len(a) for a in nx.antichains(M)))]
            return [float(width(M))]
        return answered(width)
    if fn == "gb_is_eulerian":
        return [float(nx.is_eulerian(M))]
    if fn == "gb_spanning_trees":
        return [float(nx.number_of_spanning_trees(M))]
    if fn == "gb_mst_weight":
        return [sum(d["weight"] for _, _, d in nx.minimum_spanning_edges(M, keys=False,
                                                                          data=True))]
    if fn == "gb_branching_weight":
        B = nx.maximum_branching(M, preserve_attrs=True)
        return [sum(d.get("weight", 1.0) for _, _, d in B.edges(data=True))]
    if fn == "gb_maxflow":
        if n < 2:
            return NONE
        D = summed(M, "capacity")
        return answered(lambda: [float(nx.maximum_flow_value(D, 0, n - 1, flow_func=edmonds_karp))])
    if fn == "gb_mincost":
        if n < 2:
            return NONE
        if fx.weighted and any(x != int(x) for x in fx.weights):
            raise unit.Declined("fractional weights: NetworkX's network simplex need not end on them")
        H = M.copy()
        nx.set_node_attributes(H, 0, "demand")
        H.nodes[0]["demand"] = -1
        H.nodes[n - 1]["demand"] = 1
        # finding F476: beside a cycle of negative length the search may never end. A child process cannot raise here.
        ok, x = cpu_limit.held(lambda: outcome(lambda: [float(nx.network_simplex(H)[0])]), "network_simplex", fx.name, 20)
        if ok:
            return x
        raise unit.Refused(x)
    if fn == "gb_cycle_count":
        unit.within(n, spec["params"].get("max_nodes", 12))
        return [float(sum(1 for _ in nx.simple_cycles(M)))]
    if fn == "gb_mcb_weight":
        no_parallels(M)
        G = nx.Graph(M)
        total = 0.0
        for cyc in nx.minimum_cycle_basis(G, weight="weight"):
            k = len(cyc)
            if k == 1:
                total += G[cyc[0]][cyc[0]]["weight"]
                continue
            total += sum(G[cyc[i]][cyc[(i + 1) % k]]["weight"] for i in range(k))
        return [total]
    if fn == "gb_disjoint_paths":
        if n < 2:
            return NONE
        f = nx.node_disjoint_paths if spec["params"].get("nodes") else nx.edge_disjoint_paths
        try:
            return [float(len(list(f(M, 0, n - 1))))]
        except nx.NetworkXNoPath:
            return [0.0]
    if fn == "gb_stoer_wagner":
        return answered(lambda: [float(nx.stoer_wagner(summed(M, "weight"))[0])])
    if fn == "gb_d_separated":
        if n < 3:
            return NONE
        return answered(lambda: [float(nx.is_d_separator(M, 0, n - 1, {1}))])
    if fn == "gb_d_separated_sets":
        if n < 3:
            return NONE
        D = nx.DiGraph()
        D.add_nodes_from(range(n))
        D.add_edges_from((min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt) if a != b)
        return [float(nx.is_d_separator(D, 0, y, z))
                for y in range(1, n - 1) for z in (set(), {n - 1}, set(range(n)) - {0, y})]
    if fn == "gb_quotient_internal":
        k = min(3, n)
        if k == 0:
            return []
        parts = [[v for v in range(n) if v % k == i] for i in range(k)]
        Q = nx.quotient_graph(M, parts)
        return [float(Q.nodes[frozenset(p)]["nedges"]) for p in parts]
    if fn == "gb_isolates":
        return [float(v) for v in nx.isolates(M)]
    if fn == "gb_walks":
        w = nx.number_of_walks(M, spec["params"].get("k", 2))
        return [float(w[u][v]) for u in range(n) for v in range(n)]
    if fn == "gb_chain_count":
        return answered(lambda: [float(sum(1 for _ in nx.chain_decomposition(nx.Graph(M))))])
    if fn == "gb_broadcast_time":
        if n == 0:
            return NONE
        tree = nx.empty_graph(1)
        tree.add_edges_from(nx.bfs_edges(nx.Graph(M), 0, sort_neighbors=sorted))
        return [float(nx.tree_broadcast_time(tree))]
    if fn == "gb_moral_edges":
        H = nx.moral_graph(M)
        return [float(len({frozenset((u, v)) for u, v in H.edges()}))]
    if fn == "gb_node_boundary":
        return [float(v) for v in sorted(nx.node_boundary(M, {v for v in (0, 1, 2) if v < n}))]
    if fn == "gb_dedensify":
        return [float(len(nx.dedensify(M, spec["params"].get("threshold", 2))[1]))]
    if fn == "gb_snap_groups":
        H = M.copy()
        for v, d in H.degree():
            H.nodes[v]["parity"] = d % 2
        return [float(nx.snap_aggregation(H, node_attributes=("parity",)).number_of_nodes())]
    if fn == "gb_spanner_ok":
        no_parallels(M)
        G = nx.Graph(M)
        k = spec["params"].get("stretch", 3)
        S = nx.spanner(G, k, weight="weight", seed=1)
        return objects.of_fixture(spec, fx, list(S.edges()))
    if fn == "gb_k_edge_subgraphs":
        no_parallels(M)
        label = [0.0] * n
        for i, part in enumerate(nx.k_edge_subgraphs(nx.Graph(M), spec["params"].get("k", 2))):
            for v in part:
                label[v] = float(i)
        return label
    raise ValueError(f"unknown function {fn}")


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    return compute(spec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
