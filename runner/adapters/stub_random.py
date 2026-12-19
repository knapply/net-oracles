"""A small correct randomized community method: the randomized lane's selftest candidate.

Served by runner.adapters.host (`--tool runner.adapters.stub_random`). For each seed of
settings.seeds it answers a block (its length, the modularity it reports, a label per node) of a
partition that is node-optimal, merge-optimal and has connected groups: local moves in an order the
seed shuffles, then the best merge of two adjacent groups, then every group that fell apart split
into its pieces, repeated until nothing changes (each step raises the modularity, so it ends). The
selftest draws its reference sample from `partition` with other seeds: a correct candidate is
indistinguishable from it in law, and runner.adapters.fault_proxy's plants are what must be seen.
"""
import csv
import random

NAME = "stub_random"
GAIN = 1e-12


class Handle:
    def __init__(self, n, edges):
        self.n = n
        self.edges = edges
        self.adj = [set() for _ in range(n)]
        for a, b in edges:
            if a != b:
                self.adj[a].add(b)
                self.adj[b].add(a)


def version():
    return "1.0"


def prepare(graph):
    with open(graph["path"], newline="") as f:
        rows = csv.reader(f)
        next(rows)
        edges = [(int(r[0]), int(r[1])) for r in rows if r]
    return Handle(int(graph["n"]), edges)


def load_report(h):
    from runner import graphio, known
    return {"loaded_n": h.n, "loaded_m": len(h.edges), "degree_digest": known.degree_digest(h.n, h.edges),
            "edge_digest": graphio.edge_digest(h.edges)}


def modularity(h, lab):
    m = sum(len(s) for s in h.adj) / 2
    deg, inside = {}, 0
    for v in range(h.n):
        deg[lab[v]] = deg.get(lab[v], 0) + len(h.adj[v])
        inside += sum(1 for u in h.adj[v] if u > v and lab[u] == lab[v])
    return inside / m - sum(d * d for d in deg.values()) / (4 * m * m)


def _pieces(h, members):
    left, out = set(members), []
    while left:
        s = left.pop()
        comp, stack = {s}, [s]
        while stack:
            v = stack.pop()
            for u in h.adj[v]:
                if u in left:
                    left.discard(u)
                    comp.add(u)
                    stack.append(u)
        out.append(comp)
    return out


def partition(h, seed):
    rng = random.Random(seed)
    m = sum(len(s) for s in h.adj) / 2
    k = [len(s) for s in h.adj]
    lab = list(range(h.n))
    while True:
        changed = False
        K = {}
        for v in range(h.n):
            K[lab[v]] = K.get(lab[v], 0) + k[v]
        order = list(range(h.n))
        rng.shuffle(order)
        for v in order:
            to = {}
            for u in h.adj[v]:
                to[lab[u]] = to.get(lab[u], 0) + 1
            a = lab[v]
            kva, ka = to.get(a, 0), K[a] - k[v]
            best, where = GAIN, None
            for b, kvb in sorted(to.items()):
                if b == a:
                    continue
                g = (kvb - kva) / m - k[v] * (K[b] - ka) / (2 * m * m)
                if g > best:
                    best, where = g, b
            if where is not None:
                K[a] -= k[v]
                K[where] += k[v]
                lab[v] = where
                changed = True
        between = {}
        for v in range(h.n):
            for u in h.adj[v]:
                if u > v and lab[u] != lab[v]:
                    key = (min(lab[u], lab[v]), max(lab[u], lab[v]))
                    between[key] = between.get(key, 0) + 1
        best, pair = GAIN, None
        for (a, b), w in sorted(between.items()):
            g = w / m - K[a] * K[b] / (2 * m * m)
            if g > best:
                best, pair = g, (a, b)
        if pair is not None:
            lab = [pair[0] if x == pair[1] else x for x in lab]
            changed = True
        groups = {}
        for v, c in enumerate(lab):
            groups.setdefault(c, []).append(v)
        nxt = max(lab) + 1
        for c, members in groups.items():
            parts = _pieces(h, members)
            for p in parts[1:]:
                for v in p:
                    lab[v] = nxt
                nxt += 1
                changed = True
        if not changed:
            break
    seen = {}
    return [float(seen.setdefault(c, len(seen))) for c in lab]


def measure(entry, settings, h):
    out = []
    for s in settings["seeds"]:
        lab = partition(h, s)
        block = [modularity(h, lab)] + lab
        out += [float(len(block))] + block
    return out
