"""Every entry whose answer is an object, on every network where it has a reference: is there an answer that passes?

A check that cannot read the right answer fails every candidate, whatever it computes, and no plant shows it: the
plants are wrong answers. So here the right ones are sent, as the judge reads them: the objects recorded from the
tools (data/object_cases.json, data/boost_objects.json), the objects that the scripts of the tree build and hand to
runner/objects.py of_fixture, drawn here once more, spanning trees drawn by Wilson's walk (1996), and the answer
"there is none", NA alone. Where the reference says that there is none, NA alone passes; where an object passes, NA
alone does not; an object that a script built passes; and every network left without a passing answer stands in
data/no_passing_answer.tsv with its reason, no more and no fewer.

The unit test reads the networks of at most SMALL nodes; with NETORACLES_EVERY_NETWORK=1 it reads all of them."""
import collections
import csv
import importlib
import itertools
import json
import os
import random
import sys
import unittest
from fractions import Fraction
from unittest import mock

from runner import cells, objects, references as refs
from runner.tests.test_delivered_objects import IN_PROCESS, judged
from runner.tests.test_objects import HARNESS, _harness, graph_of, lines_of_json, same

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
LIST = os.path.join(DATA, "no_passing_answer.tsv")
SMALL = 12
EVERY = bool(os.environ.get("NETORACLES_EVERY_NETWORK"))
NA = cells.NA


def joined(g):
    home = list(range(g.n))
    for a, c, _w in g.edges:
        home = [home[a] if x == home[c] else x for x in home]
    return len(set(home)) == 1


def wilson(g, weighted, seed):
    """The input positions of the edges of one spanning tree, drawn with a probability proportional to the product of
    its weights (1 each unless `weighted`): a walk from every node to the tree so far, its cycles erased (Wilson 1996)."""
    draw = random.Random(seed)
    out = [[] for _ in range(g.n)]
    for i, (a, c, w) in enumerate(g.edges):
        if a != c and (w > 0 or not weighted):
            out[a].append((i, c, w if weighted else 1.0))
            out[c].append((i, a, w if weighted else 1.0))
    inside, taken = {0}, {}
    for start in range(1, g.n):
        v = start
        while v not in inside:
            taken[v] = draw.choices(out[v], [w for _i, _c, w in out[v]])[0]
            v = taken[v][1]
        v = start
        while v not in inside:
            inside.add(v)
            v = taken[v][1]
    return tuple(float(i) for i in sorted(taken[v][0] for v in range(1, g.n)))


def spanning_trees(g, weighted):
    """The 55 trees of the entry, or None where the network has none to draw."""
    if g.n == 0 or not joined(g) or weighted and any(w <= 0 for a, c, w in g.edges if a != c):
        return None
    return [wilson(g, weighted, k) for k in [*range(1, 51), *range(1, 6)]]


def hamiltonian_path(g):
    """A path through every node once along the arcs, by trying them all; None where there is none or the network
    is too large to try."""
    if g.n > SMALL:
        return None
    succ = {v: sorted({c for a, c, _w in g.edges if a == v != c} | {a for a, c, _w in g.edges if c == v != a and not g.directed})
            for v in range(g.n)}

    def on(path):
        if len(path) == g.n:
            return path
        for c in succ[path[-1]]:
            if c not in path:
                found = on(path + [c])
                if found:
                    return found
        return None
    for v in range(g.n):
        found = on([v])
        if found:
            return [float(x) for x in found]
    return None


def best_cycle(g, params):
    """The ratio and the edges of a best cycle among all the cycles that meet no node twice, tried one by one; None
    where there is none or the network is too large for that."""
    if g.n > SMALL or len(g.edges) > 40:
        return None
    pattern, best = objects.cycle_ratio_pattern(g, params), None

    def on(start, v, used, seen):
        nonlocal best
        for i, (a, c, _w) in enumerate(g.edges):
            if a != v:
                continue
            if c == start:
                at = used + [i]
                ratio = Fraction(sum(pattern[j][0] for j in at), sum(pattern[j][1] for j in at))
                if best is None or ratio < best[0]:
                    best = ratio, at
            elif c > start and c not in seen:
                on(start, c, used + [i], seen | {c})
    for start in range(g.n):
        on(start, start, [], {start})
    if best is None:
        return None
    sign = -1 if params.get("extreme") == "maximum" else 1
    return [float(sign * best[0])] + [float(i) for i in best[1]]


def bmatchings(g):
    """The three b-matchings of the entry, the first two by trying every set of edges; None beyond 20 edges."""
    out = []
    for k in range(3):
        may = objects.bmatching_edges(g, g.weighted and k > 0)
        if len(may) > 20:
            return None
        room, best = [1 + v % 3 for v in range(g.n)], [-1.0, []]

        def on(i, picks, weight):
            if weight + sum(e[3] for e in may[i:]) <= best[0]:
                return
            if i == len(may):
                best[:] = [weight, list(picks)]
                return
            _at, a, c, w = may[i]
            if room[a] and room[c]:
                room[a] -= 1
                room[c] -= 1
                on(i + 1, picks + [may[i]], weight + w)
                room[a] += 1
                room[c] += 1
            on(i + 1, picks, weight)
        if k < 2:
            on(0, [], 0.0)
            picks = best[1]
        else:
            picks = []
            for e in sorted(may, key=lambda e: -e[3]):
                if room[e[1]] and room[e[2]]:
                    room[e[1]] -= 1
                    room[e[2]] -= 1
                    picks.append(e)
        out += [float(len(picks))] + [float(e[0]) for e in picks]
    return out


def realizations(params):
    """NetworkX's graph of every degree sequence of the entry, as the entry's lines."""
    import networkx as nx
    out = []
    for case in params["cases"]:
        g = nx.directed_havel_hakimi_graph(*case) if params["family"] == "kleitman_wang" else nx.havel_hakimi_graph(case)
        out += [(float(g.number_of_nodes()), float(g.number_of_edges()))] + [(float(a), float(c)) for a, c in g.edges()]
    return out


# The entries whose object is the answer of another entry: NetworkX's stored one is read
ANSWER_OF = {"ap_nx_ramsey_valid": "ap_nx_ramsey", "ap_nx_anneal_valid": "ap_nx_anneal"}


def listed():
    with open(LIST, newline="") as f:
        return {(r["entry"], r["network"]): r["reason"] for r in csv.DictReader(f, delimiter="\t")}


class SomeAnswerPasses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.common = _harness()
        cls.manifest = {k: v for k, v in cls.common.load_manifest().items() if v.get("object")}
        sys.path.insert(1, os.path.join(HARNESS, "oracles"))
        cls.loaded = {}
        for name in cls.common.fixture_names():
            fx = cls.common.load_fixture(name)
            if EVERY or fx.n <= SMALL:
                cls.loaded[name] = fx
        cls.graphs = {name: graph_of(fx) for name, fx in cls.loaded.items()}
        cls.recorded, cls.built = collections.defaultdict(list), {}
        for file in ("object_cases.json", "boost_objects.json"):
            with open(os.path.join(DATA, file)) as f:
                for c in json.load(f)["cases"]:
                    cls.recorded[c["entry"], c["fixture"]].append(lines_of_json(c["lines"]))
        cls.build()

    @classmethod
    def build(cls):
        """The object of every script that hands one to the runner's check, on every network it is asked on (of at
        most 100 nodes: the larger ones take the scripts minutes)."""
        import unit
        areas = {k: a for a, d in cls.common.load_manifest_by_area().items() for k in d}
        kept = []
        with mock.patch.object(objects, "of_fixture", lambda spec, fx, lines: kept.append(list(lines)) or [1.0]):
            for entry, spec in cls.manifest.items():
                for oracle in ("networkx", "definition"):
                    path = os.path.join(HARNESS, "oracles", f"{areas[entry]}_{oracle}_oracle.py")
                    if oracle not in spec["oracles"] or not os.path.exists(path):
                        continue
                    with open(path) as f:
                        if "of_fixture" not in f.read():
                            continue
                    mod = importlib.import_module(f"{areas[entry]}_{oracle}_oracle")
                    for name, fx in cls.loaded.items():
                        if (entry, name) in cls.built or not cls.common.applies(spec, fx) \
                                or cls.common.declared_undefined(spec, oracle, fx) or fx.n > 100:
                            continue
                        kept.clear()
                        try:
                            if mod.cell(entry, spec, fx) is not None and kept:
                                cls.built[entry, name] = [tuple(x) if isinstance(x, (list, tuple)) else x for x in kept[-1]]
                        except (unit.Declined, unit.Refused):
                            pass

    def reference(self, entry, name):
        """The reference that the judge holds an answer to here: the definition's, else the first source's that has one."""
        spec, fx = self.manifest[entry], self.loaded[name]
        for oracle in sorted(spec["oracles"], key=lambda o: o != "definition"):
            p = refs.golden_path(HARNESS, oracle, name, entry)
            if "/" not in oracle and os.path.exists(p) and not self.common.declared_undefined(spec, oracle, fx):
                return refs.mode_values(refs.parse_golden(p), "values")
        return None

    def passes(self, entry, name, lines, ref):
        spec = self.manifest[entry]
        flat = refs.mode_values(lines, "values")
        if objects.to_check(spec["object"], flat):
            try:
                flat = judged(spec, self.graphs[name], lines)[0]
            except (objects.ObjectError, objects.NotDecided):
                return False
        return len(flat) == len(ref) and all(same(a, b, spec["tolerance"].get("rel", 0)) for a, b in zip(flat, ref))

    @IN_PROCESS
    def test_some_answer_passes(self):
        without, pairs, none_right = {}, 0, collections.Counter()
        for entry, spec in self.manifest.items():
            check = spec["object"]["check"]
            none = [NA] * (2 if check == "two_factors" else 1)
            is_none = lambda lines: len(lines) == len(none) and objects.absent(lines[:1])  # noqa: E731
            for name, fx in self.loaded.items():
                ref = self.reference(entry, name) if self.common.applies(spec, fx) else None
                if ref is None:
                    continue
                pairs += 1
                made = [x for x in self.recorded.get((entry, name), []) if not is_none(x)]
                if (entry, name) in self.built and not is_none(self.built[entry, name]):
                    made.append(self.built[entry, name])
                if check == "spanning_trees_valid":
                    trees = spanning_trees(self.graphs[name], bool(spec["params"].get("weighted")))
                    made += [trees] if trees else []
                if check == "hamiltonian_path_valid":
                    path = hamiltonian_path(self.graphs[name])
                    made += [path] if path else []
                if check == "best_cycle":
                    cycle = best_cycle(self.graphs[name], spec["params"])
                    made += [cycle] if cycle else []
                if check == "three_bmatchings":
                    three = bmatchings(self.graphs[name])
                    made += [three] if three else []
                if check == "spanner" and not made:                # the whole network is a spanner of itself
                    made.append(sorted({(float(min(a, c)), float(max(a, c))) for a, c, _w in self.graphs[name].edges if a != c}))
                if check == "degree_realization_valid":
                    made.append(realizations(spec["params"]))
                if entry in ANSWER_OF:
                    p = refs.golden_path(HARNESS, "networkx", name, ANSWER_OF[entry])
                    if os.path.exists(p):
                        stored = refs.mode_values(refs.parse_golden(p), "values")
                        made += [] if all(map(cells.is_na, stored)) else [stored]
                good = [self.passes(entry, name, lines, ref) for lines in made]
                nothing = self.passes(entry, name, none, ref)
                if ref and all(map(cells.is_na, ref)):              # the reference says that there is none
                    self.assertTrue(nothing, (entry, name, "NA alone is refused where the reference has no object"))
                    none_right[check] += 1
                self.assertFalse(nothing and any(good), (entry, name, "an object passes, and so does the answer that there is none"))
                if not nothing and not any(good):
                    without[entry, name] = "no object to send" if not made else "the object of a script does not pass"
                elif not all(good):
                    without[entry, name] = "an object of a script does not pass"
        if os.environ.get("NETORACLES_PRINT_WITHOUT"):
            for (entry, name), why in sorted(without.items()):
                print(entry, name, why, sep="\t")
        known = {k: v for k, v in listed().items() if k[1] in self.loaded}
        self.assertEqual({k: v for k, v in without.items() if k not in known}, {}, "no passing answer, and no reason listed")
        self.assertEqual(sorted(set(known) - set(without)), [], "listed, and an answer passes: take the line out")
        self.assertGreater(pairs, 2000 if EVERY else 500)
        self.assertGreaterEqual(none_right["spanning_trees_valid"], 5 if EVERY else 2)
        self.assertGreater(len(none_right), 8)

    def test_a_spanning_tree_where_there_is_none_and_none_where_there_is_one(self):
        apart = objects.Graph(4, False, [(0, 1, 1.0), (2, 3, 1.0)], False)
        whole = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)], False)
        run = objects.CHECKS["spanning_trees_valid"]
        self.assertTrue(all(map(cells.is_na, run(apart, {}, [NA]))))
        self.assertEqual(run(whole, {}, [NA]), [0.0, 0.0])
        self.assertEqual(run(whole, {}, spanning_trees(whole, False)), [1.0, 1.0])
        self.assertTrue(objects.to_check({"check": "spanning_trees_valid"}, [NA]))
        self.assertFalse(objects.to_check({"check": "spanning_trees_valid"}, [NA] * 55))    # 55 lines of NA are a refusal


if __name__ == "__main__":
    unittest.main()
