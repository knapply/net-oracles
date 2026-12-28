# env: main
"""kl_connected_subgraph with low_memory=False against the definition and against the reading of the finding."""
import networkx as nx
from networkx.generators.atlas import graph_atlas_g


def disjoint(G, u, v, k, l):
    """Whether l edge-disjoint paths of at most k edges join u and v (every choice tried)."""
    if l == 0:
        return True
    for p in nx.all_simple_paths(G, u, v, cutoff=k):
        H = G.copy()
        H.remove_edges_from(zip(p, p[1:]))
        if disjoint(H, u, v, k, l - 1):
            return True
    return False


def shortest(G, u, v, l):
    """The reading: shortest paths taken one after another out of a copy of the input, whatever their length."""
    H = G.copy()
    for _ in range(l):
        if not nx.has_path(H, u, v):
            return False
        p = nx.shortest_path(H, u, v)
        H.remove_edges_from(zip(p, p[1:]))
    return True


def subgraph(G, keep):
    H, changed = G.copy(), True
    while changed:
        changed = False
        for e in list(H.edges()):
            if not keep(H, *e):
                H.remove_edge(*e)
                changed = True
    return {frozenset(e) for e in H.edges()}


graphs = wrong = off = 0
for G in graph_atlas_g():
    if not G.number_of_edges() or len(G) > 6:
        continue
    graphs += 1
    got = {frozenset(e) for e in nx.kl_connected_subgraph(G, 2, 2).edges()}
    wrong += got != subgraph(G, lambda H, u, v: disjoint(H, u, v, 2, 2))
    off += got != subgraph(G, lambda H, u, v: shortest(G, u, v, 2))
print(f"graphs of up to 6 nodes with an edge, one of each kind: {graphs}, k = 2 and l = 2")
print(f"result other than the definition's: {wrong}")
print(f"result other than the reading's: {off}")
