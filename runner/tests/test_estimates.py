"""runner/estimates.py: an exact side holds an answer at its precision, a declared estimate has the room of its own
draws and no more, and no row beside an estimate counts as agreement. The levels of the tests are measured on
estimates simulated from known laws, and every estimate that a tool wrote passes."""
import itertools
import json
import math
import os
import unittest

from runner import candidate, config, estimates, verify
from runner.schema import Outcome
from runner.tests.test_sampling_catalog import GOLDEN, golden, manifest

try:
    import numpy as np
except ImportError:
    np = None

REFS = os.path.join(config.REPO, "harness")
NETWORKS = {"karate", "cut_node_multi", "complete6", "florentine", "kite", "gnp_dir_dense"}


class Fake:
    """A candidate that maps the entries named; nothing of it is run."""

    def __new__(cls, entries, own=None):
        cand = candidate.load(os.path.join(config.REPO, "examples", "candidate-networkx"))
        cand.verify_entries, cand.overlay, cand.randomized_entries = {e: {"fn": "x"} for e in entries}, None, {}
        cand.estimates = own or {}
        cand.expect_path = lambda name: os.path.join(config.REPO, "no such directory", name)
        return cand


def rows(entries, own=None, fixtures=NETWORKS):
    b = verify.build(Fake(entries, own), REFS, "0" * 64, {}, "r", fixtures, emit=lambda *a: None)
    for r in b.spec["rows"]:
        m = b.meta[r["id"]]
        ref = b.flats.get(m["ref"].get("cell"))
        if ref and m["decl"] is None:
            yield r["id"], m, ref, r["tol"], b


def judged(m, ours, ref, tol):
    out, detail, cls = verify.settle(m, ours, ref, tol, None, None)
    return out, detail, verify.value_class(m, cls, ref)


def swapped(v):
    """The values with the two nearest unequal ones exchanged."""
    order = sorted(range(len(v)), key=lambda i: v[i])
    i, j = min((p for p in itertools.pairwise(order) if v[p[1]] - v[p[0]] > 1e-6), key=lambda p: v[p[1]] - v[p[0]])
    out = list(v)
    out[i], out[j] = v[j], v[i]
    return out


def plants(v):
    """Wrong answers far inside a sampling tolerance; the first two keep the sum."""
    peak = max(v)
    i, j = sorted(range(len(v)), key=lambda q: -v[q])[:2]
    moved = list(v)
    moved[i], moved[j] = v[i] - peak / 100, v[j] + peak / 100
    top = list(v)
    top[i] = v[i] * 1.01
    return {"moved": moved, "swapped": swapped(v), "top": top, "scaled": [x * len(v) / (len(v) - 1) for x in v],
            "slightly": [x * (1 + 1e-6) for x in v]}


class Rows(unittest.TestCase):
    ENTRIES = ("rw_end", "rws_visits", "rst_edge_freq", "rst_pair_freq", "panther", "sbm_posterior", "epi_sir_discrete",
               "ergm_sim_dyadind_undirected", "ergm_mcmle_dyadind", "ergm_fit_exact6_triangle")

    def test_an_exact_side_refuses_what_a_sampling_tolerance_let_through(self):
        seen = {}
        for rid, m, ref, tol, _b in rows(self.ENTRIES):
            if not m["exact_room"]:
                continue
            self.assertEqual(judged(m, list(ref), ref, tol)[2], "match", rid)
            fin = [x for x in ref if math.isfinite(x)]
            if len(fin) < 3 or max(fin) - min(fin) < 1e-3 or len(fin) != len(ref):
                continue
            for name, ours in plants(ref).items():
                out, detail, _cls = judged(m, ours, ref, tol)
                self.assertIn(out, (Outcome.mismatch_value, Outcome.mismatch_permuted), f"{rid} {name}")
                if verify.raw_outcome(None, ours, ref, m["exact_room"])[0] == Outcome.match:
                    self.assertIn("[estimates]", detail)
                    seen[name] = seen.get(name, 0) + 1        # the former rule let it pass
        self.assertEqual(set(seen), {"moved", "swapped", "top", "scaled", "slightly"})
        self.assertGreater(min(seen.values()), 5)

    def test_a_row_says_the_largest_error_that_passes(self):
        """An error of one value a little above what the row names is refused wherever it lies; for a mean one a little below it
        passes at the largest value."""
        keys = ("rw_end", "epi_sir_discrete", "ergm_sim_dyadind_undirected", "ergm_mcmle_dyadind", "lr_qap_p", "saom_sim_density")
        catalog, seen, exact = estimates.load(), {}, []
        for rid, m, ref, tol, _b in rows(keys, {k: {"draws": estimates.fewest(catalog[k])} for k in keys}):
            est = m["estimate"]
            if not est or judged(m, list(ref), ref, tol)[2] != verify.WITHIN_SAMPLING:
                continue
            most = estimates.reach(ref, est, tol)
            self.assertIn(f"off by {most:.2g} can pass", verify.estimate_says(est, ref, tol))
            idx = [i for i in estimates.values_at(ref) if math.isfinite(ref[i])]
            for i in idx[:12]:
                ours = list(ref)
                ours[i] += 1.02 * most + 1e-9
                self.assertNotEqual(judged(m, ours, ref, tol)[0], Outcome.match, f"{rid} {i}")
            if est["kind"] == "mean":
                i = max(idx, key=lambda q: abs(ref[q]))
                ours = list(ref)
                ours[i] += 0.98 * most * (1 if ref[i] >= 0 else -1)
                exact.append(judged(m, ours, ref, tol)[0] == Outcome.match)
            seen[m["entry"]] = seen.get(m["entry"], 0) + 1
        self.assertEqual(set(seen), set(keys))
        self.assertGreater(sum(exact), 0.9 * len(exact))

    def test_beside_an_estimate_nothing_agrees(self):
        why = set()
        for own in ({}, {"rw_end": {"draws": 20000}, "epi_sir_discrete": {"draws": 4000}}):
            for rid, m, ref, tol, b in rows(("rw_end", "epi_sir_discrete", "louvain_quality", "small_world_sigma"), own):
                out, detail, cls = judged(m, list(ref), ref, tol)
                self.assertEqual(out, Outcome.match, rid)
                if m["exact_room"]:
                    self.assertEqual(cls, "match", rid)
                elif cls != verify.CANNOT_TELL and m["special"] is None:
                    self.assertEqual(cls, verify.WITHIN_SAMPLING, rid)
                    group, w = verify.row_group(cls, m, detail)
                    self.assertEqual(group, "estimate")
                    why.add(w)
                    self.assertEqual("no side of the measure is exact" in verify.estimate_says(m["estimate"]), w == verify.NO_EXACT)
        self.assertEqual(why, {verify.OWN_DRAWS, verify.TOOL_DRAWS, verify.NO_EXACT})
        self.assertNotIn(verify.WITHIN_SAMPLING, verify.AGREED)
        self.assertIn(verify.WITHIN_SAMPLING, verify.NOT_VALUE_CHECKED)

    def test_the_draws_of_a_mean_narrow_its_tolerance(self):
        tol = {}
        for n in (0, 16000, 64000, 1600000):
            own = {"ergm_fit_exact6_triangle": {"draws": n}} if n else {}
            for rid, _m, _ref, t, _b in rows(("ergm_fit_exact6_triangle",), own, {"karate"}):
                tol[rid.rsplit("/", 1)[1], n] = t["abs"]
        self.assertEqual(tol["definition", 0], 1e-10)
        self.assertAlmostEqual(tol["definition", 16000], 0.1)
        self.assertAlmostEqual(tol["definition", 64000], 0.05)
        self.assertAlmostEqual(tol["ergm", 16000], 0.1)          # ergm's own 4096 draws keep their part
        self.assertGreater(tol["ergm", 1600000], 0.08)

    def test_what_may_be_declared(self):
        for table, said in (({"degree_all": {"draws": 9}}, "no measure whose answer is estimated"),
                            ({"louvain_quality": {"draws": 20}}, "no measure whose answer is estimated"),
                            ({"rw_end": {"draws": 1}}, "asks for 20000 draws"), ({"rw_end": 20000}, "needs draws"),
                            ({"rw_end": {"draws": 20000, "why": "x"}}, "needs draws"), ({"rw_end": {"draws": True}}, "needs draws")):
            with self.assertRaisesRegex(verify.refs.ReferenceError_, said):
                list(rows(("rw_end", "degree_all", "louvain_quality"), table))

    def test_a_rounded_reference_holds_its_decimals_only(self):
        seen = 0
        for rid, m, ref, tol, _b in rows(("nxo_prominent_value", "nxp_pagerank"), fixtures={"karate", "real_small_activsg200"}):
            out, detail, cls = judged(m, [ref[0] * 1.004] + ref[1:] if rid.endswith("value/networkx") else list(ref), ref, tol)
            if rid.endswith("/networkx"):
                self.assertEqual((out, cls), (Outcome.match, verify.COARSE), rid)
                self.assertEqual("rounded to 2 decimals" in m["coarse"], "prominent" in rid)
                self.assertEqual(verify.row_group(cls, m, m["coarse"])[0], "coarse")
                seen += 1
            else:
                self.assertEqual(cls, "match", rid)
        self.assertGreaterEqual(seen, 3)


class Catalogue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man, cls.cat, cls.rounded = manifest(), estimates.load(), estimates.load_rounded()

    def test_every_entry_with_room_for_draws_is_in_it(self):
        """Every exact side with a `precision` (one that a tool rounds its value to stands in the other list), and every entry of three decimals or more of tolerance."""
        promised = {e for e, _side in verify.load_promised()}           # an estimate with a stated error: a list of its own
        for e, spec in self.man.items():
            if spec.get("compare", "values") != "values":
                continue
            tol = spec.get("tolerance") or {}
            wide = max(float(tol.get("abs", 0)), float(tol.get("rel", 0))) >= 1e-3
            if wide and not e.startswith("layout_") and e not in promised or any((x or {}).get("precision") and (e, o) not in self.rounded
                                                                for o, x in spec["oracles"].items()):
                self.assertIn(e, self.cat)
        for e, rec in self.cat.items():
            for src in {**rec["references"], **rec["exact_nodes"], **rec["exact_dyads"]}:
                self.assertIn(src, self.man[e]["oracles"], e)
            for src, x in self.man[e]["oracles"].items():       # a side is exact, an estimate of so many draws, or a search
                self.assertTrue(rec["kind"] == "search" or (x or {}).get("precision") or src in rec["references"]
                                or e.startswith("latent_"), f"{e}/{src}")

    def test_the_rounded_sides(self):
        """The list is the sides whose every committed value has so few decimals, though the definition's have more."""
        for (e, src), dec in self.rounded.items():
            vals = [v for fx in os.listdir(os.path.join(GOLDEN, src)) for v in golden(src, fx, e) or () if math.isfinite(v)]
            self.assertTrue(vals, e)
            if "options" not in e:          # one value of that entry is not normalized: a count of pairs
                self.assertTrue(all(abs(round(v, dec) - v) < 1e-12 for v in vals), e)


class Tests(unittest.TestCase):
    def test_every_estimate_that_a_tool_wrote_passes(self):
        man, seen, left = manifest(), 0, []
        for e, rec in estimates.load().items():
            if rec["kind"] != "share":
                continue
            for fx in sorted(os.listdir(os.path.join(GOLDEN, "definition"))):
                p = next((x for d in ("fixtures", "fixtures-extra") if os.path.exists(x := os.path.join(REFS, d, fx, "meta.json"))), "")
                if not p:
                    continue
                with open(p) as f:
                    meta = json.load(f)
                side = {s: v for s in man[e]["oracles"] if (v := golden(s, fx, e))}
                drawn = {s: estimates.draws_behind(rec, s, meta["n"], meta["directed"]) for s in side}
                for a, b in itertools.permutations(side, 2):
                    if drawn[a] and len(side[a]) == len(side[b]):
                        why = estimates.unlike(side[a], side[b], dict(rec, draws=drawn[a], reference=drawn[b]))
                        seen += 1
                        if why:
                            left.append((e, fx, a if a not in ("definition", "eon", "networkx") else b))
        self.assertGreater(seen, 800)
        # igraph follows an undirected loop twice (its readings are rw_end_as_pyigraph), and its epidemics drop loops
        self.assertEqual({x for x in left if x[2] not in ("pyigraph", "igraph")}, set())
        self.assertLessEqual({(e, fx) for e, fx, _s in left}, {("rw_end", "cut_node_multi"), ("rw_end_weighted", "cut_node_multi"),
                                                              ("epi_sir_continuous", "multi_loops_und")})

    @unittest.skipIf(np is None, "numpy draws the estimates")
    def test_the_false_alarm_rate(self):
        """Estimates drawn from known laws, at levels where the rate can be measured: walks (one node a draw), the
        edges and the pairs of edges of random spanning trees of K5, and curves of a chain-binomial epidemic."""
        rng = np.random.default_rng(20261226)
        k5 = list(itertools.combinations(range(5), 2))

        def tree(es):
            root = list(range(5))
            for i in es:
                a, b = (root[x] for x in k5[i])
                if a == b:
                    return False
                root = [a if r == b else r for r in root]
            return True
        trees = [t for t in itertools.combinations(range(10), 4) if tree(t)]
        self.assertEqual(len(trees), 125)
        edge = np.array([[i in t for i in range(10)] for t in trees], float)
        pair = np.array([[i in t and j in t for i, j in itertools.combinations(range(10), 2)] for t in trees], float)
        walk = np.eye(40)
        near = 0.8 ** np.arange(40)
        # the curve of an epidemic is a whole path at once: outcomes are the paths of 400 runs, drawn with equal chance
        state, paths = np.zeros((400, 4), int), []
        state[:, 0] = 1
        for _t in range(13):
            paths.append(np.stack([(state == c).mean(1) for c in range(3)], 1))
            sick = (state == 1).sum(1, keepdims=True)
            u = rng.random(state.shape)
            state = np.where(state == 0, u < 1 - 0.7 ** sick, np.where((state == 1) & (u < 0.2), 2, state)).astype(int)
        curve = np.concatenate(paths, 1)
        for name, x, w, most in (("walk", walk, near / near.sum(), 1), ("edges", edge, np.full(125, 1 / 125), 1),
                                 ("pairs", pair, np.full(125, 1 / 125), None), ("curve", curve, np.full(400, 1 / 400), 13)):
            for n, m in ((2000, 0), (2000, 4000)):
                p = w @ x
                a = rng.multinomial(n, w, 4000) @ x / n
                b = rng.multinomial(m, w, 4000) @ x / m if m else np.repeat(p[None], 4000, 0)
                est = {"draws": n, "reference": m, "factor": 1.0, "most": most}
                for alarm in (0.01, 0.001):
                    bad = sum(bool(estimates.unlike(u.tolist(), v.tolist(), est, alarm)) for u, v in zip(a, b))
                    # two tests at `alarm` each; 4000 draws leave three standard errors of room
                    self.assertLessEqual(bad, 4000 * 2 * alarm + 3 * math.sqrt(4000 * 2 * alarm), (name, n, m, alarm))

    def test_the_joint_test_sees_what_no_index_shows(self):
        """Every share off by two and a half standard errors, up and down in turn: none is outside its own bound."""
        p, n = [1 / 40] * 40, 20000
        off = 2.5 * math.sqrt(p[0] * (1 - p[0]) / n)
        ours = [q + (off if i % 2 else -off) for i, q in enumerate(p)]
        est = {"draws": n, "reference": 0, "factor": 1.0, "most": 1}
        self.assertIn("all 40 values together", estimates.unlike(ours, p, est))
        self.assertEqual(estimates.unlike([q + (off if i % 2 else -off) / 2.5 for i, q in enumerate(p)], p, est), "")

    def test_a_certain_event_is_met_exactly(self):
        est = {"draws": 20000, "reference": 0, "factor": 1.0, "most": 1}
        self.assertIn("value 1", estimates.unlike([0.4999, 0.0001, 0.5], [0.5, 0.0, 0.5], est))

    def test_the_marks_of_a_table_are_no_shares(self):
        est = {"draws": 1000, "reference": 1000, "factor": 1.0, "most": None}
        flat = [-math.inf, 2.0, 2.0, 0.1, 0.9, 2.0, 0.3, 0.5]
        self.assertEqual(list(estimates.values_at(flat)), [3, 4, 6, 7])
        self.assertEqual(estimates.unlike(flat, flat, est), "")
        self.assertIn("more than", estimates.unlike(flat[:-1] + [0.65], flat, est))

    def test_the_chernoff_bound(self):
        """Above the exact quantile of chi-square at 1e-6 (scipy.stats.chi2.isf), and near it."""
        for v, q in ((1, 23.93), (10, 46.86), (40, 97.65)):
            self.assertGreater(estimates.chi_most(v, 1e-6), q)
            self.assertLess(estimates.chi_most(v, 1e-6), 1.4 * q)


if __name__ == "__main__":
    unittest.main()
