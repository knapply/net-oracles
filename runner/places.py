"""Where a tool's documented constant is due: the place of a `values` form (runner/declared.py).

A tool that fills in 0 for a node that has no value does so at the nodes that have none. The same 0 at a node with a
value is a wrong answer, so a `values` form names the elements at which its constants are due, and a constant at any
other element is a difference like any other. A place is one of

    no_value            the elements at which the other side has no value (NaN, NA); a bare list of constants means this
    {established: c}    the elements at which the other side holds the number c (0 where graph-tool writes nan for the
                        ratio 0 / 0 that the entry takes as 0)
    [i, ...]            the numbers of the answer by their position, counted from 0 through all its lines
                        (the second number of `connectivity, check`)
    NAME                a rule of RULES, read from the network alone: the nodes, cells or answers that the convention
                        speaks of

`due` gives the test of an element. A rule needs the network; where a judge has none at hand the form is
undecided (None), as a `property` is.
"""
import math

NO_VALUE = "no_value"


def _reach(n, out, start):
    seen, todo = {start}, [start]
    while todo:
        for w in out[todo.pop()]:
            if w not in seen:
                seen.add(w)
                todo.append(w)
    return seen


def _reaching_all(n, out, back):
    """The nodes from which every node is reached: none, or all that reach the last start of a sweep over the nodes (if
    any node reaches all, the sweep's last start does)."""
    seen, last = set(), None
    for v in range(n):
        if v not in seen:
            seen |= _reach(n, out, v)
            last = v
    if last is None or len(_reach(n, out, last)) < n:
        return set()
    return _reach(n, back, last)


def _arcs(graph):
    out, back = [[] for _ in range(graph.n)], [[] for _ in range(graph.n)]
    for a, b, _w in graph.edges:
        out[a].append(b)
        back[b].append(a)
        if not graph.directed:
            out[b].append(a)
            back[a].append(b)
    return out, back


def _not_reaching_all(graph, _size):
    out, back = _arcs(graph)
    return set(range(graph.n)) - _reaching_all(graph.n, out, back)


def _not_reached_by_all(graph, _size):
    out, back = _arcs(graph)
    return set(range(graph.n)) - _reaching_all(graph.n, back, out)


def _some_pair_unreached(graph, _size):
    return {0} if _not_reaching_all(graph, 0) else set()


def _fewer_than_three_nodes(graph, size):
    return set(range(size)) if graph.n < 3 else set()


def _only_node(graph, _size):
    return {0} if graph.n == 1 else set()


def _ends_of_loops(graph, _size):
    m = len(graph.edges)
    return {a * m + e for e, (a, b, _w) in enumerate(graph.edges) if a == b}


def _in_a_triangle(graph):
    adj = graph.simple_adj()
    return {v for v in adj if any(not adj[v].isdisjoint(adj[w]) for w in adj[v])}


def _no_positive_weight(graph):
    return not any(w > 0 for a, b, w in graph.edges if a != b)


def _triangle_nodes_without_positive_weight(graph, _size):
    return _in_a_triangle(graph) if _no_positive_weight(graph) else set()


def _triangle_without_positive_weight(graph, _size):
    return {0} if _no_positive_weight(graph) and _in_a_triangle(graph) else set()


# name: (how the answer is laid out, the rule). "node": a number for each node; "cell": nodes x edges, row by row;
# "one": one number; "any": every number of the answer. An answer of another length has no such place.
RULES = {
    "nodes_not_reaching_all": ("node", _not_reaching_all),
    "nodes_not_reached_by_all": ("node", _not_reached_by_all),
    "some_pair_unreached": ("one", _some_pair_unreached),
    "fewer_than_three_nodes": ("any", _fewer_than_three_nodes),
    "only_node": ("one", _only_node),
    "ends_of_loops": ("cell", _ends_of_loops),
    "triangle_nodes_without_positive_weight": ("node", _triangle_nodes_without_positive_weight),
    "triangle_without_positive_weight": ("one", _triangle_without_positive_weight),
}


def problem(place, number) -> str:
    """What is wrong with a place, or "" (`number`: the reader of a constant, which raises ValueError)."""
    if isinstance(place, str):
        return "" if place == NO_VALUE or place in RULES else f"no place {place!r}: {NO_VALUE}, {', '.join(RULES)}"
    if isinstance(place, dict):
        if set(place) != {"established"}:
            return f"{place!r}: {{established: c}}"
        number(place["established"])
        return ""
    if not isinstance(place, list) or not place or len(set(map(repr, place))) < len(place) or not all(
            isinstance(i, int) and not isinstance(i, bool) and i >= 0 for i in place):
        return f"{place!r}: {NO_VALUE}, {{established: c}}, a list of positions, or a rule of runner/places.py"
    return ""


def reads_network(place) -> bool:
    return isinstance(place, str) and place != NO_VALUE


def numbers(flat) -> list:
    """The positions of the answer's numbers in its flat vector: all of them, but for the lengths that a vector of
    lines carries (runner.references.flatten)."""
    if len(flat) >= 2 and flat[0] == -math.inf and math.isfinite(flat[1]) and flat[1] >= 0 and flat[1] == int(flat[1]):
        out, i = [], 2
        for _ in range(int(flat[1])):
            if i >= len(flat) or not (math.isfinite(flat[i]) and flat[i] >= 0 and flat[i] == int(flat[i])):
                return list(range(len(flat)))
            out += range(i + 1, i + 1 + int(flat[i]))
            i += 1 + int(flat[i])
        if i == len(flat):
            return out
    return list(range(len(flat)))


def due(place, other, graph=None, same=lambda x, y: x == y):
    """The test (i, x) of whether the constants are due at position i of the flat vector, where the other side holds x:
    `other` is that side's whole vector, read for its length and its lines alone. None where the place is a rule of the
    network and there is none (`graph`: a runner.objects.Graph, or a function that gives it)."""
    if place == NO_VALUE:
        return lambda _i, x: x != x
    at = numbers(other)
    if isinstance(place, dict):
        c, among = float(place["established"]), set(at)
        return lambda i, x: i in among and same(x, c)
    if isinstance(place, list):
        there = {at[i] for i in place if i < len(at)}
    else:
        if callable(graph):
            graph = graph()
        if graph is None:
            return None
        kind, rule = RULES[place]
        want = {"node": graph.n, "cell": graph.n * len(graph.edges), "one": 1}.get(kind, len(at))
        if len(at) != want:
            return lambda _i, _x: False
        if (place, want) not in graph.found:
            graph.found[place, want] = rule(graph, want)
        there = {at[i] for i in graph.found[place, want]}
    return lambda i, _x: i in there
