"""The judge's search for the answers of the Girvan-Newman division (runner/equal_divisions.py) against the known keys'
own (fuzz/causes.py), which follows every run: two programs, one set of answers."""
import itertools
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT)]
import causes  # noqa: E402
from runner import equal_divisions as eq  # noqa: E402

PARAMS = {"fn": "girvan_newman", "output": "membership"}


class Followed(unittest.TestCase):
    def test_every_answer_against_all_runs_followed(self):
        """The search towards one answer against the search over all of them that the known keys use (fuzz/causes.py)."""
        rng, seen = random.Random(5), 0
        for _ in range(60):
            n = rng.randint(3, 6)
            edges = tuple(e for e in ((u, v) for u in range(n) for v in range(u + 1, n)) if rng.random() < 0.5)
            if not edges:
                continue
            runs = causes._divisions(n, edges, 0, 10 ** 6)
            best = {eq.labels(p) for _q, ps in runs for p in ps}
            cut = {eq.labels(r[-1]) for r in causes._divisions(n, edges, 3, 10 ** 6)}
            start = len(set(causes._components(n, list(edges))))
            for params, due in ((PARAMS, best), ({"fn": "girvan_newman_cut", "groups": 3}, cut)):
                found = eq.Runs(params, n, edges)
                for p in {eq.labels(x) for x in itertools.product(range(n), repeat=n)}:
                    if params is PARAMS or len(set(p)) == max(3, start):
                        self.assertIs(found.settle(p)[0], p in due, (edges, params, p))
                if len(due) == 1:
                    continue
                self.assertIsNotNone(eq.of_graph(params, n, edges, False), edges)
                seen += 1
            found, values = eq.Runs({"fn": "girvan_newman"}, n, edges), {q for q, _p in runs}
            for q in {eq.modularity(n, list(edges), p) for p in {eq.labels(x) for x in itertools.product(range(n), repeat=n)}}:
                self.assertIs(found.settle([float(q)])[0], q in values, (edges, q))
        self.assertGreater(seen, 30)


if __name__ == "__main__":
    unittest.main()
