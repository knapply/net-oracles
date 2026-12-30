"""The references of the randomized lane against each other (runner/randomized.py reference_rows)
and the family of a candidate's distribution rows (judge_distributions, layers.holm).

A pair of reference tools is admitted as one law only after the screen: two fresh seed blocks of
each side, both of which would have to reject for the pair to be told apart. One block cannot do
that: python-igraph's and NetworkX's Louvain samples on twomode_weighted pass the pair test of the
reference blocks (p 3.2e-4 against 2.5e-4), yet fresh blocks of NetworkX fail against python-igraph
in about half of all draws, so a candidate that is NetworkX failed or passed by the luck of its
seeds. And the Holm family of an entry's distribution rows is the entry's declared fixtures, not
the fixtures a run happens to select: the same sample got another verdict under `--fixtures`.

Plants (each must be flagged, and its honest twin must pass):
  S1  a pair whose reference blocks agree and whose two fresh blocks both differ: fails; declared,
      it is `documented`; with one fresh block differing only, it passes
  S2  a pair without fresh blocks: fails as not screened (admitted unscreened before)
  S3  a declaration (differs_on) that neither the reference blocks nor the fresh blocks support:
      fails as stale
  S4  the committed references with twomode_weighted taken out of louvain_seeds' declaration: the
      pair fails on the fresh blocks (and passes the reference blocks alone)
  S5  a pair whose quality differs on a network where rounding decides the law of the quality: not judged on it, and still
      judged on the groups; of the committed pairs, those and only those on a network of last_place.tsv
  H1  a sample whose smallest p-value lies between the thresholds of the whole family and of a
      one-fixture family: the same verdict whatever fixtures the run selects (it failed alone and
      passed in the whole run before); a constant sample fails both ways
  H2  Holm over a part of a family rejects only what the whole family rejects (random p-values)
"""
import copy
import json
import os
import random
import shutil
import tempfile
import unittest

from runner import config, layers, randomized, references as refs, rounding
from runner.schema import Outcome

HARNESS = os.path.join(config.REPO, "harness")
MATCH, FAIL, DOC = str(Outcome.match), str(Outcome.mismatch_value), str(Outcome.documented)
SEEDS = 200


def draw(seed, shift=0.0, n=SEEDS):
    """n lines `quality groups` of a law with many outcomes; `shift` moves the quality by that many
    of its standard deviations."""
    rng = random.Random(seed)
    return [(round(0.40 + 0.02 * (rng.gauss(0, 1) + shift), 10), float(rng.choice((3, 4, 5)))) for _ in range(n)]


def world(tmp, a_blocks, b_blocks, declare=False):
    """A reference directory with one entry `two_seeds`, two oracles `a` and `b` of different
    libraries, on the selftest's fixture: each side's golden is its blocks, one after the other."""
    refs_dir, _cand = randomized.selftest_world(tmp)
    shutil.rmtree(os.path.join(refs_dir, "golden"))
    os.remove(os.path.join(refs_dir, "manifest", "selftest.yaml"))
    side = "{call: x" + (f", differs_on: [{randomized.SELFTEST_FIXTURE}], reason: planted" if declare else "") + "}"
    with open(os.path.join(refs_dir, "manifest", "two.yaml"), "w") as f:
        f.write(f"""two_seeds:
  params: {{fn: stub, output: seed_sample, seeds: {SEEDS}}}
  applies_to: undirected
  compare: distribution
  tolerance: {{rel: 0, abs: 0}}
  randomized:
    returns: quality_labels
    objective: modularity
    statistics: [quality, groups]
    seeds: {SEEDS}
    alpha: 0.001
    screen_blocks: 2
  oracles:
    a: {side}
    b: {side}
""")
    for name, blocks in (("a", a_blocks), ("b", b_blocks)):
        d = os.path.join(refs_dir, "golden", name, randomized.SELFTEST_FIXTURE)
        os.makedirs(d)
        with open(os.path.join(d, "two_seeds.csv"), "w") as f:
            f.write("value\n" + "".join(f"{q!r} {g!r}\n" for blk in blocks for q, g in blk))
    return refs_dir


class Screen(unittest.TestCase):
    def rows(self, a_blocks, b_blocks, declare=False):
        with tempfile.TemporaryDirectory() as tmp:
            rows = randomized.reference_rows(world(tmp, a_blocks, b_blocks, declare))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_one_law_passes(self):
        r = self.rows([draw(1), draw(2), draw(3)], [draw(4), draw(5), draw(6)])
        self.assertEqual(r.outcome, MATCH, r.detail)
        self.assertIn("fresh block", r.detail)

    def test_s1_two_fresh_blocks_that_differ(self):
        # the reference blocks are draws of one law; the fresh blocks of b are shifted by half a
        # standard deviation, far below what one block of 200 always sees at 0.001 / 4
        a = [draw(1), draw(2), draw(3)]
        b = [draw(4), draw(5, 0.5), draw(6, 0.5)]
        r = self.rows(a, b)
        self.assertEqual(r.outcome, FAIL, r.detail)
        self.assertIn("every fresh block rejects", r.detail)
        self.assertEqual(self.rows(a, b, declare=True).outcome, DOC)
        # one fresh block alone admits no difference
        self.assertEqual(self.rows(a, [draw(4), draw(5, 0.5), draw(6)]).outcome, MATCH)

    def test_s2_a_pair_without_fresh_blocks_is_not_admitted(self):
        r = self.rows([draw(1)], [draw(4)])
        self.assertEqual(r.outcome, FAIL)
        self.assertIn("not screened", r.detail)
        r = self.rows([draw(1), draw(2), draw(3)], [draw(4), draw(5)])
        self.assertEqual(r.outcome, FAIL)
        self.assertIn("not screened: 1 of 2", r.detail)

    def test_s3_a_stale_declaration(self):
        r = self.rows([draw(1), draw(2), draw(3)], [draw(4), draw(5), draw(6)], declare=True)
        self.assertEqual(r.outcome, FAIL)
        self.assertIn("stale declaration", r.detail)

    def test_reference_blocks_differing_fail_whatever_the_fresh_blocks_say(self):
        r = self.rows([draw(1), draw(2), draw(3)], [draw(4, 1.0), draw(5), draw(6)])
        self.assertEqual(r.outcome, FAIL)
        self.assertIn("quality", r.detail)

    def test_s5_what_rounding_decides_is_not_judged_and_nothing_else_is_let_off(self):
        good, off = [draw(1), draw(2), draw(3)], [draw(4, 1.0), draw(5, 1.0), draw(6, 1.0)]
        fewer = [[(q, 3.0) for q, _g in blk] for blk in good]         # the quality of a and another law of the groups

        def outcome(b, away, declare=False, verdict="decided by rounding", sha=None):
            with tempfile.TemporaryDirectory() as tmp:
                d, net = world(tmp, good, b, declare), randomized.SELFTEST_FIXTURE
                x = dict.fromkeys(rounding.LAW_COLUMNS, "1")
                x.update(verdict=verdict, edges_sha256=sha or rounding.digest(os.path.join(d, "fixtures", net, "edges.csv")))
                row, = randomized.reference_rows(d, {("two_seeds", net, s): x for s in away})
                return str(row.outcome)
        no = str(Outcome.not_judged)
        self.assertEqual(outcome(off, ()), FAIL)
        self.assertEqual(outcome(off, ("quality", "groups")), no)
        self.assertEqual(outcome(off, ("quality",)), MATCH)                           # the groups are of one law
        self.assertEqual(outcome(off, ("quality",), declare=True), no)                # no stale declaration
        self.assertEqual(outcome(fewer, ("quality",)), FAIL)                          # the statistic that is left still counts
        self.assertEqual(outcome(off, ("groups",)), FAIL)
        self.assertEqual(outcome(off, ("quality", "groups"), verdict="survives"), FAIL)
        self.assertEqual(outcome(off, ("quality", "groups"), sha="0"), FAIL)          # measured on another network

    def test_blocks_are_read_in_file_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = world(tmp, [draw(1), draw(2), draw(3)], [draw(4), draw(5), draw(6)])
            blocks = randomized.reference_blocks(d, "a", randomized.SELFTEST_FIXTURE, "two_seeds", SEEDS)
            self.assertEqual(blocks, [draw(1), draw(2), draw(3)])
            self.assertEqual(randomized.reference_sample(d, "a", randomized.SELFTEST_FIXTURE, "two_seeds", SEEDS),
                             draw(1))
            # a part of a block at the end is no block
            with open(os.path.join(d, "golden", "a", randomized.SELFTEST_FIXTURE, "two_seeds.csv"), "a") as f:
                f.write("0.5 3.0\n")
            self.assertEqual(len(randomized.reference_blocks(d, "a", randomized.SELFTEST_FIXTURE, "two_seeds", SEEDS)), 3)


class CommittedReferences(unittest.TestCase):
    """The committed samples: every pair passes or is declared, and S4."""

    def test_every_pair_is_screened_and_passes_or_is_declared(self):
        rows = randomized.reference_rows(HARNESS)
        self.assertGreaterEqual(len(rows), 150)
        table = {(e, g) for (e, g, _s), x in rounding.laws().items() if x["verdict"] != "survives"}
        away = [r for r in rows if r.outcome == str(Outcome.not_judged)]
        self.assertEqual(len(away), 25)
        self.assertLessEqual({tuple(r.id.split("/")[1:3]) for r in away}, table)
        bad = [f"{r.id}: {r.detail}" for r in rows if r.outcome not in (MATCH, DOC) and r not in away]
        self.assertEqual(bad, [])
        plain = randomized.reference_rows(HARNESS, {})                  # without the table each of them is judged
        self.assertEqual([r.id for r in plain if r.outcome not in (MATCH, DOC)], [])
        self.assertTrue(all(r.info["screened"] for r in rows if r.outcome == MATCH and "fresh" in r.detail))

    def test_s4_louvain_on_twomode_weighted_is_caught_by_the_fresh_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            for sub in ("golden", "fixtures"):
                os.symlink(os.path.join(HARNESS, sub), os.path.join(tmp, sub))
            shutil.copytree(os.path.join(HARNESS, "manifest"), os.path.join(tmp, "manifest"))
            path = os.path.join(tmp, "manifest", "communities.yaml")
            with open(path) as f:
                text = f.read()
            old = "differs_on: &louvain_law [florentine, twomode_random, twomode_weighted]"
            self.assertEqual(text.count(old), 1)
            with open(path, "w") as f:
                f.write(text.replace(old, "differs_on: &louvain_law [florentine, twomode_random]"))
            rows = {r.id: r for r in randomized.reference_rows(tmp, {})}        # the table of rounding.py leaves this network out
        r = rows["reference/louvain_seeds/twomode_weighted/networkx~pyigraph"]
        self.assertEqual(r.outcome, FAIL, r.detail)
        self.assertIn("every fresh block rejects", r.detail)       # the reference blocks alone pass
        self.assertTrue(all(p < 0.0025 for p in r.info["fresh_p"]), r.info)


class Family(unittest.TestCase):
    def test_h2_a_part_of_a_family_rejects_only_what_the_whole_rejects(self):
        rng = random.Random(7)
        for _ in range(2000):
            m = rng.randint(1, 12)
            ps = [rng.choice((1e-6, 1e-4, 3e-4, 1e-3, 5e-3, 0.02, 0.3)) * rng.uniform(0.5, 2) for _ in range(m)]
            whole = layers.holm(ps, 0.01)
            idx = [i for i in range(m) if rng.random() < 0.5]
            part = layers.holm([ps[i] for i in idx], 0.01, family=m)
            for i, bad in zip(idx, part):
                self.assertLessEqual(bad, whole[i], (ps, idx))
            self.assertEqual(layers.holm(ps, 0.01, family=m), whole)
        # without the family, a part rejects what the whole does not: the fault this replaces
        self.assertEqual(layers.holm([0.004], 0.01), [True])
        self.assertEqual(layers.holm([0.004, 0.5, 0.6], 0.01), [False, False, False])
        self.assertEqual(layers.holm([0.004], 0.01, family=3), [False])

    def test_h1_a_rows_verdict_does_not_depend_on_the_fixtures_selected(self):
        from runner import verify
        specs = {k: s for _a, k, s in refs.load_manifest(HARNESS)}
        spec = copy.deepcopy(specs["louvain_seeds_weighted"])        # no declared difference: every fixture is tested
        key, r = "louvain_seeds_weighted", spec["randomized"]
        corpus = verify.corpus(HARNESS)
        size = randomized.block_size(spec)
        fixtures = sorted(randomized.lane_fixtures(HARNESS, spec))
        self.assertGreaterEqual(len(fixtures), 5)
        family = randomized.family_size(HARNESS, key, spec, corpus, {})
        self.assertEqual(family, len(fixtures) * 2 * 2 * 2)          # fixtures x oracles x statistics x tests
        own = {g: randomized.reference_blocks(HARNESS, "networkx", g, key, size) for g in fixtures}
        # the candidate: NetworkX's own first fresh block on every fixture (another draw of a source's law)
        samples = {g: {"quality": [t[0] for t in own[g][1]], "groups": [t[1] for t in own[g][1]]} for g in fixtures}
        target = max(fixtures, key=lambda g: len({t[0] for t in own[g][0]}))
        ref = randomized.reference_sample(HARNESS, "pyigraph", target, key, size)
        best = max(t[0] for t in ref)
        lo, hi = float(r["alpha"]) / family, float(r["alpha"]) / 8
        planted = None
        for k in range(1, size):                                     # k answers moved to the best quality seen
            q = [best] * k + samples[target]["quality"][k:]
            p = min(p for _t, _x, p in layers.two_sample(q, [t[0] for t in ref]))
            if lo * 2 < p < hi / 2:
                planted = dict(samples[target], quality=q)
                break
            self.assertGreater(p, lo, "the search stepped over the window")
        self.assertIsNotNone(planted)

        def verdict(sel, sample):
            smp = {g: (sample if g == target else samples[g]) for g in sel}
            rows = randomized.judge_distributions(HARNESS, key, spec, smp, corpus, laws={})
            return {row.id.split("/", 2)[2]: row for row in rows}[f"{target}/dist:pyigraph"]

        whole, alone = verdict(fixtures, planted), verdict([target], planted)
        self.assertEqual(whole.outcome, MATCH, whole.detail)
        self.assertEqual(alone.outcome, whole.outcome, alone.detail)   # it failed alone before the family was fixed
        self.assertIn("partial family", alone.detail)
        self.assertNotIn("partial family", whole.detail)
        # the old family of the one-fixture run (its own 8 tests) rejects this sample
        ps = [p for o in ("networkx", "pyigraph") for si, s in enumerate(r["statistics"])
              for _t, _x, p in layers.two_sample(planted[s], [t[si] for t in randomized.reference_sample(
                  HARNESS, o, target, key, size)])]
        self.assertTrue(any(layers.holm(ps, float(r["alpha"]))))
        const = {s: [v[0]] * size for s, v in samples[target].items()}
        self.assertEqual(verdict(fixtures, const).outcome, FAIL)
        self.assertEqual(verdict([target], const).outcome, FAIL)


if __name__ == "__main__":
    unittest.main()
