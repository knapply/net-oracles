"""Rules of runner/words.py for answers of which the words of the block leave less to hold: a list elected with ties in the
votes, the mean over one of several shortest paths, a fit that ran past the end of its parameters, the outcomes of a random
search. A rule that settles the answer gives "" for a right one. One that asks only what every answer must have (`bounded`: a
range, a shape, a sum) gives None for all it does not refuse: the answer stays declared in words alone, and is counted so.
"""
import itertools
import math
from collections import defaultdict
from fractions import Fraction

from runner import again
from runner.again import Paths, TooLarge, compared, near_of, of_group
from runner.objects import written

ROUND = 1e-9                    # relative: sums of some hundred doubles


def bounded(rule):
    """The rule as one that refuses and never passes."""
    def asked(g, v):
        try:
            return rule(g, v) or None
        except TooLarge:
            return None
    asked.refuses_only = True
    return asked


def _whole(x) -> bool:
    return math.isfinite(x) and x == int(x)


def nodes_in(g, v) -> bool:
    return all(_whole(x) and 0 <= x < g.n for x in v)


# ------------------------------------------------------------------ cliques and colours

def clique_removal(g, v):
    """The size of an independent set, and the number of cliques taken off until no node is left: no two nodes of the set are
    in one clique, no clique is larger than the largest there is, and one of two nodes is found where there is a tie."""
    if len(v) != 2 or not all(map(_whole, v)):
        return "two whole numbers are due"
    size, cliques = v
    if not g.n:
        return None
    most = 1 if not any(near_of(g)) else 2
    if not (1 <= size <= cliques <= g.n - (most == 2)) or most == 1 and size < g.n:
        return f"{size:.0f} nodes apart and {cliques:.0f} cliques on {g.n} nodes"
    largest = again.clique_number(g)[0]
    return f"{cliques:.0f} cliques of at most {largest:.0f} nodes do not hold {g.n}" if cliques * largest < g.n else None


def clique_size(g, v):
    if len(v) != 1 or not _whole(v[0]):
        return "one whole number is due"
    if not g.n:
        return None
    least = 2 if any(near_of(g)) else 1
    return None if least <= v[0] <= again.clique_number(g)[0] else f"no clique has {v[0]:.0f} nodes, or there is a larger one at every node"


# ------------------------------------------------------------------ votes and sums that tie

def elected(g, v):
    """VoteRank with ties in the votes broken in any way: each node of the list has the most votes left, to
    the rounding of a sum in doubles, and the list ends where the most votes are 0, to that rounding."""
    if not nodes_in(g, v) or len(set(v)) != len(v):
        return "different nodes are due"
    if not g.edges:
        return "" if not v else "nobody votes"
    if len(v) * len(g.edges) > again.WORK:
        return None
    less = Fraction(g.n, len(g.edges) * (1 if g.directed else 2))
    can, done = [Fraction(1)] * g.n, set()
    close = Fraction(1, 10 ** 12) * len(g.edges)
    for x in [*map(int, v), None]:
        votes = [Fraction(0)] * g.n
        for a, b, _w in g.edges:
            votes[a] += can[b]
            if not g.directed:
                votes[b] += can[a]
        top = max((votes[u] for u in range(g.n) if u not in done), default=0)
        if x is None:
            return "" if top <= close else f"the list ends where a node has {float(top)!r} votes"
        if votes[x] < top - close or top <= 0:
            return f"node {x} has {float(votes[x])!r} votes, another {float(top)!r}"
        done.add(x)
        can[x] = Fraction(0)
        for a, b, _w in g.edges:
            for p, q in ((a, b),) if g.directed else ((a, b), (b, a)):
                if p == x:
                    can[q] = max(can[q] - less, Fraction(0))
    return None


def nearest_all(g, v):
    """Some of the nodes with the least sum of distances, the lengths the weights: of sums that are equal in exact arithmetic the
    rounding of doubles leaves any of them the least."""
    if not v or not nodes_in(g, v) or len(set(v)) != len(v):
        return "different nodes are due"
    p = Paths(g, "weights")
    sums = []
    for s in range(g.n):
        d = p.distances(s)
        if len(d) < g.n:
            return None
        sums.append(sum(d.values()) if isinstance(d, dict) else sum(d))
    least = min(sums)
    off = [int(x) for x in v if sums[int(x)] != least]
    return f"node {off[0]} is not one of least distance" if off else ""


def _reaching(g):
    """For each node the least and the largest sum, over the nodes it reaches, of the mean weight of the ties on a shortest path
    (lengths 1 / weight, of parallel ties the strongest) by the mean weight of a tie, over n - 1; and what that is to be multiplied by
    where the mean weight is that of every tie, the weaker parallel ones too."""
    best: dict = {}
    every = []
    for a, b, w in g.edges:
        w = written(w)
        if w <= 0:
            raise TooLarge
        every.append(w)
        k = (a, b) if g.directed else (min(a, b), max(a, b))
        best[k] = max(w, best.get(k, w))
    if g.n < 2 or not best or g.n * g.n * len(best) > again.WORK * 10:
        raise TooLarge
    norm = sum(best.values()) / len(best)
    out = defaultdict(list)
    for (a, b), w in best.items():
        for x, y in ((a, b),) if g.directed else ((a, b), (b, a)):
            if x != y:
                out[x].append((y, w))
    lengths = [Fraction(1) / w for w in best.values()]
    scale = math.lcm(*(x.denominator for x in lengths))
    import heapq
    ends = []
    for s in range(g.n):
        dist, queue, order, before = {}, [(0, s)], [], defaultdict(list)
        near = {s: 0}
        while queue:
            d, x = heapq.heappop(queue)
            if x in dist:
                continue
            dist[x] = d
            order.append(x)
            for y, w in out[x]:
                to = d + int(scale / w)
                if to < near.get(y, math.inf):
                    near[y], before[y] = to, [(x, w)]
                    heapq.heappush(queue, (to, y))
                elif to == near.get(y) and y not in dist:
                    before[y].append((x, w))
        sums = {s: {0: (Fraction(0), Fraction(0))}}           # by the number of ties on the path
        low = high = Fraction(0)
        for x in order[1:]:
            mine: dict = {}
            for p, w in before[x]:
                for k, (lo, hi) in sums[p].items():
                    was = mine.get(k + 1, (lo + w, hi + w))
                    mine[k + 1] = min(was[0], lo + w), max(was[1], hi + w)
            sums[x] = mine
            low += min(lo / k for k, (lo, _h) in mine.items())
            high += max(hi / k for k, (_l, hi) in mine.items())
        ends.append((low / norm / (g.n - 1), high / norm / (g.n - 1)))
    return ends, norm * len(every) / sum(every)


def reaching(whole):
    """The local reaching centrality with weights, each path one of the shortest: a node's value lies between the least and the
    largest that its shortest paths give, and is the answer where the two are one. The mean weight of a tie is that of the strongest
    of parallel ones or that of all of them, the same for every node."""
    def rule(g, v):
        try:
            ends, by = _reaching(g)
        except TooLarge:
            return None
        if whole:
            top = max(lo for lo, _hi in ends), max(hi for _lo, hi in ends)
            ends = [(sum(max(Fraction(0), top[0] - hi) for _lo, hi in ends) / (g.n - 1),
                     sum(top[1] - lo for lo, _hi in ends) / (g.n - 1))]
        if len(v) != len(ends):
            return f"{len(ends)} numbers are due, not {len(v)}"
        said = ""
        for times in dict.fromkeys((Fraction(1), by)):
            off = next(((i, x, float(lo * times), float(hi * times)) for i, (x, (lo, hi)) in enumerate(zip(v, ends))
                        if not float(lo * times) * (1 - ROUND) - 1e-12 <= x <= float(hi * times) * (1 + ROUND) + 1e-12), None)
            if off is None:
                return "" if all(lo == hi for lo, hi in ends) else None
            i, x, lo, hi = off
            said = said or f"index {i}: {x!r} is not between {lo!r} and {hi!r}, whatever shortest paths are taken"
            if times != 1:
                said += f"; nor, with every parallel tie in the mean weight, index {i} between {lo!r} and {hi!r}"
        return said
    return rule


# ------------------------------------------------------------------ prominent groups

def _less(reach, group, n):
    """What NetworkX takes off for the ends."""
    k = len(group)
    if all(len(d) == n for d in reach):
        return k * (2 * n - k - 1)
    return sum(1 if t in group else 2 for s in group for t in reach[s] if t != s)


def _stated(g, p, group):
    """NetworkX's value of a group (prominent_group, BSD): the betweenness with endpoints less the endpoints, which it counts from
    the group alone where the network is not (strongly) connected, over (n - k)(n - k - 1), to two decimals."""
    k, n = len(group), g.n
    less = _less([p.distances(s) for s in range(n)], group, n)
    return float((of_group(p, group, True) - less) / ((n - k) * (n - k - 1)))


OVERSTATED = "the update that NetworkX makes after each member of a digraph (F115) gives it, more than the group has"


def _overstated(g, p, group):
    """What NetworkX's search makes of the members in the order they joined, on a digraph where whoever is reached reaches back
    (F115; elsewhere it stops, F290): its update of the betweenness of the paths through two nodes leaves out all three of its corrections unless the
    paths x -> y, x -> member and member -> y are all left. None where a member is not one with the most by that update."""
    n, k = g.n, len(group)
    if n > 40:
        raise TooLarge
    d = [p.distances(s) for s in range(n)]
    if any(s not in d[t] for s in range(n) for t in d[s]):
        return None
    ways = [[0] * n for _ in range(n)]
    for s in range(n):
        ways[s][s] = 1
        for t in sorted(d[s], key=d[s].get):
            if t != s:
                ways[s][t] = sum(ways[s][x] for x in d[s] if d[s][x] + 1 == d[s][t] and d[x][t] == 1)
    on = [[[y in d[x] and t in d[y] and d[x][t] == d[x][y] + d[y][t] for t in range(n)] for y in range(n)] for x in range(n)]
    share = [[Fraction(sum(Fraction(ways[s][v] * ways[v][t], ways[s][t]) for t in range(n) if t != s and on[s][v][t]))
              if v != s else Fraction(len(d[s]) - 1) for v in range(n)] for s in range(n)]
    between = [[sum(share[s][y] * Fraction(ways[s][x] * ways[x][y], ways[s][y]) for s in range(n) if on[s][x][y])
                for y in range(n)] for x in range(n)]
    count, total, had = [[Fraction(x) for x in row] for row in ways], Fraction(0), []
    for a in group:
        if between[a][a] < max(between[x][x] for x in range(n) if x not in had):
            return None
        total += between[a][a]
        had.append(a)
        new, left = [row[:] for row in between], [row[:] for row in count]
        for x in range(n):
            for y in range(n):
                if count[x][y] and count[x][a] and count[a][y]:
                    if on[x][a][y]:
                        part = count[x][a] * count[a][y] / count[x][y]
                        new[x][y] -= between[x][y] * part
                        left[x][y] = count[x][y] * (1 - part)
                    if y != a and on[x][y][a]:
                        new[x][y] -= between[x][a] * count[x][y] * count[y][a] / count[x][a]
                    if x != a and on[a][x][y]:
                        new[x][y] -= between[a][y] * count[a][x] * count[x][y] / count[a][y]
        between, count = new, left
    return float((total - _less(d, group, n)) / ((n - k) * (n - k - 1)))


def _no_tie(v, k, n):
    """Without a tie every group has the betweenness 0: k different nodes of the network are an answer, and so is no node (F291)."""
    nodes = list(v[1:])
    if list(v[:1]) == [0.0] and (not nodes or len(nodes) == len(set(nodes)) == k and all(x in range(n) for x in nodes)):
        return ""
    return f"0 is due without a tie, and {k} different nodes or none"


def _group(g, v, k):
    if g.n < k + 2 or g.n * g.n * (len(g.edges) + g.n) * k > again.WORK * 3:
        raise TooLarge
    if len(v) != k + 1 or not nodes_in(g, v[1:]) or len(set(v[1:])) != k:
        return None, f"a value and {k} different nodes are due"
    return {int(x) for x in v[1:]}, ""


def prominent_members(g, v):
    """The value and the two nodes in order, of a pair that has the most betweenness with endpoints: NetworkX looks for that
    one, and where the network falls apart it need not be the one that has the most without them (F002). Without a tie every pair
    has as much (_no_tie)."""
    if not any(near_of(g)):
        return _no_tie(v, 2, g.n) or ("" if list(v[1:]) == sorted(v[1:]) else "the nodes are not in order")
    try:
        group, wrong = _group(g, v, 2)
        if wrong or list(v[1:]) != sorted(v[1:]):
            return wrong or "the nodes are not in order"
        if math.comb(g.n, 2) * g.n * (len(g.edges) + g.n) > again.WORK * 3:
            return None
        p = Paths(g, distinct=False)
        best = max(of_group(p, set(c), True) for c in itertools.combinations(range(g.n), 2))
        if of_group(p, group, True) != best:
            if g.directed:
                return None                             # F115 can lead the search to another pair
            return "another pair has more betweenness with endpoints"
        x = _stated(g, p, group)
        if g.directed and v[0] > x + 0.005 + 1e-9:
            return None                                 # F115: more than the pair has, by an amount not worked out here
        return "" if abs(v[0] - x) <= 0.005 + 1e-9 else f"the betweenness of the pair is {x!r}"
    except TooLarge:
        return None


def prominent_greedy(k):
    """The value of the group stated, and each node one whose joining gives the most betweenness with endpoints, any of them
    where several do; without a tie any group (_no_tie)."""
    def rule(g, v):
        if not any(near_of(g)):
            return _no_tie(v, k, g.n)
        try:
            group, wrong = _group(g, v, k)
            if wrong:
                return wrong
            p = Paths(g, distinct=False)
            x = _stated(g, p, group)
            if g.directed:
                more = _overstated(g, p, [int(y) for y in v[1:]])
                if more is not None and abs(v[0] - more) <= 0.005 + 1e-9 < abs(v[0] - x):
                    return OVERSTATED
            if not abs(v[0] - x) <= 0.005 + 1e-9:       # no number in its place is as far from it
                return f"the betweenness of the group is {x!r}"
            left, had = set(group), set()
            while left:                                 # the order in which they joined is not told
                gain = {y: of_group(p, had | {y}, True) for y in range(g.n) if y not in had}
                top = max(gain.values())
                now = [y for y in left if gain[y] == top]
                if not now:
                    return f"no node of the group is the best to join {sorted(had)}" if len(left) == k and not g.directed else None
                had.add(now[0])
                left.discard(now[0])
            return ""
        except TooLarge:
            return None
    return rule


# ------------------------------------------------------------------ fits, sums and epidemics

def autocorrelation_model(model):
    """The numbers of a fit of the network lag or error model that does not stop at the end of the parameters: beta and sigma are
    those of the largest likelihood at its rho, the likelihood stated is theirs, and rho is a peak: asked is what the logarithm L of the
    likelihood still gains uphill from it on either side, before the next rho at which I - rho W has no inverse, over |L| + 1. Up to STEP the
    answer is right, a peak more than FAR above refuses it, and otherwise nothing is said: the search ends when a step gains less than STEP, and
    what is left to gain then has no such bound, only what was seen (FAR). Which of several peaks it is, one past such a rho too, is
    not asked: that is the convention. y = 7 v mod 11, x = 1 and
    3 v mod 5, the ties of a node 1 over their number."""
    def rule(g, v):
        import numpy as np
        if len(v) != 5 or not all(map(math.isfinite, v)):
            return "five numbers are due"
        n = g.n
        if n > 400 or n < 3:
            return None
        w = np.zeros((n, n))
        for a, b, _w in g.edges:
            if a != b:
                w[a, b] = 1
                if not g.directed:
                    w[b, a] = 1
        sums = w.sum(1)
        w[sums > 0] /= sums[sums > 0][:, None]
        *beta, rho, sigma, told = v
        y = np.array([7 * i % 11 for i in range(n)], dtype=float)
        x = np.array([[1, 3 * i % 5] for i in range(n)], dtype=float)

        def fit(rho):
            """(beta, sigma, the logarithm of the likelihood, the sign of the determinant) of the best fit at rho"""
            a = np.eye(n) - rho * w
            sign, logdet = np.linalg.slogdet(a)
            ty, tx = a @ y, x if model == "lag" else a @ x
            due = np.linalg.lstsq(tx, ty, rcond=None)[0]
            r = ty - tx @ due
            s = math.sqrt(float(r @ r) / n)
            return due, s, -n / 2 * (math.log(2 * math.pi * s * s) + 1) + float(logdet) if s and sign else math.nan, float(sign)
        due, s, like, sign = fit(rho)
        if not sign or not sigma > 0:
            return "no likelihood there"
        if wrong := compared([*due, s, like], [*beta, sigma, told], 5e-4, 1e-6):
            return wrong
        poles = [1 / z.real for z in np.linalg.eigvals(w) if abs(z.imag) < 1e-9 and abs(z.real) > 1e-9]
        return peak_said(rho, like, uphill(lambda z: fit(z)[2], rho, max((p for p in poles if p < rho), default=-math.inf),
                                           min((p for p in poles if p > rho), default=math.inf)))
    return rule


STEP = 1.5e-8                   # the gain below which R's search by gradients ends, the root of the rounding
# Of 4,707 fits of sna 2.7.2, 4,706 of them to random networks, all that end at a peak have at most 1.3e-7 left to gain (rho 26.2 on two
# arcs among five nodes, where the likelihood is flat; the next 1.6e-8, half of them below 1e-12). FAR is 80 times that.
FAR = 1e-5


LEVEL = 1e-10                   # over |f| + 1: a change below this is rounding, and no way up or down


def climb(f, x, end, up):
    """(the largest value, where) on the way from x to the first peak on one side, up to `end`; where is None if it is still no lower
    a million away or at the end, a rho without a likelihood, beside which it has no largest value. The steps grow with the way gone, so a peak at x is not left for another. Values that differ by rounding alone
    are one: the way goes on over them, and only a fall that is none of rounding ends it. Otherwise the last digit of a flat
    slope would say which way is up, or whether a slope that nears a limit has a peak, and each processor has its own."""
    here, h = f(x), 1e-7 * (1 + abs(x))
    room = LEVEL * (abs(here) + 1)
    before, b, at, best = x, x, x, here
    while abs(b) < 1e6:
        h = min(1.3 * h, abs(end - b) / 2)
        c = b + up * h
        if h <= 1e-12 * (1 + abs(b)):
            return best, None if best > here + room else x
        if not (there := f(c)) >= best - room:
            break
        if there > best:
            before, at, best = b, c, there
        b = c
    else:
        return best, None if best > here + room else x
    if best <= here + room:
        return here, x
    low, high = min(before, c), max(before, c)
    for _ in range(60):
        p, q = low + (high - low) / 3, high - (high - low) / 3
        if f(p) > f(q):
            high = q
        else:
            low = p
    mid = (low + high) / 2
    return max((f(mid), mid), (best, at))


def uphill(f, x, low, high):
    """climb() to both sides of x, between low and high: where the slope at x is 0 both can lead up."""
    return climb(f, x, low, -1), climb(f, x, high, 1)


def peak_said(rho, like, ways):
    """What the two ways up from rho say: a peak on either side that is far above refuses it, whatever the other side does."""
    left = [((top - like) / (abs(like) + 1), top, at) for top, at in ways]
    far = max((x for x in left if x[2] is not None and x[0] > FAR), default=None)
    if far:
        return f"rho {rho!r} is no peak of the likelihood without bounds on rho, which is the tool's reading: its logarithm is {like!r} there " \
            f"and {far[1]!r} at {far[2]!r}" + ("; as the largest within [-1, 1], the definition's reading, an end can be right"
                                               if abs(abs(rho) - 1) <= 1e-6 else "")
    return None if any(at is None or gain > STEP for gain, _top, at in left) else ""


def contested_changes(g, v):
    """ergm's sums, over every pair of nodes, of what its tie changes in degcor, degcrossprod and opentriad. degcrossprod: both
    sums of products are over twice the number of ties as the network is. opentriad: the definition's number (two-paths less
    three times the triangles), less 2^32 for each of some of the pairs. Of degcor nothing is known, so nothing passes."""
    if len(v) != 3:
        return "three numbers are due"
    if g.directed or g.n > 200:
        return None
    near = near_of(g)
    d = [len(x) for x in near]
    m = sum(d) // 2
    if not m:
        return None
    total, products = 0, 0
    for a, b in itertools.combinations(range(g.n), 2):
        on = b in near[a]
        p, q, both = d[a] - on, d[b] - on, len(near[a] & near[b])
        total += p + q - 3 * both
        products += sum(d[x] - (on and x == b) for x in near[a]) - on * p + sum(d[x] - (on and x == a) for x in near[b]) - on * q \
            + (p + 1) * (q + 1)
    wraps = Fraction(total) - Fraction(v[2]) if math.isfinite(v[2]) else Fraction(1, 2)
    if wraps % 2 ** 32 or not 0 <= wraps // 2 ** 32 <= math.comb(g.n, 2):
        return f"opentriad: {v[2]!r} is not {total} less 2^32 for some of the pairs"
    wrong = compared([products / (2 * m)], [v[1]], ROUND)
    return f"degcrossprod: {wrong}" if wrong else None


def spreading(times):
    """The shares of infected and recovered nodes at `times` moments, then the share recovered at the end, means over runs."""
    def rule(g, v):
        if len(v) != 2 * times + 1 or not all(0 <= x <= 1 + ROUND for x in v):
            return f"{2 * times + 1} shares are due"
        sick, well = v[:-1:2], [*v[1:-1:2], v[-1]]
        if any(a + b > 1 + ROUND for a, b in zip(sick, well)):
            return "more nodes than there are"
        if any(b < a - ROUND for a, b in zip(well, well[1:])) or v[-1] < sick[-1] + well[-2] - ROUND:
            return "a node that recovered is infected again, or never recovers"
        return "less than the one node it starts from" if v[-1] < 1 / g.n - ROUND else None
    return rule


def loads(g, v):
    """At most every pair of the others sends its unit through a node."""
    if len(v) != g.n:
        return f"{g.n} numbers are due"
    most = (g.n - 1) * (g.n - 2)
    return next((f"index {i}: {x!r} is no load of {g.n} nodes" for i, x in enumerate(v) if not -1e-9 * most <= x <= most * (1 + ROUND)), None)


def reports(g, v):
    """A tie or none between any two informants, and none to oneself."""
    if len(v) != g.n * g.n or any(x not in (0, 1) for x in v):
        return "0 or 1 for each pair of nodes is due"
    return "a tie of a node to itself" if any(v[i * g.n + i] for i in range(g.n)) else None


def goldberg_radzik_shift(g, v):
    """Lengths w - 3 / 2 for every third tie, w for the others. A loop of length below 0 is a cycle of negative length to
    NetworkX wherever it is: no value."""
    if any(a == b and written(w) - (Fraction(3, 2) if e % 3 == 0 else 0) < 0 for e, (a, b, w) in enumerate(g.edges)):
        return "" if len(v) == 1 and v[0] != v[0] else "no value is due beside a loop of negative length"
    return None


# ------------------------------------------------------------------ random searches

def code_length(g, v):
    """The length of the best code found with modules is not above that of one module, the entropy of the visits, on an
    undirected network, a loop counted once or twice; and not below 0."""
    if len(v) != 1 or not math.isfinite(v[0]):
        return "one number is due"
    if v[0] < -ROUND:
        return "a length below 0"
    if g.directed or not g.edges:
        return None
    longest = 0.0
    for loop in (0, 1, 2):
        at = [0.0] * g.n
        for a, b, _w in g.edges:
            if a == b:
                at[a] += loop
            else:
                at[a] += 1
                at[b] += 1
        total = sum(at)
        longest = max(longest, -math.fsum(x / total * math.log2(x / total) for x in at if x) if total else 0.0)
    return f"{v[0]!r} bits, and one module needs {longest!r}" if v[0] > longest * (1 + ROUND) + ROUND else None


def code_length_igraph(g, v):
    """igraph's flow is not the plain walk (its visits are another distribution over the nodes): the length of one module is an
    entropy of n numbers, log2(n) at most. Without a tie igraph's length is 0."""
    if not g.edges:
        return "" if list(v) == [0.0] else "0 is due without a tie"
    if len(v) != 1 or not math.isfinite(v[0]):
        return "one number is due"
    return None if -ROUND <= v[0] <= math.log2(g.n) * (1 + ROUND) + ROUND else f"{v[0]!r} bits, and one module needs at most {math.log2(g.n)!r}"


def quality(g, q, k, resolution, cpm, weighted):
    """What is wrong with a quality of k groups. Modularity: the share of the ties inside less `resolution` times the sum of the
    squares of k shares that sum to 1, at least 1 / k. The constant Potts model: the share of the ties inside less
    `resolution` for each two nodes of a group, over 2 m; k groups have at least n (n / k - 1) such pairs, in both orders, and at
    most n n with the nodes themselves. Without weights both are a whole number over a common denominator. All of it for the
    network as it is, with parallel ties taken once, or without loops as well."""
    simple = {(min(a, b), max(a, b)) for a, b, _w in g.edges}
    sizes = {len(g.edges), len(simple), sum(a != b for a, b in simple), sum(a != b for a, b, _w in g.edges)} - {0}
    low, high = (-resolution * g.n * g.n / (2 * min(sizes)), 1 - resolution * g.n * (g.n / k - 1) / (2 * max(sizes))) if cpm \
        else (-resolution, 1 - resolution / k)
    if not low - ROUND <= q <= high + ROUND:
        return f"a quality of {q!r} with {k} groups"
    if weighted:
        return ""
    part = Fraction(resolution).limit_denominator(1000).denominator
    for m in sizes:
        parts = (2 * m if cpm else 4 * m * m) * part
        if parts > 1e8 or abs(q * parts - round(q * parts)) <= parts * 1e-12 + 1e-9:
            return ""
    return f"a quality of {q!r}, which is no whole number of its parts"


def outcomes(seeds=200, resolution=1.0, cpm=False, weighted=False):
    """The outcomes of a random search for groups, one for each seed: the quality and the number of groups, each possible."""
    def rule(g, v):
        if len(v) < seeds or any(len(r) != 2 for r in v):
            return f"{seeds} outcomes of a quality and a number of groups are due"
        if g.directed or not g.edges or any(w < 0 for *_e, w in g.edges):
            return None
        for i, (q, k) in enumerate(v):
            if not _whole(k) or not 1 <= k <= g.n or not math.isfinite(q):
                return f"seed {i}: {k!r} groups, quality {q!r}"
            wrong = quality(g, q, int(k), resolution, cpm, weighted)
            if wrong:
                return f"seed {i}: {wrong}"
        return None
    rule.refuses_only = True
    return rule


def merged(weighted, resolution=1.0):
    """The modularity where greedy mergers end, whichever of equally good ones is taken (runner/again.py greedy). Where the
    runs are too many to follow, or for another resolution: what the modularity of any groups is (quality)."""
    ends = again.greedy(weighted)

    def rule(g, v):
        if len(v) != 1:
            return "one number is due"
        if not g.edges or any(w < 0 for *_e, w in g.edges):
            return None
        wrong = quality(g, v[0], g.n, resolution, False, weighted) if math.isfinite(v[0]) else "no number"
        return wrong or (ends(g, v) if resolution == 1.0 else None)
    return rule


def of_groups(resolution=1.0, cpm=False):
    """The quality of some division into groups."""
    def rule(g, v):
        if len(v) != 1:
            return "one number is due"
        if not g.edges or g.directed:
            return None
        return quality(g, v[0], g.n, resolution, cpm, False) if math.isfinite(v[0]) else "no number"
    return rule


def energy(simple):
    """Reichardt and Bornholdt's energy of some division of the simple network: less the ties inside, more what the null
    model expects there, a whole number over 2 m, or with one density for all pairs and half its weight over n (n - 1)."""
    def rule(g, v):
        m = len({(min(a, b), max(a, b)) for a, b, _w in g.edges if a != b})
        if len(v) != 1 or not math.isfinite(v[0]):
            return "one number is due"
        if not m:
            return None
        x = v[0] * (g.n * (g.n - 1) if simple else 2 * m)
        if not -m * (1 + ROUND) <= v[0] <= m * (1 + ROUND):
            return f"an energy of {v[0]!r} with {m} ties"
        return None if abs(x - round(x)) <= 1e-9 * max(1.0, abs(x)) + 1e-9 else f"an energy of {v[0]!r}, which is no whole number of its parts"
    return rule


def labels(g, v):
    """A group for each node."""
    return None if len(v) == g.n and all(_whole(x) and x >= 0 for x in v) else f"{g.n} whole numbers are due"


def mean_modularity(g, v):
    if not g.edges:
        return None
    if len(v) != 1 or not math.isfinite(v[0]):
        return "one number is due"
    return None if -1 <= v[0] <= 1 - 1 / max(g.n, 1) else f"{v[0]!r} is no modularity"


# ------------------------------------------------------------------ triangles of parallel edges

MOST_SUMS = 1 << 22             # triangles counted with their edges: more than this many are not listed


def triples_with_parallels(g, v):
    """JGraphT's global clustering coefficient where parallel edges and loops count (finding F172): 3 T over the sum of
    d (d - 1) / 2, d the ends of edges at a node. T has a triangle once per choice of its parallel edges, but where its node
    of least degree has a degree below floor(sqrt(n)), the edges opposite that node count once. Which of two nodes of equal least
    degree that is goes with the identity of the node objects, from one run to the next, by one order of all nodes: on four nodes of
    degree 4 (0-1, 0-3, 1-2, 2-3 once, 0-2 and 1-3 twice) and 60 without edges the tool gave 0.75 and 0.875 in 3,000 runs, which are
    what the 24 orders give, and never 0.5, 0.625 or 1, which some choice in each triangle by itself would. So the sums T of all
    orders are listed, as the bits of one number. An order matters only among the nodes that tie in some triangle, group by group; in a group of
    more than TIED nodes each triangle chooses by itself, and the list is wider there than what the tool can give."""
    if g.directed:
        return None
    if len(v) != 1:
        return "one number is due"
    many, deg = defaultdict(int), [0] * g.n
    for a, b, _w in g.edges:
        deg[a] += 1
        deg[b] += 1
        if a != b:
            many[min(a, b), max(a, b)] += 1
    near = near_of(g)
    pairs, low = sum(d * (d - 1) // 2 for d in deg), math.isqrt(g.n)
    if not pairs:
        return "" if v[0] != v[0] else "no two edges meet, and there is a value"
    base, open_ = 0, []                         # the sum of the others, and of each open triangle its count by the node taken
    for (a, b), ab in many.items():
        for c in near[a] & near[b]:
            if c > b:
                ac, bc = many[a, c], many[b, c]
                every, least = ab * ac * bc, min(deg[a], deg[b], deg[c])
                counts = {a: every} if least >= low else {x: every // m for x, m in ((a, bc), (b, ac), (c, ab)) if deg[x] == least}
                base += min(counts.values())
                if len(set(counts.values())) > 1:
                    open_.append({x: y - min(counts.values()) for x, y in counts.items()})
    room = sum(max(x.values()) for x in open_)
    if room > MOST_SUMS or room * len(open_) > MOST_SUMS << 6:
        return None
    sums = 1
    for group in tied_groups(open_):
        few, many_ = sorted((sums, sums_of_orders(group)), key=int.bit_count)
        if few.bit_count() * room > MOST_SUMS << 12:
            return None
        sums = 0
        while few:                              # every sum so far with every one of this group
            k = few.bit_length() - 1
            sums, few = sums | many_ << k, few ^ 1 << k
    if not math.isfinite(v[0]):
        return "no number, and there are triples"
    k = round(v[0] * pairs / 3) - base
    if 0 <= k <= room and sums >> k & 1 and abs(v[0] - 3 * (base + k) / pairs) <= 1e-14 * v[0]:
        return ""
    return f"no order of equal nodes gives {v[0]!r}: {bin(sums).count('1')} values are possible, " \
           f"{3 * base / pairs!r} to {3 * (base + room) / pairs!r}"


TIED = 12                       # nodes of a group whose orders are all followed


def tied_groups(open_) -> list[list[dict]]:
    """The triangles {node that can be taken: what it adds}, those that share such a node, or are joined by others, together."""
    groups: list = []
    for t in open_:
        nodes, same = set(t), [t]
        rest = []
        for seen, those in groups:
            if seen & nodes:
                nodes |= seen
                same += those
            else:
                rest.append((seen, those))
        groups = [*rest, (nodes, same)]
    return [those for _nodes, those in groups]


def sums_of_orders(triangles) -> int:
    """The bits of the sums that the orders of the nodes give, each triangle taking the first of its own. The nodes are laid down one
    after another: the first one settles the triangles it is in, and what the others add hangs only on which of them are left."""
    nodes = sorted(set().union(*triangles))
    if len(nodes) > TIED:
        out = 1
        for t in triangles:
            more, out = out, 0
            for x in set(t.values()):
                out |= more << x
        return out
    at = {x: 1 << i for i, x in enumerate(nodes)}
    whole = [(sum(at[x] for x in t), {at[x]: y for x, y in t.items()}) for t in triangles]
    sums = [1]                  # by the set of nodes that are left
    for left in range(1, 1 << len(nodes)):
        open_, out = [adds for has, adds in whole if has & left == has], 0
        for i in range(len(nodes)):
            if left >> i & 1:
                out |= sums[left & ~(1 << i)] << sum(adds.get(1 << i, 0) for adds in open_)
        sums.append(out)
    return sums[-1]


# ------------------------------------------------------------------ Gephi's eigenvector centrality

GEPHI_MOST, GEPHI_ALONE = 400, 4000


def gephi_iterate(g, either=False, runs=10 ** 6):
    """(Gephi's eigenvector centrality after `runs` steps (finding F014), how often another node takes the largest sum after step 4,000), None
    above 400 nodes. A step is z = z + B x, x = z / max z, from z = 0 and x = 1, B_vu the edges u -> v, a loop once; with `either` the
    directions are left out, and p arcs one way and q the other are max(p, q) edges.

    From step 4,000 on many are taken at once, up to a quarter of those behind: together they multiply z by
    exp(sum of log(I + B / m_j)), m_j = max z, and m_j is a polynomial through its values at eight of the steps as long as one node
    holds the largest sum. Where another takes over, m_j has a corner: there the block is halved until the steps about it are taken
    alone. Without that the result was 1.3e-8 off on 106 nodes and 87 arcs without a
    cycle, where node 56 passes node 35 at step 42,614; a million single steps give Gephi's values there to 3e-16, these blocks to 2.3e-14."""
    import numpy as np
    if not 0 < g.n <= GEPHI_MOST:
        return None
    b, z, x = np.zeros((g.n, g.n)), np.zeros(g.n), np.ones(g.n)
    for u, v, _w in g.edges:
        b[v, u] += 1
        if not g.directed and u != v:
            b[u, v] += 1
    if either:
        b = np.maximum(b, b.T)
    if not b.any():
        return [0.0] * g.n, 0
    poly = np.polynomial.polynomial
    k, size, held, changes = 0, 0, 0, 0
    while k < runs:
        size = min(k // 4, runs - k, 4 * size or runs) if k >= GEPHI_ALONE else 0
        while size > 8:
            at = np.unique(np.round((1 - np.cos(np.pi * np.arange(8) / 7)) / 2 * size).astype(int))
            top, one = z.max(), True
            m = top * (1 + at / k)
            for _ in range(20):
                grown = top * poly.polyval(np.arange(size) / size, poly.polyfit(at / size, m / top, len(at) - 1))
                sums = [np.concatenate(([0.0], np.cumsum(grown ** -p)))[at, None] * (-1) ** (p + 1) / p for p in (1, 2, 3, 4)]
                y = term = np.repeat(z[None], len(at), 0)
                for i in range(1, 60):
                    power, term = term, 0.0
                    for a in sums:
                        power = power @ b.T
                        term = term + a * power / i
                    y = y + term
                    if np.abs(term).max() <= 1e-17 * y.max():
                        break
                last, m = m, y.max(axis=1)
                one = bool((y[:, held] >= m * (1 - 1e-13)).all())
                if not one or np.abs(m - last).max() <= 1e-14 * m.max():
                    break
            if one:
                z, k = y[-1], k + size
                break
            size //= 2
        else:
            z, k = z + b @ (z / z.max() if k else x), k + 1
        if z[held] < z.max() * (1 - 1e-13):
            held, changes = int(np.argmax(z)), changes + (k > GEPHI_ALONE)
    return (z / z.max()).tolist(), changes


def gephi_eigenvector(either=False):
    """The rule of Gephi's eigenvector centrality: its own iteration, to the 1e-9 of its reading."""
    def rule(g, v):
        due = gephi_iterate(g, either)
        return None if due is None else compared(due[0], v, ROUND, ROUND)
    return rule
