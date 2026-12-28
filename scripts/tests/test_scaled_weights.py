"""An absolute tolerance in a solver is a hidden size: HiGHS stops 1e-6 from the best total, and where the total was 1.2e-4 the
definition of st_mwm was wrong and NetworkX right (hosted rounds, December 2026). harness/solvers.tsv has a line for every
script of harness/ and runner/ that calls a solver, and says why the size of its input does not count; here the scripts run on
weights times 1e-9, 1e-4 and 1e6, and the answer must follow."""
import itertools
import math
import random
import re
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]

import common  # noqa: E402
import flow_definition_oracle as flow  # noqa: E402
import partitions_exact  # noqa: E402
import unit  # noqa: E402
from runner import program  # noqa: E402

CALLS = re.compile(r"\b(milp|linprog|minimize|minimize_scalar|brentq|eigh|eigvalsh|eigvals|eig|certified_eigh|certified_eigvalsh|svd|pinv)\(")
FACTORS = (Fraction(1, 10 ** 9), Fraction(1, 10 ** 4), Fraction(10 ** 6))
ANSWERS = ("exact", "scaled", "unit", "tool")
# entry: (script, the power of the factor in each number of the answer, by its place counted from the end of the list on)
ENTRIES = {
    "st_mwm": ("structure_nx", (1, 0)),
    "bmatching_weight": ("bmatching", (1,)),
    "flow_max_flow_min_cost": ("flow", (1,)),
    "cr_mean_weighted_min": ("cycle_ratio", (1,)),
    "cr_mean_weighted_max": ("cycle_ratio", (1,)),
    "optimal_modularity_weighted": ("communities", (0,)),
    "eigenvector_weighted": ("topography", (0,)),
}


def lines() -> dict:
    rows = [x.split("\t") for x in (ROOT / "harness" / "solvers.tsv").read_text().splitlines() if not x.startswith("#")]
    return {r[0]: r for r in rows[1:]}


def callers() -> set:
    """The scripts of the definitions, of the tools and of the checks that call a solver by name, comments and docstrings apart."""
    out = set()
    for p in [*(ROOT / "harness" / "oracles").glob("*.py"), *(ROOT / "harness").glob("*.py"), *(ROOT / "runner").glob("*.py")]:
        code = re.sub(r'""".*?"""', "", "\n".join(x.split("#")[0] for x in p.read_text().splitlines()), flags=re.S)
        if CALLS.search(code):
            out.add(str(p.relative_to(ROOT)))
    return out


def network(seed: int, n: int, directed: bool, wide: bool, factor=Fraction(1)):
    """A random network without parallel edges, weights from 1 to 9 or over eight orders of magnitude, times `factor`."""
    r = random.Random(seed)
    pairs = [(a, b) for a in range(n) for b in range(n) if (a != b if directed else a < b)]
    chosen = sorted(r.sample(pairs, min(len(pairs), 3 * n)))
    w = [Fraction(f"{10 ** r.uniform(-4, 4) if wide else r.uniform(1, 9):.4g}") * factor for _ in chosen]
    w = [float(x) for x in w]
    tags = ["weighted"]
    return common.Fixture("drawn", n, directed, True, tags, [a for a, _b in chosen], [b for _a, b in chosen], w)


def follows(was, now, factor, powers, rel=1e-9) -> bool:
    if was is None or now is None or len(was) != len(now):
        return was is now is None
    for i, (x, y) in enumerate(zip(was, now)):
        due = float(x) * float(factor) ** powers[i % len(powers)]
        if (x != x) != (y != y) or x == x and abs(float(y) - due) > rel * abs(due) + (1e-12 if powers[i % len(powers)] == 0 else 0):
            return False
    return True


class Scaled(unittest.TestCase):
    def test_every_solver_has_a_line(self):
        listed = lines()
        self.assertEqual(callers() - set(listed), set())
        for script, _solver, answer, why in listed.values():
            self.assertTrue((ROOT / script).exists(), script)
            self.assertIn(answer, ANSWERS)
            self.assertGreater(len(why.split()), 3, script)
        self.assertGreater(len(callers()), 30)

    def test_plant_a_solver_without_a_line(self):
        for script in ("harness/oracles/steiner_exact.py", "runner/again.py"):
            self.assertEqual(callers() - {x for x in lines() if x != script}, {script})

    def test_the_answer_follows_the_weights(self):
        manifest = common.load_manifest()
        for entry, (script, powers) in ENTRIES.items():
            spec, area = manifest[entry], unit.load_unit(ROOT / "harness" / "oracles" / f"{script}_definition_oracle.py")
            n, seen = 12 if entry.startswith("optimal") else 8, 0
            for seed in range(3 if entry.startswith("optimal") else 6):
                directed = spec["applies_to"] == "directed"
                cells = [area.cell(entry, spec, network(seed, n, directed, seed % 2 == 1, f)) for f in (Fraction(1), *FACTORS)]
                seen += cells[0] is not None
                for f, x in zip(FACTORS, cells[1:]):
                    self.assertTrue(follows(cells[0], x, f, powers), (entry, seed, f, cells[0], x))
            self.assertGreater(seen, 1, entry)

    def test_which_eigenvalues_are_simple(self):
        """eig_laplacian_weighted: k eigenvalues, k flags and k vectors. Against a bound of at least 1e-8, no eigenvalue of light
        weights was simple."""
        spec = common.load_manifest()["eig_laplacian_weighted"]
        area = unit.load_unit(ROOT / "harness" / "oracles" / "eigenvectors_definition_oracle.py")
        for seed in range(6):
            was, *others = (area.cell("eig_laplacian_weighted", spec, network(seed, 8, False, False, f)) for f in (Fraction(1), *FACTORS))
            k = len(was) // 10
            self.assertIn(1, was[k:2 * k], seed)
            for f, now in zip(FACTORS, others):
                self.assertEqual(was[k:2 * k], now[k:2 * k], (seed, f))
                for x, y in zip(was[1:k], now[1:k]):
                    self.assertAlmostEqual(y / float(f) / x, 1.0, 9)
                for x, y in zip(was[2 * k:], now[2 * k:]):
                    self.assertAlmostEqual(x, y, 7)

    def test_planted_absolute_steps(self):
        """The same answers rounded to 1e-6, as a solver that stops there leaves them, and the program of the optimal
        modularity without its scale: weights times 1e-9 give another optimum."""
        manifest = common.load_manifest()
        area = unit.load_unit(ROOT / "harness" / "oracles" / "structure_nx_definition_oracle.py")
        small = [area.cell("st_mwm", manifest["st_mwm"], network(1, 8, False, True, f)) for f in (Fraction(1), FACTORS[0])]
        self.assertTrue(follows(*small, FACTORS[0], (1, 0)))
        self.assertFalse(follows(small[0], [round(x, 6) for x in small[1]], FACTORS[0], (1, 0)))
        import scipy.optimize
        true, sizes = scipy.optimize.milp, []

        def seen(c, **more):
            sizes.append(max(map(abs, c)))
            return true(c, **more)
        with mock.patch.object(scipy.optimize, "milp", seen):
            for f in FACTORS:
                partitions_exact._OPTIMA.clear()
                partitions_exact._optimal_modularity(network(2, 12, False, False, f), True, 1.0)
                program.solve([(0, 1, float(f)), (1, 2, 2 * float(f))], [0] * 3, [1] * 3)
                area.edge_program(3, [(0, 1), (1, 2)], [-float(f), -2 * float(f)], 0, 1)
        self.assertEqual(len(sizes), 9)
        for x in sizes:
            self.assertAlmostEqual(x / 1e6, 1.0, 9)

    def test_least_cost_flow_proves_itself(self):
        """0 -> 1 -> 3 of cost 1 + 1 and 0 -> 2 -> 3 of cost -3 + 9, capacities 1e-8 and 2e6, and a loop of negative cost, which is
        filled. A flow one unit off, or potentials that price an open arc below 0, are refused."""
        fx = common.Fixture("drawn", 4, True, True, ["weighted"], [0, 1, 0, 2, 2], [1, 3, 2, 3, 2], None)
        value, cost = flow.least_cost_flow(fx, [1e-8, 5.0, 2e6, 3e6, 4.0], [1, 1, -3, 9, -2])
        self.assertEqual((value, cost), (2e6 + 1e-8, float(Fraction(2, 10 ** 8) + 12 * 10 ** 6 - 8)))
        with mock.patch.object(flow, "maximum_flow", lambda *_a: (Fraction(3), 0, 0)):
            self.assertEqual(flow.least_cost_flow(fx, [1e-8, 5.0, 2e6, 3e6, 4.0], [1, 1, -3, 9, -2])[0], 3.0)
        self.assertIsNone(flow.least_cost_flow(fx, [-1.0, 5.0, 2e6, 3e6, 4.0], [1, 1, -3, 9, -2]))
        r = random.Random(4)
        for _ in range(60):                     # against every whole-numbered flow of small networks
            n, m = r.randint(2, 4), r.randint(1, 5)
            src, tgt = [r.randrange(n) for _ in range(m)], [r.randrange(n) for _ in range(m)]
            cap, price = [r.randint(0, 2) for _ in range(m)], [r.randint(-3, 7) for _ in range(m)]
            best = None
            for f in itertools.product(*(range(c + 1) for c in cap)):
                net = [sum(x for x, b in zip(f, tgt) if b == v) - sum(x for x, a in zip(f, src) if a == v) for v in range(n)]
                if not any(net[1:-1]) and net[-1] >= 0:
                    key = (-net[-1], sum(map(int.__mul__, f, price)))
                    best = key if best is None else min(best, key)
            fx = common.Fixture("drawn", n, True, True, ["weighted"], src, tgt, None)
            self.assertEqual(flow.least_cost_flow(fx, [float(c) for c in cap], price), [-best[0], best[1]], (src, tgt, cap, price))

    def test_the_heaviest_set_of_a_given_size(self):
        """runner/program.py: two pairs on four nodes, 1e-8 apart beside an edge of 1e6."""
        edges = [(0, 1, -3e-8), (2, 3, -1e-8), (0, 2, -2e-8), (1, 3, -1e-8), (0, 3, -1e6), (1, 2, -1.0)]
        self.assertAlmostEqual(program.solve(edges, [0] * 4, [1] * 4, 2) / -3e-8, 1.0, 12)
        self.assertEqual(program.solve([(0, 1, 1.0), (1, 2, 2.0)], [0] * 3, [1] * 3, 2), "none")
        self.assertAlmostEqual(math.fsum([program.solve([(0, 1, 1e-9), (1, 2, 3e-9)], [0] * 3, [1] * 3)]) / 3e-9, 1.0, 12)


if __name__ == "__main__":
    unittest.main()
