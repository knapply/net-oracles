"""What a line of fuzz/known/silent.tsv or stops.tsv may ask of a network beside its tags (harness/common.py structure_tags):
conditions under which tools have no value, each worked out from the edges and the weights as the network is written.

A line names them in `when` like a tag. They are kept apart from the tags, which the manifest and the packs hold: nothing here is
written into a network, and only the triage asks for them, of the networks that a line speaks of.
"""
from __future__ import annotations

import heapq
import math
import re
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path


class Network:
    """The edges and weights (1 where there are none) and what several conditions ask of them."""

    def __init__(self, n: int, directed: bool, edges: list, weights: list | None):
        self.n, self.directed, self.edges = n, directed, edges
        self.weights = [Fraction(w) for w in weights] if weights is not None else [Fraction(1)] * len(edges)
        self.weighted = weights is not None
        self.ties = [(a, b, w) for (a, b), w in zip(edges, self.weights) if a != b]

    def strengths(self) -> tuple[dict, dict]:
        """The weights that leave a node and those that enter it, added up; both ends of an edge without directions."""
        out, into = defaultdict(Fraction), defaultdict(Fraction)
        for (a, b), w in zip(self.edges, self.weights):
            out[a] += w
            into[b] += w
            if not self.directed:
                out[b] += w
                into[a] += w
        return out, into

    def pairs(self) -> dict:
        """{(a, b): the weights of its edges}, each pair once without directions."""
        out = defaultdict(list)
        for a, b, w in self.ties:
            out[(a, b) if self.directed else (min(a, b), max(a, b))].append(w)
        return out


def acyclic(g: Network, but_0=False) -> bool:
    """Whether no walk along the arcs comes back, a loop included (with `but_0`: along those whose weights are not 0)."""
    into, after = defaultdict(int), defaultdict(list)
    for a, b in [e for e, w in zip(g.edges, g.weights) if w or not but_0]:
        into[b] += 1
        after[a].append(b)
    free, seen = [v for v in range(g.n) if not into[v]], 0
    while free:
        v = free.pop()
        seen += 1
        for w in after[v]:
            into[w] -= 1
            if not into[w]:
                free.append(w)
    return seen == g.n


def reaches_at_0(g: Network) -> bool:
    """Whether some node reaches others, all of them at distance 0 (the weights as lengths, along the arcs)."""
    zero, tied = defaultdict(set), defaultdict(set)
    for a, b, w in g.ties:
        for x, y in ((a, b),) if g.directed else ((a, b), (b, a)):
            tied[x].add(y)
            if w == 0:
                zero[x].add(y)
    for v in list(zero):
        near, todo = {v}, [v]
        while todo:
            new = zero[todo.pop()] - near
            near |= new
            todo += new
        if all(tied[x] <= near for x in near):
            return True
    return False


def pieces(g: Network, ties: list) -> int:
    """How many parts the ties hold the nodes together in, whatever their directions."""
    top = list(range(g.n))

    def find(v):
        while top[v] != v:
            top[v] = v = top[top[v]]
        return v
    for a, b, _w in ties:
        top[find(a)] = find(b)
    return len({find(v) for v in range(g.n)})


def triangle(g: Network) -> bool:
    """Whether three nodes are tied to one another, whatever the directions."""
    nbrs = defaultdict(set)
    for a, b, _w in g.ties:
        nbrs[a].add(b)
        nbrs[b].add(a)
    return any(nbrs[a] & nbrs[b] for a, b, _w in g.ties)


def degeneracy(g: Network) -> int:
    """The largest least degree of a part of the simple network without directions."""
    nbrs = defaultdict(set)
    for a, b, _w in g.ties:
        nbrs[a].add(b)
        nbrs[b].add(a)
    most = 0
    while nbrs:
        v = min(nbrs, key=lambda x: len(nbrs[x]))
        most = max(most, len(nbrs[v]))
        for u in nbrs.pop(v):
            nbrs[u].discard(v)
    return most


def negative_closed_walk(g: Network, strengths=False, loops=True) -> bool:
    """Whether a walk that comes back to its start is shorter than 0, a loop (unless not `loops`) and an edge there and back
    included; the weights are the lengths, or with `strengths` 1 over them, where an edge of weight 0 is no edge."""
    arcs = [(a, b, 1 / w if strengths else w) for (a, b), w in zip(g.edges, g.weights) if (w or not strengths) and (loops or a != b)]
    if not any(w < 0 for *_ab, w in arcs):
        return False
    if not g.directed:
        return True
    dist = [Fraction(0)] * g.n
    for _ in range(g.n + 1):
        moved = False
        for a, b, w in arcs:
            if dist[a] + w < dist[b]:
                dist[b], moved = dist[a] + w, True
        if not moved:
            return False
    return True


def not_from_basal(g: Network, weighted: bool, loops=True) -> bool:
    """Whether some node is reached from no basal node, one that nothing enters (with `weighted`: whose incoming weights add up to 0;
    unless `loops`, a loop enters none)."""
    into, after = defaultdict(Fraction), defaultdict(set)
    for (a, b), w in zip(g.edges, g.weights):
        if a == b and not loops:
            continue
        into[b] += w if weighted else 1
        after[a].add(b)
    seen = {v for v in range(g.n) if into[v] == 0}
    todo = list(seen)
    while todo:
        new = after[todo.pop()] - seen
        seen |= new
        todo += new
    return len(seen) < g.n


def shortest(g: Network, start: int, loops=True) -> tuple[dict, list] | None:
    """The distances from a node (the weights as lengths, along the arcs) with the arcs, those of an edge without directions both
    ways; None where a walk from it comes round to a length below any."""
    arcs = [(a, b, w) for (a, b), w in zip(g.edges, g.weights) if loops or a != b]
    arcs += [] if g.directed else [(b, a, w) for a, b, w in arcs]
    dist = {start: Fraction(0)}
    for _ in range(g.n + 1):
        moved = False
        for a, b, w in arcs:
            if a in dist and (b not in dist or dist[a] + w < dist[b]):
                dist[b], moved = dist[a] + w, True
        if not moved:
            return dist, arcs
    return None


def ring_of_length_0(g: Network, to_last=False) -> bool:
    """Whether shortest paths from the first node can go round a cycle of length 0 (with `to_last`: those to the last node), one
    that does not pass the first node, at which every path starts."""
    if g.n == 0 or not any(w <= 0 for *_ab, w in g.ties) or (found := shortest(g, 0, loops=False)) is None:
        return False
    dist, arcs = found
    before = defaultdict(set)
    for a, b, w in arcs:
        if b != 0 and a in dist and dist[a] + w == dist[b]:
            before[b].add(a)
    keep = set(dist)
    if to_last:
        keep = {g.n - 1} & set(dist)
        todo = list(keep)
        while todo:
            new = before[todo.pop()] - keep
            keep |= new
            todo += new
    after, into = defaultdict(list), {v: len(before[v] & keep) for v in keep}
    for v in keep:
        for a in before[v] & keep:
            after[a].append(v)
    free, seen = [v for v in keep if not into[v]], 0
    while free:
        seen += 1
        for v in after[free.pop()]:
            into[v] -= 1
            if not into[v]:
                free.append(v)
    return seen < len(keep)


def ways_out(g: Network) -> tuple[dict, dict]:
    """{node: {node: the weight a walk goes there by}} and the weights that leave each node, added up; a loop once."""
    to, out = defaultdict(lambda: defaultdict(Fraction)), defaultdict(Fraction)
    for (a, b), w in zip(g.edges, g.weights):
        for x, y in ((a, b),) if g.directed or a == b else ((a, b), (b, a)):
            to[x][y] += w
            out[x] += w
    return to, out


def walk_gets_stuck(g: Network, moves=6, walks=200) -> bool:
    """Whether walks from the first node, each step drawn by the weights, come to a node that no weight leaves before their last move:
    all `walks` of them miss it with a probability below 1e-9."""
    if g.n == 0 or _negative_somewhere(g):
        return False
    to, out = ways_out(g)
    at, stuck = {0: 1.0}, False
    for _ in range(moves):
        then = defaultdict(float)
        for v, p in at.items():
            stuck |= out[v] == 0
            for u, w in to[v].items() if out[v] else ():
                if w:
                    then[u] += p * float(w / out[v])
        at = then
    return stuck and sum(at.values()) ** walks < 1e-9


def crossed_once_in_1e9_steps(g: Network) -> bool:
    """Whether some two parts of the network, all of whose ties are read both ways, are joined by ties of which even the heaviest is
    0, or below 1e-9 of all weight, each tie counted from both ends. A random walk that goes along a tie in proportion to its weight is in
    the long run on such a tie once in more than 1e9 steps. The heaviest spanning tree shows it: its lightest tie is the heaviest
    between the two parts that it joins, and no two parts have a lighter heaviest."""
    of = list(range(g.n))

    def find(v):
        while of[v] != v:
            of[v] = of[of[v]]
            v = of[v]
        return v
    ties, least = sorted(((float(w), a, b) for a, b, w in g.ties), reverse=True), None
    if not ties or ties[-1][0] < 0:
        return False
    for w, a, b in ties:
        x, y = find(a), find(b)
        if x != y:
            of[x], least = y, w
    return least is not None and (least == 0 or least < 1e-9 * 2 * math.fsum(w for w, _a, _b in ties))


def length_below(g: Network, share=1e-9) -> bool:
    """Whether the shortest edge between two nodes is below `share` of the largest distance, all edges having a length above 0."""
    near = defaultdict(dict)
    for a, b, w in g.ties:
        for x, y in ((a, b),) if g.directed else ((a, b), (b, a)):
            near[x][y] = min(float(w), near[x].get(y, math.inf))
    lengths = [w for d in near.values() for w in d.values()]
    if not lengths or min(lengths) <= 0 or min(lengths) >= share * sum(lengths):
        return False
    enough = min(lengths) / share
    for s in range(g.n):
        dist, todo = {}, [(0.0, s)]
        while todo:
            d, v = heapq.heappop(todo)
            if v in dist:
                continue
            if d > enough:
                return True
            dist[v] = d
            for u, w in near[v].items():
                if u not in dist:
                    heapq.heappush(todo, (d + w, u))
    return False


def nilpotent_iteration_unfinished(g: Network, steps=100_000, tol=1e-14) -> bool:
    """Whether the power iteration x <- x + A^T x, made of length 1 after each step, is still moving after `steps` steps on a digraph
    without a cycle, by n tol or more over all nodes: NetworkX's rule to stop. A is nilpotent there, so step k is the sum of
    C(k, j) (A^T)^j x over the lengths j of the walks, and the last step is read off that, in whole numbers. It moves by about 1 / k^2,
    and 100,000 steps are enough on a star of some thousand nodes, not on a small network."""
    if not g.directed or not g.edges or not acyclic(g):
        return False
    arcs, x, walks = {(a, b) for a, b, _w in g.ties}, [1] * g.n, []
    while any(x):                                        # the walks of j arcs that end at each node
        walks.append(x)
        x, last = [0] * g.n, x
        for a, b in arcs:
            x[b] += last[a]

    def at(k: int) -> list[float]:
        total, pick = [0] * g.n, 1
        for j, w in enumerate(walks):
            total = [t + pick * v for t, v in zip(total, w)]
            pick = pick * (k - j) // (j + 1)
        most = max(total)
        y = [t / most for t in total]
        length = math.sqrt(math.fsum(t * t for t in y))
        return [t / length for t in y]
    return math.fsum(abs(p - q) for p, q in zip(at(steps), at(steps - 1))) >= g.n * tol


def error_model_without_maximum(g: Network) -> bool:
    """Whether every other node of a digraph is tied to one and the same node and to no other, or it to each of them and none of them
    to any, and that node lies off the line of the others in the data of our scripts' network models (y = 7 v mod 11, x = 3 v mod 5).
    In y = a + b x + e, e = rho W e + nu, the others then share the term rho e_c of the centre c, a second constant. The best fit
    takes e_c to 0 and rho without end, and none is reached; on the line rho may be anything. With one more node that has no tie the
    constant is held, and there is a maximum.
    With the ties the other way only e_c = rho mean(e of the others) + nu_c has rho, and at the best fit of the others that mean is 0:
    the nearer it is to 0 and the larger rho, the smaller nu_c, and again none is reached."""
    ties = {(a, b) for a, b, _w in g.ties}
    if not g.directed or g.n < 3 or len(ties) != g.n - 1:
        return False
    side = next((k for k in (1, 0) if len({t[k] for t in ties}) == 1), None)
    if side is None:
        return False
    c = next(iter(ties))[side]
    x, y = [3 * v % 5 for v in range(g.n)], [7 * v % 11 for v in range(g.n)]
    rest = [v for v in range(g.n) if v != c]
    mx, my = Fraction(sum(x[v] for v in rest), len(rest)), Fraction(sum(y[v] for v in rest), len(rest))
    sxx = sum((x[v] - mx) ** 2 for v in rest)
    return sxx != 0 and y[c] != my + sum((x[v] - mx) * (y[v] - my) for v in rest) / sxx * (x[c] - mx)


def one_path(g: Network) -> bool:
    """Whether the network is one path, whatever the directions: in one piece, two nodes with one neighbour and the others with two."""
    near = defaultdict(set)
    for a, b, _w in g.ties:
        near[a].add(b)
        near[b].add(a)
    return g.n > 1 and pieces(g, g.ties) == 1 and sorted(map(len, near.values())) == [1, 1] + [2] * (g.n - 2)


def one_arc(g: Network) -> bool:
    """Whether a digraph has one arc and no more, as a matrix of lengths holds it: of parallel arcs the shortest, and none where that is 0."""
    return g.directed and sum(min(ws) != 0 for ws in g.pairs().values()) == 1


def attenuated_walks_grow(g: Network, steps=30, alpha=0.5) -> bool:
    """Whether in a digraph without a cycle the walks of k arcs, each weighed by the product of its weights and alpha^k, add up to more
    and more for over `steps` steps running. Their sum over all k ends all the same: no walk is longer than n - 1 arcs. graph-tool refused
    all but one of 9,131 such random networks of 25 to 119 nodes (F488)."""
    if not g.directed or g.n <= steps or any(w < 0 for w in g.weights) or not acyclic(g):
        return False
    arcs = [(a, b, alpha * float(w)) for a, b, w in g.ties]
    x, run = [1 / g.n] * g.n, 0
    while True:
        new = [0.0] * g.n
        for a, b, w in arcs:
            new[b] += w * x[a]
        size = math.fsum(new)
        if size <= 1:                   # x adds up to 1: these walks are no more than those before
            run = 0
            if size == 0:
                return False
        else:
            run += 1
            if run > steps:
                return True
        x = [y / size for y in new]


def flat_profile(g: Network) -> bool:
    """Whether the ties of some node to all the others but one, there and back, are all there or all not (isolates and parallel
    edges left out): its correlation with that one is 0 / 0."""
    ties = defaultdict(lambda: defaultdict(int))
    for a, b in {(x, y) for a, b, _w in g.ties for x, y in (((a, b),) if g.directed else ((a, b), (b, a)))}:
        ties[a][b] += 1
        ties[b][a] += 1
    n = len(ties)
    for to in ties.values():
        counts = {*to.values()} | ({0} if len(to) < n - 1 else set())
        if any(sum(to.values()) - k in (0, 2 * (n - 2)) for k in counts):
            return True
    return False


def cliques(g: Network, work=100_000) -> tuple[int, int] | None:
    """(the number of maximal cliques of the simple network without directions, their members added up), counted and not listed:
    the cliques of nodes that fall into parts, every node of one tied to every node of another, are those of the parts put together. None
    after `work` steps."""
    near, steps, known = [0] * g.n, 0, {}
    for a, b, _w in g.ties:
        near[a] |= 1 << b
        near[b] |= 1 << a

    def ones(s):
        while s:
            low = s & -s
            yield low.bit_length() - 1
            s ^= low

    def count(may, out):
        """Of the cliques within `may` to which no other node of `may` and none of `out` can be added."""
        nonlocal steps
        if (may, out) in known:
            return known[may, out]
        steps += 1
        if steps > work:
            raise OverflowError
        number, members, left, first = 1, 0, may | out, (may, out)
        while left and number:
            part = todo = left & -left
            while todo:
                v = (todo & -todo).bit_length() - 1
                new = left & ~near[v] & ~part
                part |= new
                todo = todo & (todo - 1) | new
            left &= ~part
            p, x = may & part, out & part
            if not p:
                number = members = 0
            elif p & (p - 1) or x:
                c = m = 0
                pivot = max(ones(part), key=lambda u: (p & near[u]).bit_count())
                for v in ones(p & ~near[pivot]):
                    a, b = count(p & near[v], x & near[v])
                    c, m = c + a, m + a + b
                    p, x = p & ~(1 << v), x | 1 << v
                number, members = number * c, members * c + number * m
            else:
                members += number
        known[first] = number, members
        return known[first]
    try:
        return count((1 << g.n) - 1, 0) if g.n else (0, 0)
    except OverflowError:
        return None


def cliques_have_members(g: Network, least=120_000_000) -> bool:
    """Whether the maximal cliques of the simple network without directions have `least` members in all, counted within the work of
    `cliques`. With d the degeneracy there are at most (n - d) 3^(d / 3) of them
    (harness/oracles/relations_pyigraph_oracle.py names the source of that bound), of d + 1 members at most."""
    d = degeneracy(g)
    if (g.n - d) * 3 ** (d / 3) * (d + 1) < least:
        return False
    found = cliques(g)
    return found is not None and found[1] >= least


def dense_beyond_counting(g: Network, least=Fraction(7, 8)) -> bool:
    """Whether at least 7/8 of the pairs of the nodes with ties are tied, in the simple network without directions, and `cliques` does not
    get to the end of its maximal cliques. A network with every pair tied is dense too and has one."""
    pairs = {(min(a, b), max(a, b)) for a, b, _w in g.ties}
    k = len({v for e in pairs for v in e})
    return k > 1 and Fraction(2 * len(pairs), k * (k - 1)) >= least and cliques(g) is None


def clique_and_independent_set(g: Network, least=327) -> bool:
    """Whether a set of nodes all tied and a set of nodes without a tie among them, found here one node at a time, have `least`
    nodes together, in the simple network without directions. A search that sets one node apart and goes on among its neighbours or
    among the others, one call inside the other, has gone as deep as the two sets it has built; the sets share one node at most."""
    if g.n < least:
        return False
    nbrs = [set() for _ in range(g.n)]
    for a, b, _w in g.ties:
        nbrs[a].add(b)
        nbrs[b].add(a)
    degree, left, apart = [len(x) for x in nbrs], [True] * g.n, 0
    heap = [(d, v) for v, d in enumerate(degree)]
    heapq.heapify(heap)
    while heap:                                 # the node of fewest ties among those left, then without it and its neighbours
        d, v = heapq.heappop(heap)
        if not left[v] or d != degree[v]:
            continue
        apart += 1
        for u in (v, *nbrs[v]):
            if left[u]:
                left[u] = False
                for w in nbrs[u]:
                    if left[w]:
                        degree[w] -= 1
                        heapq.heappush(heap, (degree[w], w))
    first = max(range(g.n), key=lambda v: len(nbrs[v]))
    tied, among = 1, set(nbrs[first])
    while among:                                # the node of most ties among those tied to all so far
        v = max(among, key=lambda x: (len(nbrs[x] & among), -x))
        tied, among = tied + 1, among & nbrs[v]
    return apart + tied - 1 >= least


def typed_event_numbers(g: Network, least=60_000_000) -> bool:
    """Whether the events drawn from the edges (harness/oracles/r_rem.R: one, two or three of each edge that is no loop, by its place),
    times the ordered pairs of nodes, times the two types of event, are `least` numbers: what a statistic stated once per type holds."""
    events = sum(1 + (7 * e + 3) % 3 for e, (a, b) in enumerate(g.edges) if a != b)
    return events * g.n * (g.n - 1) * 2 >= least


def leading_parts_in_a_row(g: Network, most=400) -> bool:
    """Whether two strongly connected parts of a digraph of at most `most` nodes have its largest eigenvalue, above 0, and one of
    them reaches the other: the matrix of the numbers of arcs, a loop once, has a block of size two or more there, and a power
    iteration x <- x + A^T x nears the vector as 1 over the number of steps, by 1 over its square from step to step. The eigenvalues
    of the parts are worked out in doubles and held equal within 1e-9 of the largest."""
    if not g.directed or not 1 < g.n <= most:
        return False
    import numpy as np
    a = np.zeros((g.n, g.n))
    for s, t in g.edges:
        a[s, t] += 1
    out, into = [np.flatnonzero(row) for row in a], [np.flatnonzero(col) for col in a.T]
    done, order = [False] * g.n, []
    for s in range(g.n):                    # the nodes in the order in which a search in depth leaves them
        work = [] if done[s] else [(s, iter(out[s]))]
        done[s] = True
        while work:
            v, rest = work[-1]
            w = next((int(x) for x in rest if not done[x]), None)
            if w is None:
                order.append(work.pop()[0])
            else:
                done[w] = True
                work.append((w, iter(out[w])))
    part = [-1] * g.n
    parts: list[list[int]] = []
    for s in reversed(order):               # against the arcs from the last one left: one part at a time, a part before those it reaches
        if part[s] < 0:
            part[s], todo = len(parts), [s]
            for v in todo:
                for w in into[v]:
                    if part[w] < 0:
                        part[w] = len(parts)
                        todo.append(int(w))
            parts.append(todo)
    top = [max((float(z.real) for z in np.linalg.eigvals(a[np.ix_(p, p)]) if abs(z.imag) <= 1e-9), default=0.0) for p in parts]
    best = max(top)
    if best <= 1e-9:
        return False
    lead = [abs(x - best) <= 1e-9 * best < math.inf for x in top]
    after = [False] * len(parts)            # whether a leading part is reached from the part
    for i in reversed(range(len(parts))):
        for v in parts[i]:
            for w in out[v]:
                j = part[w]
                if j != i and (lead[j] or after[j]):
                    after[i] = True
    return any(lead[i] and after[i] for i in range(len(parts)))


def ways_round(g: Network, twos=36) -> bool:
    """Whether some block of the network (without directions: no node of it alone holds it together; with them: a strongly connected
    part), parallel ties once and loops left out, has choices for a walk that multiply to 2^twos: at each node the ties it has there but
    the one it came by, with directions the arcs out. The cycles of it grow with that number, and no bound of them is claimed."""
    near = [set() for _ in range(g.n)]
    for a, b, _w in g.ties:
        near[a].add(b)
        if not g.directed:
            near[b].add(a)
    if g.directed:
        back = [set() for _ in range(g.n)]
        for a in range(g.n):
            for b in near[a]:
                back[b].add(a)

        def reach(v, to):
            seen, work = {v}, [v]
            while work:
                work += (new := to[work.pop()] - seen)
                seen |= new
            return seen
        left, blocks = set(range(g.n)), []
        while left:
            v = next(iter(left))
            blocks.append(reach(v, near) & reach(v, back))
            left -= blocks[-1]
        return any(sum(math.log2(max(1, len(near[v] & x))) for v in x) >= twos for x in blocks)
    at, low, choices = {}, {}, 0.0
    for s in range(g.n):                    # Hopcroft and Tarjan's search in depth, its ties on a stack
        work, ties = [] if s in at else [(s, -1, iter(near[s]))], []
        at.setdefault(s, len(at))
        low.setdefault(s, at[s])
        while work:
            v, up, rest = work[-1]
            w = next((x for x in rest if x != up), None)
            if w is None:
                work.pop()
                if up >= 0:
                    low[up] = min(low[up], low[v])
                    if low[v] >= at[up]:
                        ends: dict = defaultdict(int)
                        while True:
                            a, b = ties.pop()
                            ends[a] += 1
                            ends[b] += 1
                            if (a, b) == (up, v):
                                break
                        choices = max(choices, sum(math.log2(max(1, k - 1)) for k in ends.values()))
            elif w not in at:
                at[w] = low[w] = len(at)
                ties.append((v, w))
                work.append((w, v, iter(near[w])))
            elif at[w] < at[v]:
                ties.append((v, w))
                low[v] = min(low[v], at[w])
    return choices >= twos


def strong_part_of(g: Network, arcs=620, one_way=False) -> bool:
    """Whether the nodes of some strongly connected part of a digraph have `arcs` arcs among them, parallel ones once and loops left out,
    at least four for each of them, since a sparser part has few cycles to cut,
    and the part is no complete digraph, whose answer is one of each two arcs whatever the order of the nodes; `one_way`: and some arc of it is
    without its opposite."""
    out, into = [set() for _ in range(g.n)], [set() for _ in range(g.n)]
    for a, b, _w in g.ties:
        out[a].add(b)
        into[b].add(a)
    if not g.directed or sum(map(len, out)) < arcs:
        return False
    done, order = [False] * g.n, []
    for s in range(g.n):                    # the nodes in the order in which a search in depth leaves them
        work = [] if done[s] else [(s, iter(out[s]))]
        done[s] = True
        while work:
            v, rest = work[-1]
            w = next((x for x in rest if not done[x]), None)
            if w is None:
                order.append(work.pop()[0])
            else:
                done[w] = True
                work.append((w, iter(out[w])))
    part = [-1] * g.n
    for s in reversed(order):               # and from the last of them against the arcs: each search is a part
        work = [s] if part[s] < 0 else []
        while work:
            v = work.pop()
            if part[v] < 0:
                part[v] = s
                work += (x for x in into[v] if part[x] < 0)
    count, size, single = defaultdict(int), defaultdict(int), set()
    for a in range(g.n):
        size[part[a]] += 1
        for b in out[a]:
            if part[a] == part[b]:
                count[part[a]] += 1
                if a not in out[b]:
                    single.add(part[a])
    return any(k >= max(arcs, 4 * size[p]) and k < size[p] * (size[p] - 1) and (p in single or not one_way) for p, k in count.items())


def attenuated_walks_swell(g: Network, size=11, alpha=0.5) -> bool:
    """Whether in a digraph without a cycle the walks of some number k of arcs, each weighed as in attenuated_walks_grow, add up to 10^size
    times those of none. Their sum over all k ends all the same."""
    if not g.directed or g.n == 0 or any(w < 0 for w in g.weights) or not acyclic(g):
        return False
    arcs = [(a, b, alpha * float(w)) for a, b, w in g.ties]
    x, height = [1 / g.n] * g.n, 0.0
    for _ in range(g.n):
        new = [0.0] * g.n
        for a, b, w in arcs:
            new[b] += w * x[a]
        whole = math.fsum(new)
        if whole == 0:
            return False
        height += math.log10(whole)
        if height >= size:
            return True
        x = [y / whole for y in new]
    return False


def isolates_change_parity(g: Network, ways=10 ** 9) -> bool:
    """Whether the nodes without an edge, each labelled by its number modulo 2, are not as many of each label once the nodes are numbered
    the other way round, so that no numbering takes the network to its copy, while those of a label can be laid on those of the copy, as far as they
    go, in `ways` ways."""
    bare = set(range(g.n)) - {v for e in g.edges for v in e}
    even = sum(v % 2 == 0 for v in bare)
    odd = len(bare) - even
    return g.n % 2 == 0 and even != odd and math.perm(max(even, odd), min(even, odd)) ** 2 >= ways


def radius_not_enclosed(g: Network) -> bool:
    """Whether harness/spectral_radius.py, which every script asks, ends at its limit of steps before its two bounds on the largest eigenvalue meet, and
    so gives none. On a long directed ring whose weights are far apart they close in slowly."""
    harness = str(Path(__file__).resolve().parents[1] / "harness")
    if harness not in sys.path:
        sys.path.append(harness)            # as its modules name each other
    import spectral_radius
    try:
        spectral_radius.of_ties(g.n, [a for a, _b in g.edges] + [b for a, b in g.edges if not g.directed and a != b],
                                [b for _a, b in g.edges] + [a for a, b in g.edges if not g.directed and a != b],
                                [float(w) for w in g.weights] + [float(w) for (a, b), w in zip(g.edges, g.weights) if not g.directed and a != b])
    except spectral_radius.unit.Declined as e:
        return "is enclosed only between" in str(e)
    return False


CONDITIONS = {
    "no_tie": lambda g: not g.ties,                                                       # no edge between two different nodes
    "no_tie_first_bare": lambda g: g.n > 0 and not g.ties and not any(a == 0 for a, _b in g.edges),     # nor a loop at the first node
    "ties_on_one_side": lambda g: bool(g.ties) and not any((a - b) % 2 for a, b in g.edges),   # no tie joins an even and an odd node
    "all_weights_0": lambda g: g.weighted and bool(g.edges) and not any(g.weights),
    "tie_weights_0": lambda g: g.weighted and not any(w for _a, _b, w in g.ties),         # every edge between two nodes, or none
    "no_weight_above_0": lambda g: g.weighted and not any(w > 0 for w in g.weights),
    "weights_sum_to_0": lambda g: g.weighted and sum(g.weights) == 0,
    "edges_sum_to_0": lambda g: g.weighted and bool(g.edges) and sum(g.weights) == 0,
    "pair_sums_to_0": lambda g: g.weighted and any(sum(ws) == 0 for ws in g.pairs().values()),
    "pair_sums_below_0": lambda g: g.weighted and any(sum(ws) < 0 for ws in g.pairs().values()),
    "strength_0": lambda g: g.weighted and any(s == 0 for d in g.strengths() for s in d.values()),
    "strength_below_0": lambda g: g.weighted and any(s < 0 for d in g.strengths() for s in d.values()),
    "tie_weight_0": lambda g: g.weighted and any(w == 0 for _a, _b, w in g.ties),
    "tie_weight_below_0": lambda g: g.weighted and any(w < 0 for _a, _b, w in g.ties),
    "connected": lambda g: g.n > 0 and pieces(g, g.ties) == 1,                              # in one piece, whatever the directions
    "apart_without_0": lambda g: g.weighted and pieces(g, [t for t in g.ties if t[2]]) > 1,      # the edges of weight 0 taken away
    "triangle": triangle,
    "reaches_at_0": lambda g: g.weighted and reaches_at_0(g),
    "mean_degree_over_80": lambda g: 2 * len(pairs := {(min(a, b), max(a, b)) for a, b, _w in g.ties if a != b}) > 80 * len({v for e in pairs for v in e}),
    "degeneracy_over_60": lambda g: g.n > 61 and degeneracy(g) > 60,
    "negative_closed_walk": lambda g: g.weighted and negative_closed_walk(g),
    "negative_closed_walk_ties": lambda g: g.weighted and negative_closed_walk(g, loops=False),      # without the loops
    "negative_closed_walk_strength": lambda g: g.weighted and negative_closed_walk(g, True),
    "not_from_basal": lambda g: g.directed and not_from_basal(g, False),
    "not_from_basal_ties": lambda g: g.directed and not_from_basal(g, False, loops=False),
    "not_from_basal_weighted": lambda g: g.directed and not_from_basal(g, True),
    "returned_arc": lambda g: g.directed and bool({(b, a) for a, b, _w in g.ties} & {(a, b) for a, b, _w in g.ties}),
    "one_path": one_path,
    "one_arc": one_arc,
    "attenuated_walks_grow": attenuated_walks_grow,
    "attenuated_walks_swell": attenuated_walks_swell,
    "radius_not_enclosed": radius_not_enclosed,
    "attenuated_walks_swell_at_080": lambda g: attenuated_walks_swell(g, 4, 0.8),
    "acyclic": lambda g: g.directed and acyclic(g),
    "nilpotent_iteration_unfinished": nilpotent_iteration_unfinished,
    "error_model_without_maximum": error_model_without_maximum,
    "acyclic_with_an_arc": lambda g: g.directed and bool(g.edges) and acyclic(g),
    "first_without_tie": lambda g: g.n > 0 and not any(0 in (a, b) for a, b, _w in g.ties),
    "no_arc_from_even": lambda g: not any(a % 2 == 0 or not g.directed and b % 2 == 0 for a, b in g.edges),   # nor an edge at one
    "no_edge_at_even": lambda g: not any(a % 2 == 0 or b % 2 == 0 for a, b in g.edges),
    "out_strength_0": lambda g: g.weighted and any(out == 0 for out in g.strengths()[0].values()),     # of a node that has an edge
    "crossed_once_in_1e9_steps": lambda g: g.weighted and crossed_once_in_1e9_steps(g),
    "weights_1e7_apart": lambda g: g.weighted and (w := [abs(x) for x in g.weights if x]) != [] and max(w) >= 10**7 * min(w),
    "length_below_1e-9_of_a_distance": lambda g: g.weighted and length_below(g),
    "negative_closed_walk_from_ends": lambda g: g.weighted and any(w < 0 for w in g.weights) and any(shortest(g, v) is None for v in {0, g.n - 1}),
    "ring_of_length_0": lambda g: g.weighted and ring_of_length_0(g),
    "ring_of_length_0_to_last": lambda g: g.weighted and ring_of_length_0(g, True),
    "walk_gets_stuck": lambda g: g.weighted and walk_gets_stuck(g),
    "flat_profile": flat_profile,
    "cliques_of_120_million_members": cliques_have_members,
    "dense_beyond_counting": dense_beyond_counting,
    "cliques_beyond_counting": lambda g: cliques(g) is None,        # the work of `cliques` ends before its maximal cliques do
    "clique_and_independent_set_of_327": clique_and_independent_set,
    "typed_event_numbers_of_60_million": typed_event_numbers,
    "leading_parts_in_a_row": leading_parts_in_a_row,
    "isolates_change_parity": isolates_change_parity,
    "strong_part_of_500_arcs": lambda g: strong_part_of(g, 500, True),
    "strong_part_of_620_arcs": strong_part_of,
    "ways_round_2_36": ways_round,
}


def met(names, n: int, directed: bool, edges: list, weights: list | None) -> set[str]:
    """Those of the conditions `names` that the network meets."""
    g = Network(n, directed, edges, weights)
    return {k for k in names if CONDITIONS[k](g)}


def _negative_somewhere(g: Network) -> bool:
    return any(w < 0 for w in g.weights)


def constraints_of_0(g: Network, shares: bool) -> bool:
    """Whether some node of two contacts or more has the constraint 0 by each of them: its tie values add up to 0 and it has no
    shares of them, or, with `shares`, they do not, and at each contact the shares p_ij and p_iq p_qj add up to 0."""
    cells: list[dict] = [defaultdict(Fraction) for _ in range(g.n)]
    for a, b, w in g.ties:
        cells[a][b] += w
        cells[b][a] += w
    total = [sum(x.values()) for x in cells]

    def p(a, b):
        return cells[a].get(b, Fraction(0)) / total[a] if total[a] else 0
    for i, row in enumerate(cells):
        contacts = [j for j, x in row.items() if x]
        if len(contacts) > 1 and bool(total[i]) == shares and not any(
                p(i, j) + sum(p(i, q) * p(q, j) for q in contacts if q != j) for j in contacts):
            return True
    return False


# What a script says itself of a network it has no value on ("declined: no nodes"), each with what must then be so. Said of a network where it
# is not, the reason hides that the script lost a value, whatever line of stops.tsv lists the words.
# An edge of weight 0 may be read as none, a self-loop as none, and a length as the weight or 1 over it.
SAID = [(re.compile(p), so) for p, so in (
    (r"^(?:the network has )?no (?:nodes\b|node(?=$|:))", lambda g, m: g.n == 0),
    (r"^one node\b", lambda g, m: g.n == 1),
    (r"^fewer than (two|three) nodes(?=$|:| have)", lambda g, m: g.n < {"two": 2, "three": 3}[m[1]]),
    (r"^more than (\d+) nodes(?=$|[:,;])", lambda g, m: g.n > int(m[1])),      # not "nodes between the pairs": a count of the work
    (r"^more than (\d+) edges(?=$|[:,;])", lambda g, m: len(g.edges) > int(m[1])),
    (r"^no edges: there is no neighbour to average over$",         # of a subset's entry: the even nodes, whichever end of an edge they are
     lambda g, m: not any(a % 2 == 0 or not g.directed and b % 2 == 0 for a, b in g.edges) or not any(b % 2 == 0 or not g.directed and a % 2 == 0 for a, b in g.edges)),
    (r"^(?:the graph has )?(?:no edges?\b(?!: there is no neighbour to average over$)|no ties?\b(?!,| or\b))", lambda g, m: not any(w for *_ab, w in g.ties)),
    (r"^a negative (?:weight|length)\b", lambda g, m: _negative_somewhere(g)),
    (r"^a negative weight: the tie values of a node add up to 0\b", lambda g, m: constraints_of_0(g, False)),
    (r"^a negative weight: a node's constraint by each of its contacts is 0\b", lambda g, m: constraints_of_0(g, True)),
    (r"^a (?:strength|capacity) below 0\b", lambda g, m: _negative_somewhere(g)),
    (r"^a cycle of negative length\b", lambda g, m: negative_closed_walk(g) or negative_closed_walk(g, True)),
    (r"^parallel edges:", lambda g, m: any(len(ws) > 1 for ws in g.pairs().values())),
    (r"^a (?:self-)?loop:", lambda g, m: any(a == b for a, b in g.edges)),
    (r"^(?:a resistance of 0|every weight 0)\b", lambda g, m: 0 in g.weights),
    (r"^(?:the weights|the arcs) (?:add up to|weigh) 0\b", lambda g, m: sum(g.weights) == 0 or not g.ties),
    (r"^fractional weights\b", lambda g, m: any(w.denominator != 1 for w in g.weights)),
    (r"^a weight of 0 or below\b", lambda g, m: any(w <= 0 for w in g.weights)),
    (r"^two nodes at distance 0\b", lambda g, m: any(w <= 0 for *_ab, w in g.ties)),
    (r"^no cycle\b", lambda g, m: acyclic(g, True) if g.directed else not any(g.weights)),
    (r"^more than one component\b", lambda g, m: parts(g) > 1 or pieces(g, [t for t in g.ties if t[2]]) > 1),
)]


def parts(g: Network) -> int:
    """The number of components without directions."""
    top = list(range(g.n))

    def find(v):
        while top[v] != v:
            top[v] = v = top[top[v]]
        return v

    for a, b in g.edges:
        top[find(a)] = find(b)
    return len({find(v) for v in range(g.n)})


def untrue(words, n: int, directed: bool, edges: list, weights: list | None) -> set[str]:
    """Those of the reasons `words` ("declined: no nodes") that the network shows to be wrong."""
    asked = [(x, m, so) for x in words if x.startswith("declined: ") for p, so in SAID if (m := p.match(x.removeprefix("declined: ")))]
    g = Network(n, directed, edges, weights) if asked else None
    return {x for x, m, so in asked if not so(g, m)}
