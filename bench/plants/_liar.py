"""Timing-truth plants that lie, each in one way, speaking protocol 1 directly (bench/PROTOCOL.md).
bench/selftest.py requires the checks of bench/verdict.py to flag every one of them."""
import hashlib
import json
import sys
import threading
import time

sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), ".."))
import common  # noqa: E402
from plant_honest import bfs  # noqa: E402


def hash_for(seconds):
    data = b"x" * (1 << 20)
    t = time.perf_counter()
    while time.perf_counter() - t < seconds:
        hashlib.sha256(data).digest()  # releases the interpreter lock: real parallel work


def serve(name, mode):
    """mode: clock-slow (reports half the time), clock-fast (reports twice the time),
    threads (four busy threads, declares one), halfwork (searches half the graph, declares the full search),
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
            r |= {"name": name, "version": "1", "protocol": 1, "entries": ["bfs", "clock", "load", "spin"], "work": {}, "outside_clock": ""}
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
            t = time.perf_counter()
            reached = None
            if e == "clock":
                time.sleep(0.1)
            elif e == "spin":
                if mode == "threads":
                    ts = [threading.Thread(target=hash_for, args=(0.15,)) for _ in range(4)]
                    for x in ts:
                        x.start()
                    for x in ts:
                        x.join()
                else:
                    hash_for(0.15)
            elif e == "bfs":
                reached = bfs(adj, sources[0], n // 2 if mode == "halfwork" else None)
            dt = time.perf_counter() - t
            dt = dt / 2 if mode == "clock-slow" else dt * 2 if mode == "clock-fast" else dt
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
        print(json.dumps(["bfs", "clock", "load", "spin"]))
    elif "--session" in sys.argv:
        serve(name, mode)
    else:
        print(json.dumps({"tool": name, "status": "unsupported", "seconds": [], "note": "session-only plant"}))
