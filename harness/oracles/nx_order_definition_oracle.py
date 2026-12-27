#!/usr/bin/env python3
"""Definition oracle for group C's NetworkX-ordered results (encodings:
manifest/nx_order.yaml): triangles by enumerating node triples of the
simple undirected graph, and flow hierarchy from strongly connected
components found by mutual reachability; the prominent group's value
by exhaustive search over the groups (unweighted: breadth-first path counts;
weighted, with endpoints and not normalized: exact integer path lengths and
inclusion-exclusion over the group's members), and the group itself where one group alone
reaches it, its members by decreasing betweenness; the greedy prominent group by
adding, k times, the node of largest exact group betweenness with endpoints,
declining where two nodes tie. The ordered results (Kosaraju,
biconnected component edges, label spreading) are compared with NetworkX
only, whose order they reproduce.

    python3 oracles/nx_order_definition_oracle.py
"""

from __future__ import annotations

import itertools
import math
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, closes_negative_cycle  # noqa: E402
import exact_lengths  # noqa: E402
import listed_paths  # noqa: E402
import unit  # noqa: E402
from runner import objects  # noqa: E402

ORACLE = "definition"
AREA = "nx_order"


def prominent_undefined(fx, k):
    """Networks on which the normalized group betweenness has no value: it divides by
    (n - k)(n - k - 1), the ordered pairs outside the group, and with n < k there is no group."""
    return fx.n < k + 2


def triangles(fx):
    adj = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    t = [0] * fx.n
    for a, b, c in itertools.combinations(range(fx.n), 3):
        if b in adj[a] and c in adj[a] and c in adj[b]:
            t[a] += 1
            t[b] += 1
            t[c] += 1
    return t


def flow_hierarchy(fx, weighted):
    if not fx.src:
        return [math.nan]       # a share of no arc: 0/0
    n = fx.n
    reach = [[False] * n for _ in range(n)]
    for i in range(n):
        reach[i][i] = True
    for a, b in zip(fx.src, fx.tgt):
        reach[a][b] = True
    for k in range(n):
        for i in range(n):
            if reach[i][k]:
                for j in range(n):
                    if reach[k][j]:
                        reach[i][j] = True
    inner = total = Fraction(0)
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = Fraction(fx.weights[i]) if weighted else Fraction(1)
        total += w
        if reach[a][b] and reach[b][a]:
            inner += w
    if total == 0:
        return None                     # the arcs' weights sum to 0: a share of nothing
    return [float(1 - inner / total)]


def directed_clustering(fx, weighted):
    """Fagiolo's (2007) coefficient. Weighted, W holds the total weight of the arcs of an ordered
    pair (whatever the order of the rows, as the undirected Onnela entry reads parallel edges) over
    the largest of these totals; a loop is no side of a triangle and is out of W and of its scale.
    A node with fewer than two partners has no pair of them to close: 0/0, and 0 by the convention
    the entry names."""
    n = fx.n
    succ = [dict() for _ in range(n)]
    pred = [dict() for _ in range(n)]
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = fx.weights[i] if weighted else 1.0
        if a != b:
            succ[a][b] = succ[a].get(b, 0) + Fraction(w) if weighted else 1.0
            pred[b][a] = True
    top = max((w for row in succ for w in row.values()), default=1) if weighted else 1.0
    if top == 0:
        return None                     # the weights are read as shares of the largest one

    share = [{v: float(w / top) for v, w in row.items()} for row in succ]
    into = [{u: share[u][v] for u in row} for v, row in enumerate(pred)]     # share of the arc u -> v under into[v][u]

    out = []
    for i in range(n):
        P, S = set(pred[i]), set(succ[i])
        near = P | S
        t = 0.0
        # Every directed triangle i, j, k: each ordered choice of j (as a
        # predecessor and as a successor) and k (in P or S, and adjacent to
        # j either way).
        for j, jin in [(j, True) for j in P] + [(j, False) for j in S]:
            wij = into[i][j] if jin else share[i][j]
            for sides in (into[j], share[j]):
                for k, wjk in sides.items():
                    if k in near:
                        for ends in (into[i], share[i]):
                            if k in ends:
                                t += (wij * ends[k] * wjk) ** (1 / 3) if weighted else 1.0
        dt, db = len(P) + len(S), len(P & S)
        pairs = dt * (dt - 1) - 2 * db
        out.append(0.0 if pairs == 0 else t / (2 * pairs))
    return out


def successor_transitivity(fx):
    """No value (0/0) where no node has two successors."""
    succ = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            succ[a].add(b)
    tri = sum(len(succ[v] & succ[w]) for v in range(fx.n) for w in succ[v])
    con = sum(len(s) * (len(s) - 1) for s in succ)
    return [math.nan if con == 0 else tri / con]


def node_reciprocity(fx):
    succ = [set() for _ in range(fx.n)]
    pred = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        succ[a].add(b)
        pred[b].add(a)
    out = []
    for v in range(fx.n):
        tot = len(succ[v]) + len(pred[v])
        out.append(math.nan if tot == 0 else float(Fraction(2 * len(succ[v] & pred[v]), tot)))
    return out


def _near_best_pairs(n, searches):
    """The pairs of nodes whose group betweenness, in floating point, is within 1e-9 (relative) of the largest
    over all pairs: the largest in exact fractions is among them. For a pair {x, y} the paths through it are
    those through x and those through y less those through both, and paths that start or end in the other
    member are left out."""
    import numpy as np
    if max((x for _, _, sigma in searches for x in sigma.values()), default=0) >= 2 ** 53:
        raise ValueError("path counts beyond float precision")
    dist, sig = np.full((n, n), -1, dtype=np.int64), np.zeros((n, n))
    for s, (d, _, sigma) in enumerate(searches):
        for t, x in d.items():
            dist[s, t], sig[s, t] = x, sigma[t]
    met = dist >= 0
    share = np.where(met & ~np.eye(n, dtype=bool), 1.0 / np.where(sig > 0, sig, 1.0), 0.0)
    alone, starts, ends = np.zeros(n), np.zeros((n, n)), np.zeros((n, n))
    both = np.zeros((n, n))
    for x in range(n):
        past = met[:, x, None] & met[None, x, :] & (dist[:, x, None] + dist[None, x, :] == dist)
        past[x, :] = past[:, x] = False
        part = np.where(past, sig[:, x, None] * sig[None, x, :] * share, 0.0)      # by s and t, through x
        alone[x], starts[x], ends[x] = part.sum(), part.sum(axis=1), part.sum(axis=0)
        for y in range(n):                          # through x and then y, both between s and t
            if x != y and met[x, y]:
                then = past & met[None, y, :] & (dist[:, x, None] + dist[x, y] + dist[None, y, :] == dist)
                then[:, y] = then[y, :] = False
                both[x, y] = (np.where(then, sig[:, x, None] * sig[None, y, :] * share, 0.0) * sig[x, y]).sum()
    score = alone[:, None] - starts - ends
    score = score + score.T - both - both.T
    pairs = [(x, y) for x in range(n) for y in range(x + 1, n)]
    top = max(score[p] for p in pairs)
    return [p for p in pairs if score[p] >= top - 1e-9 * max(1.0, abs(top))]


_BEST = {"key": None, "value": None}


def _best_groups(fx, k):
    """(the largest group betweenness without endpoints over all k-node groups, the groups
    that reach it), in exact fractions; kept for the fixture just computed, so that the value
    and the group entries search once."""
    key = (fx.name, fx.n, fx.directed, tuple(fx.src), tuple(fx.tgt), k)
    if _BEST["key"] != key:
        adj, searches = _path_counts(fx)
        best, arg = None, []
        for group in _near_best_pairs(fx.n, searches) if k == 2 else itertools.combinations(range(fx.n), k):
            through, _ = _group_betweenness(adj, searches, set(group))
            if best is None or through > best:
                best, arg = through, [group]
            elif through == best:
                arg.append(group)
        _BEST["key"], _BEST["value"] = key, (best, arg, adj, searches)
    return _BEST["value"]


def prominent_value(fx, k):
    """Largest normalized group betweenness over all k-node groups, from
    shortest-path counts (breadth-first; parallel arcs and loops do not
    change them) with exact fractions."""
    if prominent_undefined(fx, k):
        return [math.nan]
    best, _, _, _ = _best_groups(fx, k)
    n = fx.n
    return [float(best / ((n - k) * (n - k - 1)))]


def prominent_group(fx, k):
    """The value of prominent_value, then the one group that reaches it, its members in
    increasing order (a group is a set: the order NetworkX lists it in is that of its
    search). None where several groups reach the largest value in exact arithmetic."""
    if prominent_undefined(fx, k):
        return [math.nan]
    best, arg, adj, searches = _best_groups(fx, k)
    if len(arg) != 1:
        return None
    n = fx.n
    return [float(best / ((n - k) * (n - k - 1))), tuple(sorted(arg[0]))]


def _path_counts(fx):
    """Adjacency (loops dropped, parallel arcs merged) and, from every source, the
    breadth-first distances, visiting order and shortest-path counts."""
    n = fx.n
    adj = [set() for _ in range(n)]
    for a, b in zip(fx.src, fx.tgt):
        if a == b:
            continue
        adj[a].add(b)
        if not fx.directed:
            adj[b].add(a)
    adj = [sorted(r) for r in adj]
    searches = []
    for s in range(n):
        dist = {s: 0}
        order = [s]
        for v in order:
            for w in adj[v]:
                if w not in dist:
                    dist[w] = dist[v] + 1
                    order.append(w)
        sigma = dict.fromkeys(order, 0)
        sigma[s] = 1
        for v in order:
            for w in adj[v]:
                if dist[w] == dist[v] + 1:
                    sigma[w] += sigma[v]
        searches.append((dist, order, sigma))
    return adj, searches


def _group_betweenness(adj, searches, inside):
    """(the sum over ordered pairs s != t outside the group of the share of shortest s-t
    paths through it, the number of ordered pairs s != t joined by a path with s or t in
    it), in exact fractions: the paths avoiding the group are counted by a breadth-first
    pass that never leaves a member."""
    through, ends = Fraction(0), 0
    for s, (dist, order, sigma) in enumerate(searches):
        if s in inside:
            ends += len(order) - 1
            continue
        avoid = dict.fromkeys(order, 0)
        avoid[s] = 1
        for v in order:
            if v in inside:
                continue
            for w in adj[v]:
                if dist[w] == dist[v] + 1:
                    avoid[w] += avoid[v]
        for t in order:
            if t == s:
                continue
            if t in inside:
                ends += 1
            else:
                through += Fraction(sigma[t] - avoid[t], sigma[t])
    return through, ends


def prominent_greedy(fx, k):
    """The greedy prominent group of Puzis, Elovici and Dolev (2007): k times, add the node
    whose joining gives the largest group betweenness counting the pairs with an endpoint in
    the group as passing through it (the search NetworkX documents as greedy); then the
    normalized group betweenness without endpoints over (n - k)(n - k - 1), rounded to two
    decimals, and the group in the order its members were added. None where two nodes tie
    for the largest at some step: the group is then not uniquely defined."""
    if prominent_undefined(fx, k):
        return [math.nan]
    adj, searches = _path_counts(fx)
    group = []
    for _ in range(k):
        best, arg = None, []
        for v in range(fx.n):
            if v in group:
                continue
            through, ends = _group_betweenness(adj, searches, set(group) | {v})
            score = through + ends
            if best is None or score > best:
                best, arg = score, [v]
            elif score == best:
                arg.append(v)
        if len(arg) > 1:
            return None
        group.append(arg[0])
    through, _ = _group_betweenness(adj, searches, set(group))
    n = fx.n
    return [float(through / ((n - k) * (n - k - 1))), tuple(group)]


def first_seen_lists(n, arcs):
    """Neighbour lists in the order of each neighbour's first arc."""
    out = [[] for _ in range(n)]
    for a, b in arcs:
        if b not in out[a]:
            out[a].append(b)
    return out


def dfs_finish(n, nbrs):
    """Finish order of a depth-first search with roots 0..n-1 and neighbours
    in list order."""
    seen, order = set(), []
    for root in range(n):
        if root in seen:
            continue
        seen.add(root)
        stack = [(root, iter(nbrs[root]))]
        while stack:
            v, it = stack[-1]
            for w in it:
                if w not in seen:
                    seen.add(w)
                    stack.append((w, iter(nbrs[w])))
                    break
            else:
                stack.pop()
                order.append(v)
    return order


def kosaraju_order(fx):
    """Strong components (mutual reachability), ordered as NetworkX's
    kosaraju_strongly_connected_components yields them: by decreasing latest
    finish time, over the component's nodes, of a depth-first search of the
    reversed graph (predecessors in the order of their first arc)."""
    n = fx.n
    arcs = list(zip(fx.src, fx.tgt))
    succ = first_seen_lists(n, arcs)
    pred = first_seen_lists(n, [(b, a) for a, b in arcs])
    finish = {v: i for i, v in enumerate(dfs_finish(n, pred))}

    def reach(v):
        seen, stack = {v}, [v]
        while stack:
            for w in succ[stack.pop()]:
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        return seen
    r = [reach(v) for v in range(n)]
    comps = {frozenset(w for w in r[v] if v in r[w]) for v in range(n)}
    ranked = sorted(comps, key=lambda c: -max(finish[v] for v in c))
    return [tuple(sorted(c)) for c in ranked]


def biconnected_order(fx):
    """Biconnected components as edge lists, in the order NetworkX's
    biconnected_component_edges yields them: a depth-first search (roots
    0..n-1, neighbours in the order of their first edge) closes a component
    when it finishes a child c of p with low(c) >= disc(p), the component
    being the edges met since the tree edge (p, c). A tree edge is written
    (parent, child), any other edge (later-discovered end, earlier end), a
    self-loop (v, v) once, and loops at a search root are never closed into
    a component."""
    n = fx.n
    arcs = []
    for a, b in zip(fx.src, fx.tgt):
        arcs += [(a, b), (b, a)] if a != b else [(a, a)]
    nbrs = first_seen_lists(n, arcs)
    disc, low, out = {}, {}, []
    for root in range(n):
        if root in disc:
            continue
        disc[root] = low[root] = len(disc)
        edges, at = [], {}
        stack = [(root, root, iter(nbrs[root]))]
        while stack:
            gp, p, it = stack[-1]
            c = next(it, None)
            if c is not None:
                if c == gp:
                    continue
                if c in disc:
                    if disc[c] <= disc[p]:
                        low[p] = min(low[p], disc[c])
                        at[p, c] = len(edges)
                        edges.append((p, c))
                else:
                    disc[c] = low[c] = len(disc)
                    at[p, c] = len(edges)
                    edges.append((p, c))
                    stack.append((p, c, iter(nbrs[c])))
                continue
            stack.pop()
            if not stack:
                break
            if len(stack) == 1 or low[p] >= disc[gp]:
                i = at[gp, p]
                out.append(tuple(sorted(u * n + v for u, v in edges[i:])))
                del edges[i:]
            if len(stack) > 1:
                low[gp] = min(low[gp], low[p])
    return out


def label_spreading(fx, e, rel=1e-9):
    """Semi-supervised node classes from the closed forms of the two papers; seeds are the
    nodes v % 4 == 0 with class (v // 4) % 3, and W is the summed adjacency.

    Harmonic function (Zhu, Ghahramani and Lafferty 2003): the scores f are harmonic on the
    unlabelled nodes, (D_uu - W_uu) f_u = W_ul f_l, with f_l the seeds' indicator rows; solved
    in exact integer arithmetic (fraction-free elimination of the grounded Laplacian, which is
    positive definite on the nodes joined to a seed, so no pivot is zero). A self-loop cancels
    in D - W. A node that no path joins to a seed has no harmonic value.

    Local and global consistency (Zhou, Bousquet, Lal, Weston and Scholkopf 2004): F* = (I -
    alpha S)^-1 Y, S = D^-1/2 W D^-1/2 with W_ii = 0 as the paper sets it and Y the seeds'
    indicator rows (consistent_scores). No value with a negative weight (D^-1/2 is not real).

    Each node takes the class of its largest score, and -1 where no class is singled out:
    another class within rel of the largest, or every score 0 (no seed reaches the node). An
    iteration count (`max_iter`) is a tool's own cap and no part of the value."""
    from fractions import Fraction
    n = fx.n
    seeds = {v: (v // 4) % 3 for v in range(0, n, 4)}
    classes = sorted(set(seeds.values()))
    k = len(classes)
    if e.get("method") != "consistency":
        A = [[0] * n for _ in range(n)]
        for a, b in zip(fx.src, fx.tgt):
            if a != b:
                A[a][b] += 1
                A[b][a] += 1
        # the unlabelled nodes joined to a seed
        seen = set(seeds)
        frontier = list(seeds)
        while frontier:
            v = frontier.pop()
            for w in range(n):
                if A[v][w] and w not in seen:
                    seen.add(w)
                    frontier.append(w)
        unknown = [v for v in range(n) if v in seen and v not in seeds]
        pos = {v: i for i, v in enumerate(unknown)}
        m = len(unknown)
        M = [[0] * (m + k) for _ in range(m)]
        for v in unknown:
            row = M[pos[v]]
            row[pos[v]] = sum(A[v])
            for w in range(n):
                if not A[v][w]:
                    continue
                if w in pos:
                    row[pos[w]] -= A[v][w]
                else:
                    row[m + classes.index(seeds[w])] += A[v][w]
        prev = 1
        for c in range(m):                       # Bareiss: every division is exact
            piv = M[c][c]
            if piv == 0:
                raise RuntimeError("zero pivot in a grounded Laplacian")
            for r in range(c + 1, m):
                f = M[r][c]
                if f or prev != 1 or piv != 1:
                    Mr, Mc = M[r], M[c]
                    M[r] = [0] * (c + 1) + [(Mr[j] * piv - f * Mc[j]) // prev for j in range(c + 1, m + k)]
            prev = piv
        F = [[Fraction(0)] * k for _ in range(n)]
        for v, c in seeds.items():
            F[v][classes.index(c)] = Fraction(1)
        sol = [[Fraction(0)] * k for _ in range(m)]
        for r in range(m - 1, -1, -1):
            for c in range(k):
                acc = Fraction(M[r][m + c]) - sum(M[r][j] * sol[j][c] for j in range(r + 1, m) if M[r][j])
                sol[r][c] = acc / M[r][r]
        for v in unknown:
            F[v] = sol[pos[v]]
    else:
        if e.get("weighted") and fx.weights and any(w < 0 for w in fx.weights):
            return None
        F, rel = consistent_scores(fx, e, seeds, classes), Decimal(repr(rel))
    out = []
    for v in range(n):
        top = max(F[v])
        shared = not top or sum(1 for x in F[v] if top - x <= rel * top) > 1
        out.append(-1.0 if shared else float(classes[F[v].index(top)]))
    return out


def consistent_scores(fx, e, seeds, classes):
    """F* = (I - alpha S)^-1 Y, one row a node, in 50 digits. With F* = D^1/2 G the system is (D - alpha W) G = D^1/2 Y, whose
    diagonal is at every node alpha times its ties and 1 - alpha times its strength over. The nodes are
    eliminated by their ties and that excess, never by a difference (Grassmann, Taksar and Heyman 1985): every number is
    a sum of products of numbers of 0 or more, so that each score has its own digits however small it is
    beside the others, and is 0 just where no seed reaches the node."""
    k = len(classes)
    with localcontext() as c:
        c.prec, c.Emin, c.Emax = 50, -10 ** 9, 10 ** 9
        alpha = Decimal(str(e.get("alpha", 0.99)))
        ties = [{} for _ in range(fx.n)]
        for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
            w = Decimal(fx.weights[i]) if e.get("weighted") and fx.weights else Decimal(1)
            if a != b and w:
                ties[a][b] = ties[b][a] = ties[a].get(b, 0) + w
        strength = [sum(row.values(), Decimal(0)) for row in ties]
        left = [{b: alpha * w for b, w in row.items()} for row in ties]
        over = [(1 - alpha) * d for d in strength]
        due = [[d.sqrt() if seeds.get(v) == x else Decimal(0) for x in classes] for v, d in enumerate(strength)]
        order, pivot, waiting = [], {}, {v for v in range(fx.n) if ties[v]}
        while waiting:
            v = min(waiting, key=lambda u: (len(left[u]), u))
            waiting.remove(v)
            order.append(v)
            pivot[v] = over[v] + sum(left[v].values())
            for a, w in left[v].items():
                share, row = w / pivot[v], left[a]
                del row[v]
                for b, x in left[v].items():
                    if b != a:
                        row[b] = row.get(b, 0) + share * x
                over[a] += share * over[v]
                due[a] = [p + share * q for p, q in zip(due[a], due[v])]
        G = {}
        for v in reversed(order):
            G[v] = [(due[v][x] + sum((w * G[b][x] for b, w in left[v].items()), Decimal(0))) / pivot[v] for x in range(k)]
        return [[strength[v].sqrt() * g for g in G[v]] if v in G else [Decimal(int(seeds.get(v) == x)) for x in classes]
                for v in range(fx.n)]


def label_spreading_steps(fx, e, rel=1e-9):
    """NetworkX's documented procedure for the same two methods, not their papers' value: `steps`
    times F <- P F + B from F = 0 (harmonic: P = D^-1 W with the seeds' rows 0 and B their
    indicators; consistency: P = alpha S and B = (1 - alpha) Y; W the summed adjacency as an edge
    list gives it, a loop once, S scaled by its column sums), then the class of the largest score,
    the first class where every score is still 0, and -1 where another class is within rel of a
    positive largest score."""
    n = fx.n
    seeds = {v: (v // 4) % 3 for v in range(0, n, 4)}
    classes = sorted(set(seeds.values()))
    weighted = e.get("weighted") and fx.weights
    if weighted and any(w < 0 for w in fx.weights):
        return None
    W = [{} for _ in range(n)]
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = float(fx.weights[i]) if weighted else 1.0
        W[a][b] = W[a].get(b, 0.0) + w
        if a != b:
            W[b][a] = W[b].get(a, 0.0) + w
    deg = [math.fsum(row.values()) or 1.0 for row in W]
    alpha = e.get("alpha", 0.99)
    consistency = e.get("method") == "consistency"
    P, B = [], []
    for v in range(n):
        if consistency:
            P.append([(u, alpha * w / math.sqrt(deg[u] * deg[v])) for u, w in W[v].items()])
        else:
            P.append([] if v in seeds else [(u, w / deg[v]) for u, w in W[v].items()])
        B.append([(1 - alpha if consistency else 1.0) if seeds.get(v) == c else 0.0 for c in classes])
    F = [[0.0] * len(classes) for _ in range(n)]
    for _ in range(e["steps"]):
        F = [[math.fsum([B[v][c]] + [p * F[u][c] for u, p in P[v]]) for c in range(len(classes))] for v in range(n)]
    out = []
    for row in F:
        top = max(row)
        shared = top > 0 and sum(1 for x in row if abs(x - top) <= rel * top) > 1
        out.append(-1.0 if shared else float(classes[row.index(top)]))
    return out


def _exact_lengths(fx):
    """Arc lengths as integers: each weight read as the exact decimal it is written as (Fraction of
    its shortest repr) and all of them scaled by the common denominator, so path lengths add and
    compare exactly."""
    ws = [Fraction(repr(float(w))) for w in fx.weights]
    scale = math.lcm(*(w.denominator for w in ws)) if ws else 1
    return [int(w * scale) for w in ws]


def _listed_prominent(adj, k):
    """The largest sum over the ordered pairs (s, t), over all groups of k nodes, of the share of the shortest
    s-t paths that hold a member (s and t included), the paths listed one by one (listed_paths). For every set
    of up to k nodes the share of the paths that hold all of it is added up over the pairs; a group's sum
    follows by inclusion and exclusion over its subsets. Exact throughout."""
    n = len(adj)
    arcs = [[(b, w, 1) for b, w in row.items()] for row in adj]
    d = exact_lengths.distances(n, [(a, b, w) for a in range(n) for b, w in adj[a].items()])
    budget, held = [listed_paths.MAX_STEPS], {}         # held[c][S]: paths of the pairs with c paths that hold S
    try:
        for s in range(n):
            ends = [[] for _ in range(n)]
            for nodes, _ in listed_paths.paths_from(n, arcs, d[s], s, budget):
                ends[nodes[-1]].append(sorted(nodes))
            for listed in ends:
                here = held.setdefault(len(listed), {})
                for nodes in listed:
                    for size in range(1, k + 1):
                        for part in itertools.combinations(nodes, size):
                            here[part] = here.get(part, 0) + 1
    except listed_paths.TooMany:
        raise unit.Declined("more shortest paths over lengths of 0 than are listed one by one") from None
    share = {}
    for c, here in held.items():
        for part, x in here.items():
            share[part] = share.get(part, 0) + Fraction(x, c)
    return max(sum((-1) ** (len(part) + 1) * share[part] for size in range(1, k + 1)
                   for part in itertools.combinations(group, size) if part in share)
               for group in itertools.combinations(range(n), k))


def prominent_weighted_value(fx, k):
    """Largest group betweenness over all k-node groups C with shortest paths by weight, endpoints
    counted (a pair with s or t in C passes through C), not normalized, ordered pairs halved on an
    undirected network. Exhaustive over the groups, exact: integer lengths, integer path counts,
    and for every group by inclusion-exclusion over its members (Brandes 2008, path betweenness):
    the shortest s-t paths through C are those through a, b or c; those through x then z number
    sigma(s,x) sigma(x,z) sigma(z,t) when d(s,x) + d(x,z) + d(z,t) = d(s,t), and those through
    x, y, z in that order are the ones through x then z with y on a shortest x-z path. Summed over
    the pairs (s, t) first, each group costs O(k!) lookups. The search runs in floating point;
    every group within 1e-9 (relative) of its maximum is then recomputed in exact fractions and
    the largest is written. With a length of 0 or below the products count walks, so the paths are
    listed one by one (_listed_prominent)."""
    if k != 3:
        raise ValueError("the weighted search is written for k = 3")
    if fx.n < k:
        return [math.nan]               # no group of k nodes; nothing is divided by here
    if "multi_edges" in fx.tags:
        return None  # undefined_when multi_edges, as for NetworkX
    if closes_negative_cycle(fx.n, list(zip(fx.src, fx.tgt)), fx.directed, fx.weights):
        raise unit.Declined("a cycle of negative length: no shortest paths")
    lengths = _exact_lengths(fx)
    n = fx.n
    adj = [dict() for _ in range(n)]
    for a, b, w in zip(fx.src, fx.tgt, lengths):
        if a == b:
            continue
        for x, y in ((a, b),) if fx.directed else ((a, b), (b, a)):
            adj[x][y] = w
    if any(w <= 0 for row in adj for w in row.values()):
        return [float(_listed_prominent(adj, k) / (1 if fx.directed else 2))]
    import heapq
    dist = [[None] * n for _ in range(n)]
    sigma = [[0] * n for _ in range(n)]
    for s in range(n):
        d = dist[s]
        d[s] = 0
        heap = [(0, s)]
        done = set()
        order = []
        while heap:
            dv, v = heapq.heappop(heap)
            if v in done:
                continue
            done.add(v)
            order.append(v)
            for w, lw in adj[v].items():
                if d[w] is None or dv + lw < d[w]:
                    d[w] = dv + lw
                    heapq.heappush(heap, (d[w], w))
        sig = sigma[s]
        sig[s] = 1
        for v in order:  # increasing distance; lengths are positive
            for w, lw in adj[v].items():
                if d[v] + lw == d[w]:
                    sig[w] += sig[v]
    pairs = [(s, t) for s in range(n) for t in range(n)
             if s != t and dist[s][t] is not None]

    def through(x, z):
        """Sum over the pairs of (shortest s-t paths through x and then z) / sigma(s, t), exact."""
        if x != z and dist[x][z] is None:
            return Fraction(0)
        total = Fraction(0)
        sxz = sigma[x][z] if x != z else 1
        dxz = dist[x][z] if x != z else 0
        for s, t in pairs:
            dsx, dzt = dist[s][x], dist[z][t]
            if dsx is not None and dzt is not None and dsx + dxz + dzt == dist[s][t]:
                total += Fraction(sigma[s][x] * sxz * sigma[z][t], sigma[s][t])
        return total

    def between(x, y, z):
        """sigma(x,y) sigma(y,z) / sigma(x,z) when y lies on a shortest x-z path, else 0."""
        if dist[x][y] is None or dist[y][z] is None or dist[x][z] is None or \
                dist[x][y] + dist[y][z] != dist[x][z]:
            return Fraction(0)
        return Fraction(sigma[x][y] * sigma[y][z], sigma[x][z])

    import numpy as np
    from functools import lru_cache
    through = lru_cache(maxsize=None)(through)

    def group(c):
        total = sum(through(a, a) for a in c)
        for x, z in itertools.combinations(c, 2):
            total -= through(x, z) + through(z, x)
        for x, y, z in itertools.permutations(c):
            b = between(x, y, z)
            if b:
                total += b * through(x, z)
        return total if fx.directed else total / 2

    # The search in floating point, with exact integer comparisons of lengths: T[x, z] is
    # through(x, z) (T[a, a] the paths through a), B[x, y, z] is between(x, y, z).
    reach = np.array([[dist[s][t] is not None for t in range(n)] for s in range(n)])
    longest = max(max(x for x in row if x is not None) for row in dist)
    D = np.array([[dist[s][t] if dist[s][t] is not None else 0 for t in range(n)]
                  for s in range(n)], dtype=np.int64 if longest < 2 ** 62 // 3 else object)
    S = np.array([[float(sigma[s][t]) for t in range(n)] for s in range(n)])
    if max(max(row) for row in sigma) >= 2 ** 53:
        raise ValueError("path counts beyond float precision")
    ok_st = reach & ~np.eye(n, dtype=bool)
    inv_st = np.where(ok_st, 1.0 / np.where(S > 0, S, 1.0), 0.0)
    T = np.zeros((n, n))
    for x in range(n):
        # (z, s, t): d(s,x) + d(x,z) + d(z,t) == d(s,t), all reachable, s != t
        cond = (D[:, x][None, :, None] + D[x, :][:, None, None] + D[:, None, :]
                == D[None, :, :])
        cond &= reach[:, x][None, :, None] & reach[x, :][:, None, None] & \
            reach[:, None, :] & ok_st[None, :, :]
        val = (S[:, x][None, :, None] * S[x, :][:, None, None] * S[:, None, :]) * inv_st[None, :, :]
        T[x, :] = np.where(cond, val, 0.0).sum(axis=(1, 2))
    inline = (D[:, :, None] + D[None, :, :] == D[:, None, :]) & reach[:, :, None] & \
        reach[None, :, :] & reach[:, None, :]
    B = np.where(inline, S[:, :, None] * S[None, :, :] / np.where(S > 0, S, 1.0)[:, None, :], 0.0)
    for a in range(n):  # a node is not between a node and itself
        B[a, a, :] = 0.0
        B[:, a, a] = 0.0
        B[a, :, a] = 0.0

    def fgroup(c):
        total = sum(T[a, a] for a in c)
        for x, z in itertools.combinations(c, 2):
            total -= T[x, z] + T[z, x]
        for x, y, z in itertools.permutations(c):
            total += B[x, y, z] * T[x, z]
        return total

    scores = {c: fgroup(c) for c in itertools.combinations(range(n), k)}
    top = max(scores.values())
    best = max(group(c) for c, v in scores.items() if v >= top - 1e-9 * max(1.0, abs(top)))
    return [float(best)]


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    e, why = v["params"], ""
    if e["fn"] == "oracle_only":
        e = dict(e, fn=e.get("kind"))
    if e["fn"] == "nxo_triangles":
        vals = triangles(fx)
    elif e["fn"] == "nxo_flow_hierarchy":
        vals = flow_hierarchy(fx, bool(e.get("weighted")))
        why = "the arcs weigh 0 together: a share of nothing"
    elif e["fn"] == "nxo_directed_clustering":
        if e.get("weighted") and any(w < 0 for a, b, w in zip(fx.src, fx.tgt, fx.weights) if a != b):
            raise unit.Declined("a negative weight: a negative product has no real geometric mean")
        vals = directed_clustering(fx, bool(e.get("weighted")))
        why = "every weight 0: no largest one to share by"
    elif e["fn"] == "nxo_successor_transitivity":
        vals = successor_transitivity(fx)
    elif e["fn"] == "nxo_node_reciprocity":
        vals = node_reciprocity(fx)
    elif e["fn"] in ("nxo_kosaraju", "nxo_biconnected"):
        if "multi_edges" in fx.tags:
            return None  # undefined_when multi_edges, as for NetworkX
        vals = (kosaraju_order if e["fn"] == "nxo_kosaraju" else biconnected_order)(fx)
    elif e["fn"] == "nxo_label_spreading":
        vals = label_spreading_steps(fx, e) if "steps" in e else label_spreading(fx, e)
        why = "a negative weight: the shares a node passes on divide by its strength"
    elif e["fn"] == "nxo_prominent" and e.get("weighted"):
        if not (e.get("value_only") and e.get("endpoints") and e.get("normalized") is False):
            return None  # the weighted search is written for this one set of options
        vals = prominent_weighted_value(fx, e.get("k", 2))
        why = "parallel edges, or a weight of 0 or below"
    elif e["fn"] == "nxo_prominent" and e.get("greedy"):
        vals = prominent_greedy(fx, e.get("k", 2))
        why = "two groups tie for a step of the greedy choice"
    elif e["fn"] == "nxo_prominent" and e.get("value_only"):
        vals = prominent_value(fx, e.get("k", 2))
    elif e["fn"] == "nxo_prominent" and e.get("members") == "sorted":
        vals = prominent_group(fx, e.get("k", 2))
        why = "several groups reach the largest value"
    else:
        return None
    if vals is None and why:
        raise unit.Declined(why)
    return objects.of_fixture(v, fx, vals) if v.get("object") else vals


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
