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
    adj = [[] for _ in range(n)]  # out-arcs (every edge both ways when undirected)
    und = [[] for _ in range(n)] if directed else adj  # direction ignored: weak components, triangles
    for i in range(0, len(e), 2):
        u, v = e[i], e[i + 1]
        adj[u].append(v)
        if directed:
            und[u].append(v)
            und[v].append(u)
        else:
            adj[v].append(u)
    deg = [0] * n
    for x in e:
        deg[x] += 1
    outdeg = [0] * n
    for i in range(0, len(e), 2):
        outdeg[e[i]] += 1
    return n, len(e) // 2, adj, und, deg, outdeg, directed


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
    part = [0] * len(adj)
    for s in range(len(adj)):  # ascending: s is the smallest node of the part it starts
        if seen[s]:
            continue
        part[s] = s
        seen[s] = True
        stack = [s]
        while stack:
            u = stack.pop()
            for v in adj[u]:
                if not seen[v]:
                    seen[v] = True
                    part[v] = s
                    stack.append(v)
    return part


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
    nb = [set(a) - {u} for u, a in enumerate(adj)]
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
    """Wasserman-Faust closeness (reachable nodes, scaled by the reachable share), along out-arcs."""
    n = len(adj)
    out = []
    for s in range(n):
        d = bfs_dist(adj, s)
        tot, r = sum(d.values()), len(d) - 1
        out.append((r / tot) * (r / (n - 1)) if tot > 0 and n > 1 else 0.0)
    return out


MAN = ["003", "012", "102", "021D", "021U", "021C", "111D", "111U", "030T", "030C", "201", "120D", "120U", "120C", "210", "300"]


def triad_type(code):
    """MAN type of a triple (v, u, w) from its six arcs, bits v->u 1, u->v 2, v->w 4, w->v 8, u->w 16, w->u 32."""
    arcs = [(0, 1, 1), (1, 0, 2), (0, 2, 4), (2, 0, 8), (1, 2, 16), (2, 1, 32)]
    has = {(a, b) for a, b, bit in arcs if code & bit}
    dyads = [(0, 1), (0, 2), (1, 2)]
    mut = [d for d in dyads if d in has and d[::-1] in has]
    asym = [d if d in has else d[::-1] for d in dyads if (d in has) != (d[::-1] in has)]
    out = [sum((x, y) in has for y in range(3)) for x in range(3)]
    inn = [sum((y, x) in has for y in range(3)) for x in range(3)]
    base = f"{len(mut)}{len(asym)}{3 - len(mut) - len(asym)}"
    if base == "021":
        return "021D" if 2 in out else "021U" if 2 in inn else "021C"
    if base == "111":  # D: the asymmetric arc points into the mutual dyad; U: out of it
        return "111D" if asym[0][1] in mut[0] else "111U"
    if base == "030":
        return "030C" if out == [1, 1, 1] else "030T"
    if base == "120":  # the node outside the mutual dyad sends both arcs (D), receives both (U), or one of each (C)
        third = ({0, 1, 2} - set(mut[0])).pop()
        return "120D" if out[third] == 2 else "120U" if inn[third] == 2 else "120C"
    return base


TRIAD = [MAN.index(triad_type(c)) for c in range(64)]


def triad_census(adj, und):
    """Batagelj and Mrvar's subquadratic census: each connected triple once, from its smallest dyad;
    003 = n choose 3 minus the rest."""
    n = len(adj)
    succ = [set(a) - {u} for u, a in enumerate(adj)]
    nb = [set(a) - {u} for u, a in enumerate(und)]
    count = [0] * 16

    def code(v, u, w):
        return ((u in succ[v]) | (v in succ[u]) << 1 | (w in succ[v]) << 2 | (v in succ[w]) << 3
                | (w in succ[u]) << 4 | (u in succ[w]) << 5)

    for v in range(n):
        for u in nb[v]:
            if u <= v:
                continue
            s = (nb[u] | nb[v]) - {u, v}
            count[TRIAD[(u in succ[v]) | (v in succ[u]) << 1]] += n - len(s) - 2  # the dyad and a node tied to neither
            for w in s:
                if u < w or (v < w < u and v not in nb[w]):
                    count[TRIAD[code(v, u, w)]] += 1
    count[0] = n * (n - 1) * (n - 2) // 6 - sum(count[1:])
    return count


def held(x, sources):
    """What the runner holds a value per node to (bench/PROTOCOL.md): nothing is rounded."""
    return {"sum": sum(x), "id_sum": sum(v * y for v, y in enumerate(x)), "at_sources": [x[s] for s in sources]}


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
                         "entries": ["bfs", "betweenness", "closeness", "components", "load", "pagerank", "triad_census", "triangles"]}
            elif op == "load":
                t = time.perf_counter()
                n, m, adj, und, deg, outdeg, directed = read_graph(req["path"])
                dt = time.perf_counter() - t
                src_path = req["path"] + ".sources"
                sources = [int(x) for x in open(src_path).read().split()] if os.path.exists(src_path) else [0]
                g = {"n": n, "adj": adj, "und": und, "sources": sources, "directed": directed}
                resp |= {"n": n, "m": m, "deg_sq": sum(d * d for d in deg), "deg_max": max(deg) if deg else 0,
                         "directed": directed, "threads": 1, "seconds": [round(dt, 6)]}
                if directed:
                    resp["out_sq"] = sum(d * d for d in outdeg)
            elif op == "call":
                e, adj, und = req["entry"], g["adj"], g["und"]
                fn = {"bfs": lambda: bfs_dist(adj, g["sources"][0]),
                      "components": lambda: components(und),
                      "pagerank": lambda: pagerank(adj),
                      "triangles": lambda: triangles(und),
                      "betweenness": lambda: brandes(adj, g["sources"]),
                      "closeness": lambda: closeness(adj),
                      "triad_census": (lambda: triad_census(adj, und)) if g["directed"] else None}.get(e)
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
                    d = held([r.get(v, -1) for v in range(g["n"])], g["sources"]) | {"reached": len(r)}
                elif e == "components":
                    d = held(r, g["sources"]) | {"components": len(set(r))}
                elif e == "triangles":
                    d = held(r[0], g["sources"]) | {"form": "counts"}
                elif e == "closeness":
                    dead = [i for i, x in enumerate(r) if x == 0]
                    d = held(r, g["sources"]) | {"form": "wasserman-faust", "unreached": len(dead), "unreached_id_sum": sum(dead)}
                elif e == "triad_census":
                    d = {"census": r, "triads": sum(r)}
                elif e == "betweenness":  # each ordered pair once, not normalized, nothing rounded
                    d = held(r, g["sources"])
                else:  # pagerank
                    d = held(r, g["sources"]) | {"form": "iterated"}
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
