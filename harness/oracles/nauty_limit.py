"""pynauty's calls held to a time limit on the graphs of a fuzz run (cpu_limit.py), and to what nauty asks of its input.

nauty wants its option `digraph` for a directed graph and for any graph with loops (F462), and pynauty sets it from
`directed` alone: `looped` says when an undirected graph has to be given as a directed one, every edge both ways, and
`call` refuses a graph with a loop that is not, so that no script can leave it out (scripts/tests/test_nauty_loops.py).

On a tree of 199 nodes given as a digraph (nauty_reduce.py now gives an undirected graph in its place) `autgrp` had not returned after 10 minutes, where every other graph of
that run took at most 36 seconds and all but two of them under 0.1.
"""
from __future__ import annotations

import pynauty

import cpu_limit


def looped(adjacency: dict) -> bool:
    """Whether a node is its own neighbour."""
    return any(v in w for v, w in adjacency.items())


def call(name: str, graph, key):
    """pynauty.NAME(graph). `key` names the graph and its colours."""
    if not graph.directed and looped(graph.adjacency_dict):
        raise ValueError("nauty takes a graph with a loop only as a directed one (F462)")
    return cpu_limit.held(lambda: getattr(pynauty, name)(graph), "pynauty's search", key)
