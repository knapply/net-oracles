"""Known optima and published bounds that the object checks hold an answer to (runner/objects.py,
runner/standing.py): written from the definitions and the cited theorems, exact (whole numbers and
fractions), each search counted in steps and stopped with None once it has spent them. A None says that
the optimum is not established here, never anything about the answer.
"""
import heapq
import math
import random
from fractions import Fraction


class Spent(Exception):
    """A search has used the steps it was given."""


class Steps:
    def __init__(self, most):
        self.left = most

    def take(self, k=1):
        self.left -= k
        if self.left < 0:
            raise Spent


# ------------------------------------------------------------------ feedback sets

def _strong(succ):
    """The strongly connected components with a cycle (Tarjan 1972, without recursion), loops apart."""
    num, low, on, stack, out, count = {}, {}, set(), [], [], 0
    for root in succ:
        if root in num:
            continue
        work = [(root, iter(succ[root]))]
        num[root] = low[root] = count
        count += 1
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in num:
                    num[w] = low[w] = count
                    count += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(succ[w])))
                    break
                if w in on:
                    low[v] = min(low[v], num[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == num[v]:
                    comp = set()
                    while True:
                        w = stack.pop()
                        on.discard(w)
                        comp.add(w)
                        if w == v:
                            break
                    if len(comp) > 1:
                        out.append(comp)
    return out


def _reduce_directed(succ, pred):
    """Take every loop, drop nodes on no cycle, contract nodes with one way in or out (Levy and Low 1988):
    the number of nodes taken; the graph is changed in place and keeps its other optima."""
    taken, todo = 0, list(succ)

    def drop(v):
        for w in succ.pop(v):
            if w != v:
                pred[w].discard(v)
                todo.append(w)
        for u in pred.pop(v):
            if u != v:
                succ[u].discard(v)
                todo.append(u)
    while todo:
        v = todo.pop()
        if v not in succ:
            continue
        if v in succ[v]:
            drop(v)
            taken += 1
        elif not succ[v] or not pred[v]:
            drop(v)
        elif len(succ[v]) == 1 or len(pred[v]) == 1:
            _through(succ, pred, v, todo)
    return taken


def _through(succ, pred, v, todo):
    """Remove v and join each node before it to each after it: v is left out of the feedback set."""
    before, after = pred.pop(v), succ.pop(v)
    for u in before:
        succ[u].discard(v)
    for w in after:
        pred[w].discard(v)
    for u in before:
        for w in after:
            succ[u].add(w)
            pred[w].add(u)
    todo.extend(before | after)


def _disjoint_cycles(succ, pred, steps):
    """How many node-disjoint cycles a greedy search finds, short ones first: a lower bound."""
    left = {v: set(s) for v, s in succ.items()}
    back = {v: set(s) for v, s in pred.items()}
    count = 0
    while True:
        best = None
        for s in sorted(left, key=lambda v: len(left[v]) * len(back[v])):
            steps.take(1 + len(left[s]))
            came, line, end = {s: None}, [s], None
            for v in line:
                if s in left[v]:
                    end = v
                    break
                for w in left[v]:
                    if w not in came:
                        came[w] = v
                        line.append(w)
            steps.take(len(line))
            if end is None:
                continue
            cycle = []
            while end is not None:
                cycle.append(end)
                end = came[end]
            if best is None or len(cycle) < len(best):
                best = cycle
            if len(best) <= 2 or count > 40 and best:
                break
        if best is None:
            return count
        count += 1
        for v in best:
            for w in left.pop(v):
                if w in back:
                    back[w].discard(v)
            for u in back.pop(v):
                if u in left:
                    left[u].discard(v)


def _directed(succ, most, steps):
    """The size of a smallest set of nodes on every cycle of `succ` ({v: successors}, changed), or
    None when it has more than `most`."""
    pred = {v: set() for v in succ}
    for v, s in succ.items():
        for w in s:
            pred[w].add(v)
    steps.take(1 + sum(map(len, succ.values())))
    taken = _reduce_directed(succ, pred)
    if taken > most:
        return None
    parts = _strong(succ)
    if len(parts) > 1 or parts and len(parts[0]) < len(succ):
        for comp in sorted(parts, key=len):
            got = _directed({v: succ[v] & comp for v in comp}, most - taken, steps)
            if got is None:
                return None
            taken += got
        return taken
    if not parts:
        return taken
    if taken + _disjoint_cycles(succ, pred, steps) > most:
        return None
    v = max(succ, key=lambda x: len(succ[x]) * len(pred[x]))
    best = None
    with_v = {x: s - {v} for x, s in succ.items() if x != v}
    got = _directed(with_v, most - taken - 1, steps)
    if got is not None:
        best, most = taken + 1 + got, taken + got
    _through(succ, pred, v, [])
    got = _directed(succ, most - taken, steps)
    return best if got is None else taken + got


def _multigraph(n, edges):
    adj = {v: {} for v in range(n)}
    for a, c in edges:
        adj[a][c] = adj[a].get(c, 0) + 1
        if a != c:
            adj[c][a] = adj[c].get(a, 0) + 1
    return adj


def _join(adj, a, c, k):
    adj[a][c] = adj[a].get(c, 0) + k
    if a != c:
        adj[c][a] = adj[c].get(a, 0) + k


def _cut_out(adj, v):
    for w in adj.pop(v):
        if w != v:
            del adj[w][v]


def _undirected(adj, kept, most, steps):
    """The size of a smallest set of nodes outside `kept` that meets every cycle of the multigraph
    `adj` ({v: {w: edges}}, changed), or None when it has more than `most`."""
    taken, todo = 0, list(adj)
    while todo:
        steps.take()
        v = todo.pop()
        if v not in adj:
            continue
        if v in adj[v]:
            if v in kept:
                return None                        # a cycle of kept nodes alone
            todo += adj[v]
            _cut_out(adj, v)
            taken += 1
            continue
        degree = sum(adj[v].values())
        if degree <= 1:
            todo += adj[v]
            _cut_out(adj, v)
        elif v in kept:
            w = next((w for w in adj[v] if w in kept), None)
            if w is not None:                      # two kept neighbours become one kept node
                once = adj[v][w]
                rest = [(x, k) for x, k in adj[v].items() if x != w]
                _cut_out(adj, v)
                for x, k in rest:
                    _join(adj, w, x, k)
                if once > 1:
                    _join(adj, w, w, 1)
                todo += [w] + [x for x, _k in rest]
                continue
            twice = [w for w, k in adj[v].items() if k > 1]
            if twice:                              # joined twice to a kept node: it must go
                for w in twice:
                    todo += adj[w]
                    _cut_out(adj, w)
                    taken += 1
                todo.append(v)
        elif degree == 2:
            ends = [w for w, k in adj[v].items() for _ in range(k)]
            if any(w not in kept for w in ends):   # a cycle through v goes through both its ends
                _cut_out(adj, v)
                _join(adj, ends[0], ends[1], 1)
                todo += ends
    if taken > most:
        return None
    if not adj:
        return taken
    # k nodes removed leave a forest only if they carry m - n + c edges beyond one each
    m = sum(sum(x.values()) for x in adj.values()) // 2
    over = m - len(adj) + 1
    fewest, spare = 0, 0
    for d in sorted((sum(x.values()) - 1 for v, x in adj.items() if v not in kept), reverse=True):
        if spare >= over:
            break
        spare, fewest = spare + d, fewest + 1
    if spare < over or taken + fewest > most:
        return None
    steps.take(m)
    v = max((v for v in adj if v not in kept), key=lambda x: (sum(k for w, k in adj[x].items() if w in kept),
                                                             sum(adj[x].values())))
    without = {x: dict(r) for x, r in adj.items()}
    _cut_out(without, v)
    got = _undirected(without, kept, most - taken - 1, steps)
    best = None
    if got is not None:
        best, most = taken + 1 + got, taken + got
    got = _undirected(adj, kept | {v}, most - taken, steps)
    return best if got is None else taken + got


def smallest_feedback_nodes(n, arcs, directed, most, steps=400_000):
    """The size of a smallest feedback vertex set, `most` the size of one that is known; None when the
    search is stopped."""
    try:
        if directed:
            succ = {v: set() for v in range(n)}
            for a, c in arcs:
                succ[a].add(c)
            return _directed(succ, most, Steps(steps))
        return _undirected(_multigraph(n, arcs), frozenset(), most, Steps(steps))
    except (Spent, RecursionError):
        return None


def smallest_feedback_arcs(n, arcs, directed, most, steps=400_000):
    """The size of a smallest feedback arc set of a multigraph, `most` the size of one that is known;
    None when the search is stopped. Undirected: the edges outside a spanning forest. Directed: a
    smallest feedback vertex set of the digraph whose nodes are the arcs and whose arcs are the walks of two
    (a cycle of one is a closed walk of the other)."""
    if not directed:
        return len(arcs) - n + len(_components(n, arcs))
    try:
        steps = Steps(steps)
        loops = sum(a == c for a, c in arcs)
        rest = [(a, c) for a, c in arcs if a != c]
        many = {}
        for e in rest:
            many[e] = many.get(e, 0) + 1
        # each arc with one back is a cycle of two of its own
        if loops + sum(min(k, many.get((c, a), 0)) for (a, c), k in many.items() if a < c) >= most:
            return most
        leave = {}
        for i, (a, _c) in enumerate(rest):
            leave.setdefault(a, set()).add(i)
        steps.take(sum(len(leave.get(c, ())) for _a, c in rest))
        got = _directed({i: set(leave.get(c, ())) for i, (_a, c) in enumerate(rest)}, most - loops, steps)
        return None if got is None else loops + got
    except (Spent, RecursionError):
        return None


def short_order(n, arcs):
    """The size of a small feedback arc set of a directed multigraph: the arcs that run back in an order of the
    nodes which moving one node cannot improve, the best of three starts, and every loop. A size to start
    smallest_feedback_arcs from; whether it is the smallest is for the search to say."""
    many = {}
    for e in arcs:
        many[e] = many.get(e, 0) + 1
    gain = [[many.get((a, c), 0) - many.get((c, a), 0) if a != c else 0 for c in range(n)] for a in range(n)]
    best = None
    for order in (list(range(n)), list(range(n))[::-1], sorted(range(n), key=lambda v: -sum(gain[v]))):
        moved = True
        while moved:
            moved = False
            for v in range(n):
                at = order.index(v)
                rest = order[:at] + order[at + 1:]
                worth = [sum(gain[v])]                    # of standing before the first of them, the second, ..., the last
                for u in rest:
                    worth.append(worth[-1] - 2 * gain[v][u])
                to = max(range(n), key=worth.__getitem__)
                if worth[to] > worth[at]:
                    order, moved = rest[:to] + [v] + rest[to:], True
        place = {v: i for i, v in enumerate(order)}
        back = sum(k for (a, c), k in many.items() if place[a] >= place[c])
        best = back if best is None else min(best, back)
    return best


def _components(n, arcs):
    near = {v: set() for v in range(n)}
    for a, c in arcs:
        near[a].add(c)
        near[c].add(a)
    seen, out = set(), []
    for s in near:
        if s not in seen:
            comp, stack = {s}, [s]
            while stack:
                for w in near[stack.pop()]:
                    if w not in comp:
                        comp.add(w)
                        stack.append(w)
            seen |= comp
            out.append(comp)
    return out


# ------------------------------------------------------------------ partitions

def partitions(n):
    """Every partition of 0 .. n - 1, as a label per node numbered by first appearance."""
    lab = [0] * n

    def go(i, used):
        if i == n:
            yield tuple(lab)
            return
        for c in range(used + 1):
            lab[i] = c
            yield from go(i + 1, max(used, c + 1))
    return go(0, 0)


PARTITIONS_TO = 8          # 4140 partitions of eight nodes; 21147 of nine


# ------------------------------------------------------------------ Ramsey bounds

def ramsey_holds(n, clique, independent):
    """Whether a clique and an independent set of these sizes are as large as Ramsey's recursion leaves
    them on n nodes (Boppana and Halldorsson 1992, procedure Ramsey): n <= C(s + t, t) - 1. By
    induction, whichever node is taken first: its neighbours number at most C(s - 1 + t, t) - 1 and the other
    nodes at most C(s + t - 1, t - 1) - 1."""
    return n <= math.comb(clique + independent, independent) - 1


# ------------------------------------------------------------------ spanning trees

def log_trees(n, edges):
    """The natural logarithm of the total weight of the spanning trees (a tree weighs the product of its
    edges; Kirchhoff's determinant, by Cholesky's elimination in floats), -inf without one."""
    lap = [[0.0] * n for _ in range(n)]
    for a, c, w in edges:
        if a != c:
            lap[a][a] += w
            lap[c][c] += w
            lap[a][c] -= w
            lap[c][a] -= w
    total = 0.0
    for i in range(1, n):
        if lap[i][i] <= 0:
            return -math.inf
        total += math.log(lap[i][i])
        for j in range(i + 1, n):
            f = lap[j][i] / lap[i][i]
            if f:
                row, top = lap[j], lap[i]
                for k in range(i, n):
                    row[k] -= f * top[k]
    return total


def log_heaviest_tree(n, edges):
    """The logarithm of the largest product of edge weights over the spanning trees (Kruskal)."""
    parent, total, joined = list(range(n)), 0.0, 1
    for w, a, c in sorted(((w, a, c) for a, c, w in edges if a != c and w > 0), reverse=True):
        while parent[a] != a:
            a = parent[a]
        while parent[c] != c:
            c = parent[c]
        if a != c:
            parent[a] = c
            total += math.log(w)
            joined += 1
    return total if joined == n else -math.inf


# ------------------------------------------------------------------ closed tours

def whole(dist):
    """The distance matrix in whole numbers, and the factor that made it so."""
    k = math.lcm(*(x.denominator for row in dist for x in row)) if dist else 1
    return [[int(x * k) for x in row] for row in dist], k


def length_of(d, tour):
    return sum(d[a][c] for a, c in zip(tour, tour[1:] + tour[:1]))


def tree_length(d):
    """The length of a minimum spanning tree of the complete graph (Prim)."""
    n = len(d)
    near, left, total = list(d[0]), set(range(1, n)), 0
    while left:
        v = min(left, key=near.__getitem__)
        left.discard(v)
        total += near[v]
        for w in left:
            if d[v][w] < near[w]:
                near[w] = d[v][w]
    return total


def improved(d, tour, steps):
    """`tour` with 2-exchanges and moves of up to three nodes for as long as they shorten it."""
    n, better = len(tour), True
    while better:
        better = False
        for i in range(n - 1):
            steps.take(n)
            a, c = tour[i], tour[i + 1]
            for j in range(i + 2, n):
                x, y = tour[j], tour[(j + 1) % n]
                if y != a and d[a][x] + d[c][y] < d[a][c] + d[x][y]:
                    tour[i + 1:j + 1] = reversed(tour[i + 1:j + 1])
                    a, c, better = tour[i], tour[i + 1], True
        for size in (1, 2, 3):
            for i in range(n):
                if n < size + 3:
                    break
                steps.take(n)
                at = tour[i:] + tour[:i]
                seg, rest = at[:size], at[size:]
                gain = d[rest[-1]][seg[0]] + d[seg[-1]][rest[0]] - d[rest[-1]][rest[0]]
                for j in range(len(rest) - 1):
                    a, c = rest[j], rest[j + 1]
                    for s in (seg, seg[::-1]):
                        if d[a][s[0]] + d[s[-1]][c] - d[a][c] < gain:
                            tour[:] = rest[:j + 1] + s + rest[j + 1:]
                            better = True
                            break
                    else:
                        continue
                    break
    return tour


def short_tour(d, steps=3_000_000, starts=8):
    """The shortest tour that a local search finds: no proof that it is the shortest, only that none
    longer is."""
    n, best, steps = len(d), None, Steps(steps)
    for s in range(min(n, starts)):
        s = s * n // min(n, starts)
        tour, left = [s], set(range(n)) - {s}
        while left:
            v = min(left, key=lambda w: (d[tour[-1]][w], w))
            left.discard(v)
            tour.append(v)
        try:
            improved(d, tour, steps)
        except Spent:
            pass
        if best is None or length_of(d, tour) < length_of(d, best):
            best = list(tour)
        if steps.left < 0:
            break
    return best


def exact_tour_length(d):
    """The length of a shortest closed tour (Held and Karp 1962, over subsets)."""
    n = len(d)
    if n < 2:
        return 0
    full = 1 << (n - 1)
    cost = [{} for _ in range(full)]
    for i in range(n - 1):
        cost[1 << i][i] = d[0][i + 1]
    for s in range(1, full):
        for i, x in cost[s].items():
            row = d[i + 1]
            for j in range(n - 1):
                if not s >> j & 1:
                    to = cost[s | 1 << j]
                    y = x + row[j + 1]
                    if y < to.get(j, math.inf):
                        to[j] = y
        if s != full - 1:
            cost[s] = None
    return min(x + d[i + 1][0] for i, x in cost[full - 1].items())


def tour_at_least(d, goal, steps=3_000_000):
    """The largest lower bound found on the length of a closed tour, in whole numbers: a spanning tree of
    the nodes but one and that node's two shortest edges, with a price on every node (Held and Karp 1970;
    the prices by subgradient steps towards `goal`). The bound is computed in whole numbers."""
    n = len(d)
    if n < 3:
        return length_of(d, list(range(n)))
    scale = 64
    price, best, move, steps = [0] * n, None, 2.0, Steps(steps)
    stuck = 0
    try:
        while move > 1e-3:
            steps.take(n * n)
            near = [(d[1][w] * scale + price[1] + price[w]) if w else math.inf for w in range(n)]
            came, left, degree, total = [1] * n, set(range(2, n)), [0] * n, 0
            v = 1
            while left:
                v = min(left, key=near.__getitem__)
                left.discard(v)
                total += near[v]
                degree[v] += 1
                degree[came[v]] += 1
                row, pv = d[v], price[v]
                for w in left:
                    x = row[w] * scale + pv + price[w]
                    if x < near[w]:
                        near[w], came[w] = x, v
            two = sorted((d[0][w] * scale + price[0] + price[w], w) for w in range(1, n))[:2]
            for x, w in two:
                total += x
                degree[0] += 1
                degree[w] += 1
            bound = total - 2 * sum(price)
            if best is None or bound > best:
                best, stuck = bound, 0
            else:
                stuck += 1
                if stuck > 10:
                    move, stuck = move / 2, 0
            if best > (goal - 1) * scale:
                break
            off = sum((k - 2) ** 2 for k in degree)
            if not off:
                break
            size = move * max(goal * scale - bound, 1) / off
            price = [p + round(size * (k - 2)) for p, k in zip(price, degree)]
    except Spent:
        pass
    return -(-best // scale) if best is not None else 0


# ------------------------------------------------------------------ qualities that add up over pairs

class Pairs:
    """A quality of partitions that is a sum over the pairs of nodes in one group, in whole numbers:
    modularity (Newman 2004; of a digraph Leicht and Newman 2008; `res` the resolution) or the constant
    Potts model (Traag, Van Dooren and Nesterov 2011) at resolution `potts`, both up to a constant
    factor and, for modularity, up to the pairs of a node with itself, which every partition has."""

    def __init__(self, n, arcs, res=1, potts=None):
        """`arcs`: ordered pairs, an undirected edge as both of them, as often as each counts."""
        self.n, self.arcs = n, [{} for _ in range(n)]
        self.out, self.into, m = [0] * n, [0] * n, 0
        for a, c in arcs:
            m += 1
            self.out[a] += 1
            self.into[c] += 1
            if a != c:
                self.arcs[a][c] = self.arcs[a].get(c, 0) + 1
                self.arcs[c][a] = self.arcs[c].get(a, 0) + 1
        res = Fraction(str(potts if potts is not None else res))
        self.potts = potts is not None
        # an arc counts `unit`, and a pair of nodes loses `null` times what the null model expects
        self.unit, self.null = (res.denominator * (1 if self.potts else m),
                                res.numerator * (2 if self.potts else 1))
        self.arc_total = m

    def _size(self, group):
        return ((len(group), 0) if self.potts
                else (sum(self.out[v] for v in group), sum(self.into[v] for v in group)))

    def _gain(self, joined, p, q):
        """What the quality gains when two groups with `joined` arcs between them become one."""
        expect = p[0] * q[0] if self.potts else p[0] * q[1] + p[1] * q[0]
        return self.unit * joined - self.null * expect

    def weight(self, a, c):
        return self._gain(self.arcs[a].get(c, 0), self._size((a,)), self._size((c,)))

    def groups(self, lab):
        out = {}
        for v, x in enumerate(lab):
            out.setdefault(x, []).append(v)
        return out

    def merge_gains(self, lab):
        """{(x, y): gain} of the joined pairs of groups (two groups without an arc between them never
        gain)."""
        size = {x: self._size(p) for x, p in self.groups(lab).items()}
        between = {}
        for a, near in enumerate(self.arcs):
            for c, k in near.items():
                if a < c and lab[a] != lab[c]:
                    p = (min(lab[a], lab[c]), max(lab[a], lab[c]))
                    between[p] = between.get(p, 0) + k
        return {p: self._gain(k, size[p[0]], size[p[1]]) for p, k in between.items()}

    def total(self, lab):
        """The quality over that of every node alone: the sum of the weights of the pairs."""
        out = self.unit * sum(k for a, near in enumerate(self.arcs) for c, k in near.items()
                              if a < c and lab[a] == lab[c])
        for p in self.groups(lab).values():
            if self.potts:
                out -= self.null * (len(p) * (len(p) - 1) // 2)
            else:
                o, i = self._size(p)
                out -= self.null * (o * i - sum(self.out[v] * self.into[v] for v in p))
        return out

    def scale(self):
        """The factor of `total`: divided by it, the quality is modularity's (0 for no arc)."""
        return self.unit * self.arc_total

    def move_gain(self, lab):
        """The most that the quality gains when one node moves into another group or into one of its own."""
        size = {x: self._size(p) for x, p in self.groups(lab).items()}
        most = 0
        for v, near in enumerate(self.arcs):
            own, to = self._size((v,)), {}
            for c, k in near.items():
                to[lab[c]] = to.get(lab[c], 0) + k
            left = tuple(a - c for a, c in zip(size[lab[v]], own))
            leave = -self._gain(to.pop(lab[v], 0), own, left)
            most = max([most, leave] + [leave + self._gain(k, own, size[y]) for y, k in to.items()])
        return most

    def louvain_run(self, lab, room, tries=200, seed=1):
        """Whether a run of the Louvain method that ends in `lab` was found. The method moves nodes from the
        singletons until no single move gains, then does the same with the groups as nodes, level after level.
        So a run that ends in `lab` has on its first level a partition finer than `lab` that no node's move
        improves, and so on up. `tries` runs with the nodes in different orders are held inside the groups of
        `lab`; one is a run of the method where at the end of each level no unit gains by any move, out of its
        group of `lab` too (more than `room`: where the caller lets a run stop). True is shown, False is not
        found: another order may lead there."""
        rng = random.Random(seed)
        for t in range(tries):
            near = [dict(d) for d in self.arcs]
            size, home = [self._size((v,)) for v in range(self.n)], list(lab)
            while True:
                k = len(near)
                at, group, order = list(range(k)), [list(z) for z in size], list(range(k))
                if t:
                    rng.shuffle(order)

                def moves(u, at=at, near=near, size=size, group=group):
                    to = {}
                    for c, w in near[u].items():
                        to[at[c]] = to.get(at[c], 0) + w
                    left = [a - c for a, c in zip(group[at[u]], size[u])]
                    leave = -self._gain(to.pop(at[u], 0), size[u], left)
                    return leave, {y: leave + self._gain(w, size[u], group[y]) for y, w in to.items()}
                moved = True
                while moved:
                    moved = False
                    for u in order:
                        inside = [(g, -y) for y, g in moves(u)[1].items() if home[y] == home[u]]
                        g, y = max(inside, default=(0, 0))
                        if g > 0:
                            for i in (0, 1):
                                group[at[u]][i] -= size[u][i]
                                group[-y][i] += size[u][i]
                            at[u], moved = -y, True
                if any(max([leave, *to.values()]) > room for leave, to in map(moves, range(k))):
                    break
                names = {x: i for i, x in enumerate(sorted(set(at)))}
                if len(names) == k:
                    break
                fresh = [{} for _ in names]
                for u, d in enumerate(near):
                    for c, w in d.items():
                        a, b = names[at[u]], names[at[c]]
                        if a != b:
                            fresh[a][b] = fresh[a].get(b, 0) + w
                near, size = fresh, [tuple(group[x]) for x in sorted(names)]
                home = [home[x] for x in sorted(names)]
                if len(set(home)) == len(home):
                    return True
        return False

    def greedy_run(self, lab, tries=60, seed=1):
        """Whether the greedy method (Clauset, Newman and Moore 2004), which joins from the singletons on
        the two groups whose union gains most, was seen to pass through `lab`: at each step one of the pairs
        with the largest gain lies inside a group of it. Ties are taken in `tries` orders."""
        rng = random.Random(seed)
        want = len(set(lab))
        for t in range(tries):
            at, home = list(range(self.n)), dict(enumerate(lab))
            while len(set(at)) > want:
                gains = self.merge_gains(at)
                top = max(gains.values(), default=None)
                pairs = sorted(p for p, g in gains.items() if g == top and home[p[0]] == home[p[1]])
                if not pairs:
                    break
                x, y = rng.choice(pairs) if t else pairs[0]
                at = [x if z == y else z for z in at]
            else:
                return True
        return False

    def best_by_proof(self, lab, most=14):
        """Whether `lab` is shown to have the largest quality: no pair across two of its groups adds to
        it, and no split of a group into two adds to it. The second is enough for any split: where
        every cut of a group has a weight of at least 0, so has the sum of the cuts of the parts, which
        is twice what a split into them loses. Groups of more than `most` nodes are not searched, unless every
        pair in them adds to the quality or leaves it."""
        parts = list(self.groups(lab).values())
        for i, p in enumerate(parts):
            for q in parts[i + 1:]:
                if any(self.weight(a, c) > 0 for a in p for c in q):
                    return False
        for p in parts:
            if all(self.weight(a, c) >= 0 for i, a in enumerate(p) for c in p[:i]):
                continue
            if len(p) > most:
                return False
            w = [[self.weight(a, c) if a != c else 0 for c in p] for a in p]
            side, cut = [0] * len(p), 0
            for code in range(1, 1 << (len(p) - 1)):          # Gray code: one node changes sides at a time
                i = (code & -code).bit_length() - 1
                cut += sum(x if side[j] == side[i] else -x for j, x in enumerate(w[i]) if j != i)
                side[i] ^= 1
                if cut < 0:
                    return False
        return True


# ------------------------------------------------------------------ Hamiltonian paths

def hamiltonian_paths(succ, most=2, steps=1_000_000):
    """Up to `most` paths along the arcs (succ: the set of heads of each node 0 .. n - 1) that meet every node once, by
    depth-first search; [] says that there is none. It turns back where a node left has no way in, two have no way
    out, or one is out of reach. None once the steps are spent."""
    n, out, count = len(succ), [], Steps(steps)
    pred = [{v for v in range(n) if w in succ[v]} for w in range(n)]
    if sum(not p for p in pred) > 1 or sum(not s for s in succ) > 1:
        return []

    def onward(last, seen):
        """The nodes to try after `last`, or none where the rest cannot be finished."""
        free = n - len(seen)
        count.take(free + 1)
        ends = 0
        for v in range(n):
            if v not in seen:
                ends += not (succ[v] - seen)
                if ends > 1 or not (last in pred[v] or pred[v] - seen):
                    return []
        reach, queue = {last}, [last]
        for v in queue:
            for w in succ[v] - seen - reach:
                reach.add(w)
                queue.append(w)
        if len(reach) <= free:
            return []
        return sorted(succ[last] - seen, key=lambda w: (-len(succ[w] - seen), -w))      # taken from the end

    try:
        for start in [v for v in range(n) if not pred[v]] or range(n):
            path, seen, todo = [start], {start}, [onward(start, {start})]
            while todo:
                if len(path) == n:
                    out.append(tuple(path))
                    if len(out) >= most:
                        return out
                if todo[-1]:
                    w = todo[-1].pop()
                    path.append(w)
                    seen.add(w)
                    todo.append(onward(w, seen))
                else:
                    todo.pop()
                    seen.discard(path.pop())
    except Spent:
        return None
    return out
