"""What a documented difference must look like: the `expect` of a manifest oracle block.

An oracle block that declares a convention difference (`differs_when`, `differs_on`) says in its
`reason` why the tool's value differs from the established one. `expect` says the same thing in a
form the judges can test (harness/declared.md): a list of forms, each a one-key mapping.

Element forms. The tool's vector t and the established vector x have the same length, and every
element t[i] must equal x[i] within the comparison's tolerance or fit one of the forms:

    scale: k              t = k * x over the whole answer (a normalization the tool takes differently; not 0,
                          which every x fits): the factor is taken first, then each element equals the
                          scaled one or fits another form, so no element may be left unscaled
    within: {rel, abs}    |t[i] - x[i]| <= abs + rel * max(|t[i]|, |x[i]|) (the size of a tool's own
                          rounding or stopping error, stated; not the comparison's tolerance).
                          With `only_on: [network, ...]` it holds on those networks alone, the ones whose conditioning
                          its cause speaks of: every reader takes a block's forms through `forms_on`
    values: [c, ...]      t[i] is one of these constants (a degenerate case the tool fills in: 0, nan, inf, 1, ...)
                          where x[i] is no value. `{is: [c, ...], at: PLACE}` names another place (runner/places.py):
                          the elements where x is a stated number, positions, or a rule read from the network.
                          The constant at any other element is a difference that the form does not cover
    ge: true              t[i] >= x[i], both finite (the tool never falls below the value)
    le: true              t[i] <= x[i], both finite
                          (either one: both also in the measure's range, harness/value_ranges.tsv; a
                          direction alone admits a modularity of -7)

Vector forms. The whole vector must fit:

    permutation: true     t holds x's values in another order
    same_as: NAME         t equals the reference output of another oracle on the same fixture:
                          NAME is an oracle of the entry (a second tool of another library that
                          follows the same convention), or `oracle/entry` (the output of `oracle`
                          for another entry, as the manifest's own oracle keys are written: the
                          definition evaluated under the tool's convention); `K * NAME` is K times that
                          output (two conventions at once: parallel edges collapsed as NAME does, and
                          ordered pairs counted, `2 * networkx`)

    instead: [c, ...]     t is exactly this whole output, written in place of an answer that may be
                          of another length (NA, no value, where the tool raises and x is a list)
    property: CHECK       t is a valid answer: the object check CHECK (runner/objects.py, runner/several.py) gives 1
                          for everything it tests, on t and the graph. For an answer that is not
                          unique (a colouring, a fixed point of a heuristic): it reads no x, so it
                          is tested where no established value exists too

What the forms mean by comparison mode (`FORMS_OF`; any other form of a mode is refused, because it
has no one meaning there):

    values, ge, le   every form (`instead` is a whole output and has its meaning in every mode)
    sorted           scale and within, position by position of the two sorted lists (a factor and a
                     bound on the distance keep the order), same_as, instead, property
    sets, partition  le: every group of t lies inside a group of x (a finer partition; for sets, a
                     tool that finds parts of the established sets); ge: every group of x lies inside
                     one of t; same_as, instead, property
    distribution     same_as, instead, property

A vector passes when it equals x, or fits a vector form, or every element fits an element form.
What passes is not yet tested: `holding` gives the forms that say something of the one vector in question.
`same_as` needs the named output: where the judge has none (a candidate's row, a graph the named
oracle did not run on) that form cannot hold, and the judge says so instead of deciding; so it is
for `property`, and for a constant whose place is a rule of the network, where the judge has no graph at hand.
"""
import math

from runner import cells, guarded, judge as judgemod, objects as objmod, places, ranges, several

ELEMENT = ("scale", "within", "values", "ge", "le")
VECTOR = ("permutation", "same_as", "instead", "property")
FORMS = ELEMENT + VECTOR
LISTS = ("sets", "edges", "cycles")      # runner.references.LISTS (which this module does not import)
GROUPS = LISTS + ("partition",)
FORMS_OF = {"values": FORMS, "ge": FORMS, "le": FORMS,
            "sorted": ("scale", "within", "same_as", "instead", "property"),
            "sets": ("ge", "le", "same_as", "instead", "property"),
            "edges": ("same_as", "instead", "property"), "cycles": ("same_as", "instead", "property"),
            "partition": ("ge", "le", "same_as", "instead", "property"),
            "distribution": ("same_as", "instead", "property")}
ONE_SIDED = ("ge", "le")


# The factors that depend on the network, as a candidate may write them (`scale = "n"`) and as a run names them: a
# normalization is a count of nodes, ties or pairs, or one over it. Spaces are free. n: nodes; m: edges as the file lists them.
_COUNTS = (("n", "1/n", lambda n, m: n), ("n - 1", "1/(n - 1)", lambda n, m: n - 1), ("m", "1/m", lambda n, m: m),
           ("2m", "1/(2m)", lambda n, m: 2 * m), ("n(n - 1)", "1/(n(n - 1))", lambda n, m: n * (n - 1)),
           ("n(n - 1)/2", "2/(n(n - 1))", lambda n, m: n * (n - 1) / 2),
           ("(n - 1)(n - 2)", "1/((n - 1)(n - 2))", lambda n, m: (n - 1) * (n - 2)),
           ("(n - 1)(n - 2)/2", "2/((n - 1)(n - 2))", lambda n, m: (n - 1) * (n - 2) / 2))
SIZES = {name: f for up, down, count in _COUNTS
         for name, f in ((up, lambda n, m, c=count: float(c(n, m))), (down, lambda n, m, c=count: 1.0 / c(n, m) if c(n, m) else 0.0))}
INVERSE = {"2": "1/2", "1/2": "2", **{a: b for up, down, _c in _COUNTS for a, b in ((up, down), (down, up))}}
_SPELLED = {name.replace(" ", ""): name for name in SIZES}


def size_named(v):
    """The name in SIZES that a factor written as a word stands for, or None."""
    return _SPELLED.get("".join(v.split())) if isinstance(v, str) else None


def on_network(reading, n, m):
    """A candidate's reading with the factors of SIZES as numbers on a network of `n` nodes and `m` edges. A form whose factor
    is 0 or 1 there says nothing and is left out."""
    if not isinstance(reading, list):
        return reading
    out = []
    for f in reading:
        name = size_named(f.get("scale")) if isinstance(f, dict) else None
        k = SIZES[name](n, m) if name else None
        if name is None or k not in (0.0, 1.0):
            out.append(f if name is None else {"scale": k})
    return out


def _number(x):
    """A YAML scalar as a float: a number, or one of nan, inf, -inf written as a word."""
    if isinstance(x, bool):
        raise ValueError(f"{x!r} is not a number")
    if isinstance(x, (int, float)):
        return float(x)
    if isinstance(x, str) and x.strip().lower() in ("nan", "inf", "-inf", "+inf"):
        return float(x.strip().lower())
    raise ValueError(f"{x!r} is not a number")


def forms_on(expect, fixture):
    """The forms of a block's `expect` that hold on one network, without their `only_on`: a `within` that lists its networks
    is no form on any other. None for a block without an `expect`."""
    if expect is None:
        return None
    return [bare(f) for f in expect if fixture in networks(f, (fixture,))]


def networks(form, everywhere=()):
    """The networks a form lists in its `only_on`, or `everywhere` for one without."""
    w = form.get("within")
    return w["only_on"] if isinstance(w, dict) and "only_on" in w else everywhere


def bare(form) -> dict:
    """A form without its list of networks."""
    w = form.get("within")
    return {"within": {k: v for k, v in w.items() if k != "only_on"}} if isinstance(w, dict) else form


def constants(v) -> tuple[list, object]:
    """(constants, place) of a `values` form's value: a list alone is due where there is no value (runner/places.py)."""
    return (v["is"], v["at"]) if isinstance(v, dict) else (v, places.NO_VALUE)


def reads_network(expect) -> bool:
    """Whether a form of the list is read together with the network: a `property`, or a constant at a place that a rule
    of the network gives."""
    return property_of(expect) is not None or any(
        "values" in f and places.reads_network(constants(f["values"])[1]) for f in expect or [])


def _output(x):
    """A cell of a whole output (`instead`): a number as `_number` reads it, or NA, no value."""
    return cells.NA if x == "NA" else _number(x)


def problems(expect, oracles=(), mode="values", covered=None) -> list[str]:
    """What is wrong with an `expect` value, as text (empty: well formed). `oracles`: the names of
    the entry's oracles (a bare `same_as` must be one of them); `mode`: the entry's comparison
    mode (FORMS_OF); `covered`: the networks the block's difference speaks on, which an `only_on` may name (None: the
    list is of one network, as a candidate's, and no form names any)."""
    if not isinstance(expect, list) or not expect:
        return ["expect is not a non-empty list of forms"]
    out = []
    for f in expect:
        if not isinstance(f, dict) or len(f) != 1 or next(iter(f)) not in FORMS:
            out.append(f"expect form {f!r}: one of {', '.join(FORMS)} with its value")
            continue
        (k, v), = f.items()
        try:
            if k == "scale":
                s = _number(v)
                if not math.isfinite(s) or s in (0.0, 1.0):
                    out.append(f"expect scale {v!r}: a finite factor other than 0 and 1")
            elif k == "within":
                on = v.get("only_on") if isinstance(v, dict) else None
                if isinstance(v, dict) and "only_on" in v:
                    v = bare(f)["within"]
                    if covered is None:
                        out.append("expect within: `only_on` belongs to a block of the manifest")
                    elif not isinstance(on, list) or not on or len(set(map(str, on))) < len(on):
                        out.append(f"expect within only_on {on!r}: a list of networks, each once")
                    else:
                        out += [f"expect within only_on {g!r}: no network that the block's difference covers"
                                for g in on if g not in covered]
                if not (isinstance(v, dict) and v and set(v) <= {"rel", "abs"}
                        and all(_number(x) >= 0 and math.isfinite(_number(x)) for x in v.values())
                        and any(_number(x) > 0 for x in v.values())):
                    out.append(f"expect within {v!r}: {{rel, abs}}, finite, not negative, not all zero")
            elif k in ("values", "instead"):
                if k == "values" and isinstance(v, dict) and set(v) != {"is", "at"}:
                    out.append(f"expect values {v!r}: a list of constants, or {{is: constants, at: place}}")
                    continue
                v, place = constants(v) if k == "values" else (v, None)
                why = places.problem(place, _number) if place is not None else ""
                if why:
                    out.append(f"expect values at {why}")
                if not isinstance(v, list) or not v:
                    out.append(f"expect {k} {v!r}: a non-empty list of constants")
                elif place == places.NO_VALUE and any(x != x for x in map(_number, v)):
                    out.append("expect values: nan where there is no value is no difference")
                else:
                    [(_output if k == "instead" else _number)(x) for x in v]
            elif k in ("ge", "le", "permutation"):
                if v is not True:
                    out.append(f"expect {k}: true")
            elif k == "same_as":
                if not isinstance(v, str) or not v or v.count("/") > 1:
                    out.append(f"expect same_as {v!r}: an oracle of the entry, or oracle/entry")
                    continue
                factor, name = _named(v)
                if not name or not math.isfinite(factor) or ("*" in v and factor in (0.0, 1.0)):
                    out.append(f"expect same_as {v!r}: K * NAME with a finite factor other than 0 and 1")
                elif "/" not in name and oracles and name not in oracles:
                    out.append(f"expect same_as {v!r}: not an oracle of the entry")
            elif k == "property":
                if v not in objmod.CHECKS:
                    out.append(f"expect property {v!r}: no object check of runner/objects.py or runner/several.py")
        except ValueError as e:
            out.append(f"expect {k}: {e}")
        if k not in FORMS_OF.get(mode, FORMS) and not out:
            out.append(f"expect {k}: the entry is compared as {mode}, where only "
                       f"{', '.join(FORMS_OF[mode])} have a meaning")
    return out


def difference_tags(block: dict, fixture: str) -> set:
    """The `differs_when` tags that speak on this fixture: none on one of `held_on`, where the definition leaves the
    method no choice (harness/forced.py) and the tool is compared like any other."""
    return set() if fixture in (block.get("held_on") or ()) else set(block.get("differs_when") or ())


def one_sided(expect) -> bool:
    """Whether an expect list has a form that states a direction alone."""
    return any(k in ONE_SIDED for f in expect or [] if isinstance(f, dict) for k in f)


def ranged(expect) -> bool:
    """Whether a form of the list is read together with the measure's range (one-sided, or a distance)."""
    return one_sided(expect) or any("within" in f for f in expect or [])


def holding(expect, side, ref, rng=None) -> list:
    """The forms of a list that hold a candidate's value, where `ref` is the row's other vector; a value that fits
    none of them has not been tested, whatever else it fits. `side` says which vector is the candidate's:

        "value"  x, against a tool's documented output: `scale`, `within`, `permutation`. The others read the
                 tool's output alone (`values`, `instead`, `same_as`, `property`), or one direction.
        "tool"   t, under its author's own reading: also `same_as`. A constant (`values`, `instead`) reads
                 nothing of the reference, a direction admits everything on its side, and a `property` is a
                 necessary condition that wrong answers can have.

    A `within` that reaches both ends of the measure's range from some element of `ref` takes in every
    possible answer there, and so does one with rel >= 1: no test."""
    def wide(v):
        reach = {"abs": _number(v.get("abs", 0)), "rel": _number(v.get("rel", 0))}
        return reach["rel"] >= 1 or rng is not None and all(map(math.isfinite, rng)) and any(
            judgemod._eq(rng[0], r, reach) and judgemod._eq(rng[1], r, reach) for r in ref if r == r)
    names = ("scale", "within", "permutation") + (("same_as",) if side == "tool" else ())
    return [f for f in expect or [] for k, v in f.items() if k in names and not (k == "within" and wide(v))]


def bounding(expect, tool, rng=None) -> list:
    """The one-sided forms of a list that leave something out: `ge` on a tool's output that is everywhere at the
    top of the measure's range admits every value, and so does `le` at the bottom."""
    lo, hi = rng or (-math.inf, math.inf)
    return [f for f in expect or [] if "ge" in f and any(t < hi for t in tool) or "le" in f and any(t > lo for t in tool)]


def _named(v: str) -> tuple[float, str]:
    """(factor, name) of a `same_as` value: `NAME` or `K * NAME`."""
    k, star, name = v.partition("*")
    return (float(k), name.strip()) if star else (1.0, v)


def same_as(expect) -> list[str]:
    """The names of the `same_as` forms of an expect list, without their factors."""
    return [_named(f["same_as"])[1] for f in expect or [] if "same_as" in f]


def stands_in(expect, tool) -> bool:
    """Whether the tool's flat vector is the whole output an `instead` form names."""
    return any(judgemod._same(tool, [_output(c) for c in f["instead"]], judgemod.DEFAULT_TOL)
               for f in expect or [] if "instead" in f)


def property_of(expect) -> str | None:
    """The check of the `property` form of an expect list, or None."""
    return next((f["property"] for f in expect or [] if "property" in f), None)


class CheckFailed(RuntimeError):
    """The runner's own check broke on an answer: an error to repair, never a word on the answer."""


def has_property(check, graph, params, flat) -> tuple[bool | None, str]:
    """(holds, detail): the object check `check` on the tool's flat vector, in a process of its own with the
    limits of runner/guarded.py. An answer the check cannot read (a node out of range, a missing line) does
    not have the property; a check that breaks raises CheckFailed, which ends the caller's run. None: the
    check stopped undecided or at a limit, or the answer has the property and so has one that takes no work, with
    nothing to tell the two apart (runner/standing.py): that is no evidence of the declared difference."""
    if check == "eigenvector_weighted_igraph" and getattr(graph, "directed", False):
        from runner import words
        asked = "no eigenvector, by the solver"             # comes back as it is where the solver's eigenvalue is borne out
        why = words.on_proven_root(graph, list(flat), asked, True, 2) if flat and flat[0] != -math.inf else asked
        if why != asked:            # the check takes the largest eigenvalue from a solver, which is off on this network
            return (True, f"passes {check}") if why == "" else (None if why is None else False, f"{check}: {why or 'undecided'}")
    how, got = guarded.call(several.judged, {"check": check}, graph, params, flat,
                            known=(objmod.NotDecided, objmod.TooLarge, objmod.ObjectError))
    if how in ("NotDecided", guarded.STOPPED):
        return None, f"{check} undecided: {got}"
    if how in ("TooLarge", "ObjectError"):
        return False, f"{check}: {got}"
    if how != guarded.OK:
        raise CheckFailed(f"the runner's own check {check} failed, which says nothing of the answer: {got}")
    got, only = got
    flags = [x for ln in got for x in objmod.group(ln)]
    bad = [i for i, x in enumerate(flags) if x != 1.0]
    if bad:
        return False, f"{check}: test {bad[0] + 1} of {len(flags)} gives {flags[bad[0]]!r}"
    return (None, f"{check} valid only: {only}") if only else (True, f"passes {check}")


def groups_of(flat, mode) -> list[set]:
    """The groups of a flat vector of a mode of lists (`sets`, `edges`, `cycles`: one per line) or
    `partition` (a label per node; a node without a label, NaN or NA, is in no group)."""
    if mode in LISTS:
        return [set(objmod.group(ln)) for ln in objmod.lines_of(flat)]
    by: dict = {}
    for i, v in enumerate(flat):
        if v == v:
            by.setdefault(v, set()).add(i)
    return list(by.values())


def inside(small, large) -> int | None:
    """None when every group of `small` lies inside a group of `large`, else the first that does not."""
    return next((i for i, g in enumerate(small) if not any(g <= h for h in large)), None)


def _fits(t, x, forms, tol, rng=None, i=None) -> bool:
    """Whether element `i` (t of the tool, x of the other side) is as the forms say, its constants laid out by `placed`."""
    if judgemod._eq(t, x, tol):
        return True
    for f in forms:
        (k, v), = f.items()
        if k == "values":
            if v["at"](i, x) and any((t != t and c != c) or t == c for c in map(_number, v["is"])):
                return True
        elif t != t or x != x:
            continue
        elif k == "within":
            if judgemod._eq(t, x, {"abs": _number(v.get("abs", 0)), "rel": _number(v.get("rel", 0))}):
                return True
        elif math.isinf(t) or math.isinf(x) or ranges.outside(rng, (t, x)):
            continue
        elif (k == "ge" and t >= x) or (k == "le" and t <= x):
            return True
    return False


def placed(forms, other, tol, graph=None, absent=False) -> tuple[list, list[str]]:
    """(the element forms with the test of where in `other` their constants are due, what is not at hand for it). A
    place that needs a network and has none is nowhere, or everywhere with `absent`."""
    out, missing = [], []
    for f in forms:
        if "values" in f:
            cs, place = constants(f["values"])
            at = places.due(place, other, graph, lambda x, y: judgemod._eq(x, y, tol))
            if at is None:
                missing.append(f"the graph for {place}")
                at = lambda _i, _x: absent
            f = {"values": {"is": cs, "at": at}}
        out.append(f)
    return out, missing


def _factors(forms):
    return [_number(f["scale"]) for f in forms if "scale" in f]


def _scaled(forms, other):
    """The vectors the element forms are read against: `other` where no factor is declared, else `other`
    times each declared factor, whole."""
    return [[k * x for x in other] for k in _factors(forms)] or [other]


def _unfit(tool, other, forms, tol, rng):
    return [i for i, (t, x) in enumerate(zip(tool, other)) if not _fits(t, x, forms, tol, rng, i)]


def holds(expect, tool, other, tol, named=None, mode="values", graph=None, params=None, rng=None, prove=None
          ) -> tuple[bool | None, str]:
    """(verdict, detail) of the tool's flat vector `tool` against the established one `other`
    under the block's `expect`, at the comparison's tolerance `tol` ({abs, rel}).

    True: the difference is the declared one (or there is none). False: the value fits neither
    the established value nor the declared convention. None: only a `same_as` form could hold and
    its output is not at hand (`named`: {name: flat vector or None} for the same_as names), or
    only a `property` form, or a constant at a place of the network, and the graph is not (`graph`: a
    runner.objects.Graph, or a function that gives one; `params`: the entry's parameters, both read by its check; or `prove(CHECK)`, has_property of the tool's answer, for a judge
    that asks more than once). `mode`: how the entry is compared (FORMS_OF).
    `rng`: (low, high) of the measure on the graph (runner/ranges.py), which a one-sided form of numbers
    also holds; scripts/declared.py check refuses such a form on a measure without one."""
    if any(networks(f, None) is not None for f in expect):
        raise ValueError("a form with `only_on` was not read for its network (forms_on)")
    mode = "values" if mode in ("ge", "le") else mode
    tol = dict(judgemod.DEFAULT_TOL, **tol)
    if judgemod._same(tool, other, tol):
        return True, ""
    if stands_in(expect, tool):
        return True, "the declared output in place of an answer"
    missing, said = [], []
    for f in expect:
        (k, v), = f.items()
        if k == "same_as":
            factor, name = _named(v)
            ref = (named or {}).get(name)
            if ref is None:
                missing.append(name)
            elif judgemod._same(tool, ref if factor == 1.0 else [factor * x for x in ref], tol):
                return True, f"equals {v}"
        elif k == "property":
            if graph is None and prove is None:
                missing.append(f"the graph for {v}")
            else:
                ok, d = prove(v) if prove is not None else has_property(v, graph, params, tool)
                if ok:
                    return True, d
                (said if ok is False else missing).append(d)
        elif k in ("ge", "le") and mode in GROUPS:
            small, large = (tool, other) if k == "le" else (other, tool)
            try:
                i = inside(groups_of(small, mode), groups_of(large, mode))
            except objmod.ObjectError as e:                 # a vector that spells no groups
                said.append(str(e))
                continue
            if i is None:
                return True, "every group inside one of " + ("the established value's" if k == "le" else "the tool's")
            said.append(f"group {i + 1} of {'the tool' if k == 'le' else 'the established value'} lies in no group of "
                        "the other side")
        elif k == "permutation" and mode == "values":
            key = judgemod._sort_key
            if judgemod._same(sorted(tool, key=key), sorted(other, key=key), tol):
                return True, "a permutation"
    forms = [f for f in expect if next(iter(f)) in ELEMENT] if mode in ("values", "sorted") else []
    why = "; ".join(said)
    if forms:
        if len(tool) != len(other):
            why = "; ".join(said + [f"length {len(tool)} against {len(other)}"])
        else:
            raw = forms
            forms, absent = placed(raw, other, tol, graph)
            bad = min((_unfit(tool, xs, forms, tol, rng) for xs in _scaled(forms, other)), key=len)
            if not bad:
                return True, "every element as declared"
            i = bad[0]
            why = (f"index {i}: {judgemod._cell(tool[i])} against {judgemod._cell(other[i])} fits none of "
                   + ", ".join(next(iter(f)) for f in forms)
                   + (f" ({len(bad)} of {len(tool)} elements)" if len(bad) > 1 else ""))
            why = "; ".join(said + [why])
            anywhere = placed(raw, other, tol, None, True)[0] if absent else ()
            if absent and any(not _unfit(tool, xs, anywhere, tol, rng) for xs in _scaled(raw, other)):
                missing += absent
    if missing:
        return None, "; ".join(x for x in (why, "not at hand: " + ", ".join(missing)) if x)
    named_all = [f["same_as"] for f in expect if "same_as" in f]
    if named_all and not why:
        why = "differs from " + ", ".join(named_all)
    elif named_all:
        why += "; differs from " + ", ".join(named_all)
    return False, why or "not the declared difference"


def holds_alone(expect, tool, tol, named=None, graph=None, params=None) -> tuple[bool | None, str]:
    """(verdict, detail) of the tool's flat vector where no established value exists, by the forms that
    read none: `property`, `instead`, and `same_as` of an output of another entry (a tool of the same entry
    says nothing here: it would have been the value to compare with). None: the block has no such form, or
    one whose output is not at hand, or an element form beside a `same_as`, which could excuse the value."""
    said, open_, idle = [], False, False
    for f in expect or []:
        (k, v), = f.items()
        if k == "property" and graph is not None:
            ok, d = has_property(v, graph, params, tool)
        elif k == "instead":
            ok, d = stands_in([f], tool), "is not the declared output in place of an answer"
        elif k == "same_as" and "/" in v and (named or {}).get(_named(v)[1]) is not None:
            factor, name = _named(v)
            ref = named[name] if factor == 1.0 else [factor * x for x in named[name]]
            ok, d = judgemod._same(tool, ref, dict(judgemod.DEFAULT_TOL, **tol)), f"differs from {v}"
        else:
            open_ = True
            continue
        if ok:
            return True, ""
        if ok is None:
            open_ = idle = True
            continue
        said.append(d)
    if said and (not open_ or property_of(expect) and not idle):
        return False, "; ".join(said)
    return None, ""


def holds_for_row(expect, tool, established, row, named=None, mode="values", graph=None, params=None, rng=None
                  ) -> tuple[bool | None, str]:
    """holds() for a tool's reference row: the verdict on an answer that carries the established
    value, at that row's own tolerance (`row`: its {abs, rel}). The runner settles a declared row
    with it (verify.settle) and scripts/declared.py checks the manifest with it, so a difference one
    of them refuses the other refuses too. Not the tolerance of two references held to each other
    (agreement.pair_tol, the sum of the two): no answer is ever given that much."""
    return holds(expect, tool, established, {"abs": row["abs"], "rel": row["rel"]}, named, mode,
                 graph, params, rng)


def holds_pair(ea, a, eb, b, tol, named_a=None, named_b=None, mode="values", rng=None, prove_a=None, prove_b=None,
               graph=None) -> tuple[bool | None, str]:
    """holds() for two sides that both declare a difference (`ea`, `eb`: their expect lists, or
    None for a side that declares none or gives no expect). With one expect it is that side's
    holds() against the other. With two, the pair passes when either side's does, or when every
    element fits a form of one of the two (each tool departs from the value in its own place). `graph`: the network, or
    a function that gives it, for the forms that read it (reads_network)."""
    if ea is None or eb is None:
        if ea is None and eb is None:
            return None, "no expect"
        return (holds(ea, a, b, tol, named_a, mode, graph=graph, rng=rng, prove=prove_a) if eb is None else
                holds(eb, b, a, tol, named_b, mode, graph=graph, rng=rng, prove=prove_b))
    va, da = holds(ea, a, b, tol, named_a, mode, graph=graph, rng=rng, prove=prove_a)
    vb, db = holds(eb, b, a, tol, named_b, mode, graph=graph, rng=rng, prove=prove_b)
    if va or vb:
        return True, da if va else db
    mode = "values" if mode in ("ge", "le") else mode
    full = dict(judgemod.DEFAULT_TOL, **tol)
    fa, _absent = placed([f for f in ea if next(iter(f)) in ELEMENT], b, full, graph)
    fb, _absent = placed([f for f in eb if next(iter(f)) in ELEMENT], a, full, graph)
    # what the established value can be where both depart from it: none, or a number that a constant is written in place of
    behind = [math.nan, *(_number(place["established"]) for f in ea + eb if "values" in f
                          for place in [constants(f["values"])[1]] if isinstance(place, dict))]
    if mode == "values" and (fa or fb) and len(a) == len(b) and any(all(
            _fits(x, y * ka / kb, fa, full, rng, i) or _fits(y, x * kb / ka, fb, full, rng, i)
            or any(_fits(x, v, fa, full, rng, i) and _fits(y, v, fb, full, rng, i) for v in behind)
            for i, (x, y) in enumerate(zip(a, b)))
            for ka in _factors(fa) or [1.0] for kb in _factors(fb) or [1.0]):
        return True, "every element as one of the two sides declares, or as both do"
    if va is None or vb is None:
        return None, "; ".join(x for x in (da, db) if x)
    return False, "; ".join(x for x in (da, db) if x)


def text(expect) -> str:
    """One line for a report: the forms of an expect list."""
    out = []
    for f in expect or []:
        (k, v), = f.items()
        if k == "values" and isinstance(v, dict):
            v = f"{v['is']} at {v['at']}"
        out.append(k if v is True else f"{k} {v}")
    return "; ".join(out)
