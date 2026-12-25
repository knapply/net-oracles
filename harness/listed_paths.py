"""Shortest paths listed one by one, for networks with an arc of length 0 or below.

A shortest path is a path: it visits no node twice, so between two nodes there are finitely many
whatever the lengths, as long as no cycle is of negative length. The usual count (sigma(s, v)
sigma(v, t) wherever d(s, v) + d(v, t) = d(s, t)) counts shortest walks, which is the same number
when every length is positive. With an arc of length 0 it is not: on the path 0 - 1 - 2 with
lengths 1 and 0 the walk 0 - 1 - 2 - 1 is as short as the path 0 - 1, and the test puts node 2
between 0 and 1.

Used by core_definition_oracle and centrality_extra_definition_oracle; roles_definition_oracle
lists the paths of its edge betweenness by a search of its own, which
scripts/tests/test_definition_rules.py holds against this one.
"""

from __future__ import annotations

MAX_STEPS = 2_000_000       # path steps before listing gives up


class TooMany(Exception):
    """More than MAX_STEPS steps: no value is written."""


def from_source(n, arcs, d, s, budget):
    """(count, through) of the shortest paths from s. `arcs[u]` is a list of (v, length, copies),
    `copies` the number of arcs of that length taken as distinct; `d` the exact distances from s
    (None: not reached). count[t] is the number of shortest s-t paths, through[t] = {x: how many of
    them hold x}, where x is a node between s and t or an arc (u, v). `budget` is a list with the
    number of steps left, shared by the sources of one network."""
    tight = [[(v, c) for v, length, c in arcs[u] if d[v] is not None and d[u] + length == d[v]]
             if d[u] is not None else [] for u in range(n)]
    count = [0] * n
    through = [{} for _ in range(n)]
    on_path = [False] * n
    on_path[s] = True
    nodes, copies = [s], [1]
    stack = [iter(tight[s])]
    while stack:
        step = next(stack[-1], None)
        if step is None:
            stack.pop()
            on_path[nodes.pop()] = False
            copies.pop()
            continue
        v, c = step
        if on_path[v]:
            continue
        budget[0] -= len(nodes)
        if budget[0] < 0:
            raise TooMany
        k = copies[-1] * c
        count[v] += k
        t = through[v]
        for x in nodes[1:]:
            t[x] = t.get(x, 0) + k
        for x in zip(nodes, nodes[1:] + [v]):
            t[x] = t.get(x, 0) + k
        on_path[v] = True
        nodes.append(v)
        copies.append(k)
        stack.append(iter(tight[v]))
    return count, through
