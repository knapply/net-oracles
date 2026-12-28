"""Two references held to each other: the rules that the fuzz triage (fuzz/triage.py), the agreement lane
(scripts/agreement.py) and the sized lane (scripts/sized_agreement.py) share, on flat vectors of numbers.

Outcomes of a pair beside agree, differs, bound and known:

    documented      they differ as a side declares, and each of the two values is judged: the documenting side's by
                    its declared form, the other's by its own form, by the same comparison (a form that reads it:
                    the tool's value is twice it), or by a source of another library in the same cell
    other_unjudged  they differ as a side declares, in a form that reads that side's value alone (a reading, a
                    constant, a property), and nothing in the cell judges the other value: it could be anything
    not_judged      nothing here can say whether the two are right, and the detail says why: a side states its difference in words
                    alone, or in a form that cannot be asked there, and any value would have passed; or the pair is of seeded
                    searches whose law rounding decides on that network (runner/rounding.py), so that another processor has another
    untested        they differ, a side declares a difference, and what would test it is not at hand: the detail
                    names the reading without a value on the graph, or the check that did not decide
    agree_no_value  both sides say that there is no value (NaN or NA in every cell), and the definition, or an answer
                    worked out by hand, says so too
    no_value        both sides say so, and neither a definition nor an answer by hand is there to say it: two tools
                    that decline alike, which is no agreement of values
"""
import math

from runner import declared, judge as judgemod, ranges

DOCUMENTED, OTHER_UNJUDGED, NOT_JUDGED, UNTESTED = "documented", "other_unjudged", "not_judged", "untested"
NO_VALUE, AGREE_NO_VALUE = "no_value", "agree_no_value"
SAME = ("agree", AGREE_NO_VALUE, NO_VALUE)      # outcomes of two sides that say the same
AS_DECLARED = (DOCUMENTED, OTHER_UNJUDGED)      # outcomes of a pair whose declared difference holds
BOUNDS = ("ge", "le")
# How the detail of a documented pair begins where a side declares its difference in words and no rule judged its value
# (harness/declared_unchecked.tsv; runner/words.py has none, or did not decide): any value would have passed.
WORDS = "declared in words alone"


# ------------------------------------------------------------- limits

def interval(v: float, mode: str, other: dict | None) -> tuple[float, float]:
    """The answers a side admits: its value alone, or for a one-sided side (`le`: an answer is at most its value;
    `ge`: at least) all those from its value to the end that its `other_side` {abs, rel} sets, if any."""
    if mode not in BOUNDS:
        return v, v
    reach = math.inf if other is None else float(other.get("abs", 0)) + float(other.get("rel", 0)) * abs(v)
    return (v - reach, v) if mode == "le" else (v, v + reach)


def limited(a: list, b: list, how_a: tuple, how_b: tuple, tol: dict, rng=None) -> str:
    """Why two sides, at least one of them one-sided, contradict each other; empty when some answer satisfies both.
    `how_a`, `how_b`: (compare mode, `other_side`, whether the limit is the entry's own rule). Two sides under one
    rule of the entry state one and the same number (the optimum that no answer may pass), so they are equal within
    `tol`. Otherwise the intervals they admit must meet. A NaN meets NaN only, and every number lies in the measure's
    range `rng`."""
    if len(a) != len(b):
        return f"length {len(a)} against {len(b)}"
    one_number = how_a[0] == how_b[0] and how_a[2] and how_b[2]
    for i, (x, y) in enumerate(zip(a, b)):
        if x != x or y != y:
            if x != x and y != y:
                continue
            return f"index {i}: {x!r} against {y!r}"
        out = ranges.outside(rng, (x, y))
        if out:
            return f"index {i}: {out[0]!r} is outside the measure's range {rng}"
        if x == y:
            continue
        if math.isinf(x) or math.isinf(y):
            return f"index {i}: {x!r} against {y!r} (a limit needs finite values)"
        (lo, hi), (low, high) = ((x, x), (y, y)) if one_number else (interval(x, *how_a[:2]), interval(y, *how_b[:2]))
        gap = max(lo - high, low - hi)
        if gap > tol["abs"] + tol["rel"] * max(abs(x), abs(y)):
            return (f"index {i}: {x!r} against {y!r}, two statements of one limit" if one_number else
                    f"index {i}: {x!r} ({how_a[0]}) against {y!r} ({how_b[0]}): no answer satisfies both")
    return ""


def how(spec: dict, block: dict) -> tuple:
    """(compare mode, other_side, whether the limit is the entry's own rule) of an oracle block, for `limited`."""
    mode = block.get("compare", spec.get("compare", "values"))
    return mode, block.get("other_side", spec.get("other_side")), "compare" not in block and "other_side" not in block


# ------------------------------------------------------------- no value

def says_none(v) -> bool:
    """Whether a flat vector holds no number at all and is not empty: NaN or NA in every cell. A -1 is a number:
    a correlation of -1, or the power centrality of a complete graph (harness/inband_markers.tsv)."""
    return bool(v) and all(isinstance(x, float) and x != x for x in v)


# ------------------------------------------------------------- the other side of a declared difference

EVERY = None                    # `unread`: no element of the other side was read


def unread(expect, tool: list, other: list, tol: dict, mode: str = "values", rng=None) -> set | None:
    """The elements of `other` that a pair says nothing of, given that `tool` differs from it as its `expect` (the
    forms of the network, declared.forms_on) declares: EVERY, or a set of positions. An element is read where the two
    are equal, or where `scale` or a `within` narrower than the measure's range ties the tool's value to it; a
    constant, a direction, a reading and a property read the tool alone. The groups of a partition or a collection
    are read whole or not at all."""
    tol = dict(judgemod.DEFAULT_TOL, **tol)
    if judgemod._same(tool, other, tol):
        return set()
    forms = declared.holding(expect, "value", other, rng)
    if mode in BOUNDS:
        mode = "values"
    if mode == "values" and any("permutation" in f for f in forms) and judgemod._same(
            sorted(tool, key=judgemod._sort_key), sorted(other, key=judgemod._sort_key), tol):
        return set()
    if mode not in ("values", "sorted") or len(tool) != len(other):
        return EVERY
    forms = [f for f in forms if "permutation" not in f]
    return set(min((declared._unfit(tool, xs, forms, tol, rng) for xs in declared._scaled(forms, other)), key=len))


def covered(parts) -> bool:
    """Whether the pairs whose unread elements are `parts` read every element of a side between them."""
    left = EVERY
    for p in parts:
        if p is not EVERY:
            left = p if left is EVERY else left & p
    return left is not EVERY and not left


def judge_others(outcomes: dict, reads, one_library, by_hand=None) -> dict:
    """{pair: the side nobody judges} of the `documented` pairs of a cell. `outcomes`: {(a, b): outcome};
    `reads(tool, other)`: None where `tool` declares no difference on the graph, else
    (whether its declared form holds against `other`, the elements of `other` it does not read); `one_library(a, b)`:
    two bindings of one library are one source; `by_hand(s)`: the elements of a side that answers worked out by hand do
    not reach, one set for each such answer equal to it."""
    cache: dict = {}

    def read(t, o):
        if (t, o) not in cache:
            cache[t, o] = reads(t, o)
        return cache[t, o]

    def judged(s) -> bool:
        parts = list(by_hand(s)) if by_hand is not None else []
        for (a, b), oc in outcomes.items():
            if s not in (a, b) or one_library(a, b):
                continue
            z = b if s == a else a
            if oc in SAME:
                return True
            if oc in AS_DECLARED:
                mine, theirs = read(s, z), read(z, s)
                if mine is not None and mine[0]:
                    return True         # its own declared form holds
                if theirs is not None and theirs[0]:
                    parts.append(theirs[1])
        return covered(parts)
    known, out = {}, {}
    for pair, oc in outcomes.items():
        for s in pair if oc == DOCUMENTED else ():
            if s not in known:
                known[s] = judged(s)
            if not known[s]:
                out.setdefault(pair, s)
    return out
