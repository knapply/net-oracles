#!/usr/bin/env python3
"""Example candidate: plain Python reference implementations behind protocol 1 (bench/PROTOCOL.md).

Standard library only. Reads the NETEDGE1 edge file itself and answers JSON lines on stdin/stdout.
"""
import array
import json
import math
import os
import sys
import time
from collections import deque


def read_graph(path):
    with open(path, "rb") as f:
        head = f.read(24)
        if head[:8] != b"NETEDGE1":
            raise ValueError("not an edge file")
        n = int.from_bytes(head[8:16], "little")
        directed = bool(int.from_bytes(head[16:24], "little"))
        e = array.array("I")
        e.frombytes(f.read())
    if sys.byteorder != "little":
        e.byteswap()
    adj = [[] for _ in range(n)]
    for i in range(0, len(e), 2):
        u, v = e[i], e[i + 1]
        adj[u].append(v)
        if not directed:
            adj[v].append(u)
    deg = [0] * n
    for x in e:
        deg[x] += 1
    return n, len(e) // 2, adj, deg


def bfs_dist(adj, s):
    dist = {s: 0}
    q = deque([s])
    while q:
        u = q.popleft()
        du = dist[u] + 1
        for v in adj[u]:
            if v not in dist:
                dist[v] = du
                q.append(v)
    return dist


def components(adj):
    seen = [False] * len(adj)
    k = 0
    for s in range(len(adj)):
        if seen[s]:
            continue
        k += 1
        seen[s] = True
        stack = [s]
        while stack:
            u = stack.pop()
            for v in adj[u]:
                if not seen[v]:
                    seen[v] = True
                    stack.append(v)
    return k


def pagerank(adj, alpha=0.85, tol=1e-6, max_iter=100):
    """Power iteration; dangling mass spread uniformly; stop when the L1 change is below n * tol."""
    n = len(adj)
    x = [1.0 / n] * n
    for _ in range(max_iter):
        nxt = [0.0] * n
        dangling = 0.0
        for u in range(n):
            d = len(adj[u])
            if d:
                share = alpha * x[u] / d
                for v in adj[u]:
                    nxt[v] += share
            else:
                dangling += x[u]
        add = (1.0 - alpha) / n + alpha * dangling / n
        nxt = [y + add for y in nxt]
        err = sum(abs(a - b) for a, b in zip(nxt, x))
        x = nxt
        if err < n * tol:
            break
    return x


def triangles(adj):
    nb = [set(a) for a in adj]
    tri = [0] * len(adj)
    for u in range(len(adj)):
        for v in nb[u]:
            if v > u:
                for w in nb[u] & nb[v]:
                    if w > v:
                        tri[u] += 1
                        tri[v] += 1
                        tri[w] += 1
    return tri, nb


def brandes(adj, sources):
    """Betweenness accumulated from the given sources (unnormalized, each ordered pair once)."""
    bc = [0.0] * len(adj)
    for s in sources:
        stack, pred, sigma, dist = [], {s: []}, {s: 1}, {s: 0}
        q = deque([s])
        while q:
            u = q.popleft()
            stack.append(u)
            for v in adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    sigma[v] = 0
                    pred[v] = []
                    q.append(v)
                if dist[v] == dist[u] + 1:
                    sigma[v] += sigma[u]
                    pred[v].append(u)
        delta = dict.fromkeys(stack, 0.0)
        while stack:
            w = stack.pop()
            for u in pred[w]:
                delta[u] += sigma[u] / sigma[w] * (1 + delta[w])
            if w != s:
                bc[w] += delta[w]
    return bc


def closeness(adj):
    """Wasserman-Faust closeness (reachable nodes, scaled by the reachable share)."""
    n = len(adj)
    out = []
    for s in range(n):
        d = bfs_dist(adj, s)
        tot, r = sum(d.values()), len(d) - 1
        out.append((r / tot) * (r / (n - 1)) if tot > 0 and n > 1 else 0.0)
    return out


def sig(x):
    return float(f"{x:.6g}")


def vec(xs):
    return {"sum": sig(sum(xs)), "max": sig(max(xs)) if xs else 0.0}


def main():
    out = sys.stdout
    g = None
    results, k = {}, 0
    for line in sys.stdin:
        if not line.strip():
            continue
        req = json.loads(line)
        op = req.get("op")
        resp = {"op": op, "ok": True}
        try:
            if op == "hello":
                resp |= {"name": "example-candidate", "version": "1", "protocol": 1, "outside_clock": "",
                         "entries": ["bfs", "betweenness", "closeness", "components", "load", "pagerank", "triangles"]}
            elif op == "load":
                t = time.perf_counter()
                n, m, adj, deg = read_graph(req["path"])
                dt = time.perf_counter() - t
                src_path = req["path"] + ".sources"
                sources = [int(x) for x in open(src_path).read().split()] if os.path.exists(src_path) else [0]
                g = {"n": n, "adj": adj, "sources": sources}
                resp |= {"n": n, "m": m, "deg_sq": sum(d * d for d in deg), "deg_max": max(deg) if deg else 0,
                         "threads": 1, "seconds": [round(dt, 6)]}
            elif op == "call":
                e, adj = req["entry"], g["adj"]
                fn = {"bfs": lambda: bfs_dist(adj, g["sources"][0]),
                      "components": lambda: components(adj),
                      "pagerank": lambda: pagerank(adj),
                      "triangles": lambda: triangles(adj),
                      "betweenness": lambda: brandes(adj, g["sources"]),
                      "closeness": lambda: closeness(adj)}.get(e)
                if fn is None:
                    resp |= {"status": "unsupported", "seconds": []}
                else:
                    times = []
                    for _ in range(max(int(req.get("repeats") or 1), 1)):
                        t = time.perf_counter()
                        r = fn()
                        times.append(time.perf_counter() - t)
                    resp |= {"status": "ok", "seconds": times, "threads": 1}
                    if req.get("keep"):
                        k += 1
                        results[str(k)] = (e, r)
                        resp["handle"] = str(k)
            elif op == "fetch":
                e, r = results.pop(str(req["handle"]))
                if e == "bfs":
                    d = {"reached": len(r)}
                elif e == "components":
                    d = {"components": r}
                elif e == "triangles":
                    tri, nb = r
                    cc = [2 * t / (len(s) * (len(s) - 1)) if len(s) > 1 else 0.0 for t, s in zip(tri, nb)]
                    d = {"triangles": sum(tri) // 3, "clustering_mean": sig(sum(cc) / max(len(cc), 1))}
                else:
                    d = vec(r)
                resp["digest"] = d
            elif op == "calib":
                t = time.perf_counter()
                resp["seconds"] = [time.perf_counter() - t]
            elif op == "quit":
                print(json.dumps(resp), file=out, flush=True)
                return
            else:
                resp |= {"ok": False, "error": "unknown op"}
        except Exception as ex:
            resp |= {"ok": False, "status": "error", "seconds": [], "note": f"{type(ex).__name__}: {ex}"[:200]}
        print(json.dumps(resp), file=out, flush=True)


if __name__ == "__main__":
    main()
