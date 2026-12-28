#!/usr/bin/env python3
"""Definition oracle for sampled and pruned centralities (
manifest/approx_centrality.yaml), from the definitions, in exact arithmetic
where sums of reciprocals are ranked. The `mean` entries are bounds on the
deviation of an average of sampled estimates from the exact value, derived
from the sampling design (betweenness_mean_bounds, closeness_mean_bound); the
`spread` entry bounds the scatter of the single estimates (betweenness_spread_bound).

  betweenness   sum over ordered pairs (s, t), s != v != t, of the share of
                the shortest s-t paths that pass through v (path counts by
                BFS from every source); halved when undirected
  closeness     nodes reached over the sum of their distances (distances into
                the node when directed), no value when none is reached (0/0)
  harmonic      the sum of 1 / distance over the nodes that reach the node
                (Fractions), the five largest, ties to the smallest id
  group         greedy: k times the node that minimizes the sum of the
                distances from the group to all nodes (undirected reading),
                ties to the smallest id

    python3 oracles/approx_centrality_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from collections import deque
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "approx_centrality"
TOP = 5
# The `mean` statistics: the mean of DRAWS independent estimates, each from max(1, n // 2) sources
# drawn without replacement, against the exact value. A correct sampler passes the bound of a
# statistic with probability at least 1 - RISK (mean_bounds, closeness_mean_bound).
DRAWS = 400
RISK = 1e-6
# Added to every bound: the statistics are sums and ratios of doubles, exact only to rounding
# (a bound can be 0, on a network where every sample gives the exact value)
ROUNDING = 1e-12
CLOSENESS_MIN_NODES = 20


def rows(fx, reverse=False, undirected=False, multiple=False):
    """Neighbour sets without loops (parallel edges collapse), or, with
    `multiple`, neighbour lists with one entry per edge."""
    out = [[] if multiple else set() for _ in range(fx.n)]
    add = (lambda row, w: row.append(w)) if multiple else (lambda row, w: row.add(w))
    for a, b in zip(fx.src, fx.tgt):
        if a == b:
            continue
        if undirected or not fx.directed:
            add(out[a], b)
            add(out[b], a)
        elif reverse:
            add(out[b], a)
        else:
            add(out[a], b)
    return out


def bfs(out, source):
    dist = {source: 0}
    queue = deque([source])
    while queue:
        u = queue.popleft()
        for w in out[u]:
            if w not in dist:
                dist[w] = dist[u] + 1
                queue.append(w)
    return dist


def counts(out, source):
    """Distances and shortest-path counts from `source`; `out` lists a
    neighbour once per edge, so parallel edges give separate paths."""
    dist, sigma = {source: 0}, {source: 1}
    queue = deque([source])
    while queue:
        u = queue.popleft()
        for w in out[u]:
            if w not in dist:
                dist[w] = dist[u] + 1
                sigma[w] = 0
                queue.append(w)
            if dist[w] == dist[u] + 1:
                sigma[w] += sigma[u]
    return dist, sigma


def betweenness(fx):
    out = rows(fx, multiple=True)
    info = [counts(out, s) for s in range(fx.n)]
    result = []
    for v in range(fx.n):
        total = Fraction(0)
        for s in range(fx.n):
            ds, ss = info[s]
            if v == s or v not in ds:
                continue
            for t in ds:
                if t == s or t == v:
                    continue
                dv, sv = info[v]
                if t in dv and ds[v] + dv[t] == ds[t]:
                    total += Fraction(ss[v] * sv[t], ss[t])
        result.append(float(total if fx.directed else total / 2))
    return result


def bernstein(variance, reach, draws, log_term):
    """t with P(|mean of `draws` independent values - its expectation| >= t) <= 2 exp(-log_term)
    for values of the given variance within `reach` of their expectation (Bernstein's
    inequality solved for t: sqrt(2 variance L / N) + 2 reach L / (3 N) is enough)."""
    return math.sqrt(2 * variance * log_term / draws) + 2 * reach * log_term / (3 * draws)


def dependencies(fx):
    """delta[s][v]: the dependency of source s on node v (Brandes 2001), the sum over t of the
    share of the shortest s-t paths through v, by back-propagation over the path counts; the
    betweenness of v is the sum over s (halved when undirected)."""
    out = rows(fx, multiple=True)
    delta = []
    for s in range(fx.n):
        dist, sigma = counts(out, s)
        dep = {v: Fraction(0) for v in dist}
        # farthest first: the successors w of u (dist[w] = dist[u] + 1 along an edge u -> w,
        # once per parallel edge) are complete before u
        for u in sorted(dist, key=dist.get, reverse=True):
            for w in out[u]:
                if dist.get(w) == dist[u] + 1:
                    dep[u] += Fraction(sigma[u], sigma[w]) * (1 + dep[w])
        row = [Fraction(0)] * fx.n
        for v, x in dep.items():
            if v != s:
                row[v] = x
        delta.append(row)
    return delta


def betweenness_mean_bounds(fx):
    """Bounds for [|sum of the mean estimate / sum of the exact values - 1|, sum |mean estimate -
    exact| / sum of exact] of the Brandes-Pich estimator, n / k times the sum of the
    dependencies of k = max(1, n // 2) sources drawn uniformly without replacement, averaged
    over DRAWS independent samples. Derivation:

    - The estimate of node v is the mean of k draws of n delta_s(v), s uniform, so it is
      unbiased, and the mean over DRAWS samples is a mean of N = DRAWS k such draws,
      independent between samples and without replacement within one.
    - Hoeffding (1963, theorem 4): the expectation of a convex function of a sum drawn without
      replacement is at most that of the sum drawn with replacement, so every bound proved from
      the moment generating function of N independent draws holds here; Bernstein's is one.
    - First statistic: the draws are n D_s / T (D_s the total dependency of source s, T the sum
      over s), of expectation 1, with their exact variance and largest deviation over the n
      sources: |mean - 1| < bernstein(variance, reach, N, ln(2 / RISK)) but with probability
      RISK.
    - Second statistic: the same per node for n delta_s(v) / T, each at risk RISK / (nodes
      whose dependency is not 0 from every source), and the sum of the per-node bounds.

    A sample of every node (k = n) gives the exact values: the bounds are then ROUNDING, which
    every bound includes. [] when the
    exact values sum to 0 (the statistics are ratios to that sum)."""
    n = fx.n
    delta = dependencies(fx)
    total = sum(sum(row) for row in delta)
    if total == 0:
        return []
    k = max(1, n // 2)
    if k >= n:
        return [ROUNDING, ROUNDING]
    draws = DRAWS * k

    def bound(values, risk):
        mean = sum(values) / n
        variance = sum((x - mean) ** 2 for x in values) / n
        reach = max(abs(x - mean) for x in values)
        return bernstein(float(variance), float(reach), draws, math.log(2 / risk))

    first = bound([n * sum(row) / total for row in delta], RISK)
    live = [v for v in range(n) if any(delta[s][v] for s in range(n))]
    second = sum(bound([n * delta[s][v] / total for s in range(n)], RISK / len(live)) for v in live)
    return [first + ROUNDING, second + ROUNDING]


def betweenness_spread_bound(fx):
    """Bound for the spread of the single estimates around the exact values: the mean over the
    DRAWS samples of Y = sum over nodes of (estimate - exact)^2 / sum of exact^2. The mean
    statistics (betweenness_mean_bounds) see the average of the estimates only, which a
    sampler that draws one source and counts it k times also gets right; its single estimates
    scatter k (n - 1) / (n - k) times as widely as those of k distinct sources, and this
    statistic sees that. Derivation:

    - The estimate of node v from k sources without replacement is the mean of k of the n
      values x_s(v) = n delta_s(v), so its variance is exactly sigma_v^2 (n - k) / (k (n - 1)),
      sigma_v^2 the variance of x_s(v) over the n sources (Cochran 1977, theorem 2.2), and
      E[Y] = sum of those over the nodes / sum of exact^2 (the exact value is the mean of
      x_s(v) over s, so the dependencies of an undirected network are not halved here).
    - Y lies in [0, M], M the largest of sum_v (x_s(v) - exact_v)^2 / sum of exact^2 over the
      sources s: the squared distance is convex, so that of a mean of k sources is at most the
      largest of theirs. Hence Var(Y) <= E[Y^2] <= M E[Y].
    - Bernstein's inequality, upper side, for the mean of DRAWS independent Y: it exceeds
      E[Y] + sqrt(2 M E[Y] L / DRAWS) + 2 M L / (3 DRAWS), L = ln(1 / RISK), with probability
      RISK at most.

    A sample of every node (k = n) has no spread: ROUNDING. [] when the exact values sum to 0."""
    n = fx.n
    delta = dependencies(fx)
    exact = [sum(delta[s][v] for s in range(n)) for v in range(n)]
    if not any(exact):
        return []
    k = max(1, n // 2)
    if k >= n:
        return [ROUNDING]
    norm = sum(x * x for x in exact)
    distance = [sum((n * delta[s][v] - exact[v]) ** 2 for v in range(n)) / norm for s in range(n)]
    # sum over v of sigma_v^2 is the mean over s of the squared distances
    expected = sum(distance) / n * Fraction(n - k, k * (n - 1))
    most = max(distance)
    log_term = math.log(1 / RISK)
    return [float(expected) + math.sqrt(2 * float(most * expected) * log_term / DRAWS)
            + 2 * float(most) * log_term / (3 * DRAWS) + ROUNDING]


def hypergeometric(population, successes, draws):
    """P(a successes among `draws` drawn without replacement), a = 0 .. draws, exact."""
    whole = math.comb(population, draws)
    return [Fraction(math.comb(successes, a) * math.comb(population - successes, draws - a), whole)
            for a in range(draws + 1)]


def closeness_mean_bound(fx):
    """Bound for |mean over the nodes of closeness > 0 of (mean estimate / exact) - 1|, the
    estimate of a node being the sampled sources that reach it over the sum of their distances
    (0 when none of the sample reaches it), k = max(1, n // 2) sources drawn uniformly without
    replacement, DRAWS independent samples. Derivation, for a node v reached by m nodes at
    distances of mean mu (its exact closeness is 1 / mu), population variance s2 and minimum
    dmin:

    - The number A of sampled sources that reach v is hypergeometric (n, m, k), and given A = a
      they are a uniform sample without replacement of the m; their mean distance d has
      expectation mu and variance (s2 / a) (m - a) / (m - 1).
    - estimate / exact = mu / d when a > 0. By Jensen its expectation is at least 1, and
      mu / d - 1 = (mu - d) / d has the expectation of (mu - d)^2 / (d mu), at most
      Var(d) / (mu dmin): the bias of the ratio is between 0 and that. When a = 0 the ratio is 0.
      So E(estimate / exact) - 1 lies between -P(A = 0) and -P(A = 0) + sum_a P(a) Var(d | a)
      / (mu dmin).
    - Its variance is at most E(ratio - 1)^2 <= P(A = 0) + sum_a P(a) Var(d | a) / dmin^2, and
      the standard deviation of the mean over nodes is at most the mean of theirs.
    - The mean over DRAWS independent samples is within bernstein(that variance, the range of
      the node mean, DRAWS, ln(2 / RISK)) of its expectation but with probability RISK.

    The bound is the larger end of the bias interval in absolute value plus that deviation. []
    under CLOSENESS_MIN_NODES nodes (a ratio of two small sample sums is not judged) and when no
    node has a positive closeness; ROUNDING alone when the sample is every node."""
    n = fx.n
    out = rows(fx, reverse=True)
    k = max(1, n // 2)
    low = high = spread = floor = ceiling = Fraction(0)
    kept = 0
    sd_sum = 0.0
    for v in range(n):
        dist = sorted(d for u, d in bfs(out, v).items() if u != v)
        if not dist:
            continue
        kept += 1
        m = len(dist)
        mu = Fraction(sum(dist), m)
        s2 = sum((d - mu) ** 2 for d in dist) / m
        dmin, dmax = dist[0], dist[-1]
        pmf = hypergeometric(n, m, k)
        var_d = sum(pmf[a] * (s2 / a) * Fraction(m - a, m - 1) for a in range(1, min(k, m) + 1)) \
            if m > 1 else Fraction(0)
        low += -pmf[0]
        high += -pmf[0] + var_d / (mu * dmin)
        sd_sum += math.sqrt(float(pmf[0] + var_d / (dmin * dmin)))
        floor += 0 if pmf[0] else mu / dmax
        ceiling += mu / dmin
    if n < CLOSENESS_MIN_NODES or not kept:
        return []
    if k >= n:
        return [ROUNDING]
    bias = max(abs(float(low / kept)), abs(float(high / kept)))
    deviation = bernstein((sd_sum / kept) ** 2, float((ceiling - floor) / kept), DRAWS,
                          math.log(2 / RISK))
    return [bias + deviation + ROUNDING]


def closeness(fx):
    out = rows(fx, reverse=True)
    result = []
    for v in range(fx.n):
        dist = bfs(out, v)
        total = sum(dist.values())
        result.append((len(dist) - 1) / total if total else math.nan)      # reaches nobody: 0/0
    return result


def harmonic(fx):
    out = rows(fx, reverse=True)
    return [sum((Fraction(1, d) for d in bfs(out, v).values() if d), Fraction(0))
            for v in range(fx.n)]


def top(fx):
    value = harmonic(fx)
    order = sorted(range(fx.n), key=lambda v: (-value[v], v))[:TOP]
    return order, [float(value[v]) for v in order]


def group(fx):
    if fx.n < 2:
        return unit.nothing("fewer than two nodes: no group and a node outside it")
    out = rows(fx, undirected=True)
    dist = [bfs(out, v) for v in range(fx.n)]
    if len(dist[0]) != fx.n:
        return unit.nothing("a node that others do not reach: the harmonic group is of a connected network")
    k = min(3, fx.n - 1)
    chosen, held = [], [None] * fx.n
    for _ in range(k):
        best = None
        for c in range(fx.n):
            if c in chosen:
                continue
            total = sum(dist[c][v] if held[v] is None else min(held[v], dist[c][v])
                        for v in range(fx.n))
            if best is None or total < best[0]:
                best = (total, c)
        chosen.append(best[1])
        held = [dist[best[1]][v] if held[v] is None else min(held[v], dist[best[1]][v])
                for v in range(fx.n)]
    total = sum(held[v] for v in range(fx.n) if v not in chosen)
    return chosen, (fx.n - k) / total


def compute(fx, variant, spec):
    if fx.n == 0:
        return []
    stat = spec["stat"]
    if variant == "bcapprox_mean":
        return betweenness_mean_bounds(fx)
    if variant == "bcapprox_spread":
        return betweenness_spread_bound(fx)
    if variant == "clapprox_mean":
        return closeness_mean_bound(fx)
    if spec["fn"] == "betweenness_approx":
        return [1, 1] if stat == "threads" else betweenness(fx)
    if spec["fn"] == "closeness_approx":
        return closeness(fx)
    if spec["fn"] == "closeness_top_k":
        order, value = top(fx)
        return value if stat == "values" else order
    result = group(fx)
    if result is None:
        raise unit.Refused("group closeness needs a connected network of two nodes or more")
    return result[0] if stat == "nodes" else [result[1]]


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    weights_bad = v["params"].get("weighted") and fx.weighted and any(w <= 0 for w in fx.weights)
    if weights_bad:
        return unit.nothing("a weight of 0 or below is no length")
    return compute(fx, variant, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
