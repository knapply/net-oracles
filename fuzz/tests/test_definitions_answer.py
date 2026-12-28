"""What a definition does where it could fall silent: on a network of thousands of nodes in one line, ring or star, on
the network without nodes, and where a function of it has no value to give (harness/unit.py answer, nothing).

    python3 -m unittest discover -s fuzz/tests -v
"""
import itertools
import random
import sys
import tempfile
import types
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "harness")]
import common  # noqa: E402
import triage  # noqa: E402
import unit  # noqa: E402

N = 5000
SHAPES = {"line": [(v, v + 1) for v in range(N - 1)], "ring": [(v, (v + 1) % N) for v in range(N)],
          "star": [(0, v) for v in range(1, N)]}


def network(edges, n: int = N) -> common.Fixture:
    return common.Fixture("plant", n, False, False, [], [a for a, _ in edges], [b for _, b in edges], None)


def script(cell, oracle: str = "definition"):
    return types.SimpleNamespace(ORACLE=oracle, cell=cell)


def farthest(variant, spec, fx):
    """A search that calls itself at every step along the network."""
    near: dict = {}
    for a, b in zip(fx.src, fx.tgt):
        near.setdefault(a, []).append(b)
        near.setdefault(b, []).append(a)
    seen = set()

    def visit(v):
        seen.add(v)
        deep = 0
        for w in near[v]:
            if w not in seen:
                deep = max(deep, visit(w))
        return 1 + deep
    return [visit(0)]


class LongNetworks(unittest.TestCase):
    def test_a_search_as_deep_as_the_network_has_room(self):
        before = sys.getrecursionlimit()
        for shape, deep in (("line", N), ("ring", N), ("star", 2)):
            self.assertEqual(unit.answer(script(farthest), "", {}, network(SHAPES[shape])), [deep], shape)
        self.assertEqual(sys.getrecursionlimit(), before)

    def test_a_tool_keeps_the_limit_of_its_users(self):
        with self.assertRaises(RecursionError):
            unit.answer(script(farthest, "networkx"), "", {}, network(SHAPES["line"]))
        self.assertEqual(unit.answer(script(farthest, "networkx"), "", {}, network(SHAPES["star"])), [2])

    def test_definitions_that_stopped_there(self):
        for name, entry, shape, due in (("traversal_b", "gb_broadcast_time", "line", [N - 1.0]),
                                        ("traversal_b", "gb_broadcast_time", "star", [N - 1.0]),
                                        ("steiner", "steiner_kou", "line", None), ("steiner", "steiner_kou", "ring", None),
                                        ("steiner", "steiner_kou", "star", None)):
            mod = unit.load_unit(unit.ORACLES_DIR / f"{name}_definition_oracle.py")
            rows = unit.answer(mod, entry, unit.manifest_of(mod)[entry], network(SHAPES[shape]))
            self.assertTrue(rows == due if due else rows, (entry, shape))


class NothingToGive(unittest.TestCase):
    def test_the_reason_of_a_helper_is_that_of_the_cell(self):
        def cell(variant, spec, fx):
            return unit.nothing("no ties") if spec else None
        with self.assertRaisesRegex(unit.Declined, "^no ties$"):
            unit.answer(script(cell), "", {"a": 1}, network([], 3))
        self.assertIsNone(unit.answer(script(cell), "", {}, network([], 3)))       # silent, which the triage calls unknown

    def test_a_value_found_otherwise_stands(self):
        def cell(variant, spec, fx):
            return unit.nothing("no ties") or [0.0]
        self.assertEqual(unit.answer(script(cell), "", {}, network([], 3)), [0.0])

    def test_without_nodes_a_definition_declines_and_a_tool_fails(self):
        def cell(variant, spec, fx):
            return [min(fx.src)]
        with self.assertRaisesRegex(unit.Declined, "^no nodes$"):
            unit.answer(script(cell), "", {}, network([], 0))
        for oracle, n in (("networkx", 0), ("definition", 3)):
            with self.assertRaises(ValueError):
                unit.answer(script(cell, oracle), "", {}, network([], n))

    def test_no_silence_of_a_definition_is_listed(self):
        self.assertEqual([k for k in triage.load_silences()[1] if k[0] == "definition"], [])

    def test_no_line_takes_an_exception_of_a_definition(self):
        """A line for an error of a definition stops the triage; a limit and a reason the script says may stand, and a tool's error."""
        with tempfile.TemporaryDirectory() as d:
            silent, stops = (Path(d) / f for f in ("silent.tsv", "stops.tsv"))
            silent.write_text("\t".join(triage.SILENT_COLS) + "\n")
            for name, output, stands in (("a_definition_oracle.py", "ZeroDivisionError: .*", False), ("a_definition_oracle.py", "", False),
                                         ("a_definition_oracle.py", "^declined: no ties$", True), ("a_definition_oracle.py", "^refused: a loop$", True),
                                         ("a_definition_oracle.py", "time limit: e", True), ("a_networkx_oracle.py", "ZeroDivisionError: .*", True)):
                row = {"script": name, "output": output, "when": "", "min_n": "0", "reason": "planted"}
                stops.write_text("\n".join("\t".join(r) for r in (triage.STOP_COLS, [row[c] for c in triage.STOP_COLS])) + "\n")
                if stands:
                    self.assertEqual(len(triage.load_silences(Path(d))[0]), 1)
                else:
                    with self.assertRaisesRegex(ValueError, "a definition answers, or says why not"):
                        triage.load_silences(Path(d))


def definition(area: str):
    return unit.load_unit(ROOT / "harness" / "oracles" / f"{area}_definition_oracle.py")


def answers(area: str, entry: str, fx) -> list:
    mod = definition(area)
    return unit.answer(mod, entry, unit.manifest_of(mod)[entry], fx)


class FewNodes(unittest.TestCase):
    """What an enumeration gives on networks of 0, 1 and 2 nodes, by hand: an empty set is no group."""
    NONE, ONE, TWO, TIE = network([], 0), network([], 1), network([], 2), network([(0, 1)], 2)

    def test_no_nodes_no_group(self):
        for entry in ("n_cliques_2", "n_cliques_3_min4", "n_clans_2", "k_plexes_2", "k_plexes_3_min5", "lambda_sets"):
            self.assertEqual(answers("groups", entry, self.NONE), [], entry)

    def test_one_and_two_nodes(self):
        for entry in ("n_cliques_2", "n_clans_2"):
            self.assertEqual([[tuple(x) for x in answers("groups", entry, g)] for g in (self.ONE, self.TWO, self.TIE)],
                             [[(0,)], [(0,), (1,)], [(0, 1)]], entry)
        for entry in ("k_plexes_2", "k_plexes_3_min5"):            # of 3 and 5 nodes at least
            self.assertEqual([answers("groups", entry, g) for g in (self.ONE, self.TWO, self.TIE)], [[], [], []], entry)


class FasterIsTheSame(unittest.TestCase):
    """Two definitions that ran out of time on 115 nodes, by the short way beside the long one."""

    def test_the_edges_in_a_perfect_matching(self):
        mod, rng, seen = definition("bipartite_nx"), random.Random(3), set()
        for _ in range(80):
            h = rng.randint(2, 5)
            edges = sorted({(2 * a, 2 * b + 1) for a in range(h) for b in range(h) if rng.random() < 0.6 or a == b})
            nb: dict = {v: [] for v in range(2 * h)}
            for a, b in edges:
                nb[a].append(b)
                nb[b].append(a)
            for removed in ((), edges[0], rng.choice(edges)):
                lies = mod._in_a_perfect_matching(range(0, 2 * h, 2), nb, frozenset(removed))
                self.assertEqual(lies is not None, mod.perfect_matchings_exist(2 * h, edges, removed))
                for a, b in edges:
                    if lies and not {a, b} & set(removed):
                        self.assertEqual(lies(a, b), mod.perfect_matchings_exist(2 * h, edges, (*removed, a, b)))
                        seen.add(lies(a, b))
        self.assertEqual(seen, {True, False})

    def test_the_extendability_from_the_sets_of_nodes(self):
        mod, rng, seen = definition("bipartite_nx"), random.Random(3), set()

        def by_the_matchings(n, edges):
            for k in range(1, n // 2 + 1):
                for some in itertools.combinations(edges, k):
                    ends = [v for e in some for v in e]
                    if len(set(ends)) == 2 * k and not mod.perfect_matchings_exist(n, edges, ends):
                        return k - 1
            return n // 2
        for _ in range(150):
            h = rng.randint(2, 4)
            ring = {(2 * a, 2 * b + 1) for a in range(h) for b in (a, (a + 1) % h)}         # connected, with a perfect matching
            edges = sorted(ring | {(2 * a, 2 * b + 1) for a in range(h) for b in range(h) if rng.random() < 0.6})
            edges = edges if rng.random() < 0.7 else sorted(set(edges) - {(0, 3)})
            nb = {v: {a + b - v for a, b in edges if v in (a, b)} for v in range(2 * h)}
            got = mod.extendability(range(0, 2 * h, 2), nb)
            self.assertEqual(got, by_the_matchings(2 * h, edges), edges)
            seen.add(got)
        self.assertLessEqual({0, 1, 2, 4}, seen)

    def test_tie_values_too_far_apart_for_an_inverse_in_doubles(self):
        """On a path the resistances are sums along it: Stephenson and Zelen's value by hand beside the reading of sna's."""
        import readings_definition_oracle as readings
        import roles_definition_oracle as roles
        rng = random.Random(7)
        n, w = 120, [10.0 ** rng.uniform(-7, 7) for _ in range(119)]
        fx = common.Fixture("plant", n, False, True, [], list(range(n - 1)), list(range(1, n)), w)
        self.assertIsNone(roles.exact_inverse_diagonal({(v, v + 1): x for v, x in enumerate(w)}, n))
        got = readings.sna_information(fx, {})
        at = [Fraction(0)]
        for x in w:
            at.append(at[-1] + 1 / Fraction(x))
        for v in range(n):
            want = float(n / sum(abs(at[v] - x) for x in at))
            self.assertAlmostEqual(got[v] / want, 1, delta=1e-14)

    def test_the_walks_of_walktrap_in_digits(self):
        import partitions_exact as exact
        rng, by_fractions = random.Random(8), 0
        real = exact._walktrap
        for k in range(12):
            n = rng.randint(5, 14)
            edges = [(v, (v + 1) % n) for v in range(n)] + [(rng.randrange(n), rng.randrange(n)) for _ in range(n if k else 0)]     # the ring alone: all its costs are tied
            fx = common.Fixture(f"plant{k}", n, False, True, [], [a for a, _ in edges], [b for _, b in edges],
                                [rng.choice((rng.random(), 1e4 * rng.random(), 1.0)) for _ in edges])
            weighted, kinds = k % 4 != 0, []

            def spy(fx, steps, weighted, number, room):
                kinds.append(number)
                return real(fx, steps, weighted, number, room)
            with mock.patch.object(exact, "WALK_FRACTIONS", 0), mock.patch.object(exact, "_walktrap", spy):
                short = exact.walktrap(fx, 4, weighted)
            self.assertIsNot(kinds[0], Fraction)
            by_fractions += kinds[-1] is Fraction           # two least costs nearer to each other than the digits tell
            self.assertEqual(short, real(fx, 4, weighted, Fraction, 0))
        self.assertTrue(0 < by_fractions < 12, by_fractions)

    def test_a_journey_that_leaves_later_is_faster(self):
        mod = definition("temporal")
        md = mod.Model(network([(0, 1), (0, 1), (1, 2), (2, 3), (1, 3), (0, 1)], 4), unit.manifest_of(mod)["temporal_fastest"])
        for i in range(4):
            whole: dict = {}
            for a in md.starts(i):          # by the definition: every start by itself, and the latest that reaches an arc
                for b in md.bfs([a]):
                    whole[b] = max(whole.get(b, md.arcs[a][2]), md.arcs[a][2])
            self.assertEqual(md.latest_starts(i), whole)


if __name__ == "__main__":
    unittest.main()
