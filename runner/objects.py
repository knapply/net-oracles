"""Object checks: the runner evaluates a candidate's returned object against the entry's property.

A property entry (a colouring is proper, a set is independent and maximal, removing a set of arcs
leaves no cycle) has the same reference on every fixture: each oracle checks its own object and
writes ones. A candidate that answers those ones without computing anything would match every row
(harness/constant_references.tsv). Such an entry names an object check in the manifest:

    mis_check:
      object:
        check: mis_check                # a function of CHECKS below
        lines: "one line per node of the candidate's maximal independent set (its index)"

and the candidate answers with the object itself (the lines `lines` describes, in the entry's
comparison mode, as any answer travels). The verify lane decodes the candidate's vector, computes
the property's checks here from the object and the fixture's own edge list, and judges the checks
it computed against the reference exactly as it would judge the candidate's own: the candidate's
claim is never read. An object that cannot be read (a node index out of range, a line of the
wrong shape) gives the checks it fails, or ObjectError when its shape is not the one described.

Each check is written from the property's definition (the manifest's `call` of the entry's
definition oracle), on the graph the entry's oracles check: the simple undirected graph of the
fixture (loops dropped, parallel edges merged) unless the check says otherwise. Every check is
proven in runner/tests/test_objects.py: on the objects of another lineage (NetworkX's and igraph's
own sets, colourings and partitions on every fixture of the corpus) it gives the reference, and on
planted faults (an edge inside an independent set, a clash of colours, an arc left on a cycle) it
gives the zero it must.
"""
import heapq
import math
from fractions import Fraction


class ObjectError(ValueError):
    """The candidate's vector is not an object of the shape the entry describes."""


class Graph:
    """A fixture's edge list as the checks read it: n, directed, and (source, target, weight) per
    input line in input order (weight 1.0 when the fixture has none)."""

    def __init__(self, n, directed, edges, weighted=False):
        self.n, self.directed, self.weighted = int(n), bool(directed), bool(weighted)
        self.edges = [(int(a), int(b), float(w)) for a, b, w in edges]

    @classmethod
    def from_csv(cls, path, n, directed, weighted):
        edges = []
        with open(path) as f:
            f.readline()
            for line in f:
                if line.strip():
                    p = line.strip().split(",")
                    edges.append((int(p[0]), int(p[1]), float(p[2]) if weighted else 1.0))
        return cls(n, directed, edges, weighted)

    def simple_adj(self):
        """{v: neighbours} of the simple undirected graph: loops dropped, parallel edges merged."""
        adj = {v: set() for v in range(self.n)}
        for a, b, _w in self.edges:
            if a != b:
                adj[a].add(b)
                adj[b].add(a)
        return adj


# ------------------------------------------------------------------ decoding

def lines_of(flat):
    """The lines of an answer from its flat vector (runner.references.flatten undone): a grouped
    vector (header -inf, number of groups, then each group as its length and its values) gives a
    tuple per line; a plain vector one number per line."""
    flat = [float(x) for x in flat]
    if len(flat) >= 2 and flat[0] == -math.inf:
        out, i = [], 2
        try:
            k = _count(flat[1])
            for _ in range(k):
                g = _count(flat[i])
                if i + 1 + g > len(flat):
                    raise ObjectError("a group runs past the end of the vector")
                out.append(tuple(flat[i + 1:i + 1 + g]))
                i += 1 + g
        except IndexError:
            raise ObjectError("the grouped vector ends inside its header") from None
        if i != len(flat):
            raise ObjectError(f"{len(flat) - i} values after the last group")
        return out
    return list(flat)


def _count(x):
    if not (math.isfinite(x) and x >= 0 and x == int(x)):
        raise ObjectError(f"{x!r} is not a group length")
    return int(x)


def group(line):
    """A line as a tuple (a one-number line is a group of one)."""
    return line if isinstance(line, tuple) else (line,)


def index(x, k):
    """x as an index 0 .. k - 1, or None when it is not one."""
    if isinstance(x, float) and math.isfinite(x) and x == int(x) and 0 <= int(x) < k:
        return int(x)
    return None


def node(g, x):
    """A node index of g, or None when x is not one."""
    return index(x, g.n)


def node_set(g, values):
    """The distinct node indices of `values`, or None when one is not a node or one repeats."""
    out = [node(g, x) for x in values]
    if any(v is None for v in out) or len(set(out)) != len(out):
        return None
    return set(out)


def labels(g, values):
    """A label per node (finite numbers), or None."""
    vals = [float(x) for x in values]
    if len(vals) != g.n or not all(math.isfinite(x) for x in vals):
        return None
    return vals


def b(x):
    return 1.0 if x else 0.0


# ------------------------------------------------------------------ properties

def independent(adj, s):
    return s is not None and not any(adj[v] & s for v in s)


def clique(adj, s):
    return s is not None and all((s - {v}) <= adj[v] for v in s)


def acyclic(n, arcs, directed):
    """No cycle among `arcs` ((a, b) pairs; a loop is a cycle): Kahn's algorithm when directed, a
    forest (no loop, no parallel pair, union-find) when undirected."""
    if directed:
        indeg = [0] * n
        out = [[] for _ in range(n)]
        for a, b_ in arcs:
            out[a].append(b_)
            indeg[b_] += 1
        stack = [v for v in range(n) if indeg[v] == 0]
        seen = 0
        while stack:
            v = stack.pop()
            seen += 1
            for w in out[v]:
                indeg[w] -= 1
                if indeg[w] == 0:
                    stack.append(w)
        return seen == n
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b_ in arcs:
        ra, rb = find(a), find(b_)
        if ra == rb:
            return False
        parent[ra] = rb
    return True


def degeneracy(adj):
    """The largest degree met when repeatedly removing a node of least degree."""
    alive = set(adj)
    best = 0
    while alive:
        v = min(alive, key=lambda x: (len(adj[x] & alive), x))
        best = max(best, len(adj[v] & alive))
        alive.remove(v)
    return best


def proper(adj, col):
    return col is not None and all(col[a] != col[w] for a in adj for w in adj[a])


# ------------------------------------------------------------------ the checks

CHECKS = {}


def check(name):
    def put(fn):
        CHECKS[name] = fn
        return fn
    return put


@check("mis_check")
def _mis(g, params, lines):
    """[(independent, maximal, contains the start)] of the candidate's maximal independent set on
    the simple graph, the start being the first node without a loop (none when every node has one).
    Object: one line per node of the set."""
    adj = g.simple_adj()
    s = node_set(g, [x for ln in lines for x in group(ln)])
    looped = {a for a, b_, _w in g.edges if a == b_}
    start = [v for v in range(g.n) if v not in looped][:1]
    if s is None:
        return [(0.0, 0.0, 0.0)]
    maximal = all(v in s or adj[v] & s for v in range(g.n))
    return [(b(independent(adj, s)), b(maximal), b(set(start) <= s))]


@check("greedy_color_valid")
def _greedy_colour(g, params, lines):
    """[proper, colours within the bound] of the candidate's colouring of the simple graph: the
    bound is the degeneracy + 1 for `smallest_last` and the largest degree + 1 otherwise.
    Object: one line per node, its colour."""
    adj = g.simple_adj()
    col = labels(g, [x for ln in lines for x in group(ln)])
    if col is None:
        raise ObjectError(f"a colour per node is due ({g.n} finite numbers)")
    if params.get("strategy") == "smallest_last":
        bound = degeneracy(adj) + 1
    else:
        bound = max((len(adj[v]) for v in adj), default=0) + 1
    return [b(proper(adj, col)), b(len(set(col)) <= bound)]


@check("st_coloring_valid")
def _st_colouring(g, params, lines):
    """1 per colouring of the five (greedy largest first, largest first with interchange, DSATUR,
    equitable with D + 1 colours, equitable with D + 3, D the largest degree of the simple graph):
    proper, and for the equitable ones every colour one of 0 .. k - 1 and the k class sizes
    (empty classes included) differing by at most one. Object: the five colourings one after
    another, n values each (st_coloring's answer)."""
    adj = g.simple_adj()
    vals = [x for ln in lines for x in group(ln)]
    if len(vals) != 5 * g.n:
        raise ObjectError(f"five colourings of {g.n} nodes are due, {len(vals)} values given")
    big = max((len(adj[v]) for v in adj), default=0)
    out = []
    for i in range(5):
        col = labels(g, vals[i * g.n:(i + 1) * g.n])
        ok = proper(adj, col)
        if i >= 3 and ok:
            k = big + (1 if i == 3 else 3)
            idx = [index(c, k) for c in col]
            if any(c is None for c in idx):
                ok = False
            else:
                sizes = [0] * k
                for c in idx:
                    sizes[c] += 1
                ok = max(sizes, default=0) - min(sizes, default=0) <= 1
        out.append(b(ok))
    return out


def _removed_arcs(g, lines):
    """The input positions of the candidate's removed edges, or None (a position out of range or
    repeated)."""
    pos = [x for ln in lines for x in group(ln)]
    idx = [index(x, len(g.edges)) for x in pos]
    if any(i is None for i in idx) or len(set(idx)) != len(idx):
        return None
    return set(idx)


@check("feedback_arc_set")
def _fas(g, params, lines):
    """[1] when the candidate's edges (their input positions, distinct) leave no cycle once
    removed: no directed cycle (a loop is one) when directed, a forest (no loop, no parallel pair)
    when undirected. Object: one line per removed edge, its position in the input (0-based)."""
    cut = _removed_arcs(g, lines)
    if cut is None:
        return [0.0]
    kept = [(a, b_) for i, (a, b_, _w) in enumerate(g.edges) if i not in cut]
    return [b(acyclic(g.n, kept, g.directed))]


@check("feedback_vertex_set")
def _fvs(g, params, lines):
    """[1] when removing the candidate's nodes (distinct) leaves no cycle (as feedback_arc_set).
    Object: one line per removed node."""
    s = node_set(g, [x for ln in lines for x in group(ln)])
    if s is None:
        return [0.0]
    kept = [(a, b_) for a, b_, _w in g.edges if a not in s and b_ not in s]
    return [b(acyclic(g.n, kept, g.directed))]


@check("fas_eades_bound")
def _fas_bound(g, params, lines):
    """[1] when the candidate's arcs are a feedback arc set of the simple digraph without 2-cycles
    (loops dropped; of each antiparallel pair the arc from the smaller node kept) with at most
    m / 2 - n / 6 arcs (Eades, Lin and Smyth 1993), or none (the bound is stated for connected
    digraphs; on an edgeless one it is negative while nothing needs removing). Object: one line
    per removed arc, `source target`."""
    pairs = {(a, b_) for a, b_, _w in g.edges if a != b_}
    arcs = sorted((a, b_) for a, b_ in pairs if (b_, a) not in pairs or a < b_)
    cut = []
    for ln in lines:
        t = group(ln)
        if len(t) != 2:
            raise ObjectError("an arc is a line of two node indices")
        u, v = node(g, t[0]), node(g, t[1])
        if u is None or v is None or (u, v) not in set(arcs):
            return [0.0]
        cut.append((u, v))
    if len(set(cut)) != len(cut):
        return [0.0]
    kept = [a for a in arcs if a not in set(cut)]
    small = len(cut) <= len(arcs) / 2 - g.n / 6 + 1e-12 or not cut
    return [b(small and acyclic(g.n, kept, True))]


def _independent_cover(adj, n, iset, cliques):
    cover = sorted(x for s in cliques for x in s) == list(range(n))
    return b(independent(adj, iset)), b(cover and all(clique(adj, s) for s in cliques))


@check("clique_removal_valid")
def _clique_removal(g, params, lines):
    """[the independent set is independent, the cliques are disjoint cliques covering the nodes] on
    the simple graph. Object: the independent set as the first line, then one line per clique."""
    if not lines:
        if g.n:
            raise ObjectError("the first line, the independent set, is missing")
        return [1.0, 1.0]
    adj = g.simple_adj()
    sets = [node_set(g, group(ln)) for ln in lines]
    if any(s is None for s in sets):
        return [b(sets[0] is not None and independent(adj, sets[0])), 0.0]
    i, c = _independent_cover(adj, g.n, sets[0], sets[1:])
    return [i, c]


@check("nx_ramsey_valid")
def _nx_ramsey(g, params, lines):
    """[ramsey clique a clique, its independent set independent, clique_removal's cliques disjoint
    cliques covering the nodes, its set independent, max_clique a clique, maximum_independent_set
    independent] on the simple graph. Object: ap_nx_ramsey's answer: three sets (ramsey clique,
    ramsey independent set, clique_removal's set) each as its size then its nodes, the number of
    cliques, each clique as its size then its nodes, max_clique and maximum_independent_set each as
    its size then its nodes, then the large clique size."""
    vals = [x for ln in lines for x in group(ln)]
    pos = [0]

    def take():
        if pos[0] >= len(vals):
            raise ObjectError("the answer ends early")
        x = vals[pos[0]]
        pos[0] += 1
        return x

    def take_set():
        k = _count(take())
        return [take() for _ in range(k)]
    c, ind, iset = take_set(), take_set(), take_set()
    cliques = [take_set() for _ in range(_count(take()))]
    mc, mis = take_set(), take_set()
    take()
    if pos[0] != len(vals):
        raise ObjectError(f"{len(vals) - pos[0]} values after the large clique size")
    adj = g.simple_adj()
    cs = [node_set(g, s) for s in cliques]
    cover = b(all(s is not None for s in cs) and _independent_cover(adj, g.n, set(), cs)[1] == 1.0)
    return [b(clique(adj, node_set(g, c))), b(independent(adj, node_set(g, ind))), cover,
            b(independent(adj, node_set(g, iset))), b(clique(adj, node_set(g, mc))),
            b(independent(adj, node_set(g, mis)))]


@check("label_prop_fixed_point")
def _fixed_point(g, params, lines):
    """[the share of nodes whose label is dominant among their neighbours] in the candidate's
    partition of the simple graph (loops dropped; with `weighted`, a neighbour's label scores the
    total weight of the parallel edges to it, summed exactly, else 1): a node with no neighbour,
    or whose own label scores the most (ties included), counts. The null graph's empty labelling is
    trivially a fixed point: 1. Object: one line per node, its label."""
    if g.n == 0:
        if lines:
            raise ObjectError("the null graph has no node to label")
        return [1.0]
    lab = labels(g, [x for ln in lines for x in group(ln)])
    if lab is None:
        raise ObjectError(f"a label per node is due ({g.n} finite numbers)")
    weighted = bool(params.get("weighted"))
    w = {}
    for a, b_, x in g.edges:
        if a == b_:
            continue
        key = (min(a, b_), max(a, b_))
        w[key] = w.get(key, Fraction(0)) + (Fraction(x) if weighted and g.weighted else Fraction(1))
    if not weighted:
        w = {k: Fraction(1) for k in w}
    score = [dict() for _ in range(g.n)]
    for (a, b_), x in w.items():
        score[a][lab[b_]] = score[a].get(lab[b_], Fraction(0)) + x
        score[b_][lab[a]] = score[b_].get(lab[a], Fraction(0)) + x
    ok = sum(1 for v in range(g.n) if not score[v] or score[v].get(lab[v], Fraction(0)) == max(score[v].values()))
    return [ok / g.n]


# The checks below judge a tool's own answer where it is not unique (`expect: [{property: CHECK}]`,
# harness/declared.md); no entry hands them a candidate's object yet.

def _dominant(near, lab):
    """Whether every node's label is one of the most frequent among its neighbours (near[v]: a
    collection, with a neighbour as often as it counts); a node without any keeps its label."""
    for v, others in near.items():
        n = {}
        for u in others:
            n[lab[u]] = n.get(lab[u], 0) + 1
        if n and n.get(lab[v], 0) < max(n.values()):
            return False
    return True


def reached(adj, s, blocked=frozenset()):
    """The nodes reached from s outside `blocked`."""
    seen, stack = {s}, [s]
    while stack:
        for w in adj[stack.pop()]:
            if w not in seen and w not in blocked:
                seen.add(w)
                stack.append(w)
    return seen


@check("seeded_labels_fixed")
def _seeded_labels(g, params, lines):
    """[asynchronous label propagation at a fixed point, fast label propagation at a fixed point,
    fluid communities stable] on the simple graph. The first two (Raghavan et al. 2007; Traag and
    Subelj 2023) stop when every node carries a label most frequent among its neighbours: on a
    digraph the nodes it points to for the first, and for the second, which ignores directions, both
    ends of every arc. Fluid communities (Pares et al. 2018), directions ignored, keep min(3, n) communities, each of density 1 / size, and stop
    when no node has another community of larger total density among itself and its neighbours; -1
    for every node when the graph is not connected. Object: a line of three labels per node."""
    adj = g.simple_adj()
    rows = [group(ln) for ln in lines]
    if len(rows) != g.n or any(len(r) != 3 or not all(math.isfinite(x) for x in r) for r in rows):
        raise ObjectError(f"a line of three labels per node is due ({g.n} nodes)")
    out, both = {v: set() for v in adj}, {v: [] for v in adj}
    for x, y in {(x, y) for x, y, _w in g.edges if x != y}:
        out[x].add(y)
        both[x].append(y)
        both[y].append(x)
    if not g.directed:
        out = both = adj
    a, f, c = ([r[i] for r in rows] for i in range(3))
    if g.n and len(reached(adj, 0)) < g.n:
        stable = all(x == -1 for x in c)
    else:
        size = {x: c.count(x) for x in set(c)}
        stable = len(size) == min(3, g.n)
        for v, near in adj.items():
            d = {}
            for u in near | {v}:
                d[c[u]] = d.get(c[u], Fraction(0)) + Fraction(1, size[c[u]])
            stable = stable and d[c[v]] == max(d.values())
    return [b(_dominant(out, a)), b(_dominant(both, f)), b(stable)]


def _greatest_bipartite_matching(adj):
    """The size of a maximum matching of a bipartite graph by augmenting paths (Berge 1957), or None
    when the graph has an odd cycle."""
    side = {}
    for s in adj:
        if s in side:
            continue
        side[s], stack = 0, [s]
        while stack:
            v = stack.pop()
            for w in adj[v]:
                if w not in side:
                    side[w] = 1 - side[v]
                    stack.append(w)
                elif side[w] == side[v]:
                    return None
    mate = {}
    size = 0
    for s in (v for v in adj if side[v] == 0):
        # breadth-first search of an alternating path from s to a free node of the other side
        back, queue, end = {}, [s], None
        for v in queue:
            for w in sorted(adj[v]):
                if w in back:
                    continue
                back[w] = v
                if w not in mate:
                    end = w
                    break
                queue.append(mate[w])
            if end is not None:
                break
        while end is not None:
            v = back[end]
            mate[end], mate[v], end = v, end, mate.get(v)
        size += s in mate
    return size


@check("bipartite_matching_maximum")
def _bipartite_matching(g, params, lines):
    """[every pair an edge and no node in two pairs, as many pairs as a maximum matching has] of a
    matching of the simple graph, which must be bipartite. Object: a line per node, its mate or -1;
    or a line `node mate` per matched node (both ends listed)."""
    adj = g.simple_adj()
    rows = [group(ln) for ln in lines]
    if all(len(r) == 1 for r in rows):
        if len(rows) != g.n:
            raise ObjectError(f"a mate per node is due ({g.n} lines)")
        pairs = [(float(v), r[0]) for v, r in enumerate(rows) if r[0] != -1]
    else:
        pairs = list(rows)
    mate = {}
    for r in pairs:
        if len(r) != 2 or node(g, r[0]) is None or node(g, r[1]) is None or r[0] in mate:
            return [0.0, 0.0]
        mate[int(r[0])] = int(r[1])
    ok = all(w in adj[v] and mate.get(w) == v for v, w in mate.items())
    return [b(ok), b(ok and len(mate) // 2 == _greatest_bipartite_matching(adj))]


@check("dag_lca_valid")
def _dag_lca(g, params, lines):
    """[1] when every answer is a lowest common ancestor in the digraph of the arcs that run
    from a smaller to a larger node (an undirected edge as it is written): a common ancestor of the pair, a node being its own,
    with no proper descendant that is one; -1 exactly where the pair has none. Object: one node
    per pair u <= v, u-major."""
    vals = [x for ln in lines for x in group(ln)]
    if len(vals) != g.n * (g.n + 1) // 2:
        raise ObjectError(f"an ancestor per pair of the {g.n} nodes is due, {len(vals)} values given")
    arcs = {(a, c) for a, c, _w in g.edges if a < c}
    anc = [{v} for v in range(g.n)]
    for a, c in sorted(arcs, key=lambda x: x[1]):      # every arc into a is applied before a's own
        anc[c] |= anc[a]
    k = 0
    for u in range(g.n):
        for v in range(u, g.n):
            both, x = anc[u] & anc[v], vals[k]
            k += 1
            if not both:
                if x != -1:
                    return [0.0]
            elif node(g, x) not in both or any(int(x) in anc[w] for w in both if w != int(x)):
                return [0.0]
    return [1.0]


def _maximal_cliques(adj):
    """Every maximal clique (Bron and Kerbosch 1973, with a pivot)."""
    stack = [(frozenset(), set(adj), set())] if adj else []
    while stack:
        r, p, x = stack.pop()
        if not p and not x:
            yield r
            continue
        pivot = max(p | x, key=lambda v: len(adj[v] & p))
        for v in list(p - adj[pivot]):
            stack.append((r | {v}, p & adj[v], x & adj[v]))
            p.remove(v)
            x.add(v)


@check("maximal_cliques_twice")
def _cliques_twice(g, params, lines):
    """[1] when the lines are every maximal clique of the simple graph twice: two listings one after
    the other, each complete and without a repeat, in any order. Object: one line per clique."""
    adj = g.simple_adj()
    sets = [node_set(g, group(ln)) for ln in lines]
    if any(s is None for s in sets) or len(sets) % 2:
        return [0.0]
    want, k = set(_maximal_cliques(adj)), len(sets) // 2
    halves = [[frozenset(s) for s in h] for h in (sets[:k], sets[k:])]
    return [b(all(len(h) == len(want) and set(h) == want for h in halves))]


@check("asteroidal_triple_valid")
def _asteroidal(g, params, lines):
    """[1] when the three nodes are an asteroidal triple of the simple graph (Lekkerkerker and
    Boland 1962): no two adjacent, and between any two a path that avoids the third and its
    neighbours; or the answer is -1 and the graph has no such triple. Object: three nodes, or -1."""
    adj = g.simple_adj()
    vals = [x for ln in lines for x in group(ln)]
    part = []                                  # part[c][v]: the component of v without c and its neighbours
    for c in range(g.n):
        blocked, at = adj[c] | {c}, {}
        for v in range(g.n):
            if v not in blocked and v not in at:
                at.update(dict.fromkeys(reached(adj, v, blocked), v))
        part.append(at)

    def triple(x, y, z):
        return all(p in part[c] and part[c][p] == part[c].get(q, -1) for p, q, c in ((x, y, z), (x, z, y), (y, z, x)))
    if vals == [-1]:
        return [b(not any(triple(x, y, z) for x in range(g.n) for y in range(x + 1, g.n) if y not in adj[x]
                          for z in range(y + 1, g.n)))]
    s = node_set(g, vals)
    return [b(s is not None and len(s) == 3 and triple(*s))]


@check("group_closeness_greedy")
def _group_closeness(g, params, lines):
    """[1] when each node, in the order given, is a least-sum choice of the greedy group closeness on
    the simple graph (Bergamini et al. 2018): of the nodes not yet in the group, none gives a
    smaller sum over all nodes of the distance to the group; min(3, n - 1) nodes. Object: one node
    per line."""
    adj = g.simple_adj()
    chosen = [node(g, x) for ln in lines for x in group(ln)]
    if len(chosen) != min(3, g.n - 1) or None in chosen or len(set(chosen)) != len(chosen):
        return [0.0]

    def distances(s):
        d, queue = {s: 0}, [s]
        for v in queue:
            for w in adj[v]:
                if w not in d:
                    d[w] = d[v] + 1
                    queue.append(w)
        return [d.get(v, math.inf) for v in range(g.n)]
    dist = [distances(s) for s in range(g.n)]
    best = [math.inf] * g.n
    for i, c in enumerate(chosen):
        sums = {v: sum(map(min, best, dist[v])) for v in range(g.n) if v not in chosen[:i]}
        if sums[c] != min(sums.values()):
            return [0.0]
        best = list(map(min, best, dist[c]))
    return [1.0]


@check("steiner_mehlhorn_valid")
def _steiner(g, params, lines):
    """[a tree that spans the terminals and ends only in terminals, no heavier than a minimum
    spanning tree of the terminals' shortest-path distances] of a Steiner tree: the bound that
    Mehlhorn's (1988) construction proves for every way of breaking its ties (within 2 (1 - 1/t) of
    the optimum). Terminals: every third node. Object: one input position per edge."""
    cut = _removed_arcs(g, lines)
    if cut is None:
        return [0.0, 0.0]
    weigh = Fraction if params.get("weighted") else (lambda _w: Fraction(1))
    terms = list(range(0, g.n, 3))
    tree = [g.edges[i] for i in sorted(cut)]
    nodes = {x for a, c, _w in tree for x in (a, c)}
    ends = [x for a, c, _w in tree for x in (a, c)]
    ok = (acyclic(g.n, [(a, c) for a, c, _w in tree], False) and set(terms) <= nodes | set(terms[:1] if len(terms) == 1 else [])
          and (len(nodes) == len(tree) + 1 or not tree) and all(v in terms for v in nodes if ends.count(v) == 1))
    near = {v: {} for v in range(g.n)}
    for a, c, w in g.edges:
        if a != c:
            near[a][c] = near[c][a] = min(weigh(w), near[a].get(c, math.inf))
    dist = {}
    for s in terms:
        d, heap = {}, [(Fraction(0), s)]
        while heap:
            x, v = heapq.heappop(heap)
            if v in d:
                continue
            d[v] = x
            for w, y in near[v].items():
                if w not in d:
                    heapq.heappush(heap, (x + y, w))
        dist[s] = d
    total, joined, rest = Fraction(0), set(terms[:1]), set(terms[1:])
    while rest:                                # Prim's algorithm on the terminals' distances
        x, t = min((dist[s].get(t, math.inf), t) for s in joined for t in rest)
        total += x
        joined.add(t)
        rest.remove(t)
    return [b(ok), b(sum((weigh(w) for _a, _c, w in tree), Fraction(0)) <= total)]


# ------------------------------------------------------------------ evaluation

def evaluate(spec, graph, params, flat):
    """The check lines of the candidate's object (`flat`, its answer as the judge receives it) for
    the entry's `object` declaration `spec`. Raises ObjectError when the object cannot be read."""
    fn = CHECKS.get((spec or {}).get("check"))
    if fn is None:
        raise ObjectError(f"no object check {spec!r}")
    return fn(graph, params or {}, lines_of(flat))
