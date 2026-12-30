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
        # fixtures x oracles x (statistics x tests + the two for repeated answers), and over all fixtures together a statistic and answers given twice or three times
        self.assertEqual(family, len(fixtures) * 2 * (2 * 2 + 2) + 4)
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


class RepeatedAndPooled(unittest.TestCase):
    """A sample of 100 answers given twice passed, and so did one with a tenth of its answers from a worse search, and nothing said it."""

    @classmethod
    def setUpClass(cls):
        from runner import verify
        cls.specs = {k: s for _a, k, s in refs.load_manifest(HARNESS)}
        cls.corpus = verify.corpus(HARNESS)

    def sample(self, key, oracle, block, change=None):
        spec, out = self.specs[key], {}
        for g in randomized.lane_fixtures(HARNESS, spec):
            t = randomized.reference_blocks(HARNESS, oracle, g, key, randomized.block_size(spec))[block]
            t = change(t) if change else t
            out[g] = {s: [x[i] for x in t] for i, s in enumerate(spec["randomized"]["statistics"])}
        return out

    def rows(self, key, oracle, block, change=None, only=None):
        smp = self.sample(key, oracle, block, change)
        return randomized.judge_distributions(HARNESS, key, self.specs[key], {g: v for g, v in smp.items() if not only or g in only},
                                              self.corpus)

    def test_a_cycle_of_the_seeds_is_refused_and_a_fresh_sample_is_not(self):
        key = "louvain_seeds_weighted"
        for block in (1, 2):
            self.assertEqual({r.outcome for r in self.rows(key, "networkx", block)}, {MATCH})
        for turn in (150, 100, 50):
            bad = [r for r in self.rows(key, "networkx", 1, lambda t: [t[i % turn] for i in range(len(t))]) if r.outcome == FAIL]
            self.assertGreaterEqual(len(bad), 8, turn)
            self.assertTrue(all("repeated pairs" in r.detail or "cycle of seeds" in r.detail or "answers given" in r.detail for r in bad))

    def test_repeats_in_no_order_are_seen_where_the_law_has_many_outcomes(self):
        import random
        rng = random.Random(3)
        b, a = ([rng.randrange(1000) for _ in range(200)] for _ in range(2))
        self.assertGreater(min(p for _t, _x, p in layers.repeats(a, b)), 0.05)
        again = {t: p for t, _x, p in layers.repeats([a[rng.randrange(60)] for _ in a], b)}
        self.assertLess(again["repeated pairs"], 1e-12)
        self.assertGreater(again["cycle of seeds"], 0.01)

    def test_answers_given_again_in_random_order_are_seen_over_all_networks(self):
        """Half of the seeds answered and each answer given twice, a third three times, a tenth ten times, shuffled: the tests of one
        network pass most of it on every network of these entries, and the count of the outcomes that come an odd number of times does not."""
        import random
        key, rng = "leiden_seeds_cpm", random.Random(12)

        def again(times):
            return lambda t: rng.sample((t[:-(-len(t) // times)] * times)[:len(t)], len(t))
        self.assertIn(FAIL, {r.outcome for r in self.rows(key, "leidenalg", 1, again(10))})
        rows = {r.id.split("/", 2)[2]: r for r in self.rows(key, "leidenalg", 1, again(2))}
        self.assertEqual(rows["all/pooled:repeats"].outcome, FAIL)
        self.assertIn("answers given twice", rows["all/pooled:repeats"].detail)
        self.assertFalse([k for k, r in rows.items() if r.outcome == FAIL and "repeated pairs" in r.detail])
        rows = {r.id.split("/", 2)[2]: r for r in self.rows(key, "leidenalg", 1, again(3))}
        self.assertEqual(rows["all/pooled:repeats"].outcome, FAIL)
        self.assertIn("answers given three times", rows["all/pooled:repeats"].detail)

    def test_no_established_tool_is_refused_for_answers_given_again(self):
        for key, oracle in (("leiden_seeds_cpm", "pyigraph"), ("louvain_seeds_weighted", "networkx"), ("leiden_seeds", "leidenalg"),
                            ("label_prop_fast_seeds", "pyigraph")):       # with fewer outcomes than the definition: 2 rows were refused beside that alone
            for block in (1, 2):
                r = next(r for r in self.rows(key, oracle, block) if r.id.endswith("/pooled:repeats"))
                self.assertEqual(r.outcome, MATCH, (key, oracle, block))
                self.assertIn("refused would be each answer given twice or three times, in any order", r.detail)
                self.assertEqual(r.info["again"], ["twice", "three times"])

    def test_the_law_of_answers_given_again_is_that_of_every_split(self):
        """Counted out: over every split of nine answers into four and five; and at a level of 0.05 samples of one law are refused no more
        often than that, whatever the law."""
        import itertools
        import random
        from collections import Counter
        both = [0, 0, 0, 1, 1, 2, 3, 3, 3]
        for times in randomized.AGAIN:
            count = Counter()
            for pick in itertools.combinations(range(9), 4):
                count[sum(c % times != 0 for c in Counter(both[i] for i in pick).values())] += 1
            _k, law = randomized.not_multiple(both[:4], both[4:], times)
            for i, p in enumerate(law):
                self.assertAlmostEqual(p, count[i] / 126, places=12)
        rng = random.Random(9)
        for draw in (lambda: 0, lambda: rng.randrange(2), lambda: rng.randrange(20), lambda: rng.randrange(3000),
                     lambda: 0 if rng.random() < 0.7 else rng.random()):
            got = [randomized.given_again([([draw() for _ in range(40)], [[draw() for _ in range(40)]]) for _net in range(3)]) for _ in range(200)]
            for times in randomized.AGAIN:
                self.assertLessEqual(sum(x[times][1] <= 0.05 for x in got), 20, times)

    def test_what_the_row_says_of_a_cycle_is_so(self):
        key = "louvain_seeds_weighted"
        for r in self.rows(key, "networkx", 1):
            n = r.info.get("least_cycle")
            if n:
                g, o = r.id.split("/")[2], r.id.split(":")[1]
                again = self.rows(key, "networkx", 1, lambda t: [t[i % n] for i in range(len(t))])
                self.assertEqual([x.outcome for x in again if x.id == r.id], [FAIL], (g, o, n))
                break
        else:
            self.fail("no row sees a cycle")

    def test_the_repeat_tests_hold_their_level_whatever_the_law(self):
        """Two samples of one law, 400 times, on laws from one answer to a new one each time: at a level of 0.05 the share refused
        stays below it."""
        import random
        rng = random.Random(8)
        for draw in (lambda: 0, lambda: rng.randrange(2), lambda: rng.randrange(20), lambda: rng.randrange(3000), rng.random,
                     lambda: 0 if rng.random() < 0.7 else rng.random()):
            low = [min(1.0, 2 * min(p for _t, _x, p in layers.repeats([draw() for _ in range(80)], [draw() for _ in range(80)])))
                   for _ in range(400)]
            self.assertLessEqual(sum(p <= 0.05 for p in low), 20)

    def test_a_worse_search_in_a_part_of_the_answers_is_seen_over_all_networks(self):
        key = "louvain_seeds_resolution"

        def worse(t):
            return [min((t[(i + 7 * j + 1) % len(t)] for j in range(20)), key=lambda x: x[0]) if i % 8 == 0 else x for i, x in enumerate(t)]
        rows = {r.id.split("/", 2)[2]: r for r in self.rows(key, "networkx", 1, worse)}
        self.assertEqual(rows["all/pooled:quality"].outcome, FAIL)
        one = [r for k, r in rows.items() if "dist:" in k and r.outcome == FAIL]
        self.assertLess(len(one), 6)                                 # and on few of the 36 rows by itself
        honest = {r.id.split("/", 2)[2]: r for r in self.rows(key, "networkx", 1)}["all/pooled:quality"]
        self.assertEqual(honest.outcome, MATCH)
        self.assertLess(honest.info["least_share"], 0.125)
        self.assertIn("of answers from a worse search", honest.detail)

    def test_the_share_stated_for_all_networks_is_the_one_refused_in_half_of_the_runs(self):
        """Drawn: at the stated share 15 to 85 of 100 samples are refused, at half of it none, at one and a half times it nearly all. The number was half
        of that, for the ranks that the candidate's own better answers gain had been counted as lost."""
        import random
        key, oracle, rng = "louvain_seeds_weighted", "networkx", random.Random(6)
        spec, level = self.specs[key], 0.001 / 76
        size, own = randomized.block_size(spec), self.sample(key, oracle, 1)
        self.assertEqual(randomized.family_size(HARNESS, key, spec, self.corpus, {}), 76)
        share = next(r for r in self.rows(key, oracle, 1) if r.id.endswith("/pooled:quality")).info["least_share"]
        refs_ = {g: {o: randomized.reference_sample(HARNESS, o, g, key, size) for o in spec["oracles"]} for g in own}

        def refused(times):
            n = 0
            for _ in range(25):
                held = {g: ({"quality": [min(rng.choice(s["quality"]) for _k in range(randomized.WORST_OF)) if rng.random() < times * share else x
                                         for x in s["quality"]]}, ["quality"], refs_[g]) for g, s in own.items()}
                (_stat, z, room), = randomized.pooled(held, [(0, "quality")], lambda o, g: randomized.reference_blocks(HARNESS, o, g, key, size))
                n += randomized.pooled_p(z, room) <= level
            return n
        self.assertEqual(refused(0.5), 0)
        self.assertTrue(4 <= refused(1) <= 21)
        self.assertGreaterEqual(refused(1.5), 23)

    def test_an_established_tool_is_not_refused_for_standing_where_another_does_not(self):
        """leidenalg and igraph differ by some three standard deviations over all networks."""
        for oracle in ("leidenalg", "pyigraph"):
            for block in (0, 1, 2):
                got = [r for r in self.rows("leiden_seeds_cpm", oracle, block) if "pooled" in r.id]
                self.assertEqual([r.outcome for r in got], [MATCH] * 3, (oracle, block))

    def test_a_part_of_the_networks_has_no_row_of_them_all(self):
        rows = self.rows("louvain_seeds_weighted", "networkx", 1, only={"karate"} | set(sorted(self.corpus)[:0]))
        self.assertFalse(any("pooled" in r.id for r in rows))

    def test_the_run_says_what_its_pass_can_miss(self):
        lines = randomized.told_of_reach(self.rows("louvain_seeds_weighted", "networkx", 1))
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], r"a pass of louvain_seeds_weighted can miss: a worse search .* in less than \d+% of the answers of every network, "
                                   r"or less than \d+% on one network alone .*; and repeated answers, but for \d+ to \d+ or fewer given in turn on \d+ of \d+ rows")


if __name__ == "__main__":
    unittest.main()
