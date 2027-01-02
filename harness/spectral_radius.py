"""The spectral radius of a matrix, which Katz's and Bonacich's entries take their parameter as a fraction of.

It is worked out by the scripts and handed to the tools, so an error in it is shared by every side of a comparison, and
their agreement does not show it: hence one function, for the definition and the tools alike (R: oracles/r_lib/radius.R).

The eigenvalues of a whole matrix are not the way. The matrix is block triangular in the strong components of its graph,
its eigenvalues are those of the blocks together (Frobenius normal form), and an eigenvalue that several components share
where one feeds the next is a defective one of the whole: an eigensolver returns it only to about the k-th root of its
rounding, k components in a chain (five cycles of two nodes, radius 1: 1.0004). A digraph without a cycle has the radius 0,
for which a solver may give a small number, and a parameter divided by that is anything.

So each strong component is taken alone. With weights of 0 and more its block B is irreducible, and for every positive
vector x the radius lies between the least and the largest (B x)_i / x_i: B has a positive left vector y, y'B = r y', so
B x <= s x gives r y'x = y'B x <= s y'x, hence r <= s, and the same from below. x is improved by steps of
x <- (s I - B)^-1 x with s the upper bound, which is positive again and nearer the vector of r, and of x <- (B + s I) x,
until the two bounds meet to MEET. A symmetric block has its radius from the symmetric eigensolver, whose error is its rounding. With
weights below 0 there is no such enclosure: radius_digits.py takes the eigenvalues of the largest modulus from the general
eigensolver, or works them out in more digits, and proves that no other lies above. Weights far apart cost both their digits,
so each solve is of the block balanced by powers of two, D^-1 B D, which has the same eigenvalues and is formed without rounding. A radius not known to MEET is not given."""
from __future__ import annotations

import math

import numpy as np

import radius_digits
import unit

MEET = 1e-12            # the largest relative distance of the two bounds; most meet in the last digit
DENSE = 3000            # the largest component whose block is formed; a larger one takes steps of x <- (B + s I) x alone


def components(n: int, src, tgt) -> np.ndarray:
    """The strong component of each node, as a number (one depth-first walk: a component ends at the node
    that reaches none found before it)."""
    order = np.argsort(src, kind="stable")
    to, first = np.asarray(tgt)[order].tolist(), np.searchsorted(np.asarray(src)[order], np.arange(n + 1)).tolist()
    index, low, comp, stack, found, named = [-1] * n, [0] * n, [-1] * n, [], 0, 0
    at = first[:n]
    for root in range(n):
        if index[root] >= 0:
            continue
        work = [root]
        while work:
            v = work[-1]
            if index[v] < 0:
                index[v] = low[v] = found
                found += 1
                stack.append(v)
            if at[v] < first[v + 1]:
                w = to[at[v]]
                at[v] += 1
                if index[w] < 0:
                    work.append(w)
                elif comp[w] < 0:
                    low[v] = min(low[v], index[w])
                continue
            work.pop()
            if low[v] == index[v]:
                while comp[v] < 0:
                    comp[stack.pop()] = named
                named += 1
            if work:
                low[work[-1]] = min(low[work[-1]], low[v])
    return np.array(comp, dtype=np.int64)


def _balanced(block: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """D^-1 B D and D, whose elements are the powers of two nearest those of the positive x."""
    d = np.exp2(np.round(np.log2(x)))
    return block * d[None, :] / d[:, None], d


def _enclosed(m: int, a, b, w, best: float) -> tuple[float, np.ndarray]:
    """The radius of the irreducible block of m nodes with the ties a[k] -> b[k] of weight w[k] > 0, or `best` where it is
    not above, and the positive vector that shows it."""
    times = lambda x: np.bincount(a, weights=w * x[b], minlength=m)        # noqa: E731
    block = None
    if m <= DENSE:
        block = np.zeros((m, m))
        np.add.at(block, (a, b), w)
        if np.array_equal(block, block.T):
            return max(best, _by_solver(block)), np.ones(m)
    x, low, high, still = np.ones(m), 0.0, np.inf, 0
    for turn in range(200 if block is not None else 100_000):
        with np.errstate(all="ignore"):
            ratio = times(x) / x
        if np.isfinite(ratio).all():
            before = high - low
            low, high = max(low, float(ratio.min())), min(high, float(ratio.max()))
            if high <= best:
                return best, x
            still = 0 if high - low < before else still + 1
            if high - low <= 4e-15 * high or (still > 20 and high - low <= MEET * high):
                return (low + high) / 2, x
        if block is not None and turn % 4 == 0:
            try:
                near, d = _balanced(block, x)
                y = np.abs(np.linalg.solve(high * np.eye(m) - near, x / d)) * d
                if np.isfinite(y).all() and y.min() > 0:
                    x = y / y.max()
            except np.linalg.LinAlgError:
                pass
        y = times(x) + 0.5 * high * x
        x = y / y.max()
    if high - low <= MEET * high:
        return (low + high) / 2, x
    raise unit.Declined(f"the largest eigenvalue is enclosed only between {low!r} and {high!r}")


def _by_solver(block: np.ndarray) -> float:
    """The radius of a symmetric block, or of an irreducible one with elements below 0; declined where it is not known to MEET."""
    if np.array_equal(block, block.T):
        return float(np.abs(np.linalg.eigvalsh(block)).max())
    a, b = np.nonzero(block)
    block, _d = _balanced(block, _enclosed(len(block), a, b, np.abs(block[a, b]), 0.0)[1])
    got = radius_digits.leading(block)
    if got is None:
        raise unit.Declined("the eigenvalue of the largest modulus is not determined in double precision")
    return got


def of_ties(n: int, src, tgt, w) -> float:
    """The largest modulus of an eigenvalue of the n x n matrix whose element (src[k], tgt[k]) is the sum of the w[k] of its
    ties. Declined, with the reason, where it is not known to MEET."""
    src, tgt, w = np.asarray(src, dtype=np.int64), np.asarray(tgt, dtype=np.int64), np.asarray(w, dtype=float)
    if (w < 0).any():               # ties of both signs may cancel: each sum exactly, rounded once (0.1 + 0.2 + 0.3 - 0.1 - 0.2 - 0.3
        where, back = np.unique(src * n + tgt, return_inverse=True)     # is 1.1e-16 added one by one, a tie that is not there)
        order = np.argsort(back, kind="stable")
        parts = np.split(w[order], np.flatnonzero(np.diff(back[order])) + 1)
        src, tgt, w = where // n, where % n, np.array([math.fsum(x) for x in parts])
    keep = w != 0
    src, tgt, w = src[keep], tgt[keep], w[keep]
    comp = components(n, src, tgt)
    inside = comp[src] == comp[tgt]
    src, tgt, w = src[inside], tgt[inside], w[inside]
    order = np.argsort(comp[src], kind="stable")
    src, tgt, w = src[order], tgt[order], w[order]
    best, open_ = 0.0, []
    for part in sorted(np.split(np.arange(len(src)), np.flatnonzero(np.diff(comp[src])) + 1), key=len, reverse=True):
        if not len(part):
            continue
        nodes, at = np.unique(np.concatenate([src[part], tgt[part]]), return_inverse=True)
        a, b, c = at[:len(part)], at[len(part):], w[part]
        if (c < 0).any():
            block = np.zeros((len(nodes), len(nodes)))
            np.add.at(block, (a, b), c)
            try:
                best = max(best, _by_solver(block))
            except unit.Declined as e:
                open_.append((block, e))
        else:
            best = max(best, _enclosed(len(nodes), a, b, c, best)[0])
    for block, e in open_:
        if not np.isfinite(radius_digits.powers(block, 0.0, best)):     # a component that lies below another need not be known
            raise e
    return best


def spectral_radius(a) -> float:
    """of_ties for a square matrix (rows, or an array)."""
    a = np.asarray(a, dtype=float)
    if not a.size:
        return 0.0
    src, tgt = np.nonzero(a)
    return of_ties(a.shape[0], src, tgt, a[src, tgt])


def of_network(fx, weighted: bool) -> float:
    """of_ties for the adjacency matrix of a network, parallel edges summed and a self-loop once, without forming it."""
    src, tgt = np.array(fx.src, dtype=np.int64), np.array(fx.tgt, dtype=np.int64)
    w = np.array([float(x) for x in fx.weights], dtype=float) if weighted else np.ones(len(src))
    if not fx.directed:
        off = src != tgt
        src, tgt, w = np.concatenate([src, tgt[off]]), np.concatenate([tgt, src[off]]), np.concatenate([w, w[off]])
    return of_ties(fx.n, src, tgt, w)
