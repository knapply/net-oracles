#!/usr/bin/env python3
"""Definition oracle for the communities area: seed samples of label propagation (the randomized
lane, harness/randomized.md), each rule run as its paper states it, in exact arithmetic, with
Python's own generator (random.Random(seed)) for every draw. Shares no code with the candidate or
the other oracles; no network library is imported.

- Dominance rule (Raghavan, Albert and Kumara 2007, section III): every node starts with a label
  of its own; each sweep visits the nodes in a fresh random order (random.shuffle), and a visited
  node with neighbours takes a label of largest total weight among its neighbours' labels, drawn
  uniformly among the tied ones (random.choice over them, in increasing label order) whether or
  not its own label is one of them. The run stops after a sweep at whose end every node's label
  is of largest weight among its neighbours'.
- Retention rule (the same, but a node whose label is already of largest weight keeps it; the
  run stops after a sweep without change, which is the same stopping state).
- Fast label propagation (Traag and Subelj 2023, Scientific Reports 13, 2701, Algorithm 1): a
  queue holds every node in a random order (random.shuffle); the first node in it is taken out
  and, when it has neighbours, takes a label of largest weight among its neighbours' drawn
  uniformly among the tied ones; when its label changed, every neighbour whose label differs from
  the new one and that is not in the queue is appended, in increasing node order. The run stops
  when the queue is empty.

For each seed 0..N-1 (the entry's `seeds`) one line `quality groups`: the modularity of the
partition at resolution 1 (Newman and Girvan 2004), sum over groups of W_c / m - (K_c / 2m)^2 in
exact rational arithmetic, and the number of groups. Written only on simple graphs with positive
weights and an edge (the lane's inputs, as the manifest declares).

    python3 oracles/communities_definition_oracle.py
"""

from __future__ import annotations

import math
import random
import sys
from collections import deque
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, applies  # noqa: E402
import unit  # noqa: E402
import map_equation  # noqa: E402

ORACLE = "definition"
AREA = "communities"


def adjacency(fx, weighted):
    """[{u: w}] of the simple undirected graph (loops left out, parallel weights added)."""
    adj = [dict() for _ in range(fx.n)]
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            continue
        w = Fraction(fx.weights[i]) if weighted and fx.weighted else Fraction(1)
        adj[a][b] = adj[a].get(b, Fraction(0)) + w
        adj[b][a] = adj[b].get(a, Fraction(0)) + w
    return adj


def heaviest(adj, lab, v):
    """The labels of largest total weight among v's neighbours, in increasing order."""
    score = {}
    for u, w in adj[v].items():
        score[lab[u]] = score.get(lab[u], Fraction(0)) + w
    top = max(score.values())
    return [c for c in sorted(score) if score[c] == top]


def sweeps(adj, rng, retain):
    """Raghavan et al.'s asynchronous label propagation: the dominance rule, or with `retain` the
    retention rule."""
    n = len(adj)
    lab = list(range(n))
    while True:
        order = list(range(n))
        rng.shuffle(order)
        for v in order:
            if not adj[v]:
                continue
            best = heaviest(adj, lab, v)
            if retain and lab[v] in best:
                continue
            lab[v] = rng.choice(best)
        if all(not adj[v] or lab[v] in heaviest(adj, lab, v) for v in range(n)):
            return lab


def fast(adj, rng, start="random"):
    """Traag and Subelj's fast label propagation (a queue of the nodes whose label may change). With
    start = "index" the queue starts with the nodes in index order instead of a random one: not the
    paper's rule, but the one whose law python-igraph's fast variant follows (runner/tests/test_layers.py
    shows the agreement; the manifest's reason on label_prop_fast_seeds cites it)."""
    n = len(adj)
    lab = list(range(n))
    order = list(range(n))
    if start == "random":
        rng.shuffle(order)
    queue, queued = deque(order), set(order)
    while queue:
        v = queue.popleft()
        queued.discard(v)
        if not adj[v]:
            continue
        new = rng.choice(heaviest(adj, lab, v))
        if new != lab[v]:
            lab[v] = new
            for u in sorted(adj[v]):
                if lab[u] != new and u not in queued:
                    queue.append(u)
                    queued.add(u)
    return lab


def modularity(adj, lab):
    """Newman's modularity of the partition, exactly; None without an edge."""
    k = [sum(d.values(), Fraction(0)) for d in adj]
    two_m = sum(k, Fraction(0))
    if two_m == 0:
        return None
    inside, strength = Fraction(0), {}
    for v, d in enumerate(adj):
        strength[lab[v]] = strength.get(lab[v], Fraction(0)) + k[v]
        for u, w in d.items():
            if lab[u] == lab[v]:
                inside += w          # each inside edge twice: 2 W_c
    return inside / two_m - sum(x * x for x in strength.values()) / (two_m * two_m)


RULES = {"dominance": lambda adj, rng: sweeps(adj, rng, False),
         "retention": lambda adj, rng: sweeps(adj, rng, True),
         "fast": fast}


def seed_sample(e, fx):
    rule = RULES.get(e.get("variant"))
    if rule is None:
        return None
    adj = adjacency(fx, bool(e.get("weighted")))
    out = []
    for s in range(int(e["seeds"])):
        lab = rule(adj, random.Random(s))
        q = modularity(adj, lab)
        if q is None:
            return None
        out.append((float(q), float(len(set(lab)))))
    return out


# ---- Partition comparison -----------------------------------------------------------------

def contingency(a, b):
    """Row sums, column sums and the cells n_ij of the two labelings' contingency table."""
    rows, cols, cells = {}, {}, {}
    for x, y in zip(a, b):
        rows[x] = rows.get(x, 0) + 1
        cols[y] = cols.get(y, 0) + 1
        cells[(x, y)] = cells.get((x, y), 0) + 1
    return rows, cols, cells


def entropy(sizes, n):
    return -sum(c / n * math.log(c / n) for c in sizes.values())


def mutual_information(rows, cols, cells, n):
    return sum(c / n * math.log(c * n / (rows[x] * cols[y])) for (x, y), c in cells.items())


def expected_mutual_information(rows, cols, n):
    """Vinh, Epps and Bailey (2010), equation 24a: the mean of the mutual information over every
    pair of labelings with these row and column sums (the hypergeometric model), the factorials
    through log-gamma."""
    lg = math.lgamma
    total = 0.0
    for a in rows.values():
        for b in cols.values():
            for nij in range(max(1, a + b - n), min(a, b) + 1):
                logp = (lg(a + 1) + lg(b + 1) + lg(n - a + 1) + lg(n - b + 1) - lg(n + 1) - lg(nij + 1)
                        - lg(a - nij + 1) - lg(b - nij + 1) - lg(n - a - b + nij + 1))
                total += nij / n * math.log(n * nij / (a * b)) * math.exp(logp)
    return total


def compare_partitions(method, n):
    """The fixed partitions blocks, floor(3 v / n), and stripes, (7 v) mod 4, of nodes 0..n-1
    compared; the network is not read. None without nodes."""
    if n == 0:
        return None
    a = [3 * v // n for v in range(n)]
    b = [(7 * v) % 4 for v in range(n)]
    rows, cols, cells = contingency(a, b)
    if method == "split_join":
        # van Dongen (2000): 2n - sum_i max_j n_ij - sum_j max_i n_ij.
        return float(2 * n - sum(max(c for (x, _), c in cells.items() if x == r) for r in rows)
                     - sum(max(c for (_, y), c in cells.items() if y == k) for k in cols))
    pairs = n * (n - 1) // 2
    same_both = sum(c * (c - 1) // 2 for c in cells.values())
    same_a = sum(c * (c - 1) // 2 for c in rows.values())
    same_b = sum(c * (c - 1) // 2 for c in cols.values())
    if method == "rand":
        # Rand (1971): the share of pairs together in both or apart in both; 0 / 0 below two nodes.
        if pairs == 0:
            return math.nan
        return float(Fraction(pairs - same_a - same_b + 2 * same_both, pairs))
    if method == "adjusted_rand":
        # Hubert and Arabie (1985), exactly. Below two nodes there is no pair (the marker -1);
        # where the expected and the largest index coincide (0 / 0) the partitions are both all
        # singletons or both one group, hence identical: 1.
        if pairs == 0:
            return -1.0
        expected = Fraction(same_a * same_b, pairs)
        largest = Fraction(same_a + same_b, 2)
        if largest == expected:
            return 1.0
        return float((same_both - expected) / (largest - expected))
    ha, hb = entropy(rows, n), entropy(cols, n)
    mi = mutual_information(rows, cols, cells, n)
    if method == "vi":
        # Meila (2007): H(A) + H(B) - 2 I(A, B), natural logarithms.
        return ha + hb - 2 * mi
    if method == "nmi":
        # Danon et al. (2005): 2 I / (H(A) + H(B)); two one-group partitions are identical: 1.
        return 2 * mi / (ha + hb) if ha + hb > 0 else 1.0
    if method == "ami":
        # Vinh, Epps and Bailey (2010): (I - E[I]) / (mean(H(A), H(B)) - E[I]); 1 where the
        # denominator vanishes with identical partitions.
        emi = expected_mutual_information(rows, cols, n)
        denom = (ha + hb) / 2 - emi
        if len(rows) == len(cols) == len(cells) and denom <= 0 or (ha == 0 and hb == 0):
            return 1.0
        return (mi - emi) / denom
    return None


def fixed_map_equation(fx, weighted):
    """The two-level map equation (map_equation.py) of the partition floor(3 v / n); -1 where no
    random walk exists (a network without nodes, or an undirected one without edges)."""
    if fx.n == 0:
        return -1.0
    value = map_equation.map_equation(fx, [3 * v // fx.n for v in range(fx.n)], weighted)
    return -1.0 if value is None else value


def fluid_groups(fx, k):
    """The number of groups fluid communities return (Pares et al. 2018): each of the k
    communities keeps at least one node throughout, so a connected network of at least k nodes
    ends with exactly k groups whatever the seed; -1 where the method does not apply (a
    disconnected network, or fewer than k nodes)."""
    if fx.n < k:
        return -1.0
    adj = adjacency(fx, False)
    seen, stack = {0}, [0]
    while stack:
        for u in adj[stack.pop()]:
            if u not in seen:
                seen.add(u)
                stack.append(u)
    return float(k) if len(seen) == fx.n else -1.0


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    e = v["params"]
    ospec = v["oracles"].get(ORACLE)
    if ospec is None:
        return None
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    if not applies(v, fx) or fx.name in ospec.get("undefined_on", []) \
            or tags & set(ospec.get("undefined_when", [])):
        return None
    if e.get("fn") == "label_propagation" and e.get("output") == "seed_sample":
        return seed_sample(e, fx)
    if e.get("fn") == "compare_partitions":
        value = compare_partitions(e["method"], fx.n)
        return None if value is None else [value]
    if e.get("fn") == "fluid_communities" and e.get("output") == "groups":
        return [fluid_groups(fx, int(e["k"]))]
    if e.get("fn") == "map_equation":
        return [fixed_map_equation(fx, bool(e.get("weighted")))]
    return None


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
