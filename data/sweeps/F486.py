# env: pyigraph
"""The exponent of power_law_fit at a given cut-off against the highest point of the log-likelihood, on random lists of 60 whole numbers from q to q + 9."""
import math
import random

import igraph as ig


def sums(a, q):
    """The sum of (k / q) ** -a over all k from q on, and that sum with log(k / q) beside each term."""
    total = logs = 0.0
    k = 0
    while k == 0 or term > 1e-18 * total:
        far = math.log1p(k / q)
        term = math.exp(-a * far)
        total, logs, k = total + term, logs + term * far, k + 1
    return total, logs


def loglik(a, data, q):
    return -a * math.fsum(math.log(x / q) for x in data) - len(data) * math.log(sums(a, q)[0])


def highest(data, q):
    """Where the slope of the log-likelihood, which falls all the way, is 0."""
    mean = math.fsum(math.log(x / q) for x in data) / len(data)
    lo, hi = q / 10, 2.0 * q
    for _ in range(60):
        a = (lo + hi) / 2
        total, logs = sums(a, q)
        lo, hi = (a, hi) if logs / total > mean else (lo, a)
    return lo


rng = random.Random(486)
print("random lists of 60 numbers, 20 from each of five first numbers on: 100")
for q in (100, 300, 1000, 3000, 10000):
    off, less, slopes = [], [], []
    for _ in range(20):
        data = [q] + [rng.randint(q, q + 9) for _ in range(59)]
        a, best = ig.power_law_fit(data, xmin=q, method="discrete", p_precision=0.5).alpha, highest(data, q)
        off.append(abs(a - best) / best)
        less.append(loglik(best, data, q) - loglik(a, data, q))
        total, logs = sums(a, q)
        slopes.append(abs(len(data) * logs / total - math.fsum(math.log(x / q) for x in data)) / a)
    print(f"from {q}: exponent off by {100 * min(off):.2g}% to {100 * max(off):.2g}%, log-likelihood lower by up to {max(less):.2g}; "
          f"slope over the exponent at most {max(slopes):.1e}")
