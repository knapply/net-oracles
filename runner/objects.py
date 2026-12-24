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
import math
from fractions import Fraction

from runner import layers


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
