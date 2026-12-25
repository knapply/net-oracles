"""What a passed object check (runner/objects.py) proves of an answer.

Most checks settle the matter: a maximal matching that is one, an Euler circuit, a cycle basis is a right
answer, whichever of them it is. A check of a heuristic's or an optimiser's answer can only test what every
such answer has, and an object that takes no work may have that too: one label for each component is a
fixed point of label propagation on every graph, and the tour 0, 1, .., n - 1 is a tour. For those
checks STANDING names what else the answer must show to count as agreed:

  - it is the optimum, or lies within a proven factor of it, by the runner's own search or bound; or
  - it is better than every idle object (`idle`), the ones that need no work: every node alone, one group,
    one group per component, the nodes in index order, everything removed.

Where it shows neither the row is "valid only" (runner/verify.py VALID_ONLY): the property holds and proves
nothing, for a tool that worked as for one that did not. The row counts apart from those that agreed. An idle
object that is shown to be the right answer (a complete graph's one group, the index order that is a
shortest tour) stays agreed.
"""
from runner import layers, objects, optima

STANDING = {}


def rule(name):
    def put(fn):
        STANDING[name] = fn
        return fn
    return put


def of(spec, g, params, lines, checks):
    """"" where the passed checks (`checks`) of the object `lines` make it an agreed answer, else why it
    is valid and no more."""
    fn = STANDING.get((spec or {}).get("check"))
    if fn is None or any(x == 0.0 for ln in checks for x in objects.group(ln)):
        return ""
    return fn(g, params or {}, lines)


# ------------------------------------------------------------------ idle objects

def first_seen(lab):
    names = {}
    return tuple(names.setdefault(x, len(names)) for x in lab)


def idle_partitions(adj):
    """{name: a label per node} of the partitions that take no search."""
    where = {v: i for i, comp in enumerate(sorted(objects.pieces(adj), key=min)) for v in comp}
    return {"every node alone": tuple(range(len(adj))),
            "one group of all nodes": (0,) * len(adj),
            "one group per component": first_seen([where[v] for v in sorted(adj)])}


def idle_name(adj, lab):
    lab = first_seen(lab)
    return next((name for name, x in idle_partitions(adj).items() if x == lab), "")


def index_arcs(g):
    """{name: input positions} of the feedback arc sets that take no search: every edge, and the arcs against or along the
    order 0, 1, .., n - 1, with the loops."""
    pairs = [(a, c) for a, c, _w in g.edges]
    return {"every edge": set(range(len(pairs))),
            "the arcs against the index order": {i for i, (a, c) in enumerate(pairs) if a >= c},
            "the arcs along the index order": {i for i, (a, c) in enumerate(pairs) if a <= c}}


def is_index_tour(tour):
    """Whether the closed tour runs through 0, 1, .., n - 1 in turn, from any node and in either direction."""
    n = len(tour)
    return n < 4 or any(all((c - a) % n == step for a, c in zip(tour, tour[1:] + tour[:1])) for step in (1, n - 1))


# ------------------------------------------------------------------ colourings

def _by_saturation(g, col):
    if objects._by_saturation(g, g.simple_adj(), objects.labels(g, col)) is None:
        return "some order of the nodes gives the colouring, and whether one by saturation does was not settled"
    return ""


@rule("greedy_color_valid")
def _greedy(g, params, lines):
    if params.get("strategy") != "saturation_largest_first":
        return ""
    return _by_saturation(g, [x for ln in lines for x in objects.group(ln)])


@rule("st_coloring_valid")
def _five_colourings(g, params, lines):
    return _by_saturation(g, [x for ln in lines for x in objects.group(ln)][2 * g.n:3 * g.n])


# ------------------------------------------------------------------ bisections

@rule("kernighan_lin_valid")
def _bisection(g, params, lines):
    lab = [x for ln in lines for x in objects.group(ln)]
    if {v for v in range(g.n) if lab[v] == lab[0]} != objects.start_side(g):        # node 0 is in it
        return ""
    return "the bisection is the one the method starts from, and whether several exchanges at once lower its cut was not tried"


# ------------------------------------------------------------------ feedback sets

@rule("feedback_arc_set")
def _fas(g, params, lines):
    if not g.directed:
        return ""                                  # the complement of a spanning forest is the optimum
    cut = objects._removed_arcs(g, lines)
    heuristic = params.get("fn") == "gt_fas_eades_valid"
    same = next((name for name, x in index_arcs(g).items() if x == cut), "")
    if heuristic and not same or objects.fewest_arcs(g, len(cut)) == len(cut):
        return ""
    if heuristic:
        return f"the set is {same}, which takes no search and meets the heuristic's bound of half the arcs"
    return "no edge can be put back, and whether a smaller set exists was not established"


@rule("fas_eades_bound")
def _bound(g, params, lines):
    cut = {tuple(map(int, objects.group(ln))) for ln in lines}
    pairs = {(a, c) for a, c, _w in g.edges if a != c}
    arcs = [(a, c) for a, c in pairs if (c, a) not in pairs or a < c]
    along = {e for e in arcs if e[0] < e[1]}
    if cut not in (along, set(arcs) - along):
        return ""
    if optima.smallest_feedback_arcs(g.n, arcs, True, len(cut), objects.SEARCH_STEPS) == len(cut):
        return ""
    return "the set is the arcs of one direction of the index order, which takes no search and meets the bound here"


@rule("feedback_vertex_set")
def _fvs(g, params, lines):
    s = {x for ln in lines for x in objects.group(ln)}
    if objects.fewest_nodes(g, len(s)) == len(s):
        return ""
    return "no node can be put back, and whether a smaller set exists was not established"


# ------------------------------------------------------------------ partitions

def _propagated(adj, lab, fixed, weighed=False):
    """"" where the fixed point `lab` is no idle partition, or the only one the graph has: every partition
    of a small graph tried with `fixed`, or, unless neighbours are weighed, every component complete (a node of
    a smaller group has more neighbours in a larger one)."""
    name = idle_name(adj, lab)
    if not name:
        return ""
    if not weighed and all(len(adj[v]) == len(comp) - 1 for comp in objects.pieces(adj) for v in comp):
        return ""
    if len(adj) <= optima.PARTITIONS_TO and not any(
            fixed(x) for x in optima.partitions(len(adj)) if x != first_seen(lab)):
        return ""
    return f"{name} is a fixed point that takes no propagation, and is not shown to be the only one"


@rule("label_prop_fixed_point")
def _label_prop(g, params, lines):
    lab = [x for ln in lines for x in objects.group(ln)]
    return _propagated(g.simple_adj(), lab, lambda x: objects.CHECKS["label_prop_fixed_point"](
        g, params, list(map(float, x))) == [1.0], bool(params.get("weighted")) and g.weighted)


def _out_and_both(g, adj):
    """The neighbours that asynchronous and fast label propagation count (objects seeded_labels_fixed)."""
    if not g.directed:
        return adj, adj
    out, both = {v: set() for v in adj}, {v: [] for v in adj}
    for x, y in {(x, y) for x, y, _w in g.edges if x != y}:
        out[x].add(y)
        both[x].append(y)
        both[y].append(x)
    return out, both


@rule("seeded_labels_fixed")
@rule("seeded_labels_valid")
def _seeded(g, params, lines):
    adj = g.simple_adj()
    rows = [objects.group(ln) for ln in lines]
    for i, (name, near) in enumerate(zip(("asynchronous", "fast"), _out_and_both(g, adj))):
        why = _propagated(adj, [r[i] for r in rows], lambda x, near=near: objects._dominant(near, x)
                          and objects._inside_components(adj, x), g.directed)
        if why:
            return f"{name} label propagation: {why}"
    return ""


def _beats_idle(adj, pairs, lab):
    """"" where the partition has a larger quality than every idle one, or the largest there is."""
    best = max(((pairs.total(x), name) for name, x in idle_partitions(adj).items()), key=lambda x: x[0])
    if pairs.total(lab) > best[0] or pairs.best_by_proof(lab):
        return ""
    if len(adj) <= optima.PARTITIONS_TO and pairs.total(lab) == max(map(pairs.total, optima.partitions(len(adj)))):
        return ""
    return f"its quality is not above that of {best[1]}, and that this is the largest was not established"


@rule("groups_connected")
def _leiden(g, params, lines):
    lab, adj, why = [x for ln in lines for x in objects.group(ln)], g.simple_adj(), ""
    if not g.n:
        return ""
    for q in objects.leiden_pairs(g, params):
        if all(x <= 0 for x in q.merge_gains(lab).values()):
            why = _beats_idle(adj, q, lab)
            if not why:
                return ""
    return why


@rule("louvain_partition")
def _louvain(g, params, lines):
    arcs = objects._simple_arcs(g)
    if not arcs:
        return ""
    lab = objects._labels_of(objects._parts(g, [objects.group(ln) for ln in lines]))
    return _beats_idle(g.simple_adj(), optima.Pairs(g.n, arcs), lab)


@rule("two_connected_partitions")
def _two(g, params, lines):
    # the Potts quality at resolution 1 is at its largest, 0, for every answer that passes
    rows = [objects.group(ln) for ln in lines]
    return _louvain(g, params, [r[1:] for r in rows if r[0] == 1.0])


def _merged(g, params, lines, arcs):
    rows = [objects.group(ln) for ln in lines]
    if not arcs:
        return ""
    for k in range(len(rows[0]) if rows else 0):
        potts = params.get("resolution", 1) if len(rows[0]) == 2 and k == 0 else None
        why = _beats_idle(g.simple_adj(), optima.Pairs(g.n, arcs, res=params.get("resolution", 1), potts=potts),
                          [r[k] for r in rows])
        if why:
            return why
    return ""


@rule("no_better_merge")
def _merge(g, params, lines):
    adj = g.simple_adj()
    return _merged(g, params, lines, [(a, c) for a in adj for c in adj[a]])


@rule("no_better_merge_arcs")
def _merge_arcs(g, params, lines):
    return _merged(g, params, lines, objects._simple_arcs(g))


@rule("energy_of_partition")
def _energy(g, params, lines):
    lab, adj = [x for ln in lines for x in objects.group(ln)][1:], g.simple_adj()
    arcs = [(a, c) for a in adj for c in adj[a]]
    return _beats_idle(adj, optima.Pairs(g.n, arcs, res=params.get("gamma", 1)), lab)


@rule("codelength_of_partition")
def _codelength(g, params, lines):
    value, *lab = [x for ln in lines for x in objects.group(ln)]
    flow, adj = objects.walk_flow(g), g.simple_adj()
    idle = {name: layers.map_equation_of(flow, list(x)) for name, x in idle_partitions(adj).items()}
    name = min(idle, key=idle.get)
    if value < idle[name] - 1e-9 * max(1.0, idle[name]):
        return ""
    if g.n <= optima.PARTITIONS_TO and value <= 1e-9 + min(
            layers.map_equation_of(flow, list(x)) for x in optima.partitions(g.n)):
        return ""
    return f"its codelength is not below that of {name}, and that this is the shortest was not established"


# ------------------------------------------------------------------ matchings

@rule("two_matchings_valid")
def _matchings(g, params, lines):
    greedy, growing = (set(map(int, x)) for x in objects._counted(lines, 2))
    if greedy != growing or objects.grows(g, growing):
        return ""
    return "the path-growing matching is the greedy one again, and is not shown to be what growing paths gives"


@rule("three_matchings_valid")
def _three(g, params, lines):
    if not any(a != c for a, c, _w in g.edges):
        return ""
    return "no edge can be added, and that no matching is heavier was not established"


@rule("bisection_no_worse")
def _halves(g, params, lines):
    lab = [x for ln in lines for x in objects.group(ln)]
    if first_seen(lab) != first_seen([v < g.n // 2 for v in range(g.n)]):
        return ""
    return "the halves are those the search starts from, and that no exchange lowers the weight between them was not established"


@rule("tournament_path_valid")
def _path(g, params, lines):
    pairs = {(min(a, c), max(a, c)) for a, c, _w in g.edges if a != c}
    if 2 * len(pairs) == g.n * (g.n - 1):
        return ""
    return "the graph is no tournament, and any order of the nodes has the property"


# ------------------------------------------------------------------ closed tours

def _at_least(g, d, known):
    """No tour of the matrix is shorter (optima.tour_at_least)."""
    key = "tour at least", id(d)
    if key not in g.found:
        g.found[key] = optima.tour_at_least(d, known)
    return g.found[key]


def _tour(g, d, tour, known, factor):
    """"" where the tour is shown to be a shortest one, or, with `factor`, is within twice the shortest and is not
    the index order."""
    length = optima.length_of(d, tour)
    if factor and not is_index_tour(tour) and (objects.no_more(length, 2 * optima.tree_length(d)) or
                                              objects.no_more(length, 2 * _at_least(g, d, known))):
        return ""                                  # a tour is no shorter than a spanning tree
    if objects.no_more(length, known) and (g.n <= 12 or objects.no_more(length, _at_least(g, d, known))):
        return ""
    if factor:
        return ("the nodes in index order, a tour that takes no search" if is_index_tour(tour) else
                "a tour that is not shown to be within twice the shortest")
    return "no shorter tour is known, and that there is none was not established"


@rule("closed_tour")
def _exact_tour(g, params, lines):
    tour, = objects._stated_tours(g, lines, 1)
    d, _unit = objects.closure(g)
    return _tour(g, d, tour, objects.shortest_known(g, d), False)


@rule("five_closed_tours")
def _five(g, params, lines):
    d, _unit = objects.closure(g)
    names = ("greedy edge", "2-opt", "annealing", "nearest neighbour", "Christofides")
    known, tours = objects.shortest_known(g, d), objects._stated_tours(g, lines, 5)
    for name, tour in zip(names, tours):
        why = _tour(g, d, tour, known, True)
        if why:
            return f"{name}: {why}"
    # greedy edge, 2-opt and nearest neighbour are each held to a rule of their own; the other two to what any short
    # tour has, so one that is another's again shows nothing, unless no tour is shorter
    round_ = lambda t: frozenset(map(frozenset, zip(t, t[1:] + t[:1])))  # noqa: E731
    for i in (2, 4):
        for j in (0, 1, 3, 2):
            if j != i and round_(tours[i]) == round_(tours[j]) and _tour(g, d, tours[i], known, False):
                return f"{names[i]}: the tour of {names[j]} again, and not shown to be the shortest"
    return ""


@rule("anneal_tours_valid")
def _anneal(g, params, lines):
    d, _unit = objects.hops(g)
    flat = [int(x) for ln in lines for x in objects.group(ln)]
    for i in range(4):
        tour = flat[i * (g.n + 2) + 1:(i + 1) * (g.n + 2) - 1]
        why = _tour(g, d, tour, objects.shortest_known(g, d, "hops"), True)
        if why:
            return f"tour {i + 1}: {why}"
    return ""


# ------------------------------------------------------------------ random trees

@rule("spanning_trees_valid")
def _trees(g, params, lines):
    kinds = len({frozenset(objects.group(ln)) for ln in lines})
    if kinds > 2 or kinds == 2 and objects.sample_unlikely(g, bool(params.get("weighted")), 1, objects.TREES_DRAWN):
        return ""
    edges = [e for e in g.edges if e[0] != e[1] and (e[2] != 0 or not params.get("weighted"))]
    if len(edges) == g.n - 1:
        return ""                                  # the network is a tree: one spanning tree
    return f"{kinds} tree{'s' * (kinds > 1)} drawn over and over, which a sample of these weights may give"
