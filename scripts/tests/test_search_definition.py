"""The searches written from the statements (harness/oracles/search_definition.py) and the proof of where Louvain's
runs end (harness/tools/louvain_ends.py), each held to something written another way: the qualities to sums over
the pairs of nodes as the statements print them, the ends of a run to every single move and every joining tried,
the least and the largest to every partition listed, and the followed runs to plain runs with the ties drawn."""
import itertools
import random
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
for p in (ROOT / "harness", ROOT / "harness" / "oracles", ROOT / "harness" / "tools"):
    sys.path.insert(0, str(p))
import common  # noqa: E402
import louvain_ends  # noqa: E402
import search_definition as sd  # noqa: E402


def graph(rng, n, p, loops=False, weights=False):
    ties = [(u, v, rng.randint(1, 3) if weights else 1) for u in range(n) for v in range(u + 1, n) if rng.random() < p]
    if loops:
        ties += [(u, u, 1) for u in range(n) if rng.random() < 0.3] + [t for t in ties if rng.random() < 0.3]
    return ties


def partitions(n):
    def grow(i, group, k):
        if i == n:
            yield list(group)
            return
        for x in range(k + 1):
            group.append(x)
            yield from grow(i + 1, group, max(k, x + 1))
            group.pop()
    yield from grow(0, [], 0)


def by_pairs(n, ties, kind, group):
    """Q and H as the statements print them: a sum over all ordered pairs of nodes of one group, i = j included."""
    a = [[Fraction(0)] * n for _ in range(n)]
    for u, v, w in ties:
        a[u][v] += w
        a[v][u] += w                      # a loop: twice at (u, u)
    k = [sum(row) for row in a]
    total = sum(k)
    if total == 0:
        return None
    take = (lambda i, j: k[i] * k[j] / total) if kind == "modularity" else (lambda i, j: Fraction(1, 10))
    return sum(a[i][j] - take(i, j) for i in range(n) for j in range(n) if group[i] == group[j]) / total


def energy_by_pairs(n, ties, kind, group):
    nb = sd.neighbours(n, ties)
    m = sum(map(len, nb)) // 2
    k = [len(x) for x in nb]
    take = (lambda i, j: Fraction(k[i] * k[j], 2 * m)) if kind == "degrees" else (lambda i, j: Fraction(m, n * (n - 1)))
    return -sum((j in nb[i]) - take(i, j) for i in range(n) for j in range(i + 1, n) if group[i] == group[j])


def connected(nb, nodes):
    nodes = set(nodes)
    seen, todo = set(), [min(nodes)]
    while todo:
        v = todo.pop()
        if v not in seen:
            seen.add(v)
            todo += [j for j in nb[v] if j in nodes]
    return seen == nodes


class Leiden(unittest.TestCase):
    def test_the_quality_is_the_sum_over_the_pairs_of_the_statement(self):
        rng = random.Random(1)
        for kind in ("modularity", "cpm"):
            for _ in range(30):
                n = rng.randint(1, 7)
                ties = graph(rng, n, 0.5, loops=True, weights=True)
                group = [rng.randrange(3) for _ in range(n)]
                self.assertEqual(sd.quality(n, ties, kind, group), by_pairs(n, ties, kind, group))

    def test_at_the_end_no_node_can_move_no_groups_can_join_and_every_group_is_connected(self):
        rng = random.Random(2)
        for kind in ("modularity", "cpm"):
            for _ in range(40):
                n = rng.randint(2, 8)
                ties = graph(rng, n, 0.45, loops=rng.random() < 0.3, weights=rng.random() < 0.5)
                if not ties:
                    continue
                group = sd.leiden(n, ties, kind, rng)
                q, nb = sd.quality(n, ties, kind, group), sd.neighbours(n, ties)
                names = sorted(set(group))
                for g in names:
                    self.assertTrue(connected(nb, [v for v in range(n) if group[v] == g]), (ties, group))
                for v in range(n):
                    for g in names + [max(names) + 1]:
                        other = [g if i == v else x for i, x in enumerate(group)]
                        self.assertLessEqual(sd.quality(n, ties, kind, other), q, (kind, ties, group, v, g))
                for x, y in itertools.combinations(names, 2):
                    self.assertLessEqual(sd.quality(n, ties, kind, [x if z == y else z for z in group]), q)
                self.assertLessEqual(q, max(sd.quality(n, ties, kind, p) for p in partitions(n)))

    def test_without_the_last_sentence_a_run_can_end_where_a_node_still_moves(self):
        fx = common.load_fixture("path10")
        ties = list(zip(fx.src, fx.tgt, [1] * len(fx.src)))
        ends = {sd.quality(fx.n, ties, "modularity", sd.leiden(fx.n, ties, "modularity", random.Random(s), restart=False))
                for s in range(60)}
        with_it = {sd.quality(fx.n, ties, "modularity", sd.leiden(fx.n, ties, "modularity", random.Random(s))) for s in range(60)}
        self.assertEqual(with_it, {Fraction(71, 162)})          # the largest Q of path10, where every restarted run ends
        self.assertIn(Fraction(23, 54), ends)                   # and a run without the restart ends below it

    def test_the_weights_are_read_exactly(self):
        self.assertEqual(sd.whole(["0.1", "0.25", "3"]), ([2, 5, 60], 20))


class Annealing(unittest.TestCase):
    def test_the_energy_is_the_sum_over_the_pairs_of_the_statement(self):
        rng = random.Random(3)
        for kind in ("degrees", "simple"):
            for _ in range(30):
                n = rng.randint(2, 8)
                ties = graph(rng, n, 0.5, loops=True)
                nb = sd.neighbours(n, ties)
                pull, den = sd.null_model(nb, kind)
                if den == 0:
                    continue
                group = [rng.randrange(3) for _ in range(n)]
                self.assertEqual(sd.energy(nb, pull, den, group), energy_by_pairs(n, ties, kind, group))

    def test_a_run_ends_where_no_move_and_no_joining_lowers_the_energy_and_never_below_the_least(self):
        rng = random.Random(4)
        for kind in ("degrees", "simple"):
            for _ in range(12):
                n = rng.randint(3, 7)
                ties = graph(rng, n, 0.5)
                nb = sd.neighbours(n, ties)
                pull, den = sd.null_model(nb, kind)
                if den == 0:
                    continue
                group = sd.anneal(n, ties, kind, rng, sweeps=60)
                e = sd.energy(nb, pull, den, group)
                names = sorted(set(group))
                for v in range(n):
                    for g in names + [max(names) + 1]:
                        self.assertGreaterEqual(sd.energy(nb, pull, den, [g if i == v else x for i, x in enumerate(group)]), e)
                for x, y in itertools.combinations(names, 2):
                    self.assertGreaterEqual(sd.energy(nb, pull, den, [x if z == y else z for z in group]), e)
                self.assertGreaterEqual(e, min(sd.energy(nb, pull, den, p) for p in partitions(n)))


class LouvainEnds(unittest.TestCase):
    def test_every_plain_run_ends_at_a_modularity_the_followed_runs_reach(self):
        rng = random.Random(5)
        for _ in range(25):
            n = rng.randint(2, 7)
            ties = graph(rng, n, 0.5, loops=rng.random() < 0.3)
            if not ties:
                continue
            for res in (Fraction(1), Fraction(1, 2)):
                ends = louvain_ends.ends(n, ties, res)
                for draw in (False, True):
                    for s in range(15):
                        self.assertIn(louvain_ends.one_run(n, ties, res, random.Random(s), draw), ends, (ties, res))

    def test_agreeing_seeds_are_no_proof(self):
        """cut_node_multi at resolution 1/2: the first of equal rises always ends at 1/2, a drawn one also at 125/242."""
        fx = common.load_fixture("cut_node_multi")
        ties = list(zip(fx.src, fx.tgt, [1] * len(fx.src)))
        half = Fraction(1, 2)
        self.assertEqual(sorted(louvain_ends.ends(fx.n, ties, half)), [half, Fraction(125, 242)])
        self.assertEqual({louvain_ends.one_run(fx.n, ties, half, random.Random(s), False) for s in range(300)}, {half})
        self.assertEqual({louvain_ends.one_run(fx.n, ties, half, random.Random(s), True) for s in range(300)}, {half, Fraction(125, 242)})

    def test_the_manifest_holds_a_value_only_where_every_run_is_proved_to_end_at_it(self):
        manifest = common.load_manifest()
        for entry in louvain_ends.ENTRIES:
            spec = manifest[entry]
            listed = set(spec["oracles"]["definition"]["only_on"])
            self.assertEqual(listed, set(spec["oracles"]["networkx"]["only_on"]))
            small = [n for n in common.fixture_names() if common.load_fixture(n).n <= louvain_ends.NODES]
            got = louvain_ends.proved(spec, small)
            one = {n for n, what in got.items() if (what.startswith("no tie") if isinstance(what, str) else len(what) == 1)}
            self.assertEqual(one, listed, entry)
            for name in listed:
                if isinstance(got[name], list):
                    ref = float((common.GOLDEN / "definition" / name / f"{entry}.csv").read_text().split()[1])
                    self.assertAlmostEqual(float(got[name][0]), ref, places=12, msg=(entry, name))


if __name__ == "__main__":
    unittest.main()
