"""A seeded search held to what the other tool's search reaches (runner/spread.py), a mean quality above another tool's
(`most`), and two samplers held to the noise of both where an exact side decides. The plants are answers that must still
fail: one group, a group per node, a greedy search stopped half way, a quality above the best there is."""
import sys
import unittest
from pathlib import Path

from runner import estimates, references as refs, spread, verify
from runner.schema import Outcome

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import check_manifest  # noqa: E402
import map_equation  # noqa: E402
from common import GOLDEN, load_fixture, load_manifest  # noqa: E402

MANIFEST = load_manifest()
TABLE = spread.load()
LE = {"rel": 1e-9, "abs": 1e-9}


def value(entry, oracle, network):
    return refs.mode_values(refs.parse_golden(str(GOLDEN / oracle / network / f"{entry}.csv")), "values")


def held(entry, oracle, network, x, draws=True):
    """The outcome of the answer x beside the oracle's committed value."""
    meta = {"special": "le", "mode": "values", "other_side": {"abs": 0.0, "rel": 1.0},
            "spread": spread.lines_for(TABLE, entry, oracle, network) if draws else None}
    return verify.row_raw(meta, [x], value(entry, oracle, network), LE)[0]


def side(entry, oracle):
    """(compare mode, other_side) of a tool's side of an entry."""
    spec = MANIFEST[entry]
    block = spec["oracles"][oracle]
    return block.get("compare", spec.get("compare")), block.get("other_side", spec.get("other_side"))


def judged(entry, oracle, network, x):
    """The outcome of the answer x on the row of a tool's side, as the manifest and the table of draws make it."""
    mode, other = side(entry, oracle)
    meta = {"special": mode, "mode": "values", "other_side": {k: float(v) for k, v in other.items()},
            "spread": spread.lines_for(TABLE, entry, oracle, network)}
    return verify.row_raw(meta, [x], value(entry, oracle, network), MANIFEST[entry]["tolerance"])[0]


TOOLS = {k: r for k, r in TABLE.items() if k[1] != spread.PROGRAM}
# Rows that keep their one committed value. leidenalg's lines are read from its committed seed samples, which the lane does
# not hold for real_small_senate_month (it has a weight below 0), until the tool is drawn (search-spread.yml). One node has one
# partition, and there is no search to draw.
NOT_SAMPLED = {("leiden_modularity", "leidenalg"): {"real_small_senate_month"}, ("leiden_cpm", "leidenalg"): {"real_small_senate_month"},
               ("spinglass_energy", "pyigraph"): {"single_node"}, ("spinglass_energy_simple", "pyigraph"): {"single_node"}}


def greedy(fx, weighted):
    """The lengths of the partitions of a greedy agglomeration from single nodes, one merge a step."""
    lab = list(range(fx.n))
    out = [map_equation.map_equation(fx, lab, weighted)]
    while True:
        best = None
        for a, b in sorted({tuple(sorted((lab[x], lab[y]))) for x, y in zip(fx.src, fx.tgt) if lab[x] != lab[y]}):
            new = [a if z == b else z for z in lab]
            x = map_equation.map_equation(fx, new, weighted)
            if best is None or x < best[0]:
                best = x, new
        if best is None or best[0] >= out[-1]:
            return out
        lab = best[1]
        out.append(best[0])


class Spread(unittest.TestCase):
    def test_every_committed_draw_is_among_the_draws(self):
        """Draw 0 has the entry's own seed: a value outside its line says that the line is of another tool or call."""
        for (entry, oracle, network), r in TOOLS.items():
            if "object" in MANIFEST[entry]:         # its committed values are checks of the groups; the lines are their quality
                continue
            with self.subTest(entry=entry, network=network):
                x, = value(entry, oracle, network)
                lo, hi = sorted((r["best"], r["worst"]))
                self.assertTrue(lo - 1e-9 <= x <= hi + 1e-9, (x, r))
                self.assertGreaterEqual(r["draws"], 200)

    def test_a_side_is_drawn_on_every_network_or_on_none(self):
        for entry, oracle in sorted({k[:2] for k in TOOLS if "object" not in MANIFEST[k[0]]}):
            have = {n for e, o, n in TABLE if (e, o) == (entry, oracle)}
            self.assertEqual(have | NOT_SAMPLED.get((entry, oracle), set()),
                             {p.parent.name for p in (GOLDEN / oracle).glob(f"*/{entry}.csv")}, (entry, oracle))
            self.assertFalse(have & NOT_SAMPLED.get((entry, oracle), set()), "drawn now: take it from NOT_SAMPLED")

    def test_the_program_from_the_statement_is_drawn_beside_every_line_of_a_tool_and_nowhere_else(self):
        for entry in sorted({e for e, o, _n in TABLE if o == spread.PROGRAM and "object" not in MANIFEST[e]}):
            beside = {n for e, o, n in TOOLS if e == entry} | {n for (e, o), ns in NOT_SAMPLED.items() if (e, o) == (entry, "leidenalg") for n in ns}
            self.assertEqual({n for e, o, n in TABLE if (e, o) == (entry, spread.PROGRAM)}, beside, entry)
            self.assertIsNone(spread.lines_for(TABLE, entry, spread.PROGRAM, sorted(beside)[0]))

    def test_a_search_for_the_most_or_the_least_is_held_on_its_worse_side_only(self):
        """Every side with a mode of its own (the Leiden qualities from below, the spinglass energies from above): the draws of
        the tool and of the program pass, a result past the loosest bound fails, and a better one than any draw passes."""
        seen = 0
        for (entry, oracle, network), r in sorted(TOOLS.items()):
            mode = MANIFEST[entry]["oracles"][oracle].get("compare")
            if mode is None:
                continue
            lines = spread.lines_for(TABLE, entry, oracle, network)
            limit = spread.loosest(mode, lines)
            sign = 1 if mode == "le" else -1
            with self.subTest(entry=entry, oracle=oracle, network=network):
                for line in lines:
                    for x in (line["best"], line["median"], line["worst"], limit):
                        self.assertEqual(judged(entry, oracle, network, x), Outcome.match, x)
                self.assertEqual(judged(entry, oracle, network, limit + sign * (1e-6 + 1e-6 * abs(limit))), Outcome.mismatch_value)
                better = min(line["best"] for line in lines) - 0.5 if mode == "le" else min(1.0, max(line["best"] for line in lines) + 0.01)
                self.assertEqual(judged(entry, oracle, network, better), Outcome.match, better)
                self.assertEqual(judged(entry, oracle, network, 1e6 * -sign), Outcome.mismatch_value)       # outside the quantity's range
                seen += 1
        self.assertGreater(seen, 100)

    def test_a_tool_without_a_line_keeps_its_one_draw_also_beside_the_program(self):
        for (entry, oracle), networks in NOT_SAMPLED.items():
            for network in networks:
                x, = value(entry, oracle, network)
                self.assertIsNone(spread.lines_for(TABLE, entry, oracle, network))
                self.assertEqual(judged(entry, oracle, network, x), Outcome.match)
                worse = -1e-6 if side(entry, oracle)[0] == "ge" else 1e-6
                self.assertEqual(judged(entry, oracle, network, x + worse), Outcome.mismatch_value)

    def test_another_draw_of_the_tool_passes_and_one_past_the_bound_fails(self):
        for (entry, oracle, network), r in TOOLS.items():
            if MANIFEST[entry].get("compare") != "le":
                continue
            with self.subTest(entry=entry, network=network):
                for x in (r["best"], r["median"], r["worst"], spread.bound(r)):
                    self.assertEqual(held(entry, oracle, network, x), Outcome.match)
                self.assertEqual(held(entry, oracle, network, spread.bound(r) * (1 + 5e-9) + 5e-9), Outcome.mismatch_value)

    def test_without_the_draws_the_one_committed_value_is_the_bound(self):
        r = TABLE["infomap_native", "infomap", "gnp_und_sparse"]
        self.assertEqual(held("infomap_native", "infomap", "gnp_und_sparse", r["median"], draws=False), Outcome.mismatch_value)

    def test_poor_partitions_still_fail(self):
        for network, weighted in (("gnp_und_sparse", False), ("real_weights_und", True), ("karate", False)):
            fx = load_fixture(network)
            entry = "infomap_partition" + "_weighted" * weighted
            steps = greedy(fx, weighted)
            for what, x in (("one group", map_equation.map_equation(fx, [0] * fx.n, weighted)), ("single nodes", steps[0]),
                            ("a greedy search cut short", steps[len(steps) // 2])):
                with self.subTest(network=network, what=what):
                    self.assertEqual(held(entry, "infomap", network, x), Outcome.mismatch_value)

    def test_a_length_no_partition_has_fails_beside_the_exact_side(self):
        """The length stated is not its partition's: below the least of all partitions, on the networks where each is listed."""
        x, = value("infomap_native", "definition", "kite")
        side = MANIFEST["infomap_native"]["oracles"]["definition"]["other_side"]
        meta = {"special": "le", "mode": "values", "other_side": side}
        self.assertEqual(verify.row_raw(meta, [x], [x], LE)[0], Outcome.match)
        self.assertEqual(verify.row_raw(meta, [x - 0.01], [x], LE)[0], Outcome.mismatch_value)
        self.assertEqual(verify.row_raw(meta, [x + 0.01], [x], LE)[0], Outcome.mismatch_value)

    def test_a_line_that_does_not_hold_the_reference_widens_nothing(self):
        """A line of another network, or one drawn for a search of the most, in the place of a cell's own."""
        cell = "infomap_native", "infomap", "gnp_und_sparse"
        x, other = value(*cell)[0], TABLE["infomap_native", "infomap", "real_weights_und"]
        down = {"draws": 200, "best": 9.0, "median": 8.0, "worst": 1.0}
        self.assertFalse(spread.holds(other, x))
        for r in (other, down):                 # a line of a search for the most has its bound on the other side, and widens nothing
            meta = {"special": "le", "mode": "values", "other_side": {"abs": 0.0, "rel": 1.0}, "spread": [r]}
            self.assertEqual(verify.row_raw(meta, [x], [x], LE)[0], Outcome.match)
            self.assertEqual(verify.row_raw(meta, [x + 1e-6], [x], LE)[0], Outcome.mismatch_value)

    def test_a_line_that_cannot_be_one_is_refused(self):
        import tempfile
        good = "e\to\tn\t200\t1.0\t2.0\t3.0\n"
        for bad in ("e\to\tn\t200\t1.0\t4.0\t3.0\n", good + good, "e\to\tn\t200\t1.0\t2.0\n", good.replace("200", "199"),
                    good.replace("3.0", "inf"), good.replace("1.0", "-inf"), good.replace("2.0", "nan")):
            with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False) as f:
                f.write(bad)
            with self.assertRaises(ValueError):
                spread.load(f.name)
            Path(f.name).unlink()


class Most(unittest.TestCase):
    TOL = {"rel": 0.0, "abs": 0.02}

    def judged(self, x, network="twomode_random", most=True):
        top = value("optimal_modularity", "definition", network) if most else None
        return verify.row_raw({"special": None, "mode": "values", "most": top}, [x], value("louvain_quality", "networkx", network),
                              self.TOL)[0]

    def test_a_better_mean_is_not_wrong_and_one_above_the_optimum_is(self):
        top, = value("optimal_modularity", "definition", "twomode_random")
        ref, = value("louvain_quality", "networkx", "twomode_random")
        self.assertGreater(top, ref + 0.02)
        for x in (0.29402, 0.29382, top):               # Gephi on macOS, on Windows; the optimum on every seed
            self.assertEqual(self.judged(x), Outcome.match)
        self.assertEqual(self.judged(top + 1e-6), Outcome.mismatch_value)
        self.assertEqual(self.judged(0.29402, most=False), Outcome.mismatch_value)

    def test_every_mean_quality_of_a_search_names_the_optimum_of_its_quality(self):
        """A mean over seeds of a search for the most: every such entry, weighted or not, and no other."""
        means = {k for k, v in MANIFEST.items() if "seeds" in (v.get("params") or {}) and k.endswith(("_quality", "_quality_weighted"))
                 and v.get("compare", "values") == "values"}
        self.assertEqual(means, {"leiden_quality", "leiden_cpm_quality", "louvain_quality", "louvain_quality_weighted", "spinglass_quality"})
        for k in sorted(means):
            self.assertIn("most", MANIFEST[k], k)
            self.assertEqual(check_manifest.most_problems(MANIFEST, MANIFEST[k]), [], k)

    def test_the_best_on_every_run_passes_beside_a_tool_that_ends_lower(self):
        """spinglass_quality on cut_node_multi: the largest Q of the 203 partitions is 28/121, 0.0207 above igraph's mean of
        10 seeds, and the entry's 0.02 refused it. The CPM mean on path10 likewise up to the largest H."""
        for entry, oracle, network, most in (("spinglass_quality", "igraph", "cut_node_multi", "optimal_modularity"),
                                             ("leiden_cpm_quality", "igraph", "path10", "leiden_cpm")):
            ref, top, tol = value(entry, oracle, network), value(most, "definition", network), MANIFEST[entry]["tolerance"]
            self.assertTrue(verify.proven_on(MANIFEST, MANIFEST[entry]["most"], network))
            meta = {"special": None, "mode": "values", "most": top}
            self.assertEqual(verify.row_raw(meta, top, ref, tol)[0], Outcome.match, entry)
            self.assertEqual(verify.row_raw(meta, [max(top[0], ref[0] + tol["abs"]) + 1e-6], ref, tol)[0], Outcome.mismatch_value, entry)
            self.assertEqual(verify.row_raw(meta, [ref[0] - tol["abs"] - 1e-6], ref, tol)[0], Outcome.mismatch_value, entry)
        top, = value("optimal_modularity", "definition", "cut_node_multi")
        ref, = value("spinglass_quality", "igraph", "cut_node_multi")
        self.assertAlmostEqual(top, 28 / 121, places=12)
        self.assertGreater(top - ref, 0.02)
        self.assertEqual(verify.row_raw({"special": None, "mode": "values", "most": None}, [top], [ref], MANIFEST["spinglass_quality"]["tolerance"])[0],
                         Outcome.mismatch_value)

    def test_an_optimum_is_read_only_where_its_side_holds_one(self):
        self.assertTrue(verify.proven_on(MANIFEST, "definition/leiden_cpm", "path10"))
        self.assertFalse(verify.proven_on(MANIFEST, "definition/leiden_cpm", "karate"))

    def test_a_worse_mean_still_fails(self):
        ref, = value("louvain_quality", "networkx", "twomode_random")
        fx = load_fixture("twomode_random")
        degree = [0] * fx.n
        for a, b in zip(fx.src, fx.tgt):
            degree[a] += 1
            degree[b] += 1
        single = -sum(d * d for d in degree) / sum(degree) ** 2
        for x in (0.0, single, ref - 0.021):            # one group, a group per node, a poorer search
            self.assertEqual(self.judged(x), Outcome.mismatch_value)

    def test_the_manifest_names_an_optimum_of_the_same_quality(self):
        spec = MANIFEST["louvain_quality"]
        self.assertEqual(check_manifest.most_problems(MANIFEST, spec), [])
        for change in ({"most": "definition/louvain_modularity"}, {"most": "nobody/optimal_modularity"},
                       {"most": "definition/optimal_modularity_resolution"}, {"params": {"seeds": 20, "weighted": True}}, {"compare": "ge"}):
            self.assertTrue(check_manifest.most_problems(MANIFEST, dict(spec, **change)), change)


class Objects(unittest.TestCase):
    """The groups of a search with every property asked, held to what the method reaches (verify.below_the_method)."""
    ENTRIES = ("nx_louvain_seeded_valid", "nx_leiden_seeded_valid")

    def quality(self, entry, network, groups):
        from runner import objects, standing
        fx = load_fixture(network)
        g = objects.Graph(fx.n, fx.directed, [(a, b, 1.0) for a, b in zip(fx.src, fx.tgt)], False)
        first = (1.0,) if entry == "nx_leiden_seeded_valid" else ()
        return fx, standing.quality(MANIFEST[entry]["object"], g, MANIFEST[entry].get("params"), [first + tuple(map(float, x)) for x in groups])

    def test_one_group_and_every_node_alone_fail_where_the_method_never_ends_there(self):
        """And pass where the method ends there: a complete graph's one group, a network whose every run ends at one value."""
        failed = passed = 0
        for entry in self.ENTRIES:
            for network in sorted({n for e, _o, n in TABLE if e == entry}):
                lines = [r for (e, _o, n), r in TABLE.items() if (e, n) == (entry, network)]
                meta = {"entry": entry, "fixture": network}
                fx, one = self.quality(entry, network, [range(load_fixture(network).n)])
                _fx, alone = self.quality(entry, network, [[v] for v in range(fx.n)])
                for what, q in (("one group", one), ("alone", alone)):
                    why = verify.below_the_method(meta, q, TABLE)
                    self.assertEqual(bool(why), q < spread.loosest("ge", lines) - 1e-9, (entry, network, what))
                    failed, passed = failed + bool(why), passed + (not why)
                for r in lines:                             # every draw of every program passes, and the loosest bound itself
                    for q in (r["best"], r["median"], r["worst"], spread.loosest("ge", lines)):
                        self.assertEqual(verify.below_the_method(meta, q, TABLE), "", (entry, network))
                self.assertTrue(verify.below_the_method(meta, spread.loosest("ge", lines) - 1e-6, TABLE))
                self.assertEqual(verify.below_the_method(meta, max(r["best"] for r in lines) + 0.3, TABLE), "")    # better is not refused
        self.assertGreater(failed, 100)
        self.assertGreater(passed, 4)
        for network in ("karate", "kite", "florentine", "path10"):
            for entry in self.ENTRIES:
                _fx, one = self.quality(entry, network, [range(load_fixture(network).n)])
                self.assertTrue(verify.below_the_method({"entry": entry, "fixture": network}, one, TABLE), (entry, network))
        _fx, one = self.quality("nx_louvain_seeded_valid", "complete6", [range(6)])
        self.assertEqual(verify.below_the_method({"entry": "nx_louvain_seeded_valid", "fixture": "complete6"}, one, TABLE), "")

    def test_nothing_drawn_holds_nothing(self):
        self.assertEqual(verify.below_the_method({"entry": "nx_louvain_seeded_valid", "fixture": "no such network"}, -9.0, TABLE), "")
        self.assertEqual(verify.below_the_method({"entry": "nx_louvain_seeded_valid", "fixture": "karate"}, None, TABLE), "")

    def test_the_tool_is_drawn_wherever_it_has_an_answer_with_an_edge(self):
        for entry in self.ENTRIES:
            have = {n for e, o, n in TABLE if (e, o) == (entry, "networkx")}
            want = {p.parent.name for p in (GOLDEN / "networkx").glob(f"*/{entry}.csv") if load_fixture(p.parent.name).src
                    and any(a != b for a, b in zip(load_fixture(p.parent.name).src, load_fixture(p.parent.name).tgt))}
            self.assertEqual(have, want, entry)


class TwoSamples(unittest.TestCase):
    """The shares of sbm_posterior_dc on cycle7_dir: graph-tool's 4,000 draws beside the exact posterior."""
    ENTRY, NETWORK = "sbm_posterior_dc", "cycle7_dir"

    def judged(self, ours, oracle="graphtool", draws=4000):
        rec, ref = estimates.load()[self.ENTRY], value(self.ENTRY, oracle, self.NETWORK)
        behind = 4000 if oracle == "graphtool" else 0
        tol = {"rel": 0.0, "abs": 0.03}
        if behind:
            tol["abs"] = max(0.03, estimates.widest(rec, draws, behind, ref))
        meta = {"special": None, "mode": "values", "estimate": dict(rec, draws=draws, reference=behind, exact_side=True)}
        return verify.row_raw(meta, ours, ref, tol)[0]

    def test_a_right_sampler_passes_and_a_wrong_law_fails(self):
        exact = value(self.ENTRY, "definition", self.NETWORK)
        low = list(exact)
        low[20] = 0.769                                 # as the macOS build drew it: 0.80225 on Linux, 0.79388 exact
        for x in (exact, low):
            self.assertEqual([self.judged(x), self.judged(x, "definition")], [Outcome.match] * 2)
        far = list(exact)
        far[20] -= 0.1
        square = [p * p for p in exact]                 # another law on the same partitions
        for x in (far, square):
            self.assertNotEqual(self.judged(x), Outcome.match)
            self.assertNotEqual(self.judged(x, "definition"), Outcome.match)

    def test_a_mean_may_name_the_draws_of_a_tool_that_is_a_side(self):
        cat = estimates.load()
        e = "ergm_sim_dyadind_undirected"
        self.assertEqual(estimates.declared({e: {"draws": 4000}}, cat, {e}), {e: 4000})
        for entry, n in ((e, 3999), ("sbm_posterior_dc", 1999), ("epi_sir_discrete", 3999)):
            with self.assertRaises(estimates.EstimateError):
                estimates.declared({entry: {"draws": n}}, cat, {entry})
        self.assertAlmostEqual(estimates.scale(cat[e], 4000, 0), 5 ** 0.5)


if __name__ == "__main__":
    unittest.main()
