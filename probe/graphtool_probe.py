#!/usr/bin/env python3
"""What graph-tool documents of the functions a script here may call: whether the name exists, its signature, its
docstring (the public documentation, as help() shows it) and the form of its answer on a small network. The code of
graph-tool is not read: nothing here asks for a source text or opens a file of the package.

    python probe/graphtool_probe.py > graphtool_probe.txt
"""

from __future__ import annotations

import inspect
import os
import signal
import traceback

import graph_tool.all as gt
import numpy as np

gt.openmp_set_num_threads(1)
SECONDS = 20        # one call


def graph(n, edges, directed=False, w=None):
    g = gt.Graph(directed=directed)
    g.add_vertex(n)
    g.add_edge_list(edges)
    if w is not None:
        g.ep["w"] = g.new_ep("double", vals=w)
    return g


TAIL = [(0, 1), (1, 2), (0, 2), (2, 3)]                   # a triangle 0 1 2 with the tail 2 - 3


def tail(directed=False):
    return graph(4, TAIL, directed, [1.0, 2.0, 3.0, 4.0])


def ring(directed=True):
    return graph(4, [(0, 1), (1, 2), (2, 0), (2, 3)], directed, [1.0, 2.0, 3.0, 4.0])


def form(x, depth=0):
    """The type of an answer and what it holds, by its public members."""
    name = f"{type(x).__module__}.{type(x).__name__}"
    if isinstance(x, gt.Graph):
        return (f"{name}: {x.num_vertices()} vertices, directed {x.is_directed()}, edges in order "
                f"{[(int(a), int(b)) for a, b in x.iter_edges()]}, vertex maps {[(k, form(v, 1)) for k, v in x.vp.items()]}, "
                f"edge maps {[(k, form(v, 1)) for k, v in x.ep.items()]}")
    if type(x).__name__ == "VertexPropertyMap":
        g = x.get_graph()
        return f"{name} of {x.value_type()}: {[plain(x[v]) for v in g.vertices()]}"
    if type(x).__name__ == "EdgePropertyMap":
        g = x.get_graph()
        return f"{name} of {x.value_type()}: {[(int(e.source()), int(e.target()), plain(x[e])) for e in g.edges()]}"
    if isinstance(x, np.ndarray):
        return f"{name} {x.dtype} {x.shape}: {x.tolist()}"
    if isinstance(x, (list, tuple)) and depth < 3:
        return f"{name} of {len(x)}: [" + "; ".join(form(y, depth + 1) for y in x) + "]"
    if hasattr(x, "__next__"):
        got = []
        for y in x:
            got.append(form(y, depth + 1))
            if len(got) == 40:
                break
        return f"{name}, its first {len(got)} (40 at most): " + "; ".join(got)
    return f"{name}: {x!r}"[:600]


def plain(v):
    try:
        return v if isinstance(v, (int, float, str)) else list(v)
    except TypeError:
        return repr(v)


def show(title, call):
    """Each call in a process of its own: one that crashes or does not return ends that process alone."""
    print(f"  > {title}", flush=True)
    child = os.fork()
    if child == 0:
        signal.alarm(SECONDS)
        gt.seed_rng(7)
        np.random.seed(7)
        try:
            print("     ", form(call()), flush=True)
        except Exception as exc:
            print("      raises", traceback.format_exception_only(type(exc), exc)[-1].strip()[:500], flush=True)
        os._exit(0)
    _pid, status = os.waitpid(child, 0)
    if status:
        print(f"      ended by signal {os.WTERMSIG(status)}" + (f" (no answer in {SECONDS} s)" if os.WTERMSIG(status) == signal.SIGALRM else ""), flush=True)


def same_vertices(g):
    return g.new_vp("int", vals=range(g.num_vertices()))


def changed(f):
    """The graph a function changes in place, beside what it returns."""
    def call(*args, **kw):
        out = f(*args, **kw)
        return out, args[0]
    return call


LOOPED = [(0, 1), (0, 1), (1, 2), (2, 2), (2, 0), (2, 3)]   # a parallel edge and a loop
OTHER = [(0, 1), (2, 3), (3, 0)]
X, Y = np.array([0, 0, 1, 1, 2, 2]), np.array([0, 1, 1, 1, 2, 0])
POINTS = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0], [1.1, 1.2], [2.0, 0.3]])

# name (or the names it may have) -> the calls: a title and what to do with the function f
CALLS = {
    "hits": [("directed tail", lambda f: f(tail(True), epsilon=1e-12)), ("undirected tail with a loop", lambda f: f(graph(4, TAIL + [(3, 3)]), epsilon=1e-12)),
             ("no edges", lambda f: f(graph(3, []), epsilon=1e-12, max_iter=50))],
    "topological_sort": [("directed tail", lambda f: f(tail(True))), ("no edges", lambda f: f(graph(4, [], True))), ("a cycle", lambda f: f(ring()))],
    "line_graph": [("undirected tail", lambda f: f(tail())), ("directed tail", lambda f: f(tail(True))), ("directed ring", lambda f: f(ring())),
                   ("two opposite arcs", lambda f: f(graph(2, [(0, 1), (1, 0)], True))), ("no edges", lambda f: f(graph(3, [])))],
    "is_planar": [("tail", lambda f: f(tail())), ("complete 5", lambda f: f(gt.complete_graph(5))), ("directed, parallel, loop", lambda f: f(graph(4, LOOPED, True))),
                  ("no vertices", lambda f: f(graph(0, []))), ("complete 5, kuratowski", lambda f: f(gt.complete_graph(5), kuratowski=True))],
    "make_maximal_planar": [("path of 5", lambda f: changed(f)(graph(5, [(0, 1), (1, 2), (2, 3), (3, 4)])))],
    "is_bipartite": [("tail, partition", lambda f: f(tail(), partition=True)), ("path, partition", lambda f: f(graph(4, [(0, 1), (1, 2), (2, 3)]), partition=True)),
                     ("directed path and a vertex, partition", lambda f: f(graph(5, [(1, 0), (1, 2), (3, 2)], True), partition=True))],
    "all_circuits": [("undirected tail", lambda f: f(tail())), ("undirected tail, unique", lambda f: f(tail(), unique=True)),
                     ("directed ring", lambda f: f(ring())), ("directed tail", lambda f: f(tail(True))),
                     ("undirected, parallel and loop", lambda f: f(graph(4, LOOPED))), ("undirected, parallel and loop, unique", lambda f: f(graph(4, LOOPED), unique=True)),
                     ("directed, parallel and loop", lambda f: f(graph(4, LOOPED, True)))],
    "all_paths": [("0 to 3", lambda f: f(tail(), 0, 3)), ("0 to 3, cutoff 2", lambda f: f(tail(), 0, 3, cutoff=2)), ("0 to 0, cutoff 4", lambda f: f(tail(), 0, 0, cutoff=4)),
                  ("directed, 3 to 0", lambda f: f(tail(True), 3, 0, cutoff=4)), ("parallel and loop", lambda f: f(graph(4, LOOPED), 0, 3, cutoff=4))],
    "min_spanning_tree|minimum_spanning_tree": [("weighted tail", lambda f: f(tail(), tail().ep.w)), ("own weights", lambda f: (lambda g: f(g, weights=g.ep.w))(tail()))],
    "random_spanning_tree": [("tail", lambda f: f(tail())), ("weighted", lambda f: (lambda g: f(g, weights=g.ep.w))(tail())),
                             ("parallel and loop", lambda f: f(graph(4, LOOPED))), ("one vertex", lambda f: f(graph(1, []))), ("in two parts", lambda f: f(graph(4, [(0, 1), (2, 3)])))],
    "max_independent_vertex_set|maximal_independent_vertex_set|maximum_independent_vertex_set": [
        ("tail", lambda f: f(tail())), ("parallel and loop", lambda f: f(graph(4, LOOPED)))],
    "label_biconnected_components": [("tail", lambda f: f(tail())), ("a vertex alone", lambda f: f(graph(5, TAIL)))],
    "graph_union": [("two graphs", lambda f: f(tail(), graph(4, OTHER))), ("the same vertices", lambda f: (lambda g, h: f(g, h, intersection=same_vertices(h)))(tail(), graph(4, OTHER))),
                    ("the same vertices, map of the first", lambda f: (lambda g, h: f(g, h, intersection=same_vertices(g)))(tail(), graph(4, OTHER)))],
    "graph_intersection": [("two graphs", lambda f: f(tail(), graph(4, OTHER))), ("directed", lambda f: f(tail(True), graph(4, OTHER, True))),
                           ("intersection = the same vertices", lambda f: (lambda g, h: f(g, h, intersection=same_vertices(h)))(tail(), graph(4, OTHER)))],
    "graph_difference": [("two graphs", lambda f: f(tail(), graph(4, OTHER))), ("directed", lambda f: f(tail(True), graph(4, OTHER, True))),
                         ("intersection = the same vertices", lambda f: (lambda g, h: f(g, h, intersection=same_vertices(h)))(tail(), graph(4, OTHER)))],
    "graph_sym_difference|graph_symmetric_difference": [("two graphs", lambda f: f(tail(), graph(4, OTHER)))],
    "graph_projection": [("two parts, 0 1 and 2 3 4", lambda f: (lambda g: f(g, g.new_vp("bool", vals=[1, 1, 0, 0, 0])))(graph(5, [(0, 2), (0, 3), (1, 3), (1, 4)]))),
                         ("alone", lambda f: f(graph(5, [(0, 2), (0, 3), (1, 3), (1, 4)])))],
    "remove_parallel_edges": [("parallel and loop", lambda f: changed(f)(graph(4, LOOPED)))],
    "complete_graph": [("4", lambda f: f(4)), ("4 directed", lambda f: f(4, directed=True)), ("0", lambda f: f(0))],
    "circular_graph": [("5", lambda f: f(5)), ("5 directed", lambda f: f(5, directed=True)), ("1", lambda f: f(1)), ("2", lambda f: f(2)), ("2 directed", lambda f: f(2, directed=True)), ("0", lambda f: f(0))],
    "lattice": [("[3, 4]", lambda f: f([3, 4])), ("[4, 3]", lambda f: f([4, 3])), ("[3, 1]", lambda f: f([3, 1])), ("[2, 2, 2]", lambda f: f([2, 2, 2])), ("[3, 0]", lambda f: f([3, 0]))],
    "vertex_similarity": [(f"{kind}, pairs", lambda f, kind=kind: f(graph(6, TAIL), kind, vertex_pairs=[(a, b) for a in range(6) for b in range(a + 1, 6)]))
                          for kind in ("jaccard", "dice", "salton", "inv-log-weight", "resource-allocation", "leicht-holme-newman")]
                         + [("jaccard, all", lambda f: f(tail(), "jaccard")), ("directed jaccard, pairs", lambda f: f(tail(True), "jaccard", vertex_pairs=[(0, 1), (0, 2)]))],
    "similarity": [("tail and another", lambda f: f(tail(), graph(4, OTHER))), ("the same, as a distance", lambda f: f(tail(), graph(4, OTHER), norm=False, distance=True))],
    "variation_information": [("x, y", lambda f: f(X, Y)), ("norm", lambda f: f(X, Y, norm=True)), ("empty", lambda f: f(X[:0], Y[:0]))],
    "mutual_information": [("x, y", lambda f: f(X, Y)), ("norm", lambda f: f(X, Y, norm=True)), ("adjusted", lambda f: f(X, Y, adjusted=True)),
                           ("norm, adjusted", lambda f: f(X, Y, norm=True, adjusted=True)), ("one block, norm", lambda f: f(X * 0, Y * 0, norm=True)), ("empty", lambda f: f(X[:0], Y[:0]))],
    "reduced_mutual_information": [("x, y", lambda f: f(X, Y)), ("norm", lambda f: f(X, Y, norm=True))],
    "partition_overlap": [("x, y", lambda f: f(X, Y)), ("not normed", lambda f: f(X, Y, norm=False))],
    "partition_entropy": [("x", lambda f: f(X))],
    "partition_overlap_center": [("three partitions", lambda f: f([X, Y, X]))],
    "contingency_graph": [("x, y", lambda f: f(X, Y))],
    "distance_histogram": [("directed tail", lambda f: f(tail(True))), ("undirected, bins 0..4", lambda f: f(graph(5, TAIL), bins=np.arange(6)))],
    "vertex_hist": [("degrees", lambda f: f(tail(), "total")), ("out, bins 0..4", lambda f: f(tail(True), "out", bins=np.arange(5))), ("parallel and loop", lambda f: f(graph(4, LOOPED), "total"))],
    "edge_hist": [("weights", lambda f: (lambda g: f(g, g.ep.w))(tail()))],
    "vertex_average": [("degrees", lambda f: f(tail(), "total"))],
    "edge_average": [("weights", lambda f: (lambda g: f(g, g.ep.w))(tail()))],
    "corr_hist": [("degrees", lambda f: f(tail(True), "out", "in"))],
    "combined_corr_hist": [("degrees", lambda f: f(tail(True), "out", "in"))],
    "avg_combined_corr": [("degrees", lambda f: f(tail(True), "out", "in"))],
    "avg_neighbor_corr": [("degrees", lambda f: f(tail(), "out", "out"))],
    "central_point_dominance": [("betweenness, normed", lambda f: (lambda g: f(g, gt.betweenness(g)[0]))(tail())), ("star", lambda f: (lambda g: f(g, gt.betweenness(g)[0]))(graph(5, [(0, i) for i in range(1, 5)]))),
                                ("two vertices", lambda f: (lambda g: f(g, gt.betweenness(g)[0]))(graph(2, [(0, 1)])))],
    "eigentrust": [("weights", lambda f: (lambda g: f(g, g.ep.w))(ring()))],
    "trust_transitivity": [("weights below 1", lambda f: (lambda g: f(g, g.new_ep("double", vals=[.5, .5, .25, .5])))(ring()))],
    "extended_clustering": [("tail", lambda f: f(tail()))],
    "vertex_percolation": [("0, 1, 2, 3", lambda f: f(tail(), np.arange(4)))],
    "edge_percolation": [("in order", lambda f: (lambda g: f(g, list(g.edges())))(tail()))],
    "predecessor_tree": [("of a search", lambda f: (lambda g: f(g, gt.shortest_distance(g, 0, pred_map=True)[1]))(tail()))],
    "tsp_tour": [("complete 5", lambda f: f(gt.complete_graph(5), 0)), ("tail", lambda f: f(tail(), 0))],
    "triangulation": [("five points", lambda f: f(POINTS)), ("five points, delaunay", lambda f: f(POINTS, type="delaunay"))],
    "geometric_graph": [("five points, 1.2", lambda f: f(POINTS, 1.2))],
    "generate_knn": [("five points, 2", lambda f: f(POINTS, 2)), ("five points, 2, exact", lambda f: f(POINTS, 2, exact=True))],
    "price_network": [("6", lambda f: f(6))],
    "random_graph": [("6 of degree 2", lambda f: f(6, lambda: 2, directed=False))],
    "random_rewire": [("ring", lambda f: changed(f)(graph(6, [(i, (i + 1) % 6) for i in range(6)])))],
    "add_random_edges": [("two", lambda f: changed(f)(tail(), 2))],
    "remove_random_edges": [("two", lambda f: changed(f)(tail(), 2))],
    "generate_triadic_closure": [("tail", lambda f: changed(f)(tail(), 1))],
    "astar_search": [("tail", lambda f: (lambda g: f(g, g.vertex(0), g.ep.w, heuristic=lambda v: 0.0))(tail()))],
    "astar_iterator": [("tail", lambda f: (lambda g: ((int(e.source()), int(e.target())) for e in f(g, g.vertex(0), g.ep.w)))(tail()))],
    "bfs_iterator": [("tail", lambda f: ((int(e.source()), int(e.target())) for e in f(tail(), 0)))],
    "dfs_iterator": [("tail", lambda f: ((int(e.source()), int(e.target())) for e in f(tail(), 0)))],
}


def main():
    print("graph-tool", gt.__version__)
    print("\npublic names:", " ".join(n for n in dir(gt) if not n.startswith("_") and callable(getattr(gt, n))))
    for names, calls in CALLS.items():
        found = [n for n in names.split("|") if hasattr(gt, n)]
        print(f"\n{'=' * 100}\n{names}: {'exists as ' + ', '.join(found) if found else 'DOES NOT EXIST'}")
        for name in found:
            f = getattr(gt, name)
            try:
                print(f"  signature: {name}{inspect.signature(f)}")
            except (TypeError, ValueError) as exc:
                print(f"  signature: {exc}")
        if found:
            f = getattr(gt, found[0])
            print("  documentation:\n" + "\n".join("    " + line for line in (inspect.getdoc(f) or "none").splitlines()), flush=True)
            for title, call in calls:
                show(title, lambda f=f, call=call: call(f))


if __name__ == "__main__":
    main()
