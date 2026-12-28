"""The answers of tools whose block of the manifest declares a difference in words alone, held to what the words say as
far as the network by itself tells: that a vector is one of the leading eigenspace, that groups come from a run of the
published method with ties broken in some way, that parallel ties, loops or lengths of 0 are read in the tool's way. fuzz/triage.py asks here before it takes a side at its word.

OWN: {(entry, side): rule}, asked through `verdict`. rule(g, v) reads the network (runner/objects.py Graph) and the side's answer, a flat list of
numbers with NaN for no value. It gives "" where the answer is one that the tool documents, what is wrong with it where
it is none, and None where that is not decided: the network is too large, or rounding could have led the tool there.
None is no pass: the pair stays declared in words alone and is counted so.

Each rule is written from the tool's documentation and the published method, or fitted to the tool's output.
runner/tests/test_in_words.py holds each to answers that the tools gave and to wrong ones.
"""
import functools
import heapq
import itertools
import math
from collections import Counter, defaultdict
from fractions import Fraction

from runner import again, at_least
from runner.again import Merges, TooLarge, components, held, merge_cost, ratio, ties_by_group, walk_sums, whole
from runner.objects import Graph, written

MOST = 400                      # nodes, for a dense eigenvalue problem
UNIT = 2.0 ** -53


# ------------------------------------------------------------------ the leading eigenvector

def _parts(a):
    """The strong components of the matrix's network, each a list of nodes, the ones reached first."""
    n = len(a)
    near = [[int(j) for j in a[i].nonzero()[0] if j != i] for i in range(n)]
    low, at, stack, on, out, count = [0] * n, [0] * n, [], [False] * n, [], 0
    for root in range(n):
        if at[root]:
            continue
        work = [(root, iter(near[root]))]
        count += 1
        low[root] = at[root] = count
        stack.append(root)
        on[root] = True
        while work:
            v, rest = work[-1]
            for w in rest:
                if not at[w]:
                    count += 1
                    low[w] = at[w] = count
                    stack.append(w)
                    on[w] = True
                    work.append((w, iter(near[w])))
                    break
                if on[w]:
                    low[v] = min(low[v], at[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == at[v]:
                    part = []
                    while not part or part[-1] != v:
                        part.append(stack.pop())
                        on[part[-1]] = False
                    out.append(part)
    return out


def _chain(a, parts, tied):
    """The most tied parts that one path passes: at least the size of the largest block of the eigenvalue. In the
    part's own coordinates the matrix less the eigenvalue is block triangular, and only a tied part has a singular block
    there, once; its powers lose rank no longer than a path can pass such blocks."""
    part_of = {v: i for i, p in enumerate(parts) for v in p}
    most = []
    for i, p in enumerate(parts):               # what a part reaches comes before it
        most.append(tied[i] + max((most[part_of[int(j)]] for v in p for j in a[v].nonzero()[0] if part_of[int(j)] != i),
                                  default=0))
    return max(most)


def _period(a, part):
    """The largest number that divides the length of every cycle of a strong component."""
    inside, level, line, p = set(part), {part[0]: 0}, [part[0]], 0
    for i in line:
        for j in a[i].nonzero()[0]:
            if j in inside:
                if j not in level:
                    level[j] = level[i] + 1
                    line.append(j)
                p = math.gcd(p, level[i] + 1 - level[j])
    return p or 1


def leading_eigenvector(weighted, loops, scale, into=True, simple=False, step=0.0, steps=None, zero=False, turns=False):
    """x is a vector of the leading eigenspace of the matrix that the tool documents: the network's (in-)adjacency, an
    undirected loop counted `loops` times. The largest eigenvalue is the largest of the strong components', and every
    vector of its space is an answer where several share it.

    The bound is worked out from the matrix. A solver in doubles gives an eigenvector of A + E, |E| <= 8 n u |A|, so its
    residual |A x - l x| is no larger, and l is within that times the condition of the eigenvalue, or within the h-th root
    of it where h of the parts that share it lie on one path (a block of size h). An iteration documented to stop when two
    vectors in turn differ by less than `step`, or after `steps` of them, leaves the residual that such a step has. In a
    block its vector is x + t z after k steps, (A - l) z = x and t below l h / k, so that the eigenvalue seems t too large
    and the residual is t^2 |z|, |z| at most 1 over the least singular value of A - l that is not 0. `zero`: the tool documents the zero vector
    where the matrix is 0. `turns`: it documents a plain power iteration, which does not converge where the leading parts have
    a period p, all their cycles multiples of it: its vector is then one that p steps give back."""
    def rule(g, v):
        import numpy as np
        n = g.n
        if len(v) != n:
            return f"{len(v)} numbers for {n} nodes"
        if not n or n > MOST:
            return None
        a = np.zeros((n, n))
        for s, t, w in g.edges:
            w = w if weighted else 1.0
            if s == t:
                a[s, s] += w * (bool(loops) if g.directed else loops)
            else:
                a[s, t] = 1.0 if simple else a[s, t] + w
                if not g.directed:
                    a[t, s] = a[s, t]
        a = a.T if into else a
        x = np.array(v, dtype=float)
        if not np.isfinite(x).all():
            return "no number at some node" if a.any() else None
        if not a.any() and zero and not x.any():
            return ""
        if not x.any():
            return "0 at every node, which is no eigenvector"
        size = np.linalg.norm(x) if scale == "unit" else x.max()
        if abs(size - 1) > 1e-9:
            return f"a vector of size {float(size)!r}, not 1"
        x = x / np.linalg.norm(x)
        big = np.linalg.norm(a, 2)
        if not big:
            return ""
        parts, signed = _parts(a), bool((a < 0).any())
        values = [np.linalg.eigvals(a[np.ix_(p, p)]) for p in parts]
        real = [max((z.real for z in e if abs(z.imag) <= 1e-9 * big), default=-math.inf) for e in values]
        top = max(real)
        if signed and max(max(e.real) for e in values) > top + 1e-9 * big:
            return None                         # a complex pair leads: no real vector
        tied = [r >= top - 1e-9 * big for r in real]
        h, share = _chain(a, parts, tied), sum(tied)
        room = 8 * n * UNIT * big
        slow = step
        if steps and h > 1 and top > 0:
            least = min(s for s in np.linalg.svd(a - top * np.eye(n), compute_uv=False) if s > 1e-9 * big)
            slow = max(step, (h / steps) ** 2 * max(1.0, top / least))
        value = float(x @ a @ x)
        off, allowed = float(np.linalg.norm(a @ x - value * x)), room + slow * max(abs(top), room)
        if np.linalg.norm(a @ x - top * x) <= 2 * allowed:
            return ""
        if h == 1:
            left, _s, right = np.linalg.svd(a - top * np.eye(n))
            least = np.linalg.svd(left[:, -share:].T @ right[-share:].T)[1][-1]
            near = 4 * allowed / least if least else math.inf
        else:
            near = max(4 * big * (allowed / big) ** (1 / h), 4 * h / steps * abs(top) if steps else 0)
        if off <= allowed and abs(value - top) <= near and near <= 1e-3 * big:
            return ""
        if turns and top > 0:
            p = math.lcm(*(_period(a, part) for part, t in zip(parts, tied) if t))
            back = np.linalg.matrix_power(a / top, p) @ x
            loose = p * allowed / top * max(1.0, big / top) ** (p - 1)
            if p > 1 and loose <= 1e-3 and np.linalg.norm(back - x) <= 2 * loose:
                return ""
        if off > 100 * max(allowed, near if h > 1 else 0) or abs(value - top) > 100 * near and off <= allowed:
            return f"no eigenvector of the largest eigenvalue {float(top)!r}: beside {value!r} it leaves {off:.2g}"
        return None
    return rule


def power_iterate(weighted, tol=1e-9):
    """x is a step of the power iteration x <- A x / |A x| from all ones, an undirected loop counted once, at which a test
    |L_k - L_(k-1)| <= tol of the lengths L_k = |A x| can hold. NetworKit stops there, whatever the vector still does.
    Where the lengths still creep by about tol, the rounding of their last digits says at which of a million steps that is, so
    no second run gives the same one; the vector is a step of the iteration all the same. In the eigenvectors of A
    the steps are c_j r_j^k: the step is read from the answer, component by component, and the answer held to it.
    A length is a root of a sum of squares of sums, off by at most (2 n + 4) u of itself; an error of one step dies out
    as the other components do, so that at most min(k, 1 / (1 - r)) of them are left. Largest entry 1."""
    def rule(g, v):
        import numpy as np
        n = g.n
        if g.directed or not n or n > MOST:
            return None
        if len(v) != n:
            return f"{len(v)} numbers for {n} nodes"
        a = np.zeros((n, n))
        for s, t, w in g.edges:
            a[s, t] += w if weighted else 1.0
            if s != t:
                a[t, s] = a[s, t]
        x = np.array(v, dtype=float)
        if not a.any() or (a < 0).any():
            return None
        if not np.isfinite(x).all() or abs(x.max() - 1) > 1e-9:
            return "no vector of largest entry 1"
        e, q = np.linalg.eigh(a)
        big = max(-e[0], e[-1])
        r, c = e / big, q.sum(axis=0)
        room = 2 * (2 * n + 4) * UNIT * big

        def step(k):
            """The step k, largest entry 1, and by how much its length passes the one before: the first, of the ones as they
            are, passes 0."""
            z = q @ (c * r ** k)
            if k == 1:
                return z / z.max(), first
            now, old = (c * r ** (k - 1)) ** 2, (c * r ** (k - 2)) ** 2
            longer = (now * r ** 2).sum() / now.sum()
            if k == 2:
                return z / z.max(), big * math.sqrt(longer) - first
            return z / z.max(), big * (longer - (old * r ** 2).sum() / old.sum()) / (2 * math.sqrt(longer))
        first = big * math.sqrt(((c * r) ** 2).sum())

        found = q.T @ x
        lead = np.abs(r) > 1 - 1e-14
        size = math.sqrt((c[lead] ** 2).sum() / (found[lead] ** 2).sum())
        tries = set(range(1, 65)) | {10 ** i + j for i in range(3, 10) for j in (0, 1)}
        with np.errstate(divide="ignore", invalid="ignore"):
            at = np.log(np.abs(found) * size / np.abs(c)) / np.log(np.abs(r))
        for j in range(n):
            if not lead[j] and math.isfinite(at[j]) and 1 <= at[j] < 1e12:
                tries |= {max(1, int(at[j]) + i) for i in range(-2, 4)}
        rest = np.abs(r)[~lead].max(initial=0.0)
        off, best = math.inf, None
        for k in sorted(tries):
            y, creep = step(k)
            far = float(np.abs(y - x).max())
            if far < off:
                off, best = far, k
            if far <= 1e-9 + 8 * n * UNIT * min(k, 1 / max(1 - rest, UNIT)) and abs(creep) <= tol + room:
                sure = next((i for i in sorted({2 ** i for i in range(1, 40)} | {k - 1, k - 2}) if 0 < i < k
                             and abs(step(i)[1]) <= tol - room), None)
                if sure is None:
                    return ""
                return f"the step {k} of the iteration, which had to stop at step {sure} or before"
        return f"no step of the iteration at which it could stop: off by {off:.2g} from step {best}"
    return rule


# ------------------------------------------------------------------ Walktrap

LARGE = 200                     # nodes
TRIES = 6000                    # mergers looked at before a search is given up


class _Search:
    """The runs of Pons and Latapy's method (2006), every choice among equally good mergers followed. A group is a set of
    nodes written as the bits of a number, so that a sum over two groups is worked out once for all runs. A loop counts as two
    ties of its node, as igraph has it (fitted: its mergers on 150 random networks with loops are all of such a run, and on 149
    of 150 with parallel edges as well)."""

    def __init__(self, g, steps, weighted):
        self.rows, self.near = walk_sums(g, steps, weighted, loops=2)
        self.n, self.left, self.sums, self.costs = g.n, TRIES, {}, {}
        self.ends = whole(g, weighted)
        self.twice = 2 * sum(w for *_e, w in self.ends)
        self.loops = any(a == b for a, b, _w in self.ends)
        self.strength = [{}, {}]                # of a group, without loops and with them
        self.between: dict = {}                 # the weight of the ties of two groups
        for v in range(g.n):
            self.strength[0][1 << v] = self.strength[1][1 << v] = 0
        for a, b, w in self.ends:
            for with_loops in (0, 1) if a != b else (1,):
                self.strength[with_loops][1 << a] += w
                self.strength[with_loops][1 << b] += w
            if a != b:
                key = (1 << min(a, b), 1 << max(a, b))
                self.between[key] = self.between.get(key, 0) + w

    def total(self, a, b):
        key = (a, b) if a < b else (b, a)
        if key not in self.sums:
            inside = [j for j in range(self.n) if b >> j & 1]
            self.sums[key] = sum(self.rows[i].get(j, 0) for i in range(self.n) if a >> i & 1 for j in inside)
        return self.sums[key]

    def cost(self, a, b):
        key = (a, b) if a < b else (b, a)
        if key not in self.costs:
            self.costs[key] = merge_cost(a.bit_count(), b.bit_count(), self.total(a, a), self.total(b, b), self.total(a, b))
        return self.costs[key]

    def apart(self):
        """(2 m)^2 times the modularity of the nodes one by one, as igraph works it out to choose a level and as it is. In the
        first a loop is in m, but neither inside its group nor in the strength of its node (fitted to the `modularity` that
        igraph writes, which for one group of all nodes is not 0 then)."""
        inside = sum(w for a, b, w in self.ends if a == b)
        return tuple(2 * self.twice * inside * k - sum(self.strength[k][1 << v] ** 2 for v in range(self.n)) for k in (0, 1))

    def gain(self, a, b):
        """What `apart` gains when a and b join."""
        w = self.between[min(a, b), max(a, b)]
        return tuple(2 * self.twice * w - 2 * s[a] * s[b] for s in self.strength)

    def run(self, goal=None, value=None, last=False, stale=0):
        """Whether the level that some run chooses, the one of the largest modularity in igraph's count, has the groups
        `goal`, or without them the modularity `value` = (least, most), as `apart`; `last`: whether a run meets the goal
        at all. None where the search was given up.
        `stale`: igraph's fault F010. When two groups join, the new one's pair with a neighbour takes the place in the queue
        of the old pair, of the higher one where both had one, and where its own delta sigma is lower it may stay there, so that
        pairs up to the delta sigma that belongs there are joined before it (1). A pair that moves up to a place so left has it from
        then on (2: any pair may stand at the highest place left so far)."""
        start = {1 << i: {1 << j for j in x} for i, x in enumerate(self.near)}
        inside = {i: x for x in goal or () for i in range(self.n) if x >> i & 1}
        # the runs that leave the first of the pairs on offer least often come first
        open_, seen = {0: [(start, None, self.apart(), -math.inf, False, {})]}, set()
        while open_:
            many = min(open_)
            now, pair, level, best, met, place = open_[many].pop()      # a pair is joined when its turn comes: most never do
            if not open_[many]:
                del open_[many]
            if pair and stale:
                place = self.places(now, *pair, place)
            if pair:
                level = tuple(x + y for x, y in zip(level, self.gain(*pair)))
                now = self.joined(now, *pair)
            right = now.keys() == goal if goal else value[0] <= level[1] <= value[1]
            mine = 0 if last else level[0]
            if mine > (best if goal and met else math.inf if goal or self.loops else value[1]) or goal and right and mine < best:
                continue                        # the goal is not the level of the largest modularity on this way
            met = right or met if mine == best else right if mine > best else met
            best = max(best, mine)
            if (name := (frozenset(now), best, met, frozenset(place.items()))) in seen:
                continue
            seen.add(name)
            pairs = {(a, b): self.cost(a, b) for a in now for b in now[a] if a < b}
            if met and (last or not pairs):
                return True
            self.left -= 1
            if self.left < 0:
                return None
            least = min((place.get(p, x) for p, x in pairs.items()), default=0)
            if stale == 2:
                least = max(least, place.get(None, 0))
            fits = [p for p in sorted((p for p, x in pairs.items() if x <= least), key=lambda p: (pairs[p], p))
                    if met or not goal or inside[p[0].bit_length() - 1] == inside[p[1].bit_length() - 1]]
            for k, p in enumerate(fits):
                open_.setdefault(many + (k > 0), []).append((now, p, level, best, met, place))
        return False

    def places(self, now, a, b, place):
        """The delta sigma at whose place a pair may stand, of the pairs that have a lower one, after a and b have joined."""
        new, out = a | b, {p: x for p, x in place.items() if p is None or a not in p and b not in p}
        self.joined(now, a, b)
        for x in (now[a] | now[b]) - {a, b}:
            old = max(place.get((min(x, y), max(x, y)), self.cost(x, y)) for y in (a, b) if x in now[y])
            if old > self.cost(x, new):
                out[min(x, new), max(x, new)] = old
                out[None] = max(old, out.get(None, 0))
        return out

    def joined(self, now, a, b):
        """The groups and their neighbours after a and b have joined."""
        new, around = a | b, (now[a] | now[b]) - {a, b}
        self.sums.setdefault((new, new), self.total(a, a) + self.total(b, b) + 2 * self.total(a, b))
        for s in self.strength:
            s[new] = s[a] + s[b]
        for x in around:
            self.between[min(x, new), max(x, new)] = sum(self.between.get((min(x, y), max(x, y)), 0) for y in (a, b))
            self.sums.setdefault((min(x, new), max(x, new)), self.total(a, x) + self.total(b, x))
        return {new: around} | {x: y - {a, b} | {new} if x in around else y for x, y in now.items() if x not in (a, b)}


@functools.lru_cache(maxsize=2)
def _search(n, edges, steps, weighted):
    """The searches of the last networks are kept, with the sums they have worked out."""
    return _Search(Graph(n, False, edges, True), steps, weighted)


STALE = "a run in which a pair stays at its old place in the queue gives it (F010), no run of the method"


def _of_a_run(g, steps, weighted, output, v, goal):
    """The verdict of walktrap_run. A run with igraph's fault is looked for where no run of the method gives the answer; where
    that search is given up nothing is decided, nor where only the wider law of the queue (2) gives it: on 127 nodes that one
    gives an answer with one node taken out of its group as well."""
    if g.n > LARGE:
        return None
    try:
        search = _search(g.n, tuple(g.edges), steps, weighted)
    except TooLarge:
        return None
    search.left = TRIES
    if not search.twice:
        return None
    room = Fraction(1, 10 ** 12)
    asked = {"value": [(Fraction(v[0]) + x) * search.twice ** 2 for x in (-room, room)]} if output == "modularity" else {
        "goal": goal, "last": output == "cut"}
    found = search.run(**asked)
    if found is not False:
        return "" if found else None
    for stale in (1, 2):
        search.left = TRIES
        found = search.run(**asked, stale=stale)
        if found is not False:
            return STALE if found and stale == 1 else None
    return "no run of the method gives it, nor one with the fault F010"


def walktrap_run(steps, output, weighted=False):
    """The answer is that of a run of the method, ties broken in any way: the largest modularity along it, the groups of
    that level, or those of the level of two groups. A network of more than two components has no such level, and
    igraph's cut_at gives the fewest groups that the mergers reach, the components."""
    def rule(g, v):
        if len(v) != (1 if output == "modularity" else g.n):
            return f"{len(v)} numbers"
        if any(x != x for x in v):
            return "no value" if any(w for *_e, w in g.edges) else None
        groups: dict = {}
        for i, x in enumerate(v):
            groups[x] = groups.get(x, 0) | 1 << i
        goal = set(groups.values())
        if output == "cut" and len(parts := components(g)) > 1:
            return "" if goal == {sum(1 << i for i in p) for p in parts} else "the groups are not the components"
        if output == "cut" and len(goal) != min(2, g.n):
            return f"{len(goal)} groups"
        why = _of_a_run(g, steps, weighted, output, v, goal)
        if why is None and output == "modularity" and g.edges and all(w >= 0 for *_e, w in g.edges):
            return at_least.quality(g, v[0], g.n, 1.0, False, weighted) or None       # of a run or not: is it a modularity?
        return why
    return rule


# ------------------------------------------------------------------ the network as the tool is given it

def reads(change, rule):
    """The rule of the definition worked out a second time (runner/again.py), of the network that the tool reads."""
    def of(g, v):
        return rule(Graph(g.n, g.directed, change(g), True), v)
    return of


def one_a_pair(g):
    """NetworKit's matrix of an undirected network: of parallel edges the last, loops left out."""
    last = {(min(a, b), max(a, b)): w for a, b, w in g.edges if a != b}
    return [(a, b, w) for (a, b), w in last.items()]


def summed_ties(g):
    """The ties whose summed weight is not 0, one a pair: all that harness/oracles/r_tnet.R hands tnet."""
    total: dict = {}
    for a, b, w in g.edges:
        p = (a, b) if g.directed else (min(a, b), max(a, b))
        total[p] = total.get(p, 0) + written(w)
    return [(a, b, float(w)) for (a, b), w in total.items() if w]


def folded(g):
    """homophily's table of nodes and groups v mod 3 where each node of an undirected network is alone in its group (two or
    three nodes): folded into the upper triangle, a tie of i < j twice in row i and not in row j."""
    if g.directed or not 2 <= g.n <= 3:
        return None
    table = ties_by_group(g)
    return [[x if i == j else 2 * x if i < j else 0 for j, x in enumerate(row)] for i, row in enumerate(table)]


def folded_table(g):
    table = folded(g)
    return None if table is None else [x for row in table for x in row]


def folded_ei(g):
    """The node's E-I index of that table: (ties out of its group - ties within) / all."""
    table = folded(g)
    return None if table is None else [ratio(sum(x) - 2 * x[i], sum(x)) for i, x in enumerate(table)]


def krackhardt_sna(g):
    """sna's connectedness is 1 on one node, where there is no pair; the rest is the definition's."""
    due = again.krackhardt(g)
    return [1.0, *due[1:]] if g.n == 1 else due


def eigenvector_centralization_igraph(g):
    """What igraph gives where the definition has no value: 0 without edges, and on two nodes a quotient by n - 2 = 0,
    infinite where the scores differ, which they do where the loops of the two nodes do."""
    if not g.edges:
        return [0.0] if g.n > 2 else None
    if g.n != 2:
        return None
    loops = [sum(a == b == v for a, b, _w in g.edges) for v in range(2)]
    return [math.inf if loops[0] != loops[1] else math.nan]


def information_sna(g):
    """Stephenson and Zelen's formula 1 / (c_ii + (T - 2 R) / n), C the inverse of D - A + 1 over the nodes that have a tie, T its
    trace and R the sum of a row: sna takes the number of all nodes for n (fitted: 26 networks of a fuzz run with isolates)."""
    import numpy as np
    pair = {(min(a, b), max(a, b)) for a, b, _w in g.edges if a != b}
    some = sorted({v for p in pair for v in p})
    if sum(len(x) > 1 for x in components(g)) != 1 or g.n > MOST:
        return None
    a = np.zeros((g.n, g.n))
    for x, y in pair:
        a[x, y] = a[y, x] = 1
    a = a[np.ix_(some, some)]
    c = np.linalg.inv(np.diag(a.sum(axis=1)) - a + 1)
    out = [0.0] * g.n
    for i, v in enumerate(some):
        out[v] = float(1 / (c[i, i] + (np.trace(c) - 2 / len(some)) / g.n))
    return out


def triad_statistics_ergm(g):
    """ergm's transitive counts the paths i -> j -> k with i -> k, intransitive those without, and nodecovrange adds the range
    over the nodes that point to a node to that over those it points to (F129)."""
    into, out = again.near_of(g, "in"), again.near_of(g, "out")
    paths = [k in out[i] for i in range(g.n) for j in out[i] for k in out[j] if k != i]
    return [sum(paths), len(paths) - sum(paths), again.ranges(into) + again.ranges(out)]


def dispersion_networkx(normalized=True, alpha=1, b=0, c=0):
    """NetworkX asks of a pair of common neighbours s, t of u and v whether t is among what s points to in the ego network of u, or
    points to something that s does. In a directed network, or beside a self-loop, the answer can depend on which of the two is asked
    first, and that is the order of a Python set (F478): the number of pairs is one between those asked both ways alike and
    those asked either way."""
    def rule(g, v):
        near = again.near_of(g, "out")
        for x, _y, _w in (e for e in g.edges if e[0] == e[1]):
            near[x].add(x)
        ties = sorted({p for x, y, _w in g.edges for p in (((x, y),) if g.directed else ((x, y), (y, x)))})
        if len(v) != len(ties):
            return f"{len(v)} values, not {len(ties)}"
        for (x, y), got in zip(ties, v):
            both, ways = near[x] & near[y], Counter()
            for s, t in itertools.combinations(both, 2):
                ways[sum(q not in (mid := near[x] & near[p] - {x, y}) and not mid & near[q] for p, q in ((s, t), (t, s)))] += 1
            due = [(k + b) ** alpha / (len(both) + c or 1) if normalized else k for k in range(ways[2], ways[1] + ways[2] + 1)]
            if not any(abs(got - w) <= 1e-9 * max(1, abs(w)) for w in due):
                return f"{got} at {x}, {y} is none of the {len(due)} numbers from {due[0]} on that an order of the pairs gives"
        return ""
    return rule


def _group_networkx(g):
    """group.py of NetworkX 3.7 (BSD), step by step in the doubles it computes with, so that two sums of the same lengths are
    as long as each other or not just as they are there (F001). The group is the catalogue's."""
    if any(w < 0 for *_e, w in g.edges) or g.n * (g.n + 2 * len(g.edges)) > STEPS:
        return None
    group, nodes = range(min(3, max(1, g.n - 2))), range(g.n)
    if not nodes:
        return None
    arcs, sigma, delta, far = _arcs(g, True), [], [], []
    for s in nodes:
        order, before, paths, at = _settled_networkx(g.n, arcs, s)
        gain = dict.fromkeys(order, 0.0)
        for w in reversed(order):
            part = (1 + gain[w]) / paths[w]
            for p in before[w]:
                gain[p] += paths[p] * part
        delta.append({i: x + (i != s) for i, x in gain.items()})
        sigma.append([x / 2 for x in paths])
        far.append(at)
    between = {a: dict.fromkeys(nodes, 0.0) for a in group}
    for a in group:
        for b in group:
            for x in nodes if b in far[a] else ():
                if b in far[x] and a in far[x] and far[x][b] == far[x][a] + far[a][b]:
                    between[a][b] += delta[x][b] * sigma[x][a] * sigma[a][b] / sigma[x][b]
    total = 0.0
    for v in group:
        total += between[v][v]
        for x in group:
            xv, vx = sigma[x][v], sigma[v][x]
            for y in (y for y in group if y in far[x]):
                xy, vy = sigma[x][y], sigma[v][y]
                if v in far[y] and far[x][v] == far[x][y] + far[y][v] and xv and y != v:
                    between[x][y] -= between[x][v] * xy * sigma[y][v] / xv
                if x in far[v] and far[v][y] == far[v][x] + far[x][y] and vy and x != v:
                    between[x][y] -= between[v][y] * vx * xy / vy
                if v in far[x] and y in far[v] and far[x][y] == far[x][v] + far[v][y] and xy:
                    between[x][y] *= 1 - xv * vy / xy
                    sigma[x][y] -= xv * vy
                    if y == v:
                        xv -= xv * vy
    ends = sum(1 for u in nodes for v in far[u] if v != u and (u in group or v in group))        # NetworkX's three ways of counting them are one
    return [(total - ends) / (1 if g.directed else 2)]


def triads_igraph(g):
    """The 16 types on the network without parallel ties, but where two of the three nodes alone are joined, and by several:
    igraph counts them as 102, an arc each way, where the arcs are of one direction, and as 003, no arc, in an undirected network
    (fitted: python-igraph 1.0.0 on 2,000 random directed and 1,500 undirected networks, without an exception)."""
    many = Counter((a, b) if g.directed else (min(a, b), max(a, b)) for a, b, _w in g.edges if a != b)
    out = [float(x) for x in again.triads(Graph(g.n, g.directed, [(a, b, 1.0) for a, b in many]))]
    near: list[set] = [set() for _ in range(g.n)]
    for a, b in many:
        near[a].add(b)
        near[b].add(a)
    was, now = (1, 2) if g.directed else (2, 0)
    for (a, b), k in many.items():
        if k > 1 and not (g.directed and (b, a) in many):
            alone = g.n - len(near[a] | near[b])        # a and b are among them
            out[was] -= alone
            out[now] += alone
    return out


# ------------------------------------------------------------------ shortest paths counted in doubles

STEPS = 3_000_000               # nodes times arcs


def _arcs(g, one):
    """The arcs from each node in the order of the ties, an undirected tie one each way; `one` to each neighbour, the
    shortest."""
    out: list = [[] for _ in range(g.n)]
    for a, b, w in g.edges:
        out[a].append((b, w))
        if not g.directed and a != b:
            out[b].append((a, w))
    if not one:
        return out
    least: list[dict] = [{} for _ in range(g.n)]
    for x, arcs in zip(least, out):
        for b, w in arcs:
            x[b] = min(w, x.get(b, math.inf))
    return [list(x.items()) for x in least]


def _paths_networkx(n, arcs, s):
    return _settled_networkx(n, arcs, s)[:3]


def _settled_networkx(n, arcs, s):
    """(the nodes as they are settled, the ones before each, the number of its paths, {node: its distance}) of the search in NetworkX's
    betweenness.py (BSD): a queue of (length, turn). Where lengths of 0 lead back to a settled node, its paths are added to."""
    order, before, paths = [], [[] for _ in range(n)], [0.0] * n
    paths[s], done, seen, queue, turn = 1.0, set(), {s: 0.0}, [(0.0, 0, s, s)], 0
    while queue:
        d, _turn, p, v = heapq.heappop(queue)
        if v in done:
            continue
        paths[v] += paths[p]
        order.append(v)
        done.add(v)
        for x, w in arcs[v]:
            if x not in done and (x not in seen or d + w < seen[x]):
                seen[x], turn = d + w, turn + 1
                heapq.heappush(queue, (d + w, turn, v, x))
                paths[x], before[x] = 0.0, [v]
            elif d + w == seen[x]:
                paths[x] += paths[v]
                before[x].append(v)
    return order, before, paths, seen


def _paths_networkit(n, arcs, s):
    """The same of NetworKit's Dijkstra (MIT), whose queue is a binary heap: a new node rises past those as near as it is, one
    that has come nearer does not (fitted: its values on 900 random networks with lengths of 0, loops and parallel edges)."""
    dist, paths, before, heap, order = [math.inf] * n, [0.0] * n, [[] for _ in range(n)], [s], []
    dist[s], paths[s], met = 0.0, 1.0, {s}

    def rise(i, level):
        v = heap[i]
        while i and (dist[v] < dist[heap[(i - 1) // 2]] or level and dist[v] == dist[heap[(i - 1) // 2]]):
            heap[i], i = heap[(i - 1) // 2], (i - 1) // 2
        heap[i] = v
    while heap:
        v, last = heap[0], heap.pop()
        if heap:
            i = 0
            while 2 * i + 1 < len(heap):
                j = 2 * i + 1 + (2 * i + 2 < len(heap) and dist[heap[2 * i + 2]] < dist[heap[2 * i + 1]])
                if not dist[heap[j]] < dist[last]:
                    break
                heap[i], i = heap[j], j
            heap[i] = last
        order.append(v)
        for x, w in arcs[v]:
            if x not in met or dist[v] + w < dist[x]:
                dist[x], paths[x], before[x] = dist[v] + w, paths[v], [v]
                if x in met:
                    i = heap.index(x)
                    rise(i, i and dist[x] < dist[heap[(i - 1) // 2]])
                else:
                    met.add(x)
                    heap.append(x)
                    rise(len(heap) - 1, True)
            elif dist[v] + w == dist[x]:
                paths[x] += paths[v]
                before[x].append(v)
    return order, before, paths


def passed(search, one, output="nodes", raw=1):
    """The betweenness that the tool's own count gives, its sums back over the nodes before each: of the nodes, of the edges (parallel
    ones as short as the shortest share alike, the others have none), or percolation centrality with the catalogue's states
    ((37 v) mod 11) / 10. An undirected network of at most `raw` nodes is not halved: NetworkX takes the betweenness of the nodes
    of two to be 0 before it halves (_rescale), which a self-loop of length 0 makes untrue. Where no tie has the length 0 and no two paths differ by rounding alone it is Brandes's."""
    def value(g):
        if any(w < 0 for *_e, w in g.edges) or g.n * (g.n + 2 * len(g.edges)) > STEPS or output == "states" and g.n < 3:
            return None
        arcs, out, on = _arcs(g, one), [0.0] * g.n, defaultdict(float)
        states = [(37 * v) % 11 / 10 for v in range(g.n)]
        for s in range(g.n):
            order, before, paths = search(g.n, arcs, s)
            gain = [0.0] * g.n
            for v in reversed(order):
                part = (1 + gain[v]) / paths[v]
                for p in before[v]:
                    gain[p] += paths[p] * part
                    on[(p, v) if g.directed else (min(p, v), max(p, v))] += paths[p] * part
                if v != s:
                    out[v] += gain[v] * (states[s] / (sum(states) - states[v]) if output == "states" else 1)
        if output == "states":
            return [x / (g.n - 2) for x in out]
        if output == "edges":
            pair = [(a, b) if g.directed else (min(a, b), max(a, b)) for a, b, _w in g.edges]
            least: dict = {}
            for p, (*_e, w) in zip(pair, g.edges):
                least[p] = min(w, least.get(p, w))
            many = Counter(p for p, (*_e, w) in zip(pair, g.edges) if w == least[p])
            out = [on[p] / many[p] if w == least[p] else 0.0 for p, (*_e, w) in zip(pair, g.edges)]
        return out if g.directed or g.n <= raw else [x / 2 for x in out]
    return held(value)


# ------------------------------------------------------------------ greedy mergers

def greedy_networkx(g, v):
    """The groups are those of a run of the same mergers, ties broken in any way, that stops before the first one that lowers the
    modularity; one that leaves it as it is may be made or not."""
    if len(v) != g.n:
        return f"{len(v)} numbers for {g.n} nodes"
    ends = whole(g, False)
    if ends is None or not g.edges:
        return None
    goal, left = [min(i for i, y in enumerate(v) if y == x) for x in v], again.STATES
    open_, seen = [Merges(g, ends)], set()
    while open_:
        now = open_.pop()
        most, pairs = now.best()
        if list(now.lab) == goal:
            if not pairs or most <= 0:
                return ""
            continue
        left -= 1
        if left < 0:
            return None
        for x, y in pairs if pairs and most >= 0 else ():
            if goal[x] == goal[y] and (new := now.merged(x, y, most)).lab not in seen:
                seen.add(new.lab)
                open_.append(new)
    return "the groups are of no run of the best mergers"


def greedy_igraph(weighted):
    """The modularity of the groups that R igraph's cluster_fast_greedy reports: those of the best level of a run of Clauset,
    Newman and Moore's mergers, ties broken in any way, but of the level before where the best is the last and one group of
    all nodes (F232). igraph also joins two groups that are not the best pair (F480: 565 of 48,832 mergers on random networks), by
    no rule that is known here. So a value is wrong for sure only where it is the modularity of no groups at all, or where no run of
    any mergers of tied groups ends at it; one that a run of the best mergers does not give is else not decided."""
    def run(g, ends, goal, any_pair):
        """Whether some run reports `goal`; None where the runs are too many. `any_pair`: each merger joins any two tied groups."""
        left = again.STATES
        start = Merges(g, ends)
        # a state: the groups, the largest modularity, whether it is this level's, and that of the level before
        open_, seen = {0: [(start, start.q, True, None)]}, set()
        while open_:
            many = min(open_)
            now, top, here, before = open_[many].pop()
            if not open_[many]:
                del open_[many]
            most, pairs = now.best()
            if not pairs:
                if abs(float(before if here and before is not None and len(set(now.lab)) == 1 else top) - goal) <= 1e-12:
                    return True
                continue
            if any_pair:
                pairs = [(x, y) for x, near in enumerate(now.tie) for y in near if x < y]
            left -= len(pairs) if any_pair else 1       # each pair of any run is a state to keep, most of them new
            if left < 0:
                return None
            for k, (x, y) in enumerate(pairs):
                new = now.merged(x, y, now.two_m * now.tie[x][y] - now.k[x] * now.k[y] if any_pair else most)
                state = (new, max(top, new.q), new.q > top, now.q)
                if (name := (new.lab, *state[1:])) not in seen:
                    seen.add(name)
                    open_.setdefault(many + (k > 0), []).append(state)
        return False

    def rule(g, v):
        ends = whole(g, weighted)
        if len(v) != 1:
            return f"{len(v)} numbers"
        if ends is None or not any(w for *_e, w in ends):
            return None
        if v[0] != v[0]:
            return "no value"
        # what lies in the groups is at most all, and their strengths squared at least the nodes' own
        start = Merges(g, ends)
        most = 1 - Fraction(sum(k * k for k in start.k), start.two_m ** 2)
        if not -0.5 - 1e-12 <= v[0] <= most + Fraction(1, 10 ** 12):
            return "beyond any modularity of the network"
        # (2 m)^2 times a modularity is a whole number, of the groups' ties inside, twice, times 2 m less the squares of their strengths
        unit = start.two_m ** 2
        off = Fraction(v[0]) * unit
        if abs(off - round(off)) > unit * Fraction(1, 10 ** 12):
            return "the modularity of no groups of this network"
        got = run(g, ends, v[0], False)
        if got is not False:
            return "" if got else None
        if run(g, ends, v[0], True) is False:
            return "no run of mergers of tied groups has its best level there, nor the one before one group of all nodes that is the best"
        return None
    return rule


# ------------------------------------------------------------------ cliques read along the arcs

def cliques_along_arcs(g, v):
    """What Bron and Kerbosch's first algorithm (1973) lists where a digraph is handed to it as it is: the nodes are taken in
    their order, a set grows by the candidates that its last node points to, a node done with is dropped where that one does
    not point to it, and a set is listed where neither is left. Their bound (no more is to be found once a node done with is
    joined to all candidates) is read along the arcs as well and cuts sets off that the rest would list. Fitted: the lists of
    JGraphT on all 71 digraphs of one fuzz run."""
    if not g.directed or g.n > MOST:
        return None
    out, due, left = [set() for _ in range(g.n)], [], again.WORK
    for a, b, _w in g.edges:
        if a != b:
            out[a].add(b)
    open_ = [((), list(range(g.n)), [])]
    while open_:
        grown, rest, done = open_.pop()
        left -= 1 + len(rest) * (1 + len(done))
        if left < 0:
            return None
        if any(out[x].issuperset(rest) for x in done):
            continue
        for i, c in enumerate(rest):
            then, before = [x for x in rest[i + 1:] if x in out[c]], [x for x in done + rest[:i] if x in out[c]]
            if then:
                open_.append(((*grown, c), then, before))
            elif not before:
                due.append((*grown, c))
    if any(x != int(x) for row in v for x in row):
        return "no sets of nodes"
    got = sorted(tuple(sorted(int(x) for x in row)) for row in v)
    return "" if got == sorted(tuple(sorted(x)) for x in due) else f"{len(due)} other sets are found along the arcs"


def coloured(strategy):
    """A proper colouring that the strategy gives (runner/objects.py greedy_color_valid)."""
    proved = again.proved("greedy_color_valid", {"strategy": strategy})
    return lambda g, v: proved(g, v)


_IGRAPH = dict(loops=2, scale="max")            # ARPACK with its default tolerance, the precision of the machine
_GRAPHTOOL = dict(loops=2, step=1e-15, steps=1_000_000, zero=True)        # epsilon and max_iter as the oracle sets them

OWN = {
    ("eigenvector", "igraph"): leading_eigenvector(False, **_IGRAPH),
    ("eigenvector", "pyigraph"): leading_eigenvector(False, **_IGRAPH),
    ("eigenvector_weighted", "igraph"): leading_eigenvector(True, **_IGRAPH),
    ("eigenvector_weighted", "pyigraph"): leading_eigenvector(True, **_IGRAPH),
    ("eigenvector", "graphtool"): leading_eigenvector(False, scale="max", **_GRAPHTOOL),
    ("eigenvector_weighted", "graphtool"): leading_eigenvector(True, scale="max", **_GRAPHTOOL),
    ("eigenvector", "networkit"): power_iterate(False),
    ("eigenvector_weighted", "networkit"): power_iterate(True),
    ("eigenvector_networkx", "graphtool"): leading_eigenvector(False, scale="unit", **_GRAPHTOOL),
    ("eigenvector_weighted_networkx", "graphtool"): leading_eigenvector(True, scale="unit", **_GRAPHTOOL),
    ("eigenvector_sna", "sna"): leading_eigenvector(False, loops=0, scale="unit", into=False, simple=True,
                                                    step=1e-10, steps=100_000, turns=True),
    ("eigenvector_networkx", "definition"): leading_eigenvector(False, loops=1, scale="unit"),
    ("eigenvector_sna", "definition"): leading_eigenvector(False, loops=0, scale="unit", into=False, simple=True),
    ("walktrap", "igraph"): walktrap_run(4, "modularity"),
    ("walktrap_steps2", "igraph"): walktrap_run(2, "modularity"),
    ("walktrap_weighted", "igraph"): walktrap_run(4, "modularity", True),
    ("walktrap_membership", "igraph"): walktrap_run(4, "membership"),
    ("walktrap_cut2", "igraph"): walktrap_run(4, "cut"),
    ("fast_greedy", "igraph"): greedy_igraph(False),
    ("fast_greedy_weighted", "igraph"): greedy_igraph(True),
    ("clustering_barrat", "tnet"): reads(summed_ties, held(again.barrat, 1e-12)),
    ("ei_index_node_homophily", "homophily"): held(folded_ei, 1e-14),
    ("mixing_matrix_nodes", "homophily"): held(folded_table, 0.0, 0.0),
    ("fast_greedy_membership", "networkx"): greedy_networkx,
    ("betweenness_weighted", "networkx"): passed(_paths_networkx, True, raw=2),
    ("betweenness_weighted", "networkit"): passed(_paths_networkit, False),
    ("cx_bc_all_distinct_weighted", "networkx"): passed(_paths_networkx, True, raw=2),
    ("cx_percolation_weighted", "networkx"): passed(_paths_networkx, True, "states"),
    ("edge_betweenness_weighted", "networkx"): passed(_paths_networkx, True, "edges"),
    ("group_betweenness_weighted", "networkx"): held(_group_networkx),
    ("cx_dispersion", "networkx"): dispersion_networkx(),
    ("cx_dispersion_raw", "networkx"): dispersion_networkx(normalized=False),
    ("cx_dispersion_params", "networkx"): dispersion_networkx(alpha=2, b=1, c=0.5),
    ("triad_census", "igraph"): held(triads_igraph),
    ("triad_census", "pyigraph"): held(triads_igraph),
    ("nxo_prominent_value_options", "networkx"): held(lambda g: [0.0] if g.n == 3 else None),     # F291
    ("ergm_terms_stats_directed_contested", "ergm"): held(triad_statistics_ergm),
    ("ergm_terms_change_sums_directed_contested", "ergm"): held(again.of_change(triad_statistics_ergm)),
    ("hierarchy_weighted", "networkx"): held(lambda g: again.hierarchy(g, every=True)),
    ("information_centrality", "sna"): held(information_sna, 1e-8),
    ("krackhardt_dimensions", "sna"): held(krackhardt_sna, 1e-12),
    ("centralization_eigenvector", "igraph"): held(eigenvector_centralization_igraph),
    ("max_cliques", "jgrapht"): cliques_along_arcs,
    ("eig_laplacian_smallest", "networkit"): reads(one_a_pair, again.laplacian_pairs(False, drops=True)),
    ("eig_laplacian_smallest_lanczos", "networkit"): reads(one_a_pair, again.laplacian_pairs(False, drops=True)),
    ("eig_laplacian_weighted", "networkit"): reads(one_a_pair, again.laplacian_pairs(True, drops=True)),
}
# rules made for the words alone, most of a range, a shape or a sum (runner/at_least.py); tests: runner/tests/test_at_least.py
AT_LEAST = {
    ("bcapprox_all_weighted", "networkx"): passed(_paths_networkx, True, raw=2),
    ("cx_voterank", "networkx"): at_least.elected,
    ("dm_barycenter_weighted", "networkx"): at_least.nearest_all,
    ("cx_reaching_local_weighted", "networkx"): at_least.reaching(False),
    ("cx_reaching_global_weighted", "networkx"): at_least.reaching(True),
    ("nxo_prominent_group_members", "networkx"): at_least.prominent_members,
    ("nxo_prominent_greedy", "networkx"): at_least.prominent_greedy(3),
    ("network_lag_model", "sna"): at_least.autocorrelation_model("lag"),
    ("network_error_model", "sna"): at_least.autocorrelation_model("error"),
    ("paths_goldberg_radzik_shift", "networkx"): at_least.goldberg_radzik_shift,
    ("color_saturation_largest_first", "definition"): coloured("saturation_largest_first"),
    # a first free colour for every node in some order, whichever: that the order is a connected one is not asked
    ("color_connected_sequential_bfs", "definition"): at_least.bounded(coloured("connected_sequential_bfs")),
    ("color_connected_sequential_dfs", "definition"): at_least.bounded(coloured("connected_sequential_dfs")),
    ("ap_clique_removal", "networkx"): at_least.bounded(at_least.clique_removal),
    ("ap_large_clique_size", "networkx"): at_least.bounded(at_least.clique_size),
    ("css_consensus_romney_batchelder", "definition"): at_least.bounded(at_least.reports),
    ("cx_load_weighted_definition", "sna"): at_least.bounded(at_least.loads),
    ("epi_sir_continuous", "igraph"): at_least.bounded(at_least.spreading(5)),
    ("ergm_terms_change_sums_undirected_contested", "ergm"): at_least.bounded(at_least.contested_changes),
    ("infomap_codelength", "infomap"): at_least.bounded(at_least.code_length),
    ("infomap_quality", "igraph"): at_least.code_length_igraph,
    ("louvain_quality", "gephi"): at_least.bounded(at_least.mean_modularity),
}
SAMPLES = {("label_prop_fast_seeds", "pyigraph"): at_least.outcomes()}
SAMPLES |= {("leiden_seeds", x): at_least.outcomes() for x in ("leidenalg", "networkit", "networkx", "pyigraph")}
SAMPLES |= {("leiden_seeds_weighted", x): at_least.outcomes(weighted=True) for x in ("leidenalg", "networkit", "pyigraph")}
SAMPLES |= {("leiden_seeds_cpm", x): at_least.outcomes(resolution=0.1, cpm=True) for x in ("leidenalg", "networkx", "pyigraph")}
SAMPLES |= {("louvain_seeds", x): at_least.outcomes() for x in ("networkx", "pyigraph")}
SAMPLES |= {("louvain_seeds_resolution", x): at_least.outcomes(resolution=0.5) for x in ("networkx", "pyigraph")}
AT_LEAST |= SAMPLES
OWN |= AT_LEAST
OF_ROWS = (cliques_along_arcs, *SAMPLES.values())       # these read the rows of an answer, not one list of all its numbers


def verdict(entry, side, g, values) -> str | None:
    """What OWN says of a side's values as they are read from its file: a list of numbers or of rows, None or text for no
    value. None where there is no rule."""
    rule = OWN.get((entry, side))
    if rule is None:
        return None
    rows = [[math.nan if x is None or isinstance(x, str) else float(x) for x in (r if isinstance(r, (list, tuple)) else (r,))]
            for r in values]
    return rule(g, rows if rule in OF_ROWS else [x for r in rows for x in r])


def told(entry, side, g, values, block, fixture) -> str | None:
    """`verdict`, on a fixture of the manifest. Where the side's block names the network itself (`differs_on`), its words
    speak of the tool's fault there (walktrap, F010; the prominent group, F115), and the answer that the fault gives is the one documented."""
    why = verdict(entry, side, g, values)
    return "" if why in (STALE, at_least.OVERSTATED) and fixture in ((block or {}).get("differs_on") or ()) else why
