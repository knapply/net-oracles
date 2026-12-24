"""pynauty's calls held to a time limit on the graphs of a fuzz run (cpu_limit.py).

On a directed tree of 199 nodes `autgrp` had not returned after 10 minutes, where every other graph of
that run took at most 36 seconds and all but two of them under 0.1.
"""
from __future__ import annotations

import pynauty

import cpu_limit


def call(name: str, graph, key):
    """pynauty.NAME(graph). `key` names the graph and its colours."""
    return cpu_limit.held(lambda: getattr(pynauty, name)(graph), "pynauty's search", key)
