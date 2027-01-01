"""The canary of an object row and what a mutation run says of an object that is another valid one (runner/verify.py
refused_change, _pick_object, valid_changed). The plant is a check of the runner that lets everything pass: a run with an object row
must not end without saying so."""
import importlib.util
import os
import tempfile
import unittest
from unittest import mock

from runner import candidate, config, verify

REFS = os.path.join(config.REPO, "harness")
FIXTURES = {"karate", "kite", "path10"}
ADAPTER = '''
import csv
NAME = "colours"
def hello():
    return {"tool": NAME, "version": "0", "build": "t"}
def prepare(graph):
    adj = [set() for _ in range(graph["n"])]
    edges = []
    with open(graph["path"], newline="") as f:
        for r in csv.DictReader(f):
            a, b = int(r["from"]), int(r["to"])
            edges.append((a, b, 1.0))
            if a != b:
                adj[a].add(b)
                adj[b].add(a)
    return adj, edges
def describe(g):
    return {"n": len(g[0]), "edges": g[1]}
def measure(entry, settings, g):
    adj, colour = g[0], {}
    if settings["call"]["fn"] == "independent":
        left, out = [v for v in range(len(adj))], []
        while left:
            out.append(left[0])
            left = [v for v in left[1:] if v not in adj[left[0]]]
        return out
    for v in sorted(range(len(adj)), key=lambda v: -len(adj[v])):
        used = {colour[u] for u in adj[v] if u in colour}
        colour[v] = next(c for c in range(len(adj)) if c not in used)
    return [colour[v] for v in range(len(adj))]
'''


def colours(d):
    for name, text in (("adapter.py", ADAPTER), ("entries.toml", '[verify]\ncolor_largest_first_valid = {fn = "colour"}\nmis_check = {fn = "independent"}\ncolor_smallest_last_valid = {fn = "colour"}\n'),
                       ("candidate.toml", 'name = "colours"\nprotocol = 1\nbuild = "t"\ncmd = ["{python}", "-P", "-m", "runner.adapters.host", '
                                          '"--tool", "colours", "--file", "{dir}/adapter.py", "--offline"]\n')):
        with open(os.path.join(d, name), "w") as f:
            f.write(text)
    return candidate.load(d)


def run(fixtures=FIXTURES, entries="mis|largest", **kw):
    return verify.run_verify(config.load(), colours(tempfile.mkdtemp()), REFS, tempfile.mkdtemp(), fixtures=fixtures, entries=entries,
                             emit=lambda s: None, relabel_seed="held", **kw)


@unittest.skipUnless(importlib.util.find_spec("networkx"), "networkx not installed")
class ObjectCanary(unittest.TestCase):
    def test_a_run_with_an_object_row_plants_a_wrong_object(self):
        _v, items, summary = run()
        self.assertTrue(summary["passed"], summary.get("problems"))
        it = next(it for it in items if it["id"].startswith("canary-OBJ/"))
        self.assertEqual((it["outcome"], it["klass"], it["expect"]), ("mismatch.value", "pass", "mismatch.value"))
        self.assertGreater(summary["fresh"]["entries"], 0)          # a checked object is asked on the run's own networks too

    def test_a_check_that_lets_everything_pass_is_a_hole(self):
        def lame(b, meta, ours):
            r = right.setdefault((meta["fixture"], meta["entry"]), real(b, meta, ours))
            return r
        real, right = verify.object_checks, {}
        with mock.patch.object(verify, "object_checks", lame):
            _v, items, summary = run()
        it = next(it for it in items if it["id"].startswith("canary-OBJ/"))
        self.assertEqual(it["outcome"], "harness_hole")
        self.assertFalse(summary["passed"])


class NoSuchObject(unittest.TestCase):
    """Two arcs into one node: no path meets all three nodes, NA is the right answer, and no number of it can be changed.
    The canary then tried nothing and said that every change had passed."""

    def test_the_answer_that_there_is_none_has_a_change_and_the_check_refuses_it(self):
        from runner import cells, objects
        g = objects.Graph(3, True, [(0, 2, 1.0), (1, 2, 1.0)])
        check = objects.CHECKS["hamiltonian_path_valid"]
        self.assertEqual(check(g, {}, [cells.NA]), [1.0])
        changes = verify.changes_of([cells.NA])
        self.assertEqual(changes, [(0, 0.0)])
        self.assertEqual(check(g, {}, [changes[0][1]]), [0.0])
        self.assertEqual(verify.changes_of([cells.NA, cells.NA]), [(0, 0.0)])          # one NA for each k of two_factors
        self.assertTrue(all(v == v for _i, v in verify.changes_of([3.0, 1.0, 2.0])))   # an object of numbers as before


class ValidObjects(unittest.TestCase):
    """Every colouring of complete6 by six colours is one that some order gives: a seventh colour in it is no fault."""

    def test_a_changed_colouring_that_is_still_one_is_told_from_a_hole(self):
        _v, _items, summary = run({"complete6"}, "smallest", mutate="one", canaries=False)
        self.assertGreater(summary["survivors"].get("valid_object", 0), 0)
        self.assertNotIn("unexplained", summary["survivors"])

    def test_with_a_check_that_refuses_nothing_the_survivor_stays_unexplained(self):
        real = verify.object_checks
        ones = lambda b, meta, ours: real(b, meta, [float(v) for v in range(6)])
        with mock.patch.object(verify, "object_checks", ones):
            _v, _items, summary = run({"complete6"}, "smallest", mutate="one", canaries=False)
        self.assertGreater(summary["survivors"].get("unexplained", 0), 0)
        self.assertNotIn("valid_object", summary["survivors"])


if __name__ == "__main__":
    unittest.main()
