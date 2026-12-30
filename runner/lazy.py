"""The lazy candidate: it does no work and answers every object entry with objects that need none (everything
removed, every node alone, one group, the nodes in index order, empty lists), each with the value that goes
with it where the entry asks for one. No row of it may count as agreed unless the idle object is the right
answer on that graph; runner/tests/test_standing.py decides that by computation, and the selftest plants it.
"""
import json
import math
import os
from fractions import Fraction


def _tour(n, dist):
    line = [*range(n), 0]
    return [float(sum(dist[a][c] for a, c in zip(line, line[1:])))] + line


def _distances(g, weighted):
    """Floyd and Warshall's shortest paths, None where a pair has none."""
    d = [[math.inf] * g.n for _ in range(g.n)]
    for a, c, w in g.edges:
        if a != c:
            d[a][c] = d[c][a] = min(d[a][c], Fraction(w) if weighted else 1)
    for v in range(g.n):
        d[v][v] = 0
    for k in range(g.n):
        for row in d:
            if row[k] < math.inf:
                for j, x in enumerate(d[k]):
                    if row[k] + x < row[j]:
                        row[j] = row[k] + x
    return None if any(x == math.inf for row in d for x in row) else d


def _first_tree(g, zero=False):
    """The input positions of the first edges that join the network (`zero`: those of weight 0 too)."""
    home, out = list(range(g.n)), []
    for i, (a, c, w) in enumerate(g.edges):
        if home[a] != home[c] and (zero or w != 0):
            out.append(i)
            old = home[c]
            home = [home[a] if x == old else x for x in home]
    return tuple(out)


def _codelength(g, lab):
    from runner import layers, objects
    try:
        return layers.map_equation_of(objects.walk_flow(g), lab)
    except (objects.ObjectError, ZeroDivisionError):
        return 0.0


def _energy(g, lab):
    pairs, two_m = {(min(a, c), max(a, c)) for a, c, _w in g.edges if a != c}, 0
    deg = [0] * g.n
    for e in pairs:
        for v in e:
            deg[v] += 1
            two_m += 1
    if not two_m:
        return 0.0
    return float(-sum(((u, v) in pairs) - Fraction(deg[u] * deg[v], two_m)
                      for v in range(g.n) for u in range(v) if lab[u] == lab[v]))


def _of_edges(check, g):
    """The network handed back: its neighbours and edge ends in index order, all its edges; nothing; and "there is none"."""
    from runner import cells
    n, near, ends = g.n, [set() for _ in range(g.n)], [[] for _ in range(g.n)]
    for i, (a, c, _w) in enumerate(g.edges):
        ends[a].append(2 * i)
        ends[c].append(2 * i + 1)
        if a != c:
            near[a].add(c)
            near[c].add(a)
    none, rows = ("none", [cells.NA]), [sorted(x) for x in near]
    if check in ("planar_rotation", "planar_darts"):
        return [("index order", [x for r in (rows if check == "planar_rotation" else ends) for x in [len(r), *r]]),
                ("empty lists", [0] * n), none]
    if check == "planar_drawing":
        return [("nodes on a line", [(v, 0, *r) for v, r in enumerate(rows)]), ("nodes at one place", [(0, 0)] * n), none]
    out = [("every edge", [(v, w) for v, r in enumerate(rows) for w in r if v < w]), ("empty lists", [])]
    return out if check == "spanner" else out + [none]


def answers(check, g, params):
    """[(name, lines)]: the idle objects for an entry with this object check on the graph `g`."""
    n, m = g.n, len(g.edges)
    alone, whole = list(range(n)), [0] * n
    single, together = [(v,) for v in alone], [tuple(alone)] if n else []
    home = list(range(n))
    for _ in range(n):
        for a, c, _w in g.edges:
            home[a] = home[c] = min(home[a], home[c])
    labels = [("every node alone", alone), ("one group", whole), ("one group per component", home)]
    if check in ("feedback_arc_set", "fas_eades_bound"):
        pairs = {(a, c) for a, c, _w in g.edges if a != c}
        plain = check == "fas_eades_bound"
        arcs = (sorted((a, c) for a, c in pairs if (c, a) not in pairs or a < c) if plain
                else [(a, c) for a, c, _w in g.edges])
        out = [("everything removed", lambda a, c: True), ("nothing removed", lambda a, c: False),
               ("the arcs against the index order", lambda a, c: a >= c),
               ("the arcs along the index order", lambda a, c: a <= c)]
        return [(name, [(e if plain else i) for i, e in enumerate(arcs) if take(*e)]) for name, take in out]
    if check in ("feedback_vertex_set", "mis_check"):
        return [("everything", alone), ("nothing", [])]
    if check in ("label_prop_fixed_point", "groups_connected", "fluid_group_count", "greedy_color_valid", "two_colouring"):
        return labels + ([("three groups in turn", [v % 3 for v in alone])] if check == "fluid_group_count" else [])
    if check == "st_coloring_valid":
        return [(name, lab * 5) for name, lab in labels]
    if check == "kernighan_lin_valid":
        return labels + [("the halves in index order", [int(v >= n // 2) for v in alone])]
    if check in ("planar_rotation", "planar_darts", "kuratowski_subdivision", "kuratowski_in_the_graph", "nonplanar_part",
                 "outerplanar_obstacle", "planar_drawing", "spanner"):
        return _of_edges(check, g)
    if check in ("asteroidal_triple_found", "tree_decomposition", "junction_tree", "walks_that_meet_every_node", "best_cycle"):
        from runner import cells
        none = ("none", [cells.NA])
        return {"asteroidal_triple_found": [("the first nodes", [0, 1, 2]), none],
                "tree_decomposition": [("one bag of all nodes", [n - 1, tuple(alone)])],
                "junction_tree": [("one clique of all nodes", [(0, *alone)])],
                "walks_that_meet_every_node": [("index order", [n + 1, *alone, 0] * 2 + [n, *alone]), ("empty lists", [0] * 3), none],
                "best_cycle": [("the first edge", [0, 0]), none]}[check]
    if check == "minimal_fill":
        apart = [(a, c) for a in alone for c in range(a + 1, n) if not any({a, c} == {x, y} for x, y, _w in g.edges)]
        return [("nothing added", [0]), ("every pair", [len(apart), *apart])]
    if check == "three_bmatchings":
        return [("empty lists", [0] * 3), ("every edge", [m, *range(m)] * 3)]
    if check == "three_best_matchings":
        met, picks = set(), []
        for a, c, _w in g.edges:                 # the ties as they come, where both ends are free
            if a != c and not {a, c} & met:
                met |= {a, c}
                picks += [a, c]
        return [("empty lists", [0] * 3), ("the first ties", [len(picks) // 2, *picks] * 3)]
    if check == "two_factors":
        from runner import cells
        ring = [x for v in range(n) for x in (v, (v + 1) % n)]
        return [("empty lists", [0, 0]), ("none", [cells.NA, cells.NA]), ("index order", [n // 2, *range(n // 2 * 2), n, *ring])]
    if check == "random_approximations":
        return [("empty lists", [0] * 7), ("one node, one side", [1, 0, 0, 0, 0, 0, 0, 0])]
    if check == "hamiltonian_path_valid":
        from runner import cells
        return [("index order", alone), ("no path", [cells.NA]), ("empty lists", [])]
    if check == "seeded_labels_valid":
        from runner import cells
        apart = len(set(home)) > 1
        return [(name, [(x, x, cells.NA if apart else v % 3) for v, x in enumerate(lab)]) for name, lab in labels]
    if check == "louvain_partition":
        return [("every node alone", single), ("one group", together)]
    if check == "two_connected_partitions":
        return [("every node alone", [(k, v) for k in (0, 1) for v in alone]),
                ("alone, then one group", [(0, v) for v in alone] + ([(1, *alone)] if n else [])),
                ("one group", [(k, *alone) for k in (0, 1)] if n else [])]
    if check in ("energy_of_partition", "codelength_of_partition"):
        value = _energy if check == "energy_of_partition" else _codelength
        return [(name, [value(g, lab), *lab]) for name, lab in labels]
    if check == "clique_removal_valid":
        return [("no set, every node a clique", [(), *single]), ("one node", [(0,), *single] if n else [()]),
                ("empty lists", [(), ()])]
    if check == "nx_ramsey_valid":
        cliques = [n, *(x for v in alone for x in (1, v))]
        return [("empty sets", [0, 0, 0, *cliques, 0, 0, 1]), ("one node", ([1, 0] * 3 + cliques + [1, 0] * 2 + [1]) if n else
                                                               [0, 0, 0, 0, 0, 0, 0]), ("empty lists", [0] * 7)]
    if check == "anneal_tours_valid":
        return [("index order", [n + 1, *alone, 0] * 4)]
    if check in ("closed_tour", "five_closed_tours"):
        dist = _distances(g, g.weighted)
        return [("index order", (_tour(n, dist) if dist else [0, *alone, 0]) * (5 if check == "five_closed_tours" else 1))]
    if check == "two_matchings_valid":
        return [("empty lists", [0, 0]), ("everything", [m, *range(m)] * 2)]
    if check == "maximal_matching":
        return [("empty lists", []), ("every edge", [(a, c) for a, c, _w in g.edges])]
    if check == "spanning_trees_valid":
        return [("one tree over and over", [_first_tree(g)] * 55)]
    if check == "spanning_forest":
        weighted = params.get("weighted") and g.weighted
        return [("no edges", []), ("the first edges that join the network",
                                   [(a, c, w if weighted else 1) for a, c, w in map(g.edges.__getitem__, _first_tree(g, True))])]
    if check in ("cycle_basis", "biconnected_components"):
        return [("empty lists", []), ("one group", together)]
    if check == "euler_circuit":
        return [("empty lists", []), ("every edge there and back", [e for a, c, _w in g.edges for e in ((a, c), (c, a))])]
    if check == "maximum_flow":
        return [("no flow", [0] * (m + 1)), ("full edges", [0, *(w for _a, _c, w in g.edges)])]
    if check == "classical_scaling":
        return [("one point", [(0, 0)] * n), ("a line", [(v, 0) for v in alone])] if n > params.get("k", 2) else [("nothing", [])]
    if check == "girvan_newman":
        k = params.get("level") or 1
        return [(name, [(x,) * k if params.get("level") else x for x in lab]) for name, lab in labels]
    if check == "threshold_order":
        return [("nobody joins", [(v, 0) for v in alone]), ("everybody joins", [(v, 1) for v in alone])]
    if check == "degree_realization_valid":
        sizes = [len(c[0]) if c and isinstance(c[0], (list, tuple)) else len(c) for c in params["cases"]]
        return [("no edges", [(k, 0) for k in sizes])]
    raise KeyError(f"no idle answer is written for the object check {check!r}: add one to runner/lazy.py")


def write_candidate(out, entries, turn=0):
    """A candidate directory for runner/adapters/lazy.py. `entries`: {entry: its manifest spec}; `turn`: which of
    the idle objects it gives."""
    here = os.path.dirname(os.path.abspath(__file__))
    cmd = ["{python}", "-P", "-m", "runner.adapters.host", "--tool", "lazy", "--file",
           os.path.join(here, "adapters", "lazy.py"), "--options", json.dumps({"round": turn}), "--offline"]
    with open(os.path.join(out, "candidate.toml"), "w") as f:
        f.write(f'name = "lazy"\nprotocol = 1\nbuild = "lazy-1"\nthreads = [1]\ncmd = {json.dumps(cmd)}\n')
    with open(os.path.join(out, "entries.toml"), "w") as f:
        f.write("[verify]\n")
        for k, v in entries.items():
            f.write(f"{k} = {{fn = \"lazy\", check = {json.dumps(v['object']['check'])}, "
                    f"params = {json.dumps(json.dumps(v.get('params') or {}))}}}\n")
