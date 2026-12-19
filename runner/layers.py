"""Layered checks of a randomized measure (harness/randomized.md): pure functions of a fixture's edge
list and what a candidate returned through its public interface. Nothing here runs a tool.

    (a) recompute   the quality a candidate reports for its own partition, recomputed exactly
                    (rational arithmetic) from the partition: modularity at a resolution, the
                    constant Potts model (CPM), the spin-glass energy
    (b) properties  what every correct result of the method has: a partition of the nodes,
                    connected groups, no single node that gains by moving (node optimality), no two
                    adjacent groups that gain by merging (merge optimality), every label dominant
                    among its neighbours (label propagation), exactly k groups (fluid communities)
    (c) distribution over many seeds, the sample of a statistic of the candidate's results against
                    each reference tool's sample: a two-sample Kolmogorov-Smirnov test and a
                    chi-square test of homogeneity on the outcomes, Holm's step-down procedure over
                    every test of an entry at the entry's family-wise level
    (d) determinism the same seeds and input give the same bytes (determinism_digest)

The graph every check reads is the simple undirected graph of the fixture: self-loops dropped,
parallel edges merged with their weights added (unweighted: weight 1 per pair). The randomized
lane runs only on fixtures where this is the fixture itself (no loops, no parallel edges, no
weight that is zero or negative), so no convention of a tool's own enters a check.
"""
import hashlib
import math
import struct
from fractions import Fraction


class LayerError(ValueError):
    """A candidate's answer that is not of the shape its entry declares."""


# ------------------------------------------------------------------ the graph

class SimpleGraph:
    """n, the weighted adjacency {v: {u: w}} (w a Fraction, exact), the strengths k and the total
    weight m (each edge once) of the simple undirected graph of an edge list."""

    def __init__(self, n, edges, weighted=False):
        self.n = int(n)
        self.adj = [dict() for _ in range(self.n)]
        for e in edges:
            a, b = int(e[0]), int(e[1])
            if a == b:
                continue
            w = Fraction(float(e[2])) if weighted and len(e) > 2 else Fraction(1)
            self.adj[a][b] = self.adj[a].get(b, Fraction(0)) + w
            self.adj[b][a] = self.adj[b].get(a, Fraction(0)) + w
        self.k = [sum(d.values(), Fraction(0)) for d in self.adj]
        self.m = sum(self.k, Fraction(0)) / 2

    @classmethod
    def from_objects_graph(cls, g, weighted):
        return cls(g.n, g.edges, weighted and g.weighted)

    def components(self):
        seen, out = [False] * self.n, []
        for s in range(self.n):
            if seen[s]:
                continue
            seen[s], stack, comp = True, [s], [s]
            while stack:
                v = stack.pop()
                for u in self.adj[v]:
                    if not seen[u]:
                        seen[u] = True
                        stack.append(u)
                        comp.append(u)
            out.append(comp)
        return out


def lane_fixture(meta_tags, weighted_entry, has_weights):
    """Whether a fixture is in the randomized lane: its simple graph is the fixture itself (no
    loops, no parallel edges, no zero or negative weight) and it has an edge. A weighted entry needs
    a weighted fixture."""
    tags = set(meta_tags)
    if tags & {"loops", "multi_edges", "negative_weights", "zero_weights", "edgeless"}:
        return False
    return has_weights or not weighted_entry


# ------------------------------------------------------------------ answers

def blocks(flat):
    """The per-seed blocks of a lane answer: for each seed in the order asked, its length L and
    then L numbers."""
    out, i = [], 0
    flat = [float(x) for x in flat]
    while i < len(flat):
        L = flat[i]
        if not (math.isfinite(L) and L >= 0 and L == int(L)) or i + 1 + int(L) > len(flat):
            raise LayerError(f"value {i} ({L!r}) is not the length of a block that fits")
        out.append(flat[i + 1:i + 1 + int(L)])
        i += 1 + int(L)
    return out


def encode_blocks(bs):
    out = []
    for b in bs:
        out.append(float(len(b)))
        out.extend(float(x) for x in b)
    return out


def split_answer(block, returns, n):
    """(reported quality or None, labels) of one seed's block. `returns`: labels (a label per
    node) or quality_labels (the reported quality, then a label per node)."""
    want = n + (1 if returns == "quality_labels" else 0)
    if len(block) != want:
        raise LayerError(f"{len(block)} values where {want} are due ({returns}, {n} nodes)")
    if returns == "quality_labels":
        return block[0], list(block[1:])
    return None, list(block)


def groups_of(labels):
    """{label: [nodes]} in first-appearance order."""
    out = {}
    for v, c in enumerate(labels):
        out.setdefault(c, []).append(v)
    return out


# ------------------------------------------------------------------ (a) objectives

def _inside(g, lab):
    """Total weight inside groups, the strength sum per group, the size per group."""
    win, K, size = Fraction(0), {}, {}
    for v in range(g.n):
        c = lab[v]
        K[c] = K.get(c, Fraction(0)) + g.k[v]
        size[c] = size.get(c, 0) + 1
        for u, w in g.adj[v].items():
            if u > v and lab[u] == c:
                win += w
    return win, K, size


def modularity(g, lab, resolution=1.0):
    """Newman's modularity at resolution gamma, exactly: sum_c [W_c / m - gamma (K_c / 2m)^2],
    W_c the weight inside group c and K_c its strength. None without edges (0 / 0)."""
    if g.m == 0:
        return None
    gm = Fraction(float(resolution))
    win, K, _ = _inside(g, lab)
    return win / g.m - gm * sum(x * x for x in K.values()) / (4 * g.m * g.m)


def cpm(g, lab, resolution):
    """The constant Potts model quality (1/2m) sum_ij (A_ij - gamma) delta(c_i, c_j), the diagonal
    included (igraph's quality): (2 W - gamma sum_c n_c^2) / 2m. None without edges."""
    if g.m == 0:
        return None
    gm = Fraction(float(resolution))
    win, _, size = _inside(g, lab)
    return (2 * win - gm * sum(s * s for s in size.values())) / (2 * g.m)


def spinglass_energy(g, lab, resolution=1.0):
    """The Hamiltonian -sum_{i<j} (A_ij - gamma k_i k_j / 2m) delta(c_i, c_j) of Reichardt and
    Bornholdt (2006) with the configuration null model. None without edges."""
    if g.m == 0:
        return None
    gm = Fraction(float(resolution))
    win, K, _ = _inside(g, lab)
    sq = {}
    for v in range(g.n):
        sq[lab[v]] = sq.get(lab[v], Fraction(0)) + g.k[v] * g.k[v]
    pairs = sum((K[c] * K[c] - sq[c]) / 2 for c in K)
    return -(win - gm * pairs / (2 * g.m))


OBJECTIVES = {"modularity": modularity, "cpm": cpm, "spinglass_energy": spinglass_energy}


def objective(name, g, lab, resolution):
    return OBJECTIVES[name](g, lab, resolution)


def recompute_check(g, lab, reported, spec):
    """(ok, detail) of layer (a): the reported quality equals the exact quality of the partition
    within spec tol (absolute, on a quality of order one)."""
    exact = objective(spec["objective"], g, lab, spec.get("resolution", 1.0))
    if exact is None:
        ok = reported is not None and reported != reported
        return ok, "" if ok else f"no edge: the quality is undefined, {reported!r} reported"
    if reported is None or not math.isfinite(reported):
        return False, f"reported {reported!r}, exact {float(exact)!r}"
    d = abs(Fraction(reported) - exact)
    ok = d <= Fraction(float(spec.get("tol", 1e-12)))
    return ok, "" if ok else f"reported {reported!r}, exact {float(exact)!r} ({float(d):.3g} apart)"


# ------------------------------------------------------------------ (b) properties

def _gains_node(g, lab, name, gamma):
    """The largest gain of the objective from moving one node to a neighbouring group or to a new
    group of its own, with the node and the move."""
    _, K, size = _inside(g, lab)
    best = (Fraction(-1), None)
    for v in range(g.n):
        A = lab[v]
        to = {}
        for u, w in g.adj[v].items():
            to[lab[u]] = to.get(lab[u], Fraction(0)) + w
        kvA = to.get(A, Fraction(0))
        KA, nA = K[A] - g.k[v], size[A] - 1
        for B in list(to) + [None]:
            if B == A or (B is None and nA == 0):
                continue
            kvB = to.get(B, Fraction(0)) if B is not None else Fraction(0)
            if name == "modularity":
                KB = K[B] if B is not None else Fraction(0)
                gain = (kvB - kvA) / g.m - gamma * g.k[v] * (KB - KA) / (2 * g.m * g.m)
            else:                                   # cpm
                nB = size[B] if B is not None else 0
                gain = (kvB - kvA - gamma * (nB - nA)) / g.m
            if gain > best[0]:
                best = (gain, (v, B))
    return best


def _gains_merge(g, lab, name, gamma):
    _, K, size = _inside(g, lab)
    between = {}
    for v in range(g.n):
        for u, w in g.adj[v].items():
            if u > v and lab[u] != lab[v]:
                key = (lab[v], lab[u]) if (repr(lab[v]) < repr(lab[u])) else (lab[u], lab[v])
                between[key] = between.get(key, Fraction(0)) + w
    best = (Fraction(-1), None)
    for (a, b_), w in between.items():
        if name == "modularity":
            gain = w / g.m - gamma * K[a] * K[b_] / (2 * g.m * g.m)
        else:
            gain = (w - gamma * size[a] * size[b_]) / g.m
        if gain > best[0]:
            best = (gain, (a, b_))
    return best


def prop_connected(g, lab, spec):
    for c, nodes in groups_of(lab).items():
        members = set(nodes)
        seen, stack = {nodes[0]}, [nodes[0]]
        while stack:
            v = stack.pop()
            for u in g.adj[v]:
                if u in members and u not in seen:
                    seen.add(u)
                    stack.append(u)
        if len(seen) != len(members):
            return False, f"group {c:g} ({len(members)} nodes) falls in pieces: node {min(members - seen)} unreached"
    return True, ""


def prop_node_optimal(g, lab, spec):
    if g.m == 0:
        return True, ""
    gamma = Fraction(float(spec.get("resolution", 1.0)))
    gain, where = _gains_node(g, lab, spec["objective"], gamma)
    ok = gain <= Fraction(float(spec.get("slack", 0.0)))
    return ok, "" if ok else f"moving node {where[0]} gains {float(gain):.3g}"


def prop_merge_optimal(g, lab, spec):
    if g.m == 0:
        return True, ""
    gamma = Fraction(float(spec.get("resolution", 1.0)))
    gain, where = _gains_merge(g, lab, spec["objective"], gamma)
    ok = gain <= Fraction(float(spec.get("slack", 0.0)))
    return ok, "" if ok else f"merging groups {where[0]:g} and {where[1]:g} gains {float(gain):.3g}"


def prop_dominant(g, lab, spec):
    """Every node's label scores the most among its neighbours' labels (by total weight with a
    weighted graph), ties included; a node without neighbours keeps any label."""
    for v in range(g.n):
        score = {}
        for u, w in g.adj[v].items():
            score[lab[u]] = score.get(lab[u], Fraction(0)) + w
        if score and score.get(lab[v], Fraction(0)) < max(score.values()):
            return False, f"node {v}'s label {lab[v]:g} is not dominant among its neighbours"
    return True, ""


def prop_groups_k(g, lab, spec):
    k = int(spec["k"])
    have = len(groups_of(lab))
    return have == k, "" if have == k else f"{have} groups, {k} asked"


PROPERTIES = {"connected": prop_connected, "node_optimal": prop_node_optimal,
              "merge_optimal": prop_merge_optimal, "dominant": prop_dominant, "groups_k": prop_groups_k}


def partition_problem(lab, n):
    """Why `lab` is no partition of n nodes (a finite label per node), or ''."""
    if len(lab) != n:
        return f"{len(lab)} labels for {n} nodes"
    bad = [v for v, x in enumerate(lab) if not (isinstance(x, float) and math.isfinite(x))]
    return f"node {bad[0]}'s label {lab[bad[0]]!r} is not a finite number" if bad else ""


def property_checks(g, lab, spec):
    """[(name, ok, detail)] of layer (b), `partition` first; when the labels are no partition the
    other properties are not evaluated (each fails)."""
    why = partition_problem(lab, g.n)
    out = [("partition", not why, why)]
    for name in spec.get("properties", []):
        if why:
            out.append((name, False, "no partition"))
        else:
            ok, detail = PROPERTIES[name](g, lab, spec)
            out.append((name, ok, detail))
    return out


# ------------------------------------------------------------------ (c) distribution

STAT_DIGITS = 10     # statistics are compared rounded to 1e-10: two tools' float sums of one partition agree


def statistic(name, g, lab, spec):
    if name == "groups":
        return float(len(groups_of(lab)))
    if name == "quality":
        q = objective(spec["objective"], g, lab, spec.get("resolution", 1.0))
        return math.nan if q is None else round(float(q), STAT_DIGITS)
    raise LayerError(f"unknown statistic {name!r}")


def ks_2samp(a, b):
    """(D, p): the two-sample Kolmogorov-Smirnov statistic and its asymptotic p-value with
    Stephens' small-sample correction (Press et al., Numerical Recipes, probks). With ties the
    p-value is conservative (larger than exact)."""
    a, b = sorted(a), sorted(b)
    na, nb = len(a), len(b)
    if not na or not nb:
        return 0.0, 1.0
    i = j = 0
    d = 0.0
    while i < na and j < nb:
        x = min(a[i], b[j])
        while i < na and a[i] == x:
            i += 1
        while j < nb and b[j] == x:
            j += 1
        d = max(d, abs(i / na - j / nb))
    en = math.sqrt(na * nb / (na + nb))
    return d, _probks((en + 0.12 + 0.11 / en) * d)


def _probks(lam):
    if lam < 1e-12:
        return 1.0
    s, sign, prev = 0.0, 2.0, 0.0
    for k in range(1, 101):
        term = sign * math.exp(-2.0 * k * k * lam * lam)
        s += term
        if abs(term) <= 1e-10 * prev or abs(term) <= 1e-12 * s:
            return min(1.0, max(0.0, s))
        sign, prev = -sign, abs(term)
    return 1.0


def chi2_homogeneity(a, b, min_count=10):
    """(statistic, df, p) of the chi-square test that two samples of outcomes come from one law.
    Outcomes seen fewer than `min_count` times in the two samples together are pooled into one
    class (so that every expected count is at least min_count / 2 with equal samples); df =
    classes - 1. No test (p 1) with fewer than two classes."""
    na, nb = len(a), len(b)
    if not na or not nb:
        return 0.0, 0, 1.0
    count = {}
    for x in a:
        count.setdefault(x, [0, 0])[0] += 1
    for x in b:
        count.setdefault(x, [0, 0])[1] += 1
    classes, rare = [], [0, 0]
    for x in sorted(count):
        ca, cb = count[x]
        if ca + cb >= min_count:
            classes.append((ca, cb))
        else:
            rare[0] += ca
            rare[1] += cb
    if sum(rare):
        classes.append(tuple(rare))
    if len(classes) < 2:
        return 0.0, 0, 1.0
    n = na + nb
    stat = 0.0
    for ca, cb in classes:
        tot = ca + cb
        for c, ns in ((ca, na), (cb, nb)):
            e = tot * ns / n
            stat += (c - e) ** 2 / e
    df = len(classes) - 1
    return stat, df, gammaincc(df / 2.0, stat / 2.0)


def gammaincc(a, x):
    """The regularized upper incomplete gamma function Q(a, x) (Numerical Recipes gammq)."""
    if x <= 0:
        return 1.0
    gln = math.lgamma(a)
    if x < a + 1:                                   # series for P, Q = 1 - P
        ap, s = a, 1.0 / a
        d = s
        for _ in range(1000):
            ap += 1
            d *= x / ap
            s += d
            if abs(d) < abs(s) * 1e-15:
                break
        return max(0.0, 1.0 - s * math.exp(-x + a * math.log(x) - gln))
    b = x + 1 - a                                   # continued fraction for Q (Lentz)
    c, d = 1.0 / 1e-300, 1.0 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c
        c = 1e-300 if abs(c) < 1e-300 else c
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1) < 1e-15:
            break
    return min(1.0, math.exp(-x + a * math.log(x) - gln) * h)


def two_sample(a, b):
    """[(test, statistic, p)] of the two tests of layer (c) on samples a and b (NaN left out)."""
    a = [x for x in a if x == x]
    b = [x for x in b if x == x]
    d, p_ks = ks_2samp(a, b)
    c2, df, p_c2 = chi2_homogeneity(a, b)
    return [("ks", d, p_ks), (f"chi2[{df}]", c2, p_c2)]


def holm(pvalues, alpha):
    """Holm's step-down rejections at family-wise level alpha: a list of booleans, in the order of
    `pvalues` (Holm 1979)."""
    order = sorted(range(len(pvalues)), key=lambda i: pvalues[i])
    out = [False] * len(pvalues)
    m = len(pvalues)
    for rank, i in enumerate(order):
        if pvalues[i] <= alpha / (m - rank):
            out[i] = True
        else:
            break
    return out


# ------------------------------------------------------------------ (d) determinism

def determinism_digest(flat):
    """sha256 of the answer's bytes (little-endian doubles, NaN with its payload as sent)."""
    h = hashlib.sha256(b"randomized 1\n")
    for x in flat:
        h.update(struct.pack("<d", float(x)))
    return h.hexdigest()
