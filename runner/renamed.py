"""What an answer is once the nodes of the network are renamed, by how the measure follows the numbering.

Node i becomes perm[i], and row k of the new edge list is row order[k] of the old one. KINDS names the ways; which of them a
manifest entry follows is measured by running its definition on renamed networks (scripts/renaming.py) and stands in
runner/catalog/renaming.tsv. runner/verify.py run_relabel holds a candidate's second answer to `of`.
"""
from typing import NamedTuple

from runner import references as refs, sized as sizedmod

# from the most to the least that the kind says; the first that holds is the entry's
KINDS = {
    "node": "one value, or one row, per node",
    "matrix": "a row per node with one value per node",
    "pair": "one value per ordered pair of nodes, row by row",
    "line": "one value, or one row, per row of the edge list",
    "tie": "one value, or one row, per edge of the simple network, in the order of its ends",
    "nodes": "a list of nodes in increasing order",
    "ends": "rows that begin with the two ends of a tie, in their order",
    "couples": "rows that begin with two nodes, the lower first whatever the direction, in their order",
    "groups": "groups of nodes",
    "graph": "the same whatever the numbering",
}


class Renaming(NamedTuple):
    perm: list          # node i becomes perm[i]
    order: list         # row k of the new edge list is row order[k] of the old
    ties: list          # the ends (u, v) of the old rows
    directed: bool


def _simple(r, perm=None):
    p = perm or range(len(r.perm))
    return sorted({(p[a], p[b]) if r.directed or p[a] < p[b] else (p[b], p[a]) for a, b in r.ties if a != b})


def of_nodes(xs, perm):
    """One item per node, once node i is renamed perm[i]: the mode of each node of a two-mode network moves with its node."""
    out = [None] * len(perm)
    for i, x in enumerate(xs):
        out[perm[i]] = x
    return out


def _nodes(xs, n):
    return all(isinstance(x, (int, float)) and 0 <= x < n and x == int(x) for x in xs)


def of(kind, flat, mode, r):
    """The flat vector `flat` of the comparison mode on the renamed network, or None where it has not the shape of `kind`.
    An empty answer, one on a single node and the single "no value" stay as they are."""
    flat = list(flat)
    if kind == "graph" or not flat or len(r.perm) < 2 or len(flat) == 1 and flat[0] != flat[0]:
        return flat
    n, perm, vals = len(r.perm), r.perm, sizedmod.unflatten(flat, "values")
    rows = all(isinstance(v, tuple) for v in vals)
    out = [None] * len(vals)
    if kind in ("node", "matrix"):
        if len(vals) != n or kind == "matrix" and not (rows and all(len(v) == n for v in vals)):
            return None
        for i, v in enumerate(vals):
            if kind == "matrix":
                new = [None] * n
                for j, x in enumerate(v):
                    new[perm[j]] = x
                v = tuple(new)
            out[perm[i]] = v
    elif kind == "pair":
        if rows or len(vals) != n * n:
            return None
        for i in range(n):
            for j in range(n):
                out[perm[i] * n + perm[j]] = vals[i * n + j]
    elif kind == "line":
        if len(vals) != len(r.order):
            return None
        out = [vals[k] for k in r.order]
    elif kind == "tie":
        old = _simple(r)
        if len(vals) != len(old):
            return None
        at = {(perm[a], perm[b]) if r.directed or perm[a] < perm[b] else (perm[b], perm[a]): v for (a, b), v in zip(old, vals)}
        out = [at[e] for e in _simple(r, perm)]
    elif kind == "nodes":
        if rows or any(isinstance(v, tuple) for v in vals) or not _nodes(vals, n):
            return None
        out = sorted(float(perm[int(v)]) for v in vals)
    elif kind in ("ends", "couples"):
        if not rows or not all(len(v) >= 2 and _nodes(v[:2], n) for v in vals):
            return None
        out = []
        for v in vals:
            a, b = perm[int(v[0])], perm[int(v[1])]
            out.append((float(a), float(b)) + v[2:] if kind == "ends" and r.directed or a <= b else (float(b), float(a)) + v[2:])
        out.sort()
    elif kind == "groups":
        if not all(_nodes(v if isinstance(v, tuple) else (v,), n) for v in vals):
            return None
        # the order of the nodes in a group is kept: a cycle is one, and the mode says what of it is free
        out = [tuple(float(perm[int(x)]) for x in (v if isinstance(v, tuple) else (v,))) for v in vals]
        if mode not in refs.LISTS:
            out = sorted(tuple(sorted(v)) for v in out)
    else:
        raise ValueError(f"unknown kind {kind!r}")
    return refs.mode_values(out, mode, r.directed)
