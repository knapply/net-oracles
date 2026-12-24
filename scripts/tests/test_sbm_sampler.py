"""The SBM partition posterior: graph-tool's own sampler against the exact answer, by a test of
the distribution (sbm_posterior, sbm_posterior_dc, sbm_posterior_tempered: manifest/models_fit.yaml).

The two sources of these entries used to share one step: both gave every set partition of the
nodes one weight exp(-beta Sigma) and summed, the graph-tool side with graph-tool's Sigma. Whether
the tool's sampler realizes that counting was never measured, and the description length's
partition term is normalized over labelled block vectors, of which a partition into B blocks has
B!. The graph-tool side is now a run of its sampler (harness/oracles/graphtool_oracle.py posterior:
CHAINS independent seeded chains, one draw each), so every reference value is a share k / CHAINS of
independent draws, binomial around the probability the sampler realizes.

Here each share is tested against the definition's exact value (two-sided exact binomial test,
Holm at 0.001 over every value of every fixture of the three entries), and the same test rejects
the other counting conventions on every fixture where they differ from the stated one:

  set       one weight exp(-beta Sigma) per set partition                (the entries' convention)
  labelled  B! per set partition: one weight per labelled block vector with labels 1..B
  falling   N! / (N - B)! per set partition: one weight per vector of labels drawn from 1..N
"""
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))
import common  # noqa: E402
from runner import layers  # noqa: E402

CHAINS = 4000             # graphtool_oracle.POSTERIOR_CHAINS (not imported: the script needs graph-tool)
ALPHA = 0.001
ENTRIES = {"sbm_posterior": (False, 1.0), "sbm_posterior_dc": (True, 1.0), "sbm_posterior_tempered": (False, 0.5)}
CONVENTION = "set"


def fixture(name):
    """The committed fixture, wherever another test of the same run pointed common.FIXTURES."""
    with mock.patch.object(common, "FIXTURES", ROOT / "harness" / "fixtures"):
        return common.load_fixture(name)


def binomial_p(k, n, p):
    """Two-sided exact binomial p-value: the probability of an outcome no likelier than k."""
    if p <= 0.0 or p >= 1.0:
        return 1.0 if k == (0 if p <= 0.0 else n) else 0.0

    def logpmf(j):
        return (math.lgamma(n + 1) - math.lgamma(j + 1) - math.lgamma(n - j + 1)
                + j * math.log(p) + (n - j) * math.log1p(-p))
    at = logpmf(k)
    return min(1.0, math.fsum(math.exp(x) for x in (logpmf(j) for j in range(n + 1)) if x <= at + 1e-9))


def exact(fx, dc, beta, convention):
    """The posterior's values (pairs sharing a block, then the number of blocks) with each set
    partition weighed by exp(-beta Sigma) times its count under the convention."""
    import models_fit_definition_oracle as m
    parts, sigma = m.lengths(fx, dc)
    n = fx.n
    logw = []
    for p, s in zip(parts, sigma):
        b = max(p) + 1
        count = {"set": 0.0, "labelled": math.lgamma(b + 1),
                 "falling": math.lgamma(n + 1) - math.lgamma(n - b + 1)}[convention]
        logw.append(-beta * float(s) + count)
    top = max(logw)
    w = [math.exp(x - top) for x in logw]
    z = math.fsum(w)
    out = [math.fsum(wi for p, wi in zip(parts, w) if p[i] == p[j]) / z for i in range(n) for j in range(i + 1, n)]
    return out + [math.fsum(wi for p, wi in zip(parts, w) if max(p) + 1 == b) / z for b in range(1, n + 1)]


def cells():
    """[(entry, fixture, graph-tool's shares, the definition's values)] of the committed references."""
    manifest = common.load_area("models_fit")
    out = []
    for entry in ENTRIES:
        for name in manifest[entry]["oracles"]["graphtool"]["only_on"]:
            got = common.read_values("graphtool", name, entry)
            want = common.read_values("definition", name, entry)
            if got is not None and want is not None:
                out.append((entry, name, [float(x) for x in got], [float(x) for x in want]))
    return out


def pvalues(shares, probabilities):
    ps = []
    for s, p in zip(shares, probabilities):
        k = round(s * CHAINS)
        assert abs(s * CHAINS - k) < 1e-6, "a share that is not a count of the chains"
        ps.append(binomial_p(k, CHAINS, p))
    return ps


class Sampler(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cells = cells()

    def test_binomial_p(self):
        self.assertAlmostEqual(binomial_p(5, 10, 0.5), 1.0)
        self.assertAlmostEqual(binomial_p(0, 10, 0.5), 2 / 1024)
        self.assertAlmostEqual(binomial_p(1, 4, 0.25), 1.0)            # the mode
        self.assertLess(binomial_p(5300, 10000, 0.5), 1e-8)
        self.assertEqual(binomial_p(0, 10, 0.0), 1.0)
        self.assertEqual(binomial_p(1, 10, 0.0), 0.0)

    def test_every_cell_is_there(self):
        self.assertEqual(len(self.cells), 18)                          # 3 entries on 6 small networks
        for _e, _f, got, want in self.cells:
            self.assertEqual(len(got), len(want))

    def test_the_definitions_values_are_the_stated_convention(self):
        for entry, name, _got, want in self.cells:
            dc, beta = ENTRIES[entry]
            mine = exact(fixture(name), dc, beta, CONVENTION)
            self.assertLess(max(abs(a - b) for a, b in zip(mine, want)), 1e-9, (entry, name))

    def test_the_sampler_has_the_exact_law(self):
        ps, where = [], []
        for entry, name, got, want in self.cells:
            for i, p in enumerate(pvalues(got, want)):
                ps.append(p)
                where.append((entry, name, i, got[i], want[i]))
        self.assertGreater(len(ps), 300)
        bad = [w for w, r in zip(where, layers.holm(ps, ALPHA)) if r]
        self.assertEqual(bad, [])

    def test_plants_the_other_conventions_are_rejected(self):
        for convention in ("set", "labelled", "falling"):
            if convention == CONVENTION:
                continue
            caught = 0
            for entry, name, got, _want in self.cells:
                dc, beta = ENTRIES[entry]
                fx = fixture(name)
                other = exact(fx, dc, beta, convention)
                same = max(abs(a - b) for a, b in zip(other, exact(fx, dc, beta, CONVENTION))) < 1e-12
                rejected = any(layers.holm(pvalues(got, other), ALPHA))
                self.assertEqual(rejected, not same, (convention, entry, name))
                caught += rejected
            self.assertGreaterEqual(caught, 15, convention)

    def test_plant_a_shifted_sampler_is_rejected(self):
        # every share moved by 0.03, the entries' tolerance for a candidate: far outside the test
        entry, name, got, want = self.cells[0]
        moved = [min(1.0, round((s + 0.03) * CHAINS) / CHAINS) for s in got]
        self.assertTrue(any(layers.holm(pvalues(moved, want), ALPHA)))


if __name__ == "__main__":
    unittest.main()
