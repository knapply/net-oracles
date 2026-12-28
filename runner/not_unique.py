"""Values that are not unique: one place that knows the kinds an entry's `uniqueness` can declare.

- hits (runner/hits_spectrum.py): the leading singular value is repeated or tied, and every nonnegative
  vector of its subspace with the convention's scale is an answer.
- leading_eigen (runner/leading_eigen.py): a node has component zero in the leading eigenvector of a
  division, and either side of it is an answer.
- hits_pair: the same for an entry that gives hubs and authorities together.
- eigenvector (runner/eigen_space.py): the leading eigenvalue has more than one eigenvector, and every
  vector of its space with the entry's scale is an answer.
- eigenpairs (runner/eigen_space.py): the references write NA for the vector of a repeated eigenvalue,
  and every vector of its space, in the place of the NA, is an answer (BESIDE, `written`).
- girvan_newman (runner/equal_divisions.py): edges tie, or partitions of the run have exactly the highest
  modularity, and each is an answer. The references state one, the first, so this kind is asked for only
  where a value differs from its reference (BESIDE).

`find` and `of_graph` give the freedom of one graph, or None where the value is unique and is compared
as any other; `check` judges a value by that freedom and by nothing else.
"""
from __future__ import annotations

from runner import eigen_space, equal_divisions, hits_spectrum, leading_eigen

PAIR = "hits_pair"
KINDS = ("hits", PAIR, leading_eigen.KIND, eigen_space.KIND, eigen_space.PAIRS, equal_divisions.KIND)
BESIDE = (equal_divisions.KIND, eigen_space.PAIRS)        # the entry has a reference there, one of the valid answers
PASSED = {"hits": "in the leading singular subspace",
          PAIR: "hubs and authorities of the leading singular subspace that belong together",
          eigen_space.PAIRS: "a vector of the space of the repeated eigenvalue",
          eigen_space.KIND: "in the eigenspace of the leading eigenvalue",
          leading_eigen.KIND: "a division the nodes of zero component allow",
          equal_divisions.KIND: "the answer of a run of the division, whichever of the tied edges goes first"}


def _kind(spec: dict) -> str | None:
    kind = spec.get("uniqueness")
    if kind is not None and kind not in KINDS:
        raise ValueError(f"unknown uniqueness {kind!r}")
    return kind


def find(spec: dict, fixture_dir):
    """The freedom of the entry's value on a fixture directory, or None where the value is unique."""
    if _kind(spec) == leading_eigen.KIND:
        return leading_eigen.not_unique(spec.get("params") or {}, fixture_dir)
    if _kind(spec) in (eigen_space.KIND, eigen_space.PAIRS):
        return eigen_space.not_unique(spec["params"], fixture_dir,
                                      eigen_space.of_graph if _kind(spec) == eigen_space.KIND else eigen_space.slots_of)
    if _kind(spec) == PAIR:
        p = spec["params"]
        _n, weights, _d = equal_divisions.read(fixture_dir, weights=True)
        if p.get("weighted") and any(w < 0 for w in weights or ()):
            return None                      # no leading pair without negative elements
        sp = hits_spectrum.fixture_spectrum(fixture_dir, {"fn": "hits", "which": "hubs", "loops": "once", "scale": "sum",
                                                          "weighted": bool(p.get("weighted"))})
        return sp if sp.cls == "not_unique" else None
    if _kind(spec) == equal_divisions.KIND:
        return equal_divisions.not_unique(spec.get("params") or {}, fixture_dir)
    return hits_spectrum.not_unique(spec, fixture_dir)


def partner(entries: dict, key: str) -> str | None:
    """The entry of the other HITS vector: the same params but for `which`. The two are one answer
    (runner/hits_spectrum.py pair_check). None for any other kind, or where no such entry stands."""
    def read(e):
        p = dict((e or {}).get("params") or {})
        return p.pop("which", None), p
    spec = entries.get(key) or {}
    if spec.get("uniqueness") != "hits":
        return None
    which, rest = read(spec)
    return next((k for k, e in entries.items() if isinstance(e, dict) and e.get("uniqueness") == "hits"
                 and read(e)[1] == rest and read(e)[0] not in (None, which)), None)


def joint(*sides: dict) -> bool:
    """Whether an oracle's two vectors are claimed as one answer: not where its block says
    `pair: separate` (the tool has no call that returns both)."""
    return all((o or {}).get("pair") != "separate" for o in sides)


def known_apart(block: dict, why: str) -> bool:
    """Whether a failed pair is the one the block declares: `pair: opposite_signs`, a defect of the tool
    (its note names the finding), explains hubs and authorities that share no block, and nothing else."""
    return (block or {}).get("pair") == "opposite_signs" and why.startswith(hits_spectrum.APART)


def length(spec: dict, sp) -> int:
    """How many numbers an answer has."""
    if _kind(spec) == leading_eigen.KIND and (spec.get("params") or {}).get("output") != "membership":
        return 1
    if _kind(spec) == eigen_space.KIND:
        return eigen_space.length(sp, spec["params"])
    return 2 * sp.n if _kind(spec) == PAIR else sp.n


def pair_valid(sp, params: dict, values, rel: float, abs_: float) -> tuple[bool, str]:
    """(True, "") when `values`, the hubs and then the authorities, are each a vector of the leading singular subspace
    and are one answer."""
    flat = [v[0] if isinstance(v, tuple) and len(v) == 1 else v for v in values]
    if len(flat) != 2 * sp.n or any(isinstance(v, tuple) for v in flat):
        return False, "not one hub score and one authority score a node"
    scale = "sum" if params.get("normalized", True) else "max"
    for which, half in (("hubs", flat[:sp.n]), ("authorities", flat[sp.n:])):
        ok, why = hits_spectrum.subspace_check(sp, half, which, scale, rel, abs_)
        if not ok:
            return ok, why
    return hits_spectrum.pair_check(sp, flat[:sp.n], flat[sp.n:], rel, abs_)


def check(spec: dict, sp, values, rel: float, abs_: float) -> tuple[bool, str]:
    """(True, "") when `values` is one of the valid answers on the graph `sp` was found for."""
    p = spec["params"]
    if _kind(spec) == leading_eigen.KIND:
        return leading_eigen.check(sp, p, values, rel, abs_)
    if _kind(spec) == PAIR:
        return pair_valid(sp, p, values, rel, abs_)
    if _kind(spec) == eigen_space.KIND:
        return eigen_space.check(sp, p, values, rel, abs_)
    if _kind(spec) == equal_divisions.KIND:
        return equal_divisions.check(sp, values)
    return hits_spectrum.subspace_check(sp, values, p["which"], p["scale"], rel, abs_)
