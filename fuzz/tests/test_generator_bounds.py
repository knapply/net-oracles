"""The large tier bounds the density of every dense family (fuzz/generators.py): clique at 400
nodes, gnp_dense and the G(n, 1/2) core of isolates at 500. The isolates family had no bound, so a
large draw could hold up to 4.5 million arcs; seed 20261218707 drew l003_isolates with a core of
1006 nodes and 505424 arcs, which took each build of its fuzz pack 23 minutes against 6 to 11 for
other seeds and passed the pack job's 60-minute limit twice (runs 50383585243, 50431391947)."""
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "harness")]
import generators as G  # noqa: E402


def isolates_core(seed: int, tier: str) -> tuple[int, int]:
    """(n, core) of the isolates draw, recomputed from the draw's own random stream."""
    g = G.draw(seed, tier, "isolates")
    return g.n, g.n - g.params["isolates"]


class Bounds(unittest.TestCase):
    def test_the_seed_that_passed_the_limit(self):
        g = G.draw(20261218707 + 3, "large", "isolates")      # l003_isolates of that pack
        self.assertEqual(g.n, 1807)                            # the node count is the tier's draw
        self.assertEqual(g.n - g.params["isolates"], G.ISOLATES_CORE_MAX)
        self.assertLessEqual(len(g.edges), G.ISOLATES_CORE_MAX * (G.ISOLATES_CORE_MAX - 1) + 10)
        self.assertTrue({v for e in g.edges for v in e} <= set(range(g.n)))

    def test_a_small_core_is_unchanged(self):
        """Below the bound the draw is what it was: same isolates, same arcs."""
        for seed in range(20261218000, 20261218040):
            rng = random.Random(f"{G.SALT}:large:{seed}")
            lo, hi = G.TIERS["large"]
            rng.choice(G.FAMILIES)
            rng.random()
            rng.randint(lo, hi)
            n = int(lo + (hi - lo) * rng.random() ** 3)
            k = rng.randint(1, max(1, n // 2))
            if n - k <= G.ISOLATES_CORE_MAX:
                self.assertEqual(G.draw(seed, "large", "isolates").params["isolates"], k, seed)

    def test_every_large_isolates_core_is_bounded(self):
        for seed in range(20261101000, 20261101060):
            n, core = isolates_core(seed, "large")
            self.assertLessEqual(core, G.ISOLATES_CORE_MAX, seed)
            self.assertTrue(G.TIERS["large"][0] <= n <= G.TIERS["large"][1], seed)


if __name__ == "__main__":
    unittest.main()
