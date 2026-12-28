#!/usr/bin/env python3
"""Definition oracle for Weisfeiler-Lehman hashes, SimRank, Panther, and
graph edit distance:

- hashes: the relabelling written out from Shervashidze et al. (2011) and
  NetworkX's documentation (label + sorted neighbour labels, BLAKE2b from
  Python's hashlib, the graph hash over the tuple of sorted label counts);
- SimRank: the fixed point of Jeh and Widom's (2002) equations, by dense
  iteration until no entry moves by 1e-15 (within 9e-15 of the fixed point);
  a tool's stopping tolerance is no part of the value;
- Panther: the exact probability that a random path visits both nodes,
  by dynamic programming over (node, seen source, seen target);
- edit distance: the minimum over every partial injective node mapping.

    python3 oracles/similarity_definition_oracle.py
"""

from __future__ import annotations

import hashlib
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, NA, applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "similarity"
C = 0.9


def hex_ints(text):
    return tuple(int(text[i:i + 8], 16) for i in range(0, len(text), 8))


def blake(text, size):
    return hashlib.blake2b(text.encode("ascii"), digest_size=size).hexdigest()


def structure(fx):
    """Successor and predecessor sets (neighbour sets when undirected) and
    the label of every arc."""
    succ = [set() for _ in range(fx.n)]
    pred = [set() for _ in range(fx.n)]
    elabel = {}
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        succ[a].add(b)
        elabel[(a, b)] = str(e % 2)
        if fx.directed:
            pred[b].add(a)
        else:
            succ[b].add(a)
            elabel[(b, a)] = str(e % 2)
    return succ, pred, elabel


def wl(fx, e):
    succ, pred, elabel = structure(fx)
    size = int(e.get("digest_size", 16))
    iterations = int(e.get("iterations", 3))
    use_e = bool(e.get("edge_labels"))
    if e.get("node_labels"):
        labels = [str(v % 3) for v in range(fx.n)]
    elif use_e:
        labels = [""] * fx.n
    else:
        iterations -= 1
        if fx.directed:
            labels = [f"{len(pred[v])}_{len(succ[v])}" for v in range(fx.n)]
        else:
            labels = [str(len(succ[v]) + (v in succ[v])) for v in range(fx.n)]
    history = [[] for _ in range(fx.n)]
    if e.get("include_initial"):
        for v in range(fx.n):
            history[v].append(blake(labels[v], size))
    if iterations < int(e.get("iterations", 3)):
        for v in range(fx.n):
            history[v].append(blake(labels[v], size))
    counts = []
    for _ in range(iterations):
        new = []
        for v in range(fx.n):
            if fx.directed:
                s = sorted((elabel[(v, u)] if use_e else "s_") + labels[u] for u in succ[v])
                p = sorted((elabel[(u, v)] if use_e else "p_") + labels[u] for u in pred[v])
                text = labels[v] + "".join(s) + "".join(p)
            else:
                text = labels[v] + "".join(sorted(
                    (elabel[(v, u)] if use_e else "") + labels[u] for u in succ[v]))
            new.append(blake(text, size))
        labels = new
        for v in range(fx.n):
            history[v].append(labels[v])
        counts.extend(sorted(Counter(labels).items()))
    if e["fn"] == "wl_hash":
        return [hex_ints(blake(str(tuple(counts)), size))]
    return [hex_ints("".join(history[v])) for v in range(fx.n)]


def wl_classes(fx, e):
    """The colour classes of Weisfeiler and Leman's refinement (Shervashidze et al. 2011) on the
    simple undirected graph after each round: all nodes start alike, and two nodes stay together
    where their classes and the multisets of their neighbours' classes are equal. The signatures
    are compared as they are, nothing is hashed. A class is numbered by its first node."""
    adj = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    now, rounds = [0] * fx.n, []
    for _ in range(int(e["iterations"])):
        seen = {}
        now = [seen.setdefault((now[v], tuple(sorted(now[u] for u in adj[v]))), len(seen)) for v in range(fx.n)]
        rounds.append([float(c) for c in now])
    return list(zip(*rounds))


def wl_equal(fx, e):
    """Whether Weisfeiler and Leman's refinement leaves the network and another with the same colours:
    its copy with node v renamed n - 1 - v (always); its copy with the edge 0 to n - 1 in place of the
    first edge; and, two copies of the network against its double cover (nodes (v, 0) and (v, 1), an edge
    from (a, i) to (b, 1 - i) for each edge a, b), which no refinement tells apart without self-loops (a loop
    counts twice in a degree, the edge it becomes once at either end). The fourth pair is the same for every
    network: a path of 7 nodes against a triangle and a path of 4, without directions, which two rounds leave
    alike and the third tells apart. The colours start as
    the degrees and are refined iterations - 1 times on both networks together; they are compared as
    they are, nothing is hashed."""
    n, edges = fx.n, list(zip(fx.src, fx.tgt))
    path = [(v, v + 1) for v in range(6)]
    others = [((n, edges), (n, [(n - 1 - a, n - 1 - b) for a, b in edges]), fx.directed),
              ((n, edges), (n, edges[1:] + [(0, n - 1)]), fx.directed),
              ((2 * n, edges + [(a + n, b + n) for a, b in edges]),
               (2 * n, [(a, b + n) for a, b in edges] + [(a + n, b) for a, b in edges]), fx.directed),
              ((7, path), (7, [(0, 1), (1, 2), (0, 2), (3, 4), (4, 5), (5, 6)]), False)]
    out = []
    for one, two, directed in others:
        m = one[0]
        ahead, back = [set() for _ in range(2 * m)], [set() for _ in range(2 * m)]
        for shift, (_, es) in ((0, one), (m, two)):
            for a, b in es:
                ahead[a + shift].add(b + shift)
                (back if directed else ahead)[b + shift].add(a + shift)
        colour = [(len(ahead[v]) + (not directed and v in ahead[v]), len(back[v])) for v in range(2 * m)]
        for _ in range(int(e["iterations"]) - 1):
            seen = {}
            sign = [(colour[v], tuple(sorted(colour[u] for u in ahead[v])), tuple(sorted(colour[u] for u in back[v])))
                    for v in range(2 * m)]
            colour = [seen.setdefault(s, (len(seen), 0)) for s in sign]
        out.append(float(Counter(colour[:m]) == Counter(colour[m:])))
    return [tuple(out)]


def in_neighbours(fx, weighted):
    w = [dict() for _ in range(fx.n)]
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        x = fx.weights[i] if weighted else 1.0
        pairs = [(a, b)] if fx.directed or a == b else [(a, b), (b, a)]
        for s, t in pairs:
            w[t][s] = w[t].get(s, 0.0) + x if weighted else 1.0
    return w


def simrank(fx, e):
    """SimRank (Jeh and Widom 2002): the fixed point of S = max(C W' S W, I), W the adjacency
    with its columns normalized (in-neighbour shares), C = 0.9. The map is a contraction of
    factor C in the largest absolute entry (the columns of W are nonnegative and sum to at most
    1), so the iteration from I converges to the one fixed point, and an iterate whose last
    step moved no entry by more than d is within C d / (1 - C) of it: stopped at d < 1e-15,
    within 9e-15. A tool's `tolerance` and stopping rule (the entry's `stop`) are its own, and
    no part of the value."""
    n = fx.n
    inw = in_neighbours(fx, bool(e.get("weighted")))
    w = np.zeros((n, n))
    for t in range(n):
        for s, x in inw[t].items():
            w[s, t] = x
    col = w.sum(axis=0)
    col[col == 0] = 1
    w = w / col
    s = np.eye(n)
    for _ in range(100000):
        new = C * (w.T @ s @ w)
        np.fill_diagonal(new, 1.0)
        done = np.max(np.abs(new - s), initial=0) < 1e-15
        s = new
        if done:
            return [float(s[u, v]) for u in range(n) for v in range(n)]
    raise RuntimeError("SimRank's iteration did not reach its fixed point")


def hub(fx):
    nbrs = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            nbrs[a].add(b)
            nbrs[b].add(a)
    return max(range(fx.n), key=lambda v: (len(nbrs[v]), -v))


def panther(fx, steps=5):
    nb = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        nb[a].add(b)
        nb[b].add(a)
    kept = [v for v in range(fx.n) if nb[v]]
    s = hub(fx)
    out = [NA] * fx.n      # the source itself and the isolated nodes have no similarity
    for t in kept:
        if t == s:
            continue
        # P[(v, seen_s, seen_t)] after each step.
        p = {}
        for v in kept:
            key = (v, v == s, v == t)
            p[key] = p.get(key, 0.0) + 1.0 / len(kept)
        for _ in range(steps):
            q = {}
            for (v, a, b), x in p.items():
                for u in nb[v]:
                    key = (u, a or u == s, b or u == t)
                    q[key] = q.get(key, 0.0) + x / len(nb[v])
            p = q
        out[t] = math.fsum(x for (v, a, b), x in p.items() if a and b)
    return out


GED_MAX_NODES = 7


def ged(fx, labels):
    n1 = fx.n
    e1 = list(zip(fx.src, fx.tgt))
    e2 = e1[1:]
    present = set(e2) | (set() if fx.directed else {(b, a) for a, b in e2})
    if (0, n1 - 1) not in present:
        e2.append((0, n1 - 1))
    e2.append((n1, min(1, n1 - 1)))
    n2 = n1 + 1

    def edge_map(edges):
        m = {}
        for i, (a, b) in enumerate(edges):
            key = (a, b) if fx.directed else (min(a, b), max(a, b))
            m[key] = i % 2
        return m
    E1, E2 = edge_map(e1), edge_map(e2)
    node_lab = labels in ("nodes", "both")
    edge_lab = labels == "both"
    best = [math.inf]

    def key(a, b):
        return (a, b) if fx.directed else (min(a, b), max(a, b))

    def cost(f):
        c = 0
        for a in range(n1):
            if f[a] is None:
                c += 1
            elif node_lab and a % 2 != f[a] % 2:
                c += 1
        c += n2 - sum(1 for x in f if x is not None)
        covered = set()
        for (a, b), lab in E1.items():
            x, y = f[a], f[b]
            if x is not None and y is not None and key(x, y) in E2:
                covered.add(key(x, y))
                if edge_lab and E2[key(x, y)] != lab:
                    c += 1
            else:
                c += 1
        c += len(E2) - len(covered)
        return c

    def rec(a, f, used):
        if a == n1:
            best[0] = min(best[0], cost(f))
            return
        for x in [None] + [x for x in range(n2) if x not in used]:
            f.append(x)
            if x is not None:
                used.add(x)
            rec(a + 1, f, used)
            if x is not None:
                used.discard(x)
            f.pop()
    rec(0, [], set())
    return [float(best[0])]


def undefined(fx, spec):
    o = spec["oracles"][ORACLE]
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    return fx.name in o.get("undefined_on", []) or tags & set(o.get("undefined_when", []))


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    if ORACLE not in v["oracles"] or not applies(v, fx) or undefined(fx, v):
        return None
    e = v["params"]
    if e["fn"] == "wl_subgraph" and e.get("output") == "classes":
        values = wl_classes(fx, e)
    elif e["fn"] == "wl_hash_equal":
        values = wl_equal(fx, e) if fx.n else None
    elif e["fn"] in ("wl_hash", "wl_subgraph"):
        values = wl(fx, e)
    elif e["fn"] == "simrank":
        values = simrank(fx, e)
    elif e["fn"] == "panther":
        values = panther(fx)
    elif e["fn"] == "ged":
        unit.within(fx.n, GED_MAX_NODES)
        values = ged(fx, e.get("labels", "none"))
    else:
        values = None
    return values


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
