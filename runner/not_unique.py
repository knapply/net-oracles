"""Values that are not unique: one place that knows the kinds an entry's `uniqueness` can declare.

- hits (runner/hits_spectrum.py): the leading singular value is repeated or tied, and every nonnegative
  vector of its subspace with the convention's scale is an answer.
- leading_eigen (runner/leading_eigen.py): a node has component zero in the leading eigenvector of a
  division, and either side of it is an answer.

`find` and `of_graph` give the freedom of one graph, or None where the value is unique and is compared
as any other; `check` judges a value by that freedom and by nothing else.
"""
from __future__ import annotations

from runner import hits_spectrum, leading_eigen

KINDS = ("hits", leading_eigen.KIND)
PASSED = {"hits": "in the leading singular subspace",
          leading_eigen.KIND: "a division the nodes of zero component allow"}


def _kind(spec: dict) -> str | None:
    kind = spec.get("uniqueness")
    if kind is not None and kind not in KINDS:
        raise ValueError(f"unknown uniqueness {kind!r}")
    return kind


def find(spec: dict, fixture_dir):
    """The freedom of the entry's value on a fixture directory, or None where the value is unique."""
    if _kind(spec) == leading_eigen.KIND:
        return leading_eigen.not_unique(spec.get("params") or {}, fixture_dir)
    return hits_spectrum.not_unique(spec, fixture_dir)


def length(spec: dict, sp) -> int:
    """How many numbers an answer has."""
    if _kind(spec) == leading_eigen.KIND and (spec.get("params") or {}).get("output") != "membership":
        return 1
    return sp.n


def check(spec: dict, sp, values, rel: float, abs_: float) -> tuple[bool, str]:
    """(True, "") when `values` is one of the valid answers on the graph `sp` was found for."""
    p = spec["params"]
    if _kind(spec) == leading_eigen.KIND:
        return leading_eigen.check(sp, p, values, rel, abs_)
    return hits_spectrum.subspace_check(sp, values, p["which"], p["scale"], rel, abs_)
