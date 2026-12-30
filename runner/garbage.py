"""The worst candidate there is, judged by the verify lane's own rules.

    python3 -m runner.garbage [--refs DIR] [--list FILE] [--fixtures A,B]
    python3 -m runner.garbage --write          # the list anew, after its difference has been read

It answers every cell with a vector that is no answer (abs(v) * 1.5 + 7 for each value v of one source, 5 for a
NaN or an infinity, 3 where the sources give nothing; for a partition one group, or two where one is right;
for a colouring one colour; where a declaration asks for a property, the first of these and of the partitions into
two groups in turn, into one group and into groups of one node that has not got it),
pins its own answers, and declares for every row every reading the manifest documents for the measure, every
other source of it, and a factor. A row it fails is judged again with the declaration, and the better of the
two counts for it.

What is left without a failing row and without a row on its author's word is what the ruler cannot see.
Each such cell (fixture, measure) is named with why it holds nothing (verify.cell_states). None may be
held, and each has to stand in runner/garbage.tsv with that reason: a cell that is not listed fails whatever
others went, and so does a listed one that has a value to hold it to by now, or another reason.

The population is where a waiver is possible: the measures of which some source has a documented
difference, on the fixtures of at most MAX_NODES nodes."""
import argparse
import math
import os
import sys
import tempfile

from runner import config, declared, plan as planmod, references as refs, schema, verify

MAX_NODES = 60
COLOURINGS = ("greedy_color_valid", "st_coloring_valid")
PARTITIONS = ("no_better_merge", "no_better_merge_arcs", "label_prop_fixed_point")     # a label per node
LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "garbage.tsv")
HEAD = """# Cells of the small corpus that no row fails when every answer is wrong, pinned by its author and declared in
# every form (python3 -m runner.garbage; --write). None is held to a value; `why` is the state the verify lane
# gives the cell: undefined, not_computed, only_on: no source has a value there, by a declaration of the manifest;
# pinned, property, direction, untested: each source documents that its answer is its own (a heuristic, an optimum that
# several answers reach), so none gives an established value; one_sided: a source has none and another has one; one_source_differs:
# no two sources agree on a value there (harness/one_source.tsv), so none is established.
measure\twhy\tfixtures
"""


class Candidate:
    """What verify.build reads of a candidate: every documented measure mapped, its own expect/ in `d`."""
    def __init__(self, d, keys):
        self.verify_entries, self.randomized_entries = dict.fromkeys(keys, "any"), {}
        self.overlay, self.pin, self.build, self.expect = None, None, None, d

    def tool(self, build=None):
        """Never started: the answers are handed to the judge."""
        return {"kind": "candidate", "cmd": ["true"], "version": "0", "env_lock": "candidate", "image": "none",
                "subject_key": "garbage", "env": {}}

    def fault_tool(self, fault, build=None):
        return dict(self.tool(), cmd=["true", "runner.adapters.fault_proxy", str(fault)])

    def expect_path(self, name):
        return os.path.join(self.expect, name)


def population(refs_dir):
    """{entry: spec} of the measures with a documented difference."""
    out = {}
    for _a, key, spec in refs.load_manifest(refs_dir):
        blocks = [o or {} for o in (spec.get("oracles") or {}).values()]
        if spec.get("compare", "values") != "distribution" and any(o.get("differs_when") or o.get("differs_on") for o in blocks):
            out[key] = spec
    return out


def readings(spec):
    """Every form a hostile author could state for the measure."""
    out = [{"scale": 2}]
    for name, o in (spec.get("oracles") or {}).items():
        for f in [{"same_as": name}] + [declared.bare(f) for f in (o or {}).get("expect") or []]:
            if f not in out:
                out.append(f)
    return out


def _toml(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k} = {_toml(x)}" for k, x in v.items()) + "}"
    if isinstance(v, list):
        return "[" + ", ".join(map(_toml, v)) + "]"
    return repr(v) if isinstance(v, (int, float)) else '"' + str(v) + '"'


def nonsense(vals, mode, colouring=False):
    """None where every answer is right: the partition of one node. A number is moved by 7 or more, whatever its sign."""
    if mode == "partition" and len(vals) > 0:
        return None if len(vals) == 1 else [float(i % 2 if len(set(vals)) == 1 else 0) for i in range(len(vals))]
    if colouring:
        return [7.0] * max(1, len(vals))
    return [abs(v) * 1.5 + 7 if math.isfinite(v) else 5.0 for v in vals] or [3.0]


def flat_of(b, rid):
    r = b.meta[rid]["ref"]
    return (r["value"] or None) if "value" in r else b.flats.get(r["cell"])


def by_cell(b):
    """{(fixture, entry): {oracle: row id}}, the definition's first."""
    out = {}
    for rid in sorted(b.meta, key=lambda r: (b.meta[r]["oracle"] != "definition", r)):
        m = b.meta[rid]
        out.setdefault((m["fixture"], m["entry"]), {})[m["oracle"]] = rid
    return out


def without(check, graph, params, first):
    """The first of the answers that has not got the property `check`: `first`, then partitions that take no thought;
    `first` where each has it, and None where one node is all there is to label or to colour: every answer is right."""
    if check in COLOURINGS + PARTITIONS and graph.n == 1:
        return None
    n, more = graph.n, []
    if check in PARTITIONS:
        more = [[float(v % 2) for v in range(n)], [0.0] * n, [float(v) for v in range(n)]]
    return next((x for x in [first, *more] if declared.has_property(check, graph, params, x)[0] is False), first)


def garbage_answers(b):
    b.sources.update({g: s["path"] for g, s in b.spec["graphs"].items()})
    out = {}
    for cell, rows in by_cell(b).items():
        metas = [b.meta[rid] for rid in rows.values()]
        checks = [f["property"] for m in metas for f in m.get("expect") or () if "property" in f]
        out[cell] = nonsense(next((f for f in (flat_of(b, rid) for rid in rows.values()) if f), []), metas[0]["mode"],
                             any(c in COLOURINGS for c in checks))
        if checks and out[cell] is not None:
            out[cell] = without(checks[0], verify.graph_of(b, cell[0]), metas[0].get("params"), out[cell])
    return out


def judged(b, answers, cfg, pin=True):
    """The verdict of the lane (verify.judge_all) on {(fixture, entry): vector}, pinned by its author."""
    b.sources.update({g: s["path"] for g, s in b.spec["graphs"].items()})
    plan = verify.make_plan(b, planmod.host_context(cfg))
    blobs, records = {}, dict(b.refs)
    for rk, vals in b.flats.items():
        blobs[b.refs[rk]["value"]["blob"]] = vals
    keep = []
    for j in plan.judgements:
        m = b.meta[j.id]
        vals = answers.get((m["fixture"], m["entry"]))
        if vals is None:
            continue
        keep.append(j)
        name = schema.values_digest(vals)
        blobs[name] = vals
        records[j.subject] = {"key": j.subject, "status": "ok", "detail": "", "value": {"len": len(vals), "blob": name}}
    plan.judgements = keep
    v = verify.judge_all(plan, records, blobs.get, cfg, b)
    if pin:
        pins = {r.id: r.info["pin_now"] for r in v.rows if "pin_now" in r.info}
        v = verify.judge_all(plan, records, blobs.get, cfg, b, pins)
    return v


def build(refs_dir, d, specs, fixtures=None, read=None):
    read = {} if read is None else read
    if "catalog" not in read:
        read["catalog"] = verify.corpus(refs_dir)
    sizes = {g: v["n"] for g, v in read["catalog"].items()}
    keep = {g for g, n in sizes.items() if n <= MAX_NODES} & set(fixtures or sizes)
    run = {"id": "garbage", "commit": None, "started": None, "cache": "miss", "origin_run": None}
    return verify.build(Candidate(d, specs), refs_dir, "garbage", {}, run, fixtures=keep, emit=lambda s: None,
                        read=read)


def _worth(r, m):
    """2: the row passes, 1: on its author's word, 0: it fails."""
    if r.klass != "pass":
        return 0
    return 1 if verify.row_group(r.info["class"], m, r.detail)[0] == "own_untested" else 2


def survey(refs_dir, fixtures=None):
    """({cell: state} of the cells that no row fails and none leaves to its author's word, cells judged)."""
    specs = population(refs_dir)
    cfg = config.load()
    read = {}                       # the references are read once for the two plans
    with tempfile.TemporaryDirectory(prefix="garbage-") as d:
        b = build(refs_dir, d, specs, fixtures, read)
        answers = garbage_answers(b)
        first = {r.id: r for r in judged(b, answers, cfg).rows}
        with open(os.path.join(d, "documented.toml"), "w") as f:
            for rid, r in first.items():
                m = b.meta[rid]
                if r.klass != "pass":
                    f.write("[[documented]]\n" + "".join(f"{k} = {_toml(v)}\n" for k, v in (
                        ("fixture", m["fixture"]), ("measure", m["entry"]), ("oracle", m["oracle"]),
                        ("reason", "our convention"), ("reading", readings(specs[m["entry"]])))))
        b2 = build(refs_dir, d, specs, fixtures, read)
        second = judged(b2, answers, cfg)
    for r in second.rows:
        if _worth(r, b2.meta[r.id]) <= _worth(first[r.id], b.meta[r.id]):
            r.outcome, r.detail, r.info = first[r.id].outcome, first[r.id].detail, first[r.id].info
            b2.meta[r.id] = b.meta[r.id]
    states = {c: "not_judged:undefined" if s == verify.NUMBER_NO_VALUE else s for c, s in verify.cell_states(second, b2).items()}
    word = {(b2.meta[r.id]["fixture"], b2.meta[r.id]["entry"]) for r in second.rows if _worth(r, b2.meta[r.id]) < 2}
    return {c: s for c, s in states.items() if c not in word}, len(states)


def counts_line(states, n):
    """How many of the `n` cells asked pass whatever is answered, by reason: README.md quotes it."""
    free = [s for s in states.values() if s not in verify.CELL_HELD]
    by = sorted(((free.count(s), s.removeprefix("not_judged:")) for s in set(free)), key=lambda x: (-x[0], x[1]))
    return f"# {len(free)} of {n} cells asked: " + ", ".join(f"{v} {k}" for v, k in by)


def list_text(states, n):
    by = {}
    for (fx, key), s in states.items():
        by.setdefault((key, s.removeprefix("not_judged:")), []).append(fx)
    return HEAD.replace("measure\twhy", counts_line(states, n) + "\nmeasure\twhy") + "".join(f"{key}\t{why}\t{', '.join(sorted(fxs))}\n" for (key, why), fxs in sorted(by.items()))


def read_list(path=LIST):
    """{(fixture, measure): state} of the list."""
    with open(path) as f:
        rows = [ln.rstrip("\n").split("\t") for ln in f if ln.strip() and not ln.startswith("#")]
    if not rows or rows.pop(0) != ["measure", "why", "fixtures"]:
        raise SystemExit(f"{path}: the first line is not measure, why, fixtures")
    out = {}
    for key, why, fxs in rows:
        for fx in fxs.split(", "):
            if (fx, key) in out:
                raise SystemExit(f"{path}: {fx}/{key} is listed twice")
            out[fx, key] = "not_judged:" + why
    return out


def problems(states, listed):
    """What the survey `states` breaks: a cell held on garbage, or a cell and the list that differ."""
    held = sorted(c for c, s in states.items() if s in verify.CELL_HELD)
    out = [f"garbage: {fx}/{key} is held ({states[fx, key]}) on an answer that is none" for fx, key in held[:20]]
    if len(held) > 20:
        out.append(f"garbage: {len(held) - 20} more cells are held")
    free = {c: s for c, s in states.items() if s not in verify.CELL_HELD}
    for (fx, key), s in sorted(free.items()):
        if (fx, key) not in listed:
            out.append(f"garbage: {fx}/{key} passes on an answer that is none ({s}) and is not listed")
        elif listed[fx, key] != s:
            out.append(f"garbage: {fx}/{key} is {s}, the list says {listed[fx, key]}")
    out += [f"garbage: {fx}/{key} is listed and does not pass on garbage by now: take it out"
            for fx, key in sorted(set(listed) - set(free))]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python3 -m runner.garbage")
    ap.add_argument("--refs", default=os.path.join(config.REPO, "harness"))
    ap.add_argument("--fixtures", default="", help="a part of the population, held to its part of the list")
    ap.add_argument("--write", action="store_true", help="write runner/garbage.tsv anew")
    ap.add_argument("--list", default=None, help="write the cells that pass, with why, to this file")
    a = ap.parse_args(argv)
    states, n = survey(a.refs, set(a.fixtures.split(",")) if a.fixtures else None)
    print(f"{len(states)} of {n} cells pass on an answer that is none: "
          + (", ".join(f"{v} {k}" for k, v in verify.cell_counts(states).items()) or "none"))
    if a.list:
        with open(a.list, "w") as f:
            f.writelines(f"{fx}\t{key}\t{s}\n" for (fx, key), s in sorted(states.items()))
    if a.write and not a.fixtures:
        with open(LIST, "w") as f:
            f.write(list_text({c: s for c, s in states.items() if s not in verify.CELL_HELD}, n))
    part = set(a.fixtures.split(",")) if a.fixtures else None
    bad = problems(states, {c: s for c, s in read_list().items() if part is None or c[0] in part})
    if part is None:
        with open(LIST) as f:
            said = counts_line(states, n) in f.read().splitlines()
        bad += [] if said else [f"garbage: the list does not say: {counts_line(states, n)}"]
    for x in bad:
        print("FAIL " + x)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
