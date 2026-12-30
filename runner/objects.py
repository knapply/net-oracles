"""Object checks: the runner evaluates a candidate's returned object against the entry's property.

A property entry (a colouring is proper, a set is independent and maximal, removing a set of arcs
leaves no cycle) has the same reference on every fixture: each oracle checks its own object and
writes ones. A candidate that answers those ones without computing anything would match every row
(harness/constant_references.tsv), so such an entry names an object check in the manifest and the
candidate answers with the object. That alone does not tell work from no work: every arc removed
leaves no cycle, and one label for all nodes is a fixed point. A check therefore asks for the strongest
property that every right answer has (a feedback set that is the smallest, or minimal where the entry is a
heuristic's; colours within the bound proven for the order; a partition that no merge improves), and
where an idle object can still meet it, runner/standing.py says when a passed answer is shown to be
right and when it is valid and no more. The entry in the manifest:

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
import random
from fractions import Fraction
from itertools import combinations, permutations, product

from runner import cells, layers, optima, planarity, program, tool_rules, tree_law


class ObjectError(ValueError):
    """The candidate's vector is not an object of the shape the entry describes."""


class TooLarge(ObjectError):
    """The candidate's vector is longer than any object the entry describes can be."""


class NotDecided(Exception):
    """The runner cannot tell whether the object has the property: its own limit, no fault of the answer."""


# Steps of a search for an optimum (runner/optima.py): a few seconds.
SEARCH_STEPS = 4_000_000


class Graph:
    """A fixture's edge list as the checks read it: n, directed, and (source, target, weight) per
    input line in input order (weight 1.0 when the fixture has none)."""

    def __init__(self, n, directed, edges, weighted=False):
        self.n, self.directed, self.weighted = int(n), bool(directed), bool(weighted)
        self.edges = [(int(a), int(b), float(w)) for a, b, w in edges]
        self.found = {}                      # optima already searched for on this graph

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


def written(w):
    """A weight as the decimal it is written as in the network's file: 0.1 is one tenth, and 0.1 + 0.4 is 0.5, where
    the sums of the binary fractions nearest to them differ in the last digit."""
    return Fraction(repr(float(w)))


def no_more(x, y):
    """Whether x is at most y, to a relative 1e-9: what a tool adds up in floating point is right to its rounding, and
    of two sums of one length it may answer either."""
    return x <= y or (x - y) * 10**9 <= max(abs(x), abs(y))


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


def one(line):
    """The number of a line that holds one, and nothing beside it."""
    if isinstance(line, tuple):
        if len(line) != 1:
            raise ObjectError(f"one number per line is due, a line of {len(line)} is given")
        return line[0]
    return line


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


def degree_readings(g):
    """What the degree of a node may be, one list per reading: its neighbours in the simple graph; the ends of
    edges at it, as written, without loops, with parallel edges as one, and with both (an arc and its reverse
    are two edges)."""
    adj, out = g.simple_adj(), []
    pairs = [(a, c) for a, c, _w in g.edges]
    once = list(dict.fromkeys(pairs if g.directed else [(min(e), max(e)) for e in pairs]))
    for edges in (pairs, [e for e in pairs if e[0] != e[1]], once, [e for e in once if e[0] != e[1]]):
        d = [0] * g.n
        for a, c in edges:
            d[a] += 1
            d[c] += 1
        out.append(d)
    first = [len(adj[v]) for v in range(g.n)]
    return [first] + [d for i, d in enumerate(out) if d != first and d not in out[:i]]


def _first_fit(adj, col, degree=None):
    """Whether some order of the nodes gives this colouring when each takes the first colour that no
    earlier neighbour has: the colours can be put in a row so that every node has a neighbour in each
    colour before its own. With `degree`, some order of falling degree (ties in any order): the neighbour in
    each colour before has at least the node's own degree. That is exact: it must hold, since only nodes of no
    smaller degree come before one, and where it holds the order by degree, and by colour among equals, gives
    the colouring. Colours are names: their numbers are not read."""
    near = [{col[w] for w in adj[v] if degree is None or degree[w] >= degree[v]} for v in range(len(adj))]
    classes = {}
    for v, c in enumerate(col):
        classes.setdefault(c, []).append(v)
    before = {c: set() for c in classes}
    for x, y in combinations(classes, 2):
        xy, yx = all(x in near[v] for v in classes[y]), all(y in near[v] for v in classes[x])
        if not xy and not yx:
            return False
        if xy != yx:
            before[y if xy else x].add(x if xy else y)
    while before:
        free = [c for c, s in before.items() if not s]
        if not free:
            return False
        for c in free:
            del before[c]
        for s in before.values():
            s.difference_update(free)
    return True


ORDER_WORK = 15_000_000          # of the search for a saturation order, nodes and edges read: a few seconds
SHORT_ORDERS = 60


def saturation_order(adj, col, work=None):
    """Whether the colouring is one that DSATUR gives (Brelaz 1979): some order of the nodes in which each is, among
    those not yet coloured, one of most colours among its neighbours, and takes the first colour none of them
    has. Any of several such nodes may be next (Brelaz takes the one of largest degree among the nodes left,
    NetworkX that of largest degree). None: not settled in `work`. Where the nodes left fall into parts with no
    edge between them, one part goes first: an order of each part can be merged into one of all, the node of
    most colours first. Short searches with the two authors' ties, the rest drawn, go before the full one."""
    each = max(1, len(adj) + sum(map(len, adj.values())))
    most, short = (ORDER_WORK if work is None else work) // each, 3 * len(adj) + 10
    runs = min(SHORT_ORDERS, max(1, most // (2 * short)))
    for k in range(runs):
        ties = random.Random(k)
        found = _order_search(adj, col, min(short, most), lambda v, left, k=k, ties=ties: (
            len(adj[v] & left if k % 2 else adj[v]), ties.random()))
        if found is not None:
            return found
    return _order_search(adj, col, most - runs * short, lambda v, left: (len(adj[v]), v))


def _order_search(adj, col, steps, rank):
    """saturation_order within `steps` states; `rank`: of several nodes of most colours, that of the highest is tried first."""
    stack, met = [(frozenset(adj), ())], set()                 # the nodes left; the colours met, in turn
    while stack:
        left, row = stack.pop()
        if not left:
            return True
        if (left, row) in met:
            continue
        met.add((left, row))
        if len(met) > steps:
            return None
        part = min(pieces({v: adj[v] & left for v in left}), key=lambda c: (len(c), min(c)))
        seen = {v: {col[w] for w in adj[v] if w not in left} for v in part}
        most, nexts = max(map(len, seen.values())), []
        for v in sorted((v for v in part if len(seen[v]) == most), key=lambda v: rank(v, left)):
            at = row.index(col[v]) if col[v] in row else len(row)
            if seen[v].issuperset(row[:at]):
                nexts.append((left - {v}, row if at < len(row) else row + (col[v],)))
                if at < len(row) and all(col[v] in seen[w] for w in adj[v] & left):
                    # it tells no other node anything new, so any order that is left also goes with it first
                    nexts = nexts[-1:]
                    break
        stack += nexts
    return False


def _by_saturation(g, adj, col):
    """saturation_order, kept: whether the search was cut short is asked again (runner/standing.py)."""
    key = "saturation", tuple(col)
    if key not in g.found:
        g.found[key] = saturation_order(adj, col)
    return g.found[key]


def _strategy_gives(g, adj, col, strategy):
    """Whether some run of the greedy strategy gives the proper colouring `col`, as far as the runner can tell: exact for
    largest first and for the saturation order (None there: the search was cut short); of the other two
    only what any order of the nodes gives."""
    if strategy == "largest_first":
        return any(_first_fit(adj, col, degree) for degree in degree_readings(g))
    if not _first_fit(adj, col):
        return False
    return _by_saturation(g, adj, col) if strategy == "saturation_largest_first" else True


def _largest_first_bound(adj):
    """The most colours of a greedy colouring by falling degree: max over i of min(i, d_i + 1), d_1 >=
    d_2 >= .. (Welsh and Powell 1967), whatever the order of equal degrees."""
    return max((min(i + 1, d + 1) for i, d in enumerate(sorted(map(len, adj.values()), reverse=True))), default=1)


def _colours(g, values):
    """The colour of each node of simple_adj, or None where a colour per node is not given. A colour is a
    name written as a whole number: 1.0196 is no colour, and a scaled or averaged colouring is an
    answer to another question, though it keeps the classes apart."""
    if any(math.isfinite(v) and v != int(v) for v in values):
        raise ObjectError("colours are whole numbers")
    return labels(g, values)


def _two_colourable(adj):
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
                    return False
    return True


def _colour_bound(adj, strategy):
    """The most colours that the published guarantee of a greedy strategy allows."""
    any_order = max(map(len, adj.values()), default=0) + 1
    if strategy == "smallest_last":
        return degeneracy(adj) + 1                                # Matula and Beck 1983
    if strategy == "largest_first":
        return _largest_first_bound(adj)
    if strategy == "saturation_largest_first" and _two_colourable(adj):
        return min(any_order, 2)                                  # exact on bipartite graphs (Brelaz 1979)
    return any_order


@check("greedy_color_valid")
def _greedy_colour(g, params, lines):
    """[a proper colouring that a greedy procedure gives, colours within the bound] of the candidate's
    colouring of the simple graph. Greedy: the colours can be put in a row so that every node has a
    neighbour in each colour before its own, true of every colouring that gives each node in turn
    the first free colour (and of the one that takes maximal independent sets away). `largest_first` and
    `saturation_largest_first` are held to their own order: some order of falling degree (_first_fit; of any
    reading of the degree, degree_readings), some
    order of most colours among the neighbours (saturation_order), gives the colouring. The bound is the
    strategy's own: the degeneracy + 1 for `smallest_last`, max over i of min(i, d_i + 1) over the falling
    degrees for `largest_first` (Welsh and Powell 1967), 2 on a bipartite graph for
    `saturation_largest_first` (Brelaz 1979), and otherwise the largest degree + 1.
    Object: one line per node, its colour (any whole numbers)."""
    adj = g.simple_adj()
    col = _colours(g, [x for ln in lines for x in group(ln)])
    if col is None:
        raise ObjectError(f"a colour per node is due ({g.n} finite numbers)")
    strategy = params.get("strategy")
    given = proper(adj, col) and _strategy_gives(g, adj, col, strategy) is not False
    return [b(given), b(_few_colours(adj, col, strategy, given))]


def _few_colours(adj, col, strategy, given):
    """Whether the colouring is within its bound: that of largest first is proved for the degree of the simple graph, and
    holds in the terms of another reading of the degree where that one gives the colouring."""
    return given and strategy == "largest_first" or len(set(col)) <= _colour_bound(adj, strategy)


@check("st_coloring_valid")
def _st_colouring(g, params, lines):
    """1 per colouring of the five (greedy largest first, largest first with interchange, DSATUR,
    equitable with D + 1 colours, equitable with D + 3, D the largest degree of the simple graph):
    proper; the first and the third colourings that their own order gives, within their bounds, as
    greedy_color_valid; the second within the bound of largest first, which an interchange can only
    lower; the equitable ones of at most k colours, the k class sizes (empty classes included) differing
    by at most one. Colours are any whole numbers. Object: the five colourings one after another, n values
    each (st_coloring's answer)."""
    adj = g.simple_adj()
    vals = [x for ln in lines for x in group(ln)]
    if len(vals) != 5 * g.n:
        raise ObjectError(f"five colourings of {g.n} nodes are due, {len(vals)} values given")
    big = max((len(adj[v]) for v in adj), default=0)
    out = []
    for i in range(5):
        col = _colours(g, vals[i * g.n:(i + 1) * g.n])
        ok = proper(adj, col)
        if ok and i < 3:
            order = "saturation_largest_first" if i == 2 else "largest_first"
            given = i != 1 and _strategy_gives(g, adj, col, order) is not False
            ok = (given or i == 1) and _few_colours(adj, col, order, given)
        elif ok:
            k, size = big + (1 if i == 3 else 3), {}
            for c in col:
                size[c] = size.get(c, 0) + 1
            fewest = 0 if len(size) < k else min(size.values(), default=0)
            ok = len(size) <= k and max(size.values(), default=0) - fewest <= 1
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


def _back(n, arcs):
    """{v: the nodes a walk along `arcs` reaches from v, v itself too, as the bits of a whole number} of a
    digraph without a cycle."""
    after, waits = [[] for _ in range(n)], [0] * n
    for a, c in arcs:
        after[c].append(a)
        waits[a] += 1
    reach, line = [1 << v for v in range(n)], [v for v in range(n) if not waits[v]]
    for v in line:
        for u in after[v]:
            reach[u] |= reach[v]
            waits[u] -= 1
            if not waits[u]:
                line.append(u)
    return reach


@check("feedback_arc_set")
def _fas(g, params, lines):
    """[1] when the candidate's edges (their input positions, distinct) leave no cycle once removed (no
    directed cycle, a loop being one, when directed; a forest, no loop and no parallel pair, when
    undirected) and are no more than the method leaves. The exact method (gt_fas_valid): no edge can be
    put back without a cycle, and there are no fewer edges that do it, as far as the runner's own search
    (runner/optima.py) finds the fewest: m - n + c when undirected. The heuristic of Eades, Lin and Smyth
    (1993; gt_fas_eades_valid): every loop, and at most half of the other arcs, since each node taken
    has at least as many arcs leaving it as entering it among the nodes left; undirected as the exact
    one, no edge can be put back. Object: one line per removed edge, its position in the input
    (0-based)."""
    cut = _removed_arcs(g, lines)
    if cut is None:
        return [0.0]
    pairs = [(a, c) for a, c, _w in g.edges]
    kept = [e for i, e in enumerate(pairs) if i not in cut]
    if not acyclic(g.n, kept, g.directed):
        return [0.0]
    if not g.directed:
        return [b(len(cut) == optima.smallest_feedback_arcs(g.n, pairs, False, len(cut)))]
    if params.get("fn") == "gt_fas_eades_valid":
        loops = sum(a == c for a, c in pairs)
        return [b(2 * (len(cut) - loops) <= len(pairs) - loops)]
    reach = _back(g.n, kept)
    if any(not reach[c] >> a & 1 for a, c in (pairs[i] for i in cut)):
        return [0.0]
    fewest = fewest_arcs(g, len(cut))
    return [b(fewest is None or len(cut) <= fewest)]


def fewest_arcs(g, known):
    """The size of a smallest feedback arc set of g, one of `known` arcs being at hand; None when the
    search is stopped (runner/optima.py)."""
    if ("arcs", known) not in g.found:
        g.found["arcs", known] = optima.smallest_feedback_arcs(g.n, [(a, c) for a, c, _w in g.edges], g.directed, known,
                                                               SEARCH_STEPS)
    return g.found["arcs", known]


def fewest_nodes(g, known):
    """As fewest_arcs, of nodes."""
    if ("nodes", known) not in g.found:
        g.found["nodes", known] = optima.smallest_feedback_nodes(g.n, [(a, c) for a, c, _w in g.edges], g.directed,
                                                                 known, SEARCH_STEPS)
    return g.found["nodes", known]


@check("feedback_vertex_set")
def _fvs(g, params, lines):
    """[1] when removing the candidate's nodes (distinct) leaves no cycle (as feedback_arc_set), no node
    of them can be put back without one, and there are no fewer nodes that do it, as far as the runner's
    own search (runner/optima.py) finds the fewest. Object: one line per removed node."""
    s = node_set(g, [x for ln in lines for x in group(ln)])
    if s is None:
        return [0.0]
    pairs = [(a, c) for a, c, _w in g.edges]
    kept = [(a, c) for a, c in pairs if a not in s and c not in s]
    if not acyclic(g.n, kept, g.directed):
        return [0.0]
    for v in s:
        more = kept + [(a, c) for a, c in pairs if v in (a, c) and not {a, c} & (s - {v})]
        if acyclic(g.n, more, g.directed):
            return [0.0]
    fewest = fewest_nodes(g, len(s))
    return [b(fewest is None or len(s) <= fewest)]


@check("fas_eades_bound")
def _fas_bound(g, params, lines):
    """[1] when the candidate's arcs are a feedback arc set of the simple digraph without 2-cycles
    (loops dropped; of each antiparallel pair the arc from the smaller node kept) with at most
    m / 2 - n / 6 arcs (Eades, Lin and Smyth 1993), n the nodes with an arc: the bound is proved
    for connected digraphs with arcs and holds in each weak component (the manifest entry says
    why). Object: one line per removed arc, `source target`."""
    pairs = {(a, b_) for a, b_, _w in g.edges if a != b_}
    arcs = sorted((a, b_) for a, b_ in pairs if (b_, a) not in pairs or a < b_)
    cut, all_arcs = set(), set(arcs)
    for ln in lines:
        t = group(ln)
        if len(t) != 2:
            raise ObjectError("an arc is a line of two node indices")
        u, v = node(g, t[0]), node(g, t[1])
        if (u, v) not in all_arcs or (u, v) in cut:
            return [0.0]
        cut.add((u, v))
    kept = [a for a in arcs if a not in cut]
    held = len({v for a in arcs for v in a})
    small = len(cut) <= len(arcs) / 2 - held / 6 + 1e-12
    return [b(small and acyclic(g.n, kept, True))]


def _independent_cover(adj, n, iset, cliques):
    cover = sorted(x for s in cliques for x in s) == list(range(n))
    return b(independent(adj, iset)), b(cover and all(s and clique(adj, s) for s in cliques))


@check("clique_removal_valid")
def _clique_removal(g, params, lines):
    """[the independent set is independent and as large as the procedure leaves it, the cliques are
    disjoint cliques covering the nodes] on the simple graph. The procedure (Boppana and Halldorsson
    1992) takes the largest independent set of all its Ramsey calls and lists the clique of each: with s
    the largest clique listed and t the size of the set, n <= C(s + t, t) - 1 (optima.ramsey_holds),
    which the empty set never meets. Object: the independent set as the first line, then one line
    per clique."""
    if not lines:
        if g.n:
            raise ObjectError("the first line, the independent set, is missing")
        return [1.0, 1.0]
    adj = g.simple_adj()
    sets = [node_set(g, group(ln)) for ln in lines]
    if any(s is None for s in sets):
        return [b(sets[0] is not None and independent(adj, sets[0])), 0.0]
    i, c = _independent_cover(adj, g.n, sets[0], sets[1:])
    return [b(i and optima.ramsey_holds(g.n, max(map(len, sets[1:]), default=0), len(sets[0]))), c]


@check("nx_ramsey_valid")
def _nx_ramsey(g, params, lines):
    """[ramsey clique a clique, its independent set independent, clique_removal's cliques disjoint
    cliques covering the nodes, its set independent, max_clique a clique, maximum_independent_set
    independent] on the simple graph, each as large as its procedure leaves it. Ramsey's recursion on
    n nodes leaves a clique of s and an independent set of t nodes with n <= C(s + t, t) - 1
    (optima.ramsey_holds), so the pair of the first call meets it, and so does clique_removal's set
    with its largest clique. max_clique and maximum_independent_set are such sets of a run of their
    own, whose other half is not stated: they are held to it with the largest that half can be (the
    number of cliques that cover the nodes; the largest clique). The large clique size (Pattabiraman et
    al. 2015) is the size of a clique the graph has: 2 at least where there is an edge, and tested with
    max_clique. Object: ap_nx_ramsey's answer: three sets (ramsey clique,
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
    large = take()
    if pos[0] != len(vals):
        raise ObjectError(f"{len(vals) - pos[0]} values after the large clique size")
    adj = g.simple_adj()
    cs = [node_set(g, s) for s in cliques]
    cover = all(s is not None for s in cs) and _independent_cover(adj, g.n, set(), cs)[1] == 1.0
    most = _largest_clique(adj)
    c, ind, iset, mc, mis = (node_set(g, s) for s in (c, ind, iset, mc, mis))
    first = clique(adj, c) and independent(adj, ind) and optima.ramsey_holds(g.n, len(c), len(ind))
    fair = min(1, g.n) + any(adj.values()) <= large <= most and large == int(large)
    return [b(clique(adj, c) and (first or not independent(adj, ind))),
            b(independent(adj, ind) and (first or not clique(adj, c))), b(cover),
            b(independent(adj, iset) and cover and optima.ramsey_holds(g.n, max(map(len, cs), default=0), len(iset))),
            b(clique(adj, mc) and fair and optima.ramsey_holds(g.n, len(mc), len(cs))),
            b(independent(adj, mis) and optima.ramsey_holds(g.n, most, len(mis)))]


def _largest_clique(adj):
    """The size of a largest clique, or the degeneracy + 1, which none exceeds, where there are too many
    maximal cliques to list."""
    best = 0
    for i, c in enumerate(_maximal_cliques(adj)):
        best = max(best, len(c))
        if i > 20_000:
            return degeneracy(adj) + 1
    return best


def _inside_components(adj, lab):
    """Whether no label is on two components of the graph: a label starts at one node and passes
    from neighbour to neighbour."""
    home = {}
    for i, comp in enumerate(pieces(adj)):
        for v in comp:
            if home.setdefault(lab[v], i) != i:
                return False
    return True


@check("label_prop_fixed_point")
def _fixed_point(g, params, lines):
    """[the share of nodes whose label is dominant among their neighbours] in the candidate's
    partition of the simple graph (loops dropped; with `weighted`, a neighbour's label scores the
    total weight of the parallel edges to it, in the decimals they are written as, else 1): a node with no
    neighbour, or whose own label scores the most (ties included, to a relative 1e-9 when weighted), counts. The null graph's empty labelling is
    trivially a fixed point: 1. A label is passed from neighbour to neighbour, so an answer with one on
    two components is none of the method's: 0. Object: one line per node, its label."""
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
        w[key] = w.get(key, Fraction(0)) + (written(x) if weighted and g.weighted else Fraction(1))
    if not weighted:
        w = {k: Fraction(1) for k in w}
    score = [dict() for _ in range(g.n)]
    for (a, b_), x in w.items():
        score[a][lab[b_]] = score[a].get(lab[b_], Fraction(0)) + x
        score[b_][lab[a]] = score[b_].get(lab[a], Fraction(0)) + x
    if not _inside_components(g.simple_adj(), lab):
        return [0.0]
    ok = sum(1 for v in range(g.n) if not score[v] or no_more(max(score[v].values()), score[v].get(lab[v], Fraction(0))))
    return [ok / g.n]


def connected(adj, group_):
    inside = set(group_)
    return len(reached({v: adj[v] & inside for v in inside}, group_[0])) == len(inside)


def leiden_pairs(g, params):
    """The quality a Leiden entry names, in each reading of the edge list that a tool may take, which none of them
    states: the simple graph, the graph as written (a loop counts twice in the degree of its node), and the
    graph with its parallel edges and without its loops, which is what igraph's Leiden improves: no two groups
    it returned could be merged for a larger quality there on any of 98,000 random graphs with loops, where in
    igraph's own modularity(), which counts them, two could on 442 of 32,000."""
    adj = g.simple_adj()
    potts = params.get("resolution", 1) if params.get("objective") == "cpm" else None
    plain = [(a, c) for a in adj for c in adj[a]]
    as_given = [e for a, c, _w in g.edges for e in ((a, c), (c, a))]
    kept = []
    for arcs in (sorted(plain), sorted(as_given), sorted((a, c) for a, c in as_given if a != c)):
        if arcs not in kept:
            kept.append(arcs)
    return [optima.Pairs(g.n, arcs, potts=potts) for arcs in kept]


@check("groups_connected")
def _groups_connected(g, params, lines):
    """[the share of groups that are connected and that no merger with another group improves] in the
    answered Leiden partition: both hold after every iteration of the method (Traag, Waltman and van
    Eck 2019, gamma-connectivity and gamma-separation), for the entry's objective, modularity or the
    constant Potts model, on the simple graph, the graph as written or that without its loops (any
    may be read, leiden_pairs; the largest share counts). A group of one node is connected. The null graph's empty
    labelling has no group to fail: 1. Object: one line per node, its group."""
    if g.n == 0:
        if lines:
            raise ObjectError("the null graph has no node to label")
        return [1.0]
    lab = labels(g, [x for ln in lines for x in group(ln)])
    if lab is None:
        raise ObjectError(f"a label per node is due ({g.n} finite numbers)")
    adj, members = g.simple_adj(), {}
    for v, c in enumerate(lab):
        members.setdefault(c, []).append(v)
    whole = {c for c, p in members.items() if connected(adj, p)}
    best = 0
    for q in leiden_pairs(g, params):
        unsettled = {c for pair, gain in q.merge_gains(lab).items() if gain > 0 for c in pair}
        best = max(best, len(whole - unsettled))
    return [best / len(members)]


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
    ends of every arc; no label is on two components, since a label passes from neighbour to neighbour. Fluid communities (Pares et al. 2018), directions ignored, keep min(3, n) communities, each of density 1 / size, and stop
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
    return [b(_dominant(out, a) and _inside_components(adj, a)), b(_dominant(both, f) and _inside_components(adj, f)),
            b(stable)]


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
    if not all(math.isfinite(x) for r in rows for x in r):
        raise ObjectError("a label that is no number names no group")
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
    or a line `node mate` per matched node (both ends listed), and the one line `-2 -2` where no node is
    matched."""
    adj = g.simple_adj()
    rows = [group(ln) for ln in lines]
    if all(len(r) == 1 for r in rows):
        if len(rows) != g.n:
            raise ObjectError(f"a mate per node is due ({g.n} lines)")
        pairs = [(float(v), r[0]) for v, r in enumerate(rows) if not cells.is_na(r[0])]
    else:
        pairs = [] if rows == [(-2.0, -2.0)] else list(rows)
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


def pairs_betweenness(g):
    """{(a, b): the sum over the ordered pairs s != t of other nodes of the share of their shortest paths that meet a or b},
    a < b, on the simple graph with every edge of length 1. The paths through a and then b start at s with the share
    sigma(s, a) sigma(a, b) / sigma(s, b) of what s sends through b (Puzis, Elovici and Dolev 2007)."""
    n, near = g.n, [set() for _ in range(g.n)]
    for x, y, _w in g.edges:
        if x != y:
            near[x].add(y)
            if not g.directed:
                near[y].add(x)
    d, sigma, sent = [], [], []                      # sent[s][v]: what s sends through v to the nodes after it
    for s in range(n):
        dist, paths, order = [-1] * n, [0] * n, [s]
        dist[s], paths[s] = 0, 1
        for v in order:
            for w in near[v]:
                if dist[w] < 0:
                    dist[w] = dist[v] + 1
                    order.append(w)
                if dist[w] == dist[v] + 1:
                    paths[w] += paths[v]
        through = [0.0] * n
        for v in reversed(order):
            for w in near[v]:
                if dist[w] == dist[v] + 1:
                    through[v] += paths[v] / paths[w] * (1 + through[w])
        d.append(dist)
        sigma.append(paths)
        sent.append(through)

    def share(s, a, c):
        """Of the shortest s-c paths, those through a."""
        on = d[s][a] >= 0 and d[a][c] >= 0 and d[s][a] + d[a][c] == d[s][c]
        return sigma[s][a] * sigma[a][c] / sigma[s][c] if on else 0.0
    whole = [sum(sent[s][v] for s in range(n) if s != v) for v in range(n)]
    got = {(a, c): [share(s, a, c) for s in range(n)] for a in range(n) for c in range(n) if a != c}
    out = {}
    for a, c in combinations(range(n), 2):
        others = [s for s in range(n) if s not in (a, c)]
        out[a, c] = whole[a] + whole[c] - sum(
            sent[y][x] + sum(got[x, y][s] * (1 + sent[s][y]) for s in others) for x, y in ((a, c), (c, a)))
    return out


@check("prominent_pair_valid")
def _prominent_pair(g, params, lines):
    """[two nodes; the value is their group betweenness over the (n - 2)(n - 3) pairs of the others, to two decimals; no
    two nodes have a larger one]: true of every pair of nodes that may be called the most prominent, whichever of
    several a search meets first and in whichever order it lists them. An exact half may go either way. Object: the value,
    then the two nodes; with fewer than four nodes there is no pair of others, and nothing is right."""
    flat = [x for ln in lines for x in group(ln)]
    pair = node_set(g, flat[1:])
    if g.n < 4 or pair is None or len(pair) != 2:
        return [0.0] * 3
    by, pairs = pairs_betweenness(g), (g.n - 2) * (g.n - 3)
    own = by[tuple(sorted(pair))] / pairs
    return [1.0, b(abs(flat[0] - own) <= 0.005 + 1e-9), b(max(by.values()) / pairs - own <= 1e-9)]


# Capacities the least cuts of a network are worked out for: nodes times ties, a few seconds.
CUT_WORK = 400_000


def max_flow(cap, s, t):
    """(the largest flow from s to t, the nodes that s still reaches in what is left). `cap`: per node {node: capacity}, whole numbers;
    every arc has its reverse in it, of capacity 0 where there is none."""
    left, flow = [dict(x) for x in cap], 0
    while True:
        came, queue = {s: None}, [s]
        for v in queue:
            for w, x in left[v].items():
                if x > 0 and w not in came:
                    came[w] = v
                    queue.append(w)
        if t not in came:
            return flow, set(came)
        path, v = [], t
        while came[v] is not None:
            path.append((came[v], v))
            v = came[v]
        by = min(left[a][c] for a, c in path)
        for a, c in path:
            left[a][c] -= by
            left[c][a] += by
        flow += by


def least_cuts(g):
    """{(u, v): the least capacity of a cut between u and v}, u < v: a tie's weight is its capacity either way, parallel ties
    add up. n - 1 maximum flows (Gusfield 1990, equivalent flow tree), in whole numbers. Returns (cuts, the scale of the numbers)."""
    scale = math.lcm(1, *(written(w).denominator for *_e, w in g.edges))
    cap = [{} for _ in range(g.n)]
    for a, c, w in g.edges:
        if a != c:
            cap[a][c] = cap[c][a] = cap[a].get(c, 0) + int(written(w) * scale)
    parent, value = [0] * g.n, [0] * g.n
    for s in range(1, g.n):
        t = parent[s]
        value[s], side = max_flow(cap, s, t)
        for v in range(s + 1, g.n):
            if parent[v] == t and v in side:
                parent[v] = s
    return narrowest(g.n, [(s, parent[s], value[s]) for s in range(1, g.n)]), scale


def narrowest(n, ties):
    """{(u, v): the smallest weight on the path between u and v}, u < v, of a tree on n nodes; None where the ties are no such tree."""
    near = [[] for _ in range(n)]
    for a, c, w in ties:
        near[a].append((c, w))
        near[c].append((a, w))
    out = {}
    for s in range(n):
        least, stack = {s: math.inf}, [s]
        while stack:
            v = stack.pop()
            for w, x in near[v]:
                if w not in least:
                    least[w] = min(least[v], x)
                    stack.append(w)
        if len(least) < n or len(ties) != n - 1:
            return None
        out.update({(s, v): x for v, x in least.items() if v > s})
    return out


@check("cut_tree_valid")
def _cut_tree(g, params, lines):
    """[the ties are a tree on all nodes; for every two nodes the smallest weight on the tree's path between them is the least
    capacity of a cut that separates them]: what NetworkX and igraph both document of a Gomory-Hu tree. Several trees have it, and
    which one a tool builds follows the order in which it takes the nodes. Object: a line u, v, weight per tie of the tree.
    Not decided on a negative weight, or where the flows are too many to work out here."""
    rows = [group(ln) for ln in lines]
    if any(len(r) != 3 or node(g, r[0]) is None or node(g, r[1]) is None or not math.isfinite(r[2]) for r in rows):
        return [0.0, 0.0]
    if any(w < 0 for *_e, w in g.edges) or g.n * len(g.edges) > CUT_WORK:
        raise NotDecided("a negative capacity, or a network too large to cut between all its nodes here")
    got = narrowest(g.n, [(int(a), int(c), w) for a, c, w in rows])
    if got is None:
        return [0.0, 0.0]
    if "cuts" not in g.found:
        g.found["cuts"] = least_cuts(g)
    due, scale = g.found["cuts"]
    return [1.0, b(all(no_more(x, float(Fraction(due[e], scale))) and no_more(float(Fraction(due[e], scale)), x) for e, x in got.items()))]


@check("st_edge_cut_valid")
def _st_edge_cut(g, params, lines):
    """[distinct ties of the simple network (its arcs, from tail to head, on a directed one), as many as the fewest whose removal leaves no
    path from node 0 to node n - 1; without them no such path is left]: every smallest cut, on whichever side of the bottleneck
    a tool reads it. Object: the two ends of a tie per line, none where no path leads there or the two are one node."""
    ties = [tuple(node(g, x) for x in group(ln)) for ln in lines]
    cap = [{} for _ in range(g.n)]
    for a, c, _w in g.edges:
        if a != c:
            cap[a][c] = 1
            cap[c].setdefault(a, 0)
            if not g.directed:
                cap[c][a] = 1
    if any(len(e) != 2 or None in e or not cap[e[0]].get(e[1]) for e in ties):
        return [0.0, 0.0]
    if len({e if g.directed else frozenset(e) for e in ties}) != len(ties) or g.n < 2:
        return [b(not ties)] * 2
    if len(g.edges) * min(len(cap[0]), len(cap[-1])) > 50 * CUT_WORK:         # a search over the network for every unit of the flow
        raise NotDecided("a network too large to cut here")
    fewest = max_flow(cap, 0, g.n - 1)[0]
    for a, c in ties:
        cap[a][c] = 0
        if not g.directed:
            cap[c][a] = 0
    return [b(len(ties) == fewest), b(max_flow(cap, 0, g.n - 1)[0] == 0)]


def triples_betweenness(g):
    """{(a, c, e): the sum over the ordered pairs s != t of all nodes of the share of the shortest s-t paths, by weight, that meet
    a, c or e}, a < c < e, the ends of a path counted. Of the shortest paths through x and then z those with y between them are the share
    sigma(x, y) sigma(y, z) / sigma(x, z), whatever their ends, so tables over pairs of nodes are enough. Lengths are the weights as they
    are written, in whole numbers; the caller sees that all are above 0 and no pair of nodes has two ties."""
    n, scale = g.n, math.lcm(1, *(written(w).denominator for *_e, w in g.edges))
    near = [{} for _ in range(n)]
    for x, y, w in g.edges:
        if x != y:
            near[x][y] = int(written(w) * scale)
            if not g.directed:
                near[y][x] = near[x][y]
    d, sigma, sent = [], [], []                      # sent[s][v]: the shares of s's paths, one for each node they end at, that meet v
    for s in range(n):
        dist, paths, order, best, queue = [-1] * n, [0] * n, [], {s: 0}, [(0, s)]
        paths[s] = 1
        while queue:
            far, v = heapq.heappop(queue)
            if dist[v] >= 0:
                continue
            dist[v] = far
            order.append(v)
            for w, x in near[v].items():
                if dist[w] < 0 and far + x <= best.get(w, far + x):
                    paths[w] = paths[v] + (paths[w] if best.get(w) == far + x else 0)
                    best[w] = far + x
                    heapq.heappush(queue, (far + x, w))
        through = [float(x >= 0) for x in dist]
        for v in reversed(order):
            through[v] += sum(paths[v] / paths[w] * through[w] for w, x in near[v].items() if dist[w] == dist[v] + x)
        through[s] = len(order) - 1.0                # every path that leaves s meets s; the one that stays is none
        d.append(dist)
        sigma.append(paths)
        sent.append(through)

    def share(x, y, z):
        """Of the shortest x-z paths, those through y."""
        on = d[x][y] >= 0 and d[y][z] >= 0 and d[x][y] + d[y][z] == d[x][z]
        return sigma[x][y] * sigma[y][z] / sigma[x][z] if on else 0.0
    one = [sum(sent[s][v] for s in range(n)) for v in range(n)]
    two = [[sum(share(s, x, z) * sent[s][z] for s in range(n) if s != z) if x != z else 0.0 for z in range(n)] for x in range(n)]

    def met(a, c, e):
        return (one[a] + one[c] + one[e] - sum(two[x][z] for x in (a, c, e) for z in (a, c, e) if x != z)
                + sum(two[x][z] * share(x, y, z) for x, y, z in permutations((a, c, e)) if two[x][z]))
    return {three: met(*three) for three in combinations(range(n), 3)}


@check("prominent_three_valid")
def _prominent_three(g, params, lines):
    """[three nodes; the value is the group betweenness of the three with the ends counted and the weights as lengths, not
    divided, to two decimals; no three nodes have a larger one]: true of every group of three that may be called the most
    prominent, in whichever order a search lists its members. An undirected pair counts once. Object: the value, then the three nodes.
    Not decided where a length is 0 or below, or two ties join a pair: which paths are then the shortest is another choice."""
    flat = [x for ln in lines for x in group(ln)]
    three = node_set(g, flat[1:])
    if g.n < 3 or three is None or len(three) != 3:
        return [0.0] * 3
    ties = [(x, y) if g.directed else (min(x, y), max(x, y)) for x, y, _w in g.edges if x != y]
    if len(set(ties)) < len(ties) or any(w <= 0 for *_e, w in g.edges):
        raise NotDecided("lengths of 0 or below, or parallel ties")
    if "threes" not in g.found:
        g.found["threes"] = triples_betweenness(g)
    by, pairs = g.found["threes"], 1 if g.directed else 2
    own, top = by[tuple(sorted(three))] / pairs, max(by.values()) / pairs
    return [1.0, b(abs(flat[0] - own) <= 0.005 + 1e-9), b(top - own <= 1e-9 * max(1.0, top))]


@check("steiner_mehlhorn_valid")
def _steiner(g, params, lines):
    """[a tree that spans the terminals and ends only in terminals, no heavier than a minimum
    spanning tree of the terminals' shortest-path distances] of a Steiner tree: the bound that
    Mehlhorn's (1988) construction proves for every way of breaking its ties (within 2 (1 - 1/t) of
    the optimum), as Kou's (1981) does. Terminals: every third node, or the first three (`terminals: three`) or
    five (`few`) of them. Object: one input position per edge."""
    cut = _removed_arcs(g, lines)
    if cut is None:
        return [0.0, 0.0]
    weigh = written if params.get("weighted") else (lambda _w: Fraction(1))
    terms = list(range(0, g.n, 3))[:{"three": 3, "few": 5}.get(params.get("terminals"))]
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
    return [b(ok), b(no_more(sum((weigh(w) for _a, _c, w in tree), Fraction(0)), total))]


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
    if not all(map(group, lines)):
        raise ObjectError("an empty line")
    rows = [group(ln) for ln in lines if group(ln)[0] != -1]
    links = [tuple(index(x, len(rows)) for x in group(ln)[1:]) for ln in lines if group(ln)[0] == -1]
    if any(len(x) != 2 or None in x for x in links) or any(len(r) < heads for r in rows):
        return None
    return rows, links


@check("tree_decomposition_valid")
def _tree_decomposition(g, params, lines):
    """[a tree decomposition that eliminating a node of least degree can give, whose stated width is its largest
    bag less one] of a width followed by the bags and (-1, i, j) per tree edge. A bag is an eliminated node
    with the neighbours it then has, so one that holds a whole component of the graph means that its first
    node had every other for a neighbour and none had fewer: the component is complete. How close the
    width is to the treewidth is not judged (the greedy procedure states no bound)."""
    if not lines or len(group(lines[0])) != 1:
        raise ObjectError("the first line is the width")
    got = _bags_and_links(lines[1:], 0)
    if got is None:
        return [0.0, 0.0]
    bags = [node_set(g, r) for r in got[0]]
    adj = g.simple_adj()
    swallowed = any(x is not None and comp <= x and any(len(adj[v]) < len(comp) - 1 for v in comp)
                    for comp in pieces(adj) for x in bags)
    return [b(not swallowed and _tree_of_bags(g, bags, got[1])), b(group(lines[0])[0] == max((len(r) for r in got[0]), default=0) - 1)]


def _minimal_filling(adj, sets):
    """Whether no edge that the cliques `sets` add to the graph can be left out: an added edge inside one of
    the maximal cliques alone can go and the graph stays chordal (Rose, Tarjan and Lueker 1976), so in a
    minimal triangulation, which the maximum cardinality search of Berry, Blair, Heggernes and Peyton
    (2004) gives, there is none."""
    held = {}
    for x in sets:
        for a, c in combinations(sorted(x), 2):
            if c not in adj[a]:
                held[a, c] = held.get((a, c), 0) + 1
    return all(k > 1 for k in held.values())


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
    return [b(not nested and _tree_of_bags(g, sets, links) and _minimal_filling(g.simple_adj(), cliques)),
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
    return [b(len(sets) == len(want) and {frozenset(x) for x in sets} == want
              and _minimal_filling(g.simple_adj(), sets))]


@check("planar_embedding_valid")
def _planar_embedding(g, params, lines):
    """[every node lists its neighbours once, in the simple graph; the rotations are planar: n - m + f
    = 2 on every component with an edge, f the faces they trace] of a rotation system: per node its number
    of neighbours, then the neighbours in cyclic order. An answer that the graph is not planar (NA) is not one, and has no test here."""
    if len(lines) == 1 and cells.is_na(one(lines[0])):
        raise ObjectError("no embedding is given")
    adj, turn, i = g.simple_adj(), {}, 0
    for v in range(g.n):
        k = _count(one(lines[i])) if i < len(lines) else 0
        turn[v] = [node(g, one(x)) for x in lines[i + 1:i + 1 + k]]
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
            near[a][c] = near[c][a] = written(w)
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
        k = _count(one(lines[i])) if i < len(lines) else 0
        walks.append([node(g, one(x)) for x in lines[i + 1:i + 1 + k]])
        i += 1 + k
    if i != len(lines):
        raise ObjectError("the lines are not three walks")
    good = [bool(w) and None not in w and set(w) == set(range(g.n)) and all(c in near[a] for a, c in zip(w, w[1:]))
            and (k == 2 or w[0] == w[-1]) for k, w in enumerate(walks)]
    short = good[0] and twice is not None and no_more(sum(near[a][c] for a, c in zip(walks[0], walks[0][1:])), twice)
    return [b(x) for x in good + [short]]


@check("hamiltonian_path_valid")
def _hamiltonian_path(g, params, lines):
    """[1] when the answer is a Hamiltonian path of the simple digraph: every node once, each tied to the next by an arc
    (either way on an undirected graph); or it is NA and the runner's exact search (runner/optima.py) finds none.
    Object: the nodes in the order of the path, or NA."""
    succ = [set() for _ in range(g.n)]
    for a, c, _w in g.edges:
        if a != c:
            succ[a].add(c)
            if not g.directed:
                succ[c].add(a)
    vals = [x for ln in lines for x in group(ln)]
    if len(vals) == 1 and cells.is_na(vals[0]):
        if "hamiltonian" not in g.found:
            g.found["hamiltonian"] = optima.hamiltonian_paths(succ, 1, SEARCH_STEPS)
        if g.found["hamiltonian"] is None:
            raise NotDecided("whether the graph has a Hamiltonian path: the search was cut short")
        return [b(not g.found["hamiltonian"])]
    path = [node(g, x) for x in vals]
    return [b(None not in path and sorted(path) == list(range(g.n)) and all(c in succ[a] for a, c in zip(path, path[1:])))]


def start_side(g):
    """The side a bisection starts from: the first floor(n / 2) nodes, against the rest."""
    return set(range(g.n // 2))


@check("kernighan_lin_valid")
def _kernighan_lin(g, params, lines):
    """[the two groups have floor(n / 2) nodes and the rest, no exchange of a node of one with a node of the other lowers
    the weight of the ties between them, and that weight is no greater than between the first floor(n / 2) nodes and the
    rest, where the method starts] of a bisection by Kernighan and Lin (1970): a pass opens with the best exchange,
    so where one lowers the cut the method has not ended, whatever its ties. Exact in the weights as they are written; a
    pair joined twice has the weight of its last line, loops count for nothing. Object: one label per node."""
    lab = labels(g, [x for ln in lines for x in group(ln)])
    if lab is None:
        raise ObjectError(f"a label per node is due ({g.n} finite numbers)")
    side = {v for v in range(g.n) if lab[v] == lab[0]}
    if len(set(lab)) != 2 or {len(side), g.n - len(side)} != {g.n // 2, g.n - g.n // 2}:
        return [0.0, 0.0, 0.0]
    w = {(min(a, c), max(a, c)): written(x) for a, c, x in g.edges if a != c}
    gain = [Fraction(0)] * g.n
    for (a, c), x in w.items():
        for v in (a, c):
            gain[v] += x if (a in side) != (c in side) else -x
    best = max(gain[a] + gain[c] - 2 * w.get((min(a, c), max(a, c)), 0) for a in side for c in range(g.n) if c not in side)

    def cut(s):
        return sum(x for (a, c), x in w.items() if (a in s) != (c in s))
    return [1.0, b(best <= 0), b(cut(side) <= cut(start_side(g)))]


@check("christofides_tour_valid")
def _christofides(g, params, lines):
    """[a tour of the complete graph of shortest-path distances, every node once and back to node 0;
    its stated length; no longer than twice a minimum spanning tree (as tour_walks_valid)] of a length
    followed by the tour."""
    near, twice = _first_weights(g)
    flat = [one(x) for x in lines]
    tour = [node(g, x) for x in flat[1:]]
    if twice is None or len(tour) != g.n + 1 or tour[0] != 0 or tour[-1] != 0 or set(tour) != set(range(g.n)):
        return [0.0, 0.0, 0.0]
    total = Fraction(0)
    for a, c in zip(tour, tour[1:]):
        total += _distances(near, a)[c]
    stated = Fraction(flat[0]) if math.isfinite(flat[0]) else Fraction(-1)
    return [1.0, b(abs(stated - total) <= Fraction(1, 10**9) * total), b(no_more(total, twice))]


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
        directed = bool(case) and isinstance(case[0], (list, tuple))
        if any(None in e for e in arcs) or n != len(case[0] if directed else case):
            out.append((0.0, 0.0))
            continue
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
    cycle, so every node is met; the five trees drawn again equal the first five, the 50 are neither
    too few different trees nor one of them too often, where a sample has that with a probability under
    1e-12 (sample_unlikely), and every edge lies in as many of them as its exact probability allows, on a small network
    every tree and every shape of tree too (runner/tree_law.py)] of 55 answered trees. A tree is drawn in proportion to the product of its
    weights (1 each in the unweighted sample), so edges of weight 0 are in no tree of a weighted sample.
    Object: a line per tree, the input positions of its edges: seeds 1 .. 50, then seeds 1 .. 5 drawn a second time."""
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
    count = {}
    for _ok, tree in trees[:TREES_DRAWN]:
        count[tuple(tree)] = count.get(tuple(tree), 0) + 1
    drawn = all(ok for ok, _ in trees[:TREES_DRAWN])
    return [b(drawn), b(all(trees[i][1] == trees[TREES_DRAWN + i][1] for i in range(TREES_AGAIN))
                        and not (drawn and (sample_unlikely(g, weighted, len(count), max(count.values()))
                                            or off_the_law(g, weighted, [t for _ok, t in trees[:TREES_DRAWN]]))))]


def tree_readings(g, weighted):
    """[(edges as (end, end, weight), {input position: its number among them})]: parallel edges as they are and as one
    edge, of their largest or of their summed weight."""
    many = [(i, min(a, c), max(a, c), w if weighted else 1.0) for i, (a, c, w) in enumerate(g.edges) if a != c]
    pairs = sorted({(a, c) for _i, a, c, _w in many})
    out = [([(a, c, w) for _i, a, c, w in many], {i: k for k, (i, *_e) in enumerate(many)})]
    if len(pairs) < len(many):
        at = {e: k for k, e in enumerate(pairs)}
        for merge in (max, math.fsum) if weighted else (max,):
            out.append(([(a, c, merge([w for _i, x, y, w in many if (x, y) == (a, c)])) for a, c in pairs],
                        {i: at[a, c] for i, a, c, _w in many}))
    return out


def tree_laws(g, weighted):
    """[(runner/tree_law.py Law, the numbers of its edges)] of the readings, kept with the network; [] where a negative
    weight leaves no law."""
    if ("tree laws", weighted) not in g.found:
        lawful = not weighted or all(w >= 0 for a, c, w in g.edges if a != c)
        g.found["tree laws", weighted] = [(tree_law.Law(g.n, edges), at) for edges, at in tree_readings(g, weighted)] if lawful else []
    return g.found["tree laws", weighted]


def off_the_law(g, weighted, trees):
    """Why the drawn trees are no sample of the law in any reading of the parallel edges, or "" where they are in one."""
    whys = [law.refused([tuple(sorted(at[i] for i in t)) for t in trees]) for law, at in tree_laws(g, weighted)]
    return whys[0] if whys and all(whys) else ""


def sample_unlikely(g, weighted, kinds, often, under=1e-12):
    """Whether a sample of TREES_DRAWN spanning trees has so few as `kinds` different ones, or one of them as often
    as `often`, with probability below `under`. With p the probability of the likeliest tree (Kirchhoff), a
    draw repeats one of k trees with probability at most k p, and at most k different trees leave N - k
    draws that repeat an earlier one: at most C(N - 1, N - k) (k p)^(N - k). One tree k times: at most C(N, k)
    p^(k - 1), since the probabilities add up to 1. With parallel edges as they are and as one edge, of their
    largest or of their summed weight: unlikely in every reading."""
    many = [(a, c, w if weighted else 1.0) for a, c, w in g.edges if a != c]
    most, whole = {}, {}
    for a, c, w in many:
        e = (min(a, c), max(a, c))
        most[e], whole[e] = max(w, most.get(e, w)), whole.get(e, 0.0) + w
    readings = [many] + ([[(*e, w) for e, w in x.items()] for x in (most, whole)] if len(most) < len(many) else [])
    if not weighted:
        readings = readings[:2]

    def unlikely(p):                                    # p: the logarithm of the likeliest tree's probability
        few = math.log(math.comb(TREES_DRAWN - 1, TREES_DRAWN - kinds)) + (TREES_DRAWN - kinds) * (math.log(kinds) + p)
        return min(few, math.log(math.comb(TREES_DRAWN, often)) + (often - 1) * p) < math.log(under)
    return all(unlikely(min(0.0, optima.log_heaviest_tree(g.n, r) - optima.log_trees(g.n, r))) for r in readings)


@check("anneal_tours_valid")
def _anneal_tours(g, params, lines):
    """1 for each of four tours that starts and ends at one node, meets every node once and is no longer than
    the method's start allows: it keeps the best tour met, from a nearest-neighbour tour, which is at most
    (ceil(log2 n) + 1) / 2 times the shortest (Rosenkrantz, Stearns and Lewis 1977) and so at most that many times
    any tour the runner knows, in hop distances. Object: ap_nx_anneal's answer: each tour as its number of nodes
    (n + 1), then the nodes in order."""
    flat = [x for ln in lines for x in group(ln)]
    tours, i = [], 0
    while i < len(flat):
        k = _count(flat[i])
        tours.append([node(g, x) for x in flat[i + 1:i + 1 + k]])
        i += 1 + k
    if i != len(flat) or len(tours) != 4:
        raise ObjectError("the answer is not four tours, each its number of nodes and then the nodes")
    if hops(g) is None:
        return [0.0] * 4
    d, _unit = hops(g)
    most = (math.ceil(math.log2(max(g.n, 2))) + 1) * shortest_known(g, d, "hops")
    return [b(len(t) == g.n + 1 and None not in t and t[0] == t[-1] and set(t) == set(range(g.n))
              and 2 * optima.length_of(d, t[:-1]) <= most) for t in tours]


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
    flat, out, i = [one(x) for x in lines], [], 0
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
    """[the greedy matching is one; every edge of positive weight outside it meets one of it that weighs
    at least as much; the path-growing matching is one, of at least half the weight of the greedy one]. A
    matching is a set of edges of the graph, loops left out, no two of which share a node. The second is what
    taking the edges by falling weight leaves, whatever the order of equal weights (Preis 1999), and it makes
    the matching maximal; the third holds since path growing has at least half the largest weight of a
    matching (Drake and Hougardy 2003). Object: the number of edges of the greedy matching and
    their positions in the input, then the same for the path-growing matching."""
    def ends(values):
        at = [index(x, len(g.edges)) for x in values]
        if None in at or any(g.edges[i][0] == g.edges[i][1] for i in at):
            return None
        used = {v: g.edges[i][2] for i in at for v in g.edges[i][:2]}
        return used if len(used) == 2 * len(at) else None
    greedy, growing = (ends(x) for x in _counted(lines, 2))
    led = greedy is not None and all(max(greedy.get(a, 0), greedy.get(c, 0)) >= w for a, c, w in g.edges if a != c)
    half = growing is not None and (greedy is None or no_more(sum(map(written, greedy.values())),
                                                              2 * sum(map(written, growing.values()))))
    return [b(greedy is not None), b(led), b(half)]


def _heaviest_of_pairs(g):
    """{(a, c): the weight of the heaviest edge between a and c}, a < c, loops dropped."""
    return {(a, c): w for a, c, w in _simple_weights(g)}


def _pairs_of(g, values):
    """The edges of the simple undirected graph that `values` lists as two nodes each, in either order, or None
    where one is no edge or stands twice."""
    ends = [node(g, x) for x in values]
    if None in ends or len(ends) % 2:
        return None
    pairs = [(min(e), max(e)) for e in zip(ends[::2], ends[1::2])]
    return pairs if len(set(pairs)) == len(pairs) and set(pairs) <= set(_heaviest_of_pairs(g)) else None


@check("three_matchings_valid")
def _three_matchings(g, params, lines):
    """[each of the three lists is a matching of the simple undirected graph; no edge of positive weight has both
    ends free under the first, no edge at all under the other two; the second and the third have the same number of
    edges, no fewer than the first]. What a matching of largest weight, one of largest weight among those of most
    edges and one of least weight among those have. Object: three lists, each its number of edges and then the two
    nodes of every edge."""
    flat, out, i = [one(x) for x in lines], [], 0
    for _ in range(3):
        if i >= len(flat):
            raise ObjectError("the lines are not three lists, each its number of edges and their ends")
        m = 2 * _count(flat[i])
        out.append(_pairs_of(g, flat[i + 1:i + 1 + m]) if i + 1 + m <= len(flat) else None)
        i += 1 + m
    if i != len(flat):
        raise ObjectError("the lines are not three lists, each its number of edges and their ends")
    used = [None if x is None else {v for e in x for v in e} for x in out]
    good = all(u is not None and len(u) == 2 * len(x) for u, x in zip(used, out))
    full = good and all(a in u or c in u for k, u in enumerate(used)
                        for (a, c), w in _heaviest_of_pairs(g).items() if k or w > 0)
    return [b(good), b(full), b(good and len(out[0]) <= len(out[1]) == len(out[2]))]


@check("k_factors_valid")
def _k_factors(g, params, lines):
    """[1] for k = 1 and for k = 2: the edges are distinct edges of the simple undirected graph and k of them meet
    in every node. An answer that there is none holds where n k is odd or a node has fewer than k neighbours, and
    is not decided elsewhere. Object: per k the number of edges and the two nodes of each, or NA for none."""
    flat, i, good, open_ = [one(x) for x in lines], 0, [], False
    adj = g.simple_adj()
    for k in (1, 2):
        if i >= len(flat):
            raise ObjectError("the lines are not two lists, each its number of edges and their ends")
        if flat[i] != flat[i]:
            i += 1
            good.append(1.0)
            open_ = open_ or not (g.n * k % 2 or any(len(x) < k for x in adj.values()))
            continue
        m = 2 * _count(flat[i])
        pairs = _pairs_of(g, flat[i + 1:i + 1 + m]) if i + 1 + m <= len(flat) else None
        i += 1 + m
        meet = [0] * g.n
        for v in [v for e in pairs or [] for v in e]:
            meet[v] += 1
        good.append(b(pairs is not None and all(x == k for x in meet)))
    if i != len(flat):
        raise ObjectError("the lines are not two lists, each its number of edges and their ends")
    if open_ and all(good):
        raise NotDecided("that no k-factor exists was not established")
    return good


@check("bisection_no_worse")
def _bisection(g, params, lines):
    """[the labels put n // 2 nodes, or the rest, in each of two groups; no more weight lies between the groups than
    between the nodes 0 .. n // 2 - 1 and the rest, the halves the search starts from]: Kernighan and Lin (1970)
    exchange nodes one for one, and keep only exchanges that lower the weight between the halves. Of parallel
    edges the last counts. Object: per node its label."""
    lab = labels(g, [one(x) for x in lines])
    if lab is None:
        raise ObjectError("not a label for every node")
    sizes = sorted(lab.count(x) for x in set(lab))
    last = {(min(a, c), max(a, c)): w for a, c, w in g.edges if a != c}
    cut = lambda side: sum((written(w) for (a, c), w in last.items() if side[a] != side[c]), Fraction(0))  # noqa: E731
    return [b(sizes == sorted((g.n // 2, g.n - g.n // 2))), b(cut(lab) <= cut([v < g.n // 2 for v in range(g.n)]))]


@check("tournament_path_valid")
def _tournament_path(g, params, lines):
    """[every node stands once; where the graph is a tournament (one arc between any two nodes) each node has an arc
    to the next]: a Hamiltonian path, which every tournament has (Redei 1934). Elsewhere the order proves
    nothing more. Object: the nodes in order."""
    order = [one(x) for x in lines]
    path = node_set(g, order)
    arcs = {(a, c) for a, c, _w in g.edges if a != c}
    whole = path is not None and len(path) == g.n
    tournament = all(((a, c) in arcs) != ((c, a) in arcs) for a in range(g.n) for c in range(a))
    return [b(whole), b(whole and (not tournament or all((int(a), int(c)) in arcs for a, c in zip(order, order[1:]))))]


@check("random_answers_valid")
def _random_answers(g, params, lines):
    """[the first set is independent and no node can be added; the count of closed pairs is one that 200 draws can
    give (closed_pairs); the diameter found is no more than the diameter and no less than half of it, NA where the graph is
    not connected; the first cut has the stated number of edges; so has the second, and moving no single node
    enlarges it]. Object: the size and the nodes of the independent set, the count, the diameter, then twice the
    number of edges cut, the size of one side and its nodes. The simple undirected graph."""
    flat, adj, i = [one(x) for x in lines], g.simple_adj(), 0

    def take(k):
        nonlocal i
        i += k
        if i > len(flat):
            raise ObjectError("the lines end inside a set")
        return flat[i - k:i]

    s = node_set(g, take(_count(take(1)[0])))
    closed, far = take(2)
    cuts = []
    for _ in range(2):
        size, m = take(2)
        side = node_set(g, take(_count(m)))
        cuts.append((side, side is not None and size == sum(w not in side for v in side for w in adj[v])))
    if i != len(flat):
        raise ObjectError(f"{len(flat) - i} values after the last set")
    reach = [_distances({v: dict.fromkeys(x, 1) for v, x in adj.items()}, v) for v in range(g.n)]
    if g.n and all(len(r) == g.n for r in reach):
        wide = max(max(r.values()) for r in reach)
        found = far == far and wide <= 2 * far and far <= wide
    else:
        found = far != far
    last = cuts[1][0]
    settled = last is not None and all(2 * sum((w in last) != (v in last) for w in adj[v]) >= len(adj[v]) for v in adj)
    return [b(independent(adj, s) and all(v in s or adj[v] & s for v in adj)),
            b(closed_pairs(adj, closed)), b(found), b(cuts[0][1]),
            b(cuts[1][1] and settled)]


# What a tool answers under a convention of its own (runner/tool_rules.py): name -> (rel, abs) within which its value is
# the rule's. The tool's own rounding: that of an entry's comparison but for centiserve's matrix exponential.
TOOL_RULES = {"barrat_igraph": (1e-12, 1e-14), "barrat_pyigraph": (1e-12, 1e-14), "disparity_networkit": (1e-12, 1e-14),
              "betweenness_tnet": (1e-9, 1e-9), "communicability_centiserve": (1e-8, 1e-10), "periphery_networkx": (0.0, 0.0)}


def _by_rule(name):
    """[each number is the one the rule gives, NaN where it gives none]. Object: the tool's plain answer."""
    def held(g, params, lines):
        due, (rel, abs_) = getattr(tool_rules, name)(g), TOOL_RULES[name]
        if due is None:
            raise NotDecided(f"{name} is not worked out on this network")
        got = [one(x) for x in lines]
        if len(got) != len(due):
            raise ObjectError(f"{len(got)} numbers where the rule gives {len(due)}")
        fits = [(x != x) == (y != y) and (x != x or x == y or abs(x - y) <= abs_ + rel * max(abs(x), abs(y)) < math.inf)      # an infinity is itself alone
                for x, y in zip(got, due)]
        if not all(fits) and all(ok or isinstance(y, tool_rules.Rounded) and y.may(x) for ok, x, y in zip(fits, got, due)):
            raise NotDecided(f"{name}: what is left where the weights of a node cancel in doubles hangs on the order of the sum")
        return [b(ok) for ok in fits]
    return held


for _name in TOOL_RULES:
    check(_name)(_by_rule(_name))


@check("eigenvector_weighted_igraph")
def _eigenvector_weighted_igraph(g, params, lines):
    """[the answer is one that the tool documents, or the 0 of findings F104 and F113 where they are due]. Object: the tool's plain answer."""
    wrong = tool_rules.eigenvector_weighted_igraph(g, [one(x) for x in lines])
    if wrong is None:
        raise NotDecided("whether this is a vector of the leading eigenvalue is not decided within the rounding of the solver")
    return [b(not wrong)]


def grows(g, edges):
    """Whether growing paths gives these edges (their positions in the input): from a node, along the heaviest edge
    to a node not yet met, taking the edges for two matchings in turn, until none is left; then from the next
    node; the heavier matching at the end (Drake and Hougardy 2003). Tried with the nodes in index order from
    each node, with the first or the last of equal edges, and with each path's first edge put where the path before
    it ended or always in the first matching."""
    near = {v: [] for v in range(g.n)}
    for i, (a, c, w) in enumerate(g.edges):
        if a != c and w > 0:
            near[a].append((w, i, c))
            near[c].append((w, i, a))
    want = {i for i in edges if g.edges[i][2] > 0}
    for sign in (1, -1):
        for v in near:
            near[v].sort(key=lambda e: (e[0], sign * e[1]))
        for first, anew in product(range(min(g.n, 200)), (False, True)):
            left, two, k = set(range(g.n)), (set(), set()), 0
            for v in [*range(first, g.n), *range(first)]:
                k = 0 if anew else k
                while v in left:
                    left.discard(v)
                    x = next((e for e in reversed(near[v]) if e[2] in left), None)
                    if x is None:
                        break
                    two[k].add(x[1])
                    k, v = 1 - k, x[2]
            weight = [sum(written(g.edges[i][2]) for i in m) for m in two]
            if any(two[i] == want and weight[i] >= weight[1 - i] for i in (0, 1)):
                return True
    return False


def closure(g):
    """The shortest-path distances of the weighted graph (the lightest of parallel edges, loops dropped; the
    weights as they are written, in decimals) in whole numbers and the factor that made them so (optima.whole),
    or None where a pair has no path."""
    if "closure" not in g.found:
        near = {v: {} for v in range(g.n)}
        for a, c, w in g.edges:
            if a != c:
                near[a][c] = near[c][a] = min(written(w), near[a].get(c, written(w)))
        rows = [_distances(near, s) for s in near]
        g.found["closure"] = (None if any(len(r) < g.n for r in rows)
                              else optima.whole([[r[v] for v in range(g.n)] for r in rows]))
    return g.found["closure"]


def hops(g):
    """closure, every edge of length 1."""
    if "hops" not in g.found:
        rows = [_distances({v: dict.fromkeys(s, Fraction(1)) for v, s in g.simple_adj().items()}, s) for s in range(g.n)]
        g.found["hops"] = (None if any(len(r) < g.n for r in rows)
                           else optima.whole([[r[v] for v in range(g.n)] for r in rows]))
    return g.found["hops"]


def _stated_tours(g, lines, k):
    """For each of k answered tours, each its length and then its nodes: the nodes without the last, where it is node
    0, every other node once and node 0 again, with its true length to a relative 1e-9; else None."""
    flat = [one(x) for x in lines]
    if len(flat) != k * (g.n + 2):
        raise ObjectError(f"{k} tours are due, each its length and {g.n + 1} nodes")
    out, known = [], closure(g)
    for i in range(k):
        stated, *tour = flat[i * (g.n + 2):(i + 1) * (g.n + 2)]
        tour = [node(g, x) for x in tour]
        good = (known is not None and math.isfinite(stated) and None not in tour and tour[0] == tour[-1] == 0
                and sorted(tour[:-1]) == list(range(g.n)))
        if good:
            d, unit = known
            total = Fraction(optima.length_of(d, tour[:-1]), unit)
            good = abs(Fraction(stated) - total) <= Fraction(1, 10**9) * total
        out.append(tour[:-1] if good else None)
    return out


def shortest_known(g, d, name="closure"):
    """The length of a shortest tour that the runner has: the shortest there is up to 12 nodes, else the
    shortest its local search finds."""
    if ("tour", name) not in g.found:
        g.found["tour", name] = (optima.exact_tour_length(d) if g.n <= 12
                                 else optima.length_of(d, optima.short_tour(d, SEARCH_STEPS // 2)))
    return g.found["tour", name]


@check("closed_tour")
def _closed_tour(g, params, lines):
    """[1] when the answer is a closed tour with its true length, and no shorter one is known: node 0,
    every other node once, node 0 again, the length the sum of the shortest-path distances between
    consecutive nodes. Up to 12 nodes the runner has the length of a shortest tour (Held and Karp 1962),
    beyond them that of a tour of its own (runner/optima.py), which an exact answer cannot exceed; the lengths
    are compared to a relative 1e-9 (no_more), as the stated one is. Object:
    the length, then the n + 1 nodes."""
    tour, = _stated_tours(g, lines, 1)
    if tour is None:
        return [0.0]
    d, _unit = closure(g)
    return [b(no_more(optima.length_of(d, tour), shortest_known(g, d)))]


# Two distances this close, as one part in TIED, may change places in a tool's order: it adds the weights of a path
# in floating point, and the sums of two paths of one length differ in their last digits.
TIED = 10**12


def _greedy_edge(d, tour):
    """Whether taking the pairs by rising length, each that leaves no node with three and closes no cycle, can
    give the tour: every pair outside it has, among the tour's own pairs that are no longer (TIED), two at one of
    its ends or a path between them."""
    n = len(tour)
    if n < 4:
        return True
    parent, degree = list(range(n)), [0] * n

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    own = {frozenset(e) for e in zip(tour, tour[1:] + tour[:1])}
    pairs = sorted((d[a][c] * (TIED + (frozenset((a, c)) not in own)), frozenset((a, c)) not in own, a, c)
                   for a in range(n) for c in range(a))
    for _x, outside, a, c in pairs:                  # the tour's pairs before the others of the same length
        if not outside:
            degree[a] += 1
            degree[c] += 1
            parent[find(a)] = find(c)
        elif degree[a] < 2 and degree[c] < 2 and find(a) != find(c):
            return False
    return True


def _two_optimal(d, tour):
    """Whether no exchange of two of the tour's edges for two others shortens it by more than a relative 1e-9."""
    n, least = len(tour), Fraction(optima.length_of(d, tour), 10**9)
    for i in range(n - 1):
        a, c = tour[i], tour[i + 1]
        for j in range(i + 2, n if i else n - 1):
            x, y = tour[j], tour[(j + 1) % n]
            if d[a][c] + d[x][y] - d[a][x] - d[c][y] > least:
                return False
    return True


def _nearest_neighbour(d, tour):
    """Whether from some node and in one of the two directions each next node of the tour is a nearest one of
    those not yet met (TIED)."""
    n = len(tour)
    for turn in (tour, tour[::-1]):
        for s in range(n):
            line, left = turn[s:] + turn[:s], set(tour)
            for a, c in zip(line, line[1:]):
                left.discard(a)
                if any(d[a][w] * (TIED + 1) < d[a][c] * TIED for w in left):
                    break
            else:
                return True
    return False


@check("five_closed_tours")
def _five_closed_tours(g, params, lines):
    """Per heuristic, in the entry's order, 1 when its tour is closed with its true length (closed_tour) and
    is what the method leaves, whatever its ties: greedy edge: no pair that rising length takes earlier is
    left out without a reason; 2-opt: no exchange of two edges shortens it; annealing: the tour alone;
    nearest neighbour: from some node each step goes to a nearest node not yet met; Christofides (1976): at
    most twice a minimum spanning tree and 3/2 of the shortest tour that is known, which is no shorter than
    the shortest there is. Object: five tours one after the other, each its length and its n + 1 nodes."""
    tours = _stated_tours(g, lines, 5)
    if closure(g) is None:
        return [0.0] * 5
    d, _unit = closure(g)
    least = min([optima.length_of(d, t) for t in tours if t is not None] + [shortest_known(g, d)])
    rules = (_greedy_edge, _two_optimal, lambda d, t: True, _nearest_neighbour, lambda d, t:
             no_more(optima.length_of(d, t), 2 * optima.tree_length(d)) and no_more(2 * optima.length_of(d, t), 3 * least))
    return [b(t is not None and rule(d, t)) for rule, t in zip(rules, tours)]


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
    the largest is the comparison with the tools' maximum. The slack is the entry's 1e-9, relative to what
    is compared: an edge's own capacity, and at a node the flow that goes through it (with 2^-50 of
    that, and of the capacity at the node, for the rounding of an edge or a node left empty). A loop carries nothing from node to node."""
    if len(lines) != 1 + len(g.edges):
        raise ObjectError(f"expected the value and one flow per edge, {1 + len(g.edges)} lines, not {len(lines)}")
    value, *flow = [one(x) for x in lines]
    k = 2 if params.get("multi") else 1
    sources, sinks = list(range(k)), list(range(g.n - k, g.n))
    net, through, room = [0.0] * g.n, [0.0] * g.n, [0.0] * g.n
    if not all(math.isfinite(f) for f in flow) or not math.isfinite(value):
        return [math.nan, 0.0]
    for (a, c, cap), f in zip(g.edges, flow):
        net[a] += f
        net[c] -= f
        if a != c:
            room[a] += abs(cap)
            room[c] += abs(cap)
            through[a] += abs(f)
            through[c] += abs(f)

    def slack(nodes):
        return sum(1e-9 * through[v] + 2.0 ** -50 * room[v] for v in nodes)
    within = all((0.0 if g.directed else -cap) - x <= f <= cap + x for (a, c, cap), f in zip(g.edges, flow)
                 for x in [1e-9 * cap + 2.0 ** -50 * max(through[a], through[c], abs(f))])
    sent = sum(net[v] for v in sources)
    kept = all(abs(net[v]) <= slack([v]) for v in range(k, g.n - k))
    return [sent, b(within and kept and abs(sent + sum(net[v] for v in sinks)) <= slack(sources + sinks)
                    and abs(sent - value) <= slack(sources))]


def _simple_arcs(g):
    arcs = {(a, c) for a, c, _w in g.edges if a != c}
    return arcs if g.directed else arcs | {(c, a) for a, c in arcs}


# What a run may leave ungained when it stops: NetworkX's Louvain ends at a gain of 1e-7 or less.
LOUVAIN_STOPS = 1e-6


@check("louvain_partition")
def _louvain_partition(g, params, lines):
    """[the groups are a partition of the nodes; its modularity is at least that of the singletons and no
    two groups, joined, have a larger one]. The Louvain method starts from the singletons, moves a node
    only for a gain and stops when no group, taken as a node, gains by moving into another (Blondel et al.
    2008), up to a gain of 1e-6 (LOUVAIN_STOPS). Modularity of the simple graph at resolution 1, of a
    digraph Leicht and Newman's (2008). Without edges modularity is 0 / 0 (NA) and no node ever moves: the
    groups are the singletons. Object: a line per group, its nodes."""
    parts = _parts(g, [group(ln) for ln in lines])
    arcs = _simple_arcs(g)
    if not arcs:
        return [b(parts is not None and all(len(p) == 1 for p in parts)), cells.NA]
    if parts is None:
        return [0.0, 0.0]
    q, lab = optima.Pairs(g.n, arcs), _labels_of(parts)
    return [1.0, b(q.total(lab) >= 0 and all(x <= LOUVAIN_STOPS * q.scale() for x in q.merge_gains(lab).values()))]


def _labels_of(parts):
    lab = {v: i for i, p in enumerate(parts) for v in p}
    return [lab[v] for v in range(len(lab))]


@check("two_connected_partitions")
def _two_connected_partitions(g, params, lines):
    """Per quality function (0 the constant Potts model at resolution 1, 1 modularity): [the groups are a
    partition of the nodes; each group's induced subgraph is connected, directions ignored, the quality is
    at least that of the singletons and no two groups, joined, have a larger one]: Leiden starts from the
    singletons, its refinement merges a node only into a group it is joined to, and no merger improves
    its result (Traag, Waltman and van Eck 2019). On the simple graph the singletons have the largest Potts
    quality at resolution 1, 0, and so has any partition into cliques. Object: a line per group, 0 or 1
    for the quality function and then its nodes."""
    rows = [group(ln) for ln in lines]
    if any(not r or r[0] not in (0.0, 1.0) for r in rows):
        raise ObjectError("a line per group is due, 0 or 1 and then its nodes")
    adj, out, arcs = g.simple_adj(), [], _simple_arcs(g)
    for which in (0.0, 1.0):
        parts = _parts(g, [r[1:] for r in rows if r[0] == which])
        good = parts is not None and all(connected(adj, p) for p in parts)
        if good and arcs:
            q, lab = optima.Pairs(g.n, arcs, potts=1 if which == 0.0 else None), _labels_of(parts)
            good = q.total(lab) >= 0 and all(x <= LOUVAIN_STOPS * q.scale() for x in q.merge_gains(lab).values())
        elif good:
            good = all(len(p) == 1 for p in parts)
        out += [b(parts is not None), b(good)]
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
    lab = labels(g, [one(ln) for ln in lines])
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
    itself, so no colouring of a graph with one is proper. Object: one line per node, its colour (any whole numbers)."""
    col = _colours(g, [x for ln in lines for x in group(ln)])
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
            once = once and math.isfinite(ln[2]) and (e, ln[2]) not in copies
            copies.add((e, ln[2]))
        steps.append((u, v))
    once = once and not any(left.values())
    chain = all(x[1] == y[0] for x, y in zip(steps, steps[1:]))
    return [b(once), b(chain), b(not steps or steps[0][0] == 0 == steps[-1][1])]


# Work after which the search over tied removals stops undecided: nodes times edges, summed over the
# edge sets it looks at (about ten seconds).
GN_WORK = 6_000_000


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
    for. Raises NotDecided after GN_WORK."""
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
            raise NotDecided(f"{len(seen)} edge sets")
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
    except NotDecided:
        return None
    return found


@check("girvan_newman")
def _girvan_newman(g, params, lines):
    """[a lawful division] of the candidate's partitions of the simple undirected graph: the first
    `level` partitions, or the first with at least `k` components. Every partition that some choice
    among tied edges reaches is right. Before the search: a level has one group more than the one before
    it, each group is connected and inside one of the level before.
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
    # one edge less makes one group more at most: how many groups each partition has is known before any search
    parts = pieces(adj)
    due = ([min(max(params["k"], len(parts)), g.n)] if params.get("k") is not None else
           [len(parts) + i + 1 for i in range(min(params["level"], g.n - len(parts)))])
    above = [parts] + want
    if g.n and ([len(p) for p in want] != due or any(not any(c <= a for a in up) for up, p in zip(above, above[1:]) for c in p)
                or not all(connected(adj, sorted(c)) for p in want for c in p)):
        return [0.0]
    try:
        return [b(any(out == tuple(want) for out in
                      divisions(adj, params.get("level"), params.get("k"), tuple(want) or None)))]
    except NotDecided as exc:
        raise NotDecided(f"{exc} of tied removals tried, and more are left") from None


@check("biconnected_components")
def _biconnected(g, params, lines):
    """Per edge (u, v), u < v, of the simple graph in increasing order, the number of the group of edges
    it is in, the groups numbered as they are met: the candidate's biconnected components as sets, its
    order of the groups and of the ends of an edge left out. An edge in no group or in two, or a code
    that is no edge, is -1. A loop is no edge of the simple graph and no cycle through two nodes: the code
    of a loop the network has is passed over (NetworkX lists it with the edges of the group its search
    reached the node in, and leaves it out at the node the search starts from; igraph is given none).
    Object: one line per component, its edges as codes u n + v."""
    adj, where = g.simple_adj(), {}
    own = {a for a, c, _w in g.edges if a == c}
    bad = False
    for i, ln in enumerate(lines):
        bad = bad or not group(ln)
        for x in group(ln):
            code = index(x, g.n * g.n)
            u, v = divmod(code, g.n) if code is not None else (0, 0)
            if code is not None and u == v and u in own:
                continue
            if v not in adj.get(u, ()):
                bad = True
                continue
            e = (min(u, v), max(u, v))
            where[e] = -1 if e in where else i
    number, out = {}, []
    for e in sorted((u, v) for u in adj for v in adj[u] if u < v):
        i = where.get(e, -1)
        out.append(-1.0 if i < 0 or bad else float(number.setdefault(i, len(number))))
    return out if out or not lines else [-1.0]       # a component of a graph without edges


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
    if not all(abs(x) <= 1e100 for p in y for x in p):      # no distance is near it, and its square is a number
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
    return b(math.isfinite(value) and abs(value - due) <= 1e-9 * max(1.0, abs(due)) < math.inf)


def value_and_labels(g, lines):
    if len(lines) != g.n + 1 or any(isinstance(x, tuple) for x in lines):
        raise ObjectError(f"the value and then a label per node are due ({g.n + 1} lines), {len(lines)} given")
    lab = labels(g, lines[1:])
    if lab is None:
        raise ObjectError("a label is not a finite number")
    return float(lines[0]), lab


def walk_flow(g):
    """The flow of the random walk that the map equation codes (codelength_of_partition)."""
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
    return flow


@check("codelength_of_partition")
def _codelength_of_partition(g, params, lines):
    """[the stated codelength is that of the stated partition]: the two-level map equation of Rosvall
    and Bergstrom (2008), computed from the paper's formula (runner/layers.py). Undirected: visit rates
    in proportion to the degree, no teleportation, self-links left out. Directed: teleportation 0.15 to
    nodes, recorded, self-links kept. Weights are not read; parallel edges add up.
    Object: the codelength in bits, then one label per node."""
    value, lab = value_and_labels(g, lines)
    flow = walk_flow(g)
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

# ------------------------------------------------------------------ planar graphs

def absent(lines):
    """Whether the answer is that there is no such object: one line, NA."""
    return len(lines) == 1 and len(group(lines[0])) == 1 and cells.is_na(group(lines[0])[0])


def _pairs(g):
    return planarity.simple_pairs([e[0] for e in g.edges], [e[1] for e in g.edges])


def _is_planar(g, apex=False):
    """Whether the simple graph is planar; with `apex`, outerplanar: planar with one more node tied to every node
    (Chartrand and Harary 1967)."""
    key = "outerplanar" if apex else "planar"
    if key not in g.found:
        g.found[key] = planarity.planar(g.n + apex, _pairs(g) + [(v, g.n) for v in range(g.n) if apex])
    if g.found[key] is None:
        raise NotDecided(f"whether the graph is {key}: the test was cut short")
    return g.found[key]


def _none(there_is_none, k):
    """The checks of the answer NA: NA where there is no such object, so that it meets a reference that says the same;
    k zeros where there is one."""
    return [cells.NA] if there_is_none else [0.0] * k


def _rings(lines, n, read):
    """Per node its list, each written as its length and then its values: `read` of every value."""
    return [[read(x) for x in row] for row in _counted(lines, n)]


@check("planar_rotation")
def _planar_rotation(g, params, lines):
    """[every node lists its neighbours once, and the faces the rotations trace meet Euler's formula, n - m + f = c + c',
    c components and c' of them with an edge] of an embedding of the simple graph; or the answer is NA and the
    graph is not planar. Object: per node its number of neighbours, then the neighbours in cyclic order; or NA."""
    if absent(lines):
        return _none(not _is_planar(g), 1)
    return [b(planarity.check_simple_embedding(g.n, _pairs(g), _rings(lines, g.n, lambda x: node(g, x))))]


@check("planar_darts")
def _planar_darts(g, params, lines):
    """[every end of an edge once, at its node; Euler's formula, loops and parallel edges counted; one face of length one
    per loop, two for a loop that is all its node has] of an embedding of the graph as it is written; or NA and the
    graph is not planar. Object: per node its number of edge ends, then the ends in cyclic order, 2 e for the source
    of input edge e and 2 e + 1 for its target; or NA."""
    if absent(lines):
        return _none(not _is_planar(g), 3)
    rows = _rings(lines, g.n, lambda x: index(x, 2 * len(g.edges)))
    if any(None in r for r in rows):
        return [0.0, 0.0, 0.0]
    return [float(x) for x in planarity.check_dart_embedding(g.n, [e[0] for e in g.edges], [e[1] for e in g.edges], rows)]


def _edge_lines(g, lines):
    """The node pairs of an answer of one edge per line, None for a pair that is none; and whether each is an edge of
    the simple graph, no edge twice."""
    if any(len(group(ln)) != 2 for ln in lines):
        raise ObjectError("a line of two nodes per edge is due")
    got = [tuple(node(g, x) for x in group(ln)) for ln in lines]
    if any(None in e for e in got):
        return None, False
    return got, bool(planarity.distinct_input_edges(_pairs(g), got))


@check("kuratowski_subdivision")
def _kuratowski_subdivision(g, params, lines):
    """[the edges are a subdivision of K5 or K3,3 and nothing beside it, of the kind stated where one is; they are
    distinct edges of the graph] (Kuratowski 1930); or NA and the graph is planar. Object: a line of one
    number, 5 or 33, for the kind (it may be left out), then one line per edge, its two nodes; or NA."""
    if absent(lines):
        return _none(_is_planar(g), 2)
    stated = one(lines[0]) if lines and len(group(lines[0])) == 1 else None
    edges, held = _edge_lines(g, lines[stated is not None:])
    kind = planarity.certificate_kind(edges) if edges else 0
    return [b(kind and stated in (None, kind)), b(held and edges)]


@check("kuratowski_in_the_graph")
def _kuratowski_in_the_graph(g, params, lines):
    """[distinct edges of the graph that are a subdivision of K5 or K3,3 and nothing beside it]; or NA and the graph is
    planar. Object: one line per edge, its two nodes; or NA."""
    if absent(lines):
        return _none(_is_planar(g), 1)
    edges, held = _edge_lines(g, lines)
    return [b(held and edges and planarity.certificate_kind(edges))]


@check("nonplanar_part")
def _nonplanar_part(g, params, lines):
    """[distinct edges of the graph; they are not planar, so that a subdivision of K5 or K3,3 is among them]; or NA and
    the graph is planar. Object: one line per edge, its two nodes; or NA."""
    if absent(lines):
        return _none(_is_planar(g), 2)
    edges, held = _edge_lines(g, lines)
    if not edges:
        return [0.0, 0.0]
    flat = planarity.planar(g.n, edges)
    if flat is None:
        raise NotDecided("whether the edges are planar: the test was cut short")
    return [b(held), b(not flat)]


@check("outerplanar_obstacle")
def _outerplanar_obstacle(g, params, lines):
    """[distinct edges of the graph that are a subdivision of K4 or K2,3 and nothing beside it] (Chartrand and Harary 1967);
    or NA and the graph is outerplanar. Object: one line per edge, its two nodes; or NA."""
    if absent(lines):
        return _none(_is_planar(g, apex=True), 1)
    edges, held = _edge_lines(g, lines)
    return [b(held and edges and planarity.outer_certificate_kind(edges))]


@check("planar_drawing")
def _planar_drawing(g, params, lines):
    """[whole coordinates within the (2 n - 4) by (n - 2) grid; no two nodes at one place; no two edges cross or overlap
    and no node lies on another's edge; the stated rotations are an embedding of the graph and are those of the
    drawing, or all its component's turned over] of a straight-line drawing (de Fraysseix, Pach and Pollack
    1990); or NA and the graph is not planar. Object: a line per node, x, y and then its neighbours in cyclic order; or NA."""
    if absent(lines):
        return _none(not _is_planar(g), 4)
    rows = [group(ln) for ln in lines]
    if len(rows) != g.n or any(len(r) < 2 for r in rows):
        raise ObjectError(f"{g.n} lines are due, each x, y and the neighbours of a node")
    if any(not math.isfinite(x) or x != int(x) for r in rows for x in r[:2]):
        return [0.0] * 4
    pairs, rings = _pairs(g), [[node(g, x) for x in r[2:]] for r in rows]
    turned = planarity.check_simple_embedding(g.n, pairs, rings)
    inside, apart, clear, _ = got = planarity.check_drawing(g.n, [(int(x), int(y)) for x, y, *_r in rows], pairs,
                                                            rings if turned else [[]] * g.n)
    return [float(inside), float(apart), float(clear), b(turned and got[3])]


# ------------------------------------------------------------------ decompositions, walks, cycles, spanners

@check("asteroidal_triple_found")
def _asteroidal_found(g, params, lines):
    """As asteroidal_triple_valid, but the answer NA gives NA where the graph has no such triple. Object: three nodes, or NA."""
    got = _asteroidal(g, params, lines)
    return _none(got == [1.0], 1) if absent(lines) else got


def _connected_bags(bags, links):
    """The links make no cycle, and the bags of each node hang together."""
    return acyclic(len(bags), links, False) and all(
        sum(v in bags[i] and v in bags[j] for i, j in links) == sum(v in x for x in bags) - 1 for v in set().union(*bags))


def _all_inside(g, bags):
    """Every node, and both ends of every edge, are in a bag."""
    adj = g.simple_adj()
    return (set().union(*bags) if bags else set()) == set(adj) and all(any({a, c} <= x for x in bags) for a in adj for c in adj[a])


@check("tree_decomposition")
def _tree_decomposition_parts(g, params, lines):
    """[every node and both ends of every edge in a bag; the links make no cycle and the bags of each node hang together;
    the stated width is the largest bag less one] of a tree decomposition (Robertson and Seymour 1986), a forest
    where the graph is in several parts. Object: a line with the width, a line per bag, its nodes, then a
    line (-1, i, j) per tree edge, i and j the places of two bags among the bags, from 0."""
    if not lines or len(group(lines[0])) != 1:
        raise ObjectError("the first line is the width")
    got = _bags_and_links(lines[1:], 0)
    bags = [node_set(g, r) for r in got[0]] if got is not None else [None]
    if None in bags:
        return [0.0, 0.0, 0.0]
    return [b(_all_inside(g, bags)), b(_connected_bags(bags, got[1])),
            b(group(lines[0])[0] == max(map(len, bags), default=0) - 1)]


@check("junction_tree")
def _junction_tree_parts(g, params, lines):
    """[every node and both ends of every edge in a clique, and no clique inside another; every separator joins two cliques
    or more and is what any two of them share; the links make no cycle and the sets of each node hang together]
    (Lauritzen and Spiegelhalter 1988). Object: a line per set, 0 for a clique or 1 for a separator and then its
    nodes, then a line (-1, i, j) per link, i and j the places of two sets among the sets, from 0."""
    got = _bags_and_links(lines, 1)
    if got is None:
        return [0.0, 0.0, 0.0]
    kind, sets = [r[0] for r in got[0]], [node_set(g, r[1:]) for r in got[0]]
    if None in sets or not set(kind) <= {0.0, 1.0}:
        return [0.0, 0.0, 0.0]
    cliques, ends = [x for x, k in zip(sets, kind) if k == 0], {i: [] for i, k in enumerate(kind) if k == 1}
    paired = True
    for i, j in got[1]:
        sep, other = (i, j) if kind[i] == 1 else (j, i)
        paired &= kind[sep] == 1 and kind[other] == 0
        if paired:
            ends[sep].append(other)
    nested = any(i != j and x <= y for i, x in enumerate(cliques) for j, y in enumerate(cliques))
    return [b(_all_inside(g, cliques) and not nested),
            b(paired and all(len(at) > 1 and all(sets[i] == sets[x] & sets[y] for x, y in combinations(at, 2))
                             for i, at in ends.items())),
            b(_connected_bags(sets, got[1]))]


def _chordal(adj):
    """Whether every cycle of four nodes or more has a chord. The nodes are met by maximum cardinality search, each time one with
    most neighbours met before; the graph is chordal exactly when the neighbours each node had then are pairwise adjacent, for
    which it is enough that all are adjacent to the one of them met last, or are it. runner/tests/test_delivered_objects.py holds the
    check to every set of added pairs on small networks."""
    met, count = {}, dict.fromkeys(adj, 0)
    while count:
        v = max(count, key=count.get)
        del count[v]
        before = [w for w in adj[v] if w in met]
        if before:
            last = max(before, key=met.get)
            if not set(before) - {last} <= adj[last]:
                return False
        met[v] = len(met)
        for w in adj[v]:
            if w in count:
                count[w] += 1
    return True


@check("minimal_fill")
def _minimal_fill(g, params, lines):
    """[the graph with the stated pairs added is chordal; the pairs are distinct, no edges of the graph, and none of them can be
    left out] of a minimal triangulation. A chordal graph loses the edge a, c and stays chordal exactly when the nodes adjacent to
    both are pairwise adjacent; and a triangulation that loses none of its added edges alone loses no set of them either
    (Rose, Tarjan and Lueker 1976). Object: the number of added pairs, then a line per pair, its two nodes."""
    if not lines or len(group(lines[0])) != 1 or any(len(group(ln)) != 2 for ln in lines[1:]):
        raise ObjectError("the number of added pairs is due, then two nodes per line")
    adj = g.simple_adj()
    ends = [[node(g, x) for x in group(ln)] for ln in lines[1:]]
    if any(None in e for e in ends):
        return [0.0, 0.0]
    pairs = {(min(e), max(e)) for e in ends}
    new = group(lines[0])[0] == len(ends) == len(pairs) and all(a != c and c not in adj[a] for a, c in pairs)
    for a, c in pairs:
        if a != c:
            adj[a].add(c)
            adj[c].add(a)

    def needed(a, c):
        both = adj[a] & adj[c]
        return any(not both - {v} <= adj[v] for v in both)
    whole = _chordal(adj)
    return [b(whole), b(whole and new and all(needed(a, c) for a, c in pairs))]


def _walks(g, lines):
    """Three walks, each its number of nodes and then the nodes."""
    return _rings(lines, 3, lambda x: node(g, x))


@check("walks_that_meet_every_node")
def _three_walks(g, params, lines):
    """For each of three walks, 1 when consecutive nodes are tied and every node is met, and the first two end where they
    start; or NA, and the graph is in several parts or has fewer than two nodes. Object: per walk its number of
    nodes, then the nodes; or NA."""
    adj = g.simple_adj()
    if absent(lines):
        return _none(g.n < 2 or len(pieces(adj)) > 1, 3)
    if g.n < 2:
        return [0.0, 0.0, 0.0]
    return [b(set(w) == set(range(g.n)) and all(c in adj[a] for a, c in zip(w, w[1:])) and (k == 2 or w[0] == w[-1]))
            for k, w in enumerate(_walks(g, lines))]


def cycle_ratio_pattern(g, params):
    """[(cost, time)] of the edges in input order: the pattern of the cycle ratio entries (harness/manifest/cycle_ratio.yaml),
    whole numbers; the costs negated where the greatest ratio is asked for."""
    sign = -1 if params.get("extreme") == "maximum" else 1
    return [(sign * ((7 * e + 3) % 11 - 3), 1 + e % 3 if params.get("times") == "pattern" else 1) for e in range(len(g.edges))]


def _below_zero(g, weigh):
    """Whether a cycle has a total below zero (Bellman and Ford), in whole numbers."""
    dist = [0] * g.n
    for _ in range(g.n + 1):
        moved = False
        for (a, c, _w), x in zip(g.edges, weigh):
            if dist[a] + x < dist[c]:
                dist[c], moved = dist[a] + x, True
        if not moved:
            return False
    return True


@check("best_cycle")
def _best_cycle(g, params, lines):
    """[1] when the edges, in their order, are a cycle of the digraph that meets no node twice, its cost over its time is
    the stated ratio, and no cycle has a better one (none has a total below zero of cost less ratio times time: Lawler
    1967; exact); or the answer is NA and the digraph has no cycle. Costs and times: cycle_ratio_pattern. Object: the
    ratio, then the input positions of the cycle's edges, one number per line; or NA."""
    if absent(lines):
        return [b(acyclic(g.n, [(a, c) for a, c, _w in g.edges], True))]
    if len(lines) < 2:
        raise ObjectError("the ratio and at least one edge are due")
    stated, *at = [one(x) for x in lines]
    at = [index(x, len(g.edges)) for x in at]
    if None in at or not math.isfinite(stated):
        return [0.0]
    ends = [g.edges[i][:2] for i in at]
    if any(x[1] != y[0] for x, y in zip(ends, ends[1:] + ends[:1])) or len({x[0] for x in ends}) != len(ends):
        return [0.0]
    pattern = cycle_ratio_pattern(g, params)
    cost, time = sum(pattern[i][0] for i in at), sum(pattern[i][1] for i in at)
    due = Fraction(-cost if params.get("extreme") == "maximum" else cost, time)
    return [b(abs(Fraction(stated) - due) <= Fraction(1, 10**8) and not _below_zero(g, [c * time - cost * t for c, t in pattern]))]


@check("spanner")
def _spanner(g, params, lines):
    """[1] when the lines are distinct edges of the simple graph and, along them, the ends of every edge of the graph are no
    further apart than `stretch` times its weight (Peleg and Schaeffer 1989), to a relative 1e-9. A pair joined more than
    once has its least weight. A loop of the network may stay in it, once: it is an edge and changes no distance. Object: one
    line per edge, its two nodes."""
    edges, held = _edge_lines(g, [ln for ln in lines if not _loop_of(g, ln)])
    loops = [node(g, group(ln)[0]) for ln in lines if _loop_of(g, ln)]
    return [b(held and len(set(loops)) == len(loops) and _stretch_held(g, params, edges))]


def _loop_of(g, line) -> bool:
    """Whether the line is a loop that the network has."""
    pair = group(line)
    return len(pair) == 2 and pair[0] == pair[1] and any(a == c == node(g, pair[0]) for a, c, _w in g.edges)


def _least_weights(g):
    least = {}
    for a, c, w in g.edges:
        if a != c:
            e = min(a, c), max(a, c)
            least[e] = min(least.get(e, math.inf), w)
    return {e: written(w) for e, w in least.items()}


def _stretch_held(g, params, edges):
    least, near = _least_weights(g), {v: {} for v in range(g.n)}
    if any(w < 0 for w in least.values()):
        raise NotDecided("a negative weight is no length")
    for a, c in edges:
        near[a][c] = near[c][a] = least[min(a, c), max(a, c)]
    far = {}
    for (a, c), w in least.items():
        if c not in near[a]:
            if a not in far:
                far[a] = _distances(near, a)
            if c not in far[a] or not no_more(far[a][c], params.get("stretch", 3) * w):
                return False
    return True


def bmatching_edges(g, weighted):
    """[(input position, ends, weight)] of the edges a b-matching may take: no loop, and none of weight zero or less where
    weights count."""
    return [(i, a, c, w if weighted else 1.0) for i, (a, c, w) in enumerate(g.edges)
            if a != c and not (weighted and w <= 0)]


def heaviest_edges(g, key, edges, least, most, count=None):
    """runner/program.py heaviest of `edges` (ends and weight), kept with the network under `key`."""
    if key not in g.found:
        g.found[key] = program.heaviest(edges, least, most, count)
    if g.found[key] is None:
        raise NotDecided("the best set of edges: the integer program did not end")
    return g.found[key]


def heaviest_bmatching(g, weighted):
    """The largest total weight a b-matching has."""
    return heaviest_edges(g, ("bmatching", bool(weighted)), [e[1:] for e in bmatching_edges(g, weighted)], [0] * g.n,
                          [1 + v % 3 for v in range(g.n)])


@check("three_bmatchings")
def _three_bmatchings(g, params, lines):
    """For each of three b-matchings, 1 when its edges are distinct, no loop, of weight above zero where the network has
    weights (the second and the third), with at most 1 + v % 3 of them at every node v, and: the first has as many
    edges as any; the second weighs as much as any; the third is what taking the edges by falling weight leaves,
    whatever the order of equal ones: every edge left out has an end that is full of edges no lighter. Object: per
    matching its number of edges, then their input positions."""
    out = []
    for k, picks in enumerate(_counted(lines, 3)):
        may = {i: (a, c, w) for i, a, c, w in bmatching_edges(g, g.weighted and k > 0)}
        at = [index(x, len(g.edges)) for x in picks]
        full = {v: [] for v in range(g.n)}
        good = set(at) <= set(may) and len(set(at)) == len(at)
        for i in at if good else ():
            for v in may[i][:2]:
                full[v].append(may[i][2])
        good = good and all(len(x) <= 1 + v % 3 for v, x in full.items())
        if good and k < 2:
            due, have = heaviest_bmatching(g, g.weighted and k > 0), math.fsum(may[i][2] for i in at)
            good = have >= due - 1e-9 * abs(due)
        elif good:
            taken = set(at)
            good = all(any(len(full[v]) == 1 + v % 3 and min(full[v]) >= w for v in (a, c))
                       for i, (a, c, w) in may.items() if i not in taken)
        out.append(b(good))
    return out


def _simple_weights(g, keep=max):
    """[(ends, weight)] of the simple graph, each pair with the weight of its heaviest edge, or of the one `keep` says."""
    kept = {}
    for a, c, w in g.edges:
        if a != c:
            e = (min(a, c), max(a, c))
            kept[e] = keep(kept.get(e, w), w)
    return [(*e, w) for e, w in kept.items()]


def _counted_pairs(g, flat, at):
    """(the pairs, smaller end first, that the count at flat[at] announces, -1 for what is no node; the place after them)."""
    k = _count_of(flat, at)
    ends = [-1 if node(g, x) is None else node(g, x) for x in flat[at + 1:at + 1 + 2 * k]]
    return [(min(e), max(e)) for e in zip(ends[::2], ends[1::2])], at + 1 + 2 * k


def _count_of(flat, at):
    k = flat[at] if at < len(flat) else -1
    if not math.isfinite(k) or k != int(k) or k < 0 or at + 1 + 2 * int(k) > len(flat):
        raise ObjectError("a list of pairs is preceded by how many it holds")
    return int(k)


@check("three_best_matchings")
def _three_best_matchings(g, params, lines):
    """For each of three matchings of the simple graph (a pair weighs what its heaviest edge does, for the third its
    lightest), 1 when its pairs are
    ties of the network with no node in two of them, and: the first weighs as much as any matching; the second as much as
    any of the matchings with the most pairs; the third as little as any of those. Object: per matching its number of
    pairs, then the two nodes of each."""
    flat, at, free, once = [one(x) for x in lines], 0, [0] * g.n, [1] * g.n
    out = []
    for k in range(3):
        edges = _simple_weights(g, min if k == 2 else max)
        weight = {(a, c): w for a, c, w in edges}
        pairs, at = _counted_pairs(g, flat, at)
        met = [v for e in pairs for v in e]
        good = all(e in weight for e in pairs) and len(set(met)) == len(met)
        if good:
            have = math.fsum(weight[e] for e in pairs)
            if k == 0:
                due = heaviest_edges(g, ("matching", "weight"), edges, free, once)
            else:
                size = heaviest_edges(g, ("matching", "size"), [(a, c, 1.0) for a, c, _w in edges], free, once)
                good, sign = len(pairs) == round(size), 1 if k == 1 else -1
                have *= sign
                due = heaviest_edges(g, ("matching", sign), [(a, c, sign * w) for a, c, w in edges], free, once,
                                     round(size)) if good else have
            good = good and have >= due - 1e-9 * abs(due)
        out.append(b(good))
    if at != len(flat):
        raise ObjectError("more numbers than three matchings announce")
    return out


@check("two_factors")
def _two_factors(g, params, lines):
    """For k = 1 and k = 2: 1 when the edges answered are ties of the simple graph, each once, with k of them at every
    node; NA when NA is answered and no set of ties is such a k-factor (a part of the network with an odd number of nodes
    has no 1-factor, the ends of the edges being two each; else by an integer program); 0 otherwise. Object: for each k the number of
    edges, then the two nodes of each, or NA alone."""
    flat, at, ties, out = [one(x) for x in lines], 0, _simple_weights(g), []
    have = {(a, c) for a, c, _w in ties}
    for k in (1, 2):
        if at < len(flat) and cells.is_na(flat[at]):
            at += 1
            part = planarity.components(g.n, [e[:2] for e in ties])
            none = any(k * part.count(c) % 2 for c in set(part)) or \
                heaviest_edges(g, ("factor", k), [(a, c, 1.0) for a, c, _w in ties], [k] * g.n, [k] * g.n) == "none"
            out.append(cells.NA if none else 0.0)
            continue
        pairs, at = _counted_pairs(g, flat, at)
        ends = [v for e in pairs for v in e]
        out.append(b(set(pairs) <= have and len(set(pairs)) == len(pairs) and all(ends.count(v) == k for v in range(g.n))))
    if at != len(flat):
        raise ObjectError("more numbers than two factors announce")
    return out


# ------------------------------------------------------------------ drawn at random

def _binomial_unlikely(k, n, p, under=1e-12):
    """Whether k or something further out, of n draws that each hit with chance p, has a chance below `under`."""
    if p <= 0 or p >= 1:
        return k != (n if p >= 1 else 0)
    each = [math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * math.log(p) + (n - i) * math.log1p(-p))
            for i in range(n + 1)]
    return min(math.fsum(each[:k + 1]), math.fsum(each[k:])) < under


CLUSTERING_DRAWS = 200           # of the average clustering coefficient, as the entry asks


def closed_pairs(adj, closed):
    """Whether `closed` is a count of closed pairs that 200 draws can give, each a random node and two of its neighbours
    (the chance of a count as far out is 1e-12 or more; the mean clustering coefficient is that of one draw)."""
    share = sum((Fraction(sum(len(adj[a] & adj[v]) for a in adj[v]), len(adj[v]) * (len(adj[v]) - 1))
                 for v in adj if len(adj[v]) > 1), Fraction(0)) / max(len(adj), 1)
    k = index(closed, CLUSTERING_DRAWS + 1)
    return k is not None and not _binomial_unlikely(k, CLUSTERING_DRAWS, float(share))


@check("random_approximations")
def _random_approximations(g, params, lines):
    """[the set is independent and no node can join it; the count of closed pairs is one that 200 draws can give, each a
    random node and two of its neighbours (chance below 1e-12 otherwise); the bound is at most the diameter and at
    least half of it, as the distance to the furthest node from any start is, or NA on a network in several parts,
    which has none; the first cut is the number of edges leaving its side; so is the second, and no node changed
    over makes it larger]. Object: the number of nodes of the set and the set, the count of closed pairs, the
    bound, then for each of two cuts its size, the number of nodes on one side and that side."""
    flat, adj, i = [one(x) for x in lines], g.simple_adj(), 0

    def take(k):
        nonlocal i
        if i + k > len(flat):
            raise ObjectError("the answer ends early")
        i += k
        return flat[i - k:i]
    chosen = take(_count(*take(1)))
    closed, bound = take(2)
    cuts = []
    for _ in range(2):
        size = take(1)[0]
        cuts.append((size, take(_count(*take(1)))))
    if i != len(flat):
        raise ObjectError(f"{len(flat) - i} values after the last cut")
    s = node_set(g, chosen)
    out = [b(independent(adj, s) and all(v in s or adj[v] & s for v in adj))]
    out.append(b(closed_pairs(adj, closed)))
    if len(pieces(adj)) > 1:
        out.append(cells.NA if cells.is_na(bound) else 0.0)
    else:
        if "diameter" not in g.found:
            g.found["diameter"] = max(max(_steps(adj, v).values()) for v in adj)
        out.append(b(bound <= g.found["diameter"] <= 2 * bound and bound == int(bound)))
    for k, (size, side) in enumerate(cuts):
        side = node_set(g, side)
        good = side is not None and size == sum(w not in side for v in side for w in adj[v])
        out.append(b(good and (k == 0 or all(2 * sum((w in side) == (v in side) for w in adj[v]) <= len(adj[v]) for v in adj))))
    return out


def _steps(adj, s):
    """{node: number of edges from s}."""
    far, todo = {s: 0}, [s]
    for v in todo:
        for w in adj[v]:
            if w not in far:
                far[w] = far[v] + 1
                todo.append(w)
    return far


# Checks to which "there is none" is an answer of its own: an answer of NA alone (one for each k, for two_factors) is read by them, where elsewhere it is a
# refusal (runner/verify.py settle_rows).
NONE_IS_AN_ANSWER = frozenset({"hamiltonian_path_valid", "planar_rotation", "planar_darts", "kuratowski_subdivision",
                               "kuratowski_in_the_graph", "nonplanar_part", "outerplanar_obstacle", "planar_drawing",
                               "asteroidal_triple_found", "walks_that_meet_every_node", "best_cycle", "two_factors"})


def to_check(spec, ours, undefined=False):
    """Whether the answer `ours` goes to the entry's object check: every one that is an object, and NA where the check
    reads it; `undefined`: the cell has no value by declaration, and there NA is the refusal that is due."""
    return not (ours and all(v != v for v in ours)) or (
        not undefined and spec.get("check") in NONE_IS_AN_ANSWER
        and len(ours) == (2 if spec["check"] == "two_factors" else 1) and all(map(cells.is_na, ours)))


# Checks whose object exists on every graph: a cell the manifest declares undefined lacks a reference there, never
# an answer, so an answer that the check finds wrong is wrong (runner/verify.py settle_rows).
ALWAYS_AN_ANSWER = frozenset({"girvan_newman", "degree_realization_valid"})
# Checks that do not read the network, only the entry's own cases: an answer that is right is right beside any network, and needs no pin
# where the manifest keeps the reference on one network alone.
READS_NO_NETWORK = frozenset({"degree_realization_valid"})
FREE_NUMBERS = 100_000           # an answer up to this length is read whatever it should be: that takes no time
READ_NUMBERS = 20_000_000        # and none beyond this one, right or not


def most_numbers(graph, check=""):
    """No right object of the graph has more numbers. The longest are a cycle basis, at most m - n + c cycles
    of n nodes, a tree decomposition, n bags of n nodes, and 55 trees of n - 1 edges; and every maximal
    clique twice, of which there are at most 3^(n/3) (Moon and Moser 1965), each of at most n nodes. The
    fixed cases of degree_realization_valid read no graph."""
    if graph is None:
        return FREE_NUMBERS
    n = graph.n + 1
    if check == "maximal_cliques_twice":
        return max(FREE_NUMBERS, 2 + 2 * n * math.ceil(3 ** (min(n, 300) / 3)))      # 3^100: no answer is as long
    return max(FREE_NUMBERS, 8 * n * (n + len(graph.edges)), 64 * n)


def evaluate(spec, graph, params, flat):
    """The check lines of the candidate's object (`flat`, its answer as the judge receives it) for
    the entry's `object` declaration `spec`. Raises ObjectError when the object cannot be read,
    TooLarge when it is longer than any can be, and NotDecided when the check stops undecided."""
    fn = CHECKS.get((spec or {}).get("check"))
    if fn is None:
        raise ObjectError(f"no object check {spec!r}")
    most = most_numbers(graph, spec["check"])
    if len(flat) > most:
        raise TooLarge(f"answer too large, {len(flat)} numbers where no right one has more than {most}")
    if len(flat) > READ_NUMBERS:
        raise NotDecided(f"an answer of {len(flat)} numbers, more than the {READ_NUMBERS} the runner reads")
    return fn(graph, params or {}, lines_of(flat))


def judged(spec, graph, params, flat):
    """(check lines, "" or why the object is valid and no more): evaluate, and what the passed checks
    prove (runner/standing.py)."""
    from runner import standing
    checks = evaluate(spec, graph, params, flat)
    return checks, standing.of(spec, graph, params, lines_of(flat), checks)


def _trees_told(g, params, lines, checks):
    if checks[0] == 0.0:
        return ""
    weighted = bool(params.get("weighted"))
    if checks[1] == 1.0:
        laws = tree_laws(g, weighted)
        return laws[0][0].says(TREES_DRAWN) if laws else ""
    trees = [sorted(group(ln)) for ln in lines]
    if trees[TREES_DRAWN:] != trees[:TREES_AGAIN]:
        return "the trees drawn again with the first five seeds are not the first five"
    return off_the_law(g, weighted, [[int(x) for x in t] for t in trees[:TREES_DRAWN]]) or "too few different trees, or one of them too often"


def _passed(checks):
    return all(x == 1.0 for ln in checks for x in group(ln))


def _removal_told(g, params, lines, checks):
    if not _passed(checks) or not lines:
        return ""
    t, s = len(group(lines[0])), max((len(group(ln)) for ln in lines[1:]), default=0)
    least = next(k for k in range(g.n + 1) if optima.ramsey_holds(g.n, s, k))
    return (f"held to a bound: {t} independent nodes, where the procedure leaves {least} at least beside a largest clique of {s}; not that "
            "the procedure leaves this set, nor that no more nodes are independent")


def _ramsey_told(g, params, lines, checks):
    return ("held to bounds: each set as large as the procedure leaves one at least; not that the procedure leaves these sets, nor "
            "that none is larger") if _passed(checks) else ""


def _matchings_told(g, params, lines, checks):
    if not _passed(checks):
        return ""
    first, second = (sum(g.edges[int(i)][2] for i in x) for x in _counted(lines, 2))
    return (f"the second matching is held to a bound: it weighs {second:.6g}, and half of the first one's {first:.6g} is due at least; "
            "not that it is the one that growing paths leave, nor that none is heavier")


def _codelength_told(g, params, lines, checks):
    return ("the codelength is held to the partition given with it, and that one to being better than every partition that takes no search; not "
            "that no partition is shorter") if _passed(checks) else ""


# What the check of a network's answer can say beyond its ones and zeros, in the words of the row: check -> function of
# the network, the parameters, the lines and the checks.
TOLD = {"spanning_trees_valid": _trees_told, "clique_removal_valid": _removal_told, "nx_ramsey_valid": _ramsey_told,
        "two_matchings_valid": _matchings_told, "codelength_of_partition": _codelength_told}


def judged_and_told(spec, graph, params, flat):
    """judged, and what this answer was held to on this network, or what refused it, where the check can say it (TOLD)."""
    checks, only = judged(spec, graph, params, flat)
    fn = TOLD.get(spec["check"])
    return checks, only, fn(graph, params or {}, lines_of(flat), checks) if fn else ""


def of_fixture(spec, fx, lines):
    """The checks of an object an oracle script holds (`lines`, one number or a tuple each) for the
    entry `spec`: what a tool's side of an object entry writes."""
    w = fx.weights if fx.weighted else [1.0] * len(fx.src)
    g = Graph(fx.n, fx.directed, list(zip(fx.src, fx.tgt, w)), fx.weighted)
    fn = CHECKS[spec["object"]["check"]]
    plain = [tuple(float(x) for x in ln) if isinstance(ln, (tuple, list)) else float(ln) for ln in lines]
    return fn(g, spec.get("params") or {}, plain)
