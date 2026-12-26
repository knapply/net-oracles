"""Tags of a catalogue network, computed from its graph, never typed in.

Two sets:

- the structure tags (`structure_tags`): a verbatim copy of the harness's `common.structure_tags`
  (the vocabulary manifests name in `differs_when` / `undefined_when`), kept here so the
  catalogue needs no harness code; `tests/test_tags.py` holds the two equal on every fixture;
- the coverage tags (`coverage_tags`): one per property of the coverage matrix the catalogue is
  chosen to fill, with the thresholds below. `coverage_cells` of an entry (the only
  hand-written list) must be a subset of `tags(graph)`.

All computations are exact and deterministic (integer arithmetic, or floating point compared
against a stated threshold far from the values met in practice).
"""
from __future__ import annotations

import math
from collections import Counter, deque
from fractions import Fraction


def closes_negative_cycle(n: int, edges: list[tuple[int, int]], directed: bool, weights: list[float]) -> bool:
    """Whether a walk between two different nodes can pass a cycle of negative length, the weights taken as
    lengths, in exact arithmetic (Bellman and Ford's relaxation from every node at once)."""
    if not any(float(w) < 0 for w in weights):
        return False
    exact = [Fraction(w) for w in weights]
    unit = math.lcm(*{w.denominator for w in exact})
    least: dict[tuple[int, int], int] = {}
    for (a, b), w in zip(edges, exact):
        x = int(w * unit)
        for arc in ((a, b),) if directed else ((a, b), (b, a)):
            least[arc] = min(x, least.get(arc, x))
    joined = {v for a, b in least if a != b for v in (a, b)}
    for (a, b), x in least.items():         # a loop below 0, or there and back
        if x + (0 if a == b else least.get((b, a), -x)) < 0 and a in joined:
            return True
    d = [0] * n
    for _ in range(n):
        nearer = False
        for (a, b), x in least.items():
            if a != b and d[a] + x < d[b]:
                d[b], nearer = d[a] + x, True
        if not nearer:
            return False
    return True


def structure_tags(n: int, edges: list[tuple[int, int]], directed: bool,
                   weights: list[float] | None, types: list[int] | None) -> set[str]:
    """The tags a graph's structure implies (every tag of TAGS except
    `directed`, `undirected` and `edge_case`), so that a convention declared
    with `differs_when` / `undefined_when` applies alike to the corpus and to
    generated graphs:

    weighted, integer_weights, fractional_weights, negative_weights,
    zero_weights       weights given; all whole numbers; some not a whole
                       number; some < 0; some == 0
    negative_cycle     with the weights as lengths, a walk between two different
                       nodes can pass a cycle of negative length, so that they
                       have no shortest distance: an undirected edge below 0
                       (walked along it and back), a loop below 0 on a node
                       with an edge to another one, or a directed cycle whose
                       lengths add up to less than 0 (closes_negative_cycle)
    loops, multi_edges self-loops; parallel edges (same direction if directed)
    disconnected       more than one weak component (n > 0)
    not_strongly_connected  directed, n > 0, not strongly connected
    null_graph, one_node, two_nodes, three_nodes   n = 0, 1, 2, 3
    edgeless           no edges (the null graph included)
    isolates           a node without edges to other nodes (n > 0)
    no_two_paths       no node has two distinct neighbours (ignoring
                       direction and loops): no connected triple
    bipartite          no self-loop and no odd cycle ignoring direction
                       (n > 0)
    complete           n >= 3 and every pair of distinct nodes joined (every
                       ordered pair when directed)
    periodic           directed, n > 1, strongly connected, and with the
                       self-loops left out the cycle lengths have a common
                       divisor above 1: that many eigenvalues share the
                       largest modulus, so plain power iteration alternates
    symmetric_nodes    colour refinement (1-dimensional Weisfeiler-Leman on
                       the multigraph: loops, out- and in-neighbour colours
                       with multiplicity; weights ignored), on the graph or,
                       for a directed one, on its undirected reading, leaves
                       two nodes with the same colour. Every nontrivial automorphism
                       does (regular graphs, twins, mirror images), so
                       spectra with repeated eigenvalues and exact ties
                       between symmetric positions are covered, together
                       with some graphs that only look alike to refinement
    unsorted_edges     the edge list is not in increasing order of (source,
                       target), (min, max) when undirected: NetworkX then
                       lists some node's neighbours out of node order
    twomode, onemode   node types given or not
    """
    tags: set[str] = set()
    if weights is not None:
        tags.add("weighted")
        if all(float(w).is_integer() for w in weights):
            tags.add("integer_weights")
        else:
            tags.add("fractional_weights")
        if any(float(w) < 0 for w in weights):
            tags.add("negative_weights")
        if any(float(w) == 0 for w in weights):
            tags.add("zero_weights")
        if closes_negative_cycle(n, edges, directed, weights):
            tags.add("negative_cycle")
    tags.add("twomode" if types is not None else "onemode")
    if n == 0:
        tags.add("null_graph")
    elif n == 1:
        tags.add("one_node")
    elif n == 2:
        tags.add("two_nodes")
    elif n == 3:
        tags.add("three_nodes")
    if not edges:
        tags.add("edgeless")
    keys = [(a, b) if directed else (min(a, b), max(a, b)) for a, b in edges]
    if any(a == b for a, b in edges):
        tags.add("loops")
    if len(set(keys)) < len(keys):
        tags.add("multi_edges")
    if keys != sorted(keys):
        tags.add("unsorted_edges")
    nbrs: list[set[int]] = [set() for _ in range(n)]
    for a, b in edges:
        if a != b:
            nbrs[a].add(b)
            nbrs[b].add(a)
    if n > 0:
        if any(not s for s in nbrs):
            tags.add("isolates")
        if _components(n, nbrs) > 1:
            tags.add("disconnected")
        if directed:
            succ: list[set[int]] = [set() for _ in range(n)]
            pred: list[set[int]] = [set() for _ in range(n)]
            for a, b in edges:
                succ[a].add(b)
                pred[b].add(a)
            if not (_reaches_all(n, succ) and _reaches_all(n, pred)):
                tags.add("not_strongly_connected")
            elif n > 1 and _period(n, succ) > 1:
                tags.add("periodic")
        if "loops" not in tags and _two_colourable(n, nbrs):
            tags.add("bipartite")
    if all(len(s) <= 1 for s in nbrs):
        tags.add("no_two_paths")
    if n >= 3 and len({k for k in keys if k[0] != k[1]}) == (n * (n - 1) if directed else n * (n - 1) // 2):
        tags.add("complete")
    if _refinement_ties(n, edges, directed) or (directed and _refinement_ties(n, edges, False)):
        tags.add("symmetric_nodes")
    return tags


def _components(n: int, nbrs) -> int:
    seen, count = [False] * n, 0
    for start in range(n):
        if seen[start]:
            continue
        count += 1
        seen[start] = True
        stack = [start]
        while stack:
            v = stack.pop()
            for u in nbrs[v]:
                if not seen[u]:
                    seen[u] = True
                    stack.append(u)
    return count


def _reaches_all(n: int, adj) -> bool:
    seen = [False] * n
    seen[0] = True
    stack = [0]
    while stack:
        v = stack.pop()
        for u in adj[v]:
            if not seen[u]:
                seen[u] = True
                stack.append(u)
    return all(seen)


def _period(n: int, succ) -> int:
    """The greatest common divisor of the cycle lengths of a strongly connected digraph: of
    level(u) + 1 - level(v) over its arcs u -> v but the self-loops, the
    levels a breadth-first search gives."""
    level = [-1] * n
    level[0] = 0
    queue = [0]
    for v in queue:
        for u in succ[v]:
            if level[u] < 0:
                level[u] = level[v] + 1
                queue.append(u)
    return math.gcd(*(level[v] + 1 - level[u] for v in range(n) for u in succ[v] if u != v))


def _two_colourable(n: int, nbrs) -> bool:
    side = [-1] * n
    for start in range(n):
        if side[start] >= 0:
            continue
        side[start] = 0
        stack = [start]
        while stack:
            v = stack.pop()
            for u in nbrs[v]:
                if side[u] < 0:
                    side[u] = 1 - side[v]
                    stack.append(u)
                elif side[u] == side[v]:
                    return False
    return True


def _refinement_ties(n: int, edges, directed: bool) -> bool:
    """Whether colour refinement leaves two nodes with the same colour."""
    if n < 2:
        return False
    out: list[list[int]] = [[] for _ in range(n)]
    inc: list[list[int]] = [[] for _ in range(n)]
    loops = [0] * n
    for a, b in edges:
        if a == b:
            loops[a] += 1
        elif directed:
            out[a].append(b)
            inc[b].append(a)
        else:
            out[a].append(b)
            out[b].append(a)
    colour = [0] * n
    signature = [(loops[v], len(out[v]), len(inc[v])) for v in range(n)]
    classes = 0
    while True:
        ids: dict = {}
        colour = [ids.setdefault(sig, len(ids)) for sig in signature]
        if len(ids) == classes:
            break
        classes = len(ids)
        signature = [(colour[v], tuple(sorted(colour[u] for u in out[v])),
                      tuple(sorted(colour[u] for u in inc[v]))) for v in range(n)]
    return classes < n


# ------------------------------------------------------------------ coverage tags
# name -> definition. Thresholds are part of the definition: change one only with a new tag name.
COVERAGE = {
    "directed": "the network is directed",
    "undirected": "the network is undirected",
    "complete": "n >= 3 and every pair of distinct nodes is joined (every ordered pair when directed)",
    "dense": "n >= 3 and the distinct non-loop node pairs joined are at least 25% of all pairs",
    "sparse": "n >= 100 and the distinct non-loop node pairs joined are at most 1% of all pairs",
    "cycle_component": "a weak component of at least 3 nodes that is a simple cycle (ignoring direction)",
    "pendant_path": "a node of degree 1 whose neighbour has degree 2 (a hanging chain; simple undirected reading)",
    "star": "a node adjacent to at least 5 nodes of degree 1 (simple undirected reading)",
    "pairs": "a weak component of exactly 2 nodes",
    "tiny_components": "a weak component of 2 to 5 nodes",
    "many_components": "at least 10 weak components (isolates included)",
    "uniform_weights": "weighted, at least 2 edge rows, and every weight equal",
    "heavy_tailed_weights": "weighted, at least 20 nonzero weights, max |w| >= 100 x the median nonzero |w|",
    "weight_ties": "weighted and two edge rows have the same weight",
    "signed": "weighted with both positive and negative weights",
    "multi_loops": "both self-loops and repeated edges",
    "multiplex": "edges carry a `layer` and there are at least 2 layers",
    "temporal": "edges carry a `time`",
    "node_attributes": "at least one node attribute",
    "hypergraph": "two-mode, with one mode being hyperedges (the incidence graph of a hypergraph)",
    "heavy_tailed_degree": "max degree >= 20 and >= 10 x the mean degree (simple undirected reading)",
    "hub_ge_65536": "a node of degree >= 65,536 (simple undirected reading)",
    "wedge_overflow_u32": "a node of degree d with d(d-1)/2 >= 2^32 (d >= 92,682)",
    "weight_sum_ge_2p31": "the sum of |weight| over edge rows is >= 2^31",
    "high_clustering": "global transitivity (3 x triangles / connected triples, simple undirected) >= 0.3",
    "tree": "connected, n >= 2, the simple undirected reading has n - 1 edges, no loops or repeats",
    "forest": "at least 2 components, each a tree or an isolate, no loops or repeats, and an edge",
    "dag": "directed, no directed cycle of length >= 2 (self-loops are tagged `loops`, not cycles)",
    "planar": "n <= 20,000 and the simple undirected reading is planar (networkx check_planarity, a required dependency)",
    "high_diameter": "a double-sweep BFS from the first node of the largest weak component finds a shortest path of >= 50 edges",
    "reciprocity_one": "directed, has non-loop edges, and every one has its reverse",
    "reciprocity_zero": "directed, has non-loop edges, and none has its reverse",
    "high_reciprocity": "directed, and >= 50% of distinct non-loop ordered pairs have their reverse",
    "low_reciprocity": "directed, and <= 10% (but > 0%) of distinct non-loop ordered pairs have their reverse",
    "unicode_labels": "a node id, or a string node or edge attribute, holds a non-ASCII character",
    "leading_zero_ids": "a node id of two or more digits that starts with 0",
    "integer_id_gaps": "every node id is an integer, and they are not n consecutive integers",
    "unsorted_ids": "the node order is not the sorted order of the ids (numerically when all are integers)",
    "duplicate_rows": "two edge rows are identical (endpoints, weight and edge columns)",
    "odd_ids": "leading_zero_ids or integer_id_gaps",
}


def _simple_und(n, edges):
    nbrs = [set() for _ in range(n)]
    for a, b in edges:
        if a != b:
            nbrs[a].add(b)
            nbrs[b].add(a)
    return nbrs


def _components_list(n, nbrs):
    seen, comps = [False] * n, []
    for s in range(n):
        if seen[s]:
            continue
        seen[s] = True
        comp, stack = [s], [s]
        while stack:
            v = stack.pop()
            for u in nbrs[v]:
                if not seen[u]:
                    seen[u] = True
                    stack.append(u)
                    comp.append(u)
        comps.append(comp)
    return comps


def _bfs_far(start, nbrs):
    dist = {start: 0}
    q = deque([start])
    last = start
    while q:
        v = q.popleft()
        last = v
        for u in sorted(nbrs[v]):
            if u not in dist:
                dist[u] = dist[v] + 1
                q.append(u)
    return last, dist[last]


def _is_int(s: str) -> bool:
    return s.isascii() and (s.isdigit() or (s[:1] == "-" and s[1:].isdigit()))


def _acyclic(n, edges) -> bool:
    succ = [set() for _ in range(n)]
    indeg = [0] * n
    for a, b in edges:
        if a != b and b not in succ[a]:
            succ[a].add(b)
            indeg[b] += 1
    q = deque(v for v in range(n) if indeg[v] == 0)
    seen = 0
    while q:
        v = q.popleft()
        seen += 1
        for u in succ[v]:
            indeg[u] -= 1
            if indeg[u] == 0:
                q.append(u)
    return seen == n


def _planar(n, nbrs):
    if n > 20000:
        return None
    import networkx as nx       # required: a tag never depends on what happens to be installed
    g = nx.Graph()
    g.add_nodes_from(range(n))
    g.add_edges_from((a, b) for a in range(n) for b in nbrs[a] if a < b)
    return nx.check_planarity(g)[0]


def coverage_tags(g) -> set[str]:
    """The coverage tags of a catalogue Graph (graph.Graph)."""
    n, edges, directed, w = g.n, g.edges, g.directed, g.weights
    t: set[str] = {"directed" if directed else "undirected"}
    nbrs = _simple_und(n, edges)
    deg = [len(s) for s in nbrs]
    loops = any(a == b for a, b in edges)
    keys = [(a, b) if directed else (min(a, b), max(a, b)) for a, b in edges]
    multi = len(set(keys)) < len(keys)
    pairs_joined = len({k for k in keys if k[0] != k[1]})
    all_pairs = n * (n - 1) if directed else n * (n - 1) // 2
    if n >= 3:
        if pairs_joined == all_pairs:
            t.add("complete")
        if 4 * pairs_joined >= all_pairs:
            t.add("dense")
    if n >= 100 and 100 * pairs_joined <= all_pairs:
        t.add("sparse")
    comps = _components_list(n, nbrs) if n else []
    sizes = [len(c) for c in comps]
    if any(s == 2 for s in sizes):
        t.add("pairs")
    if any(2 <= s <= 5 for s in sizes):
        t.add("tiny_components")
    if len(comps) >= 10:
        t.add("many_components")
    rows_at = Counter(a for a, b in edges if a != b)     # non-loop edge rows by source node
    for c in comps:
        if len(c) >= 3 and all(deg[v] == 2 for v in c) and sum(rows_at[v] for v in c) == len(c):
            t.add("cycle_component")
            break
    if any(deg[v] == 1 and deg[next(iter(nbrs[v]))] == 2 for v in range(n)):
        t.add("pendant_path")
    if any(sum(1 for u in nbrs[v] if deg[u] == 1) >= 5 for v in range(n)):
        t.add("star")
    if loops and multi:
        t.add("multi_loops")
    if w is not None:
        if len(w) >= 2 and len(set(w)) == 1:
            t.add("uniform_weights")
        if len(set(w)) < len(w):
            t.add("weight_ties")
        nz = sorted(abs(x) for x in w if x != 0)
        if len(nz) >= 20 and nz[-1] >= 100 * nz[len(nz) // 2]:
            t.add("heavy_tailed_weights")
        if any(x > 0 for x in w) and any(x < 0 for x in w):
            t.add("signed")
        if sum(abs(x) for x in w) >= 2 ** 31:
            t.add("weight_sum_ge_2p31")
    layers = g.edge_columns.get("layer")
    if layers is not None and len(set(layers)) >= 2:
        t.add("multiplex")
    if "time" in g.edge_columns:
        t.add("temporal")
    if g.node_columns:
        t.add("node_attributes")
    if g.types is not None and g.hyperedge_mode is not None:
        t.add("hypergraph")
    if n:
        dmax = max(deg)
        mean = sum(deg) / n
        if dmax >= 20 and dmax >= 10 * mean:
            t.add("heavy_tailed_degree")
        if dmax >= 65536:
            t.add("hub_ge_65536")
        if dmax * (dmax - 1) // 2 >= 2 ** 32:
            t.add("wedge_overflow_u32")
    if n and n <= 200000:
        triples = 0
        order = sorted(range(n), key=lambda v: (deg[v], v))
        rank = {v: i for i, v in enumerate(order)}
        fwd = [{u for u in nbrs[v] if rank[u] > rank[v]} for v in range(n)]
        tri = 0
        for v in range(n):
            for u in fwd[v]:
                tri += len(fwd[v] & fwd[u])
            triples += deg[v] * (deg[v] - 1) // 2
        if triples and 10 * tri >= triples:          # 3 tri / triples >= 0.3
            t.add("high_clustering")
    simple_m = sum(deg) // 2
    if not loops and not multi and edges:
        if len(comps) == 1 and n >= 2 and simple_m == n - 1:
            t.add("tree")
        elif len(comps) >= 2 and simple_m == n - len(comps):
            t.add("forest")
    if directed and edges and _acyclic(n, edges):
        t.add("dag")
    if n and edges:
        pl = _planar(n, nbrs)
        if pl:
            t.add("planar")
    if comps:
        big = max(comps, key=lambda c: (len(c), -min(c)))
        a, _ = _bfs_far(min(big), nbrs)
        _, d = _bfs_far(a, nbrs)
        if d >= 50:
            t.add("high_diameter")
    if directed:
        pairs = {(a, b) for a, b in edges if a != b}
        if pairs:
            rec = sum(1 for a, b in pairs if (b, a) in pairs)
            if rec == len(pairs):
                t.add("reciprocity_one")
            if rec == 0:
                t.add("reciprocity_zero")
            if 2 * rec >= len(pairs):
                t.add("high_reciprocity")
            if 0 < rec and 10 * rec <= len(pairs):
                t.add("low_reciprocity")
    strings = list(g.ids) + [v for col in list(g.node_columns.values()) + list(g.edge_columns.values())
                             for v in col if isinstance(v, str)]
    if any(not s.isascii() for s in strings):
        t.add("unicode_labels")
    if any(len(s) >= 2 and s.isascii() and s.isdigit() and s[0] == "0" for s in g.ids):
        t.add("leading_zero_ids")
    if g.ids and all(_is_int(s) for s in g.ids):
        vals = sorted(int(s) for s in g.ids)
        if vals[-1] - vals[0] != n - 1:
            t.add("integer_id_gaps")
        if [int(s) for s in g.ids] != vals:
            t.add("unsorted_ids")
    elif list(g.ids) != sorted(g.ids):
        t.add("unsorted_ids")
    if "leading_zero_ids" in t or "integer_id_gaps" in t:
        t.add("odd_ids")
    cols = sorted(g.edge_columns)
    rows = Counter((a, b, None if w is None else w[k], tuple(g.edge_columns[c][k] for c in cols))
                   for k, (a, b) in enumerate(edges))
    if any(c > 1 for c in rows.values()):
        t.add("duplicate_rows")
    return t


def tags(g, tier: str | None = None) -> list[str]:
    """Every tag of a catalogue Graph: the structure tags, the coverage tags and size_<tier>."""
    w = [float(x) for x in g.weights] if g.weights is not None else None
    out = structure_tags(g.n, g.edges, g.directed, w, g.types) | coverage_tags(g)
    if "twomode" in out:
        out.discard("onemode")
    if tier:
        out.add(f"size_{tier}")
    return sorted(out)


TAG_NAMES = set(COVERAGE) | {
    "weighted", "integer_weights", "fractional_weights", "negative_weights", "negative_cycle",
    "zero_weights",
    "loops", "multi_edges", "disconnected", "not_strongly_connected", "null_graph", "one_node",
    "two_nodes", "three_nodes", "edgeless", "isolates", "no_two_paths", "bipartite", "symmetric_nodes",
    "unsorted_edges", "twomode", "onemode", "complete", "periodic", "size_small", "size_mid", "size_large", "size_xlarge"}
