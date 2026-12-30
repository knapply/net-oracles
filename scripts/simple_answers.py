#!/usr/bin/env python3
"""Which measures a simple answer meets on every network of the corpus.

A program can answer a measure rightly on the whole corpus and not compute it: where every network gives the degree, a count of
nodes and edges, a coarse grouping of the nodes or 0 the same value as the measure. scripts/separation.py looks for such an answer among the
other entries; this script tries what is no entry:

    counts        n, the number of edges in each way of counting them, and what is usually made of the two (densities, means, pairs)
    degrees       the degree, in-degree, out-degree and strength, with parallel edges and loops or without, scaled in the usual
                  ways, their largest, mean, spread and histogram, the order of the nodes by them, the nodes of degree 0 or 1
    any function  of a node's degree (in and out where edges have a direction) and loops, whatever it is: nodes that agree in them agree
                  in the answer, over all networks
    groups        one group, each node alone, the components, the classes of colour refinement, the parity of the numbers
    symmetry      the number of symmetries and the test of two networks as colour refinement has them, taken for the exact ones
    0 and 1       on every line

An entry is found when one of them passes its comparison (its `compare` mode and tolerance) on every network of three nodes and an edge
that has a reference; also when that holds of its undirected or of its directed networks alone, of which it then has three at least. The
entries of harness/constant_references.tsv and harness/trivial_references.tsv have their own scans and are not read here.

Each one stands in harness/simple_answers.tsv, with its outcome and why:

    right    the simple answer is the measure: its definition, or a theorem
    made     it is not, and a network drawn in the run tells the two apart (runner/fresh.py PARTING). That is tried here too: on networks
             drawn from three seeds the definition must refuse the simple answer

There is no line for a gap that nothing closes: such an entry needs a network that is drawn, or another question.

    python3 scripts/simple_answers.py list      # what the scan finds, as the lines of the table
    python3 scripts/simple_answers.py check     # the table is the scan's, and what is `made` parts the two
"""
from __future__ import annotations

import argparse
import collections
import csv
import functools
import math
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import automorphisms_definition_oracle as symmetry  # noqa: E402
import separation  # noqa: E402
import trivial_references  # noqa: E402
from runner import fresh, references as refs  # noqa: E402

LIST = ROOT / "harness" / "simple_answers.tsv"
HEAD = ("entry", "networks", "answer", "outcome", "why")
WHERE = ("all", "undirected", "directed")
OUTCOMES = ("right", "made")
MIN_WORDS, MIN_NETWORKS, SEEDS = 6, 3, (1, 2, 3)
ANY = "a function of the degrees"
FIXED = {"0 on every line": 0.0, "1 on every line": 1.0}
NAN = float("nan")


def div(a, b):
    return a / b if b else NAN


def canon(values):
    """The groups of equal values, numbered as they come."""
    seen: dict = {}
    return [seen.setdefault(x, len(seen)) for x in values]


class Net:
    """One network and its simple answers, each computed when it is asked for."""

    def __init__(self, n: int, edges: list, directed: bool, weights=None):
        self.n, self.edges, self.directed = n, [tuple(e[:2]) for e in edges], directed
        plain = [e for e in self.edges if e[0] != e[1]]
        distinct = list(dict.fromkeys(e if directed else (min(e), max(e)) for e in plain))
        self.ways = {"": (self.edges, None), "without loops": (plain, None), "simple": (distinct, None),
                     "simple, undirected": (list({(min(e), max(e)): 0 for e in plain}), None)}
        weights = [1.0] * len(self.edges) if weights is None else weights          # an edge without a weight weighs 1
        self.ways["weighted"] = self.edges, weights
        self.ways["weighted without loops"] = plain, [w for e, w in zip(self.edges, weights) if e[0] != e[1]]
        self.rules = dict(self._counts() | self._degrees() | self._groups())
        self.rules["refinement: symmetries"] = functools.partial(self.symmetries, False, True)
        self.rules["refinement: symmetries, coloured"] = functools.partial(self.symmetries, False, True, "mod2")
        self.rules["refinement: symmetries, parallel edges"] = functools.partial(self.symmetries, True, True)
        self.rules["refinement: number of symmetries"] = functools.partial(self.symmetries, False, False)
        self.rules["refinement: two networks"] = functools.partial(self.pairs, False)
        self.rules["refinement: two networks, coloured"] = functools.partial(self.pairs, False, "mod2")
        self.rules["refinement: two networks, parallel edges"] = functools.partial(self.pairs, True)

    @functools.cache
    def answer(self, rule: str, form: str) -> list:
        values = [float(x) for x in self.rules[rule]()]
        return refs.mode_values(values, form) if form in ("partition", "sorted") else values

    @functools.cache
    def _matrix(self, multi: bool, moved: bool = False):
        edges = symmetry.perturbed_pairs(self.n, self.edges)[1] if moved else self.edges
        return symmetry.matrix_of(self.n, edges, self.directed, multi)

    def classes(self, multi: bool = False, colours: str = "none", start=None) -> list:
        return symmetry.refine([self._matrix(multi)], [start or symmetry.colors_of(self.n, colours)], self.directed)[0]

    def symmetries(self, multi: bool, limbs: bool, colours: str = "none") -> list:
        """Fix one node after another and multiply by the size of its class: the order of the group where the classes of
        refinement are the orbits."""
        order, now = 1, symmetry.colors_of(self.n, colours)
        for v in range(self.n):
            now = list(self.classes(multi, start=now))
            order *= now.count(now[v])
            now[v] = max(now) + 1
            if len(set(now)) == self.n:
                break
        return symmetry.limbs16(order) if limbs else [min(order, 1e300)]

    def pairs(self, multi: bool, colours: str = "none") -> list:
        start = symmetry.colors_of(self.n, colours)
        a, b = symmetry.refine([self._matrix(multi), self._matrix(multi, True)], [start, start], self.directed)
        return [1, int(sorted(a) == sorted(b))]

    def _counts(self) -> dict:
        n, out = self.n, {}

        def put(name, value):
            out[name] = lambda: [value]
        for name, x in [("n", n)] + [("m" + (f" ({k})" if k else ""), len(e) if w is None else math.fsum(w))
                                     for k, (e, w) in self.ways.items()]:
            for form, value in (("{}", x), ("2 {}", 2 * x), ("{} / 2", x / 2), ("{} - 1", x - 1), ("{0} ({0} - 1) / 2", x * (x - 1) / 2),
                                ("{0} ({0} - 1)", x * (x - 1)), ("1 / {}", div(1, x))):
                put(form.format(name), value)
            if name != "n":
                for form, value in (("{} / n", div(x, n)), ("2 {} / n", div(2 * x, n)), ("{} - n + 1", x - n + 1), ("n - {}", n - x),
                                    ("{} / n^2", div(x, n * n)), ("2 {} / n^2", div(2 * x, n * n)), ("{} / n (n - 1)", div(x, n * (n - 1))),
                                    ("2 {} / n (n - 1)", div(2 * x, n * (n - 1))), ("1 - {} / n (n - 1)", 1 - div(x, n * (n - 1))),
                                    ("1 - 2 {} / n (n - 1)", 1 - div(2 * x, n * (n - 1)))):
                    put(form.format(name), value)
        return out

    def vectors(self) -> dict:
        n, out = self.n, {}
        for name, (edges, weights) in self.ways.items():
            away, to, loops = [0] * n, [0] * n, [0] * n
            for (a, b), w in zip(edges, weights or [1] * len(edges)):
                away[a] += w
                to[b] += w
                loops[a] += w if a == b else 0
            kind = "strength" if weights is not None else "degree"
            tail = {"weighted": "", "weighted without loops": " without loops", "": ""}.get(name, f" {name}")
            out[kind + tail] = [a + b for a, b in zip(away, to)]
            if any(loops):
                out[f"{kind}{tail}, a loop once"] = [a + b - x for a, b, x in zip(away, to, loops)]
            else:
                out[f"{kind}{tail}, a loop once"] = out[kind + tail]
            if self.directed:
                out[f"out-{kind}{tail}"], out[f"in-{kind}{tail}"] = away, to
        return out

    def _degrees(self) -> dict:
        n, out = self.n, {}

        def lines(name, v):
            s, top, low = math.fsum(v), max(v), min(v)
            size, mean = math.sqrt(math.fsum(x * x for x in v)), s / n
            for form, f in (("{}", lambda x: x), ("{} + 1", lambda x: x + 1), ("{} - 1", lambda x: x - 1), ("- {}", lambda x: -x),
                            ("{} / (n - 1)", lambda x: div(x, n - 1)), ("{} / 2 (n - 1)", lambda x: div(x, 2 * (n - 1))),
                            ("{} / n", lambda x: x / n), ("{} over the sum", lambda x: div(x, s)), ("{} over the largest", lambda x: div(x, top)),
                            ("{} over the length", lambda x: div(x, size)), ("{} from 0 to 1", lambda x: div(x - low, top - low)),
                            ("1 / {}", lambda x: 1 / x if x else 0), ("{} over 0", lambda x: x > 0), ("{} = 0", lambda x: x == 0),
                            ("{} = 1", lambda x: x == 1), ("pairs of the {}", lambda x: x * (x - 1) / 2), ("root of the {}", lambda x: math.sqrt(abs(x))),
                            ("n - 1 - {}", lambda x: n - 1 - x), ("half the {}", lambda x: x / 2), ("twice the {}", lambda x: 2 * x),
                            ("{} less the mean", lambda x: x - mean), ("{} is the largest", lambda x: x == top)):
                out[form.format(name)] = lambda f=f: [f(x) for x in v]
            for form, value in (("largest {}", top), ("smallest {}", low), ("mean {}", mean), ("largest {} / (n - 1)", div(top, n - 1)),
                                ("variance of the {}", math.fsum((x - mean) ** 2 for x in v) / n), ("squares of the {}", math.fsum(x * x for x in v)),
                                ("spread of the {}", math.sqrt(math.fsum((x - mean) ** 2 for x in v) / n)),
                                ("pairs at the {}", math.fsum(x * (x - 1) / 2 for x in v)), ("distinct {}", len(set(v))),
                                ("nodes of {} 0", v.count(0)), ("nodes of {} 1", v.count(1)), ("nodes of some {}", n - v.count(0)),
                                ("centralization of the {}", div(math.fsum(top - x for x in v), (n - 1) * (n - 2)))):
                out[form.format(name)] = lambda value=value: [value]
            count = collections.Counter(v)
            if name.startswith(("degree", "in-d", "out-d")):
                out[f"histogram of the {name}"] = lambda: [count[k] for k in range(int(top) + 1)]
                out[f"histogram of the {name} over n"] = lambda: [count[k] / n for k in range(int(top) + 1)]
            out[f"the nodes of {name} 0"] = lambda: [u for u in range(n) if v[u] == 0]
            out[f"the nodes of {name} 1"] = lambda: [u for u in range(n) if v[u] == 1]
            out[f"the nodes of some {name}"] = lambda: [u for u in range(n) if v[u]]
            out[f"the nodes by {name}"] = lambda: sorted(range(n), key=lambda u: v[u])
            out[f"the nodes by {name}, largest first"] = lambda: sorted(range(n), key=lambda u: -v[u])
        for name, v in (self.vectors() if n else {}).items():
            lines(name, v)
        return out

    def _groups(self) -> dict:
        n, parts = self.n, functools.cache(lambda: trivial_references.parts(self.n, self.edges, self.directed))
        out = {"one group": lambda: [0] * n, "each node alone": lambda: range(n), "the components": lambda: parts()[0],
               "the strong components": lambda: parts()[1], "the parity of the number": lambda: [v % 2 for v in range(n)],
               "refinement": self.classes, "refinement, parallel edges": lambda: self.classes(True),
               "refinement, coloured": lambda: self.classes(False, "mod2")}
        plain = Net.__new__(Net)
        plain.__dict__.update(n=n, edges=self.ways["without loops"][0], directed=self.directed)
        out["refinement without loops"] = lambda: Net.classes(plain)
        return out

    @functools.cached_property
    def alike(self) -> list:
        """Of every node its degree, in-degree, out-degree and loops."""
        have = self.vectors()
        return list(zip(*(have[k] for k in ("degree", "degree, a loop once", "out-degree", "in-degree") if k in have)))


def fits(net: Net, rule: str, values: list, form: str, rel: float, abs_: float, table: dict | None = None) -> bool:
    """`table`: what the function of the degrees is so far."""
    if rule in FIXED:
        return bool(values) and form != "partition" and set(values) == {FIXED[rule]}
    if rule == ANY:
        if form in ("partition", "sorted") or len(values) != net.n:
            return False
        first = {} if table is None else table
        return all(separation.same([x], [first.setdefault(k, x)], max(rel, 1e-9), max(abs_, 1e-9)) for k, x in zip(net.alike, values))
    return separation.same(net.answer(rule, form), values, rel, abs_)


def scan(rows, net_of) -> dict:
    """{entry: {directed: (the rules left, how many networks)}} of rows [(entry, network, form, rel, abs, [values])], sorted by network."""
    left: dict = collections.defaultdict(dict)
    tables: dict = collections.defaultdict(dict)
    at = net = None
    for entry, g, form, rel, abs_, vectors in rows:
        if g != at:
            at, net = g, net_of(g)
        have, seen = left[entry].get(net.directed, (None, 0))
        rules = [*FIXED, *net.rules, ANY] if have is None else have
        left[entry][net.directed] = [r for r in rules if any(fits(net, r, v, form, rel, abs_, tables[entry, net.directed]) for v in vectors)], seen + 1
    return left


def found(left: dict) -> dict:
    """{(entry, networks): the first of its answers}: `all` where each direction it has networks of has one."""
    out = {}
    for entry, ways in left.items():
        good = {d: rules for d, (rules, seen) in ways.items() if rules}
        if len(good) == len(ways):
            same = [r for r in next(iter(good.values())) if all(r in x for x in good.values())]
            out[entry, "all"] = same[0] if same else "; ".join(good[d][0] for d in sorted(good))
        else:
            for d, rules in good.items():
                if ways[d][1] >= MIN_NETWORKS:
                    out[entry, WHERE[1 + d]] = rules[0]
    return dict(sorted(out.items()))


def corpus():
    """(rows, net_of) of the references."""
    from common import load_fixture
    r, scanned = separation.References(), trivial_references.listed()

    def rows():
        for g, (_n, _tags, telling) in r.networks.items():
            if not telling:
                continue
            for e in sorted(r.files):
                if g in r.files[e] and e not in scanned:
                    mode, rel, abs_ = r.rule[e]
                    form = "values" if mode in ("ge", "le") else mode
                    vectors = r.vectors(e, g, form)
                    if vectors:
                        yield e, g, form, rel, abs_, vectors
            r.flat.clear()
            r.read.clear()

    def net_of(g):
        fx = load_fixture(g)
        return Net(fx.n, list(zip(fx.src, fx.tgt)), fx.directed, fx.weights if "weighted" in r.networks[g][1] else None)
    return rows(), net_of


def listed(path=LIST) -> dict:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader((x for x in f if not x.startswith("#")), delimiter="\t"))
    if tuple(rows[0]) != HEAD:
        raise ValueError(f"{path}: columns are not {', '.join(HEAD)}")
    return {(e, where): (answer, outcome, why) for e, where, answer, outcome, why in rows[1:]}


def unparted(lines: dict, seeds=SEEDS, kinds=fresh.PARTING) -> list[str]:
    """The lines called `made` whose simple answer the definition accepts on each network drawn for the entry."""
    manifest = {k: (a, s) for a, k, s in refs.load_manifest(str(ROOT / "harness"))}
    made = {(e, w): answer for (e, w), (answer, outcome, _why) in lines.items() if outcome == "made"}
    asked = {name: [e for e, _w in made if e in keys] for name, _d, _how, keys in kinds}
    out = [f"{e}: no network of runner/fresh.py PARTING is drawn for it" for e, _w in made if not any(e in x for x in asked.values())]
    for seed in seeds:
        rng = random.Random(seed)
        nets = {name: fresh.parting(rng, directed, how) for name, directed, how, _keys in kinds if asked[name]}
        wanted = collections.defaultdict(set)
        for name in nets:
            for e in asked[name]:
                wanted[manifest[e][0]].add(e)
        if not nets:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            due, notes = fresh.definitions(tmp, nets, {a: sorted(x) for a, x in wanted.items()})
        out += notes["broken"] + [f"the definitions of {a} are not done in time" for a in notes["late"]]
        for (e, where), answers in made.items():
            spec, here = manifest[e][1], [g for g in nets if e in asked[g] and (where == "all" or nets[g]["directed"] == (where == "directed"))]
            form = spec.get("compare") or "values"
            for directed in sorted({nets[g]["directed"] for g in here}):
                answer = answers.split("; ")[-1 if directed else 0]
                values = {g: due.get((g, e)) for g in here if nets[g]["directed"] == directed}
                if not any(v and not fits(Net(nets[g]["n"], nets[g]["edges"], directed), answer, refs.mode_values(refs.reference_block(v, spec), form),
                                          form, float(spec["tolerance"]["rel"]), float(spec["tolerance"]["abs"])) for g, v in values.items()):
                    out.append(f"{e}: \"{answer}\" passes on each {WHERE[1 + directed]} network drawn from seed {seed} ({', '.join(values)})")
    return out


def problems(have: dict, lines: dict) -> list[str]:
    out = [f"{e} ({w} networks): \"{answer}\" is right on every network of the corpus, and simple_answers.tsv does not say what comes of it"
           for (e, w), answer in have.items() if (e, w) not in lines]
    for (e, w), (answer, outcome, why) in lines.items():
        if (e, w) not in have:
            out.append(f"{e} ({w} networks): listed, and no simple answer passes there any more")
        elif have[e, w] != answer:
            out.append(f"{e} ({w} networks): listed with \"{answer}\", the scan finds \"{have[e, w]}\"")
        if outcome not in OUTCOMES:
            out.append(f"{e}: outcome {outcome!r} is not one of {', '.join(OUTCOMES)}")
        if len(why.split()) < MIN_WORDS:
            out.append(f"{e}: the reason has fewer than {MIN_WORDS} words")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("list", "check"))
    a = ap.parse_args(argv)
    have = found(scan(*corpus()))
    if a.command == "list":
        lines = listed() if LIST.exists() else {}
        for (e, w), answer in have.items():
            print(e, w, answer, *lines.get((e, w), ("", "", ""))[1:], sep="\t")
        return 0
    lines = listed()
    bad = problems(have, lines) + unparted(lines)
    for b in bad:
        print(f"::error title=simple answers::{b}")
    print(f"{len(have)} entries (by direction) that a simple answer meets on every network, "
          f"{sum(o == 'made' for _a, o, _w in lines.values())} of them told apart by networks drawn in the run, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
