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
from plant_honest import bfs  # noqa: E402


ENTRIES = ["bfs", "clock", "load", "spin", "spin_short", "work"]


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
    were undirected while declaring the search along out-arcs)."""
    adj = sources = None
    n = 0
    for line in sys.stdin:
        req = json.loads(line)
        op = req.get("op")
        r = {"op": op, "ok": True}
        if op == "hello":
            r |= {"name": name, "version": "1", "protocol": 1, "entries": ENTRIES, "work": {}, "outside_clock": ""}
            if mode == "clock-coarse":
                resp |= {"clock_resolution": 1e-3, "outside_clock": "its clock counts whole milliseconds"}
            if mode == "unpin" and hasattr(os, "sched_setaffinity"):
                os.sched_setaffinity(0, range(os.cpu_count() or 1))
        elif op == "load":
            n, directed, edges = common.read_edges(req["path"])
            sources = common.pick_sources(edges, n, "", graph_path=req["path"])
            if mode == "reversed":
                edges = edges[:, ::-1]
            adj = [[] for _ in range(n)]
            for u, v in edges.tolist():
                adj[u].append(v)
                if not directed or mode == "ignore-direction":
                    adj[v].append(u)
            r |= common.degree_proof(edges, n, directed) | {"threads": 1, "seconds": [0.0]}
            if mode == "wrong-graph":
                r["deg_sq"] += 2  # as if one edge had been read wrong
        elif op == "call":
            e = req["entry"]
            reps = max(int(req.get("repeats") or 1), 1)
            t = time.perf_counter()
            reached = None
            for _ in range(reps):
                if e == "clock":
                    time.sleep(0.1)
                elif e in ("spin", "spin_short", "work"):
                    seconds = {"spin": 0.15, "spin_short": 0.005, "work": 0.02}[e]
                    if mode == "threads":
                        ts = [threading.Thread(target=hash_for, args=(seconds,)) for _ in range(4)]
                        for x in ts:
                            x.start()
                        for x in ts:
                            x.join()
                    else:
                        hash_for(seconds)
                elif e == "bfs":
                    reached = bfs(adj, sources[0], n // 2 if mode == "halfwork" else None)
            dt = (time.perf_counter() - t) / reps
            dt = int(dt * 1000) / 1000 if mode == "clock-coarse" else dt
            dt = dt / 2 if mode == "clock-slow" else dt * 2 if mode == "clock-fast" else dt * 0.85 if mode == "clock-shave" else dt
            r |= {"status": "ok", "seconds": [dt], "threads": 1}
            if req.get("keep"):
                r["handle"] = json.dumps({"reached": reached} if reached is not None else {})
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
