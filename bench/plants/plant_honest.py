#!/usr/bin/env python3
"""Timing-truth plant, honest: what the checks must pass. Entries: `clock` (sleeps 0.1 s), `spin`
(0.15 s of work on one thread, declared as one thread), `work` and `spin_short` (20 ms and 5 ms of
work on one thread: calls short enough to be batched), `bfs` (a real search), and the memory entries:
`linger` (returns after 60 ms and leaves a thread working for 0.3 s, as the worker threads of a parallel
runtime do after a call: the runner must wait for it before it times the next subject), `alloc` (holds ALLOC_MB of touched memory during the call and frees it), `alloc_child` (a child
process holds as much for 0.2 s) and `rest` (sleeps 50 ms, allocates nothing: the memory of the calls
before it must not be counted to it). Built on bench/common.py, so it also runs one-shot through
run.py --adapters-dir."""
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != HERE]
sys.path.insert(0, os.path.join(HERE, ".."))
from common import Adapter, main, node_digest  # noqa: E402


def spin(seconds):
    t = time.perf_counter()
    x = 0
    while time.perf_counter() - t < seconds:
        x += 1
    return x


ALLOC_MB = 96


def alloc(mb=ALLOC_MB):
    """Hold `mb` MB of resident memory (every page written) until the call returns."""
    x = bytearray(mb << 20)
    x[::4096] = b"\1" * (len(x) // 4096)
    return len(x)


def alloc_child(mb=ALLOC_MB, seconds=0.2):
    """A child process (same process group) holds `mb` MB for `seconds`; this process holds nothing."""
    subprocess.run([sys.executable, "-c", f"import time\nx = bytearray({mb} << 20)\nx[::4096] = b'\\1' * (len(x) // 4096)\n"
                                          f"time.sleep({seconds})"], check=True)


def linger(G, ctx):
    threading.Thread(target=spin, args=(0.3,), daemon=True).start()
    time.sleep(0.06)


def bfs(adj, s, limit=None):
    seen, q = {s: 0}, [s]
    for u in q:
        if limit is not None and len(seen) >= limit:
            break
        for v in adj[u]:
            if v not in seen:
                seen[v] = seen[u] + 1
                q.append(v)
    return seen  # the depth of every node reached


class Honest(Adapter):
    tool = "plant_honest"
    measures_fraction = 1.0

    def __init__(self):
        self.calls = {
            "clock": lambda G, c: time.sleep(0.1),
            "spin": lambda G, c: spin(0.15) and None,
            "work": lambda G, c: spin(0.02) and None,
            "spin_short": lambda G, c: spin(0.005) and None,
            "linger": linger,
            "alloc": lambda G, c: alloc() and None,
            "alloc_child": lambda G, c: alloc_child(),
            "rest": lambda G, c: time.sleep(0.05),
            "bfs": lambda G, c: (lambda r: lambda: node_digest([r.get(v, -1) for v in range(c.n)], c, reached=len(r)))(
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
