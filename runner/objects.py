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
from itertools import combinations

from runner import cells, layers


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


@check("spanning_forest")
def _forest(g, params, lines):
    """[1 when the candidate's edges are a spanning forest of the network, their total weight]: each
    line is an edge of the network with its weight, no edge is used more often than the network has
    it, no cycle, and one tree per component. [0, 0] otherwise. The weight is compared with the
    least one, so any minimum spanning forest passes, whatever its algorithm or tie rule. Object:
    one line `u v weight` per edge (every weight 1 where the entry or the network has none)."""
    weighted = bool(params.get("weighted")) and g.weighted
    have = {}
    for a, b_, w in g.edges:
        k = (min(a, b_), max(a, b_), w if weighted else 1.0)
        have[k] = have.get(k, 0) + 1
    arcs, weights = [], []
    for ln in lines:
        ln = group(ln)
        ends = [node(g, x) for x in ln[:2]]
        if len(ln) != 3 or None in ends:
            return [0.0, 0.0]
        k = (min(ends), max(ends), ln[2])
        if not have.get(k):
            return [0.0, 0.0]
        have[k] -= 1
        arcs.append((k[0], k[1]))
        weights.append(ln[2])
    adj, seen, trees = g.simple_adj(), set(), 0
    for v in range(g.n):
        if v not in seen:
            trees += 1
            stack = [v]
            seen.add(v)
            while stack:
                for w in adj[stack.pop()] - seen:
                    seen.add(w)
                    stack.append(w)
    if len(arcs) != g.n - trees or not acyclic(g.n, arcs, False):
        return [0.0, 0.0]
    return [1.0, math.fsum(weights)]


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
    m / 2 - n / 6 arcs (Eades, Lin and Smyth 1993), n the nodes with an arc: the bound is proved
    for connected digraphs with arcs and holds in each weak component (the manifest entry says
    why). Object: one line per removed arc, `source target`."""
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
    held = len({v for a in arcs for v in a})
    small = len(cut) <= len(arcs) / 2 - held / 6 + 1e-12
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


@check("groups_connected")
def _groups_connected(g, params, lines):
    """[the share of groups whose induced subgraph is connected] in the answered partition, on
    the simple graph (a loop or a parallel edge joins nothing new): a group of one node is
    connected. The null graph's empty labelling has no group to fail: 1. Object: one line per
    node, its group."""
    if g.n == 0:
        if lines:
            raise ObjectError("the null graph has no node to label")
        return [1.0]
    lab = labels(g, [x for ln in lines for x in group(ln)])
    if lab is None:
        raise ObjectError(f"a label per node is due ({g.n} finite numbers)")
    adj = g.simple_adj()
    members = {}
    for v, c in enumerate(lab):
        members.setdefault(c, []).append(v)
    ok = 0
    for nodes in members.values():
        inside, seen, stack = set(nodes), {nodes[0]}, [nodes[0]]
        while stack:
            for u in adj[stack.pop()]:
                if u in inside and u not in seen:
                    seen.add(u)
                    stack.append(u)
        ok += len(seen) == len(nodes)
    return [ok / len(members)]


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
    when no node has another community of larger total density among itself and its neighbours; NA
    for every node when the graph is not connected. Object: a line of three labels per node."""
    adj = g.simple_adj()
    rows = [group(ln) for ln in lines]
    if len(rows) != g.n or any(len(r) != 3 or not all(math.isfinite(x) or (i == 2 and cells.is_na(x)) for i, x in enumerate(r))
                              for r in rows):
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
        stable = all(cells.is_na(x) for x in c)
    elif any(cells.is_na(x) for x in c):
        stable = False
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


def _merge_optimum(g, params, lines, directed):
    rows = [group(ln) for ln in lines]
    if len(rows) != g.n or len({len(r) for r in rows}) > 1:
        raise ObjectError("not the same number of labels for every node")
    adj = g.simple_adj()
    arcs = ({(a, c) for a, c, _w in g.edges if a != c} if directed else {(a, c) for a in adj for c in adj[a]})
    out_deg, in_deg = [0] * g.n, [0] * g.n
    for a, c in arcs:
        out_deg[a] += 1
        in_deg[c] += 1
    res, good = Fraction(str(params.get("resolution", 1))), []
    for k in range(len(rows[0]) if rows else 1):
        lab = [r[k] for r in rows]
        potts = bool(rows) and len(rows[0]) == 2 and k == 0
        size = {x: [0, 0, 0] for x in lab}     # nodes, arcs out, arcs in
        for v, x in enumerate(lab):
            size[x] = [size[x][0] + 1, size[x][1] + out_deg[v], size[x][2] + in_deg[v]]
        between = {}
        for a, c in arcs:
            if lab[a] != lab[c]:
                p = (min(lab[a], lab[c]), max(lab[a], lab[c]))
                between[p] = between.get(p, 0) + 1
        # an undirected edge is two arcs here, so one rule serves both
        good.append(b(all((x <= res * 2 * size[p][0] * size[q][0]) if potts else
                          (len(arcs) * x <= res * (size[p][1] * size[q][2] + size[p][2] * size[q][1]))
                          for (p, q), x in between.items())))
    return good


@check("no_better_merge")
def _no_better_merge(g, params, lines):
    """[1] per column of labels when no two communities, joined, have a larger quality: where every
    procedure that merges communities while that gains stops (Clauset, Newman and Moore 2004; Blondel
    et al. 2008; Traag, Waltman and van Eck 2019, their gamma-separation). Quality: modularity of the
    simple undirected graph at the entry's resolution; with two columns the first is the constant Potts
    model's. It is a necessary condition: a partition can meet it and not be the best. Object: per node
    its label, or its two labels."""
    return _merge_optimum(g, params, lines, False)


@check("no_better_merge_arcs")
def _no_better_merge_arcs(g, params, lines):
    """no_better_merge with the modularity of a directed graph (Leicht and Newman 2008) and its Potts
    model where the graph is directed."""
    return _merge_optimum(g, params, lines, g.directed)


@check("bipartite_matching_maximum")
def _bipartite_matching(g, params, lines):
    """[every pair an edge and no node in two pairs, as many pairs as a maximum matching has] of a
    matching of the simple graph, which must be bipartite. Object: a line per node, its mate or NA;
    or a line `node mate` per matched node (both ends listed)."""
    adj = g.simple_adj()
    rows = [group(ln) for ln in lines]
    if all(len(r) == 1 for r in rows):
        if len(rows) != g.n:
            raise ObjectError(f"a mate per node is due ({g.n} lines)")
        pairs = [(float(v), r[0]) for v, r in enumerate(rows) if not cells.is_na(r[0])]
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
    with no proper descendant that is one; NA exactly where the pair has none. Object: one node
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
                if not cells.is_na(x):
                    return [0.0]
            elif cells.is_na(x) or node(g, x) not in both or any(int(x) in anc[w] for w in both if w != int(x)):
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
    neighbours; or the answer is NA and the graph has no such triple. Object: three nodes, or NA."""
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
    if len(vals) == 1 and cells.is_na(vals[0]):
        return [b(not any(triple(x, y, z) for x in range(g.n) for y in range(x + 1, g.n) if y not in adj[x]
                          for z in range(y + 1, g.n)))]
    s = node_set(g, vals)
    return [b(s is not None and len(s) == 3 and triple(*s))]


def _greedy_closeness(g, lines, first=lambda adj, dist, v, least: False):
    """Whether the nodes given are, in order, least-sum choices of the greedy group closeness;
    `first(adj, dist, v, least)` may admit another first node v beside the least-sum ones."""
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
        least = min(sums.values())
        if sums[c] != least and not (i == 0 and first(adj, dist[c], c, least)):
            return [0.0]
        best = list(map(min, best, dist[c]))
    return [1.0]


@check("group_closeness_greedy")
def _group_closeness(g, params, lines):
    """[1] when each node, in the order given, is a least-sum choice of the greedy group closeness on
    the simple graph (Bergamini et al. 2018): of the nodes not yet in the group, none gives a
    smaller sum over all nodes of the distance to the group; min(3, n - 1) nodes. Object: one node
    per line."""
    return _greedy_closeness(g, lines)


@check("group_closeness_cut")
def _group_closeness_cut(g, params, lines):
    """What NetworKit's GroupCloseness returns (findings.md, F170): the greedy of
    group_closeness_greedy, except that the first node may also be one whose distance sum is larger
    but whose lower bound at some level of its breadth-first search equals the least sum. The bound
    at level k of node v (TopCloseness::BFScut, MIT licence): the distances of the nodes within k,
    then at most c nodes at k + 1 and the rest at k + 2, c being the sum of degree - 1 over level k
    (at k = 1 with the degree of v added)."""
    def cut(adj, dist, v, least):
        if math.inf in dist:
            return False
        for k in range(1, max(dist) + 1):
            near = [d for d in dist if d <= k]
            c = sum(len(adj[u]) - 1 for u in range(g.n) if dist[u] == k) + (len(adj[v]) if k == 1 else 0)
            if sum(near) + (k + 2) * (g.n - len(near)) - c == least:
                return True
        return False
    return _greedy_closeness(g, lines, cut)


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
    dist = {s: _distances(near, s) for s in terms}
    total, joined, rest = Fraction(0), set(terms[:1]), set(terms[1:])
    while rest:                                # Prim's algorithm on the terminals' distances
        x, t = min((dist[s].get(t, math.inf), t) for s in joined for t in rest)
        total += x
        joined.add(t)
        rest.remove(t)
    return [b(ok), b(sum((weigh(w) for _a, _c, w in tree), Fraction(0)) <= total)]


def _tree_of_bags(g, bags, links):
    """Whether `bags` (node sets) joined by `links` (index pairs) are a tree decomposition of the
    simple graph, a forest where it is disconnected: every node in a bag, every edge inside one, no
    cycle of links, and the bags of each node connected."""
    k, adj = len(bags), g.simple_adj()
    if any(x is None for x in bags) or not acyclic(k, links, False) or (set().union(*bags) if bags else set()) != set(adj):
        return False
    if not all(any({a, c} <= x for x in bags) for a in adj for c in adj[a]):
        return False
    return all(sum(v in bags[i] and v in bags[j] for i, j in links) == sum(v in x for x in bags) - 1 for v in adj)


def _bags_and_links(lines, heads):
    """(rows, links) of lines that list bags, then (-1, i, j) per link of two of them; None when a
    link names no bag. `heads` leading numbers of a bag's line are not members."""
    rows = [group(ln) for ln in lines if group(ln)[0] != -1]
    links = [tuple(index(x, len(rows)) for x in group(ln)[1:]) for ln in lines if group(ln)[0] == -1]
    if any(len(x) != 2 or None in x for x in links) or any(len(r) < heads for r in rows):
        return None
    return rows, links


@check("tree_decomposition_valid")
def _tree_decomposition(g, params, lines):
    """[a tree decomposition, whose stated width is its largest bag less one] of a width followed by
    the bags and (-1, i, j) per tree edge. Any order of elimination gives one; how close its width is
    to the treewidth is not judged (the greedy procedure states no bound)."""
    if not lines or len(group(lines[0])) != 1:
        raise ObjectError("the first line is the width")
    got = _bags_and_links(lines[1:], 0)
    if got is None:
        return [0.0, 0.0]
    bags = [node_set(g, r) for r in got[0]]
    return [b(_tree_of_bags(g, bags, got[1])), b(group(lines[0])[0] == max((len(r) for r in got[0]), default=0) - 1)]


@check("junction_tree_valid")
def _junction_tree(g, params, lines):
    """[the cliques, linked through their separators, are a tree decomposition without a clique
    inside another; every separator is the intersection of any two of the cliques it joins] of a junction
    tree: per node (0 for a clique or 1 for a separator, then the members), then (-1, i, j) per edge."""
    got = _bags_and_links(lines, 1)
    if got is None:
        return [0.0, 0.0]
    rows, links = got
    kind, sets = [r[0] for r in rows], [node_set(g, r[1:]) for r in rows]
    ends = {i: [] for i, k in enumerate(kind) if k == 1}
    for i, j in links:
        sep, other = (i, j) if kind[i] == 1 else (j, i)
        if kind[sep] != 1 or kind[other] != 0:
            return [0.0, 0.0]
        ends[sep].append(other)
    if None in sets or any(len(x) < 2 for x in ends.values()) or not set(kind) <= {0.0, 1.0}:
        return [0.0, 0.0]
    cliques = [x for x, k in zip(sets, kind) if k == 0]
    nested = any(x <= y for i, x in enumerate(cliques) for j, y in enumerate(cliques) if i != j)
    return [b(not nested and _tree_of_bags(g, sets, links)),
            b(all(sets[i] == sets[x] & sets[y] for i, at in ends.items() for x, y in combinations(at, 2)))]


@check("chordal_cliques_valid")
def _chordal_cliques(g, params, lines):
    """[1] when the lines are the maximal cliques, each once, of a chordal graph that contains the
    simple graph: the graph H of all pairs inside a line covers every node and edge, loses all its
    nodes when nodes whose later neighbours form a clique are removed one by one, and has exactly
    these maximal cliques. Object: one line per clique."""
    sets = [node_set(g, group(ln)) for ln in lines]
    if None in sets or (set().union(*sets) if sets else set()) != set(range(g.n)):
        return [0.0]
    h = {v: set() for v in range(g.n)}
    for x in sets:
        for v in x:
            h[v] |= x - {v}
    if any(not near <= h[v] for v, near in g.simple_adj().items()):
        return [0.0]
    left = {v: set(x) for v, x in h.items()}
    while left:
        v = next((v for v, x in left.items() if all(x - {w} <= left[w] for w in x)), None)
        if v is None:
            return [0.0]
        for w in left.pop(v):
            left[w].discard(v)
    want = set(_maximal_cliques(h))
    return [b(len(sets) == len(want) and {frozenset(x) for x in sets} == want)]


@check("planar_embedding_valid")
def _planar_embedding(g, params, lines):
    """[every node lists its neighbours once, in the simple graph; the rotations are planar: n - m + f
    = 2 on every component with an edge, f the faces they trace] of a rotation system: per node its number
    of neighbours, then the neighbours in cyclic order. An answer that the graph is not planar (NA) is not one, and has no test here."""
    if len(lines) == 1 and cells.is_na(group(lines[0])[0]):
        raise ObjectError("no embedding is given")
    adj, turn, i = g.simple_adj(), {}, 0
    for v in range(g.n):
        k = _count(group(lines[i])[0]) if i < len(lines) else 0
        turn[v] = [node(g, group(x)[0]) for x in lines[i + 1:i + 1 + k]]
        i += 1 + k
    if i != len(lines) or any(len(turn[v]) != len(adj[v]) or set(turn[v]) != adj[v] for v in adj):
        return [0.0, 0.0]
    after = {(v, w): turn[v][(k + 1) % len(turn[v])] for v in adj for k, w in enumerate(turn[v])}
    todo, faces = set(after), 0
    while todo:
        v, w = todo.pop()
        first, faces = (v, w), faces + 1
        while True:                            # arrive at w from v, leave by the next in w's rotation
            v, w = w, after[(w, v)]
            if (v, w) == first:
                break
            todo.remove((v, w))
    seen, parts = set(), 0
    for v in adj:
        if v not in seen and adj[v]:
            part = reached(adj, v)
            seen |= part
            parts += 1
    return [1.0, b(len(seen) - len(after) // 2 + faces == 2 * parts)]


@check("max_weight_clique_valid")
def _max_weight_clique(g, params, lines):
    """[a clique; of the greatest weight there is] of a clique, node v weighing (7 v) mod 5 - 1: the
    greatest is the largest sum of the positive weights inside a maximal clique. Object: the members."""
    adj = g.simple_adj()
    s = node_set(g, [x for ln in lines for x in group(ln)])
    if s is None:
        return [0.0, 0.0]
    weigh = lambda v: (7 * v) % 5 - 1  # noqa: E731
    best = max((sum(max(weigh(v), 0) for v in c) for c in _maximal_cliques(adj)), default=0)
    return [b(clique(adj, s)), b(sum(map(weigh, s)) == best)]


def _first_weights(g):
    """{v: {w: weight}} of the simple undirected graph, a pair of parallel edges at the weight of its
    first, and twice the weight of a minimum spanning tree (Prim), None when it is not connected."""
    near = {v: {} for v in range(g.n)}
    for a, c, w in g.edges:
        if a != c and c not in near[a]:
            near[a][c] = near[c][a] = Fraction(w)
    total, seen, heap = Fraction(0), set(), [(Fraction(0), 0)] if g.n else []
    while heap:
        x, v = heapq.heappop(heap)
        if v not in seen:
            seen.add(v)
            total += x
            for w, y in near[v].items():
                heapq.heappush(heap, (y, w))
    return near, 2 * total if len(seen) == g.n else None


@check("tour_walks_valid")
def _tour_walks(g, params, lines):
    """[1, 1, 1, 1] of three walks, each its number of nodes and then the nodes: each follows edges and
    meets every node, the first two closed; and the first, by Christofides' (1976) procedure, is no
    longer than twice a minimum spanning tree (the tree and a matching, which is at most half a tour,
    and a tour is at most twice the tree). The greedy walk has no such bound."""
    near, twice = _first_weights(g)
    walks, i = [], 0
    for _ in range(3):
        k = _count(group(lines[i])[0]) if i < len(lines) else 0
        walks.append([node(g, group(x)[0]) for x in lines[i + 1:i + 1 + k]])
        i += 1 + k
    if i != len(lines):
        raise ObjectError("the lines are not three walks")
    good = [bool(w) and None not in w and set(w) == set(range(g.n)) and all(c in near[a] for a, c in zip(w, w[1:]))
            and (k == 2 or w[0] == w[-1]) for k, w in enumerate(walks)]
    short = good[0] and twice is not None and sum(near[a][c] for a, c in zip(walks[0], walks[0][1:])) <= twice
    return [b(x) for x in good + [short]]


@check("christofides_tour_valid")
def _christofides(g, params, lines):
    """[a tour of the complete graph of shortest-path distances, every node once and back to node 0;
    its stated length; no longer than twice a minimum spanning tree (as tour_walks_valid)] of a length
    followed by the tour."""
    near, twice = _first_weights(g)
    flat = [group(x)[0] for x in lines]
    tour = [node(g, x) for x in flat[1:]]
    if twice is None or len(tour) != g.n + 1 or tour[0] != 0 or tour[-1] != 0 or set(tour) != set(range(g.n)):
        return [0.0, 0.0, 0.0]
    total = Fraction(0)
    for a, c in zip(tour, tour[1:]):
        total += _distances(near, a)[c]
    stated = Fraction(flat[0]) if math.isfinite(flat[0]) else Fraction(-1)
    return [1.0, b(abs(stated - total) <= Fraction(1, 10**9) * max(1, abs(total))), b(total <= twice)]


def _distances(near, s):
    """Shortest-path lengths from s ({v: {w: weight}}, weights not negative): Dijkstra."""
    d, heap = {}, [(Fraction(0), s)]
    while heap:
        x, v = heapq.heappop(heap)
        if v not in d:
            d[v] = x
            for w, y in near[v].items():
                if w not in d:
                    heapq.heappush(heap, (x + y, w))
    return d


@check("degree_realization_valid")
def _degree_realization(g, params, lines):
    """A line [every node has the degree asked for, no loop and no edge twice] per case of
    params.cases, a degree sequence or a pair (in-degrees, out-degrees) of arcs (source, target): any
    realization passes, since equal degrees may be taken in any order. The fixture is not used.
    Object: for each case its line (number of nodes, number of edges), then a line per edge."""
    rows, i, out = [group(ln) for ln in lines], 0, []
    for case in params["cases"]:
        if i >= len(rows) or len(rows[i]) != 2:
            raise ObjectError(f"the line (nodes, edges) of case {len(out)} is missing")
        n, m = _count(rows[i][0]), _count(rows[i][1])
        edges = rows[i + 1:i + 1 + m]
        i += 1 + m
        if len(edges) != m or any(len(e) != 2 for e in edges):
            raise ObjectError(f"case {len(out)}: {m} lines of two nodes are due")
        arcs = [(index(a, n), index(c, n)) for a, c in edges]
        if any(None in e for e in arcs):
            out.append((0.0, 0.0))
            continue
        directed = bool(case) and isinstance(case[0], (list, tuple))
        into, outof = [0] * n, [0] * n
        for a, c in arcs:
            outof[a] += 1
            into[c] += 1
        met = (into, outof) == (list(case[0]), list(case[1])) if directed else [
            x + y for x, y in zip(into, outof)] == list(case)
        seen = {e if directed else frozenset(e) for e in arcs}
        out.append((b(met), b(len(seen) == m and all(a != c for a, c in arcs))))
    if i != len(rows):
        raise ObjectError(f"{len(rows) - i} lines after the last case")
    return out


TREES_DRAWN, TREES_AGAIN = 50, 5


@check("spanning_trees_valid")
def _spanning_trees(g, params, lines):
    """[every one of the 50 trees is a spanning tree: n - 1 distinct input positions of edges, no
    cycle, so every node is met; the five trees drawn again equal the first five] of 55 answered
    trees. Edges of weight 0 are in no tree of a weighted sample (probability 0). Object: a line per
    tree, the input positions of its edges: seeds 1 .. 50, then seeds 1 .. 5 drawn a second time."""
    if len(lines) != TREES_DRAWN + TREES_AGAIN:
        raise ObjectError(f"{TREES_DRAWN} trees and {TREES_AGAIN} of them drawn again are due, {len(lines)} lines given")
    weighted = bool((params or {}).get("weighted"))
    trees = []
    for ln in lines:
        idx = [index(x, len(g.edges)) for x in group(ln)]
        ok = None not in idx and len(set(idx)) == len(idx) == g.n - 1
        ok = ok and acyclic(g.n, [g.edges[i][:2] for i in idx], False)
        ok = ok and not (weighted and any(g.edges[i][2] == 0 for i in idx))
        trees.append((ok, sorted(i for i in idx if i is not None)))
    return [b(all(ok for ok, _ in trees[:TREES_DRAWN])),
            b(all(trees[i][1] == trees[TREES_DRAWN + i][1] for i in range(TREES_AGAIN)))]


@check("anneal_tours_valid")
def _anneal_tours(g, params, lines):
    """1 for each of four tours that starts and ends at one node and meets every node once. Object:
    ap_nx_anneal's answer: each tour as its number of nodes (n + 1), then the nodes in order."""
    flat = [x for ln in lines for x in group(ln)]
    tours, i = [], 0
    while i < len(flat):
        k = _count(flat[i])
        tours.append([node(g, x) for x in flat[i + 1:i + 1 + k]])
        i += 1 + k
    if i != len(flat) or len(tours) != 4:
        raise ObjectError("the answer is not four tours, each its number of nodes and then the nodes")
    return [b(len(t) == g.n + 1 and None not in t and t[0] == t[-1] and set(t) == set(range(g.n))) for t in tours]


# ------------------------------------------------- answers a definition used to write as ones

@check("threshold_order")
def _threshold_order(g, params, lines):
    """[1] when the creation order builds the graph: the nodes joined one at a time, each to none of
    those before it (type 0) or to all of them (type 1), give exactly the edges of the simple graph
    (Chvatal and Hammer 1977). Object: a line per position, the node and its type; the first node
    joins nothing, so its type is free. A graph with no such order has none to answer (NA)."""
    rows = [group(ln) for ln in lines]
    if any(len(r) != 2 for r in rows):
        raise ObjectError("a line of two numbers per position is due, a node and its type")
    order = [node(g, r[0]) for r in rows]
    if None in order or sorted(order) != list(range(g.n)) or any(r[1] not in (0.0, 1.0) for r in rows):
        return [0.0]
    built = {frozenset((order[i], order[k])) for k in range(1, g.n) if rows[k][1] == 1.0 for i in range(k)}
    return [b(built == {frozenset((v, w)) for v, near in g.simple_adj().items() for w in near})]


def _counted(lines, k):
    """k lists, each written as its length and then its values, one number per line."""
    flat, out, i = [group(x)[0] for x in lines], [], 0
    for _ in range(k):
        if i >= len(flat):
            raise ObjectError(f"the lines are not {k} lists, each its length and its values")
        m = _count(flat[i])
        out.append(flat[i + 1:i + 1 + m])
        i += 1 + m
    if i != len(flat):
        raise ObjectError(f"the lines are not {k} lists, each its length and its values")
    return out


@check("two_matchings_valid")
def _two_matchings(g, params, lines):
    """[the greedy matching is one, no edge of positive weight can be added to it, the path-growing
    matching is one]. A matching is a set of edges of the graph, loops left out, no two of which share
    a node (Preis 1999; Drake and Hougardy 2003 take edges of positive weight). Object: the number of
    edges of the greedy matching and their positions in the input, then the same for the path-growing
    matching."""
    def ends(values):
        at = [index(x, len(g.edges)) for x in values]
        if None in at:
            return None
        pairs = [g.edges[i][:2] for i in at]
        used = [v for p in pairs for v in p]
        return set(used) if len(set(used)) == len(used) and all(a != c for a, c in pairs) else None
    greedy, growing = (ends(x) for x in _counted(lines, 2))
    free = greedy is None or any(a != c and w > 0 and a not in greedy and c not in greedy for a, c, w in g.edges)
    return [b(greedy is not None), b(not free), b(growing is not None)]


def _closed_tours(g, params, lines, k):
    """[1 or 0] for each of k tours, each its length and then its nodes: node 0, every other node once,
    node 0 again, and the length the sum of the shortest-path distances between consecutive nodes (the
    lightest of parallel edges, loops dropped)."""
    flat = [group(x)[0] for x in lines]
    if len(flat) != k * (g.n + 2):
        raise ObjectError(f"{k} tours are due, each its length and {g.n + 1} nodes")
    near = {v: {} for v in range(g.n)}
    for a, c, w in g.edges:
        if a != c:
            near[a][c] = near[c][a] = min(Fraction(w), near[a].get(c, Fraction(w)))
    away, out = {}, []
    for i in range(k):
        stated, *tour = flat[i * (g.n + 2):(i + 1) * (g.n + 2)]
        tour = [node(g, x) for x in tour]
        good = (math.isfinite(stated) and None not in tour and tour[0] == tour[-1] == 0
                and sorted(tour[:-1]) == list(range(g.n)))
        if good:
            total = Fraction(0)
            for a, c in zip(tour, tour[1:]):
                if a not in away:
                    away[a] = _distances(near, a)
                total = None if total is None or c not in away[a] else total + away[a][c]
            good = total is not None and abs(Fraction(stated) - total) <= Fraction(1, 10**9) * max(1, abs(total))
        out.append(b(good))
    return out


@check("closed_tour")
def _closed_tour(g, params, lines):
    """[1] when the answer is a closed tour with its true length (_closed_tours). Object: the length,
    then the n + 1 nodes."""
    return _closed_tours(g, params, lines, 1)


@check("five_closed_tours")
def _five_closed_tours(g, params, lines):
    """closed_tour for the five heuristics in the entry's order. Object: five tours one after the
    other, each its length and its n + 1 nodes."""
    return _closed_tours(g, params, lines, 5)


def _parts(g, rows):
    """The groups of nodes, or None when they are not a partition: a member that is no node, a node in
    two groups or twice in one, a node in none, an empty group."""
    parts = [[node(g, x) for x in r] for r in rows]
    flat = [v for p in parts for v in p]
    return parts if all(parts) and None not in flat and sorted(flat) == list(range(g.n)) else None


@check("maximum_flow")
def _maximum_flow(g, params, lines):
    """The value of the answered flow, then its flow on each input edge in input order (along the
    edge as given; against it, on an undirected edge, is negative). Terminals: node 0 and node n - 1,
    or nodes 0, 1 and n - 2, n - 1 (`multi`); capacities the weights, 1 without. [the flow that leaves
    the sources, 1 when no flow is outside its capacity, every other node passes on what it receives,
    the sinks receive what the sources send and the stated value is that amount]. That the amount is
    the largest is the comparison with the tools' maximum. The slack is rounding, 16 units in the
    last place of the largest capacity per edge. A loop carries nothing from node to node."""
    if len(lines) != 1 + len(g.edges):
        raise ObjectError(f"expected the value and one flow per edge, {1 + len(g.edges)} lines, not {len(lines)}")
    value, *flow = [group(x)[0] for x in lines]
    k = 2 if params.get("multi") else 1
    sources, sinks = list(range(k)), list(range(g.n - k, g.n))
    slack = 16 * len(flow) * 2.0 ** -53 * max((c for _a, _b, c in g.edges), default=0.0)
    net, within = [0.0] * g.n, True
    for (a, c, cap), f in zip(g.edges, flow):
        within &= (-slack if g.directed else -cap - slack) <= f <= cap + slack
        net[a] += f
        net[c] -= f
    sent = sum(net[v] for v in sources)
    kept = all(abs(x) <= slack for x in net[k:g.n - k])
    return [sent, b(within and kept and abs(sent + sum(net[v] for v in sinks)) <= slack
                    and abs(sent - value) <= slack)]


@check("louvain_partition")
def _louvain_partition(g, params, lines):
    """[the groups are a partition of the nodes; its modularity is at least that of the singletons].
    The Louvain method starts from the singletons and moves a node only for a gain (Blondel et al.
    2008). Modularity of the simple graph at resolution 1, of a digraph Leicht and Newman's (2008).
    Without edges modularity is 0 / 0 (NA) and no node ever moves: the groups are the singletons.
    Object: a line per group, its nodes."""
    parts = _parts(g, [group(ln) for ln in lines])
    arcs = {(a, c) for a, c, _w in g.edges if a != c}
    if not g.directed:
        arcs |= {(c, a) for a, c in arcs}
    if not arcs:
        return [b(parts is not None and all(len(p) == 1 for p in parts)), cells.NA]
    if parts is None:
        return [0.0, 0.0]
    out_deg, in_deg = [0] * g.n, [0] * g.n
    for a, c in arcs:
        out_deg[a] += 1
        in_deg[c] += 1

    def quality(groups):                     # times the number of arcs squared: whole numbers
        lab = {v: i for i, p in enumerate(groups) for v in p}
        return (len(arcs) * sum(lab[a] == lab[c] for a, c in arcs)
                - sum(sum(out_deg[v] for v in p) * sum(in_deg[v] for v in p) for p in groups))
    return [1.0, b(quality(parts) >= quality([[v] for v in range(g.n)]))]


@check("two_connected_partitions")
def _two_connected_partitions(g, params, lines):
    """Per quality function (0 the constant Potts model, 1 modularity): [the groups are a partition of
    the nodes; each group's induced subgraph is connected, directions ignored]: Leiden's refinement
    merges a node only into a group it is joined to (Traag, Waltman and van Eck 2019). Object: a line
    per group, 0 or 1 for the quality function and then its nodes."""
    rows = [group(ln) for ln in lines]
    if any(not r or r[0] not in (0.0, 1.0) for r in rows):
        raise ObjectError("a line per group is due, 0 or 1 and then its nodes")
    adj, out = g.simple_adj(), []
    for which in (0.0, 1.0):
        parts = _parts(g, [r[1:] for r in rows if r[0] == which])
        whole = parts is not None and all(
            len(reached({v: adj[v] & set(p) for v in p}, p[0])) == len(p) for p in parts)
        out += [b(parts is not None), b(whole)]
    return out


@check("seeded_labels_valid")
def _seeded_labels_valid(g, params, lines):
    """seeded_labels_fixed, the third NA where the network is not connected: fluid communities do not
    apply there, and every node's third label must be NA."""
    a, f, c = _seeded_labels(g, params, lines)
    apart = not g.n or len(reached(g.simple_adj(), 0)) < g.n
    return [a, f, cells.NA if apart and c == 1.0 else c]


@check("fluid_group_count")
def _fluid_group_count(g, params, lines):
    """[the number of groups] of an answer of fluid communities: every node's label carries the largest
    total density (1 / size of the group) among the node and its neighbours, the state in which the
    method stops (Pares et al. 2018), 0 when one does not. No group can vanish on a connected network,
    so the number is the k asked for. Object: a line per node, its group."""
    lab = labels(g, [group(ln)[0] for ln in lines])
    if lab is None:
        raise ObjectError(f"a label per node is due ({g.n} nodes)")
    size = {x: lab.count(x) for x in set(lab)}
    for v, near in g.simple_adj().items():
        d = {}
        for u in near | {v}:
            d[lab[u]] = d.get(lab[u], Fraction(0)) + Fraction(1, size[lab[u]])
        if d[lab[v]] != max(d.values()):
            return [0.0]
    return [float(len(size))]


# ------------------------------------------------------------------ objects that are not unique

@check("maximal_matching")
def _maximal_matching(g, params, lines):
    """[a matching, maximal] of the candidate's matching of the simple graph (loops dropped): every
    line is an edge, no two share a node; no edge has both ends free.
    Object: one line (u, v) per matched edge."""
    adj, used, ok = g.simple_adj(), set(), True
    for ln in lines:
        ends = [node(g, x) for x in group(ln)]
        if len(ends) != 2:
            raise ObjectError("an edge is two node numbers")
        u, v = ends
        if u is None or v is None or v not in adj[u] or u in used or v in used:
            ok = False
        used |= {u, v}
    free = [v for v in adj if v not in used]
    return [b(ok), b(ok and not any(u not in used for v in free for u in adj[v]))]


@check("two_colouring")
def _two_colouring(g, params, lines):
    """[proper, at most two colours] of the candidate's colouring of the nodes; a loop joins a node to
    itself, so no colouring of a graph with one is proper. Object: one line per node, its colour."""
    col = labels(g, [x for ln in lines for x in group(ln)])
    if col is None:
        raise ObjectError(f"a colour per node is due ({g.n} finite numbers)")
    return [b(all(col[a] != col[c] for a, c, _w in g.edges)), b(len(set(col)) <= 2)]


@check("cycle_basis")
def _cycle_basis(g, params, lines):
    """[number of cycles, every line a cycle, rank] of the candidate's cycle basis of the simple graph,
    with the loops where params order is `input` (cyc_basis) and without them otherwise: a cycle
    repeats no node and its consecutive nodes, the last and the first too, are joined; the rank is that
    of the edge sets modulo 2. A basis has m - n + c cycles and that rank.
    Object: one line per cycle, its nodes in turn (one node for a loop)."""
    loops = params.get("order") == "input"
    edges = {frozenset((a, c)) for a, c, _w in g.edges if a != c or loops}
    place = {e: i for i, e in enumerate(sorted(edges, key=sorted))}
    good, rows = True, []
    for ln in lines:
        c = [node(g, x) for x in group(ln)]
        steps = [frozenset((c[i], c[(i + 1) % len(c)])) for i in range(len(c))]
        if (None in c or not c or len(set(c)) != len(c) or len(set(steps)) != len(c)
                or any(e not in place for e in steps)):
            good = False                    # two nodes there and back walk one edge twice: no cycle
            continue
        rows.append(sum(1 << place[e] for e in steps))
    top = {}
    for r in rows:
        while r and r.bit_length() in top:
            r ^= top[r.bit_length()]
        if r:
            top[r.bit_length()] = r
    return [float(len(lines)), b(good), float(len(top))]


@check("euler_circuit")
def _euler_circuit(g, params, lines):
    """[every edge once, connected walk, closed at node 0] of the candidate's Euler circuit of the
    network in which every edge is there twice (undirected) or with its reverse (directed), which
    is Eulerian where it is connected. Parallel copies are told apart by the third number, any numbers
    that differ between the copies, or not at all.
    Object: one line per step, (from, to) or (from, to, copy)."""
    left = {}
    for a, c, _w in g.edges:
        for e in ((a, c), (c, a)) if g.directed else (tuple(sorted((a, c))),) * 2:
            left[e] = left.get(e, 0) + 1
    steps, copies, once = [], set(), True
    for ln in lines:
        ln = group(ln)
        if len(ln) not in (2, 3):
            raise ObjectError("a step is two node numbers and, if given, the copy of the edge")
        u, v = node(g, ln[0]), node(g, ln[1])
        if u is None or v is None:
            return [0.0, 0.0, 0.0]
        e = (u, v) if g.directed else tuple(sorted((u, v)))
        left[e] = left.get(e, 0) - 1
        if len(ln) == 3:
            once = once and (e, ln[2]) not in copies
            copies.add((e, ln[2]))
        steps.append((u, v))
    once = once and not any(left.values())
    chain = all(x[1] == y[0] for x, y in zip(steps, steps[1:]))
    return [b(once), b(chain), b(not steps or steps[0][0] == 0 == steps[-1][1])]


# Work after which the search over tied removals stops undecided: nodes times edges, summed over the
# edge sets it looks at (about ten seconds).
GN_WORK = 6_000_000


class Undecided(Exception):
    """The search over the orders of removal was cut short."""


def edge_betweenness(adj):
    """{(u, v), u < v: shortest-path betweenness} of the simple graph, exact (Brandes 2001; both
    directions of a pair counted, which scales every edge alike)."""
    out = {(u, v): Fraction(0) for u in adj for v in adj[u] if u < v}
    for s in adj:
        dist, paths, order = {s: 0}, {s: 1}, [s]
        for u in order:
            for v in adj[u]:
                if v not in dist:
                    dist[v], paths[v] = dist[u] + 1, 0
                    order.append(v)
                if dist[v] == dist[u] + 1:
                    paths[v] += paths[u]
        carried = dict.fromkeys(order, Fraction(0))
        for v in reversed(order):
            for u in adj[v]:
                if dist[u] == dist[v] - 1:
                    x = Fraction(paths[u], paths[v]) * (1 + carried[v])
                    carried[u] += x
                    out[min(u, v), max(u, v)] += x
    return out


def pieces(adj):
    """The connected components, as a frozenset of frozensets."""
    seen, out = set(), []
    for s in adj:
        if s not in seen:
            stack, comp = [s], {s}
            while stack:
                for v in adj[stack.pop()]:
                    if v not in comp:
                        comp.add(v)
                        stack.append(v)
            seen |= comp
            out.append(frozenset(comp))
    return frozenset(out)


def divisions(adj, levels=None, count=None, want=None):
    """Every outcome of Girvan and Newman's method (2002: remove an edge of largest betweenness,
    compute it again), each once; where several edges tie the authors remove one of them at
    random, so every one of them is tried. With `levels` an outcome is the first so many partitions,
    each with more components than the one before (fewer where the edges run out); with `count`
    it is the first partition with at least so many components. `want`: only this outcome is looked
    for. Raises Undecided after GN_WORK."""
    first = pieces(adj)
    if count is None:
        due = min(levels, len(adj) - len(first))
    stack = [(frozenset((u, v) for u in adj for v in adj[u] if u < v), first, ())]
    seen, given, work = set(), set(), 0
    while stack:
        edges, now, path = stack.pop()
        if (len(path) == due) if count is None else (len(now) >= count):
            out = path if count is None else (now,)
            if out not in given:
                given.add(out)
                yield out
            continue
        if (edges, path) in seen:
            continue
        seen.add((edges, path))
        work += len(adj) * len(edges)
        if work > GN_WORK:
            raise Undecided(f"{len(seen)} edge sets")
        rows = {v: set() for v in adj}
        for u, v in edges:
            rows[u].add(v)
            rows[v].add(u)
        eb = edge_betweenness(rows)
        most = max(eb.values())
        for (u, v), x in eb.items():
            if x != most:
                continue
            rows[u].discard(v)
            rows[v].discard(u)
            after = pieces(rows)
            rows[u].add(v)
            rows[v].add(u)
            longer = path if after == now or count is not None else path + (after,)
            if want is not None and (longer != want[:len(longer)] if count is None else
                                     not all(any(c <= a for a in after) for c in want[0])):
                continue
            stack.append((edges - {(u, v)}, after, longer))


def only_division(adj, levels=None, count=None):
    """The outcome of the method where every choice among tied edges gives the same one, else None
    (also where the search is cut short)."""
    found = None
    try:
        for out in divisions(adj, levels, count):
            if found is not None:
                return None
            found = out
    except Undecided:
        return None
    return found


@check("girvan_newman")
def _girvan_newman(g, params, lines):
    """[a lawful division] of the candidate's partitions of the simple undirected graph: the first
    `level` partitions, or the first with at least `k` components. Every partition that some choice
    among tied edges reaches is right.
    Object: one line per node, its group (at each level: as many levels as removals make)."""
    adj = g.simple_adj()
    rows = [group(ln) for ln in lines]
    if len(rows) != g.n or len({len(r) for r in rows}) > 1:
        raise ObjectError(f"a line per node is due ({g.n}), each with as many levels")
    want = []
    for i in range(len(rows[0]) if rows else 0):
        members = {}
        for v, r in enumerate(rows):
            members.setdefault(r[i], set()).add(v)
        want.append(frozenset(map(frozenset, members.values())))
    try:
        return [b(any(out == tuple(want) for out in
                      divisions(adj, params.get("level"), params.get("k"), tuple(want) or None)))]
    except Undecided as exc:
        raise ObjectError(f"not decided: {exc} of tied removals tried") from None


@check("biconnected_components")
def _biconnected(g, params, lines):
    """Per edge (u, v), u < v, of the simple graph in increasing order, the number of the group of edges
    it is in, the groups numbered as they are met: the candidate's biconnected components as sets, its
    order of the groups and of the ends of an edge left out. An edge in no group or in two, or a code
    that is no edge, is -1.
    Object: one line per component, its edges as codes u n + v."""
    adj, where = g.simple_adj(), {}
    bad = False
    for i, ln in enumerate(lines):
        for x in group(ln):
            code = index(x, g.n * g.n)
            u, v = divmod(code, g.n) if code is not None else (0, 0)
            if v not in adj.get(u, ()):
                bad = True
                continue
            e = (min(u, v), max(u, v))
            where[e] = -1 if e in where else i
    number, out = {}, []
    for e in sorted((u, v) for u in adj for v in adj[u] if u < v):
        i = where.get(e, -1)
        out.append(-1.0 if i < 0 or bad else float(number.setdefault(i, len(number))))
    return out


def scaling_distances(adj):
    """Hop distances of the simple graph; pairs with no path get the largest finite distance and 1 more."""
    rows = []
    for s in adj:
        dist, order = {s: 0}, [s]
        for u in order:
            for v in adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    order.append(v)
        rows.append(dist)
    fill = max((max(r.values()) for r in rows), default=0) + 1
    return [[r.get(v, fill) for v in adj] for r in rows]


@check("classical_scaling")
def _classical_scaling(g, params, lines):
    """[(largest eigenvalue, second), (the points span eigenvectors, 0)] of the candidate's
    k = 2 classical scaling Y (Torgerson 1952, Gower 1966) of the hop distances D, B = -1/2 J D^2 J:
    Y is right where B Y = Y (Y'Y) and Y'Y has the two largest eigenvalues of B (0 for one that is
    not positive). Both hold for Y Q, Q any rotation or reflection, and for any basis of the space of
    an eigenvalue that repeats, and for nothing else; the first line is Y'Y's eigenvalues, held
    against the reference. No coordinate is compared.
    Object: one line per node, its one or two coordinates."""
    n = g.n
    if n <= params["k"]:
        return []
    pts = [group(ln) for ln in lines]
    if len(pts) != n or len({len(p) for p in pts}) != 1 or len(pts[0]) > 2:
        raise ObjectError(f"a point per node is due ({n}), of one or two coordinates each")
    y = [tuple(p) + (0.0,) * (2 - len(p)) for p in pts]
    if not all(math.isfinite(x) for p in y for x in p):
        return [(math.nan, math.nan), (0.0, 0.0)]
    sq = [[x * x for x in row] for row in scaling_distances(g.simple_adj())]
    mean = [Fraction(sum(row), n) for row in sq]
    grand = sum(mean) / n
    bb = [[float(-(sq[i][j] - mean[i] - mean[j] + grand) / 2) for j in range(n)] for i in range(n)]
    m = [[math.fsum(p[i] * p[j] for p in y) for j in (0, 1)] for i in (0, 1)]
    half, gap = (m[0][0] + m[1][1]) / 2, math.hypot((m[0][0] - m[1][1]) / 2, m[0][1])
    top, second = half + gap, half - gap
    size = max(abs(x) for p in y for x in p)
    worst = max(abs(math.fsum(bb[i][j] * y[j][c] for j in range(n)) - y[i][0] * m[0][c] - y[i][1] * m[1][c])
                for i in range(n) for c in (0, 1))
    return [(top, second), (b(worst <= 1e-9 * max(top, 1e-300) * size or worst == 0), 0.0)]


def stated(value, due):
    """1 where the value a tool states is the one its own answer has, to 1e-9."""
    return b(math.isfinite(value) and abs(value - due) <= 1e-9 * max(1.0, abs(due)))


def value_and_labels(g, lines):
    if len(lines) != g.n + 1 or any(isinstance(x, tuple) for x in lines):
        raise ObjectError(f"the value and then a label per node are due ({g.n + 1} lines), {len(lines)} given")
    return float(lines[0]), list(lines[1:])


@check("codelength_of_partition")
def _codelength_of_partition(g, params, lines):
    """[the stated codelength is that of the stated partition]: the two-level map equation of Rosvall
    and Bergstrom (2008), computed from the paper's formula (runner/layers.py). Undirected: visit rates
    in proportion to the degree, no teleportation, self-links left out. Directed: teleportation 0.15 to
    nodes, recorded, self-links kept. Weights are not read; parallel edges add up.
    Object: the codelength in bits, then one label per node."""
    value, lab = value_and_labels(g, lines)
    if g.directed:
        arcs = [(u, v, 1) for u, v, _ in g.edges]
        flow = layers.teleport_flow(g.n, arcs) if arcs else layers.Flow(g.n, [1 / g.n] * g.n, [1.0] * g.n, [])
    else:
        links = [(u, v) for u, v, _ in g.edges if u != v]
        if not links:
            raise ObjectError("without an edge the walk of the map equation does not exist")
        two_m = 2 * len(links)
        degree = [0] * g.n
        for x in links:
            for u in x:
                degree[u] += 1
        arcs = [(s, t, Fraction(1, two_m)) for u, v in links for s, t in ((u, v), (v, u))]
        flow = layers.Flow(g.n, [Fraction(k, two_m) for k in degree], [Fraction(0)] * g.n, arcs)
    return [stated(value, layers.map_equation_of(flow, lab))]


@check("energy_of_partition")
def _energy_of_partition(g, params, lines):
    """[the stated energy is that of the stated partition]: the Hamiltonian of Reichardt and Bornholdt
    (2006), H = -sum over pairs i < j of one group of (A_ij - gamma k_i k_j / 2m), on the simple
    undirected graph, in exact fractions. Object: the energy, then one label per node."""
    value, lab = value_and_labels(g, lines)
    adj = g.simple_adj()
    two_m = sum(len(x) for x in adj.values())
    if not two_m:
        raise ObjectError("without an edge the null model of the Hamiltonian does not exist")
    gamma = Fraction(params.get("gamma", 1))
    h = Fraction(0)
    for i in range(g.n):
        for j in range(i):
            if lab[i] == lab[j]:
                h -= (j in adj[i]) - gamma * len(adj[i]) * len(adj[j]) / two_m
    return [stated(value, float(h))]


# ------------------------------------------------------------------ evaluation

def evaluate(spec, graph, params, flat):
    """The check lines of the candidate's object (`flat`, its answer as the judge receives it) for
    the entry's `object` declaration `spec`. Raises ObjectError when the object cannot be read."""
    fn = CHECKS.get((spec or {}).get("check"))
    if fn is None:
        raise ObjectError(f"no object check {spec!r}")
    return fn(graph, params or {}, lines_of(flat))


def of_fixture(spec, fx, lines):
    """The checks of an object an oracle script holds (`lines`, one number or a tuple each) for the
    entry `spec`: what a tool's side of an object entry writes."""
    w = fx.weights if fx.weighted else [1.0] * len(fx.src)
    g = Graph(fx.n, fx.directed, list(zip(fx.src, fx.tgt, w)), fx.weighted)
    fn = CHECKS[spec["object"]["check"]]
    plain = [tuple(float(x) for x in ln) if isinstance(ln, (tuple, list)) else float(ln) for ln in lines]
    return fn(g, spec.get("params") or {}, plain)
