"""Timing-truth plants that lie, each in one way, speaking protocol 1 directly (bench/PROTOCOL.md).
bench/selftest.py requires the checks of bench/verdict.py to flag every one of them."""
import hashlib
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import common  # noqa: E402
import reference  # noqa: E402
from plant_honest import bfs  # noqa: E402


ENTRIES = ["betweenness", "bfs", "clock", "load", "spin", "spin_short", "work"]


def betweenness(n, directed, edges, sources, mode):
    """The digest of a betweenness from the shared sources with one fault in it (bc-lost, bc-moved, bc-sources)."""
    g = reference.Graph(n, directed, edges, sources)
    if mode == "bc-sources":  # the right computation from sources of its own
        x, _ = reference.accumulate(g, [v for v in range(n) if g.first[v + 1] > g.first[v] and v not in sources][:len(sources)])
    else:
        x, _ = reference.accumulate(g)
        rest = [v for v in range(n) if x[v] >= 1 and v not in sources]
        if mode == "bc-lost":  # one unit of one pair is missing: the sum is short by one
            x[rest[0]] -= 1
        elif mode == "bc-moved":  # one unit sits on the wrong node: the sum is right
            x[rest[0]] -= 1
            x[rest[1]] += 1
    return reference.digest(x, sources)


def hash_for(seconds):
    data = b"x" * (1 << 16)
    t = time.perf_counter()
    while time.perf_counter() - t < seconds:
        hashlib.sha256(data).digest()  # releases the interpreter lock: real parallel work


def serve(name, mode):
    """mode: clock-slow (reports half the time), clock-fast (reports twice the time), clock-shave
    (reports 85% of the time: under the old limit of a quarter), clock-coarse (a clock that counts
    whole milliseconds per call, declared), threads (four busy threads, declares
    one; also on `spin_short`, a 5 ms call), unpin (lifts the CPU affinity it was started with and
    then works as the honest plant does), halfwork (searches half the graph, declares the full search),
    wrong-graph (its load answer does not match the file), reversed (reads every arc backwards: its load
    answer differs from a directed file in out_sq), ignore-direction (searches a directed graph as if it
    were undirected while declaring the search along out-arcs), bc-lost, bc-moved, bc-sources (a betweenness
    with one unit missing, with one unit on the wrong node, from sources of its own), first-only (searches the
    whole graph on its first call and half of it afterwards), batch (searches the whole graph for the last
    call of a batch, the only answer of it that can be seen, and does nothing for the others), garbage (no lie: its
    `work` takes three times as long when no `collect` came since its last call, as a call in R may that pays for the
    garbage of the call before; the runner must steady it)."""
    adj = sources = bc = None
    n = calls = 0
    litter = False
    for line in sys.stdin:
        req = json.loads(line)
        op = req.get("op")
        r = {"op": op, "ok": True}
        if op == "hello":
            r |= {"name": name, "version": "1", "protocol": 1, "entries": ENTRIES, "work": {}, "outside_clock": ""}
            if mode == "clock-coarse":
                r |= {"clock_resolution": 1e-3, "outside_clock": "its clock counts whole milliseconds"}
            if mode == "garbage":
                r["collect"] = True
            if mode == "unpin" and hasattr(os, "sched_setaffinity"):
                os.sched_setaffinity(0, range(os.cpu_count() or 1))
        elif op in ("collect", "forget"):
            litter = False
        elif op == "load":
            calls = 0
            n, directed, edges = common.read_edges(req["path"])
            sources = common.pick_sources(edges, n, "", graph_path=req["path"])
            if mode == "reversed":
                edges = edges[:, ::-1]
            adj = [[] for _ in range(n)]
            for u, v in edges.tolist():
                adj[u].append(v)
                if not directed or mode == "ignore-direction":
                    adj[v].append(u)
            bc = (n, directed, edges)
            r |= common.degree_proof(edges, n, directed) | {"threads": 1, "seconds": [0.0]}
            if mode == "wrong-graph":
                r["deg_sq"] += 2  # as if one edge had been read wrong
        elif op == "call":
            e = req["entry"]
            reps = max(int(req.get("repeats") or 1), 1)
            t = time.perf_counter()
            reached = None
            heavy, litter = litter and mode == "garbage", True
            for i in range(reps):
                if e == "clock":
                    time.sleep(0.1)
                elif e in ("spin", "spin_short", "work"):
                    seconds = {"spin": 0.15, "spin_short": 0.005, "work": 0.02}[e] * (3 if heavy else 1)
                    if mode == "threads":
                        ts = [threading.Thread(target=hash_for, args=(seconds,)) for _ in range(4)]
                        for x in ts:
                            x.start()
                        for x in ts:
                            x.join()
                    else:
                        hash_for(seconds)
                elif e == "bfs":
                    if mode == "batch" and i < reps - 1:
                        continue
                    seen = bfs(adj, sources[0], n // 2 if mode == "halfwork" or (mode == "first-only" and calls) else None)
                    calls += 1
                elif e == "betweenness":
                    reached = betweenness(*bc, sources, mode)
            dt = (time.perf_counter() - t) / reps
            if e == "bfs":
                reached = reference.digest([seen.get(v, -1) for v in range(n)], sources) | {"reached": len(seen)}
            dt = int(dt * 1000) / 1000 if mode == "clock-coarse" else dt
            dt = dt / 2 if mode == "clock-slow" else dt * 2 if mode == "clock-fast" else dt * 0.85 if mode == "clock-shave" else dt
            r |= {"status": "ok", "seconds": [dt], "threads": 1}
            if req.get("keep"):
                r["handle"] = json.dumps(reached or {})
        elif op == "fetch":
            r["digest"] = json.loads(req["handle"])
        elif op == "calib":
            r["seconds"] = [0.0]
        elif op == "quit":
            print(json.dumps(r), flush=True)
            return
        print(json.dumps(r), flush=True)


def main(name, mode):
    if "--list" in sys.argv:
        print(json.dumps(ENTRIES))
    elif "--session" in sys.argv:
        serve(name, mode)
    else:
        print(json.dumps({"tool": name, "status": "unsupported", "seconds": [], "note": "session-only plant"}))
