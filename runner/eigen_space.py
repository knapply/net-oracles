"""Vectors of an eigenvalue problem where the eigenvalue asked for is repeated.

One eigenvector of a simple eigenvalue is a value of the network. Of a repeated one every vector of the eigenspace
satisfies the same equation, and the one a tool returns is set by where its iteration starts: the triangle with weights
1, 1 and -1 has the eigenvalues 1, 1 and -2, and (2, 1, 1) and (1, 1, 0) are both leading eigenvectors. Two kinds:

- eigenvector (KIND): the leading eigenvector of a weight matrix (Bonacich 1972), its two-mode form (1991) and the
  centralization made of it. The definition gives no value there. `of_graph` finds the space, `check` judges a value.
- eigenpairs (PAIRS): entries whose references write NA for the vector of a repeated eigenvalue: the pairs of
  graph_eigenvectors and the Fiedler vector. `slots_of` finds the places and `written` puts NA for each vector that
  lies in its space, so that the vector and the reference are the same answer and everything else is compared as ever.

Only what is certain is said. The matrix is held in fractions, and "repeated" is proved: two or more computed
eigenvalues lie together, and the characteristic polynomial has one root there (runner/exact_roots.py, Sturm's theorem).
A gap however small is no repetition. For a matrix without negative elements the parts of the network do it (its
components, or the strong components of a digraph): the root of each part is simple (Perron and Frobenius), and the
vectors without negative elements are the mixtures, by weights not below 0, of one vector for each part with the leading
root that reaches no other such part (harness/perron.py). One such part, and the vector is unique, however
many share the root. Two parts share it when their matrices are the same or their polynomials have a common root there.

Not decided, and compared as any other value: a digraph with a negative weight (its leading eigenvalue may be one of a
complex pair or lack a full space), matrices too large for the count (exact_roots.MAX_BITS), more than MAX_NODES nodes,
and a space that double precision does not fix to DETERMINED.

`check` accepts a vector exactly when it lies in the space, element by element within the entry's tolerance and the error
of the computed space, with the entry's scale and sign, and with no negative element where the matrix has none: the
centrality is not negative there. A side that stops a power iteration is allowed what its stopping rule leaves: a
residual r puts a unit vector at most r times the size of the reduced resolvent from the space (1 / gap where the matrix
is symmetric: r is then at least the gap times the part of the vector outside the space), and nothing where that is above DETERMINED.
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
from fractions import Fraction

from harness.eigen_terms import size_of_terms
from runner import cells, exact_roots

KIND, PAIRS = "eigenvector", "eigenpairs"
FUNCTIONS = {KIND: ("eigenvector", "nxp_eigenvector", "twomode", "centralization_eigenvector"),
             PAIRS: ("graph_eigenvectors", "gm_fiedler")}
MAX_NODES = 400
DETERMINED = 1e-5                 # as runner/hits_spectrum.py
NEAR = 1e-8                       # eigenvalues this near, relative, are looked at for a tie: the definitions' own bound
EPS = 2.0 ** -52


# ---- The matrices, in fractions ----------------------------------------------------------------------------------

def _summed(n, arcs):
    a = [[Fraction(0)] * n for _ in range(n)]
    for u, v, w in arcs:
        a[u][v] += w
    return a


def leading_matrix(params: dict, n: int, edges, weights, directed: bool):
    """(m, symmetric): the matrix whose leading eigenvector x = m x / lambda the entry takes."""
    fn = params["fn"]
    ws = weights if weights is not None and params.get("weighted") else [1] * len(edges)
    arcs = [(u, v, Fraction(w)) for (u, v), w in zip(edges, ws)]
    mode = params.get("mode", "in")
    loops = {"nxp_eigenvector": "once", "twomode": "ignore"}.get(fn, params.get("loops", "twice"))
    merged = params.get("simple") or params.get("symmetrize") or fn == "twomode"
    whole = not directed or mode == "all" or params.get("symmetrize") or fn in ("twomode", "centralization_eigenvector")
    if merged:                                       # one tie a pair, the largest of its weights, and no loops
        kept: dict = {}
        for u, v, w in arcs:
            for pair in ((u, v), (v, u)) if whole else ((u, v),):
                if u != v:
                    kept[pair] = max(kept.get(pair, w), w)
        arcs = [(u, v, w) for (u, v), w in kept.items()]
    else:
        factor = {"twice": 2 if whole else 1, "once": 1, "ignore": 0}[loops]
        arcs = [(u, v, w * factor if u == v else w) for u, v, w in arcs]
        if whole:
            arcs += [(v, u, w) for u, v, w in arcs if u != v]
    if not whole and mode == "in":
        arcs = [(v, u, w) for u, v, w in arcs]
    return _summed(n, arcs), bool(whole)


def pairs_matrix(params: dict, n: int, edges, weights, directed: bool):
    """(m, similar, a): the symmetric matrix of the pairs as floats, and one in fractions with the same eigenvalues (for a
    normalized Laplacian I - D^-1 A in place of I - D^-1/2 A D^-1/2), and
    the summed weights a; None where there is none."""
    import numpy as np
    fiedler = params["fn"] == "gm_fiedler"
    ws = weights if weights is not None and params.get("weighted") else [1] * len(edges)
    arcs = [(u, v, abs(Fraction(w)) if fiedler else Fraction(w)) for (u, v), w in zip(edges, ws)]
    a = _summed(n, [x for x in arcs if not (fiedler and x[0] == x[1])] + [(v, u, w) for u, v, w in arcs if u != v])
    kind = ("normalized_laplacian" if params.get("normalized") else "laplacian") if fiedler else params["kind"]
    d = [sum(row) for row in a]

    def of(diagonal, sign, scale=lambda i, j: 1):
        return [[(diagonal(i) if i == j else 0) + sign * a[i][j] * scale(i, j) for j in range(n)] for i in range(n)]
    if kind == "normalized_laplacian":
        if any(x < 0 or (x == 0 and any(row)) for x, row in zip(d, a)):
            return None
        exact = of(lambda i: Fraction(d[i] > 0), -1, lambda i, j: 1 / d[i] if d[i] else 0)
        h = np.array([1 / math.sqrt(x) if x else 0.0 for x in d])
        m = -h[:, None] * np.array(a, dtype=float) * h[None, :]
        np.fill_diagonal(m, [float(exact[i][i]) for i in range(n)])         # 0 where a node has self-loops alone
        return m, exact, a
    if kind == "modularity":
        total = sum(d)
        if not total:
            return None
        exact = [[a[i][j] - d[i] * d[j] / total for j in range(n)] for i in range(n)]
    else:
        exact = {"adjacency": lambda: a, "laplacian": lambda: of(d.__getitem__, -1),
                 "signless_laplacian": lambda: of(d.__getitem__, 1)}[kind]()
    return np.array(exact, dtype=float), exact, a


# ---- The leading eigenspace --------------------------------------------------------------------------------------

@dataclasses.dataclass
class Space:
    n: int
    value: float                  # the leading eigenvalue
    count: int                    # the dimension of the space
    basis: object                 # n x count, orthonormal
    error: float                  # how far the computed space may be from the exact one, for a unit vector
    size: float                   # the 2-norm of the matrix
    resolvent: float              # the size of the reduced resolvent, inf where an iteration has no bound
    negative: bool                # whether the matrix has a negative element
    sums: tuple = ()              # the sum of each part's vector at largest element 1 (undirected, nothing negative)

    def summary(self) -> str:
        return f"the leading eigenvalue {self.value:.6g} has {self.count} independent eigenvectors"


def _one_root(m, lo: float, hi: float) -> bool:
    """Whether the matrix of fractions m, with real eigenvalues, has one eigenvalue between lo and hi, however often."""
    if not lo < hi or (math.isinf(lo) and math.isinf(hi)):
        return False
    whole, d = exact_roots.integers(m)
    if exact_roots.too_large(whole):
        return False
    p = exact_roots.charpoly(whole)
    size = exact_roots._size(whole) + 1
    low, high = (Fraction(x) * d if math.isfinite(x) else Fraction(math.copysign(size, x)) for x in (lo, hi))
    return exact_roots.above(p, low) - exact_roots.above(p, high) == 1


def _parts(m) -> list[list[int]]:
    """The strong components of the network with an arc i -> j where m[j][i] is not 0 (j receives from i)."""
    n = len(m)
    to = [[j for j in range(n) if m[j][i]] for i in range(n)]
    back = [[j for j in range(n) if m[i][j]] for i in range(n)]

    def reached(start, near):
        seen, todo = {start}, [start]
        while todo:
            for v in near[todo.pop()]:
                if v not in seen:
                    seen.add(v)
                    todo.append(v)
        return seen
    left, out = set(range(n)), []
    while left:
        v = min(left)
        part = reached(v, to) & reached(v, back)
        left -= part
        out.append(sorted(part))
    return out


def _reaches(m, part) -> list[int]:
    seen, todo = set(part), list(part)
    while todo:
        i = todo.pop()
        for j in range(len(m)):
            if m[j][i] and j not in seen:
                seen.add(j)
                todo.append(j)
    return sorted(seen)


def _share(blocks, lo: float) -> bool:
    """Whether the largest eigenvalues of these irreducible blocks without negative elements are equal, each the only
    real one of its block above lo."""
    first, rest = blocks[0], [b for b in blocks[1:] if b != blocks[0]]
    if not rest:
        return True
    d = math.lcm(*(exact_roots.integers(b)[1] for b in blocks))
    whole = [[[int(x * d) for x in row] for row in b] for b in (first, *rest)]
    if any(map(exact_roots.too_large, whole)):
        return False
    polys, low = [exact_roots.charpoly(b) for b in whole], Fraction(lo) * d
    if any(exact_roots.above(p, low) != 1 for p in polys):
        return False
    return all(p == polys[0] or exact_roots.above(exact_roots.common(p, polys[0]), low) == 1 for p in polys[1:])


def _perron(block, symmetric: bool):
    """The vector without a zero of an irreducible matrix without negative elements, at length 1."""
    import numpy as np
    if symmetric:
        return abs(np.linalg.eigh(block)[1][:, -1])
    vals, vecs = np.linalg.eig(block)
    x = abs(vecs[:, int(np.argmax(vals.real))].real)
    return x / np.linalg.norm(x)


def _generators(m, finals, value: float, symmetric: bool):
    """One vector for each part that reaches no other of its root: on the part its own, on the nodes it reaches what
    they receive, 0 elsewhere."""
    import numpy as np
    out = np.zeros((len(m), len(finals)))
    for k, (part, support) in enumerate(finals):
        out[part, k] = _perron(m[np.ix_(part, part)], symmetric)
        rest = sorted(set(support) - set(part))
        if rest:
            out[rest, k] = np.linalg.solve(value * np.eye(len(rest)) - m[np.ix_(rest, rest)], m[np.ix_(rest, part)] @ out[part, k])
    return out


def _resolvent(m, right, left, value: float) -> float:
    """The 2-norm of the reduced resolvent of m at the eigenvalue: the inverse of value - m off the eigenspace."""
    import numpy as np
    p = right @ np.linalg.solve(left.T @ right, left.T)
    return float(np.linalg.norm(np.linalg.inv(value * np.eye(len(m)) - m + p) - p, 2))


def _space_of_parts(exact, symmetric: bool) -> Space | None:
    """The space of a matrix without negative elements: the mixtures of its parts' vectors."""
    import numpy as np
    n, m = len(exact), np.array(exact, dtype=float)
    parts = _parts(exact)
    spectra = [np.linalg.eigvals(m[np.ix_(p, p)]) for p in parts]
    roots = [float(z.real.max()) for z in spectra]
    top = max(roots)
    if not symmetric:
        from runner import perron
        if perron.solver_is_off(m) is not False:        # the solver's eigenvalues are no ground for a space here
            return None
    tied = [i for i, r in enumerate(roots) if top - r <= NEAR * (top or 1.0)]
    if top <= 0 or len(tied) < 2:
        return None
    below = [z.real for i in tied for z in spectra[i] if abs(z.imag) <= NEAR * top and z.real < roots[i] - NEAR * (top or 1.0)]
    lo = (max([0.0, *below]) + min(roots[i] for i in tied)) / 2
    if not _share([[[exact[u][v] for v in parts[i]] for u in parts[i]] for i in tied], lo):
        return None
    reach = {i: _reaches(exact, parts[i]) for i in tied}
    final = [i for i in tied if not any(parts[j][0] in set(reach[i]) for j in tied if j != i)]
    if len(final) < 2:
        return None
    size = float(np.linalg.norm(m, 2))
    # the nodes these parts reach hold no other part of that root, so the eigenvalue has a full space there
    inside = sorted(set().union(*(reach[i] for i in final)))
    at = {v: k for k, v in enumerate(inside)}
    sub = m[np.ix_(inside, inside)]
    exact_sub = [[exact[u][v] for v in inside] for u in inside]
    finals = [([at[v] for v in parts[i]], [at[v] for v in reach[i]]) for i in final]
    right = _generators(sub, finals, top, symmetric)
    turned = [list(row) for row in zip(*exact_sub)]
    left = _generators(sub.T, [(p, _reaches(turned, p)) for p, _s in finals], top, symmetric)
    resolvent = _resolvent(sub, right, left, top)
    error = 4 * n * EPS * size * resolvent
    if not error <= DETERMINED:
        return None
    whole = np.zeros((n, len(final)))
    whole[inside] = right
    if len(final) == len(tied):                      # no part of the root feeds another: an iteration has a bound
        if len(inside) < n:
            turned = [list(row) for row in zip(*exact)]
            left = _generators(m.T, [(parts[i], _reaches(turned, parts[i])) for i in final], top, symmetric)
            resolvent = _resolvent(m, whole, left, top)
    else:
        resolvent = math.inf
    sums = tuple(float((x / x.max()).sum()) for x in whole.T) if symmetric else ()
    return Space(n, top, len(final), np.linalg.qr(whole)[0], error, size, resolvent, False, sums)


def of_graph(params: dict, n: int, edges, weights, directed: bool) -> Space | None:
    """The space of the leading eigenvalue where that is positive and has more than one eigenvector, else None."""
    if not 1 < n <= MAX_NODES or not len(edges):
        return None
    import numpy as np
    exact, symmetric = leading_matrix(params, n, edges, weights, directed)
    if not any(x < 0 for row in exact for x in row):
        return _space_of_parts(exact, symmetric)
    if not symmetric:
        return None
    vals, vecs = np.linalg.eigh(np.array(exact, dtype=float))
    size, top = float(abs(vals).max()), float(vals[-1])
    near = [i for i, x in enumerate(vals) if top - x <= 4 * n * EPS * size]
    if top <= 4 * n * EPS * size or len(near) < 2:
        return None
    rest = float(vals[near[0] - 1]) if near[0] else -math.inf
    resolvent = 1 / (top - rest)
    if 4 * n * EPS * size * resolvent > DETERMINED or not _one_root(exact, (top + rest) / 2, math.inf):
        return None
    return Space(n, top, len(near), vecs[:, near], 4 * n * EPS * size * resolvent, size, resolvent, True)


def left_by(space: Space, power_tol: float | None) -> float:
    """How far from the space a unit vector may lie whose iteration x -> (A + I) x stops at a step below n power_tol
    (fuzz/compare.py _eigen_bound), 0 for a side without that rule and where the bound says nothing."""
    if power_tol is None:
        return 0.0
    left = (space.size + 1) * space.n * power_tol * space.resolvent
    return left if left <= DETERMINED else 0.0


def length(space: Space, params: dict) -> int:
    return 1 if params["fn"] == "centralization_eigenvector" else space.n


def _flat(values):
    flat = [v[0] if isinstance(v, tuple) and len(v) == 1 else v for v in values]
    return None if any(isinstance(v, tuple) for v in flat) else [float(v) for v in flat]


def check(space: Space, params: dict, values, rel: float, abs_: float, left: float = 0.0) -> tuple[bool, str]:
    """(True, "") when `values` is an answer of the entry: a vector of the space, or the centralization of one."""
    import numpy as np
    x = _flat(values)
    if x is None or len(x) != length(space, params):
        return False, "not one value a node" if length(space, params) > 1 else "not one value"
    x = np.array(x)
    if not np.isfinite(x).all():
        return False, "not a number, where eigenvectors exist"
    if params["fn"] == "centralization_eigenvector":
        return _centralization(space, params, float(x[0]), rel, abs_)
    norm = float(np.linalg.norm(x))
    room = (2 * space.error + space.n * EPS + left) * norm
    y = space.basis @ (space.basis.T @ x)
    allow = abs_ + rel * np.maximum(abs(x), abs(y)) + room
    off = abs(x - y) - allow
    if (off > 0).any():
        i = int(np.argmax(off))
        return False, f"index {i}: {float(x[i])!r} lies off the eigenspace (nearest vector {float(y[i])!r}, allowed {allow[i]:.3g})"
    if not space.negative and (x < -allow).any():
        return False, "a negative element, where the matrix has none"
    if params["fn"] == "eigenvector" and params.get("scale", "max") == "max":
        if abs(float(x[int(np.argmax(abs(x) - 1e-9 * (x < 0)))]) - 1) > abs_ + rel + room:
            return False, "the element largest in size is not 1"
        return True, ""
    due = math.sqrt(2) if params["fn"] == "twomode" else 1.0          # length 1 for each mode: the two halves are as long
    if abs(norm - due) > math.sqrt(space.n) * abs_ + rel * due + room:
        return False, f"length {norm!r}, the entry scales to {due:.6g}"
    if float(x.sum()) < -float(allow.sum()):
        return False, "the sum is negative; the entry's sign makes it positive"
    return True, ""


def _centralization(space: Space, params: dict, got: float, rel: float, abs_: float) -> tuple[bool, str]:
    """The sum over the nodes of 1 - x, x a mixture whose largest element is 1. With one part at 1 and the others
    anywhere from 0 to 1 it takes every number from n - (all the parts' sums) to n - (the least of them)."""
    if not space.sums or space.n < 3:
        return False, "no centralization of an eigenvector here"
    over = space.n - 2 if params.get("normalized", True) else 1
    low, high = (space.n - sum(space.sums)) / over, (space.n - min(space.sums)) / over
    room = abs_ + rel * max(abs(got), abs(high)) + 4 * space.n * (space.error + space.n * EPS)
    if low - room <= got <= high + room:
        return True, ""
    return False, f"{got!r} is the centralization of no leading eigenvector (they give {low!r} to {high!r})"


# ---- Pairs whose references write NA -----------------------------------------------------------------------------

@dataclasses.dataclass
class Slot:
    start: int                    # where the vector stands in the values
    value: float
    basis: object
    error: float
    proved: bool                  # that the eigenvalue is repeated
    group: int                    # the same for the pairs of one eigenvalue


@dataclasses.dataclass
class Slots:
    n: int
    total: int                    # how many numbers the entry has
    slots: list
    fiedler: bool

    def summary(self) -> str:
        return f"{len(self.slots)} of the eigenvalues asked for are repeated, and any vector of the space is right"


def _null_of_parts(params, a, vals, near) -> bool:
    """Whether these are the zeros of a Laplacian: without negative weights it has one for each component."""
    if near[0] or not (params["fn"] == "gm_fiedler" or params["kind"] in ("laplacian", "normalized_laplacian")):
        return False
    return not any(x < 0 for row in a for x in row) and len(_parts(a)) == len(near)


def slots_of(params: dict, n: int, edges, weights, directed: bool) -> Slots | None:
    """The places of the vectors whose eigenvalue is repeated, None where there are none."""
    if not 1 < n <= MAX_NODES or not len(edges):
        return None
    import numpy as np
    fiedler = params["fn"] == "gm_fiedler"
    if (fiedler and (n < 3 or params.get("output") != "vector")) or (not fiedler and directed):
        return None
    built = pairs_matrix(params, n, edges, weights, directed)
    if built is None:
        return None
    m, exact, a = built
    vals, vecs = np.linalg.eigh(m)
    size = float(abs(vals).max())
    kind = ("normalized_laplacian" if params.get("normalized") else "laplacian") if fiedler else params["kind"]
    ws = weights if weights is not None and params.get("weighted") else [1.0] * len(edges)
    scale = size_of_terms(n, [(u, v, w) for (u, v), w in zip(edges, ws) if not (fiedler and u == v)], kind)
    if fiedler:
        if vals[1] <= NEAR * scale:
            return None                              # not connected: the entry has no vector there
        chosen, skip, total, starts = [1], 0, n, [0]
    else:
        count, skip = min(int(params.get("count", 2)), n), int(params.get("skip", 0))
        chosen = (list(range(n)) if params.get("end", "smallest") == "smallest" else list(range(n - 1, -1, -1)))[skip:count]
        starts = [2 * len(chosen) + n * k for k in range(len(chosen))]
        total = (2 + n) * len(chosen)
    out, proofs = [], {}
    for i, start in zip(chosen, starts):
        near = [j for j in range(n) if abs(vals[j] - vals[i]) <= NEAR * scale]
        if len(near) < 2:
            continue
        lo = float(vals[near[0] - 1]) if near[0] else -math.inf
        hi = float(vals[near[-1] + 1]) if near[-1] < n - 1 else math.inf
        error = 4 * n * EPS * size / min(vals[near[0]] - lo, hi - vals[near[-1]])
        if near[0] not in proofs:
            proofs[near[0]] = _null_of_parts(params, a, vals, near) or len(near) < n and _one_root(exact, (lo + vals[near[0]]) / 2, (hi + vals[near[-1]]) / 2) \
                or len(near) == n and all(exact[u][v] == (exact[0][0] if u == v else 0) for u in range(n) for v in range(n))
        out.append(Slot(start, float(vals[i]), vecs[:, near], float(error), bool(proofs[near[0]] and error <= DETERMINED), near[0]))
    return Slots(n, total, out, fiedler) if out else None


def _signed(x, fiedler: bool) -> bool:
    """Whether the vector has the entry's sign: the first element that is not 0 negative (Fiedler), or the first of the
    largest positive. An element too near the entry's own bound for `not 0` or `largest` leaves both signs."""
    size = abs(x).max()
    if fiedler:
        return any(next((e for e in x if abs(e) > t * size), -1.0) < 0 for t in (1e-11, 1e-9, 1e-7))
    return bool((x >= size * (1 - 2e-6)).any())


def written(slots: Slots, values, rel: float, abs_: float) -> tuple[list, bool, str]:
    """(values, proved, why): the values with NA in place of each vector that lies in the space of its repeated
    eigenvalue; `proved` False where one was replaced whose eigenvalue is not proved to be repeated; `why` the first
    vector that was left."""
    import numpy as np
    flat = _flat(values)
    if flat is None or len(flat) != slots.total:
        return list(values), True, ""
    out, proved, why, taken = list(values), True, "", {}
    for s in slots.slots:
        x = np.array(flat[s.start:s.start + slots.n])
        if all(map(cells.is_na, x.tolist())):
            continue
        if not np.isfinite(x).all():
            why = why or f"index {s.start}: not a vector"
            continue
        room = 2 * s.error + slots.n * EPS
        y = s.basis @ (s.basis.T @ x)
        allow = abs_ + rel * np.maximum(abs(x), abs(y)) + room
        loose = math.sqrt(slots.n) * abs_ + rel + room
        if (abs(x - y) > allow).any():
            bad = f"lies off the space of the eigenvalue {s.value:.6g}"
        elif abs(float(np.linalg.norm(x)) - 1) > loose:
            bad = "is not of length 1"
        elif not _signed(x, slots.fiedler):
            bad = "has not the entry's sign"
        elif any(abs(float(x @ z)) > 2 * loose for z in taken.get(s.group, ())):
            bad = "is not orthogonal to the one before"
        else:
            taken.setdefault(s.group, []).append(x)
            proved = proved and s.proved
            if slots.fiedler:
                return [cells.NA], proved, ""        # its reference is one NA
            out[s.start:s.start + slots.n] = [(cells.NA,) if isinstance(values[0], tuple) else cells.NA] * slots.n
            continue
        why = why or f"the vector at index {s.start} {bad}"
    return out, proved, why


# ---- A fixture directory -----------------------------------------------------------------------------------------

_CACHE: dict = {}


def not_unique(params: dict, fixture_dir, find=of_graph):
    """of_graph, or slots_of, of a fixture directory (meta.json, edges.csv)."""
    from runner import hits_spectrum
    key = (hits_spectrum.contents(fixture_dir), json.dumps(params, sort_keys=True), find.__name__)
    if key not in _CACHE:
        with open(os.path.join(fixture_dir, "meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
        if params["fn"] == "twomode" and "twomode" not in meta.get("tags", ()):
            _CACHE[key] = None                       # no node types: the entry reads nothing there
            return None
        edges, weights = hits_spectrum.read_edges_csv(os.path.join(fixture_dir, "edges.csv"))
        _CACHE[key] = find(params, int(meta["n"]), edges, weights, bool(meta["directed"]))
    return _CACHE[key]
