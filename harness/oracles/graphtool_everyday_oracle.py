#!/usr/bin/env python3
# oracle-env: graph-tool
# oracle-entries: graphtool in construct bipartite_nx groups linkpred communities planarity structure_nx descriptive_more traversal_b trees_random nx_order
"""Golden values from graph-tool for everyday functions beside its centralities
and searches: complete graphs, rings and lattices, line graphs, set operations on two graphs, simple paths, planarity, the two
sides of a bipartite graph and its projection on one of them, biconnected components, similarities of node pairs, the
information two partitions share, histograms of degrees and distances, the number of circuits, and random spanning trees. graph-tool is run as a black box
(LGPL: only its public documentation is read), with the calls written in each entry's `graphtool` block.

    $NETORACLES_ORACLE_ENVS/graph-tool/bin/python oracles/graphtool_everyday_oracle.py

What is done before or after a call is said in the block too: the graph built from the entry's reading of the network,
nodes and edges written in the entry's numbers, a count read off a histogram. An answer that is an object (a colouring,
components, trees) goes through the runner's check of the entry, as a candidate's does (runner/objects.py).
"""

from __future__ import annotations

import math
import sys

import graph_tool.all as gt
import numpy as np

from tool_common import cell_of  # noqa: I001  (puts the harness on the path)
from bipartite_nx_definition_oracle import top  # noqa: E402
from derived import construct as derived  # noqa: E402
from graphtool_more_oracle import circuits, graph_of, simple_pairs  # noqa: E402
import unit  # noqa: E402
from runner import objects  # noqa: E402

ORACLE = "graphtool"
AREA = ("construct", "bipartite_nx", "groups", "linkpred", "communities", "planarity", "structure_nx",
        "descriptive_more", "traversal_b", "trees_random", "nx_order")
gt.openmp_set_num_threads(1)
SIMILARITY = {"jaccard": "jaccard", "adamic_adar": "inv-log-weight", "resource_allocation": "resource-allocation"}


def listed(g):
    """[number of nodes], then the edges in increasing order, each as often as the graph has it."""
    pairs = [(int(a), int(b)) for a, b in g.iter_edges()]
    return [g.num_vertices()] + sorted(pairs if g.is_directed() else [(min(p), max(p)) for p in pairs])


def built(shape, n):
    """complete, ring and lattices. graph-tool numbers a lattice with the first of its lengths running fastest."""
    if shape in ("complete", "complete_dir"):
        return listed(gt.complete_graph(n, directed=shape == "complete_dir"))
    if shape == "cycle":
        return listed(gt.circular_graph(n))
    lengths = {"path": [n], "ladder": [n, 2], "lattice": [n, 3], "hypercube": [2] * min(n, 8)}[shape]
    return listed(gt.lattice(lengths))


def line_graph(fx):
    """graph-tool's line graph; its second answer gives the edge each of its vertices stands for."""
    g = graph_of(fx.n, derived.loop_free(derived.first(fx)), fx.directed)
    line, stands_for = gt.line_graph(g)
    edge = [int(x) for x in stands_for.a]
    pairs = [(edge[int(a)], edge[int(b)]) for a, b in line.iter_edges()]
    return [len(edge)] + sorted(pairs if fx.directed else [(min(p), max(p)) for p in pairs])


def combined(fx, fn):
    """The operation on two graphs that share their vertices, as graph-tool takes them unless told otherwise."""
    operation = {"op_union": gt.graph_union, "op_intersection": gt.graph_intersection, "op_difference": gt.graph_difference}
    g, h = (graph_of(fx.n, edges(fx), fx.directed) for edges in (derived.first, derived.second))
    return listed(operation[fn](g, h))


def simple_paths(fx, cutoff):
    if fx.n == 0:
        raise unit.Declined("no nodes")
    if fx.n == 1:
        raise unit.Declined("from a node to itself graph-tool lists the cycles through it, not the path of no edge")
    g = graph_of(fx.n, derived.loop_free(derived.first(fx)), fx.directed)
    return sorted(tuple(int(v) for v in p) for p in gt.all_paths(g, 0, fx.n - 1, cutoff=cutoff))


def two_sides(fx):
    g = graph_of(fx.n, list(zip(fx.src, fx.tgt)), fx.directed)
    yes, side = gt.is_bipartite(g, partition=True)
    if not yes:
        raise unit.Declined("an odd cycle: no two sides")
    return [int(side[v]) for v in range(fx.n)]


def blocks(fx):
    """The biconnected component of every edge of the simple undirected graph, as lists of edges."""
    pairs = simple_pairs(fx, directed=False)
    g = graph_of(fx.n, pairs, False)
    comp = gt.label_biconnected_components(g)[0]
    out = {}
    for i, p in enumerate(pairs):
        out.setdefault(int(comp.a[i]), []).append(p)
    return list(out.values())


def projection(fx, weight):
    """The projection on the entry's side: graph-tool joins the neighbours of each vertex it takes out (here the
    other side) and leaves the rest, in their order. It counts shared neighbours only among the vertices taken out,
    so it answers the entry where every tie joins the two sides, and its weights but the count are for undirected graphs."""
    side = top(fx)
    pairs = simple_pairs(fx, directed=fx.directed)
    if any((a in side) == (b in side) for a, b in pairs):
        raise unit.Declined("a tie within a side")
    if fx.directed and weight != "count":
        raise unit.Declined("a directed graph")
    g = graph_of(fx.n, pairs, fx.directed)
    joined, w = gt.graph_projection(g, g.new_vp("bool", vals=[v not in side for v in range(fx.n)]),
                                    weight={"min": "overlap"}.get(weight, weight))
    out = []
    for edge in joined.edges():
        a, b = side[int(edge.source())], side[int(edge.target())]
        out += [(a, b, float(w[edge]))] if fx.directed else [(a, b, float(w[edge])), (b, a, float(w[edge]))]
    return sorted(p for p in out if p[0] != p[1])


def scores(fx, e):
    """The entry's network has every edge once, its direction dropped, and its loops: a node with one is its own neighbour.
    graph-tool counts that node among the common neighbours of itself and a node it is tied to; the entry leaves both
    nodes of the pair out. So such a pair is asked alone, on the graph without the tie. For Jaccard's coefficient, which
    counts neighbours, each tie is two arcs and a loop one (graph-tool then reads the targets of a node's arcs, each
    once, where an undirected loop counts twice), and of a pair's two arcs those that lead to a node with a loop go."""
    pairs = list(dict.fromkeys((min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt)))
    tied, looped = set(pairs), {a for a, b in pairs if a == b}
    asked = [(u, v) for u in range(fx.n) for v in range(u + 1, fx.n) if e["pairs"] == "all" or (u, v) not in tied]
    if not asked:
        return []
    sizes = e["method"] == "jaccard"
    g = graph_of(fx.n, [*pairs, *((b, a) for a, b in pairs if a != b)] if sizes else pairs, sizes)
    kind = SIMILARITY[e["method"]]
    out = [float(x) for x in gt.vertex_similarity(g, kind, vertex_pairs=asked)]
    for i, (u, v) in enumerate(asked):
        if (u, v) in tied and (u in looped or v in looped):
            gone = [(a, b) for a, b in ((u, v), (v, u)) if b in looped] if sizes else [(u, v)]
            for a, b in gone:
                g.remove_edge(g.edge(a, b))
            out[i] = float(gt.vertex_similarity(g, kind, vertex_pairs=[(u, v)])[0])
            for a, b in gone:
                g.add_edge(a, b)
    return [(u, v, x) for (u, v), x in zip(asked, out, strict=True)]


def shared_information(fx, method):
    if fx.n == 0:
        raise unit.Declined("no nodes")
    x = np.array([3 * v // fx.n for v in range(fx.n)])
    y = np.array([7 * v % 4 for v in range(fx.n)])
    if method == "split_join":
        return [float(gt.split_join_distance(x, y))]
    if method == "rand":
        return [float(gt.rand_index(x, y))]
    if method == "adjusted_rand":
        return [float(gt.rand_index(x, y, adjusted=True))]
    if method == "vi":
        return [float(gt.variation_information(x, y))]
    value = float(gt.mutual_information(x, y, norm=method == "nmi", adjusted=method == "ami"))
    if method == "nmi" and math.isnan(value):
        raise unit.Declined("both partitions have one group: 0 / 0")
    return [value]


def degree_distribution(fx, e):
    """graph-tool's histogram of the degrees, one bin per degree, and what is worked out from its counts."""
    mode = e["mode"] if fx.directed else "all"
    pairs = [(a, b) for a, b in zip(fx.src, fx.tgt) if e.get("loops", True) or a != b]
    g = graph_of(fx.n, pairs, fx.directed)
    top = int(g.degree_property_map("total" if mode == "all" else mode).a.max(initial=0))
    count = gt.vertex_hist(g, "total" if mode == "all" else mode, bins=np.arange(top + 2), float_count=False)[0]
    count = [int(c) for c in count]
    n = sum(count)
    total = sum(d * c for d, c in enumerate(count))
    mean = total / n
    below = area = 0
    for d, c in enumerate(count):        # twice the area under the Lorenz curve, times n and the total
        area += c * (2 * below + c * d)
        below += c * d
    return [float(c) for c in count] + [mean, math.fsum(c * (d - mean) ** 2 for d, c in enumerate(count)) / n,
                                        float(next(d for d, c in enumerate(count) if c)), float(top),
                                        1 - area / (n * total) if total else math.nan]


def compactness(fx):
    """The mean of 1 / d over the ordered pairs, from graph-tool's histogram of the distances."""
    n = fx.n
    if n < 2:
        return [math.nan]           # no pair of nodes: 0 / 0
    g = graph_of(n, list(zip(fx.src, fx.tgt)), fx.directed)
    count = gt.distance_histogram(g, bins=np.arange(n + 1))[0]
    return [math.fsum(float(c) / d for d, c in enumerate(count) if d) / (n * (n - 1))]


def random_trees(fx, weighted):
    """Fifty trees, seeds 1 to 50, and the first five drawn again: the positions of the edges of each. Both generators
    are seeded, graph-tool's and NumPy's, as in the examples of its documentation: with its own alone the trees of a
    seed are not the same again unless a root is given."""
    if weighted and min(fx.weights) < 0:          # asked with such weights, graph-tool does not return (senate_month, 60 s)
        raise unit.Declined("a weight below 0 is no conductance")
    g = graph_of(fx.n, list(zip(fx.src, fx.tgt)), False, w=fx.weights if weighted else None)
    out = []
    for seed in [*range(1, 51), *range(1, 6)]:
        gt.seed_rng(seed)
        np.random.seed(seed)
        tree = gt.random_spanning_tree(g, weights=g.ep.w if weighted else None)
        out.append(tuple(i for i in range(len(fx.src)) if tree.a[i]))
    return out


def answer(spec, fx):
    e = spec["params"]
    fn = e["fn"]
    if fn == "deterministic_generators":
        return built(e["shape"], fx.n)
    if fn == "line_graph":
        return line_graph(fx)
    if fn in ("op_union", "op_intersection", "op_difference"):
        return combined(fx, fn)
    if fn == "projection":
        return projection(fx, e["weight"])
    if fn == "paths_simple":
        return simple_paths(fx, e["cutoff"])
    if fn in ("pl_planar", "st_planar"):
        return [int(gt.is_planar(graph_of(fx.n, simple_pairs(fx, directed=False), False)))]
    if fn == "bipartite_color":
        return two_sides(fx)
    if fn == "bicomponents":
        return [tuple(sorted({v for p in block for v in p})) for block in blocks(fx)]
    if fn == "nxo_biconnected":
        return [tuple(a * fx.n + b for a, b in block) for block in blocks(fx)]
    if fn == "link_prediction":
        return scores(fx, e)
    if fn == "compare_partitions":
        return shared_information(fx, e["method"])
    if fn == "degree_distribution":
        return degree_distribution(fx, e)
    if fn == "compactness":
        return compactness(fx)
    if fn == "gb_cycle_count":
        unit.within(fx.n, e.get("max_nodes", 12))
        return [len(circuits(fx))]
    if fn == "random_spanning_tree":
        return random_trees(fx, bool(e.get("weighted")))
    return None


def compute(variant, spec, fx):
    values = answer(spec, fx)
    return objects.of_fixture(spec, fx, values) if spec.get("object") and values is not None else values


def version() -> str:
    return f"graph-tool {gt.__version__}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
