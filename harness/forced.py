"""Where a method leaves no choice: the networks on which every correct run of it returns one answer.

Several entries carry the answer of a procedure that leaves something open: which of two equal gains goes first,
which of several maximum matchings, in which direction a ring is written. On most networks that choice changes the
answer and no tool's is the reference. On some it cannot, and there the answer is established. This module decides
it from the method, in whole numbers and fractions, never from the agreement of tools. Each rule returns the answer,
or raises Open with the reason: the method leaves a choice here, or the rule does not decide it within its limits.
The definition oracles write the answers; the networks they hold on are the definition block's `only_on` and the
tool's `held_on`, which scripts/forced_answers.py compares with these rules.

    merges             every order of the tied merges is followed to its end (greedy modularity)
    one_quality        one partition alone has no merge of two groups that raises the quality (Louvain)
    label_propagation  every colouring and every order, a superset of the runs, ends in one partition
    kernighan_lin      every tied pair and every equally good prefix is followed to its end
    the others         the object asked for is the only one of its kind (a matching, a factor, a triple, a clique)
"""
from __future__ import annotations

import itertools
import math
import sys
from decimal import Decimal
from fractions import Fraction

import unit

STATES = 10_000         # sets of communities or labels a search may visit before it gives up
STEPS = 50_000          # and exchanges, or parts of a matching


class Open(unit.Declined):
    """No answer by the rule, and why."""


def simple(n: int, src, tgt) -> list[set]:
    """Neighbour sets of the simple undirected graph (loops dropped, parallel edges once)."""
    adj = [set() for _ in range(n)]
    for a, b in zip(src, tgt):
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    return adj


def pairs_of(adj) -> list[tuple[int, int]]:
    return [(v, w) for v in range(len(adj)) for w in sorted(adj[v]) if v < w]


def components(adj) -> list[list[int]]:
    seen, out = set(), []
    for s in range(len(adj)):
        if s not in seen:
            seen.add(s)
            comp = [s]
            for v in comp:
                for w in sorted(adj[v] - seen):
                    seen.add(w)
                    comp.append(w)
            out.append(sorted(comp))
    return out


def complete(adj) -> bool:
    return all(len(a) == len(adj) - 1 for a in adj)


def labels(n: int, groups) -> list[int]:
    """The group of each node, the groups numbered by their first node."""
    lab = [0] * n
    for i, g in enumerate(sorted(groups, key=min)):
        for v in g:
            lab[v] = i
    return lab


def only(ends: set, what: str):
    if len(ends) != 1:
        raise Open(f"{what} end in {len(ends)} different answers or more")
    return next(iter(ends))


# ---- partitions ------------------------------------------------------------------------------------------------

def merges(adj, resolution=1, zero_is_open=True) -> list[int]:
    """The greedy merging of communities by modularity (Clauset, Newman and Moore 2004): join the two connected
    communities whose union raises it most, until none does. Open: which of several equal gains goes first and, with
    zero_is_open, whether a merge that changes nothing is made. A gain reads nothing of the other connected parts of
    the graph but the number of its edges, so each part is followed by itself."""
    res = Fraction(str(resolution))
    m2, p, q = sum(map(len, adj)), res.numerator, res.denominator
    degree = [len(a) for a in adj]
    rows = [sum(1 << w for w in a) for a in adj]
    groups = []
    for comp in components(adj):
        if one_group(adj, comp, p, q, m2):
            groups.append(set(comp))
            continue
        start = frozenset(1 << v for v in comp)
        ends, seen, todo = set(), {start}, [start]
        while todo and len(ends) < 2:
            state = todo.pop()
            comms = sorted(state)
            of = {c: [v for v in comp if c >> v & 1] for c in comms}
            deg = {c: sum(degree[v] for v in of[c]) for c in comms}
            best, at = 0, []
            for i, a in enumerate(comms):
                for c in comms[i + 1:]:
                    e = sum((rows[v] & c).bit_count() for v in of[a])
                    g = q * m2 * e - p * deg[a] * deg[c]
                    if e and g > best:
                        best, at = g, [(a, c)]
                    elif e and g == best:
                        at.append((a, c))
            if not best:
                ends.add(state)
            for a, c in at if best or zero_is_open else ():
                nxt = (state - {a, c}) | {a | c}
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
            if len(seen) > STATES:
                raise Open(f"not decided within {STATES} states")
        groups += [{v for v in comp if c >> v & 1} for c in only(ends, "the orders of its tied merges")]
    return labels(len(adj), groups)


def one_group(adj, comp, p, q, m2) -> bool:
    """Whether every union raises the modularity in a connected part whose nodes are all tied to each other: groups
    of a and b nodes gain a b (q m2 - p (n - 1)^2), so a procedure that merges ends with the part as one group."""
    k = len(comp) - 1
    return k > 0 and all(len(adj[v]) == k for v in comp) and q * m2 > p * k * k


def one_quality(n: int, src, tgt, directed: bool) -> list[int]:
    """The one partition in which no union of two groups raises the modularity, where Louvain's method stops
    (Blondel et al. 2008) whatever the order it visits the nodes in. A union that changes nothing leaves two such
    partitions, so it is open. Decided by listing the partitions, component by component."""
    adj = simple(n, src, tgt)
    arcs = {(a, b) for a, b in zip(src, tgt) if a != b}
    if not directed:
        arcs |= {(b, a) for a, b in arcs}
    out, into = [0] * n, [0] * n
    for a, b in arcs:
        out[a] += 1
        into[b] += 1
    groups = []
    for comp in components(adj):
        if len(arcs) == sum(map(len, adj)) and one_group(adj, comp, 1, 1, len(arcs)):
            groups.append(set(comp))
            continue
        if len(comp) > 9:
            raise Open("not decided: a connected part of more than 9 nodes has too many partitions to list")
        found = []

        def fits(parts):
            for x, y in itertools.combinations(parts, 2):
                e = sum((a in x and b in y) or (a in y and b in x) for a, b in arcs)
                d = [(sum(out[v] for v in s), sum(into[v] for v in s)) for s in (x, y)]
                if len(arcs) * e > d[0][0] * d[1][1] + d[0][1] * d[1][0]:
                    return False
            return True

        def grow(i, parts):
            if len(found) > 1:
                return
            if i == len(comp):
                if fits(parts):
                    found.append([set(p) for p in parts])
                return
            for p in list(parts):
                p.add(comp[i])
                grow(i + 1, parts)
                p.discard(comp[i])
            parts.append({comp[i]})
            grow(i + 1, parts)
            parts.pop()

        grow(0, [])
        if len(found) != 1:
            raise Open("several partitions have no union of two groups that raises the modularity")
        groups += found[0]
    return labels(n, groups)


def label_propagation(adj) -> list[int]:
    """Semi-synchronous label propagation (Cordasco and Gargano 2010): the colour classes of a proper colouring take
    turns, each node taking a label most frequent among its neighbours, keeping its own if that is one. Followed
    here for every set of nodes without a tie among them moving at once and every choice among equal labels, which
    takes in each colouring, order and rule for ties: one end of all of these is the end of every run."""
    n, groups = len(adj), []
    for comp in components(adj):
        if all(len(adj[v]) == len(comp) - 1 for v in comp):
            # All tied to each other: at a standstill no label has more nodes than another has, less one, so
            # there is only one.
            groups.append(set(comp))
            continue
        if len(comp) > 8:
            raise Open("not decided: a connected part of more than 8 nodes has too many runs to follow")
        near = {v: sorted(adj[v]) for v in comp}
        at = {v: i for i, v in enumerate(comp)}
        moving = [s for k in range(1, len(comp) + 1) for s in itertools.combinations(comp, k)
                  if not any(b in adj[a] for a, b in itertools.combinations(s, 2))]

        def canon(state):
            seen = {}
            return tuple(seen.setdefault(x, len(seen)) for x in state)

        start = tuple(range(len(comp)))
        seen, todo, ends = {start}, [start], set()
        while todo:
            state = todo.pop()
            takes = {}
            for v in comp:
                count = {}
                for w in near[v]:
                    count[state[at[w]]] = count.get(state[at[w]], 0) + 1
                top = max(count.values())
                if count.get(state[at[v]], 0) != top:
                    takes[v] = [x for x, c in count.items() if c == top]
            if not takes:
                ends.add(state)
                if len(ends) > 1:
                    raise Open("its colourings and ties can end in different partitions")
                continue
            for s in moving:
                move = [v for v in s if v in takes]
                if len(move) != len(s):
                    continue
                for new in itertools.product(*(takes[v] for v in move)):
                    nxt = list(state)
                    for v, x in zip(move, new):
                        nxt[at[v]] = x
                    nxt = canon(nxt)
                    if nxt not in seen:
                        seen.add(nxt)
                        todo.append(nxt)
            if len(seen) > STATES:
                raise Open(f"not decided within {STATES} states")
        end = only(ends, "its runs")
        groups += [{v for v in comp if end[at[v]] == x} for x in set(end)]
    return labels(n, groups)


def whole(weights) -> list[int]:
    """The weights as whole numbers in one unit: each is the decimal it is written as."""
    fr = [Fraction(Decimal(repr(float(w)))) for w in weights]
    unit_ = 1
    for f in fr:
        unit_ = unit_ * f.denominator // math.gcd(unit_, f.denominator)
    return [int(f * unit_) for f in fr]


def kernighan_lin(n: int, w: dict, side: set) -> list[int]:
    """The bisection of Kernighan and Lin (1970) from the two sides given; w: {(a, b): whole-number weight}, a < b.
    A pass exchanges, one after another, the pair of nodes not yet moved whose exchange lowers the cut most (or raises
    it least), and keeps the first k exchanges, k with the largest total; passes are made until none lowers the cut.
    Open: which of several best pairs goes first, and which of several best k is kept."""
    near = [{} for _ in range(n)]
    for (a, b), x in w.items():
        near[a][b] = near[b][a] = x
    visited = 0

    def one_pass(left):
        """The sides a pass from `left` can end in; `left` itself where it cannot lower the cut."""
        nonlocal visited
        d = [sum(x if (v in left) != (u in left) else -x for u, x in near[v].items()) for v in range(n)]
        # {(the side now, the nodes moved, the largest total so far): (total, the sides where it stood, D)}
        layer = {(left, frozenset(), 0): (0, {left}, tuple(d))}
        steps = min(len(left), n - len(left))
        results = {}
        for _ in range(steps):
            nxt = {}
            for (now, locked, best), (total, at, dd) in layer.items():
                free_a = [v for v in now if v not in locked]
                free_b = [v for v in range(n) if v not in now and v not in locked]
                top, pick = None, []
                for a in free_a:
                    na, da = near[a], dd[a]
                    for b in free_b:
                        g = da + dd[b] - 2 * na.get(b, 0)
                        if top is None or g > top:
                            top, pick = g, [(a, b)]
                        elif g == top:
                            pick.append((a, b))
                for a, b in pick:
                    visited += 1
                    if visited > STEPS:
                        raise Open(f"not decided within {STEPS} exchanges")
                    now2 = (now - {a}) | {b}
                    ne = list(dd)
                    for u, x in near[a].items():
                        ne[u] += 2 * x if u in now2 else -2 * x
                    for u, x in near[b].items():
                        ne[u] += -2 * x if u in now2 else 2 * x
                    t2 = total + top
                    stood = {now2} if t2 > best else at | {now2} if t2 == best else at
                    k = (now2, locked | {a, b}, max(best, t2))
                    nxt[k] = (t2, stood | nxt[k][1] if k in nxt else stood, tuple(ne))
            layer = nxt
        for (_now, _locked, best), (_t, at, _d) in layer.items():
            for s in ({left} if best == 0 else at):
                results[s] = best
        return set(results)

    ends, seen, todo = set(), {frozenset(side)}, [frozenset(side)]
    while todo:
        left = todo.pop()
        for s in one_pass(left):
            if s == left:
                ends.add(s)
            elif s not in seen:
                seen.add(s)
                todo.append(s)
        if len({frozenset((e, frozenset(range(n)) - e)) for e in ends}) > 1:
            break
    end = only(ends, "its tied exchanges")
    return labels(n, [g for g in (end, frozenset(range(n)) - end) if g])


# ---- matchings and factors ---------------------------------------------------------------------------------------

def greatest_matching(adj) -> list[int]:
    """Mates (-1: none) in a maximum matching, by augmenting paths through contracted odd cycles (Edmonds 1965)."""
    n = len(adj)
    mate = [-1] * n
    for v in range(n):                  # a first matching, to have fewer searches
        if mate[v] < 0:
            u = next((u for u in sorted(adj[v]) if mate[u] < 0), None)
            if u is not None:
                mate[u], mate[v] = v, u
    for root in range(n):
        if mate[root] >= 0:
            continue
        parent, base, even, queue = [-1] * n, list(range(n)), [False] * n, [root]
        even[root] = True
        end = -1

        def lowest(a, b):
            path = set()
            while True:
                a = base[a]
                path.add(a)
                if mate[a] < 0:
                    break
                a = parent[mate[a]]
            while base[b] not in path:
                b = parent[mate[base[b]]]
            return base[b]

        def mark(v, b, child, inside):
            while base[v] != b:
                inside |= {base[v], base[mate[v]]}
                parent[v] = child
                child = mate[v]
                v = parent[mate[v]]

        for v in queue:
            for u in sorted(adj[v]):
                if base[v] == base[u] or mate[v] == u:
                    continue
                if u == root or (mate[u] >= 0 and parent[mate[u]] >= 0):
                    b, inside = lowest(v, u), set()
                    mark(v, b, u, inside)
                    mark(u, b, v, inside)
                    for x in range(n):
                        if base[x] in inside:
                            base[x] = b
                            if not even[x]:
                                even[x] = True
                                queue.append(x)
                elif parent[u] < 0:
                    parent[u] = v
                    if mate[u] < 0:
                        end = u
                        break
                    even[mate[u]] = True
                    queue.append(mate[u])
            if end >= 0:
                break
        while end >= 0:
            v = parent[end]
            u, mate[end], mate[v] = mate[v], v, end
            end = u
    return mate


def factor(adj, k: int) -> set | None:
    """The edges of a spanning subgraph in which every node has k ties (k = 1 or 2), or None: a perfect matching,
    for k = 2 of the graph in which node v is one point per tie and its degree less 2 more joined to all of them
    (Tutte 1954)."""
    n = len(adj)
    if any(len(a) < k for a in adj) or n * k % 2:
        return None
    if k == 1:
        mate = greatest_matching(adj)
        return None if -1 in mate else {(v, mate[v]) for v in range(n) if v < mate[v]}
    point, big = {}, []
    for v in range(n):
        for w in sorted(adj[v]):
            point[v, w] = len(big)
            big.append(set())
    for (v, w), i in point.items():
        big[i].add(point[w, v])
    for v in range(n):
        for _ in range(len(adj[v]) - k):
            i = len(big)
            big.append({point[v, w] for w in adj[v]})
            for x in big[i]:
                big[x].add(i)
    mate = greatest_matching(big)
    return None if -1 in mate else {(v, w) for (v, w), i in point.items() if v < w and mate[i] == point[w, v]}


def only_factor(adj, k: int) -> list | None:
    """The one factor as sorted pairs, None where there is none; Open where there are several: leaving out one of its
    edges still leaves a factor."""
    if sum(map(len, adj)) > 2_000:
        raise Open("not decided above 1,000 ties")
    f = factor(adj, k)
    if f is None:
        return None
    for a, b in sorted(f):
        less = [set(x) for x in adj]
        less[a].discard(b)
        less[b].discard(a)
        if factor(less, k) is not None:
            raise Open(f"it has several {k}-factors")
    return sorted(f)


def only_bipartite_matching(adj, top: set) -> list[int]:
    """Mates (-1: none) in the one maximum matching of a graph whose edges join `top` to the rest. A second one differs
    from it along a cycle, or a path of even length from an unmatched node, whose ties are by turns out of the matching
    and in it (Berge 1957)."""
    mate = greatest_matching(adj)
    for one in (top, set(range(len(adj))) - top):
        step = {v: {mate[w] for w in adj[v] if w != mate[v] and mate[w] >= 0} for v in one}
        if any(step[v] for v in one if mate[v] < 0):
            raise Open("it has several maximum matchings (one leaves another node unmatched)")
        left = {v: set(s) for v, s in step.items()}
        while True:                     # what is left when nodes without a step are taken away holds a cycle
            done = {v for v, s in left.items() if not s & left.keys()}
            if not done:
                break
            for v in done:
                del left[v]
        if left:
            raise Open("it has several maximum matchings (one changes partners along a cycle)")
    return mate


def only_best_matching(adj, w: dict, key) -> list[tuple[int, int]]:
    """The pairs of the one matching whose sum of key(weight) (tuples, added place by place) is the greatest. Each
    connected part takes its nodes one by one, each matched to a later one or to none; the best of what is left
    depends on the nodes left alone."""
    out = []
    sys.setrecursionlimit(max(10_000, 4 * len(adj)))
    for comp in components(adj):
        order, left = [], set(comp)     # next the node that leaves the fewest nodes half dealt with
        edge = set()
        while left:
            v = min(edge & left or left, key=lambda v: (len((adj[v] & left) - edge), v))
            order.append(v)
            left.discard(v)
            edge |= adj[v] | {v}
        comp = order[::-1]
        at = {v: i for i, v in enumerate(comp)}
        memo = {0: ((0,) * len(key(0)), 1, None)}

        def best(mask):
            """(the greatest sum, how many matchings reach it, the last node's partner) on a set of nodes."""
            if mask in memo:
                return memo[mask]
            if len(memo) > STEPS:
                raise Open(f"not decided within {STEPS} parts")
            i = mask.bit_length() - 1
            v, rest = comp[i], mask & ~(1 << i)
            top, count, who = *best(rest)[:2], None
            for u in adj[v]:
                if rest >> at[u] & 1:
                    val, num, _ = best(rest & ~(1 << at[u]))
                    val = tuple(a + b for a, b in zip(val, key(w[min(u, v), max(u, v)])))
                    if val > top:
                        top, count, who = val, num, u
                    elif val == top:
                        count += num
            memo[mask] = top, count, who
            return memo[mask]

        mask = (1 << len(comp)) - 1
        if best(mask)[1] > 1:
            raise Open("several matchings are equally good")
        while mask:
            v, u = comp[mask.bit_length() - 1], best(mask)[2]
            mask &= ~(1 << at[v])
            if u is not None:
                mask &= ~(1 << at[u])
                out.append((min(u, v), max(u, v)))
    return sorted(out)


# ---- cliques, triples, embeddings -------------------------------------------------------------------------------

def maximal_cliques(adj) -> list[tuple[int, ...]]:
    """Every maximal clique, its nodes in order (Bron and Kerbosch 1973, with a pivot)."""
    out, todo = [], [((), set(range(len(adj))), set())]
    while todo:
        r, p, x = todo.pop()
        if not p:
            if not x and r:
                out.append(tuple(sorted(r)))
            continue
        pivot = max(p | x, key=lambda v: len(adj[v] & p))
        p, x = set(p), set(x)
        for v in sorted(p - adj[pivot]):
            todo.append(((*r, v), p & adj[v], x & adj[v]))
            p.discard(v)
            x.add(v)
    return sorted(out)


def chordal(adj) -> bool:
    """Whether every cycle of four nodes or more has a chord: nodes whose neighbours are all tied to each other can be
    taken away until none is left (Fulkerson and Gross 1965)."""
    left = {v: set(a) for v, a in enumerate(adj)}
    while left:
        v = next((v for v, a in left.items() if all(b in left[c] for b, c in itertools.combinations(a, 2))), None)
        if v is None:
            return False
        for w in left.pop(v):
            left[w].discard(v)
    return True


def only_asteroidal_triple(adj) -> tuple | None:
    """The one triple of nodes any two of which are joined by a path that keeps clear of the third and its neighbours
    (Lekkerkerker and Boland 1962), None where there is none."""
    n = len(adj)
    part = []
    for z in range(n):                  # the connected parts of the graph without z and its neighbours
        out = adj[z] | {z}
        lab = {}
        for s in range(n):
            if s in out or s in lab:
                continue
            lab[s], queue = s, [s]
            for v in queue:
                for w in adj[v] - out:
                    if w not in lab:
                        lab[w] = s
                        queue.append(w)
        part.append(lab)
    found = None
    for a in range(n):
        for b in range(a + 1, n):
            if b in adj[a]:
                continue
            for c in range(b + 1, n):
                if (c in part[a] and part[a].get(b) == part[a][c] and part[b].get(a) == part[b].get(c, -1)
                        and part[c].get(a) == part[c].get(b, -1)):
                    if found:
                        raise Open("it has several asteroidal triples")
                    found = (a, b, c)
    return found


def rings(adj, planar: bool, from_smallest: bool) -> list | None:
    """The one rotation system of a planar embedding, node by node, None where the graph is not planar. A node with
    three ties can be seen from behind, which turns its ring round, so there is one only where no node has more than two.
    Of two neighbours either can come first unless the ring starts at the smallest (from_smallest)."""
    if not planar:
        return None
    if max(map(len, adj), default=0) > (2 if from_smallest else 1):
        raise Open("a node's ring can be written in more than one way")
    return [sorted(a) for a in adj]
