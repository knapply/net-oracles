#!/usr/bin/env python3
"""The bench references a second time, each from the definition of its measure.

    python3 bench/definitions.py --cache DIR [--groups d8,g12,...]   # write bench/results/reference-definitions.json

bench/reference.py computes what every answer must be with methods that scale (bit-parallel searches,
Brandes' accumulation, a census from the triangles). A mistake there would mark right tools wrong. Here
the same numbers come from plain loops over the definition, sharing no code with it: one search per node
with a queue, a set intersection per edge, every triple of nodes read off, shortest paths counted
through each node pair by pair. That is slow, so each measure has a limit (LIMIT, in nodes). The file
names the graph by the sha256 of its edge file; bench/verdict.py holds the reference of every record to it
and lists the references that neither this nor another tool confirms.
"""
import argparse
import collections
import hashlib
import json
import math
import os
import struct
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results", "reference-definitions.json")
LIMIT = {"bfs": 1 << 18, "components": 1 << 18, "triangles": 1 << 16, "pagerank": 1 << 16, "closeness": 1 << 12, "betweenness": 1 << 12, "triad_census": 1 << 12}
MAN = ["003", "012", "102", "021D", "021U", "021C", "111D", "111U", "030T", "030C", "201", "120D", "120U", "120C", "210", "300"]


def read(path):
    """(n, directed, out-neighbours, in-neighbours, sources): loops and repeated arcs dropped, both ways when undirected."""
    with open(path, "rb") as f:
        raw = f.read()
    n, directed = struct.unpack("<QQ", raw[8:24])
    out, inn = [set() for _ in range(n)], [set() for _ in range(n)]
    for u, v in struct.iter_unpack("<II", raw[24:]):
        if u != v:
            out[u].add(v)
            inn[v].add(u)
            if not directed:
                out[v].add(u)
                inn[u].add(v)
    with open(path + ".sources") as f:
        return n, bool(directed), out, inn, [int(x) for x in f.read().split()]


def told(values, sources):
    """The three numbers of a value per node, exact where the values are whole or fractions."""
    values = list(values)
    total = math.fsum if any(isinstance(x, float) for x in values) else sum
    return {"sum": num(total(values)), "id_sum": num(total(v * x for v, x in enumerate(values))), "at_sources": [num(values[s]) for s in sources]}


def num(x):
    return float(x) if isinstance(x, Fraction) else x


def distances(out, s):
    d, queue = {s: 0}, collections.deque([s])
    while queue:
        u = queue.popleft()
        for v in out[u]:
            if v not in d:
                d[v] = d[u] + 1
                queue.append(v)
    return d


def bfs(n, directed, out, inn, sources):
    d = distances(out, sources[0])
    return {"depths": {"reached": len(d)} | told([d.get(v, -1) for v in range(n)], sources)}


def components(n, directed, out, inn, sources):
    """Every node labelled with the smallest node its part holds, by joining the ends of every arc."""
    up = list(range(n))

    def top(v):
        while up[v] != v:
            up[v] = up[up[v]]
            v = up[v]
        return v
    for u in range(n):
        for v in out[u]:
            a, b = top(u), top(v)
            up[max(a, b)] = min(a, b)
    x = [top(v) for v in range(n)]
    k = len(set(x))
    return {"parts": {"components": k} | told(x, sources), "number": {"components": k}}


def triangles(n, directed, out, inn, sources):
    near = [a | b for a, b in zip(out, inn)]
    t = [sum(len(near[u] & near[v]) for v in near[u]) // 2 for u in range(n)]
    c = [Fraction(2 * t[u], len(near[u]) * (len(near[u]) - 1)) if len(near[u]) > 1 else Fraction(0) for u in range(n)]
    return {"counts": told(t, sources), "clustering": told([float(x) for x in c], sources), "total": {"triangles": sum(t) // 3}}


def closeness(n, directed, out, inn, sources):
    reach, wf, fr = [], [], []
    for u in range(n):
        d = distances(out, u)
        r, s = len(d) - 1, sum(d.values())
        reach.append(r / s if s else 0.0)
        wf.append(r * r / (s * (n - 1)) if s else 0.0)
        fr.append((n - 1) / s if s and r == n - 1 else 0.0)
    return {"reachable": told(reach, sources), "wasserman-faust": told(wf, sources), "freeman": told(fr, sources)}


def pagerank(n, directed, out, inn, sources):
    """`iterated`: x' = 0.85 (what arrives, and the share of the nodes without arcs out) + 0.15 / n from 1 / n until the
    total change is under n x 1e-6, at most 100 times. `solved`: the same equations solved by substitution, node after
    node with the newest values, until nothing moves."""
    dead = [u for u in range(n) if not out[u]]
    x, iterated = [1 / n] * n, None
    for _ in range(100):
        lost = math.fsum(x[u] for u in dead) / n
        y = [0.85 * (sum(x[u] / len(out[u]) for u in inn[v]) + lost) + 0.15 / n for v in range(n)]
        change = math.fsum(abs(a - b) for a, b in zip(x, y))
        x = y
        if change < n * 1e-6:
            iterated = told(x, sources)
            break
    lost = math.fsum(x[u] for u in dead)
    for _ in range(1000):
        moved = 0.0
        for v in range(n):
            new = 0.85 * (sum(x[u] / len(out[u]) for u in inn[v]) + lost / n) + 0.15 / n
            if not out[v]:
                lost += new - x[v]
            moved += abs(new - x[v])
            x[v] = new
        if moved < 1e-14:
            break
    return {"solved": told(x, sources)} | ({"iterated": iterated} if iterated else {})


def betweenness(n, directed, out, inn, sources):
    """Of each source s and node v the sum over t of (shortest paths from s to t through v) / (shortest paths from s
    to t), v and t not s, v not t: paths through v = paths s to v x paths v to t where the distances add up."""
    def paths(s):
        d, k, queue = {s: 0}, {s: 1}, collections.deque([s])
        while queue:
            u = queue.popleft()
            for v in out[u]:
                if v not in d:
                    d[v], k[v] = d[u] + 1, 0
                    queue.append(v)
                if d[v] == d[u] + 1:
                    k[v] += k[u]
        return d, k
    total = [0.0] * n
    first = {s: paths(s) for s in set(sources)}
    for v in range(n):
        d, k = paths(v)
        parts = []
        for s in sources:
            ds, ks = first[s]
            if v != s and v in ds:
                parts += [ks[v] * k[t] / ks[t] for t in d if t != v and t != s and ds[t] == ds[v] + d[t]]
        total[v] = math.fsum(parts)
    return {"pairs": told(total, sources)}


def triad_census(n, directed, out, inn, sources):
    """Every triple of nodes, its six possible arcs read off and named by the type they form."""
    if not directed:
        return {}
    import numpy as np
    a = np.zeros((n, n), dtype=np.uint8)
    for u in range(n):
        a[u, list(out[u])] = 1
    pair = a + 2 * a.T  # of (i, j): 1 = i to j, 2 = j to i, 3 = both
    seen = np.zeros(64, dtype=np.int64)
    for i in range(n - 2):
        for lo in range(i + 1, n - 1, 512):
            j = np.arange(lo, min(lo + 512, n - 1))
            code = pair[i, j][:, None] + 4 * pair[i][None, lo + 1:] + 16 * pair[j][:, lo + 1:]
            seen += np.bincount(code[np.arange(lo + 1, n)[None, :] > j[:, None]], minlength=64)
    count = dict.fromkeys(MAN, 0)
    for code, k in enumerate(seen.tolist()):
        count[named(code)] += k
    return {"census": {"census": [count[x] for x in MAN]}}


def named(code):
    """The MAN name of a triad (i, j, k) from its three pairs: code = ij + 4 ik + 16 jk."""
    arcs = set()
    for (x, y), way in (((0, 1), code % 4), ((0, 2), code // 4 % 4), ((1, 2), code // 16)):
        arcs |= ({(x, y)} if way & 1 else set()) | ({(y, x)} if way & 2 else set())
    mutual = [p for p in ((0, 1), (0, 2), (1, 2)) if p in arcs and p[::-1] in arcs]
    single = [p for p in arcs if p[::-1] not in arcs]
    name = f"{len(mutual)}{len(single)}{3 - len(mutual) - len(single)}"
    sent = [sum(1 for p in single if p[0] == v) for v in range(3)]
    got = [sum(1 for p in single if p[1] == v) for v in range(3)]
    if name == "021":  # both from one node (down), both to one (up), or through one
        return name + ("D" if 2 in sent else "U" if 2 in got else "C")
    if name == "030":
        return name + ("C" if sent == [1, 1, 1] else "T")
    if name in ("111", "120"):
        apart = ({0, 1, 2} - set(mutual[0])).pop()
        if name == "120":
            return name + ("D" if sent[apart] == 2 else "U" if got[apart] == 2 else "C")
        return name + ("D" if sent[apart] else "U")
    return name


MEASURES = {f.__name__: f for f in (bfs, components, triangles, closeness, pagerank, betweenness, triad_census)}


def of_file(path, measures=MEASURES):
    g = read(path)
    got = {m: MEASURES[m](*g) for m in measures if g[0] <= LIMIT[m]}
    return {m: x for m, x in got.items() if x}


def main():
    import yaml
    sys.path.insert(0, HERE)
    import graphs as G
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--groups", default="d8,g12,g14,g16,g18")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    with open(os.path.join(HERE, "graphs.yaml")) as f:
        spec = yaml.safe_load(f)
    have = json.load(open(a.out)) if os.path.exists(a.out) else {}
    for name in [g for k in a.groups.split(",") for g in spec["groups"][k]["graphs"]]:
        path = G.materialize(name, spec["graphs"][name], spec["seed"], a.cache, False)
        with open(path, "rb") as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        have[sha] = {"graph": name} | of_file(path)
        with open(a.out, "w") as f:
            json.dump(dict(sorted(have.items(), key=lambda kv: kv[1]["graph"])), f, indent=1)
            f.write("\n")
        print(name, *[m for m in have[sha] if m != "graph"], flush=True)


if __name__ == "__main__":
    main()
