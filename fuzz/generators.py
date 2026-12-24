"""Seeded random graphs for differential testing.

Every generator takes a `random.Random` and returns a `FuzzGraph`; the
same seed always gives the same graph (Python's Mersenne Twister is
stable across versions for `random()`, `randrange()`, `choice()` and
`shuffle()`). `draw(seed, tier)` picks a family and its parameters from
the seed alone, so a failing case is reproduced by its seed and tier.

`draw(seed, tier, family)` forces the family (a fuzz pack draws every family
in every tier this way, fuzz/run.py); the rest of the draw is unchanged.

Families cover the edge cases a measure is most likely to get wrong:
empty and one-node graphs, isolates, several components, self-loops,
parallel edges (in both orientations when undirected), mutual and one-way ties, integer, real, zero
and negative weights (whole or not, alone or together), weights over twelve orders of magnitude, tied values (many equal weights, regular structures), very
sparse and very dense graphs, stars, paths, cycles, cliques, two-mode
graphs (one mode after the other, or interleaved), and the random models G(n, p), G(n, m), preferential attachment
(power-law degrees) and the stochastic block model.

Tiers bound the size: `small` (0-12 nodes, where the exact definition
oracles run), `medium` (up to 200), `large` (up to 3000) and `mid` (1000 to
6000, the node range of the sized fixtures).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

TIERS = {"small": (0, 12), "medium": (13, 200), "large": (201, 3000),
         "mid": (1000, 6000)}


@dataclass
class FuzzGraph:
    n: int
    edges: list[tuple[int, int]]
    directed: bool
    weights: list[float] | None = None
    types: list[int] | None = None        # two-mode: 0 or 1 per node
    family: str = ""
    params: dict = field(default_factory=dict)

    def tags(self) -> list[str]:
        """Fixture tags computed as for the corpus (harness/common.py);
        `edge_case` marks graphs with at most two nodes or no edges."""
        from common import structure_tags  # harness/ is on the path (fuzz/run.py)
        tags = structure_tags(self.n, self.edges, self.directed, self.weights, self.types)
        if self.n <= 2 or not self.edges:
            tags.add("edge_case")
        return sorted(tags)

    def subgraph(self, keep_edges: list[int] | None = None,
                 keep_nodes: list[int] | None = None) -> "FuzzGraph":
        """The graph restricted to some edges (by index) and nodes, with
        nodes relabelled 0.. in their original order."""
        nodes = list(range(self.n)) if keep_nodes is None else sorted(keep_nodes)
        pos = {v: i for i, v in enumerate(nodes)}
        idx = range(len(self.edges)) if keep_edges is None else keep_edges
        idx = [i for i in idx if self.edges[i][0] in pos and self.edges[i][1] in pos]
        edges = [(pos[self.edges[i][0]], pos[self.edges[i][1]]) for i in idx]
        w = None if self.weights is None else [self.weights[i] for i in idx]
        t = None if self.types is None else [self.types[v] for v in nodes]
        return FuzzGraph(len(nodes), edges, self.directed, w, t, self.family, dict(self.params))


def _connected(n: int, edges) -> bool:
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    comps = n
    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
            comps -= 1
    return comps <= 1


# ---- weights ---------------------------------------------------------------

# Zero and negative weights are rarer: many measures reject them, and the
# runner records those refusals as script errors.
WEIGHT_KINDS = ["none"] * 3 + ["int", "int_ties", "real"] * 2 + ["real_ties", "with_zero", "negative",
                                                                  "negative_real", "zero_negative", "wide"]


def weights_for(rng: random.Random, m: int, kind: str) -> list[float] | None:
    if kind == "none":
        return None
    if kind == "int":
        return [float(rng.randint(1, 9)) for _ in range(m)]
    if kind == "int_ties":
        return [float(rng.choice((1, 2))) for _ in range(m)]
    if kind == "real":
        return [round(rng.uniform(0.05, 5.0), 6) for _ in range(m)]
    if kind == "real_ties":
        return [rng.choice((0.5, 1.5, 2.5)) for _ in range(m)]
    if kind == "with_zero":
        return [float(rng.choice((0, 1, 2, 3))) for _ in range(m)]
    if kind == "negative":
        return [float(rng.choice((-2, -1, 1, 2, 3))) for _ in range(m)]
    if kind == "negative_real":
        return [round(rng.uniform(-2.0, 4.0), 6) for _ in range(m)]
    if kind == "zero_negative":
        return [float(rng.choice((-2, -1, 0, 1, 2, 3))) for _ in range(m)]
    if kind == "wide":      # twelve orders of magnitude, uniform on the logarithm
        return [float(f"{10 ** rng.uniform(-6, 6):.6g}") for _ in range(m)]
    raise ValueError(kind)


# ---- families --------------------------------------------------------------

def gnp(rng, n, directed, p):
    pairs = ((a, b) for a in range(n) for b in range(n)
             if a != b and (directed or a < b))
    return [(a, b) for a, b in pairs if rng.random() < p]


def gnm(rng, n, directed, m):
    if n < 2:
        return []
    cap = n * (n - 1) // (1 if directed else 2)
    m = min(m, cap)
    seen, out = set(), []
    while len(out) < m:
        a, b = rng.randrange(n), rng.randrange(n)
        if a == b:
            continue
        key = (a, b) if directed else (min(a, b), max(a, b))
        if key not in seen:
            seen.add(key)
            out.append((a, b))
    return out


def pref_attach(rng, n, directed, k):
    """Preferential attachment: each new node links to k earlier nodes
    chosen with probability proportional to degree (+1)."""
    edges, targets = [], []
    for v in range(1, n):
        chosen = set()
        for _ in range(min(k, v)):
            if targets and rng.random() < 0.8:
                chosen.add(rng.choice(targets))
            else:
                chosen.add(rng.randrange(v))
        for u in sorted(chosen):
            edges.append((v, u))
            targets += [u, v]
    return edges


def sbm(rng, n, directed, blocks, p_in, p_out):
    label = [rng.randrange(blocks) for _ in range(n)]
    pairs = ((a, b) for a in range(n) for b in range(n) if a != b and (directed or a < b))
    return [(a, b) for a, b in pairs
            if rng.random() < (p_in if label[a] == label[b] else p_out)]


def mutual_asym(rng, n, p, recip):
    """Directed: each arc, and its reverse with probability recip."""
    out = []
    for a in range(n):
        for b in range(a + 1, n):
            if rng.random() < p:
                x, y = (a, b) if rng.random() < 0.5 else (b, a)
                out.append((x, y))
                if rng.random() < recip:
                    out.append((y, x))
    return out


def add_mess(rng, n, edges, loops, multi):
    """Self-loops and parallel copies of existing edges."""
    edges = list(edges)
    if n and loops:
        for _ in range(loops):
            v = rng.randrange(n)
            edges.append((v, v))
    if edges and multi:
        for _ in range(multi):
            edges.append(rng.choice(edges))
    rng.shuffle(edges)
    return edges


def relabel(rng, n, edges):
    """A random node order, so structure does not follow the labels."""
    perm = list(range(n))
    rng.shuffle(perm)
    return [(perm[a], perm[b]) for a, b in edges]


def twist(rng, n, edges, directed, types):
    """Input a family's own loops never produce: with probability 1/2 the nodes of a two-mode graph in
    a random order (its two modes interleaved, where the family lists one mode after the other), and
    with probability 1/2 every undirected edge in a random orientation (the families write the smaller
    node first), so that parallel copies of an edge (at least one, added when there is none and the
    graph is one-mode) stand in both orientations."""
    done = {}
    if types is not None and rng.random() < 0.5:
        perm = list(range(n))
        rng.shuffle(perm)
        edges, old = [(perm[a], perm[b]) for a, b in edges], types
        types = [0] * n
        for v, t in enumerate(old):
            types[perm[v]] = t
        rng.shuffle(edges)
        done["mixed_modes"] = True
    if not directed and edges and rng.random() < 0.5:
        edges = [(b, a) if rng.random() < 0.5 else (a, b) for a, b in edges]
        if types is None and rng.random() < 0.3:
            a, b = rng.choice(edges)
            edges.insert(rng.randrange(len(edges) + 1), (b, a))
        done["flipped"] = True
    return edges, types, done


FAMILIES = ["empty", "single", "isolates", "path", "cycle", "star", "clique", "gnp_sparse",
            "gnp_dense", "gnm", "power_law", "sbm", "components", "bipartite", "mutual",
            "messy", "tree"]


# Part of the seed string: a new value draws new graphs from the same seeds.
SALT = "net-oracles-fuzz"
# What a pack records of the generator (scripts/fuzzpack.py verify draws its graphs again only when this
# is the checkout's): the salt and the number of the last change that draws other graphs from it.
IDENTITY = f"{SALT}/2"
# The largest core of an isolates graph in the large and mid tiers: that of gnp_dense (500 nodes).
ISOLATES_CORE_MAX = 500
# Families a tier cannot hold (they have at most a few nodes): drawn as gnp_sparse.
SMALL_ONLY = ("empty", "single")


def draw(seed: int, tier: str, family: str | None = None) -> FuzzGraph:
    rng = random.Random(f"{SALT}:{tier}:{seed}")
    lo, hi = TIERS[tier]
    fam = rng.choice(FAMILIES)
    if family is not None:
        if family not in FAMILIES:
            raise ValueError(f"unknown family {family!r}")
        fam = family
    directed = rng.random() < 0.5
    if fam in SMALL_ONLY:
        if tier != "small":
            fam = "gnp_sparse"
    n = rng.randint(max(lo, 2), hi) if tier != "small" else rng.randint(0, hi)
    if tier in ("large", "mid"):
        # Most large graphs at the low end: cost grows quickly with n.
        n = int(lo + (hi - lo) * rng.random() ** 3)
    types = None
    params: dict = {}
    if fam == "empty":
        n = rng.randint(0, 6)
        edges = []
    elif fam == "single":
        n = 1
        edges = [(0, 0)] * rng.randint(0, 2)
    elif fam == "isolates":
        k = rng.randint(1, max(1, n // 2)) if n else 0
        if tier in ("large", "mid") and n - k > ISOLATES_CORE_MAX:
            # the core is G(core, 1/2), as dense as gnp_dense, so it is bounded as gnp_dense is: the
            # node count stays, the nodes beyond the bound are isolates. Unbounded, a core of up to
            # 3000 nodes drew up to 4.5 million arcs (seed 20261218707, l003_isolates: 1006 nodes,
            # 505424 arcs: each build of its fuzz pack took 23 min against 6 to 11 for other seeds,
            # and the pack job passed its 60-minute limit twice; the job limit is now 150 min, fuzz.yml)
            k = n - ISOLATES_CORE_MAX
        core = n - k
        edges = gnp(rng, core, directed, 0.5)
        edges = relabel(rng, n, edges)
        params = {"isolates": k}
    elif fam == "path":
        edges = [(i, i + 1) for i in range(max(0, n - 1))]
        edges = relabel(rng, n, edges)
    elif fam == "cycle":
        edges = [(i, (i + 1) % n) for i in range(n)] if n >= 3 else []
        edges = relabel(rng, n, edges)
    elif fam == "star":
        hub_in = rng.random() < 0.5
        edges = [((i, 0) if hub_in else (0, i)) for i in range(1, n)]
        edges = relabel(rng, n, edges)
    elif fam == "clique":
        if tier in ("large", "mid"):
            n = min(n, 400)
        edges = [(a, b) for a in range(n) for b in range(n) if a != b and (directed or a < b)]
    elif fam == "gnp_sparse":
        p = min(1.0, rng.uniform(0.5, 2.5) / max(n, 1))
        edges = gnp(rng, n, directed, p) if n <= 1500 else gnm(rng, n, directed, int(p * n * n))
        params = {"p": round(p, 6)}
    elif fam == "gnp_dense":
        if tier in ("large", "mid"):
            n = min(n, 500)
        p = rng.uniform(0.5, 0.95)
        edges = gnp(rng, n, directed, p)
        params = {"p": round(p, 4)}
    elif fam == "gnm":
        m = rng.randint(0, max(1, 3 * n))
        edges = gnm(rng, n, directed, m)
        params = {"m": m}
    elif fam == "power_law":
        k = rng.randint(1, 3)
        edges = relabel(rng, n, pref_attach(rng, n, directed, k))
        params = {"k": k}
    elif fam == "sbm":
        b = rng.randint(2, 4)
        scale = 1.0 if n <= 60 else 30.0 / n
        p_in, p_out = rng.uniform(0.3, 0.9) * scale, rng.uniform(0.0, 0.1) * scale
        edges = sbm(rng, n, directed, b, p_in, p_out)
        params = {"blocks": b, "p_in": round(p_in, 4), "p_out": round(p_out, 4)}
    elif fam == "components":
        parts = rng.randint(2, 4)
        sizes = [n // parts] * parts
        sizes[0] += n - sum(sizes)
        edges, base = [], 0
        for s in sizes:
            sub = rng.choice(("clique", "path", "gnp"))
            if sub == "clique" and s <= 30:
                edges += [(base + a, base + b) for a in range(s) for b in range(s)
                          if a != b and (directed or a < b)]
            elif sub == "path":
                edges += [(base + i, base + i + 1) for i in range(s - 1)]
            else:
                edges += [(base + a, base + b) for a, b in gnp(rng, s, directed,
                                                               min(1.0, 3.0 / max(s, 1)))]
            base += s
        edges = relabel(rng, n, edges)
        params = {"parts": parts}
    elif fam == "bipartite":
        directed = False
        n1 = rng.randint(1, max(1, n - 1)) if n >= 2 else n
        n2 = n - n1
        p = rng.uniform(0.2, 0.7) if n <= 60 else min(1.0, 4.0 / max(1, n2))
        edges = [(a, n1 + b) for a in range(n1) for b in range(n2) if rng.random() < p]
        types = [0] * n1 + [1] * n2
        params = {"n1": n1, "n2": n2, "p": round(p, 4)}
    elif fam == "mutual":
        directed = True
        p = rng.uniform(0.1, 0.6) if n <= 60 else min(1.0, 3.0 / n)
        recip = rng.choice((0.0, 0.5, 1.0))
        edges = mutual_asym(rng, n, p, recip)
        params = {"p": round(p, 4), "recip": recip}
    elif fam == "tree":
        edges = [(rng.randrange(v), v) for v in range(1, n)]
        edges = relabel(rng, n, edges)
    elif fam == "messy":
        edges = gnm(rng, n, directed, rng.randint(0, 2 * n))
        edges = add_mess(rng, n, edges, rng.randint(0, 3), rng.randint(0, 3))
    else:
        raise AssertionError(fam)
    # Occasional self-loops and parallel edges on any family (not two-mode).
    if fam not in ("messy", "bipartite", "empty", "single") and rng.random() < 0.15:
        edges = add_mess(rng, n, edges, rng.randint(0, 2), rng.randint(0, 2))
        params["mess"] = True
    edges, types, done = twist(random.Random(f"{SALT}:twist:{tier}:{seed}:{fam}"), n, edges, directed, types)
    params.update(done)
    kind = rng.choice(WEIGHT_KINDS)
    w = weights_for(rng, len(edges), kind)
    params["weights"] = kind
    return FuzzGraph(n, edges, directed, w, types, fam, params)
