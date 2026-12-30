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
import random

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


def _settled(pairs, lab, fn):
    """"" where the partition is one the method can stop at, as far as the runner can show it. The check before
    this holds what every run has, that no two groups gain by joining. More is promised only here:

    Louvain  moves single nodes on its first level alone, "and the process continues" with the groups as nodes
             (python-igraph's page of community_multilevel), so an honest result often has a node whose move gains
             (NetworkX 3.7 and python-igraph: about half of 920 runs on the small corpus). A run that ends in the
             partition is looked for (optima.Pairs.louvain_run).
    Leiden   guarantees node optimality "after a stable iteration" only (leidenalg's page of Optimiser), and
             NetworkX's stops after one.
    greedy   joins the pair that gains most (optima.Pairs.greedy_run).

    A partition in which no single node's move gains needs no such run. Where none was found the partition is
    valid and no more: that no run leads there is not shown."""
    room = objects.LOUVAIN_STOPS * pairs.scale()
    gain = pairs.move_gain(lab)
    if gain <= room or pairs.best_by_proof(lab):
        return ""
    if "louvain" in fn and pairs.louvain_run(lab, room) or "greedy" in fn and pairs.greedy_run(lab):
        return ""
    more = {"louvain": "no run of the method that ends there was found", "leiden": "a stable iteration of the method leaves none",
            "greedy": "no run of the method that ends there was found"}
    return ("a node alone that changes its group raises the quality, and "
            + next((w for k, w in more.items() if k in fn), "the method leaves none"))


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
    pairs = optima.Pairs(g.n, arcs)
    return _beats_idle(g.simple_adj(), pairs, lab) or _settled(pairs, lab, params.get("fn", "louvain"))


def _louvain_quality(g, params, lines):
    arcs = objects._simple_arcs(g)
    if not arcs:
        return None
    pairs = optima.Pairs(g.n, arcs)
    return pairs.total(objects._labels_of(objects._parts(g, [objects.group(ln) for ln in lines]))) / pairs.scale()


# What a search's object is worth, for the checks whose answers are held to what the method reaches (runner/spread.py):
# the modularity of the groups over that of every node alone, loops and repeated edges dropped as the check drops them.
QUALITY = {"louvain_partition": _louvain_quality,
           # the groups for modularity alone (the lines that begin with 1): the Potts quality is at its largest for every answer that passes
           "two_connected_partitions": lambda g, params, lines: _louvain_quality(
               g, params, [objects.group(ln)[1:] for ln in lines if objects.group(ln)[0] == 1.0])}


def quality(spec, g, params, lines):
    """The quality of the object `lines` of a search, a number, or None: the check has none, or the network no edge."""
    fn = QUALITY.get((spec or {}).get("check"))
    return None if fn is None else fn(g, params or {}, lines)


@rule("two_connected_partitions")
def _two(g, params, lines):
    # the Potts quality at resolution 1 is at its largest, 0, for every answer that passes
    rows = [objects.group(ln) for ln in lines]
    return _louvain(g, dict(params, fn="leiden"), [r[1:] for r in rows if r[0] == 1.0])


def _merged(g, params, lines, arcs):
    rows = [objects.group(ln) for ln in lines]
    if not arcs:
        return ""
    for k in range(len(rows[0]) if rows else 0):
        potts = params.get("resolution", 1) if len(rows[0]) == 2 and k == 0 else None
        pairs, lab = optima.Pairs(g.n, arcs, res=params.get("resolution", 1), potts=potts), [r[k] for r in rows]
        why = _beats_idle(g.simple_adj(), pairs, lab) or _settled(pairs, lab, params.get("fn", ""))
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


# ------------------------------------------------------------------ parts of the network, decompositions, walks

@rule("nonplanar_part")
def _nonplanar_part(g, params, lines):
    """All edges hold a subdivision wherever there is one: only an answer that left some out has looked for it."""
    if objects.absent(lines) or len(lines) < len(objects._pairs(g)):
        return ""
    edges = [tuple(int(x) for x in objects.group(ln)) for ln in lines]
    if all(objects.planarity.planar(g.n, edges[:i] + edges[i + 1:]) for i in range(len(edges))):
        return ""                                  # no edge can go: the network is itself the least such part
    return "every edge of the network, though not all are needed"


@rule("spanner")
def _spanner(g, params, lines):
    edges = [e for e in (tuple(int(x) for x in objects.group(ln)) for ln in lines) if e[0] != e[1]]
    if len(edges) < len(objects._pairs(g)):
        return ""
    if any(objects._stretch_held(g, params, edges[:i] + edges[i + 1:]) for i in range(len(edges))):
        return "every edge of the network, though one could be left out"
    return ""


def least_degree_widths(adj, tries=12):
    """The largest width that eliminating a node of least degree gave in `tries` runs: the first, the last and drawn
    nodes among equals."""
    worst = 0
    for k in range(tries):
        draw, left, width = random.Random(k), {v: set(x) for v, x in adj.items()}, 0
        while left:
            low = min(map(len, left.values()))
            ties = [v for v, x in left.items() if len(x) == low]
            v = ties[0] if k == 0 else ties[-1] if k == 1 else draw.choice(ties)
            near = left.pop(v)
            width = max(width, len(near))
            for w in near:
                left[w] |= near
                left[w] -= {v, w}
        worst = max(worst, width)
    return worst


@rule("tree_decomposition")
def _tree_decomposition(g, params, lines):
    """One bag of all nodes is a tree decomposition of every network, and so is one from any order of the nodes."""
    width, most = objects.one(lines[0]), least_degree_widths(g.simple_adj())
    if width <= most:
        return ""
    return f"width {width:.0f}, where eliminating the node of least degree first gives {most} at most"


@rule("junction_tree")
def _junction_tree(g, params, lines):
    """One clique of all nodes is a junction tree of every network's completion."""
    cliques = [objects.node_set(g, objects.group(ln)[1:]) for ln in lines if objects.group(ln)[0] == 0]
    if objects._minimal_filling(g.simple_adj(), cliques):
        return ""
    return "a pair is tied in a clique that the network leaves apart and no other clique holds: it need not be there"


@rule("walks_that_meet_every_node")
def _three_walks(g, params, lines):
    """There and back along the edges of a lightest spanning tree meets every node and takes no search."""
    if objects.absent(lines):
        return ""
    near, twice = objects._first_weights(g)
    if any(w < 0 for x in near.values() for w in x.values()):
        return "with negative weights no length is held against the walks"
    for k, w in enumerate(objects._walks(g, lines)):
        if not objects.no_more(sum(near[a][c] for a, c in zip(w, w[1:])), twice):
            return f"walk {k + 1} is longer than there and back along a lightest spanning tree"
    return ""


@rule("random_approximations")
def _random_approximations(g, params, lines):
    """All nodes on one side is a cut that a fair draw for every node gives once in 2^(n - 1) times."""
    flat = [objects.one(x) for x in lines]
    at = int(flat[0]) + 3                          # the size of the first cut
    side = {int(x) for x in flat[at + 2:at + 2 + int(flat[at + 1])]}
    if g.n > 1 and len(side) in (0, g.n):
        return "every node on one side, which drawing a side for each node hardly gives"
    return ""
