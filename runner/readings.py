"""What a wrong value would be right as, and the first screen of a verify run.

A row that fails says that the candidate's value is not the reference's. It does not say which of
two very different things happened: the library is wrong, or it follows a convention nobody declared
(ordered pairs counted, a PageRank that sums to n, parallel edges taken as one). `explain` tries the
second on every failing row: the value is held, at the row's own tolerance, to

    k times the reference      k = 2, 1/2, or a count of the network, or one over it: n, n - 1, m, 2m, n(n - 1) and the like
                               (declared.SIZES). Where the row's own source departs from the established value, as the
                               manifest documents, the value is held to the established one too
    another source's value     every other oracle of the entry, the outputs its blocks name in a
                               `same_as`, and the established value of the entries of the same function
                               (params.fn) under other options; also twice and half of each
    the reference reordered    a numbering fault: named, never offered as a convention
    an answer stopped early    within the wider tolerance that the manifest gives a tool of the entry for its stopping rule:
                               named with that rule, never offered (iterate further)
    no answer, as a tool       NaN or nothing where the manifest says why a tool of the entry gives no value: named, never offered

Beside a tool's name stands what the manifest says of it on those very networks: the reason of its difference where it
declares one, and its stopping rule or rounding where its value is coarser than the measure asks.

A reading found changes no verdict: the row stays a mismatch until the author declares the reading
(expect/documented.toml, `reading`) or changes the library. It is printed with the number of failing
rows it fits, because one that fits all of them is a convention and one that fits a few is a
coincidence of small graphs or one fault on top of a convention.

`screen` gives the run by measure, worst first: one line each, with the reading, or where none fits
the smallest graph that shows the difference."""
import itertools
import os

from runner import cells, declared as declmod, declined as declinedmod, emit as emitmod, judge as judgemod, references as refs

VALUE_OUTCOMES = ("mismatch.value", "mismatch.permuted", "mismatch.shape")
FACTORS = (("2", lambda n, m: 2.0), ("1/2", lambda n, m: 0.5), *declmod.SIZES.items())
SCREEN_MEASURES = 40
TIMES = " times the reference"
REORDERED = "the reference's values in another order"
EARLY = "the reference to the tolerance of "
OPTIONS = "the measure with "
NOTHING = "gives no value, as "


def _same(a, b, tol):
    return len(a) == len(b) and judgemod._same(a, b, dict(judgemod.DEFAULT_TOL, **tol))


def _informative(vals):
    """At least one finite number that is not zero: k times nothing is nothing for every k."""
    return any(v == v and abs(v) != float("inf") and v != 0 for v in vals)


def names_for(key, specs, by_fn):
    """The outputs a value of `key` may turn out to be, as `same_as` spells them, nearest first."""
    spec = specs[key]
    blocks = spec.get("oracles") or {}
    mode = spec.get("compare", "values")
    out = list(blocks)
    for os_ in blocks.values():
        out += declmod.same_as(os_.get("expect"))
    for other in by_fn.get((spec.get("params") or {}).get("fn"), ()):
        if other != key and specs[other].get("compare", "values") == mode:
            theirs = [o for o in specs[other].get("oracles") or {} if "/" not in o]
            out += [f"{o}/{other}" for o in (["definition"] if "definition" in theirs else theirs[:1])]
    return list(dict.fromkeys(out))


def output(refs_dir, name, key, fixture, specs, cache):
    """The flat vector of the output `name` (an oracle of `key`, or `oracle/entry`) on a fixture, None
    where there is none or its own block says it means nothing there."""
    src, var = refs.golden_source(name, key)
    own = ((specs.get(key) or {}).get("oracles") or {}).get(name) or {}
    there = own or ((specs.get(var) or {}).get("oracles") or {}).get(src) or {}
    if own.get("partial") or fixture in there.get("undefined_on", ()) or (
            "only_on" in there and fixture not in there["only_on"]):
        return None
    path = refs.golden_path(refs_dir, src, fixture, var)
    if path not in cache:
        cache[path] = refs.read_reference(path, specs.get(var))[0]
    raw = cache[path]
    if raw is None:
        return None
    if "lines" in own:
        raw = refs.lines_of(raw, own["lines"])
    return refs.mode_values(raw, (specs.get(key) or {}).get("compare", "values"))


def times(ours, ref, tol, mode, n, m):
    """[(label, reading)] of the factors that take the reference to `ours`, a count of the network under its name."""
    out = []
    if mode == "values" and n > 1 and _informative(ours):
        for label, count in FACTORS:
            k = count(n, m)
            if k not in (0.0, 1.0) and _same(ours, [k * x for x in ref], tol):
                out.append((f"{label}{TIMES}", [{"scale": label if label in declmod.SIZES else k}]))
    return out


def fits(ours, ref, tol, mode, n, named, m=0, values=()):
    """[(label, reading)] of what `ours` is, `reading` in the form of expect/documented.toml (None
    where it is not a convention). `named`: {name: flat vector or None}; `values`: the names among them that hold the
    established value here, twice which is told as twice the reference and under no tool's name."""
    out = times(ours, ref, tol, mode, n, m)
    plain = mode == "values" and _informative(ours)
    for name, vals in named.items():
        if vals is None:
            continue
        if _same(ours, vals, tol) and ("/" not in name or _informative(ours)):
            out.append((name, [{"same_as": name}]))
        elif plain and name not in values:
            for label, k in FACTORS[:2]:
                k = k(n, m)
                if _same(ours, [k * x for x in vals], tol):
                    out.append((f"{label} times {name}", [{"same_as": f"{k:g} * {name}"}]))
    if mode == "values" and len(ours) > 1 and not _same(ours, ref, tol):
        key = judgemod._sort_key
        if _same(sorted(ours, key=key), sorted(ref, key=key), tol):
            out.append((REORDERED, None))
    return out


def _sentence(text):
    """The first sentence of a manifest reason, on one line."""
    text = " ".join(str(text or "").split())
    end = text.find(". ")
    text = text if end < 0 else text[:end + 1]
    return text if len(text) <= 260 else text[:257] + "..."


def _about(text, fixture):
    """The first sentence of a manifest reason that names the network, else its first."""
    parts = " ".join(str(text or "").split()).split(". ")
    return _sentence(next((p for p in parts if fixture in p), parts[0]).rstrip(".") + ".") if parts[0] else ""


def tool_note(block, meta, fixture=""):
    """What the manifest says of a tool's value on one network (`meta`: its row there, None where it has none): why it
    differs, where it declares that; how it stops or rounds, where it is coarser than the measure asks; else nothing."""
    if meta is None or meta.get("decl") == "differs":
        return _sentence(block.get("reason"))
    if meta.get("decl") == "undefined":
        return _about(block.get("undefined_reason"), fixture)
    return (_sentence(block.get("note")) or meta["coarse"]) if meta.get("coarse") else ""


def options(key, name, specs, by_fn, get, graphs):
    """The options in which the entry behind the output `name` (`oracle/entry`) differs from `key`, sorted into those that show on
    `graphs` and those that do not: (shown, idle), each {option: (there, here)}. An option is idle where setting it back to
    what `key` has leaves the output as it is on every one of the graphs, or setting it alone leaves that of `key`: the answers say nothing of
    it. One for which the manifest has no such entry is counted as shown."""
    src, other = name.split("/", 1)
    a, b = specs[key].get("params") or {}, (specs.get(other) or {}).get("params") or {}
    diff = {k: (b.get(k, "not set"), a.get(k, "not set")) for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)}
    params = {k: specs[k].get("params") or {} for k in by_fn.get(a.get("fn"), ())}

    def like(want):
        return next((k for k, p in params.items() if p == want), None)

    def same(x, y):
        tol = (specs[key].get("tolerance") or {})
        tol = {"rel": max(1e-9, float(tol.get("rel", 0))), "abs": float(tol.get("abs", 0))}
        for fx in graphs:
            u, v = get(f"{src}/{x}", fx), get(f"{src}/{y}", fx)
            if u is None or v is None or not _same(u, v, tol):
                return False
        return bool(graphs)

    idle = {}
    for k in diff if len(diff) > 1 else ():
        back = {o: v for o, v in {**b, k: a.get(k)}.items() if v is not None}
        alone = {o: v for o, v in {**a, k: b.get(k)}.items() if v is not None}
        x, y = like(back), like(alone)
        if x and same(x, other) or y and same(y, key):
            idle[k] = diff[k]
    return {k: v for k, v in diff.items() if k not in idle}, idle


def told_options(shown):
    return "; ".join(f"{k} {there}, here {here}" for k, (there, here) in shown.items())


def kinds_of(g):
    """The kinds of input a graph is of (declined.INPUTS)."""
    return {k for k in declinedmod.INPUTS if k in (g.get("tags") or ())} | {"directed" if g["directed"] else "undirected"} | (
        {"weighted"} if g.get("weighted") else set())


KIND_WORDS = {"directed": "directed", "undirected": "undirected", "weighted": "weighted", "negative_weights": "with negative weights",
              "negative_cycle": "with a negative cycle", "zero_weights": "with weights of zero", "fractional_weights": "with fractional weights",
              "loops": "with loops", "multi_edges": "with parallel edges", "isolates": "with isolated nodes", "disconnected": "in pieces",
              "not_strongly_connected": "not strongly connected", "edgeless": "without edges", "one_node": "of one node"}


def shared_kinds(failing, passing, catalog):
    """The kinds of input that every failing graph is of and no graph on which the measure agreed: [(kind,)], or where no single kind
    does it and two graphs or more fail, the pairs that do; [] where neither does, or where the measure agreed nowhere."""
    fail, right = [kinds_of(catalog[f]) for f in failing], [kinds_of(catalog[f]) for f in passing]
    if not fail or not right:
        return []
    all_ = [k for k in declinedmod.INPUTS if all(k in f for f in fail)]
    one = [(k,) for k in all_ if not any(k in r for r in right)]
    return one or [p for p in itertools.combinations(all_, 2) if len(fail) > 1 and not any(set(p) <= r for r in right)]


def told_kinds(failing, its, catalog):
    """The sentence of shared_kinds for a measure's rows, "" where there is nothing to say."""
    agreed = {i["fixture"] for i in its if i["klass"] == "pass" and i["class"] in ("match", "match_summary", "object_checked", "subspace_checked")}
    got = shared_kinds(sorted(failing), sorted(agreed - set(failing)), catalog)[:3]
    if not got:
        return ""
    words = " or ".join(" and ".join(KIND_WORDS[k] for k in p) for p in got)
    many = "Both graphs" if len(failing) == 2 else f"All {len(failing)} graphs"
    return (f"{'The graph it fails on is' if len(failing) == 1 else many + ' it fails on are'} {words}, and none of the "
            f"{len(agreed - set(failing))} on which it agrees is")


def why(label, key, specs, fit=(), metas=None):
    """What the manifest says of the reading's source: of a tool, tool_note on the networks of the rows `fit`, each with
    its number of rows where there are several; of another entry, the options in which it differs from this one."""
    for head in (EARLY, NOTHING):
        label = label.removeprefix(head)
    name = label.rsplit(" times ", 1)[-1]
    if "/" not in name:
        block, said = (specs[key].get("oracles") or {}).get(name) or {}, {}
        for it in fit:
            note = tool_note(block, (metas or {}).get(f"{it['fixture']}/{key}/{name}"), it["fixture"])
            said[note] = said.get(note, 0) + 1
        said = {k: v for k, v in said.items() if k}
        return next(iter(said)) if len(said) == 1 else "; ".join(f"{v}: {k}" for k, v in said.items())
    return told_options(options(key, name, specs, {}, None, ())[0])


def explain(items, b, refs_dir):
    """{row id: [(label, reading)]} of the failing value rows of a run (`items`: verify._row_items)."""
    rows = [it for it in items if not it["canary"] and it["outcome"] in VALUE_OUTCOMES
            and it.get("special") in (None, "partial") and it.get("ours_full") and it.get("ref_full") is not None
            and it.get("fixture") in b.catalog]
    if not rows:
        return {}, {}
    specs = {k: s for _a, k, s in refs.load_manifest(refs_dir)}
    specs.update({k: s for _a, k, s in b.manifest})
    by_fn = {}
    for k, s in specs.items():
        fn = (s.get("params") or {}).get("fn")
        if fn:
            by_fn.setdefault(fn, []).append(k)
    tols = {r["id"]: r["tol"] for r in b.spec["rows"]}
    wrong = {it["id"] for it in items if not it["canary"] and it["outcome"] in VALUE_OUTCOMES}
    cache, named, out = {}, {}, {}
    for it in rows:
        key, fx = it["entry"], it["fixture"]
        if b.meta.get(it["id"], {}).get("summary") is not None or b.meta.get(it["id"], {}).get("object") \
                or (b.meta.get(it["id"], {}).get("estimate") or {}).get("draws"):
            continue            # an estimate that failed the noise of its own draws lies within the entry's wider tolerance of anything near
        if (key, fx) not in named:
            named[key, fx] = {x: output(refs_dir, x, key, fx, specs, cache) for x in names_for(key, specs, by_fn)}
        g, mode = b.catalog[fx], b.meta[it["id"]].get("mode", "values")
        size = g["n"], g.get("m", 0)
        whose = [o for o in specs[key].get("oracles") or {} if holds_the_value(b.meta.get(f"{fx}/{key}/{o}"))]
        if it.get("special") == "partial":       # a published table: what it holds, and no more, says what the value is
            kept = published(it["ref_full"], it["ours_full"])
            out[it["id"]] = times(*kept, tols[it["id"]], mode, *size) if kept else []
            continue
        got = fits(it["ours_full"], it["ref_full"], tols[it["id"]], mode, size[0], named[key, fx], size[1], whose)
        if it["oracle"] not in whose:
            # the source departs from the established value here, so what a convention makes of the value is seen against that
            for o in sorted(whose, key=lambda o: o != "definition")[:1]:
                if named[key, fx].get(o) is not None:
                    got += [x for x in times(it["ours_full"], named[key, fx][o], tols[f"{fx}/{key}/{o}"], mode, *size) if x not in got]
        # no reading by a source against which the same answer is wrong: a row's own bound (of declared draws) can be narrower
        out[it["id"]] = [(label, r) for label, r in got if f"{fx}/{key}/{label}" not in wrong] or as_a_tool(it, specs[key], b.meta, tols)
    return shown_only(out, rows, specs, by_fn, lambda name, fx: output(refs_dir, name, name.split("/", 1)[1], fx, specs, cache)), specs


def shown_only(found, rows, specs, by_fn, get):
    """The readings by another entry of the same function, each with only the options that the answers show: where one of its options
    makes no difference on any graph of the rows it fits (options), the reading is the name of the options that do, and nothing to
    declare, unless an entry with those options alone fits the same rows, which then stands for it."""
    fit = {}
    for it in rows:
        for label, r in found.get(it["id"], ()):
            name = label.rsplit(" times ", 1)[-1]
            if r and "/" in name and name not in (specs[it["entry"]].get("oracles") or {}):
                fit.setdefault((it["entry"], label), []).append(it)
    for (key, label), its in fit.items():
        name = label.rsplit(" times ", 1)[-1]
        shown, idle = options(key, name, specs, by_fn, get, sorted({i["fixture"] for i in its}))
        if not idle:
            continue
        a = specs[key].get("params") or {}
        want = {o: v for o, v in {**a, **{k: None if there == "not set" else there for k, (there, _h) in shown.items()}}.items() if v is not None}
        alone = next((k for k in by_fn.get(a.get("fn"), ()) if (specs[k].get("params") or {}) == want), None)
        instead = label.replace(name, f"{name.split('/', 1)[0]}/{alone}") if alone and shown else None
        for it in its:
            here = found[it["id"]]
            there = instead and any(x == instead for x, _r in here)
            found[it["id"]] = [x for x in here if x[0] != label] + ([] if there or not shown else [(OPTIONS + told_options(shown), None)])
    return found


def published(ref, *vectors):
    """`vectors` and `ref` at the entries that a partial table holds, or None where they do not line up or it holds none."""
    at = [i for i, x in enumerate(ref) if x == x]
    if not at or any(v is None or len(v) != len(ref) for v in vectors):
        return None
    return *([v[i] for i in at] for v in vectors), [ref[i] for i in at]


def holds_the_value(meta):
    """Whether a source holds the established value on a row, by its meta: it documents no difference, no bound and no part."""
    if not meta:
        return False
    return meta["value_side"] if "value_side" in meta else meta.get("decl") is None and meta.get("special") is None


def as_a_tool(it, spec, metas, tols):
    """[(label, None)] of a value that no reading fits and that a tool of the entry has a documented reason for: it lies
    within the wider tolerance of a tool that stops early or rounds, or it is none where the tool gives none. A name for
    the reader, and nothing to declare."""
    out, ours, ref = [], it["ours_full"], it["ref_full"]
    none = all(v != v for v in ours) and any(v == v for v in ref)
    for name in spec.get("oracles") or {}:
        rid = f"{it['fixture']}/{it['entry']}/{name}"
        meta = metas.get(rid)
        if name == it["oracle"] or meta is None:
            continue
        if none and meta.get("decl") == "undefined":
            out.append((NOTHING + name, None))
        elif meta.get("coarse") and rid in tols and _same(ours, ref, tols[rid]):
            out.append((EARLY + name, None))
    return out


def choose(rows, found):
    """[(label, rows it fits)] that explain a measure's failing rows, the widest first: each next one
    is the reading that fits the most of the rows still unexplained. A factor seen only on single
    numbers of fewer than three graphs is left out: any two numbers have a ratio."""
    left, out = list(rows), []
    while left:
        by = {}
        for it in left:
            for label, _r in found.get(it["id"], ()):
                by.setdefault(label, []).append(it)
        for label in [x for x, its in by.items() if " times " in x and len({i["fixture"] for i in its}) < 3
                      and all(len(i["ours_full"]) < 3 for i in its)]:
            del by[label]
        if not by:
            break
        label = max(by, key=lambda x: len(by[x]))
        out.append((label, by[label]))
        have = {i["id"] for i in by[label]}
        left = [it for it in left if it["id"] not in have]
    return out, left


def _size(it, catalog):
    g = catalog.get(it["fixture"]) or {}
    return (g.get("n", 0) + g.get("m", 0), it["fixture"], it["oracle"])


def _example(its, catalog):
    """The row that shows a wrong answer best: on the smallest graph, but one against a source that differs in a documented way, whose
    line names a form in the place of the two numbers, only where there is no other."""
    return min(its, key=lambda i: ("declared difference" in (i["detail"] or ""), _size(i, catalog)))


def _place(it):
    """The graph, the source and the first index where the two values differ."""
    if it["outcome"] == "mismatch.permuted":
        i, x, y = next((i, x, y) for i, (x, y) in enumerate(zip(it["ours_full"], it["ref_full"]))
                       if not judgemod._eq(x, y, judgemod.DEFAULT_TOL))
        return f"{it['fixture']} against {it['oracle']} (first at index {i}: {x!r} against {y!r})"
    return f"{it['fixture']} against {it['oracle']}" + (f" ({it['detail']})" if it["detail"] else "")


def _lists(vals):
    """emit.unflatten, or None where the vector says it holds lists and breaks off within one."""
    rows = emitmod.unflatten(vals)
    kinds = {isinstance(r, tuple) for r in rows}
    return None if len(kinds) == 2 or kinds == {False} and list(vals[:1]) == [float("-inf")] else rows


def _shape(vals, n=None):
    """What a flat vector is, in the words of an author: `3 numbers`, `1 list of 3 numbers`, `3 lists of 1 to 4 numbers`."""
    rows = _lists(vals)
    if rows is None:
        return "lists of which one breaks off before its length"
    if not any(isinstance(r, tuple) for r in rows) and list(vals[:1]) != [float("-inf")]:
        return _count(len(vals), "number") + (", one per node" if n is not None and len(vals) == n and n > 1 else "")
    if not rows:
        return "an empty list of lists"
    sizes = sorted({len(r) for r in rows})
    return f"{_count(len(rows), 'list')} of {sizes[0]}" + (f" to {sizes[-1]}" if len(sizes) > 1 else "") + " number" + ("" if sizes == [1] else "s")


def _written(vals):
    """The beginning of a flat vector as its author would return it from the adapter."""
    show = lambda xs: ", ".join(cells.format_cell(x) if x == x else "None" if cells.is_na(x) else "nan" for x in xs[:3]) + (", ..." if len(xs) > 3 else "")
    rows = _lists(vals)
    if rows and all(isinstance(r, tuple) for r in rows):
        return "[" + ", ".join(f"[{show(r)}]" for r in rows[:3]) + (", ..." if len(rows) > 3 else "") + "]"
    return f"[{show(vals)}]"


def told_shape(ours, ref, n=None):
    """What a mismatch of shape is: the shape that was expected and the one that was given, and the same numbers written so."""
    want, have = _shape(ref, n), _shape(ours, n)
    if want == have and all(v and isinstance(v[0], tuple) for v in (_lists(ref), _lists(ours))):         # lists of other lengths, one by one
        want, have = (f"lists of {', '.join(str(len(r)) for r in emitmod.unflatten(v)[:8])} numbers" for v in (ref, ours))
    if "list" in want and "list" not in have:
        have += " (a list of one number is read as the number, so [[a], [b]] is [a, b])"
    return f"the reference is {want}, and you returned {have}: return the form {_written(ref)}, not {_written(ours)}"


def _count(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def declarable(it, label, found, spec):
    """(label, reading, known) to offer an author for a row that `label` explains: a reading that the manifest knows for the
    measure where one fits the row, since only such a one is counted as tested (verify.listed_reading), else `label` itself."""
    from runner import verify               # verify imports this module
    fit = [(x, r) for x, r in found[it["id"]] if r]
    for x, r in fit:
        if all(verify.listed_reading(f, spec) for f in r):
            return x, r, True
    return label, dict(fit)[label], False


# What follows for a pass, said where a reading is found and before anybody declares it (verify.not_a_pass).
KNOWN = "declare it or change it: declared, such rows may be at most a tenth of those held to a value in a run that passes"


def not_known(label):
    """The same of a reading that no source of the measure documents, with the short way out."""
    k = label[:-len(TIMES)] if label.endswith(TIMES) else label.split(" times ")[0] if " times " in label else None
    way = f"multiply your value by {declmod.INVERSE[k]}" if k in declmod.INVERSE else "return what the measure asks for"
    return f"no source of the measure documents that, so no run with it declared passes; the short way is to convert it in the adapter: {way}"


NAMED = 8              # measures that the first line names before it counts the rest


def _names(keys, words=None):
    keys = sorted(keys)
    return ", ".join(k + (f": {words[k]}" if words else "") for k in keys[:NAMED]) + (
        f" and {len(keys) - NAMED} more" if len(keys) > NAMED else "")


def first_line(by, wrong, halted, meta):
    """The measures of a run (`by`: {measure: its rows}) in one line. Judged is a measure with a wrong row, or with at least
    one row on which a value was held: it agrees with the established answer, or fits a reading that the runner tested
    (verify.row_group). A measure that the candidate declined on every input, and one whose every row holds less than a value
    (a bound, an estimate, no reference, one source), are no such measures: each kind has its number and its names."""
    from runner import verify               # verify imports this module
    held, declined, loose = set(wrong), set(), {}
    for key, its in by.items():
        groups = {}
        for it in its:
            if it["klass"] == "pass":
                group, why = (it["group"], it["reason"]) if "group" in it else verify.row_group(
                    it["class"], meta.get(it.get("id")) or {}, it["detail"] or "")
                groups.setdefault(why if group in ("not_judged", "manifest", "in_part", "estimate") else group, group)
        if key in wrong or groups.keys() & {"agreed", "summary", "own_tested"} or groups.get("tested") == "manifest":
            held.add(key)
        elif groups and set(groups) == {"declined"}:
            declined.add(key)
        elif key not in halted:
            loose[key] = " and ".join(sorted(WHY_LOOSE.get(w, w.replace("_", " ")) for w in groups))
    return (f"{_count(len(held), 'measure')} judged, each with at least one row held to a value: {len(held - set(wrong))} with no wrong row, "
            f"{len(wrong)} with wrong rows. {len(declined)} not judged because the library declines every input"
            + (f" ({_names(declined)})" if declined else "")
            + f"; {len(loose)} with no row held to a value" + (f" ({_names(loose, loose)})" if loose else "")
            + f"; {len(halted)} with rows that gave no answer or one where the library declines")


WHY_LOOSE = {"only_on": "the source is compared on other networks", "undefined": "declared without a value there", "unpinned": "no reference and no pin",
             "untested": "the source departs there, and the manifest states no form that your value could be tested against",
             "pending": "the source differs there, and why is not settled", "window": "inside a stated window", "partial": "the source holds a part",
             "one_source": "one source", "one_source_differs": "one source", "one_sided": "a bound on one side",
             "bounded": "a bound on both sides", "tool_draws": "an estimate", "own_draws": "an estimate", "no_exact_side": "an estimate",
             "match_constant": "a constant", "vacuous": "nothing to compare", "size_limited": "not run at that size",
             "not_computed": "not computed there", "outside_domain": "outside the domain", "cannot_tell": "a tolerance as wide as the values",
             "cannot_fail": "no answer could fail", "pinned": "held by its pin alone", "direction": "a direction alone", "property": "a property alone", "coarse": "a rounded reference"}


def screen(items, b, refs_dir):
    """(lines, declarations) of a run by measure. `declarations`: per measure with a reading that fits some of its failing rows
    {"measure", "failing": its failing rows, "forms": {label: {"reading", "known": the manifest knows it, "rows": how many it fits}}}."""
    from runner import verify               # verify imports this module
    main = [it for it in items if not it["canary"] and it.get("entry")]
    meta = b.meta if b is not None else {}
    found, specs = explain(items, b, refs_dir)
    by = {}
    for it in main:
        by.setdefault(it["entry"], []).append(it)
    wrong, stopped, broken, unpinned, lines, declare = {}, {}, [], 0, [], {}
    for key, its in by.items():
        for it in its:
            if it["class"] == "unpinned":       # not judged; under the gate a failure
                unpinned += 1
            elif it["klass"] == "pass" or it["outcome"] == "check_failed":
                continue
            elif it["outcome"] == "answered_where_declined":
                broken.append(it)
            elif it["outcome"].startswith("blocked:") or it["outcome"] == "missing":
                stopped.setdefault((it["outcome"], it["detail"]), []).append(it)
            else:
                wrong.setdefault(key, []).append(it)
    halted = {it["entry"] for its in stopped.values() for it in its} | {it["entry"] for it in broken}
    own = {it["entry"] for it in main if it.get("area") == refs.OVERLAY_AREA}
    lines.append(first_line({k: its for k, its in by.items() if k not in own}, set(wrong) - own, halted - own, meta))
    if own:
        its = [it for k in own for it in by[k]]
        free = sum(it["klass"] == "pass" and it["class"] not in ("match", "match_summary") for it in its)
        lines.append(f"OWN OVERLAY: {_count(len(its), 'row')} of {', '.join(sorted(own))}, held to a tool's output "
                     "that the candidate chose: no agreement with an established answer, and counted apart"
                     + (f"; {free} of them {'is' if free == 1 else 'are'} not held to it by value" if free else ""))
    if broken:
        lines.append(f"ANSWERED WHERE DECLINED: {_count(len(broken), 'row')} of {', '.join(sorted({i['entry'] for i in broken}))}: "
                     "expect/declined.toml promises a refusal there; refuse, or drop the entry")
    for (outcome, detail), its in sorted(stopped.items(), key=lambda x: -len(x[1]))[:8]:
        keys = sorted({i["entry"] for i in its})
        lines.append(f"NO ANSWER {outcome}: {_count(len(its), 'row')} of "
                     + (", ".join(keys) if len(keys) <= 4 else _count(len(keys), "measure"))
                     + (f": {detail}" if detail else ""))
    if len(stopped) > 8:
        lines.append(f"NO ANSWER for {len(stopped) - 8} more reasons (rows.jsonl)")
    order = sorted(wrong, key=lambda k: (-len(wrong[k]) / len(by[k]), k))
    for key in order[:SCREEN_MEASURES]:
        its = wrong[key]
        graphs = {i["fixture"] for i in its}
        head = (f"WRONG {key}: {len(its)} of {_count(len(by[key]), 'row')}, on {len(graphs)} of "
                f"{_count(len({i['fixture'] for i in by[key]}), 'graph')}")
        chosen, left = choose(its, found)
        chosen, left = chosen[:3], left + [i for _l, f in chosen[3:] for i in f]
        said = [x for x in (told_kinds(graphs, by[key], b.catalog),) if x]
        for label, fit in chosen:
            text = "all" if len(fit) == len(its) else f"{len(fit)}"
            if label == REORDERED:
                it = min(fit, key=lambda i: _size(i, b.catalog))
                said.append(f"{text} hold {label}: a numbering or a swap, not a convention; the smallest is "
                            + _place(it))
                continue
            if label.startswith(OPTIONS):
                said.append(f"{text} equal {label}")
                continue
            note = why(label, key, specs, fit, meta)
            if label.startswith(NOTHING):
                said.append(f"{text} {'give' if len(fit) != 1 or text == 'all' else 'gives'} no value where there is one, as "
                            f"{label.removeprefix(NOTHING)} does" + (f" ({note})" if note else ""))
                continue
            if label.startswith(EARLY):
                said.append(f"{text} within the tolerance that {label.removeprefix(EARLY)} is given and not the measure's: stopped "
                            f"early or rounded, as it is" + (f" ({note})" if note else "") + "; go on to the measure's own")
                continue
            offered = []
            for it in fit:
                shown, reading, known = declarable(it, label, found, specs[key])
                offered.append(known and shown)
                take = declare.setdefault(key, {"measure": key, "failing": len(its), "forms": {}})["forms"].setdefault(
                    shown, {"reading": reading, "known": known, "rows": 0})
                take["rows"] += 1
            said.append(f"{text} equal {label}" + (f" ({note})" if note else "")
                        + (f"; {KNOWN}" if all(offered) else "" if any(offered) else f"; {not_known(label)}"))
            for name in dict.fromkeys(x for x in offered if x and x != label):
                note = why(name, key, specs, [it for it, x in zip(fit, offered) if x == name], meta)
                said.append(f"{offered.count(name)} of them equal {name} too, a reading the manifest knows for this measure"
                            + (f" ({note})" if note else ""))
            if any(offered) and not all(offered):
                said.append(f"Of the other {offered.count(False)}: {not_known(label)}")
        if left:
            said.append((f"{len(left)} fit no reading tried, so no convention explains this measure: a fault, or a "
                         "fault on top of one" if chosen else "No reading tried fits") + "; the smallest is "
                        + _place(_example(left, b.catalog)))
        lines.append(head + ". " + ". ".join(x[0].upper() + x[1:] for x in said))
    if len(order) > SCREEN_MEASURES:
        lines.append(f"WRONG rows in {len(order) - SCREEN_MEASURES} more measures (rows.jsonl)")
    declined = {}
    for it in items:
        if not it["canary"] and it["class"] == "declined":
            declined.setdefault(it["declined"], []).append(it)
    for said_why, its in sorted(declined.items()):
        lines.append(f"DECLINED: {_count(len(its), 'row')} of {', '.join(sorted({i['entry'] for i in its}))}, as "
                     f"expect/declined.toml says ({said_why})")
    limited, ran = [it for it in main if it["class"] == "size_limited" and it.get("group") == "declined"], set()
    if limited:
        ran = {it["entry"] for it in main if (meta.get(it["id"]) or {}).get("sized") and it["class"] != verify.SIZE_LIMITED}
        never = sorted({it["entry"] for it in limited} - ran)
        lines.append(f"LEFT OUT BY THE LIBRARY'S OWN LIMIT: {_count(len(limited), 'row')} on {len({it['fixture'] for it in limited})} large networks "
                     "(entries.toml [sized]), counted as declined: nothing is said of its answers there"
                     + (f"; of {_names(never)} no large network was asked" if never else ""))
    for cls, head, what in (
            ("valid_only", "VALID ONLY", "whose answer has the property asked for, as one that takes no work has too, and is "
             "not shown to be better: not counted as agreed"),
            ("one_sided", "BOUND ONLY", "held to a limit on one side: the value is not past it, and how far it lies on the other "
             "side is not judged, so it is not counted as agreed"),
            ("undecided", "UNDECIDED", "where the runner's own check stopped before it could tell: neither right nor wrong"),
            ("check_failed", "CHECK FAILED", "on which the runner's own check broke: an error of the runner, which fails the "
             "run and says nothing of your library")):
        its = [it for it in main if it["class"] == cls]
        if its:
            lines.append(f"{head}: {_count(len(its), 'row')} of {', '.join(sorted({i['entry'] for i in its}))}, {what} "
                         "(why, per row, in rows.jsonl)")
    alone = [it for it in main if it["class"] in ("one_source", "one_source_differs")]
    if alone:
        off = [it for it in alone if it["class"] == "one_source_differs"]
        keys = sorted({i["entry"] for i in off})
        lines.append(f"ONE SOURCE: {_count(len(alone), 'row')} where no two sources agree on a value, so none is established and "
                     f"none is judged; yours differs on {len(off)}"
                     + (f", of {', '.join(keys[:SCREEN_MEASURES])}" + (f" and {len(keys) - SCREEN_MEASURES} more" if len(keys) > SCREEN_MEASURES else "")
                        if off else "") + (": look at them yourself (rows.jsonl)" if off else ""))
    number = {c for c, s in getattr(b, "states", {}).items() if s == verify.NUMBER_NO_VALUE}
    if number:
        by_key = {}
        for fx, key in sorted(number):
            by_key.setdefault(key, []).append(fx)
        it = min((it for it in main if (it["fixture"], it["entry"]) in number and meta[it["id"]].get("why") == "undefined"),
                 key=lambda it: (it["oracle"] != "definition", it["id"]))
        lines.append(f"A NUMBER WHERE THERE IS NO VALUE: {_count(len(number), 'cell')} of " + ", ".join(
            f"{k} ({_names(v)})" for k, v in list(by_key.items())[:SCREEN_MEASURES])
            + (f" and {len(by_key) - SCREEN_MEASURES} more" if len(by_key) > SCREEN_MEASURES else "")
            + ": the sources declare no value there, and you returned a number, which is neither right nor wrong; "
            f"what {it['oracle']} says of {it['entry']}: {meta[it['id']].get('decl_reason') or 'the manifest gives no reason'}")
    left = {}
    for it in main:
        if it["klass"] == "pass" and it.get("id") in meta:
            group, reason = verify.row_group(it["class"], meta[it["id"]], it["detail"])
            if group == verify.NO_SOURCE or it["class"] == "unpinned":
                left.setdefault(group == verify.NO_SOURCE, {}).setdefault(reason, []).append(it)
    words = lambda d: "; ".join(f"{len(v)} {k}: {WHY_LOOSE.get(k, k)}" for k, v in sorted(d.items()))
    if left.get(True):
        lines.append(f"NO SOURCE THERE: {_count(sum(map(len, left[True].values())), 'row')} whose source has no value on that network, so nothing stands beside "
                     f"your answer and the row is in no count ({words(left[True])})")
    if unpinned:
        lines.append(f"NOT JUDGED: {_count(sum(map(len, left.get(False, {}).values())), 'row')} beside a source that gives nothing to hold your value to"
                     + (f" ({words(left[False])})" if left.get(False) else "") + f": neither right nor wrong. These and the rows without a source are {unpinned} "
                     "without a pin: --pin records the candidate's own value, which later runs hold it to; the gate asks for it")
    return lines, list(declare.values())


def _toml(v):
    return repr(v) if isinstance(v, (int, float)) else '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def write_declarations(path, declare):
    """The readings found, an entry of expect/documented.toml per measure for the author to choose from. The
    reason is the author's to write: a reading says what the value equals, not that it is meant."""
    with open(path, "w") as f:
        f.write("# Readings that fit failing rows of this run. Nothing here is declared: copy an entry to expect/documented.toml only\n"
                "# where your library means this convention, and say why. An entry without `fixture` and `oracle` holds for the measure on\n"
                "# every network: each row that is not the reference has to equal one form of its `reading`, on every run.\n"
                "# What follows for a pass: a row that equals a form which the manifest knows for the measure counts as own_tested, and a\n"
                "# run passes with at most a tenth of the rows held to a value so. A row that only another form fits counts as\n"
                "# own_unlisted, and no run with such a row passes, whatever is written here: the short way is to convert in the adapter.\n")
        for d in declare:
            forms = sorted(d["forms"].items(), key=lambda x: (not x[1]["known"], -x[1]["rows"]))
            left = d["failing"] - sum(x["rows"] for _l, x in forms)
            f.write(f'\n[[documented]]                     # {d["failing"]} rows of {d["measure"]} failed'
                    + (f", and {left} of them fit none of this: they stay wrong" if left else "") + "\n"
                    + "".join(f'# {x["rows"]:>5} equal {label}' + (", which the manifest knows for this measure" if x["known"] else
                              ": the manifest does not know it, so no run with it passes") + "\n" for label, x in forms)
                    + f'measure = {_toml(d["measure"])}\nreason = ""\nreading = ['
                    + ", ".join(f"{{{k} = {_toml(v)}}}" for _l, x in forms for form in x["reading"] for k, v in form.items()) + "]\n")


def report(items, b, refs_dir, out_dir):
    """The lines of the first screen; writes OUT/readings.toml where a reading was found."""
    lines, declare = screen(items, b, refs_dir)
    path = os.path.join(out_dir, "readings.toml")
    if declare:
        write_declarations(path, declare)
        lines.append(f"readings that fit failing rows, with what declaring one means for a pass: {path}")
    elif os.path.exists(path):
        os.remove(path)
    return lines
