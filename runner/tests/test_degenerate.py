"""No check of the runner breaks on the smallest networks, whatever well-formed answer comes: one node, no edge, one edge.
A check that raises anything but its three own errors ends a run with no verdict (declared.CheckFailed), which says nothing
of the answer."""
import math
import unittest

from runner import cells, config, declared, emit as emitmod, objects as objmod, proven, references as refs, words
import os

REFS = os.path.join(config.REPO, "harness")
MAY = (objmod.NotDecided, objmod.TooLarge, objmod.ObjectError)
NETWORKS = {"single_node": (1, False, []), "single_node_dir": (1, True, []), "loop": (1, False, [(0, 0, 1.0)]),
            "empty": (5, True, []), "empty_und": (5, False, []), "pair": (2, True, [(0, 1, 1.0)]), "pair_und": (2, False, [(0, 1, 1.0)])}


def answers(n):
    """Answers of every form a tool may give: no value, a number, a value per node, lists, one list per node, a matrix."""
    na, inf = cells.NA, math.inf
    return [[na], [math.nan], [0.0], [1.0], [0.0] * n, [float(i) for i in range(n)], [-inf, 0.0], [-inf, 1.0, 1.0, 0.0],
            [-inf, float(n)] + [x for i in range(n) for x in (1.0, float(i))], [0.0, 0.0], [na] * n, [1.0] * (2 * n),
            [0.0] * (n + 1), [0.0] * (n * n)]


def graph(n, directed, edges, weighted=False):
    g = objmod.Graph(n, directed, list(edges), weighted)
    g.types = None
    return g


def uses():
    """check -> the params of every entry that names it, as its object or as the property of a declared difference."""
    out = {}
    for _area, _key, spec in refs.load_manifest(REFS):
        names = [spec["object"]["check"]] if spec.get("object") else []
        names += [c for o in (spec.get("oracles") or {}).values() if (c := declared.property_of((o or {}).get("expect") or []))]
        for c in names:
            ps = out.setdefault(c, [])
            if (spec.get("params") or {}) not in ps:
                ps.append(spec.get("params") or {})
    return out


def breaks(checks, table):
    """The (check, network, answer, error) that raise what a check may not, of `table`: check -> list of params."""
    out = []
    for check, many in sorted(table.items()):
        for params in many:
            for name, (n, directed, edges) in NETWORKS.items():
                for a in answers(n):
                    try:
                        checks[check](graph(n, directed, edges), params, objmod.lines_of(a))
                    except MAY:
                        pass
                    except Exception as exc:                # noqa: BLE001: any other error is the finding
                        out.append((check, name, a[:4], f"{type(exc).__name__}: {exc}"))
    return out


class Degenerate(unittest.TestCase):
    def test_no_object_check_breaks(self):
        table = uses()
        self.assertGreater(len(table), 70)
        self.assertLessEqual(set(table), set(objmod.CHECKS))
        self.assertEqual(breaks(objmod.CHECKS, table), [])

    def test_the_two_that_broke(self):
        """A division of one node into 3 groups, and a flow with two sources on one node: a verdict, not an error."""
        one = graph(1, False, [])
        self.assertEqual(objmod.CHECKS["girvan_newman"](one, {"k": 3}, [0.0]), [1.0])
        self.assertEqual(objmod.CHECKS["girvan_newman"](graph(2, False, [(0, 1, 1.0)]), {"k": 3}, [0.0, 1.0]), [1.0])
        self.assertEqual(objmod.CHECKS["girvan_newman"](graph(2, False, [(0, 1, 1.0)]), {"k": 3}, [0.0, 0.0]), [0.0])
        self.assertEqual(objmod.CHECKS["girvan_newman"](graph(5, False, []), {"k": 3}, [0.0, 0.0, 1.0, 2.0, 3.0]), [0.0])
        with self.assertRaises(objmod.NotDecided):
            objmod.CHECKS["maximum_flow"](one, {"multi": True}, [0.0])

    def test_a_check_that_breaks_is_found(self):
        def broken(g, params, lines):
            return [max(w for _a, _b, w in g.edges)]
        found = breaks({"broken": broken}, {"broken": [{}]})
        self.assertTrue(found)
        self.assertTrue(all("ValueError" in f[3] for f in found))
        self.assertLessEqual({"single_node", "empty"}, {f[1] for f in found})

    def test_no_rule_in_words_breaks(self):
        applies = {k: (s.get("applies_to", "any"), bool(s.get("requires_weights"))) for _a, k, s in refs.load_manifest(REFS)}
        bad, asked = [], 0
        for table, call in ((words.OWN, lambda key, g, a, rows: words.told(*key, g, rows, {}, "x")),
                            (proven.AGAIN, lambda key, g, a, rows: proven.AGAIN[key](g, a))):
            for key in sorted(table, key=str):
                to, weights = applies.get(key[0] if isinstance(key, tuple) else key, ("any", False))
                for name in ("single_node", "empty", "empty_und", "pair", "pair_und"):
                    n, directed, edges = NETWORKS[name]
                    if to != "any" and (to == "directed") != directed:
                        continue
                    for a in answers(n)[:9]:
                        asked += 1
                        rows = emitmod.unflatten(a) if a[:1] == [-math.inf] else list(a)
                        try:
                            call(key, graph(n, directed, edges, weights), a, rows)
                        except Exception as exc:            # noqa: BLE001
                            bad.append((key, name, a[:4], f"{type(exc).__name__}: {exc}"))
        self.assertGreater(asked, 1000)
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
