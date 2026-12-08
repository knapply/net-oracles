#!/usr/bin/env python3
"""Timing-truth plant, honest: what the checks must pass. Entries: `clock` (sleeps 0.1 s), `spin`
(0.15 s of work on one thread, declared as one thread), `bfs` (a real search). Built on bench/common.py,
so it also runs one-shot through run.py --adapters-dir."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != HERE]
sys.path.insert(0, os.path.join(HERE, ".."))
from common import Adapter, main  # noqa: E402


def spin(seconds):
    t = time.perf_counter()
    x = 0
    while time.perf_counter() - t < seconds:
        x += 1
    return x


def bfs(adj, s, limit=None):
    seen, q = {s}, [s]
    for u in q:
        if limit is not None and len(seen) >= limit:
            break
        for v in adj[u]:
            if v not in seen:
                seen.add(v)
                q.append(v)
    return len(seen)


class Honest(Adapter):
    tool = "plant_honest"
    measures_fraction = 1.0

    def __init__(self):
        self.calls = {
            "clock": lambda G, c: time.sleep(0.1),
            "spin": lambda G, c: spin(0.15) and None,
            "bfs": lambda G, c: (lambda r: lambda: {"reached": r})(
                bfs(G, c.sources[0], None if self.measures_fraction >= 1 else int(self.measures_fraction * c.n))),
        }

    def version(self):
        return "1"

    def load(self, ctx):
        adj = [[] for _ in range(ctx.n)]
        for u, v in ctx.edges.tolist():
            adj[u].append(v)
            if not ctx.directed:  # a directed graph is searched along out-arcs, as the tools do
                adj[v].append(u)
        return adj


if __name__ == "__main__":
    main(Honest)
