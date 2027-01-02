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


# ------------------------------------------------------------------ (a) the map equation
#
# The two-level map equation of Rosvall and Bergstrom (2008, PNAS 105:1118, "Maps of random walks
# on complex networks reveal community structure"), in bits: for a partition M of the nodes,
#
#     L(M) = q log q - 2 sum_c q_c log q_c - sum_v p_v log p_v + sum_c (q_c + P_c) log(q_c + P_c)
#
# with p_v the visit rate of node v, P_c = sum_{v in c} p_v, q_c the rate at which the walk leaves
# module c and q = sum_c q_c. Two flows, as the tools define them:
#
#   map_equation           the undirected flow of the paper: p_v = k_v / 2m, and q_c the weight of
#                          the links leaving c over 2m (no teleportation). Infomap (directed = False)
#                          and python-igraph 1.0's community_infomap on an undirected network.
#   map_equation_teleport  the directed flow of the paper with teleportation tau = 0.15 to a node
#                          drawn uniformly (Infomap's to_nodes), recorded in the codelength (Infomap's
#                          recorded_teleportation): a node with out-links follows one with
#                          probability 1 - tau in proportion to its weight and teleports otherwise, a
#                          node without out-links always teleports; p is the stationary law, and
#                          q_c = sum_{a in c} p_a (t_a (n - n_c) / n + (1 - t_a) w(a, outside c) / w_a),
#                          t_a the teleportation rate of node a. An undirected network is read as
#                          directed with every link in both directions (how R igraph's
#                          cluster_infomap read it before C core 1.0: measures/communities/infomap.md).
#
# Under the undirected flow every rate is rational and kept exact; the stationary law of the
# directed flow is found by power iteration in doubles (the chain contracts by 1 - tau in L1 per
# step, so 400 steps leave only the rounding of doubles). Only the logarithms are taken in doubles,
# so a map equation is exact to about 1e-15 bits, not to the last bit. With no link
# (no flow) the map equation is undefined: None.

MAP_TAU = 0.15


class Flow:
    """The flow of a map equation on n nodes: p[v] the visit rate, t[v] the rate at which the walk
    teleports from v (0 without teleportation), out[v] = {u: f} the flow on the links v -> u and
    inn[v] = {u: f} on u -> v (self-links left out: they never leave a module)."""

    def __init__(self, n, p, t, arcs):
        self.n, self.p, self.t = n, p, t
        self.out = [dict() for _ in range(n)]
        self.inn = [dict() for _ in range(n)]
        for a, b, f in arcs:
            if a != b and f:
                self.out[a][b] = self.out[a].get(b, 0) + f
                self.inn[b][a] = self.inn[b].get(a, 0) + f
        self.node_term = sum(_plogp(x) for x in p)


def _plogp(x):
    return float(x) * math.log2(x) if x > 0 else 0.0


def undirected_flow(g):
    """The flow of the undirected map equation on a SimpleGraph, exact; None without links."""
    if g.m == 0:
        return None
    two_m = 2 * g.m
    arcs = [(v, u, w / two_m) for v in range(g.n) for u, w in g.adj[v].items()]
    return Flow(g.n, [k / two_m for k in g.k], [Fraction(0)] * g.n, arcs)


def teleport_flow(n, arcs, tau=MAP_TAU):
    """The flow of the directed map equation with teleportation tau to nodes, recorded, on the
    weighted arcs (a, b, w), w > 0 (self-links count in a node's out-weight and keep the walk
    in place); None without nodes or arcs."""
    if n == 0 or not arcs:
        return None
    tau = float(tau)
    wout = [0.0] * n
    for a, _b, w in arcs:
        wout[a] += float(w)
    t = [tau if wout[a] > 0 else 1.0 for a in range(n)]
    p = [1.0 / n] * n
    for _ in range(400):
        tele = sum(p[a] * t[a] for a in range(n)) / n
        nxt = [tele] * n
        for a, b, w in arcs:
            nxt[b] += p[a] * (1.0 - t[a]) * float(w) / wout[a]
        s = math.fsum(nxt)
        p = [x / s for x in nxt]
    flows = [(a, b, p[a] * (1.0 - t[a]) * float(w) / wout[a]) for a, b, w in arcs]
    return Flow(n, p, t, flows)


def both_ways(g):
    """The arcs of a SimpleGraph with every link in both directions."""
    return [(v, u, w) for v in range(g.n) for u, w in g.adj[v].items()]


def _map_modules(fl, lab):
    """{module: [P, T, N, F]}: visit rate, teleportation rate, size, flow on links leaving it."""
    mod = {}
    for v in range(fl.n):
        c = mod.setdefault(lab[v], [0, 0, 0, 0])
        c[0] += fl.p[v]
        c[1] += fl.p[v] * fl.t[v]
        c[2] += 1
        for u, f in fl.out[v].items():
            if lab[u] != lab[v]:
                c[3] += f
    return mod


def _exit(fl, c):
    P, T, N, F = c
    return T * (fl.n - N) / fl.n + F


def _map_length(fl, modules):
    qs = [_exit(fl, c) for c in modules]
    return (_plogp(sum(qs)) - 2 * sum(_plogp(q) for q in qs) - fl.node_term
            + sum(_plogp(q + c[0]) for q, c in zip(qs, modules)))


def map_equation_of(fl, lab):
    """The two-level map equation (bits) of partition lab under the flow fl; None without flow."""
    if fl is None:
        return None
    return _map_length(fl, list(_map_modules(fl, lab).values()))


def map_equation(g, lab, resolution=None):
    """The undirected map equation of the partition (Rosvall and Bergstrom 2008); the resolution
    is not a parameter of the map equation and is ignored."""
    return map_equation_of(flow_of("map_equation", g), lab)


def map_equation_teleport(g, lab, resolution=None):
    """The directed map equation, every link both ways, teleportation 0.15 to nodes, recorded."""
    return map_equation_of(flow_of("map_equation_teleport", g), lab)


FLOWS = {"map_equation": undirected_flow,
         "map_equation_teleport": lambda g: teleport_flow(g.n, both_ways(g)) if g.m else None}


def flow_of(name, g):
    """The flow of map objective `name` on g, computed once per graph."""
    cache = g.__dict__.setdefault("_flows", {})
    if name not in cache:
        cache[name] = FLOWS[name](g)
    return cache[name]
MINIMIZED = {"spinglass_energy", "map_equation", "map_equation_teleport"}

OBJECTIVES = {"modularity": modularity, "cpm": cpm, "spinglass_energy": spinglass_energy,
              "map_equation": map_equation, "map_equation_teleport": map_equation_teleport}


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

def _map_gains_node(fl, lab):
    """The largest decrease of the map equation from moving one node to a module it has a link to
    (either way) or to a new module of its own, with the node and the move."""
    mod = _map_modules(fl, lab)
    base_q = {c: _exit(fl, x) for c, x in mod.items()}
    Q = sum(base_q.values())

    def term(c, q):
        return -2 * _plogp(q) + _plogp(q + c[0])

    best = (-1.0, None)
    for v in range(fl.n):
        A = lab[v]
        fo, fi = {}, {}
        for u, f in fl.out[v].items():
            fo[lab[u]] = fo.get(lab[u], 0) + f
        for u, f in fl.inn[v].items():
            fi[lab[u]] = fi.get(lab[u], 0) + f
        fo_tot = sum(fo.values(), 0)
        pv, tv = fl.p[v], fl.p[v] * fl.t[v]
        P, T, N, F = mod[A]
        a2 = [P - pv, T - tv, N - 1, F - (fo_tot - fo.get(A, 0)) + fi.get(A, 0)]
        qa2 = _exit(fl, a2)
        for B in sorted(set(fo) | set(fi) | {None}, key=repr):
            if B == A or (B is None and N == 1):
                continue
            Pb, Tb, Nb, Fb = mod[B] if B is not None else (0, 0, 0, 0)
            b2 = [Pb + pv, Tb + tv, Nb + 1, Fb + (fo_tot - fo.get(B, 0)) - fi.get(B, 0)]
            qb2 = _exit(fl, b2)
            old = _plogp(Q) + term(mod[A], base_q[A]) + (term(mod[B], base_q[B]) if B is not None else 0)
            Q2 = Q - base_q[A] + qa2 - (base_q[B] if B is not None else 0) + qb2
            new = _plogp(Q2) + term(a2, qa2) + term(b2, qb2)
            gain = old - new
            if gain > best[0]:
                best = (gain, (v, B))
    return best


def _map_gains_merge(fl, lab):
    """The largest decrease of the map equation from merging two modules joined by a link."""
    mod = _map_modules(fl, lab)
    base_q = {c: _exit(fl, x) for c, x in mod.items()}
    Q = sum(base_q.values())
    between = {}
    for v in range(fl.n):
        for u, f in fl.out[v].items():
            if lab[u] != lab[v]:
                key = (lab[v], lab[u]) if repr(lab[v]) < repr(lab[u]) else (lab[u], lab[v])
                between[key] = between.get(key, 0) + f
    best = (-1.0, None)
    for (a, b_), f in sorted(between.items(), key=repr):
        A, B = mod[a], mod[b_]
        m2 = [A[0] + B[0], A[1] + B[1], A[2] + B[2], A[3] + B[3] - f]
        q2 = _exit(fl, m2)
        old = (_plogp(Q) - 2 * _plogp(base_q[a]) - 2 * _plogp(base_q[b_])
               + _plogp(base_q[a] + A[0]) + _plogp(base_q[b_] + B[0]))
        new = _plogp(Q - base_q[a] - base_q[b_] + q2) - 2 * _plogp(q2) + _plogp(q2 + m2[0])
        if old - new > best[0]:
            best = (old - new, (a, b_))
    return best


def _gains_node(g, lab, name, gamma):
    """The largest gain of the objective from moving one node to a neighbouring group or to a new
    group of its own, with the node and the move (a gain of a minimized objective is its decrease)."""
    if name in FLOWS:
        return _map_gains_node(flow_of(name, g), lab)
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
    if name in FLOWS:
        return _map_gains_merge(flow_of(name, g), lab)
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


# ------------------------------------------------------------------ (b) the Leiden refinement
#
# The Leiden method (Traag, Waltman and van Eck 2019, "From Louvain to Leiden: guaranteeing well-
# connected communities", Sci Rep 9:5233) builds every community of its last iteration by its
# refinement phase: starting from single (aggregate) nodes, a part X is merged into a refined part
# T of the same community C only when X and T are each well connected to C, ||X|| (||C|| - ||X||)
# gamma <= E(X, C - X) and likewise for T, and the merge does not lower the quality,
# E(X, T) >= gamma ||X|| ||T||; the merged parts are the nodes of the next level, and an iteration
# ends when every community is one aggregate node. So at a stable iteration every community has a
# binary merge tree whose every merge passed those three tests: the community is `dense` in the
# sense below, which the paper calls subpartition gamma-density (the guarantee of a stable
# iteration, with node optimality; gamma-separation, every pair of communities E(C, D) <= gamma
# ||C|| ||D||, is merge_optimal). With the constant Potts model ||S|| is the number of nodes of S
# and E counts weight; with modularity at resolution r, ||S|| is the strength K_S and gamma is
# r / 2m (the merge gain of modularity is (E(X, T) - r K_X K_T / 2m) / m).
#
#   S subset of C is dense when |S| = 1, or S splits into dense X and T with
#       E(X, T) >= gamma ||X|| ||T||,
#       E(X, C - X) >= gamma ||X|| (||C|| - ||X||),   E(T, C - T) >= gamma ||T|| (||C|| - ||T||).
#
# Whether such a tree exists is decided exactly, in integers (every weight and norm times a common
# denominator), by two methods:
#
#   subsets   dynamic programming over every subset of C (3^|C| pairs): the definition read bottom
#             up, for communities of at most DENSE_MAX nodes. The reference the search is proved
#             against.
#   search    the dense parts themselves, built from the single nodes by merging: a part is kept
#             when it is well connected to C, two disjoint kept parts merge when the merge does not
#             lower the quality, and the community is dense exactly when C itself is reached. Only
#             parts that are dense are ever built, and only pairs joined by an edge are tried (a
#             pair without one cannot pass E(X, T) >= gamma ||X|| ||T|| when gamma ||X|| ||T|| is
#             above the slack, which is checked first, node by node), so a community is decided in
#             time that follows the number of its dense parts, not 2^|C|. Larger parts are
#             extended first, which reaches C quickly when a tree exists. A node that is not well
#             connected to C on its own settles the answer at once (it is a leaf of every tree).
#             The search stops without an answer after DENSE_WORK merges tried, or DENSE_LOOKS
#             times as many kept parts looked at for one (about a second or two).
#
# A community is decided by the search when it ends within its budget, else by the subsets when
# it has at most DENSE_MAX nodes; otherwise it is counted as not decided and reported, never
# passed silently as decided. A tree the search finds is returned (dense_tree) and can be checked
# on its own, in rational arithmetic, by dense_tree_problem. `slack` (the entry's) is allowed on
# each inequality, scaled as a quality gain (divided by m), for a tool's floating-point
# comparison of a gain of zero.

DENSE_MAX = 12
DENSE_WORK = 60000        # merges tried by one search
DENSE_LOOKS = 150         # and, times DENSE_WORK, kept parts looked at while choosing them


def _dense_setup(g, nodes, objective_name, resolution, slack):
    """(size per node, gamma, eps, weights inside the community by node index), all exact."""
    r = Fraction(float(resolution))
    if objective_name == "modularity":
        size = [g.k[v] for v in nodes]
        gamma = r / (2 * g.m)
    elif objective_name == "cpm":
        size = [Fraction(1)] * len(nodes)
        gamma = r
    else:
        raise LayerError(f"the Leiden refinement is not defined for {objective_name!r}")
    eps = Fraction(float(slack)) * g.m                 # a quality gain of `slack`, in weight units
    idx = {v: i for i, v in enumerate(nodes)}
    wt = [dict() for _ in nodes]
    for i, v in enumerate(nodes):
        for u, w in g.adj[v].items():
            j = idx.get(u)
            if j is not None and j != i:
                wt[i][j] = w
    return size, gamma, eps, wt


def _dense_integers(size, gamma, eps, wt):
    """The same quantities in integers: every weight and norm times D, gamma = p / q, so that
    (a + eps) >= gamma x y  <=>  (a D + eps D) q D >= p (x D) (y D)."""
    D = 1
    for x in (*size, eps, *(w for row in wt for w in row.values())):
        D = D * x.denominator // math.gcd(D, x.denominator)
    return ([int(x * D) for x in size], [{j: int(w * D) for j, w in row.items()} for row in wt],
            int(eps * D), gamma.numerator, gamma.denominator * D)


def _dense_subsets(size, gamma, eps, wt):
    """Whether the community is dense: dynamic programming over all its subsets."""
    k = len(size)
    size, wt, e, p, qD = _dense_integers(size, gamma, eps, wt)
    full = (1 << k) - 1
    inner = [0] * (1 << k)                             # weight inside each subset
    norm = [0] * (1 << k)
    for S in range(1, 1 << k):
        low = (S & -S).bit_length() - 1
        rest = S & ~(1 << low)
        inner[S] = inner[rest] + sum(w for j, w in wt[low].items() if rest >> j & 1)
        norm[S] = norm[rest] + size[low]
    NC, EC = norm[full], inner[full]

    def well(S):                                       # E(S, C - S) >= gamma ||S|| (||C|| - ||S||)
        cut = EC - inner[S] - inner[full & ~S]
        return (cut + e) * qD >= p * norm[S] * (NC - norm[S])
    ok = [False] * (1 << k)
    for S in sorted(range(1, 1 << k), key=lambda S: bin(S).count("1")):
        if S & (S - 1) == 0:
            ok[S] = well(S)
            continue
        low = S & -S
        found = False
        X = (S - 1) & S
        while X:                                       # X holds the lowest node: each split once
            if X & low and ok[X]:
                T = S ^ X
                if ok[T] and (inner[S] - inner[X] - inner[T] + e) * qD >= p * norm[X] * norm[T]:
                    found = True
                    break
            X = (X - 1) & S
        ok[S] = found and (S == full or well(S))
    return ok[full]


def _dense_search(size, gamma, eps, wt, work):
    """(answer, tree) by building the dense parts: answer True with the merge tree found (nested
    pairs of node indices), False when no tree exists, None when `work` merges were tried (or
    DENSE_LOOKS times as many parts looked at) without an answer, or the search does not apply (a pair of parts without an edge could pass the merge
    test: a norm of zero, gamma zero or a slack above gamma times the two smallest norms)."""
    import heapq
    k = len(size)
    size, wt, e, p, qD = _dense_integers(size, gamma, eps, wt)
    full = (1 << k) - 1
    NC = sum(size)
    deg = [sum(row.values()) for row in wt]            # weight from each node into the community
    nbr = [0] * k
    for i, row in enumerate(wt):
        for j, w in row.items():
            if w:
                nbr[i] |= 1 << j
    low2 = sorted(size)[:2]
    if p <= 0 or low2[0] <= 0 or e * qD >= p * low2[0] * low2[1]:
        return None, None
    for i in range(k):                                 # a leaf of every tree
        if (deg[i] + e) * qD < p * size[i] * (NC - size[i]):
            return False, None
    # a kept part: mask -> (norm, weight inside, boundary mask, tree)
    part = {1 << i: (size[i], 0, nbr[i], i) for i in range(k)}
    holding = [[1 << i] for i in range(k)]             # the kept parts that hold each node
    heap = [(-1, 1 << i) for i in range(k)]
    heapq.heapify(heap)
    unwell = set()                                     # unions found not well connected
    tried = looked = 0
    while heap:
        _neg, X = heapq.heappop(heap)
        nX, iX, bX, tX = part[X]
        seen = set()
        b = bX
        while b:
            j = (b & -b).bit_length() - 1
            b &= b - 1
            looked += len(holding[j])
            if looked > DENSE_LOOKS * work:
                return None, None
            for T in holding[j]:
                if T & X or T in seen:
                    continue
                seen.add(T)
                S = X | T
                if S in part or S in unwell:
                    continue
                tried += 1
                if tried > work:
                    return None, None
                nT, iT, bT, tT = part[T]
                small, big = (X, T) if nX <= nT else (T, X)
                between, s = 0, small
                while s:                               # E(X, T), from the part with fewer nodes' weight
                    i = (s & -s).bit_length() - 1
                    s &= s - 1
                    for u, w in wt[i].items():
                        if big >> u & 1:
                            between += w
                if (between + e) * qD < p * nX * nT:
                    continue
                if S == full:
                    return True, (tX, tT)
                nS, iS = nX + nT, iX + iT + between
                dS, s = 0, S
                while s:
                    i = (s & -s).bit_length() - 1
                    s &= s - 1
                    dS += deg[i]
                if (dS - 2 * iS + e) * qD < p * nS * (NC - nS):    # not well connected: never a part
                    unwell.add(S)
                    continue
                part[S] = (nS, iS, (bX | bT) & ~S, (tX, tT))
                s = S
                while s:
                    i = (s & -s).bit_length() - 1
                    s &= s - 1
                    holding[i].append(S)
                heapq.heappush(heap, (-bin(S).count("1"), S))
    return False, None


def dense_tree(g, nodes, objective_name, resolution, slack, work=None):
    """(answer, tree) for community `nodes` (a list): True with a merge tree of well-connected
    parts (nested pairs of nodes; a single node for a community of one) when the search finds one,
    True or False without a tree when the subsets decide, (None, None) when not decided."""
    if len(nodes) == 1:
        return True, nodes[0]
    size, gamma, eps, wt = _dense_setup(g, nodes, objective_name, resolution, slack)
    ans, tree = _dense_search(size, gamma, eps, wt, DENSE_WORK if work is None else work)
    if ans is None and len(nodes) <= DENSE_MAX:
        ans = _dense_subsets(size, gamma, eps, wt)

    def named(t):
        return nodes[t] if isinstance(t, int) else (named(t[0]), named(t[1]))
    return ans, (named(tree) if tree is not None else None)


def dense_tree_problem(g, nodes, tree, objective_name, resolution, slack):
    """Why `tree` (nested pairs of nodes) is no merge tree of well-connected parts of community
    `nodes`, or ''. Read from the definition in rational arithmetic, apart from the search."""
    size, gamma, eps, _wt = _dense_setup(g, nodes, objective_name, resolution, slack)
    norm_of = dict(zip(nodes, size))
    C = set(nodes)
    NC = sum(size, Fraction(0))

    def norm(S):
        return sum((norm_of[v] for v in S), Fraction(0))

    def between(A, B):
        return sum((w for v in A for u, w in g.adj[v].items() if u in B), Fraction(0))

    def walk(t, root):
        if isinstance(t, tuple):
            if len(t) != 2:
                return None, f"a merge of {len(t)} parts"
            X, why = walk(t[0], False)
            if why:
                return None, why
            T, why = walk(t[1], False)
            if why:
                return None, why
            if X & T:
                return None, f"parts share node {min(X & T)}"
            if between(X, T) + eps < gamma * norm(X) * norm(T):
                return None, f"merging parts of {len(X)} and {len(T)} nodes lowers the quality"
            S = X | T
        else:
            if t not in C:
                return None, f"node {t} is not in the community"
            S = {t}
        if not root and between(S, C - S) + eps < gamma * norm(S) * (NC - norm(S)):
            return None, f"a part of {len(S)} nodes is not well connected"
        return S, ""
    S, why = walk(tree, True)
    if not why and S != C:
        why = f"the tree holds {len(S)} of the community's {len(C)} nodes"
    return why


def _dense_parts(g, nodes, objective_name, resolution, slack):
    """Whether community `nodes` (a list) is dense (above); None when not decided."""
    return dense_tree(g, nodes, objective_name, resolution, slack)[0]


def prop_dense(g, lab, spec):
    """Every community is dense (the Leiden refinement, above), those not decided set apart."""
    if g.m == 0:
        return True, ""
    cache = g.__dict__.setdefault("_dense_cache", {})   # a seed sample returns the same groups often
    open_ = []
    for c, nodes in groups_of(lab).items():
        key = (spec["objective"], float(spec.get("resolution", 1.0)), float(spec.get("slack", 0.0)), tuple(sorted(nodes)))
        if key not in cache:
            cache[key] = _dense_parts(g, nodes, key[0], key[1], key[2])
        r = cache[key]
        if r is None:
            open_.append(len(nodes))
        elif not r:
            return False, f"group {c:g} ({len(nodes)} nodes) has no merge tree of well-connected parts"
    return True, (f"not decided on {len(open_)} group(s) of {min(open_)} to {max(open_)} nodes" if open_ else "")


PROPERTIES = {"connected": prop_connected, "node_optimal": prop_node_optimal,
              "merge_optimal": prop_merge_optimal, "dominant": prop_dominant, "groups_k": prop_groups_k,
              "dense": prop_dense}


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


def as_one(a, b, step=10.0 ** -STAT_DIGITS):
    """The samples a and b of one statistic, each value written as the least value that lies no more than `step` below
    it among the values of both, the groups taken from the smallest value up: what two programs make of one partition
    is one value, whatever its digits.

    Rounding each value to STAT_DIGITS places does not give that. A quality can lie on the border between two rounded
    values: the path 0 - 1 - 2 - 3 with weights 1, 1 and 158 in the groups {0, 1} and {2, 3} has the modularity
    631 / 51200 = 0.01232421875 exactly, which one library adds up as 0.012324218750000058 and another as
    0.012324218749999782; rounded to ten places they are 0.0123242188 and 0.0123242187, two values where there is one
    partition, and the tests refuse two samples that are the same answer at every seed. Any fixed grid has such borders.

    Here a border lies `step` above a value that occurs, so two numbers are parted only where they are more than
    `step` apart or a third value lies within `step` of both. The float sums of one partition differ by the rounding of
    their terms, at most k 2^-52 of a quality of order one with k terms, below 1e-10 up to 450,000 terms, so they are
    never parted by the first; and two partitions of an unweighted network of m edges differ in modularity by nothing or
    by 1 / (4 m^2) at least, above 1e-10 up to 50,000 edges, so there the second does not happen and every group is one
    partition's quality. Values that no number tells apart at `step` (denser qualities) are grouped as the grid grouped
    them, by width. NaN and the infinities stay what they are."""
    to, start = {}, None
    for x in sorted({x for x in [*a, *b] if x == x and abs(x) != math.inf}):
        if start is None or x - start > step:
            start = x
        to[x] = start
    return [to.get(x, x) for x in a], [to.get(x, x) for x in b]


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


TESTS_PER_STATISTIC = 2      # what two_sample returns, whatever the samples


def two_sample(a, b):
    """[(test, statistic, p)] of the two tests of layer (c) on samples a and b (NaN left out)."""
    a = [x for x in a if x == x]
    b = [x for x in b if x == x]
    d, p_ks = ks_2samp(a, b)
    c2, df, p_c2 = chi2_homogeneity(a, b)
    return [("ks", d, p_ks), (f"chi2[{df}]", c2, p_c2)]


REPEAT_TESTS = 2             # what `repeats` returns, whatever the samples


def repeats(a, b, answers=None):
    """[(test, statistic, p)] of the two tests for answers that repeat one another across seeds, more often than the law of the
    reference b makes them. `a` and `b` hold one hashable outcome per seed; `answers` the whole answers of a, where they are known.

    pairs   the number K of pairs of seeds of a with the same outcome. If a and b come from one law, a is a random half of the two
            together, whatever the law. Put each seed in a by a fair coin instead: K is then a sum over the outcomes of
            independent terms C(B, 2), B binomial, and P(K >= k) is at most the least E exp(t K - t k) over t > 0 (Chernoff). The
            half has the right size with probability C(n + m, n) / 2^(n + m), so dividing by that gives a bound for the fixed size.
    cycle   for each lag up to three quarters of the seeds, the disjoint pairs of seeds that far apart whose whole answers are the same,
            against the disjoint pairs of neighbouring seeds of b with one outcome: of one law, both are independent draws of one
            rate (that of whole answers is no larger than that of outcomes). Fisher's exact test, one-sided, times the number of lags."""
    from runner import rounding
    n, m = len(a), len(b)
    if n < 4 or m < 4:
        return [("repeated pairs", 0, 1.0), ("cycle of seeds", 0, 1.0)]
    ca, cb = {}, {}
    for x in a:
        ca[x] = ca.get(x, 0) + 1
    for x in b:
        cb[x] = cb.get(x, 0) + 1
    k = sum(c * (c - 1) // 2 for c in ca.values())
    sizes = {}
    for x in ca.keys() | cb.keys():
        s = ca.get(x, 0) + cb.get(x, 0)
        sizes[s] = sizes.get(s, 0) + 1
    best = 0.0
    for e in range(-14, 7) if k > sum(c * s * (s - 1) / 8 for s, c in sizes.items()) else ():
        t, mgf = 2.0 ** (e / 2), 0.0
        for s, c in sizes.items():
            ws = [math.lgamma(s + 1) - math.lgamma(i + 1) - math.lgamma(s - i + 1) + t * i * (i - 1) / 2 for i in range(s + 1)]
            top = max(ws)
            mgf += c * (top + math.log(math.fsum(math.exp(w - top) for w in ws)) - s * math.log(2))
        best = max(best, t * k - mgf)
    size = math.lgamma(n + m + 1) - math.lgamma(n + 1) - math.lgamma(m + 1) - (n + m) * math.log(2)
    whole = a if answers is None else answers
    ref = sum(b[i] == b[i + 1] for i in range(0, m - 1, 2))
    lags, low, at = 3 * n // 4, 1.0, 0
    for lag in range(1, lags + 1):
        first = [i for i in range(n - lag) if i // lag % 2 == 0]
        same = sum(whole[i] == whole[i + lag] for i in first)
        if same * (m // 2) <= ref * len(first):
            continue
        p = rounding.more_often(same, len(first), ref, m // 2)
        if p < low:
            low, at = p, lag
    return [("repeated pairs", k, math.exp(min(0.0, -best - size))), ("cycle of seeds", at, min(1.0, low * lags))]


def rank_shift(a, b):
    """(W, V): the rank sum of sample a among a and b together less its mean, and its variance, both given the two together and that
    every split of them is as likely (one law); ties share their mean rank."""
    n, m = len(a), len(b)
    count = {}
    for x in a:
        count.setdefault(x, [0, 0])[0] += 1
    for x in b:
        count.setdefault(x, [0, 0])[1] += 1
    below, w, ties = 0, 0.0, 0
    for x in sorted(count):
        i, j = count[x]
        w += i * (below + (i + j + 1) / 2)
        below += i + j
        ties += (i + j) ** 3 - (i + j)
    s = n + m
    return w - n * (s + 1) / 2, n * m / 12 * (s + 1 - ties / (s * (s - 1))) if s > 1 else 0.0


def both_sided(z):
    """The two-sided p of a normal deviate."""
    return math.erfc(abs(z) / math.sqrt(2)) if z > 0 else 1.0


def holm(pvalues, alpha, family=None):
    """Holm's step-down rejections at family-wise level alpha: a list of booleans, in the order of
    `pvalues` (Holm 1979). `family`: the number of tests of the whole family when `pvalues` holds
    only some of them (the others were not run). They count as not rejected, the least favourable
    case for a rejection: the i-th smallest p-value given is held to alpha / (family - i), so a
    test rejected here is rejected when the whole family is run, whatever the other p-values are
    (each of the smaller p-values given passed a threshold no looser than its own in the whole
    family, and a p-value not given that lies below it is below a threshold already passed). A
    test not rejected here may still be rejected in the whole family."""
    order = sorted(range(len(pvalues)), key=lambda i: pvalues[i])
    out = [False] * len(pvalues)
    m = max(len(pvalues), int(family or 0))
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
